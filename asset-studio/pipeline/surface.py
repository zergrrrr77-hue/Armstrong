"""텍셀별 위치, 법선, 가장자리 거리로 재질을 칠한다. 색은 선형값으로 다루고 마지막에 sRGB로 바꾼다."""
import os
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt
from scipy.spatial import cKDTree
from PIL import Image

TEX = os.environ.get('PH_TEX', os.path.expanduser('~/.cache/ashen-characters/tex'))
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
_lat = np.random.default_rng(7).random((64, 64, 64)).astype(np.float32) * 2 - 1
lerp = lambda a, b, k: a + (b - a) * (k[..., None] if np.ndim(a) > np.ndim(k) or np.ndim(b) > np.ndim(k) and np.ndim(k) else k)


def noise(p): return map_coordinates(_lat, (p.T % 64), order=1, mode='grid-wrap', prefilter=False)


def fbm(p, f, o=4, g=.5, s=0.0):
    r, a, t = 0, 1.0, 0
    for i in range(o): r = r + a * noise(p * f + s + i * 11.3); t += a; a *= g; f *= 2.03
    return r / t * 1.6


def photo(name, uv, tile, high=None):
    """폴리헤이븐 사진의 밝기를 평균 0으로 맞춰 결을 가져온다."""
    a = np.asarray(Image.open(f'{TEX}/{name}.jpg').convert('L'), np.float32) / 255; a = a - gaussian_filter(a, high, mode='wrap') if high else a - a.mean(); a /= max(a.std(), 1e-3)
    return map_coordinates(a, [(uv[:, 1] / tile * a.shape[0]) % a.shape[0], (uv[:, 0] / tile * a.shape[1]) % a.shape[1]], order=1, mode='grid-wrap')


def cracks(P, cell, seed=3, warp=.35):
    """3차원 보로노이 경계까지의 거리(셀 크기 비율)"""
    rng = np.random.default_rng(seed); lo, hi = P.min(0) - cell, P.max(0) + cell; n = np.maximum(1, np.ceil((hi - lo) / cell)).astype(int); G = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1).reshape(-1, 3)
    pts = lo + (G + rng.random(G.shape)) * cell; q = P + cell * warp * np.stack([noise(P / cell * 1.7 + s) for s in (0, 17, 31)], 1); d, i = cKDTree(pts).query(q, k=2, workers=4)
    a, b = pts[i[:, 0]], pts[i[:, 1]]; return np.abs(((q - (a + b) / 2) * (b - a) / np.maximum(np.linalg.norm(b - a, axis=1, keepdims=True), 1e-9)).sum(1)) / cell


class M:
    """한 재질이 차지한 텍셀 묶음"""
    def __init__(s, P, N, uv, e, ao, cv, px): s.P, s.N, s.uv, s.e, s.ao, s.cv, s.px = P, N, uv, e, ao, cv, px; s.n = len(P); s.h = np.zeros(s.n, np.float32); s.glow = np.zeros(s.n, np.float32)

    def base(s, col, rough, metal): s.c = np.tile(np.float32(col), (s.n, 1)); s.r = np.full(s.n, rough, np.float32); s.m = np.full(s.n, metal, np.float32); return s
    def over(s, k, col=None, rough=None, metal=None, h=None):
        k = np.clip(k, 0, 1).astype(np.float32)
        if col is not None: s.c = s.c * (1 - k[:, None]) + np.float32(col) * k[:, None]
        if rough is not None: s.r = s.r * (1 - k) + rough * k
        if metal is not None: s.m = s.m * (1 - k) + metal * k
        if h is not None: s.h += h * k
        return s


