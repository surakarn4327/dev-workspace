"""People. Local frame: x = right, y = forward, z = up, origin between the feet."""
from kit import *

for k, h in dict(skinA='#b98058', skinB='#9a6440', skinC='#8a5636', hairb='#1d1714', hairg='#8d877c', eye='#120d0b', lip='#8a4334', tank='#d8d2c0', jean='#46566b', orange='#cf6a22', shirtb='#5f7f8f',
                 apron='#b9473a', cream2='#e0d6bd', khaki='#b3a578', capb='#7a2f28', bag='#c9874a', shoe='#3b2b22', noodle='#e3d6ae', slip='#2f5f93', white2='#e6e0d0').items(): solid(k, h, .55 if k.startswith('skin') else .85)
for k in ('skinA', 'skinB', 'skinC'): MELT[k] = .0055
solid('shade', '#14110f', .15)
pattern('floral', '#6f5a8c', ('dots', (16, 13, 9), '#d9b24c', .3), ('dots', (23, 19, 9), '#d98a94', .24))
pattern('batik', '#7b3b32', ('h', (1, 5, 1), '#caa04c', .18), ('dots', (12, 14, 9), '#d9c08a', .25))
pattern('pakama', '#a8382f', ('v', (9, 1, 1), '#ddd2b4', .3), ('h', (1, 7, 1), '#ddd2b4', .3), ('v', (18, 1, 1), '#2f3f66', .2))

def ring_(T, c, R_, r, mat, n=16):
    P = [Vector(c) + Vector((R_ * math.cos(i * 6.28318 / n), R_ * math.sin(i * 6.28318 / n), 0)) for i in range(n + 1)]
    for a, b in zip(P, P[1:]): tube(T @ a, T @ b, r, mat, 5)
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
def arm(T, sh, el, wr, skin, sleeve=None, cut=.45, r=.042, fat=1, palm=(0, 0, 1)):
    sh, el, wr = map(Vector, (sh, el, wr)); f = fat
    loft(T, [sh, sh.lerp(el, .5), el, el.lerp(wr, .4), wr], [(r * 1.15 * f,) * 2, (r * 1.1 * f,) * 2, (r * .95 * f,) * 2, (r * .95 * f,) * 2, (r * .62,) * 2], skin, 12)
    ball(T, sh, (r * 1.2 * f,) * 3, skin)
    if sleeve:
        ball(T, sh + (sh - el) * .05 - Vector((sh.x * .06, 0, .004)), (r * 1.5 * f,) * 3, sleeve)
        if cut <= 1: e = sh.lerp(el, cut); loft(T, [sh + (sh - el) * .08, sh.lerp(e, .5), e], [(r * 1.42 * f,) * 2, (r * 1.52 * f,) * 2, (r * 1.62 * f,) * 2], sleeve, 14)
        else: loft(T, [sh + (sh - el) * .08, sh.lerp(el, .5), el, el.lerp(wr, .5), el.lerp(wr, .88)], [(r * 1.4 * f,) * 2, (r * 1.4 * f,) * 2, (r * 1.35 * f,) * 2, (r * 1.2 * f,) * 2, (r * 1.1 * f,) * 2], sleeve, 14)
    hand(T, wr, (wr - el), skin, palm)
def leg(T, hip, kn, an, skin, cloth=None, cut=1, r=.07, toe=(0, 1, 0), shoe='shoe'):
    hip, kn, an = map(Vector, (hip, kn, an)); toe = Vector(toe).normalized()
    loft(T, [hip, hip.lerp(kn, .5), kn, kn.lerp(an, .35), an], [(r,) * 2, (r * .9,) * 2, (r * .7,) * 2, (r * .72,) * 2, (r * .45,) * 2], skin, 14)
    if cloth:
        q = [hip, hip.lerp(kn, .5), kn.lerp(hip, .12 if cut < 1 else 0)] + ([kn.lerp(an, .5), kn.lerp(an, .93)] if cut >= 1 else [])
        loft(T, q, [(r * k,) * 2 for k in ((1.22, 1.2, 1.2) if cut < 1 else (1.2, 1.12, .98, .88, .84))], cloth, 16)
    s = toe.cross(Vector((0, 0, 1))).normalized(); up = s.cross(toe); sole = an - up * .055
    loft(T, [an + up * -.01 - toe * .03, an + toe * .06 + up * -.022, an + toe * .15 + up * -.04], [(.034, .034), (.043, .03), (.04, .016)], skin, 12, k=4)
    add(shoe, [T @ (sole + toe * a + s * b + up * z) for z in (-.022, .004) for a, b in ((-.075, -.03), (-.03, -.046), (.12, -.054), (.19, -.03), (.2, .02), (.12, .052), (-.03, .042), (-.075, .025))],
        [tuple(range(8))[::-1], tuple(range(8, 16))] + [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)])
    for q in (-1, 1): loft(T, [sole + toe * .13 + up * .04, sole + toe * .075 + s * q * .035 + up * .045, sole + toe * .03 + s * q * .045 + up * .005], [(.008, .008)] * 3, shoe, 6, k=3)

