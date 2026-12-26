import bpy,math,random,sys,time,numpy as np
from mathutils import Vector
W,H,SPP,OUT=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;R=random.Random(4)
def nodes(name):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear();return m,t
def N(t,k,**kw):
    n=t.nodes.new(k)
    for a,v in kw.items():
        if a.startswith('i_'):n.inputs[a[2:].replace('_',' ')].default_value=v
        else:setattr(n,a,v)
    return n
def L(t,a,ao,b,bi):t.links.new(a.outputs[ao],b.inputs[bi])
def simple(name,col,rough,metal=0,bump=0,bs=8,var=.3):
    m,t=nodes(name);o=N(t,'ShaderNodeOutputMaterial');b=N(t,'ShaderNodeBsdfPrincipled');b.inputs['Metallic'].default_value=metal
    tc=N(t,'ShaderNodeTexCoord');no=N(t,'ShaderNodeTexNoise');no.inputs['Scale'].default_value=bs;no.inputs['Detail'].default_value=9;no.inputs['Roughness'].default_value=.65;L(t,tc,'Object',no,'Vector')
    cr=N(t,'ShaderNodeValToRGB');cr.color_ramp.elements[0].position=.3;cr.color_ramp.elements[1].position=.72
    cr.color_ramp.elements[0].color=(*[c*(1-var) for c in col],1);cr.color_ramp.elements[1].color=(*[min(1,c*(1+var)) for c in col],1);L(t,no,'Fac',cr,'Fac');L(t,cr,'Color',b,'Base Color')
    mr=N(t,'ShaderNodeMapRange');mr.inputs['To Min'].default_value=max(0,rough-.15);mr.inputs['To Max'].default_value=min(1,rough+.15);L(t,no,'Fac',mr,'Value');L(t,mr,'Result',b,'Roughness')
    if bump:
        bp=N(t,'ShaderNodeBump');bp.inputs['Strength'].default_value=bump;bp.inputs['Distance'].default_value=.02;L(t,no,'Fac',bp,'Height');L(t,bp,'Normal',b,'Normal')
    L(t,b,'BSDF',o,'Surface');return m
def emis(name,col,s):
    m,t=nodes(name);o=N(t,'ShaderNodeOutputMaterial');e=N(t,'ShaderNodeEmission');e.inputs['Color'].default_value=(*col,1);e.inputs['Strength'].default_value=s;L(t,e,'Emission',o,'Surface');return m
# 유리창: 방마다 다른 불빛
def glass(seed,frac):
    m,t=nodes(f'glass{seed}');o=N(t,'ShaderNodeOutputMaterial');b=N(t,'ShaderNodeBsdfPrincipled');b.inputs['Base Color'].default_value=(.012,.016,.02,1);b.inputs['Roughness'].default_value=.04
    g=N(t,'ShaderNodeAttribute');g.attribute_name='room';sp=N(t,'ShaderNodeSeparateColor');L(t,g,'Color',sp,'Color')
    cr=N(t,'ShaderNodeValToRGB');e=cr.color_ramp.elements;e[0].color=(1,.50,.20,1);e[1].color=(.62,.82,1,1);x=e.new(.72);x.color=(1,.74,.46,1);L(t,sp,'Green',cr,'Fac')
    tc=N(t,'ShaderNodeTexCoord');mp=N(t,'ShaderNodeMapping');mp.inputs['Scale'].default_value=(1.3,1.3,.7);L(t,tc,'Object',mp,'Vector');no=N(t,'ShaderNodeTexNoise');no.inputs['Scale'].default_value=1.4;no.inputs['Detail'].default_value=3;L(t,mp,'Vector',no,'Vector')
    mr=N(t,'ShaderNodeMapRange');mr.inputs['From Min'].default_value=.35;mr.inputs['From Max'].default_value=.68;mr.inputs['To Min'].default_value=.12;mr.inputs['To Max'].default_value=1.3;L(t,no,'Fac',mr,'Value')
    mu=N(t,'ShaderNodeMath',operation='MULTIPLY');L(t,sp,'Red',mu,0);L(t,mr,'Result',mu,1);m2=N(t,'ShaderNodeMath',operation='MULTIPLY');m2.inputs[1].default_value=1.7;L(t,mu,'Value',m2,0)
    L(t,cr,'Color',b,'Emission Color');L(t,m2,'Value',b,'Emission Strength');L(t,b,'BSDF',o,'Surface');return m
