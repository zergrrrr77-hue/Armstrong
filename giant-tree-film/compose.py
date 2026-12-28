"""키프레임 → 24fps 1080p 합성.  python3 compose.py KEYS OUT.mp4 [시작프레임 끝프레임 W H]"""
import sys,os,subprocess,glob; os.environ.setdefault('OMP_NUM_THREADS','1')
from look import *; from timeline import *; from PIL import Image,ImageDraw,ImageFont,ImageFilter
from functools import lru_cache
FD=os.environ.get('FONTS','./fonts'); K=sys.argv[1]
KS=shots.S; SEED=dict(dur=9,sun=(-.45,.72,.55),sc=(1,.72,.42),expo=1.15,fog=shots.P(.0125,.0,1,8,6,.8,.55,13,(1.55,.90,.42),(.010,.018,.018),sh=.0,jit=.10))
@lru_cache(6)
def key(n,k): p=f'{K}/{n}_{k:03d}'; c,z=load(p+'.exr'); return c,z,np.load(p+'.npy')
@lru_cache(3)
def smap(n): return load(f'{K}/{n}_sm.exr')[1],np.load(f'{K}/{n}_sc.npy')
def camvec(f,t,A,B,u):
    """렌더와 같은 규칙으로 카메라 벡터 계산"""
    pos,look,fov,roll=f(t); pos,look=np.array(pos,float),np.array(look,float); F=look-pos; F/=np.linalg.norm(F); r=np.cross(F,[0,0,1]); r/=np.linalg.norm(r); U=np.cross(r,F); c,s=np.cos(roll),np.sin(roll); return np.array([*pos,*(r*c+U*s),*(U*c-r*s),*F,np.tan(np.radians(fov)/2)],np.float32)
_bg=None
def seed_bg(cam,W,H):
    global _bg
    if _bg is None:
        r=np.random.default_rng(3); im=np.zeros((360,1000,3),np.float32); yy,xx=np.mgrid[0:360,0:1000]; im+=np.float32([.010,.020,.017])*(1+1.6*np.exp(-((xx-330)/260)**2-((yy-60)/170)**2))[...,None]
        for i in range(70):
            x,y=r.random()*1000,r.random()**1.4*300; R=r.uniform(9,26); d=np.hypot(xx-x,yy-y); c=1.7*np.array([.9,.62,.25]) if r.random()<.35 else np.array([.35,.5,.16]); im+=np.clip((R-d)/2.5+.5,0,1)[...,None]*(1+.5*np.clip(d/R,0,1)**4)[...,None]*c*r.uniform(.015,.11)*np.exp(-((x-360)/330)**2)
        _bg=im
    ox=int(150+cam[0]*28); q=_bg[10:10+270,ox:ox+480]; return zoom(q,(H/270,W/480,1),order=1)
def shot(n,t,W,H,seed):
    if n=='seed':
        x=t*24*215/216; a=int(np.clip(np.floor(x),0,215)); lo=next(k for k in range(a,-1,-1) if os.path.exists(f'{K}/seed_{k:03d}.npy')); hi=next((k for k in range(a+1,216) if os.path.exists(f'{K}/seed_{k:03d}.npy')),lo)
        if hi-lo<=1: hi=lo; u=0
        else: u=np.clip((x-lo)/(hi-lo),0,1)
        c1,z1,m1=key(n,lo); c2,z2,m2=key(n,hi); c=c1*(1-u)+c2*u; cam=(m1*(1-u)+m2*u).astype(np.float32); z=z1
        al=c[...,3]; bl=gaussian_filter(c,(5,5,0)); far_=gaussian_filter((z>10.5).astype(np.float32),3); w=np.clip(gaussian_filter(((al>.002)&(al<.998)).astype(np.float32),4)*2.2,0,1)*np.clip(far_*2,0,1)*(1-np.clip(gaussian_filter((z<9).astype(np.float32),4)*4,0,1)); c=c*(1-w[...,None])+bl*w[...,None]
        c=zoom(c,(H/c.shape[0],W/c.shape[1],1),order=1 if H<720 else 2); z=zoom(z,(H/z.shape[0],W/z.shape[1]),order=0); a_=np.clip(c[...,3:],0,1); x=np.clip(c[...,:3],0,None)+(1-a_)*seed_bg(cam,W,H)
        sm,sc=smap(n); p=list(SEED['fog']); p[6]=t*1.5; z=np.where(a_[...,0]<.5,13,np.minimum(z,13)).astype(np.float32); F=fog_full(z,cam,sm,sc,p,4,48,seed); F=zoom(gaussian_filter(F[::4,::4],(3,3,0)),(4,4,1),order=1); x=x*F[...,3:]+F[...,:3]; x=np.ascontiguousarray(x,np.float32)
        r=np.random.default_rng(6).random((420,5)).astype(np.float32); B=np.float32([12,14,7]); q=r[:,:3]*B+np.float32([.22,.1,-.06])*t+.25*np.sin(t*.7+r[:,:3]*40); pos=(np.mod(q,B)-B/2+np.float32([0,0,2.5])).astype(np.float32); L.motes(x,z,W,H,cam,sm.ctypes.data,sm.shape[0],sc,np.ascontiguousarray(pos),(.3+r[:,4]**4*3).astype(np.float32),len(pos),np.float32([1,.75,.45]),.011,6.6,.02); return grade(x,SEED['expo'],seed=seed)
    s=KS[n]; x=t*24/s['step']; nk=shots.nkeys(n); k=int(np.clip(np.floor(x),0,nk-2)); u=float(np.clip(x-k,0,1)); A,zA,cA=key(n,k); B,zB,cB=key(n,k+1); C=camvec(s['f'],t/s['dur'],cA,cB,u)
    c,z=interp(A,zA,cA,B,zB,cB,C,u,W,H); sm,sc=smap(n); return grade(shade(c,z,C,s,n,t,sm,sc,True,seed),s['expo'],s.get('night'),seed)
