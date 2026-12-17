# style.md — จุดกลางหน้าตาของ expense-tracker

ตามกฎ `C:\dev\CLAUDE.md` หมวด 3 — อ่านก่อนแก้สี/ฟอนต์/ขนาด และแก้ไฟล์นี้ในงานเดียวกับที่แก้โค้ด

> สถานะ: ร่าง — บันทึกจากโค้ดตอนย้ายเข้า monorepo (2026-12-17) ผู้ใช้ยังไม่ได้อนุมัติหน้าตาไหนเป็นต้นแบบ

## สีพื้นฐาน (`app/globals.css`)

| ตัวแปร | Light | Dark (`prefers-color-scheme: dark`) | ใช้กับ |
|---|---|---|---|
| `--background` | `#ffffff` | `#0a0a0a` | พื้นหลัง body |
| `--foreground` | `#171717` | `#ededed` | สีตัวอักษร body |

ข้อความ error ใช้ Tailwind `bg-red-50` / `text-red-700` / `border-red-200` (ใน `app/page.tsx`)

## ฟอนต์

- โหลด Geist / Geist Mono ใน `app/layout.tsx` (ผูกเป็น `--font-sans` / `--font-mono`)
- แต่ `body` ใน `globals.css` ตั้ง `font-family: Arial, Helvetica, sans-serif` ทับไว้

## ค่าอยู่ไฟล์ไหน

- ธีม/ตัวแปรสี: `app/globals.css`
- ฟอนต์: `app/layout.tsx`
- สไตล์ของแต่ละส่วนในหน้า: `app/page.tsx` (ยังไม่ได้รวบรวม — เติมตารางเมื่อแก้หน้าตาครั้งถัดไป)
