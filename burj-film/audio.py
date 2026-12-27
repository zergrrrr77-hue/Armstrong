"""사운드트랙 합성(numpy만 사용). 120BPM, 30초. 시공 단계와 같은 시각에 효과음을 배치한다."""
import os, wave
import numpy as np
SR=44100; B=.5; D=30.; N=int(D*SR); TL=SR*3; rng=np.random.default_rng(3); mix=np.zeros((N+TL,2)); wet=np.zeros((N+TL,2))
tt=lambda d: np.arange(int(d*SR))/SR
hz=lambda m: 440*2**((m-69)/12)
def add(y,at,g=1.,pan=0.,rev=.2):
    i=max(0,int(at*SR)); y=y[:N+TL-i]; a=(pan+1)*np.pi/4; s=np.stack([y*np.cos(a),y*np.sin(a)],1)*g; mix[i:i+len(s)]+=s; wet[i:i+len(s)]+=s*rev
def band(x,lo,hi):
    F=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); return np.fft.irfft(F/np.sqrt(1+(f/hi)**6)*(1-1/(1+(np.maximum(f,1e-3)/lo)**4)),len(x))
def nz(d,lo,hi): y=band(rng.standard_normal(int(d*SR)),lo,hi); return y/np.abs(y).max()
def env(d,a,r): t=tt(d); return np.clip(t/a,0,1)*np.clip((d-t)/r,0,1)
def drum(f0,f1,d,k,c=.2): t=tt(d); f=f1+(f0-f1)*np.exp(-t*30); return np.tanh((np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*k)+nz(d,300,4000)*np.exp(-t*90)*c)*1.6)*np.clip((d-t)/.02,0,1)
def pad(ms,d,br,a=.4,r=.8):
    t=tt(d); y=np.zeros_like(t)
    for m in ms:
        for det in(-.07,.06):
            f=hz(m+det); p=rng.random()*6
            for h in range(1,10): y+=np.sin(2*np.pi*f*h*t+p*h)*np.exp(-(h-1)/br)/h
    return y/len(ms)/2*env(d,a,r)
def saw(m,d,cut): t=tt(d); f=hz(m); return sum(np.sin(2*np.pi*f*h*t)*np.exp(-(h-1)/cut*(1+t*9))/h for h in range(1,14))*np.exp(-t*7)*np.clip(t/.003,0,1)
def bell(m,d=1.4): t=tt(d); f=hz(m); return (np.sin(2*np.pi*f*t)*np.exp(-t*3.5)+.4*np.sin(2*np.pi*f*3.01*t)*np.exp(-t*9))*np.clip(t/.002,0,1)
def clang(d=.45,p=1.): t=tt(d); return sum(np.sin(2*np.pi*f*p*t)*np.exp(-t*k)/j for j,(f,k) in enumerate(((820,14),(1370,18),(2210,24),(3480,34)),1))*.6+nz(d,1500,9000)*np.exp(-t*120)*.6
kick=drum(150,44,.5,8); boom=drum(90,30,2.6,1.7,.35); tom=drum(210,95,.4,10); pile=drum(120,52,.5,10,.9)
hat=nz(.05,6000,14000)*np.exp(-tt(.05)*85); clap=nz(.2,900,6000)*np.exp(-tt(.2)*26)
# 화성: 2초(한 마디)마다. 올라갈수록 음역과 밝기가 함께 오른다
P=[[45,57,60,64],[45,57,60,64],[41,53,57,60],[43,55,59,62],[45,57,60,64],[41,57,60,65],[48,55,60,64],[43,55,59,62],[45,60,64,69],[41,60,65,69],[48,60,64,67,72],[43,62,67,71],[41,60,65,69,72],[41,60,65,69,72],[48,60,64,67,72,76]]
for b,c in enumerate(P):
    t=b*2.; add(pad(c,2.7,.8+.17*b),t-.05 if b else 0,.12+.008*b,0,.5); add(np.sin(2*np.pi*hz(c[0]-12)*tt(2.1))*env(2.1,.05,.2),t,.2,0,0)
    if 3<=b<13:
        for i in range(16): add(saw(c[1+[0,2,1,2,0,1,2,1][i%8]%(len(c)-1)]+(12 if i%8==4 else 0),.32,1.3+b*.32),t+i*B/4,.045+.006*b,(-1)**i*.4,.3)
