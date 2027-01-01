"""voice + made-in-code music and effects + captions -> final mp4. python mix.py silent.mp4 out.mp4"""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from mixkit import *
T=[s['t0'] for s in seg]; lo=lambda x,k:np.convolve(x,np.ones(k)/k,'same')
def sizzle(a,b,g=1):                                                    # soft hiss with crackles, fading in and out
    n=int((b-a)*SR); x=rng.standard_normal(n); x=(x-lo(x,12))*.010; e=np.clip(np.minimum(np.arange(n),np.arange(n)[::-1])/(.3*SR),0,1)
    for p in rng.integers(0,n-400,int((b-a)*26)): x[p:p+300]+=rng.standard_normal(300)*np.exp(-np.arange(300)/60)*rng.uniform(.02,.07)
    put(a,x*e,g)
def whir(a,b,f0,f1,g=1):                                                # the plate's motor
    n=int((b-a)*SR); f=np.linspace(f0,f1,n); p=2*np.pi*np.cumsum(f)/SR; e=np.clip(np.minimum(np.arange(n),np.arange(n)[::-1])/(.15*SR),0,1); put(a,(np.sin(p)+.4*np.sin(2*p))*e*.03,g)
def glide(t,a,b,sec,g=1): put(t,sfx._glide(SR,sec,a,b,5/sec),g*.1)
whir(0,.85,150,55); sizzle(1.9,T[1])
glide(W(1,1),300,620,.75,.7); put(W(1,3)+.03,sfx._ring(SR,.5,240,[(1,1,9),(2.7,.5,14),(5.1,.25,25)])*.13); glide(W(1,3)+.15,620,330,.9,.7)
put(W(1,8)+.08,sfx._ring(SR,.5,300,[(1,1,9),(2.7,.5,14),(5.1,.25,25)])*.10); put(W(1,10),S('shimmer'),.8)
for k in range(4): put(W(2,2)+.1*k,S('pop'),.55)
sizzle(W(2,4)-.1,W(2,9)-.1,1.3)
for k in range(5): put(W(2,9)+.1*k,sfx._ring(SR,.5,1400+190*k,sfx.BELL)*.035)
put(T[3]-.08,S('whoosh_up'),.8); put(W(3,6),S('click')); put(W(3,6)+.14,S('click')); sizzle(T[3],T[4],.5)
whir(W(4,2)-.25,T[6],70,165,.8); sizzle(W(4,3),T[5]+.3,1)
put(W(5,3),S('drop'),.8); put(W(5,8)-.35,S('whoosh_down'),.8)
put(W(6,3)-.2,S('page')); put(W(6,5),S('whoosh_up'),.6)
for k,n in enumerate((67,63)): put(W(6,13)+.2*k,sfx._ring(SR,.5,sfx._hz(n),sfx.WOOD)*.12)
whir(T[7],END-1.0,120,120,.6); put(W(7,1),S('tap')); put(W(7,9)+.05,S('whoosh_up'),.9); put(W(7,13)+.1,S('thump')); sizzle(W(7,13)+.3,END-1.0,1)
put(END-1.02,sfx._ring(SR,1.1,2093,[(1,1,4),(2.76,.3,9),(5.4,.12,18)])*.16)   # ding
CH=[(43,[59,62,67,69]),(40,[59,62,64,67]),(36,[55,60,64,71]),(38,[57,60,62,66])]
CUT=["Stop a microwave's plate|from spinning,|and it cooks your food|in spots.","The waves inside|bounce off|the metal walls,|and run back|into themselves.","Where they add up,|your food sizzles.|Where they cancel out,|it stays frozen.",
"And those hot spots|are only about|two and a half|inches apart.","So the plate spins,|to drag your food|through them.","But the very middle|never goes anywhere.|It just turns|on the spot.",
"So if that spot|is a cold one,|the middle of your dinner|stays frozen.","The fix?|Don't put your food|in the middle.|Put it near the edge,|and every bite|keeps moving."]
finish(CUT,CH,4.4)
