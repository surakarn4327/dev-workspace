"""Shared kit: weathered materials, geometry helpers, camera and light. Every game sprite is built with this."""
import bpy, math, os, random
from mathutils import Matrix, Vector, noise
R=random.Random(11)
D=os.path.dirname(os.path.abspath(__file__))+'/'
OUT=os.environ.get('ART_OUT',D+'out/'); os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def rgb(h): 
    c=[int(h[i:i+2],16)/255 for i in(1,3,5)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in c)+(1,)
# ---------- materials ----------
class N:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=s.t.nodes['Principled BSDF'] if 'Principled BSDF' in s.t.nodes else s.t.nodes.new('ShaderNodeBsdfPrincipled')
    def n(s,k,**p):
        q=s.t.nodes.new('ShaderNode'+k)
        for a,v in p.items(): setattr(q,a,v)
        return q
    def l(s,a,b): s.t.links.new(a,b)
    def pos(s,scale):
        g=s.n('NewGeometry'); v=s.n('VectorMath',operation='MULTIPLY'); v.inputs[1].default_value=scale; s.l(g.outputs['Position'],v.inputs[0]); return v.outputs[0]
    def noise(s,scale,lo,hi,detail=6,sc=1):
        q=s.n('TexNoise'); q.inputs['Scale'].default_value=sc; q.inputs['Detail'].default_value=detail; s.l(s.pos(scale),q.inputs['Vector'])
        r=s.n('MapRange'); r.inputs[1].default_value=lo; r.inputs[2].default_value=hi; s.l(q.outputs[0],r.inputs[0]); return r.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        q=s.n('MixRGB',blend_type=mode)
        for i,v in enumerate((f,a,b)):
            if hasattr(v,'is_output'): s.l(v,q.inputs[i])
            else: q.inputs[i].default_value=v
        return q.outputs[0]
    def mul(s,a,b):
        q=s.n('Math',operation='MULTIPLY')
        for i,v in enumerate((a,b)):
            if hasattr(v,'is_output'): s.l(v,q.inputs[i])
            else: q.inputs[i].default_value=v
        return q.outputs[0]
    def ao(s,dist,lo,hi):
        q=s.n('AmbientOcclusion'); q.inputs['Distance'].default_value=dist; q.samples=6
        r=s.n('MapRange'); r.inputs[1].default_value=hi; r.inputs[2].default_value=lo; s.l(q.outputs['AO'],r.inputs[0]); return r.outputs[0]
    def done(s,col,rough=.85,metal=0,bump=None,bs=.3):
        s.l(col,s.b.inputs['Base Color']) if hasattr(col,'is_output') else setattr(s.b.inputs['Base Color'],'default_value',col)
        s.b.inputs['Roughness'].default_value=rough; s.b.inputs['Metallic'].default_value=metal
        if bump: 
            q=s.n('Bump'); q.inputs['Strength'].default_value=bs; q.inputs['Distance'].default_value=.02; s.l(bump,q.inputs['Height']); s.l(q.outputs[0],s.b.inputs['Normal'])
        return s.m
def paint(name,h,dirt=1.0,peel=.62):
    s=N(name); c=rgb(h); dark=tuple(v*.62 for v in c[:3])+(1,); lite=tuple(min(1,v*1.18) for v in c[:3])+(1,)
    a=s.mix(s.noise((.5,.5,.5),.35,.65),dark,lite); a=s.mix(.55,a,c)
    a=s.mix(s.mul(s.noise((1.1,1.1,1.3),peel,peel+.03,9),.85),a,rgb('#a89f8c'))          # peeled plaster
    a=s.mix(s.mul(s.noise((5,5,.22),.5,.78,4),.62*dirt),a,rgb('#4a4438'))                # rain streaks
    a=s.mix(s.mul(s.ao(.55,.35,.95),.72*dirt),a,rgb('#332d25'))                          # grime in corners
    return s.done(a,.9,0,s.noise((7,7,7),.2,.8),.35)
def plain(name,h,rough=.7,metal=0,dirt=.5):
    s=N(name); c=rgb(h); a=s.mix(s.noise((2,2,2),.35,.7),tuple(v*.6 for v in c[:3])+(1,),c)
    a=s.mix(s.mul(s.ao(.25,.3,.95),dirt),a,rgb('#2a241d')); return s.done(a,rough,metal)
