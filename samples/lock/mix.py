"""voice + made-in-code music and effects + captions -> final mp4. python mix.py silent.mp4 out.mp4"""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from mixkit import *
METAL=[(1,1,38),(2.31,.7,55),(3.87,.5,70),(6.1,.3,90)]
def clack(hz=900,g=1): x=sfx._ring(SR,.16,hz*rng.uniform(.95,1.05),METAL); x[:60]+=rng.uniform(-.6,.6,60); return x/abs(x).max()*.2*g
def slide(sec): x=sfx._air(rng,SR,sec,1500,3200,1.1); return x/abs(x).max()*.05
def turn(t): put(t,slide(.45)); put(t+.5,clack(420,1.4))
for k in range(9): put(.05+k*.24,clack(620,.25))                       # rattling
put(seg[1]['t0']+.05,slide(.6)); put(W(1,7)-.5,slide(.9)); put(W(1,14)-.1,clack(1300)); turn(W(1,17))
go,done=W(2,9),W(2,15); d=(done-go)/6
for k in range(6): put(W(2,3)+.12*k,S('pop'),.5); put(go+d*(k+.28),clack(700 if k<5 else 1300,.8))
turn(done-.1); put(done+.2,S('marimba'))
for t in(W(3,3)-.25,seg[4]['t0']+.01,W(4,5)-.11,seg[5]['t0']+.01): put(t-.05,slide(.25)); put(t+.27,clack(520,1.3))
def shower(t,span,n):                                                   # keys landing
    for u in np.sort(rng.random(n))**.5*span+t: put(u,clack(rng.uniform(1800,3800),.9/np.sqrt(n)*1.6))
shower(W(3,6)-.35,.55,20); shower(W(4,4)-.2,.7,40); shower(W(4,7)-.15,.9,70); shower(W(5,4)-.25,1.5,160)
put(W(5,5)+.15,S('whoosh_up')); put(seg[6]['t0']-.3,S('bell'),.8)
put(seg[6]['t0']-.1,slide(.8)); put(W(6,2)+.3,clack(900))
for k in range(8): put(W(6,5)+k*.2,clack(560,.28))
put(W(6,5),S('thump'),1.3); put(seg[7]['t0'],S('whoosh_down'))
for k,n in enumerate((69,73,76)): put(W(7,9)+.35*k,sfx._ring(SR,.6,sfx._hz(n)*1.5,sfx.BELL)*.09)
for k in range(5): put(W(8,3)+.2*k,sfx._ring(SR,.1,210,sfx.WOOD)*.12)
put(W(8,8),sfx._ring(SR,.9,sfx._hz(70),sfx.BELL)*.10); put(W(8,8)+.14,sfx._ring(SR,.9,sfx._hz(64),sfx.BELL)*.10)
CH=[(41,[57,60,64,67]),(43,[55,59,62,64]),(40,[55,59,62,67]),(45,[55,60,64,67])]
CUT=["This lock won't turn,|because one little pin|is in the way.","But the pin|is cut in two.|Lift that cut|to exactly the right height,|and it spins.",
"Problem:|the pin only has|six heights.|So a burglar|tries six keys,|and he's in.","So add a second pin.|Six times six:|thirty-six keys.","A third pin makes|216.|A fourth,|1,296.",
"And with five pins,|7,776|different keys.","Get one notch wrong,|one pin jams,|and the door stays shut.","But put this lock|on a million doors,|and each key opens|about 129 of them.","So somewhere out there,|a stranger|is carrying your key."]
finish(CUT,CH)
