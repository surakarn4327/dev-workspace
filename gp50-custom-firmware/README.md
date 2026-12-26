# gp50-custom-firmware

Custom firmware สำหรับ Valeton GP-50: global tap tempo, global EQ แบบ GP-200 และหางเสียงข้าม preset

**สถานะ (2026-12-26):** global tap tempo, หางเสียงข้าม preset และตัวกลบเสียงวูบใช้งานบนเครื่องจริงแล้ว Global EQ ยังอยู่ในตัวจำลอง
วิธีสร้างไฟล์และลงเครื่อง: [docs/flash-steps.md](docs/flash-steps.md)

## เริ่มใช้

1. โหลด GP-50 Firmware V1.1.0 จาก https://www.valeton.net/pages/download
2. วางไฟล์ `.bin` เป็น `firmware/GP-50_V1.1.0_stock.bin`
3. `python tools/htfw.py extract firmware/GP-50_V1.1.0_stock.bin work/v110`

ใช้ Python 3.12 เทสต์และตัวสร้างไฟล์ใช้แพ็กเกจใน `requirements.txt` ไม่เกี่ยวข้องกับ Valeton
