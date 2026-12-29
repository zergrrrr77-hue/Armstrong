"""전투장 배치와 메시 생성: bl/bin/python build_arena.py <Poly Haven 모델 폴더> <출력 폴더>
arena_raw.glb와 layout.json을 만든다. 압축은 pack.mjs가 한다."""
import sys, os, json, math, time, struct, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from kit import *
import kit
import bpy, mathutils
from mathutils.bvhtree import BVHTree
MODELS, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True)
S = Scene(); PI = math.pi; layout = {'braziers': [], 'banners': []}

# ---------------------------------------------------------------- 지형
MOUNDS = [(-22.5, 2.5, 5.0, 1.5), (-24.5, 6.5, 3.6, 1.1), (22.5, 13, 4.6, 1.35), (-19, 23.5, 4, .9), (16, 24, 3.6, .8), (8.5, 27, 4.5, .9), (13.5, -24.5, 3.6, 1.1), (-12, 37, 6, 2.0), (19, 38, 6, 2.2), (-30, -12, 5, 1.3)]
def height(x, z):
    x, z = np.asarray(x, float), np.asarray(z, float); r = np.hypot(x, z)
    s = lambda a, b, t: (lambda k: k * k * (3 - 2 * k))(np.clip((t - a) / (b - a), 0, 1))  # b<a면 뒤집힌다
    # 판석 위로 얇게 올라앉은 재
    ash = s(.60, .73, fbm(x * .21, z * .21, 71) * .62 + fbm(x * 1.3, z * 1.3, 72) * .38 + .06 * s(4, 13.5, r) - .06 * s(5, 2, r))
    y = -.024 + .036 * ash * s(16.5, 14.2, r) + s(14.4, 18, r) * (.16 * fbm(x * .35, z * .35, 3) - .06) + s(27, 48, r) * (3.2 * fbm(x * .06, z * .06, 9) - 1.2) + s(24, 40, r) * .35 * (fbm(x * .4, z * .4, 5) - .5)
    y += s(42, 62, r) * (13 * fbm(x * .028 + 4, z * .028, 21, 3) - 7.6) - s(80, 115, r) * 7
    for a, b, R, h in MOUNDS:
        d = np.hypot(x - a, z - b) / R; y = y + h * .8 * np.exp(-d * d * 2.2) * (.75 + .5 * noise(x * 1.3, z * 1.3, 11)) * s(15.2, 18.5, r)
    return y
def terrain():
    R = np.r_[0, np.arange(.4, 14.6, .36), np.arange(14.6, 30, .45), 30 + np.cumsum(np.linspace(.6, 6.5, 24))]; n = 192; th = np.linspace(0, 2 * PI, n + 1); V = []
    for i, r in enumerate(R): V.append(np.c_[np.sin(th) * r, np.zeros(n + 1), np.cos(th) * r])
    V = np.vstack(V); V[:, 1] = height(V[:, 0], V[:, 2]); e = .15
    N = np.c_[-(height(V[:, 0] + e, V[:, 2]) - height(V[:, 0] - e, V[:, 2])) / (2 * e), np.ones(len(V)), -(height(V[:, 0], V[:, 2] + e) - height(V[:, 0], V[:, 2] - e)) / (2 * e)]; N /= np.linalg.norm(N, axis=1, keepdims=True)
    F = A([f for i in range(len(R) - 1) for j in range(n) for b in [i * (n + 1) + j] for f in ([b, b + 1, b + n + 1], [b + 1, b + n + 2, b + n + 1])])
    f = np.hypot(V[F, 0], V[F, 2]).max(1) < 14.7  # 안쪽 재는 무늬를 촘촘하게
    for m, z, k in ((f, 'inner', .8), (~f, 'all', .3)): u, i = np.unique(F[m], return_inverse=True); S.add('ground', V[u], N[u], V[u][:, [0, 2]] * k, i.reshape(-1, 3), cast=False, zone=z)
    print('지형 반경', R[-1])
terrain()

# ---------------------------------------------------------------- 결투장 바닥: 동심원으로 깐 판석
def slab(aL, aR, r0, r1, col, top=0., gap=.009, tiltx=0., tiltz=0., ch=.013, mat='paving', chip=.3):
    """aL, aR: (안쪽 각, 바깥쪽 각)"""
    rm = (r0 + r1) / 2; L = rm * (aR[0] + aR[1] - aL[0] - aL[1]) / 2 - 2 * gap; D = r1 - r0 - 2 * gap
    if L < .08 or D < .06: return
    def warp(P):
        f = np.clip((P[:, 2]) / D, 0, 1); g = (P[:, 0] + gap) / (L + 2 * gap); r = r0 + gap + P[:, 2]
        a = (aL[0] + (aL[1] - aL[0]) * f) * (1 - g) + (aR[0] + (aR[1] - aR[0]) * f) * g
        return np.c_[np.sin(a) * r, P[:, 1] + top + (P[:, 0] - L / 2) * tiltx + (P[:, 2] - D / 2) * tiltz, np.cos(a) * r]
    block(S, mat, [0, -.05, 0], [L, 0, D], warp, skip=(0, 1, 2, 4, 5), ch=ch, chip=chip, jit=.006, col=col, cast=False, zone='floor', uvs=.4)
