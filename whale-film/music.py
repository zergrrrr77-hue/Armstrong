"""영상 타임라인에 맞춘 오리지널 음악 + 효과음을 전부 합성한다. 72BPM, 1마디 = 3.333초.
사용: python3 music.py <출력.wav>"""
import sys,numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
R=48000;D=64.0;N=int(R*D);rng=np.random.default_rng(1);BAR=10/3;Q=BAR/4
dry=np.zeros((2,N));wet=np.zeros((2,N))
hz=lambda m:440*2**((m-69)/12)
def filt(x,f,k='low',o=2): return sosfilt(butter(o,np.array(f)/(R/2),k,output='sos'),x)
def put(x,t,g=1,pan=0,send=.4):
    i=int(t*R); 
    if i<0:x=x[-i:];i=0
    x=x[:max(0,N-i)];a=(pan+1)*np.pi/4
    for c,gg in((0,np.cos(a)),(1,np.sin(a))): dry[c,i:i+len(x)]+=x*g*gg*1.2; wet[c,i:i+len(x)]+=x*g*gg*send
def env(n,a,r): 
    e=np.ones(n);A=min(int(a*R),n);L=min(int(r*R),n);e[:A]*=.5-.5*np.cos(np.linspace(0,np.pi,A));e[n-L:]*=.5+.5*np.cos(np.linspace(0,np.pi,L));return e
def piano(m,t,v=.5,d=4.5,pan=None):
    f=hz(m);n=int(d*R);tt=np.arange(n)/R;x=np.zeros(n)
    for k in range(1,15):
        fk=f*k*np.sqrt(1+.00035*k*k)
        if fk>9000:break
        a=np.exp(-.55*(k-1)*(1.25-.7*v))/(1+.1*k);dc=(.55+.33*k)*(f/260)**.45
        for dt in(-.35,.35): x+=.5*a*np.sin(2*np.pi*(fk+dt*.6)*tt+rng.random()*6)*(.75*np.exp(-dc*tt*1.6)+.25*np.exp(-dc*tt*.4))
    h=filt(rng.standard_normal(int(.05*R)),[180,1400],'band')*np.exp(-np.arange(int(.05*R))/R*90);x[:len(h)]+=h*.10*v
    x[:90]*=np.linspace(0,1,90);x[-4000:]*=np.linspace(1,0,4000);put(x,t,v*.30,(m-64)/40 if pan is None else pan,.55)
def strings(m,t,d,v=.3,br=1800,a=1.2,r=1.6,pan=0):
    n=int((d+r)*R);tt=np.arange(n)/R;f=hz(m)
    for s in range(6):
        vb=1+.0028*np.sin(2*np.pi*(4.7+.25*s)*tt+s*2)*np.clip(tt/1.5,0,1);ph=np.cumsum(f*2**((s-2.5)*3.2/1200)*vb)/R+rng.random()
        x=2*(ph%1)-1;x=filt(x,min(br*(1+.1*s),12000));x=filt(x,110,'high');put(x*env(n,a,r),t,v*.052,np.clip(pan+(s-2.5)*.28,-1,1),.65)
def choir(m,t,d,v=.3,pan=0):
    n=int((d+2)*R);tt=np.arange(n)/R;f=hz(m)
    for s in range(4):
        ph=2*np.pi*(np.cumsum(f*2**((s-1.5)*7/1200)*(1+.004*np.sin(2*np.pi*(5+.3*s)*tt+s)))/R);x=np.zeros(n)
        for k in range(1,18):
            fk=f*k; 
            if fk>5000:break
            x+=np.sin(ph*k+k)*(np.exp(-((fk-620)/190)**2)+.55*np.exp(-((fk-1080)/170)**2)+.16*np.exp(-((fk-2700)/350)**2)+.10/k)
        put(x*env(n,1.4,2),t,v*.075,pan+(s-1.5)*.45,.9)
def bass(m,t,d,v=.5):
    n=int((d+.8)*R);tt=np.arange(n)/R;f=hz(m);x=np.sin(2*np.pi*f*tt)+.35*np.sin(4*np.pi*f*tt)+.12*np.sin(6*np.pi*f*tt);put(x*env(n,.12,.8),t,v*.20,0,.12)
def whale(t,d,pts,v=.5,pan=0):
    n=int(d*R);tt=np.arange(n)/R;f=np.interp(tt/d,[p[0] for p in pts],[p[1] for p in pts]);w=int(.09*R);f=np.convolve(np.pad(f,w,'edge'),np.hanning(w)/np.hanning(w).sum(),'same')[w:-w]
    f*=1+.012*np.sin(2*np.pi*5.2*tt)*np.clip(tt/d*2,0,1);ph=2*np.pi*np.cumsum(f)/R;x=np.sin(ph+.7*np.sin(ph*2))+.42*np.sin(2*ph)+.22*np.sin(3*ph+.5*np.sin(ph*.5))+.08*np.sin(5*ph)
    put(filt(x,2600)*env(n,.25*d,.45*d),t,v*.15,pan,1.7)
