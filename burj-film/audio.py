"""사운드트랙 합성(numpy만 사용). 120BPM, 60초. 시공 단계와 같은 시각에 효과음을 배치한다."""
import os, wave
import numpy as np
SR=44100; B=.5; D=60.; N=int(D*SR); TL=SR*3; rng=np.random.default_rng(3); mix=np.zeros((N+TL,2)); wet=np.zeros((N+TL,2))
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
# 컷 시작 시각: timeline.json과 같은 편집표
import json; TLN=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'timeline.json')))
CUT=[i/24 for i,e in enumerate(TLN) if not i or TLN[i-1]['k']!=e['k']]; at=lambda k,story: next(i for i,e in enumerate(TLN) if e['k']==k and e['t']>=story)/24
REC=at(9,18.45); FIN=CUT[11]; TOP=FIN+4.4
# 화성: 2초(한 마디)마다. 올라갈수록 음역과 밝기가 함께 오른다
P=[[45,57,60,64],[45,57,60,64],[41,53,57,60],[43,55,59,62],[45,57,60,64],[41,57,60,65],[48,55,60,64],[43,55,59,62],[45,57,60,64],
   [45,60,64,69],[41,60,65,69],[48,60,64,67],[43,59,62,67],[45,60,64,69],[41,60,65,69],[48,60,64,67,72],[43,62,67,71],[45,60,64,69,72],[41,60,65,69,72],[48,60,64,67,72],[43,62,67,71,74],[45,60,64,69,72],
   [41,60,65,69,72],[41,60,65,69,72],[43,62,67,71,74],[43,62,67,71,74],[45,64,69,72],[43,62,67,71],[41,60,65,69,72],[48,60,64,67,72,76]]
for b,c in enumerate(P):
    t=b*2.; q=min(1,b/22); add(pad(c,2.7,.8+2.3*q),t-.05 if b else 0,.12+.11*q,0,.5); add(np.sin(2*np.pi*hz(c[0]-12)*tt(2.1))*env(2.1,.05,.2),t,.2,0,0)
    if 4<=b<26:
        for i in range(16): add(saw(c[1+[0,2,1,2,0,1,2,1][i%8]%(len(c)-1)]+(12 if i%8==4 else 0),.32,1.3+5.*q),t+i*B/4,.040+.075*q,(-1)**i*.4,.3)
A0,A1,BR=CUT[4],CUT[7],CUT[8]
for i in range(int(D/B)):                                    # 북: 근접 컷에서는 가볍게, 전경에서 힘을 준다
    t=i*B; full=(A0<=t<CUT[5]) or (A1<=t<REC-.6) or (REC+.5<=t<CUT[10]); half=(CUT[1]<=t<A0) or (CUT[5]<=t<A1) or (CUT[10]<=t<FIN-.3)
    if full: add(kick,t,.60,0,.05)
    elif half and i%2==0: add(kick,t,.42,0,.05)
    if full:
        if i%2: add(clap,t,.21,0,.3)
        for q in(0,1,2,3): add(hat,t+q*B/4,.10 if q==2 else .05,.3,.05)
    elif half: add(hat,t+B/2,.06,.3,.05)
    if full and t>=A1: add(tom,t+B*.75,.2,-.4,.3); (i%4==3) and add(tom,t+B*.5,.22,.4,.3)
