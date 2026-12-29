"""Soundtrack of part 3: red (low, left) and blue (high, right) take turns playing the notes of
Grieg's 'In the Hall of the Mountain King' (1875, public domain), clashes ring like blades, dead silence before the escape.  usage: duel_sound.py events.txt out.wav"""
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
SR=48000; L=open(sys.argv[1]).read().split('\n'); tl,go,T,slow=map(float,L[0].split()); ev=[tuple(map(float,l.split())) for l in L[1:] if l]; T=round(T*60)/60; LAST=10
n=int(round(T*SR)); g=np.random.default_rng(11); tt=lambda d:np.arange(int(d*SR))/SR; hz=lambda m:440*2**((m-69)/12)
class Bus:
    def __init__(s): s.dry=np.zeros((n,2)); s.wet=np.zeros((n,2))
    def add(s,x,t,a=1,pan=0,send=.2):                     # circular, so tails wrap into the start of the loop
        i=(int(round(t*SR))+np.arange(len(x)))%n; y=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*a*1.414; np.add.at(s.dry,i,y); np.add.at(s.wet,i,y*send)
def bp(x,a,b): return sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
nz=lambda t:g.standard_normal(len(t))
def kick(E):                                               # pitch-dropping body + click + noise crack, driven harder with E
    d=.22+.45*E; t=tt(d); f0=62-20*E; ph=f0*t+(150+190*E)/34*(1-np.exp(-34*t)); x=np.sin(2*np.pi*ph)*np.exp(-t*(13-7*E)); x=np.tanh(x*(1.3+2.6*E))
    x+=(.25+.55*E)*bp(nz(t),900,7500)*np.exp(-t*(70-34*E)); x+=.5*np.exp(-t*900); return x*np.minimum(1,(d-t)/.03)
def metal(E):                                              # struck ring: inharmonic partials
    d=.5+.6*E; t=tt(d); f=310-90*E; return sum(a*np.sin(2*np.pi*f*r*t+r)*np.exp(-t*(6+4*r)) for r,a in((1,.5),(2.76,.4),(5.4,.28),(8.93,.18)))*np.minimum(1,(d-t)/.03)
def note(m,b): t=tt(1.2); f=hz(m); return (np.sin(2*np.pi*f*t)*np.exp(-4.5*t)+.45*np.sin(4*np.pi*f*t)*np.exp(-6*t)+b*.4*np.sin(2*np.pi*3.93*f*t)*np.exp(-13*t)+.35*np.sin(np.pi*f*t)*np.exp(-5*t))*np.minimum(1,t/.0015)*np.minimum(1,(1.2-t)/.05)
def shatter(E,d=1.3):
    t=tt(d); x=bp(nz(t),1800,12000)*np.exp(-t*(9-3*E))*.6
    for _ in range(int(26+30*E)): f=g.uniform(1400,8500); q=g.uniform(0,.3); u=np.maximum(t-q,0); x+=.10*np.sin(2*np.pi*f*u)*np.exp(-u*g.uniform(12,42))*(t>=q)
    return x*np.minimum(1,(d-t)/.05)
def boom(f0,d,k,dr=2.): t=tt(d); return np.tanh(dr*np.sin(2*np.pi*(f0*t+f0*2.2/16*(1-np.exp(-16*t))))*np.exp(-k*t))*np.minimum(1,(d-t)/.05)
A=[47,49,50,52,54,50,54,53,49,53,52,48,52,47,49,50,52,54,50,54,59,57,54,50,54,57]; B=[54,56,58,59,61,58,61,62,58,62,61,58,61,54,56,58,59,61,58,61,62,58,62,61]
mel=[m+12 for m in A]+[m+12 for m in B]+[m+24 for m in A]+[m+24 for m in B]+[m+24 for m in A]*4
def pluck(m,b): t=tt(.9); f=hz(m); return (sum(np.sin(2*np.pi*f*k*t)*np.exp(-t*(4+2.6*k))/k**1.1 for k in range(1,8))*.8+b*.3*np.sin(2*np.pi*3.93*f*t)*np.exp(-14*t))*np.minimum(1,t/.002)*np.minimum(1,(.9-t)/.05)
def clang(E):                                              # two hard balls: bright inharmonic strike
    d=.7+.5*E; t=tt(d); return (sum(a*np.sin(2*np.pi*f*t+f)*np.exp(-t*k) for f,a,k in((1180,.5,7),(1873,.4,9),(2790,.35,12),(4130,.25,16),(6020,.2,22)))+.8*bp(nz(t),2500,12000)*np.exp(-t*60))*np.minimum(1,(d-t)/.03)
