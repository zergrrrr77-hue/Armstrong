"""Shared DSP: filters, modal resonators, impulse responses, loudness and file I/O. 48 kHz float throughout."""
import subprocess, zlib
import numpy as np
from numba import njit
from scipy import signal

SR = 48000


def rng(name: str) -> np.random.Generator:
    """Every sound owns a seed derived from its name, so a rebuild gives the same result."""
    return np.random.default_rng(zlib.crc32(name.encode()))


def secs(t): return int(round(t * SR))
def times(d): return np.arange(secs(d)) / SR
def db(x): return 10 ** (x / 20)
def midi(m): return 440 * 2 ** ((m - 69) / 12)


def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, min(hi, SR * .49)], 'band', fs=SR, output='sos'), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, min(f, SR * .49), 'low', fs=SR, output='sos'), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'high', fs=SR, output='sos'), x)


def ad(n, attack, decay, curve=1.0):
    """Attack (raised cosine) then exponential decay to -60 dB in `decay` seconds."""
    t = np.arange(n) / SR
    e = np.exp(-6.91 * (np.maximum(0, t - attack) / decay) ** curve)
    a = min(n, max(1, secs(attack)))
    e[:a] *= .5 - .5 * np.cos(np.pi * np.arange(a) / a)
    return e


def fade(x, out=.02):
    n = min(x.shape[-1], secs(out)); x = x.copy()
    x[..., -n:] *= .5 + .5 * np.cos(np.pi * np.arange(n) / n)
    return x


def place(length, *parts):
    """Mix (signal, start seconds, gain) into one mono buffer."""
    out = np.zeros(secs(length))
    for x, at, g in parts:
        i = secs(at); n = min(len(x), len(out) - i)
        if n > 0: out[i:i + n] += x[:n] * g
    return out


@njit(cache=True)
def sweep_svf(x, f, q, mode):
    """State-variable filter with a moving centre. mode 0 low, 1 band, 2 high."""
    y = np.empty_like(x); a = b = 0.0
    for i in range(len(x)):
        g = np.tan(np.pi * min(f[i], 21000.) / 48000.); k = 1 / q
        h = (x[i] - (g + k) * a - b) / (1 + g * (g + k))
        bnd = g * h + a; a = g * h + bnd
        low = g * bnd + b; b = g * bnd + low
        y[i] = low if mode == 0 else (bnd * k if mode == 1 else h)
    return y


@njit(cache=True)
def modal(exc, freq, t60, amp, n):
    """Bank of two-pole resonators driven by an excitation signal."""
    out = np.zeros(n)
    for m in range(len(freq)):
        if freq[m] > 21000: continue
        r = 10 ** (-3 / (t60[m] * 48000)); w = 2 * np.pi * freq[m] / 48000
        a1 = 2 * r * np.cos(w); a2 = -r * r; g = amp[m] * np.sin(w)
        y1 = y2 = 0.0
        for i in range(n):
            y = a1 * y1 + a2 * y2 + (g * exc[i] if i < len(exc) else 0.0)
            y2 = y1; y1 = y; out[i] += y
    return out


def contact(r, hardness=.12, bounces=3, spread=.006):
    """Force of two hard edges meeting: a sub-millisecond pulse, then a few quick rebounds."""
    out = np.zeros(secs(.05)); t = 0.; a = 1.
    for _ in range(bounces + 1):
        w = max(3, int(hardness * 48 * r.uniform(.8, 1.3)))
        i = secs(t)
        if i + w >= len(out): break
        out[i:i + w] += a * np.sin(np.pi * np.arange(w) / w) / w * 6
        t += spread * r.uniform(.4, 1.3); a *= r.uniform(.3, .6)
    return out


def blade(r, f1=230., count=9, t60=1.0, tilt=.6, damp=2600.):
    """Modes of a held blade: free-bar flexure, torsion and slightly split pairs from its taper."""
    f, a = [], []
    pos = r.uniform(.22, .4)
    for k in range(1, count + 1):
        beta = (k + .5) ** 2 / 2.25
        for split in (1, 1 + r.uniform(.002, .007)):
            f.append(f1 * beta * split * r.uniform(.985, 1.015)); a.append(abs(np.sin(np.pi * (k + .5) * pos)) + .15)
    for k in range(1, 11):
        f.append(f1 * 3.9 * k * r.uniform(.97, 1.03)); a.append(.6 * abs(np.sin(np.pi * k * pos)) + .1)
    f, a = np.array(f), np.array(a) * r.uniform(.6, 1.2, len(f))
    keep = f < 17000; f, a = f[keep], a[keep]
    return f, t60 / (1 + (f / damp) ** 1.1) * r.uniform(.7, 1.3, len(f)) * np.minimum(1, f / 700), a * (f / 1500) ** -tilt * np.minimum(1, f / 600)


def grains(r, length, density, lo, hi, decay=None, size=.004):
    """Sparse filtered clicks: grit, sparks, ash. density may be a function of time."""
    n = secs(length); x = np.zeros(n); t = np.arange(n) / SR
    d = density(t) if callable(density) else np.full(n, float(density))
    for i in np.nonzero(r.random(n) < d / SR)[0]:
        w = min(max(8, int(size * SR * r.uniform(.3, 1.6))), n - i)
        f = r.uniform(lo, hi)
        x[i:i + w] += r.uniform(.2, 1) ** 2 * np.sin(2 * np.pi * f * np.arange(w) / SR + r.uniform(0, 6)) * np.exp(-5 * np.arange(w) / w)
    return x * (ad(n, .001, decay) if decay else 1)


