"""Vehicles. Local frame: x = right, y = forward, z = up, origin on the ground."""
from kit import *
from people import driver

def gloss(name, h, rough=.28, metal=0, dirt=.45):
    """Painted metal: road dust low down, small chips, soft reflections."""
    s = N(name); c = rgb(h); a = s.mix(s.noise((3, 3, 3), .35, .7), tuple(v * .72 for v in c[:3]) + (1,), c)
    a = s.mix(s.mul(s.noise((9, 9, 9), .66, .7, 8), .7), a, rgb('#5b3c2a'))
    z = s.n('SeparateXYZ'); g = s.n('NewGeometry'); s.l(g.outputs['Position'], z.inputs[0]); r = s.n('MapRange'); r.inputs[1].default_value = .75; r.inputs[2].default_value = .1; s.l(z.outputs[2], r.inputs[0])
    a = s.mix(s.mul(r.outputs[0], .45), a, rgb('#75664e')); a = s.mix(s.mul(s.ao(.12, .3, .95), dirt), a, rgb('#1f1914'))
    M[name] = s.done(a, rough, metal); SMOOTH.add(name)
for k, h in dict(v_red='#a02a20', v_blue='#24508a', v_black='#25262a', v_green='#2d6a4c', v_yellow='#d0a02c', v_cream='#ddd3b8').items(): gloss(k, h)
gloss('chrome', '#b9b9b4', .22, .85); gloss('alloy', '#8c8a84', .45, .6); gloss('rubber', '#1c1b1a', .85); gloss('vinyl', '#26211f', .5); gloss('vinylr', '#8f2a22', .45)
gloss('lens', '#e8e4d2', .1, 0, .2); gloss('amber', '#d9781c', .2, 0, .2); gloss('lampr', '#b01d15', .2, 0, .2); gloss('petal', '#e8e2cf', .8, 0, .2); gloss('petal2', '#d8a526', .8, 0, .2)
s = N('pane'); M['pane'] = s.done(rgb('#a9c0bd'), .08); s.b.inputs['Alpha'].default_value = .1

def ring(T, c, R_, r, mat, n=36, m=10, a0=0, a1=360, wide=1):
    """Torus (or arc) around the x axis; wide stretches the section sideways."""
    c = Vector(c); full = a1 - a0 >= 360; q = n if full else n + 1; v = []
    for i in range(q):
        a = math.radians(a0 + (a1 - a0) * i / n)
        for j in range(m):
            b = 6.28318 * j / m; d = R_ + r * math.cos(b); v.append(T @ (c + Vector((r * wide * math.sin(b), d * math.cos(a), d * math.sin(a)))))
    add(mat, v, [(i * m + j, i * m + (j + 1) % m, ((i + 1) % q) * m + (j + 1) % m, ((i + 1) % q) * m + j) for i in range(n) for j in range(m)])
