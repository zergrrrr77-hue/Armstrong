"""
The score, in D minor. One eight-bar theme runs through everything:
  D.F E A | Bb-- C | D.F G E | A--- | A.Bb G D | Eb-- D | F.E D C# | D
Its cell is a rise of a third that slips back a step, falls a fifth and leans up a semitone.
Loops are rendered into a circular buffer, so tails that cross the end already sound at the start.
"""
import numpy as np
from scipy import signal
from dsp import *
from instruments import *

THEME = [(0, 1.5, 62), (1.5, .5, 65), (2, 1, 64), (3, 1, 57), (4, 3, 58), (7, 1, 60), (8, 1.5, 62), (9.5, .5, 65), (10, 1, 67), (11, 1, 64), (12, 4, 69),
         (16, 1.5, 69), (17.5, .5, 70), (18, 1, 67), (19, 1, 62), (20, 3, 63), (23, 1, 62), (24, 1.5, 65), (25.5, .5, 64), (26, 1, 62), (27, 1, 61), (28, 4, 62)]
# chord: bass, then an upper voicing
CH = {'Dm': (38, (57, 62, 65)), 'Bb': (34, (58, 62, 65)), 'C': (36, (55, 60, 64)), 'F': (41, (57, 60, 65)), 'Gm': (43, (58, 62, 67)), 'Eb': (39, (58, 63, 67)),
      'A': (33, (57, 61, 64)), 'Asus': (33, (57, 62, 64)), 'F/A': (33, (57, 60, 65)), 'Dm/F': (41, (57, 62, 69)), 'Bb/D': (38, (58, 62, 65)), 'Gm/D': (38, (58, 62, 67)), 'Eb/D': (38, (58, 63, 67)),
      'Fm': (41, (56, 60, 65)), 'Db': (37, (56, 61, 65)), 'Ab': (32, (56, 60, 63)), 'Bbm': (34, (58, 61, 65)), 'Gb': (42, (58, 61, 66)), 'D': (38, (57, 62, 66)), 'G': (43, (59, 62, 67))}
THEME_CH = ['Dm', 'Bb', 'C', 'F', 'Gm', 'Eb', 'A', 'Dm']


