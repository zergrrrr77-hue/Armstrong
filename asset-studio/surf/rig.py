"""서퍼의 몸: MakeHuman(CC0) 인체를 게임용 뼈대로 옮긴다. 좌표는 glTF와 같다(+Y 위, +Z 앞, +X 캐릭터의 왼쪽, m)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
from human import Human

M = 'macrodetails/'
U = M + 'universal-male-young-'
TARGETS = {   # 마른 근육형: 체중은 낮게, 근육은 높게
    M + 'caucasian-male-young': .50, M + 'asian-male-young': .32, M + 'african-male-young': .18,
    U + 'maxmuscle-minweight': .62, U + 'averagemuscle-minweight': .16, U + 'maxmuscle-averageweight': .22,
    M + 'proportions/male-young-maxmuscle-minweight-idealproportions': .45,
    'torso/torso-vshape-incr': .30, 'torso/measure-shoulder-dist-incr': .30, 'torso/torso-muscle-dorsi-incr': .20, 'torso/torso-muscle-pectoral-incr': .10, 'stomach/stomach-tone-incr': .45, 'buttocks/buttocks-volume-decr': .15,
    'cheek/l-cheek-bones-incr': .30, 'cheek/r-cheek-bones-incr': .30, 'chin/chin-width-incr': .22, 'chin/chin-prominent-incr': .12, 'head/head-fat-decr': .20, 'nose/nose-scale-horiz-decr': .12, 'eyebrows/eyebrows-angle-up': .15,
}
HEIGHT = 1.78
SIDE = ('clav', 'delt', 'upper', 'elbow', 'fore', 'wrist', 'hand', 'fa', 'fb', 'pa', 'pb', 'ta', 'tb', 'glute', 'thigh', 'knee', 'shin', 'calf', 'foot', 'toe')
FACE = ('jaw', 'lidL', 'lidR', 'browL', 'browR', 'smileL', 'smileR', 'eyeL', 'eyeR')
REF = dict(eye=np.array([.03078, 1.60419, .11946]), mouth=1.51682, top=1.72)
HAIR = ('pony1', 'pony2', 'pony3', 'pony4', 'lockL1', 'lockL2', 'lockR1', 'lockR2')
BONES = ['hips', 'spine', 'chest', 'neck', 'head'] + [b + s for s in 'LR' for b in SIDE] + list(FACE) + list(HAIR)
BI = {b: i for i, b in enumerate(BONES)}


def _map(n):
    s = n[-1] if n[-2:] in ('.L', '.R') else ''; b = n[:-2] if s else n
    fixed = {'root': {'hips': 1}, 'pelvis': {'hips': .75, 'glute' + s: .25}, 'spine05': {'hips': .6, 'spine': .4}, 'spine04': {'hips': .15, 'spine': .85}, 'spine03': {'spine': .55, 'chest': .45}, 'spine02': {'chest': 1}, 'spine01': {'chest': 1}, 'breast': {'chest': 1},
             'neck01': {'chest': .3, 'neck': .7}, 'neck02': {'neck': 1}, 'neck03': {'neck': .5, 'head': .5}, 'clavicle': {'clav' + s: 1}, 'shoulder01': {'clav' + s: .55, 'delt' + s: .45},
             'upperarm01': {'delt' + s: .6, 'upper' + s: .4}, 'upperarm02': {'upper' + s: 1}, 'lowerarm01': {'fore' + s: 1}, 'lowerarm02': {'wrist' + s: 1},
             'upperleg01': {'glute' + s: .55, 'thigh' + s: .45}, 'upperleg02': {'thigh' + s: 1}, 'lowerleg01': {'shin' + s: 1}, 'lowerleg02': {'calf' + s: 1}, 'foot': {'foot' + s: 1},
             'jaw': {'jaw': 1}, 'special04': {'jaw': 1}, 'oris01': {'jaw': 1}, 'oris02': {'jaw': 1}, 'oris06': {'jaw': 1} if s else {'head': 1}, 'oris07': {'jaw': .5, 'smile' + s: .5} if s else {'head': 1},
             'orbicularis03': {'lid' + s: 1}, 'oculi01': {'brow' + s: 1}, 'oculi02': {'brow' + s: .7, 'head': .3}, 'oris03': {'smile' + s: .6, 'head': .4}, 'risorius03': {'smile' + s: .6, 'jaw': .2, 'head': .2}, 'risorius02': {'smile' + s: .3, 'head': .7}, 'levator05': {'smile' + s: .7, 'head': .3}, 'levator04': {'smile' + s: .5, 'head': .5}, 'levator03': {'smile' + s: .25, 'head': .75}, 'eye': {'eye' + s: 1}}
    if b in fixed: return fixed[b]
    if b.startswith('tongue'): return {'jaw': 1}
    if b == 'wrist' or b.startswith('metacarpal'): return {'hand' + s: 1}
    if b.startswith('finger'):
        f, j = int(b[6]), int(b[8])
        if f == 1: return {'hand' + s: .6, 'ta' + s: .4} if j == 1 else {('ta' if j == 2 else 'tb') + s: 1}
        return {('p' if f == 5 else 'f') + ('a' if j == 1 else 'b') + s: 1}
    if b.startswith('toe'): return {'toe' + s: 1}
    return {'head': 1}


norm = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Face:
    """몸의 자리 ↔ 얼굴을 그리는 기준 자리"""
    def __init__(s, e, E, kx, ku, kd, kz): s.e, s.E, s.kx, s.ku, s.kd, s.kz = e, E, kx, ku, kd, kz
    def canon(s, p): return np.stack([p[..., 0] * s.kx, s.E[1] + (p[..., 1] - s.e[1]) * np.where(p[..., 1] > s.e[1], s.ku, s.kd), s.E[2] + (p[..., 2] - s.e[2]) * s.kz], -1)
    def real(s, p): p = np.asarray(p, float); return np.stack([p[..., 0] / s.kx, s.e[1] + (p[..., 1] - s.E[1]) / np.where(p[..., 1] > s.E[1], s.ku, s.kd), s.e[2] + (p[..., 2] - s.E[2]) / s.kz], -1)


def surfer():
    H = Human(TARGETS, HEIGHT)
    for s, k in (('L', 1), ('R', -1)):   # 힘을 뺀 손: 새끼손가락으로 갈수록 조금 더 굽는다
        ax = norm(H.head['finger2-1.' + s] - H.head['finger5-1.' + s]); wrist = H.head['wrist.' + s]; tip, base = H.tail['finger3-3.' + s], H.head['finger3-1.' + s]
        from human import rot
        g = 1 if np.linalg.norm(rot(ax, 40) @ (tip - base) + base - wrist) < np.linalg.norm(rot(ax, -40) @ (tip - base) + base - wrist) else -1
        for f, a in ((2, 2), (3, 7), (4, 11), (5, 13)): H.rotate(f'finger{f}-1.{s}', ax, g * a); H.rotate(f'finger{f}-2.{s}', ax, g * a)
        H.__dict__.setdefault('curl', {})[s] = ax * g
    P = np.zeros((len(H.names), len(BONES)))
    for i, n in enumerate(H.names):
        for b, w in _map(n).items(): P[i, BI[b]] = w
    H.S = H.W @ P; h, J = H.head, {}; z = np.array([0, 1, 1])
    J['hips'] = np.array([0, h['upperleg01.L'][1] + .01, h['upperleg01.L'][2]]); J['spine'] = h['spine04'] * z; J['chest'] = h['spine02'] * z; J['neck'] = h['neck01'] * z; J['head'] = h['head'] * z; J['jaw'] = h['jaw'] * z
    for s in 'LR':
        t = '.' + s; f3 = lambda j: np.mean([h[f'finger{f}-{j}{t}'] for f in (2, 3, 4)], 0)
        J['clav' + s] = h['clavicle' + t]; J['delt' + s] = J['upper' + s] = h['upperarm01' + t]; J['elbow' + s] = J['fore' + s] = h['lowerarm01' + t]; J['hand' + s] = h['wrist' + t]; J['wrist' + s] = J['fore' + s] * .5 + J['hand' + s] * .5
        J['fa' + s], J['fb' + s], J['pa' + s], J['pb' + s] = f3(1), f3(2), h['finger5-1' + t], h['finger5-2' + t]; J['ta' + s], J['tb' + s] = h['finger1-2' + t], h['finger1-3' + t]
        J['glute' + s] = J['thigh' + s] = h['upperleg01' + t]; J['knee' + s] = J['shin' + s] = h['lowerleg01' + t]; J['foot' + s] = h['foot' + t]; J['calf' + s] = J['shin' + s] * .5 + J['foot' + s] * .5; J['toe' + s] = h['toe2-1' + t]
        J['eye' + s] = J['lid' + s] = h['eye' + t]; J['brow' + s] = h['oculi01' + t]; J['smile' + s] = h['oris07' + t]
    H.J = {k: np.array(v, float) for k, v in J.items()}; H.mid = {s: H.head['finger3-1.' + s].copy() for s in 'LR'}
    e, m, top = H.J['eyeL'], H.J['smileL'][1], H.v[np.unique(H.f[H.groups == 'body']), 1].max(); kx, ku, kd = REF['eye'][0] / e[0], (REF['top'] - REF['eye'][1]) / (top - e[1]), (REF['eye'][1] - REF['mouth']) / (e[1] - m); kz = (kx + ku + kd) / 3; E = REF['eye']
    # 얼굴과 머리선을 그리는 기준 자리. 얼굴 비율이 달라도 같은 수식을 쓴다
    H.face = Face(e, E, kx, ku, kd, kz); H.canon, H.real = H.face.canon, H.face.real
    print('얼굴 비율', kx, ku, kd); return H
