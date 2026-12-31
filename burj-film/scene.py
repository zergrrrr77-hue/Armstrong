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
DAY = [(0, .35), (2.6, .69), (3.6, 1.0), (4.6, 1.30), (7.4, 1.72), (8.5, 2.02), (9.6, 2.29), (12.4, 2.71), (13.5, 3.0), (14.6, 3.29), (17.2, 3.70), (18.2, 3.98), (19.2, 4.27), (22.6, 4.60), (24.6, 4.695), (26.2, 4.748), (27.6, 4.80), (30, 4.86)]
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
    def ext(s, pts, y0, y1, m=0, c=0.):
        """xz 윤곽을 y 방향으로 밀어낸다"""
        for i in range(len(pts)):
            p, q = pts[i], pts[(i+1) % len(pts)]; s.face([(p[0],y0,p[1]), (q[0],y0,q[1]), (q[0],y1,q[1]), (p[0],y1,p[1])], None, m, c)
        s.face([(x, y0, z) for x, z in pts], None, m, c); s.face([(x, y1, z) for x, z in pts[::-1]], None, m, c)
    def wheel(s, x, z, r, y0, y1, m=0, n=12): s.ext([(x+r*math.cos(TAU*i/n), z+r*math.sin(TAU*i/n)) for i in range(n)], y0, y1, m)
    def track(s, L, r, y0, y1, m, m2):
        """무한궤도: 둥근 양끝과 바퀴"""
        s.ext([(L+r*math.cos(a), r+r*math.sin(a)) for a in np.linspace(-math.pi/2, math.pi/2, 7)] + [(-L+r*math.cos(a), r+r*math.sin(a)) for a in np.linspace(math.pi/2, 1.5*math.pi, 7)], y0, y1, m)
        for x in np.linspace(-L, L, 6): s.wheel(x, r*.9, r*.55, y0-.07, y1+.07, m2, 9)
        for x in np.arange(-L, L+.01, .42): s.box(x-.08, y0-.04, 2*r, x+.08, y1+.04, 2*r+.07, m)
    def blob(s, x, y, z, r, m=0, c=0., rnd=None, sq=.8, n=7):
        """울퉁불퉁한 구: 나무와 흙더미"""
        rows = []
        for k in range(1, 4):
            a = math.pi*k/4 - math.pi/2; rows.append([(x+r*math.cos(a)*math.cos(TAU*i/n+k)*(q:=rnd.uniform(.8, 1.15) if rnd else 1), y+r*math.cos(a)*math.sin(TAU*i/n+k)*q, z+r*sq*math.sin(a)*q) for i in range(n)])
        for i in range(n):
            j = (i+1) % n; s.face([(x, y, z-r*sq), rows[0][j], rows[0][i]], None, m, c); s.face([(x, y, z+r*sq), rows[2][i], rows[2][j]], None, m, c)
            for k in (0, 1): s.face([rows[k][i], rows[k][j], rows[k+1][j], rows[k+1][i]], None, m, c)
    def add(s, o, x=0, y=0, z=0, rot=0., sc=1., c=None):
        """다른 메시를 옮겨 붙인다"""
        cr, sr, i = math.cos(rot)*sc, math.sin(rot)*sc, len(s.v)
        s.v += [(x+p[0]*cr-p[1]*sr, y+p[0]*sr+p[1]*cr, z+p[2]*sc) for p in o.v]; s.f += [tuple(k+i for k in q) for q in o.f]; s.uv += o.uv; s.m += o.m; s.c += o.c if c is None else [c]*len(o.c)
    def build(s, name, mats):
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in s.v], [], s.f)
        uv = me.uv_layers.new(name='UVMap'); uv.data.foreach_set('uv', np.array(s.uv, np.float32).ravel())
        at = me.attributes.new('rnd', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.array(s.c, np.float32))
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set('material_index', np.array(s.m, np.int32)); me.update(); return me
def obj(name, me, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, me); o.location = loc; bpy.context.scene.collection.objects.link(o); return o

BX, BY = 155., 128.                       # 시가지 한 블록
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
    def opos(s): return s.N.new('ShaderNodeTexCoord').outputs['Object']
    def cl(s, x): return s.m('MINIMUM', s.m('MAXIMUM', x, 0.), 1.)
    def rmp(s, x, a, b): return s.cl(s.m('DIVIDE', s.m('SUBTRACT', x, a), b-a))
    def bump(s, b, h, k, d):
        q = s.N.new('ShaderNodeBump'); q.inputs['Strength'].default_value = k; q.inputs['Distance'].default_value = d; s.L.new(h, q.inputs['Height']); s.L.new(q.outputs[0], b.inputs['Normal'])
    def tilt(s, b, cell, k):
        """유리판마다 조금씩 다른 각도: 반사가 판 단위로 갈라진다"""
        ns = s.N.new('ShaderNodeTexWhiteNoise'); s.L.new(cell, ns.inputs['Vector']); a = s.N.new('ShaderNodeVectorMath'); a.operation = 'SUBTRACT'; s.L.new(ns.outputs['Color'], a.inputs[0]); a.inputs[1].default_value = (.5,.5,.5)
        q = s.N.new('ShaderNodeVectorMath'); q.operation = 'SCALE'; s.L.new(a.outputs[0], q.inputs[0]); q.inputs['Scale'].default_value = k
        w = s.N.new('ShaderNodeVectorMath'); s.L.new(q.outputs[0], w.inputs[0]); s.L.new(s.N.new('ShaderNodeNewGeometry').outputs['Normal'], w.inputs[1]); z = s.N.new('ShaderNodeVectorMath'); z.operation = 'NORMALIZE'; s.L.new(w.outputs[0], z.inputs[0]); s.L.new(z.outputs[0], b.inputs['Normal'])
    def attr(s): n = s.N.new('ShaderNodeAttribute'); n.attribute_name = 'rnd'; return n.outputs['Fac']
    def step(s, a, b): return s.m('GREATER_THAN', a, b)
    def band(s, x, per, w): return s.m('LESS_THAN', s.m('FRACT', s.m('DIVIDE', x, per)), w)          # 주기 per마다 비율 w의 띠

