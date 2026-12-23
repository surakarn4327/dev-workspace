"""People. Local frame: x = right, y = forward, z = up, origin between the feet."""
from kit import *

def pattern(name, base, *layers, rough=.9):
    """Cloth with a UV-space pattern so it moves with the body. layers: (kind, scale, colour, threshold)."""
    s = N(name); a = rgb(base); uv = s.n('UVMap')
    for kind, sc, col, th in layers:
        m = s.n('VectorMath', operation='MULTIPLY'); m.inputs[1].default_value = sc; s.l(uv.outputs[0], m.inputs[0])
        if kind == 'dots':
            q = s.n('TexVoronoi'); q.inputs['Scale'].default_value = 1; s.l(m.outputs[0], q.inputs['Vector'])
            f = s.n('Math', operation='LESS_THAN'); s.l(q.outputs['Distance'], f.inputs[0]); f.inputs[1].default_value = th; f = f.outputs[0]
        else:
            x = s.n('SeparateXYZ'); s.l(m.outputs[0], x.inputs[0]); fr = s.n('Math', operation='FRACT'); s.l(x.outputs[0 if kind == 'v' else 1], fr.inputs[0])
            f = s.n('Math', operation='LESS_THAN'); s.l(fr.outputs[0], f.inputs[0]); f.inputs[1].default_value = th; f = s.mul(f.outputs[0], .75)
        a = s.mix(f, a, rgb(col))
    if rough > .6: a = s.mix(s.mul(s.noise((5, 5, 3), .4, .75, 5), .3), a, rgb('#5a4c3c'))      # washed and worn
    a = s.mix(s.mul(s.ao(.12, .3, .95), .55), a, rgb('#2a211a'))
    M[name] = s.done(a, rough, 0, s.noise((16, 16, 5), .25, .75, 2) if rough > .6 else None, .9); SMOOTH.add(name)
def solid(name, h, rough=.85): pattern(name, h, rough=rough)
for k, h in dict(skinA='#b98058', skinB='#9a6440', skinC='#8a5636', hairb='#1d1714', hairg='#8d877c', eye='#120d0b', lip='#8a4334', tank='#d8d2c0', jean='#46566b', orange='#cf6a22', shirtb='#5f7f8f',
                 apron='#b9473a', cream2='#e0d6bd', bag='#c9874a', shoe='#3b2b22', slip='#2f5f93', white2='#e6e0d0').items(): solid(k, h, .55 if k.startswith('skin') else .85)
for k in ('skinA', 'skinB', 'skinC'): MELT[k] = .0055
solid('shade', '#14110f', .15)
pattern('floral', '#6f5a8c', ('dots', (16, 13, 9), '#d9b24c', .3), ('dots', (23, 19, 9), '#d98a94', .24))
pattern('batik', '#7b3b32', ('h', (1, 5, 1), '#caa04c', .18), ('dots', (12, 14, 9), '#d9c08a', .25))
pattern('pakama', '#a8382f', ('v', (9, 1, 1), '#ddd2b4', .3), ('h', (1, 7, 1), '#ddd2b4', .3), ('v', (18, 1, 1), '#2f3f66', .2))

def curve(P, k=5):
    P = [Vector(p) for p in P]; o = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for j in range(k):
            t = j / k; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return o + [P[-1]]
def loft(T, pts, rad, mat, n=18, arc=None, cap=True, ref=(1, 0, 0), k=5, grow=0, ripple=0):
    """Smooth elliptical sweep. rad: (side, depth) per point. arc=(from, to) degrees gives an open shell, 90 = front."""
    P = curve(pts, k); Q = curve([(a, b, 0) for a, b in rad], k); v = []; uvs = []; L = 0; A = arc or (0, 360); m = n + 1
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); x = Vector(ref); x = (x - t * x.dot(t))
        if x.length < .2: x = Vector((0, 1, 0)); x = x - t * x.dot(t)
        x.normalize(); y = t.cross(x); y = y if (y.y > 0 or abs(t.z) < .3) else -y; L += (p - P[i - 1]).length if i else 0
        for j in range(m):
            a = math.radians(A[0] + (A[1] - A[0]) * j / n); r = 1 + ripple * math.sin(a * 9) * i / len(P)
            v.append(T @ (p + x * math.cos(a) * (Q[i].x + grow) * r + y * math.sin(a) * (Q[i].y + grow) * r)); uvs.append((a / 6.2832, L))
    g = G.setdefault(mat, ([], [], [])); o = len(g[0]); g[0].extend(v)
    def face(ix): g[1].append([o + q for q in ix]); g[2].append([uvs[q] for q in ix])
    for i in range(len(P) - 1):
        for j in range(n): face((i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j))
    if cap and not arc:
        face(tuple(range(n))[::-1]); face(tuple((len(P) - 1) * m + j for j in range(n)))
