"""Approved prototype 01: corner shophouse row."""
from kit import *
from vehicles import bike
# ---------- one shop bay ----------
F0,FH=3.7,3.05
def bay(T,u,w,wall,floors,o,flip):
    top=F0+FH*floors; e=u+w; depth=9
    # shell
    box(T,u,u+.18,-2.6,0,0,F0,wall); box(T,e-.18,e,-2.6,0,0,F0,wall); box(T,u,e,-2.7,-2.5,0,F0,'inside'); box(T,u,e,-2.6,0,F0-.35,F0,wall); box(T,u,e,-2.6,.1,-.02,.14,'concd')
    for f in range(floors):
        z=F0+FH*f; box(T,u,u+.26,-.5,.06,z,z+FH,wall); box(T,e-.26,e,-.5,.06,z,z+FH,wall); box(T,u,e,-.5,0,z,z+.95,wall); box(T,u,e,-.5,0,z+2.45,z+FH,wall); box(T,u,e,-.6,-.45,z,z+FH,'inside')
        window(T,u+.26,e-.26,z+.95,z+2.45,o['win'][f],o.get('fr','frame'))
        rail(T,u+.12,e-.12,z+.12,.92,o.get('railm',wall),o['rail'])
        box(T,u+.05,e-.05,-.02,.62,z+2.5,z+2.6,'conc')                      # sunshade slab
        if o.get('tin',[0,0,0])[f]: corr(T,(u+.08,.02,z+2.95),(w-.16,0,0),(0,.95,-.36),o['tin'][f],.13,.022)
        if o.get('ac') and f in o['ac']: ac(T,u+.45+R.random()*.8,z+1.25,.0)
        if o.get('dry')==f: laundry(T,u+.3,e-.3,.68,z+2.35)
        if o.get('pots')==f:
            for q in range(3): plant(T3(T,(u+.6+q*.8,.36,z+1.04)),.62,R.choice(['clay','redp','bluep']))
    # parapet + roof
    box(T,u,e,-.22,.08,top,top+.75,o.get('par',wall)); box(T,u-.02,e+.02,-.27,.14,top+.75,top+.85,'conc'); box(T,u+.3,e-.3,.08,.11,top+.18,top+.55,o.get('panel','trim'))
    box(T,u,e,-depth,-.2,top-.12,top,'concd')
    if o['roof']=='gable':
        m=-depth*.5; rm=o.get('roofm','roof'); corr(T,(u-.05,-.35,top+.35),(w+.1,0,0),(0,m+.35,1.35),rm); corr(T,(u-.05,-depth-.2,top+.35),(w+.1,0,0),(0,depth+.2+m,1.35),rm)
        for q in(u+.03,e-.03): quad(T,[(q,-.35,top),(q,-.35,top+.33),(q,m,top+1.66),(q,-depth,top+.33),(q,-depth,top)],wall)
        box(T,u-.05,e+.05,m-.12,m+.12,top+1.68,top+1.75,'roof2')
    else:
        box(T,u,u+.15,-depth,0,top,top+.6,wall); box(T,e-.15,e,-depth,0,top,top+.6,wall)
    # shopfront
    sh=o['shop']
    if sh=='half': 
        for i in range(9): box(T,u+.18,e-.18,-.3,-.25+.025*(i%2),F0-.4-.16*(i+1),F0-.4-.16*i,'shut')
    if sh=='closed':
        for i in range(21): box(T,u+.18,e-.18,-.3,-.25+.025*(i%2),F0-.4-.15*(i+1),F0-.4-.15*i,'shut')
        plate(T,u+.6,u+1.25,1.1,2.0,-.2,'poster',flip,.03)
    if sh in('half','open'):
        for r in range(4):
            z=.5+r*.55; box(T,u+.3,e-.3,-2.45,-2.05,z,z+.04,'woodl'); q=u+.35
            while q<e-.6: ww=R.uniform(.14,.34); hh=R.uniform(.2,.42); box(T,q,q+ww,-2.4,-2.1,z+.04,z+.04+hh,R.choice(['redp','bluep','yell','cloth1','leaf','woodl','cloth3'])); q+=ww+.03
        box(T,u+.3,u+1.5,-1.0,-.45,.14,1.05,'woodl'); box(T,u+.3,u+1.5,-1.0,-.4,1.05,1.1,'framew')
        for i in range(5): box(T,u+.4+i*.2,u+.54+i*.2,-.8,-.6,1.1,1.1+R.uniform(.12,.3),R.choice(['redp','yell','leaf','bluep']))
        box(T,e-1.4,e-.35,-.95,-.35,.14,.7,'bluep'); 
        for i in range(12): c=T3(T,(e-1.3+(i%4)*.27,-.85+(i//4)*.2,.76)); tube(c,c+Vector((0,0,.13)),.09,R.choice(['yell','redp','leaf2']),8,.05)
    aw=o['aw']; awning(T,u+.05,e-.05,3.25,1.75,.78,'aw_'+aw[0],aw[1] if len(aw)>1 else None)
    if o.get('sign'): plate(T,u+.35,e-.35,3.42,4.32,.62,o['sign'],flip); box(T,u+.5,u+.56,0,.55,3.8,3.86,'iron'); box(T,e-.56,e-.5,0,.55,3.8,3.86,'iron')
    # downpipe
    tube(T3(T,(e-.02,.14,.2)),T3(T,(e-.02,.14,top+.1)),.05,'pipe',8)
    for z in range(1,int(top),2): box(T,e-.09,e+.05,.06,.2,z,z+.05,'iron')
C=3.4; W=3.9
A=Matrix(((1,0,0,C),(0,-1,0,0),(0,0,1,0),(0,0,0,1)))       # faces -y, runs right
B=Matrix(((0,-1,0,0),(1,0,0,C),(0,0,1,0),(0,0,0,1)))       # faces -x, runs left
r2=1/math.sqrt(2); K=Matrix(((r2,-r2,0,0),(-r2,-r2,0,C),(0,0,1,0),(0,0,0,1)));KW=C*math.sqrt(2)
bay(A,0,W,'mint',2,dict(win=['grille','curtain'],rail='slat',ac=[1],roof='flat',shop='open',aw=['cblue'],sign='med',tin=[0,'roofg'],panel='mint'),False)
bay(A,W,W,'pink',2,dict(win=['open','grille'],rail='panel',dry=1,roof='gable',shop='half',aw=['green'],sign='video',tin=[0,0],fr='framew',railm='cream'),False)
bay(A,2*W,W,'ochre',2,dict(win=['curtain','open'],rail='block',ac=[0],pots=1,roof='gable',roofm='roof2',shop='open',aw=['red','cloth1'],sign='noodle',tin=['roof','roof']),False)
bay(B,0,W,'mint',2,dict(win=['curtain','grille'],rail='slat',pots=0,roof='flat',shop='half',aw=['cblue'],tin=[0,'roofg'],panel='mint',sign='tape'),True)
bay(B,W,W,'cream',2,dict(win=['grille','open'],rail='block',ac=[0,1],dry=1,roof='gable',shop='closed',aw=['tan'],tin=['roof2',0]),True)
# ---------- chamfered corner ----------
def corner():
    w=KW; top=F0+2*FH; z0=F0
    for f in range(2):
        z=F0+FH*f; box(K,0,.45,-.5,.08,z,z+FH,'mint'); box(K,w-.45,w,-.5,.08,z,z+FH,'mint'); box(K,.3,w-.3,-.5,0,z,z+.95,'mint'); box(K,.3,w-.3,-.5,0,z+2.45,z+FH,'mint'); box(K,.3,w-.3,-.6,-.45,z,z+FH,'inside')
        window(K,.45,w-.45,z+.95,z+2.45,['curtain','open'][f],'framew'); rail(K,.35,w-.35,z+.12,.92,'mint','slat'); box(K,.1,w-.1,0,.62,z+2.5,z+2.62,'conc')
        box(K,.02,.2,.08,.16,z,z+FH,'trim'); box(K,w-.2,w-.02,.08,.16,z,z+FH,'trim')
    box(K,0,.5,-.5,.1,0,F0,'mint'); box(K,w-.5,w,-.5,.1,0,F0,'mint'); box(K,.4,w-.4,-.5,0,F0-.45,F0,'mint'); box(K,.2,w-.2,-2.2,-2.1,0,F0,'inside'); box(K,0,w,-2,.12,0,.14,'concd'); box(K,.08,w-.08,0,.14,F0-.1,F0+.08,'conc')
    for i in range(8): box(K,.5,w-.5,-.3,-.25+.025*(i%2),3.25-.13*(i+1),3.25-.13*i,'shut')
    for i in range(3):
        a=.75+i*1.15; box(K,a,a+.95,-1.4,-.8,.14,.95,'woodl'); box(K,a+.05,a+.9,-1.42,-.79,.4,.88,'glass'); box(K,a,a+.95,-1.45,-.75,.95,1.0,'framew')
        for j in range(4): box(K,a+.06+j*.22,a+.22+j*.22,-1.2,-1.0,1.0,1.0+R.uniform(.15,.4),R.choice(['redp','yell','bluep','leaf']))
    corr(K,(.15,.02,3.5),(w-.3,0,0),(0,1.35,-.42),'roofg',.14,.025)
    plate(K,.55,w-.55,F0+.18,F0+1.2,.62,'corner',False)
    box(K,0,w,-.22,.1,top,top+.75,'mint'); box(K,-.04,w+.04,-.27,.17,top+.75,top+.86,'conc'); box(K,.9,w-.9,.1,.14,top+.75,top+1.35,'mint'); box(K,.8,w-.8,.05,.2,top+1.35,top+1.45,'conc'); box(K,1.5,w-1.5,.14,.17,top+.35,top+1.15,'trim')
    # roof deck
    P=[(C,0),(C+.1,0),(C+.1,9),(9,9),(9,C),(0,C)]
    v=[(C,.1),(9,.1),(9,9),(.1,9),(.1,C)]
    add('deck',[Vector((a,b,top+.04)) for a,b in v],[(0,1,2,3,4)])
    q=C+W
    # rooftop life
    z=top; box(I,4.6,7.0,4.9,7.6,z,z+2.2,'cream'); corr(I,(4.3,4.6,z+2.5),(3.1,0,0),(0,3.4,-.2),'roof'); box(I,4.56,4.6,5.5,6.3,z+.05,z+1.9,'wood'); box(I,5.3,6.3,4.86,4.9,z+1.0,z+1.7,'glass')
    c=Vector((2.9,5.6,z)); 
    for a,b in((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)): tube(c+Vector((a,b,0)),c+Vector((a,b,.9)),.04,'iron',6)
    tube(c+Vector((0,0,.9)),c+Vector((0,0,2.1)),.68,'steel',24); tube(c+Vector((0,0,2.1)),c+Vector((0,0,2.32)),.68,'steel',24,.15)
    for i in range(5): tube(c+Vector((0,0,1.05+i*.22)),c+Vector((0,0,1.08+i*.22)),.7,'steel',24)
    c=Vector((3.1,2.2,z)); tube(c,c+Vector((0,0,.8)),.05,'iron',8); d=Vector((-.5,-.35,.8)).normalized(); o=c+Vector((0,0,1.15)); x=d.orthogonal().normalized();y=d.cross(x)
    ring=lambda r,h:[o+d*h+(x*math.cos(t)+y*math.sin(t))*r for t in[i*math.pi/12 for i in range(24)]]
    rs=[ring(.05,0),ring(.4,.05),ring(.75,.18),ring(.95,.32)]
    for a,b in zip(rs,rs[1:]): add('iron' ,a+b,[(i,(i+1)%24,24+(i+1)%24,24+i) for i in range(24)])
    tube(o,o+d*.75,.02,'steel',6); tube(o+d*.7,o+d*.82,.07,'ac',8)
    c=Vector((6.2,1.4,z)); tube(c,c+Vector((0,0,3.4)),.03,'steel',6)
    for i in range(7): h=2.2+i*.17; l=.75-i*.07; tube(c+Vector((-l,l*.3,h)),c+Vector((l,-l*.3,h)),.014,'steel',5)
    for i in range(7): plant((4.2+i*.45,.65+.1*(i%2),z),R.uniform(.7,1.1),R.choice(['clay','clay','bluep','redp']))
    for i in range(4): plant((.7+.1*(i%2),4.3+i*.55,z),R.uniform(.7,1.0))
    T=Matrix.Translation((0,0,z)); 
    for u in(4.4,7.0): tube((u,3.2,z),(u,3.2,z+1.9),.03,'steel',6)
    laundry(T,4.4,7.0,3.2,1.85); laundry(T,4.4,7.0,3.7,1.75)
    for u in(4.4,7.0): tube((u,3.7,z),(u,3.7,z+1.8),.03,'steel',6)
corner()
# vertical hanging signs
def hang(T,u,z0,z1,name,flip):
    # board perpendicular to the wall, seen from the street
    box(T,u-.06,u+.06,.35,1.15,z0,z1,'frame')
    for s_ in(-1,1):
        n=u+s_*.066; uv=[(0,0),(1,0),(1,1),(0,1)] if (s_<0)!=flip else [(1,0),(0,0),(0,1),(1,1)]
        quad(T,[(n,.38,z0+.03),(n,1.12,z0+.03),(n,1.12,z1-.03),(n,.38,z1-.03)],'s_'+name,uv)
    for z in(z0+.3,z1-.3): box(T,u-.02,u+.02,0,.4,z,z+.04,'iron')
hang(A,W*2+.02,6.2,8.9,'vert',False); hang(B,W+.02,5.6,8.3,'pawn',True)
# ---------- street ----------
box(I,-4.2,18,-4.2,.2,-.18,0,'walk'); box(I,-4.2,.2,.2,14,-.18,0,'walk'); box(I,-.2,18,-.2,14,-.3,-.02,'concd')
box(I,-4.4,18,-4.4,-4.2,-.2,.02,'conc'); box(I,-4.4,-4.2,-4.2,14,-.2,.02,'conc'); box(I,-22,40,-22,-4.4,-.4,-.2,'asphalt'); box(I,-22,-4.4,-4.4,40,-.4,-.2,'asphalt'); box(I,18,40,-4.4,40,-.25,-.02,'walk'); box(I,-4.4,40,14,40,-.25,-.02,'walk')
for i in range(6): box(I,-3+i*3.4,-1.4+i*3.4,-7,-6.85,-.2,-.194,'skinny'); box(I,-7,-6.85,-3+i*3.4,-1.4+i*3.4,-.2,-.194,'skinny')
table(12.6,-2.5); table(14.4,-2.9)
for i,(x,c) in enumerate(((4.3,'v_red'),(5.1,'v_blue'),(5.9,'v_black'))): bike(x,-3.1,-1.35-.06*i,c)
bike(-3.1,5.2,3.3,'v_red'); bike(-3.1,6.1,3.2,'v_green',True)
for x,y,z,m in((8.1,-1.3,0,'redp'),(8.1,-1.3,.33,'yell'),(8.75,-1.35,0,'bluep'),(9.4,-1.2,0,'yell'),(-1.5,4.0,0,'redp'),(-1.5,4.0,.33,'redp'),(-1.55,4.55,0,'bluep')): crate(x,y,z,m)
for x,y,s in((3.6,-1.3,1.3),(7.3,-1.2,1.2),(-1.2,3.4,1.3),(-1.3,7.2,1.2),(-1.2,10.9,1.5),(11.1,-1.3,1.2),(15,-1.0,1.4)): plant((x,y,0),s)
for x,y in((10.2,-1.2),(10.6,-1.15)): tube((x,y,0),(x,y,.75),.17,'leaf',14); tube((x,y,.75),(x,y,.9),.17,'leaf',14,.06)
tube((-1.3,9.6,0),(-1.3,9.6,.85),.28,'bluep',18,.32)
# noodle cart
T=Matrix.Translation((9.3,-3.3,0)); box(T,0,1.7,0,.75,.45,1.05,'woodl'); box(T,-.05,1.75,-.05,.8,1.05,1.1,'steel'); box(T,.05,.85,.05,.7,1.1,1.6,'glass'); box(T,0,.9,0,.75,1.6,1.65,'redp')
for a in(.35,1.35):
    for b in(-.03,.78): tube((9.3+a,-3.3+b-.03,.28),(9.3+a,-3.3+b+.03,.28),.28,'tyre',18)
tube((10.65,-2.93,1.1),(10.65,-2.93,1.45),.25,'steel',18); tube((10.65,-2.93,1.45),(10.65,-2.93,1.5),.27,'steel',18,.1)
c=Vector((10.1,-2.9,2.75)); tube((10.1,-2.9,1.1),c,.025,'iron',6)
for i in range(16):
    a,b=i*math.pi/8,(i+1)*math.pi/8; add('aw_red' if i//2%2 else 'cloth1',[c,c+Vector((1.35*math.cos(a),1.35*math.sin(a),-.55)),c+Vector((1.35*math.cos(b),1.35*math.sin(b),-.55))],[(0,1,2)])
for px,py,ex,ey in((-3.7,12.2,-3.7,34),(12.4,-3.7,34,-3.7)):
    pole(px,py); hx=px>0
    tube((px+.3,py+.3,6.6),(px+.3,py+.3,7.8),.32,'ac',16)
    for j,z in enumerate((9.2,9.2,8.4,8.4)):
        o=(.6,-.6)[j%2]; cable((px+(o if hx else 0),py+(0 if hx else o),z),(ex+(o if hx else 0),ey+(0 if hx else o),z),.8)
    for j in range(7): z=6.6+R.uniform(-.25,.25); cable((px,py,z),(ex,ey,z),.8+R.random()*.5,R.choice([.02,.03,.04]))
    for i in range(26):
        t=i*.5; o=.32*math.cos(t); o2=.32*math.cos(t+.5); q=lambda o,t:(px+(o if hx else -.22),py+(-.22 if hx else o),6.1+.36*math.sin(t)); tube(q(o,t),q(o2,t+.5),.025,'cable',5)
    # drop lines, then a bundle that hugs the wall
    end=(11.9,-.2,6.75) if hx else (-.2,10.9,6.75); 
    for j in range(3): cable((px,py,6.7+j*.12),end,.25+.1*j,.018)
    for j in range(3):
        w0=(C,-.2,6.68+j*.05) if hx else (-.2,C,6.68+j*.05); cable(w0,(end[0],end[1],6.7+j*.05),.05+.05*j,.02)
for j in range(3): cable((C,-.2,6.68+j*.05),(-.2,C,6.68+j*.05),.04,.02)
if __name__=='__main__': render('shophouse',(4.6,3.4,4.6),27)
