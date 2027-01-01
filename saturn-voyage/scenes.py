"""토성 항해 — 장면/카메라 정의. 한 프레임의 바깥 풍경(선형 HDR)을 만든다."""
import ctypes as C, os
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); FPS=24; DUR=60.0
TANX=float(np.tan(np.radians(39)))              # 가로 화각 78도
F3=C.c_float*3; F9=C.c_float*9
class Params(C.Structure):
    _fields_=[('pos',F3),('R',F9),('pos2',F3),('R2',F9),('M',F9),('mpos',F3),('sunM',F3),('sunL',F3),
      ('tanx',C.c_float),('tany',C.c_float),('time',C.c_float),('sunI',C.c_float),('milky',C.c_float),('nebula',C.c_float),('planetOn',C.c_float),
      ('misc',C.c_float*16),('mode',C.c_int),('spp',C.c_int),('seed',C.c_int)]
lib=C.CDLL(os.path.join(HERE,'librender.so'))
fp=lambda a:a.ctypes.data_as(C.POINTER(C.c_float))

# ── 데이터 테이블: 카시니 탐사선이 본 구조를 따라 만든 고리 단면과 위도 띠 ──
def _tables():
    rng=np.random.default_rng(7); N=8192; r=np.linspace(1.10,2.34,N)
    def n1(f,o=5):
        s=np.zeros(N);a=.5
        for _ in range(o):
            k=int(1.24*f)+3; s+=a*np.interp((r-1.1)*f,np.arange(k),rng.uniform(-1,1,k)); f*=2.1;a*=.6
        return s
    st=lambda a,b:np.clip((r-a)/(b-a),0,1)
    tau=np.zeros(N); fine=n1(60,6); fine2=n1(250,5)
    def seg(a,b,v,e=.002):
        m=st(a-e,a+e)*(1-st(b-e,b+e)); tau[:]=tau*(1-m)+v*m
    seg(1.11,1.235,.004+.003*n1(40)); seg(1.235,1.526,np.clip(.09+.07*fine+.05*fine2,.02,1))
    for c in (1.29,1.358,1.47,1.495): seg(c-.0022,c+.0022,.9,.0006)
    seg(1.526,1.66,np.clip(1.1+.5*fine+.35*fine2,.3,5)); seg(1.66,1.95,np.clip(2.1+1.3*fine+.8*fine2,.5,5))
    seg(1.95,2.027,np.clip(.09+.10*fine2,.01,1)); seg(1.950,1.957,.01,.0008)
    seg(2.027,2.269,np.clip(.58+.12*fine+.16*fine2-.25*(r-2.027),.15,2)); seg(2.2115,2.2170,.0,.0005); seg(2.2635,2.2645,0,.0003)
    seg(2.324,2.3285,.10,.001)
    bri=np.clip(.55+.16*np.tanh(tau*1.4)+.12*fine+.13*fine2,.18,1.0); bri*=np.where(r<1.526,.62,1)*np.where((r>1.95)&(r<2.027),.62,1)
    warm=np.clip(.5+.9*n1(18,4),0,1)[:,None]
    col=(1-warm)*np.array([.96,.85,.70])+warm*np.array([.98,.77,.545])
    col=np.where(r[:,None]>2.02,col*.5+np.array([.90,.85,.78])*.5,col)
    T=np.concatenate([col*bri[:,None],tau[:,None]],1); cum=np.zeros((N+1,4)); cum[1:]=np.cumsum(T,0)
    s=np.linspace(-1,1,1024); lat=np.degrees(np.arcsin(s))
    key=[(-90,(.50,.43,.30)),(-70,(.60,.50,.33)),(-50,(.72,.58,.37)),(-38,(.66,.50,.30)),(-30,(.82,.66,.42)),(-20,(.72,.55,.33)),(-12,(.90,.75,.50)),(-4,(1,.87,.63)),
         (4,(1,.88,.65)),(10,(.90,.73,.47)),(17,(.76,.57,.33)),(24,(.88,.70,.44)),(33,(.70,.52,.31)),(42,(.80,.63,.39)),(52,(.66,.51,.32)),(62,(.72,.58,.38)),(72,(.62,.51,.35)),(90,(.56,.47,.33))]
    la=[k[0] for k in key]; B=np.stack([np.interp(lat,la,[k[1][i] for k in key]) for i in range(3)],1)
    k=90; wob=sum(a*np.interp(np.linspace(0,f,1024),np.arange(f+2),rng.uniform(-1,1,f+2)) for f,a in((34,.06),(80,.045),(190,.03)))
    B*= (1+wob)[:,None]
    return np.ascontiguousarray(cum,np.float32),np.ascontiguousarray(B,np.float32)
