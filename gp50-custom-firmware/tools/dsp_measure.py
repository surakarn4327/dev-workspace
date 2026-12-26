"""Measure the stock GP-50 V1.1.0 audio program with its own factory presets, in the emulator only.

    dsp_measure.py load  FIRST LAST   estimated main-CPU cycles per 64-sample block
    dsp_measure.py free  FIRST LAST   RAM never written while each preset is loaded, played and changed
    dsp_measure.py gap   FROM TO      output level per block around a preset change, and flash bytes read
    dsp_measure.py tail  FROM TO      echo left after the input stops, with and without a preset change

Limits: the coprocessor at 0x28000000 (amp, cabinet, SnapTone) is replaced by a straight wire, and memory
wait states are not modelled, so cycle counts and times are lower bounds, not measurements of a pedal.
"""

from __future__ import annotations

import math
import random
import re
import struct
import sys
from collections.abc import Callable
from functools import cached_property
from pathlib import Path

import capstone
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn import arm_const as arm

import dsp_lab
import htfw

FIRMWARE = Path(__file__).resolve().parent.parent / "firmware" / "GP-50_V1.1.0_stock.bin"
COPROCESSOR_CALL = 0x200012EA  # run_block(input, output, frames)
FULL_LOAD = 262_244  # cycles the firmware itself divides by for its load meter (0x6bf8)
RAM = ((0x10000000, 0x20000), (0x20000000, 0x8000), (0x29000000, 0x100000))
PRESETS = 55
SILENCE = [0.0] * dsp_lab.BLOCK


class Lab:
    def __init__(self, patch: Callable[[bytes], bytes] | None = None) -> None:
        self.firmware = htfw.parse(FIRMWARE.read_bytes())
        self.presets = next(s.data for s in self.firmware.sections if s.type == "e")
        self.models = self.presets[0x10000:]
        stock = next(s.data for s in self.firmware.sections if s.type == "c")
        self.program = patch(stock) if patch else stock

    def u32(self, data: bytes, offset: int) -> int:
        return struct.unpack_from("<I", data, offset)[0]

    def record(self, module: int, index: int) -> int:
        return self.u32(self.models, self.u32(self.models, 0x14 + 4 * module) + 4 + 4 * index)

    @cached_property
    def assets(self) -> dict[int, list[int]]:
        """Ids of the cabinets (module 4) and SnapTones (module 9) as the audio program lists them."""
        dsp = dsp_lab.Dsp(self.firmware, self.program)
        dsp.step(12_000_000)
        lists = {}
        for module, opcode, count in ((4, 0x2002, 41), (9, 0x7002, 80)):
            replies = [dsp.send(opcode, struct.pack("<I", i)) for i in range(count)]
            lists[module] = [self.u32(r, 12) if len(r) >= 80 else -1 for r in replies]
        return lists

    def index(self, module: int, model: int) -> int:
        if module in self.assets:
            ids = self.assets[module]
        else:
            count = self.u32(self.models, self.u32(self.models, 0x14 + 4 * module))
            ids = [self.u32(self.models, self.record(module, i)) for i in range(count)]
        return ids.index(model) if model in ids else 0

    def preset(self, number: int) -> bytes:
        return self.presets[number * 0x400 : number * 0x400 + 0x1AA]

    def name(self, number: int) -> str:
        return self.preset(number)[10:21].split(b"\0")[0].decode()

    def message(self, number: int) -> bytes:
        """The same 0x0000 message the control processor builds from a stored preset (0x46366)."""
        p = self.preset(number)
        chosen = [self.index(m, self.u32(p, 0x26 + 4 * m)) for m in range(10)]
        flags = [self.models[self.record(m, 0 if m in (4, 9) else i) + 9] for m, i in enumerate(chosen)]
        head = struct.pack("<fHH", p[0x15], *struct.unpack_from("<HH", p, 0x16))
        return head + p[0x1C:0x26] + bytes(2) + bytes(chosen) + bytes(2) + bytes(flags) + bytes(2) + p[0x4E:0x18E]

    def start(self, number: int, fill: int | None = None) -> dsp_lab.Dsp:
        dsp = dsp_lab.Dsp(self.firmware, self.program)
        if fill is not None:
            for base, size in RAM:
                dsp.cpu.mem_write(base, bytes([fill]) * size)
        dsp.step(12_000_000)

        def wire(cpu, _address, _size, _data) -> None:
            source, target = cpu.reg_read(arm.UC_ARM_REG_R0), cpu.reg_read(arm.UC_ARM_REG_R1)
            cpu.mem_write(target, bytes(cpu.mem_read(source, 512)))
            cpu.reg_write(arm.UC_ARM_REG_R0, 1)
            cpu.reg_write(arm.UC_ARM_REG_PC, cpu.reg_read(arm.UC_ARM_REG_LR))

        dsp.cpu.hook_add(UC_HOOK_CODE, wire, begin=COPROCESSOR_CALL, end=COPROCESSOR_CALL)
        dsp.send(0x0000, self.message(number), 3_000_000)
        dsp.send(0x1001, struct.pack("<If", 0, 1.0))
        dsp.send(0x1001, struct.pack("<If", 4, 1.0))
        dsp.send(0x6003, struct.pack("<I", 3))
        return dsp