def boxes(name,bx,mat,col=None):
    B=np.array(bx,'f4');n=len(B);lo,hi=B[:,:3],B[:,3:6]
    v=np.stack([np.where([i&1,i&2,i&4],hi,lo) for i in range(8)],1).reshape(-1,3)
    f=np.array([[0,2,3,1],[4,5,7,6],[0,1,5,4],[2,6,7,3],[0,4,6,2],[1,3,7,5]]);f=(f[None]+np.arange(n)[:,None,None]*8).reshape(-1,4)
    me=bpy.data.meshes.new(name);me.from_pydata(v.tolist(),[],f.tolist());me.materials.append(mat)
    if col is not None:
        a=me.color_attributes.new('room','FLOAT_COLOR','CORNER');a.data.foreach_set('color',np.repeat(np.array(col,'f4'),24,0).ravel())
    ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob);return ob
def bevel(ob,w,s=2):
    m=ob.modifiers.new('b','BEVEL');m.width=w;m.segments=s;m.limit_method='ANGLE';return ob
stone=[simple('st0',(.20,.18,.155),.75,0,.5,2.2),simple('st1',(.09,.085,.085),.6,0,.4,3),simple('st2',(.27,.235,.19),.8,0,.5,1.8),simple('st3',(.10,.055,.04),.8,0,.6,5)]
metal=simple('metal',(.05,.052,.055),.35,.9,.1,6);glasses=[glass(i,0) for i in range(3)]
# ---- 건물: 기둥·슬래브·창틀·코니스가 실제 입체
def building(x0,x1,y0,y1,h,st,face):
    fl=3.7;bay=R.choice([1.9,2.4,3.0]);wall=[];fr=[];gl=[];rc=[];p=.34;lit=R.uniform(.25,.6)
    core=[x0+.45,y0+.45,0,x1-.45,y1-.45,h];wall.append([x0,y0,h,x1,y1,h+.25]);wall.append([x0-.35,y0-.35,h-.9,x1+.35,y1+.35,h-.35]);wall.append([x0-.2,y0-.2,4.6,x1+.2,y1+.2,5.2])
    for sx in(0,1):wall.append([x0 if sx==0 else x1-.3,y0,h+.25,x0+.3 if sx==0 else x1,y1,h+1.2])
    wall.append([x0,y0,h+.25,x1,y0+.3,h+1.2])
    nf=int((h-5.2)/fl);X=x1 if face>0 else x0
    def side(a0,a1,pl,ax,sg):
        n=max(1,round((a1-a0)/bay));w=(a1-a0)/n
        def B(a,b,d0,d1,z0,z1):
            q0,q1=(pl+sg*d0,pl+sg*d1);q0,q1=min(q0,q1),max(q0,q1);return [q0,a,z0,q1,b,z1] if ax==0 else [a,q0,z0,b,q1,z1]
        for i in range(n+1):wall.append(B(a0+i*w-p/2,a0+i*w+p/2,-.45,.02 if i%3 else .22,0,h))
        for k in range(nf+1):
            z=5.2+k*fl;wall.append(B(a0,a1,-.45,.0,z-.55,z+.38));wall.append(B(a0,a1,-.1,.10,z+.30,z+.40))
        fcol=R.random()
        for k in range(nf):
            z=5.2+k*fl+.38;fon=R.random()<.10
            for i in range(n):
                a=a0+i*w+p/2;b=a0+(i+1)*w-p/2;z1=z+fl-.93;on=fon or R.random()<lit*.75;s=(R.uniform(.15,1.)**1.6*2.2 if on else .0);
                c=(s,R.random() if not fon else fcol,0,1)
                gl.append(B(a,b,-.33,-.28,z,z1));rc.append(c);m=(a+b)/2
                fr.append(B(m-.03,m+.03,-.28,-.20,z,z1));fr.append(B(a,b,-.28,-.20,z+(z1-z)*.68,z+(z1-z)*.68+.06))
                if on and R.random()<.4:
                    q=R.uniform(.3,.9);gl.append(B(a,b,-.275,-.27,z1-(z1-z)*q*.6,z1));rc.append((s*.28,.3,0,1))
        for i in range(0,n): # 1층 상점
            a=a0+i*w+p/2;b=a0+(i+1)*w-p/2;on=R.random()<.62;gl.append(B(a,b,-.40,-.36,.55,3.7));rc.append((R.uniform(.7,1.7) if on else .02,R.random()**1.5,0,1));fr.append(B(a,b,-.36,-.25,.0,.55));fr.append(B(a,b,-.36,-.25,2.75,2.85));fr.append(B((a+b)/2-.03,(a+b)/2+.03,-.36,-.28,.55,3.7))
            if i%2==0 and R.random()<.6:fr.append(B(a-.1,b+.1,0,1.1,3.55,3.66))
    side(y0,y1,X,0,face);side(x0,x1,y0,1,-1)
    wall.append(core)
    o=boxes('w',wall,stone[st]);bevel(o,.025,1);boxes('f',fr,metal);boxes('g',gl,R.choice(glasses),rc)
    ro=[]
    for _ in range(5):
        a,b,s=R.uniform(x0+2,x1-5),R.uniform(y0+2,y1-5),R.uniform(1.5,4);ro.append([a,b,h+.2,a+s,b+s*.8,h+R.uniform(1.8,5)])
    boxes('r',ro,metal)
