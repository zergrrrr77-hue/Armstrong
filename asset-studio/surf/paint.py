"""텍셀의 자리(기본 자세의 m 좌표)를 보고 보드쇼츠, 피부, 머리카락, 보드를 칠한다. 모든 무늬는 여기서 수식으로 만든다."""
import os, pickle
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, minimum_filter
import atlas
from surface import fbm, fill, noise, srgb, ss
from body import CROWN, WHORL, hairline
from rig import norm
import flair

SS, OUTPX = 2048, 1024
def hexa(h): c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
RUST, MUST, COCOA, BONE = map(hexa, ('b4481f', 'd9982c', '4a2a18', 'f1dfb8'))
INK, DEEP, CORAL, EMBER, CREAM, SAND = map(hexa, ('1c2942', '0e1626', 'ff5a30', 'c93a1e', 'f6e7cf', 'e2b98a'))
SKIN, FLUSH, SHADE, LIP, HAIRD, HAIRL = map(hexa, ('c98d64', 'c4694a', '93532f', 'a8584a', '3b2413', 'd3a257'))
mix = lambda a, b, k: a + (np.asarray(b) - a) * np.asarray(k)[..., None]
line = lambda d, w, s=.0008: ss(w + s, w - s, np.abs(d))     # 가운데가 0인 띠


def seg(P, a, b):
    """선분 a-b에 대한 매개변수(0~1 밖도 그대로)와 거리"""
    d = b - a; t = (P - a) @ d / (d @ d); q = a + np.clip(t, 0, 1)[:, None] * d; return t, np.linalg.norm(P - q, axis=1)


def shorts(H, P, N, ao):
    """70년대풍 짧은 트렁크: 겨자색 코듀로이, 옆선에서 휘는 세 줄, 크림색 바이어스"""
    J = H.J; x, y, z = P.T; ax = np.abs(x); n1, n2, n3 = fbm(P, 7), fbm(P, 60, 3), fbm(P, 420, 2); c = np.tile(INK, (len(P), 1)); r = np.full(len(P), .72); h = np.zeros(len(P))
    up = (P - H.waist) @ H.wn; hy = y - H.hem; T = (y - H.hem) / (H.waist[1] - H.hem); a = np.arctan2(z - .015, ax - .115)          # 0 바깥, +90 앞
    # 겨자색 바탕, 옆선에서 앞으로 휘어 내려오는 세 줄
    c = np.tile(MUST, (len(P), 1)) * (1 + .05 * np.sin(a * 60) * ss(.2, .8, np.abs(np.sin(a))))[:, None]; sweep = a - .15 - 1.15 * (1 - T) ** 2
    for col, lo, hi in ((COCOA, -.62, .40), (BONE, -.50, -.30), (RUST, -.22, .02), (BONE, .10, .28)): c = mix(c, col, ss(lo - .012, lo + .012, sweep) * ss(hi + .012, hi - .012, sweep) * (ax > .05))
    # 밑단, 허리단, 끈
    c = mix(c, BONE, ss(.0125, .0120, hy)); band = ss(-.0395, -.0385, up); c = mix(c, COCOA, band * .95); c = mix(c, CREAM, line(up + .0395, .0011) * .8); r = r - .10 * band
    fly = (z > .05) & (ax < .05); lace = np.minimum(np.abs(np.abs(x) - .0085 - .10 * np.maximum(0, -up - .020)), 9) ; lk = ss(.0024, .0016, lace) * (up < -.012) * (up > -.085) * fly * (ax < .024); c = mix(c, CREAM, lk); h += .0016 * lk; knot = ss(.0075, .0060, np.hypot(x, (up + .018) * 1.2)) * fly; c = mix(c, CREAM * .92, knot); h += .0022 * knot
    # 솔기와 박음질
    seam = np.stack([np.where(np.abs(a + .02) < 1, (a + .02) * .10, 9), hy - .0165, up + .0395, np.where(ax < .03, x, 9), np.where(z < 0, (up + .115) + .10 * ax, 9)]); d = np.min(np.abs(seam), 0); h -= .0007 * ss(.0014, .0002, d); st = ss(.0030, .0020, np.abs(d - .0034)) * ss(.2, .5, np.sin((x + y * 1.3 + z) * 900)); c = mix(c, c * .5 + .25, st * .35); c *= (1 - .35 * ss(.0014, .0003, d))[:, None]
    # 주름: 사타구니에서 부채꼴로 퍼지고, 밑단 쪽은 세로로 흐른다
    q = np.stack([ax - .03, y - (H.waist[1] - .16), z - .06], 1); rr = np.linalg.norm(q, axis=1); ang = np.arctan2(q[:, 1], q[:, 0]); h += .0030 * ss(.19, .02, rr) * ss(-.3, .9, np.sin(ang * 9 + 2.5 * noise(P * 16))) * (z > -.01); h += .0024 * ss(.75, .1, T) * ss(-.2, .9, np.sin(a * 8 + y * 14 + 2.2 * noise(P * 14))); h += .0018 * (z < 0) * ss(.55, .3, np.abs(T - .45)) * ss(-.1, .9, np.sin((y + .5 * ax) * 130 + 3 * noise(P * 18)))
    h += .00005 * n3 + .00012 * np.sin((x + z) * 2600) * np.sin(y * 2600); c = c * (1 + .06 * n1 + .05 * n2)[:, None]; r = r - .16 * ss(.0, .6, fbm(P * [1, .4, 1], 14, 3, s=4)); return np.clip(c, 0, 1), np.clip(r, .35, .9), h


