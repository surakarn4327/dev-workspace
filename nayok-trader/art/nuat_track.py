"""Lung Nuat's rendered poses, one per screen refresh of movement: a sweep of looks, a sip, and blinks at the places he rests."""
LOOK0, STEP, LOOKS, SIPS = -.6, .025, 57, 28
REST, TALK = -.3, -.075
def _s(x): return x * x * (3 - 2 * x)
def _sip(k): return REST * (1 - _s(k)), -.06 - .09 * _s(k), _s(k)
POSES = [(LOOK0 + STEP * i, -.06, 0, 0) for i in range(LOOKS)] + [(*_sip(i / (SIPS - 1)), 0) for i in range(SIPS)] + [(REST, -.06, 0, 1), (TALK, -.06, 0, 1), (*_sip(1), 1)]
