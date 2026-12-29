"""텍셀의 자리(기본 자세의 m 좌표)를 보고 웻슈트, 피부, 머리카락, 보드를 칠한다. 모든 무늬는 여기서 수식으로 만든다."""
import os, pickle
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, minimum_filter
import atlas
from surface import fbm, fill, noise, srgb, ss
from body import NAPE, TIE, hairline
from rig import norm

SS, OUTPX = 2048, 1024
def hexa(h): c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
INK, DEEP, CORAL, EMBER, CREAM, SAND = map(hexa, ('1c2942', '0e1626', 'ff5a30', 'c93a1e', 'f6e7cf', 'e2b98a'))
SKIN, FLUSH, SHADE, LIP, HAIRD, HAIRL = map(hexa, ('d29a74', 'cc6a4c', 'a2603f', 'b4554b', '3d2214', 'c58244'))
mix = lambda a, b, k: a + (np.asarray(b) - a) * np.asarray(k)[..., None]
line = lambda d, w, s=.0008: ss(w + s, w - s, np.abs(d))     # 가운데가 0인 띠


def seg(P, a, b):
    """선분 a-b에 대한 매개변수(0~1 밖도 그대로)와 거리"""
    d = b - a; t = (P - a) @ d / (d @ d); q = a + np.clip(t, 0, 1)[:, None] * d; return t, np.linalg.norm(P - q, axis=1)


