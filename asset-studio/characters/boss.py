"""재의 검객: 그을린 전신 판금. parts()가 조각 목록을 돌려준다."""
import numpy as np
from kit import *
from rigbody import build, region, skin, BI
from props import greatsword, censer

M = 'macrodetails/'
TARGETS = {M + 'caucasian-male-young': 1, M + 'universal-male-young-maxmuscle-averageweight': 1}
HEIGHT = 1.84
sgn = lambda x, p: np.sign(x) * np.abs(x) ** p
deg = np.radians


class Shell:
    """높이별 반너비, 앞뒤 깊이 표로 만든 몸통 껍질"""
    def __init__(s, rows, p=.9):
        r = np.array(rows, float); s.f = curve(r[:, 0], *r[:, 1:].T); s.p = p

    def at(s, y, th, off=0.0, keel=None):
        y, th = np.broadcast_arrays(np.asarray(y, float), np.asarray(th, float)); w, df, db, cz = np.moveaxis(s.f(y), -1, 0)
        c = np.cos(th); d = np.where(c > 0, df, db) + off; x = (w + off) * sgn(np.sin(th), s.p); z = cz + d * sgn(c, s.p)
        if keel is not None: z = z + keel(y, th)
        return np.stack([x, y, z], -1)

    def grid(s, yf, hs, off=0.0, keel=None):
        """yf(th) → y배열(nv) 또는 배열"""
        H = np.radians(np.asarray(hs, float)); Y = np.stack([yf(h) for h in H]) if callable(yf) else np.repeat(np.asarray(yf, float)[None], len(H), 0)
        P = s.at(Y, np.repeat(H[:, None], Y.shape[1], 1), off if not callable(off) else off(Y, H[:, None]), keel)
        n = grid_normals(P, False); c = P * [0, 1, 0]
        return P if ((P - c) * n).sum() > 0 else P[::-1]


TORSO = Shell([  # y, 반너비, 앞, 뒤, 중심 z
    [.80, .245, .215, .20, .0], [.90, .215, .185, .178, .0], [.98, .187, .158, .152, .0], [1.05, .162, .136, .128, -.004], [1.10, .160, .137, .126, -.004],
    [1.18, .178, .165, .142, -.004], [1.28, .203, .190, .163, -.006], [1.36, .212, .186, .172, -.010], [1.44, .195, .158, .165, -.012], [1.50, .160, .118, .140, -.010], [1.56, .115, .085, .10, .0]], p=.88)


def lame(sh, y0, y1, h0, h1, off, bone, dip=0.0, nh=41, nv=6, name='lame', keel=None, bulge=.006, **kw):
    """몸통을 두르는 띠. dip은 앞 가운데가 내려오는 깊이"""
    hs = np.linspace(h0, h1, nh); v = np.linspace(0, 1, nv)
    yf = lambda h: (y1 + (y0 - y1) * v) - dip * np.maximum(0, np.cos(h)) ** 3 * v
    return plate(sh.grid(yf, hs, lambda Y, H: off + bulge * np.sin(np.pi * np.clip((Y - y0) / (y1 - y0), 0, 1)), keel), 'black', bone, name=name, **kw)


