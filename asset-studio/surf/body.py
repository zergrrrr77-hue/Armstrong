"""몸을 맨살, 보드쇼츠, 머리, 손, 발로 나누고 게임용 밀도로 줄인 뒤 머리카락을 붙인다."""
import gzip, json, os
import numpy as np
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from rig import BI, BONES, norm
from human import DATA
from sheet import _islands
import flair

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
CROWN = np.array([0, 1.712, -.030])      # 가마. 머릿결이 여기서 퍼진다
WHORL = norm(np.array([0, .94, -.34]))
TRIS = dict(skin=4100, shorts=1700, head=4900, hand=1250, foot=680)   # skin, hand, foot은 왼쪽 절반
HAIRLINE = np.array([[0, 1.676], [18, 1.678], [34, 1.684], [46, 1.668], [56, 1.640], [63, 1.608], [68, 1.572], [73, 1.572], [78, 1.612], [86, 1.622], [95, 1.612], [103, 1.580], [116, 1.548], [132, 1.530], [150, 1.520], [180, 1.514]])


def hairline(p):
    """머리선에서 안쪽(위)으로 얼마나 들어갔는지(m)"""
    a = np.degrees(np.arctan2(np.abs(p[:, 0]), p[:, 2] - .035)); return p[:, 1] - np.interp(a, HAIRLINE[:, 0], HAIRLINE[:, 1])


class Src:
    """원본 표면에서 가중치, 법선, 칠하기용 가면을 옮겨 온다."""
    def __init__(s, H):
        f = H.f[H.groups == 'body']; s.f, s.v = f, H.v; n = np.zeros_like(H.v); q = H.v[f]; fn = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
        for i in range(4): np.add.at(n, f[:, i], fn)
        s.n = norm(n); mask = {}
        for k in ('lips', 'eyelids', 'scalp'):
            ids = np.array([int(i) for i in json.load(gzip.open(f'{DATA}/uv_layers/{k}_solid.json.gz'))]); m = np.zeros(len(H.v)); m[np.unique(H.f[ids])] = 1; mask[k] = m
        q = H.canon(H.v); e = np.hypot((q[:, 2] - .046) / .022, (q[:, 1] - 1.583) / .037); ear = ss(1.12, .92, e) * (np.abs(q[:, 0]) > .06)
        s.A = np.stack([mask['lips'], mask['eyelids'], ear], 1); s.S = H.S
        s.tri = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); s.bvh = BVHTree.FromPolygons([Vector(x) for x in H.v], s.tri.tolist())

    def at(s, pts, sides=None):
        """→ 가중치, 가면"""
        W, A = np.zeros((len(pts), s.S.shape[1])), np.zeros((len(pts), s.A.shape[1]))
        for i, p in enumerate(pts):
            q, _, j, _ = s.bvh.find_nearest(Vector(p)); t = s.tri[j]; a, b, c = s.v[t]; e, g, r = b - a, c - a, np.array(q) - a
            M = np.array([[e @ e, e @ g], [e @ g, g @ g]]); u = np.linalg.lstsq(M, np.array([r @ e, r @ g]), rcond=None)[0]; w = np.clip([1 - u.sum(), *u], 0, 1); w /= w.sum(); W[i], A[i] = w @ s.S[t], w @ s.A[t]
        return W, A


def _bm(v, f, vt, ft):
    use, inv = np.unique(f, return_inverse=True); f = inv.reshape(f.shape); b = bmesh.new(); vs = [b.verts.new(x) for x in v[use]]; l = b.loops.layers.uv.new('uv')
    for q, t in zip(f, ft):
        k = [i for i in range(4) if q[i] != q[(i + 1) % 4]]
        try: face = b.faces.new([vs[q[i]] for i in k])
        except ValueError: continue
        for c, i in zip(face.loops, k): c[l].uv = vt[t[i]]
    b.normal_update(); return b


def _cut(b, co, no, keep, where):
    """평면으로 자르고 keep쪽(+1이면 법선 방향)만 남긴다. where: 평면이 닿아도 되는 면"""
    fs = [f for f in b.faces if where(f.calc_center_median())]; geom = list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts}) + fs
    bmesh.ops.bisect_plane(b, geom=geom, plane_co=Vector(co), plane_no=Vector(no), dist=1e-5, clear_outer=keep < 0, clear_inner=keep > 0)


