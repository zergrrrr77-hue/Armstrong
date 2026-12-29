"""Read what render.mjs wrote and print loudness, peaks, spectra, phone audibility, clicks and loop seams:  python measure.py <folder>"""
import json, sys
from water import *
D = Path(sys.argv[1]); load = lambda n: np.fromfile(D / f'{n}.f32', '<f4').reshape(-1, 2).T.astype(float); notes = json.loads((D / 'notes.json').read_text())
B = (45, 90, 180, 355, 710, 1400, 2800, 5600, 11200, 20000)
peak = lambda x: 20 * np.log10(np.abs(x).max() + 1e-9)
def octaves(x):
    X = np.sum(np.abs(np.fft.rfft(x)) ** 2, 0); f = np.fft.rfftfreq(x.shape[1], 1 / SR); v = np.array([10 * np.log10(X[(f >= a) & (f < b)].sum() + 1e-12) for a, b in zip(B, B[1:])]); return v - v.max()
phone = lambda x: np.stack([lp(hp(c, 330, 4), 9000, 2) for c in x])  # what a small speaker can reproduce
show = lambda v: ' '.join(f'{a:4.0f}' for a in v)
print('octave bands from', B[:-1]); print(f"\n{'cue':10s} {'LUFS':>6s} {'phone':>6s} {'peak':>6s} {'-20dB ms':>8s}  octaves")
x = load('cues')
for i, n in enumerate(notes['order']):
    y = x[:, secs(i * 3 + .05):secs(i * 3 + 2.95)]; l = loudness(y, .1); s = loudness(y, .02); k = s.argmax(); d = np.nonzero(s[k:] < s.max() - 20)[0]
    print(f'{n:10s} {l.max():6.1f} {punch(phone(y)):6.1f} {peak(y):6.1f} {d[0] / 48 if len(d) else -1:8.0f}  {show(octaves(y))}')
x = load('scale'); f0 = []
for i in range(11):
    y = x[:, secs(i + .15):secs(i + .6)].sum(0); X = np.abs(np.fft.rfft(y * np.hanning(len(y)), 2 ** 18)); f0.append(69 + 12 * np.log2(X.argmax() * SR / 2 ** 18 / 440))
print('score steps (midi):', ' '.join(f'{v:.2f}' for v in f0))
print(f"\n{'bed':10s} {'LUFS':>6s} {'phone':>6s} {'peak':>6s} {'L/R corr':>8s}  octaves")
for n in notes['beds']:
    y = load('bed_' + n)[:, secs(2):]; print(f'{n:10s} {integrated(y):6.1f} {integrated(phone(y)):6.1f} {peak(y):6.1f} {np.corrcoef(y)[0, 1]:8.2f}  {show(octaves(y))}' if np.abs(y).max() > 1e-6 else f'{n:10s} silent')
print(f"\n{'scene':18s} {'LUFS':>6s} {'phone':>6s} {'peak':>6s} {'crest':>6s} {'corr':>5s} {'MB':>5s}  octaves")
man = json.loads((Path(__file__).parents[2] / 'games/blue-room/src/audio-manifest.json').read_text())['music']
for n in [f'music_{s}_{p}' for s in man for p in ('title', 'ride', 'flow', 'result')] + [f'change_{s}' for s in man] + ['ride_dawn', 'ride_noon', 'ride_night', 'rate44', 'dense', 'flip', 'missing']:
    y = load(n)
    if np.abs(y).max() < 1e-6: print(f'{n:18s} silent'); continue
    print(f"{n:18s} {integrated(y):6.1f} {integrated(phone(y)):6.1f} {peak(y):6.2f} {peak(y) - 10 * np.log10(np.mean(y ** 2)):6.1f} {np.corrcoef(y)[0, 1]:5.2f} {notes[n]['memory'] / 1e6:5.1f}  {show(octaves(y))}")
print('\nloop seams: click energy above 8 kHz in 4 ms around the join against the median of 200 other places; second pass against first')
for s in man:
    for p in ('title', 'ride', 'result'):
        y = load(f'music_{s}_{p}'); N = secs(man[s][p]['length']); j = N + secs(.03); h = np.stack([hp(c, 8000, 4) for c in y]) ** 2; w = secs(.002); e = lambda i: h[:, i - w:i + w].sum(); r = np.random.default_rng(0)
        q = [e(i) for i in r.integers(secs(2), y.shape[1] - secs(1), 200)]; a = y[:, secs(1.03):secs(3.5)]; b = y[:, N + secs(1.03):N + secs(3.5)]; m = min(a.shape[1], b.shape[1])
        print(f'{s:6s}{p:7s} join {10 * np.log10(e(j) / np.median(q)):+5.1f} dB, loudest place {10 * np.log10(max(q) / np.median(q)):+5.1f} dB; repeat error {10 * np.log10(np.mean((b[:, :m] - a[:, :m]) ** 2) / np.mean(a[:, :m] ** 2)):.0f} dB')
if '--plot' in sys.argv:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    for n in ('ride_dawn', 'ride_noon', 'ride_night', 'cues', 'change_night', 'flip'):
        y = load(n); fig, ax = plt.subplots(2, 1, figsize=(18, 9)); t = np.arange(0, y.shape[1], 2400) / SR; ax[0].plot(t, loudness(y, .1)[:y.shape[1]:2400][:len(t)], lw=.8); ax[0].plot(t, loudness(y, .4)[:y.shape[1]:2400][:len(t)]); ax[0].set_ylim(-50, -5); ax[0].set_xlim(0, t[-1]); ax[0].grid()
        ax[1].specgram(y.mean(0) + 1e-9, NFFT=2048, noverlap=1024, Fs=SR, vmin=-130, vmax=-45); ax[1].set_yscale('log'); ax[1].set_ylim(40, 20000); plt.tight_layout(); plt.savefig(D / f'{n}.png', dpi=55); plt.close()
