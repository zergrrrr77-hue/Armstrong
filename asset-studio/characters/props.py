"""칼, 향로, 주머니. 칼은 원점이 오른손, +Y가 칼끝, +X가 날 방향인 자기 좌표로 만들고 SWORD_AT에 놓는다."""
import numpy as np
from kit import *

SWORD_AT = np.array([1.6, 1.0, 0.0])


def section(w, t, fuller, m=16):
    """칼날 단면 (x=날 방향, z=두께). 가운데 홈이 있는 납작한 육각"""
    q = np.array([[1, 0], [.62, .78], [.30, 1], [.22, 1 - fuller], [0, 1 - fuller * 1.15], [-.22, 1 - fuller], [-.30, 1], [-.62, .78], [-1, 0], [-.62, -.78], [-.30, -1], [-.22, -1 + fuller], [0, -1 + fuller * 1.15], [.22, -1 + fuller], [.30, -1], [.62, -.78]])
    return np.stack([q[:, 0] * w, np.zeros(16), q[:, 1] * t], -1)


def longsword():
    out = []; b = 'sword'; y0, y1 = .098, 1.075
    t = np.concatenate([np.linspace(0, .86, 14), np.linspace(.9, 1, 7)]); S = []
    for k in t:
        w = (.0265 - .0085 * k) * np.sqrt(max(0, 1 - max(0, (k - .86) / .14) ** 2.2)) + .0004; th = .0042 - .0018 * k; f = .55 * (1 - smooth(.55, .66, k)); s = section(w, th * (1 - .7 * smooth(.9, 1, k)), f); s[:, 1] = y0 + (y1 - y0) * k; S.append(s)
    out.append(loft(S, 'blade', b, sharp=22, name='blade', texel=1.5))
    # 끝이 살짝 칼날 쪽으로 처진 십자 가드
    x = np.linspace(-1, 1, 23); p = np.stack([x * .112, .088 + .020 * np.abs(x) ** 2.2, 0 * x], -1); r = .0068 + .0045 * np.abs(x) ** 6 + .004 * np.exp(-(x / .16) ** 2)
    out.append(tube(p, r, 'steel', b, sides=8, up=np.tile([0, 0, 1.], (23, 1)), flat=.85, name='guard', texel=1.4))
    out.append(rbox([0, .090, 0], np.eye(3), (.020, .014, .0125), .004, 'steel', b, name='guardblock', texel=1.4))
    for s in (-1, 1): out.append(lathe([s * .114, .108, -.0001], [s * .114, .108, .0001], [0, 1], [.001, .001], 'steel', b, sides=3, name='x')) if 0 else None
    # 손잡이: 가죽 감개와 가운데 이음 고리
    y = np.linspace(-.165, .078, 60); R = .0135 + .0022 * np.sin(np.pi * (y + .165) / .243) + .0007 * np.sign(np.sin(y * 480)) * 1; h = np.linspace(0, 2 * np.pi, 13)[:-1]
    out.append(loft([np.stack([np.cos(h) * a * 1.12, np.full(12, yy), np.sin(h) * a * .9], -1) for a, yy in zip(R, y)], 'strap', b, sharp=80, name='grip', texel=1.4))
    out.append(lathe([0, -.052, 0], [0, -.040, 0], [0, .15, .5, .85, 1], [.0165, .0182, .0188, .0182, .0165], 'steel', b, sides=14, name='riser'))
    out.append(lathe([0, -.222, 0], [0, -.162, 0], [0, .03, .12, .4, .62, .85, .92, 1], [0, .0085, .0105, .0245, .0265, .0165, .0150, .0150], 'steel', b, sides=18, sz=.78, name='pommel', texel=1.4))
    return [place(p) for p in out if p is not None]


