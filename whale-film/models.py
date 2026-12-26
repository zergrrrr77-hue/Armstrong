"""고래·배·아이 모델을 SDF로 조각하고 마칭큐브로 메시화한다.  사용: python3 models.py <작업폴더>"""
import sys, numpy as np
from scipy.interpolate import PchipInterpolator as P
from skimage.measure import marching_cubes
out=sys.argv[1]
def smin(a,b,k):
    h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def grid(lo,hi,d):
    ax=[np.arange(l,h,d,dtype=np.float32) for l,h in zip(lo,hi)]
    return np.meshgrid(*ax,indexing='ij',sparse=True)
def mesh(f,lo,d):
    v,t,_,_=marching_cubes(f.astype(np.float32),0.); return v*d+np.array(lo),t
def save(name,parts):
    V=[];T=[];M=[];o=0
    for v,t,m in parts: V.append(v);T.append(t+o);M.append(np.full(len(v),m));o+=len(v)
    V=np.concatenate(V).astype('f4');T=np.concatenate(T).astype('i4');M=np.concatenate(M).astype('i4')
    with open(f'{out}/{name}.bin','wb') as f:
        np.array([len(V),len(T)],'i4').tofile(f);V.tofile(f);T.tofile(f);M.tofile(f)
    print(name,len(V),len(T))
# ---------- 혹등고래 (코 x=+7, 꼬리 x=-7.6) ----------
d=.036; lo=(-8.3,-2.1,-6.2); hi=(7.4,1.9,6.2)
x,y,z=grid(lo,hi,d); az=np.abs(z)
u=(7-x)/14
U=[-.03,0,.02,.05,.08,.12,.17,.25,.35,.45,.55,.65,.75,.85,.93,1,1.1]
rz=P(U,[.02,.22,.42,.62,.76,.92,1.1,1.36,1.5,1.42,1.16,.82,.5,.27,.17,.12,.02])(u)
yt=P(U,[-.1,.04,.12,.22,.32,.44,.62,.93,1.15,1.2,1.08,.83,.6,.4,.24,.1,.02])(u)
yb=P(U,[-.16,-.32,-.52,-.78,-1.,-1.24,-1.46,-1.68,-1.72,-1.52,-1.12,-.76,-.48,-.3,-.19,-.1,-.04])(u)
yc=(yt+yb)/2; ry=(yt-yb)/2
q=((np.abs(y-yc)/ry)**2.15+(az/rz)**2.15)**(1/2.15)
f=(q-1)*np.minimum(ry,rz)
my=-.06-.55*np.clip((6.95-x)/2.9,0,1)**1.6
f=f+.055*np.exp(-((y-my)/.045)**2)*((x>4.05)&(x<7.2))              # 입선
th=np.arctan2(az,-(y-yc))                                             # 배 주름
pm=np.clip((x+.3)/1.5,0,1)*np.clip((6.7-x)/.6,0,1)*np.clip((my-.12-y)/.2,0,1)
f=f+.026*pm*(.5+.5*np.cos(th*46))**3
f=smin(f,(np.sqrt(((x+2.0+.55*(y-1.0))/.55)**2+((y-.98)/.42)**2+(z/.1)**2)-1)*.1,.16) # 등지느러미
def wing(s,xc,c,yy,t):  return (np.sqrt(((x-xc)/c)**2+((y-yy)/t)**2)-1)*t
# 가슴지느러미
s=(az-.95)/4.7; s1=np.clip(s,0,1)
ch=np.interp(s1,[0,.12,.35,.7,.9,1],[.5,.62,.56,.42,.27,.05]); 
le=.045*np.cos(s1*52)*(s1>.2)
fl=wing(s,2.75-1.75*s1**1.35+le,ch,-.72-.35*s1-.25*s1**2,.05+.15*(1-s1)**.8)
fl=np.maximum(fl,np.maximum(-s,s-1)*.5); f=smin(f,fl,.22)
# 꼬리지느러미
s=az/2.75; s1=np.clip(s,0,1)
ch=np.interp(s1,[0,.08,.3,.6,.85,1],[.42,.56,.58,.42,.2,.03])
fk=wing(s,-7.02-.95*s1**1.5+.12*np.sin(s1*3.1),ch,.02+.10*s1,.02+.105*(1-s1)**.7)
f=smin(f,np.maximum(fk,(s-1)*.4),.14)
# 머리 혹
rng=np.random.default_rng(3)
bumps=[(6.6-i*.42,0) for i in range(6)]+[(6.35-i*.38,.34+.045*i) for i in range(7)]+[(6.7-i*.33,None) for i in range(8)]
for bx,bz in bumps:
    ub=(7-bx)/14
    i=lambda a:float(P(U,a)(ub))
    T=float(np.interp(ub,((7-x)/14).ravel()[::-1],yt.ravel()[::-1]));B=float(np.interp(ub,((7-x)/14).ravel()[::-1],yb.ravel()[::-1]));R=float(np.interp(ub,((7-x)/14).ravel()[::-1],rz.ravel()[::-1]))
    if bz is None: by=(T+B)/2-.33*(T-B)*.6-.05; bz=R*.94
    else: by=(T+B)/2+(T-B)/2*(1-min(bz/R,.98)**2.15)**(1/2.15)
    f=smin(f,np.sqrt((x-bx)**2+(y-by)**2+(az-bz)**2)-.06,.07)