def _arrays(b):
    b.verts.index_update(); l = b.loops.layers.uv[0]; v = np.array([x.co[:] for x in b.verts]); F, UV = [], []
    for f in b.faces: F.append([x.vert.index for x in f.loops]); UV.append([x[l].uv[:] for x in f.loops])
    return v, F, UV


def _decimate(b, tris, sym=True, lock=False):
    """lock이면 가장자리 점을 그대로 둔다. 같은 평면에서 자른 이웃 부위와 틈 없이 맞는다."""
    me = bpy.data.meshes.new('d'); b.verts.index_update(); b.to_mesh(me); ob = bpy.data.objects.new('d', me); bpy.context.collection.objects.link(ob)
    t = ob.modifiers.new('t', 'TRIANGULATE'); n = sum(len(f.verts) - 2 for f in b.faces); m = ob.modifiers.new('m', 'DECIMATE'); m.ratio = min(1, tris / n); m.use_symmetry = sym; m.symmetry_axis = 'X'
    if lock: g = ob.vertex_groups.new(name='k'); rim = {v.index for v in b.verts if v.is_boundary}; g.add([v.index for v in b.verts if v.index not in rim], 1, 'REPLACE'); g.add(list(rim), 0, 'REPLACE'); m.vertex_group = 'k'; m.vertex_group_factor = 1
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); r = bmesh.new(); r.from_mesh(ev); bmesh.ops.triangulate(r, faces=r.faces); r.normal_update(); return r


def _smooth_normals(b):
    v, F, _ = _arrays(b); n = np.zeros_like(v)
    for f in F:
        for i in range(1, len(f) - 1):
            c = np.cross(v[f[i]] - v[f[0]], v[f[i + 1]] - v[f[0]]); n[f[0]] += c; n[f[i]] += c; n[f[i + 1]] += c
    return norm(n)


def _surface(b, fine, normals):
    """줄인 메시의 법선은 줄이기 전 표면에서 가져온다."""
    v, F, _ = _arrays(fine); T = [[f[0], f[i], f[i + 1]] for f in F for i in range(1, len(f) - 1)]; tree = BVHTree.FromPolygons([Vector(x) for x in v], T); own = _smooth_normals(b); out = []
    for i, x in enumerate(b.verts):
        q, _, j, _ = tree.find_nearest(x.co); t = T[j]; d = np.linalg.norm(v[t] - np.array(q), axis=1); w = 1 / (d + 1e-5); n = norm((normals[t] * w[:, None]).sum(0) / w.sum()); out.append(n if n @ own[i] > .3 else own[i])
    return np.array(out)


def _lap(v, F):
    from scipy.sparse import coo_matrix, diags
    E = {(min(a, b), max(a, b)) for f in F for a, b in zip(f, f[1:] + f[:1])}; E = np.array(list(E)); i = np.concatenate([E[:, 0], E[:, 1]]); j = np.concatenate([E[:, 1], E[:, 0]]); M = coo_matrix((np.ones(len(i)), (i, j)), shape=(len(v),) * 2).tocsr(); return diags(1 / np.maximum(np.asarray(M.sum(1)).ravel(), 1)) @ M


