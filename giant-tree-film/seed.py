"""오프닝: 4mm 씨앗이 내려앉고 싹이 트는 매크로 숏.  python3 seed.py OUT WxH spp [t목록|all]"""
import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
from scene import *; import shots
out,res,spp,ks=sys.argv[1:5]; W,H=map(int,res.split('x')); os.makedirs(out,exist_ok=True); rng=np.random.default_rng(4); U=10. # 1 unit = 10cm
def g(x,y): x,y=np.broadcast_arrays(np.float32(x),np.float32(y)); return .5*fbm(x*.35,y*.35,x*0+2,4)+.10*fbm(x*2.2,y*2.2,x*0,4)-.35*np.exp(-(x*x+y*y)/3)
z0=float(g(0,0)); n=900; u=np.linspace(-1,1,n); u=np.sign(u)*abs(u)**1.5*22; X,Y=np.meshgrid(u,u); m,t=nt('soil'); p=N(t,'ShaderNodeNewGeometry').outputs['Position']; no=N(t,'ShaderNodeTexNoise',{'Vector':p,'Scale':4.,'Detail':9.,'Roughness':.75}).outputs[0]
t.links.new(N(t,'ShaderNodeBsdfDiffuse',{0:ramp(t,no,[(.35,(.012,.006,.004)),(.75,(.085,.043,.022))]),'Normal':N(t,'ShaderNodeBump',{'Height':no,'Distance':.12}).outputs[0]}).outputs[0],N(t,'ShaderNodeOutputMaterial').inputs[0])
mesh('soil',np.stack([X,Y,g(X,Y)],-1).reshape(-1,3),grid_faces(n,n,False),m)
# 마른 바늘잎 (갈색) + 이끼
def litter(k,mat,L,Wd,up,rmax,seedv,rmin=0):
    r=np.random.default_rng(seedv); a=r.random(k)*6.283; q=rmin+(rmax-rmin)*r.random(k)**.7; x,y=q*np.cos(a),q*np.sin(a); d=r.normal(size=(k,3))*[1,1,.25]+[0,0,up]; l=L*r.uniform(.5,1.3,k); C=np.stack([x,y,g(x,y)+.02+.10*r.random(k)**2],-1)
    V,F=blades(r,C,d,l,Wd); return mesh('lit',V,F,mat,{'h':np.repeat(r.random(k),3)},False)
br=mat_leaf('dry',(.07,.028,.012),(.30,.145,.06),.25); mo=mat_leaf('moss',(.025,.055,.008),(.14,.20,.03),.5); litter(26000,br,.75,.017,.02,20,1); 
r=np.random.default_rng(8); C=[];D=[]
for i in range(75):
    a=r.random()*6.283; q=2.0+15*r.random()**.8; cx,cy=q*math.cos(a),q*math.sin(a); s=r.uniform(.35,1.3); k=int(1500*s); v=r.normal(size=(k,3)); v[:,2]=abs(v[:,2]); v/=np.linalg.norm(v,axis=1,keepdims=True); x,y=cx+v[:,0]*s,cy+v[:,1]*s; C.append(np.stack([x,y,g(x,y)+v[:,2]*s*.42],-1)); D.append(v+r.normal(0,.5,(k,3)))
C=np.concatenate(C);V,F=blades(r,C,np.concatenate(D),r.uniform(.07,.17,len(C)),.016); mesh('moss',V,F,mo,{'h':np.repeat(r.random(len(C)),3)},False)
bark=mat_bark('b2',1.)
for x0,y0,x1,y1,rr in((-7,7,1.5,10,.6),(3.4,3.0,8,1.2,.16),(-6,-.4,-2.6,1.9,.12)):
    tt=np.linspace(0,1,60); x=x0+(x1-x0)*tt; y=y0+(y1-y0)*tt+.2*np.sin(tt*7); V,F=tube(np.stack([x,y,g(x,y)+rr*.8],-1),rr*(1-.3*tt),40); h=.6+.5*fbm(V[:,0]*3,V[:,1]*3,V[:,2]*8,4); mesh('st',V+(h[:,None]-.6)*rr*.25,F,bark,{'h':h,'burn':h*0})
