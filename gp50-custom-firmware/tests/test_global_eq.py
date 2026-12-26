"""Global EQ patch in the emulated audio program. Skipped without the firmware or the .venv packages."""

import cmath
import math
import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import eq_design as design  # noqa: E402

try:
    import dsp_measure
    import patch_global_eq
except ImportError:
    dsp_measure = None

ACK = b"\x01\x04\x00\x14"
FULL = design.GlobalEq(
    low_cut=80,
    bands=[design.Band(100, 6), design.Band(500, -12, 2), design.Band(1000, 9, 0.5), design.Band(5000, -6, 4)],
    high_cut=8000,
    level=60,
)


class DesignTest(unittest.TestCase):
    def test_peak_and_cut_points(self) -> None:
        one = design.GlobalEq(bands=[design.Band(1000, 12), *(design.Band(f) for f in (100, 500, 5000))])
        self.assertAlmostEqual(design.response(one.sections(), 1000), 12, places=6)
        cuts = design.GlobalEq(low_cut=100, high_cut=5000).sections()
        self.assertAlmostEqual(design.response(cuts, 100), -3.01, places=1)
        self.assertAlmostEqual(design.response(cuts, 5000), -3.01, places=1)

    def test_every_extreme_setting_is_stable(self) -> None:
        for frequency in (20, 100, 1000, 20_000):
            for q in (0.1, 0.71, 10):
                for gain in (-20, 20):
                    *_, a1, a2 = design.peak(design.Band(frequency, gain, q))
                    self.assertTrue(abs(a2) < 1 and abs(a1) < 1 + a2)

    def test_rejects_out_of_range(self) -> None:
        for bad in (design.GlobalEq(low_cut=10), design.GlobalEq(level=101), design.GlobalEq(bands=[])):
            self.assertRaises(ValueError, bad.sections)
        stacked = [design.Band(1000, 12), design.Band(1000, 12), design.Band(100), design.Band(5000)]
        self.assertRaises(ValueError, design.body, design.GlobalEq(bands=stacked))
        design.body(design.GlobalEq(bands=[design.Band(20, 20, 10), *stacked[2:], design.Band(1000)]))


