"""Door lock Short. python lock.py OUT START END STEP [w h spp]: draws frames; the picture depends only on the time."""
import bpy, sys, math, json, os, itertools
import numpy as np
from mathutils import Vector, Matrix
pi=math.pi
SEG=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'w/segs.json')))
clamp=lambda x:min(1,max(0,x))
ease=lambda x:(lambda t:t*t*(3-2*t))(clamp(x))
lerp=lambda a,b,t:a+(b-a)*t
mix=lambda a,b,t:tuple(lerp(p,q,t) for p,q in zip(a,b))
ramp=lambda t,a,b:ease((t-a)/(b-a))
def back(x):
    x=clamp(x); return 1+2.7*(x-1)**3+1.7*(x-1)**2
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; col=sc.collection

# ---- materials
def mat(name,c,rough=.5,metal=0,emit=0,coat=0,sss=0,bump=None):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    b.inputs['Coat Weight'].default_value=coat
    if emit: b.inputs['Emission Color'].default_value=(*c,1); b.inputs['Emission Strength'].default_value=emit
    if bump:
        n=m.node_tree.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=bump[0]
        u=m.node_tree.nodes.new('ShaderNodeBump'); u.inputs['Strength'].default_value=bump[1]
        m.node_tree.links.new(n.outputs[0],u.inputs['Height']); m.node_tree.links.new(u.outputs[0],b.inputs['Normal'])
    return m
def wood():
    m=mat('wood',(.3,.13,.05),.38,coat=.25); nt=m.node_tree; N=nt.nodes; Lk=nt.links.new
    tc=N.new('ShaderNodeTexCoord'); mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.16,1.1,1.1)
    a=N.new('ShaderNodeTexNoise'); a.inputs['Scale'].default_value=1.5; a.inputs['Detail'].default_value=5; a.inputs['Distortion'].default_value=1.2
    b=N.new('ShaderNodeTexNoise'); b.inputs['Scale'].default_value=14; b.inputs['Detail'].default_value=3
    r=N.new('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=.3; e[0].color=(.13,.045,.016,1); e[1].position=.7; e[1].color=(.50,.235,.085,1)
    mx=N.new('ShaderNodeMath'); mx.operation='MULTIPLY_ADD'; mx.inputs[1].default_value=.25
    Lk(tc.outputs['Object'],mp.inputs[0]); Lk(mp.outputs[0],a.inputs[0]); Lk(mp.outputs[0],b.inputs[0])
    sub=N.new('ShaderNodeMath'); sub.inputs[1].default_value=-.5; Lk(b.outputs[0],sub.inputs[0])
    Lk(sub.outputs[0],mx.inputs[0]); Lk(a.outputs[0],mx.inputs[2]); Lk(mx.outputs[0],r.inputs[0]); Lk(r.outputs[0],N['Principled BSDF'].inputs['Base Color'])
    return m
M=dict(
 steel=mat('steel',(.50,.53,.58),.32,.9), cutf=mat('cutface',(.60,.63,.67),.55,.35), brass=mat('brass',(.86,.56,.17),.28,.95), brassf=mat('brassface',(.90,.62,.22),.5,.4),
 key=mat('key',(.80,.82,.86),.25,.95), gold=mat('gold',(1,.55,.08),.25,.8), pin=mat('pin',(.95,.17,.06),.3,.1,coat=.5), drv=mat('drv',(.06,.28,.80),.3,.1,coat=.5),
 spring=mat('spring',(.7,.72,.75),.25,1), line=mat('line',(.15,1,.35),.5,emit=1.1), red=mat('redline',(1,.08,.04),.5,emit=1.1),
 wall=mat('wall',(.80,.72,.60),.9), wood=wood(), cream=mat('cream',(.86,.80,.70),.35,coat=.4), orange=mat('orange',(.95,.33,.04),.35,coat=.4),
 black=mat('black',(.012,.014,.02),.12,coat=.6), grey=mat('grey',(.10,.11,.13),.45), eye=mat('eye',(.35,.95,1),.5,emit=4), teal=mat('teal',(.05,.42,.40),.35,coat=.4),
 dark=mat('dark',(.09,.10,.14),.5), cloth=mat('cloth',(.03,.03,.04),.95,bump=(60,.4)), door=mat('door',(.10,.24,.38),.45,coat=.2), doorw=mat('doorw',(.85,.80,.72),.5), navy=mat('navy',(.03,.09,.16),.6), hot=mat('hot',(1,.30,.02),.4,emit=1.3), floor=mat('floor',(.72,.64,.53),.8))

# ---- mesh helpers
def obj(name,verts,faces,m,smooth=False,parent=None,bevel=0):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts],[],faces); me.update()
    import bmesh; b=bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(me); b.free()
    o=bpy.data.objects.new(name,me); col.objects.link(o)
    for x in (m if isinstance(m,list) else [m]): me.materials.append(x)
    if smooth: me.shade_smooth()
    if bevel:
        d=o.modifiers.new('b','BEVEL'); d.width=bevel; d.segments=3; d.limit_method='ANGLE'; me.shade_smooth()
        w=o.modifiers.new('w','WEIGHTED_NORMAL'); w.keep_sharp=True
    o.parent=parent; return o
def box(x0,x1,y0,y1,z0,z1,m,bevel=0,parent=None,name='box'):
    v=[(x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)]
    return obj(name,v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m,bevel=bevel,parent=parent)
