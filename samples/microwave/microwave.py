"""The microwave Short. The picture depends only on the time. 1 unit = 4.3 cm, so half a wavelength (6.1 cm) is H=1.42 units
and the oven is 6 half waves wide, which puts a cold spot exactly in the middle."""
import os, sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from kit import *
H=1.42; C=3*H; CT=3.5; ZP=.42                                       # half wave, half the oven, wall height, top of the plate
field=lambda x,y:np.sin(pi*x/H)**2*np.sin(pi*y/H)**2
# shortcut: evenness from spinning is drawn, not simulated (one pure pattern would leave faint rings that real ovens blur out)
ringheat=lambda r:1-np.exp(-(r/.8)**2)

def tiles():
    m=mat('tiles',(.9,.62,.3),.25,coat=.5); nt=m.node_tree; N=nt.nodes; b=N.new('ShaderNodeTexBrick'); tc=N.new('ShaderNodeTexCoord'); mp=N.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value=(pi/2,0,0); b.offset=0; i=b.inputs
    i['Color1'].default_value=(.62,.34,.10,1); i['Color2'].default_value=(.70,.41,.14,1); i['Mortar'].default_value=(.80,.66,.48,1)
    i['Scale'].default_value=1; i['Brick Width'].default_value=2.6; i['Row Height'].default_value=2.6; i['Mortar Size'].default_value=.05
    L=nt.links.new; L(tc.outputs['Object'],mp.inputs[0]); L(mp.outputs[0],i['Vector']); L(b.outputs['Color'],N['Principled BSDF'].inputs['Base Color']); return m
def paint():
    m=mat('food',(1,1,1),.42,coat=.25); N=m.node_tree.nodes; a=N.new('ShaderNodeVertexColor'); a.layer_name='Col'; p=N['Principled BSDF']; L=m.node_tree.links.new
    L(a.outputs[0],p.inputs['Base Color']); L(a.outputs[0],p.inputs['Emission Color']); L(a.outputs[1],p.inputs['Emission Strength']); return m
M.update(shell=mat('shell',(.03,.30,.30),.3,coat=.6),inner=mat('inner',(.22,.25,.28),.42,.35),glass=mat('glass',(.30,.45,.50),.12,.2,coat=.6),stone=mat('stone',(.42,.36,.30),.35,coat=.2),
 w1=mat('w1',(1,.16,.0),.5,emit=1.0),w2=mat('w2',(.0,.30,1),.5,emit=1.0),w3=mat('w3',(1,.55,.03),.5,emit=1.0),orb=mat('orb',(1,.13,.0),.4,emit=.9),ice=mat('ice',(.03,.38,1),.4,emit=.8),white=mat('white',(1,1,1),.5,emit=1.3),food=paint(),tiles=tiles())
for o in(bench,apron,wall): vis(o,False)
box(-40,40,12,12.4,-14,40,M['tiles']); box(-40,40,-7.5,7.2,-1.2,-.5,M['stone'],.14)
box(-40,40,-7.0,7,-14,-1.2,M['dark'])

# ---- the oven, with its roof cut off and its door open
T=.38
box(-C-T,C+T+2.7,-C-.1,C+T,-.45,0,M['shell'],.1); box(-C,C,-C-.1,C,-.02,.03,M['inner'])
for x in(-1,1): box(*sorted((x*C,x*(C+.08))),-C,C,0,CT,M['inner'])
box(-C,C,C,C+.08,0,CT,M['inner'])
box(-C-T,-C-.08,-C-.1,C+T,-.1,CT+.02,M['shell'],.1); box(-C-T,C+T+2.7,C+.08,C+T,-.1,CT+.02,M['shell'],.1)
box(C+.08,C+T+2.7,-C-.1,C+.2,-.1,CT+.02,M['shell'],.12)
PX=C+T+1.2; PY=-C-.12
box(PX-1.0,PX+1.1,PY-.05,PY+.1,2.35,3.15,M['black'],.04)
for i in range(3):
    for j in range(3): box(PX-.95+.72*i,PX-.4+.72*i,PY-.12,PY+.05,1.62-.55*j,2.02-.55*j,M['cream'],.05)
