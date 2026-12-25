"""Worn city road: cracks, tar patches, manholes, drain grates, puddles, painted kerbs. Road surface is z = -0.2."""
from kit import *
Z = -.2
def _asphalt():
    s = N('road'); a = s.mix(s.noise((.35, .35, .35), .35, .65), rgb('#575550'), rgb('#716d64'))
    a = s.mix(s.mul(s.noise((28, 28, 28), .45, .7, 2), .35), a, rgb('#8d887c'))                    # aggregate
    v = s.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); w = s.n('TexNoise'); w.inputs['Scale'].default_value = 1.6; s.l(s.pos((1, 1, 1)), w.inputs['Vector'])
    m = s.n('MixRGB'); m.inputs[0].default_value = .18; s.l(s.pos((.55, .55, .55)), m.inputs[1]); s.l(w.outputs[1], m.inputs[2]); s.l(m.outputs[0], v.inputs['Vector'])
    r = s.n('MapRange'); r.inputs[1].default_value = .012; r.inputs[2].default_value = .003; s.l(v.outputs[0], r.inputs[0])
    a = s.mix(s.mul(s.mul(r.outputs[0], s.noise((.3, .3, .3), .5, .6, 3)), .85), a, rgb('#23211d'))    # cracks
    a = s.mix(s.mul(s.noise((.9, .9, .9), .58, .75, 7), .5), a, rgb('#37342e'))                    # oil
    a = s.mix(s.mul(s.ao(.5, .4, .95), .6), a, rgb('#2b2620')); M['road'] = s.done(a, .93, 0, s.noise((30, 30, 30), .2, .8), .4)
_asphalt()
def _patch(name, h):
    s = N(name); a = s.mix(s.noise((1.2, 1.2, 1.2), .3, .7), rgb(h), tuple(v * .75 for v in rgb(h)[:3]) + (1,)); a = s.mix(s.mul(s.noise((30, 30, 30), .5, .7, 2), .3), a, rgb('#77736a')); M[name] = s.done(a, .9, 0, s.noise((25, 25, 25), .2, .8), .6)
_patch('patch', '#3f3e3b'); _patch('tar', '#24231f'); _patch('wet', '#413d36')
s = N('water'); M['water'] = s.done(s.mix(s.noise((.8, .8, .8), .35, .65, 3), rgb('#2c2b26'), rgb('#4a4436')), .04)
s.b.inputs['Specular IOR Level'].default_value = 1.0
def _worn(name, h, amt=.52):
    s = N(name); a = s.mix(s.noise((2.2, 2.2, 2.2), amt, amt + .08, 9), rgb(h), rgb('#6b675d')); M[name] = s.done(s.mix(s.mul(s.noise((.7, .7, .7), .4, .7), .3), a, rgb('#4a443a')), .85)
_worn('mark', '#d2ccb8', .54); _worn('kerbr', '#a5392c', .55); _worn('kerbw', '#d3ccb8', .55)
def blob(x, y, rx, ry, z, mat, seed=0, grow=0, n=70):
    v = [Vector((x, y, z))]
    for i in range(n):
        a = 6.28318 * i / n; k = 1 + .55 * noise.noise((math.cos(a) * 1.3 + seed, math.sin(a) * 1.3, seed * .7)) + .12 * noise.noise((math.cos(a) * 5, math.sin(a) * 5 + seed, 3))
        v.append(Vector((x + (rx * k + grow) * math.cos(a), y + (ry * k + grow) * math.sin(a), z)))
    add(mat, v, [(0, i + 1, (i + 1) % n + 1) for i in range(n)])
def puddle(x, y, rx, ry, seed): blob(x, y, rx, ry, Z + .004, 'wet', seed, .13); blob(x, y, rx, ry, Z + .008, 'water', seed)
def patch(x, y, w, d, ang=0):
    T = Matrix.Translation((x, y, Z)) @ Matrix.Rotation(ang, 4, 'Z'); box(T, -.06, w + .06, -.06, d + .06, -.05, .003, 'tar'); box(T, 0, w, 0, d, -.05, .012, 'patch')
def manhole(x, y, r=.36):
    c = Vector((x, y, Z)); tube(c - Vector((0, 0, .05)), c + Vector((0, 0, .008)), r + .13, 'concd', 32); tube(c, c + Vector((0, 0, .016)), r, 'iron', 32)
    for a in range(-4, 5):
        for b in range(-4, 5):
            p, q = a * .075, b * .075
            if p * p + q * q < (r - .05) ** 2: box(I, x + p - .024, x + p + .024, y + q - .011 - .012 * ((a + b) % 2), y + q + .011 + .012 * ((a + b) % 2), Z, Z + .024, 'steel' if (a * b) % 3 == 0 else 'iron')
def drain(x, y):
    box(I, x - .4, x + .4, y - .32, y, Z - .05, Z + .006, 'inside'); box(I, x - .45, x + .45, y - .37, y - .32, Z, Z + .02, 'concd')
    for i in range(12): box(I, x - .4 + i * .068, x - .37 + i * .068, y - .32, y, Z, Z + .018, 'iron')
def road():
    box(I, -22, 60, -9.6, -4.4, -.4, Z, 'road'); box(I, -9.6, -4.4, -40, -9.6, -.4, Z, 'road'); box(I, -9.6, -4.4, -4.4, 60, -.4, Z, 'road'); 
    box(I, -4.2, 60, -40, -9.8, -.25, 0, 'walk')                                                # opposite pavement
    for i in range(64):                                                                           # red and white no-parking kerbs
        k = 'kerbr' if i % 2 else 'kerbw'; box(I, -4.4 + i, -3.4 + i, -4.4, -4.2, Z, .02, k if i < 8 else 'conc'); box(I, -4.4 + i, -3.4 + i, -9.8, -9.6, Z, .02, k)
        box(I, -4.4, -4.2, -4.2 + i, -3.2 + i, Z, .02, k if i < 5 else 'conc')
    for i in range(16): box(I, -3 + i * 3.4, -1.4 + i * 3.4, -7.06, -6.94, Z, Z + .005, 'mark'); box(I, -7.06, -6.94, -3 + i * 3.4, -1.4 + i * 3.4, Z, Z + .005, 'mark')
    patch(6.9, -6.4, 2.3, 1.2, .03); patch(1.2, -8.9, 1.5, 1.0, -.04); patch(12.4, -8.9, 3.4, .55, 0); patch(3.1, -5.5, .8, .7, .1); patch(9.6, -9.3, 1.1, 1.3)
    manhole(4.9, -6.1); manhole(9.0, -8.1); manhole(-1.4, -5.8); drain(1.0, -4.42); drain(10.4, -4.42); drain(6.0, -9.2)
    puddle(1.9, -4.85, 1.25, .28, 2.3); puddle(10.9, -5.35, 1.0, .42, 5.1); puddle(5.2, -8.75, 1.2, .45, 8.4); puddle(8.0, -7.45, .5, .22, 1.2); puddle(-.6, -7.6, .75, .35, 4.4); puddle(13.6, -6.6, .9, .3, 3.3)