def shorts(H, waist, wn, hem):
    """보드쇼츠: 엉덩이와 허벅지 사이의 골을 메우고, 밑단으로 갈수록 다리에서 뜬다."""
    k = H.groups == 'body'; f, ft = H.f[k], H.ft[k]; far = H.v[f].mean(1); b = _bm(H.v, f[(far[:, 1] < waist[1] + .1) & (far[:, 1] > hem - .1) & (np.abs(far[:, 0]) < .28)], H.vt, ft[(far[:, 1] < waist[1] + .1) & (far[:, 1] > hem - .1) & (np.abs(far[:, 0]) < .28)])
    _cut(b, waist, wn, -1, lambda c: c.y > waist[1] - .1); _cut(b, [0, hem, 0], [0, 1, 0], 1, lambda c: c.y < hem + .1); bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=1, use_grid_fill=True, smooth=0); v, F, _ = _arrays(b); L = _lap(v, F); rim = np.zeros(len(v), bool); rim[[x.index for x in b.verts if x.is_boundary]] = True
    def nrm(v):
        for x, p in zip(b.verts, v): x.co = p
        b.normal_update(); return np.array([x.normal[:] for x in b.verts])
    for it in range(60):   # 오목한 곳만 메운다
        n = nrm(v); d = L @ v - v; dn = (d * n).sum(1, keepdims=True); v = v + (np.where(dn > 0, dn * n * .9, dn * n * .10) + (d - dn * n) * .15) * np.where(rim, 0, 1)[:, None]
    n = nrm(v); leg = ss(waist[1] - .10, hem, v[:, 1]); v = v + n * (.0045 + .0125 * leg)[:, None]; a = np.arctan2(v[:, 2] - .02, np.abs(v[:, 0]) - .12); v = v + n * (.0035 * leg * np.sin(a * 5 + v[:, 1] * 20 + (v[:, 0] > 0) * 1.3))[:, None]
    for _ in range(4): v = v + .4 * (L @ v - v) * ~rim[:, None]
    nrm(v); fine = b; N = _smooth_normals(fine); r = _decimate(fine, TRIS['shorts'], False); n = _surface(r, fine, N)
    # 끝단은 안으로 접어 올려 속이 비어 보이지 않게 한다
    r.verts.index_update(); r.verts.ensure_lookup_table(); edges = [e for e in r.edges if e.is_boundary]; ids = {x.index for e in edges for x in e.verts}; base = {i: (np.array(r.verts[i].co), n[i]) for i in ids}
    g = bmesh.ops.extrude_edge_only(r, edges=edges)['geom']; new = [x for x in g if isinstance(x, bmesh.types.BMVert)]; keys = list(base); P = np.array([base[i][0] for i in keys]); r.verts.index_update(); n = np.concatenate([n, np.zeros((len(new), 3))])
    for x in new: i = keys[int(np.linalg.norm(P - np.array(x.co), axis=1).argmin())]; low = base[i][0][1] < hem + .05; x.co = Vector(base[i][0] - base[i][1] * (.007 if low else .010) + np.array([0, .035 if low else -.012, 0])); n[x.index] = -base[i][1] if low else base[i][1]
    bmesh.ops.triangulate(r, faces=[f for f in r.faces if len(f.verts) > 3]); return r, n


def clump(path, width, thick, normal, sides=5, uv=(0, 1), taper=.75):
    """끝이 뾰족한 머리 다발. path (n,3), 단면은 납작한 타원"""
    path = np.asarray(path, float); n = len(path); T = norm(np.gradient(path, axis=0)); V, N, UV, F = [], [], [], []; up = np.asarray(normal, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); s /= s[-1]
    for i in range(n):
        up = norm(up - T[i] * (up @ T[i])); side = np.cross(T[i], up); q = s[i]; w = width * (1 - q ** (1 / max(1 - taper, .05)) if taper > 0 else 1) * (.55 + .45 * ss(0, .12, q)); w = max(w, width * .02); h = thick * w / width
        for j in range(sides + 1):
            a = 2 * np.pi * j / sides; V.append(path[i] + side * np.cos(a) * w + up * np.sin(a) * h); N.append(norm(side * np.cos(a) / w + up * np.sin(a) / h)); UV.append([uv[0] + (uv[1] - uv[0]) * j / sides, q])
    for i in range(n - 1):
        for j in range(sides): a = i * (sides + 1) + j; b = a + sides + 1; F += [[a, b, a + 1], [a + 1, b, b + 1]]
    return np.array(V), np.array(N), np.array(UV), np.array(F), np.repeat(s, sides + 1)


def bez(P, n): P = np.asarray(P, float); t = np.linspace(0, 1, n)[:, None]; return (1 - t) ** 3 * P[0] + 3 * t * (1 - t) ** 2 * P[1] + 3 * t * t * (1 - t) * P[2] + t ** 3 * P[3]


