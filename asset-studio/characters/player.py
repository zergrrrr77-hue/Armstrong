"""떠돌이 검객: 두건, 낡은 천, 가죽, 한쪽 어깨와 가슴에만 남은 강철."""
import numpy as np
from kit import *
from rigbody import build, region, skin, BI
from boss import Shell, deg, sgn, wrapang, RIM
from props import longsword, pouch

M = 'macrodetails/'
TARGETS = {M + 'caucasian-male-young': .5, M + 'asian-male-young': .5, M + 'universal-male-young-averagemuscle-averageweight': .75, M + 'universal-male-young-averagemuscle-minweight': .25}
HEIGHT = 1.80

TORSO = Shell([[.80, .205, .165, .160, .0], [.88, .190, .150, .152, .0], [.96, .176, .134, .140, -.002], [1.03, .157, .118, .118, -.006], [1.08, .150, .114, .110, -.010], [1.16, .156, .124, .116, -.012], [1.25, .172, .136, .130, -.014], [1.34, .182, .134, .140, -.016], [1.42, .172, .112, .132, -.014], [1.48, .135, .085, .108, -.006], [1.53, .085, .07, .08, .005]], p=.92)


def cloth_tube(path, radii, nu, mat, bone, tree, grow=.14, steps=130, name='', gravity=(0, -3, 0), pin=1, fold=.0, **kw):
    """몸을 감싼 천 관을 실제보다 길게 자라게 해 주름을 만든다."""
    from cloth import drape
    p = np.asarray(path, float); n = len(p); t = norm(np.gradient(p, axis=0)); u0 = norm(np.array([0, 0, 1.]) - t[0] * t[0][2]); ups = []
    for i in range(n): u0 = norm(u0 - t[i] * np.dot(u0, t[i])); ups.append(u0)
    ups = np.array(ups); side = np.cross(ups, t); h = np.linspace(0, 2 * np.pi, nu, endpoint=False); R = np.asarray(radii)[:, None] * np.ones(nu)
    P = p[:, None] + (np.sin(h)[None, :] * R)[..., None] * side[:, None] + (np.cos(h)[None, :] * R)[..., None] * ups[:, None]; P = P.transpose(1, 0, 2)
    w = np.zeros((nu, n)); w[:, :pin] = 1; w[:, -pin:] = 1
    X = drape(P, tree, True, w, grow=(.02, grow), gravity=gravity, steps=steps, off=.006, bend=.5, jitter=.004, seed=len(name), smooth=1)
    X = np.concatenate([X, X[:1]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=-1))]); per = 2 * np.pi * np.mean(radii); U, V = np.meshgrid(np.linspace(0, per, nu + 1), L, indexing='ij')
    q = Part(X.reshape(-1, 3), grid_faces(nu + 1, n), np.stack([U, V], -1).reshape(-1, 2), mat, bone, None, name, sharp=180, **kw)
    n_ = grid_normals(X[:-1], True); n_ = np.concatenate([n_, n_[:1]]); c = X - X[:-1].mean(0)[None]; s = np.sign((n_ * c).sum()); q.n = (n_ * s).reshape(-1, 3); q.f = [list(z) for z in (q.f if s > 0 else [z[::-1] for z in q.f])]; return q


