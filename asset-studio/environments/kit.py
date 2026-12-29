"""석조 건축 생성 키트. three.js 좌표계(Y가 위)로 numpy 메시를 직접 만든다.
돌 하나하나가 모따기된 덩어리라서 부서진 윤곽과 줄눈이 실제 형상으로 나온다."""
import numpy as np, math
rng = np.random.default_rng(7)
A = np.array
def unit(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)

def hash2(ix, iy, s=0):
    n = np.sin(ix * 127.1 + iy * 311.7 + s * 74.7) * 43758.5453; return n - np.floor(n)
def noise(x, y, s=0):
    ix, iy = np.floor(x), np.floor(y); fx, fy = x - ix, y - iy; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    a, b, c, d = hash2(ix, iy, s), hash2(ix + 1, iy, s), hash2(ix, iy + 1, s), hash2(ix + 1, iy + 1, s)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
def fbm(x, y, s=0, o=4): return sum(noise(x * 2 ** i, y * 2 ** i, s + i) * .5 ** (i + 1) for i in range(o)) / (1 - .5 ** o)

class Scene:
    """재질, 구역, 그림자 여부별로 조각을 모은다."""
    def __init__(self): self.parts = {}
    def add(self, mat, V, N, UV, F, C=None, cast=True, zone=None, E=None):
        """E는 돌 한 면 안의 위치(0~1). 셰이더가 모서리 때와 닳음을 그리는 데 쓴다"""
        V, N, UV, F = np.asarray(V, float), np.asarray(N, float), np.asarray(UV, float), np.asarray(F, int)
        if C is None: C = np.ones((len(V), 3))
        C = np.broadcast_to(np.asarray(C, float), (len(V), 3))
        E = np.full((len(V), 2), .5) if E is None else E
        g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); flip = (g * N[F].mean(1)).sum(1) < 0
        F = F.copy(); F[flip] = F[flip][:, ::-1]
        if zone is None:
            c = V.mean(0); zone = f"{int((math.atan2(c[0], c[2]) + math.pi) / (2 * math.pi) * 8) % 8}{'n' if math.hypot(c[0], c[2]) < 29 else 'f'}"
        self.parts.setdefault((mat, zone, cast), []).append((V, N, UV, F, C, E))

def tint(lo=.72, hi=1.08, warm=.05):
    v = rng.uniform(lo, hi); w = rng.uniform(-warm, warm); return A([v * (1 + w), v, v * (1 - w)])

FACES = [(0, -1), (0, 1), (1, -1), (1, 1), (2, -1), (2, 1)]
_idx = {}
for ci in range(8):
    for ax in range(3): _idx[ci, ax] = len(_idx)