def greatsword():
    out = []; b = 'sword'; y0, y1 = .155, 1.32
    rng = np.random.default_rng(4); t = np.sort(np.concatenate([np.linspace(0, 1, 34), [.29, .30, .31, .555, .565, .575, .745, .755, .765]])); S = []
    for k in t:
        w = .038 + .012 * smooth(.02, .12, k) - .006 * smooth(.2, .8, k) + .010 * bump(k, .90, .10); th = .0085 - .004 * k; f = .55 * smooth(.10, .16, k) * (1 - smooth(.74, .84, k)); s = section(w, th, f)
        tip = max(0, (k - .90) / .10); s[:, 0] = np.where(s[:, 0] > 0, s[:, 0] * (1 - .10 * tip), s[:, 0]); s[:, 1] = y0 + (y1 - y0) * k
        # 비스듬히 잘린 칼끝: 날 쪽이 길고 등 쪽이 짧다
        s[:, 1] -= np.clip((-s[:, 0] / w + 1) / 2, 0, 1) * .135 * smooth(.72, 1, k); s[:, 2] *= 1 - .85 * smooth(.95, 1, k)
        for c, d, side in ((.30, .010, 1), (.565, .014, 1), (.755, .009, -1)):   # 이가 나간 자리
            if abs(k - c) < .004: s[0 if side > 0 else 8, 0] -= side * d
        S.append(s)
    out.append(loft(S, 'darkblade', b, sharp=20, name='blade', texel=1.25))
    # 칼목의 돌기: 두 손을 막는 작은 갈고리
    for s in (-1, 1): out.append(loft([np.array([[s * .030, .235 + a * .016, 0], [s * .030, .235, .006 * a], [s * .030, .235 - a * .022, 0], [s * .030, .235, -.006 * a]]) * 1.0 + np.array([s * k * .058, k * .030 + .018 * k * k, 0]) for k, a in [(0, 1.3), (.35, 1.0), (.7, .6), (1, .06)]], 'iron', b, sharp=30, name='lug', texel=1.2))
    x = np.linspace(-1, 1, 25); p = np.stack([x * .150, .128 + .030 * np.abs(x) ** 1.6 - .012 * np.exp(-(x / .2) ** 2), 0 * x], -1); r = .010 + .008 * np.abs(x) ** 5 + .007 * np.exp(-(x / .18) ** 2)
    out.append(tube(p, r, 'iron', b, sides=8, up=np.tile([0, 0, 1.], (25, 1)), flat=.75, name='guard', texel=1.2))
    out.append(rbox([0, .126, 0], np.eye(3), (.031, .024, .021), .007, 'iron', b, name='guardblock', texel=1.2))
    c = np.array([0, .128, .021]); 
    for z in (1, -1): out.append(lathe([0, .128, z * .018], [0, .128, z * .030], [0, .5, .9, 1], [.017, .017, .010, 0], 'trim', b, sides=14, front=(0, 1, 0), name='boss'))
    y = np.linspace(-.215, .108, 40); R = .0165 + .0025 * np.sin(np.pi * (y + .215) / .323) + .0009 * np.sin(y * 390); h = np.linspace(0, 2 * np.pi, 13)[:-1]
    out.append(loft([np.stack([np.cos(h) * a * 1.12, np.full(12, yy), np.sin(h) * a * .92], -1) for a, yy in zip(R, y)], 'strap', b, sharp=80, name='grip', texel=1.2))
    for yy in (-.075, .100, -.208): out.append(lathe([0, yy - .008, 0], [0, yy + .008, 0], [0, .15, .5, .85, 1], [.020, .0222, .0232, .0222, .020], 'iron', b, sides=14, name='ring'))
    out.append(lathe([0, -.300, 0], [0, -.212, 0], [0, .04, .18, .42, .55, .72, .9, 1], [0, .008, .013, .032, .034, .026, .019, .019], 'iron', b, sides=8, sz=.85, name='pommel', texel=1.2))
    return [place(p) for p in out]


def place(p): p.v = p.v + SWORD_AT; return p


def chain(a, b, n, r, wire, mat, bone):
    """처진 사슬"""
    a, b = np.array(a, float), np.array(b, float); d = norm(b - a); s = norm(np.cross(d, [0.3, .1, 1])); u = np.cross(d, s); L = np.linalg.norm(b - a) / n; out = []
    for i in range(n):
        c = a + (b - a) * (i + .5) / n; w = s if i % 2 else u; h = np.linspace(0, 2 * np.pi, 11)[:-1]
        out.append(tube(c + np.cos(h)[:, None] * d * L * .72 + np.sin(h)[:, None] * w * r, wire, mat, bone, sides=5, closed=True, name='chain', texel=.8))
    return merge(out, stack=True)


