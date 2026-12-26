"""20.4초 무한 반복용 트레일러 사운드. 100BPM(1박 0.6초), 전부 합성.  사용: python3 music.py <출력.wav>"""
import sys,numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
R=48000;D=20.4;N=int(R*D);M=3*N;rng=np.random.default_rng(7);dry=np.zeros((2,M));wet=np.zeros((2,M))
hz=lambda m:440*2**((m-69)/12)
def filt(x,f,k='low',o=2):return sosfilt(butter(o,np.array(f)/(R/2),k,output='sos'),x)
def put(x,t,g=1,pan=0,send=.3):  # 두 번 배치해 잔향이 다음 반복으로 이어진다
    a=(pan+1)*np.pi/4
    for l in(0,1):
        i=int((t+l*D)*R);y=x
        if i<0:y=x[-i:];i=0
        for c,gg in((0,np.cos(a)),(1,np.sin(a))):dry[c,i:i+len(y)]+=y*g*gg*1.3;wet[c,i:i+len(y)]+=y*g*gg*send
def lin(d):n=int(d*R);return n,np.arange(n)/R,np.linspace(0,1,n)
def braam(m,t,d=2.2,g=1,up=0):
    n,tt,u=lin(d);f0=hz(m)*2**(up*u/12);x=np.zeros((2,n))
    for k,(o,a) in enumerate([(0,1),(0,1),(12,.8),(12,.8),(19,.45),(24,.4),(-12,.9)]):
        for c in(0,1):
            ph=np.cumsum(f0*2**(o/12)*2**(rng.normal()*7/1200)*(1+.003*np.sin(2*np.pi*4.5*tt+k)))/R+rng.random();x[c]+=a*(2*(ph%1)-1)
    e=np.minimum(1,tt/.035)*np.exp(-tt*1.15)*np.clip((d-tt)/.25,0,1)
    for c in(0,1):
        lo=filt(x[c],420);hi=filt(x[c],2600)-lo;y=np.tanh((lo+hi*np.exp(-tt*2.6)*1.25)*.62)
        put(y*e,t,.40*g,-.6+1.2*c,.5)
def hit(t,g=1,f0=130,f1=33,d=3.2,dec=1.5):
    n,tt,u=lin(d);f=f1+(f0-f1)*np.exp(-tt*13);x=np.tanh(np.sin(2*np.pi*np.cumsum(f)/R)*np.exp(-tt*dec)*2.4)*.72;x*=np.clip((d-tt)/.3,0,1);put(x,t,.62*g,0,.12)
    n,tt,u=lin(.5);put(filt(rng.standard_normal(n),[90,3800],'band')*np.exp(-tt*16),t,.40*g,0,.5)
def taiko(t,g=1,pan=0,f=88):
    n,tt,u=lin(.9);x=np.sin(2*np.pi*np.cumsum(f*(1+.9*np.exp(-tt*32)))/R)*np.exp(-tt*6.5)+.35*filt(rng.standard_normal(n),[150,2200],'band')*np.exp(-tt*42);put(np.tanh(x*1.6),t,.30*g,pan,.45)
def ns(t,d,lo,hi,g,sh,pan=0,send=.35):n,tt,u=lin(d);put(filt(rng.standard_normal(n),[lo,hi],'band')*sh(u),t,g,pan,send)
def riser(t,d,m0,m1,g):
    n,tt,u=lin(d);x=0
    for k in range(5):x=x+(2*((np.cumsum(hz(m0+(m1-m0)*u**1.6)*(1+.006*(k-2)))/R+k*.2)%1)-1)
    put(filt(x,3200)*u**2.3*.2,t,g,0,.5)
def tick(t,g=1,pan=0):n,tt,u=lin(.06);put(np.sin(2*np.pi*2900*tt)*np.exp(-tt*110)+.5*np.sin(2*np.pi*1250*tt)*np.exp(-tt*80),t,.10*g,pan,.8)
def stab(m,t,g=1,pan=0):
    n,tt,u=lin(.24);x=sum(2*((hz(m)*2**(q/1200)*tt+rng.random())%1)-1 for q in(-8,0,7));put(filt(x,2300)*np.exp(-tt*13)*np.minimum(1,tt/.006),t,.055*g,pan,.45)
