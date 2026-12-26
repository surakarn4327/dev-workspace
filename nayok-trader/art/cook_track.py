"""Phases of Pa Somsri's 3 s loop worth rendering: close together where she moves fast, far apart where she holds still."""
from people import cook
STEP_PX = 1.7
def _px(a, b): return 168 * (abs(a[0] - b[0]) + abs(a[3] - b[3]) + .14 * abs(a[1] - b[1]) + .14 * abs(a[2] - b[2]))
PHASES, _last = [0.0], cook(0)
for _k in range(1, 3000):
    if _px(cook(_k / 3000), _last) >= STEP_PX: PHASES.append(_k / 3000); _last = cook(_k / 3000)
