"""Combat sound, synthesised from impacts, resonators and shaped noise. Each function returns one variation."""
import numpy as np
from dsp import *

D6 = 1174.66  # steel sings on the score's tonic


def noise(r, d): return r.standard_normal(secs(d))
def glide(d, *pts):
    """Exponential interpolation through (time, frequency) points."""
    t, f = zip(*pts); return np.exp(np.interp(times(d), t, np.log(f)))
def shape(d, *pts):
    t, a = zip(*pts); return np.interp(times(d), t, a) ** 1.5


def whoosh(r, d, peak, lo, hi, weight=.3, edge=.0):
    """Air torn by a blade: band noise whose centre follows tip speed, a vortex tone, a low push of air."""
    n = secs(d); t = np.arange(n) / SR
    e = np.where(t < peak, (t / peak) ** 2.2, np.exp(-(t - peak) / (d - peak) * 5.2)) * np.minimum(1, (d - t) / .03)
    speed = np.where(t < peak, t / peak, np.exp(-(t - peak) / (d - peak) * 1.6))
    f = lo + (hi - lo) * speed ** 1.4; x = r.standard_normal(n)
    air = sweep_svf(x, f, 1.3, 1) + .55 * sweep_svf(x, f * 1.9, 2.2, 1)
    flutter = 1 + .3 * lp(r.standard_normal(n), 28) * 25
    tone = np.sin(2 * np.pi * np.cumsum(f * .42 * (1 + .01 * lp(r.standard_normal(n), 60) * 14)) / SR) * .10
    low = lp(r.standard_normal(n), 170) * 5 * weight * e ** 1.4
    y = (air * np.clip(flutter, .3, 1.8) + tone) * e + low
    if edge:  # the edge itself whistles briefly
        fr, tt, am = blade(r, 300, 7, .35); y += edge * modal(noise(r, .02) * .02, fr, tt, am, n) * e
    return y


def scrape(r, d, f1, rough=60, t60=.25):
    """Steel sliding on steel: stick-slip noise bursts ringing the blade."""
    n = secs(d); t = np.arange(n) / SR
    gate = np.abs(signal_noise(r, n, rough)) ** 1.3
    exc = hp(r.standard_normal(n), 1500) * gate * .02 * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .7
    return modal(exc, *blade(r, f1, 9, t60, tilt=.35, damp=4000), n)
def signal_noise(r, n, f):
    x = lp(r.standard_normal(n), f); return x / (np.std(x) * 1.5)


def plates(r, d, count, spread, f=(420, 2600), t60=.09):
    """Armour plates knocking together."""
    out = np.zeros(secs(d))
    for _ in range(count):
        fr = r.uniform(*f) * np.array([1, 1.47, 2.09, 2.56, 3.7, 4.9]) * r.uniform(.96, 1.04, 6)
        x = modal(contact(r, .3, 1, .008), fr, t60 * r.uniform(.6, 1.4) / np.sqrt(fr / fr[0]), np.array([1, .8, .7, .5, .35, .2]), secs(.3))
        out = out + place(d, (norm(x, 1), abs(r.normal(0, spread)), r.uniform(.4, 1)))
    return out


def growl(r, d, f0, env, vowel=((330, 90), (620, 120), (2100, 300)), breath=.5):
    """A voice worn down to ash: jittered low pulses and breath through a throat."""
    n = secs(d); f = np.interp(times(d), *zip(*f0)) * (1 + .09 * signal_noise(r, n, 22))
    ph = np.cumsum(f) / SR; sub = 1 + .55 * np.sign(np.sin(np.pi * ph))  # period doubling gives the rasp
    src = (np.exp(-9 * (ph % 1)) - .11) * sub + breath * .3 * r.standard_normal(n) * (.4 + .6 * (ph % 1 < .4))
    y = sum(bp(src, c - w, c + w, 1) * g for (c, w), g in zip(vowel, (1, .8, .3)))
    return sat(norm(y, 1) * 1.0, 1.6) * shape(d, *env)


