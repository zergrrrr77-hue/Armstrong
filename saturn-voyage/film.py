"""토성 항해 — 합성/색보정/HUD. 사용: python3 film.py frames <출력폴더> <시작프레임> <끝프레임> [간격] | still <파일> <초...>"""
import sys,os,time
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
import scenes as S
cv2.setNumThreads(1)
W,H=1920,1080; FPS=24; N=1440; AS=os.environ.get('ASSETS',os.path.join(S.HERE,'assets')); K=1.035; TX=S.TANX; TY=TX*H/W
sm=S.smooth; lerp=S.lerp
SPP=dict(drift=6,rocks=12,cruise=4,arrive=10,rings=14,hex=8,dive=1,moon=8,land=3,walk=3)
# ── 정지 에셋 불러오기 (EXR -> 잡음 정리 -> npy 캐시) ──
def asset(n):
    c=f'{AS}/{n}.npy'
    if os.path.exists(c): return np.load(c).astype(np.float32)
    import OpenEXR
    ch=OpenEXR.File(f'{AS}/{n}.exr').channels(); a=[ch[q].pixels for q in ch][0].astype(np.float32).copy()
    if n!='mask':
        x=np.ascontiguousarray(a[...,:3]); md=cv2.merge([cv2.medianBlur(x[...,i],3) for i in range(3)]); l=x.sum(2);lm=md.sum(2); ff=l>lm*1.6+.02
        if n!='ship' : x[ff]=md[ff]
        y=np.log1p(x*40); 
        for _ in range(2): y=cv2.bilateralFilter(y,5,.20 if n!='ship' else .08,1.6)
        a[...,:3]=np.expm1(y)/40
    np.save(c,a.astype(np.float16)); return a
_c={}
def A(n):
    if n not in _c:_c[n]=asset(n)
    return _c[n]
_f={}
def font(sz,w='Regular',serif=False):
    k=(sz,w,serif)
    if k not in _f: _f[k]=ImageFont.truetype(f"/usr/share/fonts/opentype/noto/Noto{'Serif' if serif else 'Sans'}CJK-{w}.ttc",sz,index=1)
    return _f[k]
# ── 화면 좌표계 변환: 최종 픽셀 -> 조종석 배면 이미지 픽셀 ──
def Kmat(w,h,tx): ty=tx*h/w; return np.array([[w/2/tx,0,w/2],[0,-h/2/ty,h/2],[0,0,1.]])
KF=Kmat(W,H,TX)
def hom(R_from,w,h,tx): # R_from: 원본 카메라 기저(행) x 화면 카메라 기저(열)
    return Kmat(w,h,tx)@R_from@np.linalg.inv(KF)
def warp(im,M,flags=cv2.INTER_LINEAR): return cv2.warpPerspective(im,M,(W,H),flags=flags|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE if im.ndim==3 and im.shape[2]==4 else cv2.BORDER_CONSTANT)
# ── 반복 가능한 잡음 타일 ──
def tile(n,seed,b):
    r=np.random.default_rng(seed); f=np.fft.fftfreq(n); k=np.hypot(*np.meshgrid(f,f)); k[0,0]=1; x=np.real(np.fft.ifft2(np.fft.fft2(r.normal(size=(n,n)))*k**-b*(k>1/n*1.5))); x/=x.std(); return x.astype(np.float32)
TL=tile(512,5,1.5); GR=np.random.default_rng(1).normal(size=(H+200,W+200)).astype(np.float32); GR=cv2.GaussianBlur(GR,(0,0),.7); GR/=GR.std()
_sc=np.zeros((H,W),np.float32); _r=np.random.default_rng(9)
for _ in range(260):
    x,y=_r.uniform(0,W),_r.uniform(0,H); a=_r.uniform(0,np.pi); l=_r.uniform(10,70); cv2.line(_sc,(int(x),int(y)),(int(x+l*np.cos(a)),int(y+l*np.sin(a))),float(_r.uniform(.1,.45)),1,cv2.LINE_AA)