def torso():
    out = []
    keel = lambda y, th: .020 * bump(th, 0, .16) * smooth(1.04, 1.2, y) * (1 - smooth(1.40, 1.50, y)) + .006 * bump(th, 0, .5)
    # 흉갑: 겨드랑이 쪽을 파낸 앞판
    def top(h): return 1.475 - .035 * np.cos(h) ** 6 - .20 * smooth(.85, 1.65, abs(h))
    v = np.linspace(0, 1, 18); hs = np.concatenate([np.linspace(-98, -16, 14), np.linspace(-11, 11, 7), np.linspace(16, 98, 14)])
    out.append(plate(TORSO.grid(lambda h: 1.075 + (top(h) - 1.075) * v, hs, .004, keel), 'black', 'chest', bead=.0045, name='breast'))
    # 덧판: 가운데가 뾰족하게 솟은 배 가리개
    def ptop(h): return 1.16 + .115 * np.exp(-(abs(h) / .42) ** 1.15)
    out.append(plate(TORSO.grid(lambda h: 1.062 + (ptop(h) - 1.062) * np.linspace(0, 1, 10), hs, .0095, keel), 'black', {'chest': .7, 'spine': .3}, bead=.004, name='plackart'))
    # 등판
    def btop(h): return 1.51 - .02 * np.cos(h) ** 6 - .20 * smooth(.85, 1.65, abs(h - np.pi))
    spine = lambda y, th: -.012 * bump(th, np.pi, .22) * smooth(1.05, 1.2, y)
    out.append(plate(TORSO.grid(lambda h: 1.075 + (btop(h) - 1.075) * v, np.linspace(86, 274, 31), .001, spine), 'black', 'chest', bead=.0045, name='back'))
    # 허리 아래로 퍼지는 겹판
    for i in range(4):
        y1 = 1.082 - i * .043; b = {'hips': 1} if i else {'hips': .6, 'spine': .4}
        for h0, h1, nm in ((-96, 96, 'f'), (84, 276, 'b')):
            out.append(lame(TORSO, y1 - .062, y1, h0, h1, .006 + .0045 * i if nm == 'f' else .003 + .0045 * i, b, dip=.022 if nm == 'f' else 0, name=f'fauld{i}{nm}', keel=lambda y, th: .012 * bump(th, 0, .18), nv=4, nh=25, bead=.003))
    # 허리띠와 가운데 장식
    hs = np.linspace(0, 360, 65)[:-1]; P = TORSO.at(np.full(64, 1.066) - .012 * np.maximum(0, np.cos(np.radians(hs))) ** 3, np.radians(hs), .017, lambda y, th: .014 * bump(wrapang(th), 0, .18))
    N = norm(P * [1, 0, 1]); out.append(ribbon(P, N, .042, .005, 'strap', {'hips': .6, 'spine': .4}, closed=True, name='belt'))
    c = TORSO.at(1.054, 0, .030) + [0, 0, .012]
    out.append(lathe(c - [0, 0, .008], c + [0, 0, .012], [0, .2, .55, .8, .82, .95, 1], [.040, .043, .043, .036, .030, .026, 0], 'trim', {'hips': .6, 'spine': .4}, sides=24, front=(0, 1, 0), name='plaque'))
    for a in np.arange(8) * 45 + 22.5:   # 재로 꺼진 해 문양의 햇살
        d = np.array([np.sin(deg(a)), np.cos(deg(a)), 0]); q = c + d * .043
        out.append(tube([q - d * .004, q + d * .012, q + d * .026], [.0055, .0045, .0008], 'trim', {'hips': .6, 'spine': .4}, sides=5, name='ray'))
    # 못
    for h in list(range(-84, 0, 14)) + list(range(14, 98, 14)):
        p = TORSO.at(ptop(deg(h)) - .014, deg(h), .0095, keel); out.append(rivet(p, p * [1, 0, 1], .0042, 'trim', {'chest': .7, 'spine': .3}, name='riv'))
    return out


RIM = lambda P, c: (None, 1, 1, 1)   # 안쪽 구멍은 말지 않는다
wrapang = lambda a: (a + np.pi) % (2 * np.pi) - np.pi


def gorget():
    neck = Shell([[1.44, .165, .135, .15, -.005], [1.50, .135, .115, .125, -.002], [1.55, .108, .108, .10, .012], [1.60, .102, .118, .094, .022], [1.68, .112, .142, .104, .028]], p=1)
    out = []
    for i, (y0, y1, off) in enumerate([(1.448, 1.512, .010), (1.495, 1.556, .005), (1.54, 1.625, .0)]):
        up = (lambda h: .035 * np.maximum(0, np.cos(h)) ** 2) if i == 2 else (lambda h: 0)
        dn = (lambda h: .055 * np.maximum(0, np.cos(h)) ** 4 + .03 * np.maximum(0, -np.cos(h)) ** 3) if i == 0 else (lambda h: 0)
        hs = np.linspace(0, 360, 37)[:-1]
        P = neck.grid(lambda h: np.linspace(y0 - dn(h), y1 + up(h), 6), hs, off, lambda y, th: .012 * bump(wrapang(th), 0, .2))
        out.append(plate(P, 'black', 'chest' if i < 2 else {'neck': .5, 'chest': .5}, closed=True, bead=.0045 if i == 2 else .003, name=f'gorget{i}'))
    return out


