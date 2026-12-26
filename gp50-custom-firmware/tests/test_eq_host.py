"""Runs the Global EQ control-side patch inside Valeton's own program in the Andes instruction simulator.

Real code: packet decoder, message parser, reply framing, audio message queue, start-up sequence.
Doubles (fake_board.c): flash chip, heap, radio/USB output, audio link transfer, locks.
Skipped unless the stock firmware and the Andes toolchain are present (see docs/toolchain.md).
"""

import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import eq_design  # noqa: E402
import htfw  # noqa: E402
import patch_eq_host as host  # noqa: E402
import patch_global_tempo as tempo  # noqa: E402

STOCK = ROOT / "firmware" / "GP-50_V1.1.0_stock.bin"
SECTOR = 0x1C0000
BOOT, USB, BLUETOOTH, FLASH_SET, CUT_POWER, FAIL_MALLOC, HOLD = range(7)
AUDIO, REPLY, ERASE, WRITE, OTHER, BAD, LEAK, STEP = range(1, 9)
LIVE, SAVE, READ = range(3)
DOUBLES = {
    0x10F9E: "flash_read", 0x11648: "flash_erase", 0x11160: "flash_write",
    0x5CFB0: "allocate", 0x5CFC8: "allocate", 0x5CFD8: "release",
    0x5C4FA: "nothing", 0x5C306: "nothing", 0x48F36: "nothing", 0x155FE: "nothing",
    0x46622: "nothing", 0x46CB8: "nothing",
    0x432A2: "transport", 0x49066: "transfer", 0x467A2: "drain", 0x429A0: "stock",
    0x5CB88: "sleep",
}  # fmt: skip
REAL_WAIT = {0x49122: "transferred", 0x650CA: "nothing"}  # instead of 0x467A2


def crc8(data: bytes) -> int:
    crc = 0
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = (crc << 1 ^ 0x07 if crc & 0x80 else crc << 1) & 0xFF
    return crc


def packets(message: bytes, size: int = 19) -> list[bytes]:
    """App framing: F0, nibbles of [crc][total][index][length][data], F7."""
    parts = [message[i : i + size] for i in range(0, len(message), size)]
    result = []
    for index, part in enumerate(parts):
        raw = bytes((len(parts), index, len(part))) + part
        raw = bytes((crc8(raw),)) + raw
        result.append(b"\xf0" + bytes(n for v in raw for n in (v >> 4, v & 15)) + b"\xf7")
    return result


def message(frames: list[bytes]) -> bytes:
    result = b""
    for frame in frames:
        raw = bytes(a << 4 | b for a, b in zip(frame[1:-1:2], frame[2:-1:2], strict=True))
        assert raw[0] == crc8(raw[1:]) and raw[3] == len(raw) - 4
        result += raw[4:]
    return result


