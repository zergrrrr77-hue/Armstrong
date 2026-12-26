"""천 년 만에 열리는 시계 — Blender(Cycles) 장면.  bpy 5.x
사용: python3 scene.py <출력폴더> <가로> <세로> <샘플> <프레임...|시작-끝[:간격]>"""
import bpy,math,random,sys,os,time,numpy as np
from mathutils import Vector,Matrix,Euler
OUT,W,H,SPP=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])
FR=[]
for a in sys.argv[5:]:
    if '-' in a:
        r,_,s=a.partition(':');x,y=map(int,r.split('-'));FR+=range(x,y,int(s or 1))
    else:FR.append(int(a))
FPS=24;DUR=15.;TAU=math.tau;R=random.Random(11)
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
# ---------------- 재질 도우미
def new(name):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear();o=t.nodes.new('ShaderNodeOutputMaterial');return m,t,o
def N(t,k,**kw):
    n=t.nodes.new(k)
    for a,v in kw.items():setattr(n,a,v)
    return n
def val(t,op,*v):
    n=N(t,'ShaderNodeMath',operation=op)
    for i,x in enumerate(v):
        if isinstance(x,(int,float)):n.inputs[i].default_value=x
        else:t.links.new(x,n.inputs[i])
    return n.outputs[0]
def noise(t,vec,scale,det=6,rough=.6):
    n=N(t,'ShaderNodeTexNoise');n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=det;n.inputs['Roughness'].default_value=rough;t.links.new(vec,n.inputs['Vector']);return n.outputs[0]
def rng(t,x,a,b,c,d):
    n=N(t,'ShaderNodeMapRange')
    for k,v in zip(('From Min','From Max','To Min','To Max'),(a,b,c,d)):n.inputs[k].default_value=v
    t.links.new(x,n.inputs['Value']);return n.outputs[0]
def mixc(t,f,a,b):
    n=N(t,'ShaderNodeMix',data_type='RGBA')
    if isinstance(f,(int,float)):n.inputs[0].default_value=f
    else:t.links.new(f,n.inputs[0])
    for i,x in((6,a),(7,b)):
        if isinstance(x,tuple):n.inputs[i].default_value=(*x,1)
        else:t.links.new(x,n.inputs[i])
    return n.outputs[2]
def metal(name,col,rough,brush=0,grime=.35,coat=0):
    m,t,o=new(name);b=N(t,'ShaderNodeBsdfPrincipled');b.inputs['Metallic'].default_value=1;tc=N(t,'ShaderNodeTexCoord').outputs['Object']
    n1=noise(t,tc,3.2,8,.65);n2=noise(t,tc,38,5,.7);sx=N(t,'ShaderNodeMapping');sx.inputs['Scale'].default_value=(6,6,240);t.links.new(tc,sx.inputs['Vector']);n3=noise(t,sx.outputs[0],3,3)
    r=val(t,'ADD',rng(t,n1,.35,.7,rough*.65,rough*1.5),rng(t,n2,.5,.8,0,.10));t.links.new(r,b.inputs['Roughness'])
    dark=tuple(c*.32 for c in col);t.links.new(mixc(t,rng(t,n1,.30,.62,grime,0),col,dark),b.inputs['Base Color'])
    bp=N(t,'ShaderNodeBump');bp.inputs['Strength'].default_value=.10+brush;bp.inputs['Distance'].default_value=.0025;t.links.new(val(t,'ADD',val(t,'MULTIPLY',n3,brush*4),n2),bp.inputs['Height']);t.links.new(bp.outputs[0],b.inputs['Normal']);b.inputs['Coat Weight'].default_value=coat
    t.links.new(b.outputs[0],o.inputs[0]);return m
GOLD=metal('gold',(1.,.66,.26),.17);BRASS=metal('brass',(.90,.60,.24),.25,.12);ROSE=metal('rose',(.95,.50,.32),.20);STEEL=metal('steel',(.62,.64,.68),.22,.15);BLUED=metal('blued',(.035,.085,.30),.16,0,.2);DARK=metal('gun',(.10,.10,.115),.32,.1)
def glassy(name,col,rough=.0,ior=1.76,emit=None):
    m,t,o=new(name);b=N(t,'ShaderNodeBsdfPrincipled');b.inputs['Base Color'].default_value=(*col,1);b.inputs['Transmission Weight'].default_value=1;b.inputs['Roughness'].default_value=rough;b.inputs['IOR'].default_value=ior
    if emit:b.inputs['Emission Color'].default_value=(*emit[0],1);b.inputs['Emission Strength'].default_value=emit[1]
    t.links.new(b.outputs[0],o.inputs[0]);return m,b