def noise(seed: random.Random) -> list[float]:
    return [seed.uniform(-0.3, 0.3) for _ in range(dsp_lab.BLOCK)]


def tone(block: int) -> list[float]:
    return [0.3 * math.sin(0.06 * (block * dsp_lab.BLOCK + i)) for i in range(dsp_lab.BLOCK)]


def cycles(mnemonic: str, operands: str) -> int:
    """Approximate Cortex-M4F cost with zero-wait memory."""
    name = mnemonic.split(".")[0]
    if name in ("vdiv", "vsqrt"):
        return 14
    if name.startswith(("vmla", "vmls", "vfma", "vfms", "vnml", "vfnm", "ldrd", "strd")):
        return 3
    if name.startswith(("ldm", "stm", "push", "pop", "vldm", "vstm", "vpush", "vpop")):
        return 2 + operands.count(",") + (3 if "pc" in operands else 0)
    if name.startswith(("ldr", "str", "vldr", "vstr")):
        return 2
    if name in ("udiv", "sdiv"):
        return 8
    if name.startswith(("b", "cb", "tb")) and not name.startswith(("bic", "bfi", "bfc")):
        return 2
    return 1


def block_load(dsp: dsp_lab.Dsp) -> int:
    decoder = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
    known: dict[int, int] = {}
    total = 0

    def count(cpu, address, size, _data) -> None:
        nonlocal total
        if address not in known:
            found = next(decoder.disasm(bytes(cpu.mem_read(address, size)), address), None)
            known[address] = cycles(found.mnemonic, found.op_str) if found else 1
        total += known[address]

    hook = dsp.cpu.hook_add(UC_HOOK_CODE, count)
    dsp.interrupt(14)
    dsp.cpu.hook_del(hook)
    return total


def main(mode: str, first: int, last: int) -> None:
    lab = Lab()
    if mode == "load":
        for number in range(first, last):
            dsp, seed = lab.start(number), random.Random(1)
            for _ in range(150):
                dsp.block(noise(seed))
            total = block_load(dsp)
            print(f"{number:2} {lab.name(number):11} {total:7} cycles {total / FULL_LOAD:5.0%}")
    elif mode == "free":
        touched = {base: 0 for base, _ in RAM}
        for number in range(first, last):
            dsp, seed = lab.start(number, fill=0xC3), random.Random(1)
            for step in range(100):
                if step == 60:
                    dsp.send(0x0000, lab.message((number + 7) % PRESETS), 3_000_000)
                dsp.block(noise(seed))
            for base, size in RAM:
                keep = bytearray(b"\1" * size)
                for run in re.finditer(rb"\xc3{256,}", bytes(dsp.cpu.mem_read(base, size))):
                    keep[run.start() : run.end()] = bytes(run.end() - run.start())
                touched[base] |= int.from_bytes(keep, "little")
        for base, size in RAM:
            for run in re.finditer(rb"\0{256,}", touched[base].to_bytes(size, "little")):
                print(f"never written: {base + run.start():#x}, {run.end() - run.start()} bytes")
    elif mode == "gap":
        dsp = lab.start(first)
        for n in range(150):
            dsp.block(tone(n), 3_000)
        flash = 0

        def read(_cpu, _access, _address, size, _value, _data) -> None:
            nonlocal flash
            flash += size

        dsp.cpu.hook_add(UC_HOOK_MEM_READ, read, begin=0x10000, end=0x1FFFFF)
        dsp.send(0x0000, lab.message(last), 1)
        levels = [max(map(abs, dsp.block(tone(150 + n), 110_000))) for n in range(60)]
        low = [n for n, level in enumerate(levels) if level < 0.1 * levels[-1]]
        length = len(low) * dsp_lab.BLOCK / dsp_lab.RATE * 1000
        print(f"{lab.name(first)} -> {lab.name(last)}: below -20 dB for {length:.1f} ms, {flash} flash bytes")
        print(" ".join(f"{level:.4f}" for level in levels[:24]))
    elif mode == "tail":
        for change in (False, True):
            dsp = lab.start(first)
            for n in range(300):
                dsp.block(tone(n), 3_000)
            if change:
                dsp.send(0x0000, lab.message(last), 1)
            levels = [max(map(abs, dsp.block(SILENCE, 110_000 if change else 3_000))) for n in range(240)]
            print("change " if change else "stay   ", " ".join(f"{max(levels[i : i + 12]):.5f}" for i in range(0, 240, 12)))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
