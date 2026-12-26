"""EXPERIMENT: make the BPM global, and remember it across power cycles, in the official GP-50 V1.1.0 main app (section b).

Usage: python tools/patch_global_tempo.py <section_b.bin> <patched_section_b.bin>

Writes a bare section for the simulator only. It does not build a flashable file.
How it works: docs/global-tempo.md
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

LOAD_ADDRESS = 0x10000
STOCK_SHA256 = "f162db977ff009a20b8e1729a9d41451bf9ca9113060f37d8e7285b1c5c36575"

LOAD_PRESET = 0x43FA6  # load_preset(id, destination); destination is the active preset at these calls
CALL_SITES = (0x44EC4, 0x450AE, 0x4512E)  # power-on, and the two preset-change functions
BLOCK = 0x4506A  # assert report of DataPresetIDSet, only reached with an invalid preset id
BLOCK_END = 0x4508E
STUB = BLOCK + 2
SETTER = 0x45210  # set_bpm(value), callers have already checked 40..260
SETTER_END = 0x45228
NOP16 = bytes.fromhex("9200")


def jal(source: int, target: int) -> bytes:
    return (0x49000000 | (((target - source) >> 1) & 0xFFFFFF)).to_bytes(4, "big")


def block_code() -> bytes:
    code = bytes.fromhex(
        "dd9e"  # ret5 $lp                  invalid preset id: ignore it
        "fc00"  # push25 $r6,#0             stub: load, then apply the saved BPM
    )
    code += jal(BLOCK + len(code), LOAD_PRESET)
    code += bytes.fromhex(
        "3c03f7fa"  # lhi.gp $r0,[-4108]        global BPM in the settings block
        "50f07fd8"  # addi $r15,$r0,#-40
        "5cf780dd"  # slti $r15,$r15,#0xdd      40..260 only; 0xffff means never set
        "e806"  # beqzs8 +12
        "3e07f06b"  # sbi.gp $r0,[-3989]        BPM of the active preset, low byte
        "9208"  # srli45 $r0,#8
        "3e07f06c"  # sbi.gp $r0,[-3988]        high byte
        "fc80"  # pop25 $r6,#0              restore and return
    )
    padding = BLOCK_END - BLOCK - len(code)
    assert padding >= 0 and padding % 2 == 0
    return code + NOP16 * (padding // 2)


def setter_code() -> bytes:
    code = bytes.fromhex(
        "3e07f06b"  # sbi.gp $r0,[-3989]        BPM of the active preset, low byte
        "3c0bf7fa"  # shi.gp $r0,[-4108]        global BPM in the settings block
        "9208"  # srli45 $r0,#8
        "3e07f06c"  # sbi.gp $r0,[-3988]        high byte
        "44000101"  # movi $r0,#0x101
        "3c0bf959"  # shi.gp $r0,[-3406]        settings need saving + preset edited (as stock)
        "dd9e"  # ret5 $lp
    )
    assert len(code) == SETTER_END - SETTER
    return code


def patch(section: bytes) -> bytes:
    if hashlib.sha256(section).hexdigest() != STOCK_SHA256:
        raise ValueError("not section b of the official GP-50 V1.1.0 firmware")
    out = bytearray(section)
    for site in CALL_SITES:
        offset = site - LOAD_ADDRESS
        if out[offset : offset + 4] != jal(site, LOAD_PRESET):
            raise ValueError(f"unexpected code at {site:#x}")
        out[offset : offset + 4] = jal(site, STUB)
    out[BLOCK - LOAD_ADDRESS : BLOCK_END - LOAD_ADDRESS] = block_code()
    out[SETTER - LOAD_ADDRESS : SETTER_END - LOAD_ADDRESS] = setter_code()
    return bytes(out)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    stock = Path(argv[1]).read_bytes()
    patched = patch(stock)
    Path(argv[2]).write_bytes(patched)
    print(f"changed {sum(a != b for a, b in zip(stock, patched))} bytes, size unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
