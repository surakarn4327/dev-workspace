"""Lung Nuat's 7 s act: stares at the rider walking by, shakes his head, sips his coffee. TRACK[k] indexes POSES at 12 fps."""
import math
def _e(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
def _pose(t):
    wx, wy = 3.1 - 1.083 * t - 1.9, -3.55 + 2.5; a = math.radians(140); lx, ly = wx * math.cos(a) + wy * math.sin(a), -wx * math.sin(a) + wy * math.cos(a)
    follow = max(-1.0, min(.8, math.atan2(-lx, ly))); k = _e(3.3, 3.8, t); look = follow * (1 - k) - .3 * k; tilt = -.05
    if 3.8 < t < 4.6: look += .2 * math.sin((t - 3.8) / .8 * math.pi * 4)
    sip = _e(4.7, 5.2, t) * (1 - _e(6.3, 6.8, t)); look += .3 * sip; tilt -= .1 * sip
    blink = int(any(abs(t - b) < .06 for b in (2.0, 4.25, 5.75)))
    return round(look / .04) * .04, round(tilt / .03) * .03, round(sip / .08) * .08, blink
_all = [_pose(k / 12) for k in range(84)]; POSES = list(dict.fromkeys(_all)); TRACK = [POSES.index(p) for p in _all]