def corner(sx, sy, sz): return (sx > 0) * 1 + (sy > 0) * 2 + (sz > 0) * 4
def block(S, mat, lo, hi, warp=None, skip=(), ch=.025, chip=.12, jit=.008, uvs=.42, col=None, cast=True, keepuv=False, zone=None, drop=0):
    """모따기 상자. skip에 든 면은 만들지 않는다. warp는 (n,3) 지역 좌표를 월드로 옮긴다."""
    lo, hi = A(lo, float), A(hi, float); size = hi - lo; P = np.zeros((24, 3)); O = np.zeros(24, int)
    lim = size.min() * .24
    for c in range(8):
        s = A([c & 1, c >> 1 & 1, c >> 2 & 1]); p = np.where(s, hi, lo) + rng.uniform(-jit, jit, 3)
        if drop and s[1]: p[1] -= rng.uniform(0, drop) * size[1]
        w = ch * rng.uniform(.6, 1.5) + (rng.uniform(.3, 1) * chip * 1.2 if rng.random() < chip * 1.6 else 0); w = min(w, lim)
        if drop: p = p + rng.uniform(-1, 1, 3) * size * [.05, .06, .10]
        for ax in range(3):
            q = p.copy()
            for b in range(3):
                if b != ax: q[b] += -w if s[b] else w
            P[_idx[c, ax]] = q; O[_idx[c, ax]] = ax * 2 + s[ax]
    F = []; signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    def cid(ax, sa, b, sb, c, sc): s = [0, 0, 0]; s[ax], s[b], s[c] = sa, sb, sc; return corner(*s)
    for fi, (ax, s) in enumerate(FACES):
        if fi in skip: continue
        b, c = (ax + 1) % 3, (ax + 2) % 3; q = [_idx[cid(ax, s, b, x, c, y), ax] for x, y in signs]; F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    hidden = lambda ax, s: (ax * 2 + (s > 0)) in skip
    for ax in range(3):  # 모서리: ax 방향으로 뻗는 띠
        b, c = (ax + 1) % 3, (ax + 2) % 3
        for sb in (-1, 1):
            for sc in (-1, 1):
                if hidden(b, sb) and hidden(c, sc): continue
                k0, k1 = cid(ax, -1, b, sb, c, sc), cid(ax, 1, b, sb, c, sc)
                q = [_idx[k0, b], _idx[k1, b], _idx[k1, c], _idx[k0, c]]; F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    for c in range(8):
        s = [1 if c >> i & 1 else -1 for i in range(3)]
        if sum(hidden(i, s[i]) for i in range(3)) < 2: F.append([_idx[c, 0], _idx[c, 1], _idx[c, 2]])
    F = A(F); center = P.mean(0)
    off = A([0, 0]) if keepuv else rng.uniform(0, 1, 2); rot = 0 if keepuv else rng.integers(0, 4)
    UV = np.zeros((24, 2)); E = np.zeros((24, 2)); Q = np.clip((P - lo) / size, 0, 1)
    for i in range(24):
        ax = O[i] // 2; b, c = [(2, 1), (0, 2), (0, 1)][ax]; uv = A([P[i, b], P[i, c]]) * uvs
        for _ in range(rot): uv = A([-uv[1], uv[0]])
        E[i] = Q[i, b], Q[i, c]; UV[i] = uv + off + ax * .37 * (not keepuv)
    W = warp(P) if warp else P; cw = W.mean(0); N = np.zeros((24, 3))
    for fi, (ax, s) in enumerate(FACES):
        b, c = (ax + 1) % 3, (ax + 2) % 3; q = [_idx[cid(ax, s, b, x, c, y), ax] for x, y in signs]
        n = unit(np.cross(W[q[2]] - W[q[0]], W[q[3]] - W[q[1]])); n = n if n @ (W[q].mean(0) - cw) > 0 else -n; N[q] = n
    used = np.unique(F); m = np.zeros(24, int); m[used] = range(len(used))
    S.add(mat, W[used], N[used], UV[used], m[F], tint() if col is None else col, cast, zone, E[used])

class Frame:
    """벽면 좌표 (u 가로, v 높이, w 두께)를 월드로 옮긴다."""
    def __init__(self, o, yaw): self.o = A(o, float); self.u = A([math.cos(yaw), 0, -math.sin(yaw)]); self.w = A([math.sin(yaw), 0, math.cos(yaw)]); self.v = A([0, 1., 0])
    def __call__(self, P): P = np.atleast_2d(P); return self.o + P[:, :1] * self.u + P[:, 1:2] * self.v + P[:, 2:3] * self.w

class Arch:
    """첨두아치. a 반폭, k는 반지름/반폭(2면 정삼각형 아치)"""
    def __init__(self, x, a, spring, k=1.7, sill=0): self.x, self.a, self.s, self.R, self.sill = x, a, spring, a * k, sill; self.h = math.sqrt(self.R ** 2 - (self.R - a) ** 2); self.end = math.pi - math.acos((self.R - a) / self.R)
    def half(self, v, ring=0):
        """높이 v에서 바깥 테두리의 반폭. 없으면 0"""
        if v < self.sill: return 0
        if v <= self.s: return self.a + ring
        d = (self.R + ring) ** 2 - (v - self.s) ** 2; return max(0, math.sqrt(d) - (self.R - self.a)) if d > 0 else 0
    def arc(self, side, t, r=0):
        """t 0(기둥)에서 1(꼭대기)까지, r만큼 바깥"""
        end = math.acos(min(1, (self.R - self.a) / (self.R + r))); an = t * end; rr = self.R + r
        return A([self.x + side * (rr * math.cos(an) - (self.R - self.a)), self.s + rr * math.sin(an)])