def suit(H, P, N, ao):
    J = H.J; n1, n2, n3 = fbm(P, 7), fbm(P, 60, 3), fbm(P, 260, 2); x, y, z = P.T; ax = np.abs(x); c = np.tile(INK, (len(P), 1)); r = np.full(len(P), .46); h = np.zeros(len(P))
    s = np.where(x > 0, 1, -1)[:, None]; Q = P * np.concatenate([s, np.ones_like(s), np.ones_like(s)], 1); tu, du = seg(Q, J['upperL'], J['foreL']); tf, df = seg(Q, J['foreL'], J['handL']); arm = (tu > .0) & (ax > .15) & (y > .95) & (np.minimum(du, df) < .09); at = np.where(df < du, 1 + np.clip(tf, 0, 1), np.clip(tu, 0, 1)); at = np.where(arm, at, 0)   # 0 어깨, 1 팔꿈치, 2 손목
    back = z < -.012 + .02 * (y - 1.2)
    # 요크: 가슴에서는 얕은 V, 등에서는 깊은 V로 내려온다
    cut = np.where(back, 1.165 + .62 * ax, 1.232 + .30 * ax); edge = np.where(arm & (at > .05), .05 + .1 * at, y - cut); yoke = ss(-.0008, .0008, edge)
    c = mix(c, DEEP, ss(.018, .0, np.abs(z - .008)) * (ax > .09) * (y > .93) * (y < 1.3) * (1 - yoke) * .0)
    side = ss(.030, .028, np.abs(z - .004 + .10 * (y - 1.05))) * (y > .985) * (~arm) * (ax > .06); c = mix(c, DEEP, side * (1 - yoke)); r = r - .20 * side * (1 - yoke)
    c = mix(c, CORAL * 1.0, yoke); c = mix(c, EMBER, yoke * ss(.35, 1.6, at) * .38)
    c = mix(c, CREAM, ss(-.0118, -.0110, edge) * (1 - yoke)); c = mix(c, CORAL, ss(-.0195, -.0188, edge) * ss(-.0152, -.0160, edge)); seam = [np.where(arm, 9, edge), np.where(arm, 9, edge + .0114)]
    # 팔: 아래쪽 매끈한 고무, 팔꿈치 덧댐, 손목 띠
    c = mix(c, INK, ss(1.80, 1.805, at)); c = mix(c, CREAM, ss(1.755, 1.76, at) * ss(1.80, 1.795, at)); seam += [np.where(arm, (at - 1.80) * .24, 9), np.where(arm, (at - 1.757) * .24, 9)]
    cl, cd = J['deltL'] + [-.012, .03, 0], norm(np.array([.80, -.42, 0])); hole = (Q - cl) @ cd - .012; seam.append(np.where((y > 1.22) & (ax < .24), hole, 9))
    # 등의 떠오르는 해: 크림색 원과 물결
    by, bx = y - 1.300, x; R = np.hypot(bx, by); bk = back & ~arm; sun = ss(.0608, .0600, R) * bk; wave = by + .006 * np.sin(bx * 95) ; cutw = np.zeros(len(P))
    for i in range(4): cutw = np.maximum(cutw, ss(.0042 - .0005 * i, .0034 - .0005 * i, np.abs(wave + .004 + i * .0135)))
    c = mix(c, CREAM, sun * (1 - cutw)); ring = ss(.0012, .0006, np.abs(R - .067) - .0014) * bk; c = mix(c, CREAM, ring)
    # 가슴의 작은 표식
    fx, fy = x - .062, y - 1.315; q = np.hypot(fx, fy); fr = (~back) & (ax < .14); m = ss(.0125, .0115, q) * (fy > -.002) + ss(.0012, .0008, np.abs(fy + .006 + .0015 * np.sin(fx * 300))) * (np.abs(fx) < .0135) + ss(.0012, .0008, np.abs(fy + .011 + .0015 * np.sin(fx * 300))) * (np.abs(fx) < .010); c = mix(c, CREAM, np.clip(m, 0, 1) * fr)
    # 가슴 지퍼 덮개
    zx = np.clip(x, -.078, .078); zipd = np.hypot(x - zx, y - (1.352 + .16 * zx + 1.1 * zx ** 2)); zk = (~back) & (np.abs(x) < .1) & (y > 1.30); c = mix(c, EMBER, ss(.0052, .0044, zipd) * zk * .9); h += .0008 * ss(.0065, .004, zipd) * zk; c = mix(c, CREAM, ss(.0042, .0034, np.hypot(x - .078, y - (1.352 + .16 * .078 + 1.1 * .078 ** 2))) * zk)
    # 목깃
    collar = y + .55 * z - 1.448; ck = (ax < .1) & (y > 1.36); c = mix(c, INK, ss(0, .0010, collar) * ck); c = mix(c, CREAM, line(collar + .0014, .0016) * ck); h += .0008 * ss(-.001, .001, collar) * ck
    # 허리 아래: 보드쇼츠처럼 나뉜 허벅지 판과 옆 물결 줄
    leg = (y < .93) & ~arm; hem = y - (.655 + .035 * np.sin((np.arctan2(z - .03, (ax - .11)) ) * 1.0)); c = mix(c, hexa('26375a'), ss(0, .001, hem) * leg * .85); c = mix(c, CREAM, line(hem + .004, .0035) * leg); c = mix(c, CORAL, line(hem + .0145, .0040) * leg); seam += [np.where(leg, hem, 9)]
    waist = y - .985 + .05 * z; belt = ~arm; c = mix(c, hexa('26375a'), ss(.0, -.001, waist) * (y > .92) * belt * .85); c = mix(c, CREAM, line(waist, .0022) * belt * (1 - yoke)); h += .0005 * ss(.001, -.001, waist) * belt * (y > .9)
    lt = np.clip((.985 - y) / .33, 0, 1); outer = np.arctan2(z - .022, ax - .10 - .03 * lt); flow = outer - .30 * np.sin(y * 22) ; sk = (y < .982) & (hem > .0015) & belt & (ax > .08); c = mix(c, CORAL, ss(.21, .19, np.abs(flow)) * sk); c = mix(c, CREAM, line(np.abs(flow) - .27, .030, .010) * sk)
    # 무릎 덧댐과 종아리
    kc = J['kneeL'] + [0, .005, .04]; kd = np.linalg.norm((Q - kc) * [1.0, .66, .55], axis=1) - .050; pad = ss(.0008, -.0008, kd) * (z > .02); u, w = x * 105, y * 105; hexg = np.abs(np.sin(u * 1.0) * np.sin(u * .5 + w * .866) * np.sin(u * .5 - w * .866)); c = mix(c, DEEP * 1.15, pad); h += pad * (.0010 + .0007 * ss(.06, .35, hexg)); r = r + .12 * pad; seam.append(np.where(z > .02, kd, 9))
    cal = y - .235 - .10 * (z - .01) * np.where(x > 0, 1, 1); c = mix(c, CORAL, ss(.0225, .0215, np.abs(cal)) * leg * (y < .4)); c = mix(c, CREAM, line(np.abs(cal) - .0265, .0024) * leg * (y < .4)); seam.append(np.where(leg, y - .138, 9)); c = mix(c, DEEP, ss(.138, .137, y))
    # 박음질: 골과 땀
    d = np.min(np.abs(np.stack(seam)), 0); st = ss(.0032, .0020, np.abs(d - .0036)) * ss(.2, .5, np.sin((x + y * 1.3 + z * .8) * 900)); h += -.0010 * ss(.0018, .0002, d) + .0005 * ss(.0065, .003, d); c = mix(c, c.mean(1, keepdims=True) * .5 + c * .7, st * .5); c *= (1 - .35 * ss(.0016, .0003, d))[:, None]
    # 주름: 굽는 곳에서 팔다리를 가로지르는 잔주름
    fold = np.zeros(len(P)); arm3 = lambda j, r0, amp, fr: amp * ss(r0, r0 * .3, np.linalg.norm(Q - j, axis=1)) * ss(-.15, .85, np.sin(((Q - j) @ fr[0]) * fr[1] + 2.4 * noise(P * 24)))
    fold += arm3(J['foreL'], .11, .0022, (norm(J['handL'] - J['foreL']), 330)); fold += arm3(J['kneeL'] + [0, 0, -.05], .13, .0026, (np.array([0, 1, 0]), 260)); fold += arm3(J['deltL'] + [-.02, -.07, 0], .11, .0024, (norm(np.array([1, .7, 0])), 230)); fold += arm3(J['gluteL'] + [.0, -.01, .06], .12, .0020, (norm(np.array([-.35, 1, 0])), 250)); fold += arm3(np.array([0, 1.06, 0]), .16, .0016, (np.array([.12, 1, 0]), 240)); fold += .0016 * ss(.13, .03, y - .12) * ss(-.1, .8, np.sin(y * 400 + 3 * noise(P * 20))) * leg + np.where(arm, .0013 * ss(1.5, 1.95, at) * ss(0, .8, np.sin(at * 95 + 3 * noise(P * 26))), 0)
    h += fold * (1 - .6 * pad); h += .00005 * n3 + .0005 * fbm(P, 18, 2)
    c = c * (1 + .07 * n1 + .05 * n2)[:, None]; r = r + .07 * n1 - .12 * ss(.1, .7, fbm(P * [1, .35, 1], 16, 3, s=4)); return np.clip(c, 0, 1), np.clip(r, .2, .9), h


