"""Baked skin of a rigged person to webp. Usage: skin.py win"""
import os, sys
import numpy as np
from PIL import Image
D = os.path.join(os.environ['ART_OUT'], ''); OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/public/art/'
for n in sys.argv[1:]: Image.fromarray(np.load(f'{D}{n}_skin.npy')).save(f'{OUT}{n}_skin.webp', quality=90, method=6)