y=-14
for face in(1,-1):
    y=-6 if face>0 else -10
    while y<330:
        d=R.uniform(20,32);near=max(0,(y-5));h=min(R.uniform(26,64),9+(y+22)*R.uniform(.45,.75)) if y<90 else R.uniform(38,72);xw=R.uniform(24,34)
        if face>0:building(-15-xw,-15,y,y+d,h,R.randrange(4),1)
        else:building(15,15+xw,y,y+d,h,R.randrange(4),-1)
        y+=d+(12 if R.random()<.3 else .4)
for x,yy,h in((-62,330,120),(48,350,150),(100,300,110),(-125,300,100),(2,470,95)):building(x-17,x+17,yy,yy+34,h,R.randrange(3),1)
# ---- 도로: 젖은 아스팔트
m,t=nodes('road');o=N(t,'ShaderNodeOutputMaterial');b=N(t,'ShaderNodeBsdfPrincipled');tc=N(t,'ShaderNodeTexCoord')
fine=N(t,'ShaderNodeTexVoronoi');fine.inputs['Scale'].default_value=95;L(t,tc,'Object',fine,'Vector');n1=N(t,'ShaderNodeTexNoise');n1.inputs['Scale'].default_value=.33;n1.inputs['Detail'].default_value=7;n1.inputs['Roughness'].default_value=.6;L(t,tc,'Object',n1,'Vector')
pud=N(t,'ShaderNodeMapRange');pud.interpolation_type='SMOOTHSTEP';pud.inputs['From Min'].default_value=.45;pud.inputs['From Max'].default_value=.55;L(t,n1,'Fac',pud,'Value')
ro=N(t,'ShaderNodeMapRange');ro.inputs['To Min'].default_value=.40;ro.inputs['To Max'].default_value=.025;L(t,pud,'Result',ro,'Value');L(t,ro,'Result',b,'Roughness')
n2=N(t,'ShaderNodeTexNoise');n2.inputs['Scale'].default_value=3.5;n2.inputs['Detail'].default_value=8;L(t,tc,'Object',n2,'Vector');cr=N(t,'ShaderNodeValToRGB');cr.color_ramp.elements[0].color=(.010,.010,.011,1);cr.color_ramp.elements[1].color=(.045,.043,.042,1);L(t,n2,'Fac',cr,'Fac')
# 차선 도장
sx=N(t,'ShaderNodeSeparateXYZ');L(t,tc,'Object',sx,'Vector')
def M(op,a,b=None):
    n=N(t,'ShaderNodeMath',operation=op)
    for i,v in enumerate((a,b)):
        if v is None:continue
        if isinstance(v,(int,float)):n.inputs[i].default_value=v
        else:t.links.new(v,n.inputs[i])
    return n.outputs[0]