def pauldron(H, s=1.10, high=0.012):
    J = H.J; u, e = J['upperL'], J['elbowL']; d = norm(e - u); out = []
    a = u + np.array([-.075, .058, -.006]); b = u + d * .17 + np.array([.012, .0, 0]); L = Limb(a, b, (.75, .66, 0))
    prof = curve([0, .12, .3, .55, .8, 1], [.050, .096, .122, .124, .114, .104])
    ridge = lambda t, h: .012 * bump(h, 0, .16) + .006 * bump(h, 0, .5)
    hs = np.concatenate([np.linspace(-128, -14, 12), np.linspace(-9, 9, 5), np.linspace(14, 128, 12)])
    bone = {'paul': 1}
    def piece(t0f, t1f, off, nm, nt=9, flare=0.0, mat='black', bead=.0042, b=None, hh=hs):
        T = np.stack([np.linspace(t0f(deg(h)), t1f(deg(h)), nt) for h in hh])
        return plate(L.grid(T, hh, off * s, lambda t, h, r: prof(t) * s + off + ridge(t, h) + flare * smooth(.0, 1, (t - T[:, :1]) / (T[:, -1:] - T[:, :1])) ** 3), mat, b or 'pauldL', bead=bead, name=nm, mirror=True)
    out.append(piece(lambda h: .0 + .04 * h * h, lambda h: .50 - .05 * np.cos(h * 1.2), .010, 'paul0', nt=11, flare=.006, bead=.005))
    for i in range(4):
        t0 = .44 + i * .155
        out.append(piece(lambda h: t0, lambda h: t0 + .20 + .035 * np.exp(-(h / .3) ** 2), .0055 - .003 * i, f'paul{i + 1}', nt=5, flare=.005, bead=.0032, hh=hs[::2] if False else hs, b={'pauldL': 1 - .22 * i, 'upperL': .22 * i} if i else 'pauldL'))
    # 어깨 위로 솟은 목 가리개 날
    hh = np.linspace(-98, 66, 21); T = np.linspace(0, 1, 6)
    base = L.at(.16, deg(hh), prof(.16) * s + .012)
    k = np.sin(np.pi * np.linspace(0.05, .95, 21)) ** .55 * (1 + .35 * np.linspace(1, -1, 21)); up = norm(np.array([-.05, 1, 0])); outw = np.array([-.35, 0, 0])
    P = base[:, None] + k[:, None, None] * T[None, :, None] * up * (.070 + high) + (k[:, None] * T[None, :] ** 2)[..., None] * outw * .16
    P = orient(P, np.array([.0, 1.52, 0])); out.append(plate(P, 'black', 'pauldL', bead=.0045, name='haute', mirror=True, lip=.03))
    for h in range(-110, 111, 22): p = L.at(.425, deg(h), prof(.425) + .0135 + ridge(.4, deg(h))); out.append(rivet(p, p - L.a - (L.b - L.a) * .42, .0042, 'trim', 'pauldL', name='riv', mirror=True))
    return out


def arm(H, tree):
    J = H.J; out = []; u, e, w = J['upperL'], J['elbowL'], J['handL']; bendout = norm(np.cross(norm(e - u), norm(w - e)))
    # 팔꿈치 바깥쪽이 앞(0도)이 되게 한다
    back = norm(norm(u - e) + norm(w - e)) * -1
    U = Limb(u, e, back, tree, .12).measure(); F = Limb(e, w, back, tree, .1).measure()
    hs = np.linspace(-180, 180, 25)[:-1]
    out.append(plate(U.grid(np.linspace(.50, .86, 7), hs, .010, lambda t, h, r: r + .004 * np.cos(h) + .004 * bump(t, .5, .05)), 'black', 'upperL', closed=True, bead=.003, name='rere', mirror=True))
    # 팔꿈치: 뾰족한 돔 + 옆 날개
    ax = norm(np.cross(norm(e - u), norm(w - e))); D = Limb(e - norm(w - u) * .055 + back * .0, e + norm(w - u) * .062, back); hh = np.linspace(-118, 118, 21)
    cop = lambda t, h, r: .062 * np.sqrt(np.clip(1 - ((t - .5) / .62) ** 2, 0, 1)) + .016 * bump(h, 0, .32) * bump(t, .5, .2) + .003
    out.append(plate(D.grid(np.linspace(0, 1, 9), hh, 0, cop), 'black', 'elbowL', bead=.0038, name='couter', mirror=True))
    side = ax if ax[0] > 0 else -ax   # 바깥 날개
    c = e + side * .050 + back * .012; A1, A2 = norm(w - u), norm(np.cross(side, norm(w - u))); A2 = A2 if np.dot(A2, back) > 0 else -A2
    th = np.linspace(-180, 180, 33)[:-1]; R = .050 + .030 * bump(np.abs(th), 62, 24) - .010 * bump(np.abs(th), 180, 40); rr = np.linspace(.12, 1, 5)
    P = c + (rr[None, :] * R[:, None])[..., None] * (np.sin(deg(th))[:, None, None] * A1 - np.cos(deg(th))[:, None, None] * A2) + (.018 * (1 - rr ** 2) + .010 * rr ** 3)[None, :, None] * side
    n = grid_normals(P, True); P = P if (n @ side).sum() > 0 else P[::-1]
    out.append(plate(P, 'black', 'elbowL', bead=.0032, name='wing', mirror=True, lip=.008, closed=True, beads=RIM(P, c))); out.append(rivet(c + side * .019, side, .009, 'trim', 'elbowL', name='riv', mirror=True))
    # 아래팔: 능선이 있고 팔꿈치 쪽이 벌어진 대롱
    van = lambda t, h, r: r + .010 + .008 * bump(h, 0, .22) + .010 * smooth(.35, .10, t) + .004 * bump(t, .9, .05)
    out.append(plate(F.grid(np.linspace(.13, .80, 8), hs, 0, van), 'black', 'foreL', closed=True, bead=.0036, name='vamb', mirror=True))
    # 장갑: 종 모양 소매 + 손등 판 + 손가락 마디
    g = H.grip['L']; dn = -g['palm']; kn = g['knuckle']; ax = g['axis']
    G = Limb(F.a + (F.b - F.a) * .58, F.b + kn * .012, dn); G.probe = tree; G.reach = .1; G.measure(-.1, 1.1)
    bell = lambda t, h, r: np.maximum(r, .030) + .007 + .034 * smooth(.62, 0, t) ** 1.4 + .006 * bump(h, 0, .3)
    T = np.stack([np.linspace(-.06 - .12 * np.exp(-(deg(h) / .8) ** 2), 1.0, 10) for h in hs])
    out.append(plate(G.grid(T, hs, 0, bell), 'black', {'wristL': .75, 'handL': .25}, closed=True, bead=.0045, name='cuff', mirror=True))
    k0 = H.head['finger2-1.L']; k3 = H.head['finger5-1.L']; wr = J['handL']
    uu = np.linspace(-.12, 1.10, 9); vv = np.linspace(0, 1, 9)
    kl = k0[None] * (1 - uu[:, None]) + k3[None] * uu[:, None]; wl = wr + (kl - kl.mean(0)) * .85
    for i, (a0, a1) in enumerate([(-.02, .40), (.34, .72), (.66, 1.06)]):
        vv = np.linspace(a0, a1, 6); P = wl[:, None] * (1 - vv[None, :, None]) + kl[:, None] * vv[None, :, None] + dn * (.019 + .008 * np.sin(np.pi * np.clip((uu[:, None] + .12) / 1.22, 0, 1)) + .004 * (2 - i) * .6)[..., None] - (np.abs(uu - .5) ** 3 * .05)[:, None, None] * dn
        n = grid_normals(P, False); P = P if (n @ dn).sum() > 0 else P[::-1]; out.append(plate(P, 'black', 'handL', bead=.0022, name=f'mc{i}', mirror=True, lip=.006, k=2))
    for f in (2, 3, 4, 5):
        for j in (1, 2, 3):
            p0, p1 = H.head[f'finger{f}-{j}.L'], H.tail[f'finger{f}-{j}.L']; dd = norm(p1 - p0); up = norm(np.cross(ax, dd)); up = up if np.dot(up, (p0 + p1) / 2 - g['center']) > 0 else -up
            q = Limb(p0 - dd * .004, p1 + dd * .002, up); hhh = np.linspace(-88, 88, 7); rad = .0118 - .0012 * j - (.001 if f == 5 else 0)
            out.append(plate(q.grid(np.linspace(0, 1, 3), hhh, 0, lambda t, h, r: rad + .003 * bump(h, 0, .5) + .002 * bump(t, .1, .2)), 'black', 'handL', bead=.0014, th=.0016, name='fing', mirror=True, lip=0, k=1))
    return out


