"""Shared Blender scene builder for the glacier film."""
import os, bpy, numpy as np, math, mathutils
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
        a=m.attributes.new('ice','BYTE_COLOR','POINT'); a.data.foreach_set('color_srgb',np.frombuffer(attr.tobytes(),'u1').astype('f')/255)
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
TEX=os.environ.get('TEX','.')
def img(path,raw=True):
    i=bpy.data.images.load(os.path.abspath(path),check_existing=True)
    if raw: i.colorspace_settings.name='Non-Color'
    return i
def ice_material(objspace=True):
    """Colour is baked per vertex by mesh.cpp; sub-metre relief comes from one tileable map (R=height, G=albedo grit)."""
    m,n=newmat('ice')
    a=n('ShaderNodeVertexColor',out=None,layer_name='ice'); c,fresh=a.outputs[0],a.outputs[1]
    rest=n('ShaderNodeAttribute',out=None,attribute_name='rest',attribute_type='OBJECT').outputs['Vector']
    p=n('ShaderNodeVectorMath',{0:n('ShaderNodeTexCoord',out=None).outputs['Object'],1:rest},operation='ADD')
    t=n('ShaderNodeTexImage',{0:n('ShaderNodeVectorMath',{0:p,1:(1/48.,)*3},operation='MULTIPLY')},out=None,image=img(TEX+'/relief.png'),projection='BOX',projection_blend=.25)
    sp=n('ShaderNodeSeparateColor',{0:t.outputs[0]},out=None)
    bump=n('ShaderNodeBump',{'Strength':1.,'Distance':float(os.environ.get('BUMP','2.6')),'Height':sp.outputs[0]})
    c=n('ShaderNodeMix',{0:1.,6:c,7:n('ShaderNodeCombineColor',{0:n.rng(sp.outputs[1],0,1,.62,1.25),1:n.rng(sp.outputs[1],0,1,.78,1.16),2:n.rng(sp.outputs[1],0,1,.88,1.08)})},out=2,data_type='RGBA',blend_type='MULTIPLY')
    # Ice scatters light over metres. A random walk costs 3x, so split the response into a bump-free,
    # saturated "deep" lobe plus a crisp surface lobe.
    soft=n('ShaderNodeBsdfDiffuse',{'Color':n.mix(.30,n('ShaderNodeGamma',{0:c,1:1.25}),(.45,.86,1,1))})
    surf=n('ShaderNodeBsdfDiffuse',{'Color':c,'Normal':bump})
    bs=n('ShaderNodeMixShader',{0:n.m('SUBTRACT',.64,n.m('MULTIPLY',fresh,.10)),1:soft,2:surf})
    bs=n('ShaderNodeMixShader',{0:n('ShaderNodeFresnel',{'IOR':1.31,'Normal':bump}),1:bs,2:n('ShaderNodeBsdfGlossy',{'Roughness':.36,'Normal':bump})})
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
        if not os.path.exists(f'{d}/{n}_v.bin'): continue
        o=mesh(n,rd(f'{d}/{n}_v.bin','f'),rd(f'{d}/{n}_q.bin','i'),rd(f'{d}/{n}_f.bin','u4'),mat); o['rest']=(0.,0.,0.)
    P=[]
    if pieces:
        v=rd(f'{d}/pv.bin','f').reshape(-1,3);q=rd(f'{d}/pq.bin','i');off=rd(f'{d}/poff.bin','i').reshape(-1,2);f=rd(f'{d}/pfresh.bin','u4');ph=rd(f'{d}/pphys.bin','f').reshape(-1,4)
        for i in range(len(ph)):
            a,b=off[i],off[i+1]; o=mesh(f'p{i}',v[a[0]:b[0]].ravel(),q[a[1]:b[1]],f[a[0]:b[0]],mat)
            o.location=ph[i,:3]; o['rest']=[float(x) for x in ph[i,:3]]; o.rotation_mode='QUATERNION'; P.append(o)
    return P,(ph if pieces else None)
