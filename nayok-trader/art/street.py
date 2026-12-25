"""The street corner with its regulars. `python street.py` = everything, `python street.py bg` = without the moving ones."""
import sys
from shophouse import *
from people import *
from vehicles import *
from stall import stall
z = 1.12
if sys.argv[1:] != ['bg']:
    stall(None, Matrix.Translation((10.0, -2.95, 0))); box(I, 1.7, 2.1, -2.7, -2.3, 0, .055, 'woodl'); stool(1.9, -2.5, 'redp', .055); nuat(face(1.9, -2.5, 140, 0, z))
    win(face(3.2, -3.45, 150, 0, z)); tuktuk(at(4.6, -8.2, 90, 1.0, -.2)); tuktuk(at(9.2, -5.7, -90, 1.0, -.2), 'body_g', 'v_cream', 'roof_b')
render('street' if sys.argv[1:] != ['bg'] else 'bg', (5.4, -4.6, 1.5), 13, 1300, 18, .72)
