"""조종석 내부(직접 디자인)와 착륙선 외부 모델. blender -b -P cockpit.py -- <출력폴더> <cockpit|ship> <샘플수> <가로>"""
import bpy, math, sys, os, json
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view
OUT,KIND,SPP,WID=sys.argv[sys.argv.index('--')+1:][:4]; SPP=int(SPP);WID=int(WID); os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; D=bpy.data
def mat(name,col,rough=.5,metal=0.,emit=None,es=1.,bump=0.,scale=200.):
    m=D.materials.new(name); m.use_nodes=True; n=m.node_tree.nodes; b=n['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit: b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=es
    if bump:
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=4; c=n.new('ShaderNodeTexCoord'); u=n.new('ShaderNodeBump'); u.inputs['Strength'].default_value=bump; u.inputs['Distance'].default_value=.002
        L=m.node_tree.links; L.new(c.outputs['Object'],t.inputs['Vector']); L.new(t.outputs['Fac'],u.inputs['Height']); L.new(u.outputs['Normal'],b.inputs['Normal'])
        r=n.new('ShaderNodeMapRange'); t2=n.new('ShaderNodeTexNoise'); t2.inputs['Scale'].default_value=7; t2.inputs['Detail'].default_value=6; L.new(c.outputs['Object'],t2.inputs['Vector']); L.new(t2.outputs['Fac'],r.inputs['Value']); r.inputs['To Min'].default_value=max(.05,rough-.16); r.inputs['To Max'].default_value=min(1,rough+.16); L.new(r.outputs['Result'],b.inputs['Roughness'])
    return m
def add(me,name,m,loc=(0,0,0),rot=(0,0,0),bev=.006,sub=0,seg=3):
    o=D.objects.new(name,me); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=rot; o.data.materials.append(m)
    for f in me.polygons:f.use_smooth=True
    if bev: b=o.modifiers.new('b','BEVEL'); b.width=bev;b.segments=seg;b.limit_method='ANGLE';b.harden_normals=True
    me.use_auto_smooth=True; me.auto_smooth_angle=math.radians(35)
    if sub: s=o.modifiers.new('s','SUBSURF');s.levels=sub;s.render_levels=sub
    return o
def mesh(v,f,name='m'):
    me=D.meshes.new(name); me.from_pydata(v,[],f); me.update(); return me
def box(sx,sy,sz): 
    x,y,z=sx/2,sy/2,sz/2; return mesh([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
def cyl(r,h,n=32,r2=None):
    r2=r if r2 is None else r2; v=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),-h/2) for i in range(n)]+[(r2*math.cos(2*math.pi*i/n),r2*math.sin(2*math.pi*i/n),h/2) for i in range(n)]
    return mesh(v,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))])
def beam(a,b,w,h,m,up=(0,0,1),bev=.01,name='beam'):
    a,b=Vector(a),Vector(b); d=(b-a); L=d.length; y=d.normalized(); x=y.cross(Vector(up)).normalized(); z=x.cross(y); o=add(box(w,L,h),name,m,bev=bev); o.matrix_world=Matrix((( x.x,y.x,z.x,0),(x.y,y.y,z.y,0),(x.z,y.z,z.z,0),(0,0,0,1))); o.location=(a+b)/2; return o
def extr(sec,x0,x1,m,name,bev=.006): # (y,z) 단면을 x 로 밀어냄
    n=len(sec); v=[(x0,y,z) for y,z in sec]+[(x1,y,z) for y,z in sec]; return add(mesh(v,[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)]),name,m,bev=bev)
def light(kind,name,energy,col=(1,1,1),loc=(0,0,0),d=None,size=.1):
    l=D.lights.new(name,kind); l.energy=energy;l.color=col
    if kind=='SUN': l.angle=math.radians(.6)
    if kind=='AREA': l.size=size
    o=D.objects.new(name,l); sc.collection.objects.link(o); o.location=loc
    if d is not None: o.rotation_euler=(-Vector(d)).to_track_quat('Z','Y').to_euler() if kind!='SUN' else Vector(d).to_track_quat('Z','Y').to_euler()
    return o
