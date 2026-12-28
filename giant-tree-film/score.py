"""오리지널 사운드트랙 합성 (샘플 없음): python3 score.py out.wav"""
import numpy as np, sys
from scipy.signal import butter,sosfilt,fftconvolve,lfilter
from scipy.io import wavfile
from timeline import START as S,END,TOTAL
R=48000; N=int(TOTAL*R)+R; rng=np.random.default_rng(1); mixb=np.zeros((N,2)); wet=np.zeros((N,2))
f0=lambda m:440*2**((m-69)/12)
def flt(x,lo=None,hi=None,o=2):
    if lo: x=sosfilt(butter(o,lo,'hp',fs=R,output='sos'),x,axis=0)
    if hi: x=sosfilt(butter(o,hi,'lp',fs=R,output='sos'),x,axis=0)
    return x
def add(x,t,g=1.,pan=0.,w=.5):
    i=int(t*R); 
    if x.ndim==1: a=(pan+1)*np.pi/4; x=np.stack([x*np.cos(a),x*np.sin(a)],1)*1.2
    if i<0: x=x[-i:]; i=0
    n=min(len(x),N-i); 
    if n>0: mixb[i:i+n]+=x[:n]*g*(1-w*.5); wet[i:i+n]+=x[:n]*g*w
def env(n,a,r,c=1.):
    e=np.ones(n); A=min(int(a*R),n); Q=min(int(r*R),n); e[:A]=np.sin(np.linspace(0,np.pi/2,A))**(2*c); e[-Q:]*=np.cos(np.linspace(0,np.pi/2,Q))**2; return e
def saw(f,n,ph,vib=0.,vr=5.):
    t=np.arange(n)/R; v=1+vib*np.sin(2*np.pi*vr*t+ph*7)*np.clip(t/1.5,0,1); p=np.cumsum(f*v)/R+ph; x=np.zeros(n); 
    p%=1; d=f/R; x=2*p-1; m=p<d; x[m]-=(2*p[m]/d-(p[m]/d)**2-1); m=p>1-d; q=(p[m]-1)/d; x[m]-=(q*q+2*q+1); return x
def strings(m,t,d,g,a=1.6,r=2.2,hi=2600,voices=7):
    n=int(d*R); x=np.zeros((n,2)); f=f0(m)
    for i in range(voices):
        p=rng.uniform(-.8,.8); q=saw(f*(1+rng.normal(0,.0022)),n,rng.random(),.0035,rng.uniform(4.6,5.8)); x+=np.stack([q*(1-p)/2,q*(1+p)/2],1)
    x=flt(flt(x,None,min(hi,f*9)),f*.7,None,1); x+=flt(rng.normal(0,.05,(n,2)),1500,4500)*.5; add(x/voices*env(n,a,r)[:,None],t,g,w=.6)
def choir(m,t,d,g,a=1.8,r=2.5,vow='a'):
    n=int(d*R); f=f0(m); x=np.zeros((n,2))
    for i in range(9):
        p=rng.uniform(-1,1); q=saw(f*(1+rng.normal(0,.004)),n,rng.random(),.006,rng.uniform(4.8,6.2)); x+=np.stack([q*(1-p)/2,q*(1+p)/2],1)
    F={'a':((730,90,1),(1090,110,.55),(2500,160,.22),(3300,200,.10)),'o':((430,80,1),(780,100,.45),(2400,160,.10),(3200,200,.05))}[vow]; y=np.zeros_like(x)
    for fc,bw,k in F: y+=k*sosfilt(butter(1,(fc-bw,fc+bw),'bp',fs=R,output='sos'),x,axis=0)
    y+=.35*flt(x,None,f*1.8); add(y/4*env(n,a,r)[:,None],t,g,w=.8)
def piano(m,t,g,pan=0,d=6.):
    n=int(d*R); T=np.arange(n)/R; f=f0(m); x=sum((.75**k)*np.sin(2*np.pi*f*k*np.sqrt(1+.0004*k*k)*T+k)*np.exp(-T*(.55+.35*k)*(f/260)**.45) for k in range(1,9)); x+=.12*flt(rng.normal(0,1,n),200,900)*np.exp(-T*55); x*=np.minimum(T/.006,1); add(flt(x,None,2400)*.35,t,g,pan,.75)
def boom(t,g,f=46,d=4.5):
    n=int(d*R); T=np.arange(n)/R; p=2*np.pi*np.cumsum(f*(1+1.6*np.exp(-T*22)))/R; x=np.sin(p)*np.exp(-T*1.5)+.5*np.sin(p*1.51)*np.exp(-T*4); x+=flt(rng.normal(0,1,n),60,420)*np.exp(-T*9)*1.1; add(np.tanh(x*1.4),t,g,0,.6)
