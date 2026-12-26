"""Checks the emulated stock audio program. Skipped without the firmware or the .venv packages."""

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import dsp_measure
except ImportError:
    dsp_measure = None


@unittest.skipUnless(
    dsp_measure and dsp_measure.FIRMWARE.exists(), "needs the stock firmware and .venv (unicorn, capstone)"
)
class DspTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lab = dsp_measure.Lab()

    def test_reports_version_1_1_0(self) -> None:
        dsp = self.lab.start(0)
        reply = dsp.send(0x6000, bytes(4))
        self.assertEqual(struct.unpack("<I", reply[-4:])[0], 0x01010100)

    def test_factory_assets_are_found(self) -> None:
        self.assertEqual(self.lab.assets[4][0], 0x0A000001)
        self.assertEqual(self.lab.assets[9][:2], [0x0F000000, 0x0F000001])

    def test_factory_preset_makes_sound_and_change_cuts_the_echo(self) -> None:
        dsp = self.lab.start(2)
        for n in range(200):
            dsp.block(dsp_measure.tone(n), 3_000)
        echo = max(max(map(abs, dsp.block(dsp_measure.SILENCE, 3_000))) for _ in range(24))
        self.assertGreater(echo, 0.005)
        dsp.send(0x0000, self.lab.message(0), 1)
        for _ in range(12):
            dsp.block(dsp_measure.SILENCE, 110_000)
        after = max(max(map(abs, dsp.block(dsp_measure.SILENCE, 3_000))) for _ in range(60))
        self.assertLess(after, 0.0001)


if __name__ == "__main__":
    unittest.main()
