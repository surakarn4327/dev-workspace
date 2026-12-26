# ทะเบียนราษฎร์ — โปรเจกต์ใน C:\dev

ตารางนี้ `new-project.ps1` เติมให้อัตโนมัติ แก้ด้วยมือได้ถ้าจำเป็น

| โปรเจกต์ | ชนิด | พอร์ต | เกิดเมื่อ | คำอธิบาย |
|---|---|---|---|---|
<!-- PROJECTS:START -->
| [gp50-custom-firmware](gp50-custom-firmware/) | blank | - | 2026-12-24 | Custom firmware สำหรับ Valeton GP-50: global tap tempo, global EQ, หางเสียงข้าม preset |
| [ninja-indicator](ninja-indicator/) | blank | - | 2026-12-13 | Pine Script indicator for TradingView showing swing structure (HH/HL/LH/LL) and CHoCH |
| [tone3000-custom](tone3000-custom/) | blank | - | 2026-11-28 | แอป standalone เลือกเสียงจาก tone3000 (NAM/IR) ได้เองแบบสตรีม ไม่ต้องโหลดไฟล์เอง |
| [expense-tracker](expense-tracker/) | next | 3000 | 2026-11-18 | เว็บแอปบันทึกรายรับ-รายจ่าย (Next.js + Supabase) พร้อมปฏิทินกำไรรายเดือน — ย้ายมาจาก repo แยกเดิม 2026-12-17 |
| [esp-midi](esp-midi/) | blank | 8000 (bridge หน้าเว็บผ่าน USB) | 2026-11-04 | ESP32-WROOM-32 BLE MIDI controller สำหรับ Valeton GP-50 (ทดสอบผ่านหน้าเว็บก่อน แล้วค่อยต่อ footswitch) |
| [wire-up](wire-up/) | web | 5173 | 2026-10-07 | Virtual electronics lab: realistic circuit simulation with breadboard, instruments, Arduino and ESP32, plus mission-style lessons |
| [kin-arai-dee](kin-arai-dee/) | web | 5172 | 2026-10-05 | แอปช่วยตรวจเมนูอาหารสำหรับผู้ป่วย เริ่มจากอาหารไอโอดีนต่ำก่อนกลืนแร่ (I-131) รองรับหลายโรคในอนาคต |
| [agent-office](agent-office/) | web | 5171, 8071 (ตัวช่วยค้นเว็บ/ข่าว/อ่านหน้า ในเครื่อง) | 2026-10-02 | ออฟฟิศพิกเซล 8-bit แสดงบริษัท AI agent ที่ทำงานเป็นลำดับชั้น (เจ้าของ → หัวหน้าแผนก → ลูกน้อง → ส่งงานให้ผู้ใช้) |
| [pc-controller](pc-controller/) | web | 5170 | 2026-09-20 | คุมเปิด-ปิดคอมจากมือถือผ่าน ESP32+relay พร้อมเช็คสถานะและแจ้งเตือน |
| [smart-ea](smart-ea/) | blank | - | 2026-09-04 | EA (Expert Advisor) เทรด forex บน Exness (MetaTrader) |
| [game-dev-simulator](game-dev-simulator/) | blank | - | 2026-08-28 | Roblox tycoon: dev ผันตัวจากศูนย์ - สร้างเกม, ขาย, ปั้นทุน, ซื้อบริษัท, จ้างคน, แข่งกับสตูดิโออื่น (ใช้ Studio built-in MCP แทน Rojo-only) |
| [claude-hooks](claude-hooks/) | blank | - | 2026-08-28 | hook ของ Claude Code ที่ใช้ร่วมกันทุกโปรเจกต์ — บังคับตั้งชื่อ session อัตโนมัติ |
| [smart-indicator](smart-indicator/) | blank | - | 2026-08-10 | TradingView Pine Script indicator ที่หา entry signal ตามเทคนิคเทรดของผู้ใช้เอง (ไม่ใช่ SMC) - plot signal บนกราฟ ไม่ auto-trade |
<!-- PROJECTS:END -->

## ช่วงพอร์ตที่กันไว้

- `3000–3099` — Next.js / เว็บที่มี server
- `5170–5199` — Vite / static dev server
- `8000–8099` — Python / API / backend
