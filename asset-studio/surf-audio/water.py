"""Water, wind and wave sounds. Beds are rendered on a circle, so they loop without a seam. Mono, 48 kHz."""
import sys
from pathlib import Path
import numpy as np
from numba import njit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'audio'))
from dsp import *


# ---------- building blocks ----------
def shaped(r, n, curve):
    """Noise with an exact spectrum that repeats every n samples. RMS 1."""
    f = np.fft.rfftfreq(n, 1 / SR); X = np.exp(2j * np.pi * r.random(len(f))) * curve(np.maximum(f, 1)); X[0] = 0
    x = np.fft.irfft(X, n); return x / x.std()


def band(lo, hi, slope=0., edge=1.):
    """Magnitude curve: a band with soft edges and a tilt in dB per octave."""
    c = np.sqrt(lo * hi)
    return lambda f: 10 ** (slope * np.log2(f / c) / 20) / np.sqrt((1 + (lo / f) ** (4 * edge)) * (1 + (f / hi) ** (4 * edge)))


def sway(r, n, rate, depth=1.):
    """Slow periodic movement around 1, log-normal so that surges stand out more than lulls."""
    x = shaped(r, n, lambda f: 1 / (1 + (f / rate) ** 2.5) * (f > .5 * SR / n)); return np.exp(depth * .6 * x) / np.exp((depth * .6) ** 2 / 2)


@njit(cache=True)
def _bubbles(n, at, freq, amp, rise, wrap):
    out = np.zeros(n)
    for k in range(len(at)):
        rad = 3. / freq[k]; d = .13 / rad + .0072 * rad ** -1.5
        ph = 0.; m = int(48000 * 7. / d)
        for i in range(m):
            t = i / 48000.; j = at[k] + i
            if j >= n:
                if not wrap: break
                j %= n
            ph += 2 * np.pi * min(20000., freq[k] * (1 + rise[k] * d * t)) / 48000.
            out[j] += amp[k] * np.exp(-d * t) * np.sin(ph) * min(1., i / 12.)
    return out


def bubbles(r, n, density, lo, hi, tilt=1.2, wrap=False):
    """Air bubbles ringing in water: pitch from their size, damping from physics, some rising in pitch as they surface."""
    d = np.broadcast_to(np.asarray(density, float), (n,)); at = np.nonzero(r.random(n) < d / SR)[0]
    f = lo * (hi / lo) ** r.random(len(at)); a = (lo / f) ** (tilt / 2) * r.random(len(at)) ** 2
    return _bubbles(n, at, f, a, np.where(r.random(len(at)) < .35, r.uniform(.05, .25, len(at)), 0.), wrap)


OCT = (125, 250, 500, 1000, 2000, 4000, 8000, 14000)
def splash(r, length, gains, decays, attack=.002, rough=.6):
    """A burst of thrown water: every octave has its own level (dB) and decay, and the surface breaks up unevenly."""
    n = secs(length); out = np.zeros(n)
    for f, g, d in zip(OCT, gains, decays):
        x = bp(r.standard_normal(n + 4000), f / 1.41, min(f * 1.41, 19000))[4000:]; x /= x.std()
        tear = np.exp(rough * lp(r.standard_normal(n), 28 + f / 60) / .035 * (60 / (28 + f / 60)) ** .5 * .35)
        out += x * db(g) * ad(n, attack, d) * tear
    return out


def swell(n, points):
    """Smooth envelope through (seconds, level) points."""
    t, v = zip(*points); x = np.interp(np.arange(n) / SR, t, v); k = secs(.012); w = np.hanning(2 * k + 1)
    return np.convolve(np.pad(x, k, 'edge'), w / w.sum(), 'valid')


def drops(r, n, density, lo=1800, hi=7500):
    """Droplets pattering back onto the surface: a tick and a tiny bubble each."""
    return bubbles(r, n, density, lo, hi, .6) * 1.0 + grains(r, n / SR, density if callable(density) else (lambda t: np.interp(t, np.arange(n) / SR, np.broadcast_to(density, (n,)))), 3500, 11000, size=.0016) * .35


