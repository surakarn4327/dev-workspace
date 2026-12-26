"""Run the GP-50 V1.1.0 audio processor program (sections c, g, f) in Unicorn. Offline, never talks to the pedal.

The memory map, the serial-flash and UART fixtures and the way a DMA block is delivered follow
tools/stock_dsp_emu.py of github.com/jopdorp/OpenGP50 (MIT licence), which covers V1.0.5.
"""

from __future__ import annotations

import struct
from collections import deque
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn import arm_const as arm

import htfw

RETURN = 0x3000
MODELS = 0x14000
FACTORY_ASSETS = 0x114000  # inferred: section f exactly fills the gap up to the user area at 0x158000
UART = 0x40006000
SFI = 0x40050000
DMA = 0x40030000
ICSR = 0xE000ED04
CFSR = 0xE000ED28  # fault status; writing a one clears that bit
DELAYS = {0x200002C8: arm.UC_ARM_REG_R1, 0x2000035A: arm.UC_ARM_REG_R0}
BLOCK = 64
RATE = 44_100


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 7 if crc & 0x80 else crc << 1) & 0xFF
    return crc


def frame(payload: bytes) -> bytes:
    return struct.pack("<BHB", crc8(payload), len(payload) + 4, 1) + payload


def message(opcode: int, body: bytes) -> bytes:
    return struct.pack("<HH", opcode, len(body) + 4) + body