def ash(r, d, decay, amount=1.):
    x = bp(noise(r, d), 700, 5200) * .25 * ad(secs(d), .01, decay)
    return (x + grains(r, d, lambda t: 900 * np.exp(-t / decay * 3.5), 900, 6500, size=.003)) * amount


def fire(r, d, env, lo=140, hi=2600):
    """Rushing flame: turbulent low roar, tearing mid band and crackle."""
    n = secs(d); turb = np.clip(.65 + .5 * signal_noise(r, n, 17), .1, 2)
    e = shape(d, *env); x = r.standard_normal(n)
    y = lp(x, 420) * 1.6 * turb + sweep_svf(x, lo + (hi - lo) * e, .8, 1) * 1.1 + hp(x, 3500) * .10 * turb
    return y * e + grains(r, d, lambda t: 260 * np.ones_like(t), 1200, 5000, size=.002) * e * .7


def sparks(r, d): return hp(grains(r, d, lambda t: 1500 * np.exp(-t / .09) + 60 * np.exp(-t / .3), 4500, 14000, size=.0022), 3500)


# ---------- clashes ----------
def clang(r, t60, f=(205, 262), hard=.11):
    """Two blades struck by one contact, each ringing in its own hands."""
    n = secs(max(.3, t60 * 1.3)); c = contact(r, hard, 3)
    a = modal(c, *blade(r, f[0] * r.uniform(.97, 1.03), 9, t60), n); b = modal(c, *blade(r, f[1] * r.uniform(.97, 1.03), 8, t60 * .7), n)
    return norm(a, 1) + .8 * norm(b, 1)


def crack(r, hz=2600, d=.035): return norm(hp(noise(r, d), hz) * np.exp(-times(d) / .006), 1)


def parry(r, i):
    d = .95
    return sat(place(d, (clang(r, 1.5), .001, .75), (crack(r), 0, .5), (thump(.2, 230, 88, .02, .15), 0, .5),
                     (norm(bp(noise(r, .08), 500, 1500) * ad(secs(.08), .001, .06), 1), 0, .4), (sparks(r, .3), .004, .12)), 1.5)


def perfect_hit(r, i):
    """The weight of a perfect parry: snap, bite of steel, chest-height knock and a sub drop. Never pitched."""
    d = .9
    low = thump(.75, 165, 47, .038, .55); knock = thump(.2, 520, 210, .014, .11)
    snap = norm(hp(noise(r, .03), 1800) * np.exp(-times(.03) / .0035), 1)
    return sat(place(d, (snap, 0, .8), (clang(r, .6, (225, 290), .07), .0005, .85), (low, 0, .72), (knock, 0, .8),
                     (norm(bp(noise(r, .12), 350, 1300) * ad(secs(.12), .001, .09), 1), 0, .6), (sparks(r, .7), .003, .22)), 2.1)


def perfect_ring(r, i):
    """The song of the blade: near-harmonic partials on D, split pairs beating slowly. The engine raises its pitch with the streak."""
    d = 2.6; out = []
    for ch in (0, 1):
        ratios = np.array([.5, 1, 1.0032, 1.4983, 2, 2.0061, 2.997, 3.0111, 4.021, 5.43, 6.79, 8.93])
        amp = np.array([.20, 1, .62, .42, .62, .4, .40, .24, .2, .16, .1, .06]) * r.uniform(.85, 1.15, 12)
        t60 = np.array([1.3, 2.5, 2.2, 1.7, 2.0, 1.7, 1.3, 1.2, .95, .6, .4, .25])
        f = D6 * ratios * (1 + r.normal(0, .0004, 12))
        x = norm(modal(contact(r, .06, 1, .003), f, t60, amp, secs(d)), 1)
        x += .16 * norm(modal(contact(r, .06, 3), *blade(r, 251, 10, .8, .3), secs(d)), 1)
        t = times(d); bloom = 1 + .35 * np.exp(-((t - .19) / .1) ** 2)  # swells as the freeze lets go
        out.append(fade(x * bloom, .5))
    return np.stack(out)