def torso(H, tree):
    out = []
    # 누빈 조끼
    quilt = lambda y, th: -.0035 * np.abs(np.sin(th * 11)) ** .0 * 0 + .003 * np.abs(np.cos(th * 9)) ** .6
    hs = np.linspace(0, 360, 109)[:-1]; ys = np.linspace(.885, 1.49, 27)
    out.append(plate(TORSO.grid(ys, hs, .0, quilt), 'quilt', 'torso', closed=True, bead=.004, beads=(1, 1, None, 1), name='vest', lip=.02))
    # 왼가슴의 강철판. 비스듬한 가장자리
    keel = lambda y, th: .010 * bump(th, .10, .20) * smooth(1.12, 1.24, y) + .004 * bump(th, .2, .6)
    hh = np.linspace(-34, 82, 33); lo = lambda h: 1.150 + .06 * smooth(.2, 1.4, h) - .02 * np.exp(-((h - .05) / .25) ** 2) + .05 * smooth(0, -.6, h); hi = lambda h: 1.425 - .02 * smooth(.3, -.6, h) - .13 * smooth(.75, 1.45, h)
    out.append(plate(TORSO.grid(lambda h: np.linspace(lo(h), hi(h), 16), hh, .009, keel), 'steel', 'chest', bead=.0038, name='heart'))
    for h in np.linspace(-26, 74, 9): y = lo(deg(h)) + .013; p = TORSO.at(y, deg(h), .010, keel); out.append(rivet(p, p * [1, 0, 1], .0040, 'steel', 'chest', name='riv'))
    solid = bvh(out)
    # 가슴을 가로지르는 끈 둘과 등으로 이어지는 멜빵
    P, N = wrap_loop(solid, [0, 1.245, -.012], [.62, .78, .06], n=60, off=.001); out.append(ribbon(P, N, .036, .0035, 'strap', 'torso', closed=True, name='baldric'))
    i = np.argmin(np.abs(np.arctan2(P[:, 0], P[:, 2]) - deg(-32)) + (P[:, 2] < 0) * 9); out.append(buckle(P[i] + N[i] * .003, N[i], P[i + 1] - P[i], .052, .036, .0026, 'steel', 'chest', name='bkl'))
    P, N = wrap_loop(solid, [0, 1.17, -.012], [.05, 1, .10], n=56, off=.001); out.append(ribbon(P, N, .024, .003, 'strap', 'torso', closed=True, name='strap2'))
    # 넓은 허리띠와 비스듬한 칼띠
    P, N = wrap_loop(solid, [0, 1.045, -.006], [0, 1, 0], n=56, off=.002); out.append(ribbon(P, N, .074, .0045, 'leather', {'hips': .55, 'spine': .45}, closed=True, name='belt'))
    for dy in (-.024, .024): out.append(ribbon(P + [0, dy, 0] + N * .004, N, .013, .0026, 'strap', {'hips': .55, 'spine': .45}, closed=True, name='belt2'))
    c = TORSO.at(1.045, 0.0, .014)
    for dy in (-.024, .024): out.append(buckle(c + [.012, dy, -.001], [0, 0, 1], [1, 0, 0], .030, .024, .0022, 'steel', {'hips': .55, 'spine': .45}, name='bkl'))
    s2 = bvh(out); P, N = wrap_loop(s2, [0, .992, -.002], [.30, 1, .06], n=56, off=.002); out.append(ribbon(P, N, .034, .004, 'strap', 'hips', closed=True, name='swordbelt'))
    i = np.argmin(np.abs(np.arctan2(P[:, 0], P[:, 2]) - deg(24)) + (P[:, 2] < 0) * 9); out.append(buckle(P[i] + N[i] * .003, N[i], P[i + 1] - P[i], .048, .036, .0026, 'steel', 'hips', name='bkl'))
    out += pouch(TORSO.at(.975, deg(-58), .030), [-.85, 0, .52], .046, .052, .024, 'hips'); out += pouch(TORSO.at(.985, deg(-112), .026), [-.93, 0, -.37], .034, .040, .020, 'hips')
    # 칼집: 왼허리에서 뒤로 비스듬히
    a = np.array([.205, .985, .060]); d = norm(np.array([.10, -.62, -.72])); t = np.linspace(0, 1, 12); X = np.cross(d, [1, 0, 0]); X = norm(X); Z = np.cross(d, X); m = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    S = [a + d * k * .86 + (np.cos(m) * (.030 - .008 * k) * (1 - .8 * max(0, (k - .94) / .06)))[:, None] * X + (np.sin(m) * .0105 * (1 - .6 * max(0, (k - .94) / .06)))[:, None] * Z for k in np.concatenate([t[:-1], [.95, .98, 1]])]
    out.append(loft(S, 'leather', 'scab', name='scab', sharp=60))
    for k0, k1, g in ((-.004, .05, .003), (.30, .325, .0025), (.90, 1.004, .002)):
        S = [a + d * k * .86 + (np.cos(m) * ((.030 - .008 * k) * (1 - .8 * max(0, (k - .94) / .06)) + g * e))[:, None] * X + (np.sin(m) * (.0105 * (1 - .6 * max(0, (k - .94) / .06)) + g * e))[:, None] * Z for k, e in ((k0, .4), (k0 + .004, 1), (k1 - .004, 1), (k1, .4))]
        out.append(loft(S, 'steel', 'scab', name='chape', sharp=40))
    for k in (.03, .315): q = a + d * k * .86; out.append(ribbon([q + [-.012, .0, 0], q * .6 + TORSO.at(1.0, deg(74 + k * 60), .02) * .4, TORSO.at(1.005, deg(74 + k * 70), .018)], np.tile([.9, .1, .1], (3, 1)), .020, .003, 'strap', 'hips', name='hanger'))
    return out


