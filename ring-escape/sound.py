"""Soundtrack from the simulation events. Every bounce plays the next note of Grieg's 'In the Hall of the Mountain King' (1875, public domain).
The mix is written circularly, so reverb tails wrap from the end into the start of the loop.  usage: sound.py events.txt out.wav"""
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
SR=48000; L=open(sys.argv[1]).read().split('\n'); te,T=map(float,L[0].split()); ev=[tuple(map(float,l.split())) for l in L[1:] if l]; T=round(T*60)/60
n=int(round(T*SR)); dry=np.zeros((n,2)); wet=np.zeros((n,2)); g=np.random.default_rng(7)
def add(x,t,a=1,pan=0,send=.3):
    i=(int(t*SR)+np.arange(len(x)))%n; s=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*a*1.414; np.add.at(dry,i,s); np.add.at(wet,i,s*send)
hz=lambda m:440*2**((m-69)/12); tt=lambda d:np.arange(int(d*SR))/SR
def bp(x,a,b): return sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
def note(m,b=.5,d=1.5):
    t=tt(d); f=hz(m); x=np.sin(2*np.pi*f*t)*np.exp(-4.2*t)+.45*np.sin(2*np.pi*2*f*t)*np.exp(-6*t)+b*.38*np.sin(2*np.pi*3.93*f*t)*np.exp(-13*t)+b*.16*np.sin(2*np.pi*9.2*f*t)*np.exp(-30*t)+.35*np.sin(2*np.pi*f/2*t)*np.exp(-5*t)
    k=np.sin(2*np.pi*(70*t+14*(1-np.exp(-30*t))))*np.exp(-22*t); return (x*.8+k*.45)*np.minimum(1,t/.0015)*np.minimum(1,(d-t)/.05)
def shatter(s):
    d=1.1; t=tt(d); x=bp(g.standard_normal(len(t)),2500,11000)*np.exp(-9*t)*.5
    for _ in range(26): f=g.uniform(1800,8500); q=g.uniform(0,.22); u=np.maximum(t-q,0); x+=.10*np.sin(2*np.pi*f*u)*np.exp(-u*g.uniform(14,45))*(t>q)
    return x*s
def boom(f0,d,k=5): t=tt(d); return np.tanh(1.6*np.sin(2*np.pi*(f0*t+f0*1.6/18*(1-np.exp(-18*t))))*np.exp(-k*t))*np.minimum(1,t/.002)*np.minimum(1,(d-t)/.05)
A=[47,49,50,52,54,50,54, 53,49,53, 52,48,52, 47,49,50,52,54,50,54,59,57,54,50,54,57]
B=[54,56,58,59,61,58,61, 62,58,62, 61,58,61, 54,56,58,59,61,58,61, 62,58,62,61]
mel=[m+12 for m in A]+[m+12 for m in B]+[m+24 for m in A]+[m+24 for m in B]+[m+24 for m in A]*3
j=0; tl=[e[0] for e in ev if e[1]==1 and e[2]==14][0]
for t,ty,r,x,near in ev:
    if ty==0:
        add(note(mel[j],.4+.6*t/te),t,.40,np.clip(x/420,-.6,.6),.35); j+=1
        if r==15: add(boom(52,.5,9),t,.30,0,.1)
    elif r<15:
        add(shatter(1),t,.34,np.clip(x/420,-.6,.6),.5); add(boom(46,.8),t,.55,0,.12); root=[59,62,66,71,74,78][min(5,int(r)//3)]
        for i,m in enumerate((0,12)): add(note(root+m,1,1.2),t+.05*i,.13,0,.6)
for s in range(5):                                       # last five seconds: ticking clock
    t0=30-5+s
    if t0<te: x=tt(.12); add(np.sin(2*np.pi*(1500 if s<4 else 2000)*x)*np.exp(-45*x),t0,.22,0,.25)
t=tt(te-tl); u=t/t[-1]; r=bp(g.standard_normal(len(t)),300,3500)*u**3*.22+np.sin(2*np.pi*(110*t+110*np.cumsum(u**2)/SR))*u**2*.10; r*=np.minimum(1,(t[-1]-t)/.01); add(r,tl,.8,0,.25)
add(shatter(1.3),te,.6,0,.8); add(boom(38,2.2,2),te,.95,0,.3)
for i,m in enumerate([47,54,59,63,66,71,75,78,83]): add(note(m,1,2.6),te+.045*i,.24,(i%3-1)*.4,.8)
x=tt(1.25); w=bp(g.standard_normal(len(x)),500,6000)*(x/1.25)**2*np.minimum(1,(1.25-x)/.03); add(w,T-1.25,.16,0,.4)
t=np.arange(n)/SR; pad=sum(np.sin(2*np.pi*np.round(hz(m)*T*(1+k))/T*t+p)*a for m,a in((35,.05),(47,.035),(54,.02),(59,.012)) for k,p in((0,0),(.003,1.7)))*(.8+.2*np.sin(2*np.pi*4*t/T)); dry+=pad[:,None]
ir_t=tt(2.0); W=np.fft.rfft(wet,axis=0)
for c in range(2): ir=bp(g.standard_normal(len(ir_t)),250,7000)*np.exp(-3.6*ir_t); ir/=np.sqrt((ir**2).sum()); W[:,c]*=np.fft.rfft(ir,n)
m=dry+np.fft.irfft(W,n,axis=0)*.8; m*=1.0/np.percentile(np.abs(m),99.7); m=np.tanh(m*.95); m*=.93/np.abs(m).max()
wavfile.write(sys.argv[2],SR,(m*32767).astype('i2')); print('bounces',j,'len',T,'rms/s',np.round([np.sqrt((m[i*SR:(i+1)*SR]**2).mean()) for i in range(int(T))],2),'seam',np.abs(m[0]-m[-1]).max().round(3))