def leg(H, tree):
    J = H.J; out = []; h0, k, a, t = J['thighL'], J['kneeL'], J['footL'], J['toeL']
    T = Limb(h0, k, (0, 0, 1), tree, .16).measure(); S = Limb(k, a, (0, 0, 1), tree, .12).measure(); hs = np.linspace(-180, 180, 31)[:-1]
    # 허벅지: 뒤가 트인 판
    hf = np.concatenate([np.linspace(-125, -14, 11), np.linspace(-8, 8, 5), np.linspace(14, 125, 11)])
    out.append(plate(T.grid(np.linspace(.18, .86, 11), hf, 0, lambda t, h, r: r + .013 + .010 * bump(h, 0, .2) + .005 * bump(t, .2, .07)), 'black', 'thighL', bead=.0038, name='cuisse', mirror=True))
    # 늘어진 허벅지 덮개
    q = Limb(h0 + [.020, .030, 0], k + [.03, .15, .0], (.28, 0, 1)); hh = np.concatenate([np.linspace(-62, -8, 8), np.linspace(-4, 4, 3), np.linspace(8, 74, 9)])
    base = curve([0, .3, 1], [.128, .146, .152])
    for i in range(3):
        t0, t1 = [(0, .36), (.31, .66), (.60, 1.0)][i]; TT = np.stack([np.linspace(t0, t1 + (.12 * np.exp(-(deg(x) / .30) ** 2) if i == 2 else .0), 7) for x in hh])
        P = q.grid(TT, hh, 0, lambda t, h, r: base(t) + .012 * bump(h, 0, .18) + .004 * (2 - i) + .008 * smooth(.6, 1.1, t))
        out.append(plate(P, 'black', 'tassetL', bead=.0036, name=f'tasset{i}', mirror=True))
        for x in (-50, 60): p = q.at(t0 + .06, deg(x), base(t0) + .004 * (2 - i) + .003); out.append(rivet(p, q.B[0] * np.sin(deg(x)) + q.B[2] * np.cos(deg(x)), .0045, 'trim', 'tassetL', name='riv', mirror=True))
    # 무릎
    D = Limb(k + [0, .066, .0], k - [0, .070, -.002], (0, 0, 1)); hh = np.linspace(-112, 112, 23)
    cop = lambda t, h, r: .080 * np.sqrt(np.clip(1 - ((t - .5) / .66) ** 2, 0, 1)) + .020 * bump(h, 0, .28) * bump(t, .48, .22) + .008
    out.append(plate(D.grid(np.linspace(0, 1, 10), hh, 0, cop), 'black', 'kneeL', bead=.004, name='poleyn', mirror=True))
    for i, (y0, y1, b) in enumerate([(.105, .045, {'kneeL': .5, 'thighL': .5}), (-.05, -.118, {'kneeL': .5, 'shinL': .5})]):
        q = Limb(k + [0, y0, 0], k + [0, y1, 0], (0, 0, 1)); pt = lambda h: .28 * np.exp(-(h / .3) ** 2) * (i)
        out.append(plate(q.grid(np.stack([np.linspace(0, 1 + pt(deg(x)), 5) for x in hh]), hh, 0, lambda t, h, r: .078 + .012 * bump(h, 0, .25) + (.002 if i else .006)), 'black', b, bead=.003, name=f'klame{i}', mirror=True))
    side = np.array([1., 0, 0]); c = k + side * .073 + [0, 0, .012]; th = np.linspace(-180, 180, 35)[:-1]; R = .058 + .030 * bump(np.abs(th), 62, 22) - .012 * bump(np.abs(th), 180, 40); rr = np.linspace(.12, 1, 5)
    P = c + (rr[None] * R[:, None])[..., None] * (np.cos(deg(th))[:, None, None] * np.array([0, 0, -1.]) + np.sin(deg(th))[:, None, None] * np.array([0, 1., 0])) + (.020 * (1 - rr ** 2) + .012 * rr ** 3)[None, :, None] * side
    n = grid_normals(P, True); P = P if (n @ side).sum() > 0 else P[::-1]
    out.append(plate(P, 'black', 'kneeL', bead=.0034, name='kwing', mirror=True, lip=.008, closed=True, beads=RIM(P, c))); out.append(rivet(c + side * .021, side, .010, 'trim', 'kneeL', name='riv', mirror=True))
    # 정강이
    gr = lambda t, h, r: r + .012 + .012 * bump(h, 0, .20) * (1 - smooth(.8, 1, t)) + .010 * smooth(.16, .08, t) + .012 * smooth(.88, 1.02, t)
    TT = np.stack([np.linspace(.10 + .02 * np.cos(deg(h)), .985 - .03 * np.cos(deg(h)), 11) for h in hs])
    out.append(plate(S.grid(TT, hs, 0, gr), 'black', 'shinL', closed=True, bead=.004, name='greave', mirror=True))
    # 신발: 겹친 판과 뾰족한 코
    out += sabaton(H)
    return out