def guard(r, i):
    """Dull block: short damped steel, wrist and shoulder."""
    return sat(place(.5, (clang(r, .2, (180, 228), .2), 0, .75), (thump(.22, 190, 82, .025, .16), 0, .7), (lp(crack(r, 1200, .03), 5000), 0, .4),
                     (norm(scrape(r, .16, 240), 1), .012, .22), (plates(r, .4, 2, .02), .01, .16)), 1.4)
def guard_boss(r, i):
    return sat(place(.6, (clang(r, .3, (150, 192), .16), 0, .8), (thump(.25, 165, 70, .03, .2), 0, .6), (crack(r, 1500, .03), 0, .35), (plates(r, .5, 5, .03, (300, 1700), .12), .006, .3)), 1.4)


# ---------- wounds ----------
def cut(r, d, f0, f1): return norm(sweep_svf(noise(r, d), glide(d, (0, f0), (d, f1)), 1.1, 1) * ad(secs(d), .002, d * .85), 1)


def hit(r, i):
    return sat(place(.55, (cut(r, .11, 6200, 1500), 0, .5), (thump(.25, 210, 72, .022, .17, .3), .003, .85), (plates(r, .4, 3, .014), .004, .32),
                     (norm(bp(noise(r, .07), 280, 1400) * ad(secs(.07), .001, .06), 1), .002, .75), (ash(r, .5, .3), .02, .3)), 1.5)
def hit_heavy(r, i):
    return sat(place(.9, (cut(r, .17, 6800, 900), 0, .55), (thump(.5, 190, 52, .034, .36, .4), .003, 1.), (plates(r, .6, 6, .03, (260, 1900), .14), .004, .42),
                     (norm(bp(noise(r, .12), 240, 1200) * ad(secs(.12), .001, .1), 1), .002, .9), (ash(r, .85, .55), .03, .42)), 2.)
def hit_riposte(r, i):
    """Quick and bright, answering the parry."""
    return sat(place(.8, (cut(r, .10, 9000, 2400), 0, .8), (thump(.3, 240, 64, .022, .22, .5), .002, .9), (clang(r, .32, (262, 340), .08), .002, .24), (plates(r, .4, 3, .015), .005, .3), (ash(r, .7, .4), .02, .35)), 1.8)
def hurt(r, i):
    """The player's own body: muffled, close and low, with a dissonant sting under it."""
    sting = sum(np.sin(2 * np.pi * f * times(.6)) * ad(secs(.6), .002, .4) for f in (311.1, 329.6, 220 * 2 ** (1 / 12)))
    return sat(place(.8, (thump(.45, 150, 50, .03, .32), 0, .85), (norm(bp(noise(r, .13), 260, 1500) * ad(secs(.13), .001, .1), 1), 0, 1.1), (cut(r, .12, 3800, 1100), 0, .55),
                     (sting / 3, 0, .22), (growl(r, .34, ((0, 165), (.34, 105)), ((0, 0), (.03, 1), (.12, .6), (.34, 0)), ((560, 130), (1050, 160), (2500, 300)), 1.2), .035, .24), (cloth(r, 0), .03, .2)), 1.9)


def deathblow(r, i):
    """Thrust, held breath while the world freezes, then the ash lets go."""
    d = 3.0
    gong = modal(contact(r, .8, 0), 73.42 * np.array([1, 1.51, 2.01, 2.76, 3.02, 4.2, 5.1, 6.7]), np.array([2.6, 2.2, 2.2, 1.6, 1.5, 1., .8, .5]), np.array([1, .7, .8, .5, .5, .35, .3, .2]), secs(2.8))
    return sat(place(d, (norm(hp(noise(r, .03), 1500) * np.exp(-times(.03) / .004), 1), 0, .75), (cut(r, .22, 7800, 700), 0, .7), (thump(1.1, 190, 38, .05, .85, .5), 0, 1.), (norm(bp(noise(r, .2), 260, 1400) * ad(secs(.2), .001, .16), 1), 0, .8),
                     (clang(r, .5, (170, 214), .1), .002, .38), (plates(r, .8, 7, .04, (240, 1500), .16), .004, .4), (norm(gong, 1), .003, .42),
                     (thump(1.3, 90, 32, .09, 1.1), .21, .75), (fire(r, 1.7, ((0, 0), (.06, 1), (.35, .5), (1.7, 0))), .2, .5), (ash(r, 2.2, 1.7), .22, .5)), 2.)


