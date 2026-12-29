"""MakeHuman(CC0) 기본 인체를 numpy로 읽는다. 좌표는 glTF와 같다: Y 위, +Z 앞, +X가 캐릭터의 왼쪽. 단위 m."""
import gzip, json, os
import numpy as np

DATA = os.environ.get('MPFB_DATA', 'mpfb2/src/mpfb/data')


def _obj():
    v, vt, f, ft, group, groups = [], [], [], [], '', []
    for line in open(f'{DATA}/3dobjs/base.obj'):
        p = line.split()
        if not p: continue
        if p[0] == 'v': v.append([float(x) for x in p[1:4]])
        elif p[0] == 'vt': vt.append([float(x) for x in p[1:3]])
        elif p[0] == 'g': group = p[1]
        elif p[0] == 'f':
            q = [x.split('/') for x in p[1:]]
            if len(q) == 3: q.append(q[2])
            f.append([int(x[0]) - 1 for x in q]); ft.append([int(x[1]) - 1 for x in q]); groups.append(group)
    return np.array(v), np.array(vt), np.array(f), np.array(ft), np.array(groups)


def _target(v, path, w):
    with gzip.open(f'{DATA}/targets/{path}.target.gz', 'rt') as fh:
        for line in fh:
            p = line.split()
            if len(p) == 4 and p[0][0] != '#': v[int(p[0])] += w * np.array([float(x) for x in p[1:]])


class Human:
    """v(정점), f(사각형), uv/ft, groups(면별 그룹), W(정점x뼈), J(관절 dict)"""

    def __init__(self, targets, height):
        self.v, self.vt, self.f, self.ft, self.groups = _obj()
        for path, w in targets.items(): _target(self.v, path, w)
        body = np.unique(self.f[self.groups == 'body'])
        lo, hi = self.v[body, 1].min(), self.v[body, 1].max()
        k = height / (hi - lo)
        self.v[:, 1] -= lo; self.v *= k
        vg = json.load(open(f'{DATA}/mesh_metadata/basemesh_vertex_groups.json'))
        cube = lambda n: self.v[np.concatenate([np.arange(a, b + 1) for a, b in vg[n]])].mean(0)
        rig = json.load(open(f'{DATA}/rigs/standard/rig.default.json')); rig = rig.get('bones', rig)

        def at(e):
            if e['strategy'] == 'CUBE': return cube(e['cube_name'])
            if e['strategy'] == 'VERTEX': return self.v[e['vertex_index']]
            if e['strategy'] == 'MEAN': return self.v[e['vertex_indices']].mean(0)
            raise ValueError(e['strategy'])
        self.rig, self.head, self.tail, self.parent = rig, {}, {}, {}
        for n, b in rig.items():
            self.head[n], self.tail[n], self.parent[n] = at(b['head']), at(b['tail']), b['parent']
        weights = json.load(open(f'{DATA}/rigs/standard/weights.default.json'))['weights']
        self.names = list(rig); self.W = np.zeros((len(self.v), len(self.names)))
        for i, n in enumerate(self.names):
            for vi, w in weights.get(n, []): self.W[vi, i] = w
        s = self.W.sum(1, keepdims=True); self.W /= np.where(s > 0, s, 1)

    def children(self, n):
        out = [n]
        for c, p in self.parent.items():
            if p == n: out += self.children(c)
        return out

    def rotate(self, bone, axis, deg, pivot=None):
        """bone과 자식을 pivot 중심으로 돌린다. 가중치에 따라 정점이 따라온다."""
        kids = self.children(bone); p = self.head[bone].copy() if pivot is None else pivot
        R = rot(axis, deg); w = self.W[:, [self.names.index(k) for k in kids]].sum(1)[:, None]
        self.v = self.v * (1 - w) + ((self.v - p) @ R.T + p) * w
        for k in kids:
            self.head[k] = R @ (self.head[k] - p) + p; self.tail[k] = R @ (self.tail[k] - p) + p


def rot(axis, deg):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K
