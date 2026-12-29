"""Players for the score: bowed strings, low brass, wordless choir, harp, drums and a bell. Each returns stereo audio."""
import numpy as np
from numba import njit
from dsp import *


@njit(cache=True)
def _blep(p, dp):
    if p < dp: t = p / dp; return t + t - t * t - 1
    if p > 1 - dp: t = (p - 1) / dp; return t * t + t + t + 1
    return 0.


@njit(cache=True)
def section(n, f, amp, cut, det, phase, vrate, vdepth, von, drift, late, pan, bow, breath, noise):
    """Several players on one line. Helmholtz sawtooth minus its copy at the bow point, through a filter that opens with effort."""
    out = np.zeros((2, n)); P = len(det)
    for k in range(P):
        p = phase[k]; vp = phase[k] * 6.283; s1 = s2 = 0.; w = 0.; l = np.sqrt(.5 * (1 - pan[k])); r = np.sqrt(.5 * (1 + pan[k]))
        seed = k * 7919
        for i in range(late[k], n):
            j = i - late[k]; t = j / 48000.
            vib = min(1., max(0., (t - von) / .35)) * vdepth[k]
            vp += 6.2832 * vrate[k] / 48000. * (1 + .1 * w)
            nz = noise[(j + seed) % len(noise)]
            w += .0006 * (nz * 6 - w)
            fi = f[j] * det[k] * (1 + vib * np.sin(vp) + drift * w)
            dp = fi / 48000.; p += dp
            if p >= 1: p -= 1
            q = p + bow
            if q >= 1: q -= 1
            x = (2 * p - 1 - _blep(p, dp)) - (.62 * (2 * q - 1 - _blep(q, dp)) if bow > 0 else 0.) + breath * nz * (.3 + .7 * p)
            c = 1 - np.exp(-6.2832 * cut[j] / 48000.)
            s1 += c * (x - s1); s2 += c * (s1 - s2)
            y = s2 * amp[j] * (1 + .12 * w)
            out[0, i] += l * y; out[1, i] += r * y
    return out / np.sqrt(P)


def _players(r, count, cents, width, late):
    return (2 ** (r.normal(0, cents, count) / 1200), r.random(count), r.uniform(4.7, 6., count), r.uniform(.6, 1.2, count),
            (np.abs(r.normal(0, late, count)) * SR).astype(np.int64), np.clip(np.linspace(-width, width, count) + r.normal(0, .08, count), -1, 1))


def _env(n, held, attack, release, swell=0., decay=0.):
    t = np.arange(n) / SR; e = np.sin(np.pi / 2 * np.minimum(1, t / attack)) ** 1.5
    if decay: e *= np.exp(-t / decay)
    if swell: e *= 1 + swell * np.sin(np.pi * np.clip(t / held, 0, 1)) - swell / 2
    return e * np.exp(-np.maximum(0, t - held) / (release / 3))


def bowed(r, m, d, v, size=10, art='legato', slide=None, solo=False, width=.55):
    """art: legato, spicc (bounced), trem (tremolo). slide starts the note from another pitch."""
    rel = .09 if art == 'spicc' else .3
    n = secs(d + rel * 1.6 + .08); f = np.full(n, midi(m)); t = np.arange(n) / SR
    if slide is not None: f *= 2 ** ((slide - m) / 12 * np.exp(-t / .045))
    f *= 1 - .006 * np.exp(-t / .02) * (art != 'spicc')
    if art == 'spicc': e = _env(n, d, .009, rel, decay=.16)
    else: e = _env(n, d, .05 + .12 * (1 - v) if solo else .10 + .16 * (1 - v), rel, .35 if d > .8 else 0)
    if art == 'trem': e *= .55 + .45 * np.abs(np.sin(np.pi * 13.5 * t + r.uniform(0, 3))) ** .7
    det, ph, vr, vd, late, pan = _players(r, size, 0 if solo else 7, 0 if solo else width, 0 if solo else (.004 if art == 'spicc' else .016))
    cut = np.minimum(16000, (1500 + midi(m) * 2.6) * (.6 + 2.4 * v ** 1.5 * e ** .6 + (1.4 * np.exp(-t / .03) if art == 'spicc' else 0)))
    x = section(n, f, e * v ** 1.3, cut, det, ph, vr, vd * (.0068 if solo else .0042), .18 if solo else .1, .004, late, pan, r.uniform(.09, .13), .05 if solo else .09, r.uniform(-1, 1, 60011))
    return x