def text(s,size,m,loc,rot=(pi/2,0,0),parent=None):
    c=bpy.data.curves.new('t','FONT'); c.body=s; c.size=size; c.align_x='CENTER'; c.align_y='CENTER'; c.extrude=.03; c.offset=.012; o=bpy.data.objects.new('t',c); col.objects.link(o)
    o.location=loc; o.rotation_euler=rot; c.materials.append(m); o.parent=parent; return o
CLOCK=text('0:30',.68,M['line'],(PX+.05,PY-.09,2.75))
DOOR=empty('door'); DOOR.location=(-C-T,-C-.1,0); DOOR.rotation_euler.z=-1.95
box(0,2*C+T,-.4,-.05,-.1,CT,M['shell'],.12,DOOR); box(.7,2*C-.5,-.44,.0,.5,CT-.6,M['black'],.05,DOOR); box(2*C-.15,2*C+.1,-.85,-.6,.5,CT-.6,M['steel'],.08,DOOR)
PL=empty('plate'); lathe([(.9,.1),(3.3,.16),(3.95,.34),(3.98,.42),(3.9,.42),(3.3,.30),(0.01,.30)],M['glass'],parent=PL,n=90)
for k in range(8): box(3.35,3.75,-.05,.05,.30,.42,M['steel'],.02,PL).rotation_euler.z=k*pi/4
INL=light('oven',(2,-1,6.2),(0,0,0),3,260,(1,.72,.38))