def rusty(name,h,amt=.5):
    s=N(name); a=s.mix(s.noise((.9,.9,.9),.35,.65),rgb(h),tuple(v*.6 for v in rgb(h)[:3])+(1,))
    a=s.mix(s.noise((.8,.8,.8),amt,amt+.16,9),a,rgb('#7a4022')); a=s.mix(s.mul(s.noise((3,3,3),.55,.7,8),.6),a,rgb('#41281b'))
    return s.done(a,.75,.1)
def canvas(name,h):
    s=N(name); c=rgb(h); a=s.mix(s.noise((1.5,1.5,1.5),.3,.7),tuple(v*.68 for v in c[:3])+(1,),c)
    a=s.mix(s.mul(s.noise((1.6,1.6,1.6),.48,.68,9),.6),a,rgb('#4f4839')); return s.done(a,.95)
def sign(name):
    s=N('sign_'+name); t=s.n('TexImage'); t.image=bpy.data.images.load(D+'signs/'+name+'.png')
    a=s.mix(s.mul(s.noise((4,4,.5),.5,.75,6),.5),t.outputs[0],rgb('#5a4d3a')); a=s.mix(s.mul(s.noise((2,2,2),.63,.67,9),.7),a,rgb('#8a7a60')); return s.done(a,.6)
M={}
for k,h in dict(mint='#8fb8a4',cream='#cfc3a0',pink='#b98f86',blue='#8fa3ad',ochre='#b89458',white='#c9c4b4').items(): M[k]=paint(k,h)
for k,h in dict(trim='#a9b9aa',conc='#97907f',concd='#7d776a').items(): M[k]=paint(k,h,1.1,.6)
M['deck']=paint('deck','#8d8471',1.0,.6)
M['roof']=rusty('roof','#8d8778',.55); M['roof2']=rusty('roof2','#7f7466',.45); M['roofg']=rusty('roofg','#66857a',.6)
for k,h in dict(green='#2f6f50',cblue='#35628c',red='#9c3a2e',tan='#a87a3c').items(): M['aw_'+k]=canvas('aw_'+k,h)
for k,h in dict(frame='#5b4a38',framew='#b9b29e',iron='#3a3834',ac='#b8b2a0',wood='#6e4c2f',woodl='#96703f',redp='#a3301f',bluep='#2f5f93',yell='#c9982f',tyre='#1d1b1a',cloth1='#c9c0a8',cloth2='#7d9bb0',cloth3='#a8564a',leaf='#4f7a35',leaf2='#6f9440',clay='#96593a',pipe='#8f8a7a',steel='#a3a39d',pole='#8b8474',cable='#161412',skinny='#d6cfba').items(): M[k]=plain(k,h,.65 if k!='steel' else .35,.7 if k=='steel' else 0)
s=N('glass'); M['glass']=s.done(s.mix(s.noise((1.2,1.2,1.2),.35,.65,2),rgb('#1d2a2e'),rgb('#4d6468')),.18)
s=N('inside'); M['inside']=s.done(rgb('#2b2119'),.95)
s=N('shut'); M['shut']=s.done(s.mix(s.mul(s.noise((4,4,.4),.5,.75),.6),rgb('#7f8d8b'),rgb('#5a3c28')),.5,.3)
s=N('asphalt'); M['asphalt']=s.done(s.mix(s.noise((.5,.5,.5),.35,.65),rgb('#5b5954'),rgb('#6f6c64')),.95,0,s.noise((20,20,20),.2,.8),.3)
s=N('walk'); br=s.n('TexBrick'); s.l(s.pos((1,1,1)),br.inputs['Vector']); br.offset=0
for i,h in((1,'#a59d8a'),(2,'#978f7d'),(3,'#6f6859')): br.inputs[i].default_value=rgb(h)
br.inputs['Scale'].default_value=1; br.inputs['Mortar Size'].default_value=.018; br.inputs['Brick Width'].default_value=.6; br.inputs['Row Height'].default_value=.6
a=s.mix(s.mul(s.noise((.55,.55,.55),.42,.66,9),.75),br.outputs[0],rgb('#544d40')); M['walk']=s.done(s.mix(s.mul(s.ao(.5,.4,.95),.6),a,rgb('#2f2a22')),.92)
for k in('corner','med','video','tape','noodle','vert','pawn','poster','taxi','plate','slogan','salon','repair','chicken','dentist','tailor','lotto','books','seng','nowater'): M['s_'+k]=sign(k)
# ---------- mesh batching ----------
G={}
def add(mat,vs,fs,uv=None):
    g=G.setdefault(mat,([],[],[])); o=len(g[0]); g[0].extend(vs)
    for i,f in enumerate(fs): g[1].append([o+q for q in f]); g[2].append(uv if uv else [(0,0)]*len(f))
