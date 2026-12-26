"""Runs Valeton's real preset-change code in the Andes instruction simulator, before and after the patch.

Skipped unless the stock firmware and the Andes toolchain are present (see docs/toolchain.md).
Stubbed: flash reads, the message to the UI/host, and effect-table lookups. Everything else is real code.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import htfw  # noqa: E402
import patch_global_tempo as tempo  # noqa: E402

STOCK = ROOT / "firmware" / "GP-50_V1.1.0_stock.bin"
TOOLS = ROOT / "toolchain" / "v3s" / "nds32le-elf-mculib-v3s" / "bin"
CYGWIN = ROOT / "toolchain" / "cygwin" / "cygwin" / "bin"

GP = 0x20011658
MDATA = GP - 4112
PRESET = MDATA + 0x65
BPM = PRESET + 0x16
CURRENT_ID = GP - 4104
RETURN = 0x10100
SWITCH = 0x45102  # normal change; ignores the preset that is already current
RELOAD = 0x4509A  # change that always loads
GET_BPM = 0x451FE  # what the message to the audio processor uses
SET_ID = 0x45064
SET_BPM = 0x45210
SAVED = MDATA + 4  # two bytes of the settings block that stock never reads
SETTINGS_TICK = 0x45A48  # periodic check that writes the settings to flash
BOOT = 0x44E92  # loads settings and preset at power-on
FACTORY_SETTINGS = 0x43E60
RAM_PAGE = 0x20010600

LOADER = ".text\n.globl _start\n_start: nop\n"
LINKER_SCRIPT = "ENTRY(_start)\nSECTIONS { . = 0x10000; .text : { *(.text) } }\n"

DRIVER = f"""
set confirm off
set pagination off
target sim --memory-size 0x20080000
load
break *0x10000
run
restore @IMAGE@ binary 0x10000
break *{RETURN:#x}
break *0x4972e
break *0x429b4
break *0x439dc
break *0xd0b02
break *0x43e50
break *0x497de
break *0x171fa
break *0x17212
break *0x15ea4
break *0x44e56
break *0x43d6e
break *0x47c00
set $saves = 0
define go
  set $sp = 0x20070000
  set $gp = {GP:#x}
  set $lp = {RETURN:#x}
  set $r0 = $arg1
  set $pc = $arg0
  set $steps = 0
  continue
  while $pc != {RETURN:#x} && $steps < 200
    set $steps = $steps + 1
    if $pc == 0x4972e
      set $buffer = $r0
      set *(unsigned char*)$buffer = 0xa5
      set *(unsigned char*)($buffer+1) = 0x5a
      set *(unsigned char*)($buffer+2) = 1
      set *(unsigned char*)($buffer+3) = 0
      set *(unsigned char*)($buffer+0x15) = 0x11
      set *(unsigned char*)($buffer+0x16) = $flash_bpm & 255
      set *(unsigned char*)($buffer+0x17) = $flash_bpm >> 8
      set *(unsigned char*)($buffer+0x18) = 0x22
      set $r0 = 0
      set $pc = $lp
    else
      if $pc == 0xd0b02
        printf "ASSERT\\n"
        quit
      end
      if $pc == 0x43e50
        set $saves = $saves + 1
        dump binary memory flash.bin {MDATA:#x} {MDATA + 0x65:#x}
      end
      if $pc == 0x497de
        restore flash.bin binary {MDATA:#x}
      end
      set $r0 = 0
      set $pc = $lp
    end
    continue
  end
end
define change
  set *(unsigned char*){CURRENT_ID:#x} = 1
  set *(unsigned char*){CURRENT_ID + 1:#x} = 0
  set *(unsigned char*){BPM:#x} = $arg1 & 255
  set *(unsigned char*){BPM + 1:#x} = $arg1 >> 8
  set *(unsigned short*){SAVED:#x} = $arg3
  set $flash_bpm = $arg2
  set $r6 = 0x66
  set $r7 = 0x77
  set $r8 = 0x88
  go $arg0 5
  set $kept = $r6 == 0x66 && $r7 == 0x77 && $r8 == 0x88 && $sp == 0x20070000
  set $id = *(unsigned char*){CURRENT_ID:#x}
  set $around = *(unsigned char*){BPM - 1:#x} * 256 + *(unsigned char*){BPM + 2:#x}
  go {GET_BPM:#x} 0
  printf "RESULT bpm=%d id=%d kept=%d around=%d\\n", $r0, $id, $kept, $around
end
define bpm
  go {GET_BPM:#x} 0
  printf "BPM %d\\n", $r0
end
define ticks
  set $n = 0
  while $n < $arg0
    set $n = $n + 1
    go {SETTINGS_TICK:#x} 0
  end
  printf "SAVES %d\\n", $saves
end
define poweroff
  set $a = {RAM_PAGE:#x}
  while $a < {RAM_PAGE + 0x800:#x}
    set *(int*)$a = 0
    set $a = $a + 4
  end
end
"""


@unittest.skipUnless(STOCK.exists() and TOOLS.exists() and CYGWIN.exists(), "firmware or toolchain not present")
class GlobalTempoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stock = next(s.data for s in htfw.parse(STOCK.read_bytes()).sections if s.type == "b")
        cls.patched = tempo.patch(cls.stock)

    def simulate(self, image: bytes, commands: str) -> str:
        env = {**os.environ, "PATH": f"{CYGWIN}{os.pathsep}{os.environ['PATH']}"}

        def tool(name: str, *args: str) -> str:
            done = subprocess.run(
                [str(TOOLS / f"nds32le-elf-{name}.exe"), *args],
                cwd=work, env=env, capture_output=True, text=True, timeout=50,
            )
            return done.stdout + done.stderr

        with tempfile.TemporaryDirectory(dir=ROOT / "work") as work:
            folder = Path(work)
            (folder / "image.bin").write_bytes(image)
            (folder / "e.s").write_text(LOADER)
            (folder / "e.ld").write_text(LINKER_SCRIPT)
            (folder / "run.gdb").write_text(DRIVER.replace("@IMAGE@", "image.bin") + commands)
            tool("as", "-o", "e.o", "e.s")
            tool("ld", "-T", "e.ld", "-o", "e.elf", "e.o")
            return tool("gdb", "-batch", "-nx", "-x", "run.gdb", "e.elf")

    def results(self, image: bytes, cases: list[tuple[int, int, int, int]]) -> list[tuple[int, ...]]:
        output = self.simulate(image, "\n".join("change {:#x} {} {} {}".format(*case) for case in cases))
        found = re.findall(r"RESULT bpm=(\d+) id=(\d+) kept=(\d+) around=(\d+)", output)
        self.assertEqual(len(found), len(cases), output[-1500:])
        return [tuple(map(int, item)) for item in found]

    # function, BPM of the old preset, BPM stored in the new preset, saved global BPM
    CASES = [
        (function, *values)
        for function in (SWITCH, RELOAD)
        for values in ((133, 90, 133), (256, 60, 256), (40, 260, 40), (260, 120, 260))
    ]

    def test_stock_takes_the_presets_bpm(self) -> None:
        for case, result in zip(self.CASES, self.results(self.stock, self.CASES), strict=True):
            self.assertEqual(result, (case[2], 5, 1, 0x1122), case)

    def test_patched_keeps_the_global_bpm(self) -> None:
        for case, result in zip(self.CASES, self.results(self.patched, self.CASES), strict=True):
            self.assertEqual(result, (case[3], 5, 1, 0x1122), case)

    def test_patched_uses_the_presets_bpm_when_none_is_saved(self) -> None:
        cases = [(SWITCH, 133, 90, saved) for saved in (0xFFFF, 0, 39, 261)]
        self.assertEqual(self.results(self.patched, cases), [(90, 5, 1, 0x1122)] * len(cases))

    def power_cycle(self, image: bytes) -> str:
        """Factory settings, set 256 BPM, wait for the save, power off, start with a preset stored at 90."""
        return self.simulate(
            image,
            f"""
go {FACTORY_SETTINGS:#x} 0
printf "UNSET %d\\n", *(unsigned short*){SAVED:#x}
set *(unsigned char*){CURRENT_ID:#x} = 1
go {SET_BPM:#x} 256
bpm
printf "EDITED %d\\n", *(unsigned char*){GP - 3405:#x}
ticks 99
ticks 5
ticks 200
poweroff
set $flash_bpm = 90
go {BOOT:#x} 0
bpm
printf "ID %d\\n", *(unsigned char*){CURRENT_ID:#x}
""",
        )

    def test_patched_remembers_the_bpm_after_a_power_cycle(self) -> None:
        output = self.power_cycle(self.patched)
        self.assertIn("UNSET 65535", output)
        self.assertIn("EDITED 1", output)
        self.assertEqual(re.findall(r"BPM (\d+)", output), ["256", "256"], output[-1500:])
        self.assertEqual(re.findall(r"^ID (\d+)", output, re.M), ["1"])
        # written once, only after the value has been left alone
        self.assertEqual(re.findall(r"SAVES (\d+)", output), ["0", "1", "1"])

    def test_settings_block_differs_from_stock_only_in_the_spare_bytes(self) -> None:
        commands = (
            f"go {FACTORY_SETTINGS:#x} 0\ngo {SET_BPM:#x} 150\n"
            f"x/101xb {MDATA:#x}\n"
        )
        blocks = []
        for image in (self.stock, self.patched):
            rows = re.findall(r"^0x20010[0-9a-f]+.*?:((?:[ \t]+0x[0-9a-f]{2})+)", self.simulate(image, commands), re.M)
            blocks.append([int(v, 16) for row in rows for v in row.split()])
        self.assertEqual([len(b) for b in blocks], [101, 101])
        self.assertEqual([i for i in range(101) if blocks[0][i] != blocks[1][i]], [4, 5])
        self.assertEqual(blocks[1][4] | blocks[1][5] << 8, 150)

    def test_set_id_still_works_and_ignores_an_invalid_id(self) -> None:
        show = f'printf "ID %d\\n", *(unsigned char*){CURRENT_ID:#x}\n'
        output = self.simulate(self.patched, f"go {SET_ID:#x} 7\n{show}go {SET_ID:#x} 150\n{show}")
        self.assertEqual(re.findall(r"ID (\d+)", output), ["7", "7"], output[-1500:])

    def test_only_the_intended_bytes_change(self) -> None:
        changed = {tempo.LOAD_ADDRESS + i for i, (a, b) in enumerate(zip(self.stock, self.patched)) if a != b}
        allowed = set(range(tempo.BLOCK, tempo.BLOCK_END)) | set(range(tempo.SETTER, tempo.SETTER_END))
        for site in tempo.CALL_SITES:
            allowed |= set(range(site, site + 4))
        self.assertEqual(len(self.stock), len(self.patched))
        self.assertLessEqual(changed, allowed)

    def test_refuses_another_firmware(self) -> None:
        with self.assertRaises(ValueError):
            tempo.patch(self.patched)


if __name__ == "__main__":
    unittest.main()
