"""Moving sprites. `python anims.py win|win_back|win_stand|stall|nuat|tuk_blue|tuk_green [frame ...]`. ART_PPU px per metre (default 100), 24 fps."""
import sys
from people import *
from vehicles import *
which = sys.argv[1]; pick = [int(a) for a in sys.argv[2:]]
if which == 'win':
    sprite('win', lambda i: win(face(0, 0, 90, 0, 1.12), i / 24), pick or range(24), 3, 300, 300, .95)
elif which == 'win_back':
    sprite('win_back', lambda i: win(face(0, 0, -90, 0, 1.12), i / 24), pick or range(24), 3, 300, 300, .95)
elif which == 'win_stand':
    sprite('win_stand', lambda i: win(face(0, 0, 150, 0, 1.12)), [0], 3, 300, 300, .95)
elif which == 'stall':
    from stall import stall                                      # 30 frames at 12 fps
    sprite('stall', lambda i: stall(i / 30), pick or range(30), 4.6, 460, 460, 1.3, 12)
elif which == 'nuat':
    from nuat_track import POSES                                 # unique poses, 12 fps
    def sit(i):
        look, tilt, sip, blink = POSES[i]; box(I, -.2, .2, -.2, .2, 0, .055, 'woodl'); stool(0, 0, 'redp', .055); nuat(face(0, 0, 140, 0, 1.12), look, tilt, sip, blink)
    sprite('nuat', sit, [i for i in (pick or range(len(POSES))) if i < len(POSES)], 2.6, 260, 260, .7, 12)
else:
    def tuk(i):
        a = i / 10 * 6.28318; T = Matrix.Translation((0, 0, .006 * math.sin(a * 2))) @ at(0, 0, 90 if which == 'tuk_blue' else -90) @ Matrix.Rotation(.007 * math.sin(a), 4, 'Y')
        tuktuk(T, *(() if which == 'tuk_blue' else ('body_g', 'v_cream', 'roof_b')), roll=-i * 1.25664 * 3 / 5)
    sprite(which, tuk, pick or range(10), 5, 500, 400, .8)