def sabaton(H):
    J = H.J; a, t = J['footL'], J['toeL']; f = norm((t - a) * [1, 0, 1]); s = np.array([f[2], 0, -f[0]]); s = s if s[0] > 0 else -s; heel = a * [1, 0, 1] - f * .068; out = []; L = .355
    wid = curve([-.10, -.07, 0, .15, .4, .62, .8, .93, 1], [.0008, .022, .038, .044, .045, .053, .042, .020, .004]); hgt = curve([-.10, -.07, 0, .12, .25, .42, .62, .8, .93, 1], [.07, .082, .098, .112, .118, .088, .062, .046, .032, .016])
    def sec(x, h, off=0.0):   # h: -90..90 바깥둘레, 0이 위
        return heel + f * x[..., None] * L + s * ((wid(x) + off) * sgn(np.sin(h), .75))[..., None] + np.array([0, 1., 0]) * (np.maximum(.006, (hgt(x) + off) * sgn(np.maximum(np.cos(h), 0), .8) + .005 * bump(h, 0, .3)))[..., None]
    hh = np.linspace(-90, 90, 15)
    cuts = [(-.10, .34, 'footL'), (.31, .43, 'footL'), (.40, .52, 'footL'), (.49, .61, 'footL'), (.58, .70, 'toeL'), (.67, 1.0, 'toeL')]
    for i, (x0, x1, b) in enumerate(cuts):
        n = 8 if i in (0, 5) else 3; X = np.stack([np.linspace(x0, x1 + (.025 * np.exp(-(deg(h) / .3) ** 2) if i < 5 else 0), n) for h in hh]); P = sec(X, np.repeat(deg(hh)[:, None], n, 1), .004 + .0022 * (5 - i) + .002 * np.linspace(0, 1, n)[None])
        nn = grid_normals(P, False); P = P if (nn[..., 1]).sum() > 0 else P[::-1]
        out.append(plate(P, 'black', b, bead=.0028, name=f'sab{i}', mirror=True, lip=.01, k=2))
    # 밑창
    X = np.linspace(-.10, 1, 14); ring = np.concatenate([np.stack([X, np.ones(14)], 1), np.stack([X[::-1], -np.ones(14)], 1)]); base = heel + f * ring[:, :1] * L + s * (ring[:, 1:] * (wid(ring[:, 0])[:, None] + .004))
    out.append(loft(np.stack([base + [0, y, 0] for y in (.0, .010)]), 'strap', {'footL': .6, 'toeL': .4}, name='sole', mirror=True)); out[-1].bone = 'sole'
    return out