for _ in range(700): cv2.circle(_sc,(int(_r.uniform(0,W)),int(_r.uniform(0,H))),1,float(_r.uniform(.15,.8)),-1,cv2.LINE_AA)
SMUDGE=_sc+.10*np.clip(cv2.resize(TL,(W,H),interpolation=cv2.INTER_CUBIC)+.3,0,2)
YY,XX=np.mgrid[0:H,0:W].astype(np.float32)
CY=(.36,.86,1.); AM=(1.,.62,.22); WH=(.86,.93,1.); RD=(1.,.22,.12)
def c8(c,a=1.): return tuple(int(255*min(1,x*a)) for x in c)
def txt(d,xy,s,sz,c=WH,a=1.,w='Regular',an='la',serif=False): d.text(xy,s,font=font(sz,w,serif),fill=c8(c,a),anchor=an)
# ── 계기 화면 ──
def state(t):
    """장면별 표시 값"""
    n,lt,Dd=S.scene_at(t); u=lt/Dd
    if n=='drift': return n,lt,'자유 표류','항해 1,127일째',None
    if n=='rocks': return n,lt,'암석 지대 통과','자동 회피 작동',None
    if n=='cruise': return n,lt,'순항 가속','목적지 토성',None
    if n=='arrive': g=S.cam(n,lt,Dd); return n,lt,'토성 접근',f"거리 {int(np.linalg.norm(g['pos'])*60268/1000)*1000:,} km",'토성'
    if n=='rings': z=S.cam(n,lt,Dd)['pos'][2]; return n,lt,'B 고리 진입' if z>25 else 'B 고리 통과 중',f"고리면까지 {abs(z):.0f} m",None
    if n=='hex': return n,lt,'북극 육각형 폭풍','북위 78°  ·  폭 약 30,000 km',None
    if n=='dive': z=S.cam(n,lt,Dd)['pos'][2]; return n,lt,'대기 강하',f"구름 기준면 {z:+.0f} km",None
    if n=='moon': return n,lt,'엔셀라두스 접근','남극 물기둥 관측','엔셀라두스'
    if n=='land':
        z=S.cam(n,lt,Dd)['pos'][2]-5; return n,lt,('착륙 강하' if z>.25 else '착륙 완료'),(f"고도 {z:.0f} m" if z>.25 else '엔진 정지'),None
    return n,lt,'','',None
