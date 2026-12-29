"""Poly Haven(CC0) 다운로드 도구.
polyhaven.py tex  <출력폴더> <해상도> <맵,맵> <id>...   예: Diffuse,nor_gl,arm
polyhaven.py model <출력폴더> <해상도> <id>...
polyhaven.py hdri <출력폴더> <해상도> <id>...
이미 받은 파일은 건너뛴다."""
import sys, os, json, urllib.request
from concurrent.futures import ThreadPoolExecutor
UA = {'User-Agent': 'asset-fetch/1.0'}
def get(url):
    for i in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
        except Exception as e: err = e
    raise err
def files(i): return json.loads(get('https://api.polyhaven.com/files/' + i))
def save(url, path):
    if os.path.exists(path): return
    os.makedirs(os.path.dirname(path), exist_ok=True); d = get(url)
    open(path + '.part', 'wb').write(d); os.replace(path + '.part', path); print(path, len(d) // 1024, 'KB', flush=True)
def tex(i, out, res, maps):
    f = files(i); low = {k.lower(): v for k, v in f.items()}
    for m in maps:
        e = low.get(m.lower()) or (low.get('diff') or low.get('col') or low.get('col_01') if m == 'Diffuse' else None)
        if not e: print('없음', i, m, list(f)); continue
        save(e[res]['jpg']['url'], f'{out}/{i}/{m}.jpg')
def model(i, out, res):
    g = files(i)['gltf'][res]['gltf']; save(g['url'], f'{out}/{i}/{i}.gltf')
    for p, v in g['include'].items(): save(v['url'], f'{out}/{i}/{p}')
if __name__ == '__main__':
    kind, out, res = sys.argv[1:4]; rest = sys.argv[4:]
    with ThreadPoolExecutor(6) as ex:
        if kind == 'tex': r = [ex.submit(tex, i, out, res, rest[0].split(',')) for i in rest[1:]]
        elif kind == 'model': r = [ex.submit(model, i, out, res) for i in rest]
        else: r = [ex.submit(lambda i: save(files(i)['hdri'][res]['hdr']['url'], f'{out}/{i}_{res}.hdr'), i) for i in rest]
        for x in r:
            try: x.result()
            except Exception as e: print('실패', e)
