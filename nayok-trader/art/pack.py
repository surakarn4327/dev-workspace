"""Pack rendered frames into web sheets: public/art/*.webp + src/street/art.json. Run post.py on every frame first."""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nuat_track import LOOK0, LOOKS, POSES, REST, SIPS, STEP, TALK
D = os.path.join(os.environ['ART_OUT'], ''); ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = ROOT + '/public/art/'
meta = {'ppu': 150, 'sheets': {}, 'cookPhases': json.load(open(D + 'cook.json')), 'nuat': dict(look0=LOOK0, step=STEP, looks=LOOKS, sips=SIPS, rest=REST, talk=TALK)}
MOVES = (140, 275, 365, 440)                                    # the only part of the stall picture that changes while she cooks
bg = Image.open(D + 'scene.png').convert('RGB'); bg.save(OUT + 'scene.webp', quality=88, method=6); meta['scene'] = {'w': bg.width, 'h': bg.height}
# drought: one plate to fade in, and the things people put out, cut from the full drought picture
dry = Image.open(D + 'dry.png').convert('RGB'); dry.save(OUT + 'dry.webp', quality=88, method=6); full = Image.open(D + 'drought.png').convert('RGB')
d = np.abs(np.asarray(full, float) - np.asarray(dry, float)).max(2); meta['props'] = {}
for name, at, (x0, y0, x1, y1) in (('video', .3, (1440, 480, 2140, 1360)), ('tank', .45, (420, 1580, 1260, 2060)), ('tape', .6, (0, 720, 420, 1600)), ('salon', .75, (2300, 80, 3000, 1000)), ('fry', .85, (3100, 0, 3600, 620))):
    m = Image.fromarray(((d[y0:y1, x0:x1] > 9) * 255).astype('uint8')).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    im = full.crop((x0, y0, x1, y1)).convert('RGBA'); im.putalpha(m); b = m.getbbox()
    im.crop(b).save(OUT + f'prop_{name}.webp', quality=88, method=6, alpha_quality=95); meta['props'][name] = dict(at=at, x=x0 + b[0], y=y0 + b[1], w=b[2] - b[0], h=b[3] - b[1])
for name, n in dict(win=60, win_back=60, win_turn=48, stall=1, cook=len(meta['cookPhases']), nuat=len(POSES), tuk_blue=10, tuk_green=10).items():
    fr = [Image.open(f'{D}{name}-{i:02d}.png').convert('RGBA') for i in range(n)]
    a = np.max([np.asarray(f)[..., 3] for f in fr], 0) > 2; ys, xs = np.where(a); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if name == 'cook': x0, y0, x1, y1 = MOVES
    w, h = int(x1 - x0), int(y1 - y0)
    cols = min(n, max(1, 3600 // (w + 2))); sheet = Image.new('RGBA', (cols * (w + 2), -(-n // cols) * (h + 2)))
    for i, f in enumerate(fr): sheet.paste(f.crop((x0, y0, x1, y1)), (i % cols * (w + 2) + 1, i // cols * (h + 2) + 1))
    sheet.save(OUT + name + '.webp', quality=88, method=6, alpha_quality=95)
    meta['sheets'][name] = dict(n=n, cols=cols, w=w, h=h, ox=int(x0) - fr[0].width / 2, oy=int(y0) - fr[0].height / 2)
json.dump(meta, open(ROOT + '/src/street/art.json', 'w'), indent=1); print(meta['scene'], {k: (v['w'], v['h'], v['cols']) for k, v in meta['sheets'].items()})
