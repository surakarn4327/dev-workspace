"""The same corner in a long drought. Same layout as block.py, so the game can fade between them. Usage: drought.py [px per metre] [x0 y0 x1 y1]
NOPROPS=1 leaves out shutters, signs, tank and buckets: the game fades that plate in and adds the props one by one (see pack.py)."""
import os, sys
import kit
kit.WILT = .68; kit.SUN = (4.5, (1, .88, .68)); kit.SKY = ((.76, .73, .64, 1), .74)
from block import *
from road import *
M['fol'] = plain('fol', '#a08a45', .9); M['fol2'] = plain('fol2', '#7d6335', .9)
s = N('mud'); v = s.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); s.l(s.pos((5.5, 5.5, 5.5)), v.inputs['Vector']); r = s.n('MapRange'); r.inputs[1].default_value = .09; r.inputs[2].default_value = .03; s.l(v.outputs[0], r.inputs[0])
M['water'] = s.done(s.mix(r.outputs[0], s.mix(s.noise((1.5, 1.5, 1.5), .3, .7), rgb('#a08a64'), rgb('#86704e')), rgb('#3f3222')), .95); M['wet'] = plain('wetdry', '#7d6b4d', .95)
def dust(name, top, side):
    """Lay pale dust on a finished material, mostly on faces that look up."""
    t = M[name].node_tree; b = t.nodes.get('Principled BSDF')
    if not b: return
    col = b.inputs['Base Color']; old = col.links[0].from_socket if col.links else None
    g = t.nodes.new('ShaderNodeNewGeometry'); x = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(g.outputs['Normal'], x.inputs[0])
    m = t.nodes.new('ShaderNodeMapRange'); m.inputs[1].default_value = .2; m.inputs[2].default_value = .9; m.inputs[3].default_value = side; m.inputs[4].default_value = top; t.links.new(x.outputs[2], m.inputs[0])
    q = t.nodes.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value = .7; q.inputs['Detail'].default_value = 6; t.links.new(g.outputs['Position'], q.inputs['Vector'])
    k = t.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; w = t.nodes.new('ShaderNodeMapRange'); w.inputs[1].default_value = .3; w.inputs[2].default_value = .65; w.inputs[3].default_value = .45; t.links.new(q.outputs[0], w.inputs[0]); t.links.new(m.outputs[0], k.inputs[0]); t.links.new(w.outputs[0], k.inputs[1])
    n = t.nodes.new('ShaderNodeMixRGB'); n.inputs[2].default_value = rgb('#ab9672')
    if old: t.links.new(old, n.inputs[1])
    else: n.inputs[1].default_value = col.default_value
    t.links.new(k.outputs[0], n.inputs[0]); t.links.new(n.outputs[0], col)
for name in list(M):
    if name in ('water', 'wet', 'fol', 'fol2', 'pane', 'inside', 'glass', 'fur', 'furd', 'furw') or name.startswith('s_'): continue
    dust(name, *((.46, .16) if name in ('road', 'walk', 'patch', 'mark', 'kerbr', 'kerbw', 'conc', 'concd') else (.34, .1)))
def shut(T, i, flip, paper=True):
    """Pull the shutter down in front of shop i."""
    u = i * W
    for k in range(22): box(T, u + .18, u + W - .18, -.24, -.19 + .025 * (k % 2), .14 + .15 * k, .14 + .15 * (k + 1), 'shut')
    if paper: plate(T, u + 1.3, u + 2.6, 4.42, 5.3, .7, 'seng', flip, .03)   # tied to the balcony, above the awning
