"""python build.py [단계]  → games/blue-room/public/assets/rider/* 와 src/view/rider-rig.ts. 단계: 0 모양, 1 텍스처"""
import json, os, pickle, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + '/../..'); sys.path[:0] = [HERE, ROOT + '/asset-studio/pipeline']
import bpy
from PIL import Image
import board, body, glb, rig, sheet

OUT = ROOT + '/games/blue-room/public/assets/rider'; RIG = ROOT + '/games/blue-room/src/view/rider-rig.ts'; CACHE = os.environ.get('CHAR_CACHE', os.path.expanduser('~/.cache/blue-room-rider')); BOARD_BONES = ['board']


def main(stage):
    os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True); c = CACHE + '/shape.pkl'
    if stage <= 0 or not os.path.exists(c):
        H = rig.surfer(); P = body.build(H); corner = sheet.pack(P); g = sheet.merge(P, corner); B = board.shape(); pickle.dump((H, g, corner, B), open(c, 'wb'))
    H, g, corner, B = pickle.load(open(c, 'rb')); v, n, uv, tri = B; print('몸', len(g['tri']), '보드', len(tri), '정점', len(g['v']))
    glb.write(ROOT + '/games/blue-room/src/view/rider.glb', [('body', g), ('board', dict(v=v, n=n, uv=uv, tri=tri, W=np.eye(len(rig.BONES))[np.zeros(len(v), int)]))], rig.BONES, H.J)
    # 발바닥: 기본 자세에서 뒤꿈치, 앞꿈치, 발가락 끝이 닿는 점
    foot = g['v'][(g['part'] == g['names'].index('foot')) & (g['mir'] == 0)]; low = foot[foot[:, 1] < .012]; f4 = lambda a: [round(float(x), 5) for x in a]; xs = np.linspace(-.925, .925, 38)
    data = dict(bones=rig.BONES, joints={b: f4(H.J[b]) for b in rig.BONES}, curl={s: f4(H.curl[s]) for s in 'LR'}, mid={s: f4(H.mid[s]) for s in 'LR'}, hair={k: [f4(p) for p in v] for k, v in H.hair.items()}, sole=dict(heel=f4([low[:, 0].mean(), 0, low[:, 2].min()]), ball=f4([H.J['toeL'][0], 0, H.J['toeL'][2]]), tip=f4([low[:, 0].mean(), 0, low[:, 2].max()]), y=round(float(foot[:, 1].min()), 5)),
                board=dict(length=board.L, x0=-.925, step=round(float(xs[1] - xs[0]), 6), deck=f4(board.deck(xs)), half=f4(board.outline(xs)), bottom=f4(board.rocker(xs) - board.half_thick(xs))))
    open(RIG, 'w').write('// asset-studio/surf/build.py가 만든 파일. 손으로 고치지 않는다.\nexport interface RiderRig { bones: string[]; joints: Record<string, number[]>; curl: Record<string, number[]>; mid: Record<string, number[]>; hair: Record<string, number[][]>; sole: { heel: number[]; ball: number[]; tip: number[]; y: number }; board: { length: number; x0: number; step: number; deck: number[]; half: number[]; bottom: number[] } }\nexport const RIG: RiderRig = ' + json.dumps(data, separators=(',', ':')) + ';\n')
    if os.path.exists(HERE + '/paint.py'):
        import paint; paint.rider(H, g, corner, OUT, CACHE, stage); paint.board(B, OUT)
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in sorted(os.listdir(OUT))}, 'KB')


if __name__ == '__main__': main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