RUBY,_=glassy('ruby',(.85,.02,.05),.02,1.76,((1,.02,.04),.12))
# 꽃잎: 칠보 바탕 + 금선 세공
def petalmat(name,ena,dens):
    m,t,o=new(name);a=N(t,'ShaderNodeAttribute');a.attribute_name='pv';s=N(t,'ShaderNodeSeparateColor');t.links.new(a.outputs['Color'],s.inputs[0]);u,v=s.outputs[0],s.outputs[1]
    au=val(t,'ABSOLUTE',val(t,'SUBTRACT',val(t,'MULTIPLY',u,2.),1.));tc=N(t,'ShaderNodeTexCoord').outputs['Object']
    edge=rng(t,au,.80,.83,0,1);e2=val(t,'MULTIPLY',rng(t,au,.70,.715,0,1),rng(t,au,.745,.73,0,1))
    ch=val(t,'FRACT',val(t,'ADD',val(t,'MULTIPLY',v,dens),val(t,'MULTIPLY',au,2.4)));l1=rng(t,val(t,'ABSOLUTE',val(t,'SUBTRACT',ch,.5)),.055,.035,0,1)
    ch2=val(t,'FRACT',val(t,'SUBTRACT',val(t,'MULTIPLY',v,dens),val(t,'MULTIPLY',au,2.4)));l2=rng(t,val(t,'ABSOLUTE',val(t,'SUBTRACT',ch2,.5)),.055,.035,0,1)
    mid=rng(t,au,.035,.02,0,1);tip=rng(t,v,.90,.915,0,1);bot=rng(t,v,.075,.06,0,1);g=edge
    for q in(e2,l1,l2,mid,tip,bot):g=val(t,'MAXIMUM',g,q)
    vo=N(t,'ShaderNodeTexVoronoi');vo.inputs['Scale'].default_value=26;t.links.new(tc,vo.inputs['Vector']);star=rng(t,vo.outputs['Distance'],.13,.08,0,1);g=val(t,'MAXIMUM',g,val(t,'MULTIPLY',star,.9))
    n1=noise(t,tc,5,7);n2=noise(t,tc,60,4);en=mixc(t,rng(t,n1,.35,.68,0,1),ena,tuple(c*.25 for c in ena));gc=mixc(t,rng(t,n1,.3,.6,.4,0),(1.,.66,.26),(.34,.17,.05))
    b=N(t,'ShaderNodeBsdfPrincipled');t.links.new(mixc(t,g,en,gc),b.inputs['Base Color']);t.links.new(val(t,'MULTIPLY',g,1.),b.inputs['Metallic'])
    t.links.new(val(t,'ADD',rng(t,g,0,1,.07,.19),rng(t,n2,.5,.8,0,.08)),b.inputs['Roughness']);b.inputs['Coat Weight'].default_value=.6;b.inputs['Coat Roughness'].default_value=.03
    bp=N(t,'ShaderNodeBump');bp.inputs['Strength'].default_value=.55;bp.inputs['Distance'].default_value=.006;t.links.new(val(t,'ADD',g,val(t,'MULTIPLY',n2,.05)),bp.inputs['Height']);t.links.new(bp.outputs[0],b.inputs['Normal']);t.links.new(b.outputs[0],o.inputs[0]);return m
PM=[petalmat('p0',(.004,.022,.085),13),petalmat('p1',(.003,.055,.060),11),petalmat('p2',(.070,.006,.020),9)]
# ---------------- 형상 도우미
def obj(name,v,f,mat,par=None,angle=35,bev=0,smooth=True):
    me=bpy.data.meshes.new(name);me.from_pydata([tuple(map(float,p)) for p in v],[],[tuple(map(int,q)) for q in f]);me.validate();me.materials.append(mat)
    import bmesh
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
    if smooth:me.shade_smooth();me.set_sharp_from_angle(angle=math.radians(angle))
    ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
    if par:ob.parent=par
    if bev:
        m=ob.modifiers.new('b','BEVEL');m.width=bev;m.segments=2;m.limit_method='ANGLE';m.angle_limit=math.radians(40);m.harden_normals=False
    return ob
def empty(par=None,name='e'):
    e=bpy.data.objects.new(name,None);sc.collection.objects.link(e)
    if par:e.parent=par
    return e
def lathe(name,prof,mat,n=192,par=None,bev=0):
    k=len(prof);v=[];f=[]
    for i in range(n):
        a=TAU*i/n;v+=[(r*math.cos(a),r*math.sin(a),z) for r,z in prof]
    for i in range(n):
        for j in range(k):
            a,b=i*k+j,((i+1)%n)*k+j;c,d=((i+1)%n)*k+(j+1)%k,i*k+(j+1)%k;f.append((a,b,c,d))
    return obj(name,v,f,mat,par,32,bev)
