"""Shared Blender scene builder for the glacier film."""
import bpy, numpy as np, math, mathutils
from bpy_extras.object_utils import world_to_camera_view
def rd(p,t): return np.fromfile(p,dtype=t)
def mesh(name,v,q,attr=None,mat=None,smooth=True):
    m=bpy.data.meshes.new(name); nv=len(v)//3; nq=len(q)//4
    m.vertices.add(nv); m.vertices.foreach_set('co',v)
    m.loops.add(nq*4); m.loops.foreach_set('vertex_index',q)
    m.polygons.add(nq); m.polygons.foreach_set('loop_start',np.arange(0,nq*4,4,dtype='i'))
    m.update(calc_edges=False)
    if smooth: m.shade_smooth()
    if attr is not None:
        a=m.attributes.new('ice','FLOAT2','POINT'); a.data.foreach_set('vector',attr)
    if mat: m.materials.append(mat)
    o=bpy.data.objects.new(name,m); bpy.context.scene.collection.objects.link(o); return o
class N:
    """tiny node-graph helper"""
    def __init__(s,tree): s.t=tree
    def __call__(s,typ,inp={},out=0,**kw):
        n=s.t.nodes.new(typ)
        for k,v in kw.items(): setattr(n,k,v)
        for k,v in inp.items():
            i=n.inputs[k]
            if isinstance(v,bpy.types.NodeSocket): s.t.links.new(v,i)
            else: i.default_value=v
        return n if out is None else n.outputs[out]
    def m(s,op,a,b=0.0,c=0.0,clamp=False): return s('ShaderNodeMath',{0:a,1:b,2:c},operation=op,use_clamp=clamp)
    def rng(s,v,a,b,c=0.,d=1.): return s('ShaderNodeMapRange',{0:v,1:a,2:b,3:c,4:d},interpolation_type='SMOOTHSTEP')
    def mix(s,f,a,b): return s('ShaderNodeMix',{0:f,6:a,7:b},out=2,data_type='RGBA')
    def noise(s,p,sc,det=3,rough=.55): return s('ShaderNodeTexNoise',{'Vector':p,'Scale':sc,'Detail':det,'Roughness':rough})
def newmat(name):
    m=bpy.data.materials.new(name); m.use_nodes=True; m.node_tree.nodes.clear(); return m,N(m.node_tree)
