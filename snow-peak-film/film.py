"""합성: python3 film.py OUT.mp4 [시작 끝]  |  python3 film.py still OUT.png t1/t2/..   (환경변수 KEYS, STORM, TERRAIN, FXLIB)"""
import sys,os,ctypes,subprocess,functools,numpy as np
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(D,'..','giant-tree-film')); sys.path.insert(0,D)
from fxutil import load,interp,L as FX; import cuts
from scipy.ndimage import gaussian_filter,zoom,maximum_filter,minimum_filter
F=np.ctypeslib.ndpointer(np.float32,flags='C'); I=ctypes.c_int; f=ctypes.c_float; S=ctypes.CDLL(os.environ['STORM'])
S.storm.argtypes=[F,I,I,F,F,I,f,F,F,F,F,F,F,I,I]; S.flakes.argtypes=[F,F,I,I,F,F,F,F,I,F,f,f,f,f,f,f,f,F,f,f]
PL=ctypes.CDLL(os.environ['PLUME']); PL.plume.argtypes=[F,I,I,F,F,F,F,I,f,F,f,f,f,F,F,F,F,I]
K=os.environ['KEYS']; W,H=1920,1080; T_=np.load(os.environ['TERRAIN']); HM=np.ascontiguousarray(T_['H'][::4,::4].astype(np.float32)); R=7000.; a32=lambda *x:np.array(x,np.float32)
@functools.lru_cache(4)
def key(n,k):
    if os.environ.get('NEAR'): import glob; k=min((int(g[-7:-4]) for g in glob.glob(f'{K}/{n}_[0-9][0-9][0-9].npy')),key=lambda j:abs(j-k))   # 미리보기: 가장 가까운 키
    p=f'{K}/{n}_{k:03d}'; c,z=load(p+'.exr'); z[c[...,3]<.02]=1e4; return c,z,np.load(p+'.npy').astype(np.float32)
def cam(n,t):
    s=cuts.C[n]; pos,look,hf=s['f'](t); T=cuts.START[n]+t*s['dur']; g=cuts.gust(T); sh=(.0016+.0030*g)*(1 if n!='summit' else .7)       # 바람에 떨리는 카메라
    p=np.array(pos,float); d=np.array(look,float)-p; d/=np.linalg.norm(d); r=np.cross(d,(0,0,1)); r/=np.linalg.norm(r); u=np.cross(r,d); d=d+r*sh*(np.sin(T*7.1)+.6*np.sin(T*12.7+1))*.6+u*sh*(np.sin(T*8.3+2)+.5*np.sin(T*15.1))*.6; d/=np.linalg.norm(d); ro=sh*1.2*np.sin(T*5.3+.7); r=np.cross(d,(0,0,1)); r/=np.linalg.norm(r); u=np.cross(r,d); r,u=r*np.cos(ro)+u*np.sin(ro),u*np.cos(ro)-r*np.sin(ro)
    return np.concatenate([p,r,u,d,[np.tan(np.radians(hf)/2)]]).astype(np.float32)
RN=np.random.default_rng(3); LAY=[(9.,6500),(30.,125000),(100.,420000)]; FL=[(np.ascontiguousarray(RN.random((n,3)).astype(np.float32)),np.ascontiguousarray(RN.random((n,3)).astype(np.float32))) for _,n in LAY]
WD=a32(-.97,.243)
def ridges(n=420,R2=2600.):
    """바람을 거슬러 올라가며 능선을 찾는다 → 눈이 날리기 시작하는 높이·거리·세기"""
    from scipy.ndimage import map_coordinates as mc
    u=np.linspace(-R2,R2,n); X,Y=np.meshgrid(u,u); h0=T_['H']; c=float(T_['cell']); sm=gaussian_filter(h0,12); sh=np.clip((h0-sm-6)/28,0,1)*np.clip((h0-1500)/700,0,1); at=lambda A,x,y:mc(A,[(y+7000)/c,(x+7000)/c],order=1)
    best=np.full(X.shape,-1e9); zc=0*X; sd=0*X; st=0*X
    for s in np.arange(0,1100,14.):
        x,y=X-WD[0]*s,Y-WD[1]*s; z=at(h0,x,y); v=z-.32*s; m=v>best; best[m]=v[m]; zc[m]=z[m]; sd[m]=s; st[m]=at(sh,x,y)[m]
    g=lambda a,k:np.ascontiguousarray(gaussian_filter(a,k).astype(np.float32)); return g(zc,.8),g(sd,.8),g(st,1.2),n,R2