def shoulder(H):
    """왼어깨에만 남은 세 겹 견갑"""
    J = H.J; u, e = J['upperL'], J['elbowL']; d = norm(e - u); L = Limb(u + [-.068, .066, -.004], u + d * .155 + [.012, 0, 0], (.75, .66, 0)); out = []
    prof = curve([0, .15, .35, .6, .85, 1], [.052, .092, .110, .110, .100, .092]); hs = np.concatenate([np.linspace(-112, -10, 13), [0], np.linspace(10, 112, 13)]); ridge = lambda t, h: .009 * bump(h, 0, .14)
    for i, (t0, t1) in enumerate([(0.02, .50), (.44, .74), (.68, .98)]):
        T = np.stack([np.linspace(t0, t1 + .03 * np.exp(-(deg(h) / .35) ** 2), 12 if i == 0 else 6) for h in hs])
        out.append(plate(L.grid(T, hs, 0, lambda t, h, r: prof(t) + .030 - .005 * i + ridge(t, h) + .004 * smooth(t0, t1, t) ** 3), 'steel', {'pauldL': 1 - .3 * i, 'upperL': .3 * i} if i else 'pauldL', bead=.0036, name=f'paul{i}'))
        for h in (-88, 88) if i else range(-88, 89, 22): p = L.at(t1 - .05, deg(h), prof(t1) + .033 - .005 * i + ridge(0, deg(h))); out.append(rivet(p, p - L.a - (L.b - L.a) * t1, .0042, 'steel', 'pauldL', name='riv'))
    return out


def arms(H, tree):
    J = H.J; out = []; u, e, w = J['upperL'], J['elbowL'], J['handL']; back = norm(norm(u - e) + norm(w - e)) * -1; bc = tree
    pts = [u + norm(u - e) * .01, u * .6 + e * .4, e + back * .004, e * .55 + w * .45]; f = curve([0, .4, .75, 1], *np.array(pts).T); t = np.linspace(0, 1, 40)
    out.append(cloth_tube(f(t), curve([0, .3, .65, .8, 1], [.074, .064, .058, .056, .046])(t), 36, 'linen', 'skin', bc, grow=.16, name='sleeve', mirror=True))
    F = Limb(e, w, back, tree, .1).measure(); hs = np.linspace(-180, 180, 29)[:-1]
    out.append(plate(F.grid(np.linspace(.34, 1.0, 9), hs, .0, lambda t, h, r: r + .009 + .004 * smooth(.5, .34, t)), 'leather', {'foreL': .5, 'wristL': .5}, closed=True, bead=.0024, name='bracer', mirror=True))
    for h in (-44, 0, 44):   # 강철 덧대
        hh = np.linspace(h - 17, h + 17, 7); tt = np.stack([np.linspace(.40 - .03 * np.cos((x - h) / 17 * 1.5), .94 + .03 * np.cos((x - h) / 17 * 1.5), 9) for x in hh])
        out.append(plate(F.grid(tt, hh, 0, lambda t, x, r: r + .0125 + .003 * bump(x, deg(h), .15)), 'steel', {'foreL': .5, 'wristL': .5}, bead=.0018, lip=.004, name='splint', mirror=True))
    s = bvh(out[1:]); ax = norm(w - e)
    for t in (.46, .88): P, N = wrap_loop(s, e + (w - e) * t, ax, n=26, off=.0005, reach=.12, start=back); out.append(ribbon(P, N, .015, .0024, 'strap', {'foreL': .5, 'wristL': .5}, closed=True, name='bstrap', mirror=True)); out.append(buckle(P[7] + N[7] * .002, N[7], P[8] - P[7], .022, .017, .0014, 'steel', {'foreL': .5, 'wristL': .5}, name='bkl', mirror=True))
    n = vnormals(H); f, ft = region(H, lambda S, v: (S[:, BI['handL']] > .5) & (v[:, 0] > 0)); q, inv = np.unique(f, return_inverse=True)
    out.append(Part(H.v[q] + n[q] * .0022, inv.reshape(f.shape), H.vt[ft].reshape(-1, 2), 'leather', H.S[q], None, 'glove', True, 1.0, uv_is_corner=True, sharp=180))
    return out


