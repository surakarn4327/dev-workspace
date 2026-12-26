"""Try hiding the drop at each preset change in a recording, on the computer only.

python tools/preview_fill.py score RECORDING.wav            fill made-up gaps where the true sound is known
python tools/preview_fill.py render RECORDING.wav OUT_DIR   write before/after files

The filler uses only sound from before the drop, as the pedal would have to.
"""
import math
import random
import sys
import wave
from array import array
from pathlib import Path

import find_gaps

RATE = 44_100
MS = RATE / 1000
FADE = int(4 * MS)         # crossfade from the filler into the new sound
LEAD = int(4 * MS)         # start this long before the level is seen to drop
TRAIL = int(1 * MS)
JOIN = int(1 * MS)          # crossfade from the old sound into the filler
ORDER, WINDOW = 128, 2048  # for the prediction method, kept only for comparison


def burg(x: list[float], order: int) -> list[float]:
    """Linear prediction weights: x[n] ~ sum(w[k] * x[n-1-k]). Always stable, so the filler cannot blow up."""
    f, b, a = x[1:], x[:-1], [1.0]
    for _ in range(order):
        den = sum(p * p for p in f) + sum(q * q for q in b)
        if den <= 1e-9:
            break
        k = -2 * sum(p * q for p, q in zip(f, b)) / den
        padded = a + [0.0]
        a = [p + k * q for p, q in zip(padded, reversed(padded))]
        f, b = [p + k * q for p, q in zip(f, b)][1:], [q + k * p for p, q in zip(f, b)][:-1]
    return [-v for v in a[1:]]


def predict(past: list[float], count: int, order: int = ORDER, window: int = WINDOW) -> list[float]:
    weights = burg(past[-window:], order)
    line = past[-len(weights):] if weights else []
    for _ in range(count):
        line.append(sum(w * v for w, v in zip(weights, reversed(line[-len(weights):]))) if weights else 0.0)
    return line[len(weights):]


def best_lag(past: list[float]) -> int:
    """How far back the sound was most like its last 10 ms. Far enough that the filler never has to loop."""
    n = int(10 * MS)
    tail = past[-n:]

    def match(lag: int) -> float:
        seg = past[-n - lag:-lag]
        return sum(map(float.__mul__, tail, seg)) / math.sqrt(sum(map(float.__mul__, seg, seg)) + 1e-9)

    return max(range(int(26 * MS), int(60 * MS)), key=match)


def repeat(past: list[float], count: int) -> list[float]:
    lag = best_lag(past)
    return past[-lag:][:count]


def read(path: str) -> list[list[float]]:
    with wave.open(path, "rb") as source:
        if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (RATE, 2, 2):
            raise SystemExit("needs a 44.1 kHz 16-bit stereo recording")
        data = array("h", source.readframes(source.getnframes()))
    return [list(map(float, data[c::2])) for c in (0, 1)]


def write(path: Path, channels: list[list[float]], gain: float = 1.0) -> None:
    out = array("h", [0]) * (2 * len(channels[0]))
    for c in (0, 1):
        out[c::2] = array("h", (max(-32768, min(32767, round(v * gain))) for v in channels[c]))
    with wave.open(str(path), "wb") as target:
        target.setnchannels(2)
        target.setsampwidth(2)
        target.setframerate(RATE)
        target.writeframes(out.tobytes())


def drops(path: str) -> list[tuple[int, int]]:
    return [(int(g[0] * MS) - LEAD, int((g[0] + g[1]) * MS) + TRAIL)
            for g in find_gaps.gaps(find_gaps.levels(path), 0.5) if g[1] >= 7]


