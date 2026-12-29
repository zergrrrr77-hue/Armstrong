"""판금, 천, 끈을 만드는 격자 도구. 모든 좌표는 glTF 축(Y 위, +Z 앞, +X 왼쪽), 단위 m."""
import numpy as np
import bpy  # mathutils는 bpy를 먼저 불러야 보인다
from mathutils.bvhtree import BVHTree

norm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
bump = lambda x, c, w: np.exp(-((np.asarray(x, float) - c) / w) ** 2)


def curve(ts, *cols):
    """단조 3차 보간. curve([0,.5,1],[1,2,1])(t)"""
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(np.array(ts, float), np.array(cols, float).T if len(cols) > 1 else np.array(cols[0], float))
    lo, hi = ts[0], ts[-1]
    return lambda t: f(np.clip(t, lo, hi))


class Part:
    def __init__(s, v, f, uv, mat, bone, edge=None, name='', mirror=False, texel=1.0, uv_is_corner=False, sharp=40, island=None, n=None):
        s.v = np.asarray(v, float); s.f = [list(q) for q in f]; s.mat = mat; s.bone = bone; s.name = name
        s.uv = np.asarray(uv, float); s.corner = uv_is_corner  # corner: 면 꼭짓점별 uv
        s.edge = np.full(len(s.v), 9.0) if edge is None else np.asarray(edge, float)
        s.mirror, s.texel, s.sharp, s.island = mirror, texel, sharp, island
        s.n = n  # 정점 법선. None이면 각도로 나눠 계산

    def map(s, fn):
        s.v = fn(s.v); return s


def grid_faces(nu, nv, closed=False, flip=False):
    i = np.arange((nu if closed else nu - 1)) ; j = np.arange(nv - 1)
    I, J = np.meshgrid(i, j, indexing='ij'); I2 = (I + 1) % nu
    q = np.stack([I * nv + J, I2 * nv + J, I2 * nv + J + 1, I * nv + J + 1], -1).reshape(-1, 4)
    return q[:, ::-1] if flip else q


def grid_normals(P, closed):
    du = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    n = np.cross(du, dv); bad = np.linalg.norm(n, axis=-1) < 1e-12
    if bad.any(): n[bad] = np.array([0, 0, 1e-9])
    return norm(n)


