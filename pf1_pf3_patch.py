#!/usr/bin/env python3
"""
Fast PF1 + PF3 patch on assumed stock firmware.

Commands:
  py -3 pf1_pf3_patch.py            # patch + clear PF flag
  py -3 pf1_pf3_patch.py inspect
  py -3 pf1_pf3_patch.py restore

No firmware dump. One halted pyOCD session writes the known stock
patch words, compensation checksum, and PF flag/RAM latch to 0.

Assumes stock code except these PF producer sites. Do not use if PF2
is already patched; that would make the checksum wrong.

WARNING: PF is a battery safety mechanism. This disables cell
undervoltage (1) and cell imbalance (3). Do not use on a pack with
an unresolved physical fault.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time

# Stock-relative target: PF1 and both PF3 producers -> 0.
SITES = (
    (0x00010AF4, 0x2003D902, 0x2000D902, "pf3-direct"),
    (0x00010B08, 0xBDFE2001, 0xBDFE2000, "pf1"),
    (0x00010B24, 0xBDFE2003, 0xBDFE2000, "pf3-return"),
)
CHECKSUM_ADDR = 0x00017DFC
CHECKSUM_STOCK = 0xCB35F9F2
CHECKSUM_PATCHED = 0xCB38F9F6
STATUS_ADDR = 0x00017E00
MIRROR_ADDR = 0x20000028


def run_pyocd(
    uid: str | None,
    frequency: int,
    commands: list[str],
    under_reset: bool = False,
) -> str:
    command = [
        sys.executable,
        "-m",
        "pyocd",
        "cmd",
        "-t",
        "cortex_m",
        "-f",
        str(frequency),
    ]
    if uid:
        command.extend(["-u", uid])
    if under_reset:
        command.extend(["-O", "connect_mode=under-reset"])
    for item in commands:
        command.extend(["-c", item])
    process = subprocess.run(command, capture_output=True, text=True)
    return (process.stdout or "") + (process.stderr or "")


def connected(output: str) -> bool:
    return (
        "Successfully halted" in output
        and "Error while initing" not in output
    )


def execute(uid: str | None, commands: list[str], label: str) -> str:
    last = ""
    for under_reset in (False, True):
        for frequency in (20000, 50000, 100000):
            for attempt in range(1, 6):
                print(
                    f"==== {label} f={frequency} "
                    f"under_reset={under_reset} #{attempt} ===="
                )
                last = run_pyocd(
                    uid,
                    frequency,
                    commands,
                    under_reset=under_reset,
                )
                if connected(last):
                    return last
                time.sleep(0.4)
    return last


def parse_word(output: str, address: int) -> int | None:
    matches = re.findall(
        rf"{address:08x}:\s+([0-9a-fA-F]{{8}})",
        output,
        flags=re.I,
    )
    return int(matches[-1], 16) if matches else None


def classify(value: int | None, original: int, patched: int) -> str:
    if value is None:
        return "UNREAD"
    if value == original:
        return "ORIGINAL"
    if value == patched:
        return "ZERO"
    return "UNEXPECTED"


def report(output: str, heading: str) -> None:
    print(f"\n{heading}")
    for address, original, patched, name in SITES:
        value = parse_word(output, address)
        shown = f"{value:08X}" if value is not None else "????????"
        print(
            f"  {name:11} {address:05X}: {shown} "
            f"({classify(value, original, patched)})"
        )
    checksum = parse_word(output, CHECKSUM_ADDR)
    status = parse_word(output, STATUS_ADDR)
    shown_c = f"{checksum:08X}" if checksum is not None else "????????"
    shown_s = f"{status:08X}" if status is not None else "????????"
    print(f"  checksum    {CHECKSUM_ADDR:05X}: {shown_c}")
    print(f"  pf flag     {STATUS_ADDR:05X}: {shown_s}")


def read_commands() -> list[str]:
    commands = ["halt"]
    commands.extend(f"read32 0x{address:08X}" for address, *_ in SITES)
    commands.extend(
        [
            f"read32 0x{CHECKSUM_ADDR:08X}",
            f"read32 0x{STATUS_ADDR:08X}",
            f"read8 0x{MIRROR_ADDR:08X}",
            f"read8 0x{MIRROR_ADDR + 1:08X}",
        ]
    )
    return commands


def write_commands(code_words: list[tuple[int, int]], checksum: int) -> list[str]:
    commands = ["halt"]
    commands.extend(
        f"write32 0x{address:08X} 0x{value:08X}"
        for address, value in code_words
    )
    commands.extend(
        [
            f"write32 0x{CHECKSUM_ADDR:08X} 0x{checksum:08X}",
            f"write32 0x{STATUS_ADDR:08X} 0",
            f"write8 0x{MIRROR_ADDR:08X} 0",
            f"write8 0x{MIRROR_ADDR + 1:08X} 0",
            f"write32 0x{MIRROR_ADDR + 0x08:08X} 0",
            f"write32 0x{MIRROR_ADDR + 0x0C:08X} 0",
            f"write32 0x{MIRROR_ADDR + 0x20:08X} 0",
        ]
    )
    commands.extend(f"read32 0x{address:08X}" for address, _ in code_words)
    commands.extend(
        [
            f"read32 0x{CHECKSUM_ADDR:08X}",
            f"read32 0x{STATUS_ADDR:08X}",
            "reset",
        ]
    )
    return commands


def verified(output: str, expected: dict[int, int]) -> bool:
    if not connected(output):
        print("Session failed", file=sys.stderr)
        return False
    ok = True
    for address, value in expected.items():
        actual = parse_word(output, address)
        if actual != value:
            shown = f"{actual:08X}" if actual is not None else "????????"
            print(
                f"VERIFY FAIL @{address:05X}: {shown} != {value:08X}",
                file=sys.stderr,
            )
            ok = False
    return ok


def apply(uid: str | None, mode: str) -> int:
    if mode == "patch":
        code_words = [(address, patched) for address, _orig, patched, _name in SITES]
        checksum = CHECKSUM_PATCHED
        label = "patch"
    else:
        code_words = [(address, original) for address, original, _patched, _name in SITES]
        checksum = CHECKSUM_STOCK
        label = "restore"

    expected = {address: value for address, value in code_words}
    expected[CHECKSUM_ADDR] = checksum
    expected[STATUS_ADDR] = 0

    output = execute(uid, write_commands(code_words, checksum), label)
    report(output, f"AFTER {label.upper()}")
    if not verified(output, expected):
        return 5
    print(
        "\nSUCCESS. Disconnect SWD, power-cycle the pack, then test it. "
        "Use 'restore' to return to stock."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fast stock PF1+PF3 patch; clears PF flag"
    )
    parser.add_argument(
        "mode",
        choices=("inspect", "patch", "restore"),
        nargs="?",
        default="patch",
    )
    parser.add_argument(
        "-u",
        "--uid",
        default=None,
        help="probe serial. Omit to use the attached probe",
    )
    args = parser.parse_args()

    if args.mode == "inspect":
        output = execute(args.uid, read_commands(), "inspect")
        if not connected(output):
            print("Inspect failed", file=sys.stderr)
            return 3
        report(output, "LIVE")
        return 0

    return apply(args.uid, args.mode)


if __name__ == "__main__":
    raise SystemExit(main())