def brass(m,t,d,g):
    n=int(d*R); T=np.arange(n)/R; x=sum(saw(f0(m)*(1+rng.normal(0,.0015)),n,rng.random(),.002,4.5) for _ in range(4))/4; e=env(n,1.0,1.6,1.3); lo=flt(x,None,380); hi=flt(x,None,1500); add((lo*(1-e*.7)+hi*e*.8)*e,t,g,rng.uniform(-.3,.3),.55)
def riser(t,d,g):
    n=int(d*R); T=np.linspace(0,1,n); x=rng.normal(0,1,(n,2)); a=flt(x,300,1200)*(1-T)[:,None]+flt(x,1500,7000)*T[:,None]; add(a*(T**3)[:,None],t,g,w=.4)
# ---- 자연음 ----
w=rng.normal(0,1,(N,2)); t=np.arange(N)/R; g=.5+.3*np.sin(t*.37)+.2*np.sin(t*.91+1); wind=flt(w,120,520,1)*g[:,None]+.25*flt(w,900,2600,1)*(g**3)[:,None]
lv=np.interp(t,[0,1,S['stars'],S['approach'],S['look'],S['ascent'],S['aerial']-1,S['aerial'],S['ending'],END,TOTAL],[0,.05,.06,.05,.05,.09,.16,.10,.06,.06,0]); mixb+=wind*lv[:,None]*.55
def bird(t0,p,g,k):
    r=np.random.default_rng(k); 
    for i in range(int(r.integers(2,6))):
        d=r.uniform(.06,.22); n=int(d*R); T=np.arange(n)/R; f=r.uniform(2600,4300)+r.uniform(-900,900)*np.sin(np.pi*T/d*r.uniform(.5,2)); add(np.sin(2*np.pi*np.cumsum(f)/R)*np.sin(np.pi*T/d)**2,t0+i*r.uniform(.13,.24),g,p,.85)
for k in range(16): a,b=(S['approach'],S['look']+4) if k<11 else (S['ending'],END); bird(rng.uniform(a,b),rng.uniform(-.9,.9),rng.uniform(.006,.02),k)
for k in range(140): # 밤의 풀벌레
    n=int(.05*R);T=np.arange(n)/R; add(np.sin(2*np.pi*(4300+300*(k%3))*T)*np.sin(np.pi*T/.05)**2,S['stars']+.6+k*.052*(1+.02*(k%5)),.0035*np.sin(np.pi*k/140),-.6 if k%2 else .5,.5)
# ---- 음악 : D단조 → D장조 ----
a=S['seed']; 
for m,d,g in((38,END-a,.10),(26,END-a,.12)): strings(m,a-.6,d,g,4,5,500,4)
for dt,m,g in((.5,74,.5),(1.7,69,.4),(2.9,77,.45),(4.25,62,.6),(4.25,50,.5),(5.6,69,.35),(6.6,72,.38),(7.6,76,.42)): piano(m,a+dt,g*.5,rng.uniform(-.4,.4))
b=S['stars']; L=S['approach']-b
for m in(50,57,65,69): strings(m,b-.4,L+1.6,.10,2.2,2,1800)
for m in(62,69): choir(m,b,L+1.5,.10,2.5,2,'o')
for i,m in enumerate((81,76,74,69,77,74,69,65)): piano(m,b+.3+i*.92,.17,(-1)**i*.5)
c=S['approach']; boom(c+.1,.32)
for i,ch in enumerate(((46,53,62,65,70),(48,55,60,64,72),(50,57,62,65,74))):
    d=11/3; [strings(m,c+i*d-.3,d+1.4,.12+.02*i,1.2,1.6,2200) for m in ch]; brass(ch[0]-12,c+i*d,d+.8,.18+.03*i)
boom(c+7.35,.36); piano(74,c+5.4,.2); piano(69,c+6.3,.17)
d0=S['bark']; boom(d0,.36,41)
for m in(43,50,58,62,67): strings(m,d0-.3,S['look']-d0+1.2,.12,1.2,1.4)
for i in range(6): piano([67,70,74,70,67,62][i],d0+.4+i*1.0,.17,(-1)**i*.3)
e=S['look']; 
for i,ch in enumerate(((46,58,62,65,74),(48,60,64,67,76))):
    [strings(m,e+i*3.6-.3,4.8,.125,1.1,1.4,3000) for m in ch]; [choir(m,e+i*3.6-.2,4.8,.13,1.2,1.4,'a') for m in ch[2:]]; brass(ch[0]-12,e+i*3.6,4.2,.2)