def thump(length, f0, f1, drop, decay, click=0.):
    """Struck-body low end: fast pitch fall to a resonance."""
    t = times(length); f = f1 + (f0 - f1) * np.exp(-t / drop)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * ad(len(t), .0012, decay)
    return x + click * np.exp(-t / .0015) * np.sin(2 * np.pi * 1900 * t)


def sat(x, drive): return np.tanh(x * drive) / np.tanh(drive)
def norm(x, peak=.89): return x * peak / (np.max(np.abs(x)) + 1e-12)


# ---------- rooms ----------
def tail(r, length, rt, bands=(90, 180, 355, 710, 1400, 2800, 5600, 11000)):
    """Diffuse tail with its own decay time in every octave."""
    n = secs(length); t = np.arange(n) / SR; out = np.zeros(n)
    for f, d in zip(bands, rt):
        out += bp(r.standard_normal(n + 2000), f / 1.41, f * 1.41)[2000:] * np.exp(-6.91 * t / d) / np.sqrt(f)
    return out / np.sqrt(np.mean(out[:secs(.1)] ** 2))


def courtyard():
    """Open-topped stone court about 28 m across: ground bounce, wall slaps by image source, short bright-to-dark tail."""
    r = rng('courtyard'); L = 28.; n = secs(1.9); out = np.zeros((2, n))
    src, ear = np.array([12., 15., 1.3]), np.array([13.5, 11., 1.7])
    for ch in (0, 1):
        e = ear + np.array([(-.12, .12)[ch], 0, 0])
        for i in range(-3, 4):
            for j in range(-3, 4):
                for g in (1, -1):
                    if i == j == 0 and g == 1: continue
                    p = np.array([i * L + (src[0] if i % 2 == 0 else L - src[0]), j * L + (src[1] if j % 2 == 0 else L - src[1]), g * src[2]])
                    d = np.linalg.norm(p - e); order = abs(i) + abs(j) + (g < 0)
                    k = secs(max(0, d - 4.2) / 343)
                    if k + 260 >= n: continue
                    burst = r.standard_normal(260) * np.exp(-np.arange(260) / (12 + 28 * order))  # rough masonry scatters each bounce
                    out[ch, k:k + 260] += burst * (.72 ** order) * 4.2 / d * .55
        t = tail(r, 1.9, (1.5, 1.7, 1.6, 1.4, 1.15, .85, .55, .32))
        t *= np.minimum(1, np.arange(n) / secs(.035)) ** 1.5
        out[ch] += t * .055
    out = np.stack([hp(c, 110) for c in out])
    return fade(out / np.sqrt(np.sum(out ** 2) / 2), .2)


def abbey():
    r = rng('abbey'); n = secs(4.2); out = np.zeros((2, n))
    for ch in (0, 1):
        t = tail(r, 4.2, (3.4, 3.5, 3.2, 2.9, 2.4, 1.7, 1.0, .5))
        t *= np.minimum(1, np.arange(n) / secs(.06))
        for _ in range(26):
            k = secs(r.uniform(.012, .11)); out[ch, k] += r.choice((-1, 1)) * r.uniform(.3, 1) * 9 * np.exp(-k / secs(.07))
        out[ch] += t
    out = np.stack([hp(c, 90) for c in out])
    return fade(out / np.sqrt(np.sum(out ** 2) / 2), .3)


# ---------- loudness (ITU-R BS.1770 weighting) ----------
_K1 = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, .73248077421585]])
_K2 = np.array([[1., -2., 1., 1, -1.99004745483398, .99007225036621]])
def kweight(x): return signal.sosfilt(np.vstack([_K1, _K2]), np.atleast_2d(x), axis=-1)


def loudness(x, window):
    """LUFS of each sliding window. A mono file counts as a centred source: the panner puts 0.707 in each speaker."""
    p = np.sum(kweight(x) ** 2, 0)
    w = secs(window); c = np.concatenate([[0], np.cumsum(np.concatenate([p, np.zeros(w)]))])
    return -.691 + 10 * np.log10(np.maximum((c[w:] - c[:-w]) / w, 1e-12))


def punch(x): return float(loudness(x, .1).max())
def integrated(x):
    l = loudness(x, .4)[secs(.4)::secs(.1)]; l = l[l > -70]
    p = 10 ** (l / 10); return float(10 * np.log10(np.mean(p[l > 10 * np.log10(p.mean()) - 10])))


# ---------- files ----------
def encode(path, x, rate):
    x = np.atleast_2d(x); assert np.abs(x).max() <= 1, path
    pcm = np.clip(x.T * 32767 + np.random.default_rng(1).triangular(-1, 0, 1, x.T.shape), -32768, 32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', str(len(x)), '-i', '-', '-c:a', 'libmp3lame', '-b:a', f'{rate}k', '-map_metadata', '-1', str(path)], input=pcm, check=True)


def decode(path):
    ch = int(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=channels', '-of', 'csv=p=0', str(path)]).strip(b',\n '))
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ar', str(SR), '-'])
    return np.frombuffer(raw, '<f4').reshape(-1, ch).T.astype(float)
