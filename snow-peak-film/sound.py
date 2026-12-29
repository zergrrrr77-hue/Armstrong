"""눈보라 소리 + 오리지널 음악 합성 (샘플 없음): python3 sound.py out.wav"""
import re,sys,os,types,numpy as np
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D); import cuts
src=open(os.path.join(D,'..','giant-tree-film','score.py')).read().split('# ---- 자연음 ----')[0]; m_=types.ModuleType('timeline'); m_.START={}; m_.END=m_.TOTAL=cuts.TOTAL; sys.modules['timeline']=m_; exec(src)
from scipy.ndimage import gaussian_filter1d
t=np.arange(N)/R; g=np.interp(t,np.arange(0,17,.05),[cuts.gust(x) for x in np.arange(0,17,.05)]); W2=rng.normal(0,1,(N,2)); F_,P_,U=cuts.START['forest'],cuts.START['summit'],cuts.TOTAL
lvl=np.interp(t,[0,.7,F_,F_+1.6,F_+3.2,P_,P_+.5,U-1.1,U-.35,U+.6],[0,.85,.9,.55,.6,.85,1.15,1.35,.35,0])
body=flt(W2,45,260,1)*1.5+flt(W2,220,900,1)*(.25+.75*g)[:,None]; hiss=flt(rng.normal(0,1,(N,2)),2600,9500,1)*(.15+.85*g**2)[:,None]
def whistle(f0_,amp,ph):                                   # 능선과 가지를 스치는 휘파람: 돌풍 세기에 따라 음이 오르내린다
    from numpy.fft import rfft,irfft
    f=f0_*(1+.42*(g-.5)+.05*np.sin(t*3.1+ph)+.02*np.sin(t*7.7+ph)); n=gaussian_filter1d(rng.normal(0,1,N),R/150.)*np.sqrt(R/150.)*1.9; return np.sin(2*np.pi*np.cumsum(f)/R+ph)*n*amp*np.clip(g-.25,0,1)**1.4
wh=sum(np.stack([whistle(f,a,p)*(1-q)/2,whistle(f,a,p)*(1+q)/2],1) for f,a,p,q in((410,.55,0,-.5),(655,.34,2,.6),(980,.16,4,-.2),(240,.6,1,.2)))
mixb+=(body*.16+hiss*.045+wh*.20)*lvl[:,None]; wet+=wh*.12*lvl[:,None]
# 음악: 낮은 드론 → 봉우리가 드러나며 차오르고 → 정상에서 터진 뒤 흰빛 속으로
strings(31,0,F_+1.8,.16,1.2,1.6,420,5); strings(43,.2,F_+1.4,.11,1.5,1.5,700); strings(62,1.2,3.6,.055,1.4,1.4,1500); strings(58,2.6,2.8,.055,1.2,1.2,1500)
boom(F_+.75,.40,40); [strings(m,F_+.3,P_-F_+.6,k,1.5,.9,2400) for m,k in((39,.16),(51,.12),(58,.10),(63,.09),(67,.08),(70,.07))]; [choir(m,F_+.6,P_-F_+.3,.13,1.6,.9,'o') for m in(58,63,67)]; [piano(m,F_+d,.20,p) for d,m,p in((.9,75,-.3),(1.9,79,.3),(2.7,82,0),(3.4,87,.2))]
riser(P_-1.7,1.85,.17); boom(P_+.12,.85,38,5); boom(P_+.18,.4,55,3); X=U-P_
[strings(m,P_+.05,X+.4,k,.25,1.5,3000) for m,k in((36,.17),(48,.14),(55,.11),(60,.10),(67,.09),(72,.08),(75,.07),(79,.05))]; [choir(m,P_+.1,X,.19,.5,1.6,'a') for m in(60,67,72,75)]; brass(36,P_,4.6,.55); brass(48,P_,4.6,.45); brass(55,P_+.1,4.3,.34)
strings(91,U-2.6,2.9,.05,1.2,1.4,6000)
T=np.arange(int(2.6*R))/R; ir=rng.normal(0,1,(len(T),2))*np.exp(-T*2.4)[:,None]; ir=flt(ir,160,5200,1); ir/=np.sqrt((ir**2).sum(0)); w_=np.stack([fftconvolve(wet[:,c],ir[:,c])[:N] for c in(0,1)],1)
x=flt(mixb+w_*.55,28,None)[:int(round(cuts.TOTAL*cuts.FPS))*R//cuts.FPS]; n=len(x); x*=np.minimum(np.arange(n)/(.35*R),1)[:,None]; x[-int(.45*R):]*=np.cos(np.linspace(0,np.pi/2,int(.45*R)))[:,None]
x/=np.percentile(np.abs(x),99.7); x=np.tanh(x*.95)/np.tanh(1.2)*.86; x*=min(1,.89/np.abs(x).max()); wavfile.write(sys.argv[1],R,(x*32767).astype(np.int16)); print('sec',n/R,'rms per sec',[round(float(20*np.log10(np.sqrt((x[i*R:(i+1)*R]**2).mean())+1e-9)),1) for i in range(int(n/R))])
