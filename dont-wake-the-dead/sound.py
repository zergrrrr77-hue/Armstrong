"""Original 118 BPM horror-funk score + effects, driven by the simulation events. Mixed circularly so the loop is seamless.
usage: sound.py events.txt full.wav sfx.wav"""
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,lfilter
SR=48000; L=open(sys.argv[1]).read().split('\n'); TT,B=map(float,L[0].split()); ev=[tuple(map(float,l.split())) for l in L[1:] if l]; n=int(round(TT*SR)); g=np.random.default_rng(3)
class Bus:
    def __init__(s): s.d=np.zeros((n,2)); s.w=np.zeros((n,2))
    def add(s,x,t,a=1,pan=0,send=.2):
        i=(int(round(t*SR))+np.arange(len(x)))%n; y=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*a*1.414; np.add.at(s.d,i,y); np.add.at(s.w,i,y*send)
mus,fx=Bus(),Bus(); hz=lambda m:440*2**((m-69)/12); tt=lambda d:np.arange(int(d*SR))/SR; ed=lambda t,a=.003,r=.03:np.minimum(1,t/a)*np.minimum(1,np.maximum(0,t[-1]-t)/r)
flt=lambda x,f,k='low',o=2:sosfilt(butter(o,f,k,fs=SR,output='sos'),x); nz=lambda t:g.standard_normal(len(t)); saw=lambda f,t,p=0:2*((f*t+p)%1)-1
# drums
def kick(): t=tt(.32); return np.tanh(1.8*np.sin(2*np.pi*(48*t+5.2*(1-np.exp(-38*t))))*np.exp(-9*t))*ed(t,.001)+.25*flt(nz(t),3000,'high')*np.exp(-350*t)
def snare(): t=tt(.30); return .5*np.sin(2*np.pi*(185*t+2*(1-np.exp(-50*t))))*np.exp(-20*t)+.75*flt(nz(t),[900,9000],'band')*np.exp(-15*t)*ed(t,.001)
def hat(o=0): t=tt(.22 if o else .06); return flt(nz(t),7500,'high')*np.exp(-(14 if o else 70)*t)*.6
def clap(): t=tt(.22); e=sum(np.exp(-220*np.maximum(t-d,0))*(t>=d) for d in(0,.010,.021))+.8*np.exp(-24*np.maximum(t-.03,0))*(t>=.03); return flt(nz(t),[800,3800],'band')*e*.7
def crash(): t=tt(2.2); return flt(nz(t),4500,'high')*np.exp(-2.4*t)*ed(t,.002,.2)*.5
def bass(m,d): t=tt(d); f=hz(m); x=.6*saw(f,t)+.4*np.sign(np.sin(2*np.pi*f*t))+.6*np.sin(2*np.pi*f*t); y=flt(x,min(2600,f*9))*np.exp(-16*t)+flt(x,f*2.6)*.85; return np.tanh(y*1.1)*ed(t,.004,.02)*np.exp(-1.5*t)
def stab(ch,d=.20,c=2600): t=tt(d); x=sum(saw(hz(m)*(1+e),t,g.random()) for m in ch for e in(-.004,0,.005)); return flt(x,c)*ed(t,.004,.05)*np.exp(-6*t)/len(ch)*.5
def organ(ch,d): t=tt(d); v=1+.012*np.sin(2*np.pi*6.2*t); x=sum(np.sin(2*np.pi*hz(m)*h*t+.4*np.sin(2*np.pi*6.2*t))*a for m in ch for h,a in((.5,.5),(1,1),(2,.55),(3,.3),(4,.2),(8,.08))); return x*v*ed(t,.02,.12)/len(ch)*.3
def choir(ch,d):
    t=tt(d); x=sum(saw(hz(m)*(1+.003*np.sin(2*np.pi*(4.6+.3*k)*t+k)),0*t,np.cumsum(hz(m)*(1+.004*np.sin(2*np.pi*(4.6+.3*k)*t+k)))/SR) for k,m in enumerate(ch)); return sum(flt(x,[f*.88,f*1.12],'band')*a for f,a in((620,1),(1080,.6),(2600,.25)))*ed(t,.25,.4)/len(ch)*1.5
CH=[[53,56,60,63,67],[53,56,60,63,67],[49,53,56,60,63],[48,52,58,61,68]]; RT=[29,29,25,24]
def lead(notes,t0,a):                                     # theremin: one gliding voice
    d=sum(q for _,q in notes)*B; t=tt(d); f=np.zeros(len(t)); p=0
    for m,q in notes: e=int(p+q*B*SR); f[int(p):e]=hz(m); p=e
    f[int(p):]=hz(notes[-1][0]); k=np.exp(-1/(SR*.045)); f=lfilter([1-k],[1,-k],f,zi=[k*f[0]])[0]; f*=1+.013*np.sin(2*np.pi*5.8*t)*np.minimum(1,t*2); ph=2*np.pi*np.cumsum(f)/SR; mus.add((np.sin(ph)+.25*np.sin(2*ph)+.08*np.sin(3*ph))*ed(t,.08,.25),t0,a,.1,.7)