def lathe(prof,m,axis='z',n=40,parent=None,name='lathe'):
    """prof: (radius, height) from bottom to top"""
    v=[];f=[]
    for r,h in prof:
        for k in range(n):
            a=2*pi*k/n; p=(r*math.cos(a),r*math.sin(a),h); v.append(p if axis=='z' else (p[2],p[0],p[1]) if axis=='x' else (p[0],p[2],p[1]))
    for i in range(len(prof)-1):
        for k in range(n): f.append((i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k))
    f.append(tuple(range(n))); f.append(tuple((len(prof)-1)*n+k for k in range(n)))
    o=obj(name,v,f,m,parent=parent); o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=.7); return o
def empty(name,parent=None):
    o=bpy.data.objects.new(name,None); col.objects.link(o); o.parent=parent; return o
def superell(rx,ry,rz,e,m,parent=None,name='se',n=40):
    """rounded box / egg: e=2 ellipsoid, larger = boxier"""
    sg=lambda c,p:math.copysign(abs(c)**p,c); v=[];f=[]; q=2/e
    for i in range(1,n//2):
        a=-pi/2+pi*i/(n//2)
        for k in range(n):
            b=2*pi*k/n; v.append((rx*sg(math.cos(a),q)*sg(math.cos(b),q),ry*sg(math.cos(a),q)*sg(math.sin(b),q),rz*sg(math.sin(a),q)))
    R=n//2-1
    for i in range(R-1):
        for k in range(n): f.append((i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k))
    v+=[(0,0,-rz),(0,0,rz)]
    for k in range(n): f.append((n*R,(k+1)%n,k)); f.append((n*R+1,(R-1)*n+k,(R-1)*n+(k+1)%n))
    o=obj(name,v,f,m,smooth=True,parent=parent)
    s=o.modifiers.new('s','SUBSURF'); s.levels=s.render_levels=1; return o
def tube(name,m,r,parent=None,cyclic=False):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.bevel_depth=r; c.bevel_resolution=6; c.use_fill_caps=True
    o=bpy.data.objects.new(name,c); col.objects.link(o); c.materials.append(m); o.parent=parent; return o
def settube(o,pts):
    c=o.data
    if not c.splines or len(c.splines[0].points)!=len(pts):
        c.splines.clear(); s=c.splines.new('POLY'); s.points.add(len(pts)-1); s.use_smooth=True
    c.splines[0].points.foreach_set('co',np.array([(*p,1) for p in pts],dtype=np.float32).ravel()); c.update_tag()

# ---- lock: pins at x=.6+.75i, plug axis along x at z=0, cut open at y=0
P=.75; X0=.6; R=.8; PR=.215; TOP=.35; STEP=.11
px=lambda i:X0+P*i
surf=lambda d:TOP-STEP*d
blen=lambda d:R-surf(d)
class Lock:
    def __init__(s,n,name):
        s.n=n; s.root=empty(name); s.plug=empty(name+'plug',s.root); s.units=[]; s.pu=[]; s.bp=[]; s.dp=[]; s.sp=[]; s.lines=[]
        for i in range(n+1):                                  # unit n = the right end cap
            x0=(0 if i==0 else px(i)-P/2); x1=px(i)+P/2 if i<n else x0+.45
            g=empty(f'{name}u{i}',s.root); s.units.append(g); pg=empty(f'{name}p{i}',s.plug); s.pu.append(pg)
            s.housing(x0,x1,px(i) if i<n else None,g); s.plugpart(x0,x1,px(i) if i<n else None,pg,i==0)
            if i==n: break
            s.sp.append(tube(f'{name}s{i}',M['spring'],.028,g))
            s.dp.append(lathe([(PR-.03,0),(PR,.03),(PR,.57),(PR-.03,.6)],M['drv'],parent=g))
            s.bp.append(None); l=box(px(i)-.335,px(i)+.335,-.06,-.03,R-.028,R+.028,M['line'],parent=g); s.lines.append(l)
        s.base=box(-.25,X0+P*(n-.5)+.72,-.35,1.55,-1.5,-1.28,M['dark'],.05,s.root)
    def housing(s,x0,x1,pin,g):
        # section outline in (x,z) at y=0 is handled by booleans: block minus bore minus pin chamber
        o=box(x0,x1,0,1.25,-1.28,2.5,[M['cutf'],M['steel']],parent=g,name='hous')
        b=lathe([(R+.012,x0-1),(R+.012,x1+1)],M['steel'],'x',64,name='bore'); cs=[b]
        if pin is not None: cs.append(lathe([(PR+.03,0),(PR+.03,2.32)],M['steel'],n=32,name='ch')); cs[-1].location.x=pin; 
        s.cut(o,cs)
    def plugpart(s,x0,x1,pin,g,first):
        o=s.half(R,x0,x1,g,'plug')
        if pin is not None:
            c=lathe([(PR+.03,-.1),(PR+.03,1.2)],M['brassf'],n=32,name='ch'); c.location.x=pin; s.cut(o,[c])
        else: s.cut(o,[])
        if first: s.cut(s.half(1.03,-.14,0,g,'flange'),[])
    def half(s,r,x0,x1,g,name):
        """half a cylinder along x with the slot for the key"""
        q=[(r*math.cos(a),r*math.sin(a)) for a in np.linspace(-pi/2,pi/2,40)]+[(0,TOP+.03),(.10,TOP+.03),(.10,-.62),(0,-.62)]; n=len(q)
        return obj(name,[(x,*p) for x in(x0,x1) for p in q],[tuple(range(n)),tuple(range(n,2*n))]+[(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)],[M['brass'],M['brassf']],parent=g)
    def cut(s,o,cs):
        for c in cs:
            m=o.modifiers.new('c','BOOLEAN'); m.operation='DIFFERENCE'; m.object=c; m.solver='EXACT'
        bpy.context.view_layer.update(); me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear(); o.data=me; base=o.name.split('.')[0]
        face,body=(M['cutf'],M['steel']) if base=='hous' else (M['brassf'],M['brass'])
        me.materials.clear(); me.materials.append(body); me.materials.append(face)
        for p in me.polygons: p.material_index=int(p.normal.y<-.9 and abs(p.center.y)<.01)
        me.shade_smooth(); me.set_sharp_from_angle(angle=.5)
        for c in cs: bpy.data.objects.remove(c)
    def setpins(s,depths):
        """bottom pin lengths that suit a key with these depths"""
        if getattr(s,'d',None)==depths: return
        s.d=depths
        for i,d in enumerate(depths):
            if s.bp[i]: bpy.data.objects.remove(s.bp[i])
            L=blen(d); s.bp[i]=lathe([(.05,0),(PR-.01,.15),(PR,.19),(PR,L-.03),(PR-.03,L)],M['pin'],parent=s.pu[i])
    def pose(s,keyz,turn=0,slide=None,jig=0,show=None,lines=1):
        """keyz[i]: height of the key under pin i, None = no key there"""
        s.plug.rotation_euler.x=turn
        for i in range(s.n):
            L=blen(s.d[i]); z=-.42 if keyz[i] is None else max(-.42,keyz[i]); top=z+L
            s.bp[i].location=(px(i),0,z); dz=R if turn>.15 else top; s.dp[i].location=(px(i),0,dz)
            a,b=dz+.6,2.3; settube(s.sp[i],[(px(i)+.17*math.cos(k*.5),.17*math.sin(k*.5),lerp(a,b,k/100)) for k in range(101)])
            ok=abs(top-R)<.02; s.lines[i].data.materials[0]=M['line'] if ok else M['red']; s.lines[i].hide_render=not lines
        for i in range(s.n+1):
            dx=0 if slide is None else slide[i]
            s.units[i].location.x=dx; s.pu[i].location.x=dx
def profile(depths,x):
    """height of the key's top edge at x (key fully in)"""
    n=len(depths); tip=X0+P*(n-1)+.75; h=TOP
    for i,d in enumerate(depths): h=min(h,surf(d)+max(0,abs(x-px(i))-.10)*1.7)
    return min(h,-.58+(tip-x)*1.5) if x<tip else None
def key(depths,m,name='key',bow=True):
    n=len(depths); tip=X0+P*(n-1)+.75; g=empty(name)
    xs=sorted(set([-.45]+list(np.arange(-.4,tip-.001,.035))+[tip-.001])); T=.075
    v=[];f=[]
    for x in xs:
        h=max(-.57,profile(depths,x)); v+=[(x,-T,-.6),(x,T,-.6),(x,-T,h),(x,T,h)]
    for i in range(len(xs)-1):
        a,b=4*i,4*i+4; f+=[(a,b,b+2,a+2),(a+1,a+3,b+3,b+1),(a+2,b+2,b+3,a+3),(a,a+1,b+1,b)]
    f+=[(0,2,3,1),tuple(4*(len(xs)-1)+k for k in(0,1,3,2))]
    o=obj(name+'b',v,f,m,parent=g,bevel=.012)
    box(-.45,tip-.45,-T-.012,-T+.01,-.32,-.25,M['grey'],parent=g)
    w=40; v=[];f=[]; c=(-1.15,-.12)                            # bow: a ring-shaped plate
    for k in range(w):
        a=2*pi*k/w; ca,sa=math.cos(a),math.sin(a); rr=.80*(abs(ca)**3.2+abs(sa)**3.2)**(-1/3.2)
        for r,cx,cz in((rr,c[0],c[1]),(.2,c[0]-.38,c[1])):
            for y in(-.1,.1): v.append((cx+r*ca,y,cz+r*sa))
    for k in range(w):
        a,b=4*k,4*((k+1)%w); f+=[(a,b,b+2,a+2),(a+1,a+3,b+3,b+1),(a,a+1,b+1,b),(a+2,b+2,b+3,a+3)]
    obj(name+'bow',v,f,m,parent=g,bevel=.03); return g

# ---- the robots
class Robot:
    def __init__(s,name,body,accent,burglar=False):
        s.root=empty(name); s.head=empty(name+'h',s.root); H=s.head
        superell(1.15,.85,.9,4.5,body,H); superell(.93,.3,.66,5,M['black'],H).location.y=-.68
        s.eyes=[superell(.16,.05,.24,2.6,M['eye'],H) for _ in(0,1)]; s.mouth=tube(name+'m',M['eye'],.035,H)
        for x in(-1.18,1.18): superell(.16,.32,.32,3,accent,H).location.x=x
        if burglar:
            superell(1.2,.9,.55,2.6,M['cloth'],H).location.z=.72; superell(1.24,.94,.17,3.5,M['grey'],H).location.z=.62; superell(.2,.2,.2,2,M['grey'],H).location.z=1.33
        else:
            a=tube(name+'an',M['grey'],.045,H); settube(a,[(0,0,.85),(0,0,1.25)]); superell(.17,.17,.17,2,accent,H).location.z=1.35
        superell(.92,.7,2.3,3.6,body,s.root).location.z=-3.3
        superell(.3,.3,.3,3,M['grey'],s.root).location.z=-.98
        superell(.3,.1,.3,2.4,accent,s.root).location=(0,-.68,-1.75)
        s.arm=[tube(name+'a'+str(i),M['grey'],.13,None) for i in(0,1)]; s.hand=[]
        for i in(0,1):
            h=empty(name+'H'+str(i)); superell(.30,.24,.27,2.6,accent,h)
            for k in(-.16,0,.16): superell(.085,.10,.19,2.5,accent,h).location=(k,-.16,.27)
            superell(.085,.1,.17,2.5,accent,h).location=((.3 if i==0 else -.3),-.12,.1); s.hand.append(h)
    def pose(s,loc,look=(0,0),tilt=0,mood=0,hands=((-1.9,-.6,-2.4),(1.9,-.6,-2.4)),hrot=((0,0,0),(0,0,0)),blink=0,talk=0,yaw=0,wide=0,bob=0):
        """mood -1 worried..1 happy; hands are world positions when hw is set, otherwise relative to loc"""
        s.root.location=loc; s.root.rotation_euler.z=yaw; s.head.rotation_euler=(-look[1]*.35,tilt,look[0]*.45); s.head.location.z=bob
        for i,e in enumerate(s.eyes):
            e.location=((-.36,.36)[i]+look[0]*.14,-.975,.10+look[1]*.1); e.scale=(1+.2*wide,1,max(.08,(1-blink)*(1+.3*wide)))
            e.rotation_euler.y=(.28,-.28)[i]*max(0,-mood)*-1
        w=.24+.05*max(0,mood); settube(s.mouth,[(look[0]*.14+w*u,-.985,-.30+look[1]*.08+mood*.13*(u*u-.5)-talk*.0) for u in np.linspace(-1,1,13)])
        rot=Matrix.Rotation(yaw,3,'Z'); L=Vector(loc)
        for i in(0,1):
            sh=L+rot@Vector(((-.9,.9)[i],0,-1.55)); h=Vector(hands[i]); s.hand[i].location=h; s.hand[i].rotation_euler=hrot[i]
            d=(h-sh); el=(sh+h)/2+Vector(((-.45,.45)[i],.15,-.45 if d.length<3 else -.15)); ps=[]
            for k in range(17):
                t=k/16; ps.append(sh*(1-t)**2+el*2*t*(1-t)+h*t*t)
            settube(s.arm[i],ps)
    def show(s,v):
        for o in [s.root,*s.hand,*s.arm]:
            for c in [o,*o.children_recursive]: c.hide_render=not v
def vis(o,v):
    for c in [o,*o.children_recursive]: c.hide_render=not v

# ---- the set
bench=box(-30,30,-3.2,1.75,-2.1,-1.5,M['wood'],.12); apron=box(-30,30,-2.9,1.6,-9,-2.1,M['wood'])
wall=box(-60,60,9,9.4,-12,40,M['wall'])
RACK=box(-1.85,2.7,-2.6,-2.0,-1.5,-1.2,M['dark'],.06,name='rack')
def light(name,loc,tgt,size,e,c):
    l=bpy.data.lights.new(name,'AREA'); l.size=size; l.energy=e; l.color=c; o=bpy.data.objects.new(name,l); col.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
SETL=[light('key',(-6,-7,10),(1,0,1),4,1600,(1,.90,.76)),light('fill',(8,-9,5),(1,0,1),7,330,(.75,.86,1)),light('rim',(5,7,10),(1,2,2),4,600,(1,.8,.6))]
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree
g1,g2,g3=(nt.nodes.new('ShaderNode'+k) for k in('TexCoord','SeparateXYZ','ValToRGB')); nt.links.new(g1.outputs['Generated'],g2.inputs[0]); nt.links.new(g2.outputs['Z'],g3.inputs[0]); nt.links.new(g3.outputs[0],nt.nodes['Background'].inputs[0])
e=g3.color_ramp.elements; e[0].position=0; e[0].color=(.45,.40,.36,1); e[1].position=.55; e[1].color=(1,.97,.92,1); SKY=e; e=None; WB=w.node_tree.nodes['Background'].inputs[1]
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); col.objects.link(cam); sc.camera=cam
cam.data.sensor_fit='VERTICAL'; cam.data.lens=50; cam.data.sensor_height=24; cam.data.dof.use_dof=True; cam.data.clip_end=2000
def shoot(center,height,ang=(0,.16),foc=None,fst=2.2):
    """center: what the middle of the frame looks at; height: how many units tall the picture is there; ang: (yaw, pitch)"""
    d=height/.48; y,p=ang; c=Vector(center); cam.location=c+Vector((math.sin(y)*math.cos(p),-math.cos(y)*math.cos(p),math.sin(p)))*d
    cam.rotation_euler=(c-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.dof.focus_distance=foc or d; cam.data.dof.aperture_fstop=fst*.35*10/height
    # aperture scaled so the blur looks alike in every framing

L1=Lock(1,'L1'); L5=Lock(5,'L5')
GOOD1=[3]; GOOD5=[3,1,4,0,2]; BAD5=[3,1,2,0,2]; NB=.0
L1.setpins(GOOD1); L5.setpins(GOOD5)
K1bad=key([0],M['key'],'k1bad'); K1=key(GOOD1,M['key'],'k1'); K6=[key([d],M['key'],f'k6_{d}') for d in range(6)]
K5=key(GOOD5,M['key'],'k5'); K5bad=key(BAD5,M['key'],'k5bad'); K5b=key(GOOD5,M['gold'],'k5b'); K5c=key(GOOD5,M['gold'],'k5c')
EV=Robot('ev',M['cream'],M['orange']); BU=Robot('bu',M['dark'],M['grey'],True); ST=Robot('st',M['teal'],M['cream'])

# ---- the wall of keys: every one of the 7,776 is a different key
COLS,ROWS,CW,CH=72,108,1.0,1.18
def keywall():
    import random
    codes=list(itertools.product(range(6),repeat=5)); random.Random(5).shuffle(codes)
    order=sorted(range(COLS*ROWS),key=lambda k:0)
    V=[];F=[];C=[];nv=0; T=.05
    cell=[(c,r) for r in range(ROWS) for c in range(COLS)]
    w=14
    for (c,r),code in zip(cell,codes):
        cx,cz=(c-(COLS-1)/2)*CW,(r-(ROWS-1)/2)*CH; v=[]
        for k in range(w):
            a=2*pi*k/w
            for rad in(.27,.09):
                for y in(-T,T): v.append((rad*math.cos(a),y,.24+rad*math.sin(a)+(.07 if rad<.1 else 0)))
        f=[]
        for k in range(w):
            a,b=4*k,4*((k+1)%w); f+=[(a,a+2,b+2,b),(a,b,b+1,a+1),(a+2,a+3,b+3,b+2)]
        zs=[.02]; hs=[.12]
        for i,d in enumerate(code): z=-.06-.095*i; zs+=[z+.028,z-.028]; hs+=[.12-.026*d]*2
        zs.append(-.53); hs.append(0.0); b0=len(v)
        for z,h in zip(zs,hs): v+=[(-.09,-T*.8,z),(h,-T*.8,z),(h,T*.8,z),(-.09,T*.8,z)]
        for i in range(len(zs)-1):
            a,b=b0+4*i,b0+4*i+4; f+=[(a,b,b+1,a+1),(a+1,b+1,b+2,a+2),(a,a+3,b+3,b)]
        V.append(np.array(v,np.float32)); F+= [tuple(nv+q for q in ff) for ff in f]; C.append((cx,cz)); nv+=len(v)
    V=np.array(V); C=np.array(C,np.float32); me=bpy.data.meshes.new('kw'); me.from_pydata(V.reshape(-1,3),[],F); me.materials.append(M['key']); me.materials.append(M['hot']); o=bpy.data.objects.new('kw',me); col.objects.link(o)
    return o,V,C
KW,KV,KC=keywall(); GR=[(2,2),(6,6),(12,18),(36,36),(72,108)]
KF=len(KW.data.polygons)//len(KC)
# which grid each key first appears in; the special key sits near the middle
ci=np.arange(COLS*ROWS)%COLS-(COLS-1)/2; ri=np.arange(COLS*ROWS)//COLS-(ROWS-1)/2
LV=np.full(len(KC),9)
for g in(4,3,2,1): LV[(abs(ci)<GR[g][0]/2)&(abs(ri)<GR[g][1]/2)]=g
assert [int((LV<=g).sum()) for g in(1,2,3,4)]==[36,216,1296,7776]
HOTK=int(np.where((ci==.5)&(ri==4.5))[0][0])
mi=np.zeros(len(KW.data.polygons),np.int32); MIH=mi.copy(); MIH[HOTK*KF:(HOTK+1)*KF]=1
def wallpose(times,t,hot=False):
    """times[g]: when grid g starts to appear. Keys pop in from the middle outward."""
    st=np.full(len(KC),1e9)
    for g,(t0,span) in times.items():
        m=LV==g; rad=np.hypot(ci/GR[g][0],ri/GR[g][1])*1.41; st[m]=t0+span*rad[m]
    x=np.clip((t-st)/.28,0,1); s=(1+2.7*(x-1)**3+1.7*(x-1)**2)*(x>0)
    co=KV*s[:,None,None]; co[:,:,0]+=KC[:,None,0]; co[:,:,2]+=KC[:,None,1]
    KW.data.vertices.foreach_set('co',co.ravel()); KW.data.polygons.foreach_set('material_index',MIH if hot else mi); KW.data.update()
back_=box(-200,200,.25,.6,-200,200,M['navy'],name='kwback')

# ---- the street of doors: 1 in 7,776 opens
DN=(130,160)
def doors():
    d=empty('doors'); fl=box(-900,900,-30,900,-.3,0,M['floor'],parent=d)
    V=[];F=[];Mi=[]; rs=np.random.RandomState(3); base=[]
    def bx(x0,x1,y0,y1,z0,z1,m):
        n=len(V); V.extend((x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)); F.extend(tuple(n+q for q in f) for f in((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3))); Mi.extend([m]*6)
    bx(-.62,-.5,-.1,.1,0,2.12,1); bx(.5,.62,-.1,.1,0,2.12,1); bx(-.5,.5,-.1,.1,2.0,2.12,1); bx(-.5,.5,-.04,.04,0,2.0,0)
    bx(-.36,.36,-.07,-.03,1.1,1.8,0); bx(-.36,.36,-.07,-.03,.2,.9,0); bx(.33,.43,-.16,-.04,.94,1.04,2)
    def one(mats,name):
        me=bpy.data.meshes.new(name); me.from_pydata(V,[],F); [me.materials.append(m) for m in mats]; me.polygons.foreach_set('material_index',Mi); return me
    A=one([M['door'],M['doorw'],M['brass']],'dA'); 
    pts=[((i-DN[0]/2+.5)*1.9,j*3.4,0) for j in range(DN[1]) for i in range(DN[0])]
    pm=bpy.data.meshes.new('pts'); hot={9*DN[0]+68,20*DN[0]+60,36*DN[0]+72}; pm.from_pydata([p for k,p in enumerate(pts) if k not in hot],[],[])
    po=bpy.data.objects.new('pts',pm); col.objects.link(po); po.parent=d; po.instance_type='VERTS'
    a=bpy.data.objects.new('dA',A); col.objects.link(a); a.parent=po
    hs=[]
    for k in hot:
        o=bpy.data.objects.new('dH',one([M['hot'],M['doorw'],M['brass']],'dH')); col.objects.link(o); o.parent=d; o.location=pts[k]; hs.append(o)
    return d,hs
DO,HOTD=doors(); DSUN=light('sun',(-60,-60,120),(0,60,0),60,160000,(1,.88,.72))

T0=[s['t0'] for s in SEG]; END=SEG[-1]['end']
W=lambda i,k:SEG[i]['words'][k]
ADD=[(T0[3],W(3,3)+1.05),(T0[4]-.03,W(4,4)-.2),(W(4,5)-.15,W(4,7)-.15),(T0[5]-.03,W(5,4)-.25)]   # when each extra pin is shown
KEYS=[K1bad,K1,*K6,K5,K5bad,K5b,K5c]
def world(t):
    resetlights()
    for o in KEYS+[L1.root,L5.root]: vis(o,False)
    for r in(EV,BU,ST): r.show(False)
    for o in(KW,back_,RACK): o.hide_render=True
    vis(DO,False); DSUN.hide_render=True
    for o in(bench,wall,*SETL): o.hide_render=False
    apron.hide_render=False
    WB.default_value=.42; SKY[0].color=(.45,.40,.36,1); SKY[1].color=(1,.97,.92,1)
    blink=1 if (t%2.9)<.1 and t>1 else 0
    if t<T0[2]: s_open(t,blink)
    elif t<T0[3]: s_burglar(t,blink)
    elif t<T0[6]:
        for k,(a,b) in enumerate(ADD,1):
            if a<=t<b: s_add(t,blink,k,a); break
        else: s_wall(t)
    elif t<T0[7]: s_jam(t,blink)
    elif t<T0[8]: s_doors(t)
    else: s_stranger(t,blink)
def grip(kx,turn=0): return ((kx-1.55,.42,-.12),(pi/2*.2,pi/2,0))
def s_open(t,blink):
    """blank key fails; then the right key lifts the pin to the line and the plug turns"""
    vis(L1.root,True); EV.show(True)
    a,b=T0[1],W(1,5)                                            # swap the key between these
    swap=W(1,7)-.55; wig=math.sin(t*26)*.05*(1-ramp(t,1.5,2.3))*(.5+.5*math.sin(t*5))
    spin=ramp(t,W(1,17)-.05,W(1,17)+.55)*pi/2
    if t<swap-.25:
        vis(K1bad,True); out=ramp(t,a+.05,a+.75)*3.2; K1bad.location=(-out,-.0,0); K1bad.rotation_euler=(wig,0,0)
        kz=profile([0],px(0)+out); turn=wig; kx=-out
    else:
        vis(K1,True); in_=1-ramp(t,swap,W(1,14)-.05); out=in_*3.2; K1.location=(-out,0,0); K1.rotation_euler=(spin,0,0); kz=profile(GOOD1,px(0)+out); turn=spin; kx=-out
    L1.pose([kz],turn); K1bad.scale=K1.scale=(1,1,1)
    g=grip(kx); glad=ramp(t,W(1,14),W(1,17)+.2); sad=1-ramp(t,a,a+.5)
    hx=-.2+.1*math.sin(t*1.3)
    hl=(kx-1.68,-.30,-.15)
    EV.pose((.75,3.3,3.55),(-.25-.15*math.sin(t*1.7),-.55),.06*math.sin(t*2)+wig*.8,lerp(-.8,1,glad) if t>a else -.8,(hl,(3.1,1.4,lerp(-1.0,1.6,glad))),((-.5,pi/2,-.3),(0,.3,0)),blink,wide=glad*.5,bob=.12*abs(math.sin(t*9))*glad)
    close=ramp(t,W(1,1),W(1,4)); far=ramp(t,W(1,14)-.1,W(1,17)+.5)
    z=lerp(lerp(7.9,6.5,ease(t/2.6)),5.0,close); z=lerp(z,8.3,far); c=mix((.0,0,1.35),(.45,0,.75),close); c=mix(c,(.15,0,1.5),far)
    shoot(c,z,(lerp(.16,-.05,ease(t/6)),.13))
def s_burglar(t,blink):
    """six keys in a row, one per height; he tries them from the left"""
    BU.show(True); vis(L1.root,True); s=T0[2]; go=W(2,9); done=W(2,15)
    n=(t-go)/((done-go)/6); k=max(0,min(5,int(n))) if t>go else -1; order=[0,1,2,4,5,3]; f=n-k if k>=0 else 0
    cur=order[k] if k>=0 else None; won=t>done-(done-go)/6*.35
    for d,g in enumerate(K6):
        vis(g,True); pop=back((t-(W(2,3)+.12*d))/.35); sl=order.index(d)
        home=Vector((-1.42+.74*d,-2.3,-.72)); g.rotation_euler=(0,-pi/2,0); g.scale=(max(.001,pop)*.5,)*3; g.location=home
        if d==cur:
            q=ramp(f,0,.3) if not(k==5) else ramp(f,0,.4); r=ramp(f,.72,1) if k<5 else 0; u=q*(1-r)
            g.location=home.lerp(Vector((0,0,0)),u); g.rotation_euler=(0,-pi/2*(1-u),0); g.scale=(lerp(.5,1,u),)*3
            if k==5: g.rotation_euler.x=ramp(t,done-.12,done+.3)*pi/2
    RACK.hide_render=False; kz=None; turn=0
    if cur is not None:
        g=K6[cur]; u=1+g.rotation_euler.y/(pi/2)
        if u>.55: kz=lerp(-.42,surf(cur),ramp(u,.55,1))
        if k==5: turn=ramp(t,done-.12,done+.3)*pi/2
    L1.pose([kz],turn)
    w=ramp(t,done,done+.35); hp=K6[cur].location if cur is not None else Vector((-.9,-2,-1)); gp=Vector((-1.6*max(0,1+K6[cur].rotation_euler.y/(pi/2)),-.3,-.15)) if cur is not None else None; ht=hp+gp if cur is not None else Vector((-1.9,-1.2,-.7))
    BU.pose((.75,3.3,3.55),(lerp(-.1,-.3,clamp(t-go)),-.5),.10*math.sin(t*5)*(1-w),lerp(.1,1,w),((ht.x,ht.y,ht.z) if w<=0 else tuple(ht.lerp(Vector((-1.6,1.2,2.3)),w)),(3.0,1.0,lerp(-.6,2.4,w))),((-.5,pi/2*(1-w),0),(0,.3*w,0)),blink,wide=w*.4,bob=.15*abs(math.sin(t*10))*w)
    shoot((.45,0,1.0),lerp(9.8,9.2,ramp(t,s,done)),(lerp(-.10,.10,(t-s)/4.6),.20))
SL=lambda t,t0:3.5*(1-clamp((t-t0)/.42))**3 if t>t0 else 9
def s_add(t,blink,k,s):
    """pin number k+1 slides on"""
    EV.show(True); vis(L5.root,True); t1=W(3,3)-.25 if k==1 else s+.04; g=ramp(t,t1+.35,t1+.6)
    grow([-9]*(k-1)+[t1],t); hx=px(k)+max(0,SL(t,t1)); m=.375*(k-1)
    EV.pose((.9+m,3.3,3.6),(.35,-.5),.05*math.sin(t*3),lerp(.2,1,g),((-1.6+m,.6,-.9),(min(4.5+m,hx+.55),.9,1.6)),((0,0,0),(0,-.5,0)),blink,bob=.1*abs(math.sin(t*9))*g)
    shoot((.95+m,0,1.25),lerp(8.6,8.0,ramp(t,s,s+1.8))+.55*(k-1),(lerp(.12,.0,(t-s)/2),.14))
def grow(times,t):
    """L5 with 1 + len(times) pins; each new one slides in from the right at its time"""
    L5.pose([None]*5,lines=0); k=len(times)
    for i in range(5):
        v=i==0 or (i<=k and t>times[i-1]); dx=0 if i==0 else (SL(t,times[i-1]) if v else 0)
        vis(L5.units[i],v); vis(L5.pu[i],v); L5.lines[i].hide_render=True
        L5.units[i].location.x=L5.pu[i].location.x=dx
    last=max([0]+[i for i in range(1,k+1) if t>times[i-1]]); cap=-P*(4-last)+(0 if last==0 else max(0,SL(t,times[last-1])))
    L5.units[5].location.x=L5.pu[5].location.x=cap
    L5.base.scale.x=(X0+P*4.5+.72+cap)/(X0+P*4.5+.72)
def s_wall(t):
    """the keys: 36, 216, 1,296, 7,776"""
    KW.hide_render=back_.hide_render=False
    for o in(bench,wall): o.hide_render=True
    apron.hide_render=True; WB.default_value=.9
    a=W(3,6)-.35; b,c,d=W(4,4)-.25,W(4,7)-.35,W(5,4)-.3
    wallpose({1:(a,.45),2:(b,.6),3:(c,.8),4:(d,1.3)},t,hot=t>W(5,5)+.1)
    h=[11.8,26.5,68,142]; z=h[0]
    z=lerp(z,h[1],ramp(t,b-.15,b+.9)); z=lerp(z,h[2],ramp(t,c-.15,c+1.1)); z=math.exp(lerp(math.log(z),math.log(h[3]),ramp(t,d-.15,d+1.5)))
    z*=1-.03*clamp((t-a)/8)
    e=ramp(t,W(5,5)+.15,T0[6]-.05); hc=KC[HOTK]
    z=math.exp(lerp(math.log(z),math.log(4.2),e)); cx,cz=lerp(0,float(hc[0]),min(1,e*1.6)),lerp(0,float(hc[1]),min(1,e*1.6))
    k=z/10; L=SETL; L[0].location=(cx-6*k,-7*k,cz+10*k); L[1].location=(cx+8*k,-9*k,cz+2*k)
    for l,s0,e0 in((L[0],5,1500),(L[1],7,700)): l.data.size=s0*k; l.data.energy=e0*k*k; l.rotation_euler=(Vector((cx,0,cz))-l.location).to_track_quat('-Z','Y').to_euler()
    L[2].hide_render=True
    shoot((cx,0,cz),z,(.10*math.sin(t*.5),.04),fst=12)
def resetlights():
    for l,loc,s0,e0 in((SETL[0],(-6,-7,10),4,1600),(SETL[1],(8,-9,5),7,330)):
        l.location=loc; l.data.size=s0; l.data.energy=e0; l.rotation_euler=(Vector((1,0,1))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
def s_jam(t,blink):
    """all five pins: one is off the line, so the plug won't turn"""
    resetlights(); EV.show(True); vis(L5.root,True); vis(K5bad,True); s=T0[6]
    L5.base.scale.x=1; L5.pose([None]*5); [setattr(u.location,'x',0) for u in L5.units+L5.pu]
    out=(1-ramp(t,s-.3,s+.75))*4.6; K5bad.location=(-out,0,0); tip=X0+P*4+.75
    kz=[None if px(i)+out>=tip else profile(BAD5,px(i)+out) for i in range(5)]
    j=ramp(t,W(6,4),W(6,5)); wig=math.sin(t*24)*.045*j*(1-ramp(t,W(6,11),W(6,11)+.3)); K5bad.rotation_euler=(wig,0,0); L5.pose(kz,wig)
    for i in range(5): L5.lines[i].hide_render=out>.15
    EV.pose((1.6,3.3,3.9),(lerp(-.3,.15,j),-.55),wig*1.2,lerp(.2,-1,j),((-out-1.68,-.3,-.15),(4.9,1.2,lerp(-1,.3,j))),((-.5,pi/2,-.3),(0,.4,0)),blink)
    z=ramp(t,W(6,4)-.1,W(6,6)); shoot(mix((1.35,0,1.2),(px(2)+.02,0,.95),z),lerp(12.0,7.4,z),(lerp(-.10,.06,(t-s)/3.6),.13))
def s_doors(t):
    vis(DO,True); DSUN.hide_render=False
    for o in(bench,wall,*SETL): o.hide_render=True
    apron.hide_render=True; WB.default_value=.8; SKY[0].color=(.75,.88,1,1); SKY[1].color=(.25,.55,.95,1); s=T0[7]
    u=ease((t-s)/(W(7,10)-s+.6)); o0=W(7,9)
    for k,h in enumerate(HOTD):
        q=ramp(t,o0+.35*k,o0+.35*k+.35); h.data.materials[0]=M['hot'] if t>o0+.35*k else M['door']; h.location.z=0; h.scale=(1+.45*back(q),)*3 if t>o0+.35*k else (1,1,1)
    cz=lerp(3.4,30,u**1.25); cy=lerp(-9,-20,u); cx=lerp(1.5,4,u)
    cam.location=(cx,cy,cz); tg=Vector((2.0,lerp(14,52,u),lerp(1.3,0,u))); cam.rotation_euler=(tg-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.dof.aperture_fstop=64; cam.data.dof.focus_distance=80
def s_stranger(t,blink):
    """someone else walks in with the same key"""
    resetlights(); EV.show(True); ST.show(True); vis(K5b,True); vis(K5c,True); s=T0[8]
    a=ramp(t,W(8,3)-.1,W(8,7)-.1); see=ramp(t,W(8,8),W(8,9)+.1); x=lerp(6.5,1.55,a); step=abs(math.sin((t-s)*9))*.14*(1-a if a<1 else 0)*4*min(1,a*4)
    up=ramp(t,s,s+.5); hold=ramp(t,W(8,8)-.2,W(8,9)+.1)
    k1=Vector((lerp(-.9,-.47,hold),-.7,lerp(.1,.45,hold))); k2=Vector((x+lerp(-.6,-1.08,hold),-.7,lerp(.1,.45,hold)))
    for g,p in((K5b,k1),(K5c,k2)): g.location=p; g.rotation_euler=(0,-pi/2,.25*math.sin(t*2)*(1-hold)); g.scale=(.5,)*3
    EV.pose((-1.5,2.6,3.5),(lerp(-.1,.75,ramp(t,W(8,5),W(8,6)+.3)),lerp(-.3,-.35,hold)),0,lerp(.7,-.4,see),((-2.6,1.2,.2),(k1.x+.06,k1.y-.22,k1.z-.85)),((.2,0,0),(.2,0,0)),blink if t<37.3 else 0,wide=see)
    ST.pose((x-.05,2.6,3.4+step),(lerp(-.2,-.75,a),-.35*hold),.0,.9,((k2.x+.06,k2.y-.22,k2.z-.85),(x+1.1,1.2,.2)),((.2,0,0),(.2,0,0)),0)
    shoot((lerp(-.5,.0,a),0,1.35),lerp(10.2,9.5,ramp(t,s,END)),(0,.10))

r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_quality='FAST'; c.denoising_prefilter='FAST'
c.use_adaptive_sampling=False; c.use_light_tree=False; c.max_bounces=4; c.diffuse_bounces=2; c.glossy_bounces=3; c.transmission_bounces=0; c.caustics_reflective=c.caustics_refractive=False; c.sample_clamp_indirect=3
r.use_persistent_data=True; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.05
r.image_settings.file_format='JPEG'; r.image_settings.quality=95
for d_ in range(6): assert abs(profile([d_],px(0))-surf(d_))<1e-9
assert [abs(profile(BAD5,px(i))+blen(GOOD5[i])-R)<1e-9 for i in range(5)]==[True,True,False,True,True]
if __name__=='__main__':
    import time
    out=sys.argv[1]; args=sys.argv[2:]; W_,H_,N_=720,1280,10
    if 'still' in args: args.remove('still'); W_,H_,N_=360,640,10; ts=[(f'{float(a):06.2f}',float(a)) for a in args]
    else:
        a,b,st=map(int,args[:3]); W_,H_,N_=map(int,args[3:6]) if len(args)>3 else (W_,H_,N_); ts=[(f'{i:05d}',i/30) for i in range(a,b,st)]
    r.resolution_x,r.resolution_y=W_,H_; c.samples=N_; os.makedirs(out,exist_ok=True)
    if 'LOCKONLY' in os.environ: ts=[(n,t) for n,t in ts if not T0[7]<=t<T0[8] and not (W(3,3)+1.05<=t<T0[6] and not any(a<=t<b for a,b in ADD))]; print('F count',len(ts))
    for nm,t in ts:
        f=f'{out}/{nm}.jpg'
        if os.path.exists(f) and 'still' not in sys.argv: continue
        q=time.time(); world(t); c.seed=int(t*1000); r.filepath=f; bpy.ops.render.render(write_still=True); print('F',nm,round(time.time()-q,2),flush=True)