def reach(sh, wr, pole, l1=.27, l2=.27):
    """Elbow position for a hand target; pole is the direction the elbow points."""
    sh, wr = Vector(sh), Vector(wr); d = wr - sh; L = min(d.length, l1 + l2 - .004); u = d.normalized(); a = (l1 * l1 - l2 * l2 + L * L) / (2 * L); p = Vector(pole); p = (p - u * p.dot(u)).normalized()
    return sh + u * a + p * math.sqrt(max(0, l1 * l1 - a * a)), sh + u * L
def ease(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
POT = (-.47, .47, 1.14)                                  # broth surface in Pa Somsri's frame
def cook(p):
    """Phase 0..1 of blanching noodles: (basket height above broth, look, tilt, sway)."""
    up = ease(.36, .5, p) * (1 - ease(.84, .98, p)); dip = .045 * math.sin(p / .36 * math.pi * 2) ** 2 if p < .36 else 0
    u = (p - .5) / .26; shake = .06 * math.sin(u * math.pi * 6) * math.sin(u * math.pi) if 0 < u < 1 else 0
    away = ease(.5, .6, p) * (1 - ease(.86, .97, p)); return -.05 + dip + .33 * up + shake, .55 - .75 * away, -.3 + .26 * away, .02 * up
def somsri(T, p=None):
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
    if p is not None:
        h, look, tilt, sway = cook(p); b = Vector(POT) + Vector((0, 0, h)); sh = Vector((-.168, -.01, 1.29)); el, wr = reach(sh, b + Vector((.17, -.12, .17)), (-.5, -.5, -1)); arm(T, sh, el, wr, sk, 'floral', .6, fat=1.2)
        arm(T, (.168, -.01, 1.29), (.29, -.03, 1.05), (.2, .15, .97), sk, 'floral', .6, fat=1.2)
        g = wr + (b - wr).normalized() * .05; tube(T @ (wr - (b - wr) * .25), T @ (b + Vector((.045, -.03, .04))), .012, 'woodl', 8)
        for k in range(4): q = b + Vector((0, 0, .045 - k * .03)); rr = .07 - k * .011; ring_(T, q, rr, .005, 'steel')
        for k in range(8): a = k * .785; tube(T @ (b + Vector((.07 * math.cos(a), .07 * math.sin(a), .045))), T @ (b + Vector((.03 * math.cos(a), .03 * math.sin(a), -.055))), .004, 'steel', 4)
        q = random.Random(5); ball(T, b + Vector((0, 0, .015)), (.055, .055, .04), 'noodle', 12)
        for k in range(12): a = q.uniform(0, 6.28); c = b + Vector((.045 * math.cos(a), .045 * math.sin(a), .035)); d = Vector((math.cos(a), math.sin(a), 0)); loft(T, [c, c + d * .03 + Vector((0, 0, .015)), c + d * .045 - Vector((0, 0, q.uniform(.04, .1)))], [(.006, .006)] * 3, 'noodle', 5, k=3)
    else:
        arm(T, (.168, -.01, 1.29), (.3, .06, 1.06), (.27, .29, 1.12), sk, 'floral', .6, fat=1.2); arm(T, (-.168, -.01, 1.29), (-.29, -.03, 1.05), (-.2, .15, .97), sk, 'floral', .6, fat=1.2)
        tube(T3(T, (.255, .36, 1.0)), T3(T, (.235, .4, 1.42)), .011, 'steel', 8); ball(T, (.232, .425, 1.44), (.05, .05, .035), 'steel', 14); look, tilt = .1, 0
    loft(T, [(0, -.01, 1.36), (0, .005, 1.45)], [(.052, .052)] * 2, sk, 12); H = head(T, (0, .02, 1.55), sk, look=look, tilt=tilt, smile=1.4)
    q = random.Random(3)                                                                      # short perm
    for i in range(120):
        a = q.uniform(0, 6.283); z = q.uniform(-.35, 1); r = math.sqrt(max(0, 1 - z * z)); x, y = r * math.cos(a), r * math.sin(a)
        if y > .35 and z < .5: continue
        ball(H, (x * .135, y * .14 - .012, z * .15 + .045), (.037,) * 3, 'hairb', 8)
    for s in (-1, 1): ball(H, (s * .132, .008, -.05), (.012,) * 3, 'yell', 8)
def nuat(T, look=-.35, tilt=0, sip=0, blink=0):
    """Lung Nuat, the gossip: bald, big moustache, belly, tank top and pakama, iced coffee in a bag. Sits on a stool (seat .45)."""
    sk = 'skinC'
    for s in (-1, 1): leg(T, (s * .1, .02, .53), (s * .19, .42, .53), (s * .19, .4, .08), sk, r=.072, toe=(s * .35, 1, 0), shoe='shoe')
    loft(T, [(0, -.13, .55), (0, .05, .57), (0, .28, .57), (0, .43, .55), (0, .475, .45), (0, .47, .33)], [(.19, .1), (.225, .115), (.255, .1), (.265, .085), (.262, .05), (.25, .03)], 'pakama', 26, k=6)
    W = [(0, -.02, .52), (0, .01, .66), (0, .025, .8), (0, -.01, .95), (0, -.035, 1.06), (0, -.04, 1.12)]; Q = [(.2, .16), (.225, .215), (.215, .205), (.2, .145), (.15, .1), (.07, .06)]
    loft(T, W, Q, sk, 28); loft(T, W[:4], Q[:4], 'tank', 28, grow=.009, cap=False)
    for s in (-1, 1): loft(T, [(s * .1, .115, .93), (s * .1, .05, 1.07), (s * .1, -.06, 1.085), (s * .1, -.15, .95)], [(.03, .012)] * 4, 'tank', 10)
    o = Vector((-.115 * sip, -.13 * sip, .215 * sip)); sh = Vector((.175, -.03, 1.01)); el, wr = reach(sh, Vector((.17, .3, .86)) + o, (.8, -.1, -.7), .25, .25); arm(T, sh, el, wr, sk, fat=1.08); arm(T, (-.175, -.03, 1.01), (-.31, .1, .8), (-.21, .34, .64), sk, fat=1.08)
    B = T @ Matrix.Translation(o); loft(B, [(.14, .4, .87), (.14, .4, .78), (.14, .4, .7), (.14, .4, .66)], [(.012, .012), (.04, .03), (.052, .042), (.035, .03)], 'bag', 14); tube(T3(B, (.14, .4, .8)), T3(B, (.12, .37, .99)), .007, 'redp', 6)
    loft(T, [(0, -.04, 1.09), (0, -.02, 1.17)], [(.056, .056)] * 2, sk, 12); H = head(T, (0, 0, 1.27), sk, look=look, tilt=tilt, brow='hairg', smile=.4)
    if blink: [ball(H, (s * .05, .122, .033), (.028, .016, .019), sk, 10) for s in (-1, 1)]
    for s in (-1, 1):
        loft(H, [(0, .152, -.03), (s * .04, .148, -.036), (s * .085, .118, -.045), (s * .115, .1, -.02)], [(.014, .014), (.02, .018), (.014, .014), (.004, .004)], 'hairg', 10)
        for i in range(7): a = math.radians(200 + i * 12) if s < 0 else math.radians(340 - i * 12); ball(H, (.118 * math.cos(a), .128 * math.sin(a) - .005, .0 + .012 * (i % 2)), (.03, .03, .05), 'hairg', 8)
    loft(T, [(-.17, .05, 1.0), (-.12, -.03, 1.115), (0, -.105, 1.12), (.12, -.03, 1.115), (.16, .1, 1.0), (.15, .175, .85)], [(.04, .018)] * 6, 'pakama', 10)   # cloth round the neck
def knee(hip, an, l1=.385, l2=.385):
    """Two-bone IK in the walking plane, knee bends forward."""
    hip, an = Vector(hip), Vector(an); d = an - hip; L = min(d.length, l1 + l2 - .002); a = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(0, l1 * l1 - a * a)); u = d.normalized(); f = Vector((0, 1, 0)); f = (f - u * f.dot(u)).normalized()
    return hip + u * a + f * h
