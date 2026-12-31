"""사운드트랙 합성. 샘플 파일 없이 numpy로 파형을 직접 계산한다. 108BPM이라 발소리가 화면의 걸음과 일치한다."""
import os, wave
import numpy as np
SR=44100; BEAT=60/108; BAR=BEAT*4; DUR=BAR*20; N=int(DUR*SR); TAIL=SR*4
rng=np.random.default_rng(7); mix=np.zeros((N+TAIL,2)); wet=np.zeros((N+TAIL,2))
def tt(d): return np.arange(int(d*SR))/SR
def add(sig,at,g=1.,pan=0.,rev=.2):
    i=int(at*SR)
    if i<0: sig=sig[-i:]; i=0
    sig=sig[:N+TAIL-i]; a=(pan+1)*np.pi/4; st=np.stack([sig*np.cos(a),sig*np.sin(a)],1)*g
    mix[i:i+len(sig)]+=st; wet[i:i+len(sig)]+=st*rev
def band(x,lo,hi):                       # FFT 대역 필터
    F=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR)
    return np.fft.irfft(F/np.sqrt(1+(f/hi)**6)*(1-1/(1+(np.maximum(f,1e-3)/max(lo,1))**4)),len(x))
def noise(d,lo,hi): y=band(rng.standard_normal(int(d*SR)),lo,hi); return y/np.abs(y).max()
def env(d,a,r): t=tt(d); return np.clip(t/a,0,1)*np.clip((d-t)/r,0,1)
def hz(m): return 440*2**((m-69)/12)
def drum(f0,f1,d,k=6,click=.2):
    t=tt(d); f=f1+(f0-f1)*np.exp(-t*26); y=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*k)
    c=noise(d,300,3500)*np.exp(-t*90)*click; return np.tanh((y+c)*1.5)*np.clip((d-t)/.02,0,1)
def pad(ms,d,bright=1.,a=1.,r=1.2):       # 디튠된 배음 합창 패드
    t=tt(d); y=np.zeros_like(t)
    for m in ms:
        for det in(-.06,.05,.0):
            f=hz(m+det); ph=rng.random()*6
            for h in range(1,9): y+=np.sin(2*np.pi*f*h*t+ph*h+.25*np.sin(2*np.pi*4.6*t+ph))*np.exp(-(h-1)/(1.2+2*bright))/h
    return y/len(ms)/3*env(d,a,r)
def pluck(m,d=1.6,b=1.):                  # 칼림바
    t=tt(d); f=hz(m); return (np.sin(2*np.pi*f*t)*np.exp(-t*3.6)+.35*b*np.sin(2*np.pi*f*2.76*t)*np.exp(-t*11)+.12*b*np.sin(2*np.pi*f*5.4*t)*np.exp(-t*24))*np.clip(t/.003,0,1)
def flute(m,d):
    t=tt(d); f=hz(m)*(1+.006*np.sin(2*np.pi*5*t)*np.clip(t/.4,0,1)); p=2*np.pi*np.cumsum(f)/SR
    return (np.sin(p)+.28*np.sin(2*p)+.08*np.sin(3*p)+noise(d,hz(m)*.8,hz(m)*2.4)*.13)*env(d,.07,.18)
