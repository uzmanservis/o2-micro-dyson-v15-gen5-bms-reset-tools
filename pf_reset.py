#!/usr/bin/env python3
"""
Kayıtlı PF bayrağını ve RAM kopyasını temizler, sonra denetleyiciyi resetler.

Hazırlayan: @dysonuzmanservis

Bu araç program kodunu değiştirmez. PF1 (hücre düşük voltaj) ve PF3
(hücre dengesizliği) korumaları yerinde kalır. Yalnızca daha önce
yazılmış kalıcı arıza kaydı silinir.

UYARI: Silinen kayıt bir arıza kilididir. Şişmiş, sızdıran, delinmiş,
aşırı ısınmış veya elektrolit kokan bir pakette kullanmayın. Fiziksel
arıza duruyorsa koruma yeniden devreye girer. Ayrıntı README.md içindedir.

Komutlar:
  python3 pf_reset.py                         # V15, pyOCD, takılı prob
  python3 pf_reset.py -u SERIAL
  python3 pf_reset.py --probe atmel-ice
  python3 pf_reset.py inspect --probe atmel-ice
  python3 pf_reset_gen5.py                    # Gen5 10S, latch 0x20000030
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable

ATMEL_ICE_VID = 0x03EB
ATMEL_ICE_PID = 0x2141
SESSION_TIMEOUT_S = 40
STATUS_ADDR = 0x00017E00
PLATFORM_ADDR = 0x00017E14
CHECKSUM_ADDR = 0x00017DFC
V15_PF1 = 0x00010B08
GEN5_PF1 = 0x00010B70
MIRROR_V15 = 0x20000028
MIRROR_GEN5 = 0x20000030
SWD_FREQS = (2000, 5000, 10000)


def family_mirror(family: str) -> int:
    return MIRROR_GEN5 if family == "gen5" else MIRROR_V15


def cleared_words(family: str) -> tuple[tuple[int, str], ...]:
    mirror = family_mirror(family)
    return (
        (STATUS_ADDR, "pf flag"),
        (mirror + 0x08, "ram+08"),
        (mirror + 0x0C, "ram+0c"),
        (mirror + 0x20, "ram+20"),
    )


_ATMEL_ICE_NAME = re.compile(r"atmel[\s_-]*ice", re.I)
_PROBE_UID = re.compile(r"\b(J\d{6,}|[0-9A-Fa-f]{8,})\b")
_JLINK_WORD = re.compile(r"(?i)(?:0x)?([0-9a-f]{8})\s*=\s*(?:0x)?([0-9a-f]{8})")
_FAILURE_HINT = ("Error", "ERROR", "Cannot", "TIMEOUT", "No module", "unable to find", "No J-Link", "Could not")

JLINK_UNDER_RESET_SCRIPT = """\
int ConfigTargetSettings(void) {
  JTAG_ResetPin = 0;
  return 0;
}

