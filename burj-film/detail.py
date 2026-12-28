"""근접 컷용 고해상도 모델: 모서리를 깎은 기계, 관절로 움직이는 작업자, 흙·콘크리트·철근 재질."""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix
from scene import Mesh, NT, obj, clamp, lerp, smooth, keys, TAU

V3 = lambda *a: np.array(a, float)
unit = lambda v: v / max(1e-9, float(np.linalg.norm(v)))

# ───── 메시 확장 ─────
def tube(s, pts, r, n=8, m=0, c=0., caps=True):
    """점을 잇는 매끈한 관. 꼭짓점을 공유해 부드럽게 음영진다. uv: 둘레, 길이(m)"""
    P = np.asarray(pts, float); K = len(P); R = np.broadcast_to(np.asarray(r, float), (K,)); T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    u = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < .9 else (1, 0, 0)); u = unit(u); i0 = len(s.v); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for k in range(K):
        u = unit(u - T[k]*np.dot(u, T[k])); w = np.cross(T[k], u)
        for i in range(n): a = TAU*i/n; s.v.append(tuple(P[k] + (u*math.cos(a) + w*math.sin(a))*R[k]))
    s.c += [c]*(K*n)
    for k in range(K-1):
        for i in range(n):
            j = (i+1) % n; s.f.append((i0+k*n+i, i0+k*n+j, i0+(k+1)*n+j, i0+(k+1)*n+i)); s.m.append(m); s.uv += [(i/n, L[k]), ((i+1)/n, L[k]), ((i+1)/n, L[k+1]), (i/n, L[k+1])]
    if caps:
        s.f.append(tuple(i0+i for i in range(n))[::-1]); s.m.append(m); s.uv += [(0, 0)]*n
        s.f.append(tuple(i0+(K-1)*n+i for i in range(n))); s.m.append(m); s.uv += [(0, 0)]*n
def rod(s, a, b, r, n=8, m=0, c=0.): tube(s, [a, b], r, n, m, c)
def disc(s, c0, ax, r, h, n=20, m=0, c=0.):
    c0 = np.asarray(c0, float); ax = unit(np.asarray(ax, float)); tube(s, [c0-ax*h/2, c0+ax*h/2], r, n, m, c)
