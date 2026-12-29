"""하늘과 산맥 이미지: bl/bin/python build_sky.py <하늘.hdr> <출력 폴더>
sky.png      방위 가운데가 해, 세로는 위에서 고도 90도부터 -2도. 값 x=휘도/중앙값을 x/(1+x)로 접고 감마 2.2로 담는다
mountain.png R 햇빛, G 거리 안개, B 암석 명도, A 덮임. 세로 고도 18도에서 -6도"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from kit import fbm, noise
src, out = sys.argv[1:3]
def load(p):
    d = open(p, 'rb').read(); i = d.index(b'\n\n') + 2; j = d.index(b'\n', i); s = d[i:j].split(); H, W = int(s[1]), int(s[3]); bb = d[j + 1:]; b = np.frombuffer(bb, np.uint8); o = np.zeros((H, W, 4), np.uint8); k = 0
    for y in range(H):
        k += 4
        for c in range(4):
            x = 0; row = o[y, :, c]
            while x < W:
                n = bb[k]; k += 1
                if n > 128: row[x:x + n - 128] = bb[k]; k += 1; x += n - 128
                else: row[x:x + n] = b[k:k + n]; k += n; x += n
    return o[..., :3] * np.exp2(o[..., 3:].astype(np.float32) - 136)
def save(a, p):
    h, w = a.shape[:2]; q = np.ones((h, w, 4), np.float32); q[..., :a.shape[2]] = a[::-1]; im = bpy.data.images.new('x', w, h, alpha=True, float_buffer=False); im.alpha_mode = 'CHANNEL_PACKED'; im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(q.ravel()); im.filepath_raw = p; im.file_format = 'PNG'; im.save()
rng = np.random.default_rng(1)
a = load(src); H, W, _ = a.shape; l = a @ [.2126, .7152, .0722]; b = l[:, ::8].copy(); y, x = np.unravel_index(l.argmax(), l.shape); print('해 고도', 90 - y / H * 180)
a = np.roll(a, W // 2 - x, 1)[:int(H * 92 / 180)] / np.percentile(l[:H // 2], 50); a = a / (1 + a); a = np.clip(a, 0, 1) ** (1 / 2.2) + (rng.random(a.shape) - .5) / 255
save(a, out + '/sky.png')

# 산맥: 방위마다 거리 방향으로 높이장을 훑는 방식
W, H, SS = 4096, 504, 2; az = (np.arange(W) + .5) / W * 2 * np.pi; hi, lo = np.radians(18), np.radians(-6); img = np.zeros((H * SS, W, 4), np.float32)
def ridged(x, z):
    s, am = 0., 1.; t = 0.; w = 1.
    for i in range(8): n = 1 - np.abs(noise(x * 2 ** i + 5.2 * i, z * 2 ** i, 40 + i) * 2 - 1); n = n * n * w; w = np.clip(n * 1.9, 0, 1); s = s + n * am; t += am; am *= .5
    return s / t
def h(x, z, d):
    k = fbm(x * .11 + 3, z * .11, 60, 3); return (.55 * ridged(x * .33, z * .33) + .45 * ridged(x * .8 + 9, z * .8)) * (.3 + 4.6 * np.clip(k - .33, 0, 1)) * np.clip((d - 1.2) / 5, .06, 1.35) - .16
top = np.full(W, lo); rows = hi - (np.arange(H * SS) + .5) / (H * SS) * (hi - lo); d = 1.2; e = .02
sun = np.array([0., np.sin(np.radians(10)), np.cos(np.radians(10))])
while d < 17:
    x, z = np.sin(az - np.pi) * d, np.cos(az - np.pi) * d; y = h(x, z, d); an = np.arctan2(y, d)
    nx, nz = -(h(x + e, z, d) - y) / e, -(h(x, z + e, d) - y) / e; nl = np.sqrt(nx * nx + 1 + nz * nz); lit = np.clip((nx * sun[0] + sun[1] + nz * sun[2]) / nl, 0, 1); rock = np.clip(.35 + .35 * noise(x * 6, z * 6, 3) + .5 * np.clip(1 / nl - .55, 0, 1) * np.clip((y - .45) * 3, 0, 1), 0, 1)
    vis = an > top
    m = (rows[:, None] <= an) & (rows[:, None] > top) & vis
    hz = 1 - np.exp(-(d / 7.5) ** 1.3)
    img[..., 0] = np.where(m, lit, img[..., 0]); img[..., 1] = np.where(m, hz, img[..., 1]); img[..., 2] = np.where(m, rock, img[..., 2]); img[..., 3] = np.where(m, 1, img[..., 3])
    top = np.maximum(top, an); d *= 1.0035
img[rows < np.radians(-5.5), 3] = 1
print('최고 고도', np.degrees(top.max()), '평균', np.degrees(top.mean()))
c = img[..., 3:]; s = (img[..., :3] * c).reshape(H, SS, W, 3).sum(1); k = c.reshape(H, SS, W, 1).sum(1)
for i in range(H - 2, -1, -1): e_ = k[i, :, 0] == 0; s[i, e_] = s[i + 1, e_] / np.maximum(k[i + 1, e_], 1); k[i, e_] = 1 # 가장자리 번짐 방지
save(np.concatenate([s / np.maximum(k, 1), c.reshape(H, SS, W, 1).mean(1)], 2), out + '/mountain.png')