def muscles(H, P, N):
    """마른 근육의 골과 볼록함(높이, m)과 그늘. 관절 자리를 기준으로 잡는다. P는 왼쪽 절반"""
    J = H.J; x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; fr, bk = ss(.05, .45, N[:, 2]), ss(.05, .45, -N[:, 2]); h, dark = np.zeros(len(P)), np.zeros(len(P)); torso = x < J['deltL'][0] - .01
    cy, hy = J['clavL'][1], H.waist[1]; nip = cy - .118; low = nip - .052; nav = hy + .052; G = lambda d, w: np.exp(-(d / w) ** 2)
    def groove(d, w, amp, m, k=.5): nonlocal h, dark; g = G(d, w) * m; h = h - amp * g; dark = dark + k * g
    F = fr * torso
    # 가슴: 아래 선은 옆으로 갈수록 겨드랑이로 올라간다
    pec = low + .012 * G(x, .02) + 2.6 * np.maximum(0, x - .075) ** 2 * 3; groove(y - pec, .0065, .0022, F * ss(.004, .02, x) * ss(.155, .12, x), .55); groove(x, .0075, .0016, F * (y > low - .01) * (y < cy - .01), .35)
    h += .0022 * F * G(x - .075, .05) * G(y - nip, .045)
    # 배: 가운데 골, 바깥 골, 마디 셋
    ab = F * (y < low) * ss(hy - .06, hy, y); groove(x, .0045, .0020, ab * ss(nav - .06, nav, y), .40); out = .058 + .012 * np.sin((y - hy) * 9); groove(x - out, .008, .0018, ab, .34)
    step = (low - .012 - nav) / 3
    for i in range(3): groove(y - (nav + .010 + step * i) - .10 * np.maximum(0, x - .01) * (.4 + .3 * i), .0050, .0017, ab * (x < out) * ss(0, .010, x), .30)
    for i in range(4): h += .0017 * ab * G(x - out * .5, .020) * G(y - (nav + .010 + step * (i - .5)), step * .33)
    # 옆구리의 톱니와 골반 위 사선
    for i in range(4): c = np.array([.122 - .004 * i, low - .012 - .030 * i]); u = (x - c[0]) * .62 + (y - c[1]) * .78; w = -(x - c[0]) * .78 + (y - c[1]) * .62; groove(u, .0050, .0016, ss(-.2, .2, N[:, 2] + .15) * G(w, .024) * torso * (y > hy + .06), .28)
    groove((y - hy + .012) - 1.05 * (x - .085), .0085, .0026, F * (x > .045) * (x < .15) * (y < hy + .075), .45); navel = np.hypot(x / .8, (y - nav) / 1.25); groove(navel, .0048, .0040, F, .95)
    # 쇄골과 목 아래
    cl = cy + .012 + .10 * x; cg = F * ss(.022, .055, x) * ss(.160, .125, x); groove(y - cl + .016, .009, .0014, cg, .20); h += .0016 * G(y - cl, .008) * cg; groove(np.hypot(x, y - cy - .006), .012, .0016, F, .16)
    # 등: 척추 골, 날갯죽지, 허리 기둥
    B = bk * torso; groove(x, .0085, .0030, B * (y < cy + .02), .42); sc = np.hypot((x - .092) / .82, (y - (cy - .088)) / 1.25); groove(sc - .058, .014, .0013, B * ss(.135, .09, x) * ss(cy - .055, cy - .10, y), .16); h += .0020 * B * G(x - .034, .018) * (y < cy - .12); groove((x - .066) - .22 * (y - hy - .05), .010, .0014, B * (y < cy - .15), .22); groove(y - (cy - .205) - .55 * x, .010, .0012, B * (x > .03) * (x < .13), .18)
    # 팔: 어깨세모근의 끝, 이두와 삼두의 사이
    Q = np.stack([x, y, z], 1); t, d = seg(Q, J['upperL'], J['foreL']); ax = norm(J['foreL'] - J['upperL']); f = norm(np.array([0, 0, 1]) - ax * ax[2]); o = np.cross(ax, f); q = Q - J['upperL']; ang = np.arctan2(q @ o, q @ f); arm = ((t > -.05) & (t < 1.02) & (d < .09) & (x > J['deltL'][0] - .03)).astype(float)
    groove((t - .47 + .16 * np.cos(ang - .3)) * .25, .0075, .0018, arm * ss(.12, .28, t) * (.35 + .65 * ss(-.6, .5, np.cos(ang))), .20)
    for g0 in (1.35, -1.45): groove((np.angle(np.exp(1j * (ang - g0)))) * .042, .0060, .0015, arm * ss(.38, .52, t) * ss(1, .85, t), .26)
    t2, d2 = seg(Q, J['foreL'], J['handL']); ar2 = (t2 > .05) & (t2 < .9) & (d2 < .06) & (x > J['foreL'][0] - .03); q = Q - J['foreL']; a2 = norm(J['handL'] - J['foreL']); f2 = norm(np.array([0, 0, 1]) - a2 * a2[2]); o2 = np.cross(a2, f2); an2 = np.arctan2(q @ o2, q @ f2)
    for g0 in (.9, 2.3, -1.6): groove(np.angle(np.exp(1j * (an2 - g0 - .5 * t2))) * .032, .0042, .0009, ar2 * ss(.9, .5, t2), .16)
    vein = np.angle(np.exp(1j * (an2 - .2 - .55 * np.sin(t2 * 7) * .6))) * .030; h += .0007 * G(vein, .0017) * ar2 * ss(.85, .6, t2)
    # 다리: 무릎뼈, 허벅지 바깥 골, 정강이, 종아리 갈래
    K = J['kneeL']; leg = (y < H.hem + .1) & (y > .1); kc = np.hypot((x - K[0]) / .9, (y - K[1] - .012) / 1.12); groove(kc - .029, .011, .0011, leg * fr * ss(.02, -.02, y - K[1] - .012), .12); h += .0022 * leg * fr * G(kc, .020); groove(np.hypot((x - K[0] + .040) , (y - K[1] - .060) / 2.4), .010, .0016, leg * fr, .20); groove(np.hypot((x - K[0] - .036), (y - K[1] - .075) / 2.4), .010, .0016, leg * fr, .20)
    cx = K[0] + (J['footL'][0] - K[0]) * (K[1] - y) / (K[1] - J['footL'][1]); calf = leg * (y < K[1] - .03); h += .0015 * calf * fr * G(x - cx + .008, .006); groove(x - cx, .007, .0018, calf * bk * ss(K[1] - .20, K[1] - .14, y), .26); groove(y - (K[1] - .185) - .5 * np.abs(x - cx), .009, .0015, calf * bk, .22); ham = leg * bk * (y > K[1] - .02); groove(np.abs(x - cx) - .030, .006, .0018, ham * (y < K[1] + .09), .20)
    ach = leg * bk * (y < .20); groove(np.abs(x - cx) - .013, .006, .0016, ach, .18)
    return h, np.clip(dark, 0, 1), nip


