"""숏 설계: 카메라 / 태양 / 안개 / 키프레임 간격. 렌더와 합성이 함께 쓴다."""
import numpy as np
FPS=24
def e(t): return t*t*(3-2*t)
def mix(a,b,t): return np.asarray(a,float)*(1-t)+np.asarray(b,float)*t
def path(ks,t):
    """Catmull-Rom 스플라인"""
    ks=np.asarray(ks,float); n=len(ks)-1; x=np.clip(t,0,1)*n; i=min(int(x),n-1); u=x-i; p=lambda k:ks[k] if 0<=k<=n else (2*ks[0]-ks[1] if k<0 else 2*ks[n]-ks[n-1])
    a,b,c,d=p(i-1),p(i),p(i+1),p(i+2); return .5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3)
def approach(t): q=1-(1-t)**1.5; return ((2.6-1.2*q,-64+37*q,1.75+.1*np.sin(t*9)),(.3,0,4.0+3.6*e(t)),64,0)
def bark(t): z=1.7+5.4*e(t); return ((1.2+.9*t,-7.9+.35*t,z),(.72+.1*t,-3.5,z+.95+.5*t),50,0)
def stars(t): return ((-5-1.5*t,-17+.5*t,1.3),(0,0,37+3*t),84,0)
def look(t): return ((1.6+1.0*t,-8.6-.7*t,1.2),(-.1,-.5,48),88,.5-1.0*e(t))
def ascent(t):
    q=.10*t+.90*(e(t)); a=-1.62+1.75*q; z=2.2+74*q**1.08; r=17.5-1.5*np.sin(q*3)+7*q**3+9*e(np.clip((z-16)/24,0,1))*(1-.75*e(np.clip((z-52)/24,0,1))); return ((r*np.cos(a),r*np.sin(a),z),(0,0,z+9-15*q**2.2),72,0)
def aerial(t):
    q=1-(1-t)**1.6; a=.18-.95*q; r=34+92*q; z=76+26*q; b=a-.35; k=.30*r*e(min(1,t*1.9)); return ((r*np.cos(b),r*np.sin(b),z),(k*np.sin(b),-k*np.cos(b),70+7*q),60,0)  # 나무를 오른쪽 1/3 로 밀어 제목 자리를 만든다
def ending(t): q=e(t); return ((-3.2-.6*q,-27-9*q,1.5+.5*q),(.2,0,8.6+2.2*q),66,0)
# 안개 p: 0균일 1높이 2기준z 3감쇠 4스케일 5노이즈 6시간 7g 8최대거리 9-11태양 12-14환경 15운해 16상단 17요철 18그늘산란 19그림자지터
def P(uni,hgt,z0,fall,sc,ns,g,far,sun,amb,sea=0,top=30,rough=9,sh=.02,jit=.25): return [uni,hgt,z0,fall,sc,ns,0,g,far,*sun,*amb,sea,top,rough,sh,jit]
W=(1,.66,.36)
S={
 'approach':dict(f=approach,dur=11,step=6,sun=(-.50,.78,.62),sc=(1,.70,.42),se=15,amb=(1.0,1.2,1.5),low=(.30,.25,.20),human=1,expo=1.05,
   fog=P(.0008,.0062,1,20,26,.9,.60,240,(3.7,2.3,1.15),(.24,.32,.42))),
 'bark':dict(f=bark,dur=7,step=6,sun=(.82,-.42,.52),sc=(1,.78,.55),se=9,amb=(1.5,1.6,1.8),low=(.35,.27,.2),patch=1,expo=1.0,keep=0.,
   fog=P(.001,.006,1,18,20,.9,.4,200,(1.5,1.0,.6),(.20,.25,.30))),
 'stars':dict(f=stars,dur=8,step=16,sun=(.62,-.55,.65),sc=(.55,.70,1),se=1.1,amb=(.045,.06,.11),low=(.010,.012,.02),night=1,expo=1.6,
   fog=P(.0004,.006,1,16,26,.9,.3,240,(.055,.075,.12),(.010,.016,.032))),
 'look':dict(f=look,dur=8,step=12,sun=(-.60,.10,.80),sc=(1,.80,.55),se=15,amb=(1.0,1.2,1.5),low=(.4,.32,.24),expo=1.0,
   fog=P(.0008,.0022,1,45,22,.8,.60,130,(1.9,1.25,.7),(.12,.17,.24))),
 'ascent':dict(f=ascent,dur=14,step=4,sun=(.62,-.60,.50),sc=(1,.72,.44),se=11,amb=(1.0,1.2,1.5),low=(.32,.27,.22),expo=1.0,keep=.1,human=1,
   fog=P(.0006,.0060,1,26,28,.9,.35,420,(2.0,1.35,.8),(.24,.31,.40))),
 'aerial':dict(f=aerial,dur=16,step=8,sun=(-.276,.961,.125),sc=(1,.56,.27),se=22,amb=(2.0,1.95,2.2),low=(.75,.62,.55),expo=.95,keep=.3,half=230,
   fog=P(.00008,.0,1,30,120,.6,.62,5200,(2.1,1.15,.52),(.34,.37,.50),.05,40,13,.10,.6)),
 'ending':dict(f=ending,dur=10,step=12,sun=(-.72,.52,.52),sc=(1,.68,.38),se=16,amb=(1.0,1.15,1.45),low=(.32,.26,.2),human=1,expo=1.0,
   fog=P(.0008,.0062,1,24,26,.9,.62,260,(3.9,2.4,1.2),(.24,.30,.38))),
}
HUMAN=(2.7,-12.5)
def nkeys(s): return int(np.ceil(S[s]['dur']*FPS/S[s]['step']))+1
def key_t(s,k): return k*S[s]['step']/(S[s]['dur']*FPS)
