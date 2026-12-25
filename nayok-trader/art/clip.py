"""Motion test: composites sprites over the still background the way the game will. Writes out/clip.mp4."""
import math, os, random, subprocess
import numpy as np
from nuat_track import POSES, TRACK
from PIL import Image
D = os.path.join(os.environ.get('ART_OUT', os.path.dirname(os.path.abspath(__file__)) + '/out/'), '')
FPS, SECS, PPU, TGT = 24, 7, 100, (5.4, -4.6, 1.5)
bg = np.asarray(Image.open(D + 'bg.png').convert('RGB'), np.float32) / 255; H, W = bg.shape[:2]
def px(x, y, z):
    a, b, c = x - TGT[0], y - TGT[1], z - TGT[2]; return W / 2 + (a - b) * .70711 * PPU, H / 2 - ((a + b) * .70711 * .5 + c * .86603) * PPU
def load(n, k):
    o = []
    for i in range(k): a = np.asarray(Image.open(f'{D}{n}-{i:02d}.png'), np.float32) / 255; a = a.copy(); a[..., :3] *= a[..., 3:]; o.append(a)
    return o
def paste(im, s, cx, cy):
    h, w = s.shape[:2]; x0, y0 = cx - w / 2, cy - h / 2; ix, iy = int(np.floor(x0)), int(np.floor(y0)); fx, fy = x0 - ix, y0 - iy
    p = np.pad(s, ((1, 1), (1, 1), (0, 0))); q = (1 - fy) * ((1 - fx) * p[1:, 1:] + fx * p[1:, :-1]) + fy * ((1 - fx) * p[:-1, 1:] + fx * p[:-1, :-1])      # sub-pixel shift
    a, b, c, d = max(iy, 0), min(iy + h + 1, H), max(ix, 0), min(ix + w + 1, W)
    if a < b and c < d: q = q[a - iy:b - iy, c - ix:d - ix]; im[a:b, c:d] = im[a:b, c:d] * (1 - q[..., 3:]) + q[..., :3]
def puff(im, x, y, r, alpha, col=(.62, .61, .58)):
    a, b, c, d = max(int(y - 2 * r), 0), min(int(y + 2 * r), H), max(int(x - 2 * r), 0), min(int(x + 2 * r), W)
    if a >= b or c >= d: return
    yy, xx = np.mgrid[a:b, c:d]; m = alpha * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (r * r))[..., None]; im[a:b, c:d] = im[a:b, c:d] * (1 - m) + np.array(col) * m
man, blue, green = load('win', 24), load('tuk_blue', 10), load('tuk_green', 10); cart, nuat = load('stall', 30), load('nuat', len(POSES)); R = random.Random(2)
WALK = 2 * .29 / .6 * 1.12 / 24; DRIVE = .25 * 1.25664 * 3 / 5        # metres per frame, matched to the feet and the wheels
jit = [(R.uniform(-1, 1), R.uniform(.7, 1.3)) for _ in range(400)]
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', D + 'clip.mp4'], stdin=subprocess.PIPE)
def smoke(im, f, pos, back):
    for e in range(max(0, (f - 33) // 2 * 2), f + 1, 2):
        age = (f - e) / 34; j = jit[e]; x, y = px(pos(e) + back, (YB if back > 0 else YG) + .35, .1 + age * .9)
        puff(im, x + j[0] * 14 * age, y, (5 + 24 * age) * j[1], .30 * (1 - age) ** 1.4)
def steam(im, f):
    for e in range((f - 43) // 2 * 2, f + 1, 2):
        age = (f - e) / 44; j = jit[e % 400]; lifted = 14 < (e // 2) % 30 < 26; x, y = px(9.61 + .06 * j[0], -2.957, 1.36 + .95 * age)
        puff(im, x + 9 * math.sin(e * .7 + age * 3) * age - 16 * age * age, y, (6 + 20 * age) * j[1], (.62 if lifted else .4) * (1 - age) ** 1.2 * min(1, age * 8), (.93, .92, .89))
YB, YG = -8.2, -5.7
for f in range(FPS * SECS):
    im = bg.copy(); x, y = px(10.0, -2.95, 1.3); paste(im, cart[f // 2 % 30], x, y); steam(im, f); x, y = px(1.9, -2.5, .7); paste(im, nuat[TRACK[f // 2 % len(TRACK)]], x, y)
    x, y = px(3.1 - WALK * f, -3.55, .95); paste(im, man[f % 24], x, y)
    g = lambda q: -8 + DRIVE * (q - 4); b = lambda q: 18.5 - DRIVE * (q - 22)
    smoke(im, f, g, -1.4); x, y = px(g(f), YG, .6); paste(im, green[f % 10], x, y)
    smoke(im, f, b, 1.4); x, y = px(b(f), YB, .6); paste(im, blue[f % 10], x, y)
    fr = (np.clip(im, 0, 1) * 255).astype('uint8'); ff.stdin.write(fr.tobytes())
    if f in (18, 66, 96, 142): Image.fromarray(fr).save(f'{D}clip-{f:03d}.png')
ff.stdin.close(); ff.wait()