def wall(S, fr, width, top, th=.7, arches=(), ring=.42, course=.46, length=.95, mat='stone', holes=(), cast=True, back=True, ch=.022, v0=0, uvs=.42, keepuv=False, zone=None, shade=None, erode=.35):
    """돌쌓기 벽. top(u)는 부서진 윗선 높이. arches는 Arch 목록, holes는 (u,v)->bool"""
    rows = []; v = v0; vmax = max(top(u) for u in np.linspace(0, width, 60)) + course
    while v < vmax:
        h = course * rng.uniform(.8, 1.2); u = -rng.uniform(0, length * .8); row = []
        while u < width:
            l = length * rng.uniform(.6, 1.4); u0, u1 = max(0, u), min(width, u + l); u += l
            if width - u1 < length * .35: u1 = width; u = width
            segs = [(u0, u1)]
            for a in arches:
                for half in [max(a.half(v + h, ring), a.half(v + h * .5, ring) * .0)] if v + h > a.sill + .01 else []:
                    L, R = a.x - half, a.x + half; n = []
                    for p, q in segs:
                        if half <= 0 or q <= L or p >= R: n.append((p, q)); continue
                        if p < L - .06: n.append((p, L))
                        if q > R + .06: n.append((R, q))
                    segs = n
            for p, q in segs:
                c = (p + q) / 2
                if v + h * .5 < top(c) + rng.uniform(-.25, .25) * course and not any(f(c, v + h / 2) for f in holes) and q - p > .05: row.append((p, q))
        if rows and row:  # 받쳐 주는 돌이 없으면 뺀다
            under = rows[-1][2] + [(a.x - q, a.x + q) for a in arches for q in [a.half(v - .02, ring)] if q > 0]
            row = [(p, q) for p, q in row if sum(max(0, min(q, b) - max(p, a)) for a, b in under) > (q - p) * .6 or any(f((p + q) / 2, v - .1) for f in holes)]
        rows.append((v, h, row)); v += h
    cover = lambda row, p, q: sum(max(0, min(q, b) - max(p, a)) for a, b in row) > (q - p) * .93
    for i, (v, h, row) in enumerate(rows):
        for j, (p, q) in enumerate(row):
            sk = {4} if not back else set()
            if j and row[j - 1][1] > p - .02: sk.add(0)
            if j + 1 < len(row) and row[j + 1][0] < q + .02: sk.add(1)
            openT = not (i + 1 < len(rows) and cover(rows[i + 1][2], p, q)); bare = openT and not (i + 1 < len(rows) and any(b > p + .03 and a < q - .03 for a, b in rows[i + 1][2]))
            if not openT: sk.add(3)
            if i == 0 or cover(rows[i - 1][2], p, q): sk.add(2)
            S.add(mat, fr([[p, v, 0], [q, v, 0], [q, v + h * (.7 if bare else 1), 0], [p, v + h * (.7 if bare else 1), 0]]), np.tile(fr.w, (4, 1)), np.zeros((4, 2)), [[0, 1, 2], [0, 2, 3]], [.25] * 3, False, zone)  # 줄눈으로 하늘이 새지 않게 막는 판
            j1 = rng.uniform(-.012, .012); e = .006; c = tint(.74, 1.06, .04)
            if shade: c = c * shade((p + q) / 2, v + h / 2)
            block(S, mat, [p - e, v - e, -th / 2 + j1], [q + e, v + h + e, th / 2 + j1], fr, sk, ch=ch * (1.3 if openT else 1), chip=.6 if bare else .15 if openT else .10, drop=erode if bare else 0, col=c, cast=cast, uvs=uvs, keepuv=keepuv, zone=zone)
    return rows

def voussoirs(S, fr, a, r0=0, r1=.42, th=.8, w0=0, n=None, keep=(0, 1), mat='stone', cast=True, col=None, ch=.02, zone=None):
    """아치 테두리 돌. keep=(시작,끝)은 왼쪽 밑동 0에서 오른쪽 밑동 1까지 남길 범위"""
    n = n or max(5, round(a.R * a.end / .42))
    for side in (-1, 1):
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n; g = t0 / 2 if side < 0 else 1 - t0 / 2
            if not keep[0] <= g <= keep[1]: continue
            def warp(P, side=side):
                Q = np.zeros_like(P)
                for k, (t, r, w) in enumerate(P): Q[k, :2] = a.arc(side, t, r); Q[k, 2] = w
                return fr(Q)
            # t축을 길이 단위로 다루려고 블록을 미터로 만들고 다시 나눈다
            L = a.R * a.end / n
            block(S, mat, [i * L - .004, r0, w0 - th / 2], [(i + 1) * L + .004, r1, w0 + th / 2], lambda P: warp(P * A([1 / (n * L), 1, 1])), ch=ch, chip=.08, jit=.006, col=col if col is not None else tint(.78, 1.08, .04), cast=cast, zone=zone, skip=() if i in (0, n - 1) else (0, 1))