def ball(T, c, r, mat, n=16, rot=None, cut=None):
    """Ellipsoid. cut: keep only points above this local height (-1..1)."""
    c = Vector(c); lo = -1 if cut is None else cut; k = n // 2; E = rot or Matrix.Identity(3); v = []
    for i in range(k + 1):
        ph = math.asin(lo) + (math.pi / 2 - math.asin(lo)) * i / k
        for j in range(n):
            a = 6.28318 * j / n; v.append(T @ (c + E @ Vector((r[0] * math.cos(ph) * math.cos(a), r[1] * math.cos(ph) * math.sin(a), r[2] * math.sin(ph)))))
    add(mat, v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k) for j in range(n)])

def head(T, c, skin, look=0, tilt=0, brow='hairb', smile=1):
    H = T @ Matrix.Translation(c) @ Matrix.Rotation(look, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'X')
    ball(H, (0, 0, .02), (.122, .135, .15), skin, 22); ball(H, (0, .025, -.055), (.1, .1, .095), skin, 18)     # skull, jaw
    ball(H, (0, .138, -.005), (.024, .032, .026), skin, 10); ball(H, (0, .13, .02), (.014, .02, .035), skin, 8)
    for s in (-1, 1):
        ball(H, (s * .122, -.005, 0), (.02, .032, .042), skin, 10); ball(H, (s * .05, .118, .03), (.025, .013, .016), 'white2', 10); ball(H, (s * .049, .128, .03), (.013, .007, .015), 'eye', 8)
        loft(H, [(s * .025, .134, .06), (s * .05, .132, .067), (s * .08, .115, .058)], [(.004, .004), (.007, .007), (.004, .004)], brow, 6, k=3)
    loft(H, [(-.045, .104, -.064 + .016 * smile), (0, .126, -.072), (.045, .104, -.064 + .016 * smile)], [(.004, .005), (.009, .011), (.004, .005)], 'lip', 6, k=3)
    return H
def hand(T, w, d, skin, up=(0, 0, 1)):
    w = Vector(w); d = Vector(d).normalized(); u = Vector(up); s = d.cross(u); s = s.normalized() if s.length > .1 else Vector((1, 0, 0))
    loft(T, [w, w + d * .05, w + d * .085], [(.024, .024), (.036, .022), (.034, .02)], skin, 10, ref=s, k=3)
    for i in range(4): a = w + d * .08 + s * (i - 1.5) * .017; loft(T, [a, a + d * .035 - u * .008, a + d * .055 - u * .028], [(.009, .009), (.009, .009), (.007, .007)], skin, 6, k=2)
    a = w + d * .03 + s * .034; loft(T, [a, a + d * .03 + s * .018, a + d * .055 + s * .012], [(.011, .011), (.01, .01), (.008, .008)], skin, 6, k=2)
