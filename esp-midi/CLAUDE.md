# esp-midi

> อยู่ใต้ธรรมนูญ `C:\dev\CLAUDE.md` — อ่านไฟล์นั้นก่อน กฎในไฟล์นี้ชนะเมื่อขัดกัน

## โปรเจกต์นี้คืออะไร

MIDI controller สำหรับ **Valeton GP-50** (firmware v1.0.5) ด้วยบอร์ด **ESP32-WROOM-32**
ส่ง MIDI ทาง **Bluetooth (BLE MIDI)** — ESP32 เป็นฝั่ง client สแกนหา GP-50 แล้วต่อเข้าไปเอง

ควบคุมได้ 3 ทาง ทุกทางเรียก `controller` ชุดเดียวกัน:
- **ปุ่ม 8 ตัว** ต่อ GPIO (ตอนนี้ tactile switch, อนาคต momentary footswitch)
- **หน้าเว็บผ่าน Wi-Fi ของ ESP32** — ต่อ Wi-Fi `esp-midi` แล้วเปิด http://192.168.4.1
- **หน้าเว็บบนคอมผ่านสาย USB** — `bridge/bridge.py` เปิด http://localhost:8000 แล้วส่งคำสั่งทาง serial
ทางสำรองถ้า BLE MIDI ใช้ไม่ได้: ช่อง TRS MIDI IN 3.5 มม. (Type A) ของ GP-50 ผ่าน UART (ยังไม่ได้ทำ)

## คำสั่งที่ใช้จริง

ใช้ `arduino-cli` (ไม่มี PlatformIO ในเครื่อง) core `esp32:esp32` 3.3.12, library `NimBLE-Arduino` 2.5.2

```bash
arduino-cli compile --fqbn esp32:esp32:esp32 esp-midi/firmware                 # build
arduino-cli compile --fqbn esp32:esp32:esp32 -u -p COM4 esp-midi/firmware       # build + upload (บอร์ด esp-midi อยู่ COM4; COM3 = pc-controller ห้ามแตะ)
arduino-cli monitor -p COM4 -c baudrate=115200                                 # ดู Serial log
esp-midi/bridge/.venv/Scripts/python.exe esp-midi/bridge/bridge.py --com COM4   # bridge USB → http://localhost:8000
```

bridge ลงทะเบียนใน `.claude/launch.json` ชื่อ `esp-midi-bridge` (พอร์ต 8000) — venv: `python -m venv esp-midi/bridge/.venv`
แล้ว `pip install -r esp-midi/bridge/requirements.txt`
**bridge เปิดพอร์ต COM4 ค้างไว้** — ต้องปิด bridge ก่อนอัปโหลด firmware หรืออ่าน log ด้วยเครื่องมืออื่น
ไม่มีเทสต์อัตโนมัติ — การทดสอบคือผู้ใช้ลองกับ GP-50 จริง

## โครงสร้าง

```
firmware/
├── firmware.ino     setup/loop เท่านั้น
├── config.h         ค่าตั้ง: ชื่อ/รหัส Wi-Fi, ชื่อ BLE ที่ใช้จับ GP-50, จำนวน patch, CC ต่างๆ
├── gp50_link.*      BLE: scan → connect → หา BLE MIDI service → ห่อ/ส่ง packet, log ข้อมูลขาเข้า
├── controller.*     action ระดับผู้ใช้ (patch ขึ้น/ลง, เลือก patch, tap, toggle CC) ← ปุ่มกับเว็บเรียกที่เดียวกัน
├── buttons.*        อ่านสวิตช์ 8 ตัว (INPUT_PULLUP, debounce 25 ms, ทำงานตอนกด) ตามตาราง BUTTONS ใน config.h
├── api.*            API กลาง (status/patch/select/cc/tap/channel/rescan) — เว็บและ serial เรียกที่นี่ที่เดียว
├── web_ui.*         Wi-Fi AP + WebServer: /api/<name>?k=v → api::call
├── serial_cmd.*     USB serial: "!<name> k=v" → api::call ตอบ "@<json>" 1 บรรทัด, และคำสั่ง debug b/c/w/r/p
├── index_html.h     หน้าเว็บ (HTML/CSS/JS ฝังใน PROGMEM) — bridge.py ดึงหน้านี้ไปเสิร์ฟด้วย (แก้ที่เดียว)
└── log.*            ring log 30 บรรทัด → Serial + หน้าเว็บ
bridge/
└── bridge.py        Python stdlib + pyserial: เสิร์ฟหน้าเว็บ, แปลง /api/* เป็น "!..." ทาง serial, เก็บ log จาก serial
```

