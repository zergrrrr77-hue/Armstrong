"""조각들을 한 장의 UV로 묶고, 기하 정보를 텍셀로 옮긴다."""
import numpy as np
from kit import norm
from rigbody import BI, BONES, skin


def weights(H, p):
    """Part.bone 지정을 (정점, 뼈) 행렬로"""
    n = len(p.v); W = np.zeros((n, len(BONES))); y, z = p.v[:, 1], p.v[:, 2]; J = H.J; b = p.bone
    ramp = lambda a, c, x: np.clip((x - a) / (c - a), 0, 1)
    if isinstance(b, np.ndarray): W[:, :b.shape[1]] = b
    elif isinstance(b, dict):
        for k, w in b.items(): W[:, BI[k]] = w
    elif b in BI: W[:, BI[b]] = 1
    elif b == 'skin': W = skin(H, p.v, 12)
    elif b == 'torso':
        a = ramp(J['hips'][1] + .02, J['spine'][1] + .03, y); c = ramp(J['spine'][1] - .01, J['chest'][1] + .06, y); W[:, BI['hips']] = 1 - a; W[:, BI['spine']] = a * (1 - c); W[:, BI['chest']] = a * c
    elif b == 'hood':
        h = ramp(1.545, 1.635, y); W[:, BI['head']] = h; W[:, BI['neck']] = (1 - h) * h * 1.2; W[:, BI['chest']] = 1 - h - (1 - h) * h * 1.2
    elif b == 'shawl':
        S = skin(H, p.v, 60); arm = lambda s: S[:, BI['upper' + s]] + S[:, BI['pauld' + s]] + S[:, BI['elbow' + s]] + S[:, BI['fore' + s]]
        for s, k in (('L', 1), ('R', -1)):
            r = ramp(.115, .27, k * p.v[:, 0]); W[:, BI['pauld' + s]] = r * .78; W[:, BI['clav' + s]] = (1 - r) * ramp(.03, .15, k * p.v[:, 0]) * .8 + r * .22
        W[:, BI['chest']] = np.maximum(0, 1 - W.sum(1))
        if p.name == 'shawl':   # 등과 가슴 가운데로 늘어진 부분은 몸통을 따라간다
            low = ramp(1.36, 1.24, y)[:, None]; C = np.zeros_like(W); C[:, BI['chest']] = 1; W = W * (1 - .8 * low) + C * .8 * low
    elif b in ('footrig', 'sole'):
        f = norm((J['toeL'] - J['footL']) * [1, 0, 1]); x = (p.v - J['footL']) @ f; L = (J['toeL'] - J['footL']) @ f; t = ramp(L * .82, L * 1.12, x); W[:, BI['footL']] = 1 - t; W[:, BI['toeL']] = t
    elif b == 'scab': W[:, BI['charm']] = 1
    else: raise ValueError(b)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def corners(p):
    """면 꼭짓점별 법선. 각도로 나눈다."""
    F = [f for f in p.f]; fn = np.array([np.sum([np.cross(p.v[f[i]] - p.v[f[0]], p.v[f[i + 1]] - p.v[f[0]]) for i in range(1, len(f) - 1)], 0) for f in F])
    if p.n is not None: return [p.n[f] for f in F]
    un = norm(fn); adj = [[] for _ in p.v]
    for i, f in enumerate(F):
        for a in f: adj[a].append(i)
    # uv 솔기로 갈라진 같은 자리 정점을 합쳐서 본다
    key = np.round(p.v / 2e-5).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1); G = [[] for _ in range(inv.max() + 1)]
    for i, a in enumerate(adj): G[inv[i]] += a
    G = [np.array(g, int) for g in G]; c = np.cos(np.radians(p.sharp)); out = []
    for i, f in enumerate(F):
        r = []
        for a in f: g = G[inv[a]]; r.append(fn[g[un[g] @ un[i] >= c - 1e-6]].sum(0))
        out.append(norm(np.array(r)))
    return out