def skin(H, P, N, A, part, ao):
    n1, n2, n3 = fbm(P, 14), fbm(P, 90, 3), fbm(P, 420, 2); x, y, z = P.T; ax = np.abs(x); c = np.tile(SKIN, (len(P), 1)); r = np.full(len(P), .50); h = .00006 * n3 + .00010 * n2; J = H.J; g = lambda p, s: np.exp(-(((P * [np.where(x > 0, 1, 1)[0], 1, 1] - p) / s) ** 2).sum(1)); m = np.stack([ax, y, z], 1); gm = lambda p, s: np.exp(-(((m - p) / s) ** 2).sum(1))
    c = c * (1 + .06 * n1 + .05 * n2)[:, None]; c = mix(c, SHADE, ss(.75, .25, ao) * .55)
    if part != 'head':
        tip = J['tbL'] if part == 'hand' else J['toeL']
        c = mix(c, FLUSH, (.22 if part == 'hand' else .26) * ss(.05, .5, fbm(P, 30, 2) + .15)); 
        if part == 'hand':
            palm = ss(-.2, .5, N @ norm(np.cross(H.curl['L'], H.mid['L'] - J['handL']))); c = mix(c, hexa('dca488'), palm * .6)
            for f in (1, 2, 3, 4, 5):   # 마디 주름과 손톱
                for j in (2, 3): k = H.head[f'finger{f}-{j}.L']; a = norm(H.tail[f'finger{f}-{j}.L'] - k); d = (P - k) @ a; near = np.linalg.norm(P - k, axis=1) < .013; c = mix(c, SHADE, line(d + .0006 * np.sin(x * 900), .0010, .0012) * near * .45); h -= .0004 * line(d, .001, .001) * near; c = mix(c, FLUSH, np.exp(-(np.linalg.norm(P - k, axis=1) / .008) ** 2) * .3 * (1 - palm))
                k, t = H.head[f'finger{f}-3.L'], H.tail[f'finger{f}-3.L']; a = norm(t - k); up = -norm(np.cross(H.curl['L'], H.mid['L'] - J['handL'])) if f > 1 else norm(np.cross(a, H.curl['L']) * 0 + N[np.linalg.norm(P - t, axis=1).argmin()]); q = P - (k + (t - k) * .62); u = q @ a; side = np.linalg.norm(q - np.outer(u, a) - np.outer(q @ up, up), axis=1); nail = ss(1.06, .94, np.hypot(u / .0072, side / .0048)) * ss(.15, .5, N @ up); c = mix(c, hexa('e8b9a2'), nail * .75); r = r - .22 * nail; h += .0004 * nail
        else:
            for f in (1, 2, 3, 4, 5):
                last = 2 if f == 1 else 3; k, t = H.head[f'toe{f}-{last}.L'], H.tail[f'toe{f}-{last}.L']; s = 1.7 if f == 1 else 1; q = P - (k + (t - k) * .72); nail = ss(1.08, .92, np.hypot(q[:, 0] / (.0046 * s), q[:, 2] / (.0046 * s))) * ss(.45, .75, N[:, 1]); c = mix(c, hexa('e6b39c'), nail * .75); r = r - .2 * nail
        r = r - .10 * ss(.0, .6, fbm(P, 25, 2, s=3)); return np.clip(c, 0, 1), np.clip(r, .25, .8), h
    e = J['eyeL']; lips, lids, ear = A.T
    # 볕에 그을린 볼과 코, 주근깨
    c = mix(c, FLUSH, .42 * gm([.046, 1.566, .118], [.026, .018, .04]) + .36 * gm([0, 1.560, .160], [.013, .020, .03]) + .22 * ear + .16 * gm([0, 1.482, .13], [.022, .012, .05])); c = mix(c, hexa('dba583'), .35 * gm([0, 1.645, .14], [.05, .022, .06])); fr = ss(.52, .72, noise(P * 430)) * (gm([.034, 1.570, .14], [.026, .013, .05]) + .9 * gm([0, 1.572, .165], [.013, .012, .05])); c = mix(c, SHADE, fr * .50)
    # 눈가: 깊이와 속눈썹 선
    d = np.hypot((ax - e[0]) / 1.35, (y - e[1] + .001) ) ; front = z > e[2] - .01; c = mix(c, SHADE, .52 * ss(.021, .009, d) * front * ss(-.012, .004, y - e[1])); c = mix(c, FLUSH, .22 * ss(.018, .008, d) * front * (y < e[1])); lash = lids * 0 + front * ss(.0105, .0085, d); H.debug = lash
    # 입술
    q = np.clip(ax / .0245, 0, 1); my = y - H.mouth - .0012 * q ** 2; up, lo = .0068 * (1 - q ** 2.2) * (1 - .16 * np.exp(-(ax / .0035) ** 2)) + .0004, .0088 * (1 - q ** 2.4) + .0003; lp = np.where(my > 0, ss(up + .0009, up - .0011, my), ss(lo + .0012, lo - .0016, -my)) * (ax < .0262) * front; c = mix(c, LIP, lp * .74); c = mix(c, LIP * .40, line(my, .0006, .0011) * (ax < .0252) * front * .75); c = mix(c, hexa('e0907c'), .35 * lp * np.exp(-((my + .0048) / .0022) ** 2) * (1 - q)); r = r - .16 * lp; h += lp * .00008 * n3; c = mix(c, SHADE, .30 * np.exp(-((my + .0125) / .003) ** 2 - (ax / .013) ** 2) * front)
    inner = front * (z < H.lipz - .012) * (ax < .030) * (np.abs(y - H.mouth) < .030); c = mix(c, hexa('4a1512'), inner); r = r + .1 * inner
    # 눈썹: 결을 따라 그린 짧은 털
    bx = np.array([.010, .018, .030, .041, .053, .060]); bys = H.brow + np.array([-.0015, .0008, .0040, .0060, .0030, -.0010]); bw = np.array([.0026, .0036, .0034, .0029, .0018, .0007]); by = np.interp(ax, bx, bys); wd = np.interp(ax, bx, bw); u = (y - by) / wd; hairs = ss(-.5, .6, .8 * noise(np.stack([ax * 900 - (y - by) * 700, (y - by) * 160, ax * 40], 1)) + .5 * n2); bk = ss(1.25, .55, np.abs(u)) * (ax > .0095) * (ax < .0605) * front; c = mix(c, HAIRD * 1.05, bk * (.40 + .42 * hairs)); h += .0002 * bk * hairs
    # 머리카락: 묶은 자리로 모이는 결
    hl = hairline(P); w = norm(NAPE * np.array([0, 1, 1])); e1 = np.array([1., 0, 0]); e2 = np.cross(w, e1); q = P - TIE; phi = np.arctan2(q @ e2, q @ e1); rad = np.linalg.norm(q, axis=1); strand = np.stack([np.cos(phi) * 26, np.sin(phi) * 26, rad * 9], 1) + .35 * noise(P * 38)[:, None]; f1, f2 = noise(strand * .8), noise(strand * 3.3 + 7); f3 = noise(strand * 8.0 + 3); lock = .55 * f1 + .35 * f2 + .25 * f3; edge = hl + .0050 * f2 + .0035 * f3; hk = ss(-.0012, .0050, edge) * (1 - ss(.22, .42, ear)); baby = ss(-.013, .0, hl + .006 * f3) * ss(.05, .5, f3) * .45 * (1 - ss(.10, .35, ear)); hk = np.maximum(hk, baby)
    hc = mix(np.tile(HAIRD, (len(P), 1)), HAIRL, np.clip(.30 + .30 * lock + .16 * ss(.10, .0, rad), 0, .8)); hc *= (.74 + .26 * ss(-.7, .3, f1 + .5 * f2))[:, None]; c = mix(c, hc, hk); r = r * (1 - hk) + (.42 + .12 * f2) * hk; h += hk * (.0014 * f1 + .00045 * f2 + .00016 * f3)
    r = r - .13 * gm([0, 1.60, .15], [.016, .07, .05]) * (1 - hk); return np.clip(c, 0, 1), np.clip(r, .22, .85), h