def skin(H, P, N, A, part, ao):
    P0 = P; Pm = P * [1, 1, 1]; Pm[:, 0] = np.abs(Pm[:, 0]); n1, n2, n3 = fbm(Pm, 14), fbm(Pm, 90, 3), fbm(Pm, 420, 2); P = H.canon(P) if part == 'head' else P; x, y, z = P.T; ax = np.abs(x); c = np.tile(SKIN, (len(P), 1)); r = np.full(len(P), .50); h = .00006 * n3 + .00010 * n2; J = H.J; g = lambda p, s: np.exp(-(((P * [np.where(x > 0, 1, 1)[0], 1, 1] - p) / s) ** 2).sum(1)); m = np.stack([ax, y, z], 1); gm = lambda p, s: np.exp(-(((m - p) / s) ** 2).sum(1))
    c = c * (1 + .06 * n1 + .05 * n2)[:, None]; c = mix(c, SHADE, ss(.75, .25, ao) * .55)
    if part == 'skin':
        mh, dark, nip = muscles(H, P, N); h += mh; c = mix(c, SHADE * .82, dark * .62); J = H.J
        sunny = ss(.0, .9, N[:, 1] * .8 + .25); c = mix(c, hexa('b8764c'), .30 * sunny * (y > 1.2)); c = mix(c, FLUSH, .16 * gm([J['deltL'][0], J['deltL'][1] + .02, 0], [.06, .05, .08])); c = mix(c, hexa('ddb08c'), .40 * ss(.03, .0, np.abs((P - H.waist) @ H.wn + .015) - .012) * (ax < .25) * (y > .8))
        q = np.hypot(ax - .098, y - nip) + .4 * np.maximum(0, .05 - N[:, 2]) ; ar = ss(.0125, .0100, q + .0012 * n2) * (N[:, 2] > .2); c = mix(c, hexa('8a4a35'), .72 * ar); h += .0012 * np.exp(-(q / .0036) ** 2) + .0003 * ar
        c = mix(c, HAIRD, .20 * ss(.35, .75, noise(np.stack([ax * 900, y * 130, z * 600], 1))) * (((y < H.hem) & (y > .13)) | ((np.abs(ax) > J['foreL'][0]) & (y > .8))))
        kn = np.exp(-(np.linalg.norm(P - J['foreL'] - [0, 0, -.03], axis=1) / .03) ** 2) + np.exp(-(np.linalg.norm(P - J['kneeL'] - [0, .01, .05], axis=1) / .035) ** 2); c = mix(c, FLUSH, .22 * kn); r = r - .12 * ss(-.1, .5, fbm(Pm, 12, 3, s=3)) - .04 * mh * 400; return np.clip(c, 0, 1), np.clip(r, .26, .8), h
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
    e = H.canon(J['eyeL']); lips, lids, ear, inner = A.T
    # 볕에 그을린 볼과 코, 주근깨
    c = mix(c, FLUSH, .42 * gm([.046, 1.566, .118], [.026, .018, .04]) + .36 * gm([0, 1.560, .160], [.013, .020, .03]) + .22 * ear + .16 * gm([0, 1.482, .13], [.022, .012, .05])); c = mix(c, hexa('dba583'), .35 * gm([0, 1.645, .14], [.05, .022, .06])); c = mix(c, hexa('5d3d2c'), .34 * ss(.15, .75, noise(P0 * 1100) * .5 + .62) * np.maximum(gm([.0, 1.478, .125], [.060, .030, .07]), np.maximum(gm([.060, 1.515, .06], [.022, .045, .05]), gm([0, 1.5335, .150], [.030, .0075, .04])))); fr = ss(.52, .72, noise(P * 430)) * (gm([.034, 1.570, .14], [.026, .013, .05]) + .9 * gm([0, 1.572, .165], [.013, .012, .05])); c = mix(c, SHADE, fr * .28)
    # 눈가: 깊이와 속눈썹 선
    d = np.hypot((ax - e[0]) / 1.35, (y - e[1] + .001) ) ; front = z > e[2] - .01; c = mix(c, SHADE, .52 * ss(.021, .009, d) * front * ss(-.012, .004, y - e[1])); c = mix(c, FLUSH, .22 * ss(.018, .008, d) * front * (y < e[1])); lash = lids * 0 + front * ss(.0105, .0085, d); H.debug = lash
    # 입술
    q = np.clip(ax / .0245, 0, 1); my = y - H.mouth - .0012 * q ** 2; up, lo = .0068 * (1 - q ** 2.2) * (1 - .16 * np.exp(-(ax / .0035) ** 2)) + .0004, .0088 * (1 - q ** 2.4) + .0003; lp = np.where(my > 0, ss(up + .0009, up - .0011, my), ss(lo + .0012, lo - .0016, -my)) * (ax < .0262) * front; c = mix(c, LIP, lp * .55); c = mix(c, LIP * .40, line(my, .0006, .0011) * (ax < .0252) * front * .75); c = mix(c, hexa('cf8a74'), .28 * lp * np.exp(-((my + .0048) / .0022) ** 2) * (1 - q)); r = r - .16 * lp; h += lp * .00008 * n3; c = mix(c, SHADE, .30 * np.exp(-((my + .0125) / .003) ** 2 - (ax / .013) ** 2) * front)
    c = mix(c, HAIRD, .62 * ss(.0085, .0045, np.abs(y - (H.lip + .0050 - .0070 * (ax / .027) ** 2))) * ss(.031, .024, ax) * front * (ax > -1))
    inner = ss(.4, .6, inner); c = mix(c, hexa('4a1512') * .7, inner); r = r + .1 * inner
    # 눈썹: 결을 따라 그린 짧은 털
    bx = np.array([.010, .018, .030, .041, .053, .060]); bys = H.brow + np.array([-.0015, .0008, .0040, .0060, .0030, -.0010]); bw = np.array([.0034, .0048, .0046, .0040, .0027, .0010]); by = np.interp(ax, bx, bys); wd = np.interp(ax, bx, bw); u = (y - by) / wd; hairs = ss(-.5, .6, .8 * noise(np.stack([ax * 900 - (y - by) * 700, (y - by) * 160, ax * 40], 1)) + .5 * n2); bk = ss(1.25, .55, np.abs(u)) * (ax > .0095) * (ax < .0605) * front; c = mix(c, HAIRD * 1.05, bk * (.46 + .44 * hairs)); h += .0002 * bk * hairs
    # 머리카락: 묶은 자리로 모이는 결
    hl = hairline(P); w = WHORL; e1 = np.array([1., 0, 0]); e2 = np.cross(w, e1); q = P - CROWN; phi = np.arctan2(q @ e2, q @ e1); rad = np.linalg.norm(q, axis=1); strand = np.stack([np.cos(phi) * 26, np.sin(phi) * 26, rad * 14], 1) + .35 * noise(P * 38)[:, None]; f1, f2 = noise(strand * .8), noise(strand * 3.3 + 7); f3 = noise(strand * 8.0 + 3); lock = .55 * f1 + .35 * f2 + .25 * f3; edge = hl + .0050 * f2 + .0035 * f3; hk = ss(-.0012, .0050, edge) * (1 - ss(.22, .42, ear)); baby = ss(-.013, .0, hl + .006 * f3) * ss(.05, .5, f3) * .45 * (1 - ss(.10, .35, ear)); hk = np.maximum(hk, baby)
    hc = mix(np.tile(HAIRD, (len(P), 1)), HAIRL, np.clip(.40 + .26 * lock, 0, .8)); hc *= (.74 + .26 * ss(-.7, .3, f1 + .5 * f2))[:, None]; c = mix(c, hc, hk); r = r * (1 - hk) + (.42 + .12 * f2) * hk; h += hk * (.0014 * f1 + .00045 * f2 + .00016 * f3)
    r = r - .13 * gm([0, 1.60, .15], [.016, .07, .05]) * (1 - hk); return np.clip(c, 0, 1), np.clip(r, .22, .85), h


