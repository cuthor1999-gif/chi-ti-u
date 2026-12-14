import json, subprocess, soundfile as sf, sys
B='/tmp/claude-0/s/503592556648/scratchpad'
lines=json.load(open(f'{B}/vo/lines.json'))
over={'L4':'Bão xoáy được là nhờ lực Cô-ri-ô-lít, sinh ra do Trái Đất tự quay.'}
only=sys.argv[1:]
SP={'L1':1.05,'L2':1.05,'L8':1.0}
for k,t in lines:
    if only and k not in only: continue
    t=over.get(k,t)
    body=json.dumps({"model":"tts-1","voice":"vi-adam","input":t,"response_format":"wav","speed":SP.get(k,1.1)},ensure_ascii=False)
    r=subprocess.run(['curl','-sS','-m','180','-X','POST','https://voice.saydi.ai/api/v1/audio/speech','-H','Content-Type: application/json','--data-binary',body,'-o',f'{B}/adam/{k}.wav','-w','%{http_code}'],capture_output=True,text=True)
    try: x,sr=sf.read(f'{B}/adam/{k}.wav'); d=len(x)/sr
    except Exception: d=-1
    print(k,r.stdout,round(d,2),r.stderr[:200],flush=True)
