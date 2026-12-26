"""The finished update file: read back, compared with the official one, and used at random in the simulator."""

import importlib.util
import os
import random
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import build_firmware  # noqa: E402
import htfw  # noqa: E402
import test_global_tempo as t  # noqa: E402

STEPS = 60
HAS_VENV = bool(importlib.util.find_spec("keystone") and importlib.util.find_spec("unicorn"))


class CompressionTest(unittest.TestCase):
    def test_round_trip(self) -> None:
        rng = random.Random(3)
        far = rng.randbytes(500)
        cases = [bytes(rng.choices(b"ab", k=n)) for n in range(1, 80)]
        cases += [rng.randbytes(n) for n in (4, 238, 239, 273, 274, 528, 529, 5000)]
        cases += [bytes(n) for n in (30, 37, 38, 292, 293, 70_000)]
        cases += [far + rng.randbytes(gap) + far + b"xy" + far for gap in (0x3E0B, 0x3E0C, 0x3E0D, 0x7E0C, 0xBE0A, 0xBE0C)]
        for data in cases:
            self.assertEqual(htfw.lzo1x_decompress(build_firmware.lzo1x_compress(data), len(data)), data)


@unittest.skipUnless(t.STOCK.exists() and t.TOOLS.exists() and t.CYGWIN.exists(), "firmware or toolchain not present")
class BuiltFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.official = t.STOCK.read_bytes()
        cls.built = build_firmware.build(cls.official)

    @staticmethod
    def section_b(raw: bytes) -> bytes:
        return next(s.data for s in htfw.parse(raw).sections if s.type == "b")

    def test_unchanged_sections_rebuild_the_official_contents(self) -> None:
        again = build_firmware.pack(self.official, {})
        self.assertEqual(htfw.parse(again), htfw.parse(self.official))
        changed = {i for i in range(htfw.HEADER_SIZE) if again[i] != self.official[i]}
        self.assertLessEqual(changed, {4, 5, 8, 9, 10, 11})

    def test_any_damage_is_noticed(self) -> None:
        rng = random.Random(5)
        for _ in range(4):
            broken = bytearray(self.built)
            broken[rng.randrange(6, len(broken))] ^= 1 << rng.randrange(8)
            with self.assertRaises(htfw.FirmwareError):
                build_firmware.check(self.official, bytes(broken))
        with self.assertRaises(htfw.FirmwareError):
            build_firmware.build(self.built)

    @unittest.skipUnless(HAS_VENV, "needs the .venv packages")
    def test_tails_file(self) -> None:
        import patch_preset_tails

        built = build_firmware.build(self.official, tails=True)
        old, new = ({s.type: s.data for s in htfw.parse(raw).sections} for raw in (self.official, built))
        self.assertEqual(new["b"], self.section_b(self.built))
        self.assertEqual(new["c"], patch_preset_tails.patch(old["c"]))
        self.assertEqual([new[k] for k in "gfe"], [old[k] for k in "gfe"])
        with self.assertRaises(htfw.FirmwareError):
            build_firmware.check(self.official, built)
        with self.assertRaises(htfw.FirmwareError):
            build_firmware.check(self.official, self.built, tails=True)

    def script(self, rng: random.Random) -> tuple[str, list[int]]:
        """Random use, and the tempo that a correct global tempo gives after each step."""
        commands, expected = [f"go {t.FACTORY_SETTINGS:#x} 0", f"set *(unsigned char*){t.CURRENT_ID:#x} = 1"], []
        commands += ["set $flash_bpm = 120", f"go {t.RELOAD:#x} 1"]
        saved: int | None = None  # what flash remembers
        tempo, current, active = None, 1, 120
        for _ in range(STEPS):
            action = rng.choice(("switch", "switch", "reload", "tap", "tap", "wait", "restart", "bad"))
            if action in ("switch", "reload"):
                number, stored = rng.randrange(100), rng.randint(40, 260)
                commands += [f"set $flash_bpm = {stored}", f"go {(t.SWITCH if action == 'switch' else t.RELOAD):#x} {number}"]
                if action == "reload" or number != current:
                    active = tempo or stored
                current = number
            elif action == "tap":
                active = tempo = rng.randint(40, 260)
                commands.append(f"go {t.SET_BPM:#x} {tempo}")
            elif action == "bad":
                commands.append(f"go {t.SET_ID:#x} {rng.randint(100, 255)}")
            else:
                commands.append("ticks 110")
                saved = tempo
                if action == "restart":
                    stored = rng.randint(40, 260)
                    commands += ["poweroff", f"set $flash_bpm = {stored}", f"go {t.BOOT:#x} 0"]
                    tempo = saved
                    active = tempo or stored
            commands += ["bpm", f'printf "ID %d SP %x\\n", *(unsigned char*){t.CURRENT_ID:#x}, $sp']
            commands.append(f"x/101xb {t.MDATA:#x}")
            expected.append(active)
        return "\n".join(commands) + "\n", expected

    def random_use(self, seed: int) -> None:
        commands, expected = self.script(random.Random(seed))
        simulate = t.GlobalTempoTest().simulate
        after = simulate(self.section_b(self.built), commands)
        self.assertNotIn("ASSERT", after)
        self.assertEqual([int(v) for v in re.findall(r"^BPM (\d+)", after, re.M)], expected, after[-800:])
        # stock stops with an assert on an invalid preset number, so leave those out there
        kept = [c for c in commands.split("\n") if not c.startswith(f"go {t.SET_ID:#x}")]
        before = simulate(self.section_b(self.official), "\n".join(kept))
        rows = r"^0x20010[0-9a-f]+.*?:((?:[ \t]+0x[0-9a-f]{2})+)"
        blocks = []
        for output in (before, after):
            values = [int(v, 16) for row in re.findall(rows, output, re.M) for v in row.split()]
            self.assertEqual(len(values), 101 * STEPS)
            blocks.append([values[i : i + 101] for i in range(0, len(values), 101)])
            self.assertEqual(len(re.findall(r"^ID \d+ SP 20070000", output, re.M)), STEPS)
        for old, new in zip(*blocks):
            self.assertLessEqual({i for i in range(101) if old[i] != new[i]}, {4, 5})


for _seed in range(int(os.environ.get("SEEDS", "4"))):
    setattr(BuiltFileTest, f"test_random_use_{_seed}", lambda self, seed=_seed: self.random_use(seed))


if __name__ == "__main__":
    unittest.main()