def scratches(s, amt=1.0, seed=0.):
    """길고 가는 흠집. 여러 방향으로 늘인 잡음의 능선"""
    r = np.zeros(s.n, np.float32)
    for i, a in enumerate((.3, 1.1, 2.0, 2.7)):
        d = np.stack([s.uv[:, 0] * np.cos(a) + s.uv[:, 1] * np.sin(a), -s.uv[:, 0] * np.sin(a) + s.uv[:, 1] * np.cos(a)], 1); q = np.stack([d[:, 0] * 14, d[:, 1] * 420, np.full(s.n, seed + i * 9.7)], 1)
        r = np.maximum(r, ss(.80, .97, np.abs(noise(q))) * ss(.0, .5, noise(np.stack([d[:, 0] * 11, d[:, 1] * 9, np.full(s.n, seed + i * 3.1 + 40)], 1))))
    return r * amt


def steel(s, o):
    n1, n2 = fbm(s.P, 9), fbm(s.P, 46, 4); s.base((.235, .232, .23), .40, 1); s.c *= (1 + .10 * n1 + .06 * n2)[:, None]; s.r += .07 * n1 + .05 * n2; s.h += .0006 * fbm(s.P, 22, 2) + .00008 * n2
    k = scratches(s); s.over(k * .6, (.40, .395, .385), .27, h=-.00006)
    pit = ss(.35, .75, fbm(s.P, 85, 3, s=5)) * ss(-.2, .5, n1); s.over(pit * .85, (.075, .055, .042), .7, .4, -.00012)
    rust = ss(.35, -.05, s.ao - .45 + .30 * n1 + .16 * n2) ; s.over(rust * .8, (.085, .047, .028), .85, .15, .00003)
    s.over(ss(.55, .1, s.ao) * .6, (.03, .026, .022), .8, .3)
    w = ss(.0045, .0, s.e) * ss(-.6, .3, n2) + ss(30, 90, s.cv); s.over(w * .7, (.50, .49, .47), .24, 1); ash(s, .35, n1, n2); s.c *= o.get('grime', 1); s.over(ss(-.1, .6, n1 + .5 * n2) * .45, (.055, .046, .038), .68, .6); return s


def black(s, o):
    n1, n2, n3 = fbm(s.P, 7), fbm(s.P, 40, 4), fbm(s.P, 130, 3, s=9); s.base((.058, .056, .058), .44, 1); s.c *= (1 + .28 * n1 + .16 * n2)[:, None]; s.r += .09 * n1 + .07 * n2; s.h += .0010 * fbm(s.P, 17, 3) + .00016 * n2
    # 불에 그을린 푸른빛과 갈색 얼룩
    s.over(ss(.05, .6, fbm(s.P, 5, 3, s=21)) * .55, (.040, .050, .072), .38); s.over(ss(.10, .7, fbm(s.P, 6, 3, s=33)) * .50, (.075, .045, .030), .60)
    # 가장자리 새김: 두 줄과 그 사이 빗금
    j = .0004 * n2; band = lambda a, w: ss(w, w * .35, np.abs(s.e + j - a)); g = np.maximum(band(.0105, .0011), band(.0205, .0009)); inn = ss(.0112, .0122, s.e) * ss(.0202, .0192, s.e); hat = ss(.25, .75, np.abs(np.sin((s.uv[:, 0] + s.uv[:, 1]) * 520 + 5 * np.sin((s.uv[:, 0] - s.uv[:, 1]) * 190)))) * inn
    s.over(inn * .45, (.115, .098, .072), .45); s.over(hat * .55, (.045, .04, .038), .7, h=-.00022); s.over(g * .85, (.035, .03, .028), .75, h=-.00050)
    k = scratches(s, 1.0, 3); s.over(k * .55, (.26, .25, .245), .32, h=-.00008)
    w = ss(.0040, .0010, s.e + .0022 * n2) * ss(-.75, .15, n3 + n1 * .5) + ss(25, 80, s.cv) * ss(-.6, .3, n2); s.over(w * .80, (.33, .315, .30), .31, 1)
    chip = ss(.42, .62, fbm(s.P, 60, 3, s=51)) * ss(.06, .0, s.e); s.over(chip * .7, (.24, .225, .215), .36, h=-.00010)
    s.over(ss(.50, .16, s.ao + .16 * n2) * .75, (.050, .034, .024), .85, .25)
    ash(s, .62, n1, n2); burn(s, o, n1); return s