def fill(channels: list[list[float]], start: int, end: int) -> None:
    """Replay earlier sound over the drop, faded in and out so both joins are smooth."""
    lag = best_lag([p + q for p, q in zip(*(c[start - 4096:start] for c in channels))])
    count = end - start + FADE
    if count > lag:
        raise SystemExit("the drop is longer than the replayed sound")
    for channel in channels:
        made = channel[start - lag:start - lag + count]
        for i, v in enumerate(made):
            old, new = max(0.0, 1 - i / JOIN), max(0.0, (start + i - end) / FADE)
            if new:
                channel[start + i] = v * math.cos(new * math.pi / 2) + channel[start + i] * math.sin(new * math.pi / 2)
            else:
                channel[start + i] = v * (1 - old) + channel[start + i] * old


def score(path: str) -> None:
    channel = read(path)[0]
    real, count, rng, spots = drops(path), int(17 * MS), random.Random(1), []
    while len(spots) < 30:
        at = rng.randrange(RATE, len(channel) - RATE)
        level = math.sqrt(sum(v * v for v in channel[at:at + count]) / count)
        if level > 250 and all(abs(at - s) > RATE // 5 for s, _ in real):
            spots.append(at)
    ways = {"silence": lambda past: [0.0] * count, "repeat": lambda past: repeat(past, count)}
    for order, window in ((32, 1024), (64, 1024), (128, 2048), (256, 4096)):
        ways[f"predict {order}/{window}"] = lambda past, o=order, w=window: predict(past, count, o, w)
    print("30 made-up gaps of 17 ms; error 0 dB = as wrong as silence; level = filler vs true sound")
    third = count // 3
    for name, way in ways.items():
        errors, levels = [[], [], []], []
        for at in spots:
            true, made = channel[at:at + count], way(channel[at - 4096:at])
            for part in range(3):
                span = range(part * third, (part + 1) * third)
                errors[part].append(10 * math.log10(sum((true[i] - made[i]) ** 2 for i in span)
                                                    / (sum(true[i] ** 2 for i in span) + 1e-9) + 1e-9))
            levels.append(20 * math.log10(math.sqrt((sum(v * v for v in made) + 1e-3) / sum(v * v for v in true))))
        middle = [sorted(e)[len(e) // 2] for e in errors]
        print(f"  {name:18s} error early/mid/late {middle[0]:6.1f} {middle[1]:6.1f} {middle[2]:6.1f} dB"
              f"   level {sorted(levels)[len(levels) // 2]:6.1f} dB")


def render(path: str, folder: str) -> None:
    before, out = read(path), Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    after, found = [list(c) for c in before], drops(path)
    for start, end in found:
        fill(after, start, end)
    gain = 0.8 * 32768 / max(max(map(abs, c)) for c in before)
    write(out / "1_before.wav", before, gain)
    write(out / "2_after.wav", after, gain)
    pairs, rest = [[], []], [0.0] * int(0.5 * RATE)
    for start, _ in found:
        for version in (before, after):
            for c in (0, 1):
                pairs[c] += version[c][start - RATE:start + RATE] + rest
        for c in (0, 1):
            pairs[c] += rest
    write(out / "3_before-then-after_each-change.wav", pairs, gain)
    for name in ("1_before.wav", "2_after.wav"):
        level = find_gaps.levels(str(out / name))
        lows = []
        for start, end in found:
            a, b = int(start / MS), int(end / MS) + 5
            sides = sorted(level[a - 40:a]), sorted(level[b:b + 40])
            lows.append(min(level[a:b]) / min(sides[0][20], sides[1][20]))
        steps = [max(abs(q - p) for p, q in zip(data[c][s:e], data[c][s + 1:e]))
                 / max(abs(q - p) for p, q in zip(data[c][s - 1764:s], data[c][s - 1763:s]))
                 for data in (read(str(out / name)),) for s, e in ((s, e + 2 * FADE) for s, e in found) for c in (0, 1)]
        print(name, f"largest sample step in a drop: {max(steps):.1f}x the largest just before it")
        print(name, "lowest level in each drop:", " ".join(f"{v:.0%}" for v in lows))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "score":
        score(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "render":
        render(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
