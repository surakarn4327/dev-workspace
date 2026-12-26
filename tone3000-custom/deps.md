# deps.md — โค้ดภายนอกที่ดึงมา (ไม่ commit)

โฟลเดอร์ `third_party/` ถูก `.gitignore` ไว้ ทุกอย่างในนั้นดึงใหม่ได้จากคำสั่งด้านล่าง (ไม่มี `.git` ซ้อนในโปรเจกต์ตามกฎ workspace)

| ชื่อ | ที่มา | commit / เวอร์ชัน | ไลเซนส์ | ใช้ทำอะไร |
|---|---|---|---|---|
| tone3000 API example | https://github.com/tone-3000/api | `cc37a11f62f0d3472a3e5a1c1274664bd3a78e47` | MIT | ตัวอย่าง JUCE ทางการ: OAuth, client, SecureStore, preview engine |
| NeuralAmpModelerCore | https://github.com/sdatkinson/NeuralAmpModelerCore (submodule ของตัวอย่าง) | `0b3d3c97b0859a3a8c92a8628c4dd89a25eb5842` | MIT | แกนเล่นโมเดล NAM (A1 + A2) |
| AudioDSPTools | https://github.com/sdatkinson/AudioDSPTools (submodule) | `0827c6c2fc0deced568536142ea86f189e0b98a1` | MIT | คอนโวลูชัน IR |
| Eigen | https://gitlab.com/libeigen/eigen (submodule) | `bc3b39870ecb690a623a3f49149a358b95c5781d` | MPL2 | คณิตศาสตร์เมทริกซ์ของแกน NAM |
| Steinberg ASIO SDK 2.3 | https://www.steinberg.net/asiosdk (ลิงก์จากหน้า https://www.steinberg.net/developers/asiosdk-open/) ดาวน์โหลด 2026-11-28 ไฟล์ zip 8.5 MB (หน้าเว็บเขียน 5.70 MB) sha256 `D5EBF0C20DD2C5F43771FD0C1418F4B361BF52434EE670097CFA6B3A335E2ECA` แตกไว้ที่ `third_party/asiosdk/ASIOSDK` | 2.3 | dual: Steinberg ASIO License หรือ **GPLv3** (ใช้ GPLv3) — ชื่อ/โลโก้ "ASIO" เป็นเครื่องหมายการค้า ใช้ได้เฉพาะตามกฎของ Steinberg | ให้ JUCE ต่อ ASIO (`JUCE_ASIO=1`) |
| JUCE | ดึงอัตโนมัติตอน cmake configure | tag `9.0.3` | AGPLv3 หรือ commercial | เฟรมเวิร์ก UI + เสียง (ใช้ส่วนตัวไม่แจก = AGPL ไม่เป็นปัญหา) |

## ดึงใหม่

```powershell
git clone https://github.com/tone-3000/api third_party/t3k-api
git -C third_party/t3k-api checkout cc37a11f62f0d3472a3e5a1c1274664bd3a78e47
git -C third_party/t3k-api submodule update --init --recursive --depth 1
```

## build (Windows, ทดสอบแล้ว 2026-11-28)

เครื่องมือ: CMake 4.4.4, Visual Studio Build Tools 2022 (C++), generator `Visual Studio 17 2022` (ไม่ได้ใช้ Ninja เพราะต้องผ่าน vcvars)

```powershell
# engine + benchmark ของโปรเจกต์นี้
cmake -S spike/bench -B spike/bench/build -G "Visual Studio 17 2022" -A x64
cmake --build spike/bench/build --config Release

# ตัวอย่าง JUCE ทางการ (คีย์ส่งผ่านตัวแปร ไม่เขียนไฟล์ .env)
$env:T3K_PUBLISHABLE_KEY = '<publishable key>'
cmake -S third_party/t3k-api/juce -B third_party/t3k-api/juce/build -G "Visual Studio 17 2022" -A x64 -DT3K_EMBEDDED_WEBVIEW=OFF
cmake --build third_party/t3k-api/juce/build --config Release
```

หมายเหตุ: เปิด `T3K_EMBEDDED_WEBVIEW=ON` ต้องดาวน์โหลดแพ็กเกจ WebView2 จาก nuget.org เพิ่ม (ยังไม่ได้ใช้)
