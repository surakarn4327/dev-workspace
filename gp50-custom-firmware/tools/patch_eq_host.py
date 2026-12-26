"""Experimental patch: app commands and storage for the global EQ in the GP-50 V1.1.0 control program (section b).

Needs the Andes toolchain (docs/toolchain.md). Accepts the stock section or the one from patch_global_tempo.py.
Writes a bare section for the simulator only. This is not a flashable file and was never run on a pedal.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from patch_global_tempo import LOAD_ADDRESS, STOCK_SHA256, jal

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "toolchain" / "v3s" / "nds32le-elf-mculib-v3s" / "bin"
CYGWIN = ROOT / "toolchain" / "cygwin" / "cygwin" / "bin"
WITH_TEMPO_SHA256 = "bff27f8fabe7c4d74c12ed5e1f47d159cfb8b1e97e38aadbd728fa8bf27a6c42"
CODE = 0x16C6C0  # end of the stock section
CODE_LIMIT = 0x176000  # stock storage starts here
DISPATCH_CALL, DISPATCH = 0x4351E, 0x429A0
START_CALL, WAIT_AUDIO = 0x4688C, 0x467A2


def build() -> tuple[bytes, dict[str, int]]:
    env = {**os.environ, "PATH": f"{CYGWIN}{os.pathsep}{os.environ['PATH']}"}

    def tool(name: str, *args: str) -> str:
        command = [str(TOOLS / f"nds32le-elf-{name}.exe"), *args]
        return subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, check=True).stdout

    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "eq.c").write_bytes((ROOT / "tools" / "eq_host.c").read_bytes())
        # Two steps: this gcc package cannot start its own assembler.
        tool("gcc", "-Os", "-Wall", "-Werror", "-ffreestanding", "-fno-builtin", "-S", "eq.c", "-o", "eq.s")
        tool("as", "-mno-all-relax", "eq.s", "-o", "eq.o")
        script = "SECTIONS { . = %#x; .text : { *(.text*) *(.rodata*) } .data : { *(.data*) *(.bss*) *(COMMON) } }"
        Path(folder, "eq.ld").write_text(script % CODE)
        tool("ld", "--no-relax", "-T", "eq.ld", f"--defsym=stock_dispatch={DISPATCH:#x}", "-e", "0", "eq.o", "-o", "eq.elf")
        symbols = {line.split()[-1]: int(line.split()[0], 16) for line in tool("nm", "eq.elf").splitlines()}
        if any(int(line.split()[2], 16) for line in tool("objdump", "-h", "eq.elf").splitlines() if " .data" in line):
            raise ValueError("the added code must not have global data")
        tool("objcopy", "-O", "binary", "-j", ".text", "eq.elf", "eq.bin")
        return Path(folder, "eq.bin").read_bytes(), symbols


def patch(section: bytes) -> bytes:
    if hashlib.sha256(section).hexdigest() not in (STOCK_SHA256, WITH_TEMPO_SHA256):
        raise ValueError("not the GP-50 V1.1.0 control program")
    out = bytearray(section)
    code, symbols = build()
    code += bytes(-len(code) % 64)
    if LOAD_ADDRESS + len(section) != CODE or CODE + len(code) > CODE_LIMIT:
        raise ValueError("the added code does not fit")
    for site, stock, name in ((DISPATCH_CALL, DISPATCH, "eq_dispatch"), (START_CALL, WAIT_AUDIO, "eq_start")):
        offset = site - LOAD_ADDRESS
        if out[offset : offset + 4] != jal(site, stock):
            raise ValueError(f"unexpected code at {site:#x}")
        out[offset : offset + 4] = jal(site, symbols[name])
    return bytes(out) + code


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("section", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    before = args.section.read_bytes()
    after = patch(before)
    args.output.write_bytes(after)
    print(f"added {len(after) - len(before)} bytes")


if __name__ == "__main__":
    main()
