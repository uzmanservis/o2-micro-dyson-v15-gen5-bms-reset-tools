"""V15 (7S) and Gen5 (10S) OZ935 maps. Code 0x10000–0x17DFF; profile NVM is not written."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_BASE = 0x10000
COVERED = 0x7E00
CHECKSUM_ADDR = 0x17DFC
STATUS_ADDR = 0x17E00
PLATFORM_ADDR = 0x17E14
CHECKSUM_TARGET = 0x3B2DDC4B


@dataclass(frozen=True)
class Site:
    address: int
    original: int
    patched: int
    name: str


@dataclass(frozen=True)
class Family:
    key: str
    title: str
    stock_path: Path
    checksum_stock: int
    checksum_pf13: int
    mirror: int
    platform_div: int
    pf1_addr: int
    sites: tuple[Site, ...]
    other_script: str


V15 = Family(
    key="v15",
    title="V15 / OZ935 7S",
    stock_path=HERE / "stock" / "v15_code.bin",
    checksum_stock=0xCB35F9F2,
    checksum_pf13=0xCB38F9F6,
    mirror=0x20000028,
    platform_div=21700,
    pf1_addr=0x10B08,
    sites=(
        Site(0x10AF4, 0x2003D902, 0x2000D902, "pf3-direct"),
        Site(0x10B08, 0xBDFE2001, 0xBDFE2000, "pf1"),
        Site(0x10B24, 0xBDFE2003, 0xBDFE2000, "pf3-return"),
    ),
    other_script="pf1_pf3_patch_gen5.py / pf_reset_gen5.py",
)

GEN5 = Family(
    key="gen5",
    title="Gen5 / OZ935 10S",
    stock_path=HERE / "stock" / "gen5_code.bin",
    checksum_stock=0x64DD862C,
    checksum_pf13=0x64E08630,
    mirror=0x20000030,
    platform_div=18650,
    pf1_addr=0x10B70,
    sites=(
        Site(0x10B5C, 0x2003D902, 0x2000D902, "pf3-direct"),
        Site(0x10B70, 0xBDFE2001, 0xBDFE2000, "pf1"),
        Site(0x10B8C, 0xBDFE2003, 0xBDFE2000, "pf3-return"),
    ),
    other_script="pf1_pf3_patch.py / pf_reset.py",
)


def load_stock(family: Family) -> bytes:
    data = family.stock_path.read_bytes()
    if len(data) != COVERED:
        raise RuntimeError(f"stok imge uzunluğu {len(data)}, beklenen {COVERED}")
    return data
