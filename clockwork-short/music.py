"""15초 순환 음악과 효과음.  python3 music.py out.wav"""
import numpy as np,sys
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
SR=48000;D=15;N=SR*D;rng=np.random.default_rng(3);dry=np.zeros((2,N*2));wet=np.zeros((2,N*2))
def add(x,t,g=1,pan=0,w=.35):
    i=int((t%D)*SR);x=x[:2*N-i]
    for c,p in((0,np.cos((pan+1)*np.pi/4)),(1,np.sin((pan+1)*np.pi/4))):dry[c,i:i+len(x)]+=x*g*p*1.2;wet[c,i:i+len(x)]+=x*g*p*w
T=lambda d:np.arange(int(d*SR))/SR
def filt(x,k,f):return sosfilt(butter(2,f,k,fs=SR,output='sos'),x)
hz=lambda m:440*2**((m-69)/12)
def bell(m,d=3.2):
    t=T(d);f=hz(m);x=0
    for r,a,q in((1,1,1),(2.0,.55,1.6),(3.01,.28,2.4),(4.17,.2,3.6),(5.43,.13,5),(6.8,.08,7)):x=x+a*np.sin(2*np.pi*f*r*t+r)*np.exp(-t*q*1.5)
    return x*np.minimum(1,t/.002)*.3
def tick(f,d=.09):
    t=T(d);return (np.sin(2*np.pi*f*t)*np.exp(-t*90)+.6*np.sin(2*np.pi*f*2.71*t)*np.exp(-t*140)+.7*filt(rng.normal(size=len(t)),'high',3000)*np.exp(-t*260))*.5
def thud(d=2.2,f=42):
    t=T(d);return np.sin(2*np.pi*(f*t+38*(1-np.exp(-t*22))/22*2))*np.exp(-t*2.1)+.35*filt(rng.normal(size=len(t)),'low',500)*np.exp(-t*14)
def clunk():
    t=T(.5);return sum(a*np.sin(2*np.pi*f*t)*np.exp(-t*q) for f,a,q in((118,1,14),(243,.6,20),(611,.35,30),(1390,.25,42),(2870,.15,60)))*.6+.4*filt(rng.normal(size=len(t)),'band',(300,3500))*np.exp(-t*50)
def air(d,up=True,lo=300,hi=5000):
    n=int(d*SR);x=rng.normal(size=n);k=np.linspace(0,1,n);y=filt(x,'band',(lo,hi));return y*(k**2.6 if up else (1-k)**2.2)*.5
def pad(notes,d,g=1):
    t=T(d);x=0
    for m in notes:
        for q in(-.06,.0,.07):x=x+sum(np.sin(2*np.pi*hz(m+q)*h*t+h*q*40)/h**1.7 for h in range(1,7))
    e=np.minimum(1,t/(.35*d))*np.minimum(1,(d-t)/(.45*d));return x*e*g/len(notes)/3
B=.625
for i in range(0,8):add(tick(1500 if i%2 else 2100),i*B,.75,(-.25,.25)[i%2],.5)          # 똑딱
for i in range(1,4):add(clunk(),i*B,.38,0,.45)
for i in range(4):add(thud(1.0,46),i*B*2,.20)
t=2.5;gp=.156
while t<5:add(tick(rng.uniform(2300,4200),.05),t,.22+.10*(t-2.5),rng.uniform(-.7,.7),.3);t+=gp;gp=max(.045,gp*.965)  # 톱니 가속
add(air(2.4),2.6,.55,0,.4)
add(pad([38,50,57],5.6),0,.30);add(pad([38,50,53,57,65],2.6),2.5,.35)
add(thud(3.4,36),5.0,1.0,0,.4);add(clunk(),5.0,.8,0,.6);add(air(1.8,False),5.0,.30,0,.7)                        # 개화
for m,p in((74,-.4),(81,.4),(86,0)):add(bell(m,5),5.0,.42,p,1.)
ch=[(5.0,[38,50,57,62,65,69]),(6.875,[34,46,53,58,62,65]),(8.75,[41,53,57,60,65,72]),(10.625,[36,48,55,60,64,67])]
mel=[74,77,81,86,84,81,  82,77,74,82,86,89,  84,81,77,84,89,93,  91,88,84,79,84,88]
for k,(t0,c) in enumerate(ch):
    add(pad(c,3.3),t0-.1,.62,0,.5);add(np.sin(2*np.pi*hz(c[0])*T(1.9))*np.sin(np.pi*T(1.9)/1.9)**.5,t0,.30,0,.1);add(thud(1.6,40),t0,.55 if k!=2 else 1.,0,.35)
    for j in range(6):add(bell(mel[k*6+j],3),t0+j*B/2,.34,(-.5,.5)[j%2]*.8,.9)
    for j in range(12):add(tick(2600+400*(j%3)),t0+j*B/4,.09,(-.6,.6)[j%2],.3)
for i in range(70):add(bell(rng.choice([86,89,93,96,98,101]),1.2),5.3+rng.beta(1.2,2.2)*6.5,rng.uniform(.015,.05),rng.uniform(-.9,.9),1.)
add(air(1.3),7.5,.45,0,.4);add(air(1.3),11.3,.5,0,.4)
add(thud(2,38),12.5,.55);add(pad([38,45,50,57,62],3.4),12.4,.6,0,.5)
for i in range(24):add(tick(rng.uniform(1700,3300),.06),12.75+i*.055,.30*(1-i/40),(-.5,.5)[i%2],.3)                 # 꽃잎이 접힘
for t0 in(13.70,13.96,14.22):add(clunk(),t0,.6,0,.5);add(thud(.8,48),t0,.35)
add(bell(62,3),14.22,.35,0,1.);add(tick(1500),14.375,.5,.2,.5)
n=int(2.8*SR);k=np.arange(n)/SR;ir=np.stack([filt(rng.normal(size=n),'low',6500)*np.exp(-k*2.5)*np.minimum(1,k/.012) for _ in 'LR']);ir/=np.sqrt((ir**2).sum(1,keepdims=True))
x=dry+.75*np.stack([fftconvolve(wet[c],ir[c])[:2*N] for c in(0,1)]);x=x[:,:N]+x[:,N:]
x=np.stack([filt(c,'high',26) for c in np.tile(x,2)])[:,N:]
x/=np.percentile(abs(x),99.7);x=np.tanh(x*.95);x*=.86/abs(x).max();wavfile.write(sys.argv[1],SR,(x.T*32767).astype('i2'))