hit,bed,end=Bus(),Bus(),Bus(); duck=np.ones(n); j=0; score=[0,0]
for t,ty,r,x,near,E,st,who in ev:
    who=int(who); side=-.45 if who==0 else .45
    if ty==0:
        a=.26+.46*E; hit.add(kick(E*.9),t,a,side*.5,.05+.14*E); hit.add(metal(E),t,.05+.09*E,side,.35)
        bed.add(pluck(mel[j]-12,.3+.6*E) if who==0 else note(mel[j]+(0 if mel[j]>76 else 12),.4+.6*E),t,.34 if who==0 else .27,side,.35); j+=1
        if E>.4: hit.add(boom(46,.45,9),t,.32*E,0,.05)
    elif ty==2: hit.add(clang(E),t,.20+.13*E,0,.45); hit.add(kick(min(1,E+.2)),t,.50+.35*E,0,.15)
    elif r<LAST:
        hit.add(kick(min(1,E+.35)),t,.85,0,.2); hit.add(shatter(E),t,.38+.18*E,side,.5); hit.add(boom(40,.9,4.2),t,.60+.2*E,0,.12)
        score[who]+=1
        for q in range(2): hit.add(note(([62,69] if who==0 else [74,81])[q]+score[who],1),t+.07*(q+1),.17,side,.5)   # point jingle climbs with the score
    if t<go-1e-3:
        i=(int(t*SR)+np.arange(int(.35*SR)))%n; duck[i]=np.minimum(duck[i],1-(.40+.4*E)*np.exp(-np.arange(len(i))/SR/.09))
t0=[e[0] for e in ev if e[1]==1 and e[2]==LAST-1][0]; t=tt(tl-t0); u=t/t[-1]; bed.add((bp(nz(t),300,4000)*u**3*.24+np.sin(2*np.pi*(110*t+110*np.cumsum(u**2)/SR))*u**2*.12)*np.minimum(1,(t[-1]-t)/.01),t0,.7,0,.2)
hb=slow+.12
while hb<tl-.25:                                           # slow motion: only a heartbeat is left
    end.add(boom(48,.3,14,1.2),hb,.55,0,.02); end.add(boom(42,.3,14,1.2),hb+.17,.42,0,.02); hb+=.62
end.add(kick(1),go,1.15,0,.3); end.add(boom(33,2.6,1.5,3.),go,1.05,0,.15); end.add(shatter(1,2.2),go,.8,-.3,.8); end.add(shatter(1,2.2),go+.012,.8,.3,.8)
t=tt(1.6); end.add(bp(nz(t),60,900)*np.exp(-3*t),go,1.1,0,.4)
for i,m in enumerate([35,47,54,59,63,66,71,75,78,83] if ev[-1][7] else [35,42,47,51,54,59,63,66,71,75]): end.add(note(m,1),go+.10+.045*i,.22,(i%3-1)*.4,.8)
t=tt(1.2); end.add(bp(nz(t),500,6000)*(t/1.2)**2*np.minimum(1,(1.2-t)/.03),T-1.2,.13,0,.4)
t=np.arange(n)/SR; pad=sum(np.sin(2*np.pi*np.round(hz(m)*T*(1+k))/T*t+p)*a for m,a in((35,.05),(47,.035),(54,.02)) for k,p in((0,0),(.003,1.7))); bed.dry+=pad[:,None]
irt=tt(1.8); IR=[]
for c in range(2): q=bp(g.standard_normal(len(irt)),220,7000)*np.exp(-4*irt); IR.append(np.fft.rfft(q/np.sqrt((q**2).sum()),n))
def out(b): F=np.fft.rfft(b.wet,axis=0)*np.stack(IR,1); return b.dry+np.fft.irfft(F,n,axis=0)*.8
gate=1-.90*np.clip((t-slow)/.35,0,1)*(t<go); gate[(t>=tl+.004)&(t<go)]=0; back=np.clip((t-go)/1.2,0,1); gate=np.where(t>=go,back,gate)
hard=np.ones(n); hard[(t>=tl+.004)&(t<go)]=0
m=((out(bed)*duck[:,None]*.9+out(hit)))*gate[:,None]+out(end)*hard[:,None]
m*=1./np.percentile(np.abs(m),99.85); m=np.tanh(m*1.05); m*=.86/np.abs(m).max()
wavfile.write(sys.argv[2],SR,(m*32767).astype('i2')); print('hits',j,'length',T,'rms/s',np.round([np.sqrt((m[i*SR:(i+1)*SR]**2).mean()) for i in range(int(T))],2),'silence rms',np.sqrt((m[int((tl+.02)*SR):int((go-.01)*SR)]**2).mean()).round(4),'nan',np.isnan(m).any())