def hairtex(u, v):
    P = np.stack([u * 26, v * 1.2, u * 0], 1); f1, f2, f3 = noise(P), noise(P * [3.1, 2, 1] + 5), noise(P * [7, 3, 1] + 9); L = .5 * f1 + .4 * f2 + .3 * f3; c = mix(np.tile(HAIRD, (len(u), 1)), HAIRL, np.clip(.30 + .45 * L + .32 * v, 0, .95)); c *= (.55 + .45 * ss(-.8, .35, f1 + .6 * f2))[:, None] * (.62 + .38 * ss(0, .18, v))[:, None]
    return np.clip(c, 0, 1), np.clip(.44 + .12 * f2, .28, .7), .0010 * f1 + .0004 * f2 + .00015 * f3


def eyetex(u, v, k):
    """u는 코 반대쪽, v는 아래. k: 눈알 지름에 대한 홍채 크기"""
    x, y = u - .5 , v - .5; r = np.hypot(x, y); a = np.arctan2(y, x); R = .235; q = r / R; c = np.tile(hexa('ece4dc'), (len(u), 1)); c = mix(c, hexa('d7a091'), .35 * ss(.27, .46, np.abs(x))); c = mix(c, hexa('a89a92'), .55 * ss(-.05, -.30, y)); fib = noise(np.stack([np.cos(a) * 16, np.sin(a) * 16, q * 2], 1)); iris = mix(np.tile(hexa('3f6a58'), (len(u), 1)), hexa('c89a4e'), ss(.72, .36, q + .10 * fib) * .8) * (1 + .45 * fib)[:, None]; iris = mix(iris, hexa('12262a'), ss(.78, 1.0, q)); iris = mix(iris, hexa('030303'), ss(.44, .38, q)); iris = iris * (.60 + .75 * ss(-.7, .8, y / R))[:, None]; c = mix(c, iris, ss(1.03, .96, q)); c = mix(c, [1, 1, 1], ss(.052, .034, np.hypot(x + .070, y + .088)) * .95 + .35 * ss(.03, .018, np.hypot(x - .075, y - .075))); return np.clip(c, 0, 1), np.full(len(u), .10), u * 0


