"""인체를 게임용 뼈대(평평한 32개 뼈)에 맞춘다: 팔 내리기, 주먹 쥐기, 관절 좌표, 스킨 가중치."""
import numpy as np
from human import Human, rot
from kit import norm

SIDES = {'L': 1, 'R': -1}
BONES = ['hips', 'spine', 'chest', 'neck', 'head'] + [b + s for s in 'LR' for b in ('clav', 'pauld', 'upper', 'elbow', 'fore', 'wrist', 'hand', 'tasset', 'thigh', 'knee', 'shin', 'foot', 'toe')] + ['charm', 'sword']
BI = {b: i for i, b in enumerate(BONES)}


def _map(n):
    s = n[-1] if n[-2:] in ('.L', '.R') else ''; b = n[:-2] if s else n
    if b in ('root', 'pelvis', 'special01'): return {'hips': 1}
    if b == 'spine05': return {'hips': .55, 'spine': .45}
    if b == 'spine04': return {'spine': 1}
    if b == 'spine03': return {'spine': .5, 'chest': .5}
    if b in ('spine02', 'spine01', 'breast'): return {'chest': 1}
    if b.startswith('neck'): return {'neck': 1}
    if b == 'clavicle': return {'clav' + s: 1}
    if b == 'shoulder01': return {'clav' + s: 1}
    if b == 'upperarm01': return {'pauld' + s: .7, 'upper' + s: .3}
    if b == 'upperarm02': return {'upper' + s: 1}
    if b == 'lowerarm01': return {'fore' + s: 1}
    if b == 'lowerarm02': return {'wrist' + s: 1}
    if b == 'wrist' or b.startswith('metacarpal') or b.startswith('finger'): return {'hand' + s: 1}
    if b.startswith('upperleg'): return {'thigh' + s: 1}
    if b.startswith('lowerleg'): return {'shin' + s: 1}
    if b == 'foot': return {'foot' + s: 1}
    if b.startswith('toe'): return {'toe' + s: 1}
    return {'head': 1}


def build(targets, height, arm_down=22, curl=(62, 82, 48)):
    H = Human(targets, height)
    for s, k in SIDES.items():
        H.rotate('upperarm01.' + s, [0, 0, 1], -arm_down * k)
        # 손가락을 쥔다
        ax = norm(H.head['finger2-1.' + s] - H.head['finger5-1.' + s])
        tip = H.tail['finger3-3.' + s]; wrist = H.head['wrist.' + s]; base = H.head['finger3-1.' + s]
        sign = 1 if np.linalg.norm(rot(ax, 40) @ (tip - base) + base - wrist) < np.linalg.norm(rot(ax, -40) @ (tip - base) + base - wrist) else -1
        for f in (2, 3, 4, 5):
            for j, a in enumerate(curl): H.rotate(f'finger{f}-{j + 1}.{s}', ax, sign * a)
        d = norm(H.head['finger3-1.' + s] - wrist); pal = norm(np.cross(ax, d)) * -sign  # 손바닥 쪽
        pal = pal if np.dot(H.tail['finger3-2.' + s] - H.head['finger3-1.' + s], pal) > 0 else -pal
        H.rotate('finger1-1.' + s, ax, sign * 34); H.rotate('finger1-1.' + s, d, 16 * k)
        H.rotate('finger1-2.' + s, norm(np.cross(d, pal)), 30 * sign); H.rotate('finger1-3.' + s, norm(np.cross(d, pal)), 38 * sign)
        H.__dict__.setdefault('grip', {})[s] = dict(center=(H.head['finger3-1.' + s] * .5 + H.head['finger3-3.' + s] * .5), axis=ax, knuckle=d, palm=pal)
    M = np.zeros((len(H.names), len(BONES)))
    for i, n in enumerate(H.names):
        for b, w in _map(n).items(): M[i, BI[b]] = w
    H.S = H.W @ M
    h, J = H.head, {}
    J['hips'] = np.array([0, h['upperleg01.L'][1], h['upperleg01.L'][2]]); J['spine'] = h['spine04'] * [0, 1, 1]; J['chest'] = h['spine02'] * [0, 1, 1]; J['neck'] = h['neck01'] * [0, 1, 1]; J['head'] = h['head'] * [0, 1, 1]
    for s in 'LR':
        t = '.' + s
        J['clav' + s] = h['clavicle' + t]; J['pauld' + s] = J['upper' + s] = h['upperarm01' + t]; J['elbow' + s] = J['fore' + s] = h['lowerarm01' + t]; J['hand' + s] = h['wrist' + t]; J['wrist' + s] = J['fore' + s] * .5 + J['hand' + s] * .5
        J['tasset' + s] = J['thigh' + s] = h['upperleg01' + t]; J['knee' + s] = J['shin' + s] = h['lowerleg01' + t]; J['foot' + s] = h['foot' + t]; J['toe' + s] = h['toe2-1' + t]
    J['charm'] = J['hips'] + [.18, 0, .05]
    H.J = {k: np.array(v, float) for k, v in J.items()}
    bodymask = H.groups == 'body'
    H.bf, H.bft = H.f[bodymask], H.ft[bodymask]
    return H


def region(H, pick):
    """가중치 조건을 만족하는 몸 면만 (면 배열, uv 면 배열)로"""
    k = pick(H.S, H.v)[H.bf].all(1); return H.bf[k], H.bft[k]


def skin(H, v, k=6):
    """가까운 몸 표면에서 가중치를 옮긴다."""
    from scipy.spatial import cKDTree
    use = np.unique(H.bf); d, i = cKDTree(H.v[use]).query(v, k=k); w = 1 / (d + 1e-4) ** 2; w /= w.sum(1, keepdims=True)
    return (H.S[use][i] * w[..., None]).sum(1)