def vnormals(H):
    n = np.zeros_like(H.v); q = H.bf; c = np.cross(H.v[q[:, 2]] - H.v[q[:, 0]], H.v[q[:, 3]] - H.v[q[:, 1]])
    for i in range(4): np.add.at(n, q[:, i], c)
    return norm(n)


def legs(H, tree):
    J = H.J; out = []; h0, k, a = J['thighL'], J['kneeL'], J['footL']; bc = tree
    pts = [h0 + [-.006, -.005, 0], h0 + [-.002, -.08, 0], h0 * .5 + k * .5, k + [0, 0, .004], k * .72 + a * .28]; f = curve([0, .2, .5, .85, 1], *np.array(pts).T); t = np.linspace(0, 1, 56)
    out.append(cloth_tube(f(t), curve([0, .2, .5, .85, 1], [.110, .108, .092, .076, .060])(t), 44, 'cloth', 'skin', bc, grow=.13, name='trouser', mirror=True, texel=.8))
    S = Limb(k, a, (0, 0, 1), tree, .12).measure(); hs = np.linspace(-180, 180, 37)[:-1]
    fold = lambda t, h: .0040 * np.sin(t * 58 + 1.6 * np.cos(h + .6) + 2 * np.sin(h * 2)) * bump(t, .80, .13) + .0025 * np.sin(t * 41 + 2 * np.sin(h)) * bump(t, .5, .2)
    top = lambda h: .215 - .055 * np.cos(h) ** 2 * (np.cos(h) > 0)
    out.append(plate(S.grid(np.stack([np.linspace(top(deg(h)), 1.02, 30) for h in hs]), hs, 0, lambda t, h, r: r + .012 + fold(t, h) + .008 * smooth(.34, .2, t)), 'leather', 'shinL', closed=True, bead=.003, beads=(1, 1, None, 1), name='shaft', mirror=True))
    # 접힌 장화 목
    out.append(plate(S.grid(np.stack([np.linspace(top(deg(h)) - .006, top(deg(h)) + .125 + .02 * np.sin(deg(h) * 3), 7) for h in hs]), hs, 0, lambda t, h, r: r + .020 + .006 * np.sin(np.pi * np.clip((t - top(h)) / .12, 0, 1)) + .004 * np.sin(h * 5) * smooth(.24, .36, t)), 'leather', 'shinL', closed=True, bead=.0026, name='cuff', mirror=True))
    out += boot(H); s = bvh(out[1:])
    for t in (.44, .60): P, N = wrap_loop(s, k + (a - k) * t, norm(k - a), n=32, off=.0, reach=.16); out.append(ribbon(P, N, .020, .003, 'strap', 'shinL', closed=True, name='lstrap', mirror=True)); out.append(buckle(P[6] + N[6] * .003, N[6], P[7] - P[6], .030, .024, .0018, 'steel', 'shinL', name='bkl', mirror=True))
    # 왼무릎 보호대 하나만
    D = Limb(k + [0, .075, .004], k - [0, .080, .000], (0, 0, 1)); hh = np.linspace(-98, 98, 23); cop = lambda t, h, r: .080 * np.sqrt(np.clip(1 - ((t - .5) / .66) ** 2, 0, 1)) + .014 * bump(h, 0, .25) * bump(t, .48, .25) + .010
    out.append(plate(D.grid(np.linspace(0, 1, 13), hh, 0, cop), 'steel', 'kneeL', bead=.0036, name='poleyn')); 
    for y in (.052, -.056): P = np.array([D.at(.5 - y / .155, deg(x), cop(.5 - y / .155, deg(x), 0) - .001) for x in np.linspace(96, 264, 15)]); out.append(ribbon(P, norm(P - (k * [1, 0, 1] + [0, 1, 0] * P[:, 1:2])), .020, .003, 'strap', 'kneeL', name='kstrap'))
    return out


