"""토성 항해 — 음악과 효과음을 전부 합성 (외부 샘플 없음). python3 audio.py out.wav"""
import sys,numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
SR=48000; D=60.0; N=int(SR*D); T=np.arange(N)/SR; R=np.random.default_rng(11); mix=np.zeros((N,2)); wet=np.zeros((N,2))
env=lambda ks:np.interp(T,[k[0] for k in ks],[k[1] for k in ks])
def filt(x,f,kind='low',o=2): return sosfilt(butter(o,f,kind,fs=SR,output='sos'),x,axis=0)
def noise(): return R.normal(size=(N,2))
def brown(f): x=filt(noise(),f,'low',1); return x/x.std()
def put(x,t,g=1.,pan=0.,rv=.3):
    i=int(t*SR); n=min(len(x),N-i)
    if n<=0:return
    s=np.stack([x[:n]*np.cos((pan+1)*np.pi/4),x[:n]*np.sin((pan+1)*np.pi/4)],1)*g; mix[i:i+n]+=s*(1-rv*.5); wet[i:i+n]+=s*rv
hz=lambda m:440*2**((m-69)/12)
# ── 배경: 선실 소음, 엔진, 대기 ──
mix+=brown(160)*(.018*env([(0,0),(1,.3),(3,1),(54,1),(54.5,0)]))[:,None]
hum=sum(np.sin(2*np.pi*f*T+p)*a for f,p,a in((58,0,1),(58.35,1,.8),(116.3,2,.35),(174.1,.5,.15))); mix+=(hum*.010*env([(0,0),(1.2,0),(3,1),(53.8,1),(55,0)]))[:,None]
eng=brown(95); el=env([(0,0),(8.8,.05),(10.5,.5),(12.3,1),(12.6,.25),(16,.08),(20,.12),(24,.25),(30,.10),(35,.15),(36.1,1.25),(37.6,.55),(41,.5),(46,.35),(46.6,.08),(49.6,.12),(51,.55),(53.3,.95),(53.85,.55),(54.3,.0),(60,0)]); mix+=eng*(el*.085)[:,None]
wind=filt(noise(),[260,1900],'band'); lfo=.65+.35*np.sin(2*np.pi*.23*T+np.sin(T*.9)); mix+=wind/wind.std()*(env([(0,0),(35.3,0),(36.1,.085),(37.6,.05),(41,.06),(42.5,.035),(45.8,.028),(46.4,0),(60,0)])*lfo)[:,None]
thr=filt(noise(),[700,5200],'band'); mix+=thr/thr.std()*env([(0,0),(50.6,0),(51.4,.012),(53.2,.034),(53.8,.03),(54.05,0),(60,0)])[:,None]
# 가속 상승음
m=(T>9.0)&(T<12.45); u=np.clip((T-9)/3.4,0,1); ph=2*np.pi*np.cumsum(60+240*u**2.2)/SR; ris=(np.sin(ph)+.5*np.sin(2.005*ph)+.3*np.sin(3.01*ph))*u**2*.045*m; mix+=ris[:,None]; wet+=ris[:,None]*.5
rn=filt(noise(),[900,7000],'band'); mix+=rn/rn.std()*(u**3*.05*m)[:,None]
def boom(t,g,f0=70,d=2.6,n=.35):
    k=int(SR*d); x=np.arange(k)/SR; s=np.sin(2*np.pi*(f0*.42*x+f0*.58*.16*(1-np.exp(-x/.16))))*np.exp(-x*2.1); q=filt(R.normal(size=k),150); s+=n*q/q.std()*np.exp(-x*3.2)*.6; put(s*np.minimum(x/.004,1),t,g,0,.45)
boom(12.4,.42); boom(36.0,.22,60)
def thunder(t,g,pan):
    k=int(SR*3.4); x=np.arange(k)/SR; q=filt(R.normal(size=k),220); c=filt(R.normal(size=k),[300,2600],'band'); roll=np.interp(x,[0,.05,.3,.6,.9,1.6,3.4],[0,1,.5,.85,.4,.25,0])*(.7+.3*np.sin(x*23+R.random()*6)); put(q/q.std()*roll+.35*c/c.std()*np.exp(-x*7)*np.minimum(x/.01,1),t,g,pan,.5)
for a,g,p in((41.9,.13,-.5),(43.35,.12,.6),(44.25,.17,-.3),(45.1,.10,.4)): thunder(a+.18,g,p)
# 얼음 알갱이가 선체를 두드리는 소리
for _ in range(95):
    t=R.triangular(23.2,27.5,30.3); k=int(SR*.16); x=np.arange(k)/SR; f=R.uniform(1900,6200); put((np.sin(2*np.pi*f*x)+.5*np.sin(2*np.pi*f*2.71*x))*np.exp(-x*R.uniform(45,110)),t,R.uniform(.004,.020),R.uniform(-.9,.9),.5)
for t in(7.1,8.3): # 암석 스침
    k=int(SR*1.6); x=np.linspace(-1,1,k); q=filt(R.normal(size=k),[90,500],'band'); put(q/q.std()*np.exp(-(x*3)**2),t-.8,.05,.5 if t<8 else -.5,.3)