def sweep(S, path, prof, mat='stone', up=(0, 1, 0), col=1, cast=True, uvs=.42, caps=True, zone=None, side=None):
    """닫힌 단면 prof(n,2)를 path(m,3)를 따라 민다. 단면 x는 옆, y는 바깥"""
    P = np.asarray(path, float); prof = np.asarray(prof, float); m, n = len(P), len(prof); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    X = np.tile(A(side, float), (m, 1)) if side is not None else np.cross(T, up); X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-6); Y = np.cross(X, T)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; per = np.r_[0, np.cumsum(np.linalg.norm(np.roll(prof, -1, 0) - prof, axis=1))]
    V, N, UV, F = [], [], [], []; off = rng.uniform(0, 1, 2); cen = prof.mean(0)
    for i in range(n):
        a, b = prof[i], prof[(i + 1) % n]; d = b - a; nn = unit([d[1], -d[0]]); nn = nn if nn @ ((a + b) / 2 - cen) > 0 else -nn; k = len(V) * 1
        k = sum(len(x) for x in V)
        V += [P + X * a[0] + Y * a[1], P + X * b[0] + Y * b[1]]; N += [X * nn[0] + Y * nn[1]] * 2
        UV += [np.c_[s * uvs, np.full(m, per[i] * uvs)] + off, np.c_[s * uvs, np.full(m, per[i + 1] * uvs)] + off]
        for j in range(m - 1): F += [[k + j, k + j + 1, k + m + j], [k + j + 1, k + m + j + 1, k + m + j]]
    if caps:
        for j, sg in ((0, -1), (m - 1, 1)):
            k = sum(len(x) for x in V); V.append(P[j] + X[j] * prof[:, :1] + Y[j] * prof[:, 1:]); N.append(np.tile(T[j] * sg, (n, 1))); UV.append(prof * uvs + off); F += [[k, k + i, k + i + 1] for i in range(1, n - 1)]
    S.add(mat, np.vstack(V), np.vstack(N), np.vstack(UV), F, np.full(3, col) if np.isscalar(col) else col, cast, zone)

def lathe(S, o, prof, seg=16, mat='stone', mod=None, col=None, cast=True, uvs=.42, M=None, capTop=False, hard=.6, zone=None):
    """회전체. prof[(r,y)], mod(theta,y,r)->r. 꺾임이 큰 곳은 정점을 나눈다"""
    prof = [tuple(p) for p in prof]; th = np.linspace(0, 2 * math.pi, seg + 1); V, UV, F = [], [], []; off = rng.uniform(0, 1, 2)
    rings = []
    for i in range(len(prof) - 1): rings.append((prof[i], prof[i + 1]))
    N = []
    def ring(p):
        r, y = p; R = np.full(seg + 1, r) if mod is None else mod(th, y, np.full(seg + 1, float(r))); return np.c_[np.sin(th) * R, np.full(seg + 1, y), np.cos(th) * R]
    dirs = [unit([b[1] - a[1], -(b[0] - a[0])]) for a, b in rings]; L = 0; rm = max(p[0] for p in prof)
    for i, (a, b) in enumerate(rings):
        d = dirs[i]; da = unit(d + dirs[i - 1]) if i and d @ dirs[i - 1] > hard else d; db = unit(d + dirs[i + 1]) if i + 1 < len(rings) and d @ dirs[i + 1] > hard else d
        k = len(V) * (seg + 1); l = math.dist(a, b); V += [ring(a), ring(b)]
        for dd in (da, db): N.append(np.c_[np.sin(th) * dd[0], np.full(seg + 1, dd[1]), np.cos(th) * dd[0]])
        UV += [np.c_[th * rm * uvs, np.full(seg + 1, L * uvs)] + off, np.c_[th * rm * uvs, np.full(seg + 1, (L + l) * uvs)] + off]; L += l
        for j in range(seg): F += [[k + j, k + j + 1, k + seg + 1 + j], [k + j + 1, k + seg + 2 + j, k + seg + 1 + j]]
    V, N, UV = np.vstack(V), np.vstack(N), np.vstack(UV)
    if capTop:
        k = len(V); r, y = prof[-1]; R = ring(prof[-1])[:-1]; V = np.vstack([V, R, [[0, y, 0]]]); N = np.vstack([N, np.tile([0, 1, 0], (seg + 1, 1))]); UV = np.vstack([UV, R[:, [0, 2]] * uvs + off, [off]]); F += [[k + j, k + (j + 1) % seg, k + seg] for j in range(seg)]
    if M is not None: V, N = V @ M.T, N @ M.T
    S.add(mat, V + A(o), N, UV, F, tint(.8, 1.05, .04) if col is None else col, cast, zone)

