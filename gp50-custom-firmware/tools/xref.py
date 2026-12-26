"""Find code in an NDS32 objdump listing that builds given 32-bit addresses (sethi + ori/addi/load).

Usage: python tools/xref.py <listing.dis> <address-hex> [...]
Also prints how many ex9.it (instruction table) and unknown words the listing holds.
"""

import re
import sys
from pathlib import Path

LINE = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$")
SETHI = re.compile(r"sethi \$(\w+),#0x([0-9a-f]+)")
LOW = re.compile(r"(?:ori|addi) \$(\w+),\$(\w+),#(-?)(?:0x)?([0-9a-f]+)")
MEM = re.compile(r"\w+ \$(\w+),\[\$(\w+)\+?#(-?)(0x)?([0-9a-f]+)\]")
WINDOW = 40


def main() -> None:
    lines = []
    for raw in Path(sys.argv[1]).read_text().splitlines():
        if found := LINE.match(raw):
            lines.append((int(found[1], 16), found[3]))
    targets = {int(value, 16) for value in sys.argv[2:]}
    print("ex9.it:", sum("ex9.it" in text for _, text in lines))
    for index, (address, text) in enumerate(lines):
        if not (high := SETHI.search(text)):
            continue
        base = int(high[2], 16) << 12
        for later, later_text in lines[index + 1 : index + WINDOW]:
            value = None
            if (low := LOW.search(later_text)) and low[2] == high[1]:
                radix = 16 if "0x" in later_text else 10
                value = base + int(low[4], radix) * (-1 if low[3] else 1)
            elif (mem := MEM.search(later_text)) and mem[2] == high[1]:
                value = base + int(mem[5], 16 if mem[4] else 10) * (-1 if mem[3] else 1)
            if value in targets:
                print(f"{value:#x} built at {address:#x}/{later:#x}: {text} | {later_text}")


if __name__ == "__main__":
    main()
