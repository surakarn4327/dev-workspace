"""Experimental patch: delay/reverb tails across preset changes, and a shorter gap (GP-50 V1.1.0, section c).

Stock fades everything out, reloads all modules and fades in. With this patch:
0. The last sound is replayed over the gap: the old preset plays on while the best place to continue from is
   found (26-60 ms back), then the output becomes its own past until the new preset is audible.
1. The dry signal is ramped to zero in one block where it enters DLY/RVB, so the echoes are not touched.
2. The other modules are reloaded at once. The old DLY and RVB keep running on silence with the old
   settings; what they produce goes into a ring buffer, and from there to the output.
3. The new preset starts without DLY/RVB while the rest of the tail is computed ahead of time.
4. The new DLY and RVB are loaded and blended in over one block. The buffer plays on until it is empty.

Accepts the stock section or the one from patch_global_eq.py. Writes a bare section for the emulator only.
The bare section is not a flashable file; tools/build_firmware.py --tails makes one.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path

import patch_global_eq as eq

RAM_CODE = 0xE6D4  # flash copy of the code that runs at 0x20000000
CODE_LIMIT = eq.CODE_LIMIT  # the model catalogue starts at 0x14000
RAM = eq.RAM + eq.RAM_SIZE
RAM_SIZE = 0x2AC
RING = 0x290D7580  # never written by stock, see docs/audio-feasibility.md
BLOCKS = 578  # of 64 stereo 16-bit frames: 0.84 s
FADE_BLOCKS = 160  # the last 0.23 s of the buffer fade out
AHEAD = 3  # most tail blocks computed per audio block
BUDGET = 140_000  # stop computing ahead when this much of the block's 262,244 cycles is used
SCALE = 9300.0  # chain level to 16 bit; full scale is about 3.52
PROCESS, SELECT, INITIALISE, LOOPER, CHANGE = 0x53D1, 0x662D, 0x6585, 0x82A1, 0x20000EBD
SETTINGS = 0x20001BF4  # +4 volume, +8 bpm, +0x188 enabled, +0x18c order, +0x1a0 parameters, +0x2e1 pending change
CHAIN = 0x20001BBC  # +0x14 input gain, +0x18 output gain, +0x28 their target, +0x2d chain on

# State, zeroed at start-up by the extended stock zero fill.
FADE = 0  # 0 none, 1 dry signal fades in the next block, 2 chain stopped, others may be reloaded
TAIL = 1  # 0 DLY/RVB belong to the chain, 1 they compute the old tail, 2 done, wait for reload, 3 blend in
GATED = 2
MEMORY = 3  # 0 ring memory not tested yet, 1 usable, 2 not there: change presets like stock
COMPUTED = 4  # blocks computed but not played
VALID = 8  # blocks in the ring not played, may include an earlier tail
READ = 0xC
LEFT = 0x10  # blocks still to compute
GAIN = 0x14
TEMPO = 0x18
MODULES = 0x1C  # two entries in chain order: module, enabled, 8 parameters
ENTRY = 40
ARGUMENTS = 0x6C
SCRATCH = 0x90
FILL = 0x290  # 0 off, 1 crossfade into the replayed sound, 2 replaying, 3 crossfade into the new preset
POSITION = 0x294  # frame in the history to write next
LAG = 0x298  # frames between the output and what it replays
LEAVE = 0x29C  # frames of the last crossfade still to come
WAITED = 0x2A0  # blocks replayed
CHAIN_POWER = 0x2A4  # of the chain's own output in this block
FILL_POWER = 0x2A8  # of the replayed sound in the block before

HISTORY = RING + BLOCKS * 256  # the last 4,096 frames of output, 93 ms
HISTORY_FRAMES = 4096
DECIMATED = HISTORY + HISTORY_FRAMES * 4  # 768 samples, mono, one per 4 frames: the last 70 ms
LEAVE_FRAMES = 192  # 4.4 ms
ENOUGH = 0.25  # the new preset takes over when its power reaches this share of the replayed sound's
LONGEST_FILL = 48  # blocks, 70 ms: then fade out whatever happens
LOADED_STEP = 4  # once the new preset runs, time counts this much faster: at most 12 blocks, 17 ms, if it is silent
MINIMUM_LAG, MAXIMUM_LAG, TEMPLATE = 287, 656, 112  # decimated samples

RING_LAST = DECIMATED + 0x800 - 4
PROBE_STEP = 0x4000


def address(register: str, value: int) -> str:
    return f"movw {register}, #{value & 0xFFFF:#x}\nmovt {register}, #{value >> 16:#x}\n"


def float_bits(value: float) -> int:
    return int.from_bytes(struct.pack("<f", value), "little")


SINE = (0.0727, -0.6433, 1.5706)  # sin(pi/2 * x) = x * (((a * x^2) + b) * x^2 + c), 0 to 1


def quarter_sine(register: str) -> str:
    """Replace x by sin(pi/2 * x), so the last crossfade keeps its power and has no steep ends."""
    return f"""
    vmul.f32 s12, {register}, {register}
    vmov.f32 s1, s14
    vmla.f32 s1, s12, s13
    vmul.f32 s1, s1, s12
    vadd.f32 s1, s1, s15
    vmul.f32 {register}, {register}, s1
