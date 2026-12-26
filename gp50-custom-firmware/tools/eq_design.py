"""Global EQ settings (GP-200 layout) to filter coefficients and the message for the patched audio program.

Bands use the common RBJ peaking formula. The slope of Valeton's own low/high cut and the mapping of its
Level knob are not published; 12 dB/octave and "50 = 0 dB, 0.24 dB per step" are choices made here.
"""

from __future__ import annotations

import cmath
import math
import struct
from dataclasses import dataclass, field

RATE = 44_100
OPCODE = 0x3000
MAX_GAIN = 20.0  # dB, all parts together; the audio program drops anything clearly louder
Section = tuple[float, float, float, float, float]  # b0 b1 b2 a1 a2, a0 = 1
FLAT: Section = (1.0, 0.0, 0.0, 0.0, 0.0)


@dataclass
class Band:
    frequency: float
    gain: float = 0.0
    q: float = 0.71
    on: bool = True


@dataclass
class GlobalEq:
    on: bool = True
    low_cut: float | None = None
    bands: list[Band] = field(default_factory=lambda: [Band(f) for f in (100.0, 500.0, 1000.0, 5000.0)])
    high_cut: float | None = None
    level: int = 50

    def check(self) -> None:
        frequencies = [f for f in (self.low_cut, self.high_cut, *(b.frequency for b in self.bands)) if f is not None]
        if len(self.bands) != 4 or not all(20 <= f <= 20_000 for f in frequencies):
            raise ValueError("needs four bands and frequencies of 20 Hz to 20 kHz")
        if not all(-20 <= b.gain <= 20 and 0.1 <= b.q <= 10 for b in self.bands) or not 0 <= self.level <= 100:
            raise ValueError("gain is -20..20 dB, Q 0.1..10, level 0..100")

    def sections(self) -> list[Section]:
        self.check()
        result = [cut(self.low_cut, high_pass=True)]
        result += [peak(b) for b in self.bands]
        result.append(cut(self.high_cut, high_pass=False))
        level = 10 ** ((self.level - 50) * 0.24 / 20)
        b0, b1, b2, a1, a2 = result[0]
        result[0] = (b0 * level, b1 * level, b2 * level, a1, a2)
        return result

    def loudest(self) -> float:
        """Highest gain in dB between 20 Hz and 20 kHz."""
        sections = self.sections()
        points = [20 * 1000 ** (n / 400) for n in range(401)] + [b.frequency for b in self.bands]
        return max(response(sections, f) for f in points)


def cut(frequency: float | None, high_pass: bool) -> Section:
    if frequency is None:
        return FLAT
    w = 2 * math.pi * frequency / RATE
    alpha, c = math.sin(w) / math.sqrt(2), math.cos(w)
    a0 = 1 + alpha
    side = (1 + c if high_pass else 1 - c) / 2 / a0
    return side, (-2 if high_pass else 2) * side, side, -2 * c / a0, (1 - alpha) / a0


def peak(band: Band) -> Section:
    if not band.on or band.gain == 0:
        return FLAT
    amount = 10 ** (band.gain / 40)
    w = 2 * math.pi * band.frequency / RATE
    alpha, c = math.sin(w) / (2 * band.q), math.cos(w)
    a0 = 1 + alpha / amount
    return (1 + alpha * amount) / a0, -2 * c / a0, (1 - alpha * amount) / a0, -2 * c / a0, (1 - alpha / amount) / a0


def response(sections: list[Section], frequency: float) -> float:
    """Gain in dB at one frequency."""
    z = cmath.exp(-2j * math.pi * frequency / RATE)
    total = 1.0
    for b0, b1, b2, a1, a2 in sections:
        total *= abs((b0 + b1 * z + b2 * z * z) / (1 + a1 * z + a2 * z * z))
    return 20 * math.log10(max(total, 1e-12))


def body(eq: GlobalEq) -> bytes:
    """Message body for OPCODE; the feedback terms are sent negated, as the filter loop adds them."""
    if eq.on and eq.loudest() > MAX_GAIN + 0.01:
        raise ValueError(f"all parts together may add at most {MAX_GAIN:g} dB")
    data = struct.pack("<I", eq.on)
    for b0, b1, b2, a1, a2 in eq.sections():
        data += struct.pack("<5f", b0, b1, b2, -a1, -a2)
    return data