def arm(T, sh, el, wr, skin, sleeve=None, cut=.45, r=.042, fat=1):
    sh, el, wr = map(Vector, (sh, el, wr)); f = fat
    loft(T, [sh, sh.lerp(el, .5), el, el.lerp(wr, .4), wr], [(r * 1.15 * f,) * 2, (r * 1.1 * f,) * 2, (r * .95 * f,) * 2, (r * .95 * f,) * 2, (r * .62,) * 2], skin, 12)
    ball(T, sh, (r * 1.2 * f,) * 3, skin)
    if sleeve:
        ball(T, sh + (sh - el) * .05 - Vector((sh.x * .06, 0, .004)), (r * 1.5 * f,) * 3, sleeve)
        if cut <= 1: e = sh.lerp(el, cut); loft(T, [sh + (sh - el) * .08, sh.lerp(e, .5), e], [(r * 1.42 * f,) * 2, (r * 1.52 * f,) * 2, (r * 1.62 * f,) * 2], sleeve, 14)
        else: loft(T, [sh + (sh - el) * .08, sh.lerp(el, .5), el, el.lerp(wr, .5), el.lerp(wr, .88)], [(r * 1.4 * f,) * 2, (r * 1.4 * f,) * 2, (r * 1.35 * f,) * 2, (r * 1.2 * f,) * 2, (r * 1.1 * f,) * 2], sleeve, 14)
    hand(T, wr, (wr - el), skin)
def leg(T, hip, kn, an, skin, cloth=None, cut=1, r=.07, toe=(0, 1, 0), shoe='shoe'):
    hip, kn, an = map(Vector, (hip, kn, an)); toe = Vector(toe).normalized()
    loft(T, [hip, hip.lerp(kn, .5), kn, kn.lerp(an, .35), an], [(r,) * 2, (r * .9,) * 2, (r * .7,) * 2, (r * .72,) * 2, (r * .45,) * 2], skin, 14)
    if cloth:
        q = [hip, hip.lerp(kn, .5), kn.lerp(hip, .12 if cut < 1 else 0)] + ([kn.lerp(an, .5), kn.lerp(an, .93)] if cut >= 1 else [])
        loft(T, q, [(r * k,) * 2 for k in ((1.22, 1.2, 1.2) if cut < 1 else (1.2, 1.12, .98, .88, .84))], cloth, 16)
    sole = an + Vector((0, 0, -.055)); up = Vector((0, 0, 1))
    loft(T, [an + up * -.01 - toe * .03, an + toe * .06 + up * -.022, an + toe * .15 + up * -.04], [(.034, .034), (.043, .03), (.04, .016)], skin, 12, k=4)
    s = toe.cross(up); add(shoe, [T @ (sole + toe * a + s * b + up * z) for z in (-.022, .004) for a, b in ((-.075, -.03), (-.03, -.046), (.12, -.054), (.19, -.03), (.2, .02), (.12, .052), (-.03, .042), (-.075, .025))],
        [tuple(range(8))[::-1], tuple(range(8, 16))] + [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)])
    for q in (-1, 1): loft(T, [sole + toe * .13 + up * .04, sole + toe * .075 + s * q * .035 + up * .045, sole + toe * .03 + s * q * .045 + up * .005], [(.008, .008)] * 3, shoe, 6, k=3)

