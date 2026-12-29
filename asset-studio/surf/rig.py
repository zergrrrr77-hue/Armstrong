"""서퍼의 몸: MakeHuman(CC0) 인체를 게임용 뼈대로 옮긴다. 좌표는 glTF와 같다(+Y 위, +Z 앞, +X 캐릭터의 왼쪽, m)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
from human import Human

M = 'macrodetails/'
TARGETS = {
    M + 'caucasian-female-young': .45, M + 'asian-female-young': .35, M + 'african-female-young': .20,
    M + 'universal-female-young-averagemuscle-averageweight': .45, M + 'universal-female-young-maxmuscle-averageweight': .40, M + 'universal-female-young-averagemuscle-minweight': .15,
    M + 'proportions/female-young-averagemuscle-averageweight-idealproportions': .55,
    'breast/female-young-averagemuscle-averageweight-mincup-averagefirmness': .75,
    'torso/torso-vshape-incr': .25, 'neck/neck-scale-horiz-decr': .15,
    'mouth/mouth-angles-up': .35, 'mouth/mouth-scale-horiz-incr': .15, 'chin/chin-width-decr': .15, 'cheek/l-cheek-bones-incr': .35, 'cheek/r-cheek-bones-incr': .35,
    'eyes/l-eye-scale-incr': .30, 'eyes/r-eye-scale-incr': .30, 'nose/nose-scale-horiz-decr': .25, 'nose/nose-point-up': .15, 'eyebrows/eyebrows-angle-up': .2, 'head/head-oval': .3,
}
HEIGHT = 1.72
SIDE = ('clav', 'delt', 'upper', 'elbow', 'fore', 'wrist', 'hand', 'fa', 'fb', 'pa', 'pb', 'ta', 'tb', 'glute', 'thigh', 'knee', 'shin', 'foot', 'toe')
FACE = ('jaw', 'lidL', 'lidR', 'browL', 'browR', 'smileL', 'smileR', 'eyeL', 'eyeR')
HAIR = ('pony1', 'pony2', 'pony3', 'pony4', 'lockL1', 'lockL2', 'lockR1', 'lockR2')
BONES = ['hips', 'spine', 'chest', 'neck', 'head'] + [b + s for s in 'LR' for b in SIDE] + list(FACE) + list(HAIR)
BI = {b: i for i, b in enumerate(BONES)}


def _map(n):
    s = n[-1] if n[-2:] in ('.L', '.R') else ''; b = n[:-2] if s else n
    fixed = {'root': {'hips': 1}, 'pelvis': {'hips': .75, 'glute' + s: .25}, 'spine05': {'hips': .6, 'spine': .4}, 'spine04': {'hips': .15, 'spine': .85}, 'spine03': {'spine': .55, 'chest': .45}, 'spine02': {'chest': 1}, 'spine01': {'chest': 1}, 'breast': {'chest': 1},
             'neck01': {'chest': .3, 'neck': .7}, 'neck02': {'neck': 1}, 'neck03': {'neck': .5, 'head': .5}, 'clavicle': {'clav' + s: 1}, 'shoulder01': {'clav' + s: .55, 'delt' + s: .45},
             'upperarm01': {'delt' + s: .6, 'upper' + s: .4}, 'upperarm02': {'upper' + s: 1}, 'lowerarm01': {'fore' + s: 1}, 'lowerarm02': {'wrist' + s: 1},
             'upperleg01': {'glute' + s: .55, 'thigh' + s: .45}, 'upperleg02': {'thigh' + s: 1}, 'lowerleg01': {'shin' + s: 1}, 'lowerleg02': {'shin' + s: 1}, 'foot': {'foot' + s: 1},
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
        J['glute' + s] = J['thigh' + s] = h['upperleg01' + t]; J['knee' + s] = J['shin' + s] = h['lowerleg01' + t]; J['foot' + s] = h['foot' + t]; J['toe' + s] = h['toe2-1' + t]
        J['eye' + s] = J['lid' + s] = h['eye' + t]; J['brow' + s] = h['oculi01' + t]; J['smile' + s] = h['oris07' + t]
    H.J = {k: np.array(v, float) for k, v in J.items()}; H.mid = {s: H.head['finger3-1.' + s].copy() for s in 'LR'}
    return H