def plate(P, mat, bone, th=0.003, bead=0.0035, closed=False, name='', mirror=False, texel=1.0, lip=0.018, k=2, beads=(1, 1, 1, 1), skip=None, flip=False, sharp=40):
    """P[nu,nv,3] 바깥면 격자(cross(du,dv)가 바깥). 가장자리를 말아 두께를 준다.
    beads: (v0, u1, v1, u0) 가장자리별 말림 반지름 배율. 0이면 얇은 절단면."""
    P = np.asarray(P, float)
    if flip: P = P[::-1]
    nu, nv = P.shape[:2]; N = grid_normals(P, closed)
    U = np.zeros((nu, nv)); V = np.zeros((nu, nv))
    U[1:] = np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=-1), 0); U = U - U[nu // 2]
    U = U * 0.35 + U.mean(1, keepdims=True) * 0.65
    V[:, 1:] = np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=-1), 1); V = V * 0.35 + V.mean(0, keepdims=True) * 0.65
    verts, faces, uv = [P.reshape(-1, 3)], [], None
    dup = 0
    idx = lambda i, j: i * nv + j
    if closed:  # uv 솔기를 위해 첫 열을 복제
        P = np.concatenate([P, P[:1]]); N = np.concatenate([N, N[:1]]); last = np.linalg.norm(P[-1] - P[-2], axis=-1).mean()
        U = np.concatenate([U, U[-1:] + last]); V = np.concatenate([V, V[:1]]); nu += 1; verts = [P.reshape(-1, 3)]
    f = grid_faces(nu, nv)
    if skip is not None:
        keep = ~skip[(f[:, 0] // nv), (f[:, 0] % nv)]; f = f[keep]
    faces.append(f)
    uvg = np.stack([U, V], -1)
    # 가장자리까지 거리
    seg = lambda A, ax: np.linalg.norm(np.diff(A, axis=ax), axis=-1)
    dv = np.zeros((nu, nv)); dv[:, 1:] = np.cumsum(seg(P, 1), 1); D = np.minimum(dv + (9 if beads[0] is None else 0), dv[:, -1:] - dv + (9 if beads[2] is None else 0))
    if not closed:
        du = np.zeros((nu, nv)); du[1:] = np.cumsum(seg(P, 0), 0); D = np.minimum(D, np.minimum(du, du[-1:] - du))
    E = [D.reshape(-1)]; uvs = [uvg.reshape(-1, 2)]; count = nu * nv; norms = [N.reshape(-1, 3)]
    # 가장자리 고리
    if closed: loops = [([(i, 0) for i in range(nu)], 0, True), ([(i, nv - 1) for i in range(nu)][::-1], 2, True)]
    else:
        loop = [(i, 0, 0) for i in range(nu)] + [(nu - 1, j, 1) for j in range(1, nv)] + [(i, nv - 1, 2) for i in range(nu - 2, -1, -1)] + [(0, j, 3) for j in range(nv - 2, 0, -1)]
        loops = [([(a, b) for a, b, _ in loop], [c for _, _, c in loop], False)]
    for pts, side, isring in loops:
        I = np.array([p[0] for p in pts]); Jn = np.array([p[1] for p in pts]); p = P[I, Jn]; n = N[I, Jn]; q = uvg[I, Jn]; M = len(p)
        if isring:
            if beads[side] is None: continue
            tan = np.roll(p[:-1], -1, 0) - np.roll(p[:-1], 1, 0); tan = np.concatenate([tan, tan[:1]]); rr = np.full(M, bead * beads[side])
            tq = np.gradient(q, axis=0)
        else:
            tan = np.roll(p, -1, 0) - np.roll(p, 1, 0); sd = np.array(side); rr = bead * np.array([beads[s] or 0 for s in sd])
            tq = np.roll(q, -1, 0) - np.roll(q, 1, 0)
        b = norm(np.cross(norm(tan), n)); bq = norm(np.stack([tq[:, 1], -tq[:, 0]], -1))
        rr = np.maximum(rr, th * 0.35)[:, None]
        rings, dist, ed = [], [], []
        ang = np.radians(np.linspace(-80, 150, k + 1)); nb = lambda a: np.sin(a) * b + np.cos(a) * n; nn = []
        for a in ang: rings.append(p + n * rr * .15 + rr * nb(a)); dist.append(rr[:, 0] * (a - ang[0])); ed.append(np.zeros(M)); nn.append(nb(a))
        rings.append(p - n * th - b * 0.001); dist.append(dist[-1] + rr[:, 0] + th * .5); ed.append(np.full(M, .002)); nn.append(-n)
        if lip: rings.append(p - n * th - b * lip); dist.append(dist[-1] + lip * .5); ed.append(np.full(M, lip)); nn.append(-n)
        prev = None
        for r, d, e, m in zip(rings, dist, ed, nn):
            cur = np.arange(M) + count; verts.append(r); uvs.append(q + bq * d[:, None]); E.append(e); norms.append(m); count += M
            a = np.arange(M - 1) if isring else np.arange(M); a2 = a + 1 if isring else (a + 1) % M
            if prev is not None: faces.append(np.stack([prev[a2], prev[a], cur[a], cur[a2]], -1))
            prev = cur
    return Part(np.concatenate(verts), np.concatenate(faces), np.concatenate(uvs), mat, bone, np.concatenate(E), name, mirror, texel, sharp=sharp, n=norm(np.concatenate(norms)))


def frame(a, b, front):
    """축 a→b와 앞 방향으로 직교 기저 (side, axis, front)"""
    y = norm(b - a); z = norm(front - y * np.dot(front, y)); return np.stack([np.cross(y, z), y, z])


class Limb:
    """뼈 축을 따라 원통 좌표로 표면을 만든다. th=0이 앞, +가 +X쪽(왼다리 기준 바깥)."""
    def __init__(s, a, b, front, probe=None, reach=0.2):
        s.a, s.b = np.array(a, float), np.array(b, float); s.L = np.linalg.norm(s.b - s.a); s.B = frame(s.a, s.b, np.array(front, float)); s.B[0] *= 1 if s.B[0][0] >= 0 else -1; s.probe, s.reach = probe, reach
        s.tab = None

    def measure(s, t0=-.15, t1=1.15, nt=40, nth=48, blur=1.5, default=.06):
        from scipy.ndimage import gaussian_filter1d
        ts = np.linspace(t0, t1, nt); hs = np.linspace(-np.pi, np.pi, nth, endpoint=False); R = np.full((nt, nth), np.nan)
        for i, t in enumerate(ts):
            o = s.a + (s.b - s.a) * t
            for j, h in enumerate(hs):
                d = np.sin(h) * s.B[0] + np.cos(h) * s.B[2]
                hit = s.probe.ray_cast(o.tolist(), d.tolist(), s.reach)
                if hit[0] is not None: R[i, j] = hit[3]
        med = np.nanmedian(R, 1, keepdims=True); med = np.where(np.isnan(med), default, med); R = np.where(np.isnan(R), med, R); R = np.minimum(R, med * 1.6)
        R = gaussian_filter1d(gaussian_filter1d(R, blur, axis=1, mode='wrap'), blur, axis=0, mode='nearest')
        s.tab = (t0, t1, R); return s

    def radius(s, t, h):
        from scipy.ndimage import map_coordinates
        t0, t1, R = s.tab; t, h = np.broadcast_arrays(t, h)
        return map_coordinates(R, [np.clip((t - t0) / (t1 - t0), 0, 1) * (R.shape[0] - 1), ((h + np.pi) / (2 * np.pi) * R.shape[1]) % R.shape[1]], order=1, mode='grid-wrap')

    def at(s, t, h, r, shift=None):
        t, h, r = np.broadcast_arrays(np.asarray(t, float), np.asarray(h, float), np.asarray(r, float))
        p = s.a + (s.b - s.a) * t[..., None] + r[..., None] * (np.sin(h)[..., None] * s.B[0] + np.cos(h)[..., None] * s.B[2])
        return p

    def grid(s, t, h, off=0.0, shape=None, body=1.0, base=0.0):
        """t: nt 배열 또는 (h)->t 함수들, h: nh 배열(도). shape(t,h,r)->r"""
        H = np.radians(np.asarray(h, float)); H, T = (np.meshgrid(H, np.asarray(t, float), indexing='ij') if np.ndim(t) == 1 else (np.repeat(H[:, None], np.shape(t)[1], 1), np.asarray(t, float)))
        r = (s.radius(T, H) if s.tab else 0) * body + base + off
        if shape is not None: r = shape(T, H, r)
        P = s.at(T, H, r); n = grid_normals(P, False); ax = s.a + (s.b - s.a) * T[..., None]
        return P if ((P - ax) * n).sum() > 0 else P[::-1]


def orient(P, center):
    """격자 바깥면이 center에서 멀어지는 쪽을 보게 한다."""
    n = grid_normals(P, False); return P if ((P - center) * n).sum() > 0 else P[::-1]


def tube(path, radius, mat, bone, sides=8, closed=False, name='', mirror=False, texel=1.0, flat=1.0, up=None, caps=True, sharp=50):
    """경로를 따라가는 관. flat<1이면 납작한 끈. radius는 상수나 점별 배열"""
    p = np.asarray(path, float); n = len(p); r = np.broadcast_to(np.asarray(radius, float), (n,))
    t = norm(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else norm(np.gradient(p, axis=0))
    if up is None:
        u = np.cross(t[0], [0, 1, 0.01]); u = u if np.linalg.norm(u) > .1 else np.cross(t[0], [1, 0, 0]); u = norm(u); ups = []
        for i in range(n): u = norm(u - t[i] * np.dot(u, t[i])); ups.append(u)
        up = np.array(ups)
    else: up = norm(np.asarray(up, float) - t * (np.asarray(up, float) * t).sum(-1, keepdims=True))
    side = np.cross(t, up); a = np.linspace(0, 2 * np.pi, sides + 1)
    P = p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * side[:, None] + flat * np.sin(a)[None, :, None] * up[:, None])
    if closed: P = np.concatenate([P, P[:1]]); n += 1
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P.mean(1), axis=0), axis=-1))])
    per = np.linalg.norm(np.diff(P[n // 2], axis=0), axis=-1).sum()
    uv = np.stack(np.meshgrid(U, a / (2 * np.pi) * per, indexing='ij'), -1)
    v, f, q = P.reshape(-1, 3), grid_faces(n, sides + 1), uv.reshape(-1, 2)
    if not closed and caps:
        c = len(v); v = np.concatenate([v, p[[0, -1]]]); q = np.concatenate([q, [[-r[0], per / 2], [U[-1] + r[-1], per / 2]]]); f = f.tolist()
        for j in range(sides): f.append([c, j + 1, j]); f.append([c + 1, (n - 1) * (sides + 1) + j, (n - 1) * (sides + 1) + j + 1])
        f = [x if len(x) == 4 else [x[0], x[2], x[1]] for x in f]
    return fix(Part(v, f, q, mat, bone, None, name, mirror, texel, sharp=sharp))


def fix(p):
    """닫힌 물체의 면 방향을 바깥으로 맞춘다."""
    vol = 0
    for q in p.f:
        a = p.v[q[0]]
        for i in range(1, len(q) - 1): vol += np.dot(a, np.cross(p.v[q[i]], p.v[q[i + 1]]))
    if vol < 0: p.f = [q[::-1] for q in p.f]
    return p


def lathe(axis0, axis1, ts, rs, mat, bone, sides=16, front=(0, 0, 1), sx=1.0, sz=1.0, **kw):
    """회전체. sx, sz로 타원 단면"""
    a, b = np.array(axis0, float), np.array(axis1, float); B = frame(a, b, np.array(front, float)); h = np.linspace(0, 2 * np.pi, sides + 1)
    ts, rs = np.array(ts, float), np.maximum(np.array(rs, float), 1e-5)
    P = a + (b - a) * ts[:, None, None] + rs[:, None, None] * (np.sin(h)[None, :, None] * sx * B[0] + np.cos(h)[None, :, None] * sz * B[2])
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=-1))]); per = 2 * np.pi * rs.max() * (sx + sz) / 2
    uv = np.stack(np.meshgrid(U, h / (2 * np.pi) * per, indexing='ij'), -1)
    return fix(Part(P.reshape(-1, 3), grid_faces(len(ts), sides + 1), uv.reshape(-1, 2), mat, bone, None, **kw))