@unittest.skipUnless(STOCK.exists() and host.TOOLS.exists() and host.CYGWIN.exists(), "firmware or toolchain not present")
class EqHostTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stock = next(s.data for s in htfw.parse(STOCK.read_bytes()).sections if s.type == "b")
        cls.patched = host.patch(cls.stock)
        eq = eq_design.GlobalEq(low_cut=80.0, level=60)
        eq.bands[1].gain = -6.0
        cls.first = eq_design.body(eq) + bytes(range(32))
        eq.bands[2].gain = 9.0
        cls.second = eq_design.body(eq) + bytes(range(100, 132))

    def simulate(self, image: bytes, steps: list[tuple[int, bytes]], doubles: dict[int, str] = DOUBLES) -> list[list[tuple[int, bytes]]]:
        """Runs the steps and returns what happened in each one."""
        env = {**os.environ, "PATH": f"{host.CYGWIN}{os.pathsep}{os.environ['PATH']}"}

        def tool(name: str, *args: str) -> str:
            command = [str(host.TOOLS / f"nds32le-elf-{name}.exe"), *args]
            done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, timeout=50)
            return done.stdout + done.stderr

        with tempfile.TemporaryDirectory(dir=ROOT / "work") as work:
            folder = Path(work)
            (folder / "f.c").write_bytes((ROOT / "tests" / "fake_board.c").read_bytes())
            tool("gcc", "-Os", "-ffreestanding", "-fno-builtin", "-S", "f.c", "-o", "f.s")
            tool("as", "-mno-all-relax", "f.s", "-o", "f.o")
            (folder / "f.ld").write_text("SECTIONS { . = 0x300000; .text : { *(.text*) *(.rodata*) } }")
            tool("ld", "--no-relax", "-T", "f.ld", "-e", "run", "f.o", "-o", "f.elf")
            symbols = {n.split()[-1]: int(n.split()[0], 16) for n in tool("nm", "f.elf").splitlines()}
            memory = bytearray(image)
            for address, name in doubles.items():
                jump = bytearray(tempo.jal(address, symbols[name]))
                jump[0] &= 0xFE  # jal -> j
                memory[address - tempo.LOAD_ADDRESS : address - tempo.LOAD_ADDRESS + 4] = jump
            memory += b"\xff" * (0x200000 - tempo.LOAD_ADDRESS - len(memory))
            script = b"".join(struct.pack("<II", k, len(d)) + d + bytes(-len(d) % 4) for k, d in steps)
            (folder / "image.bin").write_bytes(memory)
            (folder / "script.bin").write_bytes(script + b"\xff" * 4)
            (folder / "run.gdb").write_text(f"""
set confirm off
set pagination off
target sim --memory-size 0x20080000
load
break *{symbols["run"]:#x}
run
restore image.bin binary 0x10000
restore script.bin binary 0x1000000
break *0x2ffff0
break *0xd0b02
set $sp = 0x20070000
set $gp = 0x20011658
set $lp = 0x2ffff0
set $r6 = 0x66
continue
printf "END %x %x %x\\n", $pc, $r6, $sp
dump binary memory log.bin 0x1100000 0x1110000
""")
            output = tool("gdb", "-batch", "-nx", "-x", "run.gdb", "f.elf")
            self.assertIn("END 2ffff0 66 20070000", output, output[-1500:])
            log = (folder / "log.bin").read_bytes()
        result: list[list[tuple[int, bytes]]] = []
        at = 0
        while kind := struct.unpack_from("<I", log, at)[0]:
            size = struct.unpack_from("<I", log, at + 4)[0]
            if kind == STEP:
                result.append([])
            else:
                result[-1].append((kind, log[at + 8 : at + 8 + size]))
            at += 8 + (size + 3) // 4 * 4
        self.assertEqual(len(result), len(steps))
        return result

    @staticmethod
    def app(action: int, data: bytes = b"", route: int = USB) -> list[tuple[int, bytes]]:
        header = b"\x80\x80" if route == BLUETOOTH else b""  # BLE-MIDI header and timestamp
        return [(route, header + p) for p in packets(bytes((0x11, 0x15, action)) + data)]

    def run_groups(self, *groups: list[tuple[int, bytes]], image: bytes | None = None) -> list[list[tuple[int, bytes]]]:
        """One simulator run; the events of each group joined."""
        events = self.simulate(image or self.patched, [step for group in groups for step in group])
        self.assertFalse([e for step in events for e in step if e[0] in (BAD, LEAK)])
        result = []
        for group in groups:
            result.append([e for step in events[: len(group)] for e in step])
            events = events[len(group) :]
        return result

    def audio(self, events: list[tuple[int, bytes]]) -> list[bytes]:
        """EQ settings that reached the audio link, with the frame around them checked."""
        found = []
        for frame in (data for kind, data in events if kind == AUDIO):
            size, kind, op, length = struct.unpack_from("<HBHH", frame, 1)
            self.assertEqual((size, kind, op, length), (132, 0, 0x3000, 128), frame.hex())
            found.append(frame[8:])
        return found

    def answer(self, events: list[tuple[int, bytes]]) -> bytes:
        return message([d for kind, d in events if kind == REPLY][:-1])  # the last one is the stock "received"

    @staticmethod
    def kinds(events: list[tuple[int, bytes]]) -> list[int]:
        return [kind for kind, _ in events if kind != REPLY]

    def test_live_setting_reaches_the_audio_link_and_leaves_flash_alone(self) -> None:
        for route in (USB, BLUETOOTH):
            (events,) = self.run_groups(self.app(LIVE, self.first, route))
            self.assertEqual(self.kinds(events), [AUDIO])
            self.assertEqual(self.audio(events), [self.first[:124]])

    def test_the_audio_program_accepts_the_real_frame(self) -> None:
        (events,) = self.run_groups(self.app(LIVE, self.first, BLUETOOTH))
        frame = next(data for kind, data in events if kind == AUDIO)
        try:
            import dsp_measure
            import patch_global_eq
        except ImportError:
            self.skipTest("needs .venv (requirements.txt)")
        lab = dsp_measure.Lab(patch_global_eq.patch)
        heard = []
        for deliver in (
            lambda dsp: dsp.deliver(frame),
            lambda dsp: dsp.send(eq_design.OPCODE, self.first[:124]),
            lambda dsp: None,
        ):
            dsp = lab.start(2)
            self.assertIn(deliver(dsp), (b"\x01\x04\x00\x14", None))
            heard.append([dsp.block(dsp_measure.tone(n), 2_000) for n in range(40)])
        self.assertEqual(heard[0], heard[1])
        self.assertNotEqual(heard[0], heard[2])

    def test_saved_setting_survives_power_off_and_can_be_read_back(self) -> None:
        save, live, boot, *reads = self.run_groups(
            self.app(SAVE, self.first),
            self.app(LIVE, self.second),
            [(BOOT, b"")],
            self.app(READ),
            self.app(READ, route=BLUETOOTH),
        )
        self.assertEqual(self.kinds(save), [ERASE, WRITE, AUDIO])
        self.assertEqual([d for k, d in save if k == ERASE], [struct.pack("<II", SECTOR, 0x1000)])
        self.assertEqual(self.kinds(live), [AUDIO])
        self.assertEqual(self.audio(boot), [self.first[:124]])
        self.assertEqual([self.answer(read) for read in reads], [b"\x12\x15\x01" + self.first] * 2)

    def test_a_held_button_starts_without_the_eq(self) -> None:
        pins = [1 << n for n in (6, 12, 13, 14)]
        states = [0xFFFF, *(0xFFFF & ~p for p in pins), 0]  # 0: the buttons were never read
        groups = [[(HOLD, struct.pack("<I", state)), (BOOT, b"")] for state in states]
        _, *boots, read = self.run_groups(self.app(SAVE, self.first), *groups, self.app(READ))
        sent = [self.audio(boot)[0] for boot in boots]
        off = bytes(4) + self.first[4:124]
        self.assertEqual(sent, [self.first[:124], *[off] * 4, self.first[:124]])
        self.assertEqual(self.answer(read), b"\x12\x15\x01" + self.first)  # still saved

    def test_start_up_goes_on_when_the_audio_program_does_not_answer(self) -> None:
        """As with a stock audio program, which ignores the EQ message. Valeton's own wait loop runs here."""
        doubles = {a: n for a, n in DOUBLES.items() if a != 0x467A2} | REAL_WAIT
        steps = [*self.app(SAVE, self.first), (BOOT, b"")]
        events = self.simulate(self.patched, steps, doubles)
        self.assertEqual(self.audio(events[-1]), [self.first[:124]])

    def test_replaces_a_saved_setting_but_does_not_rewrite_the_same_one(self) -> None:
        _, again, other, boot = self.run_groups(
            self.app(SAVE, self.first), self.app(SAVE, self.first), self.app(SAVE, self.second), [(BOOT, b"")]
        )
        self.assertEqual(self.kinds(again), [AUDIO])
        self.assertEqual(self.kinds(other), [ERASE, WRITE, AUDIO])
        self.assertEqual(self.audio(boot), [self.second[:124]])

    def test_nothing_is_sent_at_start_without_a_valid_record(self) -> None:
        boot, read, _, damaged, reread = self.run_groups(
            [(BOOT, b"")],
            self.app(READ),
            self.app(SAVE, self.first),
            [(FLASH_SET, struct.pack("<I", SECTOR + 50) + b"\x00\x01"), (BOOT, b"")],
            self.app(READ),
        )
        self.assertEqual((self.kinds(boot), self.kinds(damaged)), ([], []))
        self.assertEqual((self.answer(read)[2], self.answer(reread)[2]), (0, 0))

    def test_recovers_after_power_fails_during_a_save(self) -> None:
        _, _, boot, save, reboot = self.run_groups(
            self.app(SAVE, self.first),
            [(CUT_POWER, b""), *self.app(SAVE, self.second)],
            [(BOOT, b"")],
            self.app(SAVE, self.second),
            [(BOOT, b"")],
        )
        self.assertEqual(self.kinds(boot), [])
        self.assertEqual(self.kinds(save), [ERASE, WRITE, AUDIO])
        self.assertEqual(self.audio(reboot), [self.second[:124]])

    def test_never_erases_data_it_does_not_recognise(self) -> None:
        for offset in (0, 0xFFC):
            _, save = self.run_groups(
                [(FLASH_SET, struct.pack("<I", SECTOR + offset) + b"\x12\x34\x56\x78")], self.app(SAVE, self.first)
            )
            self.assertEqual(self.kinds(save), [AUDIO])

    def test_ignores_malformed_messages_and_a_full_heap(self) -> None:
        groups = self.run_groups(
            self.app(SAVE, self.first[:-1]),
            self.app(SAVE, self.first + b"\0"),
            self.app(SAVE),
            self.app(9, self.first),
            [(USB, p) for p in packets(b"\x11\x15")],
            [(FAIL_MALLOC, b""), (BOOT, b"")],
        )
        self.assertEqual([self.kinds(g) for g in groups], [[]] * len(groups))

    def test_other_messages_still_reach_the_stock_handlers(self) -> None:
        steps = [(USB, packets(bytes((0x11, op, 0, 0)))[0]) for op in (0x11, 0x44, 0x1F, 0x4D, 0x5A)]
        for image in (self.stock, self.patched):
            events = self.simulate(image, steps)
            indexes = [struct.unpack("<I", d)[0] for step in events for k, d in step if k == OTHER]
            self.assertEqual(indexes, [0, 1, 10, 14, 20])

    def test_works_together_with_the_tempo_patch(self) -> None:
        both = host.patch(tempo.patch(self.stock))
        _, boot = self.run_groups(self.app(SAVE, self.first), [(BOOT, b"")], image=both)
        self.assertEqual(self.audio(boot), [self.first[:124]])

    def test_only_two_calls_change_and_the_rest_is_appended(self) -> None:
        changed = {tempo.LOAD_ADDRESS + i for i, (a, b) in enumerate(zip(self.stock, self.patched)) if a != b}
        self.assertLessEqual(changed, {s + i for s in (host.DISPATCH_CALL, host.START_CALL) for i in range(4)})
        self.assertLess(len(self.patched) - len(self.stock), 0x400)

    def test_the_update_covers_the_same_flash_sectors_as_stock(self) -> None:
        ends = [tempo.LOAD_ADDRESS + len(image) - 1 >> 12 for image in (self.stock, self.patched)]
        self.assertEqual(ends[0], ends[1])

    def test_refuses_another_firmware(self) -> None:
        for image in (self.patched, self.stock[:-1]):
            with self.assertRaises(ValueError):
                host.patch(image)


if __name__ == "__main__":
    unittest.main()