def brass(r, m, d, v, size=4, width=.35):
    n = secs(d + .45); t = np.arange(n) / SR; f = np.full(n, midi(m)) * (1 - .02 * np.exp(-t / .03))
    e = _env(n, d, .055 + .09 * (1 - v), .3, .3 if d > 1 else 0) * (1 + .25 * v * np.exp(-t / .09))
    det, ph, vr, vd, late, pan = _players(r, size, 5, width, .010)
    cut = midi(m) * (2 + 13 * (v * e) ** 1.6)  # the tone brightens as the player leans in
    x = section(n, f, e, np.clip(cut, 500, 9000), det, ph, vr, vd * .0016, .4, .003, late, pan, 0., .02, r.uniform(-1, 1, 60011))
    return np.tanh(x * (1 + 1.6 * v)) * v ** 1.4 * .5


def voices(r, m, d, v, size=9, width=.7):
    """Glottal source only; the vowel is applied to the whole choir track."""
    n = secs(d + .9); t = np.arange(n) / SR; f = np.full(n, midi(m)) * (1 - .012 * np.exp(-t / .07))
    e = _env(n, d, .16 + .25 * (1 - v), .6, .3)
    det, ph, vr, vd, late, pan = _players(r, size, 9, width, .035)
    return section(n, f, e * v, np.full(n, 1000 + 3400 * v), det, ph, vr, vd * .0075, .25, .009, late, pan, 0., .22, r.uniform(-1, 1, 60011))


def vowel(k):
    F = {'oo': ((330, 90, 1), (700, 110, .35), (2500, 250, .05), (3300, 300, .03)), 'oh': ((430, 100, 1), (820, 120, .6), (2600, 260, .10), (3300, 320, .06)),
         'ah': ((680, 130, 1), (1120, 150, .75), (2650, 260, .28), (3400, 350, .16))}[k]
    return lambda f: .04 + sum(a / np.sqrt(1 + ((f - c) / (w * .9)) ** 2) for c, w, a in F)


def cello_body(f):
    g = .35 + sum(a / (1 + ((f - c) / w) ** 2) for c, w, a in ((98, 14, .5), (178, 24, .9), (222, 26, .8), (305, 40, .6), (440, 60, .5), (640, 110, .5), (1150, 260, .45), (2200, 700, .5)))
    return g / (1 + (f / 5200) ** 2) * (f / (f + 45))
def violin_body(f):
    g = .3 + sum(a / (1 + ((f - c) / w) ** 2) for c, w, a in ((275, 24, .7), (460, 45, .9), (550, 50, .8), (880, 130, .5), (1250, 260, .4), (2700, 700, .75)))
    return g / (1 + (f / 7500) ** 2) * (f / (f + 160))
def brass_body(f): return (.5 + .7 / (1 + ((f - 520) / 260) ** 2) + .35 / (1 + ((f - 1300) / 500) ** 2)) * (f / (f + 60)) / (1 + (f / 6500) ** 2)


@njit(cache=True)
def _pluck(n, period, bright, loss, exc):
    N = int(period); frac = period - N; line = exc[:N + 2].copy(); out = np.zeros(n); y1 = 0.; p = 0; L = N + 1; a = 0.
    for i in range(n):
        x = line[p] * frac + line[(p + 1) % L] * (1 - frac)
        a += bright * (x - a); y = a * loss
        out[i] = x; line[p] = y; p = (p + 1) % L
    return out