RC,BT=_tables(); 
# 누적합은 정밀도를 위해 평균을 빼지 않아도 8192개 범위에서 충분
lib.setTables(fp(RC),fp(BT))

nz=lambda v:np.asarray(v,float)/np.linalg.norm(v)
ease=lambda u:(lambda x:x*x*x*(x*(6*x-15)+10))(np.clip(u,0,1))
lerp=lambda a,b,t:np.asarray(a,float)+(np.asarray(b,float)-np.asarray(a,float))*t
smooth=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def basis(f,up=(0,0,1),roll=0.):
    f=nz(f); r=nz(np.cross(f,up)); u=np.cross(r,f); c,s=np.cos(roll),np.sin(roll)
    return np.array([c*r+s*u,-s*r+c*u,f])            # 행 = right, up, fwd
def dirv(az,el):
    a,e=np.radians(az),np.radians(el); return np.array([np.cos(e)*np.sin(a),np.cos(e)*np.cos(a),np.sin(e)])
def wob(t,seed,f=.5):                                 # 부드러운 손떨림
    return sum(np.sin(t*f*k*2*np.pi*.37+seed*(3.1+k))/k for k in(1,2.3,4.1))/1.7
def path(keys,t):                                     # (시간, 값) 캣멀롬 보간
    T=np.array([k[0] for k in keys],float); V=np.array([np.atleast_1d(k[1]) for k in keys],float)
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(T,V,axis=0)(np.clip(t,T[0],T[-1]))
I3=np.eye(3)
SUNM=nz([.80,-.45,.36])
# 장면: 이름, 시작, 끝
CUTS=[('drift',0,5.2),('rocks',5.2,9.2),('cruise',9.2,12.4),('arrive',12.4,20),('rings',20,30),('hex',30,36),('dive',36,46),('moon',46,49.6),('land',49.6,54.4),('walk',54.4,60.01)]
FORCE=None                                             # 전환 구간에서 장면을 고정
def scene_at(t):
    if FORCE is not None: n,a,b=CUTS[FORCE]; return n,t-a,b-a
    for n,a,b in CUTS:
        if t<b: return n,t-a,b-a
    return CUTS[-1][0],t-CUTS[-1][1],CUTS[-1][2]-CUTS[-1][1]