def ring(r0, r1, length, dark=1., keep=1., rough=1., split=.3, warm=.03, lift=0.):
    n = max(6, round(2 * PI * (r0 + r1) / 2 / length)); w = 2 * PI / n; o = rng.uniform(0, w); ed = [o + i * w + rng.uniform(-.16, .16) * w for i in range(n)]; ed.append(ed[0] + 2 * PI)
    for i in range(n):
        if rng.random() > keep or (r0 > 4.5 and dark == 1. and rng.random() < .022): continue
        a0, a1 = (ed[i],) * 2, (ed[i + 1],) * 2; c = tint(.6, 1.14, warm) * dark; k = rng.uniform(.8, 1)
        P = dict(top=lift - rng.random() ** 2 * .010 * rough, tiltx=rng.normal(0, .004) * rough, tiltz=rng.normal(0, .004) * rough)
        if rng.random() < split:
            m = ed[i] + w * rng.uniform(.3, .7); sk = rng.uniform(-.2, .2) * w; mm = (m - sk, m + sk); slab(a0, mm, r0, r1, c, gap=.005, **P); P['tiltx'] += rng.normal(0, .006); P['top'] -= .004
            if rng.random() < .5: rm = r0 + (r1 - r0) * rng.uniform(.35, .65); mid = (mm[0] + (mm[1] - mm[0]) * (rm - r0) / (r1 - r0)); slab((mm[0], mid), a1, r0, rm, c * k, gap=.005, **P); slab((mid, mm[1]), a1, rm, r1, c, gap=.005, **P)
            else: slab(mm, a1, r0, r1, c * k, gap=.005, **P)
        else: slab(a0, a1, r0, r1, c, **P)
def wedge(n, r0, r1, cols, off=0):
    for i in range(n): slab((off + i * 2 * PI / n,) * 2, (off + (i + 1) * 2 * PI / n,) * 2, r0, r1, cols[i % len(cols)] * rng.uniform(.92, 1.06), top=-rng.random() * .004)
D1, L1 = A([.50, .49, .50]), A([1.02, 1., .96])
wedge(8, .02, .62, [L1]); wedge(16, .62, 1.75, [D1, L1]); wedge(24, 1.75, 2.05, [D1 * .9])
r = 2.05
for band in [6.55, 12.75]:
    rows = round((band - r) / .86); ws = rng.uniform(.8, 1.2, rows); ws *= (band - r) / ws.sum()
    for w in ws: ring(r, r + w, w * rng.uniform(1.15, 1.7) * min(1, .55 + r / 12)); r += w
    ring(r, r + .3, .62, dark=.55, split=.05); r += .3
ring(r, 14.05, 1.35)
ring(14.05, 14.55, 1.0, dark=.86, rough=2.2, split=.1, keep=.95, lift=.02); r = 14.55
for i, k in enumerate([.9, .8, .62, .45, .26]): w = rng.uniform(.65, .95); ring(r, r + w, w * 1.3, dark=.9, keep=k, rough=5 + i * 2, split=.4, lift=.02); r += w

# ---------------------------------------------------------------- 건축 부재
soot = lambda n, s: (lambda u, v: 1 - .62 * float(np.clip(fbm(u * .22 + s, v * .16, n) * 2.6 - 1.05, 0, 1)))
def pier(fr, u, h, broken=0, r=.36, cap=True, zone=None):
    o = fr([[u, 0, 0]])[0]; o[1] = 0; base(S, o, r); hs = h - .54 - (.72 if cap else 0)
    if broken: shaft(S, o + [0, .54, 0], r, hs * broken, 1, 16); return
    shaft(S, o + [0, .54, 0], r, hs, 0, 14)
    for k in range(4):
        a = k * PI / 2; d = fr.u * math.cos(a) + fr.w * math.sin(a); lathe(S, o + d * (r + .02) + [0, .5, 0], [(.115, 0), (.115, hs + .04)], 8); lathe(S, o + d * (r + .02) + [0, .5 + hs * .5, 0], [(.115, 0), (.155, .04), (.155, .09), (.115, .13)], 8)
    capital(S, o + [0, .54 + hs, 0], r)
MOULD = [(-.1, 0), (-.1, .08), (-.04, .14), (.04, .14), (.1, .08), (.1, 0)]
def moulding(fr, a, r, w, keep=(0, 1), prof=MOULD, n=12, flip=1, zone=None, cast=True):
    pts = [];
    for i in range(2 * n + 1):
        g = i / (2 * n)
        if not keep[0] <= g <= keep[1]: continue
        s, t = (-1, g * 2) if g <= .5 else (1, 2 - g * 2); p = a.arc(s, t, r); pts.append([p[0], p[1], w])
    if len(pts) > 2: P = fr(pts); sweep(S, P, prof, side=fr.w * flip, zone=zone, cast=cast)
def course(fr, u0, u1, v, w, prof, top, **k):
    u = u0
    while u < u1 - .3:
        e = min(u1, u + rng.uniform(.8, 1.5))
        if min(top(u), top(e), top((u + e) / 2)) > v + .7 and rng.random() > .07: sweep(S, fr([[q, v + rng.uniform(-.008, .008), w] for q in (u + .006, e - .006)]), prof, side=fr.w, col=tint(.78, 1.05), **k)
        u = e
def arcade(fr, states, B=4.2, spring=3.3, top=7.4, seed=1, piers=None):
    n = len(states); arches = [Arch((i + .5) * B, B / 2 - .48, spring, 1.62, sill=-9) for i in range(n)]
    lev = lambda i: -1 if i < 0 or i >= n else states[i]
    def topf(u):
        x = u / B; i = min(n - 1, int(x)); f = x - i; e = fbm(u * .9 + seed * 7, 1.5, seed, 3) - .5
        a = {3: top, 2: 6.55, 1: 6.2, 0: 2.}[states[i]]
        if states[i] == 1: a = 6.3 - 9 * max(0, .5 - abs(f - (.72 if seed % 2 else .3)) * 1.3) # 한쪽이 뜯긴 아치
        if states[i] == 0:
            l = lev(i - 1); q = lev(i + 1); a = max(2., 5.6 - f * 9 if l > 0 else 0, 5.4 - (1 - f) * 9 if q > 0 else 0)
        return a + e * 1.7 * (1 if states[i] < 3 else .7)
    wall(S, fr, n * B, topf, th=.78, arches=[a for a, s in zip(arches, states) if s], v0=spring, shade=soot(seed, seed * 3.1), course=.44)
    for i, (a, s) in enumerate(zip(arches, states)):
        if not s: continue
        kp = [(0, 1)] if s > 1 else ([(0, .3), (.86, 1)] if seed % 2 == 0 else [(0, .62)])
        for k in kp:
            voussoirs(S, fr, a, 0, .4, th=.9, keep=k)
            for w in (-.24, .24): moulding(fr, a, -.02, w, k, prof=[(x * .9, -y * .8) for x, y in MOULD])
        if s > 2: course(fr, i * B, (i + 1) * B, 6.35, .39, [(0, -.12), (.14, -.02), (.16, .08), (0, .16)], topf)
    for i in range(n + 1):
        if lev(i - 1) > 0 or lev(i) > 0: pier(fr, i * B, spring)
        else: pier(fr, i * B, spring, broken=(piers or {}).get(i, rng.uniform(.12, .75)))
    return arches

