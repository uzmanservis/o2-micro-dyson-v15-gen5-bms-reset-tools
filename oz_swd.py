"""Slow SWD session for OZ935. 20–100 kHz drops ACK; stay at 2–5 kHz."""
from __future__ import annotations

import time
from typing import Any

CPUID_ADDR = 0xE000ED00
SLOW_FREQS = (2000, 5000, 10000)
SAFE_MODES = ("halt", "under-reset")


def list_probes() -> list[tuple[str, str]]:
    try:
        from pyocd.probe.aggregator import DebugProbeAggregator
    except Exception:
        return []
    out: list[tuple[str, str]] = []
    try:
        for probe in DebugProbeAggregator.get_all_connected_probes(blocking=False):
            uid = getattr(probe, "unique_id", "") or ""
            desc = getattr(probe, "description", "") or probe.__class__.__name__
            out.append((str(uid), str(desc)))
    except Exception:
        return []
    return out


def connect(uid: str | None = None):
    from pyocd.core.helpers import ConnectHelper
    from pyocd.core.target import Target

    last_error: Exception | None = None
    candidates: list[str] = []
    if uid:
        candidates.append(uid)
    for found, _desc in list_probes():
        if found and found not in candidates:
            candidates.append(found)
    candidates.append("")
    for round_id in range(3):
        for unique in candidates:
            for connect_mode in SAFE_MODES:
                for frequency in SLOW_FREQS:
                    session = None
                    try:
                        kwargs: dict[str, Any] = {
                            "blocking": False,
                            "options": {
                                "target_override": "cortex_m",
                                "frequency": frequency,
                                "connect_mode": connect_mode,
                                "resume_on_disconnect": False,
                            },
                        }
                        if unique:
                            kwargs["unique_id"] = unique
                        session = ConnectHelper.session_with_chosen_probe(**kwargs)
                        if session is None:
                            continue
                        session.open()
                        target = session.board.target
                        if target.get_state() != Target.State.HALTED:
                            target.halt()
                        print(f"SWD {frequency} Hz / {connect_mode} / {unique or 'auto'}")
                        return session, target, frequency
                    except Exception as error:  # noqa: BLE001
                        last_error = error
                        if session is not None:
                            try:
                                session.close()
                            except Exception:
                                pass
                        time.sleep(0.15 + 0.1 * round_id)
        time.sleep(0.4)
    raise RuntimeError(f"SWD bağlanamadı: {last_error}")


def halt(target) -> None:
    from pyocd.core.target import Target
    try:
        if target.get_state() != Target.State.HALTED:
            target.halt()
    except Exception:
        try:
            target.halt()
        except Exception:
            pass


def resume(target) -> None:
    from pyocd.core.target import Target
    try:
        if target.get_state() == Target.State.HALTED:
            try:
                target.write_core_register("primask", 0)
            except Exception:
                pass
            target.resume()
    except Exception:
        try:
            target.resume()
        except Exception:
            pass


def rd32(target, address: int, tries: int = 8) -> int:
    last = None
    for attempt in range(tries):
        try:
            return target.read32(address)
        except Exception as error:  # noqa: BLE001
            last = error
            time.sleep(0.08 + 0.04 * attempt)
    raise RuntimeError(f"read32 0x{address:08X}: {last}")


def wr32(target, address: int, value: int) -> None:
    last = None
    halt_core = address < 0x20000000
    for _ in range(8):
        try:
            if halt_core:
                halt(target)
            target.write32(address, value)
            target.flush()
            if rd32(target, address, tries=4) == value:
                return
            last = RuntimeError("verify mismatch")
        except Exception as error:  # noqa: BLE001
            last = error
            time.sleep(0.08)
    raise RuntimeError(f"write32 0x{address:08X}: {last}")


def read_block(target, address: int, size: int, chunk: int = 0x40) -> bytes:
    halt(target)
    out = bytearray()
    offset = 0
    while offset < size:
        need = min(chunk, size - offset)
        addr = address + offset
        last = None
        for attempt in range(8):
            try:
                if (addr & 3) == 0 and need >= 4:
                    words = (need + 3) // 4
                    raw = target.read_memory_block32(addr, words)
                    data = b"".join(value.to_bytes(4, "little") for value in raw)[:need]
                else:
                    data = bytes(target.read_memory_block8(addr, need))
                if len(data) == need:
                    out.extend(data)
                    break
            except Exception as error:  # noqa: BLE001
                last = error
                time.sleep(0.08 + 0.05 * attempt)
                if attempt == 3:
                    halt(target)
        else:
            raise RuntimeError(f"block 0x{address + offset:08X}: {last}")
        offset += need
        if offset % 0x400 == 0:
            print(f"  okundu 0x{address + offset:05X}", flush=True)
            time.sleep(0.01)
    return bytes(out)


def close_session(session) -> None:
    if session is None:
        return
    try:
        session.close()
    except Exception:
        pass
