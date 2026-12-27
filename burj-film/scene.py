"""부르즈 할리파 시공 타임랩스: 블렌더(bpy) 장면. 단위는 미터.
Film(t)를 부르면 t초의 상태(시공 단계, 해, 카메라)로 장면이 바뀐다."""
import bpy, math, random
import numpy as np
from mathutils import Vector
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from shapely import affinity

FPS, DUR = 24, 30.0
FRAMES = int(FPS * DUR)
TAU = math.tau
clamp = lambda x, a=0., b=1.: max(a, min(b, x))
lerp = lambda a, b, t: a + (b - a) * t
def smooth(a, b, x): t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)
def keys(k, t):
    """단조 보간(모서리 없는 카메라/시간 곡선): Catmull-Rom"""
    if t <= k[0][0]: return k[0][1]
    if t >= k[-1][0]: return k[-1][1]
    i = max(j for j in range(len(k)) if k[j][0] <= t); i = min(i, len(k) - 2)
    t0, p0 = k[i]; t1, p1 = k[i + 1]; h = t1 - t0; u = (t - t0) / h
    def tan(j):
        if j <= 0 or j >= len(k) - 1: return np.zeros_like(np.asarray(p0, float))
        a, b, c = k[j-1], k[j], k[j+1]
        d1 = (np.asarray(b[1], float) - a[1]) / (b[0] - a[0]); d2 = (np.asarray(c[1], float) - b[1]) / (c[0] - b[0])
        return np.where(d1 * d2 > 0, 2 * d1 * d2 / np.where(np.abs(d1 + d2) < 1e-9, 1, d1 + d2), 0)
    a, b = np.asarray(p0, float), np.asarray(p1, float)
    r = (2*u**3-3*u**2+1)*a + (u**3-2*u**2+u)*h*tan(i) + (3*u**2-2*u**3)*b + (u**3-u**2)*h*tan(i+1)
    return r if r.shape else float(r)

# ───── 시공 진행표 ─────
FH, NF = 3.66, 160                       # 층고, 콘크리트 골조 층수(약 586m)
T_PIT, T_PILE, T_RAFT, T_UP, T_TOP, T_SPIRE, T_SKIN = 0., 2.7, 4.3, 5.8, 20.2, 23.4, 24.0
def floors(t): return keys([(T_UP, 0), (8, 14), (11, 48), (14.5, 92), (18, 137), (T_TOP, NF)], t) if t > T_UP else 0.
def skin(t): return keys([(8.4, 0), (11, 16), (14.5, 58), (18, 104), (21, 138), (T_SKIN, NF)], t) if t > 8.4 else 0.
def height(t): return floors(t) * FH if t < T_TOP else lerp(NF * FH, 828, smooth(T_TOP, T_SPIRE, t))
# 하루 주기: 정수 = 자정, .5 = 정오. 마지막은 노을에서 멈췄다가 밤으로
DAY = [(0, .315), (2.6, .69), (3.6, 1.0), (4.6, 1.30), (7.4, 1.72), (8.5, 2.02), (9.6, 2.29), (12.4, 2.71), (13.5, 3.0), (14.6, 3.29), (17.2, 3.70), (18.2, 3.98), (19.2, 4.27), (22.6, 4.60), (24.6, 4.695), (26.2, 4.748), (27.6, 4.80), (30, 4.86)]
def sun(t):
    d = keys(DAY, t) % 1.; a = (d - .25) * TAU
    return math.sin(a) * .80, d          # 고도(라디안에 가까운 값), 하루의 시각

# ───── 평면: Y자 세 날개가 나선 순서로 물러난다 ─────
def setback(n):                           # n번째(0..26) 셋백이 끝나는 층
    return int(round(lerp(20, NF, (n + 1) / 27)))
def wing_r(w, fl):
    k = sum(1 for n in range(27) if n % 3 == w and fl >= setback(n))
    return [71, 65, 58.5, 52, 45.5, 39, 32.5, 26, 19.5, 0][k]
def outline(rs, off=0.):
    core = Polygon([(17 * math.cos(math.radians(30 + 60*i)), 17 * math.sin(math.radians(30 + 60*i))) for i in range(6)])
    ps = [core]
    for w, r in enumerate(rs):
        if r <= 0: continue
        nose = unary_union([box(0, -6.6, r - 6.6, 6.6), Point(r - 6.6, 0).buffer(6.6, 10)])
        body = box(0, -11.2, max(8, r - 9), 11.2).buffer(-3).buffer(3, 5)
        ps += [affinity.rotate(p, 120 * w + 90, origin=(0, 0)) for p in (nose, body)]
    p = unary_union(ps).buffer(off, 6).simplify(.12)
    return [(x, y) for x, y in p.exterior.coords[:-1]]

# ───── 메시 도우미 ─────
class Mesh:
    def __init__(s): s.v, s.f, s.uv, s.m, s.c = [], [], [], [], []
    def face(s, pts, uv=None, m=0, c=0.):
        i = len(s.v); s.v += pts; s.f.append(tuple(range(i, i + len(pts)))); s.uv += uv or [(0, 0)] * len(pts); s.m.append(m); s.c += [c] * len(pts)
    def box(s, x0, y0, z0, x1, y1, z1, m=0, c=0., rot=0., at=(0, 0, 0)):
        cr, sr = math.cos(rot), math.sin(rot)
        P = lambda x, y, z: (at[0] + x*cr - y*sr, at[1] + x*sr + y*cr, at[2] + z)
        a = [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]; w = [x1-x0, y1-y0, x1-x0, y1-y0]
        for i in range(4):
            p, q = a[i], a[(i+1) % 4]; s.face([P(*p,z0), P(*q,z0), P(*q,z1), P(*p,z1)], [(0,z0),(w[i],z0),(w[i],z1),(0,z1)], m, c)
        s.face([P(*p, z1) for p in a], None, m, c); s.face([P(*p, z0) for p in a[::-1]], None, m, c)
    def beam(s, a, b, r, m=0, c=0.):
        a, b = Vector(a), Vector(b); d = (b - a).normalized(); u = d.cross(Vector((0, 0, 1)) if abs(d.z) < .95 else Vector((1, 0, 0))).normalized() * r; v = d.cross(u).normalized() * r
        q = [u+v, u-v, -u-v, v-u]
        for i in range(4): s.face([tuple(a+q[i]), tuple(b+q[i]), tuple(b+q[(i+1)%4]), tuple(a+q[(i+1)%4])], None, m, c)
    def wall(s, pts, z0, z1, m=0, c=0., closed=True):
        n, u = len(pts), 0.
        for i in range(n if closed else n - 1):
            p, q = pts[i], pts[(i+1) % n]; l = math.dist(p, q); s.face([(*p,z0),(*q,z0),(*q,z1),(*p,z1)], [(u,z0),(u+l,z0),(u+l,z1),(u,z1)], m, c); u += l
    def cap(s, pts, z, m=0, c=0.): s.face([(*p, z) for p in pts], [p for p in pts], m, c)
    def prism(s, pts, z0, z1, m=0, c=0.): s.wall(pts, z0, z1, m, c); s.cap(pts, z1, m, c); s.cap(pts[::-1], z0, m, c)
    def cyl(s, x, y, r0, z0, z1, m=0, c=0., n=10, r1=None):
        r1 = r0 if r1 is None else r1; A = [(math.cos(TAU*i/n), math.sin(TAU*i/n)) for i in range(n)]
        for i in range(n):
            p, q = A[i], A[(i+1) % n]; w = TAU*r0/n; s.face([(x+p[0]*r0,y+p[1]*r0,z0),(x+q[0]*r0,y+q[1]*r0,z0),(x+q[0]*r1,y+q[1]*r1,z1),(x+p[0]*r1,y+p[1]*r1,z1)], [(i*w,z0),(i*w+w,z0),(i*w+w,z1),(i*w,z1)], m, c)
        s.face([(x+p[0]*r1, y+p[1]*r1, z1) for p in A], None, m, c)
    def lattice(s, a, b, w, step, r, m=0):
        """트러스: a→b 방향, 폭 w"""
        a, b = Vector(a), Vector(b); L = (b-a).length; d = (b-a)/L; u = d.cross(Vector((0,0,1)) if abs(d.z) < .95 else Vector((1,0,0))).normalized()*w/2; v = d.cross(u).normalized()*w/2
        q = [u+v, u-v, -u-v, v-u]; n = max(1, int(L/step))
        for c in q: s.beam(a+c, b+c, r, m)
        for i in range(n):
            p0, p1 = a+d*L*i/n, a+d*L*(i+1)/n
            for k in range(4): s.beam(p0+q[(k+i)%4 if k%2 else k], p1+q[(k+1)%4], r*.6, m)
    def build(s, name, mats):
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in s.v], [], s.f)
        uv = me.uv_layers.new(name='UVMap'); uv.data.foreach_set('uv', np.array(s.uv, np.float32).ravel())
        at = me.attributes.new('rnd', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.array(s.c, np.float32))
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set('material_index', np.array(s.m, np.int32)); me.update(); return me
def obj(name, me, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, me); o.location = loc; bpy.context.scene.collection.objects.link(o); return o