def rider(H, g, corner, OUT, CACHE, stage):
    names = g['names']; prim = np.isin(g['part'], [names.index(n) for n in ('suit', 'head', 'hand', 'foot')]) & (g['mir'] == 0); t = g['tri'][prim[g['tri'][:, 0]]]; use, inv = np.unique(t, return_inverse=True); G = {k: g[k][use] for k in ('v', 'n', 'uv', 'A', 'part')}; G['tri'] = inv.reshape(-1, 3); G['mir'] = np.isin(G['part'], [names.index('hand'), names.index('foot')]).astype(int)
    f = CACHE + '/bake.pkl'
    if stage <= 0 or not os.path.exists(f): pickle.dump((atlas.raster(G, SS, ('v', 'n', 'A', 'part')), atlas.bake_ao(G, [], OUTPX, 48, .22)), open(f, 'wb'))
    m, ao = pickle.load(open(f, 'rb')); k = m['mask']; ao = np.where(np.isfinite(ao), ao, 0); ok = minimum_filter(ao > .004, 3); ao = fill(ao, ok); ao = np.asarray(Image.fromarray(ao.astype(np.float32)).resize((SS, SS), Image.BILINEAR)); ao = gaussian_filter(ao, 1.5)
    lip = H.v[np.unique(H.f[H.groups == 'body'])]; q = g['v'][(g['part'] == names.index('head')) & (g['A'][:, 0] > .5) & (np.abs(g['v'][:, 0]) < .012)]; H.mouth = np.median(q[:, 1]); H.brow = H.J['browL'][1] + .0035; H.lipz = float(np.percentile(q[:, 2], 90)); print('귀', np.percentile(g['A'][g['A'][:, 2] > .01][:, 2], [10, 50, 90]).round(2), '입술 z', H.lipz); del lip
    C, R, Hh = np.zeros((SS, SS, 3)), np.full((SS, SS), .6), np.zeros((SS, SS)); part = np.round(m['part']).astype(int); px = 1 / np.maximum(np.linalg.norm(np.gradient(m['v'], axis=1), axis=-1), 1e-7); density = {}
    for name in ('suit', 'head', 'hand', 'foot'):
        s = k & (part == names.index(name)); P, N, A = m['v'][s].astype(float), norm(m['n'][s].astype(float)), m['A'][s].astype(float); out = suit(H, P, N, ao[s]) if name == 'suit' else skin(H, P, N, A, name, ao[s]); C[s], R[s], Hh[s] = out; density[names.index(name)] = float(np.median(px[s]))
    print('텍셀/m', {names[i]: round(v / 2) for i, v in density.items()}); mask = k.copy(); D = np.zeros((SS, SS)); 
    for i, v in density.items(): D[k & (part == i)] = v
    for name, fn in (('hair', hairtex), ('eye', lambda u, v: eyetex(u, v, 1)), ('teeth', lambda u, v: (np.tile(hexa('e9dfd0'), (len(u), 1)) * (.55 + .45 * ss(0, .25, v) * ss(.0, .2, u) * ss(1, .8, u) * (1 - .5 * line((u * 9) % 1 - .5, .03, .05)))[:, None], np.full(len(u), .25), u * 0)), ('band', lambda u, v: (np.tile(CORAL, (len(u), 1)), np.full(len(u), .5), u * 0))):
        o, a, b = [np.asarray(c) * SS for c in corner[name]]; M = np.stack([a - o, b - a], 1); lo, hi = np.floor(np.min([o, a, b, o + b - a], 0) - 6).astype(int), np.ceil(np.max([o, a, b, o + b - a], 0) + 6).astype(int); lo, hi = np.maximum(lo, 0), np.minimum(hi, SS); Y, X = np.meshgrid(np.arange(lo[1], hi[1]), np.arange(lo[0], hi[0]), indexing='ij'); u, v = np.linalg.solve(M, np.stack([X.ravel() + .5 - o[0], Y.ravel() + .5 - o[1]])); e = 5 / np.linalg.norm(M, axis=0); s = (u > -e[0]) & (u < 1 + e[0]) & (v > -e[1]) & (v < 1 + e[1]) & ~k[Y.ravel(), X.ravel()]; yy, xx = Y.ravel()[s], X.ravel()[s]; C[yy, xx], R[yy, xx], Hh[yy, xx] = fn(np.clip(u[s], 0, 1), np.clip(v[s], 0, 1)); mask[yy, xx] = True; ao[yy, xx] = 1; D[yy, xx] = np.linalg.norm(a - o) / .16
    Hh = fill(Hh, mask); dx, dy = (np.roll(Hh, -1, 1) - np.roll(Hh, 1, 1)) / 2 * D, (np.roll(Hh, -1, 0) - np.roll(Hh, 1, 0)) / 2 * D; N = np.stack([-dx, -dy, np.ones_like(dx)], -1); N[~mask] = (0, 0, 1); N[..., :2] = np.clip(N[..., :2], -1.2, 1.2); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    half = lambda a: (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4; u8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8); C = C * (.62 + .38 * ss(.05, .8, ao))[..., None]
    Image.fromarray(u8(srgb(half(fill(np.clip(C, 0, 1), mask))))).save(OUT + '/rider_color.webp', quality=88, method=6); Image.fromarray(u8(half(fill(N, mask)) * .5 + .5)).save(OUT + '/rider_normal.webp', quality=88, method=6); Image.fromarray(u8(half(fill(np.stack([ss(0, .95, ao), np.clip(R, .06, 1), ao * 0], -1), mask)))).save(OUT + '/rider_orm.webp', quality=82, method=6)