def boom(r, length, f0, f1, decay, grit=.5):
    """Mass of water landing. Harmonics up to 1 kHz carry the weight on speakers that cannot reach the fundamental."""
    n = secs(length); x = thump(length, f0, f1, .045, decay)
    body = splash(r, length, (0, 2, 1, -4, -12, -24, -40, -60), [decay * k for k in (.9, .7, .5, .35, .25, .15, .1, .1)], .002, .5)
    return sat(x * 1.2 + body * .35, 1 + 2.5 * grit)


def slap(r, tone=420., wood=.4):
    """Flat board hitting water: hard click, foam-core knock and a short sheet of spray."""
    n = secs(.3); click = splash(r, .3, (-20, -8, 0, 2, 2, 0, -4, -10), (.05, .06, .06, .045, .03, .02, .015, .01), .0008, .2)
    e = contact(r, .35, 1, .012); m = np.array([1, 1.62, 2.31, 3.4, 4.7]) * tone
    return click * .5 + modal(e, m, np.array([.09, .07, .05, .035, .025]), np.array([1, .8, .6, .4, .25]), n) * wood * .5


def fit(x): return fade(norm(hp(x, 45), .89), min(.12, len(x) / SR * .25))


# ---------- continuous beds ----------
def bed_rush(r, n):
    lowb = shaped(r, n, band(220, 900, -2)) * sway(r, n, 6, .9); mid = shaped(r, n, band(900, 3600, -3)) * sway(r, n, 14, .8)
    top = shaped(r, n, band(3500, 13000, -4)) * sway(r, n, 24, .7)
    bub = bubbles(r, n, 420 * sway(r, n, 5, 1), 350, 4200, 1.3, True)
    chop = shaped(r, n, band(160, 520)) * np.maximum(0, sway(r, n, 9, 1.6) - 1.1)  # hull slapping over small bumps
    return lowb * .75 + mid * .6 + top * .32 + bub / bub.std() * .55 + chop * .35


def bed_rail(r, n):
    tear = np.maximum(.25, sway(r, n, 38, 1.1)); wide = sway(r, n, 5, .5)
    x = shaped(r, n, band(1300, 5200, -1)) * tear * .8 + shaped(r, n, band(5000, 15000, -3)) * sway(r, n, 60, .9) * .5 + shaped(r, n, band(380, 1200, -2)) * sway(r, n, 11, .9) * .55
    return x * wide + bubbles(r, n, 260, 900, 5200, 1, True) * .8


def bed_roar(r, n):
    churn = sway(r, n, 1.1, .5)
    low = shaped(r, n, band(70, 260, -1)) * sway(r, n, 5, 1.0); body = shaped(r, n, band(240, 1100, -3)) * sway(r, n, 8, .9)
    foam = shaped(r, n, band(1100, 9000, -5)) * sway(r, n, 16, .6)
    tumble = np.zeros(n)  # sheets of water collapsing one after another
    for t in np.cumsum(r.uniform(.16, .5, int(n / SR / .3))):
        b = boom(r, .7, r.uniform(110, 190), r.uniform(60, 100), r.uniform(.3, .6), .6) * r.uniform(.3, 1) ** 1.5; i = np.arange(len(b)) + secs(t); tumble[i % n] += b
    bub = bubbles(r, n, 700 * churn, 260, 3000, 1.4, True)
    return sat((low * .8 + body * .85 + foam * .42 + tumble * .9 + bub / bub.std() * .4) * churn * .38, 1.3)


def bed_tube(r, n):
    x = np.zeros(n)
    for f, q, g in ((118, 5, .7), (196, 8, 1), (312, 10, 1), (455, 12, .85), (640, 13, .7), (890, 12, .5), (1240, 10, .32), (1790, 8, .2)):
        x += shaped(r, n, lambda v: 1 / np.sqrt(1 + (q * (v / f - f / v)) ** 2)) * sway(r, n, 1.6, .8) * g
    drip = np.zeros(n)
    for _ in range(int(n / SR * 3)):  # drips from the ceiling, each answered by the walls
        b = bubbles(r, secs(.12), np.r_[np.full(20, 6000.), np.zeros(secs(.12) - 20)], 700, 2600, .3); i = r.integers(n)
        for j in range(9): np.add.at(drip, (np.arange(len(b)) + i + secs(.041 * j)) % n, b * .72 ** j)
    air = shaped(r, n, band(900, 4500, -5)) * sway(r, n, 3, .6)
    return x * .5 + air * .22 + drip * 1.6


