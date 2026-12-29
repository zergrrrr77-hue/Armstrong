"""숏보드: 185cm, 로커, 핀 셋. 노즈가 +X, 데크가 +Y, 오른쪽 레일이 +Z. 원점은 보드 한가운데 바닥면이 아니라 두께의 중심이다."""
import numpy as np
from rig import norm

L, HALF, THICK = 1.85, .238, .060
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
_OX = np.array([-.925, -.915, -.88, -.82, -.70, -.50, -.25, 0, .20, .40, .58, .72, .82, .885, .915, .925]); _OW = np.array([.045, .066, .098, .128, .166, .203, .228, .2385, .2365, .218, .180, .132, .086, .047, .022, .004])


def outline(x):
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(_OX, _OW)(np.clip(x, -L / 2, L / 2))
def rocker(x): return np.where(x > 0, .125 * (np.maximum(x, 0) / .925) ** 2.35, .052 * (np.maximum(-x, 0) / .925) ** 2.0)
def half_thick(x): return THICK / 2 * (1 - .72 * np.clip(np.abs(x + .03) / .94, 0, 1) ** 3.0)
def deck(x, z=0.):
    """데크 높이"""
    w = np.maximum(outline(x), 1e-4); q = np.clip(np.abs(z) / w, 0, 1); return rocker(x) + half_thick(x) * (1 - q ** 3.2 * .92)


def section(x, k=9):
    """한 단면의 (z, y) 고리. 데크 가운데에서 오른쪽 레일을 돌아 바닥 가운데까지"""
    w, h, r = float(outline(x)), float(half_thick(x)), float(rocker(x)); a = np.linspace(0, 1, k) ** .8; top = [(q * w * .985, r + h * (1 - q ** 3.2 * .92)) for q in a]; conc = .004 * ss(-.8, -.3, x) * ss(.7, .2, x)
    bot = [(q * w * .985, r - h * (1 - .22 * q ** 7) + conc * (1 - q ** 2)) for q in a[::-1]]; edge = [(w, r - h * .10), (w * .997, r - h * .52)]; return np.array(top + edge + bot)


def shape():
    """→ v, n, uv, tri. uv: 위 절반이 데크, 아래 절반이 바닥"""
    X = np.concatenate([-.925 + .925 * (1 - np.cos(np.linspace(0, np.pi / 2, 17))) , .925 * np.sin(np.linspace(0, np.pi / 2, 17))[1:]]); X[0] += .001; X[-1] -= .001
    V, N, UV, F = [], [], [], []; S = [section(x) for x in X]; m = len(S[0]); half = 10
    for s in (1, -1):
        for lo, hi, top in ((0, half + 1, 1), (half, m, 0)):
            base = sum(len(q) for q in V); P = np.array([[[x, y, z * s] for z, y in sec[lo:hi]] for x, sec in zip(X, S)]); a, b = P.shape[:2]; V.append(P.reshape(-1, 3)); f = []
            for i in range(a - 1):
                for j in range(b - 1): p, q = i * b + j, i * b + b + j; f += [[p, p + 1, q], [p + 1, q + 1, q]]
            f = np.array(f) + base; F.append(f[:, ::-1] if s < 0 else f); u = P[..., 0] / L * .985 + .5; v = .25 + P[..., 2] / .52 * .5 * (1 if top else -1) + (0 if top else .5); UV.append(np.stack([u, v], -1).reshape(-1, 2))
    v, uv, tri = np.concatenate(V), np.concatenate(UV), np.concatenate(F)
    # 앞뒤 끝 막기
    for i in (0, len(X) - 1):
        ring = [np.array([X[i], y, z]) for z, y in S[i]]; base = len(v); pts = np.array(ring + [q * [1, 1, -1] for q in ring[::-1]]); c = pts.mean(0); v = np.concatenate([v, pts, [c]]); uv = np.concatenate([uv, np.tile([(X[i] / L * .985 + .5), .25], (len(pts) + 1, 1))]); k = len(pts); f = np.array([[base + j, base + (j + 1) % k, base + k] for j in range(k)]); a = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]).sum(0)[0]; tri = np.concatenate([tri, f if a * (1 if i else -1) > 0 else f[:, ::-1]])
    # 부드러운 법선: 같은 자리의 점을 합쳐서 센다
    key = np.unique(np.round(v * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); fn = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]); acc = np.zeros((key.max() + 1, 3))
    for i in range(3): np.add.at(acc, key[tri[:, i]], fn)
    n = norm(acc[key]); assert n[(half + 1) * 16][1] > .5
    # 핀
    def fin(x0, z0, cant, toe, chord, depth, side):
        nonlocal v, n, uv, tri
        r = []
        for q in np.linspace(0, 1, 7):
            c = chord * (1 - q ** 2.2) ** .5 * (1 - .15 * q) + .004; sweep = -.075 * q ** 1.5 * depth / .115
            for t, w in ((.5, 0), (.15, 1), (-.25, .8), (-.5, 0), (-.25, -.8), (.15, -1)): r.append([t * c + sweep, -q * depth, w * .0040 * (1 - .75 * q)])
        p = np.array(r); ca, sa = np.cos(cant), np.sin(cant); p = np.stack([p[:, 0], p[:, 1] * ca - p[:, 2] * sa * 0, p[:, 2] + p[:, 1] * -sa * side], 1); ct, st = np.cos(toe * side), np.sin(toe * side); p = np.stack([p[:, 0] * ct + p[:, 2] * st, p[:, 1], -p[:, 0] * st + p[:, 2] * ct], 1); y = float(rocker(x0) - half_thick(x0)) + .004; p = p + [x0, y, z0]; f = []
        for i in range(6):
            for j in range(6): a, b = i * 6 + j, i * 6 + (j + 1) % 6; f += [[a, b, a + 6], [b, b + 6, a + 6]]
        f = np.array(f); g = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); cen = p.reshape(7, 6, 3).mean(1).repeat(6, 0)
        if (g * (p[f].mean(1) - cen[f[:, 0]])).sum() < 0: f = f[:, ::-1]; g = -g
        nn = np.zeros_like(p)
        for i in range(3): np.add.at(nn, f[:, i], g)
        uu = np.tile([.006, .985], (len(p), 1)) + np.stack([np.tile([1, .7, .3, 0, .3, .7], 7) * .03, np.repeat(np.linspace(0, 1, 7), 6) * -.03], 1); b = len(v); v, n, uv, tri = np.concatenate([v, p]), np.concatenate([n, norm(nn)]), np.concatenate([uv, uu]), np.concatenate([tri, f + b])
    fin(-.66, .142, .11, .05, .112, .112, 1); fin(-.66, -.142, .11, .05, .112, .112, -1); fin(-.79, 0, 0, 0, .108, .112, 1)
    # 뒷발 패드의 킥: 얇은 쐐기
    return v, n, uv, tri
