"""python textures.py  → 캐릭터 재질에 결을 빌려 주는 폴리헤이븐 1K 사진을 내려받는다. (CC0)"""
import json, os, urllib.request

OUT = os.environ.get('PH_TEX', os.path.expanduser('~/.cache/ashen-characters/tex')); os.makedirs(OUT, exist_ok=True)
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-build-script/1.0'}), timeout=60).read()
for name in ('rough_linen', 'brown_leather', 'poly_wool_herringbone'):
    files = json.loads(get(f'https://api.polyhaven.com/files/{name}'))
    for key, tag in (('Diffuse', 'diffuse'), ('Displacement', 'displacement')):
        open(f'{OUT}/{name}_{tag}.jpg', 'wb').write(get(files[key]['1k']['jpg']['url']))