ZC,SD,ST,NR,RR=ridges()
def look(n,t,g):
    """숏별 폭풍: p[] 는 storm.c 참조"""
    e=cuts.e; ld=np.array(cuts.C[n]['sun']); 
    if n=='shore':  return dict(p=[.0018,.0100*(.35+1.2*g),62,30,.50,.055*(.4+g),1.7,.085,9000,.5],c0=(.045,.070,.115),c1=(.33,.41,.52),ld=ld,wind=21,fl=(1.05,1.),cs=1.,expo=1.0,k=.50,pl=0)
    if n=='forest': o=e((t-.10)/.40)*(1-.65*e((t-.80)/.2)); return dict(p=[.00060-.00052*o,.0060*(1-.86*o)*(.5+.8*g),190,42,.48+.10*o,.012,5,.030,9000,.5],c0=(.034,.050,.080),c1=(.36,.44,.54),ld=ld,wind=20,fl=(1.,1.),cs=.55,expo=1.0,k=.50,pl=.0075)
    w=e((t-.62)/.38); return dict(p=[.00014+.0006*w,.0030*(.25+1.1*g)+.0085*w,170,110,.50-.12*w,.060*(.4+1.1*g),20,.0,9000,.35+.6*w],c0=(.022,.036,.066),c1=(.34+.16*w,.42+.16*w,.53+.16*w),ld=ld,wind=30,fl=(1.25,1.),cs=.05,expo=1.0+.25*w,k=.46,pl=.026)
def shot(n,ts):
    s=cuts.C[n]; t=float(np.clip(ts/s['dur'],0,1)); q=ts*cuts.FPS/s['step']+.17; k=min(max(int(q),0),cuts.nkeys(n)-2); u=float(min(q-k,1)); T=cuts.START[n]+ts; g=cuts.gust(T); C=cam(n,t); A=key(n,k);
    try: B=key(n,k+1)
    except Exception: B=A
    col,dep=interp(A[0],A[1],A[2],B[0],B[1],B[2],C,u,W,H); q=look(n,t,g); rgb=col[...,:3]*q['k']; l_=rgb.mean(-1,keepdims=True); rgb=rgb*np.clip(l_/.34,.05,1.6)**.55; al=np.clip(col[...,3:],0,1); dep=np.ascontiguousarray(np.where(al[...,0]<.5,1e4,dep).astype(np.float32))
    lo=np.ascontiguousarray(dep[2::4,2::4]); O=np.empty(lo.shape+(4,),np.float32); ld=a32(*q['ld']); S.storm(lo,lo.shape[1],lo.shape[0],C,HM,HM.shape[0],R,a32(*q['p'],T),WD,a32(*q['c0']),a32(*q['c1']),ld,O,72,int(T*24)*7+1); O=np.ascontiguousarray(gaussian_filter(O,(.8,.8,0)))
    if q['pl']:
        O2=np.empty_like(O); PL.plume(lo,lo.shape[1],lo.shape[0],C,ZC,SD,ST,NR,RR,WD,T+20,62.,q['pl']*(.55+.7*g),ld,a32(.62,.68,.76),a32(.22,.27,.34),O2,60); O2=gaussian_filter(O2,(.7,.7,0)); O[...,:3]+=O[...,3:]*O2[...,:3]*.75; O[...,3]*=O2[...,3]; O=np.ascontiguousarray(O)
    V=np.empty((H,W,4),np.float32); FX.upfog(O,lo,lo.shape[1],lo.shape[0],dep,W,H,V)
    yy=np.linspace(0,1,H)[:,None,None]; sky=np.array(q['c0'])*1.5*(1-yy)+(np.array(q['c0'])*.4+np.array(q['c1'])*.6)*yy; x=rgb+(1-al)*sky; x=np.ascontiguousarray((x*V[...,3:]+V[...,:3]).astype(np.float32))
    # 윤곽 계단 제거: 깊이가 끊기는 곳만 살짝 번지게 (눈보라 속 공기의 번짐)
    ld_=np.log(np.minimum(dep,1e4)); e_=(maximum_filter(ld_,3)-minimum_filter(ld_,3))>.10; m_=np.clip(gaussian_filter(e_.astype(np.float32),1.1)*1.7,0,1)[...,None]; x=np.ascontiguousarray((x*(1-m_)+gaussian_filter(x,(1.05,1.05,0))*m_).astype(np.float32))
    # 눈송이 3층
    C2=cam(n,min(t+.5/cuts.FPS/s['dur'],1.001)); sp=q['wind']*(.62+.65*g); c1=np.array(q['c1']); 
    for (B_,N_),(ps,rn),sz,fo,co,k_ in zip(LAY[::-1],FL[::-1],(.040,.0185,.0105),(40.,14.,5.),(.0,.010,.010),(.9,1.,1.)):
        S.flakes(x,dep,W,H,C,C2,ps,rn,N_,a32(WD[0]*sp,WD[1]*sp,-2.1-.9*(1-g)),B_,ts+50,(.58 if n!='summit' else .42)/cuts.FPS,sz*q['fl'][0],fo,co,k_*q['fl'][1],a32(*(c1*1.25+.30)),.55,q['cs'])
    return x*q['expo'],g
