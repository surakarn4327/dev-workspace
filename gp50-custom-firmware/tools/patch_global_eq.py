"""Experimental patch: global EQ in the GP-50 V1.1.0 audio program (section c).

Writes a bare section for the emulator only. This is not a flashable file and was never run on a pedal.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import struct
from pathlib import Path

STOCK_SHA256 = "9c0b735e945fce6f9aceee8b0639cb5411486105f1e5ee78003af127aa9aef85"
LOAD_ADDRESS = 0x4000
CODE = 0xFD38  # end of the stock section
CODE_LIMIT = 0x11000  # nothing in stock refers to 0xfd38-0x13fff
HANDLER_SLOT = 0x949C  # handler of command 0x3000; zero in stock, which makes stock ignore the command
ZERO_LENGTH = 0xE6BC  # length of the start-up zero fill that ends at 0x20005ae8
ZERO_STOCK = 0x432C
RAM = 0x20005AE8  # never written by stock, see docs/audio-feasibility.md
RAM_SIZE = 0x180
HOOK = 0x20000DD8  # after the USB recording tap, before USB/Bluetooth playback is mixed in
HOOK_FLASH = 0xE6D4 + (HOOK - 0x20000000)
HOOK_STOCK = bytes.fromhex("ddf80809f8b900204a46")
FRAMES = 64
SECTIONS = 6

# RAM: +0 pending, +4 pending enable, +8 pending coefficients (120), +0x80 enable, +0x84 coefficients,
#      +0x100 filter memory (6 x 4 floats)
SOURCE = f"""
audio:
    push {{r4, r7, lr}}
    movw r4, #{RAM & 0xFFFF:#x}
    movt r4, #{RAM >> 16:#x}
    ldr r0, [r4]
    cmp r0, #0
    beq.w ready
    add.w r1, r4, #4
    add.w r2, r4, #0x80
    movs r3, #31
take:
    ldr r0, [r1], #4
    str r0, [r2], #4
    subs r3, #1
    bne take
    str r3, [r4]