I=Matrix.Identity(4)
def box(T,u0,u1,n0,n1,z0,z1,mat):
    v=[T@Vector(p) for p in((u0,n0,z0),(u1,n0,z0),(u1,n1,z0),(u0,n1,z0),(u0,n0,z1),(u1,n0,z1),(u1,n1,z1),(u0,n1,z1))]
    add(mat,v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
def quad(T,pts,mat,uv=None): add(mat,[T@Vector(p) for p in pts],[tuple(range(len(pts)))],uv)
def tube(a,b,r,mat,n=8,r2=None):
    a,b=Vector(a),Vector(b); d=(b-a).normalized(); x=d.orthogonal().normalized(); y=d.cross(x); r2=r if r2 is None else r2
    v=[a+(x*math.cos(t)+y*math.sin(t))*r for t in[i*2*math.pi/n for i in range(n)]]+[b+(x*math.cos(t)+y*math.sin(t))*r2 for t in[i*2*math.pi/n for i in range(n)]]
    add(mat,v,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+[tuple(range(n))[::-1],tuple(range(n,2*n))])
def T3(T,p): return T@Vector(p)
def corr(T,p0,pu,pv,mat,pitch=.16,amp=.03,over=0):
    """corrugated sheet: ridges run along pv"""
    p0,pu,pv=Vector(p0),Vector(pu),Vector(pv); L=pu.length; n=max(4,int(L/pitch*4)); nz=pu.cross(pv).normalized()
    if nz.z<0: nz=-nz
    rows=5; v=[]
    for j in range(rows+1):
        for i in range(n+1):
            sheet=int(i/n*L/.9); h=amp*math.sin(i/n*L/pitch*2*math.pi)+.012*((sheet*7)%3)
            v.append(T@(p0+pu*(i/n)+pv*(j/rows)+nz*(h+.02*noise.noise((sheet,j*.7,L)))))
    add(mat,v,[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(rows) for i in range(n)])
def awning(T,u0,u1,z,out,drop,mat,mat2=None):
    n,m=14,5
    for i in range(n):
        a,b=u0+(u1-u0)*i/n,u0+(u1-u0)*(i+1)/n; mt=mat2 if mat2 and (i//2)%2 else mat
        for j in range(m):
            f=lambda q,w:(q,.04+out*w,z-drop*w-.15*math.sin(math.pi*w)*(.35+.65*abs(math.sin(math.pi*3*(q-u0)/(u1-u0))))+.03*math.sin(q*9)*w)
            quad(T,[f(a,j/m),f(b,j/m),f(b,(j+1)/m),f(a,(j+1)/m)],mt)
        s=.05*math.sin(i*1.9); quad(T,[(a,.04+out,z-drop),(b,.04+out,z-drop),(b,.05+out,z-drop-.24-s*.5),(a,.05+out,z-drop-.24+s*.5)],mt)
    for u in(u0+.06,u1-.06): tube(T3(T,(u,.05,z-.95)),T3(T,(u,out,z-drop-.03)),.022,'iron',6)
    tube(T3(T,(u0,.04+out,z-drop-.02)),T3(T,(u1,.04+out,z-drop-.02)),.025,'iron',6)
def plate(T,u0,u1,z0,z1,n,name,flip,th=.09):
    box(T,u0,u1,n-th,n-.005,z0,z1,'frame'); uv=[(0,0),(1,0),(1,1),(0,1)] if not flip else [(1,0),(0,0),(0,1),(1,1)]
    quad(T,[(u0+.02,n+.003,z0+.02),(u1-.02,n+.003,z0+.02),(u1-.02,n+.003,z1-.02),(u0+.02,n+.003,z1-.02)],'s_'+name,uv)
def window(T,u0,u1,z0,z1,kind,fr):
    n=-.32; box(T,u0,u1,n-.05,n,z0,z1,'glass'); k=max(3,round((u1-u0)/.5))
    for i in range(k+1): u=u0+(u1-u0)*i/k; box(T,u-.03,u+.03,n,n+.07,z0,z1,fr)
    for z in(z0,z0+(z1-z0)*.68,z1): box(T,u0,u1,n,n+.08,z-.03,z+.03,fr)
    if kind=='curtain':
        for i in range(k):
            if R.random()<.6: a=u0+(u1-u0)*i/k; box(T,a+.04,a+(u1-u0)/k-.04,n+.001,n+.012,z0+(.0 if R.random()<.5 else .5),z1,R.choice(['cloth1','cloth2','cloth3']))
    if kind=='open':
        for i in range(k):
            if i%2==0: a=u0+(u1-u0)*i/k; box(T,a-.02,a+.02,n+.05,n+.5,z0+.04,z0+(z1-z0)*.66,fr); box(T,a+.04,a+(u1-u0)/k-.04,n-.02,n+.004,z0,z0+(z1-z0)*.66,'inside')
    if kind=='grille':
        m=int((u1-u0)/.14)
        for i in range(m+1): u=u0+(u1-u0)*i/m; box(T,u-.011,u+.011,-.06,-.038,z0,z1,'framew')
        for z in(z0+.12,z0+(z1-z0)*.5,z1-.12): box(T,u0,u1,-.062,-.036,z-.014,z+.014,'framew')
def rail(T,u0,u1,z0,h,mat,kind):
    o=.42; box(T,u0,u1,0,o,z0-.12,z0,'conc'); box(T,u0,u1,o-.12,o+.03,z0+h-.1,z0+h,mat); box(T,u0,u0+.12,0,o,z0,z0+h,mat); box(T,u1-.12,u1,0,o,z0,z0+h,mat)
    if kind=='slat':
        m=int((u1-u0-.24)/.2)
        for i in range(m): u=u0+.12+(u1-u0-.24)*(i+.5)/m; box(T,u-.05,u+.05,o-.1,o-.02,z0,z0+h-.1,mat)
    elif kind=='block':
        w=.3;m=int((u1-u0-.24)/w);w=(u1-u0-.24)/m
        for i in range(m):
            a=u0+.12+w*i; box(T,a,a+.04,o-.1,o,z0,z0+h-.1,mat); box(T,a,a+w,o-.1,o,z0,z0+.05,mat); box(T,a+w*.3,a+w*.8,o-.09,o-.01,z0+.24,z0+.42,mat); box(T,a,a+w,o-.09,o-.02,z0+.31,z0+.35,mat)
        box(T,u0+.1,u1-.1,o-.13,o-.11,z0,z0+h-.1,'inside')
    else:
        box(T,u0+.1,u1-.1,o-.1,o-.02,z0,z0+h-.1,mat)
        for i in range(1,5): z=z0+h*i/5; box(T,u0+.2,u1-.2,o-.02,o+.012,z-.022,z+.022,'trim')
def ac(T,u,z,n=.02):
    box(T,u,u+.85,n+.04,n+.4,z,z+.58,'ac'); c=T3(T,(u+.32,n+.41,z+.29)); d=(T3(T,(0,1,0))-T3(T,(0,0,0)))
    tube(c-d*.01,c+d*.015,.23,'iron',18); tube(c+d*.012,c+d*.03,.07,'ac',10)
    for q in(u+.1,u+.75): box(T,q-.02,q+.02,n,n+.42,z-.05,z,'iron')
    tube(T3(T,(u+.8,n+.1,z+.1)),T3(T,(u+.95,n+.03,z-1.1)),.018,'pipe',5)
def laundry(T,u0,u1,n,z):
    tube(T3(T,(u0,n,z)),T3(T,(u1,n,z)),.02,'steel',6); u=u0+.1
    while u<u1-.4:
        w=R.uniform(.28,.5); h=R.uniform(.45,.85); c=R.choice(['cloth1','cloth2','cloth3','yell','cloth1']); k=5
        for i in range(k): 
            a,b=u+w*i/k,u+w*(i+1)/k; f=lambda q:n+.03*math.sin(q*22); quad(T,[(a,f(a),z),(b,f(b),z),(b,f(b)*1.0+.02,z-h),(a,f(a)+.02,z-h)],c)
        u+=w+R.uniform(.04,.14)
M['fol']=M['leaf']; M['fol2']=M['leaf2']; WILT=0   # 0 = watered, 1 = hanging dead
def plant(p,s=1,pot='clay'):
    p=Vector(p); tube(p,p+Vector((0,0,.3*s)),.13*s,pot,12,.18*s)
    for i in range(R.randint(9,14)):
        a=R.uniform(0,6.28); L=R.uniform(.35,.65)*s; w=.07*s; q=p+Vector((0,0,.28*s)); d=Vector((math.cos(a),math.sin(a),0)); x=Vector((-d.y,d.x,0)); up=R.uniform(.5,1.2)
        P=[q+d*L*t+Vector((0,0,L*up*t*(1.5-t*.95))) for t in(0,.35,.7,1)]
        W=[.2*w,w,w*.8,.02*w]; m=R.choice(['fol','fol2']); up*=1-1.15*WILT
        P=[q+d*L*t*(1-.35*WILT*t)+Vector((0,0,L*up*t*(1.5-t*.95)-WILT*.32*s*t*t+WILT*.16*s*t)) for t in(0,.35,.7,1)]; W=[a*(1-.45*WILT) for a in W]
        for j in range(3): add(m,[P[j]-x*W[j],P[j]+x*W[j],P[j+1]+x*W[j+1],P[j+1]-x*W[j+1]],[(0,1,2,3)])
# ---------- street props ----------
def stool(x,y,m='redp',z=0):
    p=Vector((x,y,z)); tube(p+Vector((0,0,.4)),p+Vector((0,0,.45)),.17,m,10)
    for a in range(4): t=a*math.pi/2+.78; tube(p+Vector((.2*math.cos(t),.2*math.sin(t),0)),p+Vector((.13*math.cos(t),.13*math.sin(t),.4)),.02,m,5)
def table(x,y):
    p=Vector((x,y,0)); tube(p+Vector((0,0,.72)),p+Vector((0,0,.76)),.42,'steel',18); tube(p,p+Vector((0,0,.72)),.035,'iron',6)
    for i in range(3): q=p+Vector((R.uniform(-.2,.2),R.uniform(-.2,.2),.76)); tube(q,q+Vector((0,0,.12)),.04,R.choice(['redp','yell','skinny']),7)
    for t in(.3,1.9,3.4,5.0): stool(x+.68*math.cos(t),y+.68*math.sin(t),R.choice(['redp','redp','bluep']))
def crate(x,y,z,m): 
    box(I,x,x+.55,y,y+.4,z,z+.06,m)
    for i in range(3): 
        h=z+.04+i*.1; box(I,x,x+.55,y,y+.03,h,h+.07,m); box(I,x,x+.03,y,y+.4,h,h+.07,m); box(I,x+.52,x+.55,y,y+.4,h,h+.07,m); box(I,x,x+.55,y+.37,y+.4,h,h+.07,m)
# electric poles + cables
def pole(x,y):
    tube((x,y,0),(x,y,9.6),.17,'pole',10,.12)
    for z in(9.1,8.3): tube((x-.8,y,z) if y<0 and x>0 else (x,y-.8,z),(x+.8,y,z) if y<0 and x>0 else (x,y+.8,z),.06,'pole',6)
def cable(a,b,sag,r=.02):
    a,b=Vector(a),Vector(b); n=18; pt=lambda t:a.lerp(b,t)-Vector((0,0,sag*4*t*(1-t)))
    for i in range(n): tube(pt(i/n),pt((i+1)/n),r,'cable',5)
SMOOTH=set()  # materials shaded smooth
MELT={}      # material -> voxel size: overlapping parts fuse into one surface
def emit():
    """Turn the batched geometry into Blender objects."""
    for m,(v,f,uv) in G.items():
        me=bpy.data.meshes.new(m); me.from_pydata([tuple(p) for p in v],[],f); me.materials.append(M[m])
        l=me.uv_layers.new(); i=0
        for u in uv:
            for q in u: l.data[i].uv=q; i+=1
        ob=bpy.data.objects.new(m,me); me.shade_smooth() if m in SMOOTH else None; sc.collection.objects.link(ob)
        if m in MELT: b=ob.modifiers.new('r','REMESH'); b.mode='VOXEL'; b.voxel_size=MELT[m]; b.use_smooth_shade=True; b=ob.modifiers.new('s','SMOOTH'); b.factor=.5; b.iterations=4
        if m in('mint','cream','pink','ochre','conc','concd','trim'): b=ob.modifiers.new('b','BEVEL'); b.width=.018; b.segments=1; b.limit_method='ANGLE'
def clear():
    G.clear()
    for o in [o for o in sc.objects if o.type=='MESH']: me=o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
SUN=(4.0,(1,.91,.76)); SKY=((.62,.72,.82,1),.75)   # a season may replace these before render()
_norm=[]
def stage(target,span,width,height):
    """The one sun, sky and camera angle used by every image in the game."""
    su=bpy.data.lights.new('sun','SUN'); su.energy=SUN[0]; su.angle=.03; su.color=SUN[1]; so=bpy.data.objects.new('sun',su); so.rotation_euler=Vector((.78,.34,-1.0)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(so)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value=SKY[0]; bg.inputs[1].default_value=SKY[1]
    ca=bpy.data.cameras.new('c'); ca.type='ORTHO'; ca.ortho_scale=span; ca.sensor_fit='HORIZONTAL'; co=bpy.data.objects.new('c',ca); sc.collection.objects.link(co); sc.camera=co
    d=Vector((-1,-1,math.sqrt(2)*math.tan(math.radians(30)))).normalized(); co.location=Vector(target)+d*60; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); ca.clip_end=200
    sc.render.engine='CYCLES'; sc.cycles.max_bounces=5; sc.render.resolution_x=width; sc.render.resolution_y=height
    s=N('norm'); s.t.nodes.remove(s.b); g=s.n('NewGeometry'); v=s.n('VectorMath',operation='MULTIPLY_ADD'); v.inputs[1].default_value=(.5,.5,.5); v.inputs[2].default_value=(.5,.5,.5); s.l(g.outputs['Normal'],v.inputs[0]); e=s.n('Emission'); s.l(v.outputs[0],e.inputs[0]); out=next(n for n in s.t.nodes if n.type=='OUTPUT_MATERIAL'); s.l(e.outputs[0],out.inputs[0]); _norm.append(s.m)
def shoot(name,samples,nsamples=16):
    """Colour pass plus a normal pass that post.py uses for edges."""
    sc.view_layers[0].material_override=None; sc.cycles.samples=samples; sc.cycles.use_denoising=True; sc.view_settings.view_transform='Standard'; sc.view_settings.exposure=-.1
    sc.render.filepath=OUT+name+'-beauty.png'; bpy.ops.render.render(write_still=True)
    sc.view_layers[0].material_override=_norm[0]; sc.cycles.samples=nsamples; sc.cycles.use_denoising=False; sc.view_settings.view_transform='Raw'; sc.view_settings.exposure=0
    for o in sc.objects: o.hide_render=o.name=='catcher'
    sc.render.filepath=OUT+name+'-norm.png'; bpy.ops.render.render(write_still=True)
    for o in sc.objects: o.hide_render=False
def render(name,target,span,width=1300,samples=24,aspect=.74):
    emit(); stage(target,span,width,int(width*aspect)); shoot(name,samples)
def sprite(name,build,frames,span,width,height,lift=.8,samples=16):
    """Transparent frames with their ground shadow. The world origin sits `lift` metres below the image centre."""
    k=int(os.environ.get('ART_PPU','100'))/100; sc.render.film_transparent=True; stage((0,0,lift),span,round(width*k),round(height*k))
    for i in frames:
        clear(); build(i); emit(); me=bpy.data.meshes.new('catcher'); me.from_pydata([(-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0)],[],[(0,1,2,3)]); o=bpy.data.objects.new('catcher',me); o.is_shadow_catcher=True; sc.collection.objects.link(o)
        shoot(f'{name}-{i:02d}',samples,8)
# ---------- cloth, smooth sweeps ----------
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
    def wn(sc, lo, hi, det):
        m = s.n('VectorMath', operation='MULTIPLY'); m.inputs[1].default_value = sc; s.l(uv.outputs[0], m.inputs[0]); q = s.n('TexNoise'); q.inputs['Scale'].default_value = 1; q.inputs['Detail'].default_value = det; s.l(m.outputs[0], q.inputs['Vector'])
        r = s.n('MapRange'); r.inputs[1].default_value = lo; r.inputs[2].default_value = hi; s.l(q.outputs[0], r.inputs[0]); return r.outputs[0]
    if rough > .6: a = s.mix(s.mul(wn((5, 4, 1), .4, .75, 5), .3), a, rgb('#5a4c3c'))      # washed and worn
    a = s.mix(s.mul(s.ao(.12, .3, .95), .55), a, rgb('#2a211a'))
    M[name] = s.done(a, rough, 0, wn((17, 6, 1), .25, .75, 2) if rough > .6 else None, .9); SMOOTH.add(name)
def solid(name, h, rough=.85): pattern(name, h, rough=rough)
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