def hairtex(u, v):
    P = np.stack([u * 26, v * 1.2, u * 0], 1); f1, f2, f3 = noise(P), noise(P * [3.1, 2, 1] + 5), noise(P * [7, 3, 1] + 9); L = .5 * f1 + .4 * f2 + .3 * f3; c = mix(np.tile(HAIRD, (len(u), 1)), HAIRL, np.clip(.24 + .24 * L + .46 * v ** 1.4, 0, 1)); c *= (.55 + .45 * ss(-.8, .35, f1 + .6 * f2))[:, None] * (.62 + .38 * ss(0, .18, v))[:, None]
    return np.clip(c, 0, 1), np.clip(.70 + .10 * f2, .55, .85), .0005 * f1 + .0002 * f2


def lenstex(u, v): c = mix(np.tile(hexa('2a1206'), (len(u), 1)), hexa('b5601c'), ss(.25, 1.05, v) * .85); return c, np.full(len(u), .07), u * 0
def frametex(u, v): n = noise(np.stack([u * 9, v * 14, u * 0], 1)); return mix(np.tile(hexa('2b1409'), (len(u), 1)), hexa('a5601f'), ss(.1, .6, n) * .8), np.full(len(u), .22), u * 0
def scarftex(u, v):
    """벽돌색 반다나: 큰 점과 작은 점, 흰 테두리 줄"""
    c = np.tile(hexa('a8321c'), (len(u), 1)); x, y = u * 13, v * 9.5; row = np.floor(y); d = np.hypot((x + .5 * (row % 2)) % 1 - .5, y % 1 - .5); c = mix(c, BONE, ss(.25, .19, d)); d2 = np.hypot((x + .5 * (row % 2) + .5) % 1 - .5, y % 1 - .5); c = mix(c, BONE, ss(.09, .05, d2) * .9); w = (np.sin(u * 900) * np.sin(v * 700)); return c * (1 + .06 * w)[:, None], np.full(len(u), .86), .00012 * w
