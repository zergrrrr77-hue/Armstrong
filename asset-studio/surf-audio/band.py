"""The band: electric piano, picked guitars, basses, synths, drums and percussion, plus loop-safe effects. Everything returns stereo at 48 kHz."""
import numpy as np
from numba import njit
from scipy import signal
from water import *


def st(x, pan=0.): return np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)])
def env(n, a, d, s, r, held):
    """Attack, decay to a sustain level, release after `held` seconds. All exponential after a smooth attack."""
    t = np.arange(n) / SR; e = s + (1 - s) * np.exp(-np.maximum(0, t - a) / (d / 3)); e *= np.sin(np.pi / 2 * np.minimum(1, t / a)) ** 2
    return e * np.exp(-np.maximum(0, t - held) / (r / 3))


@njit(cache=True)
def _osc(n, f, det, phase, pan, pulse, fmod):
    """Detuned band-limited saws (pulse 0) or pulses, spread across the stereo field."""
    out = np.zeros((2, n))
    for k in range(len(det)):
        p = phase[k]; l = np.cos((pan[k] + 1) * np.pi / 4); r = np.sin((pan[k] + 1) * np.pi / 4)
        for i in range(n):
            dp = f[i] * det[k] * (1 + fmod[i]) / 48000.; p += dp
            if p >= 1: p -= 1
            x = 2 * p - 1
            if p < dp: t = p / dp; x -= t + t - t * t - 1
            elif p > 1 - dp: t = (p - 1) / dp; x -= t * t + t + t + 1
            if pulse > 0:
                q = p + pulse
                if q >= 1: q -= 1
                y = 2 * q - 1
                if q < dp: t = q / dp; y -= t + t - t * t - 1
                elif q > 1 - dp: t = (q - 1) / dp; y -= t * t + t + t + 1
                x = (x - y) * .8
            out[0, i] += l * x; out[1, i] += r * x
    return out / np.sqrt(len(det))


def synth(r, m, d, v, cut=900, peak=0., decay=.3, q=.7, count=5, cents=8, width=.8, a=.01, s=.7, rel=.2, pulse=0., vib=0., glide=None, poles=2):
    """Subtractive voice. The filter opens by `peak` octaves with velocity and falls back over `decay`."""
    n = secs(d + rel * 1.3); t = np.arange(n) / SR; f = np.full(n, midi(m))
    if glide is not None: f *= 2 ** ((glide - m) / 12 * np.exp(-t / .04))
    x = _osc(n, f, 2 ** (np.linspace(-cents, cents, count) / 1200) if count > 1 else np.ones(1), r.random(count), np.linspace(-width, width, count) if count > 1 else np.zeros(1), pulse,
             vib * np.sin(2 * np.pi * 5.1 * t) * np.minimum(1, np.maximum(0, t - .25) / .4))
    c = np.minimum(18000, cut * 2 ** (peak * v * np.exp(-t / (decay / 2)))); y = np.stack([sweep_svf(h, c, q, 0) for h in x])
    if poles == 4: y = np.stack([sweep_svf(h, c, .6, 0) for h in y])
    return y * env(n, a, .6, s, rel, d) * v


def rhodes(r, m, d, v):
    """Tine piano: a tone bar in near-unison with a fast metallic ping, driven harder as it is struck harder."""
    f = midi(m); n = secs(d + .35); t = np.arange(n) / SR; life = 3.6 * (220 / f) ** .4
    bark = np.exp(-t / (.35 * (220 / f) ** .3)); x = np.sin(2 * np.pi * f * t + (.35 + 1.5 * v * bark) * np.sin(2 * np.pi * f * 1.0006 * t) * .8)
    x += .16 * v * np.sin(2 * np.pi * f * t + (1.4 * v) * np.exp(-t / .05) * np.sin(2 * np.pi * f * 14 * t)) * np.exp(-t / .3) if f * 14 < 15000 else 0
    x += .12 * v * np.exp(-t / .16) * np.sin(2 * np.pi * f * 4.02 * t)
    x = x * np.exp(-6.91 * t / life) * np.minimum(1, t / .0025) * np.exp(-np.maximum(0, t - d) / .09); x = np.tanh(x * (.7 + .9 * v) + .18) - np.tanh(.18)
    return st(x * v ** .8 * .8, 0.)