def rise(a,b,g=.4): d=b-a; t=tt(d); u=t/d; add(nz(d,400,9000)*u**2.6+.4*np.sin(2*np.pi*np.cumsum(90*2**(u*3))/SR)*u**2,a,g,0,.3)
rise(A0-1.5,A0,.32); rise(A1-1.4,A1,.32); rise(REC-1.9,REC,.45); rise(TOP-2.2,TOP,.45)
for t,g in((0,.8),(CUT[1],.45),(A0,.8),(A1,.7),(REC,1.),(FIN,.6),(TOP,1.)): add(boom,t,g,0,.4)
for i,m in enumerate((69,72,76,81)): add(bell(m),REC+i*.125,.22,(-1)**i*.4,.7)
for d0,m in((.1,72),(.6,76),(1.1,79),(1.6,84),(2.6,79),(3.1,84)): add(bell(m,2.2),TOP+d0,.2,0,.8)
# ── 현장음: 컷 화면과 같은 시각 ──
def loop(y,a,g,pan=0): e=env(len(y)/SR+.001,.12,.18)[:len(y)]; add(y*e,a,g,pan,.1)
R0=np.random.default_rng(21)
def engine(d,f=58,k=13): t=tt(d); return nz(d,40,260)*(.6+.4*np.sin(2*np.pi*k*t))+.35*np.sin(2*np.pi*f*t+2*np.sin(2*np.pi*1.4*t))
def servo(d,f0,f1): t=tt(d); f=f0+(f1-f0)*t/d; return (np.sin(2*np.pi*np.cumsum(f)/SR)+.4*np.sin(4*np.pi*np.cumsum(f)/SR))*env(d,.08,.12)
def wind(d,g0=.3,g1=1.): t=tt(d); return nz(d,220,1100)*(.55+.45*np.sin(t*1.7+1))*np.linspace(g0,g1,len(t))
def tick(at_,g,p=1.,pan=0.): add(clang(.22,p),at_,g,pan,.35)
def crumble(d): t=tt(d); return nz(d,120,1400)*np.clip(t/.08,0,1)*np.exp(-t*2.2)+.5*nz(d,900,5000)*np.exp(-t*3.)*(R0.random(len(t)//260+1).repeat(260)[:len(t)]>.55)
def seg(k): return CUT[k],(CUT[k+1] if k+1<len(CUT) else D)-CUT[k]
a,d=seg(0); loop(engine(d,52,11),a,.12); [add(np.sin(2*np.pi*1180*tt(.13))*env(.13,.005,.02),a+1.7+k*.26,.04,.5,.4) for k in range(4)]
a,d=seg(1); loop(engine(d),a,.30); [loop(servo(l,f,h),a+u,.05,-.2) for u,l,f,h in((.2,.9,210,330),(1.2,.7,330,250),(2.4,.6,260,340),(3.2,.7,340,220),(3.95,.6,220,340))]; add(crumble(1.5),a+1.75,.55,.1,.25); add(boom,a+1.95,.22,.1,.2); add(crumble(.7),a+3.45,.30,-.3,.2)
a,d=seg(2); loop(engine(d,44,9),a,.24,-.3); t=tt(d); loop(nz(d,300,1800)*(.5+.5*np.sin(2*np.pi*1.1*t))**2,a,.07,-.5); [tick(a+x,.07,1.2+.5*R0.random(),R0.uniform(-.5,.5)) for x in np.sort(R0.uniform(.2,d-.2,13))]
a,d=seg(3); t=tt(d); loop(np.tanh(2*np.sin(2*np.pi*142*t+.8*np.sin(2*np.pi*5*t)))*(.6+.4*np.sin(2*np.pi*.8*t)),a,.045,-.4); loop(nz(d,160,1300)*(.6+.4*nz(d,2,9)),a,.22,.1); loop(engine(d,62,15),a,.10,.5); [tick(a+x,.05,1.9,R0.uniform(.1,.7)) for x in np.arange(.2,d-.1,.31)]
a,d=seg(4); loop(wind(d,.2,.5),a,.06); [tick(a+x,.05,.7+R0.random()*.8,R0.uniform(-.8,.8)) for x in np.sort(R0.uniform(.1,d-.1,12))]
a,d=seg(5); loop(wind(d,.4,.5),a,.05); [add(clang(.4,.62),a+x,.14,-.4,.45) for x in(.55,1.05,1.55,2.55,3.05,3.55,4.3)]; [tick(a+x,.05,1.8,R0.uniform(.0,.8)) for x in np.arange(.15,d-.1,.29)]; q=tt(.9); add((np.sin(2*np.pi*3100*q)*.3+nz(.9,2500,9000)*.7)*env(.9,.05,.2),a+1.9,.05,.6,.5)
a,d=seg(6); loop(wind(d,.8,1.),a,.17); t=tt(d); loop(np.sin(2*np.pi*96*t)+.5*np.sin(2*np.pi*192*t+np.sin(2*np.pi*7*t))+.25*np.sin(2*np.pi*611*t),a,.05,.3); [add(np.sin(2*np.pi*np.cumsum(420+90*np.sin(2*np.pi*3*tt(.5))+260*tt(.5))/SR)*env(.5,.1,.25),a+x,.018,-.3,.7) for x in(.8,2.6)]
a,d=seg(7); loop(wind(d,.6,.8),a,.10)
a,d=seg(8); loop(wind(d,.8,.8),a,.13); add(clang(.5,.45),a+3.75,.16,.1,.4)
for x in(4.0,4.45): u=tt(.32); add(np.tanh(3*np.sin(2*np.pi*np.cumsum(190+520*np.clip(u/.12,0,1))/SR))*env(.32,.02,.05),a+x,.05,.3,.25)
[tick(a+x,.045,1.4,-.4) for x in(.6,1.3,2.2,2.9)]
a,d=seg(9); loop(wind(d,.8,1.),a,.11)
a,d=seg(10); t=tt(d); on=np.maximum(np.sin(t*2.1)>-.75,np.sin(t*2.1+2.4)>-.75)*1.; loop(on*(np.tanh(3*np.sin(2*np.pi*100*t))*.35+nz(d,1800,11000)*(R0.random(len(t)//90+1).repeat(90)[:len(t)]>.45)*.8),a,.075,-.2); loop(wind(d,1.,1.),a,.11)
import random as _r; R=_r.Random(8)                          # 불꽃놀이: scene.py와 같은 난수열
for i in range(30):
    t0=27.0+i*.098+R.random()*.12; an=R.random(); R.uniform(35,150); R.uniform(330,900); R.uniform(55,105); a=at(11,min(t0,29.95))+.08
    q=.9; u=tt(q); add(nz(q,60,900)*np.exp(-u*8)+.35*nz(q,2500,9000)*np.exp(-u*5)*(rng.random(len(u)//300+1).repeat(300)[:len(u)]>.72),a,.26,an*1.6-.8,.55)
L=int(2.2*SR); n=len(wet)+L; e=np.exp(-np.arange(L)/SR*2.7); out=mix.copy()
for c in(0,1): ir=band(rng.standard_normal(L),200,6000)*e; ir/=np.sqrt((ir**2).sum()); out[:,c]+=np.fft.irfft(np.fft.rfft(wet[:,c],n)*np.fft.rfft(ir,n),n)[:len(mix)]*.8
out=out[:N]; out=np.stack([band(out[:,c],26,16000) for c in(0,1)],1); out/=np.percentile(np.abs(out),99.6); out=np.tanh(out*.9)*.88; k=int(.8*SR); out[-k:]*=np.linspace(1,0,k)[:,None]
with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'soundtrack.wav'),'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes())
print('soundtrack.wav 완료')
