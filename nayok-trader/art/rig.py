"""Turn a person from people.py into a jointed model the game can pose live. Usage: rig.py win
Writes src/street/<name>.bin (mesh, bones) and ART_OUT/<name>_skin.npy (colour | open sky | normals), which skin.py turns into webp. The model is built once with its limbs apart, then baked. Bone order must match src/street/figure.ts."""
import os, struct, sys
import numpy as np
import people
from kit import *
BONES = ['body', 'pelvis', 'head'] + [f'{b}{s}' for s in 'LR' for b in ('uarm', 'larm', 'hand')] + [f'{b}{s}' for s in 'LR' for b in ('uleg', 'lleg', 'foot')] + ['prop']
ARM = lambda s: [Vector((s * .168, -.005, 1.37)), Vector((s * .168 + s * .279 * .45, -.005, 1.37 - .279 * .893)), Vector((s * .168 + s * .529 * .45, -.005, 1.37 - .529 * .893))]
LEG = lambda s: [Vector((s * .085, 0, .84)), Vector((s * .085, 0, .455)), Vector((s * .085, 0, .07))]
parts = []                                                       # (part name, geometry)
def grab(name):
    parts.append((name, {m: (list(v), list(f), list(u)) for m, (v, f, u) in G.items()})); G.clear()
def split(fn, name):
    def run(*a, **k):
        grab('body'); out = fn(*a, **k); grab(name(a)); return out
    return run
side = lambda a: 'L' if a[1][0] < 0 else 'R'
arm0, leg0, head0 = people.arm, people.leg, people.head
people.arm = split(lambda T, sh, el, wr, *a, **k: arm0(T, *ARM(-1 if sh[0] < 0 else 1), *a, **{**k, 'palm': (0, 0, 1)}), lambda a: 'arm' + side(a))
people.leg = split(lambda T, h, kn, an, *a, **k: leg0(T, *LEG(-1 if h[0] < 0 else 1), *a, **{**k, 'toe': (0, 1, 0)}), lambda a: 'leg' + side(a))
def head(T, *a, **k): grab('body'); return head0(T, *a, **k)
people.head = head
name = sys.argv[1]; getattr(people, name)(I); grab('head')
step = lambda x, w: min(1, max(0, x / (2 * w) + .5)) ** 2 * (3 - 2 * min(1, max(0, x / (2 * w) + .5)))
def weights(part, mat, p):
    """Two bones and the share of the second."""
    b = BONES.index
    if part == 'head': return (b('body'),) * 2 + (0,) if mat == 'shirtb' else (b('head'),) * 2 + (0,)
    if part == 'body': return (b('prop'),) * 2 + (0,) if mat == 'shade' else (b('pelvis'),) * 2 + (0,) if mat == 'jean' else (b('body'),) * 2 + (0,)
    s = part[-1]; J = (ARM if part[:3] == 'arm' else LEG)(-1 if s == 'L' else 1); d = (J[2] - J[0]).normalized(); n = ('uarm', 'larm', 'hand') if part[:3] == 'arm' else ('uleg', 'lleg', 'foot')
    if part[:3] == 'leg' and mat == 'shoe': return (b('foot' + s),) * 2 + (0,)
    t = (p - J[2]).dot(d) if part[:3] == 'arm' else (.0 if p.z > .11 else 1)
    if part[:3] == 'leg' and mat != 'jean' and p.z < .11: return (b('foot' + s),) * 2 + (0,)
    if part[:3] == 'arm' and t > -.03 and mat != 'shirtb': return b('larm' + s), b('hand' + s), step(t, .03)
    return b(n[0] + s), b(n[1] + s), step((p - J[1]).dot(d), .06)
objs = []; tags = []
for part, geo in parts:
    if not geo: continue
    before = set(sc.objects); G.clear(); G.update(geo); emit()
    for o in [o for o in sc.objects if o not in before]:
        mat = o.name.split('.')[0]; dg = bpy.context.evaluated_depsgraph_get(); tris = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
        budget = 2600 if part == 'head' and mat in ('skinB', 'hairb') else 1100 if mat in ('shirtb', 'orange', 'jean') else 900 if mat.startswith('skin') else 260
        if tris > budget: q = o.modifiers.new('d', 'DECIMATE'); q.ratio = budget / tris
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); smooth = mat in SMOOTH or mat in MELT
        n = bpy.data.objects.new('part', me); sc.collection.objects.link(n); bpy.data.objects.remove(o)
        a = me.attributes.new('tag', 'INT', 'POINT'); a.data.foreach_set('value', [len(tags)] * len(me.vertices)); tags.append((part, mat))
        if not me.uv_layers: me.uv_layers.new(name='UVMap')
        me.uv_layers[0].name = 'UVMap'; objs.append(n); print(part, mat, tris, '->', sum(len(p.vertices) - 2 for p in me.polygons), smooth)
for o, (part, mat) in zip(objs, tags):
    if mat in ('orange', 'cream2'): continue                     # open shells, already right
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=.0002); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False)
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); ob = objs[0]; me = ob.data
at = me.uv_layers.new(name='atlas'); me.uv_layers['UVMap'].active_render = True; me.uv_layers.active = at
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004); bpy.ops.object.mode_set(mode='OBJECT')
SIZE = 1024; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.bake.margin = 6
def bake(kind, **k):
    im = bpy.data.images.new(kind, SIZE, SIZE, float_buffer=False)
    for m in me.materials:
        t = m.node_tree; q = t.nodes.new('ShaderNodeTexImage'); q.image = im; t.nodes.active = q
    bpy.ops.object.bake(type=kind, **k); return np.array(im.pixels[:]).reshape(SIZE, SIZE, 4)[::-1, :, :3]
w = bpy.data.worlds.new('w'); sc.world = w; w.light_settings.distance = .6
col = bake('DIFFUSE', pass_filter={'COLOR'}); ao = bake('AO')
def flip(): bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode='OBJECT')
flip(); ao = np.maximum(ao, bake('AO')); flip()                  # some lofts are wound inside out, so take whichever side is open; the shader turns normals to the camera
nor = bake('NORMAL', normal_space='OBJECT')   # carries the cloth folds
OUT_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/public/art/'
print('colour range', col.min(), col.max(), 'ao', ao.mean())
np.save(OUT + name + '_skin.npy', (np.clip(np.concatenate([col, ao, nor], 1), 0, 1) * 255).astype('uint8'))
uv = me.uv_layers['atlas'].data; tag = me.attributes['tag'].data; seen = {}; verts = []; idx = []
me.calc_loop_triangles(); cn = me.corner_normals
for t in me.loop_triangles:
    for l in t.loops:
        vi = me.loops[l].vertex_index; n = cn[l].vector; u = uv[l].uv; key = (vi, round(n.x, 2), round(n.y, 2), round(n.z, 2), round(u.x, 4), round(u.y, 4))
        if key not in seen:
            seen[key] = len(verts); p = me.vertices[vi].co; a, b, k = weights(*tags[tag[vi].value], p)
            verts.append(struct.pack('<3h3b4BxHH', *(round(c * 12000) for c in p), *(round(c * 127) for c in n), a, b, round(k * 255), 0, round(u.x * 65535), round((1 - u.y) * 65535)))
        idx.append(seen[key])
assert len(verts) < 65536
open(os.path.dirname(os.path.dirname(OUT_[:-1])) + '/src/street/' + name + '.bin', 'wb').write(struct.pack('<II', len(verts), len(idx)) + b''.join(verts) + np.array(idx, '<u2').tobytes())
print(len(verts), 'verts', len(idx) // 3, 'triangles', len(verts[0]), 'bytes each')
