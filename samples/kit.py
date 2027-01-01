"""What every hand-made Blender Short shares: materials, shapes, the robot, the workshop, the camera and the render loop.
A Short is a script next to w/segs.json (its voice timing) that builds its objects, defines world(t) and calls main(world)."""
import bpy, sys, math, json, os, itertools
import numpy as np
from mathutils import Vector, Matrix
pi=math.pi
HERE=os.path.dirname(os.path.abspath(sys.argv[0]))
SEG=json.load(open(os.path.join(HERE,'w/segs.json')))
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

EV=Robot('ev',M['cream'],M['orange'])
def resetlights():
    for l,loc,s0,e0 in((SETL[0],(-6,-7,10),4,1600),(SETL[1],(8,-9,5),7,330)):
        l.location=loc; l.data.size=s0; l.data.energy=e0; l.rotation_euler=(Vector((1,0,1))-Vector(loc)).to_track_quat('-Z','Y').to_euler()

T0=[s['t0'] for s in SEG]; END=SEG[-1]['end']
W=lambda i,k:SEG[i]['words'][k]
r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_quality='FAST'; c.denoising_prefilter='FAST'
c.use_adaptive_sampling=False; c.use_light_tree=False; c.max_bounces=4; c.diffuse_bounces=2; c.glossy_bounces=3; c.transmission_bounces=0; c.caustics_reflective=c.caustics_refractive=False; c.sample_clamp_indirect=3
r.use_persistent_data=True; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.05
r.image_settings.file_format='JPEG'; r.image_settings.quality=95
def main(world):
    """python scene.py OUT START END STEP [w h samples]: draws frames; or: python scene.py OUT still T T T"""
    import time
    out=sys.argv[1]; args=sys.argv[2:]; W_,H_,N_=720,1280,10
    if 'still' in args: args.remove('still'); W_,H_,N_=360,640,10; ts=[(f'{float(a):06.2f}',float(a)) for a in args]
    else: a,b,st=map(int,args[:3]); W_,H_,N_=map(int,args[3:6]) if len(args)>3 else (W_,H_,N_); ts=[(f'{i:05d}',i/30) for i in range(a,b,st)]
    r.resolution_x,r.resolution_y=W_,H_; c.samples=N_; os.makedirs(out,exist_ok=True)
    for nm,t in ts:
        f=f'{out}/{nm}.jpg'; q=time.time(); world(t); c.seed=int(t*1000); r.filepath=f; bpy.ops.render.render(write_still=True); print('F',nm,round(time.time()-q,2),flush=True)