# ───── 재질 ─────  모든 재질은 같은 대기 안개(거리 기반)를 거친다
class Mats:
    def __init__(s):
        s.ctl = {}                         # 이름 → 프레임마다 바꾸는 Value 노드들
        g = bpy.data.node_groups.new('Haze', 'ShaderNodeTree')
        g.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
        N, L = g.nodes, g.links; i, o = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
        lp, cd, ge = N.new('ShaderNodeLightPath'), N.new('ShaderNodeCameraData'), N.new('ShaderNodeNewGeometry')
        dens = N.new('ShaderNodeValue'); s.dens = dens.outputs[0]; s.dens.default_value = 1/6500
        sep = N.new('ShaderNodeSeparateXYZ'); L.new(ge.outputs['Position'], sep.inputs[0])
        def M(op, a, b=None, clampit=False):
            n = N.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clampit
            for k, x in enumerate((a, b)):
                if x is None: continue
                if isinstance(x, (int, float)): n.inputs[k].default_value = x
                else: L.new(x, n.inputs[k])
            return n.outputs[0]
        hz = M('POWER', 2.718, M('MULTIPLY', sep.outputs[2], -1/420))                # 위로 갈수록 옅다
        f = M('SUBTRACT', 1, M('POWER', 2.718, M('MULTIPLY', M('MULTIPLY', lp.outputs['Ray Length'], s.dens), M('MULTIPLY', M('ADD', hz, .22), -1))))
        f = M('MULTIPLY', f, M('MAXIMUM', lp.outputs['Is Camera Ray'], lp.outputs['Is Glossy Ray']), True)
        em = N.new('ShaderNodeEmission'); s.hazecol = em.inputs['Color']; s.hazestr = em.inputs['Strength']
        mx = N.new('ShaderNodeMixShader'); L.new(f, mx.inputs[0]); L.new(i.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs[0]); s.haze = g
    def new(s, name, col=(.5,.5,.5), rough=.6, metal=0., emit=None, estr=0., fn=None, spec=.5):
        m = bpy.data.materials.new(name); m.use_nodes = True; m.cycles.emission_sampling = 'NONE'; T = m.node_tree; N, L = T.nodes, T.links
        b = N['Principled BSDF']; out = N['Material Output']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; b.inputs['Specular IOR Level'].default_value = spec
        if emit: b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
        h = N.new('ShaderNodeGroup'); h.node_tree = s.haze; L.new(b.outputs[0], h.inputs[0]); L.new(h.outputs[0], out.inputs['Surface'])
        if fn: fn(NT(s, T), b)
        return m
class NT:
    """짧게 쓰는 셰이더 수식"""
    def __init__(s, M, T): s.M, s.N, s.L = M, T.nodes, T.links
    def put(s, x, sock):
        if isinstance(x, (int, float)): sock.default_value = x
        elif isinstance(x, tuple): sock.default_value = (*x, 1) if len(sock.default_value) == 4 and len(x) == 3 else x
        else: s.L.new(x, sock)
    def m(s, op, a, b=0., c=0.):
        n = s.N.new('ShaderNodeMath'); n.operation = op
        for k, x in enumerate((a, b, c)): s.put(x, n.inputs[k])
        return n.outputs[0]
    def mix(s, f, a, b):
        n = s.N.new('ShaderNodeMix'); n.data_type = 'RGBA'; s.put(f, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7]); return n.outputs[2]
    def val(s, name, v=0.):
        n = s.N.new('ShaderNodeValue'); n.outputs[0].default_value = v; s.M.ctl.setdefault(name, []).append(n.outputs[0]); return n.outputs[0]
    def pos(s):
        n = s.N.new('ShaderNodeSeparateXYZ'); s.L.new(s.N.new('ShaderNodeNewGeometry').outputs['Position'], n.inputs[0]); return n.outputs
    def nrm(s):
        n = s.N.new('ShaderNodeSeparateXYZ'); s.L.new(s.N.new('ShaderNodeNewGeometry').outputs['Normal'], n.inputs[0]); return n.outputs
    def uv(s):
        n = s.N.new('ShaderNodeSeparateXYZ'); s.L.new(s.N.new('ShaderNodeUVMap').outputs[0], n.inputs[0]); return n.outputs
    def vec(s, x, y, z=0.):
        n = s.N.new('ShaderNodeCombineXYZ'); [s.put(q, n.inputs[i]) for i, q in enumerate((x, y, z))]; return n.outputs[0]
    def white(s, x, y, z=0.): n = s.N.new('ShaderNodeTexWhiteNoise'); s.L.new(s.vec(x, y, z), n.inputs['Vector']); return n.outputs['Value']
    def noise(s, v, scale, det=4., rough=.55): n = s.N.new('ShaderNodeTexNoise'); s.L.new(v, n.inputs['Vector']); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = det; n.inputs['Roughness'].default_value = rough; return n.outputs[0]
    def attr(s): n = s.N.new('ShaderNodeAttribute'); n.attribute_name = 'rnd'; return n.outputs['Fac']
    def step(s, a, b): return s.m('GREATER_THAN', a, b)
    def band(s, x, per, w): return s.m('LESS_THAN', s.m('FRACT', s.m('DIVIDE', x, per)), w)          # 주기 per마다 비율 w의 띠