def broken_boss(r, i):
    """Posture shatters: a cracking burst, falling plates and a low bell saying 'now'."""
    d = 2.4; f = 146.83 * np.array([.5, 1, 1.189, 1.5, 2, 2.52, 3.01, 4.1, 5.4])
    bell = modal(contact(r, .3, 0), f, np.array([2.2, 2, 1.7, 1.4, 1.3, .8, .7, .5, .3]), np.array([.8, 1, .7, .5, .8, .4, .4, .3, .2]), secs(2.4))
    shatter = grains(r, .5, lambda t: 700 * np.exp(-t / .08), 1500, 8000, size=.008)
    return sat(place(d, (crack(r, 900, .08), 0, .8), (thump(.9, 240, 41, .05, .75), 0, 1.1), (plates(r, 1.1, 12, .12, (300, 2400), .18), 0, .5), (norm(shatter, 1), .002, .5), (norm(bell, 1), .004, .6), (ash(r, 1.2, .8), .05, .3)), 1.9)
def broken_player(r, i):
    """Guard gives way: a jarring clang that sags in pitch."""
    d = 1.5; n = secs(d); t = np.arange(n) / SR
    sag = 311 * (1 - .16 * (1 - np.exp(-t / .25)))
    tone = sum(np.sin(2 * np.pi * np.cumsum(sag * m) / SR) * g * ad(n, .002, dd) for m, g, dd in ((1, 1, 1.2), (1.06, .8, 1.), (2.41, .5, .6), (3.9, .3, .3)))
    return sat(place(d, (clang(r, .3, (140, 171), .2), 0, .6), (thump(.8, 170, 44, .06, .6), 0, 1.), (tone / 2.6, 0, .42), (plates(r, .9, 5, .1, (500, 2800), .1), .03, .3), (norm(scrape(r, .5, 200), 1), .06, .25)), 1.8)


# ---------- motion ----------
def swing(r, i): return whoosh(r, .30, .11, 420, 2500 + 250 * i % 700, .25, .3)
def swing_heavy(r, i): return whoosh(r, .46, .19, 240, 1750, .7, .3)
def swing_boss(r, i): return whoosh(r, .42, .06, 210, 1500, .8, .2) + place(.42, (plates(r, .3, 2, .03, (300, 1300)), .02, .05))
def swing_boss_heavy(r, i): return whoosh(r, .60, .08, 130, 1050, 1.3, .15) + place(.60, (plates(r, .4, 3, .04, (240, 1000)), .02, .06))
def swing_flurry(r, i): return whoosh(r, .26, .045, 380, 2300, .35, .4)


def cloth(r, i):
    d = .28; n = secs(d); g = np.clip(signal_noise(r, n, 45), 0, 2)
    return bp(noise(r, d), 450, 3800, 1) * g * shape(d, (0, 0), (.05, 1), (.16, .5), (d, 0))
def armour(r, i): return place(.5, (plates(r, .45, 4, .06, (480, 3000), .06), .005, .7), (norm(cloth(r, 0), 1), 0, .25), (thump(.12, 140, 90, .02, .09), 0, .25))
def step(r, i):
    d = .24
    return place(d, (thump(.1, 150, 74, .012, .07), 0, .8), (norm(lp(noise(r, .03), 1500) * ad(secs(.03), .001, .02), 1), 0, .45), (grains(r, .18, lambda t: 1400 * np.exp(-((t - .05) / .035) ** 2), 1600, 7500, size=.0025), .01, .6), (norm(cloth(r, 0), 1), .0, .07))
