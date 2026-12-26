"""Find sudden drops in a recording of preset changes and print how long each lasts.

python tools/find_gaps.py RECORDING.wav
"""
import math
import sys
import wave
from array import array

STEP_MS = 1.0      # level is measured every millisecond
LOUD = 0.004       # quieter playing than this is ignored
CONTEXT = 40       # ms of sound before a drop that sets the reference level
LONGEST = 400      # ms; a longer quiet stretch is a pause in playing


def levels(path: str) -> list[float]:
    """RMS per millisecond over a 3 ms window, both channels together."""
    with wave.open(path, "rb") as source:
        channels, rate = source.getnchannels(), source.getframerate()
        if source.getsampwidth() != 2:
            raise SystemExit("needs a 16-bit recording")
        samples = array("h", source.readframes(source.getnframes()))
    count = int(len(samples) / channels / rate * 1000 / STEP_MS)
    edges = [int(i * rate * STEP_MS / 1000) * channels for i in range(count + 1)]  # exact, so times do not drift
    power = [sum(v * v for v in samples[a:b]) / (b - a) for a, b in zip(edges, edges[1:])]
    return [math.sqrt(sum(power[max(0, i - 1):i + 2]) / len(power[max(0, i - 1):i + 2])) / 32768
            for i in range(len(power))]


def gaps(level: list[float], depth: float) -> list[tuple[int, int, float, float, float]]:
    """(start, length, level before, lowest, level after) of each fast drop below `depth` of the level before."""
    found, i = [], CONTEXT
    while i < len(level) - 1:
        before = sorted(level[i - CONTEXT:i])[CONTEXT // 2]
        fast = level[i] < depth * before and min(level[i - 8:i - 4]) > 0.6 * before
        if before < LOUD or not fast:
            i += 1
            continue
        end = i
        while end < len(level) and end - i < LONGEST and level[end] < depth * before:
            end += 1
        if end - i < LONGEST and end < len(level):
            after = sorted(level[end:end + CONTEXT])
            found.append((i, end - i, before, min(level[i:end]), after[len(after) // 2]))
        i = end + CONTEXT
    return found


def main() -> None:
    level = levels(sys.argv[1])
    for depth in (0.5, 0.25):
        print(f"below {depth:.0%} of the level before:")
        for start, length, before, lowest, after in gaps(level, depth):
            print(f"  {start / 1000:7.2f} s  {length:4d} ms  before {before:.4f}  lowest {lowest:.4f}  after {after:.4f}")


if __name__ == "__main__":
    main()
