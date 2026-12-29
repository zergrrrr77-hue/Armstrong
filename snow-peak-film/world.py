"""설산 장면 (Blender Cycles)"""
import sys,os; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(D,'..','giant-tree-film')); sys.path.insert(1,D)
from scene import *
import scene
T=np.load(os.environ['TERRAIN']); HM=T['H']; CELL=float(T['cell']); X0=float(T['X0']); LAKE=float(T['lake'])
def hz(x,y):
    u=(np.asarray(x)-X0)/CELL; v=(np.asarray(y)-X0)/CELL; i=np.clip(u.astype(int),0,HM.shape[1]-2); j=np.clip(v.astype(int),0,HM.shape[0]-2); a=u-i;b=v-j; return HM[j,i]*(1-a)*(1-b)+HM[j,i+1]*a*(1-b)+HM[j+1,i]*(1-a)*b+HM[j+1,i+1]*a*b
def M(t,op,a,b=None,c=None):
    inp={0:a}; 
    if b is not None: inp[1]=b
    if c is not None: inp[2]=c
    return N(t,'ShaderNodeMath',inp,operation=op).outputs[0]
def noise(t,vec,scale,detail=5.,rough=.6): return N(t,'ShaderNodeTexNoise',{'Vector':vec,'Scale':scale,'Detail':detail,'Roughness':rough}).outputs[0]
def mat_mount():
    m,t=nt('mount'); s=N(t,'ShaderNodeAttribute',attribute_name='h').outputs['Fac']; g=N(t,'ShaderNodeNewGeometry').outputs['Position']; st=N(t,'ShaderNodeMapping',{0:g,3:(1,1,3.2)}).outputs[0]
    n1=noise(t,st,.010,12.,.68); n2=noise(t,g,.055,8.,.7); f=ramp(t,M(t,'ADD',s,M(t,'MULTIPLY',M(t,'SUBTRACT',n2,.5),1.1)),[(.42,(0,0,0)),(.56,(1,1,1))])
    rock=ramp(t,n1,[(.3,(.022,.022,.026)),(.52,(.075,.068,.066)),(.75,(.17,.15,.14))]); wind=noise(t,N(t,'ShaderNodeMapping',{0:g,3:(.05,.16,.08)}).outputs[0],1.,6.,.6); fine=noise(t,g,.9,5.,.6)
    bs=N(t,'ShaderNodeBump',{'Height':wind,'Strength':.55,'Distance':2.2}).outputs[0]; bs2=N(t,'ShaderNodeBump',{'Height':fine,'Strength':.35,'Distance':.25,'Normal':bs}).outputs[0]; br=N(t,'ShaderNodeBump',{'Height':n1,'Strength':1.,'Distance':34.}).outputs[0]
    sn=N(t,'ShaderNodeBsdfPrincipled',{'Base Color':(.86,.89,.94,1),'Roughness':.55,'Normal':bs2}); 
    sn.inputs['Specular IOR Level'].default_value=.25
    ro=N(t,'ShaderNodeBsdfDiffuse',{0:rock,'Normal':br}).outputs[0]; t.links.new(N(t,'ShaderNodeMixShader',{0:f,1:ro,2:sn.outputs[0]}).outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def mat_lake():
    m,t=nt('lake'); m.pass_index=7; g=N(t,'ShaderNodeNewGeometry').outputs['Position']; n=noise(t,g,.35,3.); b=N(t,'ShaderNodeBump',{'Height':n,'Strength':.03,'Distance':.25}).outputs[0]
    gl=N(t,'ShaderNodeBsdfGlossy',{0:(.80,.88,.96,1),'Roughness':.018,'Normal':b}).outputs[0]; di=N(t,'ShaderNodeBsdfDiffuse',{0:(.006,.012,.018,1)}).outputs[0]; fr=N(t,'ShaderNodeFresnel',{0:1.6,1:b}).outputs[0]
    t.links.new(N(t,'ShaderNodeMixShader',{0:fr,1:di,2:gl}).outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def mat_snowtree():
    """눈을 인 침엽: 위를 향한 면은 하얗게"""
    m,t=nt('snowfir'); a=N(t,'ShaderNodeAttribute',attribute_name='h').outputs['Fac']; g=N(t,'ShaderNodeNewGeometry'); nz=M(t,'ABSOLUTE',N(t,'ShaderNodeSeparateXYZ',{0:g.outputs['True Normal']}).outputs[2]); n=noise(t,g.outputs['Position'],.9,3.)
    f=ramp(t,M(t,'ADD',M(t,'MULTIPLY',nz,.75),M(t,'MULTIPLY',n,.7)),[(.40,(0,0,0)),(.60,(1,1,1))]); gr=ramp(t,a,[(0,(.006,.016,.012)),(1,(.022,.045,.026))]); d=N(t,'ShaderNodeBsdfDiffuse',{0:N(t,'ShaderNodeMixRGB',{0:f,1:gr,2:(.84,.88,.94,1)}).outputs[0]}).outputs[0]
    t.links.new(d,N(t,'ShaderNodeOutputMaterial').inputs[0]); return m
def build(near=None):
    n=HM.shape[0]; u=X0+CELL*np.arange(n); X,Y=np.meshgrid(u,u); mt=mat_mount(); mesh('mount',np.stack([X,Y,HM],-1).reshape(-1,3),grid_faces(n,n,False),mt,{'h':T['snow']})
    # 호수: 물(거울) + 눈 덮인 얼음판
    mesh('lake',[[-2500,-8500,LAKE],[2500,-8500,LAKE],[2500,-1500,LAKE],[-2500,-1500,LAKE]],[[0,1,2,3]],mat_lake()); rng=np.random.default_rng(5)
    ys=-6420+np.cumsum(np.linspace(.35,9,520)); xs=np.linspace(-1,1,700); A,B_=np.meshgrid(xs,ys); X=A*(40+(B_+6420)*.75); f=fbm(X/26,B_/26,X*0+8,5)+.35*fbm(X/160,B_/160,X*0,3); z=np.clip((f-.13)*1.6,-.12,.22)+.02*fbm(X/3,B_/3,X*0,4); mesh('ice',np.stack([X,B_,LAKE+z],-1).reshape(-1,3),grid_faces(520,700,False),mt,{'h':np.full(X.size,1.2)})
    sf=mat_snowtree(); bark=mat_simple('dark',(.035,.026,.022)); fs=[scene.fir(70+i,bark,sf,H,.8) for i,H in enumerate((34,28,22,15,8))]; cnt=0
    # 숲: 한꺼번에(벡터) 계산. 넓은 숲 + 카메라 주변의 빽빽한 숲
    x=rng.uniform(-2600,2600,60000); y=rng.uniform(-6950,-1500,60000); h=hz(x,y); sl=np.hypot(hz(x+6,y)-h,hz(x,y+6)-h)/6; q=lambda a,s,z:fbm((a[0]/s).astype(np.float32),(a[1]/s).astype(np.float32),np.full(len(a[0]),z,np.float32),3)
    ok=(h>LAKE+2.5)&(h<760)&(rng.random(60000)<np.clip(1.25-h/760,0,1)*(sl<.95)*(.35+.9*(q((x,y),220,1)>-.12))); P=list(zip(x[ok],y[ok],h[ok]))[:17000]
    x=rng.normal(900,190,9000); y=rng.uniform(-5110,-4350,9000); h=hz(x,y); ok=(h>=LAKE+5)&(q((x,y),70,5)>=-.05)&(rng.random(9000)<.30); P+=list(zip(x[ok],y[ok],h[ok]))
    for x,y,h in P:
        o=fs[int(rng.choice(5,p=[.26,.3,.24,.13,.07]))].copy(); bpy.context.scene.collection.objects.link(o); s=rng.uniform(.75,1.2); o.location=(x,y,h-.5); o.rotation_euler=(rng.normal(0,.02),rng.normal(0,.02),rng.random()*6.28); o.scale=(s*1.05,s*1.05,s)
    print('trees',len(P))
