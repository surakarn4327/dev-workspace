"""Moving sprites. `python anims.py win|win_back|win_turn|stall|cook|nuat|tuk_blue|tuk_green [frame ...]`. ART_PPU px per metre (default 100).
People need a new pose for every screen refresh (60 a second), or they stutter next to the gliding tuk-tuks."""
import sys
from people import *
from vehicles import *
which = sys.argv[1]; pick = [int(a) for a in sys.argv[2:]]
if which == 'win':
    sprite('win', lambda i: win(face(0, 0, 90, 0, 1.12), i / 60), pick or range(60), 3, 300, 300, .95)
elif which == 'win_back':
    sprite('win_back', lambda i: win(face(0, 0, -90, 0, 1.12), i / 60), pick or range(60), 3, 300, 300, .95)
elif which == 'win_turn':                                        # 0-23 leaving walk, 24-47 returning walk, both ending in the standing pose
    def turn(i):
        t = (i % 24 + 1) / 24; e = t * t * (3 - 2 * t); a = 90 if i < 24 else 270; win(face(0, 0, a + (150 - a) * e, 0, 1.12), .3, e)
    sprite('win_turn', turn, pick or range(48), 3, 300, 300, .95)
elif which == 'stall':
    from stall import stall                                      # the cart; `cook` holds the part that moves
    sprite('stall', lambda i: stall(0), [0], 4.6, 460, 460, 1.3, 12)
elif which == 'cook':
    from stall import stall
    import json
    from cook_track import PHASES
    json.dump([round(p, 4) for p in PHASES], open(OUT + 'cook.json', 'w'))
    r = sc.render; r.use_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 130 / 690, 375 / 690, 1 - 450 / 690, 1 - 265 / 690
    sprite('cook', lambda i: stall(PHASES[i]), [i for i in (pick or range(len(PHASES))) if i < len(PHASES)], 4.6, 460, 460, 1.3, 12)
elif which == 'nuat':
    from nuat_track import POSES                                 # unique poses
    def sit(i):
        look, tilt, sip, blink = POSES[i]; box(I, -.2, .2, -.2, .2, 0, .055, 'woodl'); stool(0, 0, 'redp', .055); nuat(face(0, 0, 140, 0, 1.12), look, tilt, sip, blink)
    sprite('nuat', sit, [i for i in (pick or range(len(POSES))) if i < len(POSES)], 2.6, 260, 260, .7, 12)
else:
    def tuk(i):
        a = i / 10 * 6.28318; T = Matrix.Translation((0, 0, .006 * math.sin(a * 2))) @ at(0, 0, 90 if which == 'tuk_blue' else -90) @ Matrix.Rotation(.007 * math.sin(a), 4, 'Y')
        tuktuk(T, *(() if which == 'tuk_blue' else ('body_g', 'v_cream', 'roof_b')), roll=-i * 1.25664 * 3 / 5)
    sprite(which, tuk, pick or range(10), 5, 500, 400, .8)