# 동쪽(+x) 회랑: 북쪽은 온전하고 해 쪽으로 갈수록 무너진다
E_ = Frame([22, 0, -21.5], -PI / 2); arcade(E_, [3, 3, 2, 3, 2, 1, 0, 0, 0], seed=1, piers={7: .5, 8: .2, 9: .85})
W_ = Frame([-22, 0, 19], PI / 2); arcade(W_, [0, 1, 0, 0, 0, 2, 3, 3, 2], seed=2, piers={0: .9, 3: .3, 4: .14})
wall(S, Frame([27, 0, -22], -PI / 2), 27, lambda u: 6.6 - .13 * u + 2.6 * (fbm(u * .3, .5, 4) - .5) - 5 * max(0, u - 23) / 4, th=.7, v0=-.4, back=False, shade=soot(5, 2), arches=[Arch(u, .55, 3.2, 1.8, sill=1.7) for u in (4.3, 12.7, 21)], cast=True)
wall(S, Frame([-27, 0, -2], PI / 2), 20, lambda u: 3 + min(4, u * .5) + 2.6 * (fbm(u * .3, 2.5, 6) - .5), th=.7, v0=-.4, back=False, shade=soot(6, 9))
for fr, n, wd in ((E_, 6, -5), (W_, 9, -5)):  # 회랑 천장 갈비뼈
    for i in range(1 if fr is E_ else 6, n):
        a = Arch(2.4, 2.35, 3.1, 1.3); g = Frame(fr([[i * 4.2, 0, 0]])[0], math.atan2(fr.w[0], fr.w[2]) + PI / 2); k = [(0, 1), (0, .62), (0, 1), (.45, 1)][i % 4]
        moulding(g, a, 0, 0, k, prof=[(-.14, 0), (-.14, .16), (.14, .16), (.14, 0), (.05, -.12), (-.05, -.12)])

# 북쪽(-z) 현관 벽
N_ = Frame([-15, 0, -22.4], 0); po = Arch(15, 1.75, 3.3, 1.55, sill=-9); outer = Arch(15, 1.75 + 1.2, 3.3, 1.55 * 1.75 / 2.95 + .62, sill=-9)
side = [Arch(u, .75, 5.0, 1.9, sill=2.3) for u in (6.2, 23.8)]; ros = (15., 9.9, 1.9)
def ntop(u): return 13.6 - 1.05 * max(0, u - 13) - .25 * max(0, 13 - u) - 5.2 * math.exp(-((u - 16.6) / 1.3) ** 2) + 3 * (fbm(u * .5, 3.3, 8) - .5) - 4 * max(0, u - 27) / 3 - 3 * max(0, 2.5 - u)
wall(S, N_, 30, ntop, th=1.1, v0=-.4, arches=[outer] + side, holes=[lambda u, v: math.hypot(u - ros[0], v - ros[1]) < ros[2] + .35], back=False, shade=soot(7, 4), course=.5, length=1.05)
for i in range(4):  # 안으로 좁아지는 여러 겹의 아치
    a = Arch(15, 1.75 + i * .4, 3.3, outer.R / (1.75 + i * .4) * (1.75 + i * .4) / outer.a, sill=-9); w = .95 - (3 - i) * .42
    voussoirs(S, N_, a, 0, .42, th=.5, w0=w - .25); moulding(N_, a, 0, w - .05, prof=[(x * .9, -y * .8) for x, y in MOULD])
    for s in (-1, 1):
        p = N_([[15 + s * (a.a + .17), 0, w - .1]])[0]; lathe(S, p, [(.17, 0), (.17, .3), (.12, .36), (.12, 2.8)], 10); capital(S, p + [0, 2.8, 0], .12, .36, M=np.eye(3)); q = N_([[15 + s * (a.a + .24), 0, w - .3]])[0]; block(S, 'stone', q + [-.25, -.3, -.25], q + [.25, 3.32, .25], ch=.03)
for a in side: voussoirs(S, N_, a, 0, .36, th=1.25, n=6); [block(S, 'stone', [a.x + s * (a.a + .02) - .17, v, -.62], [a.x + s * (a.a + .02) + .17, v + .66, .62], N_) for s in (-1, 1) for v in np.arange(2.3, 4.9, .675)]; block(S, 'stone', [a.x - 1.15, 2.0, -.6], [a.x + 1.15, 2.3, .75], N_)
def roseRing(fr, c, r, th, keep, n=22, w=.4, mat='stone', cast=True):
    for i in range(n):
        g = i / n
        if not any(p <= g <= q for p, q in keep): continue
        L = 2 * PI * r / n; block(S, mat, [i * L, 0, -th / 2], [(i + 1) * L, w, th / 2], lambda P: fr(np.c_[c[0] + np.sin(P[:, 0] / r) * (r + P[:, 1]), c[1] + np.cos(P[:, 0] / r) * (r + P[:, 1]), P[:, 2]]), cast=cast)