boom(e+.1,.35)
# 상승: 오스티나토 크레셴도
u=S['ascent']; L=14.; bpm=L/7/8  # 7마디 × 8음
prog=[(38,50,57,62,65),(38,50,57,62,65),(46,53,58,62,70),(46,53,58,65,70),(41,53,57,60,69),(48,55,60,64,72),(45,57,61,64,73)]
for k,ch in enumerate(prog):
    q=k/6; [strings(m,u+k*2-.15,2.7,.08+.11*q,.35,.8,1800+2600*q) for m in ch]; brass(ch[0]-(12 if ch[0]>40 else 0),u+k*2,2.4,.14+.20*q)
    if k>=2: [choir(m,u+k*2-.1,2.7,.06+.14*q,.5,.8,'a') for m in ch[2:]]
    boom(u+k*2,.20+.26*q,46,3); 
    if k>=3: boom(u+k*2+1.0,.14+.2*q,58,2)
    if k==6: [boom(u+13+i*.125,.12+.03*i,60,1.2) for i in range(6)]
    for i in range(8):
        n=int(.30*R); m=[ch[1],ch[2],ch[3],ch[2],ch[4],ch[3],ch[2],ch[3]][i]; x=sum(saw(f0(m)*(1+rng.normal(0,.002)),n,rng.random()) for _ in range(3))/3; T=np.arange(n)/R; add(flt(x,None,900+2500*q)*np.exp(-T*9)*np.minimum(T/.008,1),u+k*2+i*bpm,.15+.18*q,(-1)**i*.35,.45)
riser(u+9,4.75,.16)
# 구름 위: 전체 합주
v=S['aerial']; boom(v,.75,36,6); boom(v+.02,.5,55,5)
for i,(ch,mel) in enumerate((((38,50,57,62,66,69),78),((43,55,59,62,67,71),79),((45,52,57,61,64,69),76),((38,50,57,62,66,74),81))):
    d=4.0; k=1. if i<2 else .85; [strings(m,v+i*d-(0 if i==0 else .25),d+1.6,.19*k,.10 if i==0 else .7,1.6,4600) for m in ch]; [choir(m,v+i*d-(0 if i==0 else .2),d+1.6,.25*k,.15 if i==0 else .8,1.6,'a') for m in ch[2:]]; [strings(m,v+i*d,d+1.2,.10*k,.6,1.4,5200) for m in(mel,mel-12)]; brass(ch[0],v+i*d,d+.8,.34*k); brass(ch[1],v+i*d,d+.8,.22*k)
    if i: boom(v+i*d,.42*k,40)
# 엔딩
z=S['ending']; 
for m in(50,57,62,66): strings(m,z-.3,END-z+2.2,.085,2,4,1600)
for m in(66,69): choir(m,z,END-z+1.5,.07,2.5,4,'o')
for dt,m,g in((.6,74,.5),(1.9,69,.4),(3.1,78,.45),(4.4,76,.4),(5.65,74,.5),(5.65,50,.4),(7.0,69,.35),(8.2,66,.35),(9.6,62,.45),(9.6,38,.4)): piano(m,z+dt,g*.55,rng.uniform(-.3,.3),7)
# 잔향 (거대한 숲/성당)
n=int(5.0*R); T=np.arange(n)/R; ir=rng.normal(0,1,(n,2)); ir=(flt(ir,None,5500,1)*np.exp(-T*1.35)[:,None]+flt(ir,None,1400,1)*np.exp(-T*.8)[:,None]*.6)*np.minimum(T/.03,1)[:,None]; ir/=np.sqrt((ir**2).sum(0)); W=np.stack([fftconvolve(wet[:,c],ir[:,c])[:N] for c in(0,1)],1)
# 구름을 뚫기 직전의 정적
M=mixb+W*.42; tt=np.arange(N)/R; duck=np.interp(tt,[v-.42,v-.30,v-.015,v],[1,.05,.03,1]); M*=duck[:,None]
M=flt(M,28,None); M*=np.interp(tt,[0,.6,END-1,TOTAL-.1,TOTAL],[0,1,1,0,0])[:,None]; M=M[:int(TOTAL*R)]; p=np.percentile(abs(M),99.97); M=np.tanh(M/p*.95)*.93; print('peak',p,'rms per shot',{k:round(float(np.sqrt((M[int(s_*R):int((s_+6)*R)]**2).mean())),3) for k,s_ in S.items()}); wavfile.write(sys.argv[1],R,(M*32767).astype(np.int16))