@njit(cache=True)
def _string(n, exc, period, s, g):
    D = period - s; N = int(D - .2); fr = D - N; a = (1 - fr) / (1 + fr); line = np.zeros(N); out = np.empty(n); p = 0; x1 = 0.; ax = ay = 0.
    for i in range(n):
        x = line[p]; y = g * ((1 - s) * x + s * x1); x1 = x
        z = a * y + ax - a * ay; ax = y; ay = z  # all-pass gives the fraction of a sample
        o = z + (exc[i] if i < len(exc) else 0.); out[i] = o; line[p] = o; p = (p + 1) % N
    return out


def pluck(r, m, d, v, t60=3., tone=.25, pick=.13, soft=3500., mute=0., pickup=.22, bend=0.):
    """Picked string. mute shortens and darkens it (palm), soft is how round the pick is, pickup is where it is heard."""
    f = midi(m); n = secs(d + .12); P = SR / f; s = min(.5, tone + .22 * mute); k = max(4, int(P))
    e = r.uniform(-1, 1, k) * (.6 + .4 * np.hanning(k)); h = max(1, int(P * pick)); e = e - np.roll(e, h) * .9
    e = lp(np.concatenate([e, e, e]), soft * (.5 + v), 1)[k:2 * k]; e -= e.mean(); e /= np.abs(e).max() + 1e-9
    x = _string(n, e, P, s, 10 ** (-3 / (f * t60 * (1 - .93 * mute)))); w = max(1, int(P * pickup)); x[w:] -= .75 * x[:-w].copy()
    if bend: x = np.interp(np.arange(n) - bend * np.sin(2 * np.pi * 5.2 * np.arange(n) / SR) * np.minimum(1, np.arange(n) / SR / .3), np.arange(n), x)
    return x * v ** .9 * np.exp(-np.maximum(0, np.arange(n) / SR - d) / .025)


def nylon(r, m, d, v, pan=0.):
    x = pluck(r, m, d, v, 2.6, .33, .2, 2400, pickup=.09); body = bp(x, 90, 240) * .5 + bp(x, 330, 520) * .35
    return st(lp(x + body, 6500, 1), pan)


def twang(r, m, d, v, pan=0., mute=0., drive=1.6, bend=0.):
    """Single-coil bridge pickup into a small open-backed amplifier on the edge of breaking up."""
    x = pluck(r, m, d, v, 4., .17, .09, 7500, mute, .12, bend); x = x + 1.1 * bp(x, 1700, 3900, 1); x = np.tanh((x * drive + .12)) - np.tanh(.12)
    return st(hp(lp(x, 5600), 110) * .7, pan)


def fingerbass(r, m, d, v, growl=1.):
    f = midi(m); x = pluck(r, m, d, v, 2.4, .42, .28, 1500, pickup=.3); t = np.arange(len(x)) / SR
    x = lp(x, 1900) / (np.abs(x).max() + 1e-9) * v + .55 * v * np.sin(2 * np.pi * f * t) * np.exp(-t / .7) * np.minimum(1, t / .006) * np.exp(-np.maximum(0, t - d) / .025)
    return st(np.tanh(x * (1.1 + growl * v)) * .8)


def subbass(r, m, d, v, cut=420, peak=2.):
    """Pure low sine under a filtered saw, folded a little so that small speakers still find the note."""
    n = secs(d + .06); t = np.arange(n) / SR; f = midi(m); e = env(n, .006, .5, .75, .05, d)
    x = np.sin(2 * np.pi * f * t) + .75 * sweep_svf(_osc(n, np.full(n, f), np.array([1., 1.004]), r.random(2), np.zeros(2), 0., np.zeros(n))[0], cut * 2 ** (peak * v * np.exp(-t / .07)), .9, 0)
    return st(np.tanh(x * e * 1.5) * v * .8)