def boxes(name,L,mat,par=None,bev=.002): # (중심xyz, 크기xyz, z회전)
    v=[];f=[]
    for c,s,a in L:
        o=len(v);ca,sa=math.cos(a),math.sin(a)
        for i in range(8):
            x,y,z=(s[0]/2 if i&1 else -s[0]/2),(s[1]/2 if i&2 else -s[1]/2),(s[2]/2 if i&4 else -s[2]/2);v.append((c[0]+x*ca-y*sa,c[1]+x*sa+y*ca,c[2]+z))
        f+=[tuple(o+q for q in F) for F in((0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5))]
    return obj(name,v,f,mat,par,30,bev)
def gear(T,mod,th,mat,spokes=5,par=None,hub=True):
    rp=T*mod/2;ro=rp+mod*.92;rr=rp-mod*1.15;ri=rr-mod*1.5-.008;e=empty(par,'gear');pts=[]
    for i in range(T):
        a0=TAU*i/T;w=TAU/T
        for da,r in((-.27,rr),(-.235,rp-mod*.35),(-.17,rp+mod*.35),(-.095,ro),(.095,ro),(.17,rp+mod*.35),(.235,rp-mod*.35),(.27,rr)):pts.append((a0+da*w,r))
    n=len(pts);v=[];f=[]
    for z in(-th/2,th/2):
        v+=[(r*math.cos(a),r*math.sin(a),z) for a,r in pts];v+=[(ri*math.cos(a),ri*math.sin(a),z) for a,r in pts]
    for i in range(n):
        j=(i+1)%n;f+=[(i,j,2*n+j,2*n+i),(n+i,3*n+i,3*n+j,n+j),(i,n+i,n+j,j),(2*n+i,2*n+j,3*n+j,3*n+i)]
    obj('teeth',v,f,mat,e,28,min(.0022,mod*.08))
    lathe('rim',[(ri+.002,th*.5),(ri+.002,th*.72),(ri+mod*.9,th*.72),(ri+mod*.9,th*.5)],mat,96,e,.001)
    if hub:
        rh=max(.022,rp*.17);boxes('sp',[((math.cos(a)*(rh+ri)/2,math.sin(a)*(rh+ri)/2,0),(ri-rh+.012,max(.012,rp*.085),th*.75),a) for a in [TAU*k/spokes for k in range(spokes)]],mat,e,.0025)
        lathe('hub',[(rh*.42,-th*.7),(rh,-th*.7),(rh,th*.6),(rh*.8,th*.9),(rh*.42,th*.9)],mat,64,e,.0012)
        lathe('jewel',[(0.0001,th*.5),(rh*.42,th*.5),(rh*.42,th*.95),(rh*.25,th*1.12),(0.0001,th*1.15)],RUBY,48,e)
    return e,rp
def ringm(name,r,w,h,mat,par,ticks=72,tmat=None,n=256):
    e=empty(par,name);lathe(name,[(r-w/2,-h/2),(r+w/2,-h/2),(r+w/2,h/2),(r-w/2,h/2)],mat,n,e,min(w,h)*.12)
    if ticks:
        L=[]
        for s in(1,-1):
            for i in range(ticks):
                a=TAU*i/ticks;b=i%6==0;L.append(((math.cos(a)*r,math.sin(a)*r,s*h/2),(w*(.72 if b else .36),r*TAU/ticks*(.22 if b else .11),h*.10),a))
        boxes(name+'t',L,tmat or BLUED,e,0)
    return e
