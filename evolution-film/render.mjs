// 사용법: node render.mjs                 → evolution.mp4
//         node render.mjs --still 1,12.5  → stills/에 해당 시각의 정지 화면
import { createRequire } from 'module'; import { execFileSync } from 'child_process'; import { cpus } from 'os'; import fs from 'fs'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const { chromium } = createRequire(import.meta.url)('playwright');
const here = path.dirname(fileURLToPath(import.meta.url)), arg = process.argv.indexOf('--still');
const dir = path.join(here, arg > 0 ? 'stills' : 'frames'); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ args: ['--allow-file-access-from-files'] });
const open = async () => { const p = await browser.newPage(); p.on('pageerror', e => { console.error('페이지 오류:', e.message); process.exit(1); }); await p.goto(pathToFileURL(path.join(here, 'index.html')).href); return p; };
const first = await open(), { FRAMES, FPS, DUR } = await first.evaluate(() => ({ FRAMES, FPS, DUR }));
const jobs = arg > 0 ? process.argv[arg+1].split(',').map(t => Math.round(t*FPS)) : [...Array(FRAMES).keys()];
let next = 0, t0 = Date.now();
await Promise.all([...Array(Math.min(cpus().length, jobs.length))].map(async (_, k) => {
  const p = k ? await open() : first;
  while (next < jobs.length) { const i = jobs[next++]; fs.writeFileSync(path.join(dir, String(i).padStart(5, '0') + '.jpg'), Buffer.from(await p.evaluate(i => frameJpeg(i), i), 'base64')); if (i % 100 === 0) console.log(`${i}/${FRAMES}  ${((Date.now()-t0)/1000).toFixed(0)}s`); }
}));
await browser.close();
if (arg < 0) {
  const wav = path.join(here, 'soundtrack.wav'); if (!fs.existsSync(wav)) throw new Error('soundtrack.wav가 없습니다. python3 audio.py를 먼저 실행하세요.');
  execFileSync('ffmpeg', ['-y','-loglevel','error','-framerate',FPS,'-i',path.join(dir,'%05d.jpg'),'-i',wav,'-t',String(FRAMES/FPS),'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','slow','-crf','25','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',path.join(here,'evolution.mp4')], { stdio: 'inherit' });
  fs.rmSync(dir, { recursive: true, force: true }); console.log('완성: evolution.mp4', DUR.toFixed(2) + '초');
}