before = {m: len(g[1]) for m, g in G.items()}
for i in (1, 3, 5): shut(A, i, False)
for i in (0, 2): shut(B, i, True)
# the queue for water: buckets hold their owners' places
c = Vector((-2.7, -1.4, 0))
for a, b in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)): tube(c + Vector((a, b, 0)), c + Vector((a, b, .75)), .05, 'iron', 8)
box(I, c.x - .65, c.x + .65, c.y - .65, c.y + .65, .72, .8, 'woodl'); SMOOTH.add('tank'); M['tank'] = plain('tank', '#3a6a94', .5); dust('tank', .5, .16)
loft(I, [c + Vector((0, 0, z)) for z in (.8, .86, 1.9, 2.02, 2.1)], [(.62, .62), (.66, .66), (.66, .66), (.5, .5), (.2, .2)], 'tank', 28)
for z in (1.1, 1.4, 1.7): tube(c + Vector((0, 0, z)), c + Vector((0, 0, z + .04)), .68, 'tank', 28)
tube(c + Vector((.6, 0, .92)), c + Vector((.8, 0, .92)), .03, 'steel', 8); tube(c + Vector((.79, 0, .93)), c + Vector((.79, 0, .82)), .03, 'steel', 8)
q = Vector((-1, -1, 0)).normalized(); x = Vector((1, -1, 0)).normalized(); o = c + q * .69
quad(I, [o + x * a + Vector((0, 0, z)) for a, z in ((-.42, 1.18), (.42, 1.18), (.42, 1.72), (-.42, 1.72))], 's_nowater', [(0, 0), (1, 0), (1, 1), (0, 1)])
Q = random.Random(4)
for i in range(11):
    p = Vector((-1.7 + i * .42, -1.55 + Q.uniform(-.07, .07), 0)); m = ('redp', 'bluep', 'yell', 'cloth2', 'cloth3')[i % 5]
    if i % 4 == 3: box(I, p.x - .13, p.x + .13, p.y - .09, p.y + .09, 0, .4, 'framew'); tube(p + Vector((.06, 0, .4)), p + Vector((.06, 0, .46)), .03, 'redp', 8)
    else:
        tube(p, p + Vector((0, 0, .3)), .125, m, 16, .165); tube(p + Vector((0, 0, .301)), p + Vector((0, 0, .303)), .15, 'inside', 16)
        for k in range(6): a, b = k * math.pi / 6, (k + 1) * math.pi / 6; tube(p + Vector((.16 * math.cos(a), .05, .3 + .13 * math.sin(a))), p + Vector((.16 * math.cos(b), .05, .3 + .13 * math.sin(b))), .008, 'steel', 4)
if os.environ.get('NOPROPS'):
    for m, g in G.items(): n = before.get(m, 0); del g[1][n:], g[2][n:]
for i in range(420):   # fallen leaves, thicker by the shop fronts and the kerb
    a = Q.uniform(-4, 24); b = Q.choice((Q.uniform(-2.2, -.6), Q.uniform(-4.1, -3.6), Q.uniform(-4.1, -.6), Q.uniform(-9.4, -4.5), Q.uniform(-13, -10))); z = -.185 if -9.6 < b < -4.4 else .012
    t = Q.uniform(0, 6.28); l = Q.uniform(.04, .09); d = Vector((math.cos(t), math.sin(t), 0)) * l; e = Vector((-d.y, d.x, 0)) * .45; p = Vector((a, b, z)); add(Q.choice(('fol', 'fol2')), [p - d, p + e + Vector((0, 0, .02)), p + d, p - e], [(0, 1, 2, 3)])
K = int(sys.argv[1]) if len(sys.argv) > 1 else 150
name = 'dry' if os.environ.get('NOPROPS') else 'drought'
if len(sys.argv) > 5:   # x0 y0 x1 y1 in pixels: re-render only that rectangle
    a0, b0, a1, b1 = map(int, sys.argv[2:6]); g = sc.render; g.use_border = True; name = 'drought-patch'
    g.border_min_x, g.border_max_x, g.border_min_y, g.border_max_y = a0 / (24 * K), a1 / (24 * K), 1 - b1 / (15 * K), 1 - b0 / (15 * K)
render(name, (5.4, -4.6, 4.387), 24, 24 * K, 16, 15 / 24)