def board(B, OUT):
    """데크(위 절반): 노즈에서 해가 뜨고 물결 등고선이 흐른다. 바닥(아래 절반): 산호색 바탕에 굵은 물결"""
    from board import outline
    W, Ht = 2048, 2048; X, Y = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Ht) + .5) / Ht); x = (X - .5) / .985 * 1.85; top = Y < .5; z = np.where(top, (Y - .25) * 1.04, -(Y - .75) * 1.04); w = outline(x.ravel()).reshape(x.shape); P = np.stack([x.ravel(), z.ravel(), top.ravel() * 3.], 1); n1, n2 = fbm(P, 3, 3).reshape(x.shape), fbm(P, 60, 3).reshape(x.shape); S = lambda a, b, v: ss(a, b, v)
    c = np.tile(CREAM, (Ht, W, 1)); bot = ~top
    # 데크 그림
    sx, R = .50, np.hypot(x - .50, z); grad = np.clip((x - .30) / .42, 0, 1); sun = mix(np.tile(hexa('ffb24d'), (Ht, W, 1)), hexa('ff4b2b'), grad); c = mix(c, sun, S(.1515, .1495, R)); sw = z + .010 * np.sin(x * 34 + 1)
    for i in range(7): cx = .47 - i * .031; c = mix(c, CREAM, S(.0062 - .0006 * i + .001, .0050 - .0006 * i, np.abs(x - cx - .010 * np.sin(z * 34 + i * .7))) * S(.1515, .1495, R) * (i > 0))
    k = x - .23 + .030 * np.sin(z * 15 + .6) + .012 * np.sin(z * 37)
    for i, (col, a, b) in enumerate(((INK, .0, .085), (hexa('e4502c'), .100, .130), (INK, .145, .155), (hexa('f0a04a'), .170, .178))): q = -(k + .02 * i * np.sin(z * 9 + i)); c = mix(c, col, S(a - .001, a + .001, q) * S(b + .001, b - .001, q))
    c = mix(c, hexa('c9b48f'), line(z, .0011, .0009) * top)   # 스트링거
    tail = S(-.555, -.560, x) * 0
    rail = S(.013, .011, w - np.abs(z)) * top; c = mix(c, CORAL, rail * S(.70, .66, x)); wax = top * S(.40, .28, x) * S(-.44, -.40, x) * S(.03, .06, w - np.abs(z)); lump = S(-.1, .45, noise(P * 75).reshape(x.shape) + .4 * n1); c = mix(c, hexa('fff6e4'), wax * (.25 + .45 * lump)); rough = .24 + wax * (.32 + .22 * lump)
    # 뒷발 패드: 홈이 파인 검은 고무
    pw = np.minimum(w - .020, .150); px = (x > -.865) & (x < -.475 - .035 * np.cos(np.clip(z / .15, -1, 1) * np.pi)); pad = top * px * S(.001, -.001, np.abs(z) - pw); gap = np.minimum(np.abs(np.abs(z) - .046), 9); pad = pad * S(.0022, .0032, gap); g1, g2 = np.sin((x + z) * 420), np.sin((x - z) * 420); dia = S(-.2, .5, g1) * S(-.2, .5, g2); c = mix(c, mix(np.tile(DEEP, (Ht, W, 1)), INK * 1.5, dia), pad); arch = pad * S(.0045, .0035, np.abs(x + .60)) + pad * S(.0045, .0035, np.abs(x + .588)) * 0; c = mix(c, CORAL, arch); c = mix(c, CORAL, top * px * S(.0015, .0005, np.abs(np.abs(z) - pw + .004) - .0018)); rough = rough * (1 - pad) + .78 * pad
    # 리쉬 플러그
    pl = np.hypot(x + .885, z); c = mix(c, DEEP, S(.013, .012, pl) * top); c = mix(c, CREAM, S(.0035, .003, np.abs(pl - .008)) * top * .4)
    # 바닥
    b = np.tile(CORAL, (Ht, W, 1)); bk = z + .05 * np.sin(x * 4.2 + .8)
    for i, (col, o, th) in enumerate(((CREAM, .055, .030), (INK, .0, .014), (CREAM, -.040, .008), (hexa('ffb24d'), -.075, .016), (INK, -.115, .006))): d = bk - o + (.018 + .004 * i) * np.sin(x * (8.5 + i * .6) + i); b = mix(b, col, S(th + .0012, th - .0012, np.abs(d) * (1 + .35 * np.sin(x * 3 + i))))
    b = mix(b, INK, S(.60, .604, x + .25 * np.abs(z))); b = mix(b, CREAM, S(.004, .003, np.abs(x + .25 * np.abs(z) - .585))); c = np.where(bot[..., None], b, c); rough = np.where(bot, .20, rough)
    # 핀 색: 바닥 귀퉁이
    fin = (Y > .945) & (X < .045); fc = mix(np.tile(INK, (Ht, W, 1)), hexa('ffb24d'), S(.965, .955, Y)); c = np.where(fin[..., None], fc, c); c = np.clip(c * (1 + .03 * n1 + .02 * n2)[..., None], 0, 1)
    c = c.reshape(1024, 2, 1024, 2, 3).mean((1, 3)); rough = rough.reshape(1024, 2, 1024, 2).mean((1, 3)); im = Image.fromarray(np.clip(np.round(srgb(c) * 255), 0, 255).astype(np.uint8)); im.save(OUT + '/board_color.webp', quality=88, method=6); r8 = np.clip(np.round(rough * 255), 0, 255).astype(np.uint8); Image.fromarray(np.dstack([r8 * 0 + 255, r8, r8 * 0])).resize((512, 512), Image.LANCZOS).save(OUT + '/board_orm.webp', quality=80, method=6)