roseRing(N_, ros, ros[2], 1.35, [(.13, .97)])
BAR = [(-.09, -.06), (-.09, .06), (0, .13), (.09, .06), (.09, -.06), (0, -.13)]
def bar(fr, pts, s=1., cast=True): sweep(S, fr(np.c_[np.asarray(pts, float), np.zeros(len(pts))]), A(BAR) * s, side=fr.w, cast=cast)
for i in range(12):  # 장미창 살: 위쪽은 깨져 없다
    a = i / 12 * 2 * PI; m = 1 if .2 < i / 12 < .85 else .45
    P = lambda r, b=0: [ros[0] + math.sin(a + b) * r, ros[1] + math.cos(a + b) * r]
    if m == 1: bar(N_, [P(.45), P(1.2), P(1.95)], .7); bar(N_, [P(1.35 + .5 * math.sin(t * PI), (t) * PI / 6) for t in np.linspace(0, 1, 7)], .6)
    else: bar(N_, [P(1.95), P(1.6 + .2 * rng.random())], .7)
bar(N_, [[ros[0] + math.sin(t) * .45, ros[1] + math.cos(t) * .45] for t in np.linspace(.7, 5.4, 18)], .7)
BAND = [(0, -.16), (.2, -.03), (.23, .1), (0, .2)]
for u0, u1, v in ((.3, 11.9, 6.9), (18.1, 29, 6.9), (1, 12.7, 11.8)): course(N_, u0, u1, v, .55, BAND, ntop)
for u in (2.2, 10.1, 19.9, 27.8):  # 버팀벽
    f = Frame(N_([[u, 0, .5]])[0], 0); hh = {2.2: 8.6, 10.1: 11.2, 19.9: 8.2, 27.8: 5.6}[u]
    for y in np.arange(-.4, hh, .62): d = 1.25 if y < 4.2 else .8 if y < 7.6 else .5; block(S, 'stone', [-.55, y, -.1], [.55, min(y + .626, hh), d], f, skip=(4, 2), chip=.1, col=tint(.75, 1.05) * soot(7, 4)(u, y))
    for y, d in ((4.3, 1.3), (7.9, .85)):
        if y < hh: block(S, 'stone', [-.62, y - .1, -.1], [.62, y + .14, d + .06], f)
for x, h in ((-8.6, 9.5), (8.6, 7.5)):  # 무너진 신랑의 옆벽
    wall(S, Frame([x, 0, -22.9], PI / 2), 26, lambda u, h=h, x=x: h - .13 * u + 3.5 * (fbm(u * .25, x, 12) - .5), th=.8, v0=-.6, arches=[Arch(u, .8, 5, 1.9, sill=2) for u in (4, 9, 14, 19)], course=.62, length=1.3, shade=soot(12, x), cast=False)

# 남쪽(+z) 해를 품은 대창 벽
G_ = Frame([23, -.6, 38.5], PI); big = Arch(17, 5.0, 9.2, 1.62, sill=3.2)
def gtop(u): return min(19.5 - .42 * abs(u - 11) - (6.2 * min(1, max(0, u - 18.6) / 1.2)) - .35 * max(0, u - 19), 19) + 3.4 * (fbm(u * .42, 7.7, 13) - .5) - 9 * max(0, 3.5 - u) / 3.5 - 6 * max(0, u - 29) / 5
wall(S, G_, 34, gtop, th=1.4, v0=-1, arches=[big, Arch(5.2, .9, 7, 1.9, sill=3.4), Arch(28.8, .9, 6, 1.9, sill=3.4)], ring=.6, course=.62, length=1.3, shade=soot(14, 5), cast=False)
voussoirs(S, G_, big, 0, .62, 1.7, keep=(0, .6), cast=False); voussoirs(S, G_, big, 0, .62, 1.7, keep=(.74, 1), cast=False)
for v in (3.0, 9.6): course(G_, .5, 11, v, .7, A(BAND) * 1.4, gtop, cast=False); course(G_, 23, 33, v, .7, A(BAND) * 1.4, gtop, cast=False)
moulding(G_, big, -.02, .4, (0, .59), prof=[(x * 1.8, -y * 1.8) for x, y in MOULD], cast=False)
for u, h, sg in ((22, 9.2, 1), (12, 9.2, -1)):
    for v in np.arange(3.2, h, .75): block(S, 'stone', [u - .32, v, -.85], [u + .32, v + .756, .85], G_, skip=(2,), cast=False)
for i, u in enumerate((14.5, 17, 19.5)): bar(G_, [[u, 2.9], [u, 6], [u, 9.3 if i < 2 else 7.1]], 1.35 if i == 1 else 1.1, cast=False)
def small(x, a, sp, keep=(0, 1), s=1.):
    q = Arch(x, a, sp, 1.6); p = [q.arc(*((-1, g * 2) if g <= .5 else (1, 2 - 2 * g))) for g in np.linspace(0, 1, 15) if keep[0] <= g <= keep[1]]; bar(G_, p, s, cast=False)
small(13.25, 1.25, 7.6); small(15.75, 1.25, 7.6); small(18.25, 1.25, 7.6, (0, .5)); small(14.5, 2.5, 9.2); small(19.5, 2.5, 9.2, (0, .3))
cr = lambda c, r, t0, t1, s: bar(G_, [[c[0] + math.sin(t) * r, c[1] + math.cos(t) * r] for t in np.linspace(t0, t1, 22)], s, cast=False)
cr((17, 13.4), 1.75, 2.3, 6.6, 1.1); [cr((17 + math.sin(t) * .95, 13.4 + math.cos(t) * .95), .55, t - 2.3, t + 2.3, .7) for t in (3.75, 4.8, 5.85)]; cr((14.5, 10.6), .72, 0, 6.28, .8)
for u, h, d in ((1.2, 7, 2.2), (9.6, 15.5, 2.6), (24.6, 9.5, 2.6), (32.6, 5.5, 2.2)):
    for y in np.arange(-1, h, .7): e = d * (1 if y < h * .45 else .7 if y < h * .8 else .45); block(S, 'stone', [u - .75, y, .3], [u + .75, min(h, y + .706), .7 + e], G_, skip=(4, 2), chip=.1, cast=False, col=tint(.75, 1.05))