API: `GET /api/status`, `POST /api/patch?d=±1`, `/api/select?n=`, `/api/cc?c=&v=`, `/api/tap`, `/api/channel?ch=`, `/api/rescan`
ทุกบรรทัดที่ firmware พิมพ์ออก Serial ต้องเขียนด้วย `Serial.print` ครั้งเดียวต่อบรรทัด ไม่งั้นคำตอบ `@...` อาจแทรกกลางบรรทัด
แล้ว bridge อ่านไม่ออก

## กฎเฉพาะของโปรเจกต์นี้

- **ห้ามเดาค่าฮาร์ดแวร์/MIDI map** — ค่า MIDI ต้องอ้างตาราง "MIDI Control Information List" ในคู่มือ GP-50
  (`GP-50_Online Manual_EN_Firmware V1.0.5` หน้า 52–53) ใส่ค่าใน `config.h` ที่เดียว
- **GP-50 ไม่รับ Program Change** — ทุกอย่างเป็น CC: CC0 = เลือก Patch 0–99, CC24/25 = Patch −/+, CC48–57 = เปิด/ปิดโมดูล,
  CC58 = Tuner, CC75 = Tap tempo, CC59–67 = Looper, CC92–96 = Drum (ดู bugs.md)
- **ลิงก์ BLE ต้องเข้ารหัส (pair แบบ Just Works)** ไม่งั้น GP-50 ทิ้ง MIDI เงียบๆ — ห้ามเอา `secureConnection` ออก
  และห้ามเรียกแบบ blocking (ดู bugs.md)
- เลือกเครื่องเป้าหมายด้วย `TARGET_GP5` ใน `config.h` (GP-50 ใช้งานได้จริงแล้ว, GP-5 ยังไม่เคยสำเร็จ)
- `controller::patch()` เป็นค่าประมาณจากที่ ESP32 สั่ง — GP-50 ส่ง SysEx แจ้งทุกครั้งที่เปลี่ยน Patch
  (ดู bugs.md) ยังไม่ได้ถอดรหัสมาใช้
- Flash ใช้ ~91% ของ partition default — ถ้าโตเกิน ให้ใช้ `--fqbn esp32:esp32:esp32:PartitionScheme=min_spiffs` อย่าตัดฟีเจอร์
- ปุ่ม (ตอนนี้เป็น tactile switch 12×12 มม. ต่อขาทแยง A→GPIO, D→GND บนบอร์ด ESP32 DevKitC 38 ขา):
  S1 P32 Patch− · S2 P33 Patch+ · S3 P25 Tap · S4 P26 Tuner · S5 P27 DST · S6 P14 MOD · S7 P13 DLY · S8 P4 RVB
  เปลี่ยนหน้าที่/ขาที่ตาราง `BUTTONS` ใน `config.h` ที่เดียว — ห้ามใช้ขา 0/2/5/12/15, 34–39, 17
- ปุ่ม toggle จำสถานะเองจากที่ ESP32 ส่งล่าสุด (GP-50 ไม่บอกสถานะ) — เปลี่ยน Patch แล้วอาจต้องกด 2 ครั้ง
- หน้าตาเว็บดู `style.md` ก่อนแก้ทุกครั้ง