def pack(sizes, W, pad):
    """스카이라인 포장. 들어가지 않으면 None"""
    order = np.argsort([-max(w, h) * 4 - min(w, h) for w, h in sizes]); sky = [(pad, pad, W - 2 * pad)]; pos = [None] * len(sizes)
    for i in order:
        best = None
        for rotd in (0, 1):
            w, h = sizes[i] if not rotd else sizes[i][::-1]; w, h = w + pad, h + pad
            for k in range(len(sky)):
                x = sky[k][0]
                if x + w > W - pad: continue
                y, j, left = 0, k, w
                while left > 0 and j < len(sky): y = max(y, sky[j][1]); left -= sky[j][2] - (0 if j > k else x - sky[j][0]); j += 1
                if left > 1e-6 or y + h > W - pad: continue
                if best is None or (y + h, x) < best[0]: best = ((y + h, x), x, y, w, h, rotd)
        if best is None: return None
        _, x, y, w, h, rotd = best; pos[i] = (x, y, rotd); new = []
        for sx, sy, sw in sky:
            if sx + sw <= x or sx >= x + w: new.append((sx, sy, sw)); continue
            if sx < x: new.append((sx, sy, x - sx))
            if sx + sw > x + w: new.append((x + w, sy, sx + sw - x - w))
        new.append((x, y + h, w)); sky = sorted(new)
    return pos


def assemble(H, parts, size=2048, pad=5):
    """→ dict(v,n,uv,muv,mat,edge,W,tri,mirror) 꼭짓점 배열과 px/m 배율"""
    info = []
    for p in parts:
        cu = p.uv.reshape(-1, 2) if p.corner else None; off = 0; f3, C = [], corners(p); idx, uv, nn = [], [], []
        k = 0
        for q, c in zip(p.f, C):
            m = len(q); idx += list(q); nn.append(c); uv.append(cu[k:k + m] if p.corner else p.uv[q])
            for i in range(1, m - 1): f3.append([off, off + i, off + i + 1])
            off += m; k += m if not p.corner else 4
        idx, uv, nn, f3 = np.array(idx), np.concatenate(uv), np.concatenate(nn), np.array(f3); v = p.v[idx]
        if p.corner:   # 단위를 m로 맞춘다
            a3 = np.linalg.norm(np.cross(v[f3[:, 1]] - v[f3[:, 0]], v[f3[:, 2]] - v[f3[:, 0]]), axis=1).sum(); e, g = uv[f3[:, 1]] - uv[f3[:, 0]], uv[f3[:, 2]] - uv[f3[:, 0]]; uv = uv * np.sqrt(a3 / np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]).sum())
        ok = np.linalg.norm(np.cross(v[f3[:, 1]] - v[f3[:, 0]], v[f3[:, 2]] - v[f3[:, 0]]), axis=1) > 1e-10; f3 = f3[ok]
        q = np.concatenate([np.round(v / 1e-6), np.round(uv / 1e-6), np.round(nn * 200)], 1).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1)
        W = weights(H, p)[idx[first]]; info.append(dict(p=p, v=v[first], n=nn[first], muv=uv[first] - uv.min(0), f=inv[f3], e=p.edge[idx[first]], W=W))
    ext = [np.ptp(i['muv'], axis=0) * i['p'].texel for i in info]; lo, hi = 100, 4000
    while hi - lo > 4:
        s = (lo + hi) / 2; r = pack([(max(2, a * s), max(2, b * s)) for a, b in ext], size, pad)
        if r: lo, best = s, r
        else: hi = s
    out = {k: [] for k in ('v', 'n', 'uv', 'muv', 'e', 'W', 'mat', 'seed', 'mir', 'px')}; tri = []; c = 0; names = []
    mats = sorted({p.mat for p in parts})
    for j, (i, (x, y, r), ex) in enumerate(zip(info, best, ext)):
        k = lo * i['p'].texel; q = i['muv'] * k; q = q if not r else np.stack([i['muv'].ptp(0)[1] * k - q[:, 1] if False else q[:, 1], q[:, 0]], 1); uv = (q + [x, y] + .5) / size
        n = len(i['v'])
        for key, val in (('v', i['v']), ('n', i['n']), ('uv', uv), ('muv', i['muv']), ('e', i['e']), ('W', i['W']), ('mat', np.full(n, mats.index(i['p'].mat))), ('seed', np.full(n, j)), ('mir', np.full(n, i['p'].mirror)), ('px', np.full(n, k))): out[key].append(val)
        tri.append(i['f'] + c); names += [i['p'].name] * len(i['f']); c += n
    g = {k: np.concatenate(v) for k, v in out.items()}; g['tri'] = np.concatenate(tri); g['mats'] = mats; g['scale'] = lo; g['tname'] = np.array(names); g['pnames'] = [p.name for p in parts]
    print('atlas px/m', round(lo), 'verts', len(g['v']), 'tris', len(g['tri']))
    return g