def screens(t):
    n,lt,a,b,_=state(t); o={}
    def new(w,h): im=Image.new('RGB',(w,h),(3,9,13)); return im,ImageDraw.Draw(im)
    # 가운데: 토성계 지도
    im,d=new(760,420); cx,cy=430,215
    for x in range(0,760,38): d.line((x,0,x,420),fill=(6,20,26))
    for y in range(0,420,38): d.line((0,y,760,y),fill=(6,20,26))
    for r,c in((70,.35),(84,.55),(98,.75),(112,.5),(170,.25),(212,.25),(262,.2)): d.ellipse((cx-r,cy-r*.42,cx+r,cy+r*.42),outline=c8(AM if r<120 else CY,c),width=2)
    d.ellipse((cx-44,cy-41,cx+44,cy+41),fill=(16,13,8),outline=c8(AM),width=3)
    for k in range(-2,3): h=k*14; w_=np.sqrt(max(44**2-(h*1.07)**2,0)); d.line((cx-w_,cy+h,cx+w_,cy+h),fill=c8(AM,.4),width=2)
    an=-1.1+t*.05; ex,ey=cx+212*np.cos(an),cy+212*.42*np.sin(an); d.ellipse((ex-6,ey-6,ex+6,ey+6),fill=c8(CY)); txt(d,(ex+12,ey-24),'엔셀라두스',19,CY,.8)
    way=[(0,(-250,330)),(9,(-60,360)),(12.4,(90,372)),(16,(190,330)),(20,(300,262)),(27,(346,236)),(33,(420,166)),(38,(446,190)),(46,(470,205)),(50,(ex,ey)),(60,(ex,ey))]
    f=lambda q:tuple(np.array([np.interp(q,[w[0] for w in way],[w[1][i] for w in way]) for i in(0,1)])); pts=[f(q) for q in np.linspace(0,min(t,50),90)]; d.line(pts,fill=c8(WH,.9),width=3)
    px,py=f(t); rr=9+5*((t*1.2)%1); d.ellipse((px-5,py-5,px+5,py+5),fill=c8(WH)); d.ellipse((px-rr,py-rr,px+rr,py+rr),outline=c8(WH,1-(t*1.2)%1),width=2)
    d.rectangle((0,0,760,52),fill=(8,34,42)); txt(d,(20,7),a or '대기',28,WH,1,'Bold'); txt(d,(742,10),f'{int(t)//60:02d}:{t%60:04.1f}',24,CY,1,an='ra'); txt(d,(20,372),b,24,AM,1); o['mid']=im
    # 왼쪽: 동력 막대
    im,d=new(420,330); txt(d,(18,10),'동력',26,CY,1,'Bold'); load=dict(drift=.18,rocks=.42,cruise=.97,arrive=.35,rings=.5,hex=.45,dive=.82,moon=.38,land=.88,walk=.05).get(n,.3)
    if n=='land' and lt>4.2: load=.08
    for i,l in enumerate(('주엔진','보조','냉각','산소')):
        v=np.clip([load,load*.8+.05,.55+.12*np.sin(t*.7),.86-.0015*t][i]+.02*np.sin(t*(5+i)+i),0,1); y=62+i*64; txt(d,(18,y),l,23,WH,.8)
        for k in range(20): d.rectangle((120+k*14,y+4,130+k*14,y+30),fill=c8((RD if k>16 else (AM if k>12 else CY)) if i<2 else CY,.95 if k<v*20 else .12))
    o['lft']=im
    # 오른쪽: 자세계
    im,d=new(420,330); g=S.cam(n,lt,1e9 if False else [b_-a_ for m,a_,b_ in S.CUTS if m==n][0]); R=np.asarray(g['R'],float); pit=np.arcsin(np.clip(R[2][2],-1,1)); rol=np.arctan2(R[0][2],R[1][2]); c,s=np.cos(rol),np.sin(rol); cx,cy=210,178
    for k in range(-4,5):
        y=(pit-k*.174)*300; L=150 if k==0 else 60; q=lambda x,y:(cx+x*c-y*s,cy+x*s+y*c)
        if abs(y)<135: d.line((q(-L,y),q(L,y)),fill=c8(AM if k==0 else CY,1 if k==0 else .45),width=4 if k==0 else 2)
    d.line((cx-50,cy,cx-16,cy),fill=c8(WH),width=5); d.line((cx+16,cy,cx+50,cy),fill=c8(WH),width=5); d.ellipse((cx-4,cy-4,cx+4,cy+4),fill=c8(WH)); txt(d,(18,10),'자세',26,CY,1,'Bold'); o['rgt']=im
    # 좌우 끝: 파형과 탐지기
    im,d=new(520,300); amp=dict(dive=1.,land=.8,rings=.55,cruise=.7).get(n,.22); x=np.arange(520)
    for k,cc in enumerate((CY,AM)): y=110+k*95+(28*amp+5)*(np.sin(x*.05+t*6+k)*np.sin(x*.013+t*2.2)+.5*np.sin(x*.21-t*11+k*2)*amp); d.line(list(zip(x.tolist(),y.tolist())),fill=c8(cc,.9),width=3)
    txt(d,(16,10),'선체 진동',25,CY,1,'Bold'); o['sl']=im
    im,d=new(520,300); cx,cy=300,158
    for r in(45,90,135): d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=c8(CY,.35),width=2)
    sw=t*2.2
    for k in range(26): d.line((cx,cy,cx+135*np.cos(sw-k*.03),cy+135*np.sin(sw-k*.03)),fill=c8(CY,.55*(1-k/26)),width=3)
    for i in range(dict(rocks=22,rings=30).get(n,3)): q=S.MR[i]*6.28;r=130*S.MR[i+50]**.6; v=np.exp(-((sw-q)%6.283)*.6); d.ellipse((cx+r*np.cos(q)-4,cy+r*np.sin(q)-4,cx+r*np.cos(q)+4,cy+r*np.sin(q)+4),fill=c8(AM,v))
    txt(d,(16,10),'주변 탐지',25,CY,1,'Bold'); o['sr']=im
    return o
