"""설산 지형 생성 → terrain.npz (단위 m, 14km × 14km)"""
import numpy as np, ctypes, os, sys
from scipy.ndimage import gaussian_filter, zoom
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','giant-tree-film')); from scene_noise import fbm
E=ctypes.CDLL(os.environ['ERODE']); F=np.ctypeslib.ndpointer(np.float32,flags='C'); E.hydro.argtypes=[F,ctypes.c_int,ctypes.c_float,ctypes.c_long,ctypes.c_int]; E.thermal.argtypes=[F,ctypes.c_int,ctypes.c_float,ctypes.c_int]
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); S=7000.
def ridged(x,y,s,o=8,sharp=2.):
    a=1.;out=0*x;w=1.;f=s
    for k in range(o): n=1-np.abs(fbm(x*f+k*13.1,y*f-k*7.7,x*0+k*3.3,1))*1.55; n=np.clip(n,0,1)**sharp; out=out+a*n*w; w=np.clip(n*1.5,0,1); a*=.5; f*=2.07
    return out/1.9
def base(n):
    """뿔 봉우리(horn)들의 합집합: 각 봉우리는 3~5개의 면이 칼날 능선에서 만난다"""
    u=np.linspace(-S,S,n,dtype=np.float32); X,Y=np.meshgrid(u,u); wx=fbm(X/1500,Y/1500,X*0,5)*170; wy=fbm(X/1500+9,Y/1500,X*0+4,5)*170; x,y=X+wx,Y+wy; r=np.random.default_rng(21)
    H=150+150*fbm(X/1500,Y/1500,X*0+2,5)
    def horn(px,py,h,slope,ang,wob=.18):
        dx,dy=x-px,y-py; m=np.full_like(x,-1e9)
        for a in ang: a=a+r.normal(0,wob*.3); m=np.maximum(m,(dx*np.cos(a)+dy*np.sin(a))*slope*r.uniform(.82,1.2))
        m=np.maximum(m,0); return h-m*(.74+.50*np.exp(-m/600))   # 정상부는 가파르고 아래로 완만
    P=[horn(0,0,3150,1.05,(-2.05,-.85,.75,2.35))]
    P+=[horn(-1250,900,1750,.9,(-1.9,-.3,1.4,2.9)),horn(1350,800,1600,.9,(-1.4,.2,1.7,3.0))]
    for px,py,h in((-3000,1300,2250),(2900,1700,2350),(-5200,3300,2500),(5200,3600,2450),(900,3900,2500),(-1900,4300,2300),(-3300,-1500,1650),(3300,-1300,1700),(-3500,-3900,1500),(3400,-4000,1550),(5600,-400,1900),(-5700,-600,1950),(-6000,6200,2500),(3100,6100,2500)): P.append(horn(px,py,h*r.uniform(.94,1.06),r.uniform(.78,.98),np.cumsum(r.uniform(1.1,2.0,4))))
    for i in range(34):
        px,py=r.uniform(-S,S,2)
        if abs(px)<1500 and py<1200 or np.hypot(px,py)<1900: continue
        P.append(horn(px,py,r.uniform(900,1600),r.uniform(.7,.95),np.cumsum(r.uniform(1.1,2.1,4))))
    for p in P: k=90.; d=np.clip(.5+.5*(H-p)/k,0,1); H=H*d+p*(1-d)+k*d*(1-d)*.4
    H=H+(ridged(x,y,1/900.,6)-.45)*130*ss(250,900,H)
    # 빙식곡(U자곡)과 길쭉한 호수
    q=np.hypot(X+130*np.sin(Y/700),np.maximum(np.abs(Y+4900)-1500,0))+90*fbm(X/500,Y/500,X*0,4); d=np.maximum(q-560,0); lim=150+d*.10+(d/38)**2*1.0+26*fbm(X/160,Y/160,X*0,4)*ss(20,200,d); k=120.; m=np.clip(.5+.5*(lim-H)/k,0,1); H=lim*(1-m)+H*m-k*m*(1-m)
    H=H-45*ss(40,-90,q-520); return H.astype(np.float32)
if __name__=='__main__':
    import time; t=time.time(); H=np.ascontiguousarray(base(1024)); E.hydro(H,1024,2*S/1024,420000,1); E.thermal(H,1024,2*S/1024*1.35,12); print('lo',time.time()-t)
    n=2560; u=np.linspace(-S,S,n,dtype=np.float32); X,Y=np.meshgrid(u,u); H=zoom(H,n/1024,order=3)[:n,:n].astype(np.float32); sl=np.hypot(*np.gradient(gaussian_filter(H,3),2*S/n)); H+=(ridged(X,Y,1/260.,6)-.5)*70*ss(.45,1.2,sl)+fbm(X/60,Y/60,X*0,5)*7*ss(.4,1.1,sl); H=np.ascontiguousarray(H.astype(np.float32))
    E.hydro(H,n,2*S/n,2600000,2); E.thermal(H,n,2*S/n*1.6,5); print('hi',time.time()-t)
    # 눈: 완만한 곳·높은 곳에 쌓이고, 급사면은 바위가 드러난다
    g=np.hypot(*np.gradient(H,2*S/n)); conv=gaussian_filter(H,4)-H; snow=1-ss(1.30,1.95,g+.22*fbm(X/90,Y/90,X*0,5)-np.clip(conv/14,-.35,.45)); lake=80.; w=ss(108,96,H)
    sm=gaussian_filter(H,2.2); H=H*(1-snow*.72)+sm*snow*.72+snow*3.5
    np.savez(sys.argv[1],H=H,snow=snow.astype(np.float32),X0=-S,cell=2*S/(n-1),lake=np.float32(140.)); print('done',time.time()-t,H.max())
