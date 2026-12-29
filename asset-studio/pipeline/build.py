"""python build.py player|boss  → public/assets/warriors/*.glb, *.webp 와 src/view/warrior-rig.ts"""
import json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + '/../..'); sys.path[:0] = [HERE, HERE + '/../characters']
import bpy
from PIL import Image
import atlas, glb, surface
from kit import Part
from rigbody import BONES
import importlib

OUT = ROOT + '/games/ashen-edge/public/assets/warriors'; RIG = ROOT + '/games/ashen-edge/src/view/warrior-rig.ts'
CACHE = os.environ.get('CHAR_CACHE', os.path.expanduser('~/.cache/ashen-characters'))
SIZE = int(os.environ.get('CHAR_TEX', 2048))


def main(who, stage):
    mod = importlib.import_module(who); os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True); c = f'{CACHE}/{who}.pkl'
    if stage <= 0 or not os.path.exists(c): D = mod.full(); pickle.dump(D, open(c, 'wb'))
    H, P, C = pickle.load(open(c, 'rb')); mod.joints(H)
    if stage <= 1:
        g = atlas.assemble(H, P, SIZE); m = atlas.raster(g, SIZE); ao = atlas.bake_ao(g, [(p.v, p.f) for p in C], SIZE); pickle.dump((g, m, ao), open(f'{CACHE}/{who}_bake.pkl', 'wb'))
        # 메시: 오른쪽은 왼쪽을 뒤집어 만든다
        mt = g['mir'] > 0; idx = np.nonzero(mt)[0]; re = -np.ones(len(mt), int); re[idx] = np.arange(len(idx)) + len(mt); perm = [BONES.index(b[:-1] + 'R') if b.endswith('L') else BONES.index(b[:-1] + 'L') if b.endswith('R') else i for i, b in enumerate(BONES)]
        t = g['tri']; t2 = re[t[(re[t] >= 0).all(1)]][:, ::-1]; body = dict(v=np.concatenate([g['v'], g['v'][idx] * [-1, 1, 1]]), n=np.concatenate([g['n'], g['n'][idx] * [-1, 1, 1]]), uv=np.concatenate([g['uv'], g['uv'][idx]]), W=np.concatenate([g['W'], g['W'][idx][:, perm]]), tri=np.concatenate([t, t2]))
        meshes = [('body', body)]
        for p in C:
            r = mod.CLOTH_UV[p.name]; n = np.array(p.grid_n) if hasattr(p, 'grid_n') else None; uv = np.stack([r[0] + p.uv[:, 0] * r[2], r[1] + p.uv[:, 1] * r[3]], 1); co = np.concatenate([[[q[0], q[1], q[2]], [q[0], q[2], q[3]]] for q in p.f]); nn = np.zeros_like(p.v); fn = np.cross(p.v[co[:, 1]] - p.v[co[:, 0]], p.v[co[:, 2]] - p.v[co[:, 0]])
            for i in range(3): np.add.at(nn, co[:, i], fn)
            key = np.unique(np.round(p.v / 1e-5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1); acc = np.zeros((key.max() + 1, 3)); np.add.at(acc, key, nn); nn = acc[key]; nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
            meshes.append((p.name, dict(v=p.v, n=nn, uv=uv, W=atlas.weights(H, p), tri=co)))
        glb.write(f'{OUT}/{who}.glb', meshes, BONES, H.J); print('GLB', os.path.getsize(f'{OUT}/{who}.glb'), 'tris', sum(len(q[1]['tri']) for q in meshes), 'verts', sum(len(q[1]['v']) for q in meshes))
    if stage <= 2:
        g, m, ao = pickle.load(open(f'{CACHE}/{who}_bake.pkl', 'rb')); col, nor, orm, glow = surface.paint(g, m, ao, mod.LOOK)
        sv = lambda a, n, q, **k: Image.fromarray(a).save(f'{OUT}/{who}_{n}.webp', quality=q, method=6, **k); sv(col, 'color', 86); sv(nor, 'normal', 88); sv(orm, 'orm', 82)
        if glow.any(): Image.fromarray(glow).resize((1024, 1024), Image.LANCZOS).save(f'{OUT}/{who}_glow.webp', quality=80, method=6)
    if stage <= 3:
        a, n = mod.cloth_textures(); Image.fromarray(a, 'RGBA').save(f'{OUT}/{who}_cloth.webp', quality=84, method=6, alpha_quality=80); Image.fromarray(n).save(f'{OUT}/{who}_clothn.webp', quality=82, method=6)
    r = json.load(open(f'{CACHE}/rig.json')) if os.path.exists(f'{CACHE}/rig.json') else {}
    f3 = lambda v: [round(float(x), 4) for x in v]; r[who] = dict(joints={b: f3(H.J[b]) for b in BONES}, grip={k: f3(v) for k, v in H.grip['L'].items()}, cloth=mod.cloth_rig()); json.dump(r, open(f'{CACHE}/rig.json', 'w'))
    if len(r) == 2: open(RIG, 'w').write('// asset-studio/pipeline/build.py가 만든 파일. 손으로 고치지 않는다.\nexport interface ClothSpec { name: string; nu: number; nv: number; closed: boolean; pinBone: string; uv: number[]; points: number[] }\nexport interface Rig { joints: Record<string, number[]>; grip: { center: number[]; axis: number[]; knuckle: number[]; palm: number[] }; cloth: ClothSpec[] }\nexport const RIGS: Record<\'player\' | \'boss\', Rig> = ' + json.dumps(r, separators=(',', ':')) + ';\n')
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in sorted(os.listdir(OUT))}, 'KB total', sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) / 1e6, 'MB')


if __name__ == '__main__': main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