for b in range(16):
    t0=b*4*B; c=b%4; full=b<12; ch,rt=CH[c],RT[c]; out=b in(12,13)
    if not out:
        for s in((0,7,10) if b%2 else (0,6,10)): mus.add(kick(),t0+s*B/4,.62)
        for s in(4,12): mus.add(snare(),t0+s*B/4,.42,0,.25); mus.add(clap(),t0+s*B/4,.10+.035*min(b,11),.25*(-1)**b,.35)
        for s in range(0,16,2 if b<4 else 1): mus.add(hat(s==14),t0+s*B/4+(.012 if s%2 else 0),(.16 if s%4==2 else .09)*(1 if s%2==0 else .55),.35)
        for s,iv,d in((0,0,.8),(3,0,.7),(4,12,.6),(7,7,.7),(8,0,.9),(11,8,.7),(12,7,.8),(14,12 if c<3 else 4,.8)): mus.add(bass(rt+12+iv,d*B/2),t0+s*B/4,.50,0,.04)
        for s in((2,5,13) if b<6 else (2,5,9,13)): mus.add(stab([m+(12 if m<55 else 0) for m in ch]),t0+s*B/4,.55,-.35,.3)
        if b>=2: mus.add(choir(ch[1:],4*B),t0,.05+.012*min(b,11),0,.6)
        mus.add(organ(ch[:4],3.8*B),t0,.10+.006*b,.2,.3)
lead([(72,3),(75,1),(73,2),(72,2),(68,3),(72,1),(70,2),(67,2)],16*B,.15); lead([(80,3),(79,1),(77,2),(75,2),(77,3),(73,1),(76,2),(79,2)],32*B,.16)
for s in range(8): mus.add(snare(),(46+s*.25)*B,.10+.05*s,0,.2)                       # fill into the escape
mus.add(choir([61,65,68,73,77],3.9*B),48*B,.42,0,.8); mus.add(organ([49,56,61,65],3.8*B),48*B,.22,0,.4)
for i,m in enumerate([61,65,68,73,77,80,85,89]): t=tt(1.2); mus.add(np.sin(2*np.pi*hz(m)*t)*np.exp(-5*t)*ed(t),48*B+i*B/4,.13,(i%3-1)*.5,.8)
t=tt(2*B); u=t/t[-1]; mus.add(sum(saw(hz(m)*2**(u*.5),0*t,np.cumsum(hz(m)*2**(u*.5))/SR) for m in(41,47,53,59))*u**2*.12*ed(t,.01,.004),52*B,.8,0,.4)   # riser under the hand
mus.add(stab([41,47,53,59,65,71],1.6,5000),54*B,1.2,0,.6); mus.add(crash(),0,.35,.2,.3); mus.add(crash(),56*B,.4,-.2,.3)
# effects
def bone(m,a=1): t=tt(.7); f=hz(m); return (np.sin(2*np.pi*f*t)*np.exp(-11*t)+.5*np.sin(2*np.pi*f*3.01*t)*np.exp(-22*t)+.25*np.sin(2*np.pi*f*6.1*t)*np.exp(-45*t)+.4*np.sin(2*np.pi*(90*t+3*(1-np.exp(-40*t))))*np.exp(-24*t)+.2*nz(t)*np.exp(-260*t))*ed(t,.001)
def shatter(): t=tt(1.0); x=flt(nz(t),[2500,11000],'band')*np.exp(-10*t)*.5; return x+sum(.1*np.sin(2*np.pi*f*np.maximum(t-q,0))*np.exp(-np.maximum(t-q,0)*k)*(t>q) for f,q,k in zip(g.uniform(1800,8000,24),g.uniform(0,.2,24),g.uniform(14,45,24)))
def boom(f0,d,k): t=tt(d); return np.tanh(1.7*np.sin(2*np.pi*(f0*t+f0*.09*(1-np.exp(-18*t))))*np.exp(-k*t))*ed(t,.002)
def groan(f0,d,s): t=tt(d); f=f0*(1+.18*np.sin(np.pi*t/d)+.03*np.sin(2*np.pi*(5+s)*t))*(1+.02*flt(nz(t),30)); x=saw(0,t,np.cumsum(f)/SR)+.3*nz(t); v=.5+.5*np.sin(np.pi*t/d); return (flt(x,[380,720],'band')*v+.6*flt(x,[850,1300],'band')*(1-.5*v)+.15*flt(x,[2300,2900],'band'))*np.sin(np.pi*t/d)**.6*(.7+.3*np.sign(np.sin(2*np.pi*27*t)))*1.6
def thunder(): t=tt(2.6); return (flt(nz(t),160)*3.2*np.exp(-1.7*t)*(.6+.4*flt(nz(t),6)*20).clip(0,1.5)+flt(nz(t),[300,3000],'band')*np.exp(-12*t)*.5)*ed(t,.004,.4)
SC=[65,68,72,75,77,80,84,80,77,75,72,68]; j=0
for t0,ty,rg,x,sp in ev:
    pan=np.clip(x/450,-.6,.6)
    root=[0,0,-4,-5][int(t0/(4*B)+1e-6)%4]
    fx.add(bone([m for m in SC][j%12]+(root if root!=-5 else (-1 if SC[j%12]%12==5 else 0))),t0,.36,pan,.3); j+=1
    if ty:
        r=int(rg); fx.add(shatter(),t0,.30,pan,.4); fx.add(boom(47,.7,6),t0,.5,0,.1)
        if r<11: fx.add(groan(78+19*((r*5)%4),1.1,r),t0+.12,.42,[0,-.5,.5,-.2,.2,-.7,.7,-.4,.4,-.1,.3][r],.4)
        if r%4==3: fx.add(thunder(),t0,.5,0,.4)