X,Y=sx.outputs['X'],sx.outputs['Y'];ax=M('ABSOLUTE',X)
yel=M('LESS_THAN',M('ABSOLUTE',M('SUBTRACT',ax,.16)),.06)
dash=M('MULTIPLY',M('LESS_THAN',M('ABSOLUTE',M('SUBTRACT',ax,3.7)),.07),M('LESS_THAN',M('FRACT',M('DIVIDE',Y,9.)),.36))
wear=M('GREATER_THAN',n2.outputs['Fac'],.43)
mx=N(t,'ShaderNodeMix',data_type='RGBA');L(t,cr,'Color',mx,6);mx.inputs[7].default_value=(.50,.27,.03,1);t.links.new(M('MULTIPLY',yel,wear),mx.inputs[0])
my=N(t,'ShaderNodeMix',data_type='RGBA');t.links.new(mx.outputs[2],my.inputs[6]);my.inputs[7].default_value=(.45,.45,.43,1);t.links.new(M('MULTIPLY',dash,wear),my.inputs[0]);t.links.new(my.outputs[2],b.inputs['Base Color'])
bp=N(t,'ShaderNodeBump');bp.inputs['Distance'].default_value=.006;inv=N(t,'ShaderNodeMapRange');inv.inputs['To Min'].default_value=.75;inv.inputs['To Max'].default_value=.0;L(t,pud,'Result',inv,'Value');L(t,inv,'Result',bp,'Strength');L(t,fine,'Distance',bp,'Height');L(t,bp,'Normal',b,'Normal');L(t,b,'BSDF',o,'Surface')
boxes('road',[[-9.5,-30,-.2,9.5,700,0]],m);conc=simple('conc',(.13,.125,.12),.45,0,.5,7)
sl=[]
for s in(-1,1):
    for i in range(-10,110):
        a,b_=(9.75,14.9) if s>0 else(-14.9,-9.75);sl.append([a,i*3+.02,-.1,b_,i*3+2.98,.16]);sl.append([9.5*s if s>0 else -9.74,i*3+.01,-.1,9.74 if s>0 else -9.5,i*3+2.99,.18])
bevel(boxes('walk',sl,conc),.018,2);boxes('ground',[[-400,-60,-.6,400,900,-.12]],conc)
# ---- 가로등, 신호등, 먼 차량 불빛
lamp=emis('lamp',(1,.62,.28),45);red=emis('red',(1,.03,.015),26);wh=emis('wh',(1,.88,.7),60)
for s in(-1,1):
    for k in range(0,12):
        y=9+k*24;x=s*10.4;boxes('p',[[x-.07,y-.07,.1,x+.07,y+.07,7.6],[min(x,x-s*1.9),y-.045,7.5,max(x,x-s*1.9),y+.045,7.6],[x-.16,y-.16,.1,x+.16,y+.16,.9]],metal);cx=x-s*1.7;boxes('h',[[cx-.33,y-.14,7.42,cx+.33,y+.14,7.52]],metal);boxes('l',[[cx-.27,y-.10,7.39,cx+.27,y+.10,7.42]],lamp)
def ball(p,r,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=p);bpy.context.object.data.materials.append(mat)
for i in range(16):
    y=62+i*15+R.uniform(-3,3)
    for x,mt,q in((1.9,red,.09),(5.6,red,.09),(-1.9,wh,.10),(-5.6,wh,.10)):
        if R.random()<.7:
            for e in(-.68,.68):ball((x+e,y,.72),q,mt)
