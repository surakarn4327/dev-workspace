# เครื่องมืออ่านโค้ดและ simulator ของ Andes

จาก https://github.com/andestech/Andes-Development-Kit/releases/tag/ast-v3_2_5-release-windows
แตกไว้ใน `toolchain/` (ไม่เข้า git ไม่ติดตั้งลง Windows)

| ไฟล์ | SHA-256 ที่โหลดได้ 2026-12-24 (ต้นทางไม่มีค่าให้เทียบ) |
|---|---|
| `nds32le-elf-mculib-v3s.txz` | `2d5fb90a29e4383bc13e75c6f3dd49ededb5d16a45696f1e82b5d941ac5fc931` |
| `cygwin-std-RC2.tar.xz` | `7f19041185bb3bd6c5887fe1041d974b3d790eda52a057611bdf695e0057e6e1` |

```bash
mkdir -p toolchain/v3s toolchain/cygwin
tar -xJf toolchain/nds32le-elf-mculib-v3s.txz -C toolchain/v3s nds32le-elf-mculib-v3s/bin nds32le-elf-mculib-v3s/libexec
tar -xJf toolchain/cygwin-std-RC2.tar.xz -C toolchain/cygwin --wildcards 'cygwin/bin/cyg*.dll'
export PATH="$PWD/toolchain/cygwin/cygwin/bin:$PATH"
toolchain/v3s/nds32le-elf-mculib-v3s/bin/nds32le-elf-objdump.exe -D -b binary -m n1h -EL \
  --adjust-vma=0x10000 work/v110/section_b.bin > work/v110/b.dis
python tools/xref.py work/v110/b.dis d41a8    # หาโค้ดที่อ้าง address นี้
```

`gcc` ในชุดนี้เรียก `as` เองไม่ได้ ให้แปลงด้วย `gcc -S` แล้วเรียก `as` แยก และ `ld` ต้องให้ linker script เอง

Simulator ต้องเปิดด้วย `target sim --memory-size 0x20080000` ไม่งั้นไม่มีแรมที่ 0x20000000