def step_boss(r, i):
    d = .5
    return place(d, (thump(.28, 105, 44, .025, .2), 0, 1.), (norm(lp(noise(r, .05), 800) * ad(secs(.05), .001, .04), 1), 0, .5), (grains(r, .25, lambda t: 1500 * np.exp(-((t - .05) / .05) ** 2), 900, 4800, size=.004), .01, .5), (plates(r, .4, 3, .05, (360, 1800), .08), .02, .28))
def dodge(r, i):
    return place(.6, (norm(whoosh(r, .36, .09, 250, 900, .6), 1), 0, .8), (norm(cloth(r, 0), 1), .01, .55), (norm(cloth(r, 0), 1), .24, .3), (grains(r, .45, lambda t: 1600 * np.exp(-((t - .28) / .07) ** 2) + 500 * np.exp(-t / .05), 1200, 6000), 0, .5), (thump(.1, 130, 70, .012, .08), .27, .5))
def evade(r, i):
    """Time thins for a moment: a blade passing close, then a soft open fifth."""
    d = 1.1; t = times(d)
    glass = sum(np.sin(2 * np.pi * f * t) * ad(len(t), .05, dd) for f, dd in ((587.3, .9), (880, .8), (1174.7, .7), (1763, .4)))
    return place(d, (norm(whoosh(r, .45, .16, 900, 5200, 0), 1), 0, .6), (glass / 4, .06, .5))
def heal(r, i):
    """Embers gathered in the palm: a breath of flame and three warm bell tones."""
    d = 1.8; parts = [(norm(fire(r, .9, ((0, 0), (.2, 1), (.9, 0)), 120, 900), 1), 0, .3)]
    for k, (m, g) in enumerate(((62, 1), (69, .8), (74, .7))):
        f = midi(m); parts.append((norm(modal(contact(r, .9, 0), f * np.array([1, 2.0, 3.01, 4.2]), np.array([1.4, 1, .6, .3]), np.array([1, .5, .25, .1]), secs(1.4)), 1), .02 + .085 * k, .5 * g))
    return place(d, *parts)


# ---------- warnings ----------
def draw(r, d, f1, rise): return norm(scrape(r, d, f1, 90, .3) * shape(d, (0, .35), (d * .7, 1), (d, 0)) + .0 * rise, 1)
def tg_slash(r, i):
    """Leather, armour and the blade's edge being turned toward you."""
    d = .55; return place(d, (norm(draw(r, .38, 230, 0), 1), .02, .75), (plates(r, .4, 4, .05), 0, .4), (norm(cloth(r, 0), 1), 0, .3), (growl(r, .3, ((0, 92), (.3, 78)), ((0, 0), (.06, 1), (.3, 0))), .03, .35))
def tg_quick(r, i):
    d = .32; return place(d, (norm(draw(r, .2, 300, 0), 1), .0, .8), (plates(r, .25, 2, .015, (700, 3000)), 0, .5))
def tg_thrust(r, i):
    """Long steel rasp climbing to a point."""
    d = .7; f = glide(.6, (0, 900), (.6, 3600))
    ring = sweep_svf(scrape(r, .6, 260, 140, .3), f, 1.6, 1) * shape(.6, (0, .3), (.5, 1), (.6, 0))
    return place(d, (norm(ring, 1), .0, .9), (plates(r, .3, 3, .03), 0, .35), (growl(r, .45, ((0, 74), (.45, 108)), ((0, 0), (.3, 1), (.45, 0))), .1, .35))
def tg_overhead(r, i):
    """A heavy body heaving the blade up: long rising breath, straining plates."""
    d = 1.; return place(d, (growl(r, .85, ((0, 58), (.6, 88), (.85, 96)), ((0, 0), (.55, 1), (.75, .9), (.85, 0))), .0, .8), (plates(r, .8, 6, .25, (260, 1500), .12), .0, .35), (norm(draw(r, .7, 170, 0), 1), .08, .35), (norm(lp(noise(r, .8), 300) * shape(.8, (0, 0), (.7, 1), (.8, 0)), 1), .05, .4))