def bed_wind(r, n):
    def whistle(lo, hi, q, seed):
        s = np.random.default_rng(seed); z = np.log(sway(s, n, .9, 1.) + 1e-9); z = (z - z.min()) / np.ptp(z); f = lo * (hi / lo) ** z
        src = shaped(s, n, lambda v: v ** -.25); y = sweep_svf(np.tile(src, 2), np.tile(f, 2), q, 1)[n:]  # the second lap is periodic
        return y / y.std() * (.35 + z)
    buffet = shaped(r, n, band(150, 600, -3)) * sway(r, n, 10, 1.1)
    return buffet * .7 + whistle(380, 1300, 2.2, 11) * .8 + whistle(900, 2600, 4, 12) * .32 + shaped(r, n, band(2500, 9000, -4)) * sway(r, n, 7, .7) * .25


def bed_under(r, n):
    rumble = shaped(r, n, band(70, 330, -4)) * sway(r, n, 2, .8); gurgle = bubbles(r, n, 75 * sway(r, n, 1.3, 2.2), 240, 1500, .5, True)
    hush = shaped(r, n, band(350, 1300, -6)) * sway(r, n, 3, .7)
    return rumble * .8 + gurgle / gurgle.std() * .9 + hush * .3


# ---------- one-shots ----------
def ui(r, v):
    n = secs(.16); t = np.arange(n) / SR; f = 760 * 2 ** (np.minimum(t / .05, 1) * .55)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * ad(n, .002, .11) + .3 * np.sin(4 * np.pi * np.cumsum(f) / SR) * ad(n, .002, .05)


def chime(r, m, d, bright=1.):
    """Glass marimba: a warm bar, a bell partial and a drop of water on the attack."""
    n = secs(d); t = np.arange(n) / SR; f = midi(m); x = np.zeros(n)
    for q, a, k in ((1, 1, 1), (1.003, .45, 1.1), (2, .22, .6), (3.93, .34 * bright, .32), (6.1, .1 * bright, .16), (9.6, .07 * bright, .09)):
        if f * q < 16000: x += a * np.sin(2 * np.pi * f * q * t) * np.exp(-6.91 * t / (d * k))
    drop = np.sin(2 * np.pi * np.cumsum(f * 1.5 * (1 + 2.2 * np.minimum(t / .03, 1))) / SR) * ad(n, .001, .045)
    return x * np.minimum(1, t / .0015) + drop * .22


def echo(x, gap, g, count=4, cut=3500):
    out = x.copy(); y = x
    for k in range(1, count):
        y = lp(y, cut, 1) * g; i = secs(gap * k)
        if i < len(x): out[i:] += y[:len(x) - i]
    return out


def start(r, v):
    n = secs(1.6); t = np.arange(n) / SR
    rise = np.sum([sweep_svf(r.standard_normal(n), 300 * 2 ** (np.minimum(t / .5, 1) * f), 1.2, 1) for f in (3.2, 4.4)], 0) * swell(n, ((0, 0), (.42, 1), (.52, .35), (1.5, 0)))
    chord = place(1.6, *((chime(r, m, 1.1), .42 + i * .035, g) for i, (m, g) in enumerate(((65, .9), (72, .8), (77, .8), (79, .5), (84, .5)))))
    return rise * .14 + echo(chord, .21, .42) * .45


def popup(r, v):
    water = splash(r, .75, (-14, -6, -3, -2, -4, -8, -13, -20), (.2, .25, .3, .34, .36, .3, .22, .15), .012)
    return place(.75, (slap(r, 300, .7), 0, .9), (thump(.25, 170, 95, .02, .12), 0, .7), (slap(r, 380, .8), .085 + .01 * v, .65), (water, .02, .3), (bubbles(r, secs(.5), swell(secs(.5), ((0, 900), (.4, 0))), 350, 2600), .05, .25))


