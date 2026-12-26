"""Read Valeton HTFW firmware containers: verify every checksum and split the sections.

Usage:
    python tools/htfw.py info <firmware.bin>
    python tools/htfw.py extract <firmware.bin> <outdir>

Read-only with respect to the input file. Never talks to the pedal.
Format notes: docs/firmware-format.md
"""

from __future__ import annotations

import hashlib
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

HEADER_SIZE = 0x88
TOC_OFFSET = 0x38
TOC_COUNT = 5
KNOWN_SHA256 = {
    "0e14f2b0293be233db3da8dc3573bf9135dddc575992055570842433dadae836": "GP-50 V1.1.0 (official)",
}


class FirmwareError(Exception):
    """The file is not a firmware image this tool fully understands."""


@dataclass(frozen=True)
class Section:
    type: str
    address: int
    offset: int
    crc: int
    data: bytes


@dataclass(frozen=True)
class Firmware:
    model: str
    version: tuple[int, int, int]
    compressed: bool
    image: bytes
    sections: list[Section]


def _crc_table() -> list[int]:
    table = []
    for value in range(256):
        for _ in range(8):
            value = (value >> 1) ^ 0xA001 if value & 1 else value >> 1
        table.append(value)
    return table


_CRC_TABLE = _crc_table()


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc = (crc >> 8) ^ _CRC_TABLE[(crc ^ byte) & 0xFF]
    return crc


def lzo1x_decompress(src: bytes, expected_size: int) -> bytes:
    """Decompress one LZO1X stream. Raises FirmwareError on any inconsistency."""
    out = bytearray()
    pos = 0

    def long_length(base: int) -> int:
        nonlocal pos
        length = base
        while src[pos] == 0:
            length += 255
            pos += 1
        length += src[pos]
        pos += 1
        return length

    def literals(count: int) -> None:
        nonlocal pos
        if pos + count > len(src):
            raise FirmwareError("LZO: literal run past the end of the input")
        out.extend(src[pos : pos + count])
        pos += count

    def match(distance: int, count: int) -> None:
        start = len(out) - distance
        if start < 0:
            raise FirmwareError("LZO: match before the start of the output")
        if distance >= count:
            out.extend(out[start : start + count])
        else:
            chunk = bytes(out[start:])
            out.extend((chunk * (count // distance + 1))[:count])

    try:
        # state: literals copied just before this instruction (0-3), or 4 after a long run
        state = 0
        if src[0] > 17:
            count = src[0] - 17
            pos = 1
            literals(count)
            state = count if count < 4 else 4

        while True:
            op = src[pos]
            pos += 1
            if op < 16:
                if state == 0:
                    literals(op + 3 if op else long_length(15) + 3)
                    state = 4
                    continue
                trailing = op & 3
                high = src[pos]
                pos += 1
                if state == 4:
                    match((op >> 2) + (high << 2) + 0x801, 3)
                else:
                    match((op >> 2) + (high << 2) + 1, 2)
            elif op >= 64:
                trailing = op & 3
                high = src[pos]
                pos += 1
                match(((op >> 2) & 7) + (high << 3) + 1, (op >> 5) + 1)
            else:
                if op >= 32:
                    count = (op & 31) + 2 if op & 31 else long_length(31) + 2
                    base = 1
                else:
                    count = (op & 7) + 2 if op & 7 else long_length(7) + 2
                    base = 0x4000 + ((op & 8) << 11)
                word = src[pos] | (src[pos + 1] << 8)
                pos += 2
                distance = base + (word >> 2)
                if op < 32 and distance == 0x4000:
                    break  # end-of-stream marker
                trailing = word & 3
                match(distance, count)
            literals(trailing)
            state = trailing
    except IndexError as error:
        raise FirmwareError("LZO: input ended early") from error

    if pos != len(src):
        raise FirmwareError(f"LZO: {len(src) - pos} unread bytes after the stream")
    if len(out) != expected_size:
        raise FirmwareError(f"LZO: got {len(out)} bytes, expected {expected_size}")
    return bytes(out)


def parse(raw: bytes) -> Firmware:
    if len(raw) < HEADER_SIZE or raw[:4] != b"HTFW":
        raise FirmwareError("not an HTFW file")
    if struct.unpack_from("<I", raw, 8)[0] != len(raw):
        raise FirmwareError("file size does not match the header")
    if struct.unpack_from(">H", raw, 4)[0] != crc16_modbus(raw[6:]):
        raise FirmwareError("file checksum mismatch")

    total = struct.unpack_from("<I", raw, 0x24)[0]
    payload = raw[HEADER_SIZE:]
    compressed = len(payload) != total
    if compressed:
        if struct.unpack_from("<I", payload)[0] != total:
            raise FirmwareError("unknown payload layout")
        image = lzo1x_decompress(payload[4:], total)
    else:
        image = payload

    sections = []
    for index in range(TOC_COUNT):
        entry = TOC_OFFSET + index * 16
        crc, pad, kind = struct.unpack_from(">HBB", raw, entry)
        address, offset, size = struct.unpack_from("<III", raw, entry + 4)
        data = image[offset : offset + size]
        if pad != 0 or len(data) != size:
            raise FirmwareError(f"section {index} is out of range")
        if crc16_modbus(data) != crc:
            raise FirmwareError(f"section {chr(kind)!r}: checksum mismatch")
        sections.append(Section(chr(kind), address, offset, crc, data))

    return Firmware(
        model=raw[0x0C:0x1C].split(b"\0")[0].decode("ascii"),
        version=(raw[0x1D], raw[0x1E], raw[0x1F]),
        compressed=compressed,
        image=image,
        sections=sections,
    )


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4) or argv[1] not in ("info", "extract") or (argv[1] == "extract") != (len(argv) == 4):
        print(__doc__)
        return 2
    raw = Path(argv[2]).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    firmware = parse(raw)
    print(f"sha256   {digest}  {KNOWN_SHA256.get(digest, 'UNKNOWN FILE')}")
    print(f"model    {firmware.model}  version bytes {firmware.version}  compressed {firmware.compressed}")
    print(f"image    {len(firmware.image)} bytes, all checksums OK")
    for section in firmware.sections:
        print(
            f"  {section.type}  address {section.address:#08x}  offset {section.offset:#08x}  "
            f"size {len(section.data):#08x}  crc {section.crc:04x}"
        )
    if argv[1] == "extract":
        outdir = Path(argv[3])
        outdir.mkdir(parents=True, exist_ok=True)
        for section in firmware.sections:
            (outdir / f"section_{section.type}.bin").write_bytes(section.data)
        print(f"wrote {len(firmware.sections)} sections to {outdir}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FirmwareError as error:
        sys.exit(f"error: {error}")