def bar(T, pts, r, mat, k=6): loft(T, pts, [(r, r)] * len(pts), mat, 8, k=k)
def wheel(T, c, R_=.28, r=.045, spokes=18, hub='alloy'):
    x, y, z = c; ring(T, c, R_ - r, r, 'rubber', wide=1.05); ring(T, c, R_ - 2 * r, .014, 'chrome', wide=2.2)
    tube(T3(T, (x - .055, y, z)), T3(T, (x + .055, y, z)), .055 if spokes else .1, hub, 16)
    for i in range(spokes):
        a = 6.28318 * i / spokes; s_ = .04 * (-1) ** i; b = a + .25 * (-1) ** (i // 2)
        tube(T3(T, (x + s_, y + .05 * math.cos(a), z + .05 * math.sin(a))), T3(T, (x, y + (R_ - 2 * r) * math.cos(b), z + (R_ - 2 * r) * math.sin(b))), .0045, 'chrome', 4)
    if not spokes: tube(T3(T, (x - .045, y, z)), T3(T, (x + .045, y, z)), R_ - 2 * r, 'chrome', 24); tube(T3(T, (x - .06, y, z)), T3(T, (x + .06, y, z)), .07, 'alloy', 14)

def bike(x, y, ang, col='v_red', basket=False, shield='v_cream'):
    """90s Thai underbone step-through. ang is the heading in radians from +x."""
    T = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(ang - math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.radians(-7), 4, 'Y')
    F, B = (0, .63, .28), (0, -.58, .28); wheel(T, F); wheel(T, B)
    ring(T, F, .325, .013, col, 18, 8, 25, 165, 5.5); ring(T, B, .33, .014, 'vinyl', 18, 8, 60, 215, 5)
    for s_ in (-1, 1):
        bar(T, [(s_ * .075, .63, .28), (s_ * .075, .53, .5), (s_ * .065, .45, .72)], .021, 'chrome')
        bar(T, [(s_ * .04, .4, .95), (s_ * .17, .37, 1.0), (s_ * .24, .32, 1.02)], .015, 'chrome'); bar(T, [(s_ * .23, .33, 1.02), (s_ * .35, .25, 1.01)], .021, 'rubber')
        bar(T, [(s_ * .2, .39, 1.0), (s_ * .33, .33, .99)], .007, 'chrome')
        bar(T, [(s_ * .2, .35, 1.01), (s_ * .24, .36, 1.13), (s_ * .27, .34, 1.2)], .007, 'chrome'); ball(T, (s_ * .275, .335, 1.235), (.055, .014, .038), 'vinyl', 14); ball(T, (s_ * .275, .326, 1.235), (.047, .01, .031), 'chrome', 14)
        ball(T, (s_ * .135, .47, .9), (.035, .035, .025), 'amber', 12); ball(T, (s_ * .1, -.86, .7), (.028, .03, .022), 'amber', 10)
        bar(T, [(s_ * .115, -.57, .3), (s_ * .11, -.49, .68)], .014, 'chrome')
        for i in range(9): t = i / 9; ring(T @ Matrix.Translation((s_ * .113, -.55 + .05 * t, .4 + .22 * t)) @ Matrix.Rotation(1.571, 4, 'Y'), (0, 0, 0), .027, .006, 'chrome', 12, 5)
        bar(T, [(s_ * .1, -.45, .8), (s_ * .115, -.72, .83), (s_ * .07, -.9, .85), (0, -.92, .85)], .011, 'chrome')
        bar(T, [(s_ * .06, .06, .24), (s_ * .24, .06, .24)], .018, 'rubber')
        loft(T, [(s_ * .088, -.12, .52), (s_ * .105, -.38, .62), (s_ * .085, -.68, .71)], [(.02, .05), (.028, .085), (.012, .035)], col, 14)
    loft(T, [(0, .46, .9), (0, .41, .74), (0, .31, .52), (0, .19, .33)], [(.085, .035), (.17, .06), (.205, .075), (.13, .05)], shield, 22, arc=(-12, 192))         # leg shield
    loft(T, [(0, .44, .9), (0, .3, .62), (0, .1, .45), (0, -.12, .5), (0, -.45, .66), (0, -.8, .75), (0, -.93, .76)], [(.05, .05), (.055, .06), (.062, .065), (.08, .09), (.1, .085), (.075, .045), (.03, .02)], col, 18)
    loft(T, [(0, .0, .64), (0, -.12, .7), (0, -.38, .77), (0, -.65, .81), (0, -.82, .815)], [(.05, .025), (.095, .045), (.13, .05), (.12, .042), (.07, .025)], 'vinyl', 20)
    ball(T, (0, .43, .95), (.105, .1, .085), col, 20); ball(T, (0, .49, .94), (.078, .06, .064), 'chrome', 18); ball(T, (0, .515, .94), (.066, .045, .053), 'lens', 18)
    loft(T, [(0, .3, .3), (0, .1, .32)], [(.065, .06), (.075, .07)], 'alloy', 14)
    for i in range(6): box(T, -.08, .08, .12 + i * .03, .127 + i * .03, .24, .395, 'chrome')
    ball(T, (0, -.05, .32), (.12, .17, .115), 'alloy', 18); tube(T3(T, (.1, -.06, .32)), T3(T, (.135, -.06, .32)), .075, 'chrome', 18)
    loft(T, [(.075, .26, .26), (.125, .12, .19), (.145, -.15, .2), (.155, -.45, .27), (.16, -.9, .34)], [(.018, .018), (.018, .018), (.022, .022), (.043, .043), (.036, .036)], 'chrome', 14)
    loft(T, [(-.085, -.08, .32), (-.09, -.35, .3), (-.09, -.62, .28)], [(.022, .06), (.02, .05), (.022, .065)], 'alloy', 12)
    ball(T, (0, -.93, .72), (.055, .025, .035), 'lampr', 12); box(T, -.09, .09, -.965, -.955, .52, .63, 'v_cream'); quad(T, [(-.085, -.967, .525), (.085, -.967, .525), (.085, -.967, .625), (-.085, -.967, .625)], 's_plate', [(0, 0), (1, 0), (1, 1), (0, 1)])
    bar(T, [(-.09, -.05, .24), (-.2, -.02, .03)], .011, 'chrome')
    if basket:
        P = lambda u, v, w: ((u * (.13 + .035 * w)), .6 + v * (.09 + .025 * w), .8 + .2 * w)
        for w in (0, .33, .66, 1):
            q = [P(-1, -1, w), P(1, -1, w), P(1, 1, w), P(-1, 1, w)]
            for a, b in zip(q, q[1:] + q[:1]): tube(T3(T, a), T3(T, b), .006 if w < 1 else .009, 'chrome', 5)
        for i in range(7):
            u = -1 + i / 3
            for v_ in (-1, 1): tube(T3(T, P(u, v_, 0)), T3(T, P(u, v_, 1)), .004, 'chrome', 4); tube(T3(T, P(v_, u, 0)), T3(T, P(v_, u, 1)), .004, 'chrome', 4)
        for a, b, m in ((-.04, .6, 'leaf2'), (.05, .62, 'leaf'), (.0, .55, 'yell')): ball(T, (a, b, .93), (.06, .05, .09), m, 10)

def slab(T, prof, x0, x1, mat):
    """Extrude a (y, z) side profile across x."""
    n = len(prof); add(mat, [T @ Vector((x, a, b)) for x in (x0, x1) for a, b in prof], [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
def tuktuk(T, col='body_b', trim='v_yellow', roof='roof_r', roll=0):
    """Bangkok tuk-tuk: single headlight, chrome rails, red bench, vinyl roof, TAXI lamp."""
    W = .62; driver(T @ Matrix.Translation((0, .1, 0)))
    for c, r in (((0, 1.22, .25), .055), ((-.52, -.82, .25), .06), ((.52, -.82, .25), .06)):
        wheel(T, c, .25, r, 0)
        for i in range(5):
            a = roll + i * 1.2566; d = Vector((0, .1 * math.cos(a), .1 * math.sin(a))); tube(T @ (Vector(c) + d - Vector((.052, 0, 0))), T @ (Vector(c) + d + Vector((.052, 0, 0))), .024, 'rubber', 8)
    ring(T, (0, 1.22, .25), .31, .015, 'smooth_' + col, 18, 8, 15, 175, 6.5)
    slab(T, [(-1.28, .3), (.92, .3), (.98, .36), (.98, .4), (-1.28, .4)], -W, W, 'vinyl2')
    # nose: rounded shell with a chrome band
    loft(T, [(0, .84, .34), (0, .88, .5), (0, .92, .74), (0, .88, .95), (0, .84, 1.0)], [(.45, .15), (.5, .18), (.535, .19), (.55, .17), (.55, .13)], 'smooth_' + col, 34)
    loft(T, [(0, .9, .6), (0, .908, .66)], [(.52, .187), (.528, .19)], trim, 34, grow=.012, cap=False, k=2); loft(T, [(0, .85, .985), (0, .84, 1.02)], [(.55, .135), (.55, .13)], 'chrome', 34, grow=.01, cap=False, k=2)
    for i in range(4): bar(T, [(-.17, 1.065 - .012 * abs(i - 1), .44 + i * .035), (0, 1.092 - .006 * abs(i - 2), .44 + i * .035), (.17, 1.065 - .012 * abs(i - 1), .44 + i * .035)], .007, 'chrome', 4)
    tube(T3(T, (0, 1.04, .82)), T3(T, (0, 1.155, .82)), .1, 'chrome', 24); ball(T, (0, 1.15, .82), (.086, .04, .086), 'lens', 20)
    for s_ in (-1, 1):
        ball(T, (s_ * .33, 1.05, .82), (.045, .035, .045), 'amber', 14)
        # posts and windscreen frame
        bar(T, [(s_ * .5, .93, 1.0), (s_ * .54, .84, 1.35), (s_ * .55, .74, 1.7)], .022, 'chrome')
        for y in (.22, -.38, -1.24): bar(T, [(s_ * .6, y, .4), (s_ * .6, y, 1.72)], .02, 'chrome', 2)
        # passenger tub
        slab(T, [(-1.28, .4), (-1.28, .92), (-1.12, .97), (-.5, .97), (-.38, .86), (-.38, .4)], s_ * .56, s_ * W, col); slab(T, [(-1.285, .66), (-1.285, .72), (-.375, .72), (-.375, .66)], s_ * .555, s_ * (W + .008), trim)
        ring(T, (s_ * .56, -.82, .27), .32, .03, col, 20, 8, -5, 185, 3.4)
        for i in range(5): bar(T, [(s_ * .6, -1.1 + i * .15, .97), (s_ * .6, -1.1 + i * .15, 1.13)], .008, 'chrome', 2)
        bar(T, [(s_ * .6, -1.24, 1.13), (s_ * .6, -.38, 1.13)], .016, 'chrome', 2)
        slab(T, [(-.38, .3), (.86, .3), (.86, .37), (-.38, .37)], s_ * .6, s_ * (W + .02), trim)
        bar(T, [(s_ * .52, .88, 1.12), (s_ * .68, .92, 1.16), (s_ * .72, .9, 1.24)], .009, 'chrome'); ball(T, (s_ * .73, .89, 1.3), (.055, .018, .08), 'vinyl', 14)
        bar(T, [(s_ * .05, .62, .98), (s_ * .2, .56, 1.03), (s_ * .3, .46, 1.02)], .014, 'chrome'); bar(T, [(s_ * .27, .49, 1.02), (s_ * .37, .4, 1.0)], .02, 'rubber')
        for z in (.5, .82): ball(T, (s_ * .48, -1.29, z), (.055, .025, .05), 'lampr' if z < .6 else 'amber', 14)
    quad(T, [(-.5, .925, 1.03), (.5, .925, 1.03), (.545, .745, 1.68), (-.545, .745, 1.68)], 'pane'); bar(T, [(-.5, .93, 1.02), (.5, .93, 1.02)], .014, 'chrome', 2); bar(T, [(-.05, .945, 1.05), (.25, .87, 1.3)], .007, 'rubber', 2)
    bar(T, [(0, .85, .8), (0, .62, .98)], .025, 'vinyl', 2)
    slab(T, [(-1.279, .4), (-1.279, .96), (-1.22, .96), (-1.22, .4)], -.561, .561, col); quad(T, [(-.42, -1.286, .7), (.42, -1.286, .7), (.42, -1.286, .92), (-.42, -1.286, .92)], 's_slogan', [(0, 0), (1, 0), (1, 1), (0, 1)])
    quad(T, [(-.13, -1.286, .46), (.13, -1.286, .46), (.13, -1.286, .62), (-.13, -1.286, .62)], 's_plate', [(0, 0), (1, 0), (1, 1), (0, 1)]); bar(T, [(-.6, -1.36, .36), (0, -1.4, .36), (.6, -1.36, .36)], .022, 'chrome')
    # seats
    for i in range(5):
        a = -.44 + i * .22; loft(T, [(a, -1.1, .72), (a, -.8, .74), (a, -.55, .7)], [(.112, .06), (.114, .075), (.11, .05)], 'vinylr', 14); loft(T, [(a, -1.12, .76), (a, -1.16, 1.0), (a, -1.18, 1.17)], [(.112, .06), (.114, .06), (.1, .035)], 'vinylr', 14)
    slab(T, [(-1.1, .4), (-1.1, .68), (-.56, .66), (-.56, .4)], -.54, .54, 'vinyl2')
    loft(T, [(-.36, .28, .72), (0, .28, .73), (.36, .28, .72)], [(.05, .15), (.06, .17), (.05, .15)], 'vinylr', 16, ref=(0, 0, 1)); slab(T, [(.12, .4), (.12, .68), (.42, .68), (.42, .4)], -.34, .34, col); bar(T, [(-.6, .02, 1.02), (.6, .02, 1.02)], .018, 'chrome', 2); loft(T, [(-.36, .04, .98), (.36, .04, .98)], [(.1, .035)] * 2, 'vinylr', 14, ref=(0, 0, 1))
    # roof: domed vinyl with scalloped fringe
    n, m = 16, 14; top = lambda u, v: (u * .69, .79 - 2.2 * v, 1.76 + .15 * (1 - abs(u) ** 2.6) * min(1, 3.2 * v + .35, 3.2 * (1 - v) + .45) + .012 * math.cos(v * 25))
    add(roof, [T @ Vector(top(-1 + 2 * i / n, j / m)) for j in range(m + 1) for i in range(n + 1)], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)])
    edge = [top(-1, j / 30) for j in range(31)] + [top(-1 + i / 9, 1) for i in range(1, 18)] + [top(1, 1 - j / 30) for j in range(31)] + [top(1 - i / 9, 0) for i in range(1, 19)]
    for i, (a, b) in enumerate(zip(edge, edge[1:])):
        if (Vector(a) - Vector(b)).length < 1e-4: continue
        tube(T3(T, a), T3(T, b), .016, 'chrome', 6); h = .075 if i % 2 else .055
        quad(T, [a, b, (b[0], b[1], b[2] - h), (a[0], a[1], a[2] - (.055 if i % 2 else .075))], trim)
    for y in (.7, -.1, -1.2): bar(T, [(-.6, y, 1.72), (.6, y, 1.72)], .014, 'chrome', 2)
    box(T, -.2, .2, .5, .6, 1.89, 2.02, 'v_cream')
    for y, f in ((.602, 1), (.498, 0)): quad(T, [(-.19, y, 1.9), (.19, y, 1.9), (.19, y, 2.01), (-.19, y, 2.01)], 's_taxi', [(1, 0), (0, 0), (0, 1), (1, 1)] if f else [(0, 0), (1, 0), (1, 1), (0, 1)])
    for i in range(22): a = i / 22 * 6.283; ball(T, (.0 + .06 * math.sin(a), .82, 1.5 + .11 * math.cos(a)), (.02,) * 3, 'petal' if i % 4 else 'petal2', 8)   # jasmine garland
    for i in range(3): ball(T, (0, .82, 1.37 - i * .035), (.017,) * 3, 'lampr' if i == 2 else 'petal2', 8)
for k, h in dict(body_b='#24508a', body_g='#2d6a4c', vinyl2='#2c2a28').items(): gloss(k, h); SMOOTH.discard(k)
for k in ('body_b', 'body_g'): M['smooth_' + k] = M[k]; SMOOTH.add('smooth_' + k)
for k, h in dict(roof_r='#9a3328', roof_b='#2f5c8c').items(): M[k] = canvas(k, h); SMOOTH.add(k)
def at(x, y, deg, s=1.0, z=0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z') @ Matrix.Scale(s, 4)
if __name__ == '__main__':
    box(I, -20, 20, -20, 20, -.2, 0, 'asphalt')
    p = lambda a, b: (a + b, -a + b)                                 # a: screen right, b: away from camera
    tuktuk(at(*p(-1.5, .5), 165)); tuktuk(at(*p(.55, 1.0), -20), 'body_g', 'v_cream', 'roof_b')
    bike(*p(.0, -1.2), math.radians(195), 'v_red'); bike(*p(1.75, -.7), math.radians(-75), 'v_blue', True)
    render('vehicles', (0, .15, .75), 7.0, 1200, 20, .72)
