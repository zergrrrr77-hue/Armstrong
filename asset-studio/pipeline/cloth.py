"""격자 천을 물체 위에 늘어뜨려 주름을 만드는 작은 PBD 풀이. 블렌더 천보다 제어가 쉽고 결과가 매번 같다."""
import numpy as np


def _pairs(nu, nv, closed, du, dv):
    I, J = np.meshgrid(np.arange(nu), np.arange(nv), indexing='ij'); A = I + du; B = J + dv
    ok = (B >= 0) & (B < nv) & ((A < nu) & (A >= 0) if not closed else True)
    a, b = (I * nv + J)[ok], ((A % nu) * nv + B)[ok]
    # 서로 겹치지 않는 묶음으로 나눈다
    key = ((I[ok] // max(1, abs(du))) if du else (J[ok] // max(1, abs(dv)))) % 2
    if du and closed and (nu // max(1, abs(du))) % 2: key = np.where(I[ok] >= nu - abs(du), 2, key)
    return [(a[key == k], b[key == k]) for k in range(3) if (key == k).any()]


def drape(P, tree, closed=False, pin=None, grow=(0, 0), gravity=(0, -9.8, 0), steps=220, off=.005, iters=14, bend=.25, damp=.06, friction=.5, floor=None, smooth=1, solid=None, dt=1 / 90, seed=1, jitter=.002, rest=None):
    """P[nu,nv,3]. pin 0~1 (1은 고정). grow: (u, v) 방향으로 천이 남는 비율. tree: 부딪칠 BVH"""
    nu, nv = P.shape[:2]; R = (P if rest is None else rest).reshape(-1, 3); x = P.reshape(-1, 3).astype(float).copy(); home = x.copy()
    x += np.random.default_rng(seed).standard_normal(x.shape) * jitter * (1 if pin is None else 1 - np.clip(pin.reshape(-1, 1), 0, 1))
    v = np.zeros_like(x); w = np.ones(len(x)) if pin is None else 1 - np.clip(pin.reshape(-1), 0, 1); g = np.array(gravity, float); C = []
    gu, gv = grow
    for du, dv, k in [(1, 0, 1), (0, 1, 1), (1, 1, .35), (1, -1, .35), (2, 0, bend), (0, 2, bend)]:
        for a, b in _pairs(nu, nv, closed, du, dv):
            s = 1 + (gu if dv == 0 else gv if du == 0 else (gu + gv) / 2); C.append((a, b, np.linalg.norm(R[a] - R[b], axis=1) * s, k))
    for it in range(steps):
        old = x.copy(); v = (v + g * dt) * (1 - damp); x = x + v * dt * w[:, None]
        for _ in range(iters):
            for a, b, L, k in C:
                d = x[b] - x[a]; l = np.maximum(np.linalg.norm(d, axis=1), 1e-9); W = w[a] + w[b]; W[W == 0] = 1
                c = (d / l[:, None]) * ((l - L) / W * k)[:, None]; np.add.at(x, a, c * w[a][:, None]); np.add.at(x, b, -c * w[b][:, None])
        if tree is not None:
            for i in np.nonzero(w > .02)[0]:
                q, n, _, d = tree.find_nearest(x[i].tolist(), off * 5)
                if q is None: continue
                n = np.array(n); h = np.dot(x[i] - np.array(q), n)
                if h < off:
                    x[i] += n * (off - h); t = x[i] - old[i]; t -= n * np.dot(t, n); x[i] -= t * friction
        if floor is not None: x[:, 1] = np.maximum(x[:, 1], floor)
        v = (x - old) / dt; m = np.linalg.norm(v, axis=1, keepdims=True); v *= np.minimum(1, 2.5 / np.maximum(m, 1e-9))
    X = x.reshape(nu, nv, 3)
    for _ in range(smooth):
        Y = X.copy(); u0 = np.roll(X, 1, 0) if closed else np.concatenate([X[:1], X[:-1]]); u1 = np.roll(X, -1, 0) if closed else np.concatenate([X[1:], X[-1:]])
        Y = X * .5 + (u0 + u1 + np.concatenate([X[:, :1], X[:, :-1]], 1) + np.concatenate([X[:, 1:], X[:, -1:]], 1)) * .125; k = w.reshape(nu, nv, 1); X = X * (1 - k) + Y * k
    return X
