"""편집표(shots.EDIT)를 자막·소리용 timeline.json으로 내보낸다."""
import json, os, scene as S, shots as X
CU = {'dig': (.5, 0), 'pile': (3.1, 0), 'raft': (4.9, 0), 'deck': None, 'lift': None, 'glass': (14.82, 0), 'weld': (21.9, 0)}; out = []
for F, n in ((X.Deck.F, 'deck'), (X.Lift.F, 'lift')):
    a, b = 5.8, 20.
    for _ in range(50): m = (a+b)/2; a, b = (m, b) if S.floors(m) < F else (a, m)
    CU[n] = (a, 0)
for i in range(X.FRAMES):
    k, name, u, t = X.locate(i); t = CU[name][0]+u*.02 if t is None else t; h = 0 if t < S.T_UP else S.height(t)
    out.append(dict(k=k, name=name, u=round(u, 4), t=round(t, 4), h=round(h, 2), n=X.EDIT[k][1]))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'timeline.json'), 'w'), separators=(',', ':')); print(X.DUR, X.FRAMES, [(e['name'], e['t'], e['h']) for i, e in enumerate(out) if not i or out[i-1]['k'] != e['k']])