@lru_cache(32)
def glyph(txt,size,font,track,col=(255,250,240)):
    f=ImageFont.truetype(f'{FD}/{font}',size); xs=[];x=0
    for ch in txt: xs.append(x); x+=f.getlength(ch)+track
    w,h=int(x-track)+240,size*2+160; m=Image.new('L',(w,h)); d=ImageDraw.Draw(m)
    if 'Cormorant' in font: 
        try: f.set_variation_by_axes([500])
        except Exception: pass
    for ch,q in zip(txt,xs): d.text((120+q,h/2),ch,font=f,fill=255,anchor='lm')
    return np.asarray(m,np.float32)/255,np.asarray(m.filter(ImageFilter.GaussianBlur(size*.42)),np.float32)/255
def put(im,txt,cx,cy,size,a,font='NanumMyeongjo-Regular.ttf',track=None,blur=0,align='c',shadow=.9):
    if a<=.003: return
    H,W=im.shape[:2]; k=H/1080; size=int(size*k); tr=(size*.16 if track is None else track*k); g,sh=glyph(txt,size,font,tr); gh,gw=g.shape; 
    if blur>.05: g=gaussian_filter(g,blur*k)
    x0=int(cx*W-(gw/2 if align=='c' else 120 if align=='l' else gw-120)); y0=int(cy*H-gh/2); X0,Y0=max(x0,0),max(y0,0); X1,Y1=min(x0+gw,W),min(y0+gh,H); 
    if X1<=X0 or Y1<=Y0: return
    g=g[Y0-y0:Y1-y0,X0-x0:X1-x0,None]*a; s=np.clip(sh[Y0-y0:Y1-y0,X0-x0:X1-x0,None]*1.5,0,1)*a*shadow; r=im[Y0:Y1,X0:X1]; r[:]=r*(1-s*.72); r[:]=r*(1-g)+g*np.float32([1,.975,.93])