# ---------------- 받침과 톱니
root=empty(None,'root')
lathe('base',[(.001,-.36),(2.02,-.36),(2.06,-.33),(2.06,-.30),(1.99,-.27),(1.96,-.20),(2.0,-.16),(2.0,-.12),(.001,-.12)],DARK,256,root,.006)
lathe('base2',[(1.78,-.13),(1.995,-.13),(1.995,-.035),(1.96,-.01),(1.80,-.01),(1.78,-.03)],BRASS,256,root,.004)
boxes('kn',[((math.cos(a)*2.055,math.sin(a)*2.055,-.315),(.02,.022,.05),a) for a in [TAU*i/200 for i in range(200)]],GOLD,root,.003)
lathe('plate',[(.36,-.125),(1.78,-.125),(1.78,-.105),(.36,-.105)],BLUED,200,root)
boxes('per',[((math.cos(a)*1.45,math.sin(a)*1.45,-.103),(.60,.0035,.004),a+.25) for a in [TAU*i/220 for i in range(220)]],GOLD,root,0)
# 문자판 고리 (잠금 고리)
dial=empty(root,'dial');lathe('dialr',[(1.80,-.012),(1.955,-.012),(1.955,.012),(1.80,.012)],ROSE,256,dial,.004)
boxes('dt',[((math.cos(a)*(1.94-(.012 if i%5 else .02)),math.sin(a)*(1.94-(.012 if i%5 else .02)),.0125),((.024 if i%5 else .04),(.004 if i%5 else .009),.004),a) for i,a in [(i,TAU*i/120) for i in range(120)]],BLUED,dial,0)
for i,s in enumerate(['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI']):
    cu=bpy.data.curves.new('n','FONT');cu.body=s;cu.size=.105;cu.extrude=.005;cu.bevel_depth=.0012;cu.align_x='CENTER';cu.align_y='CENTER';cu.materials.append(BLUED);o=bpy.data.objects.new('n',cu);sc.collection.objects.link(o);o.parent=dial;a=math.pi/2-TAU*i/12;o.location=(math.cos(a)*1.865,math.sin(a)*1.865,.015);o.rotation_euler=(0,0,a-math.pi/2)
# 중심 큰 톱니 + 둘레 톱니열 (실제로 맞물림)
MOD=.0245;sunT=88;sun,rs=gear(sunT,MOD,.055,GOLD,8,root,False);sun.location.z=-.03
gears=[(sun,1.,0.)];mats=[STEEL,BRASS,ROSE,BLUED,BRASS,STEEL,GOLD]
def mesh_phase(ang,T1,ph1,T2): # 두 톱니가 맞물리는 초기 위상
    x=((ang-ph1)*T1/TAU)%1;return (ang+math.pi)+(x-.5)*TAU/T2
TT=[22,14,26,12,20,16,28,13,18,24,15,21,12,25,17,14,23,13,19,27,12,16];HF=lambda T:math.asin((T*MOD/2+MOD*1.05)/(rs+T*MOD/2))
use=[];tot=0
for T in TT:
    if tot+2*HF(T)<TAU:use.append(T);tot+=2*HF(T)
gap=(TAU-tot)/len(use);a=0;print('톱니',len(use),'간격',round(gap,4))
for i,T in enumerate(use):
    rp=T*MOD/2;half=HF(T)+gap/2;a+=half
    e,_=gear(T,MOD,.05,mats[i%7],5 if T>15 else 4,root);d=rs+rp;e.location=(math.cos(a)*d,math.sin(a)*d,-.03+(0 if i%2 else .004));gears.append((e,-sunT/T,mesh_phase(a,sunT,0,T)));
    if T>=20: # 위에 겹친 작은 톱니
        e2,_=gear(int(T*.55),MOD*.8,.035,mats[(i+3)%7],4,root);e2.location=(math.cos(a)*d,math.sin(a)*d,.032);gears.append((e2,-sunT/T,.3))
    lathe('post',[(.001,-.12),(.03,-.12),(.03,-.06),(.001,-.06)],STEEL,32,root).location=(math.cos(a)*d,math.sin(a)*d,0);a+=half
boxes('scr',[],STEEL) if 0 else None
for i in range(24):
    b=TAU*(i+.5)/24;s=lathe('screw',[(.001,-.10),(.019,-.10),(.019,-.084),(.014,-.078),(.001,-.078)],STEEL,32,root,.001);s.location=(math.cos(b)*1.735,math.sin(b)*1.735,0);q=boxes('slot',[((0,0,-.0775),(.026,.0045,.004),R.random()*3)],DARK,root,0);q.location=s.location