STEP = .29; STANCE = .6; STRIDE = 2 * STEP / STANCE      # metres walked per cycle at scale 1
def stride(p):
    """Foot path for phase p (0 = heel strike): forward offset, ankle height, toe pitch."""
    p %= 1
    if p < STANCE:
        t = p / STANCE; k = max(0, (t - .62) / .38); return STEP - 2 * STEP * t, .08 + .075 * k * k, .3 * max(0, 1 - t / .16) - .75 * k * k
    t = (p - STANCE) / (1 - STANCE); e = t * t * (3 - 2 * t); return -STEP + 2 * STEP * e, .155 * (1 - t) ** 2 + .08 * (1 - (1 - t) ** 2) + .07 * math.sin(math.pi * t), -.75 * (1 - e) + .3 * e
def _limbs(walk):
    """Joints of the walk at a phase: hips/ankles/toes and arms, left then right, before the pelvis moves."""
    a = 6.28318 * walk; dz = .034 + .016 * math.cos(2 * a - .5); legs, arms = [], []
    for s, q in ((-1, 0), (1, .5)): y, z, pit = stride(walk + q); legs.append((Vector((s * .085, 0, .84)), Vector((s * .075, y - .01, z + dz)), Vector((s * .16, math.cos(pit), math.sin(pit)))))
    for s, q in ((-1, .5), (1, 0)):
        w = .5 * math.cos(6.28318 * (walk + q) - .2) - .04; e = w + .32 + .16 * math.cos(6.28318 * (walk + q)); sh = Vector((s * .168, -.005, 1.37)); el = sh + Vector((s * .07, .27 * math.sin(w), -.27 * math.cos(w))); arms.append((sh, el, el + Vector((s * -.015, .25 * math.sin(e), -.25 * math.cos(e)))))
    return legs, arms
