"""Build a GP-50 V1.1.0 update file with our patches, and check it.

Usage: python tools/build_firmware.py [--tails] <official V1.1.0 .bin> <output .bin>

Always contains the global tempo patch (63 bytes of section b). --tails adds the delay/reverb tails, which
make section c longer. Everything else is the official file, apart from the checksums and the compression.
Never sends anything to a pedal. The output contains Valeton's code: never commit or share it.
"""

from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

import htfw
import patch_global_tempo as tempo

FILE_CRC, FILE_SIZE, IMAGE_SIZE = 4, 8, 0x24


def lzo1x_compress(data: bytes) -> bytes:
    """Greedy LZO1X encoder, checked against htfw.lzo1x_decompress for every file it makes."""
    out = bytearray()
    size = len(data)
    last: dict[bytes, int] = {}

    def extended(value: int) -> bytes:
        return bytes((value - 1) // 255) + bytes(((value - 1) % 255 + 1,))

    def literals(start: int, end: int) -> None:
        count = end - start
        if not out and 0 < count <= 238:
            out.append(17 + count)
        elif 0 < count < 4:
            out[-2] |= count  # low bits of the match before it
        elif count:
            out.extend(bytes((count - 3,)) if count <= 18 else b"\0" + extended(count - 18))
        out.extend(data[start:end])

    def match(distance: int, count: int) -> None:
        if distance <= 0x4000:
            out.extend(bytes((32 | count - 2,)) if count <= 33 else b"\x20" + extended(count - 33))
            out.extend(struct.pack("<H", distance - 1 << 2))
        else:
            far = distance - 0x4000
            op = 16 | (far >> 14) << 3
            out.extend(bytes((op | count - 2,)) if count <= 9 else bytes((op,)) + extended(count - 9))
            out.extend(struct.pack("<H", far << 2 & 0xFFFF))

    start = at = 0
    while at + 4 <= size:
        key = data[at : at + 4]
        found = last.get(key, -1)
        last[key] = at
        if found < 0 or at - found > 0xBFFF:
            at += 1
            continue
        count = 4
        while at + count < size and data[found + count] == data[at + count]:
            count += 1
        literals(start, at)
        match(at - found, count)
        for skipped in range(at + 1, min(at + count, size - 3)):
            last[data[skipped : skipped + 4]] = skipped
        at += count
        start = at
    literals(start, size)
    return bytes(out) + b"\x11\0\0"


def pack(stock: bytes, replaced: dict[str, bytes]) -> bytes:
    """The official file with some sections replaced. Sections follow each other without gaps."""
    firmware = htfw.parse(stock)
    header = bytearray(stock[: htfw.HEADER_SIZE])
    image = bytearray()
    for index, section in enumerate(firmware.sections):
        data = replaced.get(section.type, section.data)
        entry = htfw.TOC_OFFSET + index * 16
        struct.pack_into(">H", header, entry, htfw.crc16_modbus(data))
        struct.pack_into("<II", header, entry + 8, len(image), len(data))
        image += data
    payload = struct.pack("<I", len(image)) + lzo1x_compress(bytes(image))
    struct.pack_into("<I", header, IMAGE_SIZE, len(image))
    struct.pack_into("<I", header, FILE_SIZE, len(header) + len(payload))
    result = header + payload
    struct.pack_into(">H", result, FILE_CRC, htfw.crc16_modbus(bytes(result[6:])))
    return bytes(result)


def patches(stock: bytes, tails: bool) -> dict[str, bytes]:
    """The sections that differ from the official file."""
    sections = {s.type: s.data for s in htfw.parse(stock).sections}
    result = {"b": tempo.patch(sections["b"])}
    if tails:
        import patch_preset_tails  # needs the .venv packages

        result["c"] = patch_preset_tails.patch(sections["c"])
    return result


def check(stock: bytes, built: bytes, tails: bool = False) -> list[str]:
    """Reads the finished file back and compares it with the official one. Returns what differs."""
    before, after, wanted = htfw.parse(stock), htfw.parse(built), patches(stock, tails)
    allowed = {FILE_CRC, FILE_CRC + 1, *range(FILE_SIZE, FILE_SIZE + 4), *range(IMAGE_SIZE, IMAGE_SIZE + 4)}
    report, offset = [], 0
    for index, (old, new) in enumerate(zip(before.sections, after.sections, strict=True)):
        entry = htfw.TOC_OFFSET + index * 16
        allowed |= {*range(entry + 8, entry + 16)}  # offset and size, both checked here
        if (new.type, new.address, new.offset) != (old.type, old.address, offset):
            raise htfw.FirmwareError("a section moved")
        if new.data != wanted.get(old.type, old.data):
            raise htfw.FirmwareError(f"section {new.type} has unexpected contents")
        if new.type in wanted:
            allowed |= {entry, entry + 1}
        offset += len(new.data)
        count = sum(a != b for a, b in zip(old.data, new.data))
        report.append(f"section {new.type}: {count} bytes differ, {len(new.data) - len(old.data)} added")
    if offset != len(after.image):
        raise htfw.FirmwareError("the sections do not fill the image")
    if not {i for i in range(htfw.HEADER_SIZE) if stock[i] != built[i]} <= allowed:
        raise htfw.FirmwareError("the header changed in an unexpected place")
    return report


def build(stock: bytes, tails: bool = False) -> bytes:
    if hashlib.sha256(stock).hexdigest() not in htfw.KNOWN_SHA256:
        raise htfw.FirmwareError("not the official GP-50 V1.1.0 file")
    built = pack(stock, patches(stock, tails))
    check(stock, built, tails)
    return built


def main(argv: list[str]) -> int:
    tails = "--tails" in argv
    argv = [a for a in argv if a != "--tails"]
    if len(argv) != 3:
        print(__doc__)
        return 2
    stock = Path(argv[1]).read_bytes()
    built = build(stock, tails)
    Path(argv[2]).write_bytes(built)
    print(*check(stock, Path(argv[2]).read_bytes(), tails), sep="\n")
    print(f"{len(built)} bytes, sha256 {hashlib.sha256(built).hexdigest()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except htfw.FirmwareError as error:
        sys.exit(f"error: {error}")