def whistle(r, m, d, v, glide=None):
    """Someone whistling on an empty beach: nearly a sine, breath around it, vibrato that arrives late."""
    n = secs(d + .16); t = np.arange(n) / SR; f = midi(m) * 2 ** (.32 * np.sin(2 * np.pi * 5.3 * t + r.uniform(0, 1)) * np.clip((t - .3) / .4, 0, 1) / 12)
    if glide is not None: f = f * 2 ** ((glide - m) / 12 * np.exp(-t / .035))
    f = f * (1 - .012 * np.exp(-t / .03)); e = env(n, .055, .5, .85, .12, d); p = 2 * np.pi * np.cumsum(f) / SR
    breath = sweep_svf(r.standard_normal(n), f, 14, 1) * .5 + sweep_svf(r.standard_normal(n), f * 2.1, 3, 1) * .06
    return st((np.sin(p) + .07 * np.sin(2 * p) + .025 * np.sin(3 * p) + breath * (.35 + np.exp(-t / .05))) * e * v)


def glass(r, m, d, v, pan=0.):
    f = midi(m); n = secs(d + .8); t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * q * t + 1.1 * v * np.exp(-t / .12) * np.sin(2 * np.pi * f * 3.01 * q * t) * (q == 1)) * np.exp(-6.91 * t / (2.2 * k)) for q, a, k in ((1, 1, 1), (2.002, .3, .7), (3.99, .12, .3)))
    return st(x * np.minimum(1, t / .003) * v, pan)


def organ(r, m, d, v, bars=(.8, 1, .7, .35, .12, .25), leak=.02):
    n = secs(d + .05); t = np.arange(n) / SR; f = midi(m); x = sum(b * np.sin(2 * np.pi * f * q * t + r.uniform(0, 6)) for q, b in zip((.5, 1, 1.5, 2, 3, 4), bars))
    x += .5 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t / .07); return st(np.tanh(x * .5) * env(n, .004, 1, 1, .03, d) * v)


# ---------- drums ----------
def kick(r, v, deep=48., click=.5, d=.42, knock=1.):
    n = secs(d); t = np.arange(n) / SR; f = deep + 118 * np.exp(-t / .021) + 260 * np.exp(-t / .004)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * ad(n, .0008, d * .95) + knock * .35 * np.sin(2 * np.pi * np.cumsum(f * 2.02) / SR) * np.exp(-t / .045) + click * bp(r.standard_normal(n), 1400, 5200) * np.exp(-t / .004) * .5
    return st(np.tanh(x * 1.7) * v ** 1.2)


def snare(r, v, tone=186., wires=1., d=.26):
    n = secs(d + .1); t = np.arange(n) / SR; head = sum(a * np.sin(2 * np.pi * tone * q * np.cumsum(1 + .06 * np.exp(-t / .012)) / SR + r.uniform(0, 1)) * np.exp(-t / k) for q, a, k in ((1, 1, .055), (1.59, .6, .038), (2.3, .35, .025), (3.2, .2, .016)))
    fizz = (bp(r.standard_normal(n), 1700, 9500) * np.exp(-t / (d * .24)) + .5 * bp(r.standard_normal(n), 5000, 12000) * np.exp(-t / (d * .36))) * wires * (.5 + .6 * v)
    return st(np.tanh((head * .6 + fizz * .75 + bp(r.standard_normal(n), 2500, 7000) * np.exp(-t / .002) * .5) * 1.5) * v ** 1.2 * .8, .04)


def rim(r, v):
    n = secs(.14); t = np.arange(n) / SR; x = modal(contact(r, .2, 0), np.array([470., 1130., 1720., 2650., 4100.]), np.array([.07, .06, .045, .03, .02]), np.array([.7, 1, .9, .5, .3]), n)
    return st((x + .1 * bp(r.standard_normal(n), 2000, 8000) * np.exp(-t / .006)) * v ** 1.2, -.12)


