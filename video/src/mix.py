import json, numpy as np, soundfile as sf, librosa
from scipy.signal import butter, sosfilt
SR=48000; DUR=30.0; N=int(SR*DUR)
B='/tmp/claude-0/s/503592556648/scratchpad'
tl=json.load(open(f'{B}/vo/timeline.json')); L={l['id']:l for l in tl['lines']}
S=lambda k:L[k]['start']; E=lambda k:L[k]['end']; at=lambda k,f:S(k)+(E(k)-S(k))*f
T1=S('L3')-0.45; T2=S('L8')-0.5
voice,_=sf.read(f'{B}/vo/voice.wav'); voice=np.pad(voice,(0,max(0,N-len(voice))))[:N]
rng=np.random.default_rng(1)
def place(buf,x,t0,g=1.0):
    a=int(t0*SR)
    if a>=N: return
    b=min(N,a+len(x)); buf[a:b]+=g*x[:b-a]
def tt(d): return np.arange(int(d*SR))/SR
def mtof(m): return 440*2**((m-69)/12)
# ---------------- music
mus=np.zeros(N); drums=np.zeros(N); pad=np.zeros(N)
bpm=100; beat=60/bpm; bar=4*beat
chords=[[48,52,55,60,64],[45,52,57,60,64],[41,53,57,60,65],[43,55,59,62,67]]  # C Am F G
def pluck(f,d=0.55,amp=1.0):
    t=tt(d); y=np.zeros_like(t)
    for k in range(1,7): y+=np.sin(2*np.pi*f*k*t)/k**1.6*np.exp(-t*(5+4*k))
    att=np.minimum(1,t/0.004); return amp*y*att
def bass(f,d):
    t=tt(d); y=np.sin(2*np.pi*f*t)+0.3*np.sin(4*np.pi*f*t); return y*np.minimum(1,t/0.01)*np.exp(-t*3)
pat=[0,2,1,3,2,4,3,2]
nb=int(DUR/bar)+1
for b in range(nb):
    ch=chords[b%4]; t0=b*bar
    for i,ix in enumerate(pat): place(mus,pluck(mtof(ch[ix]+12)),t0+i*beat/2,0.22 if i%2==0 else 0.15)
    place(mus,bass(mtof(ch[0]-12),beat*1.8),t0,0.35); place(mus,bass(mtof(ch[0]-12),beat*1.8),t0+2*beat,0.28)
    # pad chord
    t=tt(bar+0.4); y=sum(np.sin(2*np.pi*mtof(m)*t*(1+0.002*np.sin(2*np.pi*0.3*t)))+0.5*np.sin(2*np.pi*mtof(m)*2.003*t) for m in ch[1:4])
    env=np.minimum(1,t/0.5)*np.minimum(1,(bar+0.4-t)/0.4); place(pad,y*env/3,t0,0.18)
    for i in range(8):  # drums
        tk=t0+i*beat/2
        if i in (0,4): x=tt(0.18); place(drums,np.sin(2*np.pi*(55+90*np.exp(-x*30))*x)*np.exp(-x*18),tk,0.55)
        if i in (2,6): n=rng.standard_normal(int(0.12*SR)); n=sosfilt(butter(2,[1500,6000],'bandpass',fs=SR,output='sos'),n); place(drums,n*np.exp(-tt(0.12)*30),tk,0.25)
        n=rng.standard_normal(int(0.05*SR)); n=sosfilt(butter(2,7000,'highpass',fs=SR,output='sos'),n); place(drums,n*np.exp(-tt(0.05)*80),tk+beat/4,0.10)
tm=np.arange(N)/SR
space=np.clip((tm-T1)/0.6,0,1)*np.clip((T2+0.6-tm)/0.6,0,1)   # 1 inside space scenes
music=mus*1.0+drums*(1-space*0.85)+pad*(0.4+space*0.8)
# duck under voice
venv=np.abs(voice); k=int(0.15*SR); venv=np.convolve(venv,np.ones(k)/k,'same'); duck=1-0.45*np.clip(venv/0.08,0,1)
music*=duck*0.32
fade=np.clip((DUR-tm)/0.35,0,1)*np.clip(tm/0.08,0,1); music*=fade
# ---------------- sfx
sfx=np.zeros(N)
def pop(): t=tt(0.09); return np.sin(2*np.pi*np.cumsum(900*np.exp(-t*30)+260)/SR)*np.exp(-t*35)
def whoosh(d=0.7,up=True):
    n=rng.standard_normal(int(d*SR)); Sx=librosa.stft(n,n_fft=1024,hop_length=256); fr=librosa.fft_frequencies(sr=SR,n_fft=1024)
    T=Sx.shape[1]
    for j in range(T):
        p=j/(T-1); c=300*(10**(1.3*(p if up else 1-p))); Sx[:,j]*=np.exp(-((np.log(fr+1)-np.log(c))**2)/0.5)
    y=librosa.istft(Sx,hop_length=256,length=len(n)); t=tt(d); y*=np.sin(np.pi*t/d)**2; return y/np.max(np.abs(y))
def boing(): t=tt(0.55); f=230+110*np.sin(2*np.pi*16*t)*np.exp(-t*5); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*6)
def ding(): t=tt(1.2); return sum(a*np.sin(2*np.pi*1320*r*t)*np.exp(-t*dk) for r,a,dk in [(1,1,4),(2.76,0.4,7),(5.4,0.2,10)])*np.minimum(1,t/0.003)
def fizzle(d=0.8):
    n=rng.standard_normal(int(d*SR)); t=tt(d); y=sosfilt(butter(2,2500,'lowpass',fs=SR,output='sos'),n)*np.exp(-t*3.5)
    cr=(rng.random(len(t))<0.0015)*rng.standard_normal(len(t))*3; return (y+cr*np.exp(-t*3))*0.6
def stamp(): t=tt(0.4); y=np.sin(2*np.pi*(60+80*np.exp(-t*25))*t)*np.exp(-t*9); n=rng.standard_normal(len(t))*np.exp(-t*60)*0.6; return y+n
def womp(f0,f1,d):
    t=tt(d); f=np.linspace(f0,f1,len(t))*(1+0.012*np.sin(2*np.pi*6*t)); ph=np.cumsum(f)/SR
    y=2*(ph%1)-1; y=sosfilt(butter(2,1200,'lowpass',fs=SR,output='sos'),y); env=np.minimum(1,t/0.03)*np.minimum(1,(d-t)/0.08); return y*env
place(sfx,pop(),S('L1')+0.05,0.35); place(sfx,pop(),S('L2')+0.02,0.35); place(sfx,pop(),S('L8'),0.35); place(sfx,pop(),E('L8')+0.25,0.25)
place(sfx,whoosh(0.7,True),T1-0.05,0.32); place(sfx,whoosh(0.7,False),T2-0.05,0.32)
place(sfx,boing(),at('L3',0.5),0.35); place(sfx,ding(),at('L3',0.8),0.12)
place(sfx,fizzle(),at('L7',0.03),0.35); place(sfx,stamp(),at('L7',0.74),0.6)
w0=E('L8')+0.1; place(sfx,womp(220,214,0.25),w0,0.22); place(sfx,womp(208,190,0.55),w0+0.28,0.22)
sfx*=fade
mix=voice*1.0+music+sfx
mix=mix/np.max(np.abs(mix))*0.9
sf.write(f'{B}/audio/mix.wav',np.stack([mix,mix],1),SR,subtype='PCM_24')
print('ok', 'womp ends', round(w0+0.28+0.55,2))