# 꽃받침
lathe('cup',[(.20,-.05),(.52,-.05),(.54,-.02),(.50,.03),(.42,.055),(.38,.03),(.20,.03)],GOLD,192,root,.004)
boxes('cupn',[((math.cos(b)*.525,math.sin(b)*.525,-.012),(.03,.016,.045),b) for b in [TAU*i/64 for i in range(64)]],BRASS,root,.003)
# ---------------- 꽃잎
from scipy.interpolate import PchipInterpolator as PC
vk=[0,.12,.30,.52,.72,.88,1.];PR=PC(vk,[.36,.60,.80,.77,.49,.20,.004]);PZ=PC(vk,[0,.12,.42,.88,1.27,1.52,1.74])
petals=[]
def petal(layer,k,cnt,scale,hw):
    nu,nv=22,56;V_=[];F=[];col=[]
    for s,off in((0,0.),(1,-.022)):
        for j in range(nv+1):
            v=j/nv;r=float(PR(v))*scale;z=float(PZ(v))*scale;dv=.01;tr=float(PR(min(1,v+dv))-PR(max(0,v-dv)));tz=float(PZ(min(1,v+dv))-PZ(max(0,v-dv)));q=math.hypot(tr,tz);nr,nz=tz/q,-tr/q
            for i in range(nu+1):
                u=-1+2*i/nu;w=hw*(1 if v<.86 else 1);cv=.030*(1-u*u)*math.sin(math.pi*min(1,v*1.02));rr=r+(off+cv)*nr;zz=z+(off+cv)*nz;aa=u*w;V_.append((max(rr,.0005)*math.cos(aa),max(rr,.0005)*math.sin(aa),zz));col.append((i/nu,v,layer/3,1))
    m=(nu+1)*(nv+1);I=lambda s,j,i:s*m+j*(nu+1)+i
    for j in range(nv):
        for i in range(nu):F+=[(I(0,j,i),I(0,j,i+1),I(0,j+1,i+1),I(0,j+1,i)),(I(1,j,i),I(1,j+1,i),I(1,j+1,i+1),I(1,j,i+1))]
        F+=[(I(0,j,0),I(0,j+1,0),I(1,j+1,0),I(1,j,0)),(I(0,j,nu),I(1,j,nu),I(1,j+1,nu),I(0,j+1,nu))]
    for i in range(nu):F+=[(I(0,0,i),I(1,0,i),I(1,0,i+1),I(0,0,i+1)),(I(0,nv,i),I(0,nv,i+1),I(1,nv,i+1),I(1,nv,i))]
    h0=(float(PR(0))*scale,0,.03);V2=[(x-h0[0],y,z) for x,y,z in V_]
    piv=empty(root,'piv');piv.rotation_euler=(0,0,TAU*(k+(.5 if layer%2 else 0))/cnt);hin=empty(piv,'hin');hin.location=h0
    o=obj('petal',V2,F,PM[layer],hin,40,.0025);ca=o.data.color_attributes.new('pv','FLOAT_COLOR','POINT');ca.data.foreach_set('color',np.array(col,'f4').ravel())
    boxes('hinge',[((0,0,0),(.045,.13*scale,.035),0)],BRASS,hin,.006);petals.append((hin,layer,k))
for k in range(8):petal(0,k,8,1.0,TAU/16*.985)
for k in range(8):petal(1,k,8,.925,TAU/16*.93)
for k in range(8):petal(2,k,8,.85,TAU/16*.80)
# ---------------- 중심의 빛
core=empty(root,'core');CG,cgb=glassy('coreg',(1,.80,.50),.02,1.5)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.15);cr=bpy.context.object;cr.parent=core;cr.data.materials.append(CG);cr.data.shade_flat()
m,t,o=new('corelight');ce=N(t,'ShaderNodeEmission');ce.inputs[0].default_value=(1,.52,.17,1);t.links.new(ce.outputs[0],o.inputs[0]);bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=.075);ci=bpy.context.object;ci.parent=core;ci.data.materials.append(m)
pl=bpy.data.lights.new('pl','POINT');pl.color=(1,.56,.24);pl.shadow_soft_size=.09;plo=bpy.data.objects.new('pl',pl);sc.collection.objects.link(plo);plo.parent=core
stem=lathe('stem',[(.001,0),(.028,0),(.028,1),(.001,1)],GOLD,48,root)
# ---------------- 천구 고리와 행성
def planet(name,cols,scale,stretch,rough=.25,metalness=0,coat=1.):
    m,t,o=new(name);b=N(t,'ShaderNodeBsdfPrincipled');tc=N(t,'ShaderNodeTexCoord').outputs['Object'];mp=N(t,'ShaderNodeMapping');mp.inputs['Scale'].default_value=stretch;t.links.new(tc,mp.inputs[0]);n0=N(t,'ShaderNodeTexNoise');n0.inputs['Scale'].default_value=scale;n0.inputs['Detail'].default_value=10;n0.inputs['Distortion'].default_value=1.3;t.links.new(mp.outputs[0],n0.inputs['Vector'])
    c=N(t,'ShaderNodeValToRGB');e=c.color_ramp.elements;e[0].position=.28;e[0].color=(*cols[0],1);e[1].position=.74;e[1].color=(*cols[-1],1)
    for i,x in enumerate(cols[1:-1]):q=e.new(.28+.46*(i+1)/(len(cols)-1));q.color=(*x,1)
    t.links.new(n0.outputs[0],c.inputs[0]);t.links.new(c.outputs[0],b.inputs['Base Color']);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metalness;b.inputs['Coat Weight'].default_value=coat;b.inputs['Coat Roughness'].default_value=.02;b.inputs['Subsurface Weight'].default_value=.0;t.links.new(b.outputs[0],o.inputs[0]);return m