# 대창으로 오르는 낮은 계단
for i in range(5):
    for k in range(9): u = -5.4 + k * 1.22; block(S, 'paving', [u, -.5, 26.6 + i * .5], [u + 1.21, .06 + i * .15 + rng.uniform(-.02, .02), 27.12 + i * .5], lambda P: P + A([3, 0, 0]), skip=(2, 5), chip=.25) if rng.random() > .08 else None
# 남쪽 가장자리: 낮은 기둥 밑동들 (해를 가리지 않는다)
for x, z, b in ((-14, 21.6, .95), (-9, 22.6, .62), (-4.2, 23, .1), (13.4, 21.8, .8), (17.8, 20.6, .97), (19, 24.5, 1.)):
    f = Frame([x, 0, z], 0); pier(f, 0, 4.4, broken=b)
# 부러져 누운 기둥
for x, z, yaw, n in ((-17.5, 18.5, 2.2, 3), (18.6, 6.0, .35, 2), (-24, -1.5, 1.2, 3)):
    q = A([x, 0, z], float); M = rotm([math.cos(yaw), 0, -math.sin(yaw)], PI / 2)
    for i in range(n): q[1] = float(height(q[0], q[2])) + .3; shaft(S, q, .36, 1.05, 1 if i == n - 1 else 0, 14, M=rotm([0, 1, 0], rng.uniform(-.12, .12)) @ M); q = q + M @ A([0, 1.0 + rng.uniform(.12, .5), 0])

# ---------------------------------------------------------------- 먼 구조물
def tower(o, w, h, yaw, seed, tops=(1, .8, .55, .9), cast=False):
    o = A(o, float); c, s = math.cos(yaw), math.sin(yaw)
    for k in range(4):
        y = yaw + k * PI / 2; f0 = Frame(o, y); f = Frame(f0([[-w / 2, 0, w / 2]])[0], y); t0, t1 = tops[k], tops[(k + 1) % 4]
        arch = [Arch(w * x, w * .1, h * .66, 1.9, sill=h * .5) for x in (.32, .68)] + [Arch(w * .5, w * .07, h * .3, 1.9, sill=h * .2)]
        wall(S, f, w, lambda u: h * (t0 + (t1 - t0) * u / w) + 3.4 * (fbm(u * .45, k * 3.3, seed) - .5), th=.9, v0=-3, course=.95, length=1.9, mat='masonry', keepuv=True, uvs=.2, arches=arch, ring=.1, cast=cast, zone=f't{seed}', shade=soot(seed, k), back=False, ch=.05)
        block(S, 'masonry', [-1.0, -3, -1.0], [1.0, h * min(t0, .75), 1.0], f, keepuv=True, uvs=.2, zone=f't{seed}', cast=cast, ch=.1)
        for v in (.45, .74):
            if v < min(t0, t1): sweep(S, f([[0, h * v, .45], [w / 2, h * v, .45], [w, h * v, .45]]), A([(0, -.25), (.3, 0), (.3, .15), (0, .3)]), side=f.w, cast=cast, zone=f't{seed}')
tower([-44, height(-44, 16) , 16], 8.5, 29, .3, 21, (1, .92, .5, .7)); tower([13, height(13, -60), -60], 10, 33, -.15, 22, (.8, 1.05, .95, .6)); tower([70, -4, 44], 9, 25, .6, 23, (.5, .4, .9, 1)); tower([-58, -4, -58], 9, 22, .9, 24, (.9, .5, .6, 1.)); tower([-52, -5, 78], 8, 24, .2, 25, (.6, 1, .8, .5))
def bigArcade(o, yaw, st, B=8, spring=8.5, zone='q'):
    f = Frame(o, yaw); n = len(st); ar = [Arch((i + .5) * B, B / 2 - 1, spring, 1.6, sill=-9) for i in range(n)]
    wall(S, f, n * B, lambda u: (lambda i: {2: 15.5, 1: 13, 0: spring - 1}[st[i]] + 4 * (fbm(u * .3, 5, 31) - .5) - (6 * max(0, .5 - abs(u / B - i - .8)) if st[i] == 1 else 0))(min(n - 1, int(u / B))), th=1.2, v0=spring, course=.9, length=1.8, mat='masonry', keepuv=True, uvs=.2, arches=[a for a, s in zip(ar, st) if s], ring=.1, cast=False, zone=zone, ch=.05)
    for a, s in zip(ar, st):
        if s: voussoirs(S, f, a, 0, .6, 1.4, keep=(0, 1) if s > 1 else (0, .7), n=7, cast=False, zone=zone)
    for i in range(n + 1): h = spring if (i and st[i - 1]) or (i < n and st[i]) else rng.uniform(2, 6); block(S, 'masonry', [i * B - 1, -5, -.9], [i * B + 1, h, .9], f, keepuv=True, uvs=.2, cast=False, zone=zone, ch=.12); block(S, 'stone', [i * B - 1.2, h - .4, -1.05], [i * B + 1.2, h, 1.05], f, cast=False, zone=zone, ch=.08) if h == spring else None
bigArcade([42, -1.5, -34], -PI / 2 + .12, [2, 2, 1, 2, 0, 1, 0]); bigArcade([-38, -1.5, -20], PI / 2 + .1, [1, 2, 0], zone='q2')

