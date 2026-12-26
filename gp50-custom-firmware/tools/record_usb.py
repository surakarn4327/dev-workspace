"""Record the GP-50's USB audio to a WAV file. Only listens; sends nothing to the pedal.

python tools/record_usb.py                      list the inputs
python tools/record_usb.py SECONDS OUTPUT.wav   record from the GP-50
"""
import ctypes as C
import sys
import time
import wave
from ctypes import wintypes as W

RATE, CHANNELS, WIDTH = 44_100, 2, 2
DONE = 1


class Caps(C.Structure):
    _fields_ = [("mid", W.WORD), ("pid", W.WORD), ("version", W.UINT), ("name", W.WCHAR * 32),
                ("formats", W.DWORD), ("channels", W.WORD), ("reserved", W.WORD)]


class Format(C.Structure):
    _pack_ = 1
    _fields_ = [("tag", W.WORD), ("channels", W.WORD), ("rate", W.DWORD), ("bytes", W.DWORD),
                ("align", W.WORD), ("bits", W.WORD), ("extra", W.WORD)]


class Header(C.Structure):
    _fields_ = [("data", C.c_void_p), ("length", W.DWORD), ("recorded", W.DWORD), ("user", C.c_size_t),
                ("flags", W.DWORD), ("loops", W.DWORD), ("next", C.c_void_p), ("reserved", C.c_size_t)]


winmm = C.WinDLL("winmm")
winmm.waveInOpen.argtypes = [C.POINTER(W.HANDLE), W.UINT, C.POINTER(Format), C.c_size_t, C.c_size_t, W.DWORD]
winmm.waveInGetDevCapsW.argtypes = [C.c_size_t, C.POINTER(Caps), W.UINT]
for name in ("waveInPrepareHeader", "waveInUnprepareHeader", "waveInAddBuffer"):
    getattr(winmm, name).argtypes = [W.HANDLE, C.POINTER(Header), W.UINT]
for name in ("waveInStart", "waveInReset", "waveInClose"):
    getattr(winmm, name).argtypes = [W.HANDLE]


def check(code: int, what: str) -> None:
    if code:
        raise SystemExit(f"{what} failed: MMSYSERR {code}")


def inputs() -> list[str]:
    names = []
    for i in range(winmm.waveInGetNumDevs()):
        caps = Caps()
        check(winmm.waveInGetDevCapsW(i, C.byref(caps), C.sizeof(caps)), "waveInGetDevCaps")
        names.append(caps.name)
    return names


def record(device: int, seconds: float) -> bytes:
    align = CHANNELS * WIDTH
    fmt, handle = Format(1, CHANNELS, RATE, RATE * align, align, 8 * WIDTH, 0), W.HANDLE()
    check(winmm.waveInOpen(C.byref(handle), device, C.byref(fmt), 0, 0, 0), "waveInOpen")
    try:
        size = int(RATE * seconds) * align
        memory = C.create_string_buffer(size)
        header = Header(data=C.addressof(memory), length=size)
        check(winmm.waveInPrepareHeader(handle, C.byref(header), C.sizeof(header)), "waveInPrepareHeader")
        check(winmm.waveInAddBuffer(handle, C.byref(header), C.sizeof(header)), "waveInAddBuffer")
        check(winmm.waveInStart(handle), "waveInStart")
        end = time.monotonic() + seconds + 3
        while not header.flags & DONE and time.monotonic() < end:
            time.sleep(0.05)
        winmm.waveInReset(handle)
        winmm.waveInUnprepareHeader(handle, C.byref(header), C.sizeof(header))
        return memory.raw[: header.recorded]
    finally:
        winmm.waveInClose(handle)


def main() -> None:
    names = inputs()
    if len(sys.argv) < 3:
        print("\n".join(f"{i}: {n}" for i, n in enumerate(names)))
        return
    pedals = [i for i, n in enumerate(names) if "GP-50" in n]
    if not pedals:
        raise SystemExit(f"no GP-50 input among {names}")
    data = record(pedals[0], float(sys.argv[1]))
    with wave.open(sys.argv[2], "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(WIDTH)
        out.setframerate(RATE)
        out.writeframes(data)
    samples = memoryview(data).cast("h")
    print(f"{names[pedals[0]]}: {len(samples) / CHANNELS / RATE:.1f} s, peak {max(map(abs, samples), default=0) / 32768:.4f}")


if __name__ == "__main__":
    main()
