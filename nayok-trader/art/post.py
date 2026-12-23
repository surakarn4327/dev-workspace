"""Soft edge darkening and slight desaturation. Usage: post.py <name>"""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
D = os.environ.get('ART_OUT', os.path.dirname(os.path.abspath(__file__)) + '/out/')
D = os.path.join(D, '')
name = sys.argv[1]
b = Image.open(f'{D}{name}-beauty.png').convert('RGB')
n = np.asarray(Image.open(f'{D}{name}-norm.png').convert('RGB').filter(ImageFilter.GaussianBlur(.6)), float) / 255
gx = np.abs(np.roll(n, -1, 1) - np.roll(n, 1, 1)).max(2)
gy = np.abs(np.roll(n, -1, 0) - np.roll(n, 1, 0)).max(2)
e = np.clip((np.hypot(gx, gy) - .12) * 1.5, 0, 1)[..., None]
a = np.asarray(b, float) / 255
a = a * (1 - .55 * e) + np.array([.10, .08, .06]) * .55 * e
g = a.mean(2, keepdims=True)
a = g + (a - g) * .92
Image.fromarray((np.clip(a, 0, 1) * 255).astype('uint8')).save(f'{D}{name}.png')