def noise_sw(t,d,lo,hi,v,shape,pan=0,send=.4):
    n=int(d*R);x=filt(rng.standard_normal(n),[lo,hi],'band');put(x*shape(np.linspace(0,1,n)),t,v,pan,send)
def boom(t,v=1,f0=95,f1=30,d=4):
    n=int(d*R);tt=np.arange(n)/R;f=f1+(f0-f1)*np.exp(-tt*9);x=np.sin(2*np.pi*np.cumsum(f)/R)*np.exp(-tt*1.25);x=np.tanh(x*2.2)*.7;put(x,t,v*.62,0,.3)
def bell(m,t,v=.3,pan=0):
    n=int(4*R);tt=np.arange(n)/R;f=hz(m);x=sum(a*np.sin(2*np.pi*f*k*tt)*np.exp(-tt*dc) for k,a,dc in((1,1,1.1),(2.004,.4,1.9),(3.01,.18,3),(5.4,.1,6)));x[:60]*=np.linspace(0,1,60);put(x,t,v*.10,pan,1.1)
B=lambda b,q=0:b*BAR+q*Q
# 화음 (Bm - G - D - A 계열, 절정은 D장조로 상승)
CH={'Bm':(35,[59,62,66]),'G':(31,[59,62,67]),'D':(38,[57,62,66]),'A':(33,[57,61,64]),'Em':(28,[59,64,67]),'F#m':(30,[57,61,66]),'Gmaj':(31,[62,66,71]),'Asus':(33,[57,62,64]),'D/F#':(30,[57,62,69])}
prog=['Bm','G','D','Bm','G','Em','G','D','Asus','D','A','Bm','G','D/F#','A','Gmaj','D','D','D']
# 도입 피아노
mel=[(0,1,66,.42),(0,3,69,.36),(1,0,71,.45),(1,2.5,69,.33),(1,3,66,.33),(2,0,69,.42),(2,2,66,.32),(2,3,64,.3),(3,0,66,.42),(3,2,62,.3),(3,3,64,.3),(4,0,67,.45),(4,1.5,66,.32),(4,3,62,.32)]
for b,q,m,v in mel: piano(m,B(b,q),v)
for b in range(5):
    r,c=CH[prog[b]]
    for i,m in enumerate([r+12,c[0],c[1],c[2]]): piano(m,B(b,i*.5),.24-.02*i,5)
    strings(c[0]-12,B(b),BAR,.16+.03*b,900,1.6); strings(c[2]-12,B(b),BAR,.12+.03*b,900,1.6)
# 고래가 배 밑을 지난다 (5-8마디)
for b in(5,6,7):
    r,c=CH[prog[b]];bass(r+12 if r<30 else r,B(b),BAR,.55);bass(r+(12 if r<30 else 0)+12,B(b),BAR,.2)
    for m in c: strings(m-12,B(b),BAR,.30,1100,1.1);choir(m,B(b),BAR,.22)
    for i in range(8): bell([c[0]+24,c[1]+24,c[2]+24,c[1]+36][i%4],B(b,i*.5),.13+.03*(i%4==0),np.sin(i*2.1)*.7)
whale(13.2,3.4,[(0,150),(.4,210),(.7,330),(1,180)],.33,.4)
whale(18.6,4.6,[(0,120),(.3,185),(.55,390),(.75,440),(1,230)],.62,.3)
whale(23.4,3.2,[(0,260),(.5,175),(1,110)],.42,-.4)
boom(16.7,.40,60,32,5)
# 정적과 고조 (8마디)
piano(66,B(8),.35);piano(69,B(8,1),.28);piano(74,B(8,2),.25)
noise_sw(27.4,2.55,300,6500,.22,lambda u:u**3.2);noise_sw(26.9,3.05,40,160,.8,lambda u:u**2.4,0,.1)
n=int(3*R);u=np.linspace(0,1,n);x=np.sin(2*np.pi*np.cumsum(36+37*u**2)/R);put(x*u**2,27,.22,0,.1)
for m in(57,62,64,69): strings(m,B(8,1),BAR-Q-.25,.30,2600,2.1,.12)
# 절정 (9-15마디)
boom(30,1.15,110,29,5);boom(30.04,.5,180,42,2);noise_sw(30,3.8,250,9500,.42,lambda u:np.exp(-u*4.2)*np.minimum(1,u*400));noise_sw(30.1,9,900,7500,.10,lambda u:np.exp(-u*3)*np.minimum(1,u*8),.2)
noise_sw(33,6.5,2500,11000,.05,lambda u:np.sin(np.pi*u)**1.5,-.2)
hm=[(9,0,74,3),(9,3,76,1),(10,0,73,2),(10,2,69,2),(11,0,74,3),(11,3,78,1),(12,0,79,2),(12,2,78,1),(12,3,74,1),(13,0,81,3),(13,3,78,1),(14,0,76,2.5),(14,2.5,73,1.5)]
for b,q,m,d in hm:
    strings(m,B(b,q),d*Q,.46,5200,.22,.5,.2);strings(m-12,B(b,q),d*Q,.38,3400,.25,.5,-.2);piano(m,B(b,q),.62,4);piano(m-12,B(b,q),.45,4)