def ash(s, amt, n1, n2):
    """위를 향한 면에 내려앉은 재. 줄무늬로 흘러내린다"""
    up = ss(.12, .90, s.N[:, 1] + .30 * n1 + .12 * n2); run = fbm(np.stack([s.P[:, 0] * 60, s.P[:, 1] * 7, s.P[:, 2] * 60], 1), 1, 3)
    s.over(np.clip(up * .60 + ss(.25, .8, run) * .20 * ss(-.4, .3, s.N[:, 1]), 0, .78) * amt * ss(.1, .5, s.ao), (.185, .178, .172), .93, .0, .00006)


def burn(s, o, n1):
    """2단계에서 빛나는 균열. 새까맣게 갈라진 틈은 1단계에도 보인다"""
    if not o.get('cracks'): return
    a = cracks(s.P, .115, warp=.6); b = cracks(s.P, .040, 8, warp=.6); zone = ss(.22, .78, fbm(s.P, 4.2, 3, s=77) + o.get('bias', 0) + .16 * ss(.8, 1.25, s.P[:, 1]) - .30 * ss(1.55, 1.68, s.P[:, 1])); wd = np.clip(.012 + .022 * n1 + .030 * zone ** 3, .005, .055)
    c = np.maximum(ss(wd * 1.0, wd * .15, a) * zone, .38 * ss(.06, .01, b) * ss(.6, 1., zone + .15 * n1) * ss(.26, .05, a)); s.over(c * .9, (.018, .014, .012), .9, .1, -.0007); s.over(ss(.16, .02, a) * zone * .45, (.045, .035, .032), .72); s.glow = np.maximum(s.glow, c * (.45 + .55 * zone) + .07 * ss(.10, .0, a) * zone ** 2)


def darkblade(s, o):
    n1, n2 = fbm(s.P, 8), fbm(s.P, 50, 4); s.base((.075, .071, .069), .40, 1); s.c *= (1 + .3 * n1 + .2 * n2)[:, None]; s.r += .08 * n2; s.h += .0007 * fbm(s.P, 24, 3) + .00015 * n2
    x = np.abs(s.P[:, 0] - 1.6); k = scratches(s, 1, 8); s.over(k * .6, (.33, .31, .30), .3, h=-.00008); s.over(ss(.024, .033, x + .003 * n2) , (.46, .44, .41), .27, 1); s.over(ss(.2, .8, fbm(s.P, 14, 3, s=4)) * .5, (.13, .075, .045), .7, .5)
    a = cracks(s.P * [1, .55, 1], .030, 5); z = ss(.030, .012, x + .006 * n1) * ss(.1, .5, 1.45 + .35 * n1 - (s.P[:, 1] - 1) * .75); c = ss(.075, .015, a) * z; s.over(c * .9, (.015, .012, .01), .9, .1, -.0006); s.glow = c + .12 * ss(.25, 0, a) * z; return s


def blade(s, o):
    n1, n2 = fbm(s.P, 10), fbm(s.P, 70, 3); s.base((.50, .50, .495), .26, 1); x = np.abs(s.P[:, 0] - 1.6); s.r += .05 * n1 + .04 * n2; s.c *= (1 + .08 * n1)[:, None]; k = scratches(s, 1, 2); s.over(k * .5, (.62, .61, .6), .2, h=-.00004)
    s.over(ss(.0055, .003, x) * .5, (.20, .185, .17), .5); s.over(ss(.35, .8, fbm(s.P, 30, 4, s=8)) * .45, (.16, .11, .08), .6, .7); s.over(ss(.013, .018, x) * .6, (.66, .65, .64), .17); return s


def iron(s, o):
    n1, n2 = fbm(s.P, 14), fbm(s.P, 90, 3); s.base((.13, .12, .112), .55, 1); s.c *= (1 + .25 * n1 + .2 * n2)[:, None]; s.h += .00035 * n2; s.over(ss(.1, .7, n1 + .4 * n2) * .5, (.10, .055, .032), .8, .3); s.over(ss(20, 70, s.cv) * .7, (.38, .36, .34), .33); s.over(ss(.5, .15, s.ao) * .7, (.02, .017, .015), .85, .2); return s