def cam(name,t,D):
    """반환: dict(pos, R(선체 시선), 각종 파라미터)"""
    u=t/D; g=dict(mode=0,M=I3,mpos=[30,0,5],sunM=SUNM,sunL=SUNM,sunI=1.,milky=1.,nebula=0.,planet=1.,misc=[0.]*16,stars=1.,pos=[0,0,0],motes=None,warp=0.); m=g['misc']
    if name=='drift':
        g.update(planet=0,nebula=1.,pos=[30,0,5],sunM=nz([.1,-1,.2]),sunL=nz([.1,-1,.2]))
        g['R']=basis(lerp([.93,.16,.06],[.80,.47,.20],u),roll=-.16+.14*u)
    elif name=='rocks':
        L=nz([.62,.75,.30]); g.update(mode=2,planet=0,nebula=.45,sunM=L,sunL=L,milky=.8)
        m[:7]=[70.,1e5,.24,0,1500.,.05,1.]; m[12]=.22
        g['pos']=[11+6*np.sin(t*.5),-400+t*26,18+3*np.sin(t*.7)]; g['R']=basis([.10+.10*u,1,-.02+.05*u],roll=.16*np.sin(t*.9))
        g['motes']=dict(n=900,box=60,size=.0012,col=[.5,.5,.52])
    elif name=='cruise':
        g.update(planet=0,nebula=.35,pos=[30,0,5],warp=float(smooth(.1,1.7,t)*(1-.0*t)),sunM=nz([.1,-1,.2]),sunL=nz([.1,-1,.2])); g['R']=basis([-.95,.18,-.10],roll=.03*np.sin(t*3))
    elif name=='arrive':
        d=4.3+150*np.exp(-t*2.6)+2.5*(1-ease(t/D)); a=np.radians(-112+26*ease(u*.9)); el=np.radians(11+7.*ease(u))
        p=d*np.array([np.cos(el)*np.cos(a),np.cos(el)*np.sin(a),np.sin(el)]); g['pos']=p
        g['R']=basis(-p+np.array([0,0,-.62])*min(d,6)/5,roll=.20-.10*ease(u))
    elif name=='rings':
        z=path([(0,150),(2.2,95),(4.6,20),(6.4,2),(8,-3),(10,5)],t)[0]; y=34*t+1.5*t*t
        g.update(mode=1,mpos=[0,-1.78,0],sunM=nz([.42,.80,.30]),sunL=nz([.42,.80,.30]),milky=.5,stars=.5); g['pos']=[10*np.sin(t*.55),y,z]
        # 로컬 +y 는 고리 접선 방향, 토성은 왼쪽 앞에 걸린다
        g['mpos']=[1.50,-1.12,0]
        m[:8]=[17.,34.,.60,.0009,900.,.035,0.,1.6e-4]; sd=nz([-1.50,1.12,0.]); m[8:12]=[*sd,.13]
        pit=path([(0,-.16),(2.4,-.15),(4.8,-.07),(6.6,0.02),(10,.035)],t)[0]
        g['R']=basis([-.34+.10*np.sin(t*.45),1,pit],roll=.10*np.cos(t*.62)-.02)
        g['motes']=dict(n=5200,box=42,size=.0011,col=[.95,.88,.78],slab=40)
    elif name=='hex':
        a=np.radians(200+22*u); c=np.radians(lerp(33,17,ease(u*.95))); r=float(lerp(1.62,1.36,ease(u))); p=r*np.array([np.sin(c)*np.cos(a),np.sin(c)*np.sin(a),np.cos(c)])
        tg=np.array([0,0,.90])+.05*nz([np.cos(a+2),np.sin(a+2),0]); S=nz([.92,-.25,.36]); g.update(pos=p,sunM=S,sunL=S,milky=.5,stars=.5); m[15]=1
        g['R']=basis(tg-p+np.array([0,0,float(lerp(-.14,-.27,u))]),up=(0,0,1),roll=.14*np.cos(t*.5))
    elif name=='dive':
        la=np.radians(24); M=np.array([[0,-np.sin(la),np.cos(la)],[1,0,0],[0,np.cos(la),np.sin(la)]])
        L=nz([.55,-.80,.36]); z=path([(0,52),(1.8,27),(3.4,9),(5.0,0),(6.3,-22),(7.6,-45),(10,-50)],t)[0]
        g.update(mode=3,M=M,mpos=[np.cos(la)*1.002,0,np.sin(la)*1.002],sunL=L,sunM=M@L,stars=0,milky=0)
        g['pos']=[14+6*np.sin(t*.6),-16*t,z]; pit=path([(0,-.30),(2,-.24),(4,-.10),(5.2,-.34),(6.8,-.30),(8,.07),(10,.13)],t)[0]
        g['R']=basis([.16*np.sin(t*.5)+.08,-1,pit],roll=.24*np.sin(t*.75+.4)); m[4]=float(.0060-.0022*(1-smooth(-44,-14,z)))
        f=0; lp=[0,0,-60]
        for k,(a0,px,py) in enumerate([(5.9,-28,-70),(7.35,40,-62),(8.25,-16,-46),(9.1,22,-80)]):
            x=t-a0
            if 0<=x<.75:
                f=(np.exp(-x*9)+.75*np.exp(-((x-.17)/.045)**2)+.5*np.exp(-((x-.33)/.06)**2)); lp=[g['pos'][0]+px,g['pos'][1]+py,-62+6*(k%2)]
        m[0:3]=lp; m[3]=4.2*f; g['flash']=f
    elif name=='moon':
        # 로컬 남극=-z. 토성은 멀리 배경에
        a=np.radians(lerp(-32,-14,u)); d=float(lerp(5.6,3.3,ease(u*.85+.08))); el=np.radians(lerp(-15,-24,u)); p=d*np.array([np.cos(el)*np.sin(a),-np.cos(el)*np.cos(a),np.sin(el)])
        M=np.array([[0,-1,0],[1,0,0],[0,0,1.]]); M=M@np.array([[1,0,0],[0,np.cos(.10),-np.sin(.10)],[0,np.sin(.10),np.cos(.10)]])
        L=nz([-.90,-.10,-.16]); g.update(mode=5,pos=p,M=M,mpos=[3.95,0,.10],sunL=L,sunM=M@L,milky=.7,stars=.8); m[8:12]=[*nz([0,1,.05]),.07]
        g['R']=basis(np.array([.45,0,-.78])-p,roll=.14-.16*u)
    else:
        M=np.array([[0,-1,0],[1,0,0],[0,0,1.]]);    # 로컬 +y 가 토성 방향
        tl=.25; M=M@np.array([[1,0,0],[0,np.cos(tl),np.sin(tl)],[0,-np.sin(tl),np.cos(tl)]])   # 토성 중심이 지평선 약간 위
        ro=.42; M=M@np.array([[np.cos(ro),0,np.sin(ro)],[0,1,0],[-np.sin(ro),0,np.cos(ro)]])   # 고리면을 비스듬히
        L=nz([-.88,.30,.235]); g.update(mode=4,M=M,mpos=[3.95,0,.045],sunL=L,milky=.55,stars=.7); g['sunM']=M@L
        m[8:12]=[*nz([0,1,.13]),.10]; m[12]=.55; m[13]=-1750; m[14]=1.15
        if name=='land':
            z=path([(0,330),(1.6,120),(2.8,38),(3.7,9),(4.2,5.2),(4.8,5.0)],t)[0]; y=path([(0,-760),(1.6,-250),(2.8,-70),(3.8,-6),(4.3,0),(4.8,0)],t)[0]
            g['pos']=[path([(0,-60),(2.5,-14),(4.2,0),(4.8,0)],t)[0],y,z]; pit=path([(0,-.14),(1.5,-.10),(3,-.03),(4.2,.045),(4.8,.05)],t)[0]
            g['R']=basis([-.22+.05*u,1,pit],roll=.10*(1-smooth(0,3,t))*np.cos(t*1.3))
            g['dust']=float(smooth(2.7,3.6,t)*(1-.75*smooth(4.1,4.8,t)))
        else:
            e=ease((t-.5)/3.6); g['pos']=[0,0,1.78+.010*np.sin(t*4.2)]; g['R']=basis(dirv(float(lerp(33,-11,e)),float(lerp(3.,10.,e))),roll=.006*np.sin(t*1.9))
    return g