PL=[planet('jup',[(.42,.16,.06),(.80,.52,.30),(.92,.78,.58),(.55,.22,.09)],2.2,(1,1,7)),planet('earth',[(.004,.03,.15),(.01,.10,.32),(.10,.26,.10),(.80,.86,.90)],6,(1,1,1)),planet('mars',[(.20,.03,.01),(.52,.12,.04),(.75,.28,.12)],7,(1,1,1.5)),planet('ice',[(.03,.16,.26),(.16,.44,.55),(.62,.85,.90)],3,(1,1,4)),planet('moon',[(.07,.07,.075),(.32,.31,.30),(.62,.60,.57)],9,(1,1,1),.6,0,.2),planet('sat',[(.45,.28,.12),(.80,.60,.34),(.95,.84,.62)],2,(1,1,9)),planet('oni',[(.002,.002,.004),(.01,.008,.02),(.65,.42,.12)],8,(1,1,2.5),.1)]
rings=[];specs=[(.50,.050,.030,GOLD,(1.25,.2,0),1.,[(2,.062,.0)]),(.74,.046,.030,STEEL,(.35,.95,0),-.72,[(1,.088,1.2),(4,.030,1.52)]),(1.00,.052,.032,ROSE,(1.05,-.65,0),.52,[(0,.150,3.4),(4,.035,.7)]),(1.28,.046,.030,GOLD,(-.45,.60,0),-.40,[(5,.120,5.0),(6,.060,2.2)]),(1.56,.060,.034,BRASS,(.22,-.22,0),.30,[(3,.100,.6),(2,.055,3.9)])]
sky=empty(root,'sky')
for r,w,h,mt,tl,sp,ps in specs:
    tilt=empty(sky,'tilt');e=ringm('ring',r,w,h,mt,tilt,96 if r>.6 else 60,BLUED if mt is not BLUED else GOLD)
    pp=[]
    for mi,pr,pa in ps:
        h_=empty(e,'ph');h_.location=(math.cos(pa)*r,math.sin(pa)*r,0);bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=pr);q=bpy.context.object;q.data.shade_smooth();q.data.materials.append(PL[mi]);q.parent=h_;q.rotation_euler=(.4,.2,0)
        if mi==5:
            for rr,ww in((pr*1.5,pr*.25),(pr*1.9,pr*.36)):
                k=lathe('satr',[(rr-ww/2,-.002),(rr+ww/2,-.002),(rr+ww/2,.002),(rr-ww/2,.002)],GOLD,128,h_);k.rotation_euler=(.5,.35,0)
        lathe('clamp',[(pr*.55,-.012-pr*.80),(pr*.72,-.012-pr*.80),(pr*.72,-pr*.62),(pr*.55,-pr*.62)],GOLD,48,h_,.002);pp.append(q)
    rings.append((tilt,e,Vector(tl),sp,pp,r))
# 금가루
m,t,o=new('spark');q=N(t,'ShaderNodeEmission');q.inputs[0].default_value=(1,.58,.20,1);q.inputs[1].default_value=9;t.links.new(q.outputs[0],o.inputs[0]);bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1);sb=bpy.context.object;sb.data.materials.append(m);sb.location=(0,0,-50)
sparks=[]
for i in range(420):
    s=bpy.data.objects.new('s',sb.data);sc.collection.objects.link(s);sparks.append((s,R.random()*TAU,R.uniform(.15,1.),R.uniform(.35,1.7),R.uniform(0,3.6),R.uniform(.0016,.0055),R.random()))
# ---------------- 바닥, 조명
m,t,o=new('floor');b=N(t,'ShaderNodeBsdfPrincipled');tc=N(t,'ShaderNodeTexCoord').outputs['Object'];n1=noise(t,tc,.9,10,.62);n2=noise(t,tc,7,8);ve=rng(t,val(t,'ABSOLUTE',val(t,'SUBTRACT',n1,.5)),.012,.0,0,1);t.links.new(mixc(t,ve,(.006,.006,.008),(.30,.20,.09)),b.inputs['Base Color']);t.links.new(rng(t,n2,.35,.7,.06,.24),b.inputs['Roughness']);t.links.new(b.outputs[0],o.inputs[0])
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.362));bpy.context.object.data.materials.append(m)
def area(loc,tgt,sx,sy,e,col):
    l=bpy.data.lights.new('a','AREA');l.shape='RECTANGLE';l.size=sx;l.size_y=sy;l.energy=e;l.color=col;o=bpy.data.objects.new('a',l);o.location=loc;o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler();sc.collection.objects.link(o);return l