# 눈두덩
ex,ey=3.95,-.42; ub=(7-ex)/14
ez=1.0*float(np.interp(ub,((7-x)/14).ravel()[::-1],rz.ravel()[::-1]))
r=np.sqrt(((x-ex)/1.5)**2+(y-ey)**2+(az-ez+.02)**2); f=smin(f,r-.13,.12)
f=np.maximum(f,-(np.sqrt(((x-ex)/1.35)**2+((y-ey)/.8)**2+(az-ez-.13)**2)-.085))
v,t=mesh(np.broadcast_to(f,(x.size,y.size,z.size)),lo,d)
parts=[(v,t,0)]
g=.012
for sg in(1,-1):
    a=grid((-.13,)*3,(.13,)*3,g); w,tt=mesh(np.sqrt(a[0]**2+a[1]**2+a[2]**2)-.092,(-.13,)*3,g)
    parts.append((w+np.array([ex,ey,sg*(ez+.012)]),tt,7))
save('whale',parts); print('eye',ex,ey,ez)
# ---------- 배 + 아이 ----------
d=.02; lo=(-2.3,-.5,-1.0); x,y,z=grid(lo,(2.3,.9,1.0),d); az=np.abs(z)
def hull(o):
    k=np.clip(np.abs(x)/(2.05-o),0,1.2); w=(.72-o)*np.sqrt(np.clip(1-k**2.4,0,1))+1e-3
    b=-.3+o+.42*k**3; top=.28+.32*k**2.5
    return np.maximum((az/w-1)*.4+.0+np.clip((b+.32-y),0,1)**2*1.1, np.maximum(b-y,(np.abs(x)-2.05+o)*.5)),top
a,top=hull(0); b,_=hull(.055)
h=np.maximum(np.maximum(a,-b),y-top)
rim=np.maximum(np.maximum(hull(-.03)[0],-hull(.06)[0]),np.abs(y-top+.02)-.028)
seat=np.minimum(np.maximum(np.maximum(np.abs(x+1.0)-.14,np.abs(y-.12)-.025),b-.03),np.maximum(np.maximum(np.abs(x-.75)-.13,np.abs(y-.12)-.025),b-.03))
floor=np.maximum(np.abs(y+.17)-.02,b-.02)
def smooth(v,t,n=14):  # 타우빈 스무딩
    e=np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); c=np.bincount(e[:,0],minlength=len(v))[:,None]
    for i in range(n*2):
        a=np.stack([np.bincount(e[:,0],v[e[:,1],k],len(v)) for k in range(3)],1)/c; v=v+(a-v)*(.55 if i%2==0 else -.57)
    return v,t