def ice_material():
    m,n=newmat('ice')
    at=n('ShaderNodeAttribute',out=None,attribute_name='ice'); sx=n('ShaderNodeSeparateXYZ',{0:at.outputs['Vector']},out=None)
    fresh,opn=sx.outputs[0],sx.outputs[1]
    rest=n('ShaderNodeAttribute',out=None,attribute_name='rest',attribute_type='OBJECT').outputs['Vector']
    obj=n('ShaderNodeTexCoord',out=None).outputs['Object']
    p=n('ShaderNodeVectorMath',{0:obj,1:rest},operation='ADD')
    geo=n('ShaderNodeNewGeometry',out=None)
    nz=n('ShaderNodeSeparateXYZ',{0:n('ShaderNodeVectorTransform',{0:geo.outputs['Normal']},vector_type='NORMAL',convert_from='WORLD',convert_to='OBJECT')},out=None).outputs[2]
    big=n.noise(p,.035,2); mid=n.noise(p,.22,4,.6); fine=n.noise(p,1.3,4,.65)
    strat=n('ShaderNodeVectorMath',{0:p,1:(.012,.012,.33)},operation='MULTIPLY'); st=n.noise(strat,1.,4,.6)
    white=(.80,.86,.90,1); pale=(.50,.69,.80,1); blue=(.13,.40,.58,1); deep=(.03,.19,.36,1)
    # weathered shell: bubbly white ice, bluer where cracks trap light and along clear-ice bands
    b=n.m('ADD',n.rng(opn,.75,.12),n.m('MULTIPLY',n.rng(st,.56,.70),.42)); b=n.m('ADD',b,n.m('MULTIPLY',n.rng(big,.50,.68),.35),clamp=True)
    c=n.mix(n.rng(b,0.,.5),white,pale); c=n.mix(n.rng(b,.45,1.),c,blue)
    c=n.mix(n.m('MULTIPLY',n.rng(st,.40,.30),.33),c,(.33,.34,.34,1))       # thin dusty layers
    # fresh fracture: dense glacial blue broken by white crushed streaks
    fb=n.mix(n.rng(mid,.38,.60),deep,blue); fb=n.mix(n.rng(fine,.46,.70),fb,(.58,.78,.88,1)); fb=n.mix(n.m('MULTIPLY',n.rng(big,.42,.62),.55),fb,white)
    c=n.mix(n.m('MULTIPLY',fresh,.9),c,fb)
    snow=n.m('MULTIPLY',n.rng(n.m('ADD',nz,n.m('MULTIPLY',mid,.3)),.62,.88),n.m('SUBTRACT',1.,fresh)); c=n.mix(snow,c,(.90,.93,.95,1))
    h=n.m('ADD',n.m('MULTIPLY',mid,1.1),n.m('MULTIPLY',fine,.42)); h=n.m('ADD',h,n.m('MULTIPLY',n.noise(p,5.,3,.6),.10)); h=n.m('ADD',h,n.m('MULTIPLY',st,.7))
    bump=n('ShaderNodeBump',{'Strength':.85,'Distance':1.,'Height':h})
    bs=n('ShaderNodeBsdfPrincipled',{'Base Color':c,'Roughness':n.mix(fresh,(.6,)*3+(1,),(.32,)*3+(1,)),'IOR':1.31,'Normal':bump})
    n('ShaderNodeOutputMaterial',{0:bs},out=None); return m
def setup(w,h,spp):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.device='CPU'; c.samples=spp; c.use_adaptive_sampling=False
    c.max_bounces=4;c.diffuse_bounces=3;c.glossy_bounces=2;c.transmission_bounces=0;c.caustics_reflective=False;c.caustics_refractive=False;c.sample_clamp_indirect=6
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE'
    s.render.resolution_x=w;s.render.resolution_y=h;s.render.use_persistent_data=True;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    return s
SUN=np.array([-.74,-.42,.50]); SUN/=np.linalg.norm(SUN)
def sun():
    l=bpy.data.lights.new('sun','SUN'); l.energy=4.2; l.color=(1,.90,.77); l.angle=.012
    o=bpy.data.objects.new('sun',l); o.rotation_euler=mathutils.Vector(SUN).to_track_quat('Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o)
def camera(pos,tgt,fov):
    c=bpy.data.cameras.new('cam'); c.angle=math.radians(fov); c.clip_end=40000; o=bpy.data.objects.new('cam',c); bpy.context.scene.collection.objects.link(o)
    o.location=pos; o.rotation_euler=(mathutils.Vector(tgt)-mathutils.Vector(pos)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=o; return o
def load_glacier(d,mat,pieces=True):
    for n in ('s0','s1','s2','s3'):
        o=mesh(n,rd(f'{d}/{n}_v.bin','f'),rd(f'{d}/{n}_q.bin','i'),rd(f'{d}/{n}_f.bin','f'),mat); o['rest']=(0.,0.,0.)
    P=[]
    if pieces:
        v=rd(f'{d}/pv.bin','f').reshape(-1,3);q=rd(f'{d}/pq.bin','i');off=rd(f'{d}/poff.bin','i').reshape(-1,2);f=rd(f'{d}/pfresh.bin','f').reshape(-1,2);ph=rd(f'{d}/pphys.bin','f').reshape(-1,4)
        for i in range(len(ph)):
            a,b=off[i],off[i+1]; o=mesh(f'p{i}',v[a[0]:b[0]].ravel(),q[a[1]:b[1]],f[a[0]:b[0]].ravel(),mat)
            o.location=ph[i,:3]; o['rest']=[float(x) for x in ph[i,:3]]; o.rotation_mode='QUATERNION'; P.append(o)
    return P,(ph if pieces else None)
