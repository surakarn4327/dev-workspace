"""The whole block for the playable corner: more shophouses on both streets and things on the pavement."""
from shophouse import *
from vehicles import *
from road import *
def extra(T, i, wall, floors, o, flip):
    u = i * W; bay(T, u, W, wall, floors, o, flip)
    if floors > 2:
        for a in (u, u + W - .1): box(T, a, a + .1, -9, 0, F0, F0 + FH * floors, wall)
        box(T, u, u + W, -9, -8.9, F0, F0 + FH * floors, wall)
extra(A, 3, 'cream', 2, dict(win=['curtain', 'grille'], rail='slat', ac=[1], roof='gable', shop='open', aw=['green'], sign='salon', tin=['roof2', 0], pots=0), False)
extra(A, 4, 'blue', 3, dict(win=['grille', 'open', 'curtain'], rail='panel', ac=[0, 2], dry=1, roof='flat', shop='half', aw=['tan'], sign='repair', tin=[0, 0, 'roof'], railm='white'), False)
extra(A, 5, 'white', 2, dict(win=['open', 'curtain'], rail='block', dry=1, roof='gable', roofm='roof2', shop='open', aw=['red'], sign='chicken', tin=['roofg', 0]), False)
extra(A, 6, 'mint', 2, dict(win=['curtain', 'grille'], rail='slat', ac=[1], roof='gable', shop='closed', aw=['cblue'], sign='dentist', tin=[0, 'roof']), False)
extra(A, 7, 'pink', 3, dict(win=['grille', 'curtain', 'open'], rail='block', roof='flat', shop='half', aw=['green', 'cloth1'], sign='tailor', tin=[0, 0, 0]), False)
extra(A, 8, 'cream', 2, dict(win=['open', 'grille'], rail='slat', roof='gable', shop='open', aw=['tan'], tin=[0, 0]), False)
extra(B, 2, 'pink', 2, dict(win=['curtain', 'open'], rail='slat', ac=[1], pots=1, roof='gable', roofm='roof2', shop='open', aw=['red', 'cloth1'], sign='lotto', tin=['roof', 0], fr='framew'), True)
extra(B, 3, 'blue', 3, dict(win=['open', 'grille', 'curtain'], rail='block', ac=[0], dry=2, roof='flat', shop='half', aw=['green'], sign='books', tin=[0, 'roofg', 0]), True)
extra(B, 4, 'ochre', 2, dict(win=['grille', 'curtain'], rail='panel', roof='gable', shop='closed', aw=['cblue'], tin=['roof2', 0]), True)
extra(B, 5, 'mint', 2, dict(win=['open', 'curtain'], rail='slat', roof='gable', shop='open', aw=['tan'], tin=[0, 'roof']), True)
def booth(x, y):
    """Street phone booth."""
    T = Matrix.Translation((x, y, 0)); box(T, -.45, .45, -.45, .45, 0, .1, 'conc')
    for a in (-.42, .42):
        for b in (-.42, .42): box(T, a - .03, a + .03, b - .03, b + .03, .1, 2.2, 'yell')
    box(T, -.48, .48, -.48, .48, 2.15, 2.4, 'body_b'); box(T, -.42, .42, .4, .43, .1, 2.15, 'framew'); box(T, .39, .42, -.4, .4, .1, 2.15, 'framew')
    for z in (.75, 1.45): box(T, -.44, -.4, -.4, .4, z, z + .03, 'yell')
    quad(T, [(-.42, -.4, .12), (-.42, .4, .12), (-.42, .4, 2.12), (-.42, -.4, 2.12)], 'pane')
    box(T, -.2, .16, .22, .4, 1.05, 1.6, 'body_b'); box(T, -.12, .08, .2, .23, 1.38, 1.52, 'steel'); box(T, -.27, -.21, .2, .3, 1.15, 1.5, 'tyre')
def bench(x, y, deg):
    T = at(x, y, deg); [box(T, -.8, .8, -.2 + i * .14, -.09 + i * .14, .42, .46, 'woodl') for i in range(3)]; [box(T, -.8, .8, .22, .26, .58 + i * .14, .68 + i * .14, 'woodl') for i in range(2)]
    for a in (-.65, .65): box(T, a - .03, a + .03, -.2, .26, 0, .42, 'iron'); box(T, a - .03, a + .03, .22, .27, .4, .86, 'iron')