def clap(r, v, d=.3):
    n = secs(d); t = np.arange(n) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        e = np.exp(-t / (d * .22)) * .55
        for at in (0, .0095, .019, .0275): a = at + r.uniform(0, .003); e = e + np.where(t >= a, np.exp(-(t - a) / .0035), 0) * (1 if at < .02 else .8)
        x = r.standard_normal(n); out[ch] = (bp(x, 850, 1900) * 1.1 + bp(x, 1900, 7000) * .55) * e
    return out * v ** 1.2 * .55


@njit(cache=True)
def _metal(n, f, ph):
    out = np.zeros(n)
    for k in range(len(f)):
        p = ph[k]
        for i in range(n):
            p += f[k] / 48000.; p -= np.floor(p); out[i] += 1. if p < .5 else -1.
    return out
_plates = None
def hat(r, v, open_=0., pan=.25):
    n = secs(.07 + .5 * open_ + .03); t = np.arange(n) / SR; x = _metal(n, np.array([317., 463., 641., 823., 1117., 1409.]) * r.uniform(.99, 1.01), r.random(6)) * .16 + r.standard_normal(n) * .45
    x = hp(bp(x, 6200, 15500), 5500) * (np.exp(-t / (.014 + .02 * v + .16 * open_)) + .35 * np.exp(-t / .004)); return st(fade(x, .02) * v ** 1.3, pan)


def cymbal(r, v, d=1.6, ride=False, pan=-.3):
    n = secs(d); t = np.arange(n) / SR; x = _metal(n, np.array([271., 387., 529., 743., 991., 1303., 1721., 2203.]), r.random(8)) * .13 + r.standard_normal(n) * .4
    lowp = bp(x, 2600, 6500) * np.exp(-t / (d * .13)); high = hp(x, 6500) * np.exp(-t / (d * .2)); y = (lowp * .7 + high) * np.minimum(1, t / (.001 if ride else .006))
    if ride: y = y * .4 + .5 * bp(x, 3000, 5200) * np.exp(-t / .02) + .15 * np.sin(2 * np.pi * 3270 * t) * np.exp(-t / .12)
    return st(fade(lp(y, 14000), .3) * v ** 1.2, pan)


def shaker(r, v, pan=-.35, d=.075):
    n = secs(d + .05); t = np.arange(n) / SR; e = np.sin(np.pi * np.minimum(1, t / d)) ** 1.6 * np.exp(-t / (d * .8))
    return st(bp(r.standard_normal(n), 4200, 12500) * e * v ** 1.2, pan)


def conga(r, v, f=210., slap_=0., pan=.3):
    n = secs(.38); t = np.arange(n) / SR; b = np.cumsum(1 + .05 * np.exp(-t / .015)) / SR
    x = sum(a * np.sin(2 * np.pi * f * q * b) * np.exp(-t / (k * (1 - .6 * slap_))) for q, a, k in ((1, 1, .085), (1.51, .45, .05), (2.02, .35, .035), (2.6, .3 + .5 * slap_, .022), (3.4, .5 * slap_, .018)))
    return st((x * .7 + bp(r.standard_normal(n), 900, 4500) * np.exp(-t / .005) * (.3 + slap_)) * v ** 1.2, pan)


def tom(r, v, f=110., pan=0.):
    n = secs(.6); t = np.arange(n) / SR; b = np.cumsum(1 + .28 * np.exp(-t / .035)) / SR
    x = sum(a * np.sin(2 * np.pi * f * q * b) * np.exp(-t / k) for q, a, k in ((1, 1, .13), (1.5, .4, .07), (2.1, .3, .045), (2.9, .2, .03))) + bp(r.standard_normal(n), 800, 4500) * np.exp(-t / .007) * .5
    return st(np.tanh(x * 1.6) * v ** 1.2 * .8, pan)


def tamb(r, v, pan=.4):
    n = secs(.16); t = np.arange(n) / SR; x = sum(np.sin(2 * np.pi * f * t + r.uniform(0, 6)) for f in r.uniform(5200, 12500, 14)) * .16 + hp(r.standard_normal(n), 6000) * .4
    return st(x * (np.exp(-t / .028) + .4 * np.exp(-np.abs(t - .022) / .008)) * v ** 1.2, pan)