class Dsp:
    def __init__(self, firmware: htfw.Firmware, program: bytes | None = None) -> None:
        parts = {s.type: s.data for s in firmware.sections}
        self.program = program or parts["c"]
        self.cpu = cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        cpu.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_M4)
        for base, size in (
            (0, 0x300000), (0x10000000, 0xA0000), (0x20000000, 0x100000), (0x28000000, 0x100000),
            (0x29000000, 0x100000), (0x40000000, 0x400000), (0x50000000, 0x1000), (0xE000E000, 0x1000),
        ):  # fmt: skip
            cpu.mem_map(base, size)
        cpu.mem_write(0x4000, self.program)
        cpu.mem_write(0x11000, b"\xff" * 0x1EF000)
        cpu.mem_write(MODELS, parts["g"])
        cpu.mem_write(FACTORY_ASSETS, parts["f"])  # factory cabinets, then factory SnapTones at 0x122000
        self.poke(0xE000ED88, 0xF00000)  # the resident loader enables the FPU
        self.rx: deque[int] = deque()
        self.tx = bytearray()
        self.rx_status = 4
        self.flash_command = 0
        self.fault_status = 0
        for address in DELAYS:
            cpu.hook_add(UC_HOOK_CODE, self._delay, begin=address, end=address)
        cpu.hook_add(UC_HOOK_MEM_READ, self._flash_read, begin=SFI, end=SFI + 0x100)
        cpu.hook_add(UC_HOOK_MEM_WRITE, self._flash_write, begin=SFI + 0xC, end=SFI + 0xC)
        cpu.hook_add(UC_HOOK_MEM_READ, self._fault_read, begin=CFSR, end=CFSR + 3)
        cpu.hook_add(UC_HOOK_MEM_WRITE, self._fault_write, begin=CFSR, end=CFSR + 3)
        cpu.hook_add(UC_HOOK_MEM_READ, self._uart_read, begin=UART, end=UART + 0xC)
        cpu.hook_add(UC_HOOK_MEM_WRITE, self._uart_write, begin=UART, end=UART)
        self.vectors = struct.unpack_from("<56I", self.program, 0x400)
        cpu.reg_write(arm.UC_ARM_REG_SP, self.vectors[0])
        cpu.reg_write(arm.UC_ARM_REG_PC, self.vectors[1])

    def _delay(self, cpu, pc, _size, _data) -> None:
        cpu.reg_write(DELAYS[pc], 0)
        cpu.reg_write(arm.UC_ARM_REG_PC, (pc + 8) | 1)

    def _flash_read(self, cpu, _access, address, _size, _value, _data) -> None:
        ready = {SFI + 0x18: 3, SFI + 0x24: 1, SFI + 0x100: 2 if self.flash_command == 0x35 else 0}
        if address in ready:
            cpu.mem_write(address, struct.pack("<I", ready[address]))

    def _flash_write(self, _cpu, _access, _address, _size, value, _data) -> None:
        self.flash_command = value >> 24

    def _fault_read(self, _cpu, _access, _address, _size, _value, _data) -> None:
        self.poke(CFSR, self.fault_status)

    def _fault_write(self, _cpu, _access, _address, _size, value, _data) -> None:
        self.fault_status &= ~value

    def _uart_read(self, _cpu, _access, address, _size, _value, _data) -> None:
        if address == UART + 0xC:
            self.poke(address, (len(self.rx) << 4) | self.rx_status if self.rx else 0)
        elif address == UART and self.rx:
            self.poke(address, self.rx.popleft())

    def _uart_write(self, _cpu, _access, _address, _size, value, _data) -> None:
        self.tx.append(value & 0xFF)

    def word(self, address: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def poke(self, address: int, value: int) -> None:
        self.cpu.mem_write(address, struct.pack("<I", value))

    def step(self, count: int) -> None:
        self.cpu.emu_start(self.cpu.reg_read(arm.UC_ARM_REG_PC) | 1, 0, count=count)

    def interrupt(self, vector: int) -> None:
        for _ in range(10_000):  # like the chip, wait while the program has interrupts disabled
            if not self.cpu.reg_read(arm.UC_ARM_REG_PRIMASK):
                break
            self.step(1)
        else:
            raise RuntimeError("interrupts stayed disabled")
        saved = self.cpu.context_save()
        self.cpu.reg_write(arm.UC_ARM_REG_LR, RETURN | 1)
        self.cpu.emu_start(self.vectors[vector] | 1, RETURN, count=3_000_000)
        if self.cpu.reg_read(arm.UC_ARM_REG_PC) != RETURN:
            raise RuntimeError(f"vector {vector} did not return")
        self.cpu.context_restore(saved)

    def send(self, opcode: int, body: bytes, settle: int = 200_000) -> bytes:
        """Deliver one message from the control processor and return the raw reply."""
        return self.deliver(frame(message(opcode, body)), settle)

    def deliver(self, packet: bytes, settle: int = 200_000) -> bytes:
        """Feed one complete frame, as it arrives on the wire."""
        self.tx.clear()
        while len(packet) > 16 - len(self.rx):
            count = 16 - len(self.rx)
            self.rx.extend(packet[:count])
            packet = packet[count:]
            self.rx_status = 0x400
            self.interrupt(24)
        self.rx.extend(packet)
        self.rx_status = 4
        self.interrupt(24)
        self.step(settle)
        for _ in range(8):
            self.interrupt(23)
        return bytes(self.tx)

    def block(self, samples: list[float], idle: int = 20_000, right: bool = False) -> list[float]:
        """Run one 64-sample audio block; returns the left (or right) output."""
        in_a, in_b, out = (self.word(DMA + o) for o in (0x14C, 0x16C, 0x128 if right else 0x108))
        data = struct.pack(f"<{BLOCK}i", *(int(s * 0x7FFFFFFF) for s in samples))
        self.cpu.mem_write(in_a, bytes(BLOCK * 4))
        self.cpu.mem_write(in_b, data)
        self.poke(DMA, 1)
        self.poke(DMA + 4, 15)
        self.poke(DMA + 8, 0)
        self.interrupt(49)
        self.poke(DMA, 0)
        self.poke(DMA + 4, 0)
        self.poke(ICSR, 0)
        self.interrupt(14)
        self.interrupt(15)
        self.step(idle)
        return [v / 0x80000000 for v in struct.unpack(f"<{BLOCK}i", self.cpu.mem_read(out, BLOCK * 4))]


def load(path: Path) -> Dsp:
    return Dsp(htfw.parse(path.read_bytes()))