booth(16.6, -3.3); bench(19.2, -1.9, 0)
for i, c in enumerate(('v_green', 'v_red', 'v_blue')): bike(21.5 + i * .85, -3.1, -1.4 - .05 * i, c, i == 1)
bike(-3.1, 8.6, 3.25, 'v_black')
for x, y, s in ((15.6, -1.1, 1.2), (18.0, -1.2, 1.3), (20.6, -1.1, 1.1), (24.8, -1.2, 1.4), (-1.2, 14.0, 1.3)): plant((x, y, 0), s)
for x, y, z_, m in ((23.2, -1.35, 0, 'bluep'), (23.2, -1.35, .33, 'yell'), (23.85, -1.3, 0, 'redp'), (-1.5, 12.2, 0, 'yell')): crate(x, y, z_, m)
patch(16.5, -8.6, 2.6, 1.0, .02); patch(20.5, -6.2, 1.4, 1.1, -.05); manhole(18.4, -6.0); puddle(17.6, -5.1, 1.1, .3, 6.2); puddle(22.4, -8.7, 1.2, .5, 7.7); patch(-7.9, 3.0, 1.2, 2.4, .04); puddle(-5.3, 5.5, .35, 1.3, 9.1); manhole(-6.2, 1.2); drain(17.0, -4.42)
pole(24.4, -3.7)
box(I, -40, -9.8, -40, -9.8, -.25, 0, 'walk'); box(I, -9.8, -9.6, -40, -9.6, -.2, .02, 'conc'); box(I, -40, -9.6, -9.8, -9.6, -.2, .02, 'conc'); box(I, -4.4, -4.2, -40, -9.6, -.2, .02, 'conc')
gloss('fur', '#a8763f', .9, 0, .5); gloss('furd', '#4f3621', .9, 0, .5); gloss('furw', '#d8cbb0', .9, 0, .5)
MELT['fur'] = .011; MELT['furd'] = .008
def dog(x, y, deg):
    """Soi dog, chin on its paws, fast asleep. Faces local +x."""
    T = at(x, y, deg, 1.15); f = dict(ref=(0, 1, 0))
    loft(T, [(-.36, 0, .12), (-.26, 0, .15), (-.05, 0, .155), (.14, 0, .175), (.26, 0, .185)], [(.09, .09), (.135, .135), (.115, .125), (.125, .14), (.085, .1)], 'fur', 20, **f)
    loft(T, [(.2, 0, .2), (.32, 0, .2), (.41, 0, .165)], [(.09, .1), (.075, .08), (.075, .075)], 'fur', 16, **f)                                   # neck
    ball(T, (.45, 0, .15), (.1, .092, .085), 'fur', 20); loft(T, [(.49, 0, .135), (.55, 0, .12), (.585, 0, .115)], [(.066, .058), (.052, .045), (.046, .04)], 'fur', 14, **f)
    for s_ in (-1, 1):
        ball(T, (-.24, s_ * .13, .11), (.125, .065, .105), 'fur', 16); loft(T, [(-.22, s_ * .18, .04), (-.1, s_ * .2, .035), (.0, s_ * .2, .032)], [(.04, .035), (.034, .03), (.04, .03)], 'fur', 12, **f)     # haunch, hind foot
        loft(T, [(.16, s_ * .1, .11), (.24, s_ * .115, .05), (.42, s_ * .095, .035), (.56, s_ * .075, .033)], [(.06, .06), (.043, .04), (.034, .03), (.042, .032)], 'fur', 12, **f)                                # front leg
        ball(T, (.56, s_ * .075, .033), (.05, .04, .03), 'furw', 12)
        loft(T, [(.41, s_ * .055, .205), (.4, s_ * .1, .235), (.43, s_ * .135, .195), (.45, s_ * .14, .15)], [(.045, .016), (.045, .014), (.036, .012), (.01, .006)], 'furd', 12)                                   # folded ear
        loft(T, [(.495, s_ * .048, .185), (.522, s_ * .053, .172), (.54, s_ * .045, .158)], [(.005, .005), (.008, .007), (.004, .004)], 'rubber', 6)                                                           # closed eye
    loft(T, [(.565, 0, .118), (.6, 0, .113), (.625, 0, .108)], [(.049, .043), (.045, .04), (.025, .024)], 'furd', 14, **f); ball(T, (.632, 0, .128), (.02, .026, .018), 'rubber', 10)
    loft(T, [(-.4, 0, .11), (-.52, .06, .05), (-.5, .2, .035), (-.36, .3, .03), (-.22, .33, .03)], [(.04, .04), (.034, .034), (.032, .03), (.028, .026), (.012, .012)], 'fur', 12, **f)                                # tail
dog(-.9, -2.7, -112)
for x, y, s_ in ((3.0, -12.4, 1.2), (3.7, -12.5, 1.0), (9.6, -12.3, 1.3), (14.2, -11.6, 1.2)): plant((x, y, 0), s_, 'redp' if s_ == 1.0 else 'clay')
bench(6.4, -12.2, 180); bench(11.9, -11.9, 180)
for x, y, z_, m in ((8.2, -12.2, 0, 'redp'), (8.2, -12.2, .33, 'bluep'), (8.85, -12.3, 0, 'yell')): crate(x, y, z_, m)
for x, y, m in ((.9, -12.6, 'bluep'), (1.6, -12.7, 'leaf')): tube((x, y, 0), (x, y, .85), .27, m, 20, .31); tube((x, y, .85), (x, y, .9), .33, m, 20, .3)
manhole(7.4, -10.9); tube((16.0, -11.0, 0), (16.0, -11.0, .55), .13, 'v_red', 14); ball(I, (16.0, -11.0, .58), (.14, .14, .1), 'v_red', 14)
