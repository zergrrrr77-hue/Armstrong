"""Sound design driven by the simulation: sound.py DATA out.wav seconds"""
import numpy as np,sys
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.ndimage import gaussian_filter1d as G
from scipy.io import wavfile
d,out,dur=sys.argv[1],sys.argv[2],float(sys.argv[3]); sr=48000; n=int(dur*sr); r=np.random.default_rng(7); t=np.arange(n)/sr
LAG=.35   # true lag at 600 m is ~1.8 s; shortened so picture and sound stay together
vol=np.fromfile(d+'/pphys.bin','f').reshape(-1,4)[:,3]; P=np.memmap(d+'/sim_pose.bin','f',mode='r').reshape(-1,len(vol),10)
ke=np.array([(vol*(p[:,7:10]**2).sum(1)*(p[:,2]>-20)).sum() for p in P]); ev=np.fromfile(d+'/sim_events.bin','f').reshape(-1,10)
def env(y,tm,s): y=np.interp(t-LAG,tm,y); y=G(y,s*sr/10) if s*sr<200 else np.interp(t,t[::100],G(y[::100],s*sr/100)); return y/y.max()
def hist(k,w): h,_=np.histogram(ev[ev[:,0]==k,1],bins=np.arange(0,dur+.05,.05),weights=w[ev[:,0]==k]); return h,np.arange(len(h))*.05+.025
def bp(x,lo,hi,o=2): return sosfilt(butter(o,[lo,hi],'band',fs=sr,output='sos'),x)
def noise(): return r.standard_normal((2,n))
e_ke=env(ke**.5,np.arange(len(ke))/24,.12); b,tb=hist(0,np.sqrt(ev[:,9])); s,ts=hist(1,np.sqrt(ev[:,9])); e_b=env(b,tb,.05)**.8; e_s=env(s,ts,.25)**.8
brown=np.cumsum(noise(),1); brown=bp(brown,22,95,2); brown/=brown.std()
wob=1+.45*np.interp(t,np.arange(0,dur+1,.09),r.standard_normal(len(np.arange(0,dur+1,.09))))
mix=.34*brown*e_ke*np.clip(wob,.2,2)
mid=bp(noise(),90,420); mix+=.20*mid/mid.std()*e_ke**1.3*np.clip(wob[::-1],.2,2)
# crunching and cracking: thousands of short grains whose rate follows the fracture log
gr=np.zeros((2,n+sr)); tm=ev[ev[:,0]==0]
for row in tm[r.permutation(len(tm))[:2600]]:
    for _ in range(3):
        i=int((row[1]+LAG+r.exponential(.12))*sr); L=int(sr*r.uniform(.006,.07)); f=r.uniform(180,2600)*(.5 if row[9]>8 else 1); k=np.arange(L)/sr
        g=r.standard_normal(L)*np.exp(-k*r.uniform(60,260)); g=g*.6+np.sin(2*np.pi*f*k)*np.exp(-k*180)*.5; a=min(row[9],40)**.45*r.uniform(.2,1); p=np.clip(.5+row[2]/500+r.normal(0,.1),.1,.9)
        if i+L<n: gr[0,i:i+L]+=g*a*(1-p); gr[1,i:i+L]+=g*a*p
gr=bp(gr[:,:n],120,5200); mix+=.16*gr/np.abs(gr).max()*4.5
sp=bp(noise(),380,7500,1); lo=bp(noise(),130,900,1); sw=np.clip(G(e_s,1),0,1); mix+=(.085*sp/sp.std()+.10*lo/lo.std())*sw*np.clip(1+.25*(wob-1),.5,1.5)
wash=bp(noise(),250,3500,1); mix+=.045*wash/wash.std()*np.clip((t-7)/4,0,1)**2*(1-.35*np.clip((t-12)/3,0,1))
# rifle-shot cracks as the fracture nucleates
def shot(at,a,pan,f0):
    k=np.arange(int(sr*.9))/sr; x=r.standard_normal(len(k))*np.exp(-k*48)+.9*np.sin(2*np.pi*(f0*np.exp(-k*9)+38)*k)*np.exp(-k*9)+.35*bp(r.standard_normal(len(k)),500,6000)*np.exp(-k*22)
    i=int(at*sr); L=min(len(k),n-i); mix[0,i:i+L]+=a*(1-pan)*x[:L]; mix[1,i:i+L]+=a*pan*x[:L]
for at,a,p,f in((.55,.34,.45,170),(.92,.20,.6,240),(1.18,.62,.48,120),(1.42,.40,.55,150),(1.95,.50,.40,110),(2.5,.45,.62,120),(3.15,.38,.35,130),(4.35,.75,.5,75)): shot(at,a,p,f)
k=np.arange(int(sr*4.2))/sr; ir=np.stack([r.standard_normal(len(k))*np.exp(-k*1.55) for _ in range(2)]); ir=bp(ir,60,2400,1); ir/=np.sqrt((ir**2).sum(1,keepdims=True))
for q,a in((.62,.5),(1.35,.35),(2.1,.22)): ir[:,int(q*sr)]+=a*.35
wet=np.stack([fftconvolve(mix[c],ir[c])[:n] for c in(0,1)]); mix=mix+.42*wet
wind=bp(noise(),110,900,1); wind/=wind.std(); mix+=.010*wind*(1+.4*np.sin(t*.9))
x=np.tanh(mix*1.35/np.percentile(np.abs(mix),99.7)*.9); x*=np.clip(t/.25,0,1)*np.clip((dur-t)/.9,0,1); x*=.93/np.abs(x).max()
wavfile.write(out,sr,(x.T*32767).astype('i2')); print('rms per s',[round(float(x[:,i*sr:(i+1)*sr].std()),3) for i in range(int(dur))])