def beadtex(u, v):
    k = np.floor(v * 24); f = (v * 24) % 1; pal = np.array([hexa(q) for q in ('2f8f86', 'f1dfb8', 'b4481f', 'f1dfb8', 'd9982c', '4a2a18')]); return pal[k.astype(int) % 6] * (.35 + .65 * np.sin(np.pi * np.clip(f, 0, 1)))[:, None], np.full(len(u), .35), u * 0


def eyetex(u, v, k):
    """u는 코 반대쪽, v는 아래. k: 눈알 지름에 대한 홍채 크기"""
    x, y = u - .5 , v - .5; r = np.hypot(x, y); a = np.arctan2(y, x); R = .235; q = r / R; c = np.tile(hexa('ece4dc'), (len(u), 1)); c = mix(c, hexa('d7a091'), .35 * ss(.27, .46, np.abs(x))); c = mix(c, hexa('a89a92'), .55 * ss(-.05, -.30, y)); fib = noise(np.stack([np.cos(a) * 16, np.sin(a) * 16, q * 2], 1)); iris = mix(np.tile(hexa('3f6a58'), (len(u), 1)), hexa('c89a4e'), ss(.72, .36, q + .10 * fib) * .8) * (1 + .45 * fib)[:, None]; iris = mix(iris, hexa('12262a'), ss(.78, 1.0, q)); iris = mix(iris, hexa('030303'), ss(.44, .38, q)); iris = iris * (.60 + .75 * ss(-.7, .8, y / R))[:, None]; c = mix(c, iris, ss(1.03, .96, q)); c = mix(c, [1, 1, 1], ss(.052, .034, np.hypot(x + .070, y + .088)) * .95 + .35 * ss(.03, .018, np.hypot(x - .075, y - .075))); return np.clip(c, 0, 1), np.full(len(u), .10), u * 0


