"""Read what mixtest.mjs rendered and print loudness, peaks, masking and seam figures; saves spectrograms beside the files."""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from dsp import *

D = Path(sys.argv[1]); load = lambda n: np.fromfile(D / f'{n}.f32', '<f4').reshape(-1, 2).T.astype(float)
peak = lambda x: 20 * np.log10(np.abs(x).max() + 1e-9)
BANDS = ((60, 200), (200, 600), (600, 1500), (1500, 4000), (4000, 10000))


def bands(x):
    X = np.sum(np.abs(np.fft.rfft(x)) ** 2, 0); f = np.fft.rfftfreq(x.shape[1], 1 / SR)
    return np.array([10 * np.log10(X[(f >= a) & (f < b)].sum() / x.shape[1] ** 2 + 1e-15) for a, b in BANDS])


off, on = load('events_off'), load('events_fight2'); names = json.loads((D / 'events.json').read_text()); bed = on[:, secs(1.5):secs(3)]
print(f'music bed under events: {integrated(on[:, :secs(3)]):.1f} LUFS')
print(f"{'event':18s} {'100ms LUFS':>10s} {'no lows':>8s} {'peak dB':>8s} {'attack ms':>9s} {'-20 dB ms':>9s}  over music in {BANDS} Hz")
for i, n in enumerate(names):
    a = secs(3 + 4 * i); x = off[:, a:a + secs(3.6)]; l = loudness(x, .1); s = loudness(x, .02); k = s.argmax()
    env = np.abs(x).max(0); start = np.nonzero(env > .02 * env.max())[0][0]; att = (np.nonzero(env > .7 * env.max())[0][0] - start) / 48; dec = np.nonzero(s[k:] < s.max() - 20)[0]
    w = slice(max(0, l.argmax()), l.argmax() + secs(.1)); snr = bands(x[:, w]) - bands(bed)
    small = np.stack([hp(c, 250, 4) for c in x])  # laptop speakers
    print(f'{n:18s} {l.max():10.1f} {punch(small):8.1f} {peak(x):8.1f} {att:9.1f} {dec[0] / 48 if len(dec) else -1:9.0f}  ' + ' '.join(f'{v:+5.0f}' for v in snr))
f = load('fight'); print(f"\nfight {f.shape[1] / SR:.0f} s: {integrated(f):.1f} LUFS, peak {peak(f):.2f} dB, samples at full scale {(np.abs(f) >= .9999).sum()}")
d = load('dense'); print(f'dense pile-up: peak {peak(d):.2f} dB, over full scale {(np.abs(d) > 1).sum()} samples')
m = load('all_missing'); print(f'all files missing: peak {peak(m):.1f} dB (backup tones)')
for n in ('title', 'fight1', 'fight2'):
    x = load(f'loop_{n}'); N = round(json.loads((Path(__file__).parents[2] / 'games/ashen-edge/src/audio-manifest.json').read_text())['music'][n]['loopEnd'] * SR) - secs(.25)
    j = N + secs(.01)  # playback starts 10 ms after the request
    k = secs(.02); a, b = x[:, j - k:j + k], x[:, j:j + secs(5)]; first = x[:, secs(.01):secs(5.01)]
    q = slice(secs(1.3), None)
    print(f'loop {n}: largest step at the join {np.abs(np.diff(a[:, k - 96:k + 96])).max():.4f}, nearby {np.abs(np.diff(a)).max():.4f}; second pass against first {10 * np.log10(np.mean((b[:, q] - first[:, q]) ** 2) / np.mean(first[:, q] ** 2)):.0f} dB')
for n, x in (('fight', f), ('transitions', load('transitions')), ('events_off', off)):
    fig, ax = plt.subplots(2, 1, figsize=(20, 10)); t = np.arange(x.shape[1]) / SR
    ax[0].plot(t[::60], np.abs(x).max(0)[:len(t) // 60 * 60 + 60:60], lw=.4); ax[0].plot(np.arange(0, x.shape[1], 4800) / SR, db(loudness(x, .4)[:x.shape[1]:4800] + 3), 'r', lw=.8); ax[0].set_xlim(0, t[-1])
    ax[1].specgram(x.mean(0), NFFT=2048, noverlap=1024, Fs=SR, vmin=-130, vmax=-45); ax[1].set_yscale('log'); ax[1].set_ylim(40, 20000); plt.tight_layout(); plt.savefig(D / f'{n}.png', dpi=60); plt.close()