def boot(H):
    J = H.J; a, t = J['footL'], J['toeL']; f = norm((t - a) * [1, 0, 1]); s = np.array([f[2], 0, -f[0]]); s = s if s[0] > 0 else -s; heel = a * [1, 0, 1] - f * .064; L = .318; out = []
    wid = curve([-.08, -.05, 0, .15, .4, .65, .85, .96, 1], [.0008, .022, .034, .039, .040, .051, .046, .026, .005]); hgt = curve([-.08, -.05, 0, .12, .25, .42, .62, .82, .95, 1], [.08, .095, .108, .118, .124, .094, .070, .056, .040, .022])
    hh = np.linspace(-90, 90, 23); X, Hh = np.meshgrid(np.concatenate([[-.08, -.065, -.04], np.linspace(0, .9, 17), [.94, .98, 1]]), deg(hh)); wr = .0035 * np.sin(X * 50 + np.cos(Hh) * 3) * bump(X, .52, .09) + .003 * np.sin(X * 60) * bump(X, .25, .08)
    P = heel + f * X[..., None] * L + s * ((wid(X) + wr * .5) * sgn(np.sin(Hh), .72))[..., None] + np.array([0, 1., 0]) * (.012 + (hgt(X) - .012 + wr) * sgn(np.maximum(np.cos(Hh), 0), .72))[..., None]
    n = grid_normals(P, False); P = P if n[..., 1].sum() > 0 else P[::-1]; out.append(plate(P, 'leather', 'footrig', bead=.002, lip=0, name='foot', mirror=True))
    x = np.linspace(-.075, 1, 18); ring = np.concatenate([np.stack([x, np.ones(18)], 1), np.stack([x[::-1], -np.ones(18)], 1)]); base = heel + f * ring[:, :1] * L + s * (ring[:, 1:] * (wid(ring[:, 0])[:, None] + .005))
    out.append(loft(np.stack([base * [1, 0, 1] + [0, y, 0] for y in (.0, .004, .016)]), 'strap', 'footrig', name='sole', mirror=True, sharp=40))
    S = bvh(out); c = heel + f * .33 * L + [0, .05, 0]; P, N = wrap_loop(S, c, norm(f * .55 + np.array([0, .84, 0])), n=30, off=.0005, reach=.25); out.append(ribbon(P, N, .018, .003, 'strap', 'footL', closed=True, name='fstrap', mirror=True))
    return out


