# ninja-indicator

Pine Script indicator สำหรับ TradingView แสดงเส้น break high/low ล่าสุด และจุด CHoCH

## เริ่มใช้งาน

1. เปิดไฟล์ `src/ninja-indicator.pine` แล้วคัดลอกทั้งหมด
2. ใน TradingView เปิด Pine Editor → วางโค้ด → Add to chart

## นับ swing ยังไง

ขาขึ้น: ราคาทำ high → ย่ออย่างน้อย 1 แท่ง → มีแท่ง break high นั้น (sweep ไส้ หรือปิดทะลุ ก็ได้) → วาดเส้นดำ
ก้นที่ต้องเฝ้า = low ต่ำสุดในช่วงย่อจนถึงแท่งที่ break (ขาลงกลับด้าน)

CHoCH = ขาขึ้นแล้วราคา**ปิด**หลุดก้นที่ต้องเฝ้า (หรือขาลงแล้วปิดทะลุยอดที่ต้องเฝ้า)

## สถานะ

2026-12-13 — เวอร์ชันแรก รอผู้ใช้ทดสอบบน TradingView