def tg_leap(r, i):
    """Ground shoved away, then a body rising over you."""
    d = 1.; return place(d, (norm(step_boss(r, 0), 1), .0, .5), (norm(step_boss(r, 0), 1), .30, .95), (growl(r, .5, ((0, 82), (.3, 124), (.5, 98)), ((0, 0), (.14, 1), (.5, 0)), ((520, 130), (980, 160), (2400, 300))), .28, .7), (norm(whoosh(r, .55, .42, 160, 900, .6), 1), .36, .5))
def tg_flurry(r, i):
    d = .28; return place(d, (norm(draw(r, .16, 340, 0), 1), 0, .7), (growl(r, .18, ((0, 118), (.18, 96)), ((0, 0), (.03, 1), (.18, 0))), 0, .5))
def tg_delay(r, i):
    """Raised and held. The tone stays level and thins out, so it says 'wait' without saying when."""
    d = 1.7; n = secs(d); t = np.arange(n) / SR
    hold = sum(np.sin(2 * np.pi * f * t + r.uniform(0, 6)) * g for f, g in ((293.7, .6), (296.2, .5), (587.3, 1), (591.5, .8), (622.3, .7), (1174.7, .35), (1244.5, .3)))
    hold = hold / 2.8 * shape(d, (0, 0), (.38, 1), (.6, .75), (1.7, 0)) * (1 + .15 * signal_noise(r, n, 7))
    creak = norm(scrape(r, 1.4, 150, 14, .12) , 1)
    return place(d, (growl(r, .4, ((0, 64), (.4, 84)), ((0, 0), (.22, 1), (.4, 0))), 0, .6), (plates(r, .4, 4, .08, (300, 1600), .1), 0, .4), (hold, 0, .6), (creak, .2, .3))
def tg_wave(r, i):
    """Fire drawn along the blade: an inhaling flame with a hollow whistle."""
    d = .95; f = glide(.76, (0, 220), (.76, 740))
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * shape(.76, (0, 0), (.68, 1), (.76, 0))
    return place(d, (norm(fire(r, .85, ((0, 0), (.08, .35), (.7, 1), (.85, 0)), 160, 3200), 1), 0, .9), (whistle, 0, .16), (plates(r, .3, 3, .03), 0, .25))
def tg_perilous(r, i):
    """
    The unparryable attack. Three hammered strokes, a dissonance (D, Eb, Ab) nothing else in the game uses,
    a rough 31 Hz tremor and a horn that climbs until the sweep lands at 820 ms.
    """
    d = 1.25; n = secs(d); parts = []
    for k, (at, up) in enumerate(((0, 0), (.13, 0), (.26, 6))):
        f = midi(74 + up) * np.array([.5, 1, 1.0595, 1.4142, 2.0, 2.12, 2.83, 4.1])
        x = norm(modal(contact(r, .12, 0), f, np.array([.5, .6, .6, .5, .35, .35, .25, .15]) * (.55 if k < 2 else 1.5), np.array([.5, 1, .9, .8, .6, .5, .4, .25]), secs(1.)), 1)
        parts += [(x, at, .75 + .12 * k), (crack(r, 2200, .02), at, .3), (thump(.16, 210, 78, .02, .12), at, .6)]
    t = np.arange(n) / SR; g = 2 ** (np.interp(t, (0, .26, .82), (0, 0, 6)) / 12)
    horn = np.zeros(n)
    for m in (50, 51, 56):
        ph = np.cumsum(midi(m) * g * (1 + .004 * signal_noise(r, n, 9))) / SR
        horn += sum(np.sin(2 * np.pi * h * ph) / h ** .7 for h in range(1, 14))
    horn = norm(horn, 1) * (1 + .5 * np.sin(2 * np.pi * 31 * t)) * shape(d, (0, .4), (.1, .7), (.78, 1), (.84, .3), (1.05, 0), (d, 0))
    return sat(place(d, *parts, (horn, 0, .5)), 1.7)