def head(H, tree):
    """천으로 감싼 얼굴과 깊은 두건, 어깨를 덮는 케이프 깃"""
    from cloth import drape
    out = []; F = Shell([[1.53, .055, .06, .06, .03], [1.58, .058, .078, .07, .035], [1.62, .064, .092, .08, .035], [1.67, .072, .100, .09, .035], [1.72, .077, .099, .095, .034], [1.77, .076, .092, .095, .030], [1.81, .066, .070, .085, .022]], p=1)
    nose = lambda y, th: .016 * bump(th, 0, .16) * bump(y, 1.682, .022) + .0022 * np.sin(y * 260 + th * 3.2 + np.sin(th * 2) * 2)
    hs = np.linspace(-100, 100, 41)
    out.append(plate(F.grid(lambda h: np.linspace(1.545, 1.698 + .010 * np.exp(-(h / .22) ** 2) - .012 * smooth(.3, 1.3, abs(h)), 22), hs, .003, nose), 'wrap', 'head', th=.003, bead=.0022, lip=.006, name='mask', texel=1.2))
    out.append(plate(F.grid(lambda h: np.linspace(1.748 - .008 * smooth(.3, 1.3, abs(h)), 1.80, 9), hs, .005, lambda y, th: .002 * np.sin(y * 240 - th * 3)), 'wrap', 'head', th=.003, bead=.0022, lip=.006, name='browwrap', texel=1.0))
    out.append(plate(F.grid(np.linspace(1.68, 1.76, 5), hs[::4], -.012), 'void', 'head', bead=0, lip=0, k=1, name='inside', texel=.2))
    # 목을 감은 천
    for i, (y, r, tl) in enumerate([(1.545, .083, .10), (1.572, .078, -.16), (1.598, .080, .05)]):
        h = np.linspace(0, 2 * np.pi, 37)[:-1]; P = np.stack([np.sin(h) * r * 1.02, y + tl * .12 * np.sin(h + i * 1.7) + .012 * np.cos(h), .016 + np.cos(h) * r * 1.12], -1)
        out.append(tube(P, .021 + .003 * np.sin(h * 5 + i), 'scarf', {'neck': .7, 'chest': .3}, sides=10, closed=True, name='scarf', flat=.75, up=np.stack([np.sin(h), .3 + 0 * h, np.cos(h)], -1), sharp=180))
    # 두건: 앞 테두리에서 뒤통수까지 아치를 잇는다
    nu, nv = 53, 34; a = np.linspace(-1, 1, nu); t = np.linspace(0, 1, nv)
    W = curve([0, .10, .35, .65, .88, 1], [.094, .102, .108, .098, .072, .050]); top = curve([0, .08, .30, .55, .80, 1], [1.800, 1.826, 1.840, 1.818, 1.742, 1.640]); z = curve([0, .10, .35, .62, .86, 1], [.152, .128, .050, -.052, -.122, -.142]); yb = curve([0, .3, .7, 1], [1.535, 1.52, 1.50, 1.48]); wb = curve([0, .3, .7, 1], [.070, .115, .125, .085])
    P = np.zeros((nu, nv, 3))
    for j, k in enumerate(t):
        g = a * np.pi * .5; T_, b = top(k), yb(k); c = np.cos(g); y = b + (T_ - b) * sgn(np.maximum(c, 0), .66); low = smooth(1.66, 1.50, y); x = sgn(np.sin(g), .85) * (W(k) * (1 - low) + wb(k) * low); peak = np.exp(-(a / .13) ** 2)
        P[:, j] = np.stack([x, y + .003 * peak * (1 - k), z(k) - (.040 * (1 - c) ** 1.5) * (1 - k) + .004 * peak * (1 - k) ** 3], -1)
    w = np.zeros((nu, nv)); w[:, 0] = 1; w[:, 1] = .6; w[:1] = 1; w[-1:] = 1; w[:, -1] = 1
    X = drape(P, tree, False, w, grow=(.045, .07), gravity=(0, -5, 0), steps=110, off=.012, bend=.35, jitter=.002, smooth=1)
    X = orient(X, np.array([0, 1.7, 0])); U, V = np.meshgrid(np.linspace(0, .62, nu), np.linspace(0, .42, nv), indexing='ij')
    hood = plate(X, 'hood', 'hood', th=.004, bead=.0042, lip=0, k=3, beads=(1, .0, .0, .0), name='hood', texel=1.15); out.append(hood)
    # 안감: 뒤집힌 안쪽 면
    ins = X - grid_normals(X, False) * .006; g = Part(ins.reshape(-1, 3), [q[::-1] for q in grid_faces(nu, nv)], np.stack([U, V], -1).reshape(-1, 2), 'lining', 'hood', None, 'lining', texel=.45, sharp=180); out.append(g)
    return out