def hair(H, head):
    """볕에 바랜 덥수룩한 머리: 가운데에서 갈라져 귀를 덮고 목까지 내려온다 → [(v, n, uv, f, W)]"""
    rng = np.random.default_rng(23); J, R = H.J, H.real; out = []; v, F, _ = _arrays(head); F = np.array(F); tree = BVHTree.FromPolygons([Vector(x) for x in v], F.tolist()); q = v[F]; a = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); area = np.linalg.norm(a, axis=1); c = H.canon(q.mean(1)); ok = (hairline(c) > .004) & ~((np.abs(c[:, 0]) > .066) & (np.hypot((c[:, 2] - .046) / .026, (c[:, 1] - 1.583) / .042) < 1)); area = area * ok; crown = R(CROWN)
    back = [R(p) for p in ([0, 1.640, -.098], [0, 1.605, -.106], [0, 1.570, -.104], [0, 1.538, -.096], [0, 1.510, -.086])]
    for i in range(4): J[f'pony{i + 1}'] = back[i]
    H.hair = dict(pony=[p.tolist() for p in back])
    for s, k in (('L', 1), ('R', -1)):
        t = [R([k * x, y, z]) for x, y, z in ((.030, 1.700, .108), (.052, 1.668, .134), (.066, 1.636, .132))]; J['lock' + s + '1'], J['lock' + s + '2'] = t[0], t[1]; H.hair['lock' + s] = [p.tolist() for p in t]
    pts = []
    for _ in range(9000):   # 고르게 흩뿌린다
        t = rng.choice(len(F), p=area / area.sum()); u = rng.dirichlet([1, 1, 1]); p = u @ q[t]
        if hairline(H.canon(p[None]))[0] > .003 and all(np.linalg.norm(p - o) > .0078 for o, _ in pts): pts.append((p, norm(a[t])))
        if len(pts) == 330: break
    for p, n in pts:
        k = H.canon(p[None])[0]; az = np.degrees(np.arctan2(abs(k[0]), k[2] - .035)); top = ss(1.640, 1.700, k[1]); low = H.real([0, 1.492 if az > 95 else 1.545 if az > 55 else 1.600, 0])[1]; L = np.clip((p[1] - low) * 1.10 + .012, .030, .125) * rng.uniform(.80, 1.10); w = rng.uniform(.0058, .0092); P = [p - n * .003]; away = p - crown; flow = norm(away - n * (away @ n) + 1e-6) + np.array([(1.5 if k[0] > .004 else -1.5) * top * (az < 100), -.55, .10 * top * (az < 70)]) + rng.normal(0, .26, 3); d = norm(flow)
        bend = rng.uniform(-1, 1)
        for i in range(5):
            x = P[-1] + norm(d + n * (.50 - .20 * i)) * L / 5; h, m, _, dist = tree.find_nearest(Vector(x)); m = np.array(m); gap = (x - np.array(h)) @ m; want = .0035 + .0045 * np.sin(np.pi * min(1, (i + 1) / 5)) + .004 * (i > 3) * rng.random() + rng.uniform(0, .003); x = x + m * (max(0, want - gap) - max(0, gap - want - .004)); P.append(x); n = m; d = norm(d - m * (d @ m) + np.array([0, -.28, 0]) + np.cross(m, d) * bend * .34 * np.sin(i * 1.7 + bend * 3))
        P = np.array(P); T = norm(np.diff(P, axis=0))
        if (T[1:] * T[:-1]).sum(1).min() < .35: continue   # 귀에 걸려 꺾인 다발은 버린다
        vv, nn, uv, f, s = clump(P, w, w * .24, n, 3, (0, .25), taper=.62); uv[:, 0] += rng.random() * .75; uv[:, 1] = .12 + .88 * uv[:, 1]; W = np.zeros((len(vv), len(BONES))); m = (.50 if az <= 90 else .55 * ss(1.70, 1.60, k[1])) * ss(.30, 1, s); W[:, BI['head']] = 1 - m; W[:, BI['pony2' if az > 90 else 'lock' + ('L' if k[0] > 0 else 'R') + '1']] += m; out.append((vv, nn, uv, f, W))
    print('머리 다발', len(out)); return out


