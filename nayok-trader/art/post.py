"""Soft edge darkening and slight desaturation. Usage: post.py <name> [...]; names may be sprite frames."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
D = os.path.join(os.environ.get('ART_OUT', os.path.dirname(os.path.abspath(__file__)) + '/out/'), '')
for name in sys.argv[1:]:
    b = np.asarray(Image.open(f'{D}{name}-beauty.png').convert('RGBA'), float) / 255
    n = np.asarray(Image.open(f'{D}{name}-norm.png').convert('RGBA').convert('RGB').filter(ImageFilter.GaussianBlur(.6)), float) / 255
    gx = np.abs(np.roll(n, -1, 1) - np.roll(n, 1, 1)).max(2)
    gy = np.abs(np.roll(n, -1, 0) - np.roll(n, 1, 0)).max(2)
    e = np.clip((np.hypot(gx, gy) - .12) * 1.5, 0, 1)[..., None]
    a = b[..., :3] * (1 - .55 * e) + np.array([.10, .08, .06]) * .55 * e
    g = a.mean(2, keepdims=True)
    a = np.clip(g + (a - g) * .92, 0, 1)
    b[..., 3] = np.clip((b[..., 3] - .06) / .94, 0, 1) if b[..., 3].min() < 1 else 1      # drop the faint all-over ground shade
    out = a if b[..., 3].min() == 1 else np.concatenate([a, b[..., 3:]], 2)
    Image.fromarray((out * 255).astype('uint8')).save(f'{D}{name}.png')
