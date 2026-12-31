// 사용법: node post.mjs [프레임 폴더] [출력.mp4]   frames/*.png + soundtrack.wav → 완성 영상
import { createRequire } from 'module'; import { execFileSync } from 'child_process'; import fs from 'fs'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const { chromium } = createRequire(import.meta.url)('playwright');
const here = path.dirname(fileURLToPath(import.meta.url)), src = path.resolve(process.argv[2] || path.join(here, 'frames')), out = path.resolve(process.argv[3] || path.join(here, 'burj.mp4')), tmp = path.join(here, 'final');
const files = fs.readdirSync(src).filter(f => /^\d{5}\.png$/.test(f)).sort(); if (!files.length) throw new Error('프레임이 없습니다: ' + src);
const step = files.length > 1 ? +files[1].slice(0, 5) - +files[0].slice(0, 5) : 1; files.forEach((f, k) => { if (+f.slice(0, 5) !== k*step) throw new Error('빠진 프레임이 있습니다: ' + k*step); });
// 프레임별 컷 번호·시각·높이: python timeline.py가 만든다
const tl = JSON.parse(fs.readFileSync(path.join(here, 'timeline.json')));
fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp); const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }); let next = 0;
await Promise.all([0,1,2,3].map(async () => { let p, n = 0;
  // 탭 하나로 계속 그리면 메모리가 쌓여 멈추므로 60장마다 새 탭으로 바꾼다
  while (next < files.length) { const k = next++; if (n++ % 60 === 0) { if (p) await p.close(); p = await b.newPage(); await p.goto(pathToFileURL(path.join(here, 'post.html')).href); }
    const i = +files[k].slice(0, 5), u = 'data:image/png;base64,' + fs.readFileSync(path.join(src, files[k])).toString('base64'); fs.writeFileSync(path.join(tmp, String(k).padStart(5, '0') + '.jpg'), Buffer.from(await p.evaluate(([u, m]) => post(u, m), [u, tl[i]]), 'base64')); } }));
await b.close(); const wav = path.join(here, 'soundtrack.wav');
execFileSync('ffmpeg', ['-y','-loglevel','error','-framerate',String(24/step),'-i',path.join(tmp,'%05d.jpg'),...(fs.existsSync(wav) ? ['-i',wav] : []),'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','slow','-crf',process.env.CRF || '18','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','256k','-shortest','-movflags','+faststart',out], { stdio: 'inherit' });
fs.rmSync(tmp, { recursive: true, force: true }); console.log('완성:', out);