def build(H):
    """→ 부위 목록. 부위: dict(name, v, n, F, UV(면별), W, A, share)"""
    bpy.ops.wm.read_factory_settings(use_empty=True); src = Src(H); J = H.J; k = H.groups == 'body'; f, ft = H.f[k], H.ft[k]; mid = H.v[f].mean(1); parts = []
    fore = norm(J['handL'] - J['foreL']); wrist = J['handL'] - fore * .022; cn = norm(np.array([0, 1, .55])); collar = H.real([0, 1.486, 0]) * [0, 1, 0]; ankle = np.array([0, .122, 0])
    waist, wn, hem = np.array([0, J['hips'][1] + .078, 0]), norm(np.array([0, 1, .16])), J['kneeL'][1] + .212; H.waist, H.wn, H.hem = waist, wn, hem
    parts.append(('shorts', *shorts(H, waist, wn, hem)))
    def skin(name, use, cuts, tris, sym):
        b = _bm(H.v, f[use], H.vt, ft[use])
        for co, no, keep, where in cuts: _cut(b, co, no, keep, where)
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
        if name == 'head':   # 두피를 머리카락 두께만큼 부풀린다
            v = np.array([x.co[:] for x in b.verts]); _, A = src.at(v); h = hairline(H.canon(v)); t = .0065 * ss(.0, .035, h) * (1 - ss(.10, .40, A[:, 2]))
            for x, p, d in zip(b.verts, v, t): x.co = Vector(p) + x.normal * float(d)
            b.normal_update()
        N = _smooth_normals(b); r = _decimate(b, tris, sym, True); n = _surface(r, b, N); r.verts.index_update()
        for x in r.verts:   # 이웃 부위와 만나는 점은 자르기 전 표면의 법선을 쓴다
            if x.is_boundary: q, _, j, _ = src.bvh.find_nearest(x.co); t = src.tri[j]; d = np.linalg.norm(H.v[t] - np.array(q), axis=1); w = 1 / (d + 1e-5); n[x.index] = norm((src.n[t] * w[:, None]).sum(0)); n[x.index] = norm(n[x.index] * [abs(x.co.x) > 1e-4, 1, 1])
        parts.append((name, r, n))
    y, x = mid[:, 1], mid[:, 0]; body = (y < collar[1] + .12) & (y > .05) & (x > -.02) & (x < .60); lap = .10
    skin('skin', body & ((y > waist[1] - .12) | (y < hem + lap + .1)), [([0, 0, 0], [1, 0, 0], 1, lambda c: True), (collar, cn, -1, lambda c: c.y > collar[1] - .15 and abs(c.x) < .14), (ankle, [0, 1, 0], 1, lambda c: c.y < .3), (wrist, fore, -1, lambda c: c.x > .34 and c.y > .8), (waist - [0, .035, 0], wn, 1, lambda c: waist[1] - .16 < c.y < waist[1] + .1 and c.x < .25), ([0, hem + lap, 0], [0, 1, 0], -1, lambda c: hem < c.y < hem + lap + .14 and c.x < .25 and c.y < waist[1] - .12)], TRIS['skin'], False)
    skin('head', y > collar[1] - .10, [(collar, cn, 1, lambda c: True)], TRIS['head'], True); H.scalp = parts[-1][1]
    skin('hand', x > .34, [(wrist, fore, 1, lambda c: True)], TRIS['hand'], False)
    skin('foot', (y < .3) & (x > 0), [(ankle, [0, 1, 0], -1, lambda c: True)], TRIS['foot'], False)
    out = []
    for name, b, n in parts:
        v, F, UV = _arrays(b); F, UV = np.array(F), np.array(UV); inner = np.zeros(len(v))
        if name == 'head':   # 입안 조각은 UV가 따로 떨어져 있다. 정점을 나눠 안쪽이라고 적어 둔다
            isl = _islands(F, UV)
            for i in range(isl.max() + 1):
                k = isl == i; q = H.canon(v[F[k]].reshape(-1, 3))
                if np.abs(q[:, 0]).max() < .05 and 1.44 < q[:, 1].min() and q[:, 1].max() < 1.58 and k.sum() > 30: use, inv = np.unique(F[k], return_inverse=True); F[k] = inv.reshape(-1, 3) + len(v); v, n, inner = np.concatenate([v, v[use]]), np.concatenate([n, n[use]]), np.concatenate([inner, np.ones(len(use))]); print('입안', k.sum())
        W, A = src.at(v); out.append(dict(name=name, v=v, n=n, F=F, UV=UV, W=W, A=np.column_stack([A, inner]))); print(name, len(F))
    # 눈: 앞쪽 반구만. 위(y)와 옆(x) 좌표를 그대로 텍스처에 쓴다
    e = H.f[H.groups == 'helper-l-eye']; c = H.J['eyeL']; use, inv = np.unique(e, return_inverse=True); v = H.v[use]; e = inv.reshape(e.shape); c = (v.min(0) + v.max(0)) / 2; R = np.ptp(v, axis=0).max() / 2; e = e[(v[e].mean(1)[:, 2] - c[2]) > R * .25]; T = np.concatenate([e[:, :3], e[:, [0, 2, 3]]]); T = T[np.array([len(set(t)) == 3 for t in T])]; use, inv = np.unique(T, return_inverse=True); v = v[use]; W = np.zeros((len(v), len(BONES))); W[:, BI['eyeL']] = 1
    H.eye = (c, R); out.append(dict(name='eye', v=v, n=norm(v - c), F=inv.reshape(-1, 3), uvv=np.stack([(v[:, 0] - c[0]) / R * .5 + .5, .5 - (v[:, 1] - c[1]) / R * .5], 1), W=W))
    e = H.f[H.groups == 'helper-upper-teeth']; use, inv = np.unique(e, return_inverse=True); v = H.v[use]; e = inv.reshape(e.shape); e = e[v[e].mean(1)[:, 2] > np.percentile(v[:, 2], 35)]; T = np.concatenate([e[:, :3], e[:, [0, 2, 3]]]); T = T[np.array([len(set(t)) == 3 for t in T])]; W = np.zeros((len(v), len(BONES))); W[:, BI['head']] = 1; c = v.mean(0); out.append(dict(name='teeth', v=v, n=norm((v - c) * [1, .2, 1] + [0, 0, .012]), F=T, uvv=np.stack([(v[:, 0] - v[:, 0].min()) / np.ptp(v[:, 0]), (v[:, 1].max() - v[:, 1]) / np.ptp(v[:, 1])], 1), W=W))
    for i, (v, n, uv, F, W) in enumerate(hair(H, H.scalp)): out.append(dict(name='hair', v=v, n=n, F=F, uvv=uv, W=W))
    out += flair.moustache(H, src, clump) + flair.build(H, src, H.scalp); del H.scalp
    # 뒷발목의 리쉬 고리: 다리 둘레를 따라 감는다
    sv = next(p for p in out if p['name'] == 'skin')['v']; q = sv[(np.abs(sv[:, 1] - .158) < .030) & (sv[:, 0] > 0)]; c = q.mean(0); a = np.arctan2(q[:, 2] - c[2], q[:, 0] - c[0]); d = np.hypot(q[:, 2] - c[2], q[:, 0] - c[0]); V, N = [], []
    for y, o in ((.139, .0005), (.142, .0062), (.170, .0066), (.173, .0005)):
        for t in np.linspace(0, 2 * np.pi, 15): k = np.exp(-(np.angle(np.exp(1j * (a - t))) / .35) ** 2); r = (d * k).sum() / k.sum() + o; tab = 1 + .16 * np.exp(-(np.angle(np.exp(1j * (t + np.pi / 2))) / .3) ** 2) * (o > .002); V.append([c[0] + np.cos(t) * r * tab, y, c[2] + np.sin(t) * r * tab]); N.append([np.cos(t), (.6 if y > .16 else -.6) * (o < .002), np.sin(t)])
    F = np.array([f for i in range(3) for j in range(14) for f in ([i * 15 + j, i * 15 + 15 + j, i * 15 + j + 1], [i * 15 + j + 1, i * 15 + 15 + j, i * 15 + 16 + j])]); W = np.zeros((len(V), len(BONES))); W[:, BI['calfL']] = 1; out.append(dict(name='band', v=np.array(V), n=norm(np.array(N)), F=F, uvv=np.tile([.5, .5], (len(V), 1)), W=W))
    return out
