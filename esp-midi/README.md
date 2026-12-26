# esp-midi

MIDI controller ไร้สายสำหรับ Valeton GP-50 ด้วย ESP32-WROOM-32 ส่งคำสั่งผ่าน Bluetooth MIDI
ควบคุมได้ด้วยปุ่ม 8 ตัว, หน้าเว็บบนมือถือ (Wi-Fi ของ ESP32) หรือหน้าเว็บบนคอมผ่านสาย USB

## วิธีใช้

1. อัปโหลด firmware ลงบอร์ด (บอร์ด esp-midi อยู่ COM4 — COM3 คือบอร์ด pc-controller ห้ามอัปโหลดลง)

   ```bash
   arduino-cli compile --fqbn esp32:esp32:esp32 -u -p COM4 esp-midi/firmware
   ```

2. เปิด GP-50 และปิดการเชื่อมต่อแอป Valeton บนมือถือไว้ก่อน (GP-50 อาจรับ Bluetooth ได้ทีละเครื่อง)
3. ให้มือถือเชื่อม Wi-Fi ชื่อ `esp-midi` รหัส `gp50midi`
4. เปิด http://192.168.4.1 — รอจนขึ้น "เชื่อมต่อ GP-50 แล้ว" แล้วกดปุ่มได้เลย

### เปิดหน้าเว็บบนคอมผ่านสาย USB (ไม่ต้องต่อ Wi-Fi `esp-midi`)

เสียบ ESP32 กับคอมไว้ แล้วรัน bridge (หรือกดเปิด `esp-midi-bridge` ในแอป Claude) แล้วเปิด http://localhost:8000

```bash
esp-midi/bridge/.venv/Scripts/python.exe esp-midi/bridge/bridge.py --com COM4
```

ระหว่างที่ bridge เปิดอยู่ จะอัปโหลด firmware ไม่ได้ — ปิด bridge ก่อน

ถ้าขึ้น "เชื่อมต่อได้ แต่ไม่พบ Bluetooth MIDI" หรือหาเครื่องไม่เจอ ให้เปิด "อุปกรณ์ที่พบ / Service" ท้ายหน้า
แล้วส่งข้อความนั้นมาดู

## สถานะ

- 2026-11-04 — firmware ระยะ 1 (หน้าเว็บ + BLE MIDI) ใช้กับ GP-50 ได้จริง: เปลี่ยน Patch ผ่านหน้าเว็บได้แล้ว
- 2026-11-05 — ปุ่ม 8 ตัว, แก้หลุดจาก bond ค้าง, หน้าเว็บบนคอมผ่าน USB (bridge) ทดสอบ Patch+ ผ่านแล้ว