def carve(r, v):
    n = secs(.85); t = np.arange(n) / SR; peak = r.uniform(.16, .26)
    f = 900 * 2 ** (1.9 * np.exp(-((t - peak) / .2) ** 2)); e = swell(n, ((0, 0), (peak * .5, .5), (peak, 1), (peak + .22, .42), (.83, 0)))
    src = r.standard_normal(n) * np.exp(.8 * lp(r.standard_normal(n), 45) / .06 * .5)
    x = sweep_svf(src, f, 1.1, 1) + .5 * sweep_svf(src, f * 3.1, .9, 1) + .55 * sweep_svf(r.standard_normal(n), f * .36, 1.3, 1)
    return x * e * .5 + bubbles(r, n, 1100 * e ** 1.5, 500, 4500) * .45


def spray(r, v):
    n = secs(.9); at = .015 + .01 * v
    fan = splash(r, .9, (-40, -22, -10, -4, -1, -1, -4, -9), (.1, .14, .2, .28, .36, .42, .4, .32), .03 + .01 * v, .9)
    return fan * .5 + drops(r, n, swell(n, ((0, 0), (at + .1, 900), (.35, 520), (.85, 0)))) * .5


def lip(r, v):
    """The crack of the sheet, then its weight, then the foam it throws up."""
    n = secs(1.25)
    crack = splash(r, .2, (-30, -10, 0, 4, 5, 4, 1, -4), (.03, .03, .035, .035, .03, .025, .02, .015), .0006, .3)
    foam = splash(r, 1.2, (-8, -3, -1, -2, -4, -7, -12, -18), (.6, .7, .75, .8, .85, .8, .6, .4), .03, .9)
    x = place(1.25, (crack, 0, 1.25), (boom(r, 1.1, 210 - 15 * v, 78 + 5 * v, .5, .9), .006, .9), (crack * .7, .03 + .012 * v, .8), (boom(r, .7, 150, 85, .3, .5), .13 + .03 * v, .4), (foam, .03, .28))
    return sat(x + bubbles(r, n, swell(n, ((0, 0), (.1, 1600), (1.1, 0))), 300, 2800) * .25, 1.4)


def launch(r, v):
    n = secs(.9); t = np.arange(n) / SR
    whip = sweep_svf(r.standard_normal(n), 500 * 2 ** (2.6 * np.minimum(t / .3, 1) - .8 * np.maximum(0, t - .3)), 1.5, 1) * swell(n, ((0, .2), (.13, 1), (.35, .5), (.88, 0)))
    return place(.9, (slap(r, 460, .5), 0, .55), (whip, 0, .55), (splash(r, .8, (-30, -14, -6, -2, 0, -1, -5, -10), (.1, .14, .2, .3, .36, .36, .3, .2), .008), .01, .3), (thump(.3, 120, 230, .05, .16), 0, .4))


def grab(r, v):
    n = secs(.28); squeak = np.sin(2 * np.pi * np.cumsum(620 * (1 + .5 * np.arange(n) / n)) / SR) * swell(n, ((0, 0), (.05, 1), (.09, 0), (.27, 0)))
    return place(.28, (slap(r, 540 + 90 * v, .9), 0, .8), (thump(.2, 260, 170, .01, .07), 0, .5), (squeak, .01, .06), (slap(r, 700, .6), .045, .3))


def land(r, v):
    n = secs(.85)
    sheet = splash(r, .85, (-10, -3, 0, 0, -1, -3, -7, -13), (.16, .22, .28, .34, .38, .38, .32, .22), .004)
    return place(.85, (slap(r, 260 + 25 * v, .8), 0, 1), (boom(r, .5, 190, 95, .22, .4), 0, .75), (sheet, .008, .3), (drops(r, secs(.6), swell(secs(.6), ((0, 0), (.1, 500), (.58, 0)))), .18, .4))