def helm(H):
    out = []; c = np.array([0, 0, .042])
    sh = Shell([[1.56, .100, .108, .125, .035], [1.62, .096, .130, .112, .035], [1.68, .098, .154, .112, .035], [1.74, .099, .148, .116, .034], [1.80, .094, .130, .116, .030], [1.85, .078, .102, .108, .022], [1.888, .055, .066, .088, .012], [1.912, .026, .028, .054, -.002], [1.92, .002, .002, .004, -.02]], p=.94)
    slit = lambda h: 1.762 - .030 * smooth(0, 1.25, abs(h)) ** 1.0 + .008 * np.exp(-(h / .12) ** 2) * -1  # 바깥으로 처지는 눈구멍
    keel = lambda y, th: .022 * bump(wrapang(th), 0, .20) * bump(y, 1.66, .11) + .006 * bump(wrapang(th), 0, .35)
    # 두개부: 눈구멍 위부터 정수리까지
    hs = np.linspace(0, 360, 49)[:-1]; v = np.linspace(0, 1, 16)
    low = lambda h: np.where(np.cos(h) > .15, slit(wrapang(h)) + .0080, slit(1.42) + .0080 - .09 * smooth(.15, -.35, np.cos(h)))
    sk = lambda y, th: .010 * np.where(np.cos(th) > 0, 1, -1) * bump(np.abs(wrapang(th)) - np.where(np.cos(th) > 0, 0, np.pi), 0, .10) * smooth(1.74, 1.80, y)
    out.append(plate(sh.grid(lambda h: low(h) + (1.9195 - low(h)) * v ** .9, hs, .0, sk), 'black', 'head', closed=True, beads=(1, 1, None, 1), bead=.0035, name='skull', texel=1.4))
    # 면갑: 앞으로 나온 능선, 아래는 턱을 감싸고 뾰족하게 내려온다
    hv = np.concatenate([np.linspace(-104, -14, 13), np.linspace(-9, 9, 5), np.linspace(14, 104, 13)]); bot = lambda h: 1.588 - .034 * np.exp(-(h / .42) ** 2) + .02 * smooth(.9, 1.8, abs(h))
    out.append(plate(sh.grid(lambda h: bot(h) + (slit(h) - .0080 - bot(h)) * np.linspace(0, 1, 11), hv, .006, keel), 'black', 'head', bead=.0042, name='visor', texel=1.5))
    # 이마 띠: 눈썹처럼 가운데가 내려온 덧판
    out.append(plate(sh.grid(lambda h: np.linspace(slit(h) + .0083, slit(h) + .040 + .035 * np.exp(-(h / .22) ** 2) + .012 * smooth(.5, 1.7, abs(h)), 8), hv, .0055, lambda y, th: .008 * bump(th, 0, .16)), 'black', 'head', bead=.0036, name='brow', texel=1.4))
    # 뒷목 겹판
    for i in range(3):
        y1 = 1.668 - .036 * i; hb = np.linspace(92, 268, 25)
        out.append(plate(sh.grid(lambda h: np.linspace(y1 - .05 - .015 * np.maximum(0, -np.cos(h)) ** 2, y1, 6), hb, lambda Y, HH: .008 + .012 * i + .016 * np.clip((y1 - Y) / .05, 0, 1.3) ** 2), 'black', 'head' if i < 2 else {'head': .6, 'neck': .4}, bead=.0032, name=f'tail{i}'))
    # 옆 축
    for s in (1,):
        p = sh.at(1.735, deg(88), .008); out.append(lathe(p, p + [.013, 0, 0], [0, .3, .6, .62, 1], [.017, .017, .013, .009, 0], 'trim', 'head', sides=14, front=(0, 1, 0), name='pivot', mirror=True))
    # 접힌 날개처럼 뒤로 쓸어 넘긴 겹날. 왼쪽 끝 하나는 부러졌다
    def feather(y0, h0, h1, rise, ln, w, broke=False, mir=False):
        nv = 11; t = np.linspace(0, .74 if broke else 1, nv); hh = deg(h0 + (h1 - h0) * np.minimum(t * 1.5, 1)); q = sh.at(y0 + rise * t, hh, .004)
        q = q + np.array([.16, .16, -1]) * (np.maximum(0, t - .667) * 3 * ln)[:, None]
        out_ = norm((q - [0, 1.78, .0]) * [1, .3, 1]); al = norm(np.gradient(q, axis=0)); up = norm(np.cross(al, out_)); up = up * np.sign(up[:, 1:2])
        wd = np.maximum(w * 1.25 * np.minimum(1, .1 + t * 3.2) ** .8 * (1 - t ** 3.2), .0008) * (1 if not broke else np.where(t > .7, .5, 1)); a = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        S = q[:, None] + (np.cos(a)[None] * wd[:, None])[..., None] * up[:, None] + (np.sin(a)[None] * np.where(np.sin(a) > .9, 1, np.where(np.sin(a) > 0, .42, .6)) * np.minimum(.0095, wd * .5)[:, None])[..., None] * out_[:, None]
        if mir: S = S * [-1, 1, 1]
        return loft(S, 'black', 'head', sharp=28, name='feather', texel=1.3)
    for i, (y0, h0, h1, rise, ln, w) in enumerate([(1.800, 70, 140, .012, .10, .019), (1.830, 52, 136, .030, .15, .021), (1.856, 34, 130, .046, .19, .019)]):
        out.append(feather(y0, h0, h1, rise, ln, w)); out.append(feather(y0, h0, h1, rise, ln, w, broke=i == 1, mir=True))
    # 정수리 능선
    a = np.linspace(-.42, 2.2, 22); top = []
    prof = sh.f
    ys = np.concatenate([np.linspace(1.80, 1.9195, 12), np.linspace(1.9195, 1.74, 14)[1:]]); path = np.array([sh.at(y, 0 if i < 12 else np.pi, -.004) for i, y in enumerate(ys)]); path[:, 0] = 0
    n = norm(np.gradient(path, axis=0)); up = np.stack([np.zeros(len(n)), n[:, 2], -n[:, 1]], 1); up = up * np.sign((up * (path - [0, 1.74, .02])).sum(1))[:, None]; hgt = .020 * np.sin(np.pi * np.linspace(0.02, .98, len(ys))) ** .6 + .006
    S = np.stack([path + up * hgt[:, None] * b + np.array([1, 0, 0]) * a for a, b in [(.007, 0), (.0035, .7), (.0008, 1), (-.0008, 1), (-.0035, .7), (-.007, 0)]], 1)
    out.append(loft(S, 'black', 'head', sharp=30, name='comb', texel=1.2))
    # 어두운 속과 눈빛
    out.append(plate(sh.grid(np.linspace(1.60, 1.86, 8), np.linspace(-100, 100, 21), -.022), 'void', 'head', name='inside', bead=0, texel=.2, lip=.002, k=1))
    P = sh.grid(lambda h: np.linspace(slit(h) - .010, slit(h) + .010, 3), np.linspace(-46, 46, 25), -.014); out.append(plate(P, 'ember', 'head', name='eyes', bead=0, texel=.6, lip=.001, k=1))
    return out