def hud(t,g,Mh):
    """유리창에 비치는 글자. 선체 기준 좌표에 그린 뒤 머리 움직임에 맞춰 이동"""
    n,lt,a,b,tg=state(t); im=Image.new('RGB',(W,H)); d=ImageDraw.Draw(im)
    Dd=[y-x for m,x,y in S.CUTS if m==n][0]; al=float(sm(.25,.8,lt)*(1-sm(Dd-.5,Dd-.1,lt)))
    if n in('drift',): al*=float(sm(3.0,3.6,lt))*0
    k=np.clip(int((lt-.25)*26),0,99); x,y=432,610
    if al>0 and a:
        d.line((x-16,y+4,x-16,y+74),fill=c8(AM,al),width=3); txt(d,(x,y-4),a[:k],32,WH,al,'Medium'); txt(d,(x,y+42),b[:max(0,k-4)],25,CY,al)
    out=np.asarray(im,np.float32)/255; out=cv2.warpPerspective(out,Mh,(W,H),flags=cv2.INTER_LINEAR) if Mh is not None else out.copy()
    if tg: # 대상 표시 괄호(대상에 고정)
        if n=='arrive': c=-np.asarray(g['pos']); rad=1.0; on=sm(1.3,2.0,lt)
        else: c=-np.asarray(g['pos']); rad=1.0; on=sm(.5,1.0,lt)
        on=float(on*(1-sm(Dd-.9,Dd-.5,lt))); p,z=S.proj(c[None],g['Rv'],W,H); r=rad/np.linalg.norm(c)*W/2/TX*(1.18 if n=='arrive' else 1.12)
        if on>0 and np.isfinite(p).all():
            im=Image.new('RGB',(W,H)); d=ImageDraw.Draw(im); r*=1+.5*(1-on); px,py=p[0]; L=r*.24
            for sx in(-1,1):
                for sy in(-1,1): X,Y=px+sx*r,py+sy*r; d.line((X,Y,X-sx*L,Y),fill=c8(AM,on),width=3); d.line((X,Y,X,Y-sy*L),fill=c8(AM,on),width=3)
            txt(d,(px+r+14,py-r-4),tg,30,AM,on,'Medium'); out=np.maximum(out,np.asarray(im,np.float32)/255)
    return out
