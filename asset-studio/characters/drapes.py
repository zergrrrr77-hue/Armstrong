"""실행 중에 흔들리는 천의 격자와 찢긴 천 텍스처 배치"""
import numpy as np
from surface import banner

COAT, SHAWL, CAPE, EXTRA = (0, 0, 1, .30), (0, .315, 1, .165), (0, .49, .53, .51), (.545, .49, .20, .51)   # u, v, 폭, 높이
deg = np.radians


def sheet(name, hs, ys, rx, rz, cz, pin, uv, drop=None):
    """허리나 어깨를 두르는 원뿔 천. rx, rz는 아래로 갈수록의 반지름 함수(0~1)"""
    hs = deg(np.asarray(hs, float)); t = np.linspace(0, 1, len(ys)); P = np.stack([np.sin(hs)[:, None] * rx(t)[None], np.asarray(ys)[None] + 0 * hs[:, None], cz + np.cos(hs)[:, None] * rz(t)[None]], -1)
    if drop is not None: P[..., 1] += drop(hs[:, None], t[None])
    return dict(name=name, nu=len(hs), nv=len(ys), closed=False, pinBone=pin, uv=[round(float(x) , 4) for x in uv], points=[round(float(x), 4) for x in P.reshape(-1)])


def compose(items, size=2048):
    """items: [(칸, 폭 m, 높이 m, banner 인자, 이어 붙임)]"""
    A = np.zeros((size, size, 4), np.uint8); N = np.full((size, size, 3), 128, np.uint8); N[..., 2] = 255
    for (u, v, w, h), wm, hm, kw, loop in items:
        x, y, W, H = [int(round(k * size)) for k in (u, v, w, h)]; ov = int(W * .07) if loop else 0; a, n = banner(W + ov, H, wm * (W + ov) / W, hm, **kw)
        if ov: k = np.linspace(0, 1, ov)[None, :, None]; a, n = [np.concatenate([(q[:, W:] * (1 - k) + q[:, :ov] * k).astype(np.uint8), q[:, ov:W]], 1) for q in (a, n)]
        A[y:y + H, x:x + W] = a; N[y:y + H, x:x + W] = n
    A[..., :3] = np.where((A.max(-1, keepdims=True) == 0), 12, A[..., :3]); return A, N
