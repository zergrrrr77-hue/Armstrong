"""제너럴 셔먼과 자이언트 포레스트를 절차적으로 생성한다 (단위: m). 외부 에셋 없음."""
import bpy, numpy as np, ctypes, os, math
from mathutils import Vector, Matrix
LIB=ctypes.CDLL(os.environ.get('FXLIB','./fx.so'))
FP=np.ctypeslib.ndpointer(np.float32,flags='C')
LIB.fbm.argtypes=[FP]*4+[ctypes.c_long,ctypes.c_int]
def fbm(x,y,z,o=4):
    x,y,z=np.broadcast_arrays(x,y,z); s=x.shape
    a=[np.ascontiguousarray(v,np.float32).ravel() for v in(x,y,z)]; r=np.empty(a[0].size,np.float32)
    LIB.fbm(*a,r,r.size,o); return r.reshape(s)
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))

# ---------- 메시 도우미 ----------
def mesh(name,V,F,mat=None,attrs={},smooth=True,link=True):
    """F: (n,k) 정수 배열(k=3|4)"""
    m=bpy.data.meshes.new(name); V=np.asarray(V,np.float32); F=np.asarray(F,np.int32); k=F.shape[1]
    m.vertices.add(len(V)); m.vertices.foreach_set('co',V.ravel())
    m.loops.add(F.size); m.loops.foreach_set('vertex_index',F.ravel())
    m.polygons.add(len(F)); m.polygons.foreach_set('loop_start',np.arange(0,F.size,k,dtype=np.int32))
    m.update(calc_edges=True)
    m.polygons.foreach_set('use_smooth',np.full(len(F),smooth))
    for n,a in attrs.items():
        at=m.attributes.new(n,'FLOAT','POINT'); at.data.foreach_set('value',np.asarray(a,np.float32).ravel())
    if mat: m.materials.append(mat)
    o=bpy.data.objects.new(name,m)
    if link: bpy.context.scene.collection.objects.link(o)
    return o
def grid_faces(nv,nu,wrap=True):
    j,i=np.meshgrid(np.arange(nv-1),np.arange(nu if wrap else nu-1),indexing='ij'); i2=(i+1)%nu
    return np.stack([j*nu+i,j*nu+i2,(j+1)*nu+i2,(j+1)*nu+i],-1).reshape(-1,4)
class Bag:
    """여러 조각을 하나의 메시로"""
    def __init__(s): s.V=[];s.F=[];s.A=[];s.n=0
    def add(s,V,F,a=0.):
        V=np.asarray(V,np.float32).reshape(-1,3); s.V.append(V); s.F.append(np.asarray(F)+s.n); s.A.append(np.broadcast_to(np.float32(a),(len(V),)).copy()); s.n+=len(V)
    def get(s): return np.concatenate(s.V),np.concatenate(s.F),np.concatenate(s.A)
def tube(P,R,n=8):
    P=np.asarray(P,float); T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True)+1e-9
    up=np.array([0,0,1.]) if abs(T[0,2])<.9 else np.array([1.,0,0]); X=np.cross(T,up); X/=np.linalg.norm(X,axis=1,keepdims=True)+1e-9; Y=np.cross(T,X)
    a=np.linspace(0,2*np.pi,n,endpoint=False); V=P[:,None]+np.asarray(R)[:,None,None]*(np.cos(a)[None,:,None]*X[:,None]+np.sin(a)[None,:,None]*Y[:,None])
    return V.reshape(-1,3),grid_faces(len(P),n)

# ---------- 재질 ----------
def nt(name):
    m=bpy.data.materials.new(name); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); return m,t
def N(t,ty,inp={},**kw):
    n=t.nodes.new(ty)
    for k,v in kw.items(): setattr(n,k,v)
    for k,v in inp.items():
        s=n.inputs[k]
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,s)
        else: s.default_value=v
    return n
def ramp(t,fac,stops):
    n=N(t,'ShaderNodeValToRGB',{0:fac}); e=n.color_ramp.elements
    while len(e)<len(stops): e.new(.5)
    for q,(p,c) in zip(e,stops): q.position=p; q.color=(*c,1)
    return n.outputs[0]
