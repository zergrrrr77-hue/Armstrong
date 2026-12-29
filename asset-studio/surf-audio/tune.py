"""Checks that every pitched instrument plays the note it was asked for (cents of error)."""
from band import *
r = rng('tune')
for name, f in dict(rhodes=rhodes, nylon=nylon, twang=twang, bass=fingerbass, sub=subbass, whistle=whistle, glass=glass, organ=organ, synth=lambda r, m, d, v: synth(r, m, d, v, 2500)).items():
    row = []
    for m in ((33, 40, 45) if 'bass' in name or name == 'sub' else (52, 64, 76)):
        x = f(r, m, 1.5, .8).sum(0)[secs(.1):secs(1.5)]; X = np.abs(np.fft.rfft(x * np.hanning(len(x)), 2 ** 19)); q = np.fft.rfftfreq(2 ** 19, 1 / SR); w = np.abs(np.log2(q[1:] / midi(m))) < .08
        k = np.argmax(X[1:] * w) + 1; row.append(1200 * np.log2(q[k] / midi(m)))
    print(f'{name:8s}', ' '.join(f'{c:+6.1f}' for c in row))