# ---- 거꾸로 오르는 빗방울
m,t=nodes('water');o=N(t,'ShaderNodeOutputMaterial');b=N(t,'ShaderNodeBsdfPrincipled');b.inputs['Transmission Weight'].default_value=1;b.inputs['Roughness'].default_value=0;b.inputs['IOR'].default_value=1.33;L(t,b,'BSDF',o,'Surface')
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4,radius=1,location=(0,-50,0));base=bpy.context.object;base.data.materials.append(m)
for p in base.data.polygons:p.use_smooth=True
for v in base.data.vertices:
    z=v.co.z;f=1-.22*max(0,-z)**2 if z<0 else 1;v.co.x*=f;v.co.y*=f;v.co.z*=1.12+.25*max(0,-z)
for i in range(1900):
    y=.55+R.random()**1.7*20;x=R.uniform(-1,1)*(1+y*.42);z=R.uniform(0.02,1)**1.2*(1.7+y*1.0);r=.004+.022*R.random()**3.2
    ob=bpy.data.objects.new('d',base.data);ob.location=(x,y,z);ob.scale=(r*R.uniform(.85,1.1),r*R.uniform(.85,1.1),r*R.uniform(.95,1.5));ob.rotation_euler=(R.uniform(-.2,.2),R.uniform(-.2,.2),0);sc.collection.objects.link(ob)
# ---- 하늘: 상대론 광선 추적 결과를 광원으로
n=1800;im=bpy.data.images.new('bh',n,n,float_buffer=True,alpha=False);im.colorspace_settings.name='Linear Rec.709';im.pixels.foreach_set(np.fromfile('sky.raw','f4'));im.update()
m,t=nodes('sky');o=N(t,'ShaderNodeOutputMaterial');e=N(t,'ShaderNodeEmission');e.inputs['Strength'].default_value=.85;tx=N(t,'ShaderNodeTexImage',image=im);L(t,tx,'Color',e,'Color');L(t,e,'Emission',o,'Surface')
D=2600;el=math.radians(35);bpy.ops.mesh.primitive_plane_add(size=2);q=bpy.context.object;s=D*math.tan(math.radians(31))*1.18;q.scale=(s,s,1);d=Vector((0,math.cos(el),math.sin(el)));q.location=d*D;q.rotation_euler=(math.pi/2+el,0,0);q.data.materials.append(m)
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;bg=w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground');bg.inputs[0].default_value=(.010,.026,.062,1);bg.inputs[1].default_value=.9
su=bpy.data.lights.new('key','SUN');su.energy=1.5;su.angle=math.radians(12);su.color=(1,.60,.30);so=bpy.data.objects.new('key',su);so.rotation_euler=(-(math.pi/2-math.radians(38)),0,0);sc.collection.objects.link(so)
# 안개
m,t=nodes('fog');o=N(t,'ShaderNodeOutputMaterial');v=N(t,'ShaderNodeVolumeScatter');v.inputs['Density'].default_value=.0035;v.inputs['Anisotropy'].default_value=.55;v.inputs['Color'].default_value=(.8,.88,1,1);L(t,v,'Volume',o,'Volume');boxes('fog',[[-150,-20,-.05,150,460,60]],m)
# ---- 카메라
c=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',c);sc.collection.objects.link(co);sc.camera=co;co.location=(.55,-1.2,.62);co.rotation_euler=(math.radians(90+22),0,0);c.sensor_fit='VERTICAL';c.sensor_height=36;c.lens=22.5;c.dof.use_dof=True;c.dof.focus_distance=5.5;c.dof.aperture_fstop=1.8;c.clip_end=9000
sc.render.engine='CYCLES';cy=sc.cycles;cy.samples=SPP;cy.use_adaptive_sampling=True;cy.adaptive_threshold=.02;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.max_bounces=7;cy.transmission_bounces=6;cy.volume_bounces=0;cy.sample_clamp_indirect=6;cy.caustics_reflective=cy.caustics_refractive=False
sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=W,H,100;sc.view_settings.view_transform='AgX'
try:sc.view_settings.look='AgX - Medium High Contrast'
except Exception as x:print(x)
sc.view_settings.exposure=1.0;sc.render.filepath=OUT
t0=time.time();bpy.ops.render.render(write_still=True);print('렌더링 초',round(time.time()-t0,1))
