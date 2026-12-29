"""Blender로 미리보기, UV 배치, 기하 정보 굽기, 천 드레이프를 한다."""
import bpy, bmesh, math
import numpy as np

B = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)   # glTF → Blender
G = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)   # Blender → glTF

PREVIEW = {  # 색, 금속성, 거칠기
    'steel': ((.28, .28, .29), 1, .34), 'black': ((.075, .072, .07), 1, .42), 'trim': ((.33, .27, .19), 1, .38), 'iron': ((.16, .14, .13), 1, .5),
    'leather': ((.075, .045, .03), 0, .55), 'strap': ((.05, .032, .022), 0, .5), 'cloth': ((.035, .037, .042), 0, .92), 'wool': ((.05, .05, .055), 0, .95), 'under': ((.02, .02, .022), 0, .9),
    'void': ((.002, .002, .002), 0, 1), 'blade': ((.42, .42, .43), 1, .25), 'mail': ((.12, .12, .125), 1, .45), 'quilt': ((.045, .043, .042), 0, .9), 'linen': ((.10, .095, .085), 0, .9), 'hood': ((.03, .033, .038), 0, .92), 'lining': ((.012, .012, .014), 0, .95), 'wrap': ((.03, .03, .032), 0, .9), 'darkblade': ((.13, .125, .12), 1, .33), 'shawl': ((.03, .028, .028), 0, .95), 'coal': ((.8, .15, .02), 0, .9), 'bone': ((.4, .36, .3), 0, .6), 'red': ((.09, .018, .014), 0, .9), 'ember': ((1, .2, .03), 0, .9),
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, v, f, sharp=None, n=None):
    me = bpy.data.meshes.new(name); me.from_pydata(B(np.asarray(v)).tolist(), [], [list(map(int, q)) for q in f]); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.shade_smooth()
    if sharp: me.set_sharp_from_angle(angle=math.radians(sharp))
    if n is not None: me.normals_split_custom_set_from_vertices(B(n).tolist())
    return ob


def preview(parts, out, views, size=(700, 1000), samples=24, ground=True, fov=28):
    reset(); sc = bpy.context.scene; mats = {}
    for p in parts:
        ob = mesh(p.name or 'part', p.v, p.f, None if p.n is not None else p.sharp, p.n)
        if p.mat not in mats:
            m = mats[p.mat] = bpy.data.materials.new(p.mat); m.use_nodes = True; s = m.node_tree.nodes['Principled BSDF']; c, me, r = PREVIEW[p.mat]
            s.inputs['Base Color'].default_value = (*c, 1); s.inputs['Metallic'].default_value = me; s.inputs['Roughness'].default_value = r
        ob.data.materials.append(mats[p.mat])
        if p.mirror:
            q = bpy.data.objects.new(ob.name + '_m', ob.data); q.scale = (-1, 1, 1); bpy.context.collection.objects.link(q)
    if ground: bpy.ops.mesh.primitive_plane_add(size=30)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.30, .36, .45, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .8
    def area(loc, e, col, s):
        l = bpy.data.lights.new('a', 'AREA'); l.energy = e; l.color = col; l.size = s; o = bpy.data.objects.new('a', l); o.location = loc; bpy.context.collection.objects.link(o)
        from mathutils import Vector
        o.rotation_euler = (Vector((0, 0, 1.1)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    area((-3, -2.2, 3.2), 330, (1, .74, .5), 1.2); area((3, 2.6, 2.4), 260, (.6, .75, 1), 1.5); area((2.5, -3.5, 1.4), 60, (.8, .9, 1), 3)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = 'AgX'
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); bpy.context.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(fov)
    from mathutils import Vector
    from PIL import Image
    ims = []
    for yaw, pitch, dist, ty in views:   # yaw 0 = 정면
        a, e = math.radians(yaw), math.radians(pitch); t = Vector((0, 0, ty)); cam.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
        cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = out + '_t.png'; bpy.ops.render.render(write_still=True); ims.append(Image.open(out + '_t.png').convert('RGB'))
    W = Image.new('RGB', (sum(i.width for i in ims), size[1])); x = 0
    for i in ims: W.paste(i, (x, 0)); x += i.width
    W.save(out); import os; os.remove(out + '_t.png')


def subdivide(v, f, uv=None, levels=1):
    """Catmull-Clark. uv는 정점별 배열"""
    reset(); ob = mesh('s', v, f); me = ob.data
    if uv is not None:
        l = me.uv_layers.new(name='uv'); idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', np.asarray(uv)[idx].reshape(-1))
    m = ob.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = levels; ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    co = np.empty(len(ev.vertices) * 3); ev.vertices.foreach_get('co', co); F = [list(p.vertices) for p in ev.polygons]; q = None
    if uv is not None:
        a = np.empty(len(ev.loops) * 2); ev.uv_layers[0].data.foreach_get('uv', a); idx = np.empty(len(ev.loops), int); ev.loops.foreach_get('vertex_index', idx); q = np.zeros((len(ev.vertices), 2)); q[idx] = a.reshape(-1, 2)
    return G(co.reshape(-1, 3)), F, q