# 솔방울 (세쿼이아 구과 약 6cm)
def cone(x,y,a,s):
    B=Bag(); uu=np.linspace(0,np.pi,12); vv=np.linspace(0,2*np.pi,14,endpoint=False); A,Bv=np.meshgrid(uu,vv,indexing='ij'); S0=np.stack([np.sin(A)*np.cos(Bv),np.sin(A)*np.sin(Bv),np.cos(A)],-1).reshape(-1,3)
    for i in range(46):
        f=(i+.5)/46; th=i*2.399; z=1-2*f; q=math.sqrt(1-z*z); c=np.array([q*math.cos(th)*.72,q*math.sin(th)*.72,z*1.05]); nn=c/np.linalg.norm(c); tx=np.array([-math.sin(th),math.cos(th),0]); ty=np.cross(nn,tx); B.add(c+S0@np.stack([tx*.25,ty*.10,nn*.13]),grid_faces(12,14)[:,::-1])
    V,F,_=B.get(); o=mesh('cone',V,F,mat_simple('cone',(.16,.075,.035))); o.scale=(s,)*3; o.rotation_euler=(1.45,.2,a); o.location=(x,y,float(g(x,y))+s*.7)
cone(-2.3,1.5,.6,.42); cone(2.9,2.6,2.2,.38)
# 씨앗: 날개 달린 납작한 타원
A,B_=np.meshgrid(np.linspace(0,1,14),np.linspace(0,2*np.pi,30,endpoint=False),indexing='ij'); wing=np.stack([A*np.cos(B_)*.17,A*np.sin(B_)*.115,.012*np.sin(3*A)+.02*A*A*np.cos(B_)],-1).reshape(-1,3); sd=mesh('seed',wing,grid_faces(14,30),mat_leaf('sd',(.42,.22,.08),(.55,.30,.12),.55),{'h':np.full(len(wing),.6)})
core=mesh('core',np.stack([np.cos(B_)*np.sin(A*np.pi)*.13,np.sin(B_)*np.sin(A*np.pi)*.04,np.cos(A*np.pi)*.03],-1).reshape(-1,3),grid_faces(14,30)[:,::-1],mat_simple('co',(.09,.035,.015))); core.parent=sd
green=mat_leaf('spr',(.12,.24,.03),(.24,.36,.05),.55); stem=mat_simple('stem',(.32,.10,.05),.5); LAND=.36
def sprout(q):
    """q 0..1 성장"""
    for o in [o for o in bpy.context.scene.objects if o.name.startswith('spr_')]: bpy.data.objects.remove(o)
    if q<=.01: return
    H=1.75*q**.85; s=np.linspace(0,1,24); bend=(1-ss(.15,.75,q))*1.5; ang=bend*s**2; dz=np.cos(ang*1.6); dx=np.sin(ang*1.6); x=np.concatenate([[0],np.cumsum(dx)[:-1]])*H/24; z=np.concatenate([[0],np.cumsum(dz)[:-1]])*H/24; P=np.stack([x+.05*np.sin(s*4)*q,.04*np.sin(s*3)*q,z0-.05+z],-1); V,F=tube(P,.036*(1-.35*s)*min(1,q*3+.3),12); mesh('spr_s',V,F,stem)
    tip=P[-1]; d0=P[-1]-P[-3]; d0/=np.linalg.norm(d0); B=Bag(); op=ss(.35,.85,q); e1=np.cross(d0,[0,1,0]); e1/=np.linalg.norm(e1); e2=np.cross(d0,e1)
    def leaf(c,dirv,L,w):
        u=np.linspace(0,1,14); sd_=np.cross(dirv,d0+1e-3); sd_/=np.linalg.norm(sd_); nrm=np.cross(sd_,dirv); W_=w*np.sin(np.pi*np.clip(u*.9+.08,0,1))**.6; mid=c+dirv*(u*L)[:,None]-np.array([0,0,1])*(.16*L*u**2*op)[:,None]; V=np.stack([mid-sd_*W_[:,None],mid-nrm*.25*w,mid+sd_*W_[:,None]],1).reshape(-1,3); B.add(V,grid_faces(14,3,False),.5+.4*np.repeat(u,3))
    for i in range(5): a=i*6.283/5+.4; r_=np.cos(a)*e1+np.sin(a)*e2; dv=d0*(1-.78*op)+r_*(.12+op*.95); leaf(tip,dv/np.linalg.norm(dv),.62*ss(.1,.8,q)+.08,.040)
    q2=ss(.62,1,q)
    if q2>0:
        for i in range(9): a=i*2.399; r_=np.cos(a)*e1+np.sin(a)*e2; dv=d0*(1.3-.09*i)+r_*(.25+.07*i); leaf(tip+d0*.015*(9-i),dv/np.linalg.norm(dv),.34*q2,.026)
    V,F,h=B.get(); mesh('spr_l',V,F,green,{'h':h})