# ---------------------------------------------------------------- 스캔 모델
def scan(name, objs=None, tris=6000):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glob.glob(f'{MODELS}/{name}/*.gltf')[0]); out = []
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and (not objs or o.name in objs)]:
        bpy.context.view_layer.objects.active = o; o.select_set(True); n = sum(len(p.vertices) - 2 for p in o.data.polygons); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, tris / n); me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.transform(o.matrix_world); me.calc_loop_triangles()
        L = len(me.loops); vi = np.zeros(L, int); me.loops.foreach_get('vertex_index', vi); P = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)[vi]; N = np.zeros(L * 3); me.corner_normals.foreach_get('vector', N); N = N.reshape(-1, 3); UV = np.zeros(L * 2); me.uv_layers[0].data.foreach_get('uv', UV); UV = UV.reshape(-1, 2).copy(); UV[:, 1] = 1 - UV[:, 1]; F = np.zeros(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', F); F = F.reshape(-1, 3)
        K = np.round(np.c_[P * 1e4, N * 200, UV * 4e3]).astype(np.int64); _, i, inv = np.unique(K, axis=0, return_index=True, return_inverse=True); T = A([[1, 0, 0], [0, 0, 1], [0, -1, 0]]); out.append((P[i] @ T.T, N[i] @ T.T, UV[i], inv.ravel()[F]))
        print(name, o.name, n, '->', len(F))
    return out
def put(mesh, mat, o, sc=1., M=np.eye(3), col=1., cast=True, zone=None):
    for V, N, UV, F in mesh: S.add(mat, V * sc @ M.T + A(o, float), N @ M.T, UV, F, np.full(3, float(col)), cast, zone)
Y = lambda a: rotm([0, 1, 0], a)
st = scan('gothic_statue', tris=11000)
for x, yaw in ((-6.4, .12), (6.4, -.12)):
    o = A([x, 0, -20.1]); block(S, 'stone', o + [-1.55, -.3, -1.5], o + [1.55, .3, 1.5], ch=.04, chip=.3); block(S, 'stone', o + [-1.25, .3, -1.2], o + [1.25, 1.35, 1.2], ch=.03, chip=.2); block(S, 'stone', o + [-1.4, 1.35, -1.35], o + [1.4, 1.58, 1.35], ch=.05); put(st, 'statue', o + [0, 1.58, 0], 1.75, Y(yaw))
put(scan('gothic_statue', tris=7000), 'statue', [-20.6, .15, 9.2], 1.75, Y(2.3) @ rotm([1, 0, .2], 1.75))
bd = scan('namaqualand_boulder_03', tris=1400)
for x, z, s, t in ((-23.5, 3.6, .8, .3), (-21.4, .6, .55, 1.), (23, 14.5, .75, .5), (21.6, 11.6, .5, 1.5), (15, 25, .6, .2), (-30, 24, 1.5, .4), (33, 26, 1.7, .7), (-34, -6, 1.6, .2), (36, 4, 1.5, 2), (-19.5, 24.5, .6, .9), (31, -36, 2, .1), (-14, 40, 1.4, 1)): put(bd, 'boulder', [x, height(x, z) - .25 * s, z], s, Y(rng.uniform(0, 6)) @ rotm([1, 0, 0], t))
lg = scan('dead_tree_trunk_02', tris=2600)
for x, z, y in ((-12.6, 17.9, .25), (20.2, -4.5, 1.7), (30, 15, 2.4), (-27, 28, .2)): put(lg, 'log', [x, height(x, z) + .28, z], 1.15, Y(y), col=.55)
gate = scan('large_iron_gate', tris=4200)
for k, g in enumerate(gate): # 한쪽 문짝은 비스듬히 열려 있고 한쪽은 떨어져 기댄다
    if k == 0: continue
    if g[0][:, 0].mean() < 0: put([g], 'iron', [0, 0, -22.6], 1.15, col=.8)
    else: c = g[0].mean(0); put([(g[0] - [c[0], 0, 0], *g[1:])], 'iron', [3.9, .02, -20.75], 1.15, Y(.18) @ rotm([1, 0, 0], -.2), col=.8)

# ---------------------------------------------------------------- 돌무더기와 잔해
for x, z, R, h in MOUNDS:
    for i in range(int(R * R * (4.2 if math.hypot(x, z) < 30 else 2.2))):
        a, d = rng.uniform(0, 2 * PI), abs(rng.normal(0, .5)) * R; px, pz = x + math.sin(a) * d, z + math.cos(a) * d; rr = math.hypot(px, pz)
        if rr < 16.2: continue
        big_ = rng.random() ** 1.7; s = A([.2 + .65 * big_, .16 + .3 * big_, .18 + .4 * big_]) * rng.uniform(.8, 1.2)
        if rr < 19.6: s *= .5
        M = rotm([rng.normal(), 0, rng.normal()], rng.normal(0, .45)) @ Y(rng.uniform(0, 6)); o = A([px, float(height(px, pz)) + s[1] * .12, pz])
        block(S, 'stone', -s / 2, s / 2, lambda P: P @ M.T + o, ch=.03, chip=.5, col=tint(.62, 1.05))
def debris(n, r0, r1, size):
    for i in range(n):
        a = rng.uniform(0, 2 * PI); r = math.sqrt(rng.uniform(r0 ** 2, r1 ** 2)); px, pz = math.sin(a) * r, math.cos(a) * r
        if fbm(px * .18, pz * .18, 17) < .5: continue
        s = A([1, .7, .8]) * rng.uniform(*size) * rng.uniform(.6, 1.2, 3); M = randrot(); o = A([px, float(height(px, pz)) + s.min() * .12, pz]); block(S, 'stone', -s / 2, s / 2, lambda P: P @ M.T + o, ch=.3 * s.min(), chip=.8, col=tint(.6, 1.), cast=size[1] > .25)
for i in range(420):  # 바닥에 흩어진 잔돌과 숯. 높이 2.5 cm 이하
    a, r_ = rng.uniform(0, 2 * PI), 14 * math.sqrt(rng.uniform(.02, 1)); x, z = math.sin(a) * r_, math.cos(a) * r_
    if fbm(x * .5, z * .5, 91) < .47: continue
    q = A([1, .55, .8]) * rng.uniform(.018, .06) * rng.uniform(.7, 1.2, 3); q[1] = min(q[1], .03); M = Y(rng.uniform(0, 6)); o = A([x, max(0, float(height(x, z))) + q[1] * .25, z]); block(S, 'stone' if rng.random() < .6 else 'bark', -q / 2, q / 2, lambda P: P @ M.T + o, skip=(2,), ch=.3 * q.min(), chip=.8, col=tint(.45, .95), cast=False, zone='floor')
debris(1300, 14.8, 21.5, (.05, .15)); debris(420, 17, 26, (.14, .36))

# 불타 떨어진 지붕보
def beam(a, b, w=.26):
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); z = (b - a) / L; x = unit(np.cross([.02, 1, .03], z)); M = np.c_[x, np.cross(z, x), z]
    block(S, 'bark', [-w / 2, -w * .55, 0], [w / 2, w * .55, L], lambda P: P @ M.T + a + np.c_[P[:, 2] * 0, -.03 * np.sin(P[:, 2] / L * PI) * L * .3, P[:, 2] * 0], ch=.04, chip=.6, jit=.03, uvs=.6, col=rng.uniform(.7, 1.1))