def trim(s, o):
    n1, n2 = fbm(s.P, 20), fbm(s.P, 90, 3); s.base((.36, .27, .155), .42, 1); s.c *= (1 + .25 * n1 + .15 * n2)[:, None]; s.over(ss(.6, .2, s.ao + .2 * n1) * .8, (.045, .035, .025), .8, .3); s.over(ss(20, 80, s.cv) * .5, (.58, .47, .30), .28); return s


def leather(s, o, col=(.046, .029, .020), stitch=True):
    n1, n2 = fbm(s.P, 11), fbm(s.P, 60, 4); d, h = photo('brown_leather_diffuse', s.uv, .34, 60), photo('brown_leather_displacement', s.uv, .34, 40); s.base(col, .56, 0); s.c *= np.clip(1 + .22 * d + .30 * n1 + .10 * n2, .3, 2.2)[:, None]; s.r += .05 * h + .08 * n1; s.h += .00022 * h + .0004 * fbm(s.P, 26, 3)
    s.over(ss(.004, .0, s.e + .001 * n2) * .7 + ss(25, 90, s.cv) * .6, np.float32(col) * 2.6, .66); s.over(ss(.6, .2, s.ao) * .65, np.float32(col) * .22, .8)
    if stitch: t = ss(.0011, .0005, np.abs(s.e - .0052)); u = (s.uv.sum(1) * 125) % 1; s.over(t * ss(.12, .22, u) * ss(.88, .78, u), (.13, .10, .07), .8, h=.0005); s.over(t * (1 - ss(.12, .22, u) * ss(.88, .78, u)), np.float32(col) * .25, .8, h=-.0004)
    dust(s, n1); return s


def strap(s, o): return leather(s, o, (.034, .021, .015))


def dust(s, n1): s.over(ss(.55, .0, s.P[:, 1] + .12 * n1) * .42 * (s.P[:, 0] < 1.2), (.095, .083, .070), .92)


def weave(s, col, tile=.10, tex='rough_linen', rough=.9, amp=.00035, var=.18):
    n1, n2 = fbm(s.P, 8), fbm(s.P, 40, 4); d, h = photo(tex + '_diffuse', s.uv, tile, 40), photo(tex + '_displacement', s.uv, tile, 24); s.base(col, rough, 0); s.c *= np.clip(1 + var * d + .28 * n1 + .12 * n2, .25, 2.2)[:, None]; s.h += amp * h + .0008 * fbm(s.P, 20, 3)
    s.over(ss(15, 60, s.cv) * .35, np.float32(col) * 1.9); s.over(ss(.65, .2, s.ao) * .6, np.float32(col) * .25); return s, n1, n2


def cloth(s, o): s, a, b = weave(s, (.034, .035, .040), .16); dust(s, a); return s
def linen(s, o): s, a, b = weave(s, (.098, .086, .072), .14, var=.22); s.over(ss(.0, .8, a) * .4, (.050, .041, .033)); s.r += .02; return s
def scarf(s, o): s, a, b = weave(s, (.105, .020, .014), .12); return s
def wrap(s, o): return weave(s, (.022, .021, .022), .10)[0]
def hood(s, o): s, a, b = weave(s, o.get('cape', (.036, .044, .052)), .16, 'poly_wool_herringbone', amp=.0003); ash(s, .30, a, b); s.over(ss(.0045, 0, s.e) * .5, (.12, .115, .11)); return s
def lining(s, o): return weave(s, (.012, .012, .013), .12)[0]
def quilt(s, o):
    s, a, b = weave(s, (.040, .034, .030), .12); th = np.arctan2(s.P[:, 0], s.P[:, 2]); q = np.abs(np.sin(th * 9 + np.pi / 2 * 0)); g = ss(.16, .04, np.abs(np.cos(th * 9))); s.over(g * .7, (.018, .014, .012), h=-.0011); y = np.abs(((s.P[:, 1] * 16) % 1) - .5); s.over(ss(.05, .015, y) * .5, (.02, .016, .013), h=-.0007); return s