def shaft(S, o, r, h, broken=0, seg=14, M=None, cast=True, zone=None, col=None):
    """원통 북(drum)을 쌓은 기둥. broken>0이면 윗면이 비스듬히 깨진다"""
    y = 0; o = A(o, float); M = np.eye(3) if M is None else M
    while y < h - .05:
        d = min(rng.uniform(.8, 1.3), h - y); last = y + d >= h - .05; g = .012
        if not last or not broken: lathe(S, o + M @ A([0, y, 0]), [(r - .02, 0), (r, g), (r, d - g), (r - .02, d)], seg, M=M, capTop=last, cast=cast, zone=zone, col=col)
        else:
            th = np.linspace(0, 2 * math.pi, seg + 1); ph = rng.uniform(0, 6); C = np.c_[np.sin(th), th * 0, np.cos(th)]; tl = rng.uniform(.25, .42) * broken
            def lid(k): e = rng.uniform(-.045, .045, seg + 1); e[-1] = e[0]; return np.maximum(.05, d * (.56 + tl * k * np.cos(th - ph)) + e)
            H = [lid(1), lid(.8), lid(.4)]; V = [C * r, C * r + np.c_[th * 0, H[0], th * 0], C * r * .8 + np.c_[th * 0, H[1] + .03, th * 0], C * r * .4 + np.c_[th * 0, H[2] + .02, th * 0]]
            nl = unit([-tl * d * math.sin(ph) / r, 1, -tl * d * math.cos(ph) / r]); N = [C, C, nl + C * .35, np.tile(nl, (seg + 1, 1))]; N = [n / np.linalg.norm(n, axis=1, keepdims=True) for n in N]
            UV = [np.c_[th * r, v[:, 1] + k * .2] * .42 for k, v in enumerate(V)]; F = []
            for k in range(3):
                for j in range(seg): b = k * (seg + 1) + j; F += [[b, b + 1, b + seg + 1], [b + 1, b + seg + 2, b + seg + 1]]
            k = 4 * (seg + 1); V.append([[0, d * .58, 0]]); N.append([nl]); UV.append([[0, 0]]); F += [[3 * (seg + 1) + j, 3 * (seg + 1) + j + 1, k] for j in range(seg)]
            S.add('stone', np.vstack(V) @ M.T + o + M @ A([0, y, 0]), np.vstack(N) @ M.T, np.vstack(UV), F, tint(.8, 1.05) if col is None else col, cast, zone)
        y += d

def base(S, o, r, cast=True, zone=None):
    o = A(o, float); w = r * 1.55; block(S, 'stone', o + [-w, -.3, -w], o + [w, .22, w], skip=(2,), ch=.03, cast=cast, zone=zone)
    lathe(S, o + [0, .22, 0], [(r * 1.45, 0), (r * 1.5, .05), (r * 1.45, .11), (r * 1.22, .14), (r * 1.18, .19), (r * 1.3, .23), (r * 1.3, .27), (r * 1.02, .32)], 18, cast=cast, zone=zone)