t=tt(2.0); f=330+260*np.sin(np.pi*np.minimum(1,t/1.5)**.7)-120*np.maximum(0,t-1.4); ph=2*np.pi*np.cumsum(f)/SR; fx.add((np.sin(ph)+.3*np.sin(2*ph))*np.sin(np.pi*t/2)**.8,.25,.09,.5,1.0)   # wolf
t=tt(1.9*B); fx.add(flt(nz(t),140)*5*(t/t[-1])**.5*ed(t,.05,.02),52*B,.55,0,.2); fx.add(boom(36,1.2,3),52*B,.8,0,.2); fx.add(groan(48,1.9*B,0),52*B,.8,0,.5)
t=tt(.35); fx.add(flt(nz(t),[250,1600],'band')*np.exp(-16*t)*1.2,54*B,.7,0,.2); fx.add(boom(42,1.4,3.4),54*B,.95,0,.2)
t=tt(1.2*B); fx.add(flt(nz(t),[200,1400],'band')*np.sin(np.pi*t/t[-1])*.8,54.6*B,.45,0,.3); fx.add(boom(34,1.6,3),56*B,.95,0,.3)
t=tt(.75); f=78-26*t/.75+9*flt(nz(t),25)*8; x=saw(0,t,np.cumsum(f)/SR); fx.add((flt(x,[260,620],'band')+.5*flt(x,[800,1200],'band'))*(.45+.55*np.sign(np.sin(2*np.pi*np.cumsum(23+8*t)/SR)))*ed(t,.03,.25)*2.2,58*B,.60,0,.3)   # burp
t=tt(.25); fx.add(np.sin(2*np.pi*(160*t+900*t*t))*np.exp(-9*t)*ed(t),62.5*B,.5,.1,.3); t=tt(TT-62.5*B); fx.add(flt(nz(t),[600,5000],'band')*(t/t[-1])**2*ed(t,.01,.01),62.5*B,.22,0,.4)
t=np.arange(n)/SR; fx.d+=(flt(np.concatenate([w:=g.standard_normal(n),w]),[180,520],'band')[n:]*.035*(1+.5*np.sin(2*np.pi*3*t/TT)))[:,None]   # wind
it=tt(1.9); ir=[(lambda x:x/np.sqrt((x**2).sum()))(flt(nz(it),[220,6500],'band')*np.exp(-3.4*it)) for _ in(0,1)]
def master(bs,gain):
    d=sum(b.d for b in bs); w=np.fft.rfft(sum(b.w for b in bs),axis=0)
    for c in(0,1): w[:,c]*=np.fft.rfft(ir[c],n)
    m=d+np.fft.irfft(w,n,axis=0)*.75; m*=gain/np.percentile(np.abs(m),99.5); m=np.tanh(m); return m*.92/np.abs(m).max()
a=master([mus,fx],1.0); b=master([fx],.75); wavfile.write(sys.argv[2],SR,(a*32767).astype('i2')); wavfile.write(sys.argv[3],SR,(b*32767).astype('i2'))
q=int(4*B*SR); print('per-bar rms full',[round(float(np.sqrt((a[i*q:(i+1)*q]**2).mean())),2) for i in range(16)]); r=lambda b:round(float(np.sqrt((b.d**2).mean())),3); print('stems music',r(mus),'fx',r(fx),'nan',np.isnan(a).any())
