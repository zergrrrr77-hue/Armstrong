"""서퍼의 개성: 70년대풍 선글라스, 목에 두른 반다나, 비즈 팔찌, 콧수염, 손으로 찍은 듯한 타투. 도안은 모두 여기서 새로 그린다."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from rig import BI, BONES, norm

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def grid(P, close=False, flip=False):
    """(a, b, 3) 격자 → 정점, 법선, uv, 삼각형"""
    P = np.asarray(P, float); a, b = P.shape[:2]; du = np.gradient(P, axis=0); dv = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) if close else np.gradient(P, axis=1)
    if close: dv[:, 0] = dv[:, -1] = P[:, 1] - P[:, -2]
    n = norm(np.cross(du, dv)) * (-1 if flip else 1); U, V = np.meshgrid(np.linspace(0, 1, b), np.linspace(0, 1, a)); F = []
    for i in range(a - 1):
        for j in range(b - 1): p = i * b + j; F += [[p, p + b, p + 1], [p + 1, p + b, p + b + 1]]
    F = np.array(F); return P.reshape(-1, 3), n.reshape(-1, 3), np.stack([U, V], -1).reshape(-1, 2), F[:, ::-1] if flip else F


def tube(path, r, sides=6, up=(0, 1, 0), closed=False, flat=1.):
    path = np.asarray(path, float); T = norm((np.roll(path, -1, 0) - np.roll(path, 1, 0)) if closed else np.gradient(path, axis=0))
    if closed: path, T = np.vstack([path, path[:1]]), np.vstack([T, T[:1]])
    r = np.broadcast_to(r, len(path)); a = np.linspace(0, 2 * np.pi, sides + 1); u = norm(np.asarray(up, float) - T * (T @ np.asarray(up, float))[:, None]); s = np.cross(T, u)
    P = path[:, None] + (s[:, None] * np.cos(a)[None, :, None] * flat + u[:, None] * np.sin(a)[None, :, None]) * r[:, None, None]
    v, n, uv, F = grid(P, True); out = (n * (v - np.repeat(path, sides + 1, 0))).sum(1).mean(); return (v, n, uv, F) if out > 0 else (v, -n, uv, F[:, ::-1])


def ray(tree, o, d):
    h = tree.ray_cast(Vector(o), Vector(d)); return None if h[0] is None else np.array(h[0])


def ring(tree, c, axis, front, heights, k=28, far=.16):
    """몸 둘레를 바깥에서 안으로 쏘아 잰 고리. heights: (축 방향 높이, 살에서 띄우는 거리, 각도별 높이 함수)"""
    axis = norm(np.asarray(axis, float)); f = norm(np.asarray(front, float) - axis * (axis @ front)); s = np.cross(axis, f); A = np.linspace(0, 2 * np.pi, k + 1); rows = []
    for h, off, fn in heights:
        row = []
        for a in A:
            d = f * np.cos(a) + s * np.sin(a); o = c + axis * (h + fn(a)); p = ray(tree, o + d * far, -d); r = (p - o) @ d if p is not None else .055; row.append((o, d, r))
        R = np.array([x[2] for x in row]); R[-1] = R[0]
        for _ in range(3): R[:-1] = np.maximum(R[:-1], (np.roll(R[:-1], 1) + np.roll(R[:-1], -1)) / 2); R[-1] = R[0]
        rows.append([o + d * (r + off(a)) for (o, d, _), r, a in zip(row, R, A)])
    return np.array(rows)


def build(H, src, head):
    """→ [dict(name, v, n, F, uvv, W)]"""
    out = []; J = H.J; tree = src.bvh; c, R = H.eye
    def add(name, g, W): v, n, uv, F = g; out.append(dict(name=name, v=v, n=n, F=F, uvv=np.clip(uv, 0, 1), W=W if isinstance(W, np.ndarray) else np.tile(np.eye(len(BONES))[BI[W]], (len(v), 1))))
    # ---- 선글라스: 크고 둥근 테, 아래로 갈수록 옅어지는 호박색 렌즈
    t = np.linspace(0, 2 * np.pi, 27)[:-1]; ct, st = np.cos(t), np.sin(t); pw = lambda x, p: np.sign(x) * np.abs(x) ** p; ox, oy = .0268 * pw(ct, .86), .0232 * pw(st, .86); ox = ox * (1 + .07 * st); cx, cy = c[0] + .0025, c[1] - .0035
    yaw, tilt = np.radians(9), np.radians(5); place = lambda x, y, z: np.stack([cx + x * np.cos(yaw) + z * np.sin(yaw), cy + y, z * np.cos(yaw) - x * np.sin(yaw) + y * np.tan(tilt)], -1); rim = place(ox, oy, 0 * ox); need = []
    for k in (1.04, .8, .5):
        for p in place(ox * k, oy * k, 0 * ox):
            h = ray(tree, [p[0], p[1], .5], [0, 0, -1]); need += [h[2] - p[2]] if h is not None else []
    z0 = max(need) + .0025; print('안경 앞으로', round(z0 - c[2] - R, 4)); rim = rim + [0, 0, z0]
    q = np.array([0, .4, .75, 1.]); L = np.array([place(ox * k, oy * k, 0 * ox + .0032 * (1 - k * k)) + [0, 0, z0] for k in q]); L = np.concatenate([L, L[:, :1]], 1); v, n, _, F = grid(L, True); ok = n[:, 2].mean() > 0; n = n if ok else -n; F = F if ok else F[:, ::-1]; n[:len(t) + 1] = norm(np.array([np.sin(yaw), 0, 1.])); uv = np.stack([(v[:, 0] - v[:, 0].min()) / np.ptp(v[:, 0]), (v[:, 1].max() - v[:, 1]) / np.ptp(v[:, 1])], 1)
    flip = lambda g: (g[0] * [-1, 1, 1], g[1] * [-1, 1, 1], g[2], g[3][:, ::-1]); both = lambda name, g, W: (add(name, g, W), add(name, flip(g), W)); both('lens', (v, n, uv, F), 'head'); both('frame', tube(rim, .0021, 5, (0, 0, 1), True, 1.25), 'head')
    i = int(np.argmin(rim[:, 0] - .4 * rim[:, 1])); a = rim[i]; add('frame', tube([a, [a[0] * .5, a[1] + .003, a[2] + .0025], [0, a[1] + .004, a[2] + .0035], [-a[0] * .5, a[1] + .003, a[2] + .0025], a * [-1, 1, 1]], .0021, 5), 'head')
    hinge = rim[int(np.argmax(rim[:, 0] + .5 * rim[:, 1]))]; ear = H.real([.0, 1.612, .050]); path = [hinge]
    for k in np.linspace(.12, 1, 6):
        z = hinge[2] + (ear[2] - hinge[2]) * k; y = hinge[1] + (ear[1] - hinge[1]) * k; h = ray(tree, [.3, y, z], [-1, 0, 0]); path.append([max(h[0] + .0022, hinge[0] if k < .3 else 0) if h is not None else path[-1][0], y, z])
    path += [path[-1] + np.array([-.002, -.012, -.010]), path[-1] + np.array([-.006, -.028, -.016])]; both('frame', tube(path, .0019, 5, (1, 0, 0), False, 1.3), 'head')
    # ---- 반다나: 앞에서 묶고 뒤로 세모꼴이 늘어진다
    N = J['neck'] * [0, 1, 1]; ax = norm(np.array([0, 1, .42])); base = N * .62 + J['chest'] * [0, .0, 0] + J['neck'] * [0, .38, .38] + ax * .010; fold = lambda k, w: lambda a: k + w * (np.sin(a * 5 + 1) * .5 + np.sin(a * 9 + 2.2) * .35 + .4)
    dip = lambda a: -.012 * np.cos(a); rows = ring(tree, base, ax, [0, 0, 1], [(-.012, fold(.002, .001), dip), (-.010, fold(.0085, .003), dip), (.002, fold(.0115, .004), dip), (.014, fold(.0085, .003), dip), (.019, fold(.0015, .001), dip)], 30); g = grid(rows, True); s = (g[1] * (g[0] - np.repeat(rows.mean(1), 31, 0))).sum(1).mean(); g = g if s > 0 else (g[0], -g[1], g[2], g[3][:, ::-1]); g = (g[0], g[1], g[2] * [1, .16], g[3]); add('scarf', g, src.at(g[0])[0])
    def cloth(P, d, off, uv0, uv1, back):   # 살 위에 얹은 천
        Q = np.array(P); a, b = Q.shape[:2]
        for i in range(a):
            for j in range(b): h = ray(tree, Q[i, j] - np.array(d) * .3, d); Q[i, j, 2] = (h[2] if h is not None else Q[i, j, 2]) - d[2] * (off + .0035 * np.sin(j * 1.9 + i * .8) ** 2)
        g = grid(Q); g = g if (g[1][:, 2].mean() * -d[2]) > 0 else (g[0], -g[1], g[2], g[3][:, ::-1]); g = (g[0], g[1], np.stack([Q[..., 0].ravel() / .34 + .5, .16 + (Q[0, :, 1].max() - Q[..., 1].ravel()) / .235], 1), g[3]); add('scarf', g, src.at(g[0])[0])
    top = base[1] + .004; cloth([[[x * (1 - .95 * k) * .074, top + .010 - k * .165 - .014 * (1 - k) * abs(x), 0] for x in np.linspace(-1, 1, 11)] for k in np.linspace(0, 1, 8)], [0, 0, 1], .0060, np.array([0, .32]), (1, 1), True)
    y0 = rows[2, 0][1] - .012; kn = rows[2, 0] + [0, -.010, .004]; add('scarf', tube([kn + [-.012, .004, -.004], kn + [-.006, .002, .003], kn, kn + [.006, -.002, .003], kn + [.012, -.004, -.004]], [.004, .010, .0115, .010, .004], 7), src.at(kn[None])[0].repeat(40, 0))
    for sgn, ln in ((1, .070), (-1, .054)): cloth([[[sgn * (.004 + k * ln * .55) + x * (.006 + .016 * np.sin(np.pi * min(1, k * .85 + .1))) , y0 - k * ln, 0] for x in (-1, 0, 1)] for k in np.linspace(0, 1, 6)], [0, 0, -1], .0055, np.array([.1, .4]), (.5, .9), False)
    # ---- 왼손목의 비즈 두 줄
    f = norm(J['handL'] - J['foreL'])
    for h, r in ((-.026, .0032), (-.037, .0027)): p = ring(tree, J['handL'] + f * h, f, [0, 0, 1], [(0, lambda a: r * .7, lambda a: 0)], 22, .08)[0][:-1]; add('bead', tube(p, r, 5, f, True), 'wristL')
    return out


def moustache(H, src, clump):
    """콧수염: 인중에서 입꼬리 너머로 처지는 짧은 다발"""
    out = []; rng = np.random.default_rng(5); q = H.canon(H.v); lip = src.A[:, 0] > .5; H.lip = my = float(q[lip & (np.abs(q[:, 0]) < .010), 1].max()); print('윗입술', my)
    for k in np.linspace(-1, 1, 27):
        s = np.sign(k) or 1; x = .027 * k; y = my + .0095 - .0085 * abs(k) ** 1.8; P = []; d = np.array([s * (.25 + .75 * abs(k)), -1.05 + .25 * abs(k), 0]); d /= np.linalg.norm(d); L = (.0085 + .0070 * abs(k) ** 2) * rng.uniform(.9, 1.15)
        for i in range(4): p = H.real(np.array([x, y, .3]) + d * L * i / 3); h = ray(src.bvh, p, [0, 0, -1]); P.append(h + [0, 0, [.0002, .0026, .0030, .0014][i]])
        v, n, uv, f, _ = clump(np.array(P), .0026, .0014, np.array([0, .2, 1]), 3, (0, .25), taper=.5); uv[:, 0] += rng.random() * .7; uv[:, 1] = .10 + .45 * uv[:, 1]; out.append(dict(name='hair', v=v, n=n, F=f, uvv=uv, W=src.at(v)[0]))
    return out


# ---- 타투 도안(흰 선이 잉크) ----
Z = 640
def _pen(fn):
    im = Image.new('L', (Z, Z)); d = ImageDraw.Draw(im); c = lambda p: [(Z / 2 + x * Z / 2, Z / 2 - y * Z / 2) for x, y in p]
    def line(p, w=15, o=255): w = int(w * 1.45); q = c(p); d.line(q, fill=o, width=w, joint='curve'); [d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=o) for x, y in q]
    fill = lambda p, o=255: d.polygon(c(p), fill=o); dot = lambda x, y, r, o=255: d.ellipse([Z / 2 + (x - r) * Z / 2, Z / 2 - (y + r) * Z / 2, Z / 2 + (x + r) * Z / 2, Z / 2 - (y - r) * Z / 2], fill=o); fn(line, fill, dot); return np.asarray(im) / 255.
arc = lambda x, y, r, a, b, k=40, e=1.: [(x + r * np.cos(t), y + r * e * np.sin(t)) for t in np.radians(np.linspace(a, b, k))]


def _sun(l, f, d):
    l(arc(0, 0, .40, 0, 360)); l(arc(0, 0, .31, 0, 360), 8)
    for i in range(16): a = i * np.pi / 8; r = .92 if i % 2 == 0 else .72; w = .075; f([(np.cos(a - w * 1.8) * .48, np.sin(a - w * 1.8) * .48), (np.cos(a + .06) * r, np.sin(a + .06) * r), (np.cos(a + w * 1.8) * .48, np.sin(a + w * 1.8) * .48)], 255 if i % 2 == 0 else 150)
    l(arc(-.12, .05, .07, 20, 160), 11); l(arc(.12, .05, .07, 20, 160), 11); l(arc(0, -.04, .15, 210, 330), 11); l([(0, .06), (-.03, -.04), (.02, -.05)], 9)
def _swallow(l, f, d):
    f([(-.10, .06), (-.45, .52), (-.95, .72), (-.70, .42), (-.62, .30), (-.44, .10), (-.22, -.10)]); f([(.06, .14), (.20, .55), (.62, .95), (.52, .55), (.46, .36), (.32, .10), (.14, -.02)]); f([(-.26, -.10), (-.05, .14), (.20, .16), (.40, .02), (.52, -.10), (.38, -.12), (.16, -.20), (-.10, -.24)]); f([(-.10, -.24), (-.26, -.10), (-.62, -.46), (-.86, -.90), (-.52, -.60), (-.36, -.92), (-.30, -.52)])
    for a, b in (((-.30, .26), (-.62, .54)), ((-.24, .12), (-.52, .32)), ((.18, .26), (.40, .66)), ((.22, .12), (.42, .40))): l([a, b], 9, 0)
    l(arc(.12, -.06, .16, 200, 300), 9, 0); d(.40, -.04, .022, 0)
def _eye(l, f, d):
    l(arc(0, -.42, .80, 32, 148)); l(arc(0, .42, .80, 212, 328)); l(arc(0, 0, .23, 0, 360), 13); d(0, 0, .12); d(.05, .05, .035, 0)
    for i in range(9): a = np.radians(30 + i * 15); l([(np.cos(a) * .62, np.sin(a) * .52), (np.cos(a) * (.92 if i % 2 == 0 else .78), np.sin(a) * (.92 if i % 2 == 0 else .74))], 12)
    f([(0, -.45), (-.07, -.68), (0, -.84), (.07, -.68)])
def _palm(l, f, d):
    l([(-.10, -.85), (-.02, -.45), (.02, -.05), (0, .30)], 30)
    for i in range(6): y = -.75 + i * .17; l([(-.14 + .03 * i, y), (.02 + .012 * i, y + .02)], 9, 0)
    for a, b in ((165, 1.), (128, .85), (92, .62), (52, .85), (15, 1.), (200, .7), (-20, .7)):
        t = np.radians(a); p = [(np.cos(t) * r * b * .85, .30 + np.sin(t) * r * b * .60 - .42 * r * r * b) for r in np.linspace(0, 1, 9)]; l(p, 13)
        for q in p[2:]: l([q, (q[0] - .02 * np.cos(t), q[1] - .11)], 9)
    d(-.05, .26, .05); d(.06, .24, .05); l([(-.55, -.88), (.45, -.88)], 13); l([(-.30, -.97), (.62, -.97)], 9)
def _daisy(l, f, d):
    for i in range(9): a = i * 2 * np.pi / 9; c = np.array([np.cos(a), np.sin(a)]); s = np.array([-c[1], c[0]]); l([tuple(c * .20 + c * .62 * u + s * .16 * np.sin(np.pi * u) * k) for k, us in ((1, np.linspace(0, 1, 12)), (-1, np.linspace(1, 0, 12))) for u in us], 13); l([tuple(c * .32), tuple(c * .55)], 7)
    d(0, 0, .17); d(0, 0, .10, 0); d(0, 0, .05)
def _wave(l, f, d):
    l([(0, .95), (.70, 0), (0, -.95), (-.70, 0), (0, .95)]); l([(-.52, -.18), (-.30, -.10), (-.16, .16), (.04, .32), (.24, .24), (.28, .06), (.14, .02), (.10, .12)], 15); l([(.10, .02), (.18, -.12), (.52, -.18)], 13); l([(-.38, -.34), (-.15, -.28), (.10, -.36), (.38, -.32)], 11); l([(-.22, -.52), (0, -.48), (.22, -.53)], 9); d(.02, .58, .09)
def _moon(l, f, d):
    d(-.12, 0, .62); d(.16, .10, .54, 0)
    for x, y, r in ((.42, .42, .20), (.62, -.12, .12), (.22, -.10, .11)): f([(x + r * (1 if i % 2 == 0 else .36) * np.cos(np.pi / 2 + i * np.pi / 4), y + r * (1 if i % 2 == 0 else .36) * np.sin(np.pi / 2 + i * np.pi / 4)) for i in range(8)])
def _bolt(l, f, d): f([(.18, .95), (-.42, -.08), (-.04, -.02), (-.22, -.95), (.44, .20), (.06, .14)]); l([(.36, .92), (.14, .36), (.62, .40)], 9)
def _shroom(l, f, d):
    f(arc(0, .10, .72, 0, 180, 40, .95) + [(-.50, -.02), (.50, -.02)]); [d(x, y, r, 0) for x, y, r in ((-.30, .30, .11), (.10, .52, .12), (.40, .22, .09), (.02, .14, .07))]; l([(-.16, -.04), (-.20, -.55), (-.26, -.82), (.26, -.82), (.20, -.55), (.16, -.04)], 14)
    for x in (-.55, -.40, .42, .56): l([(x, -.88), (x + .03, -.62)], 9)
def _stem(l, f, d):
    l([(.05, -.95), (-.04, -.55), (.05, -.10), (0, .32)], 13)
    for x, y, s in ((-.04, -.60, -1), (.02, -.35, 1), (.04, -.12, -1)): p = [(x + s * u * .42, y + .26 * u + .12 * np.sin(np.pi * u) * k) for k, us in ((1, np.linspace(0, 1, 9)), (-1, np.linspace(1, 0, 9))) for u in us]; l(p, 11); l([(x, y), (x + s * .36, y + .22)], 7)
    for i in range(7): a = np.radians(-20 + i * 36.7); c = np.array([np.cos(a), np.sin(a)]); s = np.array([-c[1], c[0]]); l([tuple(np.array([0, .52]) + c * .10 + c * .32 * u + s * .10 * np.sin(np.pi * u) * k) for k, us in ((1, np.linspace(0, 1, 9)), (-1, np.linspace(1, 0, 9))) for u in us], 11)
    d(0, .52, .09)
def _bands(l, f, d):
    l([(-1, .42), (1, .42)], 46); l([(-1, .16), (1, .16)], 17); l([(x, -.12 + (.09 if i % 2 else -.05)) for i, x in enumerate(np.linspace(-1, 1, 25))], 15)
def _board(l, f, d):
    p = [(.20 * np.sin(np.pi * u) ** .62 * k, -.92 + 1.84 * u) for k, us in ((1, np.linspace(0, 1, 20)), (-1, np.linspace(1, 0, 20))) for u in us]; l(p); l([(0, -.86), (0, .86)], 7); l([(-.19, .22), (.19, .34)], 26); l([(-.19, .06), (.19, .18)], 10); l([(.36, .6), (.62, .74)], 9); l([(.38, .48), (.66, .50)], 9)


def tattoos(H, P, N):
    """→ (왼쪽 잉크, 오른쪽 잉크). P는 왼쪽 절반의 자리이고 오른쪽은 x를 뒤집어 읽는다."""
    from scipy.ndimage import map_coordinates
    J = H.J; cy = J['clavL'][1]; res = []
    arm = lambda s, t, a='upper', b='fore': J[a + s] * (1 - t) + J[b + s] * t
    def limb(a, b, out): u = norm(a - b); n = norm(np.asarray(out, float) - u * (u @ np.asarray(out, float))); return u, n
    uL, uR, fL, fR = [limb(*x) for x in ((J['upperL'], J['foreL'], [.8, .5, -.35]), (J['upperR'], J['foreR'], [-.8, .5, -.35]), (J['foreL'], J['handL'], [.6, .5, -.6]), (J['foreR'], J['handR'], [-.6, .5, -.6]))]; up = np.array([0, 1., 0]); kn = lambda s, dy, dz=0: J['knee' + s] + [0, dy, dz]
    sets = {1: [(_sun, [.098, cy - .128, 0], up, [.10, 0, -1], .060), (_moon, [.088, cy - .050, 0], up, [0, 0, 1], .026), (_daisy, arm('L', .42), *uL, .040), (_palm, arm('L', .42, 'fore', 'hand'), *fL, .050), (_bolt, kn('L', .085), up, [.3, 0, 1], .030), (_wave, kn('L', -.125), up, [.8, 0, -.6], .044)],
            -1: [(_swallow, [-.098, cy - .118, 0], up, [-.10, 0, -1], .064), (_eye, arm('R', .40), *uR, .046), (_bands, arm('R', .56, 'fore', 'hand'), fR[0], None, .034), (_shroom, arm('R', .22, 'fore', 'hand'), *fR, .026), (_stem, [-.112, cy - .235, 0], norm(np.array([.12, 1, 0])), [-.55, 0, 1], .064), (_board, kn('R', -.130), norm(np.array([.18, 1, 0])), [-.35, 0, -1], .056)]}
    for side in (1, -1):
        p, n = P * [side, 1, 1], N * [side, 1, 1]; ink = np.zeros(len(P))
        for fn, c, u, d, r in sets[side]:
            im = _pen(fn); q = p - np.asarray(c, float); u = norm(np.asarray(u, float)); y = q @ u
            if d is None: k = (np.linalg.norm(q - np.outer(y, u), axis=1) < .07) & (np.abs(y) < r * 1.2); e = norm(np.cross(u, [0, 0, 1.])); a = np.arctan2(q @ np.cross(u, e), q @ e); x = a / np.pi * r; w = 1.
            else: d = norm(np.asarray(d, float)); d = norm(d - u * (d @ u)); e = np.cross(u, d); x = q @ e; z = q @ d; k = (z > -.02) & (z < .16) & (np.abs(x) < r * 1.1) & (np.abs(y) < r * 1.1); w = ss(.02, .20, n @ d)
            v = np.zeros(len(P)); v[k] = map_coordinates(im, [(1 - y[k] / r) * Z / 2, (1 + x[k] / r) * Z / 2], order=1, mode='constant'); ink = np.maximum(ink, v * w)
        res.append(ink)
    return res
