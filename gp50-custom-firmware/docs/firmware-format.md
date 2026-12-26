# ไฟล์ firmware GP-50 V1.1.0

SHA-256 `0e14f2b0293be233db3da8dc3573bf9135dddc575992055570842433dadae836` (1,425,393 bytes)

## ยืนยันเองแล้วด้วย `tools/htfw.py`

- Header `HTFW` 0x88 bytes, CRC-16/MODBUS เก็บแบบ big-endian (ทั้งไฟล์ และแยกทุก section)
- ข้อมูลหลัง header: u32 ขนาดเต็ม แล้วตามด้วย LZO1X หนึ่งก้อน (V1.0.5 ไม่บีบอัด)

| Section | Address | Size |
|---|---|---|
| `c` | 0x200000 | 0x0bd38 |
| `g` | 0x240000 | 0x573e8 |
| `f` | 0x280000 | 0x43fe4 |
| `b` | 0x000000 | 0x15c6c0 |
| `e` | 0x190000 | 0x2d000 |

## จากงานของคนอื่น ยังไม่ได้ยืนยันเอง

- `b` = แอปหลัก (จอ, ปุ่ม, MIDI, preset) บน CPU Andes NDS32; `c` + `g` = โปรแกรมเสียงบน Cortex-M4F;
  `f` = ข้อมูล cab/โมเดล; `e` = preset จากโรงงาน
- bootloader แยกจากไฟล์อัปเดต

ที่มา: `triumphcapricorn/valeton-gp50-english` (PROTOCOL.md), `drewmerc302/valeton-gp50` (re/HTFW_FORMAT.md),
`jopdorp/OpenGP50` (docs/platform/gp50-port.md)

## ชื่อฟังก์ชันที่พบใน section `b` (offset ของข้อความ ไม่ใช่ของโค้ด)

| ข้อความ | Offset |
|---|---|
| `MidiCCTap` | 0xc419c |
| `MidiCCBpmSet` | 0xc41a8 |
| `MidiCCPatchChange` | 0xc4318 |
| `DataPresetIDSet` | 0x130e54 |

ไม่มี pointer 32 บิตชี้มาที่ข้อความ MidiCC* และ DataPresetIDSet ตรงๆ (ลองฐาน 0 และ 0x10000)
โค้ดสร้าง address ด้วย `sethi` + `ori` (address = offset + 0x10000) ใช้ `tools/xref.py` หา