ready:
    ldr.w r0, [r4, #0x80]
    add.w r2, r4, #0x100
    cmp r0, #0
    beq.w clear
    add.w r1, r4, #0x84
    movs r4, #{SECTIONS}
section:
    vldmia r1!, {{s0, s1, s2, s3, s4}}
    vldmia r2, {{s5, s6, s7, s8}}
    mov r3, r7
    movs r0, #{FRAMES}
frame:
    vldr s9, [r3]
    vldr s10, [r3, #4]
    vmul.f32 s11, s0, s9
    vmul.f32 s12, s0, s10
    vadd.f32 s11, s11, s5
    vadd.f32 s12, s12, s7
    vmul.f32 s5, s1, s9
    vmul.f32 s7, s1, s10
    vmla.f32 s5, s3, s11
    vmla.f32 s7, s3, s12
    vadd.f32 s5, s5, s6
    vadd.f32 s7, s7, s8
    vmul.f32 s6, s2, s9
    vmul.f32 s8, s2, s10
    vmla.f32 s6, s4, s11
    vmla.f32 s8, s4, s12
    vstmia r3!, {{s11, s12}}
    subs r0, #1
    bne frame
    vadd.f32 s9, s5, s6
    vadd.f32 s10, s7, s8
    vadd.f32 s9, s9, s10
    vsub.f32 s9, s9, s9
    vcmp.f32 s9, #0
    vmrs APSR_nzcv, fpscr
    beq store
    vsub.f32 s5, s0, s0
    vmov.f32 s6, s5
    vmov.f32 s7, s5
    vmov.f32 s8, s5
store:
    vstmia r2!, {{s5, s6, s7, s8}}
    subs r4, #1
    bne section
    b leave
clear:
    movs r3, #{SECTIONS * 4}
wipe:
    str r0, [r2], #4
    subs r3, #1
    bne wipe
leave:
    pop.w {{r4, r7, lr}}
    ldr.w r0, [sp, #0x908]
    cmp r0, #0
    bne.w no_playback
    mov r2, sb
    movw ip, #{(HOOK + 10 + 1) & 0xFFFF:#x}
    movt ip, #{HOOK >> 16:#x}
    bx ip
no_playback:
    movw ip, #0x0e1f
    movt ip, #0x2000
    bx ip
"""

# The handler measures the whole EQ at 24 frequencies per octave from 20 Hz to 20 kHz, with
# phi = sin^2(w/2), which becomes 4 phi (1 - phi) one octave up, and at the centre of every part,
# cos w = a1 / (1 - a2) with the signs of the message, so that narrow peaks are not missed. Runs in the main loop, not in the audio interrupt.
STEPS, OCTAVES = 24, 10
GRID = struct.pack(f"<{STEPS}f", *(math.sin(math.pi * 20 * 2 ** (n / STEPS) / 44_100) ** 2 for n in range(STEPS)))
MAX_POWER = 126.0  # +21 dB: eq_design.py allows 20, the rest is for rounding

# r0 = message: u16 command, u16 length, u32 enable, 6 x (b0 b1 b2 -a1 -a2)
# Settings it does not take are dropped but still acknowledged: the control program repeats a refused
# message for ever, which would hang it at start-up.
HANDLER = """
    push {{r4, r5, r6, lr}}
    sub sp, #{centres}
    ldrh r1, [r0, #2]
    cmp r1, #128
    bne.w answer
    ldr r1, [r0, #4]
    cmp r1, #0
    beq.w accept
    vmov.f32 s7, #1.0
    mov r6, sp
    movw r5, #{limit_low:#x}
    movt r5, #{limit_high:#x}
    vmov s15, r5
    add.w r1, r0, #8
    movs r2, #{sections}
check:
    vldmia r1!, {{s0, s1, s2, s3, s4}}
    vabs.f32 s5, s4
    vcmp.f32 s5, s7
    vmrs APSR_nzcv, fpscr
    bpl.w answer
    vsub.f32 s5, s7, s4
    vabs.f32 s6, s3
    vcmp.f32 s6, s5
    vmrs APSR_nzcv, fpscr
    bpl.w answer
    vsub.f32 s6, s5, s3
    vadd.f32 s5, s5, s5
    vdiv.f32 s6, s6, s5
    vstmia r6!, {{s6}}
    subs r2, #1
    bne check
    mov r4, sp
    movs r5, #{sections}
    movs r6, #1
start:
    vldmia r4!, {{s5}}
    mov r3, r6
octave:
    vsub.f32 s6, s7, s5
    vmul.f32 s6, s6, s5
    vadd.f32 s6, s6, s6
    vadd.f32 s6, s6, s6
    vadd.f32 s14, s5, s5
    vmov.f32 s8, s7
    add.w r1, r0, #8
    movs r2, #{sections}
measure:
    vldmia r1!, {{s0, s1, s2, s3, s4}}
    vadd.f32 s9, s0, s2
    vadd.f32 s10, s0, s1
    vadd.f32 s10, s10, s2
    vmls.f32 s10, s14, s9
    vsub.f32 s9, s0, s2
    vmul.f32 s9, s9, s9
    vmul.f32 s9, s9, s6
    vmla.f32 s9, s10, s10
    vsub.f32 s11, s7, s4
    vsub.f32 s12, s7, s3
    vsub.f32 s12, s12, s4
    vmls.f32 s12, s14, s11
    vadd.f32 s11, s7, s4
    vmul.f32 s11, s11, s11
    vmul.f32 s11, s11, s6
    vmla.f32 s11, s12, s12
    vdiv.f32 s9, s9, s11
    vmul.f32 s8, s8, s9
    subs r2, #1
    bne measure
    vcmp.f32 s8, s15
    vmrs APSR_nzcv, fpscr
    bpl.w answer
    vmov.f32 s5, s6
    subs r3, #1
    bne octave
    subs r5, #1
    bne start
    cmp r6, #1
    bne accept
    movw r4, #{grid_low:#x}
    movt r4, #{grid_high:#x}
    movs r5, #{steps}
    movs r6, #{octaves}
    b start
accept:
    movw r1, #{ram_low:#x}
    movt r1, #{ram_high:#x}
    movs r2, #0
    str r2, [r1]
    dmb sy
    adds r0, #4
    add.w r3, r1, #4
    movs r2, #31
copy:
    ldr r4, [r0], #4
    str r4, [r3], #4
    subs r2, #1
    bne copy
    dmb sy
    movs r2, #1
    str r2, [r1]
answer:
    movs r0, #0x14
    add sp, #{centres}
    pop.w {{r4, r5, r6, lr}}
    movw ip, #0x8d51
    bx ip
"""


def handler_source(grid_at: int) -> str:
    limit = int.from_bytes(struct.pack("<f", MAX_POWER), "little")
    return HANDLER.format(
        grid_low=grid_at & 0xFFFF, grid_high=grid_at >> 16, limit_low=limit & 0xFFFF, limit_high=limit >> 16,
        ram_low=RAM & 0xFFFF, ram_high=RAM >> 16, sections=SECTIONS, steps=STEPS, octaves=OCTAVES,
        centres=4 * SECTIONS,
    )  # fmt: skip


def assemble(source: str, address: int) -> bytes:
    from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks

    # Keystone silently wraps cbz/cbnz targets that are out of range, so the sources above avoid them.
    if "cbz" in source or "cbnz" in source:
        raise ValueError("use cmp and beq.w/bne.w instead of cbz/cbnz")
    code, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(source, address)
    return bytes(code)


def patch(section: bytes) -> bytes:
    if hashlib.sha256(section).hexdigest() != STOCK_SHA256:
        raise ValueError("not the GP-50 V1.1.0 audio program")
    out = bytearray(section)

    def put(address: int, expected: bytes, new: bytes) -> None:
        offset = address - LOAD_ADDRESS
        if out[offset : offset + len(expected)] != expected or len(new) != len(expected):
            raise ValueError(f"unexpected contents at {address:#x}")
        out[offset : offset + len(new)] = new

    audio = assemble(SOURCE, CODE)
    audio += bytes(-len(audio) % 4)
    audio += GRID
    handler_at = CODE + len(audio)
    handler = assemble(handler_source(handler_at - len(GRID)), handler_at)
    handler += bytes(-len(handler) % 4)
    if handler_at + len(handler) > CODE_LIMIT or len(section) != CODE - LOAD_ADDRESS:
        raise ValueError("the added code does not fit")
    call = assemble(f"movw ip, #{(CODE | 1) & 0xFFFF:#x}\nmovt ip, #{CODE >> 16:#x}\nbx ip", HOOK)
    put(HOOK_FLASH, HOOK_STOCK, call)
    put(HANDLER_SLOT, bytes(4), (handler_at | 1).to_bytes(4, "little"))
    put(ZERO_LENGTH, ZERO_STOCK.to_bytes(4, "little"), (ZERO_STOCK + RAM_SIZE).to_bytes(4, "little"))
    return bytes(out) + audio + handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("section", type=Path, help="stock section_c.bin from htfw.py extract")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stock = args.section.read_bytes()
    result = patch(stock)
    args.output.write_bytes(result)
    print(f"added {len(result) - len(stock)} bytes, {CODE_LIMIT - LOAD_ADDRESS - len(result)} left before {CODE_LIMIT:#x}")


if __name__ == "__main__":
    main()