def land_hard(r, v):
    sheet = splash(r, 1.2, (-6, 0, 2, 1, 0, -2, -6, -12), (.4, .45, .5, .55, .6, .55, .45, .3), .004, .8)
    return sat(place(1.2, (slap(r, 210, 1), 0, 1.1), (boom(r, 1., 220, 68, .5, .9), 0, 1.3), (slap(r, 300, .7), .07, .5), (sheet, .006, .42), (bubbles(r, secs(.9), swell(secs(.9), ((0, 0), (.08, 1500), (.88, 0))), 260, 2400), .06, .3)), 1.5)


def tube_in(r, v):
    """The curtain sweeps over: brightness is swallowed downward, a hollow note opens underneath, and the first drips ring."""
    n = secs(1.6); t = np.arange(n) / SR; e = swell(n, ((0, 0), (.3, 1), (.5, .55), (1.55, 0)))
    x = sweep_svf(r.standard_normal(n), 7000 * 2 ** (-4.6 * np.minimum(t / .55, 1) ** .8), .9, 0) * e
    hollow = sum(sweep_svf(r.standard_normal(n), np.full(n, f), 16, 1) * g for f, g in ((131, 1.6), (196, 1.6), (311, 1.4), (466, 1), (698, .6))) * swell(n, ((0, 0), (.35, .5), (.6, 1), (1.55, 0)))
    whomp = place(1.6, (boom(r, .9, 170, 78, .5, .5), .3, .8))
    drips = echo(place(1.6, *((bubbles(r, secs(.1), np.r_[np.full(30, 4000.), np.zeros(secs(.1) - 30)], 700, 2200, .3), a, .5) for a in (.62, .81, 1.02))), .055, .7, 7)
    return x * .6 + hollow * 2.2 + whomp * .4 + drips * .7


def tube_out(r, v):
    """Pressure builds for an instant, then light: a bright burst, spray everywhere and a shimmer on top."""
    n = secs(1.7); t = np.arange(n) / SR; hit = .13
    suck = sweep_svf(r.standard_normal(n), 250 * 2 ** (5 * np.minimum(t / hit, 1) ** 1.5), 1.3, 1) * swell(n, ((0, 0), (hit * .9, 1), (hit + .02, 0), (1.6, 0)))
    burst = splash(r, 1.5, (-8, -1, 1, 2, 3, 3, 1, -3), (.3, .4, .5, .62, .75, .85, .85, .7), .006, .8)
    glass = sum(np.sin(2 * np.pi * midi(m) * t + r.uniform(0, 6)) * np.exp(-6.91 * np.maximum(0, t - hit - i * .022) / .9) * (t > hit + i * .022) for i, m in enumerate((89, 96, 101, 103, 108)))
    return sat(place(1.7, (suck, 0, .4), (boom(r, .8, 260, 90, .35, .5), hit, .9), (burst, hit, .42), (glass, 0, .035), (drops(r, secs(1.4), swell(secs(1.4), ((0, 0), (.15, 1300), (.6, 500), (1.38, 0)))), hit + .08, .5)), 1.3)


def close(r, v):
    """The whole wall comes down: a rising hiss, three collapsing masses and a long field of foam."""
    n = secs(2.3); foam = splash(r, 2.2, (-3, 1, 1, 0, -3, -6, -11, -18), (1.4, 1.5, 1.6, 1.7, 1.8, 1.7, 1.3, .9), .14, 1.)
    crack = splash(r, .3, (-20, -6, 2, 5, 5, 3, 0, -5), (.05, .06, .06, .06, .05, .04, .03, .02), .001, .4)
    return sat(place(2.3, (crack, .1, .7), (boom(r, 1.6, 200, 58, .9, .9), .1, 1.4), (boom(r, 1.2, 170, 66, .6, .8), .27, 1.), (crack, .27, .4), (boom(r, 1.3, 150, 60, .8, .8), .52, .9), (foam, .06, .42)) + bubbles(r, n, swell(n, ((0, 0), (.3, 2200), (2.2, 0))), 220, 2400) * .35, 1.6)


def wobble(r, v):
    out = []; t = 0.
    for i in range(4 + v % 2): out.append((slap(r, r.uniform(280, 420), .9), t, r.uniform(.5, 1) * (1 - .1 * i))); t += r.uniform(.05, .095)
    return place(.55, *out, (splash(r, .5, (-20, -9, -4, -3, -6, -10, -16, -24), (.2, .25, .3, .32, .3, .25, .2, .1), .02), .02, .16))