int SetupTarget(void) {
  JTAG_ResetPin = 1;
  JLINK_SYS_Report("nRESET released after connect");
  return 0;
}
"""


class Probe:
    def __init__(self, description: str, run: Callable[[list[str], int, bool], str]) -> None:
        self.description = description
        self._run = run

    def run(self, commands: list[str], frequency: int, under_reset: bool) -> str:
        return self._run(commands, frequency, under_reset)


def run_captured(command: list[str], timeout: int = SESSION_TIMEOUT_S) -> str:
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return (process.stdout or "") + (process.stderr or "")
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        return f"{stdout}{stderr}\nTIMEOUT\n"
    except OSError as exc:
        return f"ERROR: {exc}\n"


def command_succeeds(command: list[str], timeout: int = 20) -> bool:
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return process.returncode == 0


def pyocd_available() -> bool:
    return command_succeeds([sys.executable, "-m", "pyocd", "--version"])


def find_openocd() -> str | None:
    return shutil.which("openocd")


def find_jlink() -> str | None:
    on_path = shutil.which("JLinkExe") or shutil.which("JLink.exe")
    if on_path:
        return on_path
    patterns = [
        "/Applications/SEGGER/JLink*/JLinkExe",
        "/opt/SEGGER/JLink/JLinkExe",
        "/usr/local/bin/JLinkExe",
    ]
    if os.name == "nt":
        for root in (
            os.environ.get("ProgramFiles", ""),
            os.environ.get("ProgramFiles(x86)", ""),
        ):
            if root:
                patterns.append(os.path.join(root, "SEGGER", "JLink*", "JLink.exe"))
    found = [path for pattern in patterns for path in glob.glob(pattern) if os.path.isfile(path)]
    return sorted(found, reverse=True)[0] if found else None


def connected(output: str) -> bool:
    lowered = output.lower()
    if any(
        marker in lowered
        for marker in (
            "error while initing",
            "cannot connect to target",
            "could not connect",
            "no j-link device found",
            "unable to find a matching cmsis-dap",
            "error: open failed",
            "could not be halted",
            "no module named pyocd",
            "\ntimeout\n",
        )
    ):
        return False
    return any(
        marker in output
        for marker in (
            "Successfully halted",
            "halted due to debug-request",
            "identified.",
            "CPUID register",
        )
    )


def failure_hint(output: str) -> str:
    for line in output.splitlines():
        text = line.strip()
        if text and any(token in text for token in _FAILURE_HINT):
            return text[:200]
    return "not halted"


def execute(probe: Probe, commands: list[str], label: str) -> str:
    last = ""
    for under_reset in (False, True):
        for frequency in SWD_FREQS:
            for attempt in range(1, 6):
                print(
                    f"==== {label} {probe.description} f={frequency} "
                    f"under_reset={under_reset} #{attempt} ===="
                )
                last = probe.run(commands, frequency, under_reset)
                if connected(last):
                    return last
                print(failure_hint(last))
                time.sleep(0.4)
    return last


def parse_word(output: str, address: int) -> int | None:
    matches = re.findall(
        rf"{address:08x}:\s+([0-9a-fA-F]{{8}})",
        output,
        flags=re.I,
    )
    return int(matches[-1], 16) if matches else None


def report(output: str, heading: str, family: str) -> None:
    print(f"\n{heading}  ({family})")
    platform = parse_word(output, PLATFORM_ADDR)
    checksum = parse_word(output, CHECKSUM_ADDR)
    shown_p = str(platform) if platform is not None else "????????"
    shown_c = f"{checksum:08X}" if checksum is not None else "????????"
    print(f"  platform {PLATFORM_ADDR:08X}: {shown_p}")
    print(f"  checksum {CHECKSUM_ADDR:08X}: {shown_c}")
    for address, name in cleared_words(family):
        value = parse_word(output, address)
        shown = f"{value:08X}" if value is not None else "????????"
        print(f"  {name:8} {address:08X}: {shown}")


def detect_family(output: str) -> str | None:
    platform = parse_word(output, PLATFORM_ADDR)
    if platform and platform // 1000 == 21700:
        return "v15"
    if platform and platform // 1000 == 18650:
        return "gen5"
    v15 = parse_word(output, V15_PF1)
    gen5 = parse_word(output, GEN5_PF1)
    if v15 in (0xBDFE2001, 0xBDFE2000):
        return "v15"
    if gen5 in (0xBDFE2001, 0xBDFE2000):
        return "gen5"
    return None


def identity_commands() -> list[str]:
    return [
        "halt",
        f"read32 0x{PLATFORM_ADDR:08X}",
        f"read32 0x{CHECKSUM_ADDR:08X}",
        f"read32 0x{V15_PF1:08X}",
        f"read32 0x{GEN5_PF1:08X}",
        f"read32 0x{STATUS_ADDR:08X}",
    ]


def read_commands(family: str) -> list[str]:
    mirror = family_mirror(family)
    commands = identity_commands()
    commands.extend(f"read32 0x{address:08X}" for address, _name in cleared_words(family))
    commands.extend(
        [
            f"read8 0x{mirror:08X}",
            f"read8 0x{mirror + 1:08X}",
        ]
    )
    return commands


def reset_commands(family: str) -> list[str]:
    mirror = family_mirror(family)
    commands = [
        "halt",
        f"write32 0x{STATUS_ADDR:08X} 0",
        f"write8 0x{mirror:08X} 0",
        f"write8 0x{mirror + 1:08X} 0",
        f"write32 0x{mirror + 0x08:08X} 0",
        f"write32 0x{mirror + 0x0C:08X} 0",
        f"write32 0x{mirror + 0x20:08X} 0",
    ]
    commands.extend(identity_commands()[1:])
    commands.extend(f"read32 0x{address:08X}" for address, _name in cleared_words(family))
    commands.append("reset")
    return commands


def verified(output: str, family: str) -> bool:
    if not connected(output):
        print("Oturum kurulamadı", file=sys.stderr)
        return False
    ok = True
    for address, name in cleared_words(family):
        actual = parse_word(output, address)
        if actual != 0:
            shown = f"{actual:08X}" if actual is not None else "????????"
            print(f"DOĞRULAMA HATASI {name} @{address:08X}: {shown}", file=sys.stderr)
            ok = False
    return ok


def refuse_wrong_family(wanted: str, output: str) -> int | None:
    found = detect_family(output)
    if found is None or found == wanted:
        return None
    other = "pf_reset_gen5.py" if wanted == "v15" else "pf_reset.py"
    print(
        f"Bu paket {found.upper()}. Bu araç {wanted.upper()} içindir. {other} kullanın.",
        file=sys.stderr,
    )
    return 4


def run_pyocd(uid: str | None, frequency: int, commands: list[str], under_reset: bool) -> str:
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
    return run_captured(command)


def parse_atmel_ice(text: str) -> list[tuple[str, str]]:
    lines = text.splitlines()
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for index, line in enumerate(lines):
        if not _ATMEL_ICE_NAME.search(line):
            continue
        window = "\n".join(lines[index:index + 4])
        match = _PROBE_UID.search(window)
        if match is None or match.group(1) in seen:
            continue
        seen.add(match.group(1))
        found.append((line.strip(), match.group(1)))
    return found


def discover_atmel_ice() -> tuple[str, str]:
    listing = run_captured([sys.executable, "-m", "pyocd", "list"], timeout=20)
    probes = parse_atmel_ice(listing)
    if len(probes) == 1:
        return probes[0][1], probes[0][0]
    if len(probes) > 1:
        details = "\n".join(f"  {serial}  {desc}" for desc, serial in probes)
        raise SystemExit(f"Birden fazla Atmel-ICE var. -u UID verin.\n{details}")
    raise LookupError(listing)


def _tcl_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _split_command(command: str) -> tuple[str, int, int | None]:
    parts = command.split()
    op = parts[0].lower()
    if op in {"halt", "reset"}:
        return op, 0, None
    address = int(parts[1], 0)
    value = int(parts[2], 0) if len(parts) > 2 else None
    return op, address, value


def normalize_jlink_output(output: str) -> str:
    lines = [
        f"{int(address, 16):08x}: {int(value, 16):08X}"
        for address, value in _JLINK_WORD.findall(output)
    ]
    if not lines:
        return output
    return output + "\n" + "\n".join(lines) + "\n"


def openocd_lines(commands: list[str]) -> list[str]:
    lines = []
    for command in commands:
        op, address, value = _split_command(command)
        if op == "halt":
            lines.append("halt")
        elif op == "reset":
            lines.append("reset run")
        elif op == "read32":
            lines.append(f"mdw 0x{address:08X} 1")
        elif op == "write32":
            lines.append(f"mww 0x{address:08X} 0x{value:08X}")
        elif op == "read8":
            lines.append(f"mdb 0x{address:08X} 1")
        elif op == "write8":
            lines.append(f"mwb 0x{address:08X} 0x{value:02X}")
        else:
            raise ValueError(f"desteklenmeyen komut: {command}")
    return lines


def run_openocd(
    executable: str,
    driver: str,
    serial: str | None,
    vid_pid: tuple[int, int] | None,
    commands: list[str],
    frequency: int,
    under_reset: bool,
) -> str:
    speed_khz = max(frequency // 1000, 5)
    lines = [
        "telnet_port disabled",
        "gdb_port disabled",
        "tcl_port disabled",
        f"adapter driver {driver}",
    ]
    if driver == "cmsis-dap":
        lines.append("cmsis_dap_backend auto")
        if vid_pid is not None:
            vid, pid = vid_pid
            lines.append(f"cmsis_dap_vid_pid 0x{vid:04x} 0x{pid:04x}")
    if serial:
        lines.append(f"adapter serial {_tcl_quote(serial)}")
    lines.extend(
        [
            "transport select swd",
            f"adapter speed {speed_khz}",
            "reset_config srst_only srst_nogate connect_assert_srst"
            if under_reset
            else "reset_config none",
            "swd newdap bms cpu -irlen 4",
            "dap create bms.dap -chain-position bms.cpu",
            "target create bms.cpu cortex_m -dap bms.dap",
            "init",
            *openocd_lines(commands),
            "shutdown",
        ]
    )
    with tempfile.TemporaryDirectory(prefix="pf-reset-") as directory:
        script_path = os.path.join(directory, "session.cfg")
        with open(script_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        return run_captured([executable, "-f", script_path])


def jlink_lines(commands: list[str]) -> list[str]:
    lines = []
    for command in commands:
        op, address, value = _split_command(command)
        if op == "halt":
            lines.append("halt")
        elif op == "reset":
            lines.append("r")
        elif op == "read32":
            lines.append(f"mem32 0x{address:08X} 1")
        elif op == "write32":
            lines.append(f"w4 0x{address:08X} 0x{value:08X}")
        elif op == "read8":
            lines.append(f"mem8 0x{address:08X} 1")
        elif op == "write8":
            lines.append(f"w1 0x{address:08X} 0x{value:02X}")
        else:
            raise ValueError(f"desteklenmeyen komut: {command}")
    return lines


def run_jlink(
    executable: str,
    serial: str | None,
    device: str,
    commands: list[str],
    frequency: int,
    under_reset: bool,
) -> str:
    speed_khz = max(frequency // 1000, 5)
    script_lines = []
    if serial:
        script_lines.append(f"SelectEmuBySN {serial}")
    script_lines.extend(
        [
            f"device {device}",
            "si SWD",
            f"speed {speed_khz}",
            "connect",
            *jlink_lines(commands),
            "exit",
        ]
    )
    with tempfile.TemporaryDirectory(prefix="pf-reset-") as directory:
        command_path = os.path.join(directory, "cmds.jlink")
        with open(command_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(script_lines) + "\n")
        invocation = [
            executable,
            "-NoGui",
            "1",
            "-ExitOnError",
            "1",
            "-device",
            device,
            "-if",
            "SWD",
            "-speed",
            str(speed_khz),
            "-CommandFile",
            command_path,
        ]
        if under_reset:
            script_path = os.path.join(directory, "under_reset.JLinkScript")
            with open(script_path, "w", encoding="utf-8") as handle:
                handle.write(JLINK_UNDER_RESET_SCRIPT)
            invocation.extend(["-JLinkScriptFile", script_path])
        return normalize_jlink_output(run_captured(invocation))


def _require_serial(serial: str | None) -> None:
    if serial is not None and not re.fullmatch(r"[A-Za-z0-9_-]+", serial):
        raise SystemExit(f"Prob seri numarası desteklenmeyen karakter içeriyor: {serial}")


def build_pyocd(uid: str | None) -> Probe:
    if not pyocd_available():
        raise SystemExit(
            "Bu Python için pyOCD kurulu değil. "
            "pyocd kurun ya da --probe jlink / --probe atmel-ice kullanın."
        )
    _require_serial(uid)
    shown = f" uid={uid}" if uid else ""
    return Probe(
        f"pyOCD{shown}",
        lambda commands, frequency, under_reset: run_pyocd(uid, frequency, commands, under_reset),
    )


def build_jlink(uid: str | None, device: str) -> Probe:
    _require_serial(uid)
    executable = find_jlink()
    if executable:
        shown = f" serial={uid}" if uid else ""
        return Probe(
            f"SEGGER J-Link Commander{shown}",
            lambda commands, frequency, under_reset: run_jlink(
                executable, uid, device, commands, frequency, under_reset
            ),
        )
    openocd = find_openocd()
    if openocd:
        shown = f" serial={uid}" if uid else ""
        return Probe(
            f"SEGGER J-Link via OpenOCD{shown}",
            lambda commands, frequency, under_reset: run_openocd(
                openocd, "jlink", uid, None, commands, frequency, under_reset
            ),
        )
    raise SystemExit("SEGGER J-Link aracı yok. J-Link Commander (JLinkExe) ya da OpenOCD kurun.")


def build_atmel_ice(uid: str | None) -> Probe:
    _require_serial(uid)
    if pyocd_available() and uid is None:
        try:
            serial, _detail = discover_atmel_ice()
        except LookupError:
            serial = None
        else:
            return Probe(
                f"Atmel-ICE via pyOCD uid={serial}",
                lambda commands, frequency, under_reset, chosen=serial: run_pyocd(
                    chosen, frequency, commands, under_reset
                ),
            )
    if pyocd_available() and uid is not None:
        return Probe(
            f"Atmel-ICE via pyOCD uid={uid}",
            lambda commands, frequency, under_reset, chosen=uid: run_pyocd(
                chosen, frequency, commands, under_reset
            ),
        )
    openocd = find_openocd()
    if openocd:
        shown = f" uid={uid}" if uid else ""
        return Probe(
            f"Atmel-ICE via OpenOCD{shown}",
            lambda commands, frequency, under_reset: run_openocd(
                openocd,
                "cmsis-dap",
                uid,
                (ATMEL_ICE_VID, ATMEL_ICE_PID),
                commands,
                frequency,
                under_reset,
            ),
        )
    if not pyocd_available():
        raise SystemExit("Atmel-ICE için pyOCD ya da OpenOCD gerekir.")
    raise SystemExit("Atmel-ICE bulunamadı. Probu takın ya da -u UID verin.")


def build_probe(probe: str, uid: str | None, device: str) -> Probe:
    if probe == "pyocd":
        return build_pyocd(uid)
    if probe == "jlink":
        return build_jlink(uid, device)
    if probe == "atmel-ice":
        return build_atmel_ice(uid)
    raise SystemExit(f"Bilinmeyen prob: {probe}")


def warn() -> None:
    print("Hazırlayan: @dysonuzmanservis")
    print(
        "UYARI: Yalnızca kayıtlı PF bayrağı silinir. Hücre koruması kapanmaz. "
        "Şişmiş, sızdıran, delinmiş veya aşırı ısınmış pakette kullanmayın."
    )


def main(default_family: str = "v15") -> int:
    parser = argparse.ArgumentParser(
        description="Kayıtlı PF bayrağını temizler ve denetleyiciyi resetler. Hazırlayan: @dysonuzmanservis"
    )
    parser.add_argument(
        "mode",
        choices=("inspect", "reset"),
        nargs="?",
        default="reset",
    )
    parser.add_argument(
        "--probe",
        choices=("pyocd", "jlink", "atmel-ice"),
        default="pyocd",
        help="pyocd, jlink ve atmel-ice takılı probu kabul eder; -u ile seri numarası seçilir",
    )
    parser.add_argument(
        "-u",
        "--uid",
        default=None,
        help="prob seri numarası. Verilmezse takılı prob kullanılır",
    )
    parser.add_argument(
        "--device",
        default="Cortex-M0",
        help="J-Link Commander aygıt adı (yalnızca Commander yolu)",
    )
    parser.add_argument(
        "--family",
        choices=("v15", "gen5"),
        default=default_family,
        help="v15=7S latch 0x20000028, gen5=10S latch 0x20000030",
    )
    args = parser.parse_args()
    family = args.family
    warn()
    print(f"Aile: {family.upper()}")
    probe = build_probe(args.probe, args.uid, args.device)
    print(f"Prob: {probe.description}")

    ident = execute(probe, identity_commands(), "identify")
    if not connected(ident):
        print(ident[-4000:], file=sys.stderr)
        print("Paket tanınamadı", file=sys.stderr)
        return 3
    refused = refuse_wrong_family(family, ident)
    if refused is not None:
        report(ident, "CANLI", family)
        return refused

    if args.mode == "inspect":
        output = execute(probe, read_commands(family), "inspect")
        if not connected(output):
            print(output[-4000:], file=sys.stderr)
            print("Okuma başarısız", file=sys.stderr)
            return 3
        report(output, "CANLI", family)
        return 0

    output = execute(probe, reset_commands(family), "reset")
    report(output, "RESET SONRASI", family)
    if not verified(output, family):
        print(output[-4000:], file=sys.stderr)
        return 5
    print(
        f"\nTAMAM ({probe.description}, {family.upper()}). SWD kablosunu çıkarın, "
        "paketi güç döngüsüne alın ve yeniden deneyin. "
        "Fiziksel arıza sürüyorsa koruma yine devreye girer."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main("v15"))

