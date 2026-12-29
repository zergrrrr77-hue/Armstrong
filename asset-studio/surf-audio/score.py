"""
Three original themes on one tune, one per spot. Each has title, ride, flow and result, all in the same tempo, so any of them can take over on a bar line.
The tune (steps above the tonic, major pentatonic; the night hears the same notes from its relative minor):
  3. 5 6. 1' | 5. 3 2 | 1 2 3 5 | 6 | 1'. 2' 3'. 2' | 1'. 6 5 | 3 5 6 3 | 2
Loops are rendered on a circle: a tail that crosses the end is already sounding at the start.
flow is laid over ride in both of its halves, so it stays on the pentatonic scale and on rhythm.
"""
from band import *

TUNE = [(0, 1.5, 4), (1.5, .5, 7), (2, 1.5, 9), (3.5, .5, 12), (4, 1.5, 7), (5.5, .5, 4), (6, 2, 2), (8, 1, 0), (9, .5, 2), (9.5, 1, 4), (10.5, 1.5, 7), (12, 3, 9),
        (16, 1.5, 12), (17.5, .5, 14), (18, 1.5, 16), (19.5, .5, 14), (20, 1.5, 12), (21.5, .5, 9), (22, 2, 7), (24, 1, 4), (25, .5, 7), (25.5, 1, 9), (26.5, 1.5, 4), (28, 3, 2)]
RATE = {'title': 96, 'ride': 112, 'flow': 80, 'result': 96}
LUFS = {'title': -19.5, 'ride': -20, 'flow': -23.5, 'result': -19.5}
BAR = {'dawn': 120000, 'noon': 99312, 'night': 106672}  # samples: 96, 116 and 108 beats a minute
KEY = {'dawn': -3, 'noon': 4, 'night': 3}  # semitones from F, the key the tuned cues are recorded in


class Take:
    def __init__(self, spot, part, bars, swing=.5):
        self.r = rng(f'{spot}-{part}'); self.bar = BAR[spot]; self.beat = self.bar / 4 / SR; self.bars = bars; self.n = self.bar * bars; self.t = {}; self.swing = swing

    def put(self, track, x, beat, gain=1., late=0., loose=.003):
        """Add a note on the circle. Sixteenths lean by the swing amount, hands are never exactly on the grid."""
        frac = beat * 2 % 1; beat += (self.swing - .5) * .5 * 2 * (1 - abs(frac * 2 - 1)) * (frac > 0) * .5
        i = int(round((beat * self.beat + late + self.r.normal(0, loose)) * SR)) % self.n; b = self.t.setdefault(track, np.zeros((2, self.n)))
        while x.shape[1]: k = min(self.n - i, x.shape[1]); b[:, i:i + k] += x[:, :k] * gain; x = x[:, k:]; i = 0

    def hits(self, track, make, pattern, bars=None, late=0., accent=.08, every=.25, loose=.003):
        """One character per sixteenth, 1-9 is how hard. The pattern repeats over the given bars."""
        p = pattern.replace(' ', '').replace('|', '')
        for b in (range(self.bars) if bars is None else bars):
            for k in range(int(4 / every)):
                c = p[(b * int(4 / every) + k) % len(p)]
                if c not in '.-': self.put(track, make(self.r, np.clip(int(c) / 9 * self.r.normal(1, accent), .05, 1)), b * 4 + k * every, late=late, loose=loose)

    def line(self, track, make, notes, tonic=0, at=0., v=.7, legato=.96, late=0., port=False, loose=.005, **kw):
        prev = None; top = max(m for *_, m in notes); bottom = min(m for *_, m in notes)
        for b, d, m in notes:
            k = dict(kw)
            if port and prev is not None and prev != m: k['glide'] = prev + tonic
            vel = v * (.88 + .2 * (m - bottom) / max(1, top - bottom) + .06 * (b % 2 == 0)) * self.r.normal(1, .04)
            self.put(track, make(self.r, m + tonic, d * self.beat * legato, float(np.clip(vel, .05, 1)), **k), at + b, late=late, loose=loose); prev = m

    def chord(self, track, make, notes, beat, d, v=.6, strum=.0, up=False, **kw):
        for i, m in enumerate(sorted(notes, reverse=up)): self.put(track, make(self.r, m, d * self.beat, v * self.r.normal(1, .05), **kw), beat, late=i * strum, loose=.002)

    def pump(self, track, depth, pattern='9...9...9...9...', length=.3):
        """Make room for the kick: level dips on each hit and swells back."""
        g = np.ones(self.n); m = secs(length); shape = 1 - depth * (np.cos(np.pi * np.linspace(0, 1, m)) * .5 + .5) ** 1.2; shape[:96] = np.linspace(1, shape[96], 96)
        for b in range(self.bars):
            for k in range(16):
                if pattern[(b * 16 + k) % len(pattern)] != '.': i = (np.arange(m) + int((b * 4 + k / 4) * self.beat * SR)) % self.n; g[i] = np.minimum(g[i], shape)
        self.t[track] *= g

    def mix(self, desk, rooms):
        """desk: track -> (loudness, EQ, {room: send}). Balance by measured loudness, then glue and a gentle ceiling."""
        dry = np.zeros((2, self.n)); buses = {k: np.zeros((2, self.n)) for k in rooms}
        for name, x in self.t.items():
            level, eq, sends = desk[name]; x = filt(x, eq) if eq else x; x = x * db(level - integrated(np.tile(x, 2))); dry += x
            for k, s in sends.items(): buses[k] += x * s
        for k, fx in rooms.items():
            if np.any(buses[k]): dry += fx(buses[k])
        x = filt(dry, chain(high(38, 2), bell(280, -1.2, .7), bell(2600, 1.2, 1.2), bell(11000, 1.5, 1))); x = glue(x); x *= .2 / np.sqrt(np.mean(x ** 2)) * .62
        x = np.where(np.abs(x) > .6, np.sign(x) * (.6 + .28 * np.tanh((np.abs(x) - .6) / .28)), x); return x * min(1.8, .88 / np.abs(x).max())