def truss(s, a, b, w, step, r, m=0, n=8, face=4):
    """둥근 강관 트러스. 사재는 지그재그"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b-a; L = np.linalg.norm(d); d = d/L; u = unit(np.cross(d, (0, 0, 1) if abs(d[2]) < .95 else (1, 0, 0)))*w/2; v = np.cross(d, u); q = [u+v, u-v, -u-v, v-u]
    if face == 3: q = [v*1.1, u-v*.8, -u-v*.8]
    K = len(q); N = max(1, round(L/step))
    for c in q: rod(s, a+c, b+c, r, n, m)
    for i in range(N):
        p0, p1 = a+d*L*i/N, a+d*L*(i+1)/N
        for k in range(K): rod(s, p0+q[k if i % 2 else (k+1) % K], p1+q[(k+1) % K if i % 2 else k], r*.55, 6, m); rod(s, p1+q[k], p1+q[(k+1) % K], r*.5, 6, m)
Mesh.tube, Mesh.rod, Mesh.disc, Mesh.truss = tube, rod, disc, truss

def fine(s, name, mats, bev=.02, seg=2, ang=35):
    """겹친 점을 합치고 모서리를 깎아 실제 기계처럼 빛이 맺히게 한다"""
    me = s.build(name, mats); b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    if bev:
        E = [e for e in b.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(ang+8) and e.calc_length() > bev*2.2]
        bmesh.ops.bevel(b, geom=E, offset=bev, segments=seg, profile=.6, affect='EDGES', clamp_overlap=True)
    for f in b.faces: f.smooth = True
    for e in b.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(ang))
    b.to_mesh(me); b.free(); me.update(); return me
Mesh.fine = fine

# ───── 재질 ─────
def materials(M, m):
    h = {}
    def point(n): return n.N.new('ShaderNodeNewGeometry').outputs['Pointiness']
    def bumps(n, b, layers, k=1.):
        """여러 크기의 요철을 겹친다: (높이, 깊이 m)"""
        prev = None
        for hgt, dist in layers:
            q = n.N.new('ShaderNodeBump'); q.inputs['Strength'].default_value = k; q.inputs['Distance'].default_value = dist; n.L.new(hgt, q.inputs['Height'])
            if prev is not None: n.L.new(prev, q.inputs['Normal'])
            prev = q.outputs[0]
        n.L.new(prev, b.inputs['Normal'])
    def paint(col, dust=.7, wear=.6):
        def f(n, b):
            o = n.opos(); a = n.noise(o, .9, 6., .65); g = n.noise(o, 7., 6., .7); up = n.m('MAXIMUM', n.nrm()[2], 0.); oz = n.N.new('ShaderNodeSeparateXYZ'); n.L.new(o, oz.inputs[0]); low = n.m('SUBTRACT', 1, n.rmp(oz.outputs[2], .4, 2.6))
            c = n.mix(n.noise(o, .4, 3.), tuple(x*.80 for x in col), tuple(min(1, x*1.10) for x in col))
            grime = n.m('MULTIPLY', n.rmp(g, .50, .74), .55); c = n.mix(grime, c, tuple(x*.30+.02 for x in col))
            w = n.m('MULTIPLY', n.rmp(n.m('ADD', point(n), n.m('MULTIPLY', n.m('SUBTRACT', g, .5), .10)), .535, .575), wear); c = n.mix(w, c, (.16,.13,.11))
            d = n.cl(n.m('MULTIPLY', n.rmp(n.m('ADD', a, n.m('MULTIPLY', n.m('ADD', n.m('MULTIPLY', low, .20), n.m('MULTIPLY', up, .12)), 1.)), .46, .80), dust)); c = n.mix(d, c, (.36,.255,.155))
            n.put(c, b.inputs['Base Color']); n.put(n.cl(n.m('ADD', n.m('ADD', .27, n.m('MULTIPLY', d, .6)), n.m('MULTIPLY', g, .16))), b.inputs['Roughness']); n.put(n.m('MULTIPLY', w, .7), b.inputs['Metallic']); bumps(n, b, [(g, .002), (a, .004)], .5)
        return f
    for k, c, d, w in (('yel', (.78,.40,.018), .75, .6), ('red', (.50,.035,.018), .6, .6), ('wht', (.70,.69,.66), .55, .4), ('blk', (.022,.022,.024), .55, .25), ('blu', (.03,.11,.32), .6, .5), ('gry', (.20,.21,.22), .6, .5), ('form', (.86,.46,.03), .35, .5), ('grn', (.03,.20,.09), .6, .5)): h[k] = M.new('h'+k, spec=.45, fn=paint(c, d, w))
    def rebar(n, b):
        o = n.pos(); v = n.vec(*o); g = n.noise(v, 9., 5., .7); u = n.uv(); rib = n.m('SINE', n.m('ADD', n.m('MULTIPLY', u[1], 220.), n.m('MULTIPLY', u[0], TAU)))
        n.put(n.mix(n.rmp(g, .35, .68), (.075,.036,.022), (.34,.125,.045)), b.inputs['Base Color']); n.put(n.mix(g, (.45,)*3, (.75,)*3), b.inputs['Roughness']); b.inputs['Metallic'].default_value = .45; bumps(n, b, [(rib, .0022), (g, .002)], .9)
    h['rebar'] = M.new('hrebar', fn=rebar)
    def metal(col, r0, r1, sc):
        def f(n, b):
            o = n.opos(); g = n.noise(o, sc, 5., .7); n.put(n.mix(n.rmp(g, .35, .7), col, tuple(x*.62 for x in col)), b.inputs['Base Color']); n.put(n.m('ADD', r0, n.m('MULTIPLY', g, r1-r0)), b.inputs['Roughness']); b.inputs['Metallic'].default_value = .95
        return f
    h['galv'] = M.new('hgalv', fn=metal((.52,.54,.55), .30, .62, 5.)); h['chrome'] = M.new('hchrome', fn=metal((.82,.83,.84), .06, .20, 14.)); h['alu'] = M.new('halu', fn=metal((.74,.76,.78), .20, .40, 3.)); h['cable'] = M.new('hcable', fn=metal((.10,.10,.105), .4, .7, 30.))
    def rubber(n, b):
        o = n.opos(); g = n.noise(o, 6., 6., .7); n.put(n.mix(n.rmp(g, .42, .66), (.018,.017,.016), (.20,.145,.09)), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .85; bumps(n, b, [(g, .006)], .7)
    h['rubber'] = M.new('hrubber', fn=rubber); h['hose'] = M.new('hhose', (.012,.012,.013), .42)
    def soil(n, b):
        p = n.pos(); v = n.vec(*p); a = n.noise(v, .22, 6., .6); g = n.noise(v, 1.9, 8., .68); f = n.noise(v, 16., 6., .72); peb = n.N.new('ShaderNodeTexVoronoi'); n.L.new(v, peb.inputs['Vector']); peb.inputs['Scale'].default_value = 9.
        c = n.mix(n.rmp(a, .32, .66), (.225,.135,.072), (.43,.29,.17)); c = n.mix(n.m('MULTIPLY', n.rmp(g, .46, .70), .75), c, (.115,.068,.038)); c = n.mix(n.m('MULTIPLY', n.rmp(f, .52, .72), .5), c, (.52,.375,.235))
        st = n.m('LESS_THAN', peb.outputs['Distance'], n.m('MULTIPLY', n.white(peb.outputs['Color'], 1.), .26)); c = n.mix(n.m('MULTIPLY', st, .7), c, n.mix(n.white(peb.outputs['Color'], 3.), (.30,.24,.18), (.56,.48,.38)))
        n.put(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .97; b.inputs['Specular IOR Level'].default_value = .12; bumps(n, b, [(a, .20), (g, .11), (f, .020), (n.m('MULTIPLY', st, n.m('SUBTRACT', .3, peb.outputs['Distance'])), .05)], .9)
    h['soil'] = M.new('hsoil', fn=soil)
    def conc(wet):
        def f(n, b):
            p = n.pos(); v = n.vec(*p); a = n.noise(v, .55, 6., .62); g = n.noise(v, 5., 7., .7); fi = n.noise(v, 42., 4., .7)
            if wet: c = n.mix(n.rmp(a, .3, .7), (.125,.120,.112), (.215,.205,.19)); r = n.m('ADD', .16, n.m('MULTIPLY', g, .42)); L = [(a, .05), (g, .07), (fi, .010)]
            else:
                c = n.mix(n.rmp(a, .34, .66), (.30,.285,.26), (.52,.50,.465)); c = n.mix(n.m('MULTIPLY', n.rmp(g, .52, .74), .5), c, (.22,.205,.185)); st = n.noise(n.vec(p[0], p[1], n.m('MULTIPLY', p[2], .12)), 2.4, 5., .6); c = n.mix(n.m('MULTIPLY', n.rmp(st, .55, .75), .45), c, (.17,.16,.145))
                vo = n.N.new('ShaderNodeTexVoronoi'); n.L.new(v, vo.inputs['Vector']); vo.inputs['Scale'].default_value = 26.; pit = n.m('LESS_THAN', vo.outputs['Distance'], n.m('MULTIPLY', n.white(vo.outputs['Color'], 1.), .16)); c = n.mix(n.m('MULTIPLY', pit, .7), c, (.13,.12,.11)); r = n.m('ADD', .62, n.m('MULTIPLY', g, .35)); L = [(g, .006), (fi, .0015), (n.m('SUBTRACT', 1, pit), .004)]
            n.put(c, b.inputs['Base Color']); n.put(r, b.inputs['Roughness']); bumps(n, b, L, .8)
        return f
    h['conc'] = M.new('hconc', fn=conc(False)); h['wet'] = M.new('hwet', fn=conc(True), spec=.6)
    def ply(n, b):
        p = n.opos(); s = n.N.new('ShaderNodeSeparateXYZ'); n.L.new(p, s.inputs[0]); x, y = s.outputs[0], s.outputs[1]; seam = n.m('MAXIMUM', n.band(x, 2.5, .005), n.band(y, 1.25, .010)); cell = n.white(n.m('FLOOR', n.m('DIVIDE', x, 2.5)), n.m('FLOOR', n.m('DIVIDE', y, 1.25)))
        g = n.noise(n.vec(n.m('MULTIPLY', x, .7), n.m('MULTIPLY', y, 9.)), 1.6, 6., .65); d = n.noise(p, 1.1, 6., .68); c = n.mix(cell, (.36,.205,.075), (.56,.36,.165)); c = n.mix(n.m('MULTIPLY', n.rmp(g, .4, .7), .45), c, (.22,.12,.045)); c = n.mix(n.m('MULTIPLY', n.rmp(d, .47, .70), .75), c, (.45,.42,.375)); c = n.mix(seam, c, (.05,.035,.02))
        n.put(c, b.inputs['Base Color']); n.put(n.m('ADD', .35, n.m('MULTIPLY', d, .5)), b.inputs['Roughness']); bumps(n, b, [(g, .0015), (n.m('SUBTRACT', 1, seam), .004)], .6)
    h['ply'] = M.new('hply', fn=ply)
    def wood(n, b):
        p = n.opos(); s = n.N.new('ShaderNodeSeparateXYZ'); n.L.new(p, s.inputs[0]); g = n.noise(n.vec(n.m('MULTIPLY', s.outputs[0], 1.2), n.m('MULTIPLY', s.outputs[1], 14.), n.m('MULTIPLY', s.outputs[2], 14.)), 1.3, 6., .6); n.put(n.mix(n.rmp(g, .32, .7), (.30,.165,.065), (.60,.40,.20)), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .75; bumps(n, b, [(g, .003)], .6)
    h['wood'] = M.new('hwood', fn=wood)
    # 옷: 주름과 개인별 색
    def cloth(cols, rough=.9, stripes=False):
        def f(n, b):
            o = n.opos(); r = n.attr(); c = cols[0]
            for k, q in enumerate(cols[1:]): c = n.mix(n.step(r, (k+1)/len(cols)), c, q)
            fold = n.noise(o, 6.5, 4., .55); weave = n.noise(o, 60., 3.); c = n.mix(n.m('MULTIPLY', n.rmp(n.noise(o, 3., 5., .7), .48, .72), .45), c, (.20,.15,.10)); c = n.mix(n.m('MULTIPLY', n.rmp(fold, .50, .72), .30), c, (.02,.02,.02))
            if stripes:                                       # 반사띠: 몸통 두 줄 + 어깨 세로줄
                u, v = n.uv()[:2]; q = n.m('MAXIMUM', n.m('MAXIMUM', n.m('MULTIPLY', n.step(v, .135), n.m('LESS_THAN', v, .175)), n.m('MULTIPLY', n.step(v, .275), n.m('LESS_THAN', v, .315))), n.m('MULTIPLY', n.step(v, .315), n.m('MAXIMUM', *[n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, k), 2.)), .5)), .045) for k in (.14, -.14)])))
                c = n.mix(q, c, (.72,.73,.72)); n.put(n.m('MULTIPLY', n.m('MULTIPLY', q, n.val('night')), .35), b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value = (.9,.95,1,1)
            n.put(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough; bumps(n, b, [(fold, .035), (weave, .001)], .8)
        return f
    h['trous'] = M.new('htrous', spec=.2, fn=cloth([(.035,.055,.11), (.05,.055,.065), (.13,.115,.085), (.03,.045,.09)])); h['shirt'] = M.new('hshirt', spec=.2, fn=cloth([(.05,.085,.17), (.17,.17,.16), (.055,.09,.16), (.24,.20,.14)])); h['vest'] = M.new('hvest', spec=.3, fn=cloth([(.92,.20,.012), (.55,.80,.03), (.92,.20,.012), (.95,.24,.015)], .75, True))
    h['skin'] = M.new('hskin', rough=.55, spec=.4, fn=lambda n, b: n.put(n.mix(n.m('FRACT', n.m('MULTIPLY', n.attr(), 7.3)), (.16,.075,.040), (.42,.22,.13)), b.inputs['Base Color']))
    def helm(n, b):
        r = n.m('FRACT', n.m('MULTIPLY', n.attr(), 3.7)); c = n.mix(n.step(r, .4), (.78,.77,.73), (.82,.50,.02)); c = n.mix(n.step(r, .75), c, (.05,.17,.42)); g = n.noise(n.opos(), 14., 5., .7); n.put(n.mix(n.m('MULTIPLY', n.rmp(g, .52, .74), .55), c, (.25,.20,.15)), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .33
    h['helm'] = M.new('hhelm', fn=helm); h['glove'] = M.new('hglove', spec=.2, fn=cloth([(.30,.22,.12), (.10,.10,.10), (.36,.30,.20)])); h['boot'] = M.new('hboot', spec=.3, fn=cloth([(.085,.050,.025), (.035,.030,.027), (.11,.068,.035)], .7)); h['dark'] = M.new('hdark', (.012,.012,.014), .18, spec=.7)
    # 유리: 비치면서 하늘을 반사
    def pane(name, tint, k0):
        q = bpy.data.materials.new(name); q.use_nodes = True; n = NT(M, q.node_tree); n.N.remove(n.N['Principled BSDF']); t = n.N.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (*tint, 1); g = n.N.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value = .015; g.inputs[0].default_value = (.95,.97,1,1)
        fr = n.N.new('ShaderNodeLayerWeight'); fr.inputs[0].default_value = .35; x = n.N.new('ShaderNodeMixShader'); n.put(n.cl(n.m('ADD', k0, n.m('MULTIPLY', fr.outputs['Fresnel'], .8))), x.inputs[0]); n.L.new(t.outputs[0], x.inputs[1]); n.L.new(g.outputs[0], x.inputs[2]); hz = n.N.new('ShaderNodeGroup'); hz.node_tree = M.haze; n.L.new(x.outputs[0], hz.inputs[0]); n.L.new(x.outputs[0], n.N['Material Output'].inputs['Surface']); return q
    h['pane'] = pane('hpane', (.72,.80,.80), .06); h['cw'] = pane('hcw', (.26,.36,.44), .42)
    # 먼지·연기 판: 가장자리가 사라지는 노이즈
    def puff(name, col, emit=0.):
        q = bpy.data.materials.new(name); q.use_nodes = True; n = NT(M, q.node_tree); n.N.remove(n.N['Principled BSDF']); u = n.uv(); r2 = n.m('ADD', n.m('POWER', n.m('SUBTRACT', u[0], .5), 2.), n.m('POWER', n.m('SUBTRACT', u[1], .5), 2.)); a = n.attr(); no = n.noise(n.vec(u[0], u[1], n.m('MULTIPLY', a, 91.)), 3.2, 6., .62)
        f = n.m('MULTIPLY', n.rmp(n.m('SUBTRACT', no, n.m('MULTIPLY', r2, 2.4)), .16, .62), n.N.new('ShaderNodeAttribute').outputs['Fac']); at = [k for k in n.N if k.type == 'ATTRIBUTE' and not k.attribute_name][0]; at.attribute_name = 'alpha'
        d = n.N.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value = (*col, 1); tr = n.N.new('ShaderNodeBsdfTranslucent'); tr.inputs[0].default_value = (*col, 1); mm = n.N.new('ShaderNodeMixShader'); mm.inputs[0].default_value = .5; n.L.new(d.outputs[0], mm.inputs[1]); n.L.new(tr.outputs[0], mm.inputs[2]); t = n.N.new('ShaderNodeBsdfTransparent'); x = n.N.new('ShaderNodeMixShader'); n.L.new(f, x.inputs[0]); n.L.new(t.outputs[0], x.inputs[1]); n.L.new(mm.outputs[0], x.inputs[2]); n.L.new(x.outputs[0], n.N['Material Output'].inputs['Surface']); return q
    h['dust'] = puff('hdust', (.72,.55,.38)); h['smoke'] = puff('hsmoke', (.62,.64,.68))
    h['spark'] = M.new('hspark', (0,0,0), emit=(1.,.50,.13), estr=26.); h['arc'] = M.new('harc', (0,0,0), emit=(.70,.85,1.), estr=90.); h['hot'] = M.new('hhot', (.1,.02,.0), emit=(1.,.22,.03), estr=5.); h['flood'] = M.new('hflood', (.4,.4,.4), .3, emit=(1.,.88,.70), fn=lambda n, b: n.put(n.m('MULTIPLY', n.val('night'), 22.), b.inputs['Emission Strength']))
    h['net'] = m['tarp']; return h
ORDER = ['yel','red','wht','blk','blu','gry','form','grn','rebar','galv','chrome','alu','cable','rubber','hose','soil','conc','wet','ply','wood','pane','dark','flood','helm','cw','hot']
IX = {k: i for i, k in enumerate(ORDER)}

# ───── 작업자 ─────
BODY = ['trous','shirt','vest','skin','helm','glove','boot','dark']
def ik(a, b, l1, l2, pole):
    """두 마디 관절: a에서 b로 뻗고 pole 쪽으로 굽는다"""
    d = b-a; D = np.linalg.norm(d); D2 = min(max(D, .12), (l1+l2)*.995); u = d/max(D, 1e-6); b = a+u*D2; x = (l1*l1-l2*l2+D2*D2)/(2*D2); h = math.sqrt(max(0, l1*l1-x*x)); p = unit(pole-u*np.dot(pole, u)); return a+u*x+p*h, b
def curve(A, B, C, n):
    """관절을 둥글게 지나는 세 점 경로"""
    r = []
    for i in range(n):
        t = i/(n-1); p = A+(B-A)*t*2 if t < .5 else B+(C-B)*(t-.5)*2; r.append(p)
    r = np.array(r); s = r.copy(); s[1:-1] = r[1:-1]*.5+(r[:-2]+r[2:])*.25; return s
class Human:
    """발·손 목표점과 허리 각도로 자세를 잡는다. 매 프레임 꼭짓점만 바꾼다"""
    F = None
    def __init__(s, h, seed):
        s.r = random.Random(seed); s.c = s.r.random(); s.k = s.r.uniform(.96, 1.05); s.o = obj('human', bpy.data.meshes.new('human')); s.h = h; s.ready = False
    def pose(s, x, y, z, a, hip=.93, lean=.06, twist=0., hl=(.12,.30,.86), hr=(.12,-.30,.86), fl=(.05,.13), fr=(-.05,-.13), look=0., side=0., yaw=0., seat=False, off=0.):
        G = Mesh(); k = s.k; ca, sa = math.cos(a), math.sin(a); pel = V3(off, 0, hip); d = unit(V3(math.sin(lean), side, math.cos(lean))); nb = pel+d*.50; fw = unit(V3(math.cos(lean), 0, -math.sin(lean)))
        ct, st = math.cos(twist), math.sin(twist); L = V3(-st, ct, 0); fwt = unit(np.cross(L, d))
        def ring(c, ax, bx, u, v, n=14): return [c+u*(ax*math.cos(TAU*i/n))+v*(bx*math.sin(TAU*i/n)) for i in range(n)]
        def loft(R, mats, cap=True, c=None, vv=None):
            n = len(R[0]); i0 = len(G.v)
            for r in R: G.v += [tuple(p) for p in r]
            G.c += [s.c]*(n*len(R)); acc = 0.
            for j in range(len(R)-1):
                v0, v1 = (vv[j], vv[j+1]) if vv else (0, 0)
                for i in range(n): q = (i+1) % n; G.f.append((i0+j*n+i, i0+j*n+q, i0+(j+1)*n+q, i0+(j+1)*n+i)); G.m.append(mats[j] if isinstance(mats, (list, tuple)) else mats); G.uv += [(i/n, v0), ((i+1)/n, v0), ((i+1)/n, v1), (i/n, v1)]
            if cap: G.f.append(tuple(i0+(len(R)-1)*n+i for i in range(n))); G.m.append(mats[-1] if isinstance(mats, (list, tuple)) else mats); G.uv += [(0, 0)]*n; G.f.append(tuple(i0+i for i in range(n))[::-1]); G.m.append(mats[0] if isinstance(mats, (list, tuple)) else mats); G.uv += [(0, 0)]*n
        # 몸통: 골반 → 어깨 → 목
        prof = [(-.10,.150,.118,0),(-.04,.176,.135,0),(.03,.172,.128,0),(.05,.186,.142,2),(.14,.176,.136,2),(.24,.186,.142,2),(.34,.206,.150,2),(.42,.212,.142,2),(.475,.185,.118,2),(.500,.125,.092,2),(.512,.070,.068,3),(.575,.058,.060,3)]
        R = []; hx = V3(0, 1, 0)
        for (q, wy, wx, mt) in prof:
            t = clamp((q-.05)/.35); l = unit(hx*(1-t)+L*t); f = unit(np.cross(l, d)); R.append(ring(pel+d*q, wx, wy, f, l))
        loft(R, [0,0,0,2,2,2,2,2,2,2,3], vv=[0,0,0,0,.09,.19,.29,.37,.43,.46,.46,.46])
        # 다리와 장화
        for sg, ft in ((1, fl), (-1, fr)):
            ft = V3(ft[0], ft[1], ft[2] if len(ft) > 2 else 0.); H = pel+V3(0, sg*.095, -.06); an = ft+V3(0, 0, .105); kn, an = ik(H, an, .435, .425, V3(1, sg*(.12 if hip > .7 else .55), .1)); P = curve(H, kn, an, 11); rad = [.098,.100,.095,.088,.082,.080,.078,.076,.073,.074,.084]
            i0 = len(G.v); tube(G, P, rad, 12, 0, s.c)
            fy = sg*.18; ux, uy = V3(math.cos(fy), math.sin(fy), 0), V3(-math.sin(fy), math.cos(fy), 0); bs = an-V3(0, 0, .105); R = []
            for q, w, h0, z0 in ((-.105,.030,.05,.02),(-.09,.045,.10,.0),(-.03,.050,.125,.0),(.04,.050,.105,.0),(.10,.054,.075,.0),(.155,.050,.062,.0),(.185,.028,.042,.008)): R.append([bs+ux*q+uy*(w*math.copysign(abs(math.cos(TAU*i/12))**.7, math.cos(TAU*i/12)))+V3(0, 0, z0+h0*(.5+.5*math.copysign(abs(math.sin(TAU*i/12))**.7, math.sin(TAU*i/12)))) for i in range(12)])
            loft(R, 6); tube(G, [an+V3(0,0,-.02), an+V3(0,0,.09)], [.062,.066], 12, 6, s.c)
        # 팔과 장갑
        for sg, ht in ((1, hl), (-1, hr)):
            sh = nb+L*sg*.190-d*.060; ht = np.array(ht, float); wr = ht-unit(ht-sh)*.07; el, wr = ik(sh, wr, .295, .265, V3(-.55, sg*.55, -.75)); P = curve(sh, el, wr, 11); P = np.concatenate([[sh-L*sg*.075+d*.012, sh-L*sg*.035+d*.018, sh-L*sg*.004+d*.012], P[1:]]); tube(G, P, [.040,.066,.076,.075,.069,.063,.059,.060,.058,.052,.047,.044,.046], 12, 1, s.c); d2 = unit(wr-el); w = unit(np.cross(d2, V3(0, 0, 1)) if abs(d2[2]) < .95 else V3(0, 1, 0)); nn = np.cross(w, d2)
            loft([ring(wr+d2*q, a1, b1, w, nn, 10) for q, a1, b1 in ((-.045,.050,.046),(.0,.044,.036),(.045,.050,.030),(.085,.048,.027))], 5)
            for i in range(4): b0 = wr+d2*.080+w*(-.034+.0225*i); tube(G, [b0, b0+d2*.035-nn*.008, b0+d2*.055-nn*.035, b0+d2*.040-nn*.058], [.013,.013,.0125,.010], 6, 5, s.c)
            b0 = wr+d2*.03+w*.045; tube(G, [b0, b0+d2*.03+w*.02-nn*.015, b0+d2*.055+w*.012-nn*.035], [.015,.014,.011], 6, 5, s.c)
        # 머리, 안전모, 보안경
        hd = unit(d*.55+V3(0, 0, .45)); pit = look+lean*.45; cy, sy = math.cos(yaw+twist), math.sin(yaw+twist); f = V3(cy*math.cos(pit), sy*math.cos(pit), -math.sin(pit)); l = V3(-sy, cy, 0); u = np.cross(f, l); hc = pel+d*.565+hd*.098
        loft([[hc+u*q+f*(fx+ax*math.cos(TAU*i/14))+l*(bx*math.sin(TAU*i/14)) for i in range(14)] for q, ax, bx, fx in ((-.118,.030,.028,.035),(-.10,.062,.050,.020),(-.065,.084,.066,.010),(-.02,.094,.074,.004),(.03,.098,.077,0),(.08,.090,.070,-.004),(.115,.055,.045,-.006))], 3)
        tube(G, [hc+f*.090+u*.018, hc+f*.115-u*.022, hc+f*.092-u*.034], [.009,.014,.008], 6, 3, s.c)
        for sg in (1, -1): tube(G, [hc+l*sg*.074+u*.02-f*.005, hc+l*sg*.080-u*.03-f*.002], [.016,.010], 6, 3, s.c)
        loft([[hc+u*q+f*(a1*math.cos(b))+l*(b1*math.sin(b)) for b in np.linspace(-1.15, 1.15, 8)]+[hc+u*q+f*((a1-.012)*math.cos(b))+l*((b1-.012)*math.sin(b)) for b in np.linspace(1.15, -1.15, 8)] for q, a1, b1 in ((-.012,.108,.088),(.030,.111,.090))], 7)
        loft([[hc+u*q+f*(fx+ax*math.cos(TAU*i/18))+l*(bx*math.sin(TAU*i/18)) for i in range(18)] for q, ax, bx, fx in ((.040,.150,.120,.018),(.046,.152,.122,.018),(.052,.124,.103,0),(.085,.121,.100,0),(.120,.104,.088,0),(.148,.070,.060,0),(.162,.028,.026,0))], 4)
        tube(G, [hc+f*.118+u*.085, hc+f*.075+u*.140, hc+u*.166, hc-f*.075+u*.140, hc-f*.118+u*.085], .011, 6, 4, s.c)
        v = np.array(G.v)*k; v = np.stack([x+v[:,0]*ca-v[:,1]*sa, y+v[:,0]*sa+v[:,1]*ca, z+v[:,2]], 1).astype(np.float32); me = s.o.data
        if not s.ready: tmp = G.build('human', [s.h[q] for q in BODY]); s.o.data = tmp; me = tmp; me.polygons.foreach_set('use_smooth', [True]*len(me.polygons)); s.ready = True
        me.vertices.foreach_set('co', v.ravel()); me.update(); s.x = V3(x, y, z); s.a = a
    def show(s, v): s.o.hide_render = s.o.hide_viewport = not v

def walk(h, x, y, z, a, ph, step=.62, **kw):
    """걷기 한 주기: ph 0..1"""
    def foot(p):
        p %= 1.; return (step*(.5-p/.6) if p < .6 else step*(-.5+(p-.6)/.4), 0, 0 if p < .6 else .11*math.sin((p-.6)/.4*math.pi))
    A, B = foot(ph), foot(ph+.5); sw = math.sin(TAU*ph); d = dict(hip=.905+.018*math.cos(2*TAU*ph), lean=.10, twist=.10*sw, hl=(.05-.24*sw, .27, .82+.05*abs(sw)), hr=(.05+.24*sw, -.27, .82+.05*abs(sw)), fl=(A[0], .10, A[2]), fr=(B[0], -.10, B[2])); d.update(kw); h.pose(x, y, z, a, **d)

# ───── 입자와 먼지 ─────
class Puffs:
    """카메라를 향한 부드러운 먼지 판"""
    def __init__(s, mat, n): s.o = obj('puff', bpy.data.meshes.new('puff')); s.mat = mat; s.o.visible_shadow = False; s.o.visible_diffuse = False
    def set(s, L, cam):
        """L: (x,y,z,크기,진하기,무늬)"""
        me = s.o.data; me.clear_geometry(); v, uv, f, al, rn = [], [], [], [], []; c = np.array(cam)
        for (x, y, z, r, a, k) in sorted(L, key=lambda q: -np.linalg.norm(V3(*q[:3])-c)):
            p = V3(x, y, z); d = unit(c-p); u = unit(np.cross((0, 0, 1), d)); w = np.cross(d, u); i = len(v); v += [tuple(p-u*r-w*r), tuple(p+u*r-w*r), tuple(p+u*r+w*r), tuple(p-u*r+w*r)]; f.append((i, i+1, i+2, i+3)); uv += [(0,0),(1,0),(1,1),(0,1)]; al += [a]*4; rn += [k]*4
        if not v: return
        me.from_pydata(v, [], f); (me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')).data.foreach_set('uv', np.array(uv, np.float32).ravel())
        for nm, q in (('alpha', al), ('rnd', rn)): (me.attributes.get(nm) or me.attributes.new(nm, 'FLOAT', 'POINT')).data.foreach_set('value', np.array(q, np.float32))
        if not me.materials: me.materials.append(s.mat)
        me.update()
ICO = None
def rocks(L, mat, name='rocks', o=None):
    """돌·흙덩이 여러 개를 한 메시로. L: (x,y,z,크기,씨앗)"""
    global ICO
    if ICO is None:
        b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.); ICO = (np.array([v.co for v in b.verts]), np.array([[v.index for v in f.verts] for f in b.faces])); b.free()
    A, F = ICO; n = len(L); 
    if not n: 
        if o: o.data.clear_geometry()
        return o
    L = np.array(L, float); V = np.empty((n, len(A), 3)); VAR = []
    for k in range(12):
        r = np.random.default_rng(k); w = np.ones(len(A))
        for _ in range(5): q = r.normal(size=3); q /= np.linalg.norm(q); w += .17*np.clip(A@q, -.2, 1)*r.choice((-1, 1))
        q, _ = np.linalg.qr(r.normal(size=(3, 3))); VAR.append((A*w[:, None]*(1, r.uniform(.6, 1), r.uniform(.5, .9)))@q)
    for i in range(n): V[i] = VAR[int(L[i, 4]) % 12]*L[i, 3]+L[i, :3]
    f = (F[None]+np.arange(n)[:, None, None]*len(A)).reshape(-1, 3); me = o.data if o else bpy.data.meshes.new(name); me.clear_geometry(); me.vertices.add(n*len(A)); me.vertices.foreach_set('co', V.astype(np.float32).ravel()); me.loops.add(len(f)*3); me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, len(f)*3, 3, dtype=np.int32)); me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.zeros(len(f), bool))
    if not me.materials: me.materials.append(mat)
    return o or obj(name, me)
def grid(name, mat, x0, x1, y0, y1, res, fn, o=None):
    """높이장 지면. fn(X, Y) → Z"""
    nx, ny = int((x1-x0)/res)+1, int((y1-y0)/res)+1; X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)); Z = fn(X, Y); P = np.stack([X, Y, Z], -1).astype(np.float32)
    if o and len(o.data.vertices) == nx*ny: o.data.vertices.foreach_set('co', P.ravel()); o.data.update(); return o
    I = np.arange(nx*ny).reshape(ny, nx); f = np.stack([I[:-1,:-1], I[:-1,1:], I[1:,1:], I[1:,:-1]], -1).reshape(-1, 4); me = bpy.data.meshes.new(name); me.vertices.add(nx*ny); me.vertices.foreach_set('co', P.ravel()); me.loops.add(len(f)*4); me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, len(f)*4, 4, dtype=np.int32)); me.update(calc_edges=True); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.materials.append(mat); return obj(name, me)
def fbm(X, Y, f, o=5, seed=0, g=.5):
    """격자 노이즈 합"""
    r = np.random.default_rng(seed); T = r.random((256, 256)); z = np.zeros_like(X, float); a = 1.
    for k in range(o):
        x, y = X*f+17.3*k, Y*f+9.1*k; i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x-i, y-j; u = u*u*(3-2*u); v = v*v*(3-2*v); q = lambda a, b: T[a % 256, b % 256]; z += a*((q(i, j)*(1-u)+q(i+1, j)*u)*(1-v)+(q(i, j+1)*(1-u)+q(i+1, j+1)*u)*v-.5); f *= 2.03; a *= g
    return z