for b in range(9,15):
    r,c=CH[prog[b]];r2=r if r>=30 else r+12;bass(r2,B(b),BAR,.75);strings(r2+12,B(b),BAR,.55,1500,.3,.8)
    for m in c: strings(m,B(b),BAR,.36,3000,.4,1.);choir(m+(12 if b>=12 else 0),B(b),BAR,.34)
    ar=[c[0],c[1],c[2],c[0]+12,c[1]+12,c[0]+12,c[2],c[1]]
    for i in range(16): piano(ar[i%8]+(12 if b>=12 else 0),B(b,i*.25),.21+.09*(i%4==0),2.2,np.sin(i)*.5)
    boom(B(b),.42 if b>9 else .1,80,36,2.6);boom(B(b,2.5),.22,75,38,1.8)
    n=int(1.3*R);
    if b>9: noise_sw(B(b)-.0,1.6,5000,14000,.045,lambda u:np.exp(-u*5))
whale(33.6,4.4,[(0,196),(.35,294),(.6,587),(.8,494),(1,294)],.55,.2)
whale(41.3,5.2,[(0,147),(.3,220),(.55,440),(.7,370),(1,196)],.70,-.3)
whale(46.6,3.2,[(0,294),(.5,392),(1,220)],.33,.5)
noise_sw(48.7,1.35,600,9000,.07,lambda u:u**2.5)
# 별자리 (15-19마디)
for b in(15,16,17):
    r,c=CH[prog[b]];bass(r if r>30 else r+12,B(b),BAR+(.8 if b==17 else 0),.42)
    for m in c: strings(m-(12 if b<17 else 0),B(b),BAR+(1.4 if b==17 else 0),.27,1300,1.2,2.4);choir(m,B(b),BAR,.17)
for b,q,m,v in[(15,0,78,.42),(15,1.5,76,.32),(15,2,74,.34),(15,3,71,.3),(16,0,69,.42),(16,2,74,.32),(16,3,76,.3),(17,0,78,.40),(17,2,74,.26),(18,0,62,.32),(18,.12,69,.26),(18,.24,74,.24),(18,.4,78,.22)]: piano(m,B(b,q),v,5.5)
for i,m in enumerate([86,90,93,98,95,93,98,102,98,93,90,98,102,105,98,102]): bell(m,53.9+i*.21,.20,np.sin(i*1.7)*.8)
whale(56.8,4.6,[(0,220),(.4,330),(.6,294),(1,147)],.24,.6)
# 파도 (S6 구름 장면에서는 바람)
tt=np.arange(N)/R
for c in(0,1):
    w=filt(rng.standard_normal(N),[120,900],'band')*(.5+.5*np.sin(2*np.pi*tt/6.3+c*1.1))**2+.45*filt(rng.standard_normal(N),[700,3800],'band')*(.5+.5*np.sin(2*np.pi*tt/6.3+c*1.1-.8))**4
    sea=np.interp(tt,[0,2,29,30,39.5,40.3,49.7,50.7,61.5,64],[0,1,.8,1,.6,0,0,1,1,0]);wi=filt(rng.standard_normal(N),[250,1100],'band')*(.6+.4*np.sin(tt*.9+c))*np.interp(tt,[39.5,41,49,50.2],[0,1,1,0]);dry[c]+=w*sea*.11+wi*.05
# 리버브 (긴 홀)
L=int(5.5*R);e=np.arange(L)/R;out=np.zeros((2,N))
for c in(0,1):
    ir=rng.standard_normal(L);ir=filt(ir,5200)*np.exp(-e*1.45)+.5*filt(ir,1500)*np.exp(-e*.95);ir[:int(.022*R)]=0;ir=filt(ir,130,'high');ir/=np.sqrt((ir**2).sum());out[c]=dry[c]+fftconvolve(wet[c],ir)[:N]*.62
out*=np.interp(tt,[0,.4,61.8,63.95],[0,1,1,0]);out/=np.percentile(np.abs(out),99.93)/.80;out=np.tanh(out*1.02)*.94
for a in range(0,64,4): print(a,round(20*np.log10(np.sqrt((out[:,a*R:(a+4)*R]**2).mean())+1e-9),1),end=' | ')
wavfile.write(sys.argv[1],R,(out.T*32767).astype('i2'))