sm01=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
def overlay(im,T):
    H,W=im.shape[:2]
    for a,b,txt,sz in TEXT:
        if a<T<b: f=min(sm01(a,a+.9,T),1-sm01(b-.8,b,T)); end=a>START['ending']; put(im,txt,.36 if end else .5,.90 if end else .835,sz,f,blur=(1-sm01(a,a+.9,T))*7)
    # 고도계
    u=T-START['ascent']
    if .5<u<13.7:
        z=shots.ascent(np.clip(u/14,0,1))[0][2]; z=min(83.8,z*83.8/76.2); f=min(sm01(.5,1.6,u),1-sm01(13.0,13.65,u)); x=int(W*.905); y0,y1=int(H*.20),int(H*.80); k=H/1080; w=max(1,int(1.6*k)); im[y0:y1,x:x+w]=im[y0:y1,x:x+w]*(1-.55*f)+.55*f; yc=int(y1-(y1-y0)*z/83.8); im[yc:y1,x-w:x+2*w]=im[yc:y1,x-w:x+2*w]*(1-f)+f*np.float32([1,.86,.62]); 
        for m in range(0,81,10): yy=int(y1-(y1-y0)*m/83.8); im[yy:yy+w,x:x+int(12*k)]=im[yy:yy+w,x:x+int(12*k)]*(1-.6*f)+.6*f
        put(im,f'{z:.0f} m',.888,yc/H,60,f,'CormorantGaramond[wght].ttf',2,align='r')
        for lo,hi,txt in((37,56,'여기서야 첫 번째 큰 가지가 시작된다'),(68,84.5,'아파트 약 30층 높이')):
            g=min(sm01(lo,lo+3,z),1-sm01(hi-3,hi,z) if hi<84 else 1)*f; put(im,txt,.888,yc/H+.058,32,g,align='r',track=2,shadow=1.15)
    a,b=TITLE
    if a<T<b:
        out=1-sm01(b-1.2,b,T); F=lambda d,l=1.4:sm01(a+d,a+d+l,T)*out; gx=np.clip(1-np.abs(np.linspace(0,1,W)-.27)/.36,0,1)**1.3; gy=np.clip(1-np.abs(np.linspace(0,1,H)-.48)/.46,0,1)**1.1; im*=1-(.60*F(0,2)*gx[None,:]*gy[:,None])[...,None]
        X=.075; put(im,'부피 기준, 지구에서 가장 큰 나무',X+.004,.262,31,F(0),align='l',track=6); put(im,'제너럴 셔먼',X,.375,118,F(.8,1.8),'NanumMyeongjo-ExtraBold.ttf',12,blur=(1-sm01(a+.8,a+2.6,T))*12,align='l'); put(im,'GENERAL SHERMAN',X+.005,.472,40,F(1.7),'CormorantGaramond[wght].ttf',17,align='l')
        y=int(H*.525); w=int(W*.33*sm01(a+2.2,a+4,T)); im[y:y+max(1,H//720),int(X*W)+8:int(X*W)+8+w]=im[y:y+max(1,H//720),int(X*W)+8:int(X*W)+8+w]*(1-.7*out)+.7*out
        for i,(l,v) in enumerate((('높이','83.8 m'),('둘레','31.1 m'),('줄기 부피','1,487 m³'),('나이','약 2,200년'))):
            xx=X+.004+(i%2)*.175; yy=.592+(i//2)*.098; f=F(2.6+i*.5); put(im,l,xx,yy-.024,27,f*.95,align='l',track=3); put(im,v,xx,yy+.022,43,f,'NanumMyeongjo-Regular.ttf',2,align='l')
def frame(i,W,H):
    T=i/24; im=np.zeros((H,W,3),np.float32); D=dict(ORDER)
    for n,s in START.items():
        t=T-s
        if -1e-6<=t<D[n]:
            x=shot(n,float(np.clip(t+(0 if n=='seed' else .5/24),0,D[n]-1e-3)),W,H,i); w=1.
            if n not in('seed','aerial'): w=sm01(0,XF,t+.5/24)
            im=im*(1-w)+x*w
    v=START['aerial']; im*=np.interp(T,[v-.42,v-.25,v-.021,v],[1,0,0,1]); fl=np.exp(-max(T-v,0)*1.7)*(T>=v)*.38; im=im+(1-im)*fl*np.float32([1,.93,.80])
    im*=sm01(PRE,PRE+2.2,T)*(1-sm01(END-2.2,END-.1,T)); overlay(im,T)
    if T>END-.6: put(im,'제너럴 셔먼 나무  ·  미국 캘리포니아 세쿼이아 국립공원',.5,.50,30,min(sm01(END-.4,END+.7,T),1-sm01(TOTAL-.7,TOTAL-.05,T)),track=5,shadow=0)
    return (np.clip(im,0,1)*255+.5).astype(np.uint8)
if __name__=='__main__':
    a,b,W,H=(list(map(int,sys.argv[3:]))+[0]*4)[:4] if len(sys.argv)>3 else (0,0,0,0); W=W or 1920; H=H or 1080; b=b or int(TOTAL*24)
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-preset','medium','-crf','14','-pix_fmt','yuv420p','-threads','1',sys.argv[2]],stdin=subprocess.PIPE)
    for i in range(a,b): p.stdin.write(frame(i,W,H).tobytes()); (i-a)%24==0 and print('F',i,flush=True)
    p.stdin.close(); sys.exit(p.wait())