for a, b in (((25.6, .1, -15), (22.6, 5.2, -14.2)), ((24.5, .2, -9.5), (26.8, 4.6, -7.8)), ((21.0, .15, 4.6), (22.0, 3.3, 7.7)), ((19.4, .1, 9.4), (23.8, .75, 13.6)), ((-25.8, .2, -8), (-22.8, 4.9, -9.4)), ((-20.2, .1, 1.2), (-24.6, 1.5, 4.8)), ((-19.2, .12, 5.4), (-23.4, .95, 1.4)), ((-23.4, .2, 9.0), (-22.45, 2.9, 14.5)), ((-15.6, .1, 17.2), (-19.6, .7, 21.2)),
             ((11.6, .1, 17.6), (16.4, .6, 21.4)), ((13.2, .5, 23), (17.2, .3, 19.4)), ((12.4, .1, -20.2), (13.6, 4.2, -22)), ((-12.6, .1, -19.6), (-13.6, 3.4, -21.9)), ((6, .3, 29), (11, 1., 25.4))): beam(a, b, rng.uniform(.2, .32))
debris(500, 15.2, 28, (.08, .2))

# ---------------------------------------------------------------- 불탄 나무
for x, z, h, l in ((-29.5, 13, 11, (.15, .1)), (-31, -6.5, 9, (-.1, 0)), (31, 9, 12, (.05, -.12)), (28.5, 25, 9.5, (-.12, 0)), (-20, 32, 10, (.1, .1)), (34, -14, 11, (0, .1)), (-17, -31, 12, (.1, 0)), (25, -29, 10, (-.1, .1))): tree(S, [x, height(x, z), z], h, depth=4, lean=l)

for i in range(12):
    a, r = i * 2.39996 + rng.uniform(-.3, .3), rng.uniform(46, 74)
    if abs(math.sin(a) * r) < 14 and math.cos(a) > 0: continue
    x, z = math.sin(a) * r, math.cos(a) * r; tree(S, [x, height(x, z), z], rng.uniform(9, 15), depth=3, cast=False); put(bd, 'boulder', [x + 5, height(x + 5, z - 4) - .4, z - 4], rng.uniform(1.2, 2.6), Y(a) @ rotm([1, 0, 0], a), zone=f'b{int(a) % 4}') if i % 3 == 0 else None

# ---------------------------------------------------------------- 화로와 깃발
def brazier(x, z):
    o = A([x, float(height(x, z)), z]); g = 'iron'; layout['braziers'].append([x, round(o[1] + 1.36, 3), z])
    lathe(S, o + [0, 1.0, 0], [(.12, 0), (.3, .06), (.43, .2), (.5, .38), (.54, .38), (.54, .43), (.49, .43)], 20, mat=g, uvs=1.5, col=.75); lathe(S, o + [0, 1.3, 0], [(.46, 0), (.3, .06), (.0, .09)], 14, mat='coal', uvs=1.2, col=1.)
    for k in range(3): a = k * 2.0944 + .3; d = A([math.sin(a), 0, math.cos(a)]); tube(S, [o + d * .46 + [0, 1.36, 0], o + d * .4 + [0, 1.1, 0], o + d * .2 + [0, .6, 0], o + d * .3 + [0, .25, 0], o + d * .52 + [0, -.04, 0]], [.026] * 5, 6, mat=g, col=.7, uvs=2)
    for y, rr in ((.6, .2), (.28, .3)): tube(S, [o + [math.sin(t) * rr, y, math.cos(t) * rr] for t in np.linspace(0, 2 * PI, 15)], [.018] * 15, 5, mat=g, col=.7, uvs=2)
for p in ((-16.4, 12.8), (16.6, 12.4), (-17.2, -11.6), (17.2, -11.6), (-3.6, -20.7), (3.0, -20.7 + .1)): brazier(*p) if p[0] != 3.0 else brazier(9.2, -19.0)
def banner(x, y, z, yaw, w, h, s): layout['banners'].append([x, y, z, yaw, w, h, s])
for u, v, w, h in ((8.2, 6.6, 1.7, 5.0), (21.8, 6.6, 1.7, 4.3)):
    p = N_([[u, v, .95]])[0]; q = N_([[u - w / 2 - .15, v, .95], [u + w / 2 + .15, v, .95]]); tube(S, q, [.035, .035], 6, mat='iron', col=.7); [tube(S, [k, k - [0, 0, .5]], [.03, .03], 5, mat='iron', col=.7) for k in q]; banner(*p, 0, w, h, rng.random())
