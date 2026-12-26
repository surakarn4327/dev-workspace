# tone3000-custom

แอป standalone สำหรับ Windows เล่นกีตาร์ผ่านเสียงจาก [TONE3000](https://www.tone3000.com) เลือกเสียงในแอปเองได้ ไม่ต้องโหลดไฟล์เอง

สายสัญญาณ: กีตาร์ → การ์ดเสียง → gate → pedal 1 → pedal 2 → แอมป์ (NAM) → ตู้ (IR) → pedal 3 → pedal 4 → pedal 5 → EQ → ลำโพง
มี preset และ 4 scene ต่อ preset (สลับเปิด/ปิดเครื่องและค่าปุ่มได้ทันที)

## เริ่มใช้งาน

ต้องติดตั้ง: Visual Studio Build Tools 2022 (C++), CMake — และโค้ดภายนอกใน `third_party/` ตาม [deps.md](deps.md)

```powershell
cmake -S app -B app\build -G "Visual Studio 17 2022" -A x64 "-DFETCHCONTENT_SOURCE_DIR_JUCE=third_party\t3k-api\juce\build\_deps\juce-src"
cmake --build app\build --config Release --target Tone3000Custom
app\build\Tone3000Custom_artefacts\Release\tone3000-custom.exe
```

ครั้งแรก: ใส่ publishable key (`t3k_pub_...` จาก tone3000.com/settings > API Keys — ห้ามใช้ secret key) แล้วกด Connect to TONE3000 เลือกไดรเวอร์เสียง (ปุ่ม Audio) แล้วเลือกเครื่องบนบอร์ดและเสียงจากรายการด้านขวา

รายละเอียดการออกแบบ ข้อกำหนด และผลทดสอบ: [CLAUDE.md](CLAUDE.md) • หน้าตา: [style.md](style.md)

## สถานะ

2026-11-28 — สายเสียง ASIO, preset/scene, หน้า Pedalboard และคลัง TONE3000 เขียนครบ ผ่านเทสต์ในตัว กำลังรอทดสอบกับบัญชีและกีตาร์จริง

ใช้ส่วนตัว ไม่แจกจ่าย (JUCE ภายใต้ AGPLv3, ASIO SDK ภายใต้ GPLv3)