def materials(M):
    m = {}
    def glass(n, b, louver=False):
        u, z = n.uv()[0], n.pos()[2]; cell = n.white(n.m('FLOOR', n.m('DIVIDE', u, 1.45)), n.m('FLOOR', n.m('DIVIDE', z, FH)))
        fin = n.band(u, 1.45, .17); sp = n.band(z, FH, .24); fr = n.m('MAXIMUM', fin, sp)
        base = n.mix(cell, (.16,.23,.30), (.27,.35,.42)) if not louver else (.10,.11,.12)
        n.put(n.mix(fr, base, (.62,.65,.68) if not louver else (.30,.31,.32)), b.inputs['Base Color']); n.put(n.m('ADD', .10 if not louver else .4, n.m('MULTIPLY', fr, .22)), b.inputs['Roughness']); b.inputs['Metallic'].default_value = .88
        if not louver:                                        # 밤에 켜지는 창 + 완공 후 외벽 조명 연출
            lit = n.m('MULTIPLY', n.step(n.val('lit', .0), n.white(n.m('FLOOR', n.m('DIVIDE', u, 4.35)), n.m('FLOOR', n.m('DIVIDE', z, FH)), 3.)), n.m('SUBTRACT', 1, fr))
            wave = n.m('POWER', n.m('ADD', .5, n.m('MULTIPLY', .5, n.m('SINE', n.m('ADD', n.m('MULTIPLY', z, .021), n.val('wave'))))), 3.)
            show = n.m('MULTIPLY', n.m('MULTIPLY', n.val('show'), fin), n.m('ADD', .35, n.m('MULTIPLY', wave, 2.4)))
            tw = n.m('MULTIPLY', n.val('show'), n.m('MULTIPLY', n.step(n.white(n.m('FLOOR', n.m('DIVIDE', u, 2.9)), n.m('FLOOR', n.m('DIVIDE', z, FH*1.5)), n.val('tick')), .985), 5.))
            n.put(n.mix(n.m('MINIMUM', n.m('ADD', show, tw), 1.), (1.,.56,.22), (.62,.80,1.)), b.inputs['Emission Color'])
            n.put(n.m('ADD', n.m('MULTIPLY', n.m('MULTIPLY', lit, n.m('MULTIPLY', n.m('ADD', .12, cell), .30)), n.val('night')), n.m('ADD', show, tw)), b.inputs['Emission Strength'])
    m['glass'] = M.new('glass', fn=glass); m['louver'] = M.new('louver', fn=lambda n, b: glass(n, b, True))
    def concrete(n, b):
        p = n.pos(); v = n.vec(p[0], p[1], p[2]); n.put(n.mix(n.noise(v, .35), (.30,.285,.26), (.50,.475,.43)), b.inputs['Base Color'])
        # 작업등: 공사 중인 층을 따라 켜진 따뜻한 불빛
        lamp = n.step(n.white(n.m('FLOOR', n.m('DIVIDE', p[0], 4.)), n.m('FLOOR', n.m('DIVIDE', p[1], 4.)), n.m('FLOOR', n.m('DIVIDE', p[2], FH))), .87)
        b.inputs['Emission Color'].default_value = (1., .66, .32, 1); n.put(n.m('MULTIPLY', n.m('ADD', .012, n.m('MULTIPLY', lamp, .24)), n.val('night')), b.inputs['Emission Strength'])
    m['conc'] = M.new('conc', rough=.85, fn=concrete)
    m['raft'] = M.new('raft', (.42,.40,.37), .85); m['rebar'] = M.new('rebar', (.30,.12,.05), .7, .5)
    def screen(n, b):
        u, z = n.uv()[:2]; fr = n.m('MAXIMUM', n.band(u, 3.6, .07), n.band(n.pos()[2], 3.66, .08)); n.put(n.mix(fr, n.mix(n.white(n.m('FLOOR', n.m('DIVIDE', u, 3.6)), 1.), (.80,.36,.02), (.92,.50,.05)), (.12,.11,.10)), b.inputs['Base Color'])
        b.inputs['Emission Color'].default_value = (1., .55, .15, 1); n.put(n.m('MULTIPLY', n.val('night'), .16), b.inputs['Emission Strength'])
    m['screen'] = M.new('screen', rough=.6, fn=screen)
    m['steel'] = M.new('steel', (.60,.63,.66), .24, .95); m['yellow'] = M.new('yellow', (.85,.48,.03), .45); m['red'] = M.new('red', (.62,.05,.03), .5); m['white'] = M.new('white', (.75,.75,.73), .5); m['dark'] = M.new('dark', (.03,.03,.035), .7)
    m['blue'] = M.new('blue', (.05,.16,.40), .5)
    m['lamp'] = M.new('lamp', (1,1,1), emit=(1.,.86,.65), fn=lambda n, b: n.put(n.m('MULTIPLY', n.val('night'), 7.), b.inputs['Emission Strength']))
    m['beacon'] = M.new('beacon', (.5,.02,.02), emit=(1.,.05,.03), fn=lambda n, b: n.put(n.val('beacon'), b.inputs['Emission Strength']))
    def spire(n, b):
        z = n.pos()[2]; fr = n.band(n.uv()[0], 1.3, .3); n.put(n.mix(fr, (.42,.46,.50), (.72,.74,.76)), b.inputs['Base Color']); n.put(n.m('MULTIPLY', n.val('show'), n.m('ADD', .25, n.m('MULTIPLY', fr, .9))), b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value = (.85,.92,1.,1)
    m['spire'] = M.new('spire', rough=.22, metal=.95, fn=spire)
    def ground(n, b):
        p = n.pos(); v = n.vec(p[0], p[1]); d = n.m('SQRT', n.m('ADD', n.m('MULTIPLY', p[0], p[0]), n.m('MULTIPLY', p[1], p[1])))
        sand = n.mix(n.noise(v, .004, 6.), (.25,.150,.078), (.42,.275,.155)); tr = n.noise(v, .06, 5., .65)
        site = n.mix(n.m('MULTIPLY', n.m('SUBTRACT', 1, n.m('MINIMUM', n.m('DIVIDE', d, 420), 1)), n.m('MULTIPLY', tr, 1.3)), sand, (.135,.082,.045))
        blk = n.white(n.m('FLOOR', n.m('DIVIDE', p[0], 155.)), n.m('FLOOR', n.m('DIVIDE', p[1], 128.))); urb = n.m('MULTIPLY', n.step(d, 560.), n.m('LESS_THAN', d, 6500.)); site = n.mix(n.m('MULTIPLY', urb, n.step(blk, .45)), site, n.mix(n.step(blk, .72), (.20,.17,.14), (.075,.105,.040)))
        n.put(site, b.inputs['Base Color']); bm = n.N.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = .5; bm.inputs['Distance'].default_value = 2.5; n.L.new(tr, bm.inputs['Height']); n.L.new(bm.outputs[0], b.inputs['Normal'])
        # 지층: 구덩이 벽
        cut = n.m('MULTIPLY', n.step(-.6, p[2]), 1.); n.put(n.mix(n.m('MULTIPLY', cut, .8), site, n.mix(n.noise(n.vec(0., 0., p[2]), .7), (.20,.115,.06), (.42,.29,.18))), b.inputs['Base Color'])
    m['ground'] = M.new('ground', rough=.95, spec=.15, fn=ground)
    m['sea'] = M.new('sea', (.015,.06,.075), .16); 
    def lake(n, b):
        p = n.pos(); bm = n.N.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = .10; bm.inputs['Distance'].default_value = .6; n.L.new(n.noise(n.vec(p[0], p[1], n.val('time')), .16, 3.), bm.inputs['Height']); n.L.new(bm.outputs[0], b.inputs['Normal'])
    m['lake'] = M.new('lake', (.01,.07,.085), .06, fn=lake)
    m['green'] = M.new('green', (.05,.10,.03), .9); m['pave'] = M.new('pave', (.42,.37,.30), .7)
    def road(n, b):
        u, v = n.uv()[:2]; w = n.m('ABSOLUTE', u)                 # u: -1..1 폭, v: 길이(m)
        ln = n.m('FLOOR', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)); far = n.step(u, 0.)
        flow = n.m('MULTIPLY', n.m('SUBTRACT', n.m('MULTIPLY', far, 2.), 1.), n.val('traffic'))
        car = n.step(n.white(n.m('FLOOR', n.m('DIVIDE', n.m('ADD', v, flow), 26.)), ln, 5.), .52); mid = n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)), .5)), .2)
        n.put(n.mix(n.m('MULTIPLY', n.m('MULTIPLY', n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)), .0)), .05), n.band(v, 12., .4)), .8), (.055,.053,.052), (.6,.6,.58)), b.inputs['Base Color'])
        n.put(n.mix(far, (1.,.10,.04), (1.,.86,.62)), b.inputs['Emission Color']); n.put(n.m('MULTIPLY', n.val('night'), n.m('ADD', .05, n.m('MULTIPLY', n.m('MULTIPLY', car, mid), 1.7))), b.inputs['Emission Strength'])
    m['road'] = M.new('road', rough=.8, fn=road)
    def city(n, b):
        p, q = n.pos(), n.nrm(); r = n.attr(); u = n.m('SUBTRACT', n.m('MULTIPLY', p[0], q[1]), n.m('MULTIPLY', p[1], q[0])); side = n.m('LESS_THAN', q[2], .5)
        win = n.m('MULTIPLY', n.m('MULTIPLY', n.m('SUBTRACT', 1, n.band(u, 3.4, .30)), n.m('SUBTRACT', 1, n.band(p[2], 3.7, .36))), side)
        wall = n.mix(n.m('FRACT', n.m('MULTIPLY', r, 7.)), n.mix(r, (.50,.36,.22), (.62,.56,.47)), n.mix(r, (.24,.27,.31), (.46,.40,.33))); n.put(n.mix(win, wall, n.mix(r, (.09,.12,.15), (.16,.23,.29))), b.inputs['Base Color']); n.put(n.m('SUBTRACT', .75, n.m('MULTIPLY', win, .6)), b.inputs['Roughness']); n.put(n.m('MULTIPLY', win, .6), b.inputs['Metallic'])
        c = n.white(n.m('FLOOR', n.m('DIVIDE', u, 3.4)), n.m('FLOOR', n.m('DIVIDE', p[2], 3.7)), r); n.put(n.mix(n.m('FRACT', n.m('MULTIPLY', c, 13.)), (1.,.50,.17), (1.,.80,.52)), b.inputs['Emission Color'])
        n.put(n.m('MULTIPLY', n.m('MULTIPLY', n.m('MULTIPLY', win, n.step(c, .74)), .30), n.val('night')), b.inputs['Emission Strength'])
    m['city'] = M.new('city', fn=city)
    for i, c in enumerate([(1.,.50,.10), (1.,.09,.07), (.18,.45,1.), (1.,.74,.38)]): m[f'fire{i}'] = M.new(f'fire{i}', (0,0,0), emit=c, estr=1.9)
    return m