# ── 별 목록 (고정 시드) ──
_r=np.random.default_rng(3); _N=26000; SD=_r.normal(size=(_N,3)); 
_ax=nz([.36,.28,.89]); _k=_r.random(_N)<.5; SD[_k]-=_ax*(SD[_k]@_ax)[:,None]*.80      # 은하수 쪽에 더 몰림
SD/=np.linalg.norm(SD,axis=1)[:,None]
_b=.055*(_r.random(_N)+1e-4)**(-.62); _b=np.minimum(_b,7.); _c=np.array([[.62,.74,1],[.85,.9,1],[1,.97,.9],[1,.84,.62],[1,.66,.45]])[np.minimum((_r.random(_N)**1.3*5).astype(int),4)]
SC=(_c*_b[:,None]).astype(np.float32); SS=(.62+.30*np.log1p(_b)).astype(np.float32)
MP=_r.random((9000,3)); MR=_r.random(9000)
def proj(v,R,W,H):
    q=v@R.T; z=np.where(q[:,2]>1e-4,q[:,2],np.nan); return np.stack([(q[:,0]/z/TANX*.5+.5)*W,(.5-q[:,1]/z/(TANX*H/W)*.5)*H],1),q[:,2]
def _splat(img,a,b,c,s,useA):
    ok=np.isfinite(a).all(1)&np.isfinite(b).all(1); ok&=(np.abs(a)<2e4).all(1)&(np.abs(b)<2e4).all(1)
    a,b,c,s=[np.ascontiguousarray(x[ok],np.float32) for x in(a,b,c,s)]
    if len(a): lib.splat(fp(a),fp(b),fp(c),fp(s),len(a),fp(img),img.shape[1],img.shape[0],int(useA))

def head(t,name):
    """조종사 머리 움직임(라디안): yaw, pitch, roll"""
    k=dict(rings=1.3,dive=1.9,land=1.2,walk=.5).get(name,1.)
    y,p,r=.011*wob(t,1,.35)*k,.008*wob(t,2,.4)*k,.006*wob(t,5,.3)*k
    if name=='dive': # 난기류
        a=smooth(37.2,39,t)*(1-.55*smooth(44,46,t)); p+=.0045*a*np.sin(t*41)*np.sin(t*7.3); y+=.003*a*np.sin(t*53+1)
    if name=='land': p+=.016*np.exp(-max(t-53.75,0)*7)*np.sin(max(t-53.75,0)*38)*(t>53.75)
    return y,p,r
def rot_head(h):
    y,p,r=h; cy,sy,cp,sp,cr,sr=np.cos(y),np.sin(y),np.cos(p),np.sin(p),np.cos(r),np.sin(r)
    Y=np.array([[cy,0,-sy],[0,1,0],[sy,0,cy]]);X=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]]);Z=np.array([[cr,sr,0],[-sr,cr,0],[0,0,1]])
    return Z@X@Y     # 행=머리 기준 축을 선체 기준(right,up,fwd)으로 표현
