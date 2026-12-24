"""Stock covered restore + PF1/PF3 patch. Does not write 0x17E10–0x17F8F."""
from __future__ import annotations

import argparse
import struct
import sys

from oz_family import (
    CHECKSUM_ADDR,
    CODE_BASE,
    COVERED,
    PLATFORM_ADDR,
    STATUS_ADDR,
    Family,
    load_stock,
)
from oz_swd import close_session, connect, halt, rd32, read_block, resume, wr32


def word(blob: bytes, address: int) -> int:
    return struct.unpack_from("<I", blob, address - CODE_BASE)[0]


def classify(value: int, original: int, patched: int) -> str:
    if value == original:
        return "STOCK"
    if value == patched:
        return "PATCHED"
    return "UNEXPECTED"


def report(family: Family, live: bytes, pf: int, platform: int, heading: str) -> None:
    print(f"\n{heading}  {family.title}")
    print(f"  platform    {PLATFORM_ADDR:05X}: {platform}")
    for site in family.sites:
        value = word(live, site.address)
        print(
            f"  {site.name:11} {site.address:05X}: {value:08X} "
            f"({classify(value, site.original, site.patched)})"
        )
    checksum = word(live, CHECKSUM_ADDR)
    print(f"  checksum    {CHECKSUM_ADDR:05X}: {checksum:08X}")
    print(f"  pf flag     {STATUS_ADDR:05X}: {pf:08X}")


def looks_like(family: Family, platform: int, checksum: int, pf1: int) -> bool:
    if platform and platform // 1000 == family.platform_div:
        return True
    if checksum in (family.checksum_stock, family.checksum_pf13):
        return True
    orig = next(site.original for site in family.sites if site.address == family.pf1_addr)
    patched = next(site.patched for site in family.sites if site.address == family.pf1_addr)
    return pf1 in (orig, patched)


def require_family(family: Family, platform: int, checksum: int, pf1: int) -> None:
    if looks_like(family, platform, checksum, pf1):
        return
    raise RuntimeError(
        f"Paket {family.title} değil (17E14={platform}, 17DFC={checksum:08X}, "
        f"PF1@{family.pf1_addr:05X}={pf1:08X}). {family.other_script} kullanın."
    )


def restore_covered(target, family: Family, live: bytes | None = None) -> tuple[bytes, int]:
    reference = load_stock(family)
    if live is None:
        print("Stok kod okunuyor 0x10000–0x17DFF")
        live = read_block(target, CODE_BASE, COVERED, chunk=0x40)
    changes: list[tuple[int, int, int]] = []
    for offset in range(0, COVERED, 4):
        old = struct.unpack_from("<I", live, offset)[0]
        new = struct.unpack_from("<I", reference, offset)[0]
        if old != new:
            changes.append((CODE_BASE + offset, old, new))
    if not changes:
        print("Kod zaten stok.")
        return reference, 0
    print(f"Stok restore {len(changes)} kelime (profil NVM yazılmaz)")
    for index, (address, _old, new) in enumerate(changes):
        if index % 16 == 0:
            print(f"  yaz {index}/{len(changes)} 0x{address:05X}", flush=True)
        wr32(target, address, new)
    checksum = rd32(target, CHECKSUM_ADDR)
    if checksum != family.checksum_stock:
        raise RuntimeError(
            f"stok restore sonrası 17DFC={checksum:08X}, "
            f"beklenen {family.checksum_stock:08X}"
        )
    return reference, len(changes)


def clear_pf(target, family: Family) -> None:
    wr32(target, STATUS_ADDR, 0)
    for offset in (0, 0x08, 0x0C, 0x20):
        try:
            wr32(target, family.mirror + offset, 0)
        except Exception:
            pass
    try:
        target.write8(family.mirror, 0)
        target.write8(family.mirror + 1, 0)
        target.flush()
    except Exception:
        pass


def apply_pf13(target, family: Family) -> int:
    live_csum = rd32(target, CHECKSUM_ADDR)
    if live_csum != family.checksum_stock:
        raise RuntimeError(
            f"yama öncesi 17DFC={live_csum:08X}, stok {family.checksum_stock:08X} olmalı"
        )
    for site in family.sites:
        wr32(target, site.address, site.patched)
    wr32(target, CHECKSUM_ADDR, family.checksum_pf13)
    return family.checksum_pf13


def run(family: Family) -> int:
    parser = argparse.ArgumentParser(
        description=f"{family.title}: stok kod restore ve PF1+PF3 yaması"
    )
    parser.add_argument(
        "mode",
        choices=("inspect", "patch", "restore"),
        nargs="?",
        default="patch",
    )
    parser.add_argument("-u", "--uid", default=None, help="prob seri. Boşsa takılı prob")
    args = parser.parse_args()

    print("Hazırlayan: @dysonuzmanservis")
    print(
        "UYARI: patch PF1 UV ve PF3 dengesizlik korumasını kapatır. "
        "Şişmiş, sızdıran veya ölçülmemiş pakette kullanmayın."
    )
    session = None
    try:
        session, target, _freq = connect(args.uid)
        halt(target)
        platform = rd32(target, PLATFORM_ADDR)
        checksum = rd32(target, CHECKSUM_ADDR)
        pf1 = rd32(target, family.pf1_addr)
        pf = rd32(target, STATUS_ADDR)
        require_family(family, platform, checksum, pf1)

        print("Kod okunuyor 0x10000–0x17DFF")
        live = read_block(target, CODE_BASE, COVERED, chunk=0x40)
        report(family, live, pf, platform, "CANLI")

        if args.mode == "inspect":
            resume(target)
            print("\nInspect; yazılmadı.")
            return 0

        unexpected = [
            site
            for site in family.sites
            if word(live, site.address) not in (site.original, site.patched)
        ]
        if unexpected and args.mode == "patch":
            print(
                "PF1/PF3 siteleri beklenmeyen; önce tam stok restore uygulanacak."
            )

        _stock, n_restore = restore_covered(target, family, live=live)
        if args.mode == "restore":
            clear_pf(target, family)
            try:
                target.reset(reset_type=None)
            except Exception:
                resume(target)
            print(
                f"\nSTOK RESTORE TAMAM ({n_restore} kelime). "
                f"17DFC={family.checksum_stock:08X}. Profil NVM dokunulmadı. 17E00=0."
            )
            return 0

        apply_pf13(target, family)
        for site in family.sites:
            got = rd32(target, site.address)
            if got != site.patched:
                raise RuntimeError(
                    f"yama doğrulama {site.name} @{site.address:05X}: {got:08X}"
                )
        got_csum = rd32(target, CHECKSUM_ADDR)
        if got_csum != family.checksum_pf13:
            raise RuntimeError(f"17DFC={got_csum:08X} != {family.checksum_pf13:08X}")
        clear_pf(target, family)
        try:
            target.reset(reset_type=None)
        except Exception:
            resume(target)
        print(
            f"\nPATCH TAMAM. Önce stok restore ({n_restore} kelime), "
            f"sonra PF1+PF3. 17DFC={family.checksum_pf13:08X}. "
            "Tezgâh bitince restore çalıştırın."
        )
        return 0
    except Exception as error:  # noqa: BLE001
        print(str(error), file=sys.stderr)
        return 5
    finally:
        close_session(session)