# ───── 하늘 ─────
class Sky:
    def __init__(s):
        w = bpy.data.worlds.new('Sky'); bpy.context.scene.world = w; w.use_nodes = True; w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 256
        class D: ctl = {}
        n = NT(D, w.node_tree); s.ctl = D.ctl; D.ctl.clear(); N, L = n.N, n.L; bg = N['Background']
        s.tex = N.new('ShaderNodeTexSky'); s.tex.sky_type = 'MULTIPLE_SCATTERING'; s.tex.sun_disc = False; s.tex.aerosol_density = 1.6
        c = N.new('ShaderNodeTexCoord').outputs['Generated']; sp = N.new('ShaderNodeSeparateXYZ'); L.new(c, sp.inputs[0]); x, y, z = sp.outputs
        zc = n.m('MAXIMUM', z, .03); px, py = n.m('DIVIDE', x, zc), n.m('DIVIDE', y, zc); T = n.val('cloud')
        cl = n.noise(n.vec(n.m('ADD', px, T), n.m('ADD', py, n.m('MULTIPLY', T, .4)), n.m('MULTIPLY', T, .13)), .85, 7., .58)
        cov = n.m('MULTIPLY', n.m('MULTIPLY', n.m('MINIMUM', n.m('MAXIMUM', n.m('MULTIPLY', n.m('SUBTRACT', cl, .52), 4.6), 0.), 1.), n.m('MINIMUM', n.m('MULTIPLY', n.m('MAXIMUM', z, 0.), 5.), 1.)), .85)
        s.ccol = N.new('ShaderNodeRGB').outputs[0]; s.ncol = N.new('ShaderNodeRGB').outputs[0]; s.hcol = N.new('ShaderNodeRGB').outputs[0]
        def scale(col, k): v = N.new('ShaderNodeVectorMath'); v.operation = 'SCALE'; L.new(col, v.inputs[0]); n.put(k, v.inputs['Scale']); return v.outputs[0]
        def add(a, b): v = N.new('ShaderNodeVectorMath'); L.new(a, v.inputs[0]); L.new(b, v.inputs[1]); return v.outputs[0]
        day = scale(s.tex.outputs[0], n.val('skyk', .1)); hor = n.m('POWER', n.m('SUBTRACT', 1, n.m('MINIMUM', n.m('ABSOLUTE', z), 1.)), 7.)
        vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 170.; L.new(c, vo.inputs['Vector']); star = n.m('MULTIPLY', n.m('LESS_THAN', vo.outputs['Distance'], .065), n.m('MULTIPLY', n.val('stars'), n.m('POWER', n.white(vo.outputs['Color'], 1.), 5.)))
        ns = N.new('ShaderNodeCombineXYZ'); [L.new(star, ns.inputs[i]) for i in range(3)]
        tot = add(add(day, s.ncol), add(scale(s.hcol, hor), ns.outputs[0])); s.fog = N.new('ShaderNodeRGB').outputs[0]
        fg = n.m('POWER', n.m('SUBTRACT', 1, n.m('MINIMUM', n.m('MAXIMUM', z, 0.), 1.)), 16.); L.new(n.mix(fg, n.mix(cov, tot, s.ccol), s.fog), bg.inputs['Color'])   # 지평선은 안개색과 이어진다
        ld = bpy.data.lights.new('Sun', 'SUN'); ld.angle = .02; s.sun = obj('Sun', ld)
    def set(s, t):
        el, d = sun(t); az = math.radians(215) + (d - .5) * 2.5 ; s.el = el
        s.tex.sun_elevation = max(el, -.10); s.tex.sun_rotation = -az + math.pi/2
        day = smooth(-.10, .22, el); s.night = 1 - smooth(-.10, .10, el); gold = smooth(-.12, .04, el) * (1 - smooth(.10, .50, el))
        dv = Vector((math.cos(az)*math.cos(el), math.sin(az)*math.cos(el), math.sin(el))) if el > -.05 else Vector((math.cos(az+2), math.sin(az+2), 1.1)).normalized()
        s.sun.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler(); e = s.sun.data
        warm = smooth(.0, .55, el); k = smooth(-.03, .12, el)
        e.energy = 6.2*k*lerp(.75, 1, warm) + .07*(1-k); e.color = tuple(lerp(a, b, warm) for a, b in zip((1.,.42,.16), (1.,.93,.82))) if k > .02 else (.55,.68,1.)
        for o in s.ctl['skyk']: o.default_value = .062*lerp(1.7, 1, warm)*smooth(-.16, .0, el)
        s.ctl['stars'][0].default_value = 1.1*s.night; s.ctl['cloud'][0].default_value = t*.16
        s.ccol.default_value = (*[lerp(lerp(a, b, day), g, gold*.8) for a, b, g in zip((.016,.018,.030), (.92,.93,.96), (.95,.47,.24))], 1)
        s.ncol.default_value = (.0035*s.night+.0005, .0065*s.night+.0008, .017*s.night+.001, 1); s.hcol.default_value = (.060*s.night + .10*gold, .034*s.night + .035*gold, .022*s.night, 1)
        s.haze = tuple(lerp(lerp(a, b, day), g, gold*.75) for a, b, g in zip((.020,.016,.024), (.40,.50,.62), (.80,.36,.17))); s.fog.default_value = (*s.haze, 1)