def harp(r, m, d, v, pan=0.):
    f = midi(m); n = secs(d); bright = min(.93, .55 + .35 * v)
    period = SR / f - (1 - bright) / bright - 0.5 + .5
    e = r.uniform(-1, 1, int(period) + 4); k = max(1, int(period * .19)); e = e - np.roll(e, k)  # plucked a fifth of the way along
    e = lp(np.concatenate([e, e]), 1800 + 6500 * v)[-len(e):]; e -= e.mean()
    x = _pluck(n, period, bright, .9985 ** (110 / f), e) * ad(n, .001, d * 1.4)
    x = x + .1 * bp(x, 180, 420)
    x = fade(norm(x, 1), .1) * v
    return np.stack([x * np.sqrt(.5 * (1 - pan)), x * np.sqrt(.5 * (1 + pan))])


MEMBRANE = np.array([1, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.501, 3.6, 4.06])
def taiko(r, f0, v, size=3, d=1.6, skin=.5):
    """A few drummers on barrel drums: membrane modes that start sharp, stick slap and shell knock."""
    n = secs(d); t = np.arange(n) / SR; out = np.zeros((2, n))
    for k in range(size):
        g = np.zeros(n); bend = 1 + (.10 + .10 * v) * np.exp(-t / .028); base = f0 * r.uniform(.96, 1.04)
        for j, q in enumerate(MEMBRANE):
            g += np.sin(2 * np.pi * base * q * np.cumsum(bend) / SR + r.uniform(0, 1)) * np.exp(-6.91 * t / (1.15 / q ** 1.1)) * (1 if j == 0 else r.uniform(.25, .7) * (.35 + .65 * v) / q ** .5)
        slap = bp(r.standard_normal(n), 900, 4200) * np.exp(-t / .006) * skin * (.4 + 1.1 * v) + bp(r.standard_normal(n), 250, 700) * np.exp(-t / .018) * .7
        x = np.tanh((g * .5 + slap) * (1 + v)) * r.uniform(.8, 1)
        i = int(abs(r.normal(0, .006)) * SR); p = (k - (size - 1) / 2) * .45
        out[0, i:] += x[:n - i] * np.sqrt(.5 * (1 - p)); out[1, i:] += x[:n - i] * np.sqrt(.5 * (1 + p))
    return fade(out / np.sqrt(size) * v ** 1.3, .2)


def frame(r, v, tone=1., pan=.3):
    """Frame drum: higher skin, short, with a finger-snap edge."""
    n = secs(.4); t = np.arange(n) / SR; f = 178 * tone
    x = sum(np.sin(2 * np.pi * f * q * t * (1 + .02 * np.exp(-t / .02))) * np.exp(-t * (13 + 9 * q)) * a for q, a in ((1, 1), (1.59, .6), (2.14, .5), (2.65, .35), (3.5, .25)))
    x = (x * .6 + bp(r.standard_normal(n), 1500, 6000) * np.exp(-t / .009) * .5) * v ** 1.4 * r.uniform(.85, 1.1)
    return np.stack([x * np.sqrt(.5 * (1 - pan)), x * np.sqrt(.5 * (1 + pan))])


def bell(r, m, v, d=6.):
    """Church bell voicing: hum, prime, minor tierce, quint, nominal and split pairs."""
    f = midi(m); n = secs(d); t = np.arange(n) / SR; out = np.zeros((2, n))
    for q, a, dd in ((.5, .6, 1.), (1, .55, .7), (1.189, .5, .55), (1.5, .25, .4), (2, .8, .42), (2.52, .22, .22), (3.0, .3, .2), (4.1, .16, .12), (5.3, .08, .07)):
        for ch in (0, 1):
            for s in (1, 1 + r.uniform(.0008, .0022)): out[ch] += np.sin(2 * np.pi * f * q * s * t + r.uniform(0, 6)) * a * .5 * np.exp(-6.91 * t / (d * dd))
    return fade(out * np.minimum(1, t / .004), .3) * v * .5