# ---- pizza: 8 slices, coloured point by point from how hot it is
class Pizza:
    def __init__(s,R,parent,nr=54,na=34,n=8,sc_=1):
        s.root=empty('pz',parent); s.R=R; s.S=[]; rs=np.random.RandomState(4); ph=rs.rand(14)*6.3; fr=rs.uniform(-5,5,(14,2))/sc_
        s.noise=lambda x,y:sum(np.sin(fr[i,0]*x+fr[i,1]*y+ph[i]) for i in range(14))/3.8
        pep=[(.48,.5),(.74,.24),(.73,.77)]
        for k in range(n):
            a0,a1=2*pi*k/n+.008,2*pi*(k+1)/n-.008; rr=np.r_[np.linspace(.001,.86,nr-16),np.linspace(.875,1,12),1,1,1,1]*R; dz=np.r_[np.full(nr-4,-1),.75,.5,.25,0]
            r,a=np.meshgrid(rr,np.linspace(a0,a1,na),indexing='ij'); x,y=r*np.cos(a),r*np.sin(a); u=np.clip((r/R-.86)/.14,0,1)
            top=.20*sc_+.035*s.noise(x,y)*sc_*(u==0)+.17*sc_*np.sqrt(np.clip(1-(2*u-1)**2,0,1))*(u>0)+.02*sc_*s.noise(x*2,y*2)*(u>0)
            for q in range(4): top[nr-4+q]=top[nr-5]*dz[nr-4+q]
            V=np.stack([x,y,top],-1).reshape(-1,3); kind=np.where(u.ravel()>0,1,0); kind[(r.ravel()/R>.825)&(r.ravel()/R<=.862)]=3
            F=[(i*na+j,(i+1)*na+j,(i+1)*na+j+1,i*na+j+1) for i in range(nr-1) for j in range(na-1)]
            for j in(0,na-1):                                       # the cut faces, seen when a slice is lifted
                b0=len(V); e=V[[i*na+j for i in range(nr)]].copy(); e2=e.copy(); e2[:,2]=0; V=np.r_[V,e,e2]; kind=np.r_[kind,np.full(nr,1),np.full(nr,1)]
                F+=[(b0+i,b0+i+1,b0+nr+i+1,b0+nr+i) for i in range(nr-1)]
            for pr,pa in pep:
                pr+=rs.uniform(-.03,.03); an=a0+(a1-a0)*pa; c=np.array([pr*R*math.cos(an),pr*R*math.sin(an)]); q=.125*R; b0=len(V); N=26
                for rad,z in((q,.16),(q,.27),(q*.93,.30),(q*.6,.285),(.001,.28)):
                    th=np.arange(N)*2*pi/N; V=np.r_[V,np.stack([c[0]+rad*np.cos(th),c[1]+rad*np.sin(th),np.full(N,z*sc_+.02*sc_*math.sin(k*3+pa*9))],-1)]; kind=np.r_[kind,np.full(N,2)]
                F+=[(b0+i*N+j,b0+i*N+(j+1)%N,b0+(i+1)*N+(j+1)%N,b0+(i+1)*N+j) for i in range(4) for j in range(N)]
            o=obj(f'sl{k}',V,F,M['food'],smooth=True,parent=s.root); o.data.set_sharp_from_angle(angle=1.1); o.data.color_attributes.new('Col','FLOAT_COLOR','POINT')
            s.S.append((o,V,kind,s.noise(V[:,0]*1.7,V[:,1]*1.7),s.noise(V[:,1]*4.1,V[:,0]*4.1)))
    def heat(s,f,t,glow=.25):
        """f(x,y): how hot each point of the pizza is, 0 frozen .. 1 golden .. 1.3 scorched"""
        CO=np.array([(.42,.56,.74),(.40,.38,.42),(.26,.13,.22),(.34,.16,.20)]); HO=np.array([(.98,.40,.02),(.56,.20,.035),(.50,.025,.01),(.62,.07,.015)])
        for o,V,k,n1,n2 in s.S:
            h=np.clip(f(V[:,0],V[:,1]),0,1.4); e=np.clip(h+.10*n1*np.minimum(h,1)*(h<1.3),0,1.4); m=np.clip(e,0,1)[:,None]; m=m*m*(3-2*m)
            c=CO[k]*(1-m)+HO[k]*m; fr=np.clip(.45+.5*n2,0,1)[:,None]*(1-m)*.6; c=c*(1-fr)+np.array([.70,.84,1.])*fr
            sc2=np.clip((e-.85)*2.2+.35*n2-.1,0,1)[:,None]*(k==0)[:,None]*.75; c=c*(1-sc2)+np.array([.40,.12,.02])*sc2
            o.data.color_attributes['Col'].data.foreach_set('color',np.c_[c,np.clip(h,0,1)**2*glow].astype(np.float32).ravel())
            v=V.copy(); v[:,2]+=np.where(k!=1,1,0)*np.clip(h-.35,0,1)*.06*np.sin(t*9+V[:,0]*7+np.sin(V[:,1]*6+t*5)*2)*(V[:,2]>.1); o.data.vertices.foreach_set('co',v.astype(np.float32).ravel()); o.data.update()
PZ=Pizza(3.3,PL); PZ.root.location.z=ZP-.1; MINI=Pizza(1.42,PL,40,24,8,.8); MINI.root.location.z=ZP-.1

# ---- the waves, hot spots, and markers
WV=[tube('w%d'%i,M[k],r) for i,(k,r) in enumerate((('w1',.085),('w2',.085),('w3',.12)))]
SP=[((i-1.5)*H,(j-1.5)*H) for j in range(4) for i in range(4)]
ORB=[superell(.17,.17,.17,2,M['orb'],name='orb',n=20) for _ in SP]; COLD=[superell(.15,.15,.15,2,M['ice'],name='cold',n=20) for _ in range(5)]
DROP=[superell(.045,.045,.045,2,M['w3'],name='drop',n=10) for _ in range(40)]
FL=superell(.10,1.1,1.1,2,M['white'],name='flash')
BAR=empty('bar'); box(-H/2,H/2,-.045,.045,-.03,.03,M['white'],parent=BAR); [box(x-.045,x+.045,-.24,.24,-.03,.03,M['white'],parent=BAR) for x in(-H/2,H/2)]
TXT=text('2½ in',.66,M['white'],(0,-.72,0),(0,0,0),BAR); TRAIL=tube('trail',M['w1'],.06)
YW=-H/2; ZW=1.5; K=pi/H; OM=7.5
def wave(o,f,x0,x1,y=YW,z=ZW):
    vis(o,x1-x0>.05)
    if x1-x0>.05: xs=np.linspace(x0,x1,150); settube(o,np.stack([xs,np.full(150,y),z+f(xs+C)],-1))