def void(s, o): return s.base((.004, .004, .004), 1, 0)
def ember(s, o): s.base((.01, .006, .004), .9, 0); s.glow[:] = 1; return s
def coal(s, o): n = fbm(s.P, 70, 3); s.base((.03, .02, .016), .9, 0); s.h += .002 * n; s.glow = ss(-.3, .5, n) * .9; return s


def mail(s, o):
    n1 = fbm(s.P, 12); p = .0125; u, v = s.uv[:, 0] / p, s.uv[:, 1] / (p * .62); row = np.floor(v); h = np.zeros(s.n, np.float32)
    for dr in (-1, 0, 1):
        r = row + dr; cx = np.floor(u - .5 * (r % 2)) + .5 + .5 * (r % 2); dx, dy = (u - cx), (v - r - .5) * .62; d = np.hypot(dx, dy); h = np.maximum(h, ss(.16, .02, np.abs(d - .40)) * (.75 + .25 * np.sign(dx) * np.where(r % 2 == 0, 1, -1)))
    s.base((.012, .011, .011), .8, .3); s.over(h, (.20, .19, .18), .40, 1, .0016); s.c *= (1 + .3 * n1)[:, None]; s.over(ss(.55, .15, s.ao) * .6, (.02, .015, .012), .8, .3); return s


SHADERS = {k: v for k, v in globals().items() if callable(v) and k in ('steel', 'black', 'darkblade', 'blade', 'iron', 'trim', 'leather', 'strap', 'cloth', 'linen', 'scarf', 'wrap', 'hood', 'lining', 'quilt', 'void', 'ember', 'coal', 'mail')}
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055)


def fill(img, mask):
    """섬 바깥을 가장 가까운 텍셀 색으로 채워 밉맵 번짐을 막는다."""
    i = distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[i[0], i[1]]


def paint(g, m, ao, opts):
    """g: assemble 결과, m: raster 결과 → 색, 법선, orm, 빛 (uint8)"""
    k = m['mask']; S = k.shape[0]; ao = fill(np.where(k, ao, 0), k & (ao > 0) if (ao > 0).any() else k)
    # 곡률: 텍셀 공간에서 법선 변화 / 위치 변화
    cv = np.zeros((S, S), np.float32)
    for ax in (0, 1):
        dp, dn = m['v'] - np.roll(m['v'], 2, ax), m['n'] - np.roll(m['n'], 2, ax); same = (m['seed'] == np.roll(m['seed'], 2, ax)) & k; L = (dp ** 2).sum(-1); cv += np.where(same & (L > 1e-9) & (L < 4e-4), (dp * dn).sum(-1) / np.maximum(L, 1e-9), 0)
    cv = gaussian_filter(cv, 1.0); C, R, Me, H, G = np.zeros((S, S, 3), np.float32), np.ones((S, S), np.float32), np.zeros((S, S), np.float32), np.zeros((S, S), np.float32), np.zeros((S, S), np.float32)
    for i, name in enumerate(g['mats']):
        q = k & (np.round(m['mat']) == i)
        if not q.any(): continue
        nn = m['n'][q]; nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6); s = SHADERS[name](M(m['v'][q], nn, m['muv'][q], m['e'][q], ao[q], cv[q], m['px'][q]), opts); s.c = s.c * (opts.get('dark', 1) * (.45 if name == 'wrap' else 1)) if name in ('leather', 'strap', 'cloth', 'linen', 'quilt', 'wrap', 'hood') else s.c; C[q], R[q], Me[q], H[q], G[q] = s.c, s.r, s.m, s.h, s.glow
    H = fill(H, k); dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 * m['px']; dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2 * m['px']; N = np.stack([-dx, -dy, np.ones_like(dx)], -1); N[~k] = (0, 0, 1); N[..., :2] = np.clip(N[..., :2], -1.6, 1.6); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    C = C * (.55 + .45 * ss(.0, .75, ao))[..., None]; u8 = lambda x: np.clip(np.round(x * 255), 0, 255).astype(np.uint8)
    return u8(fill(srgb(np.clip(C, 0, 1)), k)), u8(fill(N * .5 + .5, k)), u8(fill(np.stack([ss(-.05, .95, ao), np.clip(R, .05, 1), np.clip(Me, 0, 1)], -1), k)), u8(fill(G, k))


