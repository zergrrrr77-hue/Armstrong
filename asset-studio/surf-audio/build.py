"""Render, encode and register everything the game loads:  python build.py [beds|cues|music|name ...]"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import water
from dsp import *

GAME = Path(__file__).resolve().parents[2] / 'games/blue-room'
OUT = GAME / 'public/assets/audio'; MANIFEST = GAME / 'src/audio-manifest.json'
WRAP = .25  # loop content repeated on both sides: any decoder delay then moves both loop points equally


def wrapped(x): k = secs(WRAP); return np.concatenate([x[..., -k:], x, x[..., :k]], -1)


def bed(name):
    x = water.render_bed(name); encode(OUT / f'bed_{name}.mp3', wrapped(x), 96)
    level = integrated(np.tile(x, 3)) + 3  # played twice, one on each side
    return name, {'gain': round(float(db(water.BEDS[name][2] - level)), 4), 'length': len(x) / SR}


def cue(name):
    v = water.render_cue(name)
    for i, x in enumerate(v): encode(OUT / f'{name}_{i}.mp3', x, 96)
    return name, {'n': len(v), 'gain': round(float(db(water.CUES[name][2] - np.mean([punch(x) for x in v]))), 4)}


def theme(spot):
    import score
    info, parts = score.render(spot)
    for part, (x, lufs) in parts.items():
        level = integrated(np.tile(x, 2)); encode(OUT / f'music_{spot}_{part}.mp3', wrapped(x), score.RATE[part])
        info[part] = {'gain': round(float(db(lufs - level)), 4), 'length': x.shape[1] / SR}
    return spot, info


if __name__ == '__main__':
    names = sys.argv[1:]; OUT.mkdir(parents=True, exist_ok=True); m = json.loads(MANIFEST.read_text())
    pick = lambda group, items: [n for n in items if not names or n in names or group in names]
    with ProcessPoolExecutor(4) as pool:
        jobs = [('beds', pool.map(bed, pick('beds', water.BEDS))), ('sfx', pool.map(cue, pick('cues', water.CUES))), ('music', pool.map(theme, pick('music', ('dawn', 'noon', 'night'))))]
        for key, results in jobs: m[key].update(dict(results))
    MANIFEST.write_text(json.dumps(m, indent=1) + '\n')
    size = sum(f.stat().st_size for f in OUT.glob('*.mp3')); print(f'{len(list(OUT.glob("*.mp3")))} files, {size / 1e6:.2f} MB')