def drone(t,d,m,g,sh):
    n,tt,u=lin(d);x=sum(2*((hz(m)*2**(q/1200)*tt+rng.random())%1)-1 for q in(-9,-3,4,10));put(filt(x,240+160*np.sin(tt*2.1)**2 if 0 else 330)*sh(u),t,g,0,.3)
def choir(m,t,d,g,sh):
    for s in range(4):
        n,tt,u=lin(d);ph=2*np.pi*np.cumsum(hz(m)*2**((s-1.5)*9/1200)*(1+.004*np.sin(2*np.pi*(5+.3*s)*tt+s)))/R;x=np.zeros(n)
        for k in range(1,16):
            fk=hz(m)*k;x+=np.sin(ph*k+k)*(np.exp(-((fk-650)/200)**2)+.5*np.exp(-((fk-1100)/180)**2)+.08/k)
        put(x*sh(u),t,.06*g,(s-1.5)*.5,.9)
def groan(t,d,f0,f1,g,pan=0): # 휘어지는 철골
    n,tt,u=lin(d);f=f0+(f1-f0)*u+14*np.sin(2*np.pi*1.7*tt);x=np.sin(2*np.pi*np.cumsum(f)/R+3.2*np.sin(2*np.pi*np.cumsum(f*1.414)/R)*np.sin(np.pi*u))*(.6+.4*np.sign(np.sin(2*np.pi*31*tt)));put(filt(x,1700)*np.sin(np.pi*u)**.7,t,.13*g,pan,1.3)
fade=lambda u:np.minimum(1,u*30)*np.clip((1-u)*12,0,1)
# 1. 훅
braam(26,0,2.6,1.05);hit(0,1.05);ns(0,2.4,1200,11000,.13,lambda u:np.exp(-u*6))
drone(0,7.2,26,.13,lambda u:np.clip(u*8,0,1)*(.6+.6*u))
seq=[50,50,53,50,50,55,50,53,50,50,57,50,56,53,50,53]
for i in range(48):
    t=i*.15;stab(seq[i%16]+(12 if i>=36 else 0),t,.45+.9*i/48,.5*np.sin(i*2.4))
for i in range(12):tick(i*.6,.5+.05*i,.4*(-1)**i)
braam(29,1.8,1.7,.55);braam(26,3.6,2.4,.85);hit(3.6,.7);braam(31,5.4,1.7,.62,1)
for t,p in((3.6,-.3),(4.2,.3),(4.8,-.3),(5.1,.2),(5.4,.3),(5.7,-.2),(6.0,0),(6.15,.3),(6.3,-.3),(6.45,.3),(6.6,0)):taiko(t,.55+.12*(t-3.6),p)
groan(4.5,1.7,150,235,.8,-.5);groan(5.7,1.5,210,120,.9,.5)
n,tt,u=lin(1.0);put((np.sin(2*np.pi*np.cumsum(110*(1-.8*u))/R)+.4*np.sin(2*np.pi*np.cumsum(330*(1-.8*u))/R))*(1-u)**.8,6.15,.20,0,.6) # 정전
riser(4.8,2.4,38,62,.55);ns(5.2,2.0,500,9000,.17,lambda u:u**3);ns(5.2,2.0,35,140,.55,lambda u:u**2.2)
# 2. 정적
n,tt,u=lin(1.75);put(np.sin(2*np.pi*4150*tt)*np.sin(np.pi*u)**.5,7.22,.011,0,.6)
for t in(7.55,8.25):
    for dt,g in((0,.62),(.19,.40)):n,tt,u=lin(.35);put(np.sin(2*np.pi*(44+22*np.exp(-tt*40))*tt)*np.exp(-tt*13)*np.minimum(1,tt/.004),t+dt,g,0,.1)