@unittest.skipUnless(
    dsp_measure and dsp_measure.FIRMWARE.exists(), "needs the stock firmware and .venv (requirements.txt)"
)
class GlobalEqTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stock = dsp_measure.Lab()
        cls.patched = dsp_measure.Lab(patch_global_eq.patch)

    def clean(self, lab) -> "dsp_measure.dsp_lab.Dsp":
        """A running audio program without a preset: input goes straight to the output."""
        dsp = dsp_measure.dsp_lab.Dsp(lab.firmware, lab.program)
        dsp.step(12_000_000)
        for command, body in (
            (0x1001, struct.pack("<If", 0, 1.0)),
            (0x1001, struct.pack("<If", 4, 1.0)),
            (0x0002, struct.pack("<II", 0, 100)),
            (0x0002, struct.pack("<II", 1, 120)),  # the audio path stays silent while the BPM is 0
            (0x6003, struct.pack("<I", 3)),
        ):
            dsp.send(command, body)
        for n in range(400):  # the main loop unmutes first, then the output level ramps up
            dsp.block(dsp_measure.SILENCE, 20_000 if n < 40 else 500)
        return dsp

    def impulse(self, dsp, right: bool = False) -> list[float]:
        out = dsp.block([0.05] + [0.0] * 63, 500, right)
        for _ in range(127):
            out += dsp.block(dsp_measure.SILENCE, 500, right)
        return out

    @staticmethod
    def level(samples: list[float], frequency: float) -> float:
        step = -2j * math.pi * frequency / design.RATE
        return 20 * math.log10(abs(sum(v * cmath.exp(step * n) for n, v in enumerate(samples) if v)))

    def test_response_matches_the_design_on_both_sides(self) -> None:
        for right in (False, True):
            flat = self.impulse(self.clean(self.stock), right)
            dsp = self.clean(self.patched)
            self.assertEqual(dsp.send(design.OPCODE, design.body(FULL)), ACK)
            shaped = self.impulse(dsp, right)
            for frequency in (40, 80, 100, 250, 500, 1000, 2500, 5000, 8000, 12000):
                measured = self.level(shaped, frequency) - self.level(flat, frequency)
                self.assertAlmostEqual(measured, design.response(FULL.sections(), frequency), delta=0.1)

    def test_unused_or_off_is_identical_to_stock(self) -> None:
        for number in (2, 24, 43):
            outputs = []
            for lab, off in ((self.stock, False), (self.patched, False), (self.patched, True)):
                dsp = lab.start(number)
                if off:
                    self.assertEqual(dsp.send(design.OPCODE, design.body(design.GlobalEq(on=False))), ACK)
                outputs.append([dsp.block(dsp_measure.tone(n), 2_000) for n in range(80)])
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(outputs[0], outputs[2])

    def test_survives_a_preset_change(self) -> None:
        dsp = self.patched.start(0)
        dsp.send(design.OPCODE, design.body(FULL))
        dsp.block(dsp_measure.SILENCE)
        before = bytes(dsp.cpu.mem_read(patch_global_eq.RAM + 0x80, 124))
        dsp.send(0x0000, self.patched.message(1), 1)
        for n in range(30):
            dsp.block(dsp_measure.tone(n), 110_000)
        self.assertEqual(bytes(dsp.cpu.mem_read(patch_global_eq.RAM + 0x80, 124)), before)
        self.assertEqual(struct.unpack_from("<I", before)[0], 1)
        self.assertEqual(before[4:], design.body(FULL)[4:])

    def test_usb_recording_is_not_equalised(self) -> None:
        recorded, played = [], []
        for on in (False, True):
            dsp = self.patched.start(0)
            dsp.send(design.OPCODE, design.body(FULL if on else design.GlobalEq(on=False)))
            for n in range(80):
                out = dsp.block(dsp_measure.tone(n))
            recorded.append(bytes(dsp.cpu.mem_read(0x200019BC + 0x100, 0x100)))  # filled at 0x20000d78
            played.append(out)
        self.assertTrue(any(recorded[0]))
        self.assertEqual(recorded[0], recorded[1])
        self.assertNotEqual(played[0], played[1])

    def test_refuses_bad_messages_and_keeps_the_last_good_one(self) -> None:
        dsp = self.clean(self.patched)
        good = design.body(FULL)
        dsp.send(design.OPCODE, good)
        dsp.block(dsp_measure.SILENCE)
        unstable = bytearray(good)
        struct.pack_into("<f", unstable, 4 + 16, -1.5)
        broken = bytearray(good)
        struct.pack_into("<f", broken, 4 + 40, math.nan)
        loud = bytearray(good)
        struct.pack_into("<f", loud, 4 + 20, 1e6)
        for bad in (good[:-4], bytes(unstable), bytes(broken), bytes(loud)):
            self.assertEqual(dsp.send(design.OPCODE, bad), ACK)  # "refused" would be repeated for ever
            dsp.block(dsp_measure.SILENCE)
        self.assertEqual(bytes(dsp.cpu.mem_read(patch_global_eq.RAM + 0x84, 120)), good[4:])

    def test_drops_settings_that_are_too_loud(self) -> None:
        """Random settings: everything up to +20 dB is taken, nothing above +22.5 dB is, whatever the app sends."""
        dsp = self.clean(self.patched)
        rng = random.Random(1)
        taken = dropped = 0
        for n in range(160):
            place = 20 * 1000 ** rng.random()
            eq = design.GlobalEq(
                low_cut=rng.choice((None, 20, 200)),
                bands=[
                    design.Band(min(20_000, max(20, place * 2 ** rng.uniform(-1, 1))), rng.uniform(-6, 20), rng.choice((0.1, 0.71, 3, 10)))
                    for _ in range(4)
                ],
                level=rng.randrange(101),
            )
            if n < 8:  # the corners: one full band, alone or stacked
                eq = design.GlobalEq(bands=[design.Band((20, 20_000)[n & 1], 20 if b <= (n >> 1 & 1) else 0, (0.71, 10)[n >> 2]) for b in range(4)])
            data = struct.pack("<I", 1) + b"".join(struct.pack("<5f", *s[:3], -s[3], -s[4]) for s in eq.sections())
            dsp.cpu.mem_write(patch_global_eq.RAM, bytes(4))
            self.assertEqual(dsp.send(design.OPCODE, data, 90_000), ACK)
            if struct.unpack("<I", dsp.cpu.mem_read(patch_global_eq.RAM, 4))[0]:
                taken += 1
                self.assertLess(eq.loudest(), 22.5)
            else:
                dropped += 1
                self.assertGreater(eq.loudest(), 20.01)
        self.assertGreater(min(taken, dropped), 30)

    def test_off_always_works(self) -> None:
        dsp = self.clean(self.patched)
        dsp.send(design.OPCODE, design.body(FULL))
        dsp.send(design.OPCODE, bytes(4) + struct.pack("<30f", *[1e6] * 30))
        dsp.block(dsp_measure.SILENCE)
        self.assertEqual(bytes(dsp.cpu.mem_read(patch_global_eq.RAM + 0x80, 4)), bytes(4))

    def test_recovers_from_broken_filter_memory(self) -> None:
        dsp = self.clean(self.patched)
        dsp.send(design.OPCODE, design.body(FULL))
        dsp.cpu.mem_write(patch_global_eq.RAM + 0x100, struct.pack("<4f", math.nan, math.inf, 0, 0))
        dsp.block(dsp_measure.tone(0))
        for n in range(1, 40):
            out = dsp.block(dsp_measure.tone(n))
        self.assertTrue(0.01 < max(map(abs, out)) < 0.9)

    def test_cost_per_block(self) -> None:
        costs = []
        for lab in (self.stock, self.patched):
            dsp = lab.start(0)
            if lab is self.patched:
                dsp.send(design.OPCODE, design.body(FULL))
            for n in range(20):
                dsp.block(dsp_measure.tone(n))
            costs.append(dsp_measure.block_load(dsp))
        self.assertLess(costs[1] - costs[0], 0.07 * dsp_measure.FULL_LOAD)
        print(f"\nEQ adds about {costs[1] - costs[0]} cycles per block")

    def test_only_intended_bytes_change(self) -> None:
        before, after = self.stock.program, self.patched.program
        changed = {i + 0x4000 for i in range(len(before)) if before[i] != after[i]}
        spots = ((patch_global_eq.HOOK_FLASH, 10), (patch_global_eq.HANDLER_SLOT, 4), (patch_global_eq.ZERO_LENGTH, 4))
        self.assertLessEqual(changed, {a + i for a, n in spots for i in range(n)})
        self.assertEqual(0x4000 + len(before) - 1 >> 12, 0x4000 + len(after) - 1 >> 12)  # same last flash sector
        with self.assertRaises(ValueError):
            patch_global_eq.patch(before[:-1] + b"\x01")


if __name__ == "__main__":
    unittest.main()