def full_cam(t):
    n,lt,D=scene_at(t); g=cam(n,lt,D); Hd=rot_head(head(t,n)); g['R']=np.asarray(g['R'],float); g['Rv']=Hd@g['R']; g['Hd']=Hd; return n,lt,g
def render_bg(t,W,H,spp,seed=0,shutter=.5):
    n,lt,g=full_cam(t); dt=shutter/FPS; n2,_,g2=full_cam(min(t+dt,next(b for m,a,b in CUTS if m==n)-1e-4))
    P=Params(); P.pos=F3(*g['pos']);P.pos2=F3(*g2['pos']);P.R=F9(*g['Rv'].ravel());P.R2=F9(*g2['Rv'].ravel());P.M=F9(*np.ravel(g['M']));P.mpos=F3(*g['mpos']);P.sunM=F3(*g['sunM']);P.sunL=F3(*g['sunL'])
    P.tanx=TANX;P.tany=TANX*H/W;P.time=t;P.sunI=g['sunI'];P.milky=g['milky'];P.nebula=g['nebula'];P.planetOn=g['planet'];P.misc=(C.c_float*16)(*[float(x) for x in g['misc']]);P.mode=g['mode'];P.spp=spp;P.seed=seed
    img=np.zeros((H,W,4),np.float32); lib.render(C.byref(P),fp(img),W,H); k=W/1920
    # 별 (항성 방향은 토성 좌표계 기준)
    if g['stars']>0:
        M=np.asarray(g['M']); S=SD@M      # 토성계 -> 로컬
        a,_=proj(S,g['Rv'],W,H); b,_=proj(S,g2['Rv'],W,H)
        w=g['warp']; cc=SC*g['stars']
        if w>0: # 순항 구간: 시선 중심에서 바깥으로 흐름
            c0=np.array([W*.5,H*.47]); a=c0+(a-c0)*(1+.05*w); b=c0+(a-c0)*(1+.05*w+.27*w*w); cc=cc*(1+7*w*w)
        _splat(img,a,b,cc,SS*max(k,.55),1)
    if g['warp']>0:
        w=g['warp']; n_=2600; q=MP[:n_]; z=((q[:,2]*60-lt*lt*14)%60)+.8; A=np.stack([(q[:,0]-.5)*90,(q[:,1]-.5)*60,z],1); dz=.9*w*w+.01
        f=lambda A:np.stack([(A[:,0]/A[:,2]/TANX*.5+.5)*W,(.47-A[:,1]/A[:,2]/(TANX*H/W)*.5)*H],1)
        B=A.copy();B[:,2]+=dz; c=np.stack([.55+.45*MR[:n_],.72+.2*MR[:n_],1.0*np.ones(n_)],1)*(w*6*np.exp(-z/26))[:,None]
        _splat(img,f(A),f(B),c,np.clip(14/z,.7,2.4)*k,0)
    mo=g['motes']
    if mo: # 창밖을 스치는 먼지 입자
        bx=mo['box']; n_=mo['n']; o=np.asarray(g['pos'],float); rel=((MP[:n_]*bx-o+bx/2)%bx)-bx/2; d=rel; o2=np.asarray(g2['pos'],float)
        pa,za=proj(rel,g['Rv'],W,H); pb,zb=proj(rel-(o2-o),g2['Rv'],W,H); z=np.maximum(np.minimum(za,zb),.3); dist=np.linalg.norm(rel,axis=1)
        if 'slab' in mo: dn=np.exp(-((rel[:,2]+o[2])/mo['slab'])**2)
        else: dn=np.ones(n_)
        fade=np.clip(1-dist/(bx/2),0,1)**.7*smooth(1.,4.,z)*dn; rad=np.clip((.006+.02*MR[:n_]**4)/z*W/(2*TANX),.55,5*k)
        col=np.asarray(mo['col'])*(fade*(.25+1.1*MR[:n_]**3))[:,None]; ph=.5+1.6*np.clip((rel@np.asarray(g['sunL']))/np.maximum(dist,.1),0,1)**3
        _splat(img,pa,pb,col*ph[:,None],rad,0)
    g.update(name=n,lt=lt); s,_=proj((np.asarray(g['sunM'])@np.asarray(g['M']))[None],g['Rv'],W,H); g['sunpx']=s[0]
    return img,g