def cowl(solid):
    from cloth import drape
    nu, nv = 88, 19; u = np.linspace(0, 2 * np.pi, nu, endpoint=False); v = np.linspace(0, 1, nv); R = .315 + .045 * np.clip(-np.cos(u), 0, 1) - .05 * np.clip(np.cos(u), 0, 1) - .055 * np.clip(np.sin(u), 0, 1); r = .108 + (R[:, None] - .108) * v[None]
    P = np.stack([np.sin(u)[:, None] * r * 1.10, 1.575 - .012 * np.cos(u)[:, None] + .11 * np.sin(np.pi * np.minimum(1, v * 1.3))[None] + (.018 * np.sin(u * 9 + 1) + .010 * np.sin(u * 5))[:, None] * v, np.cos(u)[:, None] * r + .005], -1); w = np.zeros((nu, nv)); w[:, 0] = 1
    X = drape(P, bvh(solid), True, w, grow=(.05, 0), off=.006, steps=200, smooth=2)
    X = np.concatenate([X, X[:1]]); uv = np.stack(np.meshgrid(np.linspace(0, 1, nu + 1), v, indexing='ij'), -1); p = Part(X.reshape(-1, 3), grid_faces(nu + 1, nv), uv.reshape(-1, 2), 'shawl', 'shawl', None, 'shawl', sharp=180)
    n = grid_normals(X, False); p.f = p.f if n[nu // 2, nv // 2, 1] > 0 else [q[::-1] for q in p.f]; return p


def full():
    H = build(TARGETS, HEIGHT); body = Part(H.v, H.bf, H.v[:, :2], 'bone', 'x'); tree = bvh([body]); T, S, A = torso(H, tree), shoulder(H), arms(H, tree)
    Hd = head(H, tree); P = T + S + A + legs(H, tree) + Hd + longsword(); solid = [body]
    for p in T[:2] + A[:1] + [q for q in Hd if q.name in ('hood', 'scarf')]:
        solid.append(p)
        if p.mirror: solid.append(Part(p.v * [-1, 1, 1], [q[::-1] for q in p.f], p.uv, p.mat, p.bone))
    return H, P, [cowl(solid)]


# ---- 실행용 정보 ----
import drapes
LOOK = dict(cape=(.030, .040, .050), dark=.45, grime=.62); CLOTH_UV = {'shawl': drapes.SHAWL}


def joints(H): H.J['charm'] = np.array([.205, .985, .060]); H.J['sword'] = np.array([1.6, 1.0, 0.])


def cloth_rig():
    return [drapes.sheet('cape', np.linspace(82, 278, 12), np.linspace(1.475, .33, 14), lambda t: .150 + .26 * t ** .8, lambda t: .125 + .20 * t ** .9, -.020, 'chest', drapes.CAPE, lambda h, t: -.03 * np.cos(h) * 0 - .035 * np.abs(np.sin(h)) * (1 - t)),
            drapes.sheet('coat', np.linspace(14, 346, 22), np.linspace(1.00, .52, 7), lambda t: .168 + .115 * t, lambda t: .135 + .125 * t, -.002, 'hips', drapes.COAT)]


def cloth_textures():
    c = LOOK['cape']; return drapes.compose([(drapes.COAT, 1.45, .50, dict(col=(.020, .017, .017), seed=5, tatter=.06, side=.006, holes=0, slits=6), False), (drapes.SHAWL, 1.55, .25, dict(col=c, seed=2, tatter=.022, side=0, holes=0, slits=0), True), (drapes.CAPE, 1.20, 1.16, dict(col=c, seed=9, tatter=.17, side=.010, holes=.06, slits=7), False)])


if __name__ == '__main__':
    import sys, scene, pickle, os
    out = sys.argv[1]; which = sys.argv[2].split(','); H, P, C = full(); P += C
    tri = sum((len(q) - 2) * (2 if p.mirror else 1) for p in P for q in p.f); print('TRIS', tri, len(P))
    for w in which:
        V = {'full': [(20, 4, 4.3, .98), (110, 4, 4.3, .98), (200, 4, 4.3, .98)], 'head': [(15, 2, 1.5, 1.62), (75, 6, 1.5, 1.62), (160, 10, 1.5, 1.62)], 'mid': [(20, 5, 1.7, 1.15), (75, 5, 1.7, 1.1), (-70, 8, 1.7, 1.05)], 'leg': [(20, 5, 2.2, .45), (90, 5, 2.2, .45), (180, 5, 2.2, .45)]}[w]
        scene.preview(P, out + '_' + w + '.png', V, size=(600, 900), samples=16)