cam=D.objects.new('cam',D.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.clip_start=.02
sc.render.engine='CYCLES'; sc.cycles.samples=SPP; sc.cycles.use_adaptive_sampling=True; sc.cycles.adaptive_threshold=float(os.environ.get('THR','.02')); sc.cycles.max_bounces=5; sc.cycles.sample_clamp_indirect=.6; sc.cycles.sample_clamp_direct=6; sc.render.film_transparent=True
sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_mode='RGBA'; sc.render.image_settings.color_depth='16'; sc.view_settings.view_transform='Raw' if 'Raw' in ('Raw',) else 'Standard'
sc.cycles.use_denoising=False
w=D.worlds.new('w'); sc.world=w; w.use_nodes=True; BG=w.node_tree.nodes['Background']
dark=mat('dark',(.055,.060,.070),.55,bump=.25); panel=mat('panel',(.17,.175,.185),.48,bump=.18); ivory=mat('ivory',(.44,.42,.38),.50,bump=.15); metal=mat('metal',(.42,.43,.45),.33,1.,bump=.06); rub=mat('rub',(.014,.014,.016),.82,bump=.5,scale=500)
orange=mat('orange',(.62,.17,.03),.55,bump=.1); scr=mat('scr',(.004,.005,.007),.10); leather=mat('leather',(.20,.095,.050),.62,bump=.55,scale=260)
def bolts(a,b,n,m,nrm,r=.0045):
    a,b=Vector(a),Vector(b)
    for i in range(n):
        o=add(cyl(r,.005,12),'bolt',m,bev=.001,seg=1); o.location=a.lerp(b,(i+.5)/n); o.rotation_euler=Vector(nrm).to_track_quat('Z','Y').to_euler()
META={}
if KIND=='cockpit':
    # 눈 위치 원점, +y 앞, +z 위. 배면 가로 화각 92도(머리 회전 여유)
    cam.rotation_euler=(math.radians(90),0,0); cam.data.lens_unit='FOV'; cam.data.angle=2*math.atan(1.035); sc.render.resolution_x=WID; sc.render.resolution_y=WID*9//16
    # ── 계기판: 완만하게 휜 3분할
    def dash(cx,ang,wd,name):
        M=Matrix.Translation((cx[0],cx[1],0))@Matrix.Rotation(ang,4,'Z')
        sec=[(.02,-.70),(-.06,-.43),(.075,-.262),(.100,-.250),(.30,-.238),(.46,-.262),(.46,-.70)]
        o=extr(sec,-wd/2,wd/2,panel,name,.012); o.matrix_world=M
        h=extr([(.060,-.258),(.030,-.250),(.045,-.232),(.14,-.226),(.14,-.25)],-wd/2+.004,wd/2-.004,leather,name+'_hood',.007); h.matrix_world=M   # 가죽 챙
        return M
    Mc=dash((0,.98),0,1.07,'dashC'); Ml=dash((-.80,.78),math.radians(32),.70,'dashL'); Mr=dash((.80,.78),math.radians(-32),.70,'dashR')
    sl=math.atan2(.168,.135)            # 계기판 경사면 각도
    def onpanel(M,x,s,off=.0):                   # 경사면 위의 점 (s:0 아래 .. 1 위)
        y=-.06+.135*s; z=-.43+.168*s; n=Vector((0,-math.sin(sl),math.cos(sl))); return M@(Vector((x,y,z))+n*off)
    def scrq(M,x0,x1,s0,s1,key):
        R=M.to_3x3()@Matrix.Rotation(sl,3,'X'); c=onpanel(M,(x0+x1)/2,(s0+s1)/2,.006); ln=math.hypot(.135,.168)
        fr=add(box(x1-x0+.030,(s1-s0)*ln+.030,.020),key+'_frame',dark,bev=.006); fr.matrix_world=Matrix.Translation(c)@R.to_4x4()
        q=add(box(x1-x0,(s1-s0)*ln,.006),key,scr,bev=0); q.matrix_world=Matrix.Translation(onpanel(M,(x0+x1)/2,(s0+s1)/2,.0145))@R.to_4x4()
        META[key]=[onpanel(M,x,s,.0177) for x,s in((x0,s1),(x1,s1),(x1,s0),(x0,s0))]
    scrq(Mc,-.190,.190,.13,.92,'mid'); scrq(Mc,-.440,-.235,.36,.92,'lft'); scrq(Mc,.235,.440,.36,.92,'rgt'); scrq(Ml,-.16,.24,.30,.92,'sl'); scrq(Mr,-.24,.16,.30,.92,'sr')
    # 스위치, 노브, 표시등
    R3=lambda M:(M.to_3x3()@Matrix.Rotation(sl,3,'X')).to_4x4()
    amber=mat('amber',(.1,.05,.0),.4,emit=(1,.42,.08),es=5); cyan=mat('cyan',(0,.05,.06),.4,emit=(.25,.85,1),es=4); red=mat('red',(.1,0,0),.4,emit=(1,.07,.03),es=5)
    import random; random.seed(4)
    for M,xs in((Mc,[-.48+.044*i for i in range(6)]+[.26+.044*i for i in range(6)]),(Ml,[-.28+.044*i for i in range(13)]),(Mr,[-.28+.044*i for i in range(13)])):
        for i,x in enumerate(xs):
            for s in(.06,.20):
                if random.random()<.72:
                    o=add(box(.024,.024,.010),'key',ivory if random.random()<.5 else dark,bev=.003); o.matrix_world=Matrix.Translation(onpanel(M,x,s,.004))@R3(M)
                    if random.random()<.34: o=add(box(.010,.004,.002),'led',random.choice([amber,cyan,amber,red]),bev=0); o.matrix_world=Matrix.Translation(onpanel(M,x,s+.014,.0105))@R3(M)
                else:
                    o=add(cyl(.0105,.020,24,.008),'knob',metal,bev=.002); o.matrix_world=Matrix.Translation(onpanel(M,x,s,.008))@R3(M)
    # 챙 위의 작은 기계식 나침구(볼) — 여행자의 물건
    b=add(cyl(.030,.016,40),'base',metal,(.36,1.095,-.222),bev=.003); bpy.ops.mesh.primitive_uv_sphere_add(radius=.026,location=(.36,1.095,-.196),segments=40,ring_count=24); o=bpy.context.object; o.data.materials.append(orange); bpy.ops.object.shade_smooth()
    t=add(box(.064,.064,.0016),'ring',ivory,(.36,1.095,-.196),(.38,.22,0),bev=.0); t.data=cyl(.043,.0016,64); t.data.materials.append(ivory); t.location=(.36,1.095,-.196)
    # ── 캐노피 프레임: 비대칭 없이 육각형 앞창 + 옆창 + 천장창
    P=dict(a=(-.60,1.30,-.30),b=(.60,1.30,-.30),c=(.79,1.05,.25),d=(.50,.88,.50),e=(-.50,.88,.50),f=(-.79,1.05,.25))
    def fr(p,q,w1=.050,h1=.040,n=7):
        beam(p,q,w1,h1,panel,up=tuple(-(Vector(p)+Vector(q))),bev=.010); k=((Vector(p)+Vector(q))*.5).normalized()
        a_,b_=Vector(p),Vector(q); beam(a_*.965,b_*.965,w1*.42,.010,dark,up=tuple(-(a_+b_)),bev=.003); s=(b_-a_).normalized().cross(k)*w1*.34
        for sg in(-1,1): bolts(a_*.975+s*sg,b_*.975+s*sg,n,metal,-k,.0034)
    fr(P['b'],P['c']);fr(P['c'],P['d'],n=5);fr(P['d'],P['e'],.058,n=12);fr(P['e'],P['f'],n=5);fr(P['f'],P['a'])
    for sg in(-1,1):
        c=(sg*.79,1.05,.25); d=(sg*.50,.88,.50)
        fr(c,(sg*1.28,.12,.32),.050); fr((sg*.60,1.30,-.30),(sg*1.22,.52,-.31),.055); fr(d,(sg*.58,-.12,.70),.055); fr((sg*1.28,.12,.32),(sg*1.22,.20,-.33),.055)
        add(mesh([(sg*.50,.90,.52),(sg*.80,1.065,.265),(sg*1.33,.10,.34),(sg*.62,-.25,.75)],[(0,1,2,3)]),'side',dark,bev=0)
        add(box(.30,1.5,.40),'wall',panel,(sg*1.34,-.1,-.53),(0,0,sg*-.10),.02)
        # 팔걸이 콘솔 + 조종간
        add(box(.18,.70,.10),'arm',panel,(sg*.40,.34,-.44),(math.radians(4),0,0),.022); add(box(.15,.34,.03),'pad',leather,(sg*.40,.12,-.38),(math.radians(4),0,0),.014)
    add(box(.90,.55,.05),'roof',dark,(0,.58,.625),(.40,0,0),.02); add(box(4,3,.02),'floor',dark,(0,.4,-.62)); add(box(2.6,.02,.5),'bulk',dark,(0,1.33,-.56))
    for i in range(9):
        o=add(box(.030,.040,.012),'rk',ivory if i%3 else orange,(-.24+.06*i,.545,.492),(.40,0,0),.004)
        o=add(box(.012,.004,.004),'rl',amber if i%4==1 else cyan,(-.24+.06*i,.575,.489),(.40,0,0),0)
    # ── 장갑 낀 손: 캡슐을 메타볼로 이어 붙임
    glove=mat('glove',(.50,.48,.45),.78,bump=.55,scale=420); cuff=orange
    def hand(sg):
        gx=sg*.365; base=Vector((gx,.64,-.236)); ax=Vector((-sg*.10,.16,1)).normalized()
        st=beam(base-ax*.16,base+ax*.055,.030,.034,rub,up=(0,1,0),bev=.012); top=add(cyl(.021,.030,28,.017),'top',dark,bev=.006); top.location=base+ax*.066; top.rotation_euler=ax.to_track_quat('Z','Y').to_euler(); b_=add(cyl(.0065,.008,20),'trig',red,bev=.002); b_.location=base+ax*.083; b_.rotation_euler=top.rotation_euler
        bt=add(cyl(.050,.05,32,.032),'boot',rub,bev=.008); bt.location=base-ax*.155
        mb=D.metaballs.new('g%d'%sg); mb.resolution=.005; mb.render_resolution=.0032; mb.threshold=.35; ob=D.objects.new('glove%d'%sg,mb); sc.collection.objects.link(ob); mb.materials.append(glove)
        def cap(a,b,r,n=9):
            a,b=Vector(a),Vector(b)
            for i in range(n): e=mb.elements.new(); e.type='BALL'; e.co=a.lerp(b,i/(n-1)); e.radius=r*1.62; e.stiffness=2.4
        out=Vector((sg,0,0)); fw=Vector((0,1,0)); up=ax
        palm=base+out*.032-fw*.030
        for k in range(4): # 네 손가락: 손바닥 -> 앞쪽을 감아 안쪽으로
            h=.040-.0245*k; r=.0112-(.0010 if k==3 else 0); k1=palm+up*h+out*.006+fw*.022; k2=base+up*h+out*.026+fw*.046; k3=base+up*h-out*.006+fw*.050; k4=base+up*h-out*.028+fw*.026
            cap(k1,k2,r,8);cap(k2,k3,r,8);cap(k3,k4,r*.95,7)
        for h in(.038,.018,-.004,-.028): cap(palm+up*h+out*.004+fw*.02,palm+up*(h*.8)-fw*.045+out*.006,.0175,7)
        cap(palm+up*.010-fw*.045,base+up*.052-fw*.030-out*.002,.0150,8); cap(base+up*.052-fw*.030,base+up*.071-fw*.004-out*.004,.0118,7)  # 엄지
        wr=palm-fw*.075-up*.010; el=wr+Vector((sg*.05,-.30,-.10)); cap(palm-fw*.045-up*.002,wr,.0255,7)
        dv=(el-wr).normalized()
        for i,(t,r0,mm) in enumerate([(.012,.043,rub),(.030,.046,metal),(.050,.044,cuff)]): c=add(cyl(r0,.020 if i<2 else .026,40),'cf',mm,bev=.005); c.location=wr+dv*t; c.rotation_euler=dv.to_track_quat('Z','Y').to_euler()
        for i in range(16): c=add(cyl(.048+.004*math.sin(i*2.4),.026,40),'slv',ivory,bev=.010); c.location=wr+dv*(.075+i*.019); c.rotation_euler=(dv+Vector((math.sin(i*1.7)*.04,0,math.cos(i*2.1)*.04))).to_track_quat('Z','Y').to_euler()
    hand(-1);hand(1)
    for k,v in list(META.items()): META[k]=[[*world_to_camera_view(sc,cam,Vector(p))][:2] for p in v]
    bpy.context.view_layer.update(); META['k']=1.035
    json.dump(META,open(OUT+'/screens.json','w'))
    emis=[m for m in D.materials if m.name in('amber','cyan','red')]
    def setE(v):
        for m in emis: m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=5*v
    def shot(name): sc.render.filepath=f'{OUT}/{name}.exr'; bpy.ops.render.render(write_still=True)
    only=os.environ.get('PASS','').split(',') if os.environ.get('PASS') else None
    def want(n): return only is None or n in only
    # 패스 1: 계기 자체 발광, 2: 창에서 들어오는 환경광, 3+: 장면별 태양
    if want('inst'):
        BG.inputs[1].default_value=0; setE(1)
        ls=[light('AREA','sA',5.0,(.45,.85,1),(0,.80,-.30),(0,-.5,1),.28),light('AREA','sB',3.0,(1,.72,.42),(-.45,.50,-.28),(.3,-.5,1),.2),light('AREA','sC',3.0,(.5,.85,1),(.45,.50,-.28),(-.3,-.5,1),.2),light('AREA','rf',1.6,(1,.80,.6),(0,.45,.50),(0,.35,-1),.3)]
        for l in ls:l.visible_camera=False;l.visible_glossy=False
        shot('inst')
        for l in ls:D.objects.remove(l)
    setE(0)
    if want('env'): BG.inputs[0].default_value=(1,1,1,1); BG.inputs[1].default_value=1; shot('env')
    BG.inputs[1].default_value=0
    if want('mask'): b_=D.materials['scr'].node_tree.nodes['Principled BSDF']; b_.inputs['Emission Color'].default_value=(1,1,1,1); b_.inputs['Emission Strength'].default_value=1; sc.cycles.max_bounces=0; shot('mask'); b_.inputs['Emission Strength'].default_value=0; sc.cycles.max_bounces=5
    suns=json.load(open(OUT+'/suns.json')) if os.path.exists(OUT+'/suns.json') else {}
    for n,d in suns.items():
        if want('sun_'+n): l=light('SUN','sun',3.14,(1,.95,.88),(0,0,0),Vector(d)); shot('sun_'+n); D.objects.remove(l)

else:
    # ── 착륙선 '나루' : 육각 캐노피, 둥근 상아색 동체, 주황 띠, 네 다리
    hull=mat('hull',(.66,.63,.57),.42,bump=.10,scale=30); glass=mat('glass',(.01,.012,.018),.04); win=mat('win',(.2,.12,.05),.4,emit=(1,.62,.28),es=2.2); gold=mat('gold',(.72,.45,.14),.32,1.,bump=.5,scale=60)
    th=math.radians(30); px,py=13*math.sin(th),13*math.cos(th)                     # 관찰자 기준 방위 30도, 13 m
    cam.location=(0,0,1.78); cam.rotation_euler=(math.radians(90+6),0,-th); cam.data.lens_unit='FOV'; cam.data.angle=2*math.atan(.85); sc.render.resolution_x=WID; sc.render.resolution_y=WID*9//16
    root=D.objects.new('root',None); sc.collection.objects.link(root)
    def lathe(pr,m,name,n=48,sx=1,sz=1,sub=0): # y축 회전체 (y,r)
        v=[];f=[]
        for y,r in pr: v+=[(r*math.cos(2*math.pi*i/n)*sx,y,r*math.sin(2*math.pi*i/n)*sz) for i in range(n)]
        for k in range(len(pr)-1): f+=[(k*n+i,(k+1)*n+i,(k+1)*n+(i+1)%n,k*n+(i+1)%n) for i in range(n)]
        f+=[tuple(range(n)),tuple(range(len(v)-1,len(v)-n-1,-1))]; return add(mesh(v,f),name,m,bev=.02,sub=sub)
    objs0=set(D.objects)
    Z=2.35
    b=[lathe([(-2.9,.75),(-2.7,1.12),(-1.6,1.30),(.3,1.34),(1.3,1.22),(1.9,1.02)],hull,'body',sx=1.12,sz=.92),lathe([(-1.35,1.325),(-1.33,1.345),(-1.05,1.345),(-1.03,1.325)],orange,'band',sx=1.12,sz=.92),lathe([(-.93,1.33),(-.92,1.345),(-.86,1.345),(-.85,1.33)],dark,'band2',sx=1.12,sz=.92)]
    b+=[lathe([(1.86,1.03),(2.0,.98),(2.75,.62),(2.95,.30)],glass,'canopy',n=6,sx=1.12,sz=.92)]
    for i in range(6):
        a0=2*math.pi*i/6; q=lambda y,r:(r*math.cos(a0)*1.13,y,r*math.sin(a0)*.93); b.append(beam(q(1.9,1.02),q(2.75,.64),.09,.07,hull,up=q(0,1))); b.append(beam(q(2.75,.64),q(2.96,.31),.08,.06,hull,up=q(0,1)))
    b.append(lathe([(2.90,.32),(3.02,.30),(3.06,.2)],hull,'nose',n=6,sx=1.12,sz=.92))
    for sg in(-1,1):
        e=lathe([(-1.5,.30),(-1.35,.46),(.2,.48),(.75,.36),(.95,.22)],hull,'pod'); e.location=(sg*1.85,-1.1,.28); b.append(e); e=lathe([(-2.15,.46),(-1.9,.38),(-1.5,.26)],metal,'bell'); e.location=(sg*1.85,-1.1,.28); b.append(e); e=lathe([(-.55,.485),(-.53,.50),(-.30,.50),(-.28,.485)],orange,'pb'); e.location=(sg*1.85,-1.1,.28); b.append(e)
        b.append(beam((sg*1.1,-1.3,.15),(sg*1.75,-1.3,.25),.9,.16,panel))
        for k in range(4): w=add(cyl(.15,.06,32),'port',win,(sg*1.475,-.55+.52*k-.0,.18),(0,math.pi/2,0),.02) if k<3 else None; b+=[w] if w else []; r_=add(cyl(.20,.05,32),'prt',dark,(sg*1.462,-.55+.52*k,.18),(0,math.pi/2,0),.01) if k<3 else None; b+=[r_] if r_ else []
        for y in(1.0,-2.0):
            foot=Vector((sg*2.15,y*1.15,-Z+.08)); top=Vector((sg*.95,y*.9,-.72)); knee=top.lerp(foot,.55)
            b+=[beam(top,knee,.17,.17,hull,up=(0,1,0)),beam(knee,foot,.10,.10,metal,up=(0,1,0)),beam((sg*.55,y*.5,-.95),knee,.06,.06,metal,up=(0,1,0)),beam((sg*.95,y*.35,-.80),knee,.06,.06,metal,up=(0,1,0))]
            p=add(cyl(.34,.09,40,.24),'foot',gold,tuple(foot-Vector((0,0,.03))),bev=.015); b.append(p)
    b.append(add(box(1.5,3.0,.22),'belly',gold,(0,-.5,-1.17),bev=.08)); b.append(beam((0,-1.2,1.15),(0,-1.5,2.3),.04,.04,metal,up=(1,0,0))); d_=add(cyl(.42,.10,40,.10),'dish',ivory,(0,-1.0,1.62),(math.radians(160),.3,0),.01); b.append(d_)
    # 사다리와 해치
    b.append(add(box(.06,.78,1.15),'hatch',dark,(-1.475,.95,-.05),bev=.05)); b.append(add(box(.05,.60,.95),'hin',win,(-1.492,.95,-.05),bev=.04))
    for s_ in(-.24,.24): b.append(beam((-1.55,.95+s_,-.70),(-2.25,.95+s_,-Z),.045,.045,metal,up=(0,1,0)))
    for i in range(7): t_=i/7+.06; b.append(beam((-1.55-.70*t_,.71,-.70-(Z-.70)*t_),(-1.55-.70*t_,1.19,-.70-(Z-.70)*t_),.04,.04,metal))
    for o in b: o.parent=root
    root.location=(px,py,Z); root.rotation_euler=(0,0,math.radians(38))
    pl=add(mesh([(-60,-20,0),(60,-20,0),(60,100,0),(-60,100,0)],[(0,1,2,3)]),'ground',mat('snow',(.85,.87,.9),.9),bev=0); pl.is_shadow_catcher=True
    BG.inputs[0].default_value=(.45,.60,.85,1); BG.inputs[1].default_value=.11
    light('SUN','sun',3.6,(1,.95,.875),(0,0,0),(-.88,.30,.235)); f=light('AREA','bounce',260,(1,.93,.84),(px-3,py-3,.02),(0,0,1),9); f.visible_camera=False
    sc.render.filepath=OUT+'/ship.exr'; bpy.ops.render.render(write_still=True)
