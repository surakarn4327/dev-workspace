# gp50-custom-firmware

> อยู่ใต้ธรรมนูญ `CLAUDE.md` ที่ root ของ workspace — อ่านไฟล์นั้นก่อน กฎในไฟล์นี้ชนะเมื่อขัดกัน

## โปรเจกต์นี้คืออะไร

ดัดแปลง firmware ทางการ V1.1.0 ของ Valeton GP-50 ให้มี global tap tempo, global EQ แบบ GP-200
และเปลี่ยน preset โดยหางเสียงไม่ขาด รายละเอียดและลำดับงาน: [docs/requirements.md](docs/requirements.md)

## คำสั่งที่ใช้จริง

```bash
python tools/htfw.py info firmware/GP-50_V1.1.0_stock.bin                 # ตรวจ checksum
python tools/htfw.py extract firmware/GP-50_V1.1.0_stock.bin work/v110    # แยก section
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt   # ครั้งแรก
.venv/Scripts/python -m unittest discover -s tests                        # test
.venv/Scripts/python tools/dsp_measure.py gap 2 0                         # วัดฝั่งเสียง (load/free/gap/tail)
```

## โครงสร้าง

- `tools/htfw.py` — อ่าน/ตรวจ/แยกไฟล์ firmware (อ่านอย่างเดียว)
- `tools/patch_global_tempo.py` — patch ทดลอง global tempo (ใช้กับ simulator เท่านั้น)
- `tools/patch_global_eq.py`, `tools/eq_design.py` — patch ทดลอง Global EQ และตัวคำนวณค่ากรอง
- `tools/eq_host.c`, `tools/patch_eq_host.py` — ฝั่งชิปควบคุมของ Global EQ: รับจากแอปและจำค่า (ต้องมีเครื่องมือ Andes)
- `tools/build_firmware.py`, `docs/flash-steps.md` — สร้างไฟล์สำหรับลงเครื่อง (tap tempo, เพิ่มหางเสียงด้วย `--tails`) และขั้นตอนลง
- `docs/flash-safety.md` — แฟลชได้ไหม กู้ได้ไหม อ่านก่อนทำอะไรที่แตะเครื่องจริง
- `tools/patch_preset_tails.py` — patch ทดลองหางเสียงข้าม preset และลดช่องว่าง
- `tools/dsp_lab.py`, `tools/dsp_measure.py` — รันและวัดชิปเสียงในตัวจำลอง
- `tools/record_usb.py`, `tools/find_gaps.py` — อัดเสียงจาก GP-50 ผ่าน USB (ฟังอย่างเดียว) และวัดช่วงวูบตอนเปลี่ยน preset
- `tools/preview_fill.py` — ลองกลบช่วงวูบกับไฟล์ที่อัดไว้ และทำไฟล์ก่อน/หลัง (บนคอมเท่านั้น)
- `tools/xref.py` — หาโค้ดที่อ้าง address จากผล objdump
- `docs/` — requirement, รูปแบบไฟล์, global tempo, ผลศึกษาฝั่งเสียง, วิธีเตรียม toolchain
- `firmware/`, `work/`, `toolchain/` — ไฟล์ของ Valeton, สิ่งที่แตกออกมา, เครื่องมือ Andes (ไม่เข้า git)

## กฎเฉพาะของโปรเจกต์นี้

- **ห้ามแฟลชหรือส่งคำสั่งเขียนไปที่ GP-50** จนกว่าผู้ใช้จะอนุญาตเป็นครั้งๆ
- **ห้าม commit firmware ของ Valeton** หรือไฟล์ที่ดัดแปลงจากมัน เก็บได้แค่เครื่องมือและ patch ของเราเอง
- **แยกขาดจาก `esp-midi`** ไม่ใช้ ESP32 และไม่ยุ่งไฟล์กัน
- ห้ามใช้ firmware/patch ของ GP-5 หรือ GP-200 กับ GP-50 เพราะ hardware ต่างกัน
- เครื่องมือต้องเช็ก SHA-256 และ checksum ก่อนแก้เสมอ ไม่ตรงให้หยุด
- ในเอกสารแยกให้ชัดว่าอะไรยืนยันเองแล้ว อะไรอ้างจากคนอื่น
