"""Pa Somsri's noodle stall as one unit, so her shadow and the cart always agree. Origin: middle of the cart, on the ground."""
from kit import *
from people import *
from vehicles import wheel, at
blk = N('broth'); M['broth'] = blk.done(blk.mix(blk.noise((9, 9, 9), .4, .6, 3), rgb('#4a2413'), rgb('#7a4322')), .12)
s = N('cabinet'); M['cabinet'] = s.done(rgb('#a9c0bd'), .06); s.b.inputs['Alpha'].default_value = .2
SELLER = (-1.0, .42, 190, 1.12)
def pot_world():
    T = face(SELLER[0], SELLER[1], SELLER[2], 0, SELLER[3]); return T @ Vector(POT)
def stall(p=None, T=None):
    """p = phase of the cooking loop, None = standing still."""
    T = T or Matrix.Identity(4); S_ = T @ face(SELLER[0], SELLER[1], SELLER[2], 0, SELLER[3]); somsri(S_, p); pw = pot_world(); q = random.Random(9)
    box(T, -.85, .95, -.4, .4, .45, .9, 'woodl'); box(T, -.9, 1.0, -.45, .45, .9, .95, 'steel'); box(T, -.8, .9, -.415, -.4, .5, .86, 'framew')
    quad(T, [(-.72, -.418, .53), (.82, -.418, .53), (.82, -.418, .83), (-.72, -.418, .83)], 's_noodle', [(0, 0), (1, 0), (1, 1), (0, 1)])
    for a in (-.55, .65):
        for b in (-.47, .47): wheel(T @ Matrix.Translation((a, b, 0)) @ Matrix.Rotation(1.5708, 4, 'Z'), (0, 0, .28), .28, .035, 14)
    x, y, z = pw; tube(T3(T, (x, y, .95)), T3(T, (x, y, z + .06)), .2, 'steel', 28); ring_(T, (x, y, z + .06), .2, .014, 'steel', 28); ring_(T, (x, y, z - .04), .203, .006, 'steel', 28)
    tube(T3(T, (x, y, z + .0605)), T3(T, (x, y, z + .062)), .188, 'broth', 28)
    for s_ in (-1, 1): bar_(T, [(x + s_ * .2, y - .05, z - .02), (x + s_ * .26, y, z - .01), (x + s_ * .2, y + .05, z - .02)])
    # glass cabinet with noodles, greens and hanging meatballs
    for a in (0, .9):
        for b in (-.32, .3): box(T, a - .012, a + .012, b - .012, b + .012, .95, 1.5, 'steel')
    box(T, -.02, .92, -.34, .32, 1.5, 1.54, 'redp'); box(T, 0, .9, -.32, .3, .95, .97, 'framew'); box(T, 0, .9, -.32, .3, 1.2, 1.21, 'steel')
    for i in range(3):
        for j in range(2): ball(T, (.16 + i * .29, -.16 + j * .28, 1.0), (.11, .1, .055), ('noodle', 'leaf2', 'noodle')[i], 12)
    for i in range(6): ball(T, (.12 + i * .13, -.2, 1.25), (.055, .06, .04), ('clay', 'cloth3')[i % 2], 10)
    for i in range(5):
        tube(T3(T, (.1 + i * .17, -.25, 1.5)), T3(T, (.1 + i * .17, -.25, 1.33)), .004, 'cable', 4)
        for k in range(3): ball(T, (.1 + i * .17, -.25, 1.44 - k * .045), (.022,) * 3, 'woodl', 8)
    quad(T, [(0, -.325, .97), (.9, -.325, .97), (.9, -.325, 1.5), (0, -.325, 1.5)], 'cabinet'); quad(T, [(-.005, -.32, .97), (-.005, .3, .97), (-.005, .3, 1.5), (-.005, -.32, 1.5)], 'cabinet')
    for i in range(7): tube(T3(T, (-.22, -.27, .95 + i * .03)), T3(T, (-.22, -.27, .985 + i * .03)), .055, 'framew', 14, .09)                     # stacked bowls
    for i, m in enumerate(('redp', 'yell', 'leaf2', 'skinny')): tube(T3(T, (-.75 + i * .11, -.34, .95)), T3(T, (-.75 + i * .11, -.34, 1.05)), .042, m, 10, .036)   # condiments
    c = Vector((.35, .1, 2.75)); tube(T3(T, (.35, .36, .95)), T3(T, (.35, .36, 1.5)), .025, 'iron', 6); tube(T3(T, (.35, .34, 1.5)), T @ c, .025, 'iron', 6)
    for i in range(16):
        a, b = i * math.pi / 8, (i + 1) * math.pi / 8; f = lambda a, r, z_: T @ (c + Vector((r * math.cos(a), r * math.sin(a), z_))); m = 'aw_red' if i // 2 % 2 else 'cloth1'
        add(m, [T @ c, f(a, .7, -.2), f(b, .7, -.2)], [(0, 1, 2)]); add(m, [f(a, .7, -.2), f(a, 1.3, -.52), f(b, 1.3, -.52), f(b, .7, -.2)], [(0, 1, 2, 3)]); add(m, [f(a, 1.3, -.52), f(a, 1.31, -.62), f(b, 1.31, -.62), f(b, 1.3, -.52)], [(0, 1, 2, 3)])
def bar_(T, pts): loft(T, pts, [(.012, .012)] * len(pts), 'steel', 8)