ns(8.45,.55,700,9000,.20,lambda u:u**4)
# 3. 붕괴
hit(9.0,1.6,170,28,4.5,.95);hit(9.03,.6,260,45,1.4,3);braam(26,9.0,2.6,1.35);ns(9,4,200,10000,.36,lambda u:np.exp(-u*5));ns(9,6.8,35,170,.85,lambda u:np.minimum(1,u*40)*(1-u)**.6)
for t,m,g in((10.2,29,1.),(11.4,31,1.05),(12.6,33,1.15),(13.8,34,1.15),(14.7,36,1.15)):braam(m,t,1.7,g);hit(t,.85)
for i in range(44):
    t=9+i*.15
    if i%8 in(0,3,4,6,7):taiko(t,.75+.45*(i%8==0),.5*np.sin(i*1.7),88 if i%8<5 else 118)
    stab([50,53,57,62][i%4]+(i//8)*1+12,t,1.0,.6*np.sin(i*2.1))
for i in range(260): # 파편
    t=9+6.4*rng.random();n,tt,u=lin(.05+.16*rng.random());f=rng.uniform(300,3800);put(filt(rng.standard_normal(n),[f,f*2.1],'band')*np.exp(-u*7),t,.17*rng.random()**2,rng.uniform(-.9,.9),.45)
for t,a,b,p in((9.7,130,75,-.6),(11.1,95,190,.6),(12.9,170,85,-.5),(14.2,90,260,.5)):groan(t,1.7,a,b,1.15,p)
for m in(62,65,69):choir(m,12.6,3.2,.85,lambda u:np.minimum(1,u*3)*np.clip((1-u)*10,0,1))
riser(13.8,1.8,45,69,.45)
# 4. 추락
hit(15.6,1.1);braam(26,15.6,3,.85,-3)
n,tt,u=lin(3.55);x=0
for k in range(9): # 끝없이 떨어지는 셰퍼드 톤
    p=(k/9-u*.55)%1;f=32*2**(p*7);x=x+np.sin(2*np.pi*np.cumsum(f)/R)*np.sin(np.pi*p)**2
put(x*(.35+.65*u)*np.clip((1-u)*40,0,1),15.6,.13,0,.5)
t=15.9;g=.55
while t<19.1:taiko(t,.8,0,70);t+=g;g*=.90
for m in(50,57,62,65,68):choir(m,15.6,3.58,.75,lambda u:(.15+.85*u**1.5)*np.clip((1-u)*60,0,1))
ns(15.9,3.25,150,7000,.26,lambda u:u**2.6)
n,tt,u=lin(1.0);put(np.sin(2*np.pi*np.cumsum(58-32*u)/R)*(1-u)**1.2,19.2,.45,0,.1)
# 5. 다시 처음으로
ns(19.35,1.05,900,12000,.24,lambda u:u**3.4);riser(19.35,1.05,38,50,.45);choir(62,19.4,1.0,.9,lambda u:u**2.5)
L=int(3.2*R);e=np.arange(L)/R;out=np.zeros((2,M))
for c in(0,1):
    ir=rng.standard_normal(L);ir=filt(ir,4800)*np.exp(-e*2.3);ir[:int(.012*R)]=0;ir=filt(ir,120,'high');ir/=np.sqrt((ir**2).sum());out[c]=dry[c]+fftconvolve(wet[c],ir)[:M]*.60
out=out[:,N:2*N]
tt=np.arange(N)/R;duck=np.interp(tt,[0,7.19,7.21,8.97,9.0,19.18,19.21,20.4],[1,1,.55,.55,1,1,.7,1]);out*=duck
out=np.stack([filt(o,24,'high') for o in out]);out/=np.percentile(np.abs(out),99.6)/.80;out=np.tanh(out*1.05)*.93
print([round(20*np.log10(np.sqrt((out[:,int(a*R):int((a+.6)*R)]**2).mean())+1e-9),1) for a in np.arange(0,20.4,.6)])
wavfile.write(sys.argv[1],R,(out.T*32767).astype('i2'))