def state(t):
    f=np.clip(t/LAND,0,1); x=(.75*np.cos(f*9+.5))*(1-f)**.9*1.1; y=.55*np.sin(f*9)*(1-f); z=z0+.30+3.4*(1-f)**1.0; bury=ss(LAND+.10,LAND+.26,t)
    sd.scale=(1.5,)*3; sd.location=(x,y,z-.0*bury); sd.rotation_euler=((1-f)*(.9*math.sin(f*30))+.12,(1-f)*.8*math.cos(f*23),f*34*(1-.35*f)); sprout(float(ss(LAND+.10,1.02,t)))
def cam(t):
    q=e_(t); return ((-.5+1.0*q,-7.6+1.9*q,z0+1.35-.25*q),(0,.0,z0+1.15-.15*q),40)
e_=shots.e; setup(W,H,int(spp)); S=(-.45,.72,.55); light(S,(1,.70,.40),16,(.40,.50,.62),(.12,.10,.08)); bpy.context.scene.cycles.max_bounces=3; bpy.context.scene.cycles.diffuse_bounces=2
# 숲 그늘 속 한 줄기 빛: 고보(구멍 뚫린 가림판)
r=np.random.default_rng(12); D_=np.array(S)/np.linalg.norm(S); e1=np.cross(D_,[0,0,1]); e1/=np.linalg.norm(e1); e2=np.cross(D_,e1); V=[];F=[]
n=90; aa=np.linspace(-14,14,n); 
for i in range(n-1):
    for j in range(n-1):
        c=(aa[i]+.15,aa[j]+.15); hole=(c[0]**2+c[1]**2)<(1.75+.5*math.sin(3*math.atan2(c[1],c[0])))**2 or fbm(np.float32([c[0]*.5]),np.float32([c[1]*.5]),np.float32([3]),3)[0]>.33
        if not hole:
            k=len(V); V+= [np.array([0,0,z0+.6])+D_*16+e1*aa[i+a]+e2*aa[j+b] for a,b in((0,0),(1,0),(1,1),(0,1))]; F.append([k,k+1,k+2,k+3])
go=mesh('gobo',V,F,mat_simple('blk',(0,0,0)),smooth=False); go.visible_camera=False; go.visible_diffuse=False
NF=int(9*24); smf=out+'/seed_sm.exr'; camera(*cam(0)); state(0); go.visible_camera=True; np.save(out+'/seed_sc.npy',shadowmap(S,(0,0,z0),13,smf,1024)); go.visible_camera=False
for k in ([k for k in range(NF) if k<92 or k%2==1 or k==NF-1] if ks=='all' else [int(float(x)*(NF-1)) for x in ks.split('/')]):
    p=f'{out}/seed_{k:03d}'
    if os.path.exists(p+'.npy'): continue
    t=k/(NF-1); T=time.time(); state(t); c=camera(*cam(t),dof=(7.3-1.6*e_(t),1.1/ (1.0))); bpy.context.scene.cycles.seed=k; bpy.context.scene.camera.data.dof.aperture_fstop=.28; render(p+'.exr'); np.save(p+'.npy',c); print('KEY seed',k,round(time.time()-T,1),flush=True)