A=[(area((-3.6,2.6,4.2),(0,0,.5),.7,4.2,250,(.62,.78,1.)),250),(area((4.2,1.8,2.6),(0,0,.6),.5,3.4,170,(1.,.78,.52)),170),(area((0,.6,6.2),(0,0,0),2.6,2.6,170,(.85,.92,1.)),170),(area((-1.5,-5.5,3.0),(0,0,.5),3.2,1.0,60,(1.,.86,.70)),60)]
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;bg=w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground');bg.inputs[1].default_value=.42
wt=w.node_tree;g=N(wt,'ShaderNodeTexCoord');sz=N(wt,'ShaderNodeSeparateXYZ');wt.links.new(g.outputs['Generated'],sz.inputs[0]);cr=N(wt,'ShaderNodeValToRGB');cr.color_ramp.interpolation='EASE';e=cr.color_ramp.elements;e[0].position=0;e[0].color=(.010,.016,.034,1);e[1].position=.75;e[1].color=(.0006,.0008,.002,1);x=e.new(.16);x.color=(.016,.028,.060,1);x=e.new(.38);x.color=(.004,.007,.018,1)
wt.links.new(val(wt,'ABSOLUTE',sz.outputs[2]),cr.inputs[0]);wt.links.new(cr.outputs[0],bg.inputs[0])
# ---------------- 연출
def ss(a,b,x):x=min(1,max(0,(x-a)/(b-a)));return x*x*(3-2*x)
def back(x,s=1.1):x=min(1,max(0,x));y=x-1;return 1+(s+1)*y**3+s*y*y   # 살짝 지나쳤다 자리잡는 기계 동작
def step(t,times,amt):  # 딸깍 딸깍
    return sum(amt*back((t-a)/.22,1.8) for a in times if t>a)
B=.625
def state(t):
    s={};op=[]
    for l,(a,ang) in enumerate(((5.0,102),(5.55,74),(6.1,47))):op.append((a,ang))
    s['pet']=[]
    for hin,l,k in petals:
        a,ang=op[l];st=a+.045*((k*3)%8);x=(t-st)/1.55;o=back(ss(0,1,x)*1. if x<1 else 1,.0);o=ss(0,1,x)
        ov=.045*math.exp(-max(0,t-st-1.35)*4)*math.sin(max(0,t-st-1.35)*15) if t>st+1.35 else 0
        c0=12.75+(2-l)*.26+.018*((k*5)%8);c=ss(0,1,(t-c0)/.95);pre=.018*ss(.55,.7,t)*(1-ss(4.9,5.,t)) if l==0 else .0
        s['pet'].append(math.radians(ang)*((o+ov)*(1-c)+pre*(1-c)))
    s['exp']=ss(6.9,9.4,t)*(1-ss(12.35,13.25,t));s['glow']=(.10+.9*ss(.5,.75,t)*(1-.35*ss(.75,1.6,t)))*(1-ss(4.9,5.2,t))+ss(4.95,6.2,t)*2.3*(1-ss(13.0,14.1,t))+.10*ss(14,14.5,t)
    s['dial']=step(t,[.0+B*i for i in range(1,4)],TAU/24)+ (TAU/24)*ss(2.5,14.9,t)*21
    s['gear']=.55*step(t,[B*i for i in range(1,4)],.06)+(t-2.2)*.20*ss(2.2,2.9,t)+.55*ss(5,8,t)
    # 끝과 처음의 톱니 위상을 정확히 맞춘다
    g1=.55*3*.06+12.8*.20+.55;tooth=TAU/8;s['gear']+=((math.ceil(g1/tooth)*tooth)-g1)*ss(12,14.8,t)
    return s