"""


PROCESS_CODE = f"""
    sub.w r2, r0, #7
    cmp r2, #1
    bhi.w pass
    push {{r4, r5, r6, lr}}
    {address("r4", RAM)}
    mov r5, r0
    mov r6, r1
    ldrb r2, [r4, #{FADE}]
    cmp r2, #1
    bne ungated
    ldrb r2, [r4, #{GATED}]
    cmp r2, #0
    bne ungated
    movs r2, #1
    strb r2, [r4, #{GATED}]
    ldr r3, [r6]
    movs r2, #64
    vmov.f32 s0, #1.0
    vmov.f32 s1, #0.125
    vmul.f32 s1, s1, s1
    vmov.f32 s4, #3.0
gate:
    vsub.f32 s0, s0, s1
    vldmia r3, {{s2, s3}}
    vsub.f32 s5, s4, s0
    vsub.f32 s5, s5, s0
    vmul.f32 s5, s5, s0
    vmul.f32 s5, s5, s0  // smooth ramp u*u*(3 - 2u), without the corners of a straight one
    vmul.f32 s2, s2, s5
    vmul.f32 s3, s3, s5
    vstmia r3!, {{s2, s3}}
    subs r2, #1
    bne gate
ungated:
    ldrb r2, [r4, #{TAIL}]
    cmp r2, #0
    beq.w own
    cmp r2, #3
    beq.w blend
    movs r0, #0
    pop {{r4, r5, r6, pc}}
own:
    mov r0, r5
    mov r1, r6
    pop.w {{r4, r5, r6, lr}}
pass:
    {address("ip", PROCESS)}
    bx ip
blend:
    ldr r3, [r6]
    add.w r1, r4, #{SCRATCH}
    movs r2, #128
keep:
    ldr r0, [r3], #4
    str r0, [r1], #4
    subs r2, #1
    bne keep
    mov r0, r5
    mov r1, r6
    {address("ip", PROCESS)}
    blx ip
    ldr r3, [r6]
    add.w r1, r4, #{SCRATCH}
    movs r2, #64
    vmov.f32 s1, #0.125
    vmul.f32 s1, s1, s1
    vsub.f32 s0, s1, s1
    vmov.f32 s6, #3.0
mix:
    vadd.f32 s0, s0, s1
    vldmia r1!, {{s2, s3}}
    vldmia r3, {{s4, s5}}
    vsub.f32 s4, s4, s2
    vsub.f32 s5, s5, s3
    vsub.f32 s7, s6, s0
    vsub.f32 s7, s7, s0
    vmul.f32 s7, s7, s0
    vmul.f32 s7, s7, s0
    vmla.f32 s2, s4, s7
    vmla.f32 s3, s5, s7
    vstmia r3!, {{s2, s3}}
    subs r2, #1
    bne mix
    movs r0, #0
    pop {{r4, r5, r6, pc}}
"""


def skip_code(target: int) -> str:
    """While the old tail still needs DLY and RVB, leave them out of the reload."""
    return f"""
    {address("r3", RAM)}
    ldrb r3, [r3, #{FADE}]
    cmp r3, #2
    bne load
    sub.w r2, r0, #7
    cmp r2, #1
    bhi load
    bx lr
load:
    {address("ip", target)}
    bx ip
"""


# Tests the ring memory once, with every exception masked and bus faults ignored: it must read without a
# fault, keep what is written, and not be a mirror of lower memory. Each word is put back at once.
# Goes on to `everything` when the memory is unusable. Uses r0-r3, r7, r8, ip.
PROBE_CODE = f"""
    ldrb r0, [r4, #{MEMORY}]
    cmp r0, #1
    beq.w usable
    cmp r0, #0
    bne.w everything
    cpsid f
    isb sy
    {address("r7", 0xE000ED14)}
    ldr r3, [r7]
    push {{r3}}
    orr r3, r3, #0x100
    str r3, [r7]
    mov.w r3, #0xff00
    str r3, [r7, #0x14]
    dsb sy
    isb sy
    {address("r1", RING)}
again:
    ldr r2, [r1]
    dsb sy
    ldr r3, [r7, #0x14]
    tst.w r3, #0xff00
    bne absent
    eor r3, r1, #0xa5a5a5a5
    str r3, [r1]
    dsb sy
    ldr.w ip, [r1]
    cmp ip, r3
    bne restore
    mov.w r8, #{PROBE_STEP}
mirror:
    sub.w ip, r1, r8
    cmp.w ip, #0x29000000
    blo single
    ldr.w ip, [ip]
    cmp ip, r3
    beq restore
    lsl.w r8, r8, #1
    b mirror
single:
    str r2, [r1]
    {address("r3", RING_LAST)}
    movs r0, #1
    cmp r1, r3
    beq tested
    add.w r1, r1, #{PROBE_STEP}
    cmp r1, r3
    it hi
    movhi r1, r3
    b again
restore:
    str r2, [r1]
absent:
    movs r0, #2
tested:
    dsb sy
    mov.w r3, #0xff00
    str r3, [r7, #0x14]
    pop {{r3}}
    str r3, [r7]
    dsb sy
    isb sy
    cpsie f
    strb r0, [r4, #{MEMORY}]
    cmp r0, #2
    beq.w everything
usable:
"""

# Finds LAG: where in the last 60 ms the sound was most like its last 10 ms (c*|c|/energy, coarse then exact).
SEARCH_CODE = f"""
    push.w {{r4, r5, r6, r7, r8, sb, sl, fp}}
    ldr.w r0, [r4, #{POSITION}]
    sub.w r0, r0, #{768 * 4}
    {address("r1", HISTORY)}
    {address("r2", DECIMATED)}
    mov.w r3, #768
decimate:
    ubfx r5, r0, #0, #12
    add.w r5, r1, r5, lsl #2
    movs r7, #0
    {"ldrsh r6, [r5], #2; add r7, r7, r6;" * 8}
    asrs r7, r7, #3
    strh r7, [r2], #2
    adds r0, #4
    subs r3, #1
    bne decimate
    {address("r0", 0xFF7FFFFF)}
    vmov s0, r0
    {address("r0", 0x4F800000)}
    vmov s7, r0
    vmov.f32 s6, #1.0
    {address("ip", DECIMATED + 2 * (768 - TEMPLATE))}
    movw r8, #{MINIMUM_LAG}
    mov fp, r8
lag:
    mov r1, ip
    sub.w r2, ip, r8, lsl #1
    movs r4, #0
    movs r5, #0
    movs r6, #0
    movs r7, #0
    movs r3, #{TEMPLATE // 4}
pair:
    ldr sb, [r1], #4
    ldr sl, [r2], #4
    smlald r4, r5, sb, sl
    smlald r6, r7, sl, sl
    ldr sb, [r1], #4
    ldr sl, [r2], #4
    smlald r4, r5, sb, sl
    smlald r6, r7, sl, sl
    subs r3, #1
    bne pair
    {{SCORE}}
    ble worse
    vmov.f32 s0, s1
    mov fp, r8
worse:
    add.w r8, r8, #1
    movw r0, #{MAXIMUM_LAG}
    cmp r8, r0
    bls lag
    {address("r0", 0xFF7FFFFF)}
    vmov s0, r0
    lsl.w fp, fp, #2
    sub.w r8, fp, #3
    add.w lr, fp, #3
    {address("ip", HISTORY)}
exact:
    ldr r1, [sp]
    ldr.w r1, [r1, #{POSITION}]
    sub.w r1, r1, #256
    sub.w r2, r1, r8
    movs r4, #0
    movs r5, #0
    movs r6, #0
    movs r7, #0
    mov.w r3, #256
frame:
    ubfx r0, r1, #0, #12
    ldr.w sb, [ip, r0, lsl #2]
    sxth r0, sb
    add.w sb, r0, sb, asr #16
    ubfx r0, r2, #0, #12
    ldr.w sl, [ip, r0, lsl #2]
    sxth r0, sl
    add.w sl, r0, sl, asr #16
    smlal r4, r5, sb, sl
    smlal r6, r7, sl, sl
    adds r1, #1
    adds r2, #1
    subs r3, #1
    bne frame
    {{SCORE}}
    ble no_better
    vmov.f32 s0, s1
    mov fp, r8
no_better:
    add.w r8, r8, #1
    cmp r8, lr
    bls exact
    mov r0, fp
    pop.w {{r4, r5, r6, r7, r8, sb, sl, fp}}
    str.w r0, [r4, #{LAG}]
    movs r0, #0
    str.w r0, [r4, #{WAITED}]
    str.w r0, [r4, #{FILL_POWER}]
""".replace(
    "{SCORE}",
    """
    vmov s1, r4
    vcvt.f32.u32 s1, s1
    vmov s2, r5
    vcvt.f32.s32 s2, s2
    vmla.f32 s1, s2, s7
    vmov s3, r6
    vcvt.f32.u32 s3, s3
    vmov s4, r7
    vcvt.f32.s32 s4, s4
    vmla.f32 s3, s4, s7
    vadd.f32 s3, s3, s6
    vabs.f32 s2, s1
    vmul.f32 s1, s1, s2
    vdiv.f32 s1, s1, s3
    vcmp.f32 s1, s0
    vmrs APSR_nzcv, fpscr
""",
)

CHANGE_CODE = f"""
    push {{r4, r5, r6, r7, r8, lr}}
    {address("r4", RAM)}
    {address("r5", SETTINGS)}
    {address("r6", CHAIN)}
    ldrb.w r0, [r5, #0x2e1]
    ldrb r1, [r4, #{FADE}]
    ldrb r2, [r4, #{TAIL}]
    cmp r0, #0
    bne.w pending
    cmp r2, #2
    bne.w done
    cmp r1, #0
    bne.w done
    movs r7, #7
reload:
    mov r0, r7
    movs r1, #1
    {address("ip", SELECT)}
    blx ip
    mov r0, r7
    {address("ip", INITIALISE)}
    blx ip
    adds r7, #1
    cmp r7, #9
    bne reload
    dmb sy
    movs r0, #3
    strb r0, [r4, #{TAIL}]
done:
    pop.w {{r4, r5, r6, r7, r8, pc}}
pending:
    cmp r0, #2
    bne.w other
    ldrb.w r0, [r5, #0x2e0]
    cmp r0, #3
    bne.w everything
    ldrb.w r0, [r5, #0x2e2]
    cmp r0, #0
    bne.w everything
    cmp r1, #1
    beq.w done
    bhi.w load
    ldrb.w r0, [r4, #{FILL}]
    cmp r0, #0
    bne.w done
    {PROBE_CODE}
    ldrb r2, [r4, #{TAIL}]
    ldrb.w r0, [r6, #0x2d]
    cmp r0, #1
    bne.w everything
    ldrb.w r0, [r6, #0x2c]
    ldrb.w r1, [r6, #0x2e]
    orrs r0, r1
    bne.w everything
    cmp r2, #3
    beq.w done
    cmp r2, #0
    bne.w request
    movs r7, #0
    add.w r3, r4, #{MODULES}
find:
    adds r0, r5, r7
    ldrb.w r0, [r0, #0x18c]
    sub.w r1, r0, #7
    cmp r1, #1
    bhi next
    str r0, [r3], #4
    ldr.w r1, [r5, #0x188]
    lsrs r1, r0
    and r1, r1, #1
    str r1, [r3], #4
    add.w r1, r5, r0, lsl #5
    add.w r1, r1, #0x1a0
    movs r2, #8
copy:
    ldr r0, [r1], #4
    str r0, [r3], #4
    subs r2, #1
    bne copy
next:
    adds r7, #1
    cmp r7, #10
    bne find
request:
    {SEARCH_CODE}
    dmb sy
    movs r0, #1
    strb.w r0, [r4, #{FILL}]
    b.w done
load:
    {address("ip", CHANGE)}
    blx ip
    vmov.f32 s0, #1.0
    vstr s0, [r6, #0x14]
    movs r0, #0
    strb r0, [r4, #{FADE}]
    b.w done
everything:
    movs r0, #0
    strb r0, [r4, #{TAIL}]
    str r0, [r4, #{VALID}]
other:
    movs r0, #0
    strb r0, [r4, #{FADE}]
    ldrb.w r1, [r4, #{FILL}]
    cmp r1, #1
    it eq
    strbeq.w r0, [r4, #{FILL}]
    pop.w {{r4, r5, r6, r7, r8, lr}}
    {address("ip", CHANGE)}
    bx ip
"""

# r0 = 64 stereo float frames after the chain; replaces the call to the looper/drum stage, r3 = 1 there.
OUTPUT_CODE = f"""
    cmp r3, #1
    bne.w looper
    push.w {{r0, r1, r2, r3, r4, r5, r6, r7, r8, sb, sl, lr}}
    mov r7, r0
    {address("r4", RAM)}
    {address("r5", SETTINGS)}
    {address("r6", CHAIN)}
    ldrh r0, [r4]
    ldrb.w r1, [r5, #0x2e1]
    orrs r0, r1
    bne steady
    ldr r0, [r6, #0x18]
    str r0, [r4, #{GAIN}]
    ldrh r1, [r5, #8]
    cmp r1, #0
    beq steady
    movw r0, #60000
    .byte 0xb0, 0xfb, 0xf1, 0xf0  // udiv r0, r0, r1, which Keystone does not know
    str r0, [r4, #{TEMPO}]
steady:
    ldrb.w r0, [r4, #{FILL}]
    cmp r0, #2
    bne unmeasured
    mov r1, r7
    movs r2, #64
    vsub.f32 s0, s0, s0
power:
    vldmia r1!, {{s2, s3}}
    vmla.f32 s0, s2, s2
    vmla.f32 s0, s3, s3
    subs r2, #1
    bne power
    vstr s0, [r4, #{CHAIN_POWER}]
unmeasured:
    ldrb r0, [r4, #{TAIL}]
    cmp r0, #1
    bne.w play
    mov.w r8, #{AHEAD}
    ldrb r0, [r4, #{FADE}]
    cmp r0, #2
    bne compute
    mov.w r8, #1
compute:
    add.w r0, r4, #{SCRATCH}
    movs r1, #0
    movs r2, #128
silence:
    str r1, [r0], #4
    subs r2, #1
    bne silence
    add.w sb, r4, #{MODULES}
    mov.w sl, #2
effect:
    ldr.w r0, [sb, #4]
    cmp r0, #0
    beq skipped
    add.w r1, r4, #{ARGUMENTS}
    add.w r2, r4, #{SCRATCH}
    str r2, [r1]
    movs r2, #64
    str r2, [r1, #8]
    add.w r2, sb, #8
    str r2, [r1, #0xc]
    str r0, [r1, #0x10]
    ldr r2, [r4, #{TEMPO}]
    str r2, [r1, #0x14]
    ldr.w r0, [sb]
    {address("ip", PROCESS)}
    blx ip
skipped:
    add.w sb, sb, #{ENTRY}
    subs.w sl, sl, #1
    bne effect
    ldr r0, [r4, #{READ}]
    ldr r1, [r4, #{COMPUTED}]
    add r0, r1
    movw r2, #{BLOCKS}
    cmp r0, r2
    blo inside
    subs r0, r0, r2
inside:
    {address("r3", RING)}
    add.w r3, r3, r0, lsl #8
    ldr r0, [r4, #{VALID}]
    cmp r1, r0
    ite lo
    movlo.w sb, #1
    movhs.w sb, #0
    adds r1, #1
    str r1, [r4, #{COMPUTED}]
    cmp r1, r0
    bls longer
    str r1, [r4, #{VALID}]
longer:
    {address("r0", int.from_bytes(struct.pack("<f", SCALE), "little"))}
    vmov s0, r0
    vldr s1, [r4, #{GAIN}]
    vmul.f32 s0, s0, s1
    vsub.f32 s1, s0, s0
    ldr r0, [r4, #{LEFT}]
    cmp r0, #{FADE_BLOCKS}
    bhs full
    mov.w r1, #{FADE_BLOCKS}
    vmov s2, r1
    vcvt.f32.u32 s2, s2
    vdiv.f32 s1, s0, s2
    vmov s2, r0
    vcvt.f32.u32 s2, s2
    vmul.f32 s0, s1, s2
    mov.w r1, #64
    vmov s2, r1
    vcvt.f32.u32 s2, s2
    vdiv.f32 s1, s1, s2
full:
    add.w r0, r4, #{SCRATCH}
    movs r2, #64
store:
    vldmia r0!, {{s2, s3}}
    vmul.f32 s2, s2, s0
    vmul.f32 s3, s3, s0
    vsub.f32 s0, s0, s1
    vcvt.s32.f32 s2, s2
    vcvt.s32.f32 s3, s3
    vmov r1, s2
    vmov sl, s3
    cmp.w sb, #0
    beq fresh
    ldrsh.w ip, [r3]
    qadd r1, r1, ip
    ldrsh.w ip, [r3, #2]
    qadd sl, sl, ip
fresh:
    ssat r1, #16, r1
    ssat sl, #16, sl
    strh r1, [r3], #2
    strh sl, [r3], #2
    subs r2, #1
    bne store
    ldr r0, [r4, #{LEFT}]
    subs r0, #1
    str r0, [r4, #{LEFT}]
    bne unfinished
    movs r0, #2
    strb r0, [r4, #{TAIL}]
    b play
unfinished:
    subs.w r8, r8, #1
    beq play
    ldr.w r0, [r7, #0x904]
    mov.w r1, #0xe000e000
    ldr r1, [r1, #0x18]
    subs r0, r0, r1
    bic r0, r0, #0xff000000
    {address("r1", BUDGET)}
    cmp r0, r1
    blo.w compute
play:
    ldr r0, [r4, #{VALID}]
    cmp r0, #0
    beq played
    subs r0, #1
    str r0, [r4, #{VALID}]
    ldr r0, [r4, #{COMPUTED}]
    cmp r0, #0
    beq counted
    subs r0, #1
    str r0, [r4, #{COMPUTED}]
counted:
    {address("r3", RING)}
    ldr r0, [r4, #{READ}]
    add.w r3, r3, r0, lsl #8
    adds r0, #1
    movw r1, #{BLOCKS}
    cmp r0, r1
    blo wrapped
    movs r0, #0
wrapped:
    str r0, [r4, #{READ}]
    {address("r0", int.from_bytes(struct.pack("<f", 1 / SCALE), "little"))}
    vmov s1, r0
    mov r1, r7
    movs r2, #128
add:
    ldrsh r0, [r3], #2
    vmov s0, r0
    vcvt.f32.s32 s0, s0
    vldr s2, [r1]
    vmla.f32 s2, s0, s1
    vstmia r1!, {{s2}}
    subs r2, #1
    bne add
played:
    ldrb r0, [r4, #{TAIL}]
    cmp r0, #3
    bne blended
    ldrb.w r1, [r6, #0x2d]
    cmp r1, #0
    beq blended
    movs r0, #0
    strb r0, [r4, #{TAIL}]
blended:
    ldrb r0, [r4, #{FADE}]
    cmp r0, #1
    bne finish
    movs r0, #0
    str r0, [r6, #0x14]
    str r0, [r6, #0x18]
    str r0, [r6, #0x28]
    strb.w r0, [r6, #0x2d]
    strb r0, [r4, #{GATED}]
    movs r0, #2
    strb r0, [r4, #{FADE}]
    ldrb r0, [r4, #{TAIL}]
    cmp r0, #0
    bne finish
    str r0, [r4, #{COMPUTED}]
    movw r0, #{BLOCKS}
    str r0, [r4, #{LEFT}]
    ldr r0, [r4, #{MODULES + 4}]
    ldr r1, [r4, #{MODULES + ENTRY + 4}]
    orrs r0, r1
    ite ne
    movne r0, #1
    moveq r0, #2
    strb r0, [r4, #{TAIL}]
finish:
    ldrb r0, [r4, #{MEMORY}]
    cmp r0, #1
    bne.w gone
    ldrb.w r6, [r6, #0x2d]
    {address("r5", HISTORY)}
    ldr.w r8, [r4, #{POSITION}]
    ldrb.w r0, [r4, #{FILL}]
    cmp r0, #0
    beq.w record
    ldr.w r1, [r4, #{WAITED}]
    adds r1, #1
    str.w r1, [r4, #{WAITED}]
    cmp r0, #2
    bne mixing
    cmp r1, #{LONGEST_FILL}
    bhs takeover
    cmp r6, #0
    beq mixing
    adds r1, #{LOADED_STEP - 1}
    str.w r1, [r4, #{WAITED}]
    vldr s0, [r4, #{CHAIN_POWER}]
    vldr s1, [r4, #{FILL_POWER}]
    vmov.f32 s2, #{ENOUGH}
    vmul.f32 s1, s1, s2
    vcmp.f32 s0, s1
    vmrs APSR_nzcv, fpscr
    blt mixing
takeover:
    movs r0, #3
    strb.w r0, [r4, #{FILL}]
    movs r1, #{LEAVE_FRAMES}
    str.w r1, [r4, #{LEAVE}]
mixing:
    // s0 share of the replayed sound, s1 its step, s4 its power, s5 1.0, s6 3.0, s7 scale
    vmov.f32 s5, #1.0
    vmov.f32 s6, #3.0
    vsub.f32 s4, s5, s5
    vsub.f32 s0, s5, s5
    vmov.f32 s1, #0.125
    vmul.f32 s1, s1, s1
    {address("r3", int.from_bytes(struct.pack("<f", 1 / SCALE), "little"))}
    vmov s7, r3
    {"".join(f"{address('r3', float_bits(c))}vmov s{13 + i}, r3;" for i, c in enumerate(SINE))}
    ldr.w r1, [r4, #{LAG}]
    sub.w r1, r8, r1
    mov r2, r7
    ldr.w r6, [r4, #{LEAVE}]
    movs r3, #64
replay:
    ubfx ip, r1, #0, #12
    ldr.w ip, [r5, ip, lsl #2]
    adds r1, #1
    sxth.w sb, ip
    asr.w sl, ip, #16
    vmov s8, sb
    vmov s9, sl
    vcvt.f32.s32 s8, s8
    vcvt.f32.s32 s9, s9
    vmul.f32 s8, s8, s7
    vmul.f32 s9, s9, s7
    vmla.f32 s4, s8, s8
    vmla.f32 s4, s9, s9
    vldmia r2, {{s2, s3}}
    cmp r0, #2
    beq only
    bhi leaving
    vsub.f32 s10, s6, s0
    vsub.f32 s10, s10, s0
    vmul.f32 s10, s10, s0
    vmul.f32 s10, s10, s0
    vsub.f32 s11, s5, s10
    vadd.f32 s0, s0, s1
    b blended_gains
leaving:
    vmov s10, r6
    vcvt.f32.u32 s10, s10
    movs.w ip, #{LEAVE_FRAMES}
    vmov s11, ip
    vcvt.f32.u32 s11, s11
    vdiv.f32 s10, s10, s11
    vsub.f32 s11, s5, s10
    {"".join(quarter_sine(r) for r in ("s10", "s11"))}
    subs r6, #1
blended_gains:
    vmul.f32 s2, s2, s11
    vmul.f32 s3, s3, s11
    vmla.f32 s2, s8, s10
    vmla.f32 s3, s9, s10
    b replayed
only:
    vmov.f32 s2, s8
    vmov.f32 s3, s9
replayed:
    vstmia r2!, {{s2, s3}}
    subs r3, #1
    bne replay
    vstr s4, [r4, #{FILL_POWER}]
    str.w r6, [r4, #{LEAVE}]
    cmp r0, #2
    beq record
    bhi left
    movs r1, #2
    strb.w r1, [r4, #{FILL}]
    movs r1, #1
    strb r1, [r4, #{FADE}]
    b record
left:
    cmp r6, #0
    bne record
    strb.w r6, [r4, #{FILL}]
record:
    add.w r5, r5, r8, lsl #2
    {address("r0", int.from_bytes(struct.pack("<f", SCALE), "little"))}
    vmov s0, r0
    mov r2, r7
    movs r3, #64
remember:
    vldmia r2!, {{s2, s3}}
    vmul.f32 s2, s2, s0
    vmul.f32 s3, s3, s0
    vcvt.s32.f32 s2, s2
    vcvt.s32.f32 s3, s3
    vmov r0, s2
    vmov r1, s3
    ssat r0, #16, r0
    ssat r1, #16, r1
    strh r0, [r5], #2
    strh r1, [r5], #2
    subs r3, #1
    bne remember
    add.w r8, r8, #64
    ubfx r8, r8, #0, #12
    str.w r8, [r4, #{POSITION}]
gone:
    pop.w {{r0, r1, r2, r3, r4, r5, r6, r7, r8, sb, sl, lr}}
looper:
    {address("ip", LOOPER)}
    bx ip
"""


def patch(section: bytes) -> bytes:
    if hashlib.sha256(section).hexdigest() == eq.STOCK_SHA256:
        zero_length = eq.ZERO_STOCK
    elif section == _with_eq(section):
        zero_length = eq.ZERO_STOCK + eq.RAM_SIZE
    else:
        raise ValueError("not the GP-50 V1.1.0 audio program")
    out = bytearray(section)

    def put(at: int, expected: bytes, new: bytes) -> None:
        offset = at - eq.LOAD_ADDRESS
        if out[offset : offset + len(expected)] != expected or len(new) != len(expected):
            raise ValueError(f"unexpected contents at {at:#x}")
        out[offset : offset + len(new)] = new

    def stub(target: int) -> bytes:
        return eq.assemble(f"{address('ip', target)}bx ip", 0)

    for site, target, source in (
        (RAM_CODE + 0xB4, PROCESS, PROCESS_CODE),
        (RAM_CODE + 0x136, SELECT, skip_code(SELECT)),
        (RAM_CODE + 0x140, INITIALISE, skip_code(INITIALISE)),
        (RAM_CODE + 0x64, LOOPER, OUTPUT_CODE),
        (0x4CB2, CHANGE, CHANGE_CODE),
    ):
        at = eq.LOAD_ADDRESS + len(out)
        code = eq.assemble(source, at)
        put(site, stub(target), stub(at | 1))
        out += code + bytes(-len(code) % 4)
    total = eq.ZERO_STOCK + eq.RAM_SIZE + RAM_SIZE
    put(eq.ZERO_LENGTH, zero_length.to_bytes(4, "little"), total.to_bytes(4, "little"))
    if eq.LOAD_ADDRESS + len(out) > CODE_LIMIT:
        raise ValueError("the added code does not fit")
    return bytes(out)


def _with_eq(section: bytes) -> bytes:
    """The EQ-patched program, if `section` is one: undo its four edits, check the hash, patch again."""
    base = bytearray(section[: eq.CODE - eq.LOAD_ADDRESS])
    for at, value in (
        (eq.HOOK_FLASH, eq.HOOK_STOCK),
        (eq.HANDLER_SLOT, bytes(4)),
        (eq.ZERO_LENGTH, eq.ZERO_STOCK.to_bytes(4, "little")),
    ):
        base[at - eq.LOAD_ADDRESS : at - eq.LOAD_ADDRESS + len(value)] = value
    return eq.patch(bytes(base)) if hashlib.sha256(base).hexdigest() == eq.STOCK_SHA256 else b""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("section", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    before = args.section.read_bytes()
    after = patch(before)
    args.output.write_bytes(after)
    print(f"added {len(after) - len(before)} bytes, {CODE_LIMIT - eq.LOAD_ADDRESS - len(after)} left")


if __name__ == "__main__":
    main()
