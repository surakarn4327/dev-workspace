"""Re-render one rectangle of the still scene after a small change. Usage: scene_patch.py x0 y0 x1 y1 (pixels at 150 per metre).
Writes scene-patch-*.png at full size; run post.py scene-patch, then paste the rectangle into scene.png."""
import sys
from block import *
x0, y0, x1, y1 = map(int, sys.argv[1:5]); W0, H0 = 3600, 2250; b = sc.render
b.use_border = True; b.border_min_x, b.border_max_x, b.border_min_y, b.border_max_y = x0 / W0, x1 / W0, 1 - y1 / H0, 1 - y0 / H0
render('scene-patch', (5.4, -4.6, 4.387), 24, W0, 16, 15 / 24)