def censer(at, bone='charm'):
    """허리에 매단 쇠 향로. 틈으로 불씨가 보인다."""
    p = np.array(at, float); out = [chain(p, p - [0, .085, 0], 6, .0065, .0017, 'iron', bone)]; c = p - [0, .145, 0]; R = curve([0, .15, .4, .62, .8, 1], [.010, .026, .036, .034, .022, .006]); h = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    y = lambda t: c[1] - .048 + .106 * t
    for a in h: t = np.linspace(.12, .86, 9); out.append(tube(np.stack([c[0] + np.sin(a) * R(t), y(t), c[2] + np.cos(a) * R(t)], -1), .0032, 'iron', bone, sides=5, name='rib', texel=.8))
    for t in (.10, .46, .84): r = R(t) + .001; q = np.linspace(0, 2 * np.pi, 17)[:-1]; out.append(tube(np.stack([c[0] + np.sin(q) * r, np.full(16, y(t)), c[2] + np.cos(q) * r], -1), .0038, 'iron', bone, sides=5, closed=True, name='hoop', texel=.8))
    out.append(lathe([c[0], y(.8), c[2]], [c[0], y(1.12), c[2]], [0, .1, .35, .6, .8, 1], [.024, .024, .017, .007, .008, 0], 'iron', bone, sides=12, name='cap', texel=.8)); out.append(lathe([c[0], y(.14), c[2]], [c[0], y(-.12), c[2]], [0, .3, .6, 1], [.022, .014, .006, 0], 'iron', bone, sides=10, name='foot', texel=.8))
    t = np.linspace(.12, .84, 7); out.append(lathe([c[0], y(.12), c[2]], [c[0], y(.84), c[2]], (t - .12) / .72, R(t) * .72, 'coal', bone, sides=10, name='coal', texel=.8))
    return out


def pouch(at, out_dir, w, h, d, bone, up=(0, 1, 0)):
    """덮개가 있는 가죽 주머니"""
    z = norm(np.array(out_dir, float)); y = norm(np.array(up, float) - z * np.dot(up, z)); x = np.cross(y, z); c = np.array(at, float) + z * d; A = np.stack([x, y, z]); out = []
    S = []; a = np.linspace(0, 2 * np.pi, 20, endpoint=False); sq = lambda q, p: np.sign(q) * np.abs(q) ** p
    for t in np.linspace(0, 1, 9): k = (1 - .12 * t) * (np.sin(np.pi * np.clip(.18 + .72 * (1 - t), 0, 1)) ** .5); S.append(c + (sq(np.cos(a), .6) * w * k)[:, None] * x + (sq(np.sin(a), .7) * d * k * (1.1 - .3 * t))[:, None] * z + y * h * (t * 2 - 1))
    out.append(loft(S, 'leather', bone, sharp=60, name='pouch'))
    u = np.linspace(-1.05, 1.05, 9); v = np.linspace(0, 1, 9); fl = c + (u[:, None] * w * (1 - .10 * v[None] ** 2))[..., None] * x + (h * (1.04 - .02 * v - 1.15 * np.maximum(0, v - .30) * (1 - .22 * np.abs(u[:, None]) ** 2.5)))[..., None] * y + (d * (-.9 + 2.25 * np.minimum(1, v / .32) ** .6 - .10 * u[:, None] ** 2))[..., None] * z
    out.append(plate(orient(fl, c), 'leather', bone, th=.002, bead=.0014, lip=.006, name='flap'))
    q = c + z * d * 1.42 - y * h * .05; out.append(ribbon([q + y * h * 1.05, q + y * h * .4 + z * .002, q - y * h * .2 + z * .001, q - y * h * .75 - z * .004], np.tile(z, (4, 1)), w * .34, .0022, 'strap', bone, name='tongue')); out.append(buckle(q - y * h * .28 + z * .003, z, y, w * .55, w * .42, .0017, 'steel', bone, name='bkl'))
    return out