def mat_bark(name='bark',fine=1.):
    m,t=nt(name); h=N(t,'ShaderNodeAttribute',attribute_name='h').outputs['Fac']; b=N(t,'ShaderNodeAttribute',attribute_name='burn').outputs['Fac']
    g=N(t,'ShaderNodeNewGeometry').outputs['Position']; mp=N(t,'ShaderNodeMapping',{0:g,3:(13*fine,13*fine,.7*fine)}).outputs[0]
    n1=N(t,'ShaderNodeTexNoise',{'Vector':mp,'Scale':1.,'Detail':6.,'Roughness':.65}).outputs[0]
    n2=N(t,'ShaderNodeTexNoise',{'Vector':g,'Scale':.35,'Detail':3.}).outputs[0]
    mix=N(t,'ShaderNodeMath',{0:h,1:N(t,'ShaderNodeMath',{0:n1,1:.95},operation='MULTIPLY').outputs[0]},operation='ADD').outputs[0]
    mix=N(t,'ShaderNodeMath',{0:mix,1:.62},operation='MULTIPLY').outputs[0]
    c=ramp(t,mix,[(.30,(.014,.005,.003)),(.62,(.125,.044,.021)),(.98,(.33,.140,.072)),(1.,(.50,.27,.165))])
    c2=N(t,'ShaderNodeMix',{'Factor':ramp(t,n2,[(.42,(0,0,0)),(.68,(.55,.55,.55))]),'A':c,'B':(.24,.145,.095,1)},data_type='RGBA')
    c2.inputs[6].default_value; t.links.new(c,c2.inputs[6]); c2.inputs[7].default_value=(.34,.17,.095,1)
    c3=N(t,'ShaderNodeMix',data_type='RGBA'); t.links.new(b,c3.inputs[0]); t.links.new(c2.outputs[2],c3.inputs[6]); c3.inputs[7].default_value=(.006,.005,.005,1)
    bu=N(t,'ShaderNodeBump',{'Height':n1,'Strength':1.,'Distance':.11/fine}).outputs[0]
    p=N(t,'ShaderNodeBsdfDiffuse',{'Color':c3.outputs[2],'Roughness':.9,'Normal':bu}).outputs[0]
    t.links.new(p,N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def mat_leaf(name,c1,c2,tr=.45):
    m,t=nt(name); a=N(t,'ShaderNodeAttribute',attribute_name='h').outputs['Fac']; r=N(t,'ShaderNodeObjectInfo').outputs['Random']
    f=N(t,'ShaderNodeMath',{0:N(t,'ShaderNodeMath',{0:r,1:.45},operation='MULTIPLY').outputs[0],1:N(t,'ShaderNodeMath',{0:a,1:.6},operation='MULTIPLY').outputs[0]},operation='ADD').outputs[0]
    c=ramp(t,f,[(0,c1),(1,c2)]); d=N(t,'ShaderNodeBsdfDiffuse',{0:c}).outputs[0]
    tc=N(t,'ShaderNodeMixRGB',{0:.65,1:c,2:(.40,.50,.09,1)}).outputs[0]
    s=N(t,'ShaderNodeMixShader',{0:tr,1:d,2:N(t,'ShaderNodeBsdfTranslucent',{0:tc}).outputs[0]}).outputs[0]
    t.links.new(s,N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def mat_simple(name,c,rough=.9):
    m,t=nt(name); t.links.new(N(t,'ShaderNodeBsdfPrincipled',{'Base Color':(*c,1),'Roughness':rough}).outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def mat_ground():
    m,t=nt('ground'); g=N(t,'ShaderNodeNewGeometry').outputs['Position']
    n1=N(t,'ShaderNodeTexNoise',{'Vector':g,'Scale':.22,'Detail':5.}).outputs[0]; n2=N(t,'ShaderNodeTexNoise',{'Vector':g,'Scale':9.,'Detail':8.,'Roughness':.75}).outputs[0]
    n3=N(t,'ShaderNodeTexVoronoi',{'Vector':N(t,'ShaderNodeMapping',{0:g,3:(14,45,14)}).outputs[0],'Scale':1.}).outputs[0]
    f=N(t,'ShaderNodeMath',{0:n2,1:N(t,'ShaderNodeMath',{0:n3,1:.35},operation='MULTIPLY').outputs[0]},operation='ADD').outputs[0]
    c=ramp(t,f,[(.35,(.022,.012,.007)),(.62,(.105,.055,.028)),(.95,(.22,.125,.065))])
    k=N(t,'ShaderNodeMixRGB',{0:ramp(t,n1,[(.5,(0,0,0)),(.68,(.75,.75,.75))]),1:c,2:(.035,.05,.014,1)}).outputs[0]
    b=N(t,'ShaderNodeBump',{'Height':f,'Strength':.8,'Distance':.06}).outputs[0]
    ln=N(t,'ShaderNodeVectorMath',{0:g},operation='LENGTH').outputs[1]; ff=N(t,'ShaderNodeMapRange',{0:ln,1:120.,2:420.}).outputs[0]
    fc=ramp(t,N(t,'ShaderNodeTexNoise',{'Vector':g,'Scale':.09,'Detail':6.,'Roughness':.8}).outputs[0],[(.35,(.004,.010,.006)),(.7,(.035,.055,.022))])
    k2=N(t,'ShaderNodeMixRGB',{0:ff,1:k,2:fc}).outputs[0]
    t.links.new(N(t,'ShaderNodeBsdfDiffuse',{0:k2,2:b}).outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0]); return m

# ---------- 제너럴 셔먼 ----------
# NPS 실측: 높이 83.8m, 지면 둘레 31.1m, 지면 최대지름 11.1m, 첫 큰 가지 약 40m, 최대 가지 지름 2.1m
ZT=[0,.7,1.4,3,6,12,18,30,40,55,66,74,80,82.5]; DT=[9.4,8.4,7.7,7.1,6.5,5.8,5.33,5.05,4.8,4.25,3.3,2.1,1.0,.5]
def axis(z): return np.stack([.35*np.sin(z*.06)*ss(8,60,z)+.5*ss(60,83,z)*np.sin(z*.3),.3*np.sin(z*.045+1)*ss(8,60,z)],-1)
def radius(z,th):
    r=np.interp(z,ZT,DT)/2
    b=np.exp(-np.maximum(z,0)/2.6); lob=.13*np.cos(5*th+.7)+.09*np.cos(3*th-1.1)+.06*np.cos(8*th+2)
    r=r*(1+lob*b+.022*np.cos(2*th+z*.05)+.02*np.cos(3*th-z*.03))
    return r
def bark_h(x,y,z,fine=False):
    """세로로 갈라지고 엮이는 세쿼이아 수피: 0=골 1=능선"""
    w=fbm(x*.45,y*.45,z*.16,3)*.75; w2=fbm(x*.45+9,y*.45,z*.16+4,3)*.75
    n1=np.abs(fbm(x*1.05+w,y*1.05+w2,z*.085,2)); n2=np.abs(fbm(x*2.6+w*2,y*2.6+w2*2,z*.22+7,2)); n3=fbm(x*7,y*7,z*.8,4)
    a=ss(0,.20,n1)**.55; b=ss(0,.24,n2)**.6; n4=np.abs(fbm(x*6+w*3,y*6+w2*3,z*.55+2,3))
    h=a*(.60+.40*b)*(.86+.14*ss(0,.25,n4))
    h=h+.10*n3*(.3+a)
    if fine: h=h+.045*fbm(x*26,y*26,z*2.2,4)*(.3+a)+.05*(ss(-.1,.25,fbm(x*3,y*3,z*2.6,4))-.5)*a
    return np.clip(h,0,1.15)
def scar(th,z):
    """산불이 남긴 삼각형 화흔 (정면 -y 쪽 약간 왼편)"""
    out=0
    for t0,w,H in((-1.94,.27,7.5),(-.35,.2,5.0),(2.4,.3,9.)):
        d=np.abs((th-t0+np.pi)%(2*np.pi)-np.pi); e=d/(w*np.clip(1-z/H,0,1)**.8+1e-4)+.35*fbm(th*6,z*.5,t0,3)
        out=np.maximum(out,(1-ss(.75,1.1,e))*(z<H))
    return out
def trunk(z,th,fine=False):
    r=radius(z,th); ax=axis(z); X,Y=r*np.cos(th),r*np.sin(th); h=bark_h(X,Y,z,fine); s=scar(th,z)
    dep=np.interp(z,[0,5,40,70,83],[.50,.42,.30,.18,.05])
    knob=.16*fbm(X*.3,Y*.3,z*.13+3,3)*r*.5
    R=r+knob+(h-1)*dep*(1-.75*s)-s*(.35+.5*(1-z/9))*1.0
    burn=np.clip(s*1.2+.45*ss(.1,.45,fbm(X*.35,Y*.35,z*.1+20,3))*ss(14,2,z),0,1)
    return np.stack([ax[...,0]+R*np.cos(th),ax[...,1]+R*np.sin(th),z],-1),h,burn
def build_sherman(bark,leaf,tufts,nu=1300,nv=2300):
    z=-1.2+84.6*(np.linspace(0,1,nv)**1.12); th=np.linspace(-np.pi,np.pi,nu,endpoint=False)
    Z,T=np.meshgrid(z,th,indexing='ij'); Z=np.minimum(Z,82.9)
    P,h,b=trunk(Z,T); mesh('sherman',P.reshape(-1,3),grid_faces(nv,nu),bark,{'h':h,'burn':b})
    rng=np.random.default_rng(7); B=Bag(); tp=[];
    def grow(p,d,L,r,lv,up):
        n=max(5,int(L/.55)); pts=[p]; d=d/np.linalg.norm(d)
        for i in range(n):
            d=d+rng.normal(0,.17,3)+np.array([0,0,up]); d/=np.linalg.norm(d); p=p+d*L/n; pts.append(p)
        pts=np.array(pts); f=np.linspace(0,1,len(pts)); R=r*(1-.78*f)**.8+.012; nn=22 if lv==0 else 9 if lv==1 else 5
        V,F=tube(pts,R,nn); V=V+(.16*r*fbm(V[:,0]*1.6,V[:,1]*1.6,V[:,2]*1.6,3))[:,None]*rng.normal(0,.2,3)+0
        V+= (np.repeat(R,nn)[:,None])*.22*np.stack([fbm(V[:,0]*2.5/max(r,.2)+k*9,V[:,1]*2.5/max(r,.2),V[:,2]*2.5/max(r,.2),3) for k in range(3)],-1)
        B.add(V,F,np.clip(.55+.5*fbm(V[:,0]*3,V[:,1]*3,V[:,2]*3,3),0,1))
        if lv<2:
            k=int(rng.integers(5,8)) if lv==0 else int(rng.integers(3,6))
            for q in range(k):
                u=.35+.65*(q+rng.random())/k; i=min(int(u*n),n-1); t=pts[i+1]-pts[i]; t/=np.linalg.norm(t)
                s=np.cross(t,rng.normal(size=3)); s/=np.linalg.norm(s); grow(pts[i],t*.55+s*.95+np.array([0,0,.25]),L*rng.uniform(.32,.55),R[i]*.62,lv+1,.05)
        if lv>=1:
            for q in range(2 if lv==1 else 3):
                i=min(int((.45+.55*rng.random())*n),n); tp.append((pts[i]+rng.normal(0,.35,3),pts[i]-np.array([0,0,pts[i][2]*.0]),lv))
    nb=64
    for i in range(nb):
        f=(i+.5)/nb; zz=39.5+41*f**.92; a=i*2.399+rng.normal(0,.35); r0=float(np.interp(zz,ZT,DT)/2)
        big=1-.62*f; L=rng.uniform(8.5,15.5)*(1-.62*f**1.8); rb=rng.uniform(.26,.55)*big
        if i in(1,4,9): rb=1.0-.12*i/3; L=16   # 지름 약 2m 의 거대한 가지들
        ax=axis(np.float64(zz)); d=np.array([np.cos(a),np.sin(a),rng.uniform(-.12,.3)+.5*f])
        grow(np.array([ax[0]+.55*r0*np.cos(a),ax[1]+.55*r0*np.sin(a),zz]),d,L+r0*.45,rb,0,.085)
    V,F,A=B.get(); mesh('limbs',V,F,bark,{'h':A,'burn':A*0})
    instance_faces('crown',tufts,np.array([t[0] for t in tp]),rng.uniform(.75,1.6,len(tp)),rng,up=np.array([t[0]-np.array([0,0,t[0][2]-2]) for t in tp]))
    return len(tp)

def instance_faces(name,objs,P,S,rng,up=None,tilt=.5):
    """사각형 면마다 objs 를 인스턴싱 (면 방향·크기 = 자세·스케일)"""
    pick=rng.integers(0,len(objs),len(P))
    for k,o in enumerate(objs):
        s=pick==k; p=P[s]; sc=S[s]; n=len(p)
        if not n: continue
        z=rng.normal(0,tilt,(n,3))+[0,0,1]
        if up is not None:
            u=up[s]; u=u/(np.linalg.norm(u,axis=1,keepdims=True)+1e-9); z=z*.7+u*.8
        z/=np.linalg.norm(z,axis=1,keepdims=True); a=rng.normal(size=(n,3)); x=np.cross(z,a); x/=np.linalg.norm(x,axis=1,keepdims=True); y=np.cross(z,x)
        h=(sc/2)[:,None]; V=np.stack([p-h*x-h*y,p+h*x-h*y,p+h*x+h*y,p-h*x+h*y],1).reshape(-1,3)
        par=mesh(f'{name}_{k}',V,np.arange(4*n).reshape(-1,4)); par.instance_type='FACES'; par.use_instance_faces_scale=True; par.instance_faces_scale=1
        par.show_instancer_for_render=False; c=o.copy(); bpy.context.scene.collection.objects.link(c); c.parent=par

def blades(rng,C,D,L,W):
    """납작한 바늘잎 삼각형 다발. C 시작점 D 방향"""
    n=len(C); D=D/np.linalg.norm(D,axis=1,keepdims=True); s=np.cross(D,rng.normal(size=(n,3))); s/=np.linalg.norm(s,axis=1,keepdims=True)
    W=np.asarray(W).reshape(-1,1); L=np.asarray(L).reshape(-1,1); V=np.stack([C-s*W,C+s*W,C+D*L],1).reshape(-1,3); return V,np.arange(3*n).reshape(-1,3)
def tuft(seed,mat,n=5200,R=1.):
    """둥글게 뭉친 세쿼이아 잎송이"""
    rng=np.random.default_rng(seed); sp=[]; 
    for i in range(46):
        d=rng.normal(size=3)+[0,0,.45]; d/=np.linalg.norm(d); L=R*rng.uniform(.65,1.08); m=n//46; f=rng.random(m)**.7
        c=d*f[:,None]*L+np.array([0,0,-.18])*(f[:,None]**2)*L; dd=d+rng.normal(0,.75,(m,3)); sp.append((c,dd,.075+.085*rng.random(m),f*.6+.4*rng.random()))
    C=np.concatenate([s[0] for s in sp]);D=np.concatenate([s[1] for s in sp]);L=np.concatenate([s[2] for s in sp]);A=np.concatenate([s[3] for s in sp])
    V,F=blades(rng,C,D,L*R,.0115*R+.009*rng.random(len(C))*R); return mesh(f'tuft{seed}',V,F,mat,{'h':np.repeat(A,3)},False,False)
def fir(seed,bark,leaf,H=48,dens=1.):
    """전나무/슈가파인: 원뿔형 침엽수 (한 개의 메시)"""
    rng=np.random.default_rng(seed); B=Bag(); z=np.linspace(-1,H,40); r=.62*(1-np.clip(z,0,H)/H)**.85+.02; V,F=tube(np.stack([.25*np.sin(z*.1+seed),.2*np.cos(z*.08),z],-1),r,12); th=np.arange(len(V)); B.add(V,F,.5+.4*fbm(V[:,0]*4,V[:,1]*4,V[:,2]*.6,3))
    C=[];D=[];A=[];L=[];z0=H*rng.uniform(.14,.3)
    nb=int(250*dens)
    for i in range(nb):
        f=(i+rng.random())/nb; zz=z0+(H-z0)*f; a=rng.random()*6.283; bl=(H*.125)*(1-f)**.75*rng.uniform(.6,1.1)+.35; d=np.array([np.cos(a),np.sin(a),0]); s=np.array([-d[1],d[0],0]); dr=-.38+.65*f
        m=int(26+bl*52*dens); u=rng.random(m)**.7; w=(rng.random(m)-.5)*2*.34*bl*(1-u*.75)*np.minimum(1,u*4)
        c=np.array([0,0,zz])+d*u[:,None]*bl+s*w[:,None]+np.array([0,0,1])*(dr*bl*u-.10*bl*u*u-.12*np.abs(w))[:,None]
        C.append(c);D.append(d*.8+s*np.sign(w)[:,None]*.8+rng.normal(0,.45,(m,3))-[0,0,.22]);L.append(rng.uniform(.28,.55,m));A.append(u*.7+.3*rng.random(m))
    C=np.concatenate(C);A=np.concatenate(A);V2,F2=blades(rng,C,np.concatenate(D),np.concatenate(L),.05+.05*rng.random(len(C)))
    V,F,h=B.get(); return join(f'fir{seed}',V,F,h,V2,F2,np.repeat(A,3),bark,leaf)
def join(name,V,F,h,V2,F2,h2,bark,leaf):
    F3=np.concatenate([F[:,[0,1,2]],F[:,[0,2,3]]]); o=mesh(name,np.concatenate([V,V2]),np.concatenate([F3,F2+len(V)]),bark,{'h':np.concatenate([h,h2]),'burn':np.zeros(len(V)+len(V2))},True,False)
    o.data.materials.append(leaf); mi=np.zeros(len(F3)+len(F2),np.int32); mi[len(F3):]=1; o.data.polygons.foreach_set('material_index',mi); return o
def sequoia(seed,bark,leaf,H=58,D=4.2):
    """이웃 세쿼이아 (한 개의 메시)"""
    rng=np.random.default_rng(seed); nu,nv=260,420; z=-1+(H+1)*np.linspace(0,1,nv)**1.2; th=np.linspace(-np.pi,np.pi,nu,endpoint=False); Z,T=np.meshgrid(z,th,indexing='ij')
    f=np.clip(Z/H,0,1); r=D/2*(1-f**2.2*.93)*(1-.18*f)*(1+.45*np.exp(-np.maximum(Z,0)/2)*(1+.35*np.cos(5*T+seed))); h=bark_h(r*np.cos(T)+seed*31,r*np.sin(T),Z)
    R=r+(h-1)*.32*(1-f); bx=.5*np.sin(Z*.05+seed); V=np.stack([bx+R*np.cos(T),R*np.sin(T),Z],-1).reshape(-1,3); B=Bag(); B.add(V,grid_faces(nv,nu),0); B.A[0]=h.ravel()
    C=[];Dd=[];A=[]
    for i in range(46):
        g=(i+rng.random())/46; zz=H*(.42+.57*g); a=rng.random()*6.283; L=rng.uniform(3,7)*(1-.6*g**2); d=np.array([np.cos(a),np.sin(a),rng.uniform(-.1,.4)]); n=9
        p=np.array([.5*math.sin(zz*.05+seed),0,zz]); P=[p]
        for q in range(n): d=d+rng.normal(0,.2,3)+[0,0,.07]; d/=np.linalg.norm(d); p=p+d*L/n; P.append(p)
        P=np.array(P); v,ff=tube(P,np.linspace(.28*(1-.6*g),.03,n+1),6); B.add(v,ff,.6)
        for q in range(int(7+3*(1-g))):
            c=P[int(rng.integers(n//2,n+1))]+rng.normal(0,.95,3)*[1,1,.6]; R0=rng.uniform(.7,1.35); m=330; e=rng.normal(size=(m,3)); e/=np.linalg.norm(e,axis=1,keepdims=True); rr=rng.random(m)**.45
            C.append(c+e*rr[:,None]*R0*[1,1,.7]);Dd.append(e+rng.normal(0,.6,(m,3)));A.append(rr*.6+.2+.2*e[:,2])
    C=np.concatenate(C);A=np.clip(np.concatenate(A),0,1); V2,F2=blades(rng,C,np.concatenate(Dd),rng.uniform(.25,.5,len(C)),rng.uniform(.04,.085,len(C)))
    V,F,h=B.get(); return join(f'seq{seed}',V,F,h,V2,F2,np.repeat(A,3),bark,leaf)
def fern(seed,mat):
    rng=np.random.default_rng(seed); C=[];D=[];L=[]
    for i in range(11):
        a=i*6.283/11+rng.normal(0,.2); d=np.array([np.cos(a),np.sin(a),0]); s=np.array([-d[1],d[0],0]); H=rng.uniform(.55,.85); u=np.linspace(.12,1,46)
        c=d*(u[:,None]*H)+np.array([0,0,1])*(H*(1.15*u-.95*u*u))[:,None]
        for sg in(-1,1): C.append(c);D.append(s*sg+d*.45+rng.normal(0,.07,(46,3))-[0,0,.12]);L.append(.30*H*np.sin(np.pi*np.clip(u*.88+.1,0,1))**.9)
    C=np.concatenate(C);V,F=blades(rng,C,np.concatenate(D),np.concatenate(L),.017); return mesh(f'fern{seed}',V,F,mat,{'h':np.repeat(rng.random(len(C)),3)},False,False)

# ---------- 지형 ----------
def gz(x,y):
    r=np.hypot(x,y); n=fbm(x*.022,y*.022,0*x+3,4)*2.4+fbm(x*.25,y*.25,0*x+8,4)*.16
    far=ss(130,900,r); hills=fbm(x*.0016,y*.0016,0*x+1.7,5)*230*far+ss(900,4200,r)*(60+900*np.clip(.42-1.3*np.abs(fbm(x*.00055,y*.00055,0*x+5,7)),0,1)**1.3)
    return (n*ss(5,40,r)+.55*np.exp(-(r/7.5)**2)+hills).astype(np.float32)
def build_ground(mat):
    for nm,S,n,dz in(('near',70,1100,0),('far',5200,800,-.6)):
        u=np.linspace(-1,1,n); u=np.sign(u)*np.abs(u)**(1.35 if nm=='near' else 2.4)*S; X,Y=np.meshgrid(u,u); Z=gz(X,Y)
        if nm=='near': Z=Z+.035*fbm(X*2.2,Y*2.2,0*X,4)
        else: Z=Z-1.2*(np.maximum(abs(X),abs(Y))<66)
        mesh('ground_'+nm,np.stack([X,Y,Z],-1).reshape(-1,3),grid_faces(n,n,False),mat)

def human(mat):
    """나무 앞에 선 작은 사람 (키 1.75m, +y 를 바라봄). 메타볼로 붙여 부드럽게"""
    parts=[((0,0,1.62),(.095,.105,.125),2),((0,0,1.50),(.05,.05,.07),2),((0,0,1.22),(.205,.125,.27),0),((0,0,.98),(.17,.12,.15),0),((0,-.17,1.22),(.165,.12,.25),3),((0,-.16,1.47),(.16,.09,.07),3),
      ((-.10,0,.68),(.085,.09,.27),1),((.10,.02,.68),(.085,.09,.27),1),((-.11,0,.27),(.065,.07,.27),1),((.11,.03,.27),(.065,.07,.27),1),((-.11,.05,.05),(.06,.14,.055),3),((.11,.08,.05),(.06,.14,.055),3),
      ((-.25,0,1.2),(.06,.07,.2),0),((.25,0,1.2),(.06,.07,.2),0),((-.28,.04,.92),(.05,.055,.18),0),((.28,.04,.92),(.05,.055,.18),0),((0,0,1.70),(.12,.13,.07),3),((0,.02,1.665),(.19,.2,.018),3)]
    B=Bag(); u=np.linspace(0,np.pi,14); v=np.linspace(0,2*np.pi,20,endpoint=False); U,W=np.meshgrid(u,v,indexing='ij'); S=np.stack([np.sin(U)*np.cos(W),np.sin(U)*np.sin(W),np.cos(U)],-1).reshape(-1,3); fc=grid_faces(14,20)[:,::-1]; mi=[]
    for c,s,m in parts: B.add(S*s+c,fc); mi+= [m]*len(fc)
    V,F,_=B.get(); o=mesh('human',V,F)
    for x in mat: o.data.materials.append(x)
    o.data.polygons.foreach_set('material_index',np.array(mi,np.int32)); return o

def build_world(tier='all',seed=11):
    rng=np.random.default_rng(seed); bark=mat_bark(); leaf=mat_leaf('leaf',(.012,.035,.008),(.075,.13,.022)); fl=mat_leaf('fir',(.008,.026,.012),(.045,.085,.028),.35); fe=mat_leaf('fern',(.05,.11,.015),(.22,.24,.035),.5)
    tf=[tuft(s,leaf) for s in range(5)]; print('tufts',build_sherman(bark,leaf,tf)); build_ground(mat_ground())
    firs=[fir(20+i,bark,fl,H) for i,H in enumerate((52,44,36,24,12,5))]; seqs=[sequoia(40+i,bark,leaf,H,D) for i,(H,D) in enumerate(((60,4.6),(66,5.2),(54,3.6)))]
    # 배치: 가까운 숲 → 먼 숲. 카메라 통로(-y 방향)는 비운다
    placed=[]
    def place(o,x,y,s):
        c=o.copy(); bpy.context.scene.collection.objects.link(c); c.location=(x,y,float(gz(np.float32([x]),np.float32([y]))[0])-.25); c.rotation_euler=(rng.normal(0,.018),rng.normal(0,.018),rng.random()*6.283); c.scale=(s,)*3; c['tree']=float(o.dimensions.z*s if o.dimensions.z>0 else 50*s)
    for x,y,k in((-17,13,0),(21,19,1),(-27,-9,2),(26,-14,0),(-13,38,1),(38,34,2),(-40,22,0),(-22,-42,1),(17,-50,2),(49,-3,1),(3,58,0),(-52,-26,2),(30,-72,0),(-31,-78,2)): place(seqs[k],x,y,rng.uniform(.88,1.05)); placed.append((x,y,6))
    n=0
    while n<5200:
        r=17+1300*rng.random()**1.25; a=rng.random()*6.283; x,y=r*math.cos(a),r*math.sin(a)
        if y<0 and abs(x)<8.5+.04*-y and y>-120: continue
        if r<150 and any((x-p)**2+(y-q)**2<(d+(2.2 if r<60 else 1))**2 for p,q,d in placed): continue
        g=rng.random(); k=int(rng.choice(6,p=[.3,.25,.17,.12,.09,.07]) if r<160 else rng.choice(4,p=[.42,.32,.2,.06]))
        if r>90 and g<.08: place(seqs[int(rng.integers(3))],x,y,rng.uniform(.75,1.0))
        else: place(firs[k],x,y,rng.uniform(.8,1.15))
        placed.append((x,y,1.7)) if r<150 else 0; n+=1
    # 고사리·잔가지·솔방울
    fs=[fern(s,fe) for s in range(3)]; m=4200; r=6.5+58*rng.random(m)**.8; a=rng.random(m)*6.283; x,y=r*np.cos(a),r*np.sin(a); d=fbm(x*.09,y*.09,x*0+2,3); ok=(d>.03)&~((np.abs(x)<2.2)&(y<0)); x,y=x[ok],y[ok]
    instance_faces('ferns',fs,np.stack([x,y,gz(x,y)],-1),rng.uniform(.6,1.5,len(x)),rng,tilt=.12)
    tw=[]; stick=mat_simple('stick',(.10,.055,.032))
    for s in range(3):
        q=np.cumsum(rng.normal(0,.05,(7,3))*[1,1,.3]+[.17,0,0],0); V,F=tube(q-q.mean(0),np.linspace(.022,.007,7),6); tw.append(mesh(f'twig{s}',V,F,stick,link=False))
    m=9000; r=5.5+45*rng.random(m)**.75; a=rng.random(m)*6.283; x,y=r*np.cos(a),r*np.sin(a); instance_faces('twigs',tw,np.stack([x,y,gz(x,y)+.03],-1),rng.uniform(.4,1.7,m),rng,tilt=.1)
    # 쓰러진 통나무
    for (x0,y0,x1,y1,r) in((-15,-17,-6.5,-25,.55),(9,-19,19,-26,.75)):
        t=np.linspace(0,1,120); X=x0+(x1-x0)*t;Y=y0+(y1-y0)*t; P=np.stack([X,Y,gz(X,Y)+r*.7],-1); V,F=tube(P,r*(1-.25*t),120); h=np.clip(.6+.5*fbm(V[:,0]*2,V[:,1]*2,V[:,2]*6,4),0,1); mesh('log',V+(h[:,None]-.6)*.12,F,bark,{'h':h,'burn':h*0})
    return rng

def setup(w,h,spp,persistent=True):
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=True; c.adaptive_threshold=.04; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_prefilter='FAST'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.max_bounces=2; c.diffuse_bounces=1; c.glossy_bounces=1; c.transmission_bounces=1; c.transparent_max_bounces=2; c.sample_clamp_indirect=4; c.caustics_reflective=c.caustics_refractive=False
    c.use_fast_gi=False; s.render.resolution_x,s.render.resolution_y=w,h; s.render.film_transparent=True; s.render.use_persistent_data=persistent; s.render.threads_mode='AUTO'; s.view_settings.view_transform='Raw'
    s.view_layers[0].use_pass_z=True; i=s.render.image_settings
    try: i.media_type='MULTI_LAYER_IMAGE'
    except Exception as e: print(e)
    i.file_format='OPEN_EXR_MULTILAYER'; i.color_depth='16'; i.exr_codec='ZIP'
def light(sun_dir,sun_col,sun_e,amb,amb_low):
    """sun_dir: 태양을 향하는 벡터"""
    sc=bpy.context.scene
    for o in [o for o in sc.objects if o.type=='LIGHT']: bpy.data.objects.remove(o)
    l=bpy.data.lights.new('sun','SUN'); l.energy=sun_e; l.color=sun_col; l.angle=.012; o=bpy.data.objects.new('sun',l); sc.collection.objects.link(o); o.rotation_euler=Vector(sun_dir).to_track_quat('Z','Y').to_euler()
    w=sc.world or bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; t=w.node_tree; t.nodes.clear()
    g=N(t,'ShaderNodeSeparateXYZ',{0:N(t,'ShaderNodeNewGeometry').outputs['Incoming']}).outputs[2]
    f=N(t,'ShaderNodeMath',{0:g,1:-.5,2:.5},operation='MULTIPLY_ADD').outputs[0]
    t.links.new(N(t,'ShaderNodeBackground',{0:ramp(t,f,[(.42,amb_low),(.62,amb)]),1:1.}).outputs[0],N(t,'ShaderNodeOutputWorld').inputs[0])
def camera(pos,look,hfov,roll=0.,dof=None):
    sc=bpy.context.scene; c=sc.camera
    if c is None: d=bpy.data.cameras.new('cam'); c=bpy.data.objects.new('cam',d); sc.collection.objects.link(c); sc.camera=c
    d=c.data; d.type='PERSP'; d.clip_start=.02; d.clip_end=12000; d.sensor_fit='HORIZONTAL'; d.angle=math.radians(hfov)
    f=(Vector(look)-Vector(pos)).normalized(); q=f.to_track_quat('-Z','Y') if abs(f.z)<.9995 else Matrix.Identity(3).to_quaternion()
    M=(q.to_matrix()@Matrix.Rotation(roll,3,'Z')).to_4x4(); M.translation=Vector(pos); c.matrix_world=M
    d.dof.use_dof=dof is not None
    if dof: d.dof.focus_distance,d.dof.aperture_fstop=dof
    return cam_vec(M,math.tan(math.radians(hfov)/2))
def cam_vec(M,s): return np.array([*M.translation,*M.col[0][:3],*M.col[1][:3],*(-M.col[2].to_3d()),s],np.float32)
def shadowmap(sun_dir,center,half,path,n=2048):
    """태양 시점 정사영 깊이맵 → 빛내림 계산용"""
    sc=bpy.context.scene; c=sc.camera; keep=(sc.render.resolution_x,sc.render.resolution_y,sc.cycles.samples,sc.cycles.use_denoising); d=Vector(sun_dir).normalized(); M=d.to_track_quat('Z','Y').to_matrix().to_4x4(); M.translation=Vector(center)+d*700
    c.data.type='ORTHO'; c.data.ortho_scale=2*half; c.matrix_world=M; c.data.dof.use_dof=False; sc.render.resolution_x=sc.render.resolution_y=n; sc.cycles.samples=1; sc.cycles.use_denoising=False; render(path); sc.render.resolution_x,sc.render.resolution_y,sc.cycles.samples,sc.cycles.use_denoising=keep; c.data.type='PERSP'
    return cam_vec(M,half)
def render(path): bpy.context.scene.render.filepath=path; bpy.ops.render.render(write_still=True)

def patch(bark,t0=-1.35,dt=.62,z0=.8,z1=9.5,nu=1500,nv=2700):
    """근접 촬영용 초고밀도 수피 (mm 단위 디테일)"""
    Z,T=np.meshgrid(np.linspace(z0,z1,nv),np.linspace(t0-dt,t0+dt,nu),indexing='ij'); P,h,b=trunk(Z,T,True)
    P[...,0]+=.05*np.cos(T); P[...,1]+=.05*np.sin(T); return mesh('patch',P.reshape(-1,3),grid_faces(nv,nu,False),bark,{'h':h,'burn':b})
def clear_trees(cams,sun,keep=.12,seed=3,tmax=30):
    """카메라 길과 태양→줄기 광로를 가리는 나무를 숨긴다 (약간 남겨 빛줄기를 만든다)"""
    rng=np.random.default_rng(seed); P=np.array([c[:3] for c in cams]); s=np.array(sun)/np.linalg.norm(sun); hd=np.hypot(s[0],s[1]); u=s[:2]/hd; tan=s[2]/hd; n=0
    for o in bpy.context.scene.objects:
        if 'tree' not in o: continue
        x,y,z=o.location; H=o['tree']; k=rng.random(); d=np.hypot(P[:,0]-x,P[:,1]-y); near=((d<H*.125+1.6)&(P[:,2]<z+H+3)).any()
        along=x*u[0]+y*u[1]; perp=abs(-x*u[1]+y*u[0]); block=along>0 and perp<7.5 and H>along*tan+4 and k>keep
        o.hide_render=bool(near or block); n+=o.hide_render
    print('hidden',n)
