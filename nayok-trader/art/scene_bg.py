"""Still background of the playable corner: 24 x 15 m around VIEW. Usage: scene_bg.py [px per metre]"""
import sys
from block import *
from road import *
K = int(sys.argv[1]) if len(sys.argv) > 1 else 150
render('scene', (5.4, -4.6, 4.387), 24, 24 * K, 16, 15 / 24)
