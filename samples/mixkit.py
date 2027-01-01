"""What the sound of every hand-made Short shares: voice, calm music, captions, final mix. Run a Short's mix.py inside its folder: python mix.py silent.mp4 out.mp4"""
import os,sys,json,subprocess,numpy as np,soundfile as sf
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from pipeline import sfx
from pipeline.render import chunk_times,_ts
SR=44100; rng=np.random.default_rng(11); seg=json.load(open('w/segs.json')); END=seg[-1]['end']; N=int(END*SR)
W=lambda i,k:seg[i]['words'][k]
v,sr=sf.read('w/voice.wav'); v=np.interp(np.arange(N)/SR,np.arange(len(v))/sr,v); v/=abs(v).max()
fx=np.zeros(N+SR*2)
def put(t,x,g=1):
    a=max(0,int(t*SR)); x=x[:len(fx)-a]; fx[a:a+len(x)]+=x*g
S=lambda n:sfx.make(n,rng)
def finish(CUT,CH,bar=4.0):
    """CUT: each narration line with | where the caption breaks; CH: (bass note, chord notes) per bar"""
    global fx
    # music: slow, soft electric-piano chords, no plucking, no beat (the first version was busy and annoyed the user)
    m=np.zeros(N+SR*8); 
    def soft(note,sec,g,at):
        t=np.arange(int(sec*SR))/SR; f=sfx._hz(note); e=np.minimum(1,t/.12)*np.exp(-t*.55)*np.clip((sec-t)/1.2,0,1)
        x=sum(np.sin(2*np.pi*f*(1+d)*t)+.18*np.sin(4*np.pi*f*(1+d)*t)*np.exp(-t*2) for d in(-.0009,.0009))*e*g; i=int(at*SR); m[i:i+len(x)]+=x
    for k in range(int(END//bar)+1):
        b,c=CH[k%4]; soft(b,5.2,.55,k*bar)
        for j,n in enumerate(c): soft(n,5.2,.26,k*bar+.05*j)
        soft(c[(k*3)%4]+12,3.5,.13,k*bar+2)
    m=m[:N]/abs(m).max(); fx=fx[:N]
    env=np.convolve(abs(v)>.02,np.ones(4410)/4410,'same'); m*=np.where(True,.15-.05*np.clip(env*1.5,0,1),0)
    out=v*.8+m+fx*.9; fade=int(.25*SR); out[-fade:]*=np.linspace(1,0,fade); out/=max(1,abs(out).max()/.98); sf.write('w/mix.wav',out,SR)
    L=["[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
    "Style: Cap,Inter,74,&H00FFFFFF,&H00FFFFFF,&H00181410,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,2,90,90,390,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"]
    for s,q in zip(seg,CUT):
        assert q.replace('|',' ')==s['text'],q
        c=q.split('|'); ws=[w-s['t0'] for w in s['words']]
        for x,(a,b) in zip(c,chunk_times(c,ws,s['dur'])):
            a=0 if s is seg[0] and x is c[0] else a; L.append(f"Dialogue: 0,{_ts(s['t0']+a)},{_ts(s['t0']+b)},Cap,,0,0,0,,{x}\n")
    open('w/cap.ass','w').write(''.join(L))
    if len(sys.argv)>2: subprocess.run(['ffmpeg','-y','-v','error','-i',sys.argv[1],'-i','w/mix.wav','-vf','ass=w/cap.ass','-af','loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000','-t',f'{END:.2f}','-c:v','libx264','-preset','slow','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-movflags','+faststart',sys.argv[2]],check=True)