for i in range(60):                                          # 북
    t=i*B
    if 5.5<=t<18 or 20.5<=t<26: add(kick,t,.62,0,.05)
    if 9.5<=t<18 or 20.5<=t<26:
        if i%2: add(clap,t,.22,0,.3)
        for q in(0,1,2,3): add(hat,t+q*B/4,.10 if q==2 else .05,.3,.05)
    if 12<=t<18 or 20.5<=t<25.5: add(tom,t+B*.75,.2,-.4,.3); (i%4==3) and add(tom,t+B*.5,.22,.4,.3)
def rise(a,b,g=.4): d=b-a; t=tt(d); u=t/d; add(nz(d,400,9000)*u**2.6+.4*np.sin(2*np.pi*np.cumsum(90*2**(u*3))/SR)*u**2,a,g,0,.3)
rise(16.6,18.42,.45); rise(24.2,26.0,.45); rise(4.4,5.75,.3)
for t,g in((0,.8),(5.75,.75),(18.42,1.),(20.5,.6),(26.0,1.)): add(boom,t,g,0,.4)
for i,m in enumerate((69,72,76,81)): add(bell(m),18.42+i*.125,.22,(-1)**i*.4,.7)
for t,m in((26.1,72),(26.6,76),(27.1,79),(27.6,84),(28.6,79),(29.1,84)): add(bell(m,2.2),t,.2,0,.8)
# 현장음
def loop(y,a,g): add(y*env(len(y)/SR,.4,.5),a,g,0,.1)
t=tt(5.6); loop(nz(5.6,40,260)*(.6+.4*np.sin(2*np.pi*13*t))+.3*np.sin(2*np.pi*58*t+2*np.sin(2*np.pi*1.4*t)),0,.24)   # 굴착기 엔진
for a in(.9,2.2): [add(np.sin(2*np.pi*1180*tt(.13))*env(.13,.005,.02),a+k*.26,.05,.5,.3) for k in range(4)]                 # 후진 경고음
for i in range(6): add(pile,2.75+i*.25,.5,(-1)**i*.3,.35); add(clang(.4,.8),2.75+i*.25,.12,(-1)**i*.3,.4)               # 말뚝
loop(nz(1.5,200,1500)*(.6+.4*np.sin(2*np.pi*6*tt(1.5))),4.4,.12)                                                        # 콘크리트 타설
for i in range(40):                                                                                                    # 철골, 망치
    a=6.2+rng.random()*17; 
    if 18<a<20.4: continue
    add(clang(.4,.7+rng.random()*.8),round(a*8)/8,.035+.05*rng.random(),rng.random()*1.8-.9,.6)
d=14.; t=tt(d); loop(nz(d,250,1100)*(.5+.4*np.sin(t*.9))*np.linspace(.2,1,len(t)),11,.10)                              # 고도가 오를수록 바람
import random as _r; R=_r.Random(8)                                                                                    # 불꽃놀이: scene.py와 같은 난수열
for i in range(30):
    t0=27.0+i*.098+R.random()*.12; an=R.random(); R.uniform(35,150); R.uniform(330,900); R.uniform(55,105); a=t0+.08
    q=.9; u=tt(q); add(nz(q,60,900)*np.exp(-u*8)+.35*nz(q,2500,9000)*np.exp(-u*5)*(rng.random(len(u)//300+1).repeat(300)[:len(u)]>.72),a,.26,an*1.6-.8,.55)
L=int(2.2*SR); n=len(wet)+L; e=np.exp(-np.arange(L)/SR*2.7); out=mix.copy()
for c in(0,1): ir=band(rng.standard_normal(L),200,6000)*e; ir/=np.sqrt((ir**2).sum()); out[:,c]+=np.fft.irfft(np.fft.rfft(wet[:,c],n)*np.fft.rfft(ir,n),n)[:len(mix)]*.8
out=out[:N]; out=np.stack([band(out[:,c],26,16000) for c in(0,1)],1); out/=np.percentile(np.abs(out),99.6); out=np.tanh(out*.9)*.88; k=int(.6*SR); out[-k:]*=np.linspace(1,0,k)[:,None]
with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'soundtrack.wav'),'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes())
print('soundtrack.wav 완료')
