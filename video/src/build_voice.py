import io, wave, json, numpy as np, soundfile as sf, pyworld as pw, librosa
from piper import PiperVoice
from piper.config import SynthesisConfig
S='/tmp/claude-0/s/503592556648/scratchpad'; V=S+'/vo'
v=PiperVoice.load(f'{S}/models/vits-piper-vi_VN-vais1000-medium/vi_VN-vais1000-medium.onnx')
lines=json.load(open(f'{V}/lines.json'))
LS={'L8':1.06,'L1':1.0,'L2':1.0}
def warp(env,a):
    n=env.shape[1]; i=np.arange(n); src=np.clip(i/a,0,n-1)
    return np.array([np.interp(src,i,r) for r in env])
def male(x,sr):
    f0,t=pw.harvest(x,sr,f0_floor=80,f0_ceil=500,frame_period=5.0)
    sp=pw.cheaptrick(x,f0,t,sr); ap=pw.d4c(x,f0,t,sr)
    return pw.synthesize(f0*0.52,warp(sp,0.84),warp(ap,0.84),sr,frame_period=5.0)
SR=48000; segs={}
for k,t in lines:
    buf=io.BytesIO()
    with wave.open(buf,'wb') as w: v.synthesize_wav(t,w,syn_config=SynthesisConfig(length_scale=LS.get(k,0.96),noise_scale=0.6,noise_w_scale=0.7))
    buf.seek(0); x,sr=sf.read(buf)
    y=librosa.resample(male(x.astype(np.float64),sr),orig_sr=sr,target_sr=SR)
    y,_=librosa.effects.trim(y,top_db=38,frame_length=1024,hop_length=256)
    y=y/np.max(np.abs(y))*0.95
    segs[k]=y
gaps={'L1':0.25,'L2':0.22,'L3':0.5,'L4':0.28,'L5':0.25,'L6':0.25,'L7':0.25,'L8':0.55}
t=0.0; tl=[]
for k,txt in lines:
    t+=gaps[k]; d=len(segs[k])/SR; tl.append({'id':k,'text':txt,'start':round(t,3),'end':round(t+d,3)}); t+=d
print('voice ends at',round(t,2))
for e in tl: print(e['id'],e['start'],e['end'])
tot=30.0; trk=np.zeros(int(tot*SR))
for e in tl:
    a=int(e['start']*SR); y=segs[e['id']]; trk[a:a+len(y)]+=y
sf.write(f'{V}/voice.wav',trk,SR)
# per-frame envelope at 30fps
fps=30; hop=SR//fps; env=[float(np.sqrt(np.mean(trk[i*hop:(i+1)*hop]**2))) for i in range(int(tot*fps))]
m=max(env); env=[round(min(1,e/m*1.6),3) for e in env]
json.dump({'lines':tl,'env':env},open(f'{V}/timeline.json','w'),ensure_ascii=False)
