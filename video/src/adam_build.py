import json, numpy as np, soundfile as sf, librosa
B='/tmp/claude-0/s/503592556648/scratchpad'; SR=48000
lines=json.load(open(f'{B}/vo/lines.json'))
src={'L5':f'{B}/adam/v1/L5.wav'}
segs={}
for k,_ in lines:
    x,sr=sf.read(src.get(k,f'{B}/adam/{k}.wav'))
    y,_=librosa.effects.trim(x,top_db=40,frame_length=1024,hop_length=256)
    y=librosa.resample(y,orig_sr=sr,target_sr=SR)
    n=int(0.01*SR); y[:n]*=np.linspace(0,1,n); y[-n:]*=np.linspace(1,0,n)
    y=y/np.sqrt(np.mean(y**2))*0.1   # equal loudness per line
    segs[k]=y
gaps={'L1':0.15,'L2':0.15,'L3':0.35,'L4':0.18,'L5':0.18,'L6':0.18,'L7':0.18,'L8':0.35}
t=0; tl=[]
for k,txt in lines:
    t+=gaps[k]; d=len(segs[k])/SR; tl.append({'id':k,'text':txt,'start':round(t,3),'end':round(t+d,3)}); t+=d
print('voice ends',round(t,2)); [print(e['id'],e['start'],e['end']) for e in tl]
trk=np.zeros(int(30*SR))
for e in tl: a=int(e['start']*SR); y=segs[e['id']]; trk[a:a+len(y)]+=y
trk=trk/np.max(np.abs(trk))*0.95
sf.write(f'{B}/vo/voice.wav',trk,SR)
fps=30; hop=SR//fps; env=[float(np.sqrt(np.mean(trk[i*hop:(i+1)*hop]**2))) for i in range(30*fps)]
m=max(env); env=[round(min(1,e/m*1.6),3) for e in env]
json.dump({'lines':tl,'env':env},open(f'{B}/vo/timeline.json','w'),ensure_ascii=False)
open(f'{B}/anim/timeline.js','w').write('window.TL='+json.dumps({'lines':tl,'env':env},ensure_ascii=False)+';')