# ---------- effects on a circle ----------
def cconv(x, ir):
    n = x.shape[1]; w = np.zeros((2, n)); ir = ir[:, :n]; w[:, :ir.shape[1]] = ir; return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(w), n)


def filt(x, curve):
    """Zero-phase EQ from a magnitude curve."""
    n = x.shape[-1]; return np.fft.irfft(np.fft.rfft(x) * curve(np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)), n)
def low(f, k=2): return lambda v: 1 / np.sqrt(1 + (v / f) ** (2 * k))
def high(f, k=2): return lambda v: 1 / np.sqrt(1 + (f / v) ** (2 * k))
def bell(f, g, w=1.): return lambda v: 10 ** (g / 20 * np.exp(-(np.log2(v / f) / w) ** 2))
def chain(*c): return lambda v: np.prod([k(v) for k in c], 0)


def hall(name, length, rt, pre=.02, bright=1.):
    r = rng(name); n = secs(length); out = np.zeros((2, n))
    for ch in (0, 1):
        x = tail(r, length, np.array(rt)); x *= np.minimum(1, np.arange(n) / SR / .03) ** .7
        for _ in range(14): k = secs(r.uniform(.004, .07)); x[k] += r.choice((-1, 1)) * r.uniform(2, 7)
        out[ch, secs(pre):] = x[:n - secs(pre)]
    out = fade(np.stack([hp(lp(c, 9500 * bright, 1), 160) for c in out]), .3); return out / np.sqrt(np.sum(out ** 2) / 2)


def spring():
    """Two springs in a tank: each bounce smears high notes later than low ones, which gives the drip."""
    n = secs(2.4); w = 2 * np.pi * np.fft.rfftfreq(n, 1 / SR) / SR; f = w * SR / 2 / np.pi; out = []
    for D, a, M in ((.0371, .62, 95), (.0433, .60, 105)):
        z = np.exp(-1j * w * 2); H = ((a + z) / (1 + a * z)) ** M; E = .74 * H * np.exp(-1j * w * D * SR) / (1 + (f / 4300) ** 8) ** .5
        X = sum(E ** k * (-1) ** k for k in range(1, 16)) * high(180)(np.maximum(f, 1)); out.append(np.fft.irfft(X, n))
    out = np.stack(out); out = np.stack([out[0] + .4 * out[1], out[1] + .4 * out[0]]); return fade(out / np.sqrt(np.sum(out ** 2) / 2), .3)


def delay(x, samples, g=.45, count=6, cut=3200, ping=True):
    out = np.zeros_like(x); y = x
    for k in range(1, count + 1):
        y = filt(y, chain(low(cut, 1), high(220, 1))) * (g if k > 1 else 1); y = y[::-1] if ping else y; out += np.roll(y, samples * k, 1)
    return out


def chorus(x, rate=.6, depth=.0022, base=.011, mix_=.5):
    n = x.shape[1]; cycles = max(1, round(rate * n / SR)); t = np.arange(n); out = []
    for ch in (0, 1):
        p = (t - (base + depth * np.sin(2 * np.pi * cycles * t / n + ch * np.pi / 2)) * SR) % n; i = p.astype(int); k = p - i; out.append(x[ch, i] * (1 - k) + x[ch, (i + 1) % n] * k)
    return x * (1 - mix_ * .3) + np.stack(out) * mix_


def tremolo(x, cycles, depth, spread=np.pi * .5): n = x.shape[1]; return x * np.stack([1 - depth * (.5 + .5 * np.sin(2 * np.pi * cycles * np.arange(n) / n + ch * spread)) for ch in (0, 1)])


def glue(x, over=2., amount=.35, smooth=.09):
    """Slow bus compression: passages above the average level are eased down, on a circle."""
    n = x.shape[1]; p = np.sum(x ** 2, 0); f = np.fft.rfftfreq(n, 1 / SR); e = np.fft.irfft(np.fft.rfft(p) / (1 + (f * smooth * 4) ** 2), n); e = np.maximum(e, 1e-9)
    return x * np.maximum(1, e / (e.mean() * over ** .5)) ** (-amount / 2)