def capital(S, o, r, h=.55, cast=True, zone=None, M=None):
    """잎 모양 돌기가 두 단으로 나온 고딕 주두"""
    def mod(th, y, R): b = math.exp(-((y - h * .42) / (h * .13)) ** 2) * .16 + math.exp(-((y - h * .78) / (h * .12)) ** 2) * .22; ph = 0 if y < h * .6 else math.pi / 8; return R * (1 + b * np.maximum(0, np.cos(8 * (th + ph))) ** 1.0)
    o = A(o, float); lathe(S, o, [(r, 0), (r * 1.14, .03), (r * 1.14, .07), (r, .1), (r * 1.04, h * .28), (r * 1.12, h * .42), (r * 1.1, h * .52), (r * 1.2, h * .66), (r * 1.38, h * .8), (r * 1.36, h * .88), (r * 1.42, h)], 32, mod=mod, cast=cast, zone=zone, M=M)
    if M is None: w = r * 1.55; block(S, 'stone', o + [-w, h, -w], o + [w, h + .17, w], ch=.03, cast=cast, zone=zone)

def rotm(ax, an): ax = unit(ax); K = A([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); return np.eye(3) + math.sin(an) * K + (1 - math.cos(an)) * K @ K
def randrot(): q = unit(rng.normal(size=4)); w, x, y, z = q; return A([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def tube(S, pts, rad, seg=7, mat='bark', cast=True, col=1, uvs=.5, zone=None):
    P, r = np.asarray(pts, float), np.asarray(rad, float); m = len(P); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); th = np.linspace(0, 2 * math.pi, seg + 1)
    X = unit(np.cross(T[0], [.3, .1, 1])); V, N, UV = [], [], []; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; k = max(1, round(2 * math.pi * r[0] * uvs * 1.5)); o = rng.random()
    for i in range(m):
        X = unit(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X); D = np.outer(np.cos(th), X) + np.outer(np.sin(th), Y); w = 1 + .1 * np.sin(th * 3 + i) * (r[i] > .06); V.append(P[i] + D * (r[i] * w)[:, None]); N.append(D); UV.append(np.c_[th / (2 * math.pi) * k + o, np.full(seg + 1, s[i] * uvs)])
    F = [f for i in range(m - 1) for j in range(seg) for b in [i * (seg + 1) + j] for f in ([b, b + 1, b + seg + 1], [b + 1, b + seg + 2, b + seg + 1])]
    S.add(mat, np.vstack(V), np.vstack(N), np.vstack(UV), F, np.full(3, col), cast, zone)

def tree(S, o, h, cast=True, depth=4, lean=(0, 0), zone=None):
    """불탄 고목"""
    def grow(p, d, l, r, lv):
        n = 7 if lv == 0 else 5 if lv < 2 else 4 if lv < 3 else 2; pts, rad = [p], [r]; d = unit(d)
        for i in range(n): d = unit(d + rng.normal(0, .16 + .05 * lv, 3) + A([0, .05, 0])); p = p + d * l / n; pts.append(p); rad.append(r * (1 - .55 * (i + 1) / n) if lv < depth else r * (1 - .95 * (i + 1) / n))
        if lv == 0: rad[0] *= 1.7; rad[1] *= 1.08
        tube(S, pts, rad, 9 if lv == 0 else 6 if lv == 1 else 4 if lv < 4 else 3, cast=cast and lv < 3, zone=zone, col=rng.uniform(.8, 1.1))
        if lv >= depth: return
        for _ in range([5, 4, 3, 3][min(lv, 3)] + rng.integers(0, 2)):
            t = rng.uniform(.45 if lv == 0 else .2, 1); i = min(n - 1, int(t * n)); q = pts[i] + (pts[i + 1] - pts[i]) * (t * n - i); side = unit(np.cross(d, rng.normal(size=3))); a = rng.uniform(.5, 1.15)
            grow(q, d * math.cos(a) + side * math.sin(a) + A([0, .18, 0]), l * rng.uniform(.5, .82), rad[i] * rng.uniform(.4, .62), lv + 1)
    grow(A(o, float) - [0, .2, 0], [lean[0], 1, lean[1]], h * .5, h * .027, 0)
    for k in range(5): a = k * 1.256 + rng.uniform(-.3, .3); r = h * .027; D = A([math.sin(a), 0, math.cos(a)]); tube(S, [A(o) + [0, r * 2.2, 0], A(o) + D * r * 1.6 + [0, r * .8, 0], A(o) + D * r * 4.5 + [0, -.1, 0]], [r * .8, r * .55, r * .2], 5, zone=zone, cast=False)
