"""키프레임 → 색보정된 정지화면 (공용 룩)"""
import numpy as np, os
from fxutil import *; import scene_noise as sn, shots
from scipy.ndimage import gaussian_filter, zoom
def dirs(cam,W,H):
    x=(np.arange(W)+.5)/W*2-1; y=(1-(np.arange(H)+.5)/H*2)*H/W; d=cam[9:12]+x[None,:,None]*cam[12]*cam[3:6]+y[:,None,None]*cam[12]*cam[6:9]; return (d/np.linalg.norm(d,axis=-1,keepdims=True)).astype(np.float32)
def sky(d,s,t):
    S=np.array(s['sun'],np.float32); S/=np.linalg.norm(S); z=np.clip(d[...,2],0,1); mu=np.clip((d*S).sum(-1),-1,1); el=S[2]
    if s.get('night'): return night(d,t)
    low=el<.3; hor=np.float32([1.35,.72,.36] if low else [.80,.80,.78]); zen=np.float32([.16,.27,.52] if low else [.20,.36,.68]); k=np.exp(-z*(5.2 if low else 3.2))[...,None]
    side=(.55+.45*mu)[...,None] if low else 1; c=zen*(1-k)+(hor*side+np.float32([.30,.33,.48])*(1-side) if low else hor)*k
    u=d[...,0]/(z+.10); v=d[...,1]/(z+.10); n=sn.fbm(u*.55+t*.006,v*1.25,u*0+3,6); cl=np.clip((n-.02)*2.4,0,1)**1.4*np.clip(z*7,0,1)
    c=c+(cl[...,None]*(np.float32([1.5,.72,.40])*(.35+.9*np.clip(mu,0,1)**2)[...,None]+.10) if low else cl[...,None]*.45)
    g=np.float32([1,.62,.30]); return (c+g*(np.exp((mu-1)*60)*1.6+np.exp((mu-1)*9)*.30+np.exp((mu-1)*4500)*70)[...,None]).astype(np.float32)
def rot(d,a,ax=(0,.80,.60)):
    ax=np.float32(ax); c,s=np.cos(a),np.sin(a); return (d*c+np.cross(ax,d)*s+ax*(d@ax)[...,None]*(1-c)).astype(np.float32)
_st=None
def starfield():
    global _st
    if _st is None:
        r=np.random.default_rng(5); n=15000; v=r.normal(size=(n,3)); pole=np.array([.75,-.35,.55]); pole/=np.linalg.norm(pole); m=n//2; v[:m]-=(v[:m]@pole)[:,None]*pole*.86; v/=np.linalg.norm(v,axis=1,keepdims=True)
        b=.05*(1-r.random(n))**-.85; b=np.minimum(b,5); b[:m]*=.55; T=r.random(n)[:,None]; c=np.where(T<.5,np.array([1,.80,.62])+T*.4*np.array([0,1,1.6]),np.array([.75,.86,1.1])); _st=(v.astype(np.float32),b,c,pole.astype(np.float32))
    return _st
def night(d,t):
    """은하수 배경 (별은 stars_draw 에서 별도)"""
    v,b,c,pole=starfield(); q=rot(d,-.050*t); h=np.abs(q@pole); n=sn.fbm(q[...,0]*3.2,q[...,1]*3.2,q[...,2]*3.2,6); n2=sn.fbm(q[...,0]*7+4,q[...,1]*7,q[...,2]*7,6)
    band=np.exp(-(h/.17)**2)*np.clip(.55+1.5*n,.05,2); dust=np.clip(1-1.9*np.exp(-(h/.085)**2)*np.clip(n2+.32,0,1),0,1); core=np.exp(-((q-np.float32([-.42,.1,.85]))**2).sum(-1)*1.6)
    z=np.clip(d[...,2],0,1); base=np.float32([.007,.012,.024])*(1+1.6*np.exp(-z*4))[...,None]
    return (base+(band*dust)[...,None]*(np.float32([.034,.042,.066])+core[...,None]*np.float32([.10,.062,.040]))).astype(np.float32)