class Score:
    def __init__(self, name, bpm, bars, tail_s=0., rubato=0.):
        self.r = rng(name); self.beat = 60 / bpm; self.beats = bars * 4; self.loop = tail_s == 0
        self.n = round(self.beats * self.beat * SR) + secs(tail_s); self.tracks = {}; self.rubato = rubato

    def when(self, beat):
        """Phrase-level breathing: each four bars leans forward, then settles. Zero at the loop point."""
        return beat * self.beat - self.rubato * np.sin(2 * np.pi * beat / 16) * self.beat

    def add(self, track, x, beat, gain=1., human=.007):
        buf = self.tracks.setdefault(track, np.zeros((2, self.n)))
        i = round((self.when(beat) + self.r.normal(0, human)) * SR)
        if self.loop:
            i %= self.n
            while x.shape[1]:
                k = min(self.n - i, x.shape[1]); buf[:, i:i + k] += x[:, :k] * gain; x = x[:, k:]; i = 0
        else:
            i = max(0, i); k = min(self.n - i, x.shape[1]); buf[:, i:i + k] += x[:, :k] * gain

    def line(self, track, play, notes, at=0., up=0, v=.7, legato=1.03, contour=True, **kw):
        """A phrase shaped by hand: louder toward its high notes and downbeats, never twice the same."""
        ps = [p for *_, p in notes]; lo, hi = min(ps), max(ps); prev = None
        for b, d, p in notes:
            vel = v * (1 + (.16 * ((p - lo) / max(1, hi - lo) - .5) + (.05 if b % 4 == 0 else 0) if contour else 0)) * self.r.uniform(.95, 1.05)
            k = dict(kw)
            if k.pop('port', False) and prev is not None and abs(prev - p) > 2: k['slide'] = prev + up
            self.add(track, play(self.r, p + up, d * self.beat * legato, min(1, vel), **k), at + b); prev = p

    def eq(self, x, curve):
        """Minimum-phase filter applied around the loop."""
        n = x.shape[1]; m = 32768; g = np.maximum(curve(np.fft.rfftfreq(m, 1 / SR)), 1e-4)
        c = np.fft.irfft(np.log(g)); c[1:m // 2] *= 2; c[m // 2 + 1:] = 0
        return self.conv(x, np.fft.irfft(np.exp(np.fft.rfft(c)))[None, :m // 2].repeat(2, 0))

    def conv(self, x, ir):
        if not self.loop: return np.stack([signal.fftconvolve(x[c], ir[c])[:self.n] for c in (0, 1)])
        w = np.zeros((2, self.n)); w[:, :ir.shape[1]] = ir[:, :self.n]
        return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(w), self.n)

    def mix(self, levels, lufs):
        """levels: track -> (loudness of that stem in LUFS, reverb, body filter). Then room, a pocket for steel and glue."""
        hall = abbey(); dry = np.zeros((2, self.n)); send = np.zeros((2, self.n)); self.stems = {}
        for name, x in self.tracks.items():
            level, rev, body = levels[name]
            if body: x = self.eq(x, body)
            x = x * db(level - integrated(x)); self.stems[name] = x
            dry += x; send += x * rev
        y = dry + self.conv(send, hall)
        y = self.eq(y, lambda f: (1 - .30 * np.exp(-(np.log2(np.maximum(f, 1) / 3000) / .9) ** 2)) * (1 - .18 * np.exp(-(np.log2(np.maximum(f, 1) / 300) / .8) ** 2)) * f ** 2 / (f ** 2 + 32 ** 2) * (1 + .55 * f ** 2 / (f ** 2 + 1100 ** 2)) / (1 + .25 * np.exp(-(np.log2(np.maximum(f, 1) / 170) / .7) ** 2)))
        pad = secs(4) if self.loop else 0
        z = np.concatenate([y[:, -pad:], y], 1) if pad else y  # run the compressor in before the loop starts
        z = z * db(-17 - integrated(z)); lvl = np.sqrt(signal.lfilter([1 - np.exp(-1 / (.03 * SR))], [1, -np.exp(-1 / (.03 * SR))], np.mean(z ** 2, 0)) + 1e-9)
        gain = np.minimum(1, (lvl / db(-15)) ** -.45); gain = signal.lfilter([1 - np.exp(-1 / (.05 * SR))], [1, -np.exp(-1 / (.05 * SR))], gain)
        z = z * gain; z = z * db(lufs - integrated(z))
        z = limit(z, db(-1.5)); return z[:, pad:]


def limit(x, top):
    """Look-ahead peak limiter."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    g = np.minimum(1, top / np.maximum(np.abs(x).max(0), 1e-9)); w = secs(.008)
    return x * uniform_filter1d(minimum_filter1d(g, w * 2 + 1), w)


def pads(s, track, play, chords, at, v, up=0, each=1, voicesof=slice(None), **kw):
    """Held chords, one entry per bar (or `each` bars); repeated chords are tied."""
    k = 0
    while k < len(chords):
        n = 1
        while k + n < len(chords) and chords[k + n] == chords[k] and n < 2: n += 1
        for p in CH[chords[k]][1][voicesof]: s.add(track, play(s.r, p + up, 4 * n * each * s.beat * 1.02, v * s.r.uniform(.9, 1.08), **kw), at + k * 4 * each, human=.015)
        k += n


def bassline(s, chords, at, v, d=4, up=0, **kw):
    for k, c in enumerate(chords): s.add('bass', bowed(s.r, CH[c][0] + up, d * s.beat * .98, v, 6, width=.3, **kw), at + 4 * k)


def title():
    s = Score('title', 64, 20, rubato=.10)
    A = ['Dm', 'Bb/D', 'Gm/D', 'Asus']; C = ['Bb', 'F/A', 'Gm', 'Dm/F', 'Eb', 'Gm', 'Asus', 'Dm']
    all_ = A + THEME_CH + C
    for k, c in enumerate(all_):  # harp: a slow broken chord that never lands twice alike
        b, u = CH[c]; seq = (b + 12, u[0], u[1], u[2], u[1] + 12 if k % 2 else u[0] + 12, u[2], u[1], u[0])
        for j, p in enumerate(seq):
            if j == 7 and k % 4 == 3: continue
            s.add('harp', harp(s.r, p, 3.2, (.62 if j == 0 else .42) * s.r.uniform(.85, 1.12), s.r.uniform(-.35, .35)), 4 * k + j / 2, human=.014)
    for b in (0, 32, 48): s.add('bell', bell(s.r, 62, .8 if b != 32 else .5), b)
    bassline(s, all_, 0, .42)
    pads(s, 'choir_oo', voices, A, 0, .5); pads(s, 'choir_oo', voices, THEME_CH, 16, .34, voicesof=slice(0, 2))
    s.line('solo', bowed, THEME, 16, -12, .72, size=1, solo=True, port=True)
    V = [(0, 3, 74), (3, 1, 72), (4, 1.5, 69), (5.5, .5, 72), (6, 2, 65), (8, 2, 70), (10, 1, 69), (11, 1, 67), (12, 3, 69), (15, 1, 65), (16, 1.5, 67), (17.5, .5, 70), (18, 1, 69), (19, 1, 67), (20, 3, 74), (23, 1, 70), (24, 2, 69), (26, 1, 69), (27, 1, 64), (28, 4, 62)]
    s.line('violins', bowed, V, 48, 0, .55, size=12)
    for k, c in enumerate(C):
        v = (.42, .5, .55, .6, .66, .66, .55, .4)[k]
        for p in CH[c][1][:2]: s.add('violas', bowed(s.r, p, 4 * s.beat, v, 8), 48 + 4 * k, human=.012)
        for p in CH[c][1]: s.add('choir_ah', voices(s.r, p, 4 * s.beat, v * .9), 48 + 4 * k, human=.02)
    s.line('horns', brass, [(0, 1.5, 62), (1.5, .5, 65), (2, 1, 64), (3, 1, 57), (4, 4, 58)], 64, -0, .42, size=3)
    for b, v in ((47, .3), (48, .5), (64, .45), (65.5, .28), (79, .25)): s.add('drums', taiko(s.r, 58, v, 2, 2.2, .2), b)
    return s, s.mix({'harp': (-26, .5, None), 'bell': (-33, .9, None), 'bass': (-26, .35, cello_body), 'choir_oo': (-29, 1., vowel('oo')), 'solo': (-20.5, .55, cello_body),
                     'violins': (-23, .6, violin_body), 'violas': (-27, .5, cello_body), 'choir_ah': (-28, 1., vowel('oh')), 'horns': (-27, .8, brass_body), 'drums': (-31, .8, None)}, -19)


def ostinato(s, chords, at, v, pattern, step, accents, track='celli', up=0, size=6):
    for k, c in enumerate(chords):
        b, u = CH[c]; third = u[2] if c in ('Dm', 'C', 'Bb', 'Bbm') else u[0]
        root = b if b >= 36 else b + 12; pc = [(p - root) % 12 for p in u]
        t3 = next((q for q in pc if q in (3, 4)), 3); T = {'r': 0, 'R': 12, '5': 7, '4': 5, '2': 2, '3': t3, 'l': -5, 'X': 12 + t3, 'Y': 14, 'b': 1}
        for j, q in enumerate(pattern[k % len(pattern)]):
            if q == '.': continue
            acc = j in accents
            s.add(track, bowed(s.r, root + T[q] + up, step * s.beat * .55, min(1, v * (1.25 if acc else .82) * s.r.uniform(.9, 1.1)), size, 'spicc', width=.4), at + 4 * k + j * step, human=.005)


def fight1():
    s = Score('fight1', 100, 32)
    B = ['Bb', 'C', 'Dm', 'Dm', 'Gm', 'Eb', 'A', 'A']; D = ['Dm', 'Eb/D', 'Dm', 'A']; last = THEME_CH[:7] + ['Dm']
    bars = ['Dm', 'Dm', 'Bb', 'Dm'] + THEME_CH + B + D + last
    P1 = ['rR5rR35R', 'rR5r3253']; quiet = ['r.5r..5.']
    ostinato(s, bars[:4], 0, .55, P1, .5, (0, 3, 6)); ostinato(s, bars[4:12], 16, .62, P1, .5, (0, 3, 6)); ostinato(s, bars[12:20], 48, .72, P1, .5, (0, 3, 6))
    ostinato(s, bars[20:24], 80, .45, quiet, .5, (0, 3)); ostinato(s, bars[24:], 96, .82, P1, .5, (0, 3, 6))
    ostinato(s, bars[24:], 96, .55, ['rr5r33rr55rr3355'], .25, (0, 6, 12), 'violas', 12, 6)
    for k, c in enumerate(bars):  # basses lean on 3+3+2
        for b, d in (((0, 1.4), (1.5, 1.4), (3, .9)) if not 20 <= k < 24 else ((0, 3.8),)):
            s.add('bass', bowed(s.r, CH[c][0], d * s.beat * .9, .7 if k < 24 else .85, 6, width=.3), 4 * k + b)
    s.line('brass', brass, THEME, 16, -12, .66); s.line('brass', brass, THEME, 16, 0, .56, size=3); s.line('brass', brass, THEME, 96, -12, .86); s.line('brass', brass, THEME, 96, 0, .7, size=3)
    V = [(0, 2, 77), (2, 2, 74), (4, 2, 79), (6, 2, 76), (8, 3, 81), (11, 1, 77), (12, 4, 74), (16, 2, 82), (18, 1, 81), (19, 1, 79), (20, 2, 79), (22, 2, 75), (24, 3, 76), (27, 1, 77), (28, 2, 76), (30, 2, 73)]
    s.line('violins', bowed, V, 48, 0, .66, size=12); s.line('violins', bowed, V, 48, -12, .5, size=8)
    s.line('violins', bowed, THEME, 96, 12, .74, size=12)
    s.line('solo', bowed, [(0, 1.5, 62), (1.5, .5, 65), (2, 1, 64), (3, 1, 57), (4, 4, 58), (8, 1.5, 62), (9.5, .5, 65), (10, 1, 69), (11, 1, 68), (12, 4, 69)], 80, -12, .72, size=1, solo=True, port=True)
    pads(s, 'choir', voices, B, 48, .55); pads(s, 'choir', voices, last, 96, .72)
    for c, b in zip(('Eb', 'A'), (84, 92)):
        for p in CH[c][1]: s.add('trem', bowed(s.r, p + 12, 4 * s.beat, .4, 8, 'trem'), b)
    for k in range(32):
        soft = 20 <= k < 24; g = .42 if k < 4 else .4 if soft else .62 if k < 24 else .8
        for b, v in ((0, 1.), (1.5, .72), (3, .8)):
            if soft and b: continue
            s.add('taiko', taiko(s.r, 62 if b == 0 else 74, min(1, g * v * s.r.uniform(.92, 1.08))), 4 * k + b, human=.006)
        for j in range(16):  # frame drums talk between the strokes
            if j in (0, 6, 12) or s.r.random() < (.62 if soft else .38): continue
            s.add('frame', frame(s.r, g * (.75 if j % 4 == 2 else .45) * s.r.uniform(.8, 1.2), s.r.choice((1, 1, 1.12)), s.r.uniform(-.5, .5)), 4 * k + j / 4, human=.006)
        if k % 8 == 7:  # fill
            for j, v in enumerate((.35, .42, .5, .6, .7, .85)): s.add('taiko', taiko(s.r, (88, 88, 80, 80, 70, 64)[j], v * (g + .2), 2, 1.1), 4 * k + 2.5 + j / 4)
    for b in (0, 48, 96): s.add('bell', bell(s.r, 50, .7), b)
    return s, s.mix({'celli': (-23, .22, cello_body), 'violas': (-29, .25, cello_body), 'bass': (-25, .2, cello_body), 'brass': (-21, .5, brass_body), 'violins': (-24, .5, violin_body), 'solo': (-21, .6, cello_body),
                     'choir': (-26, .9, vowel('ah')), 'trem': (-30, .6, violin_body), 'taiko': (-20, .3, None), 'frame': (-29, .3, None), 'bell': (-33, .8, None)}, -17)


def fight2():
    s = Score('fight2', 125, 40); up = 3
    M = ['Dm', 'Dm', 'Bb', 'Bb', 'Eb', 'Eb', 'A', 'A']; K = ['Dm', 'Eb/D', 'Bbm', 'C']; F_ = ['Fm', 'Db', 'Eb', 'Ab', 'Bbm', 'Gb', 'C', 'A']; last = THEME_CH[:7] + ['A']
    bars = ['Dm'] * 4 + THEME_CH + M + K + F_ + last
    cell = ['rr32ll32rr32r5R5', 'rr32ll32RR53r2b2']  # the theme's own cell at sixteenths
    for a, b, v in ((0, 4, .6), (4, 12, .72), (12, 20, .82), (24, 32, .85), (32, 40, .92)): ostinato(s, bars[a:b], a * 4, v, cell, .25, (0, 4, 6, 10, 12), size=5)
    ostinato(s, bars[20:24], 80, .55, ['r...r...r...r.5.'], .25, (0,))
    ostinato(s, bars[12:20], 48, .6, ['R.R3R.R5R.R3XY35'], .25, (0, 6, 12), 'violas', 12, 6); ostinato(s, bars[32:], 128, .72, cell, .25, (0, 6, 12), 'violas', 12, 6)
    for k, c in enumerate(bars):
        for b, d in (((0, .7), (1, .4), (1.5, .9), (2.5, .4), (3, .9)) if not 20 <= k < 24 else ((0, 3.9),)): s.add('bass', bowed(s.r, CH[c][0], d * s.beat * .9, .85, 6, width=.3), 4 * k + b, human=.005)
    s.line('brass', brass, THEME, 16, -12, .84); s.line('brass', brass, THEME, 16, 0, .66, size=3)
    T3 = THEME[:-1] + [(28, 2, 62), (30, 2, 61)]
    s.line('brass', brass, T3, 96, up - 12, .88); s.line('brass', brass, THEME[:-1] + [(28, 4, 57)], 128, -12, .97, size=5); s.line('brass', brass, THEME[:-1] + [(28, 4, 64)], 128, 0, .82)
    for k, c in enumerate(M):  # hammered chords against the beat
        for b, v in ((0, .9), (1.5, .75), (2.5, .85)):
            for p in CH[c][1]: s.add('stabs', brass(s.r, p, .24, v * s.r.uniform(.92, 1.05), 3), 48 + 4 * k + b)
    H = [(0, 3, 81), (3, 1, 82), (4, 2, 81), (6, 1, 77), (7, 1, 76), (8, 3, 77), (11, 1, 79), (12, 4, 74), (16, 3, 79), (19, 1, 82), (20, 2, 87), (22, 2, 86), (24, 3, 85), (27, 1, 86), (28, 2, 85), (30, 2, 81)]
    s.line('violins', bowed, H, 48, 0, .8, size=12); s.line('violins', bowed, H, 48, -12, .62, size=8)
    s.line('violins', bowed, T3, 96, up + 12, .78, size=12); s.line('violins', bowed, THEME[:-1] + [(28, 4, 69)], 128, 12, .9, size=14)
    for k, c in enumerate(K):
        for p in CH[c][1]: s.add('trem', bowed(s.r, p + 12, 4 * s.beat, .5 + .1 * k, 8, 'trem'), 80 + 4 * k); s.add('choir', voices(s.r, p, 4 * s.beat, .7 + .08 * k, 11), 80 + 4 * k); s.add('choir', voices(s.r, p - 12, 4 * s.beat, .7 + .08 * k, 8), 80 + 4 * k)
    pads(s, 'choir', voices, F_, 96, .7); pads(s, 'choir', voices, last, 128, .85); pads(s, 'choir', voices, last, 128, .6, 12, voicesof=slice(0, 1))
    for k in range(40):
        wide = 20 <= k < 24; g = .62 if k < 4 else .75 if k < 20 else .85 if wide else .84 if k < 32 else .95
        hits = ((0, 1.), (2, .7), (3.5, .5)) if wide else ((0, 1.), (.75, .5), (1.5, .8), (2.5, .85), (3, .6), (3.5, .7))
        for b, v in hits: s.add('taiko', taiko(s.r, 50 if wide else 58 if b == 0 else 76, min(1, g * v * s.r.uniform(.92, 1.08)), 4 if wide else 3, 2.2 if wide else 1.3), 4 * k + b, human=.005)
        if not wide:
            for j in range(16):
                if s.r.random() < .25: continue
                s.add('frame', frame(s.r, g * (.85 if j % 4 == 2 else .5) * s.r.uniform(.8, 1.2), s.r.choice((1, 1.12, 1.26)), s.r.uniform(-.6, .6)), 4 * k + j / 4, human=.005)
        if k in (3, 11, 19, 23, 31, 39):
            for j in range(8): s.add('taiko', taiko(s.r, 92 - 4 * j, (.4 + .07 * j) * (g + .1), 2, .9), 4 * k + 2 + j / 4)
    for b, m in ((0, 50), (48, 50), (80, 38), (88, 38), (96, 41), (128, 50)): s.add('bell', bell(s.r, m, .8), b)
    return s, s.mix({'celli': (-22, .2, cello_body), 'violas': (-27, .22, cello_body), 'bass': (-24.5, .18, cello_body), 'brass': (-20, .45, brass_body), 'stabs': (-24, .5, brass_body), 'violins': (-23, .45, violin_body),
                     'choir': (-23.5, .8, vowel('ah')), 'trem': (-28, .6, violin_body), 'taiko': (-19, .28, None), 'frame': (-28, .25, None), 'bell': (-31, .8, None)}, -16)


def victory():
    """The theme turned to major. Relief more than triumph."""
    s = Score('victory', 72, 5, 4.5)
    mel = [(0, 1.5, 62), (1.5, .5, 66), (2, 1, 64), (3, 1, 57), (4, 3, 59), (7, 1, 61), (8, 1.5, 62), (9.5, .5, 66), (10, 2, 69), (12, 8, 74)]
    s.line('brass', brass, mel, 0, -0, .6, size=4); s.line('violins', bowed, mel, 0, 12, .6, size=12)
    ch = ['D', 'G', 'G', 'D', 'D']
    pads(s, 'choir', voices, ch, 0, .7); pads(s, 'strings', bowed, ch, 0, .55); bassline(s, ['D', 'G', 'G', 'D', 'D'], 0, .55)
    for j, p in enumerate((50, 57, 62, 66, 69, 74, 78, 81)): s.add('harp', harp(s.r, p, 3.5, .5, -.4 + .1 * j), 12 + j / 4)
    for b in (0, 12): s.add('bell', bell(s.r, 62, .8), b)
    for j in range(12): s.add('drums', taiko(s.r, 58, .2 + .035 * j, 2, 1.8, .15), 9 + j / 4)
    s.add('drums', taiko(s.r, 52, .75, 4, 2.4, .3), 12); s.add('drums', taiko(s.r, 52, .6, 4, 2.4, .3), 0)
    return s, s.mix({'brass': (-22, .55, brass_body), 'violins': (-22, .5, violin_body), 'choir': (-24, .7, vowel('ah')), 'strings': (-25, .6, cello_body), 'bass': (-25, .4, cello_body), 'harp': (-27, .7, None), 'bell': (-27, .8, None), 'drums': (-25, .6, None)}, -17.5)


def defeat():
    """The same first bar, but the line keeps sinking and never closes."""
    s = Score('defeat', 58, 4, 4.5)
    s.line('solo', bowed, [(0, 1.5, 62), (1.5, .5, 65), (2, 1, 64), (3, 1, 57), (4, 2, 58), (6, 1, 57), (7, 1, 55), (8, 3, 51), (11, 1, 50), (12, 4, 45)], 0, -12, .7, size=1, solo=True, port=True)
    ch = ['Dm', 'Gm/D', 'Eb/D', 'Dm']
    for k, c in enumerate(ch):
        for p in CH[c][1][:2 if k < 3 else 1]: s.add('choir', voices(s.r, p - (12 if k == 3 else 0), 4 * s.beat, .55 - .08 * k), 4 * k); s.add('strings', bowed(s.r, p - 12, 4 * s.beat, .5 - .07 * k, 8), 4 * k)
    bassline(s, ch, 0, .5)
    for b in (0, 8): s.add('bell', bell(s.r, 50, .8, 8), b)
    for b, v in ((0, .7), (8, .4), (12, .45), (12.6, .3)): s.add('drums', taiko(s.r, 48, v, 3, 2.6, .15), b)
    return s, s.mix({'solo': (-20, .7, cello_body), 'choir': (-25, 1., vowel('oo')), 'strings': (-26, .6, cello_body), 'bass': (-25, .4, cello_body), 'bell': (-26, .8, None), 'drums': (-25, .5, None)}, -18.5)


PIECES = {'title': title, 'fight1': fight1, 'fight2': fight2, 'victory': victory, 'defeat': defeat}