def win(T, walk=None, stand=0):
    """Motorcycle-taxi rider: orange vest, long sleeves, jeans, sunglasses. walk = phase 0..1 of the walk cycle, None = standing.
    stand = 0..1 blends that walking pose into the standing one."""
    sk = 'skinB'
    if walk is not None and stand < 1:
        a = 6.28318 * walk; g = 1 - stand; T = T @ Matrix.Translation((.014 * math.sin(a + .3) * g, 0, (-.034 + .016 * -math.cos(2 * a - .5)) * g)); legs, arms = _limbs(walk)
        L = [(Vector((-.085, 0, .84)), Vector((-.11, 0, .08)), Vector((-.3, 1, 0))), (Vector((.085, 0, .84)), Vector((.16, .13, .08)), Vector((.45, 1, 0)))]
        A = [(Vector((-.168, -.005, 1.37)), Vector((-.25, .06, 1.12)), Vector((-.12, .3, 1.2))), (Vector((.168, -.005, 1.37)), Vector((.36, -.06, 1.16)), Vector((.2, .06, .97)))]
        for (h, an, toe), (h2, an2, toe2) in zip(legs, L): h = h.lerp(h2, stand); an = an.lerp(an2, stand) + Vector((0, 0, .05 * math.sin(math.pi * stand))) * (h.x > 0); leg(T, h, knee(h, an), an, sk, 'jean', 1, r=.072, toe=tuple(toe.lerp(toe2, stand)))
        loft(T, [(0, 0, .76), (0, 0, .86), (0, 0, .95)], [(.16, .115), (.165, .12), (.155, .11)], 'jean', 22)
        T = T @ Matrix.Rotation(.13 * math.cos(a) * g, 4, 'Z') @ Matrix.Rotation(-.035 * g, 4, 'X')
        for s, p, q in zip((-1, 1), arms, A): arm(T, *(u.lerp(v, stand) for u, v in zip(p, q)), sk, 'shirtb', 2, palm=tuple(Vector((-s, 0, 0)).lerp(Vector((0, 0, 1)), stand)))
        if stand > .3: box(T @ Matrix.Translation(arms[0][2].lerp(A[0][2], stand) - A[0][2]), -.12, -.06, .375, .4, 1.2, 1.32, 'shade')   # the phone comes up with the hand
    else:
        _stand(T, sk)
    W = [(0, 0, .88), (0, .005, 1.02), (0, .01, 1.18), (0, 0, 1.33), (0, -.01, 1.42), (0, -.01, 1.47)]; Q = [(.165, .122), (.16, .118), (.182, .125), (.195, .115), (.12, .085), (.058, .055)]
    loft(T, W, Q, 'shirtb', 26); loft(T, W[:5], Q[:5], 'orange', 34, arc=(104, 436), grow=.02)
    for z in (0, 1): loft(T, [(0, .006 , .98 + z * .2), (0, .007, 1.01 + z * .2)], [(.162 + z * .021, .119 + z * .005)] * 2, 'cream2', 34, arc=(104, 436), grow=.024, k=2)
    loft(T, [(0, -.01, 1.44), (0, .005, 1.53)], [(.05, .05)] * 2, sk, 12); H = head(T, (0, .015, 1.63), sk, look=.25, smile=1)
    for s in (-1, 1): ball(H, (s * .05, .128, .03), (.038, .014, .027), 'shade', 12); tube(T3(H, (s * .085, .11, .038)), T3(H, (s * .125, 0, .03)), .005, 'shade', 5)
    ball(H, (0, -.014, .035), (.134, .143, .15), 'hairb', 22, rot=Matrix.Rotation(.5, 3, 'X'), cut=-.12)
    for i in range(11): x = -.1 + i * .02; loft(H, [(x * .7 + .02, -.02, .185 - x * x * 3), (x + .012, .085, .165 - x * x * 3), (x - .014, .132 - x * x * 3, .1 - .012 * (i % 3) - x * x * 2)], [(.02, .016), (.022, .018), (.006, .006)], 'hairb', 8)   # side-swept fringe
    for s in (-1, 1): loft(T, [(s * .075, -.05, 1.485), (s * .062, .045, 1.475), (s * .03, .1, 1.43)], [(.012, .03), (.012, .032), (.01, .026)], 'shirtb', 10)