def noise_flow(ox,oy,sx,sy): return cv2.remap(TL,((XX[::4,::4]*sx+ox)%512),((YY[::4,::4]*sy+oy)%512),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
EXPO=dict(drift=1.25,rocks=1.05,cruise=1.1,arrive=.95,rings=.80,hex=.95,dive=.92,moon=1.0,land=.92,walk=.92)
def linear(t,seed):
    """블룸 이전의 선형 합성 이미지"""
    n,lt,_=S.scene_at(t); spp=SPP[n]; w,h=(1440,810) if n=='dive' else (W,H)
    if os.environ.get('DRAFT'): spp=max(1,spp//4); w,h=w//2,h//2
    bg,g=S.render_bg(t,w,h,spp,seed,shutter=.38 if n=='rings' else .5)
    if (w,h)!=(W,H): bg=np.maximum(cv2.resize(bg,(W,H),interpolation=cv2.INTER_CUBIC),0)
    trans=bg[...,3]; x=np.ascontiguousarray(bg[...,:3]); Dd=[b-a for m,a,b in S.CUTS if m==n][0]
    # 태양 원반과 번짐
    sx,sy=g['sunpx']; glare=0.
    if g['stars']>0 and n in('rocks','rings','arrive','land','walk') and np.isfinite(sx) and -500<sx<W+500 and -500<sy<H+500:
        r2=(XX-sx)**2+(YY-sy)**2; ix,iy=int(np.clip(sx,3,W-4)),int(np.clip(sy,3,H-4)); inside=0<sx<W and 0<sy<H
        vis=float(trans[iy-3:iy+4,ix-3:ix+4].mean()) if inside else .6; glare=vis
        r=np.sqrt(r2); th=np.arctan2(YY-sy,XX-sx); ray=.5+.5*np.cos(th*6+.3); ray=ray**12
        core=(np.exp(-r2/30)*60)*trans+ (np.exp(-r/16)*2.2+np.exp(-r/90)*.22+ray*np.exp(-r/120)*.35)*vis
        x=x+core[...,None]*np.array([1,.92,.80],np.float32)
    # 대기권 진입 플라스마
    pl=float(sm(35.1,36.0,t)*(1-sm(36.15,37.5,t))) if n in('hex','dive') else 0.
    if pl>0:
        cx,cy=W/2,H*.42; r=np.hypot(XX[::4,::4]-cx,YY[::4,::4]-cy)+1; th=np.arctan2(YY[::4,::4]-cy,XX[::4,::4]-cx)
        q=cv2.remap(TL,((th/(2*np.pi)*1024)%512).astype(np.float32),((np.log(r)*9-t*150)%512).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
        q2=noise_flow(t*900,t*400,.5,.5); v=np.clip(.50+.24*q+.10*q2,0,3)*(.04+sm(.03,.75,r/r.max())*1.5); v=cv2.resize(cv2.GaussianBlur(v.astype(np.float32),(0,0),1.5),(W,H),interpolation=cv2.INTER_CUBIC)[...,None]
        x=x*(1-.5*pl)+pl*v*(np.array([1.9,.56,.13],np.float32)+np.clip(v-.6,0,2)*np.array([1.0,1.0,.6],np.float32))
    # 착륙 때 날리는 얼음 가루
    du=g.get('dust',0.)
    if du>0:
        hy=H*.5+np.arcsin(g['Rv'][2][2])*W/2/TX; yy=np.clip((YY[::4,::4]-hy+60)/420,0,1.6); sgn=(XX[::4,::4]-W/2)/(W/2); per=1/(.25+yy)
        q=cv2.remap(TL,((sgn*per*260-np.sign(sgn)*t*330)%512).astype(np.float32),((per*160+t*210)%512).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP); q2=noise_flow(-t*700,t*160,.9,1.6)
        v=np.clip((.55+.42*q+.25*q2)*np.minimum(yy*1.5,1)*du,0,1); v=cv2.resize(cv2.GaussianBlur(v.astype(np.float32),(0,0),2),(W,H),interpolation=cv2.INTER_CUBIC)[...,None]; x=x*(1-v*.93)+v*np.array([.80,.83,.88],np.float32)*.78
    if n=='walk':
        s=A('ship'); M=hom(S.basis(S.dirv(30,6))@g['Rv'].T,s.shape[1],s.shape[0],.85); q=cv2.warpPerspective(s,M,(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_CONSTANT); a=np.clip(q[...,3:],0,1); mp=(XX*M[0,0]+YY*M[0,1]+M[0,2])/(XX*M[2,0]+YY*M[2,1]+M[2,2])/s.shape[1]; a*=(1-sm(.80,.99,mp))[...,None].astype(np.float32); x=x*(1-a)+np.maximum(q[...,:3],0)*.92
        # 헬멧 유리
        ex=np.abs((XX-W/2)/(W*.545))**3.2+np.abs((YY-H*.49)/(H*.60))**3.2; rim=np.clip((ex-1)/.10,0,1)[...,None]; edge=np.exp(-((ex-.985)/.022)**2)[...,None]*(.25+.75*np.clip((W*.55-XX)/W,0,1))[...,None]
        x=x+SMUDGE[...,None]*.010*np.array([1,.94,.86],np.float32); x=x*(1-rim*.97)+edge*np.array([.20,.17,.13],np.float32); hx=None
    else:
        Hd=g['Hd']; a0=A('env'); M=hom(Hd.T,a0.shape[1],a0.shape[0],K); warpc=lambda im:cv2.warpPerspective(im,M,(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
        env=warpc(a0); al=np.clip(env[...,3:],0,1); amb=cv2.resize(x,(64,36),interpolation=cv2.INTER_AREA).reshape(-1,3).mean(0)
        pw=float(.15+.85*sm(.5,3.,t)) if n=='drift' else 1.; flick=1-.5*np.exp(-max(t-38,0)*0)*0
        ck=np.maximum(env[...,:3],0)*(np.minimum(amb,1.2)*.75+.004)+np.maximum(warpc(A('inst'))[...,:3],0)*np.array([.30,.24,.21],np.float32)*pw
        sf='sun_'+n
        if os.path.exists(f'{AS}/{sf}.exr') or os.path.exists(f'{AS}/{sf}.npy'):
            k=dict(rocks=.55,arrive=.9,rings=.55,hex=.95,dive=.55,moon=.9,land=.85)[n]
            if n=='dive': k*=float(sm(-26,18,g['pos'][2]))
            if n=='rings': k*=.35+.65*max(glare,.2)
            ck=ck+np.maximum(warpc(A(sf))[...,:3],0)*k
        if pl>0: ck=ck+np.maximum(env[...,:3],0)*np.array([2.2,.8,.25],np.float32)*pl*.5
        x=x+SMUDGE[...,None]*(amb*.05+glare*.030*np.array([1,.9,.75],np.float32))
        x=x*(1-al)+ck
        # 계기 화면
        import json
        q=json.load(open(f'{AS}/screens.json')); mk=warpc(A('mask'))[...,:3].max(2); acc=np.zeros_like(x)
        for key,im in screens(t).items():
            tw,thh=im.size; src=np.float32([[0,0],[tw,0],[tw,thh],[0,thh]]); bw,bh=a0.shape[1],a0.shape[0]; dst=np.float32([[p[0]*bw,(1-p[1])*bh] for p in q[key]]); P=np.linalg.inv(M)@cv2.getPerspectiveTransform(src,dst)
            tx=(np.asarray(im,np.float32)/255)**2.0; acc=np.maximum(acc,cv2.warpPerspective(tx,P,(W,H),flags=cv2.INTER_AREA))
        on=pw if n!='drift' else float(sm(.9,1.5,t)*(1-.6*(sm(1.5,1.55,t)-sm(1.62,1.66,t)))); x=x+acc*np.clip(mk,0,1)[...,None]*1.15*on
        # HUD 는 유리에 반사된 빛이므로 창 영역에만
        hx=hud(t,g,np.linalg.inv(hom(Hd.T,W,H,TX)))**1.8*(1-al)*(1.0 if n not in('dive',) else 1.5)
        if n in('dive','rings','arrive','hex','land','moon'): x=x*(1-.72*(cv2.GaussianBlur(hx.max(2),(0,0),13)*4.5).clip(0,1)[...,None])
        x=x+hx*1.25
    return x*EXPO[n]*(1+.55*float(1-sm(-44,-14,g['pos'][2])) if n=='dive' else 1),n,lt
def title(x,t):
    def put(s,sz,y,a,serif=True,track=0,w='Medium',c=(1,.95,.86)):
        nonlocal x
        if a<=0:return
        im=Image.new('L',(W,H)); d=ImageDraw.Draw(im); f=font(sz,w,serif); ws=[d.textlength(ch,font=f)+track for ch in s]; px=W/2-(sum(ws)-track)/2
        for ch,w_ in zip(s,ws): d.text((px,y),ch,font=f,fill=255,anchor='lm'); px+=w_
        m=np.asarray(im,np.float32)/255; sh=cv2.GaussianBlur(m,(0,0),14)[...,None]; x=x*(1-.72*np.clip(sh*(2.2 if sz>80 else 5),0,1)*a)+m[...,None]*a*np.array(c,np.float32)*.95+sh*a*.10*np.array([1,.75,.45],np.float32)
    a=float(sm(1.9,2.7,t)*(1-sm(4.3,5.0,t))); put('토성 항해',112,H*.335,a,track=34+10*(t-1.9)); put('홀로 떠난 여행자의 기록',30,H*.425,float(sm(2.4,3.2,t)*(1-sm(4.3,5.0,t))),track=9,w='Regular')
    a=float(sm(57.3,58.0,t)*(1-sm(59.2,59.75,t))); put('오늘 밤은, 여기서 쉬어 가기로 했다.',42,H*.865,a,track=5,w='Regular')
    return x
def finish(x,t,n,lt):
    x=np.nan_to_num(x,nan=0,posinf=20).astype(np.float32); b=np.zeros((H//4,W//4,3),np.float32); lo=cv2.resize(np.minimum(x,18),(W//4,H//4),interpolation=cv2.INTER_AREA)
    for s,wt in((2,.34),(6,.28),(18,.22),(50,.16)):
        k=max(1,int(s//5)); q=cv2.resize(lo,(W//4//k,H//4//k),interpolation=cv2.INTER_AREA) if k>1 else lo; q=cv2.GaussianBlur(q,(0,0),s/k); b+=wt*(cv2.resize(q,(W//4,H//4),interpolation=cv2.INTER_LINEAR) if k>1 else q)
    b=cv2.resize(b,(W,H),interpolation=cv2.INTER_LINEAR); x=x*.90+b*.145
    r=np.hypot((XX-W/2)/W,(YY-H/2)/H*.75); x*=(1-.62*np.clip(r-.22,0,1)**1.5*2.2)[...,None]
    fl=float(np.exp(-max(t-12.4,0)*7)*(t>=12.4))*.9+float(sm(12.05,12.4,t)*(t<12.4))*.35
    if fl>0: x=x+fl*np.array([.75,.88,1],np.float32)
    x=title(x,t); x=x*(2.51*x+.03)/(x*(2.43*x+.59)+.14); x=np.clip(x,0,1)**(1/2.2)
    # 가벼운 색보정: 그림자는 차갑게, 밝은 곳은 따뜻하게
    l=x.mean(2,keepdims=True); x=l+(x-l)*1.06; x=x+(1-l)**3*np.array([-.004,.000,.008],np.float32)+l**2*np.array([.010,.002,-.010],np.float32)
    f=float(sm(0,1.3,t)*(1-sm(59.15,59.9,t))*(1-sm(54.05,54.38,t)*(1-sm(54.45,55.0,t)))); x*=f
    rg=np.random.default_rng(int(t*FPS)+5); ox,oy=rg.integers(0,200,2); x+=GR[oy:oy+H,ox:ox+W,None]*.011*(.4+.6*(1-l))*min(1,f*3)
    return (np.clip(x,0,1)*255+rg.random((H,W,1),np.float32)*.9).clip(0,255).astype(np.uint8)
FADES={1:.6,4:.7,5:.6,7:.5,8:.6}   # CUTS 번호 -> 크로스페이드 길이(초)
def frame(t):
    S.FORCE=None; sd=int(round(t*FPS)); out=None
    for i,L in FADES.items():
        c=S.CUTS[i][1]
        if c-L/2<=t<c+L/2:
            r=[]
            for j in(i-1,i): S.FORCE=j; x,n,lt=linear(t,sd); r.append((x,n,lt))
            S.FORCE=None; u=float(sm(0,1,(t-c+L/2)/L)); return finish(r[0][0]*(1-u)+r[1][0]*u,t,r[1][1],r[1][2])
    x,n,lt=linear(t,sd); return finish(x,t,n,lt)
def job(a):
    i,out=a; p=f'{out}/{i:05d}.png'
    if not os.path.exists(p): im=frame(i/FPS); cv2.imwrite(p+'.tmp.png',im[...,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1]); os.replace(p+'.tmp.png',p)
    return i
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor as PP
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[3:]]
        with PP(int(os.environ.get('JOBS',4))) as p: r=list(p.map(frame,ts))
        r=[cv2.resize(x[...,::-1],(960,540),interpolation=cv2.INTER_AREA) for x in r] if len(r)>1 else [r[0][...,::-1]]
        if len(r)%2 and len(r)>1: r.append(r[-1]*0)
        cv2.imwrite(sys.argv[2],np.vstack([np.hstack(r[i:i+2]) for i in range(0,len(r),2)]) if len(r)>1 else r[0],[1,90])
    else:
        out,a,b=sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); st=int(sys.argv[5]) if len(sys.argv)>5 else 1; os.makedirs(out,exist_ok=True); t0=time.time(); L=list(range(a,b,st))
        import random; random.Random(1).shuffle(L)   # 남은 시간을 고르게 추정
        with PP(int(os.environ.get('JOBS',4))) as p:
            for k,i in enumerate(p.map(job,[(i,out) for i in L]),1):
                if k%100==0 or k==len(L): print(f'{k}/{len(L)} {time.time()-t0:.0f}s',flush=True)