# ---------------------------------------------------------------- dawn: D major, 96, an empty beach before sunrise
D9, G9, Bm9, EmA, Em9, Fsm, Aad = (38, (54, 57, 61, 64)), (31, (54, 57, 59, 62)), (35, (54, 57, 61, 62)), (33, (55, 59, 62, 66)), (40, (55, 59, 62, 66)), (42, (57, 61, 64, 66)), (33, (57, 59, 61, 64))
DAWN_A = [D9, D9, G9, G9, Bm9, EmA, G9, EmA]; DAWN_B = [Em9, Fsm, G9, Aad, Em9, Fsm, G9, EmA]
def dawn(part):
    bars = 16 if part == 'ride' else 8; T = Take('dawn', part, bars, .56); r = T.r; seq = {'ride': DAWN_A + DAWN_B, 'title': DAWN_A, 'result': [G9, Aad, Bm9, Fsm, G9, Aad, D9, D9], 'flow': DAWN_A}[part]
    sand = hall('dawn', 3.6, (2.6, 2.9, 3.1, 3., 2.6, 2., 1.2, .6), .03); beat = T.bar // 4
    rooms = {'hall': lambda x: cconv(x, sand), 'echo': lambda x: delay(x, beat * 3 // 4, .42, 6, 2600)}
    if part != 'flow':
        for b, (root, ch) in enumerate(seq):
            if part == 'ride':
                for at, d, v in ((0, 1.4, .55), (1.5, .4, .34), (2.75, 1.1, .46)): T.chord('keys', rhodes, ch, b * 4 + at, d, v, .006)
            else: T.chord('keys', rhodes, (root + 12, *ch), b * 4, 3.9, .5, .028)
            T.chord('pad', synth, (ch[0], ch[2], ch[3] + (0 if ch[3] > 62 else 12)), b * 4, 4.1, .5, cut=700, peak=1.2, decay=2.5, count=6, cents=11, a=.7, rel=1.4, s=.9)
            # finger-picked figure: thumb on the low notes, a syncopated answer on top
            up = (ch[0], ch[1], ch[2], ch[3], ch[1] + 12, ch[0] + 12)
            for k, (at, i) in enumerate(((0, 0), (.5, 2), (.75, 3), (1.25, 1), (1.5, 4), (2, 0), (2.5, 3), (2.75, 5), (3.25, 2), (3.5, 4))): T.put('guitar', nylon(r, up[i], 1.3 * T.beat, (.72 if at in (0, 2) else .5) * r.normal(1, .08), .35 * (-1) ** k), b * 4 + at)
        if part == 'ride':
            for b, (root, ch) in enumerate(seq):
                f = seq[(b + 1) % 16][0]; root += 12 if root < 33 else 0
                T.line('bass', fingerbass, [(0, 1.35, root), (1.5, .3, root), (1.75, .7, root + 7), (2.5, .9, root + 12), (3.5, .22, root + 7), (3.75, .22, (f if f >= 33 else f + 12) - 2)], 0, b * 4, .72, .9, late=.004)
            T.hits('kick', lambda r, v: kick(r, v, 52, .3, .36), '8......5 ..7..... | 8......5 ..7....4')
            T.hits('snare', lambda r, v: snare(r, v * .8, 196, .7, .22), '....7..2 .1..7... | ....7... .2..7..3', late=.007); T.hits('rim', rim, '....8.......8..5', late=.006)
            T.hits('shaker', shaker, '6354 6354 6354 6355', accent=.12); T.hits('hat', lambda r, v: hat(r, v, 0), '..5...5...5...5.', accent=.1); T.hits('hat', lambda r, v: hat(r, v, .5), '..............4.', range(3, 16, 4))
            for b, f in ((7, 160), (7, 120), (15, 160), (15, 120)): T.put('toms', tom(r, .55, f, .3 if f > 130 else -.3), b * 4 + (3.25 if f > 130 else 3.5))
            T.put('swash', cymbal(r, .45, 2.4), 0); T.put('swash', cymbal(r, .4, 2.4, pan=.3), 32)
            T.line('lead', whistle, TUNE, 74, 0, .6, .97, port=True)
            T.line('answer', twang, [(2, .5, 78), (2.5, .5, 81), (3, 2, 83), (9.5, .5, 81), (10, .5, 78), (10.5, 2.5, 76), (18, .5, 78), (18.5, .5, 81), (19, .5, 83), (19.5, 2, 86), (26, .5, 83), (26.5, 1, 81), (27.5, .5, 78), (28, 3, 76)], 0, 32, .5, 1, drive=1., bend=1.4)
        elif part == 'title':
            T.line('lead', whistle, TUNE, 74, 0, .5, .97, port=True); T.hits('shaker', shaker, '4243 4243 4243 4243', accent=.15)
            T.line('bass', fingerbass, [(b * 4, 3.6, m + (12 if m < 33 else 0)) for b, (m, _) in enumerate(seq)], v=.5, growl=.4)
        else:
            T.line('lead', whistle, [(0, 1, 4), (1, 1, 7), (2, 2, 12), (4, 1, 9), (5, 1, 7), (6, 2, 14), (8, 3, 12), (12, 1, 9), (13, 1, 7), (14, 2, 4), (16, 1, 2), (17, 1, 4), (18, 2, 9), (20, 2, 7), (22, 2, 2), (24, 6, 0)], 74, 0, .5, .97, port=True)
            T.line('bass', fingerbass, [(b * 4 + a, d, m + (12 if m < 33 else 0)) for b, (m, _) in enumerate(seq) for a, d in ((0, 2.3), (2.5, 1.3))], v=.6, growl=.5)
            T.hits('kick', lambda r, v: kick(r, v, 52, .25, .36), '7.........5.....'); T.hits('rim', rim, '........7.......', late=.008); T.hits('shaker', shaker, '5253 5253 5253 5254', accent=.12)
    else:
        T.hits('conga', lambda r, v: conga(r, v, 232), '..5..... 3.....5.'); T.hits('conga', lambda r, v: conga(r, v, 168, pan=.1), '......76 ......7.'); T.hits('conga', lambda r, v: conga(r, v, 245, .8, .4), '7....3.. ..7..3..')
        T.hits('shaker', lambda r, v: shaker(r, v, .4, .05), '8467 8467 8467 8478', accent=.1); T.hits('clap', clap, '....7.......7...', late=.004); T.hits('hat', lambda r, v: hat(r, v, .35, -.2), '..6...6...6...6.')
        T.hits('kick', lambda r, v: kick(r, v, 52, .4, .3), '....7.......7.4.')
        fig = [0, 4, 7, 9, 12, 7, 9, 4, 14, 12, 9, 7, 16, 12, 9, 7]
        for k in range(8 * 16): T.put('arp', nylon(r, 74 + fig[(k * 1 + (k // 32) * 3) % 16], .3 * T.beat, (.75 if k % 4 == 0 else .48) * r.normal(1, .08), .6 * np.sin(k * .39)), k / 4)
        for b, (root, _) in enumerate(seq): T.chord('strings', synth, (69, 74, 78) if b % 4 < 2 else (69, 74, 76), b * 4, 3.9, .6, cut=1800, peak=1.4, decay=2., count=7, cents=13, a=.35, rel=.9)
        T.put('swash', cymbal(r, .5, 2.6), 0)
    return T.mix({'keys': (-24, chain(high(140), bell(400, -1.5)), {'hall': .22}), 'pad': (-28, high(180), {'hall': .4}), 'guitar': (-25, high(110), {'hall': .25, 'echo': .1}), 'bass': (-24.5 if part == 'ride' else -26, chain(low(3800), bell(700, 2.5)), {}),
                  'kick': (-25, None, {}), 'snare': (-29, high(130), {'hall': .22}), 'rim': (-31, None, {'hall': .3}), 'shaker': (-36, None, {'hall': .08}), 'hat': (-37, None, {}), 'toms': (-37, None, {'hall': .35}), 'swash': (-40, None, {'hall': .3}),
                  'lead': (-25 if part == 'ride' else -26, None, {'hall': .4, 'echo': .22}), 'answer': (-28, high(200), {'hall': .35, 'echo': .3}), 'conga': (-24, high(110), {'hall': .2}), 'clap': (-29, None, {'hall': .35}), 'arp': (-23, high(260), {'hall': .25, 'echo': .3}), 'strings': (-26, high(260), {'hall': .4})}, rooms)


# ---------------------------------------------------------------- noon: A mixolydian, 116, sun straight overhead
A6, G6, DD, Fs, EE, ACs, Es = (33, (57, 61, 64, 66)), (31, (59, 62, 64, 67)), (38, (57, 62, 66, 69)), (30, (57, 61, 64, 66)), (28, (59, 64, 68, 71)), (37, (57, 61, 64, 69)), (28, (57, 59, 64, 69))
NOON_A = [A6, A6, DD, DD, Fs, DD, ACs, EE]; NOON_B = [G6, DD, A6, A6, G6, DD, Es, EE]
def noon(part):
    bars = 16 if part == 'ride' else 8; T = Take('noon', part, bars, .53); r = T.r; seq = {'ride': NOON_A + NOON_B, 'title': NOON_A, 'result': [DD, EE, ACs, Fs, DD, EE, A6, A6], 'flow': NOON_A}[part]
    drip = spring(); shack = hall('noon', 1.5, (.8, .9, .9, .8, .7, .6, .45, .3), .008, 1.2); eighth = T.bar // 8
    rooms = {'spring': lambda x: cconv(x, drip), 'room': lambda x: cconv(x, shack), 'echo': lambda x: delay(x, eighth, .3, 4, 3000, False)}
    lo = lambda m: m + 12 if m < 28 else m
    if part != 'flow':
        for b, (root, ch) in enumerate(seq):
            hi = [m + 12 if m < 62 else m for m in ch]
            if part == 'ride':
                # sixteenth-note scratch guitar: ghosted strokes keep the hand moving, open ones land off the beat
                for k, c in enumerate('3.62.37.2.63.274' if b % 2 == 0 else '3.62.37.26.7.472'):
                    if c == '.': continue
                    v = int(c) / 9; op = v > .55
                    T.chord('chop', twang, hi[1:] if op else hi[2:], b * 4 + k / 4, .3 if op else .1, v, .004, up=k % 2 == 1, mute=.15 if op else 1., drive=1.1, pan=.45)
                for at, d in ((.5, .3), (1.5, .2), (2.5, .3), (3.25, .15), (3.5, .3)): T.chord('organ', organ, ch, b * 4 + at, d, .55, 0)
            else:
                T.chord('organ', organ, ch, b * 4, 3.9, .5, 0)
                for at, v, up in ((0, .6, 0), (1.5, .42, 1), (2, .5, 0), (3, .45, 0), (3.5, .4, 1)): T.chord('chop', nylon, (ch[0], ch[1], ch[2], ch[3], ch[1] + 12)[up * 2:], b * 4 + at, 1.1, v, .011, up=bool(up), pan=.4)
        if part == 'ride':
            for b, (root, ch) in enumerate(seq):
                R = lo(root); nxt = lo(seq[(b + 1) % 16][0])
                pat = [(0, .45, R), (.75, .2, R), (1, .4, R + 12), (1.5, .4, R + 7), (2, .3, R), (2.5, .22, R + 10 if b % 8 in (0, 1) else R + 9), (2.75, .22, R + 12), (3.25, .2, R + 7), (3.5, .4, nxt + (2 if nxt < R else -1) if abs(nxt - R) > 2 else R + 9)]
                T.line('bass', fingerbass, pat, 0, b * 4, .82, .85, growl=1.6)
            T.hits('kick', lambda r, v: kick(r, v, 56, .7, .3), '9.....6.8..6.... | 9.....6.8..4..5.'); T.hits('snare', lambda r, v: snare(r, v, 205, 1, .24), '....9..28.2.9..2 | ....9..2..329.42' if 0 else '....9.7...2.9..2 | ....9.7..2..9.32', late=.003)
            T.hits('hat', lambda r, v: hat(r, v, 0), '7364 7364 7364 7354', accent=.1); T.hits('hat', lambda r, v: hat(r, v, .45), '..........6.....', range(1, 16, 2)); T.hits('tamb', tamb, '..5...5...5...5.')
            for b in (7, 15):
                for k, (at, f) in enumerate(((2, 190), (2.25, 190), (2.5, 145), (2.75, 145), (3, 112), (3.25, 112), (3.5, 88), (3.75, 88))): T.put('toms', tom(r, .6 + .05 * k, f, .5 - .14 * k), b * 4 + at)
            T.put('crash', cymbal(r, .8, 2.2), 0); T.put('crash', cymbal(r, .7, 2.2, pan=.4), 32)
            T.line('lead', twang, TUNE, 69, 0, .8, .98, drive=2.2, bend=2.2)
            riff = [(0, .5, 79), (.5, .5, 78), (1, .5, 74), (1.5, 1, 71), (2.5, .5, 74), (3, 1, 76), (4, .5, 78), (4.5, .5, 76), (5, .5, 74), (5.5, 1.5, 69), (8, .25, 73), (8.25, .25, 73), (8.5, .25, 76), (8.75, .25, 76), (9, .25, 78), (9.25, .25, 78), (9.5, .5, 81), (10, 2, 76), (12.5, .5, 73), (13, .5, 76), (13.5, .5, 78), (14, 1.5, 81)]
            T.line('lead', twang, riff + [(b + 16, d, m) for b, d, m in riff[:10]] + [(24, .25, 81), (24.25, .25, 81), (24.5, .25, 83), (24.75, .25, 83), (25, .25, 85), (25.25, .25, 85), (25.5, .5, 88), (26, 2, 83), (28.5, .5, 80), (29, .5, 83), (29.5, .5, 85), (30, 1.5, 88)], 0, 32, .75, .97, drive=2.4, bend=1.8)
        elif part == 'title':
            T.line('lead', twang, TUNE, 69, 0, .62, 1.05, drive=1.3, bend=2.6); T.hits('tamb', tamb, '....5.......5.3.'); T.hits('kick', lambda r, v: kick(r, v, 56, .3, .3), '6.......6..4....'); T.hits('conga', lambda r, v: conga(r, v, 215), '..4..35...4.35..')
            T.line('bass', fingerbass, [(b * 4 + a, d, lo(m)) for b, (m, _) in enumerate(seq) for a, d in ((0, 1.4), (1.5, .4), (2, 1.8))], v=.6)
        else:
            T.line('lead', twang, [(0, 1.5, 9), (1.5, .5, 12), (2, 2, 16), (4, 1.5, 14), (5.5, .5, 11), (6, 2, 7), (8, 1, 7), (9, 1, 9), (10, 2, 12), (12, 1, 9), (13, 3, 4), (16, 1.5, 9), (17.5, .5, 12), (18, 2, 14), (20, 1, 11), (21, 1, 9), (22, 2, 7), (24, 6, 12)], 69, 0, .7, 1., drive=1.6, bend=2.2)
            T.line('bass', fingerbass, [(b * 4 + a, d, lo(m) + u) for b, (m, _) in enumerate(seq) for a, d, u in ((0, .9, 0), (1.5, .4, 0), (2, .9, 7), (3, .4, 12), (3.5, .4, 7))], v=.68)
            T.hits('kick', lambda r, v: kick(r, v, 56, .5, .3), '8.....5.7.......'); T.hits('snare', lambda r, v: snare(r, v * .8, 205, .8, .22), '....7.......7..2'); T.hits('hat', lambda r, v: hat(r, v, 0), '5.4.5.4.5.4.5.4.'); T.hits('tamb', tamb, '..4...4...4...4.')
    else:
        T.hits('conga', lambda r, v: conga(r, v, 226, .8, .35), '8..4..7. ..4.7...'); T.hits('conga', lambda r, v: conga(r, v, 206), '..5..... 6.....55'); T.hits('conga', lambda r, v: conga(r, v, 152, pan=.1), '.....7.. ......7. | .....7.. .7....7.')
        T.hits('clap', clap, '....8.8.....8...'); T.hits('hat', lambda r, v: hat(r, v, .55, -.3), '..7...7...7...7.'); T.hits('tamb', lambda r, v: tamb(r, v, -.4), '7464 7464 7464 7465'); T.hits('toms', lambda r, v: tom(r, v, 98, -.2), '7..5..7. 7..5..7.'); T.hits('toms', lambda r, v: tom(r, v, 138, .2), '......5. ....5.6.')
        for k in range(8 * 8): T.put('arp', twang(r, 81 + (0, 0, 4, 4, 7, 7, 9, 7, 12, 12, 9, 9, 7, 7, 4, 7)[k % 16], .42 * T.beat, .7 if k % 2 == 0 else .5, -.5, .35, 1.8), k / 2); T.put('arp', twang(r, 81 + (0, 0, 4, 4, 7, 7, 9, 7, 12, 12, 9, 9, 7, 7, 4, 7)[k % 16], .2 * T.beat, .4, .5, .5, 1.8), k / 2 + .25)
        for b in range(8):
            for at, d in ((0, .5), (.75, .5), (1.5, .75), (2.5, .5), (3.25, .6)): T.chord('brass', synth, ((69, 73, 76), (69, 74, 78))[b % 4 in (2, 3)], b * 4 + at, d * .8, .75, cut=700, peak=2.6, decay=.5, count=4, cents=7, a=.018, rel=.1, width=.6)
        T.put('crash', cymbal(r, .8, 2.4), 0)
    if 'organ' in T.t: T.t['organ'] = tremolo(chorus(T.t['organ'], .8, .0012), round(6.3 * T.n / SR), .3)
    if part == 'ride': T.t['lead'] = tremolo(T.t['lead'], bars * 4 * 4, .16, 0)
    return T.mix({'chop': (-26, chain(high(230), bell(3000, 2)), {'spring': .1, 'room': .12}), 'organ': (-28.5, high(150), {'room': .25}), 'bass': (-23.5, chain(low(4200), bell(800, 3.5), bell(90, 1)), {}), 'kick': (-23.5, bell(3000, 2), {'room': .05}),
                  'snare': (-25, high(120), {'room': .3, 'spring': .05}), 'hat': (-34, None, {}), 'tamb': (-37, None, {'room': .15}), 'toms': (-31 if part == 'ride' else -26, None, {'room': .35}), 'crash': (-38, None, {'room': .3}), 'lead': (-24, high(190), {'spring': .42, 'echo': .2, 'room': .1}),
                  'conga': (-24, high(110), {'room': .3}), 'clap': (-25, None, {'room': .45}), 'arp': (-25, high(300), {'spring': .3, 'echo': .2}), 'brass': (-25, high(230), {'room': .4})}, rooms)


# ---------------------------------------------------------------- night: F minor, 108, the water lit from below
Fm9, Db9, Ab9, Eb6, Bb9 = (29, (56, 60, 63, 67)), (25, (56, 60, 63, 65)), (32, (58, 60, 63, 67)), (27, (58, 60, 65, 67)), (34, (56, 60, 61, 65))
NIGHT_A = [Fm9, Fm9, Db9, Db9, Ab9, Eb6, Fm9, Eb6]; NIGHT_B = [Bb9, Bb9, Db9, Eb6, Bb9, Bb9, Db9, Eb6]
def night(part):
    bars = 16 if part == 'ride' else 8; T = Take('night', part, bars, .54); r = T.r; seq = {'ride': NIGHT_A + NIGHT_B, 'title': NIGHT_A, 'result': [Db9, Eb6, Fm9, Fm9, Db9, Eb6, Ab9, Ab9], 'flow': NIGHT_A}[part]
    deep = hall('night', 4.2, (2.2, 2.8, 3.4, 3.6, 3.2, 2.4, 1.5, .8), .035, .9); six = T.bar // 16
    rooms = {'hall': lambda x: cconv(x, deep), 'echo': lambda x: delay(x, six * 3, .55, 8, 3400)}; b4 = [(m + 12 if m < 28 else m) for m, _ in seq]
    if part != 'flow':
        for b, (root, ch) in enumerate(seq):
            T.chord('pad', synth, (*ch, ch[0] + 12), b * 4, 4.05, .6, cut=520, peak=1.9, decay=2.6, q=.9, count=7, cents=14, a=.35, rel=1.1, s=.95, width=1.)
            up = [*ch, ch[0] + 12, ch[1] + 12, ch[2] + 12]
            for k in range(16):  # three-against-four figure whose filter slowly opens and closes over eight bars
                T.put('arp', synth(r, up[(0, 3, 5, 2, 4, 1, 6, 3, 5)[(b * 16 + k) % 9]], .17, (.8 if k % 3 == 0 else .5) * r.normal(1, .06), cut=520 * 2 ** (1.3 * (.5 - .5 * np.cos(2 * np.pi * (b * 16 + k) / 128))), peak=2.4, decay=.16, q=2.2, count=2, cents=6, width=.6, a=.003, s=.25, rel=.12, pulse=.32), b * 4 + k / 4)
        if part == 'ride':
            for b, R in enumerate(b4):
                nxt = b4[(b + 1) % 16]
                for at, d, m, v in ((.25, .22, R, .7), (.5, .3, R, .85), (1.25, .22, R, .7), (1.5, .4, R + 12, .8), (2.25, .22, R, .7), (2.5, .22, R, .85), (2.75, .3, R + 7, .7), (3.25, .22, R + 10 if b % 8 in (0, 1, 6) else R + 7, .7), (3.5, .22, R + 12, .8), (3.75, .22, nxt if b % 4 == 3 else R, .75)):
                    T.put('bass', subbass(r, m, d * T.beat, v), b * 4 + at, loose=.001)
            T.hits('kick', lambda r, v: kick(r, v, 47, .4, .42), '9...9...9...9... | 9...9...9...9..4', accent=.02, loose=.0005); T.hits('clap', clap, '....8.......8...', accent=.03); T.hits('hat', lambda r, v: hat(r, v, .4), '..7...7...7...7.', accent=.05); T.hits('hat', lambda r, v: hat(r, v, 0, -.25), '4.36 3.36 4.36 3.35')
            T.hits('perc', lambda r, v: conga(r, v, 330, .3, -.45), '...5..6....5.... | ...5..6..6.5..3.'); T.hits('perc', rim, '......4..5....4.'); T.hits('snare', lambda r, v: snare(r, v, 220, 1, .2), '..............24', range(3, 16, 4)); T.put('crash', cymbal(r, .6, 3), 0); T.put('crash', cymbal(r, .5, 3, pan=.3), 32)
            T.line('lead', glass, TUNE, 80, 0, .62, 1.)
            T.line('hook', synth, [(0, .75, 72), (.75, .75, 75), (1.5, 1.5, 77), (4.5, .5, 77), (5, .5, 75), (5.5, 1.5, 72), (8, .75, 70), (8.75, .75, 72), (9.5, 1.5, 75), (12, .75, 77), (12.75, .75, 75), (13.5, 1.5, 70), (16, .75, 72), (16.75, .75, 75), (17.5, 1.5, 80), (20.5, .5, 79), (21, .5, 77), (21.5, 1.5, 75), (24, .75, 77), (24.75, .75, 75), (25.5, 1.5, 72), (28, 1.5, 70), (29.5, 2, 75)], 0, 32, .7, .95, port=True, cut=900, peak=1.8, decay=.6, q=1.1, count=3, cents=9, a=.012, rel=.25, pulse=.42, vib=.004, width=.5)
            T.pump('pad', .72); T.pump('bass', .55, length=.16); T.pump('arp', .4)
        elif part == 'title':
            T.line('lead', glass, TUNE, 80, 0, .55, 1.); T.line('bass', subbass, [(b * 4, 3.8, m) for b, m in enumerate(b4)], v=.55, peak=.5); T.hits('kick', lambda r, v: kick(r, v, 47, .15, .42), '7...............'); T.hits('hat', lambda r, v: hat(r, v, 0), '..3...3...3...34')
            T.pump('pad', .35, '9...............', .6)
        else:
            T.line('lead', glass, [(0, 1.5, 4), (1.5, 1.5, 7), (3, 1, 9), (4, 1.5, 7), (5.5, 2.5, 14), (8, 1.5, 12), (9.5, 1.5, 9), (11, 1, 7), (12, 3, 4), (16, 1.5, 4), (17.5, 1.5, 7), (19, 1, 12), (20, 1.5, 14), (21.5, 2.5, 7), (24, 6, 12)], 80, 0, .6, 1.)
            T.line('bass', subbass, [(b * 4 + a, d, m) for b, m in enumerate(b4) for a, d in ((0, 1.4), (1.5, .4), (2.5, 1.2))], v=.65, peak=1.); T.hits('kick', lambda r, v: kick(r, v, 47, .3, .42), '8.........6.....'); T.hits('clap', clap, '........7.......'); T.hits('hat', lambda r, v: hat(r, v, 0), '4.3.4.3.4.3.4.34')
            T.pump('pad', .5, '9.........9.....', .4)
    else:
        for k in range(8 * 16):
            T.put('arp', synth(r, 80 + (0, 7, 12, 4, 9, 16, 7, 12, 14, 9, 7, 4, 12, 7, 9, 2)[k % 16], .12, (.85 if k % 4 == 0 else .55) * r.normal(1, .05), cut=900 * 2 ** (1.6 * (.5 - .5 * np.cos(2 * np.pi * k / 64))), peak=2., decay=.14, q=1.8, count=3, cents=9, width=.9, a=.002, s=.2, rel=.12), k / 4)
        T.hits('hat', lambda r, v: hat(r, v, 0, .35), '7465 7465 7465 7467'); T.hits('ride', lambda r, v: cymbal(r, v, 1.1, True), '..7...7...7...7.'); T.hits('clap', lambda r, v: clap(r, v, .22), '...4..5.....4.6.'); T.hits('perc', lambda r, v: tom(r, v, 175, .4), '7..5..6. ...5..6.'); T.hits('perc', lambda r, v: tom(r, v, 118, -.4), '........ 7....... | ........ 7....67.')
        for b in range(8):
            for at, m in ((.5, (75, 80, 84)), (1.25, (75, 80, 84)), (2.75, (77, 80, 84)), (3.5, (75, 79, 84) if b % 4 == 3 else (75, 80, 87))): T.chord('stab', synth, m, b * 4 + at, .28, .8, cut=800, peak=2.6, decay=.22, q=1.4, count=5, cents=12, a=.003, s=.3, rel=.18, width=.9)
        T.put('crash', cymbal(r, .7, 3), 0); T.pump('arp', .35); T.pump('stab', .45)
    if 'pad' in T.t: T.t['pad'] = chorus(T.t['pad'], .35, .003)
    return T.mix({'pad': (-25, chain(high(130), bell(320, -1.5)), {'hall': .35}), 'arp': (-27 if part != 'flow' else -23, high(200), {'hall': .2, 'echo': .38}), 'bass': (-22.5 if part == 'ride' else -24.5, chain(bell(700, 4), bell(60, -1)), {}), 'kick': (-22 if part == 'ride' else -26, bell(2500, 2), {}), 'clap': (-28, high(300), {'hall': .3}),
                  'hat': (-34, None, {'hall': .03}), 'perc': (-30 if part == 'ride' else -25, None, {'hall': .2, 'echo': .25}), 'snare': (-38, None, {'hall': .3}), 'crash': (-39, None, {'hall': .4}), 'ride': (-33, None, {'hall': .1}), 'lead': (-26, None, {'hall': .4, 'echo': .4}), 'hook': (-25.5, high(260), {'hall': .25, 'echo': .35}),
                  'stab': (-24, high(280), {'hall': .3, 'echo': .3})}, rooms)


def render(spot):
    make = {'dawn': dawn, 'noon': noon, 'night': night}[spot]
    return {'beat': BAR[spot] / 4 / SR, 'key': KEY[spot]}, {p: (make(p), LUFS[p]) for p in ('title', 'ride', 'flow', 'result')}
