"""Delay/reverb tails across preset changes, in the emulated audio program.

Skipped without the firmware or the .venv packages. The amp/cabinet coprocessor is a straight wire here.
"""

import math
import os
import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import dsp_measure
    import eq_design
    import patch_global_eq
    import patch_preset_tails as tails
    from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
    from unicorn import arm_const as arm
except ImportError:
    dsp_measure = None

ACK = b"\x01\x04\x00\x14"
IDLE = 110_000  # instructions for the main program between two audio blocks


def rms(samples: list[float]) -> float:
    return math.sqrt(sum(v * v for v in samples) / len(samples))


@unittest.skipUnless(
    dsp_measure and dsp_measure.FIRMWARE.exists(), "needs the stock firmware and .venv (requirements.txt)"
)
class PresetTailsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stock = dsp_measure.Lab()
        cls.patched = dsp_measure.Lab(tails.patch)

    def warm(self, lab, preset: int):
        dsp = lab.start(preset)
        for n in range(150):
            dsp.block(dsp_measure.tone(n), 3_000)
        return dsp

    def change(self, dsp, lab, preset: int) -> None:
        dsp.send(0x0000, lab.message(preset), 1)

    def state(self, dsp) -> tuple[int, int, int]:
        fade, tail = dsp.cpu.mem_read(tails.RAM, 2)
        return fade, tail, dsp.word(tails.RAM + tails.VALID)

    def silent(self, dsp, blocks: int, idle: int = IDLE) -> list[list[float]]:
        return [dsp.block(dsp_measure.SILENCE, idle) for _ in range(blocks)]

    def test_nothing_changes_until_the_first_preset_change(self) -> None:
        outputs = [
            [dsp.block(dsp_measure.tone(n), 2_000) for n in range(100)]
            for dsp in (self.stock.start(2), self.patched.start(2))
        ]
        self.assertEqual(outputs[0], outputs[1])

    def test_tail_is_the_one_the_old_preset_would_have_made(self) -> None:
        for first, last in ((0, 7), (2, 9)):
            stay, cut, kept = self.warm(self.stock, first), self.warm(self.stock, first), self.warm(self.patched, first)
            self.change(cut, self.stock, last)
            self.change(kept, self.patched, last)
            wanted, stock, ours = (sum(self.silent(d, 400), []) for d in (stay, cut, kept))
            part = slice(30 * 64, 400 * 64)  # after the filler, before the closing fade
            error = rms([a - b for a, b in zip(wanted[part], ours[part])])
            self.assertLess(error, 0.1 * rms(wanted[part]), (first, last))
            self.assertLess(rms(stock[part]), 0.01 * rms(wanted[part]))

    def test_tail_ends_and_the_new_preset_settles_to_stock(self) -> None:
        results = []
        for lab in (self.stock, self.patched):
            dsp = self.warm(lab, 0)
            self.change(dsp, lab, 19)  # no modulation, whose phase would depend on the time of loading
            for _ in range(700):
                dsp.block(dsp_measure.SILENCE, 30_000)
            results.append([rms(dsp.block(dsp_measure.tone(n), 3_000)) for n in range(120)])
        self.assertEqual(self.state(dsp), (0, 0, 0))
        for a, b in zip(*results):
            self.assertAlmostEqual(a, b, delta=1e-4 * max(results[0]))

    def test_gap_is_shorter_than_stock(self) -> None:
        for first, last in ((0, 7), (2, 9), (1, 8)):
            low = []
            for lab in (self.stock, self.patched):
                dsp = self.warm(lab, first)
                self.change(dsp, lab, last)
                levels = [max(map(abs, dsp.block(dsp_measure.tone(150 + n), IDLE))) for n in range(30)]
                low.append(sum(level < levels[-1] / 2 for level in levels))
            print(f"\n{first} -> {last}: blocks below -6 dB, stock {low[0]}, patched {low[1]}")
            self.assertLessEqual(low[1], 3)
            self.assertGreaterEqual(low[0], 6)

    def fill(self, dsp) -> int:
        return dsp.cpu.mem_read(tails.RAM + tails.FILL, 1)[0]

    def test_sound_never_drops_even_when_loading_is_slow(self) -> None:
        """A real pedal was silent for 11-13 ms; less time for the main program makes loading take that long."""
        for idle in (IDLE, 40_000):
            for first, last in ((0, 7), (19, 3), (1, 8)):
                dsp = self.warm(self.patched, first)
                before = rms(sum((dsp.block(dsp_measure.tone(150 + n), 3_000) for n in range(6)), []))
                self.change(dsp, self.patched, last)
                blocks, filled = [], 0
                for n in range(60):
                    blocks.append(dsp.block(dsp_measure.tone(156 + n), idle))
                    filled += self.fill(dsp) != 0
                after = rms(sum(blocks[-6:], []))
                lowest = min(rms(a + b) for a, b in zip(blocks, blocks[1:]))
                print(f"\n{first} -> {last}, {idle}: filled {filled} blocks, lowest {lowest / min(before, after):.0%}")
                self.assertGreater(lowest, 0.6 * min(before, after))
                self.assertEqual(self.fill(dsp), 0)

    def test_filler_gives_up_when_the_new_preset_stays_silent(self) -> None:
        dsp = self.warm(self.patched, 0)
        for module in (7, 8):  # no echoes, so only the filler can sound
            dsp.send(0x0004, struct.pack("<BB2x", module, 0))
            for n in range(80):
                dsp.block(dsp_measure.tone(n), IDLE)
        self.change(dsp, self.patched, 7)
        while self.fill(dsp) != 2:
            dsp.block(dsp_measure.tone(0), IDLE)
        levels = [rms(b) for b in self.silent(dsp, tails.LONGEST_FILL + 20)]
        self.assertGreater(levels[3], 0.003)
        self.assertLess(max(levels[20:]), 0.0005)
        self.assertEqual(self.fill(dsp), 0)
        self.assertLess(max(levels[-5:]), 0.0005)

    def test_no_click_in_a_tone(self) -> None:
        """A click bends the waveform far more sharply than the tone does; stock is the yardstick."""
        for first, last in ((0, 7), (2, 9)):
            bends = []
            for lab, target in ((self.stock, None), (self.stock, last), (self.patched, last)):
                dsp = self.warm(lab, first)
                if target is not None:
                    self.change(dsp, lab, target)
                out = sum((dsp.block(dsp_measure.tone(150 + n), IDLE) for n in range(200)), [])
                self.assertEqual(self.state(dsp)[1], 0)
                bends.append(max(abs(a - 2 * b + c) for a, b, c in zip(out, out[1:], out[2:])))
            print(f"\n{first} -> {last}: sharpest bend, no change {bends[0]:.5f}, stock {bends[1]:.5f}, patched {bends[2]:.5f}")
            self.assertLess(bends[2], 1.2 * max(bends[:2]))

    def test_changes_in_quick_succession(self) -> None:
        """The yardstick is stock after the same changes: they leave its level a little off a fresh start."""
        levels = []
        for lab in (self.stock, self.patched):
            dsp = self.warm(lab, 0)
            loudest = 0.0
            for number, wait in ((7, 1), (2, 2), (9, 5), (43, 60), (0, 170), (24, 300), (19, 40)):
                self.insist(dsp, 0x0000, lab.message(number))
                loudest = max([loudest, *(max(map(abs, b)) for b in self.silent(dsp, wait))])
            self.silent(dsp, 900, 30_000)
            self.assertLess(loudest, 0.2)
            levels.append([rms(dsp.block(dsp_measure.tone(n), 3_000)) for n in range(100)][-1])
        self.assertEqual(self.state(dsp), (0, 0, 0))
        self.assertAlmostEqual(levels[1], levels[0], delta=0.01 * levels[0])

    def test_old_preset_without_delay_and_reverb(self) -> None:
        dsp = self.patched.start(0)
        for module in (7, 8):
            self.assertEqual(dsp.send(0x0004, struct.pack("<BB2x", module, 0)), ACK)
            self.silent(dsp, 40)
        self.assertEqual(dsp.word(tails.SETTINGS + 0x188) >> 7 & 3, 0)
        self.change(dsp, self.patched, 2)
        self.silent(dsp, 30)
        self.assertEqual(self.state(dsp), (0, 0, 0))

    def test_switching_one_effect_during_the_tail(self) -> None:
        dsp = self.warm(self.patched, 0)
        self.change(dsp, self.patched, 7)
        self.silent(dsp, 30)
        self.assertEqual(self.state(dsp)[:2], (0, 1))
        self.assertTrue(dsp.send(0x0004, struct.pack("<BB2x", 1, 0)).endswith(ACK))
        self.silent(dsp, 900, 30_000)
        self.assertEqual(self.state(dsp), (0, 0, 0))
        self.assertEqual(dsp.word(tails.CHAIN + 0x28), 0x3F800000)
        self.assertGreater(max(max(map(abs, dsp.block(dsp_measure.tone(n), 3_000))) for n in range(100)), 0.005)

    def test_busy_processor_still_gives_an_unbroken_tail(self) -> None:
        dsp = self.warm(self.patched, 0)
        time = 0xFFFFFF

        def clock(cpu, _access, address, _size, _value, _data) -> None:
            nonlocal time
            time = (time - 300_000) & 0xFFFFFF  # every reading is later than the budget allows
            cpu.mem_write(address, struct.pack("<I", time))

        dsp.cpu.hook_add(UC_HOOK_MEM_READ, clock, begin=0xE000E018, end=0xE000E018)
        self.change(dsp, self.patched, 7)
        levels = [rms(b) for b in self.silent(dsp, 200)]
        self.assertEqual(self.state(dsp)[:2], (0, 1))
        self.assertGreater(min(levels), 0.0001)

    def test_cost_while_computing_ahead(self) -> None:
        dsp = self.warm(self.patched, 0)
        self.change(dsp, self.patched, 7)
        self.silent(dsp, 30)
        self.assertEqual(self.state(dsp)[:2], (0, 1))
        total = dsp_measure.block_load(dsp)
        print(f"\ncomputing {tails.AHEAD} tail blocks: {total} cycles, {total / dsp_measure.FULL_LOAD:.0%}")
        self.assertLess(total, dsp_measure.FULL_LOAD)

    def test_stack_stays_clear_of_the_heap(self) -> None:
        """Stock already runs past its 4 KB stack into the unused end of the heap; the patch goes deeper."""
        heap_end, limit = 0x20003D30, 0x20004530
        dsp = self.warm(self.patched, 0)
        for number in (7, 2, 9):
            self.change(dsp, self.patched, number)
            for n in range(8):
                dsp.block(dsp_measure.tone(n), 60_000)
        self.assertFalse(any(dsp.cpu.mem_read(heap_end, limit - heap_end)))

    def test_memory_check_leaves_no_trace(self) -> None:
        dsp = self.patched.start(0)
        dsp.cpu.mem_write(tails.RAM + tails.MEMORY, b"\0")  # as before the first change
        marks = {a: struct.pack("<I", a * 7 & 0xFFFFFFFF) for a in range(tails.RING, tails.RING_LAST + 1, 4)}
        dsp.cpu.mem_write(tails.RING, b"".join(marks.values()))
        written = set()
        dsp.cpu.hook_add(
            UC_HOOK_MEM_WRITE, lambda _c, _a, at, *_: written.add(at), begin=tails.RING, end=tails.RING_LAST + 3
        )
        self.assertEqual(self.memory(dsp), 0)
        dsp.send(0x0000, self.patched.message(7), 1)
        while self.memory(dsp) == 0:
            dsp.step(50)
        self.assertEqual(self.memory(dsp), 1)
        self.assertEqual(len(written), 12)
        for at in written:
            self.assertEqual(bytes(dsp.cpu.mem_read(at, 4)), marks[at])
        self.assertEqual(dsp.word(0xE000ED14) & 0x100, 0)
        self.assertEqual(dsp.cpu.reg_read(arm.UC_ARM_REG_FAULTMASK), 0)

    def memory(self, dsp) -> int:
        return dsp.cpu.mem_read(tails.RAM + tails.MEMORY, 1)[0]

    def insist(self, dsp, opcode: int, body: bytes) -> None:
        """Like the control processor: one message at a time, sent again when the audio program is busy."""
        for _ in range(200):
            dsp.send(opcode, body, 1)
            for _ in range(20):
                if dsp.tx:
                    break
                dsp.block(dsp_measure.SILENCE, IDLE)
                for _ in range(8):
                    dsp.interrupt(23)  # the serial port is ready to send the reply
            if bytes(dsp.tx).endswith(ACK):
                return
        self.fail("the message was never accepted")

    def random_use(self, seed: int) -> None:
        """Changes at random moments; then both programs must settle on the same sound."""
        results = []
        for lab in (self.stock, self.patched):
            rng = random.Random(seed)
            dsp = self.warm(lab, rng.randrange(55))
            loudest = 0.0
            for _ in range(20):
                if rng.random() < 0.75:
                    self.insist(dsp, 0x0000, lab.message(rng.randrange(55)))
                else:
                    self.insist(dsp, 0x0004, struct.pack("<BB2x", rng.randrange(9), rng.randrange(2)))
                for n in range(rng.choice((0, 1, 2, 3, 5, 12, 60))):
                    source = dsp_measure.tone(n) if rng.random() < 0.7 else dsp_measure.SILENCE
                    out = dsp.block(source, rng.choice((3_000, 30_000, IDLE)))
                    self.assertTrue(all(map(math.isfinite, out)))
                    loudest = max(loudest, *map(abs, out))
            self.assertLessEqual(loudest, 1.0)
            self.insist(dsp, 0x0000, lab.message(19))
            self.silent(dsp, 900, 30_000)
            level = [rms(dsp.block(dsp_measure.tone(n), 3_000)) for n in range(100)][-1]
            results.append((level, bytes(dsp.cpu.mem_read(tails.SETTINGS, 0x2E0))))
        self.assertEqual(self.state(dsp), (0, 0, 0))
        self.assertEqual(results[0][1], results[1][1])
        self.assertAlmostEqual(results[0][0], results[1][0], delta=0.03 * results[0][0])

    def missing_memory(self, kind: str, begin: int) -> None:
        end = 0x290FFFFF

        def faults(dsp, begin):
            def read(cpu, _access, _address, _size, _value, _data):
                self.assertEqual(cpu.reg_read(arm.UC_ARM_REG_FAULTMASK), 1)  # anywhere else this is a crash
                self.assertTrue(dsp.word(0xE000ED14) & 0x100)
                dsp.fault_status |= 0x8200

            dsp.cpu.hook_add(UC_HOOK_MEM_READ, read, begin=begin, end=end)

        def ignores(dsp, begin):
            dsp.cpu.hook_add(
                UC_HOOK_MEM_READ, lambda cpu, _a, at, size, *_: cpu.mem_write(at, bytes(size)), begin=begin, end=end
            )

        def mirrors(dsp, begin):
            def write(cpu, _access, address, size, value, _data):
                cpu.mem_write(address - 0x80000, (value & (1 << 8 * size) - 1).to_bytes(size, "little"))

            dsp.cpu.hook_add(UC_HOOK_MEM_WRITE, write, begin=begin, end=end)

        fault = {"faults": faults, "ignores": ignores, "mirrors": mirrors}[kind]
        results = []
        for lab in (self.stock, self.patched):
            dsp = self.warm(lab, 0)
            if lab is self.patched:
                dsp.cpu.mem_write(tails.RAM + tails.MEMORY, b"\0")
                fault(dsp, begin)
            out = []
            for number in (19, 3):
                self.change(dsp, lab, number)
                out += [max(map(abs, dsp.block(dsp_measure.tone(n), IDLE))) for n in range(40)]
            results.append(out)
        self.assertEqual((self.memory(dsp), self.state(dsp)), (2, (0, 0, 0)))
        for a, b in zip(*results):
            self.assertAlmostEqual(a, b, delta=0.05 * max(results[0]))

    def test_works_together_with_the_global_eq(self) -> None:
        lab = dsp_measure.Lab(lambda section: tails.patch(patch_global_eq.patch(section)))
        dsp = self.warm(lab, 0)
        eq = eq_design.GlobalEq(level=60)
        self.assertEqual(dsp.send(eq_design.OPCODE, eq_design.body(eq)), ACK)
        plain = self.warm(self.patched, 0)
        plain.send(0x6003, struct.pack("<I", 3))
        for d, owner in ((dsp, lab), (plain, self.patched)):
            self.change(d, owner, 7)
        louder, reference = (sum(self.silent(d, 150)[10:], []) for d in (dsp, plain))
        self.assertAlmostEqual(20 * math.log10(rms(louder) / rms(reference)), 2.4, delta=0.3)

    def test_refuses_another_program(self) -> None:
        for section in (self.patched.program, self.stock.program[:-4]):
            with self.assertRaises(ValueError):
                tails.patch(section)


for _seed in range(int(os.environ.get("SEEDS", "2"))):
    setattr(PresetTailsTest, f"test_random_use_{_seed}", lambda self, seed=_seed: self.random_use(seed))

# No memory (bus fault), memory that ignores writes, a mirror of lower memory; all of the ring or its end.
for _kind in ("faults", "ignores", "mirrors"):
    for _begin in (0x290D7580, 0x290F8000):
        setattr(
            PresetTailsTest,
            f"test_missing_memory_{_kind}_{_begin:x}",
            lambda self, kind=_kind, begin=_begin: self.missing_memory(kind, begin),
        )


if __name__ == "__main__":
    unittest.main()
