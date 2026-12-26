import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import htfw  # noqa: E402

STOCK = ROOT / "firmware" / "GP-50_V1.1.0_stock.bin"


class HtfwTest(unittest.TestCase):
    def test_crc16_modbus_check_value(self) -> None:
        self.assertEqual(htfw.crc16_modbus(b"123456789"), 0x4B37)

    def test_rejects_other_files(self) -> None:
        with self.assertRaises(htfw.FirmwareError):
            htfw.parse(b"nope" + bytes(200))

    @unittest.skipUnless(STOCK.exists(), "stock firmware not present")
    def test_stock_sections(self) -> None:
        firmware = htfw.parse(STOCK.read_bytes())
        self.assertEqual((firmware.model, firmware.version), ("GP-50", (1, 1, 0)))
        self.assertEqual("".join(s.type for s in firmware.sections), "cgfbe")

    @unittest.skipUnless(STOCK.exists(), "stock firmware not present")
    def test_rejects_one_changed_byte(self) -> None:
        raw = bytearray(STOCK.read_bytes())
        raw[5000] ^= 1
        with self.assertRaises(htfw.FirmwareError):
            htfw.parse(bytes(raw))


if __name__ == "__main__":
    unittest.main()
