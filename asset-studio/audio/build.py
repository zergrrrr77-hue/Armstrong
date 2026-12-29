"""Render, encode and verify everything the game loads:  python build.py [sfx|music|name ...]"""
import json, math, sys
from pathlib import Path
import numpy as np
from dsp import *
from sfx import SOUNDS, render, weight
from music import PIECES

GAME = Path(__file__).resolve().parents[2] / 'games/ashen-edge'
OUT = GAME / 'public/assets/audio'; MANIFEST = GAME / 'src/audio-manifest.json'
# loudness inside the mix, and how the piece ends
MUSIC_LEVEL = {'title': -21, 'fight1': -22, 'fight2': -20.5, 'victory': -19.5, 'defeat': -20.5}
BEAT = {'title': 60 / 64, 'fight1': .6, 'fight2': .48, 'victory': 60 / 72, 'defeat': 60 / 58}
WRAP = .25  # loop content repeated on both sides: any decoder delay then moves both loop points equally


def build(names):
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {'sfx': {}, 'music': {}}
    for name, (_, count, target, send) in SOUNDS.items():
        if names and name not in names and 'sfx' not in names: continue
        for old in OUT.glob(f'{name}_[0-9].mp3'): old.unlink()
        v = render(name)
        for i, x in enumerate(v): encode(OUT / f'{name}_{i}.mp3', x, 192 if len(x) == 2 else 128)
        m['sfx'][name] = {'n': count, 'gain': round(db(target - weight(v[0])), 3), 'send': send}
    for name, fn in PIECES.items():
        if names and name not in names and 'music' not in names: continue
        s, x = fn(); level = round(db(MUSIC_LEVEL[name] - integrated(x)), 3); e = {'gain': level, 'beat': round(BEAT[name], 6)}
        if s.loop:
            w = secs(WRAP); e |= {'loopStart': WRAP, 'loopEnd': WRAP + s.n / SR}; x = np.concatenate([x[:, -w:], x, x[:, :w]], 1)
        else: x = fade(x, 1.5)
        encode(OUT / f'music_{name}.mp3', x, 192); m['music'][name] = e
        if s.loop: seam(name, s.n)
        print(name, e)
    if not names or 'courtyard' in names or 'sfx' in names:
        ir = courtyard(); g = np.abs(ir).max() / .9; encode(OUT / 'courtyard.mp3', ir / g, 160); m['roomGain'] = round(float(g), 4)
    MANIFEST.write_text(json.dumps(m, indent=1) + '\n')
    total = sum(f.stat().st_size for f in OUT.glob('*.mp3')); print(f'{len(list(OUT.glob("*.mp3")))} files, {total / 1e6:.2f} MB'); assert total < 9e6


def seam(name, n):
    """After decoding, jump from loopEnd to loopStart at several decoder delays and compare with ordinary neighbouring samples."""
    x = decode(OUT / f'music_{name}.mp3')
    for delay in (0, 529, 1105, 2257):  # stripped, partly stripped and unstripped encoder padding
        a = secs(WRAP) - delay if delay else secs(WRAP); b = a + n; k = 2048
        err = x[:, b - k:b + k] - x[:, a - k:a + k]; rel = 10 * math.log10(np.mean(err ** 2) / np.mean(x[:, a - k:a + k] ** 2))
        step = np.abs(x[:, a] - x[:, b - 1]).max(); usual = np.percentile(np.abs(np.diff(x[:, a - 24000 if a > 24000 else 0:a + 24000])), 99)
        print(f'  seam {name} delay {delay}: step {step:.5f}, 99th percentile step nearby {usual:.5f}, mismatch across the join {rel:.0f} dB'); assert step < usual * 2 and rel < -20


if __name__ == '__main__': build(sys.argv[1:])