def raster(g, size, keys=('v', 'n', 'muv', 'e', 'mat', 'seed', 'px')):
    """uv 공간에 삼각형을 칠해 텍셀별 값을 얻는다."""
    ch = np.concatenate([np.asarray(g[k], float).reshape(len(g['v']), -1) for k in keys], 1); img = np.zeros((size, size, ch.shape[1]), np.float32); mask = np.zeros((size, size), bool); UV = g['uv'] * size - .5
    for t in g['tri']:
        p = UV[t]; lo = np.maximum(0, np.floor(p.min(0) - .6)).astype(int); hi = np.minimum(size - 1, np.ceil(p.max(0) + .6)).astype(int)
        e, f = p[1] - p[0], p[2] - p[0]; det = e[0] * f[1] - e[1] * f[0]
        if abs(det) < 1e-9 or (hi < lo).any(): continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)); dx, dy = X - p[0, 0], Y - p[0, 1]; b = (dx * f[1] - dy * f[0]) / det; c = (e[0] * dy - e[1] * dx) / det; a = 1 - b - c
        eps = .5 * (abs(e).sum() + abs(f).sum()) / abs(det); k = (a >= -eps) & (b >= -eps) & (c >= -eps)
        new = k & (~mask[Y, X] | ((a >= 0) & (b >= 0) & (c >= 0)))
        if not new.any(): continue
        w = np.stack([a[new], b[new], c[new]], 1); w = np.clip(w, 0, 1); w /= w.sum(1, keepdims=True); img[Y[new], X[new]] = w @ ch[t]; mask[Y[new], X[new]] = True
    out, i = {}, 0
    for k in keys: n = 1 if np.ndim(g[k]) == 1 else np.shape(g[k])[1]; out[k] = img[..., i] if n == 1 else img[..., i:i + n]; i += n
    out['mask'] = mask; return out


def bake_ao(g, extra, size, samples=24, dist=.28):
    """Cycles로 주변광 차폐를 굽는다. extra: 가리기만 하는 [(v, f)]"""
    import bpy, scene, tempfile, os
    scene.reset(); sc = bpy.context.scene; ob = scene.mesh('m', g['v'], g['tri'], n=g['n']); me = ob.data
    l = me.uv_layers.new(name='uv'); idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx); u = g['uv'][idx]; l.data.foreach_set('uv', np.stack([u[:, 0], 1 - u[:, 1]], 1).reshape(-1).astype(np.float32))
    m = bpy.data.materials.new('b'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); ao = nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = dist; ao.samples = 1
    em = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(ao.outputs['AO'], em.inputs['Color']); nt.links.new(em.outputs[0], o.inputs[0])
    im = bpy.data.images.new('ao', size, size, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.nodes.active = t; me.materials.append(m)
    mt = g['mir'][g['tri'][:, 0]] > 0; occ = [(g['v'] * [-1, 1, 1], g['tri'][mt][:, ::-1])] + list(extra)
    for v, f in occ: scene.mesh('occ', v, f)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = False; sc.render.bake.margin = 0; sc.render.bake.use_clear = True
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.bake(type='EMIT', margin=0)
    a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(size, size, 4)[::-1, :, 0].copy()
