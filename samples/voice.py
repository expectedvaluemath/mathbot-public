import sys,os,json,shutil,re
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
import numpy as np, soundfile as sf
from pipeline import tts
from kokoro_onnx import Kokoro
K=Kokoro('../../models/kokoro-v1.0.onnx','../../models/voices-v1.0.bin'); tts._kokoro_model=lambda:K
L=open("lines.txt").read().strip().split("\n")
t=0;out=[];A=[];SR=24000
for i,x in enumerate(L):
    w=tts._kokoro(x,f'w/{i}.wav','af_heart',1.15); a,sr=sf.read(f'w/{i}.wav'); assert sr==SR
    nz=np.where(abs(a)>.01)[0]; c=max(0,nz[0]-int(.04*sr)); e=min(len(a),nz[-1]+int(.12*sr)); a=a[c:e]; w=[max(0,q-c/sr) for q in w]
    pad=.22 if i<len(L)-1 else 1.3
    out.append(dict(text=x,t0=t,dur=len(a)/sr,end=t+len(a)/sr+pad,words=[t+q for q in w])); A+=[a,np.zeros(int(pad*sr))]; t=sum(map(len,A))/sr
sf.write('w/voice.wav',np.concatenate(A),SR); json.dump(out,open('w/segs.json','w'),indent=0)
for o in out: print(round(o['t0'],2),round(o['end'],2),[(a,round(b,2)) for a,b in zip(o['text'].split(),o['words'])])