def somsri(T):
    """Pa Somsri, noodle seller: round, permed hair, floral blouse, red apron, ladle in hand."""
    sk = 'skinA'
    for s in (-1, 1): leg(T, (s * .09, 0, .75), (s * .1, .02, .42), (s * .105, 0, .08), sk, r=.075, toe=(s * .25, 1, 0), shoe='slip')
    loft(T, [(0, 0, .24), (0, 0, .5), (0, -.01, .78), (0, -.005, .92)], [(.2, .17), (.215, .185), (.225, .2), (.19, .165)], 'batik', 28, ripple=.05)
    W = [(0, -.01, .76), (0, .005, .92), (0, .012, 1.08), (0, .005, 1.24), (0, -.01, 1.34), (0, -.01, 1.39)]; Q = [(.24, .21), (.215, .195), (.21, .19), (.2, .155), (.13, .1), (.065, .06)]
    loft(T, W, Q, 'floral', 28)
    F = [(0, 0, .42), (0, -.005, .7)] + W[1:4]; loft(T, F, [(.225, .2), (.24, .215)] + Q[1:4], 'apron', 18, arc=(32, 148), grow=.012)
    loft(T, [(0, .008, .915), (0, .008, .96)], [(.217, .197)] * 2, 'apron', 28, grow=.014, cap=False, k=2)
    loft(T, [(0, .01, .72), (0, .01, .86)], [(.24, .215), (.228, .205)], 'cream2', 8, arc=(62, 118), grow=.022, k=2)
    for s in (-1, 1): loft(T, [(s * .1, .145, 1.2), (s * .085, .1, 1.33), (s * .05, -.03, 1.39)], [(.013, .013)] * 3, 'apron', 6)
    arm(T, (.168, -.01, 1.29), (.3, .06, 1.06), (.27, .29, 1.12), sk, 'floral', .6, fat=1.2); arm(T, (-.168, -.01, 1.29), (-.29, -.03, 1.05), (-.2, .15, .97), sk, 'floral', .6, fat=1.2)
    tube(T3(T, (.255, .36, 1.0)), T3(T, (.235, .4, 1.42)), .011, 'steel', 8); ball(T, (.232, .425, 1.44), (.05, .05, .035), 'steel', 14)
    loft(T, [(0, -.01, 1.36), (0, .005, 1.45)], [(.052, .052)] * 2, sk, 12); H = head(T, (0, .02, 1.55), sk, look=.1, smile=1.4)
    q = random.Random(3)                                                                      # short perm
    for i in range(120):
        a = q.uniform(0, 6.283); z = q.uniform(-.35, 1); r = math.sqrt(max(0, 1 - z * z)); x, y = r * math.cos(a), r * math.sin(a)
        if y > .35 and z < .5: continue
        ball(H, (x * .135, y * .14 - .012, z * .15 + .045), (.037,) * 3, 'hairb', 8)
    for s in (-1, 1): ball(H, (s * .132, .008, -.05), (.012,) * 3, 'yell', 8)
def nuat(T):
    """Lung Nuat, the gossip: bald, big moustache, belly, tank top and pakama, iced coffee in a bag. Sits on a stool (seat .45)."""
    sk = 'skinC'
    for s in (-1, 1): leg(T, (s * .1, .02, .53), (s * .19, .42, .53), (s * .19, .4, .08), sk, r=.072, toe=(s * .35, 1, 0), shoe='shoe')
    loft(T, [(0, -.13, .55), (0, .05, .57), (0, .28, .57), (0, .43, .55), (0, .475, .45), (0, .47, .33)], [(.19, .1), (.225, .115), (.255, .1), (.265, .085), (.262, .05), (.25, .03)], 'pakama', 26, k=6)
    W = [(0, -.02, .52), (0, .01, .66), (0, .025, .8), (0, -.01, .95), (0, -.035, 1.06), (0, -.04, 1.12)]; Q = [(.2, .16), (.225, .215), (.215, .205), (.2, .145), (.15, .1), (.07, .06)]
    loft(T, W, Q, sk, 28); loft(T, W[:4], Q[:4], 'tank', 28, grow=.009, cap=False)
    for s in (-1, 1): loft(T, [(s * .1, .115, .93), (s * .1, .05, 1.07), (s * .1, -.06, 1.085), (s * .1, -.15, .95)], [(.03, .012)] * 4, 'tank', 10)
    arm(T, (.175, -.03, 1.01), (.29, .07, .79), (.17, .3, .86), sk, fat=1.08); arm(T, (-.175, -.03, 1.01), (-.31, .1, .8), (-.21, .34, .64), sk, fat=1.08)
    loft(T, [(.14, .4, .87), (.14, .4, .78), (.14, .4, .7), (.14, .4, .66)], [(.012, .012), (.04, .03), (.052, .042), (.035, .03)], 'bag', 14); tube(T3(T, (.14, .4, .8)), T3(T, (.12, .37, .99)), .007, 'redp', 6)
    loft(T, [(0, -.04, 1.09), (0, -.02, 1.17)], [(.056, .056)] * 2, sk, 12); H = head(T, (0, 0, 1.27), sk, look=-.35, brow='hairg', smile=.4)
    for s in (-1, 1):
        loft(H, [(0, .152, -.03), (s * .04, .148, -.036), (s * .085, .118, -.045), (s * .115, .1, -.02)], [(.014, .014), (.02, .018), (.014, .014), (.004, .004)], 'hairg', 10)
        for i in range(7): a = math.radians(200 + i * 12) if s < 0 else math.radians(340 - i * 12); ball(H, (.118 * math.cos(a), .128 * math.sin(a) - .005, .0 + .012 * (i % 2)), (.03, .03, .05), 'hairg', 8)
    loft(T, [(-.17, .05, 1.0), (-.12, -.03, 1.115), (0, -.105, 1.12), (.12, -.03, 1.115), (.16, .1, 1.0), (.15, .175, .85)], [(.04, .018)] * 6, 'pakama', 10)   # cloth round the neck