def _stand(T, sk):
    leg(T, (-.085, 0, .84), (-.1, .03, .46), (-.11, 0, .08), sk, 'jean', 1, r=.072, toe=(-.3, 1, 0)); leg(T, (.085, 0, .84), (.14, .09, .47), (.16, .13, .08), sk, 'jean', 1, r=.072, toe=(.45, 1, 0))
    loft(T, [(0, 0, .76), (0, 0, .86), (0, 0, .95)], [(.16, .115), (.165, .12), (.155, .11)], 'jean', 22)
    arm(T, (.168, -.005, 1.37), (.36, -.06, 1.16), (.2, .06, .97), sk, 'shirtb', 2); arm(T, (-.168, -.005, 1.37), (-.25, .06, 1.12), (-.12, .3, 1.2), sk, 'shirtb', 2)
    box(T, -.12, -.06, .375, .4, 1.2, 1.32, 'shade')                                          # brick phone / pager
def driver(T):
    """Tuk-tuk driver, seated at the tuk-tuk's own coordinates: faded cap, khaki shirt, towel on the neck."""
    sk = 'skinC'
    for s in (-1, 1): leg(T, (s * .09, .14, .85), (s * .17, .52, .87), (s * .17, .53, .49), sk, 'jean', 1, r=.07, toe=(s * .3, 1, 0), shoe='slip')
    loft(T, [(0, .1, .8), (0, .12, .9), (0, .13, 1.0)], [(.165, .13), (.17, .14), (.165, .13)], 'jean', 22)
    loft(T, [(0, .12, .93), (0, .15, 1.05), (0, .155, 1.18), (0, .14, 1.31), (0, .13, 1.39), (0, .13, 1.43)], [(.172, .14), (.178, .15), (.185, .135), (.188, .11), (.12, .085), (.058, .055)], 'khaki', 26)
    for s in (-1, 1): arm(T, (s * .165, .14, 1.34), (s * .29, .24, 1.12), (s * .325, .33, 1.05), sk, 'khaki', .75)
    loft(T, [(-.13, .27, 1.2), (-.11, .18, 1.38), (0, .075, 1.4), (.11, .18, 1.38), (.12, .28, 1.16)], [(.032, .016)] * 5, 'cream2', 10)
    loft(T, [(0, .13, 1.38), (0, .145, 1.46)], [(.05, .05)] * 2, sk, 12); H = head(T, (0, .165, 1.53), sk, look=.12, smile=1.6)
    ball(H, (0, -.012, .045), (.135, .145, .135), 'hairb', 20, rot=Matrix.Rotation(.45, 3, 'X'), cut=-.1); ball(H, (0, .0, .065), (.139, .15, .12), 'capb', 22, cut=.02)
    loft(H, [(0, .1, .07), (0, .17, .068), (0, .225, .055)], [(.115, .012), (.105, .01), (.06, .006)], 'capb', 16, k=4)
def face(x, y, deg, z=0, s=1.0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Z') @ Matrix.Scale(s, 4)
if __name__ == '__main__':
    box(I, -20, 20, -20, 20, -.2, 0, 'walk')
    d = .72; p = lambda i: (d * i, -d * i)
    somsri(face(*p(-1), 128)); stool(*p(0)); nuat(face(*p(0), 140)); win(face(*p(1), 130))
    render('people', (0, 0, .82), 3.1, 1000, 20, .7)