# 계기음, 착지
def beep(t,f,g=.018,d=.09): k=int(SR*d); x=np.arange(k)/SR; put(np.sin(2*np.pi*f*x)*np.minimum(1,np.minimum(x,d-x)/.006),t,g,.1,.25)
for t,f in((.95,880),(1.08,1320),(5.5,990),(9.45,990),(13.7,1320),(13.82,1760),(20.3,990),(30.3,990),(36.6,990),(46.6,1320),(49.9,990),(54.0,1320),(54.14,990)): beep(t,f)
for i,t in enumerate(np.concatenate([np.arange(51.6,52.8,.4),np.arange(52.8,53.7,.2)])): beep(t,1480,.010,.05)
boom(53.75,.34,54,1.6,.6)
k=int(SR*2.4); x=np.arange(k)/SR; put(np.sin(2*np.pi*np.cumsum(190*np.exp(-x*1.3)+28)/SR)*np.exp(-x*1.5),53.9,.035,0,.3)
# 헬멧 속 숨소리
for i,t in enumerate((55.0,56.35,57.85,59.2)):
    for dt,d,lo,hi,g in((0,.62,700,3200,.020),(.72,.75,350,1900,.026)):
        k=int(SR*d); x=np.arange(k)/k; q=filt(R.normal(size=k),[lo,hi],'band'); put(q/q.std()*np.sin(np.pi*x)**1.6,t+dt,g*(.35 if i==3 else 1),0,.05)
# ── 음악: 느린 화음 + 종소리 동기 (자작) ──
def pad(notes,a,b,g,br=900,at=2.2,rl=2.6):
    k=int(SR*(b-a+rl)); x=np.arange(k)/SR; e=np.clip(x/at,0,1)**1.3*np.clip((b-a+rl-x)/rl,0,1)**1.3
    for ch in(0,1):
        s=np.zeros(k)
        for j,nn in enumerate(notes):
            for de in(-.06,.045): 
                f=hz(nn+de*(1+.3*ch)); p=R.random()*6.28; w=2*np.pi*f*x+p+.25*np.sin(2*np.pi*(.11+.03*j)*x+j)
                for h in range(1,9): 
                    if f*h<br*5: s+=np.sin(w*h)/h**1.15*np.exp(-f*h/br)*(1/len(notes)**.6)
        i=int(a*SR); n=min(k,N-i); v=(s*e*g)[:n]; mix[i:i+n,ch]+=v*.55; wet[i:i+n,ch]+=v*.6
def bell(t,nn,g=.05,pan=0.,d=3.5):
    k=int(SR*d); x=np.arange(k)/SR; f=hz(nn); s=np.sin(2*np.pi*f*x+1.2*np.exp(-x*5)*np.sin(2*np.pi*f*2*x))*np.exp(-x*1.7)+.25*np.sin(2*np.pi*f*3.01*x)*np.exp(-x*5); put(s*np.minimum(x/.004,1),t,g,pan,.75)
pad([38,50,57,60,64],.2,5,.030,700,2.5); pad([34,46,53,57,62],5,9.2,.030,800); pad([31,43,50,58,62],9.2,12.3,.036,1100,1.5,.5)
pad([38,50,57,62,66,69],12.5,16.3,.050,1500,1.0); pad([35,47,54,62,66,71],16.3,20,.046,1500,1.2)
pad([31,43,55,59,62,66],20,25,.040,1200); pad([33,45,57,61,64,71],25,30,.038,1200)
pad([38,45,50,57,65],30,35.6,.040,1000); pad([26,38,45,52],35.6,41.2,.052,600,1.); pad([25,37,44,49,52],41.2,46,.048,500)
pad([31,43,50,59,66],46.1,49.8,.040,1300,1.2); pad([33,45,52,61,64],49.8,53.6,.036,1100); pad([38,50,57,62,66,69],54.6,59.0,.042,1500,1.8,1.6)
for t,nn in((2.6,69),(3.3,74),(4.0,76),(5.6,72),(6.5,69),(7.7,65)): bell(t,nn,.030,R.uniform(-.5,.5))
for t,nn in((12.5,78),(13.6,76),(14.6,74),(15.4,69),(16.4,71),(17.3,74),(18.2,78),(19.0,81)): bell(t,nn,.042,R.uniform(-.4,.4))
ar=[67,71,74,78,79,78,74,71]
for i in range(22): bell(20.6+i*.42,(ar if i<11 else [69,73,76,81,83,81,76,73])[i%8]+(12 if i%5==4 else 0),.022,.6*np.sin(i*1.3))
for t,nn in((30.8,74),(32.0,77),(33.2,76),(34.4,69)): bell(t,nn,.030,R.uniform(-.4,.4))
for t,nn in((46.8,78),(47.9,74),(49.0,71),(50.6,73),(52.0,76),(55.2,69),(56.0,74),(56.9,78),(57.9,81),(58.8,86)): bell(t,nn,.036,R.uniform(-.4,.4))
# ── 잔향과 마스터 ──
k=int(SR*3.6); x=np.arange(k)/SR; ir=filt(R.normal(size=(k,2)),5200)*(np.exp(-x*1.9)*np.minimum(x/.02,1))[:,None]; ir/=np.sqrt((ir**2).sum(0)); w=np.stack([fftconvolve(wet[:,c],ir[:,c])[:N] for c in(0,1)],1)
y=mix+w*.75; y=filt(y,26,'high'); y*=env([(0,0),(.4,1),(58.9,1),(60,0)])[:,None]
g=.9/np.percentile(np.abs(y),99.95)*.72; y=np.tanh(y*g*1.1)/1.1; y*=.89/np.abs(y).max()
wavfile.write(sys.argv[1],SR,(y*32767).astype(np.int16)); e=np.sqrt((y.reshape(60,-1)**2).mean(1)); print('1초별 RMS(dB):',' '.join(f'{20*np.log10(v+1e-6):.0f}' for v in e))