def under(H):
    """판 사이로 보이는 사슬 옷과 가죽 장갑"""
    out = []; n = np.zeros_like(H.v)
    for q in H.bf:
        c = np.cross(H.v[q[2]] - H.v[q[0]], H.v[q[3]] - H.v[q[1]])
        for i in q: n[i] += c
    n = norm(n)
    def take(pick, off, mat, nm, texel):
        f, ft = region(H, pick); u, inv = np.unique(f, return_inverse=True); f2 = inv.reshape(f.shape); uv = H.vt[ft]
        p = Part(H.v[u] + n[u] * off, f2, uv.reshape(-1, 2), mat, H.S[u], None, nm, True, texel, uv_is_corner=True, sharp=180); return p
    left = lambda v: v[:, 0] > -.0005
    J = H.J
    al = lambda v, a, b: ((v - J[a]) @ (J[b] - J[a])) / np.sum((J[b] - J[a]) ** 2)
    armt = lambda S: S[:, [BI[x] for x in ('upperL', 'pauldL', 'foreL', 'wristL')]].sum(1)
    out.append(take(lambda S, v: (armt(S) > .35) & left(v) & (S[:, BI['handL']] < .5) & ((al(v, 'foreL', 'handL') < .35) | (S[:, BI['foreL']] + S[:, BI['wristL']] < .5)), .006, 'mail', 'armmail', .55))
    out.append(take(lambda S, v: (S[:, BI['handL']] > .5) & left(v), .0015, 'leather', 'glove', .8))
    out.append(take(lambda S, v: (S[:, BI['thighL']] + S[:, BI['shinL']] + S[:, BI['hips']] > .5) & left(v) & (v[:, 1] > .42) & (v[:, 1] < 1.0), .007, 'mail', 'legmail', .55))
    return out