# ───── 장면 ─────
CR = [math.radians(a) for a in (30, 150, 270)]            # 날개 사이 방향(크레인 자리)
class Film:
    def __init__(s, lite=False):
        random.seed(4); bpy.ops.wm.read_factory_settings(use_empty=True); s.sc = bpy.context.scene
        s.M = Mats(); s.m = m = materials(s.M); s.sky = Sky()
        s.cam = obj('Cam', bpy.data.cameras.new('Cam')); s.sc.camera = s.cam; s.cam.data.clip_end = 60000; s.cam.data.clip_start = 1
        s.tower(); s.site(); s.cranes(); s.city(); s.fire()
        s.flood = []
        for i in range(3):
            l = bpy.data.lights.new('Flood', 'POINT'); l.color = (1.,.80,.55); l.shadow_soft_size = 6; s.flood.append(obj('Flood', l))
        s.up = []
        for a in (0, 120, 240):
            l = bpy.data.lights.new('Up', 'SPOT'); l.color = (1.,.80,.58); l.spot_size = .75; l.spot_blend = 1; l.shadow_soft_size = 5; o = obj('Up', l); r = math.radians(a+30); o.location = (150*math.cos(r), 150*math.sin(r), 4)
            o.rotation_euler = (Vector((0, 0, 330)) - o.location).to_track_quat('-Z', 'Y').to_euler(); s.up.append(o)
    # 타워: 셋백 단계별 메시를 층마다 재사용
    def tower(s):
        m = s.m; cs, cg, cl = {}, {}, {}; s.st, s.gl, s.co = [], [], []; s.rs = []
        for f in range(NF):
            rs = tuple(wing_r(w, f) for w in range(3)); s.rs.append(rs)
            if rs not in cs:
                o, i2 = outline(rs), outline(rs, -1.6); a = Mesh(); a.prism(outline(rs, .15), 0, .42); per = 0.
                for i in range(len(i2)):                          # 외곽 기둥
                    p, q = i2[i], i2[(i+1) % len(i2)]; l = math.dist(p, q); k = -per % 6.5
                    while k < l: x, y = lerp(p[0], q[0], k/l), lerp(p[1], q[1], k/l); a.box(x-.45, y-.45, .42, x+.45, y+.45, FH); k += 6.5
                    per += l
                c = Mesh()
                for w, r in enumerate(rs):                         # 날개 복도 벽과 직교 벽
                    if r < 12: continue
                    an = math.radians(120*w+90)
                    for y in (-1.9, 1.9): c.box(8, y-.3, 0, r-8, y+.3, FH, rot=an)
                    for x in range(18, int(r)-8, 9): c.box(x-.25, -10 if x < r-12 else -6, 0, x+.25, 10 if x < r-12 else 6, FH, rot=an)
                hx = [(9.5*math.cos(TAU*i/6), 9.5*math.sin(TAU*i/6)) for i in range(6)]; c.prism(hx, 0, FH)
                g = Mesh(); g.wall(o, 0, FH); g.cap(o, FH, 1)
                sc = Mesh(); sc.wall(outline(rs, 1.3), 0, FH); cs[rs] = (a.build('slab', [m['conc']]), c.build('core', [m['conc']]), sc.build('screen', [m['screen']])); cg[rs] = g.build('glass', [m['glass'], m['louver']]); cl[rs] = g.build('louver', [m['louver'], m['louver']])
            z = f * FH; s.st.append(obj('slab', cs[rs][0], (0, 0, z))); s.co.append(obj('core', cs[rs][1], (0, 0, z)))
            s.gl.append(obj('glass', (cl if any(k <= f < k+2 for k in (18, 41, 74, 110, 137)) or f >= 157 else cg)[rs], (0, 0, z)))
        s.scr = [obj('screen', cs[s.rs[0]][2]) for _ in range(3)]; s.scrm = [cs[r][2] for r in s.rs]
        s.sp = []                                                # 첨탑: 안에서 밀어 올리는 단
        for i, (z0, z1, r) in enumerate([(585, 628, 11.5), (612, 662, 8.8), (650, 704, 6.4), (694, 748, 4.4), (738, 790, 2.7), (780, 828, 1.25)]):
            a = Mesh(); h = z1 - z0
            if i < 3:
                for k in range(3): an = TAU*k/3 + math.pi/2; a.cyl(r*.42*math.cos(an), r*.42*math.sin(an), r*.62, 0, h - k*7, n=14)
            a.cyl(0, 0, r*(.72 if i < 3 else 1), 0, h, n=16, r1=r*(.62 if i < 5 else .25)); s.sp.append((obj('spire', a.build('spire', [s.m['spire']])), z0, z1))
        a = Mesh(); a.cyl(0, 0, 1.5, 0, 2.4, n=8); s.tip = obj('tip', a.build('tip', [m['beacon']]))
        # 외부 승강기 마스트
        s.hoist = []
        for k in (0, 1):
            a = Mesh(); a.lattice((0,0,0), (0,0,FH), 2.2, FH, .16); me = a.build('mast', [m['yellow']]); an = CR[k] + .02
            s.hoist.append(([obj('mast', me, (21.5*math.cos(an), 21.5*math.sin(an), f*FH)) for f in range(NF)], an))
        a = Mesh(); a.box(-1.6, -3, 0, 1.6, 3, 4.5); cab = a.build('cab', [m['red']]); s.cab = [obj('cab', cab) for _ in range(4)]
    def cranes(s):
        m = s.m; mm = [m['yellow'], m['white'], m['dark'], m['lamp'], m['beacon'], m['red']]
        a = Mesh(); a.lattice((0,0,-46), (0,0,0), 3.0, 3.6, .26, 5); mast = a.build('cmast', mm)
        b = Mesh(); b.box(-10, -2, 0, 4, 2, 1.4, 0); b.box(-11, -2.6, -1.5, -7, 2.6, 3.2, 2); b.box(1, 2, .4, 4.4, 4.4, 3.6, 1); b.lattice((-3,0,1), (-6,0,13), 1.8, 4, .2, 0); b.beam((2,0,1), (-6,0,13), .2, 0); b.cyl(-6, 0, .7, 13, 14.4, 4); b.box(0, -2.4, 1.6, 2, -1.6, 2.4, 3); body = b.build('cbody', mm)
        j = Mesh(); j.lattice((0,0,0), (54,0,0), 2.1, 3.2, .20, 0); j.box(20, -1.2, -1.1, 22, 1.2, 1.1, 5); j.box(38, -1.2, -1.1, 40, 1.2, 1.1, 5); j.cyl(54, 0, .7, 0, 1.4, 4); j.beam((10,0,-1.4), (11.5,0,-1.4), .7, 3); j.beam((32,0,-1.4), (33.5,0,-1.4), .7, 3); jib = j.build('cjib', mm)
        c = Mesh(); c.box(-.12, -.12, -1, .12, .12, 0, 2); cab = c.build('cable', mm); l = Mesh(); l.box(-3.4, -1.1, -1.8, 3.4, 1.1, 0, 0); l.beam((-3.2,0,0), (0,0,3), .1, 2); l.beam((3.2,0,0), (0,0,3), .1, 2); load = l.build('load', [m['rebar'], m['white'], m['dark'], m['lamp'], m['beacon'], m['red']])
        s.cr = [{'mast': obj('m', mast), 'body': obj('b', body), 'jib': obj('j', jib), 'cable': obj('c', cab), 'tie': obj('t', cab), 'load': obj('l', load)} for _ in CR]
    def site(s):
        m = s.m
        # 지형: 중심은 극좌표 격자(굴착면을 매 프레임 갱신), 바깥은 사막
        rr = [0, 30, 55, 76, 84, 86, 89, 92, 95, 99, 103, 106, 109, 112, 116, 125, 150, 190, 250, 340, 470, 700, 1100, 2000, 4500, 12000, 45000]; nA = 96; v, f = [(0, 0, 0)], []
        for r in rr[1:]: v += [(r*math.cos(TAU*i/nA), r*math.sin(TAU*i/nA), 0) for i in range(nA)]
        f += [(0, 1+i, 1+(i+1)%nA) for i in range(nA)]
        for k in range(len(rr)-2): f += [(1+k*nA+i, 1+(k+1)*nA+i, 1+(k+1)*nA+(i+1)%nA, 1+k*nA+(i+1)%nA) for i in range(nA)]
        me = bpy.data.meshes.new('ground'); me.from_pydata(v, [], f); me.materials.append(m['ground']); s.gme = me; s.gv = np.array(v, np.float32); obj('ground', me)
        R = np.hypot(s.gv[:,0], s.gv[:,1]); A = np.arctan2(s.gv[:,1], s.gv[:,0]); ramp = np.exp(-((np.mod(A - 1.1 + np.pi, TAU) - np.pi)/.13)**2)
        w = 4.5*np.sin(A*3+1) + 2.5*np.sin(A*7); s.gd = (.5*np.clip((112 + w - R)/8, 0, 1) + .5*np.clip((93 + w - R)/8, 0, 1))*(1-ramp) + ramp*np.clip((150 - R)/75, 0, 1); s.gspoil = np.exp(-((R-152)/20)**2)*np.clip(np.sin(A*5+.6)+.2, 0, 1)*9*(1-ramp); s.ang = A
        P = outline((71, 71, 71), 4)                               # 말뚝 194개: 기초 윤곽 안의 격자
        poly = Polygon(P); pts = []; g = 1.0
        for g in np.arange(8.5, 5., -.02):
            pts = [(x*g + (y % 2)*g/2, y*g*.866) for x in range(-14, 15) for y in range(-16, 17)]; pts = [p for p in pts if poly.buffer(-1.5).contains(Point(p))]
            if len(pts) >= 194: break
        pts = sorted(pts, key=lambda p: p[1] + .35*p[0])[:194]; a = Mesh(); a.cyl(0, 0, 1.05, -6, 0, 0, n=9); 
        for k in range(6): a.beam((.7*math.cos(k*TAU/6), .7*math.sin(k*TAU/6), 0), (.75*math.cos(k*TAU/6), .75*math.sin(k*TAU/6), 3.2), .09, 1)
        me = a.build('pile', [m['raft'], m['rebar']]); s.piles = [(obj('pile', me), p) for p in pts]
        a = Mesh(); a.prism(P, 0, 3.7); s.raft = obj('raft', a.build('raft', [m['raft']]))
        a = Mesh(); q = outline((71, 71, 71), 2.5); [a.beam((*q[i], 0), (*q[i], 3.4), .11) for i in range(0, len(q), 1)]
        for g in np.arange(-70, 71, 2.6):
            for ax in (0, 1):
                ln = [p for p in np.arange(-76, 77, 2.) if poly.buffer(-1).contains(Point((g, p) if ax else (p, g)))]
                for p, p2 in zip(ln, ln[1:]):
                    if p2 - p < 2.1: a.beam((g, p, .4) if ax else (p, g, .4), (g, p2, .4) if ax else (p2, g, .4), .12)
        s.cage = obj('cage', a.build('cage', [m['rebar']]))
        # 장비: 굴착기, 덤프트럭, 천공기
        b = Mesh(); b.box(-3,-2.3,0,3,-1.1,1.2,2); b.box(-3,1.1,0,3,2.3,1.2,2); b.box(-3,-1.7,1.3,2.2,1.7,3.6,0); b.box(.2,-1.6,3.5,2.2,.2,5,1); b.box(2.1,-1.2,3.2,2.3,-.7,3.7,3); body = b.build('exb', [m['yellow'], m['white'], m['dark'], m['lamp']])
        r = Mesh(); r.beam((0,0,0), (5,0,3.6), .42); r.beam((5,0,3.6), (8.4,0,.2), .34); r.box(7.4,-1,-1.4,9.2,1,.4,2); arm = r.build('exa', [m['yellow'], m['white'], m['dark']])
        s.exc = [(obj('exb', body), obj('exa', arm), q*TAU*.382, (24 if q % 3 == 0 else 46 if q % 3 == 1 else 68)+random.random()*10, random.random()*TAU) for q in range(12)]
        t = Mesh(); t.box(-4,-1.4,1,2,1.4,3.4,0); t.box(2.3,-1.3,.8,4.4,1.3,3.7,1); t.box(-4,-1.5,0,4.2,1.5,.9,2); t.box(4.4,-1.1,1.1,4.5,-.5,1.6,3); t.box(4.4,.5,1.1,4.5,1.1,1.6,3); tm = [t.build('truck', [x, m['white'], m['dark'], m['lamp']]) for x in (m['yellow'], m['red'], m['blue'], m['white'])]
        s.trk = [(obj('truck', tm[i % 4]), random.random(), random.choice((1, -1))) for i in range(26)]
        d = Mesh(); d.box(-3.5,-2.4,0,3.5,2.4,3.2,0); d.lattice((4,0,0), (4,0,26), 1.5, 2.6, .17, 1); d.beam((-2,0,3), (4,0,21), .2, 1); d.cyl(5.4,0,.75,0,16,2); d.box(3.6,-.5,26,4.4,.5,27,3); rig = d.build('rig', [m['yellow'], m['red'], m['dark'], m['lamp']]); s.rig = [obj('rig', rig) for _ in range(7)]
        # 현장: 가설 사무소, 자재 더미, 조명탑
        k = Mesh(); mats = [m['white'], m['blue'], m['rebar'], m['yellow'], m['conc'], m['lamp'], m['dark'], m['red']]
        for i in range(210):
            an = random.random()*TAU; r = random.uniform(118, 300)
            if abs((an-1.1+math.pi) % TAU - math.pi) < .16: continue
            c = random.choice((0, 0, 0, 1, 2, 2, 3, 4, 7)); w, l, h = random.uniform(2.2, 4), random.uniform(5, 15), random.choice((1.2, 2.6, 2.6, 5.2)); k.box(-l/2, -w/2, 0, l/2, w/2, h, c, rot=round(an/.5)*.5 + random.choice((0, math.pi/2)), at=(r*math.cos(an), r*math.sin(an), 0))
        for i in range(14):
            an = TAU*(i+.5)/14; x, y = 112*math.cos(an), 112*math.sin(an); k.lattice((x,y,0), (x,y,19), 1.1, 3, .12, 6); k.box(-1.6, -.4, 18, 1.6, .4, 20.4, 5, rot=an+math.pi/2, at=(x, y, 0))
        s.clutter = obj('clutter', k.build('clutter', mats))
        # 완공 후 조경: 호수, 포디움, 가로수
        e = Mesh(); lk = Point(0, 0).buffer(330, 40).difference(Point(-60, 70).buffer(190, 40)); lk = affinity.scale(lk, 1.25, .95); lk = max(lk.buffer(-14).buffer(14).geoms, key=lambda p: p.area) if lk.geom_type != 'Polygon' else lk.buffer(-14).buffer(14)
        pav = Point(0, 0).buffer(470, 48); e.cap([p for p in pav.exterior.coords[:-1]], .25, 0); lp = list(lk.exterior.coords[:-1]) if not lk.interiors else None
        if lp is None:                                            # 구멍 있는 폴리곤은 반으로 갈라서
            for hb in (box(-900, -900, 0, 900), box(0, -900, 900, 900)):
                q = lk.intersection(hb)
                for g in getattr(q, 'geoms', [q]): e.cap(list(g.exterior.coords[:-1]), .5, 1)
        else: e.cap(lp, .5, 1)
        s.lk = lk
        for w in range(3): an = math.radians(120*w+90); e.box(20, -26, 0, 92, 26, 9, 3, rot=an); e.box(20, -22, 9, 84, 22, 9.4, 2, rot=an)
        for i in range(900):
            an, r = random.random()*TAU, random.uniform(98, 455); x, y = r*math.cos(an), r*math.sin(an)
            if lk.buffer(8).contains(Point(x, y)): continue
            h = random.uniform(6, 12); e.cyl(x, y, .35, 0, h*.6, 4, n=5); e.cyl(x, y, h*.34, h*.45, h, 2, n=7, r1=h*.12)
            if i % 4 == 0: e.cyl(x+5, y, .45, 5.5, 6.4, 5, n=5)
        s.park = obj('park', e.build('park', [m['pave'], m['lake'], m['green'], m['city'], m['dark'], m['lamp']]))
        s.found = []
    def city(s):
        m = s.m; a = Mesh(); near = []
        def road(p, q, w, z):
            p, q = Vector((*p, z)), Vector((*q, z)); d = (q-p); L = d.length; d /= L; n = Vector((-d.y, d.x, 0))*w/2; N = max(1, int(L/600))
            for i in range(N):
                u, v = p+d*L*i/N, p+d*L*(i+1)/N; a.face([tuple(u-n), tuple(v-n), tuple(v+n), tuple(u+n)], [(-1, L*i/N), (-1, L*(i+1)/N), (1, L*(i+1)/N), (1, L*i/N)])
        road((-9000, 760), (9000, 760), 62, .8); road((-9000, 860), (9000, 860), 24, .7)
        for y in (-560, -1300, 1500, 2300): road((-6000, y), (6000, y), 26, .6)
        for x in (-1900, -1250, -620, 620, 1250, 1900): road((x, -5000), (x, 4200), 24, .5)
        ring = [(520*math.cos(TAU*i/48), 520*math.sin(TAU*i/48)) for i in range(49)]
        for p, q in zip(ring, ring[1:]): road(p, q, 22, .65)
        obj('roads', a.build('roads', [m['road']]))
        far = Mesh()
        def tower(ms, x, y, w, l, h, r, rot, base=0):
            st = random.random()
            ms.box(-w/2, -l/2, 0, w/2, l/2, h, 0, r, rot, (x, y, base))
            if st > .45: ms.box(-w*.36, -l*.36, h, w*.36, l*.36, h*1.10+4, 0, r, rot, (x, y, base))
            if st > .75: ms.box(-w*.2, -l*.2, h*1.1, w*.2, l*.2, h*1.24+6, 0, r, rot, (x, y, base)); ms.cyl(x, y, .8, h*1.2, h*1.42+8, 0, r, n=5)
        ok = lambda x, y, g: math.hypot(x, y) > 555+g and min(abs(y-760)-31, abs(y-860)-12, *(abs(y-q)-13 for q in (-560,-1300,1500,2300)), *(abs(x-q)-12 for q in (-1900,-1250,-620,620,1250,1900))) > g
        n = 0
        while n < 3000:                                         # 먼 도시(이미 있던 건물)
            r = 620 + 6200*random.random()**.75; an = random.random()*TAU; x, y = r*math.cos(an), r*math.sin(an)
            if y > 3900 or not ok(x, y, 26): continue
            strip = math.exp(-((y-800)/230)**2); h = random.uniform(9, 30) + strip*random.random()**1.7*250; w = random.uniform(16, 36) if h > 50 else random.uniform(16, 58); tower(far, x, y, w, w*random.uniform(.7, 1.3), h, random.random(), 0); n += 1
        obj('far', far.build('far', [m['city']])); s.grow = []
        n = 0
        while n < 120:                                          # 함께 올라가는 다운타운
            r = random.uniform(590, 1500); an = random.random()*TAU; x, y = r*math.cos(an), r*math.sin(an)
            if not ok(x, y, 30) or any(math.hypot(x-o[0], y-o[1]) < 62 for o in near): continue
            near.append((x, y)); ms = Mesh(); da = (math.degrees(an) - 5 + 180) % 360 - 180; h = random.uniform(55, 235) * (1.15 if random.random() > .8 else 1) * (.22 if abs(da) < 34 else 1); w = random.uniform(24, 40); tower(ms, 0, 0, w, w*random.uniform(.8, 1.3), h, random.random(), 0); s.grow.append((obj('grow', ms.build('grow', [m['city']]), (x, y, 0)), random.uniform(7, 19), random.uniform(2.5, 6))); n += 1
        sm = Mesh(); sm.face([(-45000, 4300, 1.5), (45000, 4300, 1.5), (45000, 45000, 1.5), (-45000, 45000, 1.5)]); obj('sea', sm.build('sea', [m['sea']]))
    def fire(s):
        s.fw = []; rnd = random.Random(8)
        for i in range(30):
            t0 = 27.0 + i*.098 + rnd.random()*.12; an = rnd.random()*TAU; r = rnd.uniform(35, 150); z = rnd.uniform(330, 900); s.fw.append((t0, Vector((r*math.cos(an), r*math.sin(an), z)), rnd.uniform(55, 105), i % 4, i, obj('fw', bpy.data.meshes.new('fw'))))
        s.fl = [bpy.data.lights.new('FL', 'POINT') for _ in range(2)]; s.flo = [obj('FL', l) for l in s.fl]
        for l in s.fl: l.shadow_soft_size = 25
    def show(s, o, v): o.hide_render = o.hide_viewport = not v
    def set(s, t):
        V = s.show; F, G, Z = floors(t), skin(t), height(t); sky = s.sky; sky.set(t); ng = sky.night; ctl = s.M.ctl
        def C(k, v): [setattr(o, 'default_value', v) for o in ctl.get(k, [])]
        show = smooth(26.2, 27.4, t); C('night', ng); C('lit', .42*smooth(9, 24, t)); C('show', show*.30); C('wave', -t*5.5); C('tick', float(int(t*9))); C('beacon', 2 + 22*ng*(math.sin(t*9) > -.2)); C('traffic', t*260.); C('time', t*2.4)
        s.M.hazecol.default_value = (*sky.haze, 1); s.M.hazestr.default_value = 1; s.M.dens.default_value = 1/lerp(7800, 8800, ng)
        # 굴착 → 되메우기
        fill = .84*smooth(4.6, 5.9, t) + .16*smooth(7.4, 9.6, t); rough = .9*np.sin(s.gv[:,0]*.09+1)*np.sin(s.gv[:,1]*.11)*(1-smooth(1.8, 3, t))*s.gd; jag = float(np.clip(1.25*smooth(-2.2, 2.6, t) - .12, 0, 1)); z = (rough - 24*s.gd*jag)*(1-fill) + s.gspoil*smooth(-1, 2.4, t)*(1-fill); bot = -24*(1-fill)
        co = s.gv.copy(); co[:,2] = z - (3. if t > 19.6 else 0)*0; s.gme.vertices.foreach_set('co', co.ravel()); s.gme.update()
        pz = -24*float(np.clip(1.25*smooth(-2.2, 2.6, t)-.12, 0, 1))*(1-fill)
        for i, (o, p) in enumerate(s.piles): k = smooth(0, .22, t - T_PILE - i/194*1.35); V(o, k > 0 and t < T_UP-.15); o.location = (*p, pz + 1.6*k - 5*(1-k))
        k = smooth(T_RAFT-.2, T_RAFT+.2, t); V(s.cage, k > 0 and t < T_UP+.4); s.cage.location = (0, 0, pz+.2); s.cage.scale = (1, 1, max(k, .01)); k = smooth(T_RAFT+.35, T_UP-.1, t); V(s.raft, k > .01 and t < 11); s.raft.location = (0, 0, float(-24*(1-fill))); s.raft.scale = (1, 1, max(k, .01))
        # 골조는 기초판(-13.3m)에서 출발해 지상 0층으로: 앞의 몇 층은 지하
        
        for i in range(NF):
            on = i < F; gl = i < G; V(s.st[i], on and i >= G-1); V(s.co[i], i < min(NF, F+4) and F > 0 and i >= G-1); V(s.gl[i], gl)
        top = int(min(NF-1, max(0, F-1)))
        k = F - int(F)                                        # 지금 올라가는 층은 아래에서 자란다
        for i in range(NF):
            s.st[i].scale = (1, 1, clamp(F - i, .12, 1)); s.co[i].scale = (1, 1, clamp(F + 4 - i, .1, 1))
        for i in range(NF): s.gl[i].scale = (1, 1, clamp(G - i, .05, 1))
        for i, o in enumerate(s.scr): V(o, 0 < F and t < T_TOP + .25); o.data = s.scrm[top]; o.location = (0, 0, max(0, (F - 2.2 + i*1.0)*FH))
        tip = NF*FH
        for i, (o, z0, z1) in enumerate(s.sp):
            a = lerp(T_TOP-.1, T_SPIRE, i/6.4); k = smooth(a, a+.95, t); V(o, k > .01); o.location = (0, 0, lerp(570, z0, k)); o.scale = (1, 1, max(.05, k)); tip = max(tip, o.location.z + (z1-z0)*k) if k > .01 else tip
        s.tip.location = (0, 0, tip); V(s.tip, t > T_TOP+.3); s.H = max(0., Z)
        for j, (ms, an) in enumerate(s.hoist):
            for i, o in enumerate(ms): V(o, i < F-1 and t < lerp(24.2, 21.2, i/NF))
        for i, o in enumerate(s.cab):
            an = s.hoist[i % 2][1]; V(o, F > 12 and t < 22.5); z = (.5+.5*math.sin(t*(1.7+.3*i)+i*1.9))*(F-6)*FH; r = 21.5; side = 3.1 if i > 1 else -3.1; o.location = (r*math.cos(an)-side*math.sin(an), r*math.sin(an)+side*math.cos(an), max(0, z)); o.rotation_euler = (0, 0, an+math.pi/2)
        # 크레인
        for i, (c, an) in enumerate(zip(s.cr, CR)):
            on = T_UP-.6 < t < 23.9 - .35*i; r = lerp(24, 13.5, smooth(9, 19, t)); hz = max(4, F*FH + 27 + 9*i + (22*smooth(T_TOP, 22, t) if i == 0 else 0)); x, y = r*math.cos(an), r*math.sin(an)
            for o in c.values(): V(o, on)
            sl = an + .9*math.sin(t*1.25+i*2.1) + .5*math.sin(t*2.3+i); lf = math.radians(48 + 14*math.sin(t*1.1+i*1.7)); u = Vector((math.cos(sl), math.sin(sl), 0)); p = Vector((x, y, hz)); tp = p + u*(3 + 54*math.cos(lf)) + Vector((0, 0, 1.5+54*math.sin(lf)))
            c['mast'].location = c['body'].location = p; c['body'].rotation_euler = (0, 0, sl); c['jib'].location = p + u*3 + Vector((0,0,1.5)); c['jib'].rotation_euler = (0, -lf, sl)
            L = 22 + 26*(.5+.5*math.sin(t*2.6+i*2)); c['cable'].location = tp; c['cable'].scale = (1, 1, L); c['load'].location = tp - Vector((0, 0, L+3)); c['load'].rotation_euler = (0, 0, sl+t)
            ap = p - u*6 + Vector((0, 0, 13)); d = ap - tp; c['tie'].location = ap; c['tie'].scale = (1, 1, d.length); c['tie'].rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        # 장비
        act = t < T_UP + 1.6
        for i, (b, a, p0, r, h) in enumerate(s.exc):
            V(b, t < T_PILE-.5 + .16*i); V(a, t < T_PILE-.5 + .16*i); an = p0 + .16*math.sin(t*.9+i); r2 = r + 6*math.sin(t*.7+i); x, y = r2*math.cos(an), r2*math.sin(an); zz = -24*jag; sw = h + 1.5*math.sin(t*4+i*2)
            for o in (b, a): o.scale = (1.5,)*3
            b.location = (x, y, zz); b.rotation_euler = (0, 0, sw); a.location = (x+3*math.cos(sw), y+3*math.sin(sw), zz+4.2); a.rotation_euler = (0, .45*math.sin(t*6.5+i), sw)
        for i, (o, p0, dr) in enumerate(s.trk):
            V(o, t < 19.6); q = (p0 + dr*t*.05) % 1
            if i < 9 and act:                                     # 경사로를 오르내린다
                q = (p0 + t*.24) % 1; r = lerp(45, 210, q if i % 2 else 1-q); an = 1.1 + (.028 if i % 2 else -.028); zz = -24*clamp((150-r)/75)*float(np.clip(1.25*smooth(-2.2, 2.6, t)-.1, 0, 1)); hd = an if i % 2 else an+math.pi
            else: r = 236 + 12*(i % 3) + (0 if dr > 0 else 44); an = q*TAU; zz = 0; hd = an + dr*math.pi/2
            o.location = (r*math.cos(an), r*math.sin(an), zz+.2); o.rotation_euler = (0, 0, hd); o.scale = (1.4,)*3
        for i, o in enumerate(s.rig):
            V(o, T_PILE-.6 < t < T_RAFT+.1); q = s.piles[min(193, int(clamp((t-T_PILE)/1.35)*193*.9 + i*3) if i < 4 else (i*37) % 194)][1]; o.location = (q[0]-7+i*2.2, q[1]+4*(i % 3), pz); o.scale = (1.25,)*3; o.rotation_euler = (0, 0, i*.9+.3*math.sin(t*2+i))
        V(s.clutter, t < 19.6); V(s.park, t >= 19.6)               # 카메라가 꼭대기를 볼 때 교체
        for o, a, d in s.grow: k = smooth(a-d/2, a+d/2, t); V(o, k > .01); o.scale = (1, 1, max(k, .01))
        # 밤 조명
        for i, o in enumerate(s.flood):
            o.data.energy = ng*(1.1e5 if t < T_UP+1 else 3.5e4)*(t < 23.5); a = CR[i]; o.location = (62*math.cos(a), 62*math.sin(a), 34) if t < T_UP+1 else (44*math.cos(a), 44*math.sin(a), F*FH+30)
        for o in s.up: o.data.energy = 1.6e6*show
        s.fireworks(t); s.camera(t)
    def fireworks(s, t):
        live = []
        for t0, c, R, col, sd, o in s.fw:
            a = t - t0; V = -.55 < a < 1.5; s.show(o, V); o.data.clear_geometry()
            if not V: continue
            a2 = Mesh()
            if a < 0: p = Vector((c.x*.4, c.y*.4, lerp(60, c.z, 1-(a/-.55)**2))); a2.beam(p, p-Vector((0, 0, 26)), .5)
            else:
                rnd = random.Random(sd); dr = 1-math.exp(-a*3.4); th = .50*max(0, 1-a/1.5)**.7; live.append(((1-a/1.5)**2, c, col))
                for i in range(190):
                    z = rnd.uniform(-1, 1); q = rnd.random()*TAU; rr = math.sqrt(1-z*z); d = Vector((rr*math.cos(q), rr*math.sin(q), z))*rnd.uniform(.82, 1.05)*R; g = Vector((0, 0, -26*a*a)); d0 = 1-math.exp(-max(0, a-.16)*3.4)
                    if a > .7 and rnd.random() < (a-.7)*1.1: continue
                    a2.beam(c+d*d0+g, c+d*dr+g, th)
            if a2.v: a2.build_into(o.data, s.m[f'fire{col}'])
        live.sort(key=lambda q: -q[0])
        for i, l in enumerate(s.flo):
            if i < len(live): k, c, col = live[i]; l.location = c; l.data.energy = 2.2e6*k; l.data.color = [(1.,.72,.40), (1.,.4,.3), (.6,.78,1.), (1.,.92,.8)][col]
            else: l.data.energy = 0
    def camera(s, t):
        # (방위각, 거리, 카메라 높이, 바라보는 높이) — 꼭대기를 따라 한 바퀴 돌며 오른다
        H = s.H
        az, d, cz, tz, fov = keys([(0, (28, 262, 168, -6, 46)), (2.6, (44, 215, 128, -14, 46)), (5.6, (66, 195, 84, -4, 46)), (8, (92, 235, 110, 45, 46)), (11, (134, 300, 235, 138, 46)), (14.5, (196, 300, 402, 300, 46)), (18, (258, 285, 575, 470, 46)), (20.2, (292, 330, 700, 590, 46)), (23.2, (328, 640, 780, 728, 46)), (25.6, (352, 1400, 300, 545, 46)), (30, (370, 1500, 225, 562, 46))], t)
        a = math.radians(az); p = Vector((d*math.cos(a), d*math.sin(a), cz)); s.cam.location = p; q = Vector((0, 0, tz)) - p; s.cam.rotation_euler = q.to_track_quat('-Z', 'Y').to_euler(); s.cam.data.sensor_fit = 'VERTICAL'; s.cam.data.angle = math.radians(fov)

def _into(s, me, mat):
    me.from_pydata([tuple(p) for p in s.v], [], s.f); me.materials.clear(); me.materials.append(mat); me.update()
Mesh.build_into = _into

def setup(w=1080, h=1920, spp=16, pct=100):
    sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, pct; r.use_persistent_data = True; r.image_settings.file_format = 'PNG'; r.image_settings.compression = 15
    c = sc.cycles; c.device = 'CPU'; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .04; c.adaptive_min_samples = 6; c.use_denoising = True; c.denoising_prefilter = 'FAST'; c.denoising_quality = 'BALANCED'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.max_bounces = 3; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 0; c.transparent_max_bounces = 2; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 3; c.sample_clamp_direct = 12
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - High Contrast'
    except TypeError: pass