kick=drum(150,46,.7,7,.25); tom=drum(190,88,.5,9,.2); tomh=drum(260,138,.35,12,.2); boom=drum(95,31,2.4,1.9,.3)
S=[b*BAR for b in(2,4,6,8,10,12,15,17,20)]    # 장면 시작
# 발소리: 뒤꿈치 착지는 매 박자. 지면마다 음색이 다르다
def step(kind):
    lo,hi,k,d={'leaf':(700,5200,22,.24),'dust':(250,2200,30,.16),'sand':(500,3500,26,.18),'snow':(900,6000,15,.28),'stone':(300,4200,48,.12)}[kind]
    t=tt(d); y=noise(d,lo,hi)*np.exp(-t*k)
    if kind in('leaf','snow'): y*=.45+.55*(rng.random(len(t)//220+1).repeat(220)[:len(t)])
    return y*np.clip(t/.004,0,1)+.6*np.sin(2*np.pi*(62+60*np.exp(-t*60))*t)*np.exp(-t*28)
for b in range(80):
    t=b*BEAT
    if BEAT*5<=t<S[0]: continue
    k='stone' if t<S[0] or t>=S[6]+BAR else 'leaf' if t<S[1] else 'dust' if t<S[2] else 'sand' if t<S[3] else 'dust' if t<S[5] else 'snow' if t<S[6] else 'dust'
    add(step(k),t,.34 if b%2 else .4,.12 if b%2 else -.12,.12)
# 화성: D단조에서 출발해 마지막에 D장조로 열린다
ch={0:[38,50,57,62,65],1:[38,50,57,62,65],2:[38,50,57,60],3:[38,50,57,60],4:[34,46,53,62],5:[36,48,55,64],6:[41,48,57,65],7:[36,48,55,64],8:[38,45,53,62],9:[34,46,53,62],
    10:[38,50,57,65,69],11:[34,46,58,65,70],12:[43,50,58,62],13:[38,50,57,65],14:[34,46,53,62],15:[41,53,60,65,69],16:[36,48,55,64,72],17:[34,46,58,62,70],18:[36,48,55,64,72],19:[38,50,57,62,66,74]}
for b,ms in ch.items():
    if b==1: continue
    lvl=.13 if b<2 else .1+.005*b if b<12 else .13 if b<15 else .19
    add(pad(ms,BAR+1.1,.25+.05*b if b<12 else .3 if b<15 else 1.1,.35 if b in(0,17) else .7),b*BAR-.05,lvl,0,.5)
    add(np.sin(2*np.pi*hz(ms[0])*tt(BAR+.2))*env(BAR+.2,.08,.25),b*BAR,.17 if b>=4 else .1,0,.02)
# 되감기: 거꾸로 부푸는 소리 + 상승음, 끝에 큰 울림
rw=S[0]-BEAT*5; t=tt(rw); u=t/rw
y=noise(rw,200,7000)*u**2.4*.55; f=70*2**(u*3.2); y+=np.sin(2*np.pi*np.cumsum(f)/SR)*u**1.6*.28
trem=.5+.5*np.sign(np.sin(2*np.pi*np.cumsum(5+u*24)/SR)); add(y*(.45+.55*trem)*np.clip((rw-t)/.015,0,1),BEAT*5,.62,0,.3)
for i in range(18): x=1-(1-i/18)**1.8; add(pluck(86-i*2,.25),BEAT*5+x*rw*.95,.13,(-1)**i*.5,.4)
add(boom,S[0],.95,0,.35); add(boom,0,.5,0,.3)
# 북: 도구가 생긴 뒤 리듬이 생기고, 불과 이동에서 완성된다
for bar in range(20):
    for s16 in range(16):
        t=bar*BAR+s16*BEAT/4; h=.9+.1*rng.random()
        if 4<=bar<6 and s16 in(0,8): add(kick,t,.42*h,0,.15)
        if 6<=bar<8 and s16 in(0,6,8): add(kick,t,.48*h,0,.15)
        if 6<=bar<8 and s16 in(3,11,14): add(tomh,t,.24*h,.4,.25)
        if 8<=bar<12 or 15<=bar<19:
            if s16 in(0,6,10): add(kick,t,.62*h,0,.12)
            if s16 in(4,12): add(tom,t,.42*h,-.35,.25)
            if s16 in(3,7,11,14,15): add(tomh,t,.26*h,.4,.25)
            if bar>=10: add(noise(.05,5000,13000)*np.exp(-tt(.05)*80),t,.1 if s16%2 else .055,.3,.1)
        if bar in(12,13,14) and s16 in(0,3): add(kick,t,.4*(1 if s16==0 else .6),0,.35)   # 빙하기: 심장 박동만
        if bar in(7,11,16) and s16>=10: add(tom,t,.13*(s16-8)*.5,(s16-12)*.14,.25)
for s0 in(S[1],S[3],S[4],S[6],S[7]): add(boom,s0,.62,0,.35); d=1.1; add(noise(d,900,9000)*np.linspace(0,1,int(d*SR))**3,s0-d,.2,0,.3)
# 칼림바 선율과 피리
P=[62,65,69,72,74,72,69,65]
for bar in list(range(4,12))+[15,16,17,18]:
    r={4:[62,65,70,74],5:[64,67,72,76],6:[65,69,72,77],7:[64,67,72,76],8:[62,65,69,74],9:[62,65,70,74],10:[65,69,74,77],11:[65,70,74,77],15:[65,69,72,77],16:[64,67,72,79],17:[65,70,74,77],18:[67,72,76,79]}[bar]
    for i,k in enumerate([0,2,1,3,2,1,3,2]): add(pluck(r[k]+(12 if bar>=15 and i%4==3 else 0)),bar*BAR+i*BEAT/2,.15 if i%2 else .2,(-1)**i*.35,.4)
for m,b0,d in[(69,8.5,1.5),(74,10,2),(72,12,1),(69,13,3),(77,40,2),(76,42,1),(74,43,1),(77,44,1.5),(82,45.5,2.4),(74,49,3),(72,52,1),(69,53,3),(65,56,1),(67,57,1),(62,58,2),(81,68,2),(79,70,1),(77,71,1),(76,72,1.5),(79,73.5,2.3),(78,76,3.4)]:
    add(flute(m,d*BEAT),b0*BEAT,.14,.15,.75)
# 환경음
def amb(sig,a,g): add(sig*env(len(sig)/SR,.6,.6),a,g,0,.1)
d=2*BAR+.8
amb(noise(d,150,900)*(.7+.3*np.sin(tt(d)*1.3)),S[0]-.4,.05)
for i in range(16):                                           # 숲의 새
    q=.09; t=tt(q); f=2600+900*rng.random(); g=S[0]+.3+rng.random()*(2*BAR-1); p=rng.random()*1.6-.8
    for k in range(3): add(np.sin(2*np.pi*(f*t+(rng.random()-.3)*5000*t*t))*env(q,.01,.05),g+k*.12,.045,p,.6)
t=tt(d); amb(noise(d,30,130)*(.6+.4*np.sin(t*2)),S[1]-.4,.2)     # 화산의 낮은 울림
amb(noise(d,300,2600)*(.4+.35*np.sin(t*1.9)),S[2]-.4,.06)       # 물결
for h in(2,3,5,6):                                            # 돌 부딪히는 소리(화면의 불꽃과 같은 시각)
    q=.3; u=tt(q); y=sum(np.sin(2*np.pi*f*u)*np.exp(-u*k) for f,k in((2350,38),(3720,50),(5900,70)))/2+noise(q,1500,9000)*np.exp(-u*110); add(y,S[2]+h*BEAT,.3,.2,.5)
t=tt(d); cr=(np.sin(2*np.pi*4300*t)*np.clip(np.sin(2*np.pi*17*t),0,1)*(np.sin(2*np.pi*1.1*t)>0)); amb(band(cr,3000,6000),S[3]-.4,.022)
fire=noise(d,60,500)*.35; pops=np.zeros_like(fire)
for i in rng.integers(0,len(fire)-900,110): pops[i:i+500]+=rng.standard_normal(500)*np.exp(-np.arange(500)/70)*rng.random()
amb(fire+pops*.4,S[3]-.4,.13)
d=3*BAR+1; t=tt(d); amb(noise(d,350,1300)*(.5+.3*np.sin(t*1.1)+.2*np.sin(t*2.7)),S[5]-.5,.17)   # 눈보라
for a in(S[5]+1.3,):                                           # 매머드
    q=1.7; t=tt(q); f=95+75*np.sin(np.pi*t/q); p=2*np.pi*np.cumsum(f)/SR; add(np.tanh(sum(np.sin(p*k)/k for k in range(1,12))*1.4)*env(q,.3,.7),a,.05,.6,1.1)
# 공간감: 지수 감쇠 노이즈와 합성곱
L=int(2.6*SR); n=len(wet)+L; e=np.exp(-np.arange(L)/SR*2.5); out=np.zeros_like(mix)
for c in(0,1):
    ir=band(rng.standard_normal(L),180,5200)*e; ir/=np.sqrt((ir**2).sum()); out[:,c]=mix[:,c]+np.fft.irfft(np.fft.rfft(wet[:,c],n)*np.fft.rfft(ir,n),n)[:len(mix)]*.8
out=out[:N]; out[:,0]=band(out[:,0],24,15500); out[:,1]=band(out[:,1],24,15500)
out/=np.percentile(np.abs(out),99.7); out=np.tanh(out*.95)*.89
f=np.ones(N); k=int(.5*SR); f[-k:]=np.linspace(1,0,k)**1.3; out*=f[:,None]
p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'soundtrack.wav')
with wave.open(p,'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes())
print('soundtrack.wav',round(N/SR,2),'초')