# ---------- fire, phase and falls ----------
def wave(r, i):
    d = 1.5; return sat(place(d, (norm(whoosh(r, .5, .06, 180, 1700, .9), 1), 0, .8), (norm(fire(r, 1.5, ((0, 0), (.05, 1), (.4, .6), (1.5, 0))), 1), 0, .85), (thump(.5, 130, 50, .05, .35), 0, .7)), 1.4)
def wave_reflect(r, i):
    """Fire turned back: flares at the contact and recedes, darkening as it goes."""
    d = 1.4; x = fire(r, d, ((0, 0), (.03, 1), (.3, .7), (d, 0)), 200, 4200)
    x = sweep_svf(x, glide(d, (0, 9000), (.35, 3500), (d, 350)), .7, 0)
    return sat(place(d, (norm(x, 1), .0, .95), (norm(whoosh(r, .8, .10, 300, 2300, .4), 1), .03, .6)), 1.3)
def wave_hit(r, i):
    d = 1.5; return sat(place(d, (thump(.8, 170, 42, .045, .6), 0, 1.), (norm(lp(noise(r, .2), 1600) * ad(secs(.2), .001, .15), 1), 0, .7), (norm(fire(r, 1.3, ((0, 1), (.12, .8), (1.3, 0)), 150, 2200), 1), 0, .7), (ash(r, 1.4, 1.), .02, .5)), 1.8)
def phase(r, i):
    """Rage: a blow to the ground, a torn roar, and flame that builds until he moves again at 1.7 s."""
    d = 3.0
    roar = growl(r, 1.6, ((0, 70), (.25, 128), (.9, 112), (1.6, 58)), ((0, 0), (.12, 1), (.9, .85), (1.6, 0)), ((560, 170), (1020, 200), (2500, 420)), .9)
    lower = growl(r, 1.7, ((0, 48), (.3, 74), (1.7, 40)), ((0, 0), (.2, 1), (1.7, 0)), ((300, 110), (720, 160), (1900, 300)), .6)
    return sat(place(d, (thump(1.4, 150, 34, .07, 1.2, .4), 0, 1.1), (crack(r, 700, .08), 0, .6), (roar, .06, .7), (lower, .06, .6), (norm(fire(r, 2.7, ((0, .5), (.1, .8), (.6, .5), (1.65, 1), (1.8, .5), (2.7, 0)), 130, 2400), 1), 0, .6), (plates(r, 1., 8, .2, (260, 1600), .15), 0, .3)), 1.9)
def fall_player(r, i):
    return place(1.6, (norm(cloth(r, 0), 1), .1, .4), (thump(.3, 120, 62, .02, .2), .42, .8), (norm(lp(noise(r, .1), 900) * ad(secs(.1), .001, .08), 1), .42, .5), (thump(.35, 100, 52, .02, .25), .68, 1.), (norm(cloth(r, 0), 1), .66, .5), (clang(r, .35, (240, 312), .2), .86, .22), (clang(r, .25, (240, 312), .2), 1.02, .1), (ash(r, .8, .5), .7, .3))
def fall_boss(r, i):
    return sat(place(3.2, (growl(r, 1.1, ((0, 90), (1.1, 38)), ((0, 0), (.1, 1), (1.1, 0)), breath=1.2), .1, .5), (norm(step_boss(r, 0), 1), .55, .8), (thump(.8, 95, 36, .04, .6), 1.15, 1.1), (plates(r, 1.4, 16, .22, (240, 2000), .2), 1.13, .65), (norm(lp(noise(r, .2), 700) * ad(secs(.2), .001, .15), 1), 1.15, .6), (clang(r, .6, (170, 214), .2), 1.42, .2), (ash(r, 2., 1.8), 1.2, .8)), 1.4)