def wipeout(r, v):
    """Body and board hit, the crash folds over, and the ears go under."""
    n = secs(2.4); t = np.arange(n) / SR
    crash = place(2.4, (slap(r, 230, 1), 0, 1), (boom(r, 1.3, 230, 62, .7, 1), 0, 1.3), (slap(r, 330, .8), .11, .7), (splash(r, 1.6, (-4, 1, 3, 3, 1, 0, -4, -9), (.9, .9, .9, .9, .9, .8, .6, .4), .004, 1.), .004, .5), (boom(r, 1., 160, 70, .5, .7), .2, .8))
    sunk = sweep_svf(crash, 350 + 17000 * np.exp(-np.maximum(0, t - .28) / .13), .75, 0)
    gurgle = bubbles(r, n, swell(n, ((0, 0), (.35, 0), (.6, 420), (1.2, 160), (2.3, 0))), 230, 1300, .5)
    return sat(sunk, 1.5) + gurgle * .55 + thump(2.4, 90, 48, .3, 1.6) * .25 * swell(n, ((0, 0), (.4, 1), (2.3, 0)))


def score(r, v): return chime(r, 77 + 12 * v, .9 - .15 * v, 1 - .3 * v)


def best(r, v):
    notes = ((65, 0), (69, .09), (72, .18), (77, .27), (79, .36), (84, .45), (89, .63))
    x = place(2.4, *((chime(r, m, 1.5), a, .65 if a < .6 else .9) for m, a in notes), *((chime(r, m, 1.7, .6), .63, .5) for m in (65, 72, 77, 81)))
    n = len(x); glitter = drops(r, n, swell(n, ((0, 0), (.5, 0), (.7, 500), (2, 0))), 3000, 8000)
    return echo(x, .18, .38) * .5 + glitter * .16 + place(2.4, (boom(r, .7, 170, 87, .4, .3), .63, .35))


def result(r, v):
    x = place(1.9, *((chime(r, m, 1.6, .8), a, g) for m, a, g in ((53, 0, .9), (65, 0, .8), (72, .06, .7), (79, .12, .6), (81, .18, .6), (84, .3, .5))))
    return echo(x, .24, .4) * .5 + splash(r, 1.9, (-40, -30, -18, -12, -10, -10, -13, -18), (.3, .4, .6, .8, 1, 1, .8, .6), .25) * .05


# name: (render, seconds of loop, loudness when fully open)
BEDS = {'rush': (bed_rush, 4., -24), 'rail': (bed_rail, 3., -22), 'roar': (bed_roar, 7., -19.5), 'tube': (bed_tube, 4.5, -23), 'wind': (bed_wind, 4., -20.5), 'under': (bed_under, 5., -20)}
# name: (render, variations, loudest 100 ms in the mix)
CUES = {'ui': (ui, 1, -21), 'start': (start, 1, -15), 'popup': (popup, 2, -15), 'carve': (carve, 3, -16.5), 'spray': (spray, 3, -17.5), 'lip': (lip, 3, -11.5), 'launch': (launch, 2, -14.5),
        'grab': (grab, 2, -18.5), 'land': (land, 3, -13.5), 'landHard': (land_hard, 2, -11), 'tubeIn': (tube_in, 1, -13.5), 'tubeOut': (tube_out, 1, -11), 'close': (close, 1, -10), 'wobble': (wobble, 3, -17),
        'wipeout': (wipeout, 1, -10), 'score': (score, 2, -15.5), 'best': (best, 1, -13), 'result': (result, 1, -14.5)}


def render_bed(name):
    make, d, _ = BEDS[name]; n = secs(d); X = np.fft.rfft(make(rng('surf-bed-' + name), n)); f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(X * 1 / np.sqrt(1 + (55 / np.maximum(f, 1)) ** 4), n)
    k = np.abs(x).max(); return norm(np.tanh(x / k * 1.6), .85)


def render_cue(name): return [fit(CUES[name][0](rng(f'surf-{name}-{i}'), i)) for i in range(CUES[name][1])]