def grade(x,seed):
    bl=zoom(gaussian_filter(np.maximum(x[::4,::4]-.45,0),(9,9,0)),(4,4,1),order=1)[:H,:W]; x=x+bl*.35; x=x*1.28; a,b,c,d,e=2.51,.03,2.43,.59,.14; y=np.clip(x*.78*(a*x*.78+b)/(x*.78*(c*x*.78+d)+e),0,1)**(1/2.2)
    L_=y.mean(-1,keepdims=True); y=y-(y-L_)*.12; y=y+.085*np.sin((y-.52)*np.pi*1.0)*(y*(1-y)*4)*1.3; y=y*np.array([.985,1.,1.015]); u,v=np.meshgrid(np.linspace(-1,1,W),np.linspace(-1,1,H)); y=y*(1-.20*np.clip((u*u*.8+v*v*.7)-.25,0,1)[...,None])
    r=np.random.default_rng(seed); return np.clip(y+r.normal(0,.010,(H,W,1)),0,1)
def frame(i):
    T=i/cuts.FPS; X=None
    for n in cuts.ORDER:
        ts=T-cuts.START[n]
        if -1e-6<=ts<cuts.C[n]['dur']: a=1. if n==cuts.ORDER[0] else float(cuts.e(ts/cuts.XF)); y,_=shot(n,ts); X=y if X is None else X*(1-a)+y*a
    N_=round(cuts.TOTAL*cuts.FPS); y=grade(X,i); y=y*float(cuts.e((T+.05)/.45)); w=float(cuts.e((T-(cuts.TOTAL-.55))/.5)); y=y*(1-w)+np.array([.90,.93,.965])*w; return (y*255+np.random.default_rng(i+9).random((H,W,1))).clip(0,255).astype(np.uint8)
if __name__=='__main__':
    if sys.argv[1]=='still':
        from PIL import Image; im=[Image.fromarray(frame(int(float(t)*cuts.FPS))) for t in sys.argv[3].split('/')]; c=2; w,h=960,540; s=Image.new('RGB',(w*c,h*((len(im)+1)//c)))
        for i,m in enumerate(im): s.paste(m.resize((w,h),3),(i%c*w,i//c*h))
        s.save(sys.argv[2]); sys.exit()
    a,b=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,round(cuts.TOTAL*cuts.FPS)); p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-c:v','libx264','-crf','12','-preset','fast','-pix_fmt','yuv420p',sys.argv[1]],stdin=subprocess.PIPE)
    for i in range(a,b): p.stdin.write(frame(i).tobytes()); print(i,flush=True) if i%24==0 else 0
    p.stdin.close(); sys.exit(p.wait())