def orbs(t,when,z=1.35,s=1):
    for k,o in enumerate(ORB):
        a=back((t-when(k))/.3); vis(o,a>0); o.location=(*SP[k],z+.05*math.sin(t*4+k)); o.scale=(max(a,.01)*s*(1+.10*math.sin(t*11+k)),)*3
def drops(t,t0,rate,spots,z=ZP+.25):
    for k,o in enumerate(DROP):
        p=.55; u=(t-t0)/p+k*.618; n=int(u//1); u-=n; rs=np.random.RandomState(k*91+max(n,0)); sx,sy=spots[rs.randint(len(spots))]; q=rs.rand(3)
        vis(o,t>t0+k*.02 and k<rate); a=q[0]*6.3; d=.15+.35*q[1]*u; o.location=(sx+d*math.cos(a),sy+d*math.sin(a),z+(1.5+1.2*q[2])*u*(1-u)*1.3); o.scale=(1.15-u*.6,)*3
def spin(th): PL.rotation_euler.z=th
RL=(0,6.3,5.05)                                                      # where the robot stands, behind the oven
hands=lambda lift=0,back_=0:((-2.2,4.42+1.5*back_,CT+.27+lift),(2.2,4.42+1.5*back_,CT+.27+lift))
REST=((-.9,0,0),(-.9,0,0))
def robot(t,look,mood,lift=0,tilt=0,wide=0,duck=0,bob=0):
    """duck 1: out of sight behind the oven"""
    EV.show(duck<1); EV.pose((RL[0],RL[1],RL[2]-5*duck),look,tilt+.03*math.sin(t*1.9),mood,hands(lift-5*duck+1.1*math.sin(pi*clamp(duck/.3)),ease(duck/.15)),REST,1 if (t%2.9)<.1 and t>1 else 0,wide=wide,bob=bob+.04*math.sin(t*2.6))
RATE=2.1                                                            # how fast the plate turns
def world(t):
    for o in[*WV,*ORB,*COLD,*DROP,FL,BAR,TRAIL]: vis(o,False)
    vis(PZ.root,True); vis(MINI.root,False); PZ.S[6][0].location=(0,0,0); PZ.S[6][0].rotation_euler=(0,0,0); EV.show(False); WB.default_value=.3
    SKY[0].color=(.45,.40,.36,1); SKY[1].color=(1,.96,.90,1); CLOCK.data.body='0:%02d'%max(0,30-int(t))
    [s_stop,s_bounce,s_add,s_gap,s_spin,s_mid,s_slice,s_edge][sum(t>=x for x in T0[1:])](t)
def s_stop(t):
    q=min(t,.75); spin(-1.75+RATE*(q-q*q/1.5)); th=PL.rotation_euler.z; h=ramp(t,.8,3.2)*1.25
    c,s=math.cos(th),math.sin(th); PZ.heat(lambda x,y:field(c*x-s*y,s*x+c*y)*h,t,.9)
    drops(t,2.35,36*ramp(t,2.3,3.0),[p for p in SP])
    robot(t,(.15*math.sin(t*2),-.75),lerp(.5,-.9,ramp(t,.5,1.2)),wide=ramp(t,2.3,2.8))
    a=ease(t/3.7); shoot(mix((1.1,0,3.0),(0,0,2.0),a),lerp(21.5,14,a),(lerp(.10,0,a),lerp(.60,.76,a)))
def s_bounce(t):
    spin(0); PZ.heat(lambda x,y:x*0,t); a,hit,bk=W(1,1),W(1,3)+.05,W(1,7)
    A=.62; f1=lambda x:A*np.sin(K*x+OM*t); f2=lambda x:-A*np.sin(-K*x+OM*t); mg=ramp(t,W(1,10)-.1,W(1,10)+.35)
    head=C-2*C*clamp((t-a)/(hit-a)); tail=-C+2*C*ramp(t,hit,W(1,8)+.1)
    if mg<1:
        wave(WV[0],lambda x:f1(x)+mg*f2(x),head,C-.02); wave(WV[1],lambda x:f2(x)+mg*f1(x),-C+.02,tail)
    else: wave(WV[2],lambda x:f1(x)+f2(x),-C+.02,C-.02)
    for h,x in((hit,-C),(W(1,8)+.1,C)):
        u=(t-h)/.35
        if 0<u<1: vis(FL,True); FL.location=(x,YW,ZW); FL.scale=(1,.3+u,(.3+u)) if u<.5 else (1-u,1.6*(1-u)+.01,1.6*(1-u)+.01)
    lx=head if t<hit else tail
    robot(t,(-lx/C*-.9 if mg==0 else 0,-.55),.2,wide=.6*ramp(t,hit,hit+.15),tilt=.05*lx/C)
    u=ease((t-T0[1])/4); shoot((0,0,lerp(2.9,2.6,u)),lerp(16.6,15.6,u),(lerp(-.12,.08,u),.34))
def s_add(t):
    spin(0); s0=T0[2]; up,fz=W(2,2),W(2,9); h=ramp(t,W(2,4)-.2,W(2,6)+.4)*1.3
    PZ.heat(lambda x,y:field(x,y)*h,t,.9)
    wave(WV[2],lambda x:1.1*np.sin(K*x)*np.cos(OM*t),-C+.02,C-.02)
    row=[p for p in SP if abs(p[1]-YW)<.01]
    orbs(t,lambda k:up+.1*(k%4) if SP[k][1]==YW else 99,ZW,1.35)
    for k,o in enumerate(COLD):
        a=back((t-fz-.1*k)/.3); vis(o,a>0); o.location=((k-2)*H,YW,ZW); o.scale=(max(a,.01)*1.5,)*3
    drops(t,W(2,5)-.1,40 if t<fz else 16,row if t<fz else SP)
    robot(t,(0,-.55),.2,duck=ramp(t,s0+.05,s0+.75)); a=ramp(t,s0,s0+1.1); b=ramp(t,fz-.3,fz+.9); shoot((lerp(0,lerp(.35,-.2,b),a),lerp(0,-.5,a),lerp(2.6,1.05,a)),lerp(15.6,lerp(9.4,7.8,b),a),(lerp(.08,lerp(.18,-.18,b),a),lerp(.34,lerp(.50,.62,b),a)))
def s_gap(t):
    spin(0); s0=T0[3]; PZ.heat(lambda x,y:field(x,y)*1.3,t,.9); orbs(t,lambda k:s0-.2+.035*k,1.0,1.15); drops(t,s0-1,26,SP)
    a=back((t-W(3,6))/.4); vis(BAR,a>0); BAR.location=(H/2-H/2,-H/2-.0,1.35); BAR.scale=(max(a,.01),)*3
    u=ease((t-s0)/3.2); shoot((0,lerp(.1,-.5,u),.6),lerp(13,6.6,u),(lerp(.25,0,u),lerp(1.0,1.28,u)))
def turned(t,t0):                                                   # the plate eases from rest to full speed
    q=t-t0; return RATE*(q*q/1.2 if q<.6 else q-.3)*1.25 if q>0 else 0
def s_spin(t):
    go=W(4,2)-.25; th=turned(t,go); spin(th); m=ramp(t,go+.25,go+2.1)
    PZ.heat(lambda x,y:field(x,y)*1.3*(1-m)+ringheat(np.hypot(x,y))*1.02*m,t,lerp(.9,.12,m)); orbs(t,lambda k:0,1.05,1.1); drops(t,T0[4]-1,26,SP)
    robot(t,(.35*math.cos(th),-.7),lerp(-.3,1,m),.25*abs(math.sin(t*4))*m,duck=1-ramp(t,T0[4]+.5,T0[4]+1.3))
    u=ease((t-T0[4])/2.9); shoot((0,0,lerp(1.2,2.2,u)),lerp(11,14,u),(lerp(-.15,.15,u),lerp(.95,.72,u)))
def s_mid(t):
    th=turned(T0[5],W(4,2)-.25)+RATE*1.25*(t-T0[5]); spin(th); PZ.heat(lambda x,y:ringheat(np.hypot(x,y))*1.02,t,.10)
    st=T0[5]+.1; n=clamp((t-st)/2.4)*6.1; fade=1-ramp(t,W(5,8)-.1,W(5,8)+.3)
    if n>.15 and fade>0: vis(TRAIL,True); TRAIL.scale=(1,1,1); settube(TRAIL,[(2.45*math.cos(q),2.45*math.sin(q),.8) for q in np.linspace(th-n*fade-.01,th,90)]); k=ORB[0]; vis(k,True); k.location=(2.45*math.cos(th),2.45*math.sin(th),.8); k.scale=(1.1*fade+.01,)*3
    a=back((t-W(5,3))/.35); a*=1-ramp(t,W(5,8)-.1,W(5,8)+.3); c=COLD[0]; vis(c,a>0); c.location=(0,0,.85); c.scale=(max(a,.01)*1.3,)*3
    u=ramp(t,W(5,5),W(5,8)+.6); shoot((0,0,.5),lerp(11.5,4.6,u),(lerp(.1,-.15,u),lerp(1.15,.98,u)))
def s_slice(t):
    s0=T0[6]; th=-pi/2-pi/8-6*pi/4; q=t-s0; spin(th); PZ.heat(lambda x,y:ringheat(np.hypot(x,y))*1.02,t,.10)
    # slice 6 points at the camera; it slides out, then lifts and tips up to show its frozen tip
    g=W(6,3)-.2; a=ramp(t,g,g+.5); b=ramp(t,g+.3,g+1.3); o=PZ.S[6][0]; ang=2*pi*6.5/8
    piv=Vector((math.cos(ang),math.sin(ang),0))*2.9; out=Vector((math.cos(ang),math.sin(ang),0))
    ax=out.cross(Vector((0,0,1))); R=Matrix.Rotation(-b*(.75+.07*math.sin(3*(t-g))),3,ax)@Matrix.Rotation(b*.16*math.sin(2.3*(t-g)),3,'Z'); o.rotation_euler=R.to_euler(); o.location=piv-R@piv+out*a*.9+Vector((0,0,1))*b*2.0
    sad=ramp(t,g+.9,g+1.4); robot(t,(.0,-.55),lerp(.6,-1,sad),tilt=.12*sad,wide=.8*sad,duck=1-ramp(t,g+.2,g+.95))
    u=ease((t-s0)/1.8); shoot((0,lerp(0,-.8,b),lerp(.9,2.9,b)),lerp(9.5,lerp(12.6,10.6,ramp(t,W(6,9),W(6,13)+.5)),u),(0,lerp(.95,.55,u)))
def s_edge(t):
    s0=T0[7]; vis(PZ.root,False); vis(MINI.root,True); mv=ramp(t,W(7,9)+.05,W(7,13)+.1); go=W(7,13)-.1
    spin(RATE*1.1*(t-s0)+1.0); MINI.root.location=(2.35*mv,0,ZP-.1+.5*math.sin(pi*mv)); d=ramp(t,go+.2,END-1.3)
    MINI.heat(lambda x,y:x*0+d*1.02,t,.10); orbs(t,lambda k:s0-.3,1.35,1.05)
    c=COLD[0]; x=1-ramp(t,W(7,9),W(7,9)+.3); vis(c,x>0); c.location=(0,0,1.35); c.scale=(max(x,.01)*1.3,)*3
    robot(t,(.3*math.cos(PL.rotation_euler.z),-.7),lerp(-.6,1,ramp(t,W(7,9),W(7,13))),.3*abs(math.sin(t*4))*d,duck=1-ramp(t,s0+.9,s0+1.7))
    u=ease((t-s0)/3.4); shoot((0,0,lerp(.9,2.3,u)),lerp(8.6,13.4,u),(lerp(-.1,.12,u),lerp(.95,.74,u)))
if __name__=='__main__': main(world)