def rivet(p, n, r, mat, bone, **kw):
    n = norm(np.asarray(n, float)); f = np.array([1, 0, 0.]) if abs(n[0]) < .8 else np.array([0, 1, 0.])
    return lathe(p - n * r * .3, p + n * r * .62, [0, .35, .75, 1], [r, r * 1.0, r * .62, 0], mat, bone, sides=7, front=f, **kw)


def rivets(P, line, count, r, mat, bone, inset=(0.02, 0.98), **kw):
    """격자 P의 line(점 배열)을 따라 못을 박는다."""
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=-1))]); out = []
    c = P
    for s in np.linspace(inset[0], inset[1], count) * d[-1]:
        p = np.array([np.interp(s, d, line[:, i]) for i in range(3)]); n = np.array([np.interp(s, d, c[:, i]) for i in range(3)])
        out.append(rivet(p, n, r, mat, bone, **kw))
    return merge(out, stack=True)


def loft(sections, mat, bone, cap=True, sharp=35, **kw):
    """같은 점 수의 닫힌 단면들을 잇는다. sections[n][m][3]"""
    S = np.asarray(sections, float); S = np.concatenate([S, S[:, :1]], 1); n, m = S.shape[:2]
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=-1).mean(1))]); lens = np.linalg.norm(np.diff(S, axis=1), axis=-1); k = lens.sum(1).argmax()
    W = np.concatenate([[0], np.cumsum(lens[k])]); uv = np.stack(np.meshgrid(U, W, indexing='ij'), -1).reshape(-1, 2)
    v, f = S.reshape(-1, 3), grid_faces(n, m).tolist()
    if cap:
        c = len(v); v = np.concatenate([v, S[0, :-1].mean(0)[None], S[-1, :-1].mean(0)[None]]); uv = np.concatenate([uv, [[-.004, W[-1] / 2], [U[-1] + .004, W[-1] / 2]]])
        for j in range(m - 1): f.append([c, j + 1, j]); f.append([c + 1, (n - 1) * m + j, (n - 1) * m + j + 1])
        f = [x if len(x) == 4 else x[::-1] for x in f]
    return fix(Part(v, f, uv, mat, bone, None, sharp=sharp, **kw))