def rider(H, g, corner, OUT, CACHE, stage):
    names = g['names']; prim = np.isin(g['part'], [names.index(n) for n in ('skin', 'shorts', 'head', 'hand', 'foot')]) & (g['mir'] == 0); t = g['tri'][prim[g['tri'][:, 0]]]; use, inv = np.unique(t, return_inverse=True); G = {k: g[k][use] for k in ('v', 'n', 'uv', 'A', 'part')}; G['tri'] = inv.reshape(-1, 3); G['mir'] = np.isin(G['part'], [names.index('skin'), names.index('hand'), names.index('foot')]).astype(int)
    f = CACHE + '/bake.pkl'
    if stage <= 0 or not os.path.exists(f): pickle.dump((atlas.raster(G, SS, ('v', 'n', 'A', 'part')), atlas.bake_ao(G, [], OUTPX, 48, .22)), open(f, 'wb'))
    m, ao = pickle.load(open(f, 'rb')); k = m['mask']; ao = np.where(np.isfinite(ao), ao, 0); ok = minimum_filter(ao > .004, 3); ao = fill(ao, ok); ao = np.asarray(Image.fromarray(ao.astype(np.float32)).resize((SS, SS), Image.BILINEAR)); ao = gaussian_filter(ao, 1.5)
    lip = H.v[np.unique(H.f[H.groups == 'body'])]; q = g['v'][(g['part'] == names.index('head')) & (g['A'][:, 0] > .5) & (np.abs(g['v'][:, 0]) < .012)]; H.mouth = np.median(q[:, 1]); H.brow = H.canon(H.J['browL'])[1] + .0035; H.mouth = H.canon(np.array([0, H.mouth, .15]))[1];  del lip
    C, R, Hh = np.zeros((SS, SS, 3)), np.full((SS, SS), .6), np.zeros((SS, SS)); part = np.round(m['part']).astype(int); px = 1 / np.maximum(np.linalg.norm(np.gradient(m['v'], axis=1), axis=-1), 1e-7); density = {}
    for name in ('skin', 'shorts', 'head', 'hand', 'foot'):
        s = k & (part == names.index(name)); P, N, A = m['v'][s].astype(float), norm(m['n'][s].astype(float)), m['A'][s].astype(float); out = shorts(H, P, N, ao[s]) if name == 'shorts' else skin(H, P, N, A, name, ao[s]); C[s], R[s], Hh[s] = out; density[names.index(name)] = float(np.median(px[s]))
    I = np.zeros((SS, SS, 2)); s = k & (part == names.index('skin')); I[s] = np.stack(flair.tattoos(H, m['v'][s].astype(float), norm(m['n'][s].astype(float))), -1); I[s] *= .80 + .20 * ss(-.6, .3, fbm(m['v'][s].astype(float), 260, 2))[:, None]; ink = np.concatenate([(I[0::2, 0::2] + I[1::2, 0::2] + I[0::2, 1::2] + I[1::2, 1::2]) / 4, np.zeros((SS // 2, SS // 2, 1))], -1); Image.fromarray(np.round(np.clip(gaussian_filter(ink, (.45, .45, 0)), 0, 1) * 31).astype(np.uint8) * 8).save(OUT + '/rider_ink.webp', lossless=True, method=6)
    print('텍셀/m', {names[i]: round(v / 2) for i, v in density.items()}); mask = k.copy(); D = np.zeros((SS, SS)); 
    for i, v in density.items(): D[k & (part == i)] = v
    for name, fn in (('hair', hairtex), ('eye', lambda u, v: eyetex(u, v, 1)), ('teeth', lambda u, v: (np.tile(hexa('e9dfd0'), (len(u), 1)) * (.55 + .45 * ss(0, .25, v) * ss(.0, .2, u) * ss(1, .8, u) * (1 - .5 * line((u * 9) % 1 - .5, .03, .05)))[:, None], np.full(len(u), .25), u * 0)), ('band', lambda u, v: (np.tile(COCOA, (len(u), 1)), np.full(len(u), .5), u * 0)), ('lens', lenstex), ('frame', frametex), ('scarf', scarftex), ('bead', beadtex)):
        o, a, b = [np.asarray(c) * SS for c in corner[name]]; M = np.stack([a - o, b - a], 1); lo, hi = np.floor(np.min([o, a, b, o + b - a], 0) - 6).astype(int), np.ceil(np.max([o, a, b, o + b - a], 0) + 6).astype(int); lo, hi = np.maximum(lo, 0), np.minimum(hi, SS); Y, X = np.meshgrid(np.arange(lo[1], hi[1]), np.arange(lo[0], hi[0]), indexing='ij'); u, v = np.linalg.solve(M, np.stack([X.ravel() + .5 - o[0], Y.ravel() + .5 - o[1]])); e = 5 / np.linalg.norm(M, axis=0); s = (u > -e[0]) & (u < 1 + e[0]) & (v > -e[1]) & (v < 1 + e[1]) & ~k[Y.ravel(), X.ravel()]; yy, xx = Y.ravel()[s], X.ravel()[s]; C[yy, xx], R[yy, xx], Hh[yy, xx] = fn(np.clip(u[s], 0, 1), np.clip(v[s], 0, 1)); mask[yy, xx] = True; ao[yy, xx] = 1; D[yy, xx] = np.linalg.norm(a - o) / .16
    Hh = fill(Hh, mask); dx, dy = (np.roll(Hh, -1, 1) - np.roll(Hh, 1, 1)) / 2 * D, (np.roll(Hh, -1, 0) - np.roll(Hh, 1, 0)) / 2 * D; N = np.stack([-dx, -dy, np.ones_like(dx)], -1); N[~mask] = (0, 0, 1); N[..., :2] = np.clip(N[..., :2], -1.2, 1.2); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    half = lambda a: (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4; u8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8); C = C * (.62 + .38 * ss(.05, .8, ao))[..., None]
    Image.fromarray(u8(srgb(half(fill(np.clip(C, 0, 1), mask))))).save(OUT + '/rider_color.webp', quality=88, method=6); Image.fromarray(u8(half(fill(N, mask)) * .5 + .5)).save(OUT + '/rider_normal.webp', quality=88, method=6); Image.fromarray(u8(half(fill(np.stack([ss(0, .95, ao), np.clip(R, .06, 1), ao * 0], -1), mask)))).save(OUT + '/rider_orm.webp', quality=82, method=6)


def board(B, OUT):
    """데크: 바랜 크림색에 갈색 핀라인과 비대칭으로 휘는 띠. 바닥: 호박색 레진이 섞여 흐른 소용돌이"""
    from board import outline
    W = Ht = 2048; X, Y = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Ht) + .5) / Ht); x = (X - .5) / .985 * 1.85; top = Y < .5; z = np.where(top, (Y - .25) * 1.04, -(Y - .75) * 1.04); w = outline(x.ravel()).reshape(x.shape); P = np.stack([x.ravel(), z.ravel(), top.ravel() * 3.], 1); n1, n2 = fbm(P, 3, 3).reshape(x.shape), fbm(P, 60, 3).reshape(x.shape); full = lambda h: np.tile(h, (Ht, W, 1)); edge = w - np.abs(z)
    c = mix(full(hexa('e6bd72')), hexa('cf9440'), ss(-.2, .8, n1) * .45)
    # 노즈에서 한쪽 레일로 빠져나가는 띠
    d = z + .23 - .62 * np.clip((x + .30) / 1.1, 0, 1.2) ** 1.7
    for col, a, b in ((COCOA, -.012, .150), (RUST, .0, .058), (MUST, .066, .100), (hexa('2f7f78'), .108, .138)): c = mix(c, col, ss(a - .0012, a + .0012, d) * ss(b + .0012, b - .0012, d) * ss(-.42, -.40, x + .3 * z))
    c = mix(c, hexa('7a4a24'), line(z, .0022, .0009) * .9); lap = ss(.034, .032, edge); c = mix(c, hexa('a4501a'), lap * .92); c = mix(c, COCOA, line(edge - .037, .0018)); ding = ss(.55, .75, noise(P * 9).reshape(x.shape)) * .10; c = mix(c, hexa('b98a4a'), ding)
    wax = ss(.42, .28, x) * ss(-.84, -.78, x) * ss(.04, .07, edge); lump = ss(-.1, .45, noise(P * 75).reshape(x.shape) + .4 * n1); c = mix(c, hexa('fff3d8'), wax * (.12 + .26 * lump)); rough = .20 + wax * (.36 + .22 * lump)
    pl = np.hypot(x + .865, z); c = mix(c, COCOA, ss(.013, .012, pl)); c = mix(c, BONE, ss(.0035, .003, np.abs(pl - .008)) * .4)
    # 바닥: 레진 소용돌이
    wx, wz = fbm(P * [1, 1, 0] + 3, 2.2, 3).reshape(x.shape), fbm(P * [1, 1, 0] + 11, 2.2, 3).reshape(x.shape); q = np.sin((z + .16 * wx) * 21 + (x + .25 * wz) * 5 + 3.4 * wz); b = mix(full(hexa('c4661c')), hexa('7d3110'), ss(-.1, -.8, q)); b = mix(b, hexa('e9b25a'), ss(.35, .9, q)); b = mix(b, BONE, ss(.93, .985, q)); b = mix(b, COCOA, line(edge - .030, .0016)); c = np.where(top[..., None], c, b); rough = np.where(top, rough, .13)
    fin = (Y > .945) & (X < .045); c = np.where(fin[..., None], mix(full(hexa('8c3a12')), hexa('e0a040'), ss(.955, .985, Y)), c); c = np.clip(c * (1 + .03 * n1 + .02 * n2)[..., None], 0, 1)
    c = c.reshape(1024, 2, 1024, 2, 3).mean((1, 3)); rough = rough.reshape(1024, 2, 1024, 2).mean((1, 3)); Image.fromarray(np.clip(np.round(srgb(c) * 255), 0, 255).astype(np.uint8)).save(OUT + '/board_color.webp', quality=88, method=6); r8 = np.clip(np.round(rough * 255), 0, 255).astype(np.uint8); Image.fromarray(np.dstack([r8 * 0 + 255, r8, r8 * 0])).resize((512, 512), Image.LANCZOS).save(OUT + '/board_orm.webp', quality=80, method=6)