def stars_draw(cam,W,H,t,trail=14):
    v,b,c,_=starfield(); im=np.zeros((H,W,3),np.float32)
    for i in range(trail):
        q=rot(v,.050*(t-i*.035)); z=q@cam[9:12]; ok=z>.05; x=(q@cam[3:6])/np.where(ok,z,1)/cam[12]; y=(q@cam[6:9])/np.where(ok,z,1)/cam[12]*W/H
        X=(x*.5+.5)*W-.5; Y=(.5-y*.5)*H-.5; ok&=(X>1)&(Y>1)&(X<W-3)&(Y<H-3); xi=np.floor(X[ok]).astype(int); yi=np.floor(Y[ok]).astype(int); fx=X[ok]-xi; fy=Y[ok]-yi; B=(b[ok]*(.34*.88**i))[:,None]*c[ok]
        for a,e,w in((0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)): np.add.at(im,(yi+e,xi+a),B*w[:,None])
    im=im*(H/1080)**1.2*3.2; r=H/1080; return im+gaussian_filter(im,(1.0*r,1.0*r,0))*1.2+gaussian_filter(np.maximum(im-1,0),(5*r,5*r,0))*5
def shade(col,dep,cam,s,name,t,sm,sc,motes=True,seed=0):
    """col RGBA(선형) + 깊이 → 선형 HDR 합성"""
    H,W=dep.shape; a=np.clip(col[...,3:],0,1); d=dirs(cam,W//2,H//2); sk=sky(d,s,t); sk=zoom(sk,(H/sk.shape[0],W/sk.shape[1],1),order=1)
    if s.get('night'): sk=sk+stars_draw(cam,W,H,t)
    x=col[...,:3]+(1-a)*sk; p=list(s['fog']); p[6]=t; dd=dep
    far=np.where(a[...,0]<.5,1e4,dep).astype(np.float32); F=fog_full(far,cam,sm,sc,p,4,64,seed)
    if p[15]==0: # 숲속: 하늘 구멍은 빛을 살린다
        k=(1-a)*.35; F=np.concatenate([F[...,:3],F[...,3:]*(1-k)+k],-1)
    x=x*F[...,3:]+F[...,:3]
    if motes and p[15]==0: x=np.ascontiguousarray(x,np.float32); draw_motes(x,far,cam,sm,sc,s,t)
    return x
_m={}
def draw_motes(x,dep,cam,sm,sc,s,t):
    r=_m.setdefault('r',np.random.default_rng(9).random((9000,5)).astype(np.float32)); B=np.float32([16,16,9]); v=np.float32([.10,.05,-.035]); q=r[:,:3]*B+v*t+.28*np.sin(t*.5*(1+r[:,3:4])+r[:,:3]*40); c=cam[:3]+cam[9:12]*6
    pos=(np.mod(q-c+B/2,B)-B/2+c).astype(np.float32); br=((.25+r[:,4]**4*3.2)*(r[:,4]>.55)*np.clip((60-cam[2])/40,0,1)).astype(np.float32); k=.05 if s.get('night') else 1.; H,W=dep.shape
    L.motes(x,np.ascontiguousarray(dep),W,H,cam,sm.ctypes.data,sm.shape[0],sc,np.ascontiguousarray(pos),br,len(pos),np.float32(s['sc'])*k*1.0,.006,6.,.04)
def grade(x,expo=1.,night=False,seed=0,grain=.014,fade=1.):
    H,W=x.shape[:2]; x=x*expo; q=zoom(x,(.25,.25,1),order=1); br=np.maximum(q-.85,0); br=br/(1+br*.12); g=sum(gaussian_filter(br,(r,r,0))*w for r,w in((3,.10),(11,.09),(34,.085),(80,.05)))
    x=x+zoom(g,(H/g.shape[0],W/g.shape[1],1),order=1)*np.float32([1,.86,.70] if not night else [.9,.95,1.1])
    yy,xx=np.mgrid[0:H,0:W]; v=1-.42*np.clip(((xx/W-.5)**2*1.1+(yy/H-.5)**2*1.0)*2,0,1)**1.3; x=x*v[...,None]*.92
    x=np.clip(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14),0,1); y=x**(1/2.2)
    l=y.mean(-1,keepdims=True); y=y+(np.float32([-.012,.002,.016])*(1-l)**2+np.float32([.014,.004,-.014])*l); y=l+(y-l)*1.03
    n=np.random.default_rng(seed).normal(0,grain,(H,W,1)).astype(np.float32); y=y+n*(1-.6*l); return np.clip(y,0,1)*fade
