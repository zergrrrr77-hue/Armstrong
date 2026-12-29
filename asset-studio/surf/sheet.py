"""조각들의 UV를 한 장에 모으고 정점을 합친다."""
import numpy as np
import bpy
from rig import BONES, norm

DENSITY = dict(skin=1.0, shorts=.80, head=2.05, hand=1.5, foot=1.15)      # 1m에 쓰는 텍셀의 비율
RECTS = dict(hair=(.30, .16), eye=(.115, .115), teeth=(.06, .025), band=(.05, .03), lens=(.10, .09), frame=(.05, .03), scarf=(.22, .16), bead=(.12, .02))   # 머리카락, 눈처럼 되풀이해 쓰는 자리(m로 친 크기)


def _islands(F, UV):
    key = np.round(UV.reshape(-1, 2) * 1e5).astype(np.int64); _, k = np.unique(np.concatenate([F.reshape(-1, 1), key], 1), axis=0, return_inverse=True); k = k.reshape(-1, 3); p = np.arange(k.max() + 1)
    def find(a):
        while p[a] != a: p[a] = p[p[a]]; a = p[a]
        return a
    for t in k:
        a = find(t[0])
        for x in t[1:]: p[find(x)] = a
    r = np.array([find(t[0]) for t in k]); return np.unique(r, return_inverse=True)[1]


def pack(parts, margin=.004):
    """MakeHuman의 UV 조각을 부위별 밀도에 맞춰 다시 채운다."""
    T, seed, n = [], [], 0; fixed = [p for p in parts if 'UV' in p]
    for p in fixed:
        F, UV = p['F'], p['UV'].copy(); isl = _islands(F, UV); v = p['v']
        for i in range(isl.max() + 1):
            k = isl == i; a, b, c = v[F[k][:, 0]], v[F[k][:, 1]], v[F[k][:, 2]]; A3 = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum(); u = UV[k]; e, g = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; A2 = np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]).sum(); UV[k] = u * np.sqrt(A3 / max(A2, 1e-12)) * DENSITY[p['name']]
        T.append(UV); p['off'] = n; n += len(F)
    rects = {}
    for k, (w, h) in RECTS.items(): T.append(np.array([[[0, 0], [w, 0], [w, h]], [[0, 0], [w, h], [0, h]]], float)); rects[k] = n; n += 2
    T = np.concatenate(T); T = T / 4; bpy.ops.wm.read_factory_settings(use_empty=True); me = bpy.data.meshes.new('p'); v = np.zeros((n * 3, 3)); v[:, :2] = T.reshape(-1, 2) + np.repeat(np.arange(n), 3)[:, None] * 0
    # 조각이 이어지도록 같은 UV를 가진 점을 합친다
    grp = np.concatenate([_islands(p['F'], T[p['off']:p['off'] + len(p['F'])]) + i * 1000 for i, p in enumerate(fixed)] + [np.full(2, 90000 + i) for i in range(len(rects))]); key = np.concatenate([np.repeat(grp, 3)[:, None], np.round(T.reshape(-1, 2) * 1e6)], 1).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); F = inv.reshape(-1, 3)
    P = np.concatenate([T.reshape(-1, 2)[first], np.repeat(grp, 3)[first][:, None] * .01], 1); keep = np.array([len(set(t)) == 3 for t in F]); me.from_pydata(P.tolist(), [], F[keep].tolist()); me.update(); l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', T[keep].reshape(-1).astype(np.float32))
    ob = bpy.data.objects.new('p', me); bpy.context.collection.objects.link(ob); bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, rotate_method='ANY', scale=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
    q = np.empty(keep.sum() * 6, np.float32); me.uv_layers[0].data.foreach_get('uv', q); R = np.repeat([[.5, .5]], n * 3, 0).reshape(n, 3, 2); R[keep] = q.reshape(-1, 3, 2); R[..., 1] = 1 - R[..., 1]
    for i in np.nonzero(~keep)[0]: R[i] = R[i - 1] if i else R[i]
    for p in fixed: p['UV'] = R[p['off']:p['off'] + len(p['F'])]
    corner = {k: R[i][[0, 1, 2]] for k, i in rects.items()}   # 원점, u끝, 대각
    fill = sum(np.abs(np.cross(R[k, 1] - R[k, 0], R[k, 2] - R[k, 0])).sum() / 2 if False else abs((R[k, 1, 0] - R[k, 0, 0]) * (R[k, 2, 1] - R[k, 0, 1]) - (R[k, 1, 1] - R[k, 0, 1]) * (R[k, 2, 0] - R[k, 0, 0])) / 2 for k in range(n)); print('UV 채움', round(float(fill), 3))
    return corner


def merge(parts, corner):
    """모든 부위 → dict(v, n, uv, W, tri, A, part, mir). 오른쪽 몸, 손, 발, 눈은 왼쪽을 뒤집어 같은 텍스처를 쓴다."""
    out = {k: [] for k in ('v', 'n', 'uv', 'W', 'A', 'part', 'mir')}; tri = []; c = 0; names = []; flip = [BONES.index(b[:-1] + {'L': 'R', 'R': 'L'}[b[-1]]) if b[-1] in 'LR' and b[:-1] + 'L' in BONES else i for i, b in enumerate(BONES)]
    for p in parts:
        F = p['F']; j = names.index(p['name']) if p['name'] in names else (names.append(p['name']) or len(names) - 1)
        if 'UV' in p: idx, uv = F.reshape(-1), p['UV'].reshape(-1, 2)
        else: o, u, d = corner[p['name']]; w = p['uvv']; idx = np.arange(len(p['v'])); uv = o + w[:, :1] * (u - o) + w[:, 1:] * (d - u)
        q = np.concatenate([idx[:, None], np.round(uv * 40000)], 1).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1); f = inv.reshape(-1, 3) if 'UV' in p else inv[F]; i = idx[first]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        A = p['A'][i] if 'A' in p else np.zeros((len(i), 4))
        for m in ((0, 1) if p['name'] in ('skin', 'hand', 'foot', 'eye') else (0,)):
            s = np.array([-1, 1, 1]) if m else 1; W = p['W'][i]; W = W[:, flip] if m else W
            for k, val in (('v', p['v'][i] * s), ('n', p['n'][i] * s), ('uv', uv[first]), ('W', W), ('A', A), ('part', np.full(len(i), j)), ('mir', np.full(len(i), m))): out[k].append(val)
            tri.append((f[:, ::-1] if m else f) + c); c += len(i)
    g = {k: np.concatenate(v) for k, v in out.items()}; g['tri'] = np.concatenate(tri); g['names'] = names; g['n'] = norm(g['n']); return g