def cam(t):
    """위치, 목표, 렌즈(mm), 초점거리(None=목표), 조리개, 롤"""
    if t<2.5:
        k=t/2.5;a=-1.75+.20*k;d=4.15-.45*ss(0,1,k);return Vector((d*math.cos(a),d*math.sin(a),1.50-.16*k)),Vector((0,0,1.16)),46,d-.62,2.4,0
    if t<5:
        k=(t-2.5)/2.5;a=-1.20+.34*k;p=Vector((2.18*math.cos(a),2.18*math.sin(a),.66-.10*k));g=Vector((1.30*math.cos(a+.12),1.30*math.sin(a+.12),.0));return p,g+Vector((0,0,.02+.10*k)),40,(p-g).length*.98,2.2,.05
    if t<8.75:
        k=(t-5)/3.75;a=-1.70+.55*ss(0,1,k);d=4.1+1.35*ss(0,1,k);return Vector((d*math.cos(a),d*math.sin(a),1.30+1.75*ss(0,1,k))),Vector((0,0,.62+.12*k)),42,d*1.02,3.2,0
    if t<12.5:
        k=(t-8.75)/3.75;a=-.70-1.15*k;d=2.55+.95*ss(.1,1,k);c=Vector((0,0,1.18));p=Vector((d*math.cos(a),d*math.sin(a),1.78-.42*ss(0,1,k)));return p,c+Vector((0,0,.05)),29,d-.72,1.9,-.10+.16*k
    k=(t-12.5)/2.5;e=ss(0,1,k);a=-2.25+.50*e;d=6.0-1.85*e;return Vector((d*math.cos(a),d*math.sin(a),2.6-1.10*e)),Vector((0,0,.92+.24*e)),46,d-.62*e,2.4,0
cd=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cd);sc.collection.objects.link(co);sc.camera=co;cd.sensor_fit='VERTICAL';cd.sensor_height=36;cd.dof.use_dof=True;cd.dof.aperture_blades=9
def pose(fr):
    t=(fr/FPS)%DUR;s=state(t)
    for (hin,l,k),a in zip(petals,s['pet']):hin.rotation_euler=(0,a,0)
    for e,r,p in gears:e.rotation_euler=(0,0,p+s['gear']*r)
    dial.rotation_euler=(0,0,-s['dial']);x=s['exp'];zc=.62+.56*x;core.location=(0,0,zc);core.scale=(.72+.5*x,)*3;core.rotation_euler=(.3*t*TAU/15*2,0,t*TAU/15*2);stem.scale=(1,1,zc-.1);stem.location=(0,0,0)
    sky.location=(0,0,zc)
    for i,(tilt,e,tl,sp,pp,r) in enumerate(rings):
        q=ss(.10*i,.55+.11*i,x);tilt.scale=((.30+.05*i)*(.50/r)*(1-q)*1.0+q,)*3;tilt.rotation_euler=(tl.x*(.15+.85*q)+.18*q*math.sin(t*.8+i),tl.y*(.15+.85*q)+.18*q*math.cos(t*.7+i*2),0);e.rotation_euler=(0,0,(t-9)*sp*1.5)
        for p in pp:p.scale=(.35+.65*q,)*3
    g=s['glow'];ce.inputs[1].default_value=9*g;pl.energy=34*g
    dim=1-.32*ss(5,6.5,t)*(1-ss(12.8,14.2,t))
    for l,e in A:l.energy=e*dim
    for ob,a,rr,vz,t0,sz,j in sparks:
        q=t-5.05-t0
        if 0<q<4.5 and t<13.2:
            ob.hide_render=False;aa=a+q*(.9+.5*j);r=rr*(.25+1.45*(1-math.exp(-q*.9)));ob.location=(r*math.cos(aa),r*math.sin(aa),.45+vz*1.35*(1-math.exp(-q*.8))+.05*math.sin(q*3+j*9));z=sz*ss(0,.25,q)*(1-ss(3,4.5,q))*(.65+.35*math.sin(q*13+j*40));ob.scale=(max(z,1e-5),)*3
        else:ob.hide_render=True
    p,g,ln,fd,fs,ro=cam(t);co.location=p;q=(g-p).to_track_quat('-Z','Y');co.rotation_euler=(q.to_matrix()@Matrix.Rotation(ro,3,'Z')).to_euler();cd.lens=ln;cd.dof.focus_distance=fd;cd.dof.aperture_fstop=fs*.55
sc.render.engine='CYCLES';cy=sc.cycles;cy.samples=SPP;cy.use_adaptive_sampling=True;cy.adaptive_threshold=.015;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.denoising_prefilter='ACCURATE';cy.max_bounces=7;cy.glossy_bounces=5;cy.transmission_bounces=6;cy.diffuse_bounces=2;cy.sample_clamp_indirect=5;cy.sample_clamp_direct=0;cy.caustics_reflective=cy.caustics_refractive=False;cy.blur_glossy=.6
sc.render.use_persistent_data=True;sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=W,H,100;sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.55
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_depth='16'
os.makedirs(OUT,exist_ok=True)
for fr in FR:
    fn=f'{OUT}/{fr:05d}.png'
    if os.path.exists(fn):continue
    pose(fr);t0=time.time();sc.render.filepath=fn+'.tmp.png';bpy.ops.render.render(write_still=True);os.replace(fn+'.tmp.png',fn);print('FRAME',fr,round(time.time()-t0,1),flush=True)