def banner(W, Hh, wm, hm, col, seed, tatter=.12, side=.02, holes=.5, slits=5, emblem=None, hemcol=None, top=0.0, char=1.0):
    """찢긴 천 한 장. 알파에는 찢긴 가장자리까지의 거리를 담아 셰이더가 불씨 테두리에 쓴다."""
    y, x = np.meshgrid((np.arange(Hh) + .5) / Hh * hm, (np.arange(W) + .5) / W * wm, indexing='ij'); P = np.stack([x.ravel(), y.ravel(), np.full(x.size, seed * 3.7)], 1); f = lambda fr, o=4, s=0: fbm(P, fr, o, s=s).reshape(Hh, W)
    d = hm - y - tatter * (.45 + .75 * f(5, 3) + .35 * f(22, 3, s=5)); dx = np.minimum(x, wm - x) - side * (.5 + .7 * f(9, 3, s=9)) if side else np.full_like(d, 9); d = np.minimum(d, dx)
    rng = np.random.default_rng(seed)
    for i in range(slits):   # 아래에서 위로 갈라진 틈
        cx, ln = rng.uniform(.08, .92) * wm, rng.uniform(.18, .55) * hm; w = .012 + .02 * rng.random(); t = np.clip((y - (hm - ln)) / ln, 0, 1); d = np.minimum(d, np.where(y > hm - ln, np.abs(x - cx - .03 * f(6, 2, s=20 + i)) - w * t ** .7, 9))
    low = ss(.15, .95, y / hm); d = np.minimum(d, (holes and (.62 + .45 * (1 - holes) - .22 * low * holes - np.abs(f(11, 3, s=40)))) * .05 + (.0 if holes else 9))
    if top: d = np.where(y < top, np.maximum(d, .01), d)
    s = M(P, np.tile([0, .2, 1.], (len(P), 1)), P[:, :2], np.maximum(d, 0).ravel(), np.ones(len(P)), np.zeros(len(P)), None); s, n1, n2 = weave(s, col, .16, 'poly_wool_herringbone', amp=.0004)
    if emblem is not None: k = emblem(x, y) * ss(-.9, -.1, n2.reshape(Hh, W) + .3 * f(30, 3, s=60)); s.over(k.ravel() * .8, (.24, .175, .095), .7)
    if hemcol is not None: s.over(ss(.024, .021, s.e) * ss(.013, .016, s.e) * .0, hemcol)
    yy = y.ravel() / hm; s.over(ss(.55, 1.05, yy + .12 * n1) * .40, (.105, .092, .080), .95); s.over(ss(.0, .9, fbm(P, 3, 3, s=13)) * .35, np.float32(col) * 2.1); s.over(ss(.030, .002, s.e + .008 * n2) * char, (.010, .008, .008), .95); s.over(ss(.006, .0, s.e) * .55 * char, (.12, .10, .09))
    H = s.h.reshape(Hh, W) + .0035 * f(np.array([26, 3.5, 1.]), 3, s=70) * ss(.0, .25, y / hm); pxm = W / wm; N = np.stack([-(np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 * pxm, -(np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2 * pxm, np.ones_like(H)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    u8 = lambda v: np.clip(np.round(v * 255), 0, 255).astype(np.uint8); A = np.clip(.5 + d / .05, 0, 1)
    return np.dstack([u8(srgb(np.clip(s.c, 0, 1))).reshape(Hh, W, 3), u8(A)]), u8(N * .5 + .5)