def rbox(center, axes, size, bevel, mat, bone, taper=1.0, n=3, **kw):
    """모서리를 둥글린 상자. axes 3x3 행, size 반너비 3개"""
    c, A = np.array(center, float), np.array(axes, float); sx, sy, sz = size; r = min(bevel, sx * .98, sz * .98); ring = []
    for q, (x, z) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for a in np.radians(np.linspace(q * 90, q * 90 + 90, n)): ring.append([x * (sx - r) + r * np.cos(a), z * (sz - r) + r * np.sin(a)])
    ring = np.array(ring); S = []
    e = min(bevel, sy * .9)
    for y, ins in [(-sy, e * .7), (-sy + e * .3, e * .25), (-sy + e, 0), (sy - e, 0), (sy - e * .3, e * .25), (sy, e * .7)]:
        k = 1 + (taper - 1) * (y + sy) / (2 * sy); q = ring * np.array([(sx - ins) / sx, (sz - ins) / sz]) * k
        S.append(c + q[:, :1] * A[0] + y * A[1] + q[:, 1:] * A[2])
    return loft(S, mat, bone, **kw)


def merge(parts, stack=False, **kw):
    """여러 조각을 한 Part로. stack이면 같은 uv 자리를 공유한다."""
    v, f, uv, e, c = [], [], [], [], 0; x = 0
    for p in parts:
        assert not p.corner
        q = p.uv - p.uv.min(0)
        if not stack: q = q + [x, 0]; x += np.ptp(p.uv[:, 0]) + .004
        v.append(p.v); f += [[i + c for i in g] for g in p.f]; uv.append(q); e.append(p.edge); c += len(p.v)
    a = parts[0]; r = Part(np.concatenate(v), f, np.concatenate(uv), a.mat, a.bone, np.concatenate(e), a.name, a.mirror, a.texel, sharp=a.sharp, n=np.concatenate([p.n for p in parts]) if all(p.n is not None for p in parts) else None)
    r.sizes = [len(p.v) for p in parts]; r.bones = [p.bone for p in parts]
    for k, x in kw.items(): setattr(r, k, x)
    return r