for f, u in ((E_, 4.2), (E_, 12.6), (W_, 29.4)):
    p = f([[u, 6.1, .85]])[0]; q = f([[u - .75, 6.1, .85], [u + .75, 6.1, .85]]); tube(S, q, [.03, .03], 6, mat='iron', col=.7); [tube(S, [k, k - f.w * .5], [.025, .025], 5, mat='iron', col=.7) for k in q]; banner(*p, math.atan2(f.w[0], f.w[2]), 1.25, 3.4, rng.random())
for x, z, yaw, t in ((-11.5, 19.6, 2.7, .06), (12.6, 18.4, 3.5, -.09), (-20.8, -8.6, 1.3, .05)):
    o = A([x, float(height(x, z)), z]); up = A([t, 1, t * .4]); d = A([math.cos(yaw), 0, -math.sin(yaw)]); tube(S, [o - up * .3, o + up * 2.2, o + up * 4.6], [.05, .042, .032], 7, mat='bark', col=.9, uvs=1.5); k = o + up * 4.35; tube(S, [k - d * .1, k + d * 1.05], [.022, .02], 5, mat='iron', col=.7); banner(*(k + d * .55), yaw, .95, 2.3, rng.random())

# ---------------------------------------------------------------- 정점 AO
merged = {k: [np.vstack([p[i] for p in ps]) if i != 3 else None for i in range(6)] + [ps] for k, ps in S.parts.items()}; meshes = {}
for k, m in merged.items():
    F = []; b = 0
    for p in m[6]: F.append(p[3] + b); b += len(p[0])
    meshes[k] = [m[0], m[1], m[2], np.vstack(F), m[4], m[5]]
VV, FF, b = [], [], 0
for m in meshes.values(): VV.append(m[0]); FF.append(m[3] + b); b += len(m[0])
VV, FF = np.vstack(VV), np.vstack(FF); print('삼각형', len(FF), '정점', len(VV)); t0 = time.time()
bvh = BVHTree.FromPolygons(VV.tolist(), FF.tolist()); RAYS = 14; gold = PI * (3 - 5 ** .5)
hem = A([[math.sqrt(q) * math.cos(i * gold), math.sqrt(q) * math.sin(i * gold), math.sqrt(1 - q)] for i in range(RAYS) for q in [(i + .5) / RAYS]])
for k, m in meshes.items():
    V, N = m[0], m[1]; key = np.round(np.c_[V * 60, N * 4]).astype(np.int64); _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); ao = np.ones(len(idx)); mx = 5. if k[0] != 'paving' else 3.
    if k[1] in ('floor',): sel = np.hypot(V[idx, 0], V[idx, 2]) > 9
    else: sel = np.ones(len(idx), bool)
    for q in np.nonzero(sel)[0]:
        n = N[idx[q]]; t = unit(np.cross(n, [.3, .9, .1] if abs(n[1]) < .9 else [1, 0, 0])); d = hem @ A([t, np.cross(n, t), n]); o = mathutils.Vector(V[idx[q]] + n * .02); s = 0.
        for r in d: h = bvh.ray_cast(o, r.tolist(), mx)[3]; s += 1 if h is None else min(1, (h / mx) ** .7)
        ao[q] = s / RAYS
    m.append(ao[inv.ravel()])
print('AO', round(time.time() - t0), 's')

# ---------------------------------------------------------------- GLB
bin_, acc, views, prims, nodes, mats = bytearray(), [], [], [], [], []
def buf(a, tgt, typ, ct, norm=False, mm=False):
    d = a.tobytes(); views.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(d), 'target': tgt}); bin_.extend(d + b'\0' * (-len(d) % 4)); e = {'bufferView': len(views) - 1, 'componentType': ct, 'count': len(a), 'type': typ}
    if norm: e['normalized'] = True
    if mm: e['min'], e['max'] = a.min(0).tolist(), a.max(0).tolist()
    acc.append(e); return len(acc) - 1
names = sorted({k[0] for k in meshes}); gm = []; stat = {}
for k, (V, N, UV, F, C, E, ao) in sorted(meshes.items(), key=lambda x: str(x[0])):
    V = V.astype('<f4'); C8 = np.clip(np.c_[C * .8, ao] * 255, 0, 255).astype(np.uint8)  # 색은 0.8배로 담고 셰이더에서 되돌린다
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); a = {'POSITION': buf(V, 34962, 'VEC3', 5126, mm=True), 'NORMAL': buf(N.astype('<f4'), 34962, 'VEC3', 5126), 'TEXCOORD_0': buf(UV.astype('<f4'), 34962, 'VEC2', 5126), 'TEXCOORD_1': buf(E.astype('<f4'), 34962, 'VEC2', 5126), 'COLOR_0': buf(C8, 34962, 'VEC4', 5121, True)}
    gm.append({'name': '_'.join([k[0], k[1], 'cast' if k[2] else 'flat']), 'primitives': [{'attributes': a, 'indices': buf(F.ravel().astype('<u4'), 34963, 'SCALAR', 5125), 'material': names.index(k[0])}]}); stat[k[0]] = stat.get(k[0], 0) + len(F)
j = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(gm)))}], 'nodes': [{'mesh': i, 'name': m['name']} for i, m in enumerate(gm)], 'meshes': gm, 'materials': [{'name': n} for n in names], 'accessors': acc, 'bufferViews': views, 'buffers': [{'byteLength': len(bin_)}]}
js = json.dumps(j).encode(); js += b' ' * (-len(js) % 4)
open(f'{OUT}/arena_raw.glb', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bin_)
layout['mounds'] = MOUNDS; json.dump(json.loads(json.dumps(layout), parse_float=lambda x: round(float(x), 3)), open(f'{OUT}/layout.json', 'w')); print(stat, len(gm), '메시', len(bin_) // 1024, 'KB'); print(layout)
# 풀 배치에 쓸 높이표 (144x144, ±36 m)
g = np.linspace(-36, 36, 144); X, Z = np.meshgrid(g, g); np.round(height(X, Z), 3).astype('<f4').tofile(f'{OUT}/height.bin')
