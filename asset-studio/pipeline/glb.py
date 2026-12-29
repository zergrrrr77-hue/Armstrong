"""스킨 메시를 GLB로 쓴다. 뼈는 모두 뿌리의 자식이고 회전이 없는 평평한 구조다."""
import json, struct
import numpy as np


def write(path, meshes, bones, joints, extras=None):
    """meshes: [(name, dict(v,n,uv,W,tri))]"""
    buf, views, acc = bytearray(), [], []

    def add(a, ctype, typ, target=None, normalized=False, mm=False):
        while len(buf) % 4: buf.append(0)
        views.append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes, **({'target': target} if target else {}))); buf.extend(a.tobytes())
        d = dict(bufferView=len(views) - 1, componentType=ctype, count=len(a) if typ != 'SCALAR' else a.size, type=typ)
        if normalized: d['normalized'] = True
        if mm: d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(d); return len(acc) - 1
    nodes = [dict(name=b, translation=[float(x) for x in joints[b]]) for b in bones]; M = np.tile(np.eye(4, dtype=np.float32), (len(bones), 1, 1))
    for i, b in enumerate(bones): M[i, 3, :3] = -np.asarray(joints[b])
    ibm = add(M.reshape(-1, 16), 5126, 'MAT4'); mj = []; root = []
    for name, g in meshes:
        W = g['W']; j = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, j, 1); w = w / w.sum(1, keepdims=True); q = np.round(w * 255).astype(int); q[:, 0] += 255 - q.sum(1); j = np.where(q > 0, j, 0)
        n = np.zeros((len(g['v']), 4), np.int8); n[:, :3] = np.round(np.clip(g['n'], -1, 1) * 127)
        attr = dict(POSITION=add(g['v'].astype(np.float32), 5126, 'VEC3', 34962, mm=True), NORMAL=add(n, 5120, 'VEC3', 34962, True), TEXCOORD_0=add(np.round(np.clip(g['uv'], 0, 1) * 65535).astype(np.uint16), 5123, 'VEC2', 34962, True), JOINTS_0=add(j.astype(np.uint8), 5121, 'VEC4', 34962), WEIGHTS_0=add(q.astype(np.uint8), 5121, 'VEC4', 34962, True))
        views[acc[attr['NORMAL']]['bufferView']]['byteStride'] = 4
        t = g['tri'].reshape(-1); idx = add(t.astype(np.uint32 if len(g['v']) > 65535 else np.uint16), 5125 if len(g['v']) > 65535 else 5123, 'SCALAR', 34963)
        mj.append(dict(name=name, primitives=[dict(attributes=attr, indices=idx)])); nodes.append(dict(name=name, mesh=len(mj) - 1, skin=0)); root.append(len(nodes) - 1)
    while len(buf) % 4: buf.append(0)
    g = dict(asset=dict(version='2.0', generator='asset-studio'), extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'], scene=0, scenes=[dict(nodes=list(range(len(bones))) + root)], nodes=nodes, meshes=mj,
             skins=[dict(joints=list(range(len(bones))), inverseBindMatrices=ibm)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(buf))])
    if extras: g['extras'] = extras
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(buf)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(buf), 0x004E4942) + bytes(buf))