B=[(*smooth(*mesh(np.broadcast_to(np.minimum(np.minimum(h,rim),np.minimum(seat,floor)),(x.size,y.size,z.size)),lo,d)),1)]
def cap(x,y,z,a,b,r1,r2):
    a=np.array(a,float);b=np.array(b,float);e=b-a;h=np.clip(((x-a[0])*e[0]+(y-a[1])*e[1]+(z-a[2])*e[2])/(e@e),0,1)
    return np.sqrt((x-a[0]-h*e[0])**2+(y-a[1]-h*e[1])**2+(z-a[2]-h*e[2])**2)-(r1+(r2-r1)*h)
# 등불 장대
d=.012; lo=(1.3,.2,-.3); x,y,z=grid(lo,(2.3,1.9,.3),d)
pts=[(1.72,.3,0),(1.70,.9,0),(1.74,1.35,0),(1.86,1.6,0),(2.02,1.62,0),(2.1,1.52,0)]
p=np.min([cap(x,y,z,pts[i],pts[i+1],.022,.02) for i in range(5)],0)
p=np.minimum(p,cap(x,y,z,(2.1,1.52,0),(2.1,1.44,0),.008,.008))
r=np.sqrt((x-2.1)**2+z**2)
for yy,rr,hh in((1.42,.075,.02),(1.17,.08,.018)): p=np.minimum(p,np.maximum(r-rr,np.abs(y-yy)-hh))
for k in range(4): 
    c,s_=np.cos(k*np.pi/2+.4)*.07,np.sin(k*np.pi/2+.4)*.07; p=np.minimum(p,cap(x,y,z,(2.1+c,1.17,s_),(2.1+c,1.42,s_),.007,.007))
B.append((*mesh(p,lo,d),5))
B.append((*mesh(np.maximum(r-.052,np.abs(y-1.295)-.085)+0*x,lo,d),6))
# 아이: 원점 = 발, +x 를 바라봄
d=.011; lo=(-.5,-.02,-.45); x,y,z=grid(lo,(.5,1.32,.45),d); o=np.array([-.35,-.15,0])
leg=np.minimum(cap(x,y,z,(0,.05,.075),(0,.4,.07),.055,.06),cap(x,y,z,(0,.05,-.075),(0,.4,-.07),.055,.06))
boot=np.minimum(cap(x,y,z,(-.02,.05,.08),(.08,.045,.085),.06,.05),cap(x,y,z,(-.02,.05,-.08),(.08,.045,-.085),.06,.05))
yy=np.clip((y-.3)/.55,0,1); R=.215-.115*yy**.8
coat=np.maximum(np.sqrt((x/ .92)**2+z**2)-R,np.maximum(.3-y,y-.86))*.8
arm=np.minimum(cap(x,y,z,(0,.78,.1),(.03,.5,.2),.055,.05),cap(x,y,z,(0,.78,-.1),(.03,.5,-.2),.055,.05))
coat=smin(smin(coat,arm,.05),np.sqrt(x**2+(y-.8)**2+z**2)-.115,.06)
hx,hy=-.015,1.0
head=np.sqrt((x-hx)**2+(y-hy)**2+z**2)-.135
nose=np.sqrt((x-hx-.13)**2+(y-hy-.01)**2+z**2)-.022
tl=.45 # 고개를 든 각도
nx,ny=-np.sin(tl),np.cos(tl)
hat=np.maximum(np.sqrt((x-hx)**2+(y-hy)**2+z**2)-.155,-((x-hx)*nx+(y-hy)*ny)+.03)
pom=np.sqrt((x-hx-nx*.18)**2+(y-hy-ny*.18)**2+z**2)-.05; hat=smin(hat,pom,.02)
sc=np.sqrt((np.sqrt(x**2+z**2)-.085)**2+((y-.865)/1.1)**2)-.05
sc=np.minimum(sc,smin(cap(x,y,z,(-.09,.86,.05),(-.2,.72,.09),.04,.035),cap(x,y,z,(-.2,.72,.09),(-.37,.66,.13),.035,.045),.03))
for f,m in((np.minimum(leg,boot),8),(coat,2),(smin(head,nose,.02),3),(hat,9),(sc,4)):
    v,t=mesh(np.broadcast_to(f,(x.size,y.size,z.size)),lo,d); B.append((v+o,t,m))
save('boat',B)