def ribbon(path, normals, width, th, mat, bone, closed=False, **kw):
    """표면에 붙는 납작한 끈: 경로와 바깥 법선"""
    p, n = np.asarray(path, float), norm(np.asarray(normals, float))
    if closed: p = np.concatenate([p, p[:1]]); n = np.concatenate([n, n[:1]])
    t = norm(np.gradient(p, axis=0))
    if closed: t[0] = t[-1] = norm(p[1] - p[-2])
    s = norm(np.cross(n, t)); w = np.broadcast_to(np.asarray(width, float), (len(p),))[:, None] / 2
    prof = [(-1, 0), (-1, .7), (-.86, 1), (0, 1.12), (.86, 1), (1, .7), (1, 0)]
    P = np.stack([p + s * w * a + n * th * b for a, b in prof], 1)
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=-1))]); V = np.array([0, .8 * th, w.mean() * .2 + th, w.mean() + th, w.mean() * 1.8 + th, 2 * w.mean() + 1.2 * th, 2 * w.mean() + 2 * th])
    uv = np.stack(np.meshgrid(U, V, indexing='ij'), -1).reshape(-1, 2); e = np.tile([0, 0, .001, w.mean(), .001, 0, 0], (len(p), 1)).reshape(-1)
    part = Part(P.reshape(-1, 3), grid_faces(len(p), len(prof)), uv, mat, bone, e, sharp=50, **kw)
    a, b = part.f[len(part.f) // 2][:2]; q = part.f[(len(prof) - 1) * (len(p) // 2) + 2]
    if np.dot(np.cross(part.v[q[1]] - part.v[q[0]], part.v[q[2]] - part.v[q[0]]), n[len(p) // 2]) < 0: part.f = [x[::-1] for x in part.f]
    return part


def bvh(parts):
    v, f, c = [], [], 0
    for q in parts: v.append(q.v); f += [[i + c for i in g] for g in q.f]; c += len(q.v)
    return BVHTree.FromPolygons(np.concatenate(v).tolist(), f)


def wrap_loop(tree, center, normal, n=64, off=0.001, reach=0.6, start=(0, 0, 1), blur=1.2, arc=(0, 360)):
    """평면으로 물체를 감싸는 고리. 바깥에서 안으로 광선을 쏴 가장 바깥 표면을 찾는다."""
    from scipy.ndimage import gaussian_filter1d
    c = np.array(center, float); y = norm(np.array(normal, float)); z = np.array(start, float); z = norm(z - y * np.dot(z, y)); x = np.cross(y, z)
    full = abs(arc[1] - arc[0]) >= 360; A = np.radians(np.linspace(*arc, n, endpoint=not full)); D = np.cos(A)[:, None] * z + np.sin(A)[:, None] * x; r = []
    for d in D:
        h = tree.ray_cast((c + d * reach).tolist(), (-d).tolist(), reach); r.append(np.linalg.norm(np.array(h[0]) - c) if h[0] is not None else np.nan)
    r = np.array(r); ok = ~np.isnan(r); r = np.interp(np.arange(n), np.arange(n)[ok], r[ok])
    # 튀어나온 곳만 따라가고 오목한 곳은 팽팽하게 건너뛴다
    m = 'wrap' if full else 'nearest'; s = gaussian_filter1d(r, blur, mode=m)
    for _ in range(12): s = gaussian_filter1d(np.maximum(s, r), blur, mode=m)
    P = c + D * (np.maximum(s, r * .995) + off)[:, None]
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0) if full else np.gradient(P, axis=0); N = norm(np.cross(t, y)); N *= np.sign((N * D).sum(-1, keepdims=True))
    return P, N


def buckle(p, n, t, w, h, r, mat, bone, **kw):
    """사각 버클: 틀 + 걸쇠"""
    n, t = norm(np.array(n, float)), norm(np.array(t, float)); t = norm(t - n * np.dot(t, n)); s = np.cross(n, t); c = np.array(p, float) + n * r * .8
    a = np.linspace(0, 2 * np.pi, 16, endpoint=False); sq = lambda x: np.sign(x) * np.abs(x) ** .35
    path = c + sq(np.cos(a))[:, None] * t * h / 2 + sq(np.sin(a))[:, None] * s * w / 2
    fr = tube(path, r, mat, bone, sides=6, closed=True, **kw)
    pr = tube([c - t * h * .5 + n * r * .5, c + n * r * 1.2, c + t * h * .56 + n * r * .9], [r * .75, r * .7, r * .55], mat, bone, sides=5, **kw)
    return merge([fr, pr])