def materials(M):
    m = {}
    def glass(n, b, louver=False):
        u, z = n.uv()[0], n.pos()[2]; cell = n.white(n.m('FLOOR', n.m('DIVIDE', u, 1.45)), n.m('FLOOR', n.m('DIVIDE', z, FH)))
        fin = n.band(u, 1.45, .13); sp = n.band(z, FH, .19); fr = n.m('MAXIMUM', fin, sp)
        n.tilt(b, n.vec(n.m('FLOOR', n.m('DIVIDE', u, 1.45)), n.m('FLOOR', n.m('DIVIDE', z, FH))), .028)
        blind = n.step(n.white(n.m('FLOOR', n.m('DIVIDE', u, 1.45)), n.m('FLOOR', n.m('DIVIDE', z, FH)), 9.), .90)
        base = n.mix(n.m('MULTIPLY', blind, .45), n.mix(cell, (.10,.17,.245), (.17,.255,.335)), (.36,.37,.36)) if not louver else (.10,.11,.12)
        n.put(n.mix(fr, base, (.50,.54,.58) if not louver else (.30,.31,.32)), b.inputs['Base Color']); n.put(n.m('ADD', .10 if not louver else .4, n.m('MULTIPLY', fr, .22)), b.inputs['Roughness']); b.inputs['Metallic'].default_value = .88
        if not louver:                                        # 밤에 켜지는 창 + 완공 후 외벽 조명 연출
            lit = n.m('MULTIPLY', n.step(n.val('lit', .0), n.white(n.m('FLOOR', n.m('DIVIDE', u, 2.9)), n.m('FLOOR', n.m('DIVIDE', z, FH)), 3.)), n.m('SUBTRACT', 1, fr))
            wave = n.m('POWER', n.m('ADD', .5, n.m('MULTIPLY', .5, n.m('SINE', n.m('ADD', n.m('MULTIPLY', z, .021), n.val('wave'))))), 3.)
            show = n.m('MULTIPLY', n.m('MULTIPLY', n.val('show'), fin), n.m('ADD', .35, n.m('MULTIPLY', wave, 2.4)))
            tw = n.m('MULTIPLY', n.val('show'), n.m('MULTIPLY', n.step(n.white(n.m('FLOOR', n.m('DIVIDE', u, 2.9)), n.m('FLOOR', n.m('DIVIDE', z, FH*1.5)), n.val('tick')), .985), 5.))
            n.put(n.mix(n.m('MINIMUM', n.m('ADD', show, tw), 1.), (1.,.56,.22), (.62,.80,1.)), b.inputs['Emission Color'])
            n.put(n.m('ADD', n.m('MULTIPLY', n.m('MULTIPLY', lit, n.m('MULTIPLY', n.m('ADD', .55, n.m('MULTIPLY', cell, .45)), .17)), n.val('night')), n.m('ADD', show, tw)), b.inputs['Emission Strength'])
    m['glass'] = M.new('glass', fn=glass); m['louver'] = M.new('louver', fn=lambda n, b: glass(n, b, True))
    def concrete(n, b):
        p = n.pos(); v = n.vec(p[0], p[1], p[2]); u = n.uv()[0]
        base = n.mix(n.rmp(n.noise(v, .22, 5.), .35, .65), (.25,.235,.215), (.47,.445,.405))
        base = n.mix(n.m('MULTIPLY', n.rmp(n.noise(n.vec(p[0], p[1], n.m('MULTIPLY', p[2], .10)), .9, 4.), .52, .72), .55), base, (.13,.12,.11))       # 흘러내린 물자국
        joint = n.m('MAXIMUM', n.band(u, 2.44, .035), n.band(p[2], FH/3, .035)); n.put(n.mix(n.m('MULTIPLY', joint, .45), base, (.12,.11,.10)), b.inputs['Base Color'])
        n.bump(b, n.noise(v, 2.2, 3.), .25, .12)
        # 작업등: 층마다 매달린 등이 둥글게 번진다
        q = 7.; c = [n.m('MULTIPLY', n.m('SUBTRACT', n.m('FRACT', n.m('DIVIDE', p[k], q)), .5), q) for k in (0, 1)]; r2 = n.m('ADD', n.m('MULTIPLY', c[0], c[0]), n.m('MULTIPLY', c[1], c[1]))
        on = n.step(n.white(n.m('FLOOR', n.m('DIVIDE', p[0], q)), n.m('FLOOR', n.m('DIVIDE', p[1], q)), n.m('FLOOR', n.m('DIVIDE', p[2], FH))), .66)
        glow = n.m('MULTIPLY', on, n.m('POWER', 2.718, n.m('MULTIPLY', r2, -.20))); b.inputs['Emission Color'].default_value = (1., .62, .28, 1)
        n.put(n.m('MULTIPLY', n.m('ADD', .008, n.m('MULTIPLY', glow, .30)), n.val('night')), b.inputs['Emission Strength'])
    def raftm(n, b):
        p = n.pos(); v = n.vec(p[0], p[1], p[2]); wet = n.rmp(n.noise(v, .05, 4.), .42, .60); c = n.mix(n.noise(v, .4, 6.), (.27,.255,.23), (.50,.475,.43)); n.put(n.mix(n.m('MULTIPLY', wet, .5), c, (.17,.16,.145)), b.inputs['Base Color']); n.put(n.m('SUBTRACT', .9, n.m('MULTIPLY', wet, .45)), b.inputs['Roughness']); n.bump(b, n.noise(v, 1.1, 4.), .4, .25)
    def paint(col, dust=.8, metal=0.):
        """흙먼지가 앉고 색이 바랜 도장면"""
        def f(n, b):
            o = n.opos(); k = n.noise(o, 1.3, 5., .65); up = n.m('MAXIMUM', n.nrm()[2], 0.); d = n.m('MULTIPLY', n.rmp(k, .40, .68), n.m('MULTIPLY', dust, n.m('ADD', .35, n.m('MULTIPLY', up, .65))))
            n.put(n.mix(d, n.mix(n.noise(o, .35, 3.), tuple(x*.68 for x in col), tuple(min(1, x*1.12) for x in col)), (.30,.215,.135)), b.inputs['Base Color']); n.put(n.m('ADD', .38, n.m('MULTIPLY', d, .55)), b.inputs['Roughness']); b.inputs['Metallic'].default_value = metal
        return f
    m['conc'] = M.new('conc', rough=.85, fn=concrete)
    m['raft'] = M.new('raft', rough=.8, fn=raftm); m['rebar'] = M.new('rebar', (.30,.12,.05), .7, .5)
    def screen(n, b):
        u, z = n.uv()[:2]; fr = n.m('MAXIMUM', n.band(u, 3.6, .07), n.band(n.pos()[2], 3.66, .08)); n.put(n.mix(fr, n.mix(n.white(n.m('FLOOR', n.m('DIVIDE', u, 3.6)), 1.), (.80,.36,.02), (.92,.50,.05)), (.12,.11,.10)), b.inputs['Base Color'])
        b.inputs['Emission Color'].default_value = (1., .55, .15, 1); n.put(n.m('MULTIPLY', n.val('night'), .16), b.inputs['Emission Strength'])
    m['screen'] = M.new('screen', rough=.6, fn=screen)
    m['steel'] = M.new('steel', (.60,.63,.66), .24, .95); m['yellow'] = M.new('yellow', fn=paint((.72,.37,.025))); m['red'] = M.new('red', fn=paint((.46,.045,.025), .5)); m['white'] = M.new('white', fn=paint((.62,.61,.58), .6)); m['dark'] = M.new('dark', fn=paint((.028,.028,.03), .55))
    m['cab'] = M.new('cab', (.02,.035,.045), .08, spec=.8); m['skin'] = M.new('skin', (.30,.17,.10), .7); m['vest'] = M.new('vest', (.95,.30,.02), .7); m['vest2'] = M.new('vest2', (.55,.80,.05), .7); m['tarp'] = M.new('tarp', fn=lambda n, b: n.put(n.mix(n.step(n.attr(), .66), n.mix(n.step(n.attr(), .33), (.03,.14,.10), (.07,.16,.30)), (.62,.60,.55)), b.inputs['Base Color'])); m['wood'] = M.new('wood', (.33,.20,.095), .8)
    m['dirt'] = M.new('dirt', rough=.95, spec=.1, fn=lambda n, b: n.put(n.mix(n.noise(n.opos(), 1.2, 5.), (.17,.105,.06), (.36,.235,.135)), b.inputs['Base Color']))
    def cont(n, b):
        r = n.attr(); pal = [(.34,.075,.04), (.05,.11,.21), (.42,.41,.38), (.42,.22,.05), (.05,.17,.16), (.52,.50,.46)]; c = pal[0]
        for k, q in enumerate(pal[1:]): c = n.mix(n.step(r, (k+1)/6), c, q)
        o = n.pos(); d = n.m('MULTIPLY', n.rmp(n.noise(n.vec(o[0], o[1], o[2]), .8, 5.), .42, .7), .6); n.put(n.mix(d, n.mix(n.m('MULTIPLY', n.band(n.uv()[0], .75, .5), .38), c, (.03,.03,.03)), (.32,.23,.15)), b.inputs['Base Color'])
    m['cont'] = M.new('cont', rough=.6, fn=cont)
    m['blue'] = M.new('blue', fn=paint((.045,.12,.28), .6))
    m['lamp'] = M.new('lamp', (.45,.45,.43), .25, emit=(1.,.86,.65), fn=lambda n, b: n.put(n.m('MULTIPLY', n.val('night'), 7.), b.inputs['Emission Strength']))
    m['beacon'] = M.new('beacon', (.5,.02,.02), emit=(1.,.05,.03), fn=lambda n, b: n.put(n.val('beacon'), b.inputs['Emission Strength']))
    def spire(n, b):
        z = n.pos()[2]; fr = n.band(n.uv()[0], 1.3, .3); n.put(n.mix(fr, (.42,.46,.50), (.72,.74,.76)), b.inputs['Base Color']); n.put(n.m('MULTIPLY', n.val('show'), n.m('ADD', .25, n.m('MULTIPLY', fr, .9))), b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value = (.85,.92,1.,1)
    m['spire'] = M.new('spire', rough=.22, metal=.95, fn=spire)
    def ground(n, b):
        p = n.pos(); v = n.vec(p[0], p[1]); d = n.m('SQRT', n.m('ADD', n.m('MULTIPLY', p[0], p[0]), n.m('MULTIPLY', p[1], p[1]))); an = n.m('ARCTAN2', p[1], p[0])
        big = n.noise(v, .0045, 6.); mid = n.noise(v, .045, 6., .65); fine = n.noise(v, .75, 5., .7)
        sand = n.mix(n.rmp(big, .35, .65), (.235,.140,.072), (.43,.285,.160)); sand = n.mix(n.m('MULTIPLY', n.rmp(fine, .40, .66), .38), sand, (.16,.098,.055))
        # 공사장 바닥: 다져진 흙, 바퀴 자국, 젖은 얼룩
        near = n.m('SUBTRACT', 1, n.rmp(d, 260., 430.)); wob = n.noise(v, .011, 2.)
        def lane(x, per):                                     # 두 줄 바퀴 자국
            q = n.m('MULTIPLY', n.m('FRACT', n.m('DIVIDE', x, per)), per); return n.m('MAXIMUM', n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', q, 5.)), .42), n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', q, 7.7)), .42))
        t1 = lane(n.m('ADD', d, n.m('MULTIPLY', wob, 60.)), 17.); t2 = lane(n.m('ADD', n.m('ADD', n.m('MULTIPLY', p[0], .8), n.m('MULTIPLY', p[1], .6)), n.m('MULTIPLY', wob, 130.)), 29.)
        ruts = n.m('MULTIPLY', n.m('MAXIMUM', t1, t2), n.rmp(n.noise(v, .035, 3.), .44, .62)); site = n.mix(n.m('MULTIPLY', near, n.m('MULTIPLY', ruts, .50)), sand, (.12,.075,.044))
        site = n.mix(n.m('MULTIPLY', near, n.m('MULTIPLY', n.rmp(mid, .56, .70), .65)), site, (.095,.062,.040))
        cut = n.step(-.6, p[2]); strata = n.mix(n.noise(n.vec(n.m('MULTIPLY', an, 3.), 0., n.m('MULTIPLY', p[2], 2.2)), .8, 5., .7), (.15,.088,.048), (.46,.32,.195)); steep = n.m('SUBTRACT', 1, n.rmp(n.nrm()[2], .75, .97))
        site = n.mix(n.m('MULTIPLY', n.m('MULTIPLY', cut, steep), .85), site, strata)
        # 시가지: 가로망, 보도, 주차장, 잔디, 빈터
        fx, fy = n.m('DIVIDE', p[0], BX), n.m('DIVIDE', p[1], BY); ex = n.m('MULTIPLY', n.m('SUBTRACT', .5, n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', fx), .5))), BX); ey = n.m('MULTIPLY', n.m('SUBTRACT', .5, n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', fy), .5))), BY); e = n.m('MINIMUM', ex, ey)
        ix, iy = n.m('FLOOR', fx), n.m('FLOOR', fy); blk = n.white(ix, iy); lots = n.white(n.m('FLOOR', n.m('MULTIPLY', fx, 3.)), n.m('FLOOR', n.m('MULTIPLY', fy, 2.)), 2.)
        urb = n.m('MULTIPLY', n.step(d, 545.), n.m('LESS_THAN', d, 7200.)); c = n.mix(n.m('MULTIPLY', lots, .7), sand, (.33,.27,.205))
        c = n.mix(n.step(lots, .62), c, n.mix(fine, (.085,.080,.075), (.13,.12,.11)))                                                                # 아스팔트 마당
        cars = n.m('MULTIPLY', n.m('MULTIPLY', n.step(n.white(n.m('FLOOR', n.m('DIVIDE', p[0], 3.)), n.m('FLOOR', n.m('DIVIDE', p[1], 9.)), 4.), .5), n.m('MULTIPLY', n.band(p[1], 9., .5), n.band(p[0], 3., .66))), n.step(lots, .74))
        c = n.mix(cars, c, n.mix(n.white(n.m('FLOOR', n.m('DIVIDE', p[0], 3.)), n.m('FLOOR', n.m('DIVIDE', p[1], 9.)), 6.), (.03,.03,.035), (.62,.61,.58)))
        c = n.mix(n.m('MULTIPLY', n.step(lots, .90), .9), c, n.mix(n.noise(v, .12, 5.), (.035,.055,.018), (.12,.125,.050)))                                      # 잔디
        c = n.mix(n.m('LESS_THAN', e, 9.5), c, (.36,.32,.27)); c = n.mix(n.m('LESS_THAN', e, 7.), c, n.mix(fine, (.055,.052,.05), (.085,.080,.075)))
        site = n.mix(urb, site, c); n.put(site, b.inputs['Base Color'])
        n.bump(b, n.m('ADD', n.m('MULTIPLY', n.noise(v, .045, 2., .5), .9), n.m('ADD', n.m('MULTIPLY', fine, .10), n.m('MULTIPLY', ruts, -.05))), .55, 1.6)
        # 밤: 골목 가로등
        lp = n.m('MULTIPLY', urb, n.m('MULTIPLY', n.m('LESS_THAN', e, 9.5), n.m('MULTIPLY', n.m('MAXIMUM', n.m('MULTIPLY', n.m('LESS_THAN', ey, 9.5), n.band(p[0], 32., .11)), n.m('MULTIPLY', n.m('LESS_THAN', ex, 9.5), n.band(p[1], 32., .11))), n.val('night')))); b.inputs['Emission Color'].default_value = (1.,.55,.22,1); n.put(n.m('MULTIPLY', lp, .16), b.inputs['Emission Strength'])
    m['ground'] = M.new('ground', rough=.95, spec=.15, fn=ground)
    m['sea'] = M.new('sea', (.015,.06,.075), .16); 
    def lake(n, b):
        p = n.pos(); bm = n.N.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = .10; bm.inputs['Distance'].default_value = .6; n.L.new(n.noise(n.vec(p[0], p[1], n.val('time')), .16, 3.), bm.inputs['Height']); n.L.new(bm.outputs[0], b.inputs['Normal'])
    m['lake'] = M.new('lake', (.01,.07,.085), .06, fn=lake)
    m['green'] = M.new('green', rough=.9, spec=.15, fn=lambda n, b: n.put(n.mix(n.noise(n.vec(*n.pos()), .5, 4.), (.018,.034,.010), (.085,.115,.038)), b.inputs['Base Color'])); m['pave'] = M.new('pave', (.42,.37,.30), .7)
    def road(n, b):
        u, v = n.uv()[:2]; w = n.m('ABSOLUTE', u)                 # u: -1..1 폭, v: 길이(m)
        ln = n.m('FLOOR', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)); far = n.step(u, 0.)
        flow = n.m('MULTIPLY', n.m('SUBTRACT', n.m('MULTIPLY', far, 2.), 1.), n.val('traffic'))
        car = n.step(n.white(n.m('FLOOR', n.m('DIVIDE', n.m('ADD', v, flow), 26.)), ln, 5.), .52); mid = n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)), .5)), .2)
        n.put(n.mix(n.m('MULTIPLY', n.m('MULTIPLY', n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)), .0)), .05), n.band(v, 12., .4)), .8), (.055,.053,.052), (.6,.6,.58)), b.inputs['Base Color']) if 0 else None
        cell = n.m('DIVIDE', n.m('ADD', v, flow), 26.); body = n.m('MULTIPLY', n.m('MULTIPLY', car, mid), n.band(n.m('ADD', v, flow), 26., .2)); shade = n.white(n.m('FLOOR', cell), ln, 8.)
        dash = n.m('MULTIPLY', n.m('LESS_THAN', n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', n.m('MULTIPLY', n.m('ADD', u, 1), 4.)), .0)), .05), n.band(v, 12., .4)); edge = n.step(w, .95)
        asp = n.mix(n.noise(n.vec(n.m('MULTIPLY', u, 14.), n.m('MULTIPLY', v, .05)), 1., 4.), (.040,.038,.037), (.085,.081,.077)); asp = n.mix(n.m('MULTIPLY', dash, .75), asp, (.6,.6,.58)); asp = n.mix(edge, asp, (.34,.30,.25))
        n.put(n.mix(body, asp, n.mix(shade, (.03,.03,.035), (.70,.69,.66))), b.inputs['Base Color'])
        n.put(n.mix(far, (1.,.10,.04), (1.,.86,.62)), b.inputs['Emission Color']); n.put(n.m('MULTIPLY', n.val('night'), n.m('ADD', .05, n.m('MULTIPLY', n.m('MULTIPLY', car, mid), 1.7))), b.inputs['Emission Strength'])
    m['road'] = M.new('road', rough=.8, fn=road)
    def city(n, b):
        p, q = n.pos(), n.nrm(); r = n.attr(); u = n.m('SUBTRACT', n.m('MULTIPLY', p[0], q[1]), n.m('MULTIPLY', p[1], q[0])); side = n.m('LESS_THAN', n.m('ABSOLUTE', q[2]), .5)
        st = n.m('FRACT', n.m('MULTIPLY', r, 11.)); ww = n.m('ADD', 2.6, n.m('MULTIPLY', n.m('FRACT', n.m('MULTIPLY', r, 5.)), 2.2))                       # 건물마다 다른 창 간격
        fu = n.m('FRACT', n.m('DIVIDE', u, ww)); fin = n.m('MULTIPLY', n.m('LESS_THAN', fu, n.m('ADD', .10, n.m('MULTIPLY', st, .45))), n.step(st, .22)); sp = n.m('MULTIPLY', n.band(p[2], 3.7, .36), n.m('LESS_THAN', st, .80))
        win = n.m('MULTIPLY', n.m('MULTIPLY', n.m('SUBTRACT', 1, fin), n.m('SUBTRACT', 1, sp)), side); c = n.white(n.m('FLOOR', n.m('DIVIDE', u, ww)), n.m('FLOOR', n.m('DIVIDE', p[2], 3.7)), r)
        wall = n.mix(n.m('FRACT', n.m('MULTIPLY', r, 7.)), n.mix(r, (.40,.29,.185), (.56,.50,.41)), n.mix(r, (.27,.265,.26), (.45,.40,.335))); v3 = n.vec(p[0], p[1], n.m('MULTIPLY', p[2], .25))
        wall = n.mix(n.m('MULTIPLY', n.rmp(n.noise(v3, .16, 5.), .45, .72), .40), wall, (.17,.13,.095)); mech = n.m('LESS_THAN', n.m('FRACT', n.m('DIVIDE', n.m('ADD', p[2], n.m('MULTIPLY', r, 40.)), 62.)), .055); wall = n.mix(n.m('MULTIPLY', mech, side), wall, (.10,.095,.09))
        roof = n.mix(n.noise(n.vec(p[0], p[1], r), .22, 5.), (.17,.145,.115), (.40,.35,.285)); wall = n.mix(side, roof, wall)
        gl = n.mix(n.m('MULTIPLY', c, .8), n.mix(r, (.035,.055,.07), (.09,.14,.18)), (.20,.24,.26)); win = n.m('MULTIPLY', win, n.m('SUBTRACT', 1, mech))
        n.put(n.mix(win, wall, gl), b.inputs['Base Color']); n.put(n.m('SUBTRACT', .82, n.m('MULTIPLY', win, .70)), b.inputs['Roughness']); n.put(n.m('MULTIPLY', win, .55), b.inputs['Metallic'])
        n.tilt(b, n.vec(n.m('FLOOR', n.m('DIVIDE', u, ww)), n.m('FLOOR', n.m('DIVIDE', p[2], 3.7)), r), .05)
        n.put(n.mix(n.m('FRACT', n.m('MULTIPLY', c, 13.)), (1.,.50,.17), (1.,.80,.52)), b.inputs['Emission Color'])
        n.put(n.m('MULTIPLY', n.m('MULTIPLY', n.m('MULTIPLY', win, n.step(c, .78)), n.m('ADD', .10, n.m('MULTIPLY', n.m('FRACT', n.m('MULTIPLY', c, 29.)), .38))), n.val('night')), b.inputs['Emission Strength'])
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
        e.energy = 8.2*k*lerp(.80, 1, warm) + .07*(1-k); e.color = tuple(lerp(a, b, warm) for a, b in zip((1.,.40,.14), (1.,.90,.74))) if k > .02 else (.55,.68,1.)
        for o in s.ctl['skyk']: o.default_value = .046*lerp(1.8, 1, warm)*smooth(-.16, .0, el)
        s.ctl['stars'][0].default_value = 1.1*s.night**4; s.ctl['cloud'][0].default_value = t*.16
        s.ccol.default_value = (*[lerp(lerp(a, b, day), g, gold*.8) for a, b, g in zip((.016,.018,.030), (.92,.93,.96), (.95,.47,.24))], 1)
        s.ncol.default_value = (.0035*s.night+.0005, .0065*s.night+.0008, .017*s.night+.001, 1); s.hcol.default_value = (.060*s.night + .10*gold, .034*s.night + .035*gold, .022*s.night, 1)
        s.haze = tuple(lerp(lerp(a, b, day), g, gold*.78) for a, b, g in zip((.016,.015,.026), (.33,.47,.66), (.90,.37,.12))); s.fog.default_value = (*s.haze, 1)

# ───── 장면 ─────
CR = [math.radians(a) for a in (30, 150, 270)]            # 날개 사이 방향(크레인 자리)
class Film:
    def __init__(s, lite=False):
        random.seed(4); bpy.ops.wm.read_factory_settings(use_empty=True); s.sc = bpy.context.scene
        s.M = Mats(); s.m = m = materials(s.M); s.sky = Sky()
        s.cam = obj('Cam', bpy.data.cameras.new('Cam')); s.sc.camera = s.cam; s.cam.data.clip_end = 60000; s.cam.data.clip_start = 1
        cm = bpy.data.materials.new('cloudshadow'); cm.use_nodes = True; n = NT(s.M, cm.node_tree); n.N.remove(n.N['Principled BSDF']); tb = n.N.new('ShaderNodeBsdfTransparent'); p = n.pos(); T = n.val('cshift')
        k = n.m('SUBTRACT', 1, n.m('MULTIPLY', n.rmp(n.noise(n.vec(n.m('ADD', p[0], T), n.m('ADD', p[1], n.m('MULTIPLY', T, .4))), .00085, 4.), .50, .60), n.val('cshade'))); n.L.new(n.vec(k, k, k), tb.inputs[0]); n.L.new(tb.outputs[0], n.N['Material Output'].inputs['Surface'])
        q = Mesh(); q.face([(-30000,-30000,0), (30000,-30000,0), (30000,30000,0), (-30000,30000,0)]); o = obj('clouds', q.build('clouds', [cm]), (0, 0, 1500)); o.visible_camera = o.visible_diffuse = o.visible_glossy = False
        s.exk = (1.5, 3., 0., 4.2); s.trs = 1.4; s.rgs = 1.25; s.hero = None; s.tower(); s.site(); s.cranes(); s.city(); s.fire()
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
        s.junk = []; R1 = random.Random(5)
        for f in range(NF):
            q = Mesh(); o = outline(s.rs[f], .22); n = len(o)
            for _ in range(5):
                i = R1.randrange(n); c = R1.random(); h = R1.choice((1.2, 1.2, FH-.5))
                for k in range(R1.randint(1, 3)):
                    a, b = o[(i+k) % n], o[(i+k+1) % n]; L = math.dist(a, b)
                    if L > 1: w = min(1, 9/L); b = (lerp(a[0], b[0], w), lerp(a[1], b[1], w)); q.wall([a, b], .45, .45+h, 0, c, False)
            o2 = outline(s.rs[f], -2.2)
            for _ in range(14): i = R1.randrange(len(o2)); a, b = o2[i], o2[(i+1) % len(o2)]; w = R1.random(); q.box(-R1.uniform(.5, 1.6), -.6, .42, R1.uniform(.5, 1.6), .6, .42+R1.uniform(.4, 1.9), R1.choice((1, 1, 2, 3)), rot=R1.random()*3, at=(lerp(a[0], b[0], w), lerp(a[1], b[1], w), 0))
            s.junk.append(obj('junk', q.build('junk', [m['tarp'], m['wood'], m['white'], m['rebar']]), (0, 0, f*FH)))
        s.scr = [obj('screen', cs[s.rs[0]][2]) for _ in range(3)]; s.scrm = [cs[r][2] for r in s.rs]
        s.sp = []                                                # 첨탑: 안에서 밀어 올리는 단
        for i, (z0, z1, r) in enumerate([(585, 628, 11.5), (612, 662, 8.8), (650, 704, 6.4), (694, 748, 4.4), (738, 790, 2.7), (780, 828, 1.25)]):
            a = Mesh(); h = z1 - z0
            if i < 3:
                for k in range(3): an = TAU*k/3 + math.pi/2; a.cyl(r*.42*math.cos(an), r*.42*math.sin(an), r*.62, 0, h - .9 - k*7, n=14)      # 가운데 통과 뚜껑 높이가 겹치면 검게 나온다
            a.cyl(0, 0, r*(.72 if i < 3 else 1), 0, h, n=16, r1=r*(.62 if i < 5 else .25)); s.sp.append((obj('spire', a.build('spire', [s.m['spire']])), z0, z1))
        a = Mesh(); a.cyl(0, 0, .8, 0, 1.8, n=8); s.tip = obj('tip', a.build('tip', [m['beacon']]))
        # 외부 승강기 마스트
        s.hoist = []
        for k in (0, 1):
            a = Mesh(); a.lattice((0,0,0), (0,0,FH), 2.2, FH, .16); me = a.build('mast', [m['yellow']]); an = CR[k] + .02
            s.hoist.append(([obj('mast', me, (21.5*math.cos(an), 21.5*math.sin(an), f*FH)) for f in range(NF)], an))
        a = Mesh(); a.box(-1.6, -3, 0, 1.6, 3, 4.5); cab = a.build('cab', [m['red']]); s.cab = [obj('cab', cab) for _ in range(4)]
    def cranes(s):
        m = s.m; mm = [m['yellow'], m['white'], m['dark'], m['lamp'], m['beacon'], m['red']]
        a = Mesh(); a.lattice((0,0,-46), (0,0,0), 3.0, 3.6, .26, 5); mast = a.build('cmast', mm)
        b = Mesh(); b.box(-10, -2, 0, 4, 2, .9, 0)
        for k in range(5): b.box(-11.4+k*.95, -2.3, -1.6, -10.6+k*.95, 2.3, 2.6, 2)                                 # 평형추 판
        b.box(-6, -1.5, .9, -2.2, 1.5, 3., 1); b.wheel(-1, 2., .8, -1.3, 1.3, 2); b.box(1, 2, .2, 3.8, 4., 2.9, 1); b.box(2.2, 1.95, 1.1, 3.9, 4.05, 2.5, 6); b.cyl(0, 0, 1.9, -1.2, 0, 2, n=14)
        for y in (-2, 2):
            b.beam((-10, y, 2.), (4, y, 2.), .05, 0); [b.beam((x, y, .9), (x, y, 2.), .05, 0) for x in range(-10, 5, 2)]; b.beam((2, y*.6, 1), (-6, y*.45, 13), .22, 0); b.beam((-9, y*.6, 1), (-6, y*.45, 13), .16, 0)
        for z in range(3, 13, 2): b.beam((lerp(2,-6,z/13), -1.1, z), (lerp(-9,-6,z/13), 1.1, z), .09, 0)
        b.cyl(-6, 0, .55, 13, 14.2, 4); b.box(0, -2.5, 1.6, .9, -2.1, 2.2, 3); body = b.build('cbody', mm+[m['cab']])
        j = Mesh(); j.lattice((0,0,0), (5,0,0), 1.4, 2.5, .17, 0); j.lattice((5,0,0), (46,0,0), 2.1, 2.3, .17, 0); j.lattice((46,0,0), (54,0,0), 1.3, 2., .14, 5)
        j.cyl(54, 0, .45, 0, 1.1, 4); j.wheel(53.6, -.5, .7, -.25, .25, 2); [j.beam((x,0,-1.4), (x+1.,0,-1.4), .35, 3) for x in (10, 32)]
        for y in (-.4, .4): j.beam((-4, y, 9), (52, y, 1.3), .05, 2)
        jib = j.build('cjib', mm)
        c = Mesh(); c.box(-.24, -.06, -1, -.12, .06, 0, 2); c.box(.12, -.06, -1, .24, .06, 0, 2); cab = c.build('cable', mm); l = Mesh(); [l.beam((-4.5, -.8+.22*(i%8), -.9+.24*(i//8)), (4.5, -.8+.22*(i%8), -.9+.24*(i//8)), .08, 0) for i in range(32)]; l.box(-.5, -.35, 2.7, .5, .35, 4.1, 5); [l.beam((x,y,0), (0,0,3), .05, 2) for x in (-3.2, 3.2) for y in (-.8, .8)]; load = l.build('load', [m['rebar'], m['white'], m['dark'], m['lamp'], m['beacon'], m['red']])
        s.cr = [{'mast': obj('m', mast), 'body': obj('b', body), 'jib': obj('j', jib), 'cable': obj('c', cab), 'tie': obj('t', cab), 'load': obj('l', load)} for _ in CR]
    def site(s):
        m = s.m
        # 지형: 중심은 극좌표 격자(굴착면을 매 프레임 갱신), 바깥은 사막
        rr = [0, 12, 24, 36, 48, 58, 68, 76] + list(np.arange(80, 122, 1.7)) + [125, 130, 137, 144, 152, 160, 170, 190, 220, 250, 300, 340, 470, 700, 1100, 2000, 4500, 12000, 45000]; nA = 300; v, f = [(0, 0, 0)], []
        for r in rr[1:]: v += [(r*math.cos(TAU*i/nA), r*math.sin(TAU*i/nA), 0) for i in range(nA)]
        f += [(0, 1+i, 1+(i+1)%nA) for i in range(nA)]
        for k in range(len(rr)-2): f += [(1+k*nA+i, 1+(k+1)*nA+i, 1+(k+1)*nA+(i+1)%nA, 1+k*nA+(i+1)%nA) for i in range(nA)]
        me = bpy.data.meshes.new('ground'); me.from_pydata(v, [], f); me.materials.append(m['ground']); me.polygons.foreach_set('use_smooth', [True]*len(f)); s.gme = me; s.grr, s.gnA = np.array(rr, float), nA; s.gv = np.array(v, np.float32); obj('ground', me)
        R = np.hypot(s.gv[:,0], s.gv[:,1]); A = np.arctan2(s.gv[:,1], s.gv[:,0]); ramp = np.exp(-((np.mod(A - 1.1 + np.pi, TAU) - np.pi)/.19)**4)
        w = 4.5*np.sin(A*3+1) + 2.5*np.sin(A*7) + 1.1*np.sin(A*31+2*np.sin(A*5)) + .7*np.sin(A*67+R*.3); s.gd = (.5*np.clip((112 + w - R)/8, 0, 1) + .5*np.clip((93 + w - R)/8, 0, 1))*(1-ramp) + ramp*np.clip((150 - R)/75, 0, 1); s.gspoil = np.exp(-((R-148)/13)**2)*np.clip(np.sin(A*5+.6)+.2, 0, 1)*9*(1-ramp); s.ang = A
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
        b = Mesh(); b.track(2.5, .55, -2.2, -1.4, 2, 4); b.track(2.5, .55, 1.4, 2.2, 2, 4); b.box(-1.3,-1.4,.5,1.3,1.4,1.1,2); b.cyl(0, 0, 1.1, 1.0, 1.4, 2, n=14)
        b.ext([(-2.2,1.4),(2.1,1.4),(2.1,2.),(.5,2.75),(-2.2,2.75)], -1.45, 1.45, 0); b.ext([(-3.1,1.5),(-2.2,1.35),(-2.2,2.75),(-2.8,2.6),(-3.1,2.2)], -1.45, 1.45, 2); b.box(-1.9, -1.5, 1.7, -.4, 1.5, 2.3, 2)
        b.ext([(.4,1.5),(2.2,1.5),(2.3,2.3),(1.9,3.35),(.4,3.35)], .35, 1.42, 1); b.ext([(.6,2.1),(2.33,2.1),(2.33,2.4),(1.95,3.2),(.6,3.2)], .3, 1.47, 5); b.cyl(-1.3, -.8, .09, 2.7, 3.6, 2, n=6); b.box(-1.8,-.5,2.75,-.6,.2,2.95,2); b.box(2.1,-1.2,2.,2.2,-.8,2.3,3)
        for y in (-1.4, .3): b.beam((-2, y, 3.3), (0, y, 3.3), .03, 0); [b.beam((x, y, 2.7), (x, y, 3.3), .03, 0) for x in (-2, -1, 0)]
        em = [m['yellow'], m['white'], m['dark'], m['lamp'], m['steel'], m['cab']]; body = b.build('exb', em)
        r = Mesh(); r.ext([(-.5,-1.),(.1,-1.1),(2.5,1.5),(5.5,1.55),(5.6,1.95),(2.3,2.35)], -.28, .28, 0); r.ext([(4.9,2.3),(5.6,2.1),(7.7,-1.3),(7.4,-1.5),(5.1,1.2)], -.22, .22, 0)
        r.ext([(7.1,-1.2),(7.9,-1.3),(8.1,-2.2),(7.3,-2.75),(6.5,-2.6),(6.75,-1.7)], -.62, .62, 2); [r.beam((6.5, y, -2.6), (6.05, y, -2.45), .07, 4) for y in (-.5, -.17, .17, .5)]
        for y in (-.42, .42): r.beam((.2, y, -1.2), (2.4, y, 1.5), .11, 4)
        r.beam((2.9,0,2.3), (5.,0,2.35), .10, 4); r.beam((5.6,0,1.6), (7.,0,-1.1), .09, 4); arm = r.build('exa', em)
        s.exc = [(obj('exb', body), obj('exa', arm), (lambda a: a + (-.62 if abs((a-1.1+math.pi) % TAU - math.pi) < .42 else 0))(q*TAU*.382), (24 if q % 3 == 0 else 46 if q % 3 == 1 else 68)+random.random()*10, random.random()*TAU) for q in range(12)]
        t = Mesh(); t.box(-4.1,-.5,.75,4.3,.5,1.15,2)
        for x in (-3.1, -1.8, 3.1): [t.wheel(x, .55, .55, y-.22, y+.22, 2, 14) or t.wheel(x, .55, .27, y-.25, y+.25, 1, 8) for y in (-1.1, 1.1)]
        t.ext([(-4.3,1.7),(-3.6,1.15),(1.7,1.15),(1.95,2.75),(2.9,2.9),(2.9,3.),(-4.3,2.75)], -1.35, 1.35, 0); t.blob(-1.3, 0, 2.6, 1.55, 4, rnd=random.Random(3), sq=.55, n=9); t.blob(.2, .1, 2.55, 1.2, 4, rnd=random.Random(5), sq=.6, n=9); [t.box(x, -1.42, 1.2, x+.14, 1.42, 2.7, 0) for x in (-3., -1.8, -.6, .6)]
        t.ext([(2.1,.8),(4.35,.8),(4.35,1.9),(4.0,2.75),(2.1,2.75)], -1.2, 1.2, 1); t.ext([(3.,1.85),(4.4,1.85),(4.05,2.6),(3.,2.6)], -1.23, 1.23, 5); t.box(4.3,-1.1,.9,4.42,-.65,1.2,3); t.box(4.3,.65,.9,4.42,1.1,1.2,3); t.box(4.2,-1.2,.5,4.5,1.2,.8,2)
        tm = [t.build('truck', [x, w, m['dark'], m['lamp'], m['dirt'], m['cab']]) for x, w in ((m['yellow'], m['white']), (m['red'], m['white']), (m['white'], m['blue']), (m['yellow'], m['yellow']))]
        s.trk = [(obj('truck', tm[i % 4]), random.random(), random.choice((1, -1))) for i in range(26)]
        d = Mesh(); d.track(3., .6, -2.4, -1.5, 2, 4); d.track(3., .6, 1.5, 2.4, 2, 4); d.ext([(-3.6,1.3),(2.6,1.3),(2.6,2.4),(.6,3.3),(-3.2,3.3),(-3.6,2.8)], -1.5, 1.5, 0); d.box(.8,.4,1.5,2.75,1.55,3.5,1); d.box(1.2,.35,2.2,2.8,1.6,3.3,5); d.box(-3.9,-1.5,1.4,-3.2,1.5,2.9,2)
        d.lattice((4,0,.4), (4,0,24), 1.0, 1.5, .10, 1); d.beam((-2,.6,3), (3.6,.4,17), .10, 4); d.beam((-2,-.6,3), (3.6,-.4,17), .10, 4); d.wheel(4.4, 24.4, .6, -.3, .3, 2); d.cyl(5.3,0,.18,1,25,4,n=8); d.cyl(5.3,0,.72,0,3.4,2,n=12); d.box(4.5,-.8,7,5.9,.8,9,0); d.beam((5.3,0,25), (4.4,0,25), .05, 2); d.box(3.7,-.3,20,4.3,.3,20.4,3)
        rig = d.build('rig', [m['yellow'], m['red'], m['dark'], m['lamp'], m['steel'], m['cab']]); s.rig = [obj('rig', rig) for _ in range(7)]
        # 작업자: 타임랩스라 몇 프레임마다 자리가 바뀐다
        w = Mesh(); w.box(-.16,-.2,0,.16,.2,.85,1); w.box(-.18,-.3,.85,.18,.3,1.5,0); w.box(-.11,-.11,1.5,.11,.11,1.7,2); w.cyl(0,0,.17,1.68,1.85,3,n=7); rw = random.Random(21); s.men = []
        s.menp = []
        for k in range(6):
            a = Mesh(); s.menp.append([])
            for i in range(110):
                g0 = i//6; ga = g0*2.4+k*.12; gr = 78*math.sqrt((g0+.5)/19); an, r0 = ga + rw.gauss(0, 3.4)/max(gr, 12), gr + rw.gauss(0, 3.); q = Mesh(); q.add(w); q.m = [4 if (x == 0 and i % 3 == 0) else x for x in q.m]; a.add(q, r0*math.cos(an), r0*math.sin(an), 0, rw.random()*TAU, 1.15); s.menp[-1].append((r0*math.cos(an), r0*math.sin(an)))
            s.men.append(obj('men', a.build('men', [m['vest'], m['blue'], m['skin'], m['white'], m['vest2']])))
        s.raftpoly = poly; s.menv = []
        for o in s.men: c = np.empty(len(o.data.vertices)*3, np.float32); o.data.vertices.foreach_get('co', c); s.menv.append(c.reshape(-1, 3))
        # 현장: 가설 사무소, 자재 더미, 조명탑
        k = Mesh(); mats = [m['white'], m['cont'], m['rebar'], m['yellow'], m['conc'], m['lamp'], m['dark'], m['red'], m['wood'], m['steel'], m['dirt'], m['cab'], m['tarp']]; R0 = random.Random(77)
        k2 = Mesh(); s.gzz = -24*s.gd + s.gspoil                  # 다 팠을 때의 지형: 파이거나 흙이 쌓이는 자리에는 되메운 뒤에만 자재를 둔다
        def zr(x, y, w, a=0, d=0): q = [s.gz(x+i*w*math.cos(a)-j*d*math.sin(a), y+i*w*math.sin(a)+j*d*math.cos(a)) for i in (-1,-.5,0,.5,1) for j in (-1,0,1)]; return min(q), max(q)
        def bars(q, L, nx, nz, r, mt):
            for i in range(nx*nz): q.beam((-L/2+R0.uniform(-.2,.2), (i%nx-nx/2)*r*2.1, .3+(i//nx)*r*2), (L/2+R0.uniform(-.2,.2), (i%nx-nx/2)*r*2.1, .3+(i//nx)*r*2), r, mt)
        for sec in range(26):                                 # 구덩이를 두른 야적장: 한 구역에 한 종류씩 줄 맞춰
            an = TAU*(sec+.5)/26
            if abs((an-1.1+math.pi) % TAU - math.pi) < .2: continue
            for ring in range(3):
                r = (146, 184, 262)[ring]; cx, cy, ro = r*math.cos(an), r*math.sin(an), an+math.pi/2; kind = R0.choice((0, 0, 1, 1, 2, 3, 4, 5, 6)) if ring < 2 else R0.choice((0, 0, 2, 5, 5, 6)); q = Mesh()
                if kind == 0:                                  # 컨테이너
                    for i in range(3):
                        for j in range(R0.randint(2, 4)):
                            for z in range(R0.choice((1, 1, 2))): q.box(-6.1, -1.22, z*2.6, 6.1, 1.22, z*2.6+2.59, 1, R0.random(), at=(-13+i*13+R0.uniform(-.4, .4), -6+j*2.9, 0))
                elif kind == 1:                                # 철근 다발
                    for i in range(3):
                        for j in range(4):
                            if R0.random() < .8: b0 = Mesh(); bars(b0, 11, 7, 3, .10, 2); q.add(b0, -13+i*13, -7+j*3.6, 0)
                elif kind == 2:                                # 현장 사무소
                    for j in range(2):
                        for z in range(2):
                            q.box(-15, -1.6, z*3, 15, 1.6, z*3+2.9, 0, at=(0, -4+j*8, 0)); [q.box(x, -1.66, z*3+1.1, x+1.3, 1.66, z*3+2.1, 11, at=(0, -4+j*8, 0)) for x in np.arange(-14, 14, 2.9)]
                        [q.box(x, -.6, 6, x+1.4, .6, 6.9, 6, at=(0, -4+j*8, 0)) for x in (-11, -3, 5, 11)]
                elif kind == 3:                                # 거푸집과 목재
                    for i in range(6):
                        for j in range(4): h = R0.uniform(.5, 2.2); q.box(-2.4, -1.2, .15, 2.4, 1.2, h, R0.choice((8, 8, 3, 12)), R0.random(), at=(-17+i*6.6, -7+j*4, 0), rot=R0.uniform(-.06, .06))
                elif kind == 4:                                # 관
                    for i in range(2):
                        for j in range(5):
                            for z in range(3-(j > 2)): a0 = -7+i*14; q.ext([(0, 0)]*3, 0, 0, 9); q.wheel(j*1.7+(z % 2)*.85-3, .8+z*1.45, .8, a0-5.5, a0+5.5, 9 if i else 4, 12)
                elif kind == 5:                                # 주차된 차
                    for i in range(12):
                        for j in range(2):
                            if R0.random() < .8: c0 = R0.random(); q.box(-.95, -2.3, .35, .95, 2.3, 1.05, 1 if c0 > .6 else 0, c0, at=(-17+i*2.9, -4+j*7, 0)); q.box(-.8, -1.2, 1.05, .8, 1.1, 1.65, 11, at=(-17+i*2.9, -4+j*7, 0))
                else:                                          # 흙더미
                    for i in range(3):
                        y0, rr = R0.uniform(-3, 3), R0.uniform(6, 9); Mesh().blob(0, 0, 0, rr, 10, rnd=R0, sq=.55, n=13)      # (난수 순서 유지)
                        pz = rr*31+sec*7; lob = lambda b: 1+.09*math.sin(2*b+pz)+.05*math.sin(5*b+pz*2)+.025*math.sin(11*b+pz*3)
                        def pt(j, b): u = j/16; w = rr*u*lob(b); return (-12+i*11+w*math.cos(b), y0+w*math.sin(b), max(-.3, rr*.52*(1-u)**1.0*(1-.35*math.exp(-(u/.16)**2))+.20*math.sin(b*7+u*9+pz)*u*(1-u)*2+.12*math.sin(b*17+u*23+pz)*(1-u)-(.3 if j == 16 else 0)))
                        for j in range(16):
                            for b in range(56): b0, b1 = TAU*b/56, TAU*(b+1)/56; q.face([pt(j, b0), pt(j+1, b0), pt(j+1, b1)] + ([pt(j, b1)] if j else []), None, 10, .5)
                lo, hi = zr(cx, cy, 18, ro, 8); (k if lo > -.35 and hi < .6 else k2).add(q, cx, cy, 0, ro)
        for i in range(150):                                  # 가설 울타리
            a0, a1 = TAU*i/150, TAU*(i+.96)/150; k.face([(300*math.cos(a0),300*math.sin(a0),0), (300*math.cos(a1),300*math.sin(a1),0), (300*math.cos(a1),300*math.sin(a1),2.6), (300*math.cos(a0),300*math.sin(a0),2.6)], [(0,0),(12,0),(12,2.6),(0,2.6)], 0 if i % 9 else 12, .5)
        for i in range(14):
            an = TAU*(i+.5)/14; rt = next((q for q in (112, 117, 122, 127, 165) if zr(q*math.cos(an), q*math.sin(an), 3, 0, 3)[0] > -.4 and zr(q*math.cos(an), q*math.sin(an), 3, 0, 3)[1] < 1.2), 165); x, y = rt*math.cos(an), rt*math.sin(an); s.towers = getattr(s, 'towers', []) + [(x, y)]; k.lattice((x,y,0), (x,y,19), 1.1, 3, .12, 6); [k.box(-1.7+.9*(j%4), .5, 18.2+1.*(j//4), -1.+.9*(j%4), .8, 18.9+1.*(j//4), 5, rot=an+math.pi/2, at=(x, y, 0)) for j in range(8)]; k.box(-1.9, .2, 18, 1.9, .5, 20.2, 6, rot=an+math.pi/2, at=(x, y, 0)); k.box(-1.2, -1.2, 0, 1.2, 1.2, .8, 4, rot=an, at=(x, y, 0))
        s.clutter = obj('clutter', k.build('clutter', mats)); s.clutter2 = obj('clutter2', k2.build('clutter2', mats))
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
        s.ptree = []
        for i in range(1500):
            an, r = random.random()*TAU, random.uniform(98, 455); x, y = r*math.cos(an), r*math.sin(an)
            if lk.buffer(8).contains(Point(x, y)): continue
            s.ptree.append((x, y, random.uniform(.8, 1.5)))
            if i % 4 == 0: e.cyl(x+5, y, .45, 5.5, 6.4, 5, n=5)
        R3 = random.Random(2)
        for x, y, k in s.ptree: q = Mesh(); q.cyl(0, 0, .22, 0, 4, 4, n=5); q.blob(0, 0, 5.4, 2.7, 2, rnd=R3); q.blob(1.3, .6, 4.6, 1.9, 2, rnd=R3); e.add(q, x, y, 0, R3.random()*TAU, k)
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
        for i in range(240):                                  # 순환도로: 이음새 없이 이어 붙인다
            u, v = TAU*i/240, TAU*(i+1)/240; a.face([(509*math.cos(u),509*math.sin(u),.65), (509*math.cos(v),509*math.sin(v),.65), (531*math.cos(v),531*math.sin(v),.65), (531*math.cos(u),531*math.sin(u),.65)][::-1], [(1,520*u),(1,520*v),(-1,520*v),(-1,520*u)][::-1])
        obj('roads', a.build('roads', [m['road']]))
        far = Mesh(); R2 = random.Random(12)
        def shape(w, l, k, sc=1.):
            w, l = w*sc, l*sc
            if k == 1: return list(box(-w/2, -l/2, w/2, l/2).buffer(-w*.28).buffer(w*.28, 4).exterior.coords[:-1])[::-1]        # 모서리가 둥근 탑
            if k == 2: c = w*.24; return [(-w/2+c,-l/2),(w/2-c,-l/2),(w/2,-l/2+c),(w/2,l/2-c),(w/2-c,l/2),(-w/2+c,l/2),(-w/2,l/2-c),(-w/2,-l/2+c)]
            return [(-w/2,-l/2),(w/2,-l/2),(w/2,l/2),(-w/2,l/2)]
        def bld(ms, x, y, w, l, h, r, detail):
            q = Mesh(); k = R2.choice((0, 0, 1, 2)) if h > 60 else 0; P = shape(w, l, k)
            if h > 60:
                if detail: q.box(-w*.8, -l*.75, 0, w*.8, l*.75, R2.uniform(8, 16), 0, (r*3) % 1)                                     # 저층부
                st = R2.random(); lv = [(1., h)] if st < .45 else [(1., h*.72), (.82, h*.9), (.6, h)] if st < .8 else [(1., h*.86), (.7, h)]; z0 = 0.
                for sc, z1 in lv: q.prism(shape(w, l, k, sc), z0, z1, 0, r); z0 = z1
                sc = lv[-1][0]; q.box(-w*sc*.28, -l*sc*.28, h, w*sc*.28, l*sc*.28, h+5, 0, r)
                if st > .62: q.cyl(0, 0, .9, h+4, h*1.16+10, 0, r, n=5, r1=.25)
                if st < .3: [q.box(sx*w*.5-.5, -l*.16, 0, sx*w*.5+.5, l*.16, h+7, 0, (r+.4) % 1) for sx in (-1, 1)]
            else:
                q.wall(P, 0, h+1., 0, r); q.cap(P, h, 0, r)
                if R2.random() > .55: q.box(-w/2, -l/2, h+1., -w*.05, l/2, h*R2.uniform(1.2, 1.7)+2, 0, r)
                if detail:
                    for _ in range(R2.randint(2, 5)): a0, b0 = R2.uniform(-w*.4, w*.32), R2.uniform(-l*.4, l*.32); q.box(a0, b0, h, a0+R2.uniform(1.5, 5), b0+R2.uniform(1.5, 4), h+R2.uniform(1.2, 3.2), 0, R2.random())
            ms.add(q, x, y)
        ok = lambda x, y, g: math.hypot(x, y) > 555+g and min(abs(y-760)-31, abs(y-860)-12, *(abs(y-q)-13 for q in (-560,-1300,1500,2300)), *(abs(x-q)-12 for q in (-1900,-1250,-620,620,1250,1900))) > g
        tr = [Mesh() for _ in range(4)]                       # 나무
        for i, q in enumerate(tr): q.cyl(0, 0, .22, 0, 4, 1, n=5); q.blob(0, 0, 5.4, 2.7, 0, rnd=R2); q.blob(1.4, .6, 4.6, 1.9, 0, rnd=R2); q.blob(-1.1, -1., 4.8, 2., 0, rnd=R2)
        s.tr = tr; tm = Mesh(); nx, ny = int(6900/BX), int(6900/BY)
        for ix in range(-nx, nx):                             # 블록마다 필지를 나눠 짓는다
            for iy in range(-ny, ny):
                cx, cy = (ix+.5)*BX, (iy+.5)*BY; d = math.hypot(cx, cy)
                if cy > 3900 or d > 6900: continue
                strip = math.exp(-((cy-800)/260)**2); dens = lerp(.80, .34, clamp(d/6900)); hub = R2.random() < .10+.5*strip; near2 = d < 2600
                nu, nv = R2.choice(((3, 2), (3, 2), (2, 2), (4, 2), (2, 1)))
                if hub: nu, nv = 2, 1
                for a in range(nu):
                    for b in range(nv):
                        if R2.random() > dens: continue
                        cw, cl_ = (BX-22)/nu, (BY-22)/nv; x = cx-(BX-22)/2+cw*(a+.5); y = cy-(BY-22)/2+cl_*(b+.5); da = abs((math.degrees(math.atan2(y, x)) - 5 + 180) % 360 - 180)
                        h = (R2.uniform(50, 120)+strip*R2.random()**1.6*220) if hub and R2.random() < .7 else R2.uniform(6, 26)+8*R2.random()**4*8
                        if da < 34 and d < 1700: h = min(h, 45)
                        w, l = (R2.uniform(24, 38), R2.uniform(24, 40)) if h > 60 else (cw*R2.uniform(.5, .86), cl_*R2.uniform(.45, .82))
                        if not ok(x, y, max(w, l)*.62): continue
                        bld(far, x, y, w, l, h, R2.random(), near2)
                if near2:
                    for _ in range(R2.randint(0, 9)):
                        e = R2.choice((-1, 1)); x, y = (cx+e*(BX/2-11), cy+R2.uniform(-.44, .44)*BY) if R2.random() < .5 else (cx+R2.uniform(-.44, .44)*BX, cy+e*(BY/2-11))
                        if ok(x, y, 4): tm.add(R2.choice(tr), x, y, 0, R2.random()*TAU, R2.uniform(.8, 1.5))
        obj('far', far.build('far', [m['city']])); obj('trees', tm.build('trees', [m['green'], m['dark']])); s.grow = []; n = 0
        while n < 90:                                          # 함께 올라가는 다운타운
            r = random.uniform(600, 1500); an = random.random()*TAU; x, y = (math.floor(r*math.cos(an)/BX)+.5)*BX, (math.floor(r*math.sin(an)/BY)+.5)*BY; n += 1
            if not ok(x, y, 28) or any(math.hypot(x-o[0], y-o[1]) < 62 for o in near): continue
            near.append((x, y)); ms = Mesh(); an = math.atan2(y, x); da = (math.degrees(an) - 5 + 180) % 360 - 180; h = random.uniform(75, 235) * (1.15 if random.random() > .8 else 1) * (.22 if abs(da) < 34 else 1); w = random.uniform(26, 38); bld(ms, 0, 0, w, w*random.uniform(.8, 1.3), h, random.random(), True); s.grow.append((obj('grow', ms.build('grow', [m['city']]), (x, y, 0)), random.uniform(7, 19), random.uniform(2.5, 6)))
        sm = Mesh(); sm.face([(-45000, 4300, 1.5), (45000, 4300, 1.5), (45000, 45000, 1.5), (-45000, 45000, 1.5)]); obj('sea', sm.build('sea', [m['sea']]))
    def fire(s):
        s.fw = []; rnd = random.Random(8)
        for i in range(30):
            t0 = 27.0 + i*.098 + rnd.random()*.12; an = rnd.random()*TAU; r = rnd.uniform(35, 150); z = rnd.uniform(330, 900); s.fw.append((t0, Vector((r*math.cos(an), r*math.sin(an), z)), rnd.uniform(55, 105), i % 4, i, obj('fw', bpy.data.meshes.new('fw'))))
        s.fl = [bpy.data.lights.new('FL', 'POINT') for _ in range(2)]; s.flo = [obj('FL', l) for l in s.fl]
        for l in s.fl: l.shadow_soft_size = 25
    def show(s, o, v): o.hide_render = o.hide_viewport = not v
    def gz(s, x, y):                                              # 이번 프레임의 지면 높이(극좌표 격자 보간)
        r = math.hypot(x, y); k = max(1, min(len(s.grr)-2, int(np.searchsorted(s.grr, r)) - 1)); u = clamp((r-s.grr[k])/(s.grr[k+1]-s.grr[k])); a = (math.atan2(y, x) % TAU)/TAU*s.gnA; i = int(a) % s.gnA; w = a - int(a); j = (i+1) % s.gnA
        g = lambda k, i: float(s.gzz[1+(k-1)*s.gnA+i]); return lerp(lerp(g(k, i), g(k, j), w), lerp(g(k+1, i), g(k+1, j), w), u)
    def set(s, t):
        V = s.show; F, G, Z = floors(t), skin(t), height(t); sky = s.sky; sky.set(t); ng = sky.night; ctl = s.M.ctl
        def C(k, v): [setattr(o, 'default_value', v) for o in ctl.get(k, [])]
        show = smooth(26.2, 27.4, t); C('night', ng); C('lit', .42*smooth(9, 24, t)); C('show', show*.30); C('wave', -t*5.5); C('tick', float(int(t*9))); C('beacon', 2 + 22*ng*(math.sin(t*9) > -.2)); C('traffic', t*260.); C('time', t*2.4); C('cshift', t*620.); C('cshade', .72*smooth(.12, .4, sky.el)*(keys([(4.7, .2), (4.76, .2), (4.95, 1)], t) if 4.7 < t < 4.95 else 1))
        s.M.hazecol.default_value = (*sky.haze, 1); s.M.hazestr.default_value = 1; s.M.dens.default_value = 1/lerp(14000, 9500, ng)
        # 굴착 → 되메우기
        fill = .84*smooth(4.6, 5.9, t) + .16*smooth(7.4, 9.6, t); rough = .9*np.sin(s.gv[:,0]*.09+1)*np.sin(s.gv[:,1]*.11)*(1-smooth(1.8, 3, t))*s.gd; jag = float(np.clip(1.25*smooth(-2.2, 2.6, t) - .12, 0, 1)); z = (rough - 24*s.gd*jag)*(1-fill) + s.gspoil*smooth(-1, 2.4, t)*(1-fill); bot = -24*(1-fill)
        s.gzz = z; co = s.gv.copy(); co[:,2] = z - (3. if t > 19.6 else 0)*0; s.gme.vertices.foreach_set('co', co.ravel()); s.gme.update()
        pz = -24*float(np.clip(1.25*smooth(-2.2, 2.6, t)-.12, 0, 1))*(1-fill)
        for i, (o, p) in enumerate(s.piles): k = smooth(0, .22, t - T_PILE - i/194*1.35); V(o, k > 0 and t < T_UP-.15); o.location = (*p, pz + 1.6*k - 5*(1-k))
        k = smooth(T_RAFT-.2, T_RAFT+.2, t); V(s.cage, k > 0 and t < T_UP+.4); s.cage.location = (0, 0, pz+.2); s.cage.scale = (1, 1, max(k, .01)); k = smooth(T_RAFT+.35, T_UP-.1, t); V(s.raft, k > .01 and t < 11); s.raft.location = (0, 0, float(-24*(1-fill))); s.raft.scale = (1, 1, max(k, .01))
        zf = pz + (3.75*smooth(T_RAFT+.35, T_UP-.1, t) if t > T_RAFT else .05)
        for i, o in enumerate(s.men): V(o, i == int(t*8) % 6 and t < T_UP+.5); o.location = (0, 0, zf); o.rotation_euler = (0, 0, int(t*8)//6*1.7)
        if T_RAFT+.35 < t < T_UP+.5:                              # 기초판 위 사람만 판 높이에, 나머지는 땅에 세운다
            i = int(t*8) % 6; ra = int(t*8)//6*1.7; cs, sn = math.cos(ra), math.sin(ra); c = s.menv[i].copy(); n = len(c)//len(s.menp[i])
            for j, (x, y) in enumerate(s.menp[i]):
                X, Y = x*cs-y*sn, x*sn+y*cs
                if not s.raftpoly.buffer(.3).contains(Point(X, Y)): c[j*n:(j+1)*n, 2] += s.gz(X, Y) + .05 - zf
            s.men[i].data.vertices.foreach_set('co', c.ravel()); s.men[i].data.update()
        # 골조는 기초판(-13.3m)에서 출발해 지상 0층으로: 앞의 몇 층은 지하
        
        for i in range(NF):
            on = i < F; gl = i < G; V(s.st[i], on and i >= G-1); V(s.co[i], i < min(NF, F+4) and F > 0 and i >= G-1); V(s.gl[i], gl); V(s.junk[i], i < F-1 and i >= G)
        top = int(min(NF-1, max(0, F-1)))
        k = F - int(F)                                        # 지금 올라가는 층은 아래에서 자란다
        for i in range(NF):
            s.st[i].scale = (1, 1, clamp(F - i, .12, 1)); s.co[i].scale = (1, 1, clamp(F + 4 - i, .1, 1))
        for i in range(NF): s.gl[i].scale = (1, 1, clamp(G - i, .05, 1))
        for i, o in enumerate(s.scr): V(o, 0 < F and F - 2.2 + i > -1 and t < T_TOP + .25); o.scale = (1, 1, 1-.95*smooth(T_TOP, T_TOP+.25, t)); o.data = s.scrm[int(clamp(math.floor(F - 2.2 + i), 0, NF-1))]; o.location = (0, 0, (F - 2.2 + i*1.0)*FH)  # 막마다 자기 높이의 층 폭을 따른다
        tip = NF*FH
        for i, (o, z0, z1) in enumerate(s.sp):
            a = lerp(T_TOP-.1, T_SPIRE, i/6.4); k = smooth(a, a+.95, t); V(o, k > .01); o.location = (0, 0, lerp(570, z0, k)); o.scale = (1, 1, max(.05, k)); tip = max(tip, o.location.z + (z1-z0)*k) if k > .01 else tip
        s.tip.location = (0, 0, tip); s.ztip = tip; s.itip = max([i for i, (o, z0, z1) in enumerate(s.sp) if not o.hide_render and abs(o.location.z+(z1-z0)*o.scale[2]-tip) < .01], default=-1); V(s.tip, s.itip == 5); s.H = max(0., Z)
        for j, (ms, an) in enumerate(s.hoist):
            for i, o in enumerate(ms): V(o, i < F-1 and t < lerp(24.2, 21.2, i/NF))
        for i, o in enumerate(s.cab):
            an = s.hoist[i % 2][1]; V(o, F > 12 and t < 22.5); o.scale = (1, 1, max(.03, smooth(12, 15, F))); z = (.5+.5*math.sin(t*(1.7+.3*i)+i*1.9))*(F-6)*FH*smooth(14, 26, F); r = 21.5; side = 3.1 if i > 1 else -3.1; o.location = (r*math.cos(an)-side*math.sin(an), r*math.sin(an)+side*math.cos(an), max(0, z)); o.rotation_euler = (0, 0, an+math.pi/2)
        # 크레인
        for i, (c, an) in enumerate(zip(s.cr, CR)):
            ta = T_UP-.75 + .2*i; km = smooth(ta, ta+.36, t); te = 23.9 - .35*i; kj = smooth(ta+.3, ta+.66, t)*(1-smooth(te-.6, te-.3, t)); on = ta < t < te; r = lerp(24, 13.5, smooth(9, 19, t)); hz = max(4, F*FH + 27 + 9*i + (22*smooth(T_TOP, 22, t) if i == 0 else 0)); hz = lerp(bot+1.5, hz, km) - 60*smooth(te-.3, te, t); x, y = r*math.cos(an), r*math.sin(an)
            for n_, o in c.items(): V(o, on and (n_ == 'mast' or kj > (.02 if n_ in ('body', 'jib', 'tie') else .98)))   # 기둥 → 팔 → 자재 순서로 조립
            sl = an + .9*math.sin(t*1.25+i*2.1) + .5*math.sin(t*2.3+i); lf = math.radians(48 + 14*math.sin(t*1.1+i*1.7)); u = Vector((math.cos(sl), math.sin(sl), 0)); p = Vector((x, y, hz)); LJ = 54*max(kj, .02); tp = p + u*(3 + LJ*math.cos(lf)) + Vector((0, 0, 1.5+LJ*math.sin(lf)))
            c['mast'].location = c['body'].location = p; c['mast'].scale = (1, 1, clamp((hz - bot + 1)/46, 1 if km >= 1 else .03, 1.75)); c['body'].rotation_euler = (0, 0, sl); c['jib'].location = p + u*3 + Vector((0,0,1.5)); c['jib'].rotation_euler = (0, -lf, sl); c['jib'].scale[0] = LJ/54
            L = 22 + 26*(.5+.5*math.sin(t*2.6+i*2)); c['cable'].location = tp; c['cable'].scale = (1, 1, L); c['load'].location = tp - Vector((0, 0, L+3)); c['load'].rotation_euler = (0, 0, sl+t)
            ap = p - u*(6 if s.hero is None else 2.4) + Vector((0, 0, 13 if s.hero is None else 11)); d = ap - tp; c['tie'].location = ap; c['tie'].scale = (*((1, 1) if s.hero is None else (1.8, .45)), d.length); c['tie'].rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        # 장비
        for i, (b, a, p0, r, h) in enumerate(s.exc):
            V(b, t < T_PILE-.5 + .16*i); V(a, t < T_PILE-.5 + .16*i); an = p0 + .16*math.sin(t*.9+i); r2 = r + 6*math.sin(t*.7+i); x, y = r2*math.cos(an), r2*math.sin(an); zz = -24*jag; sw = h + 1.5*math.sin(t*4+i*2)
            k, ax, ay, az = s.exk
            for o in (b, a): o.scale = (k,)*3
            b.location = (x, y, zz); b.rotation_euler = (0, 0, sw); a.location = (x+ax*math.cos(sw), y+ax*math.sin(sw), zz+az); a.rotation_euler = (0, (.45 if s.hero is None else .16)*math.sin(t*6.5+i), sw)
        for i, (o, p0, dr) in enumerate(s.trk):
            V(o, t < 19.6); q = (p0 + dr*t*.05) % 1; pit = 0.
            if i < 9 and t < 9.1:                                 # 경사로를 오르내린다. 양 끝에서 U턴하는 닫힌 길이라 중간에 사라지지 않는다
                w = 6.5; r0, r1 = 66., 206.; l = r1-r0; c = math.pi*w; d = (i/9*2*(l+c) + t*38.4) % (2*(l+c))
                if d < l: r, y, hd = r0+d, w, 0.
                elif d < l+c: k = (d-l)/w; r, y, hd = r1+w*math.sin(k), w*math.cos(k), -k
                elif d < 2*l+c: r, y, hd = r1-(d-l-c), -w, -math.pi
                else: k = (d-2*l-c)/w; r, y, hd = r0-w*math.sin(k), -w*math.cos(k), -math.pi-k
                zz = -24*clamp((150-r)/75)*float(np.clip(1.25*smooth(-2.2, 2.6, t)-.1, 0, 1))*(1-fill); pit = (math.atan(.32*jag*(1-fill)) if 75 < r < 150 else 0)*(-1 if y > 0 else 1); an = 1.1 + math.atan2(y, r); r = math.hypot(r, y); hd += 1.1
            else: r = 236 + 12*(i % 3) + (0 if dr > 0 else 44); an = q*TAU; zz = 0; hd = an + dr*math.pi/2
            o.location = (r*math.cos(an), r*math.sin(an), zz+.2); o.rotation_euler = (0, pit, hd); o.scale = (s.trs,)*3
        for i, o in enumerate(s.rig):
            V(o, T_PILE-.6 < t < T_RAFT+.1); q = s.piles[min(193, int(clamp((t-T_PILE)/1.35)*193*.9 + i*3) if i < 4 else (i*37) % 194)][1]; o.location = (q[0]-7+i*2.2, q[1]+4*(i % 3), pz); o.scale = (s.rgs,)*3; o.rotation_euler = (0, 0, i*.9+.3*math.sin(t*2+i))
        V(s.clutter, t < 19.6); V(s.clutter2, 9.8 < t < 19.6); V(s.park, t >= 19.6)               # 카메라가 꼭대기를 볼 때 교체
        for o, a, d in s.grow: k = smooth(a-d/2, a+d/2, t); V(o, k > .01); o.scale = (1, 1, max(k, .01))
        # 밤 조명
        for i, o in enumerate(s.flood):
            o.data.energy = ng*(1.1e5 if t < T_UP+1 else 3.5e4)*(t < 23.5); a = CR[i]; o.location = (62*math.cos(a), 62*math.sin(a), 34) if t < T_UP+1 else (44*math.cos(a), 44*math.sin(a), F*FH+30)
        for o in s.up: o.data.energy = 1.6e6*show
        if s.hero: s.hero(t)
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
    c.max_bounces = 3; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 0; c.transparent_max_bounces = 4; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 3; c.sample_clamp_direct = 12
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - High Contrast'
    except TypeError: pass
