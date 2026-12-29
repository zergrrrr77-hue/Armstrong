// 텍스처 보정과 GLB 압축. node pack.mjs <Poly Haven 폴더(tex, model)> <build 출력> <public/assets/arena>
import { createRequire } from 'node:module';
import { mkdirSync, copyFileSync, statSync, readdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const [src, out, dst] = process.argv.slice(2);
const req = createRequire((process.env.TOOLS ?? process.cwd()) + '/x.js'), load = n => import(pathToFileURL(req.resolve(n)).href);
const sharp = req('sharp'); mkdirSync(dst, { recursive: true });
// 색은 채도를 낮추고 평균 밝기를 맞춘다. [원본, 이름, 크기, 채도, 목표 밝기(sRGB 0~255), 색조]
const T = (n) => `${src}/tex/${n}/`, M = (n, r = '1k') => `${src}/model/${n}/textures/${n}_`;
const sets = [
  [T('rock_boulder_dry'), 'stone', 2048, .3, 82, [1.0, .985, .95]], [T('rock_08'), 'paving', 2048, .45, 84, [1, .985, .96]],
  [T('burned_ground_01'), 'ground', 2048, .5, 60, [1, .98, .95]], [T('castle_wall_slates'), 'masonry', 1024, .3, 74, [1, .985, .95]],
  [T('bark_brown_02'), 'bark', 512, .25, 44, [1, .97, .94]], [T('rusty_metal_02'), 'iron', 512, .45, 58, [1, .93, .88]],
  [M('gothic_statue'), 'statue', 1024, .2, 84, [1, .985, .95]], [M('namaqualand_boulder_03'), 'boulder', 1024, .25, 96, [1, .99, .97]], [M('dead_tree_trunk_02'), 'log', 1024, .35, 74, [1, .97, .93]],
];
const small = new Set(['iron', 'bark']);
for (const [p, name, size, sat, target, hue] of sets) {
  const f = k => { const d = p.endsWith('/') ? p : p.slice(0, p.lastIndexOf('/') + 1); const re = p.endsWith('/') ? { c: /Diffuse/, n: /nor_gl/, a: /arm/ }[k] : { c: /diff/, n: /nor_gl/, a: /arm|rough/ }[k]; return d + readdirSync(d).find(x => re.test(x)); };
  // 큰 얼룩은 눌러서 반복 무늬가 덜 보이게 한다: 원본 - 흐림 * k
  const base = sharp(f('c')).resize(size, size).modulate({ saturation: sat }).removeAlpha();
  const { data, info } = await base.raw().toBuffer({ resolveWithObject: true });
  const low = await sharp(data, { raw: info }).resize(8, 8, { kernel: 'cubic' }).resize(size, size, { kernel: 'cubic' }).raw().toBuffer();
  const scan = !p.endsWith('/'), flat = scan ? 0 : .45, con = scan ? (name === 'statue' ? .42 : .9) : { stone: 1.7, paving: 1.55, masonry: 1.35, ground: 1.25, bark: 1.6, iron: 1.7 }[name]; let mean = 0; for (const v of data) mean += v; mean /= data.length; const o = Buffer.alloc(data.length);
  for (let i = 0; i < data.length; i++) o[i] = Math.max(0, Math.min(255, (mean + (data[i] - flat * (low[i] - mean) - mean) * con) * target / mean * hue[i % 3]));
  await sharp(o, { raw: info }).webp({ quality: 80, smartSubsample: true }).toFile(`${dst}/${name}_c.webp`);
  // 노멀은 넓은 기울기를 빼서 해가 낮을 때 돌마다 통째로 밝거나 어두워지지 않게 한다
  const nr = await sharp(f('n')).resize(size, size).removeAlpha().raw().toBuffer({ resolveWithObject: true }), nd = nr.data;
  if (!scan) { const nl = await sharp(nd, { raw: nr.info }).resize(24, 24, { kernel: 'cubic' }).resize(size, size, { kernel: 'cubic' }).raw().toBuffer(); for (let i = 0; i < nd.length; i++) if (i % 3 < 2) nd[i] = Math.max(0, Math.min(255, nd[i] - (nl[i] - 127.5) * .9)); }
  await sharp(nd, { raw: nr.info }).webp({ quality: small.has(name) ? 80 : 84, smartSubsample: true }).toFile(`${dst}/${name}_n.webp`);
  await sharp(f('a')).resize(Math.min(1024, size), Math.min(1024, size)).removeAlpha().webp({ quality: 72 }).toFile(`${dst}/${name}_r.webp`);
}
await sharp(`${out}/sky.png`).removeAlpha().jpeg({ quality: 97, chromaSubsampling: '4:4:4', mozjpeg: true }).toFile(`${dst}/sky.jpg`);
await sharp(`${out}/mountain.png`).webp({ quality: 88, alphaQuality: 95, exact: true }).toFile(`${dst}/mountain.webp`);
copyFileSync(`${out}/layout.json`, `${dst}/layout.json`); copyFileSync(`${out}/height.bin`, `${dst}/height.bin`);
const { NodeIO } = await load('@gltf-transform/core'), { ALL_EXTENSIONS } = await load('@gltf-transform/extensions'), fn = await load('@gltf-transform/functions'), { MeshoptEncoder } = await load('meshoptimizer');
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder }), doc = await io.read(`${out}/arena_raw.glb`);
await doc.transform(fn.meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizePosition: 16, quantizeTexcoord: 14, quantizeNormal: 8 }));
await io.write(`${dst}/arena.glb`, doc);
let sum = 0; for (const f of readdirSync(dst)) { const s = statSync(`${dst}/${f}`).size; sum += s; console.log(f.padEnd(20), (s / 1024).toFixed(0), 'KB'); } console.log('합계', (sum / 2 ** 20).toFixed(2), 'MB');