def weight(x):
    """Loudness of the loudest 100 ms, averaged between full-range speakers and laptop speakers that lose everything under 250 Hz."""
    return (punch(x) + punch(np.stack([hp(c, 250, 4) for c in np.atleast_2d(x)]))) / 2


# impacts whose sub would otherwise eat the headroom that their middle needs
LEAN = {'parry_hit', 'deathblow', 'broken_boss', 'broken_player', 'phase', 'hurt', 'hit', 'hit_heavy', 'hit_riposte', 'guard', 'guard_boss', 'wave_hit', 'fall_boss'}
# name: (function, variations, weight() inside the mix, reverb send)
SOUNDS = {
    'parry_hit': (perfect_hit, 3, -7.2, .30), 'parry_ring': (perfect_ring, 3, -11.5, .45),
    'deathblow': (deathblow, 2, -7.0, .40), 'tg_perilous': (tg_perilous, 1, -11.6, .22),
    'broken_boss': (broken_boss, 2, -11.0, .40), 'broken_player': (broken_player, 2, -11.0, .30), 'phase': (phase, 1, -10.5, .45),
    'hurt': (hurt, 4, -12.2, .12), 'parry': (parry, 5, -13.4, .28),
    'hit': (hit, 5, -17.2, .16), 'hit_heavy': (hit_heavy, 3, -16.0, .22), 'hit_riposte': (hit_riposte, 3, -15.5, .26),
    'guard': (guard, 4, -18.8, .16), 'guard_boss': (guard_boss, 4, -18.8, .18),
    'swing': (swing, 5, -23.5, .08), 'swing_heavy': (swing_heavy, 3, -21.5, .10),
    'swing_boss': (swing_boss, 4, -21.5, .12), 'swing_boss_heavy': (swing_boss_heavy, 3, -20.0, .16), 'swing_flurry': (swing_flurry, 4, -21.5, .10),
    'tg_slash': (tg_slash, 4, -21.0, .14), 'tg_quick': (tg_quick, 3, -20.5, .12), 'tg_thrust': (tg_thrust, 2, -19.5, .16), 'tg_overhead': (tg_overhead, 2, -19.0, .16),
    'tg_leap': (tg_leap, 2, -18.5, .18), 'tg_flurry': (tg_flurry, 4, -21.0, .10), 'tg_delay': (tg_delay, 2, -21.5, .25), 'tg_wave': (tg_wave, 2, -18.5, .16),
    'wave': (wave, 3, -15.0, .22), 'wave_reflect': (wave_reflect, 2, -13.0, .25), 'wave_hit': (wave_hit, 3, -13.5, .28),
    'dodge': (dodge, 3, -24.0, .08), 'evade': (evade, 2, -21.0, .30), 'heal': (heal, 1, -20.5, .25),
    'fall_player': (fall_player, 1, -17.0, .22), 'fall_boss': (fall_boss, 1, -14.0, .35),
    'step': (step, 6, -31.0, .10), 'step_boss': (step_boss, 5, -26.0, .16), 'cloth': (cloth, 4, -35.0, .05), 'armour': (armour, 4, -32.0, .10),
}


def render(name):
    """All variations, trimmed, at one common loudness; peaks reach -1 dBFS in the loudest."""
    fn, count, *_ = SOUNDS[name]; out = []
    for i in range(count):
        x = np.atleast_2d(fn(rng(f'{name}{i}'), i))
        x = np.stack([fade(hp(c, 28), .03) for c in x])
        if name in LEAN: x = np.stack([c - .5 * lp(c, 140) for c in x])
        env = np.max(np.abs(x), 0); live = np.nonzero(env > env.max() * .0012)[0][-1]
        x = fade(x[:, :min(x.shape[1], live + secs(.02))], .02)
        out.append(x / db(weight(x)))
    top = max(np.abs(x).max() for x in out)
    return [x * db(-1.) / top for x in out]