def shawl(solid):
    """목과 오른어깨를 덮는 그을린 숄. 갑옷 위에 천 시뮬레이션으로 떨어뜨린다."""
    from cloth import drape
    nu, nv = 84, 18; u = np.linspace(0, 2 * np.pi, nu, endpoint=False); v = np.linspace(0, 1, nv)
    # 바깥 반지름: 등과 오른쪽(-X)이 길다
    R = .30 + .10 * np.clip(-np.cos(u), 0, 1) + .075 * np.clip(-np.sin(u), 0, 1) - .10 * np.clip(np.cos(u), 0, 1) - .05 * np.clip(np.sin(u), 0, 1)
    r = .122 + (R[:, None] - .122) * v[None]; wav = .02 * np.sin(u * 7 + .6)[:, None] * v
    P = np.stack([np.sin(u)[:, None] * r * 1.08, 1.60 + .13 * np.sin(np.pi * np.minimum(1, v * 1.25))[None] * .9 + wav + 0 * r, np.cos(u)[:, None] * r + .012], -1)
    w = np.zeros((nu, nv)); w[:, 0] = 1; X = drape(P, bvh(solid), True, w, grow=(.05, .0), off=.006, steps=200, smooth=2)
    X = np.concatenate([X, X[:1]]); uv = np.stack(np.meshgrid(np.linspace(0, 1, nu + 1), v, indexing='ij'), -1)
    p = Part(X.reshape(-1, 3), grid_faces(nu + 1, nv), uv.reshape(-1, 2), 'shawl', 'shawl', None, 'shawl', sharp=180)
    n = grid_normals(X, False); p.f = p.f if n[nu // 2, nv // 2, 1] > 0 else [q[::-1] for q in p.f]; return p


def parts():
    H = build(TARGETS, HEIGHT); body = Part(H.v, H.bf, H.v[:, :2], 'bone', 'x'); tree = bvh([body])
    P = torso() + gorget() + pauldron(H) + arm(H, tree) + leg(H, tree) + helm(H) + under(H) + greatsword() + censer([.196, 1.035, .085])
    return H, P


def full():
    H, P = parts(); keep = ('breast', 'back', 'gorget', 'paul', 'haute', 'visor', 'tail', 'skull', 'rere', 'plackart'); solid = []
    for p in P:
        if p.name.startswith(keep):
            solid.append(p)
            if p.mirror: solid.append(Part(p.v * [-1, 1, 1], [q[::-1] for q in p.f], p.uv, p.mat, p.bone))
    return H, P, [shawl(solid)]


# ---- 실행용 정보 ----
import drapes
LOOK = dict(cracks=True, bias=.05); CLOTH_UV = {'shawl': drapes.SHAWL}


def joints(H): H.J['charm'] = np.array([.196, 1.035, .085]); H.J['sword'] = np.array([1.6, 1.0, 0.])


def cloth_rig():
    return [drapes.sheet('cape', np.linspace(76, 284, 14), np.linspace(1.50, .20, 15), lambda t: .215 + .30 * t ** .8, lambda t: .165 + .24 * t ** .9, -.012, 'chest', drapes.CAPE, lambda h, t: -.05 * np.abs(np.sin(h)) * (1 - t)),
            drapes.sheet('skirt', np.linspace(66, 294, 16), np.linspace(.985, .46, 7), lambda t: .20 + .14 * t, lambda t: .175 + .13 * t, .0, 'hips', drapes.COAT),
            drapes.sheet('tabard', np.linspace(-36, 36, 6), np.linspace(1.035, .34, 10), lambda t: .165 + .085 * np.minimum(1, t / .2), lambda t: .160 + .090 * np.minimum(1, t / .2), .0, 'hips', drapes.EXTRA)]


def cloth_textures():
    def sun(x, y):
        X, Y = x - .15, y - .25; r = np.hypot(X, Y); a = np.arctan2(X, -Y); f = lambda k: 1 / (1 + np.exp(-(k) / .0012)); ring = f(.0045 - np.abs(r - .060)); core = f(.028 - r); ray = np.abs(((a / (2 * np.pi) * 16) % 1) - .5) * 2; L = np.where((np.floor(a / (2 * np.pi) * 16) % 2) == 0, .115, .092)
        rays = f((1 - (r - .070) / (L - .070)) * .012 - (1 - ray) * r * .19) * (r > .070) * (r < L); edge = f(.004 - np.abs(np.minimum(x, .30 - x) - .022)); return np.clip(ring + core + rays + edge * (y < .60), 0, 1)
    c = (.027, .024, .025); return drapes.compose([(drapes.COAT, 1.15, .53, dict(col=c, seed=15, tatter=.16, side=.02, holes=.35, slits=7), False), (drapes.SHAWL, 2.0, .28, dict(col=(.036, .032, .032), seed=12, tatter=.075, side=0, holes=.35, slits=6), True), (drapes.CAPE, 1.45, 1.32, dict(col=c, seed=19, tatter=.27, side=.03, holes=.45, slits=11), False), (drapes.EXTRA, .30, .72, dict(col=(.105, .018, .013), seed=17, tatter=.13, side=.010, holes=.35, slits=3, emblem=sun), False)])


if __name__ == '__main__':
    import sys, scene
    H, P, C = full(); P += C; tri = sum((len(q) - 2) * (2 if p.mirror else 1) for p in P for q in p.f); print('TRIS', tri, len(P))
    out = sys.argv[1]; which = sys.argv[2] if len(sys.argv) > 2 else 'full'
    V = {'full': [(20, 4, 4.3, .98), (110, 4, 4.3, .98), (200, 4, 4.3, .98)], 'head': [(15, 2, 1.5, 1.68), (75, 6, 1.5, 1.68), (160, 6, 1.5, 1.68)], 'arm': [(40, 5, 1.5, 1.15), (100, 5, 1.5, 1.15), (0, 25, 1.5, 1.15)], 'leg': [(20, 5, 2.2, .45), (90, 5, 2.2, .45), (180, 5, 2.2, .45)]}[which]
    scene.preview(P, out, V, size=(600, 900), samples=20)