def win(T):
    """Motorcycle-taxi rider: orange vest no. 9, long sleeves, jeans, sunglasses, arms crossed on hips."""
    sk = 'skinB'
    leg(T, (-.085, 0, .84), (-.1, .03, .46), (-.11, 0, .08), sk, 'jean', 1, r=.072, toe=(-.3, 1, 0)); leg(T, (.085, 0, .84), (.14, .09, .47), (.16, .13, .08), sk, 'jean', 1, r=.072, toe=(.45, 1, 0))
    loft(T, [(0, 0, .76), (0, 0, .86), (0, 0, .95)], [(.16, .115), (.165, .12), (.155, .11)], 'jean', 22)
    W = [(0, 0, .88), (0, .005, 1.02), (0, .01, 1.18), (0, 0, 1.33), (0, -.01, 1.42), (0, -.01, 1.47)]; Q = [(.165, .122), (.16, .118), (.182, .125), (.195, .115), (.12, .085), (.058, .055)]
    loft(T, W, Q, 'shirtb', 26); loft(T, W[:5], Q[:5], 'orange', 34, arc=(104, 436), grow=.02)
    for z in (0, 1): loft(T, [(0, .006 , .98 + z * .2), (0, .007, 1.01 + z * .2)], [(.162 + z * .021, .119 + z * .005)] * 2, 'cream2', 34, arc=(104, 436), grow=.024, k=2)
    arm(T, (.168, -.005, 1.37), (.36, -.06, 1.16), (.2, .06, .97), sk, 'shirtb', 2); arm(T, (-.168, -.005, 1.37), (-.25, .06, 1.12), (-.12, .3, 1.2), sk, 'shirtb', 2)
    box(T, -.12, -.06, .375, .4, 1.2, 1.32, 'shade')                                          # brick phone / pager
    loft(T, [(0, -.01, 1.44), (0, .005, 1.53)], [(.05, .05)] * 2, sk, 12); H = head(T, (0, .015, 1.63), sk, look=.25, smile=1)
    for s in (-1, 1): ball(H, (s * .05, .128, .03), (.038, .014, .027), 'shade', 12); tube(T3(H, (s * .085, .11, .038)), T3(H, (s * .125, 0, .03)), .005, 'shade', 5)
    ball(H, (0, -.014, .035), (.134, .143, .15), 'hairb', 22, rot=Matrix.Rotation(.5, 3, 'X'), cut=-.12)
    for i in range(11): x = -.1 + i * .02; loft(H, [(x * .7 + .02, -.02, .185 - x * x * 3), (x + .012, .085, .165 - x * x * 3), (x - .014, .132 - x * x * 3, .1 - .012 * (i % 3) - x * x * 2)], [(.02, .016), (.022, .018), (.006, .006)], 'hairb', 8)   # side-swept fringe
    for s in (-1, 1): loft(T, [(s * .075, -.05, 1.485), (s * .062, .045, 1.475), (s * .03, .1, 1.43)], [(.012, .03), (.012, .032), (.01, .026)], 'shirtb', 10)
def face(x, y, deg, z=0, s=1.0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z') @ Matrix.Scale(s, 4)
if __name__ == '__main__':
    box(I, -20, 20, -20, 20, -.2, 0, 'walk')
    d = .72; p = lambda i: (d * i, -d * i)
    somsri(face(*p(-1), 128)); stool(*p(0)); nuat(face(*p(0), 140)); win(face(*p(1), 130))
    render('people', (0, 0, .82), 3.1, 1000, 20, .7)
