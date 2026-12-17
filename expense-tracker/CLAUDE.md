# expense-tracker

> อยู่ใต้ธรรมนูญ `C:\dev\CLAUDE.md` — อ่านไฟล์นั้นก่อน กฎในไฟล์นี้ชนะเมื่อขัดกัน

## โปรเจกต์นี้คืออะไร

เว็บแอปบันทึกรายรับ-รายจ่าย (Next.js 16 + React 19 + Tailwind 4) ใช้ Supabase, Google APIs และ Gemini (`@google/genai`)
มีปฏิทินกำไรรายเดือนที่ลิงก์ไปหน้ารายวัน

ย้ายเข้า monorepo 2026-12-17 แบบเอาแค่ไฟล์ — ประวัติ commit เดิม (25 commit, 2026-11-18 ถึง 2026-12) ยังดูได้ที่
repo เดิม `github.com/surakarn4327/expense-tracker`

## คำสั่งที่ใช้จริง

```bash
npm run dev -- --port 3000   # รัน dev (พอร์ต 3000)
npm run build                # build
npm run lint                 # lint (ยังไม่มี test)
```

หรือใช้ Browser pane: `preview_start` ชื่อ `expense-tracker`

## โครงสร้าง

- `app/page.tsx` — หน้าหลักทั้งหมด (ไฟล์ใหญ่ไฟล์เดียว)
- `app/api/route.ts` — API route ฝั่ง server
- `app/layout.tsx`, `app/globals.css` — layout และธีม
- `.env.local` — ค่า secret ของ Supabase/Google/Gemini อยู่ในเครื่องเท่านั้น ห้าม commit

## กฎเฉพาะของโปรเจกต์นี้

- **Next.js เวอร์ชันนี้มี breaking changes** — อ่าน `AGENTS.md` และคู่มือใน `node_modules/next/dist/docs/` ก่อนเขียนโค้ด
- ทุกครั้งที่แก้บั๊กจริง จดลง `bugs.md`
