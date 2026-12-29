// 게임과 에셋 뷰어를 모아 정적 전시관 하나로 만든다: node Showcase/build.mjs → Showcase/dist/
// 원본은 읽기만 하며, 결과물은 git에 올리지 않는다.
import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url)), out = join(here, 'dist');
const game = resolve(here, '../games/ashen-edge'), target = join(out, 'ashen-edge');
if (!existsSync(join(game, 'node_modules'))) execFileSync('npm', ['ci'], { cwd: game, stdio: 'inherit' });
execFileSync(join(game, 'node_modules/.bin/vite'), ['build', '--config', 'vite.showcase.js', '--outDir', target, '--emptyOutDir'], { cwd: game, stdio: 'inherit' });
// 뷰어를 게임과 같은 깊이로 올려 상대 경로 에셋이 그대로 맞게 한다.
for (const page of ['warriors', 'arena', 'audio']) {
  const from = join(target, 'dev', page + '.html');
  writeFileSync(join(target, page + '.html'), readFileSync(from, 'utf8').replaceAll('../', './'));
}
rmSync(join(target, 'dev'), { recursive: true });
const surf = resolve(here, '../games/blue-room');
if (!existsSync(join(surf, 'node_modules'))) execFileSync('npm', ['ci'], { cwd: surf, stdio: 'inherit' });
execFileSync(join(surf, 'node_modules/.bin/vite'), ['build', '--outDir', join(out, 'blue-room'), '--emptyOutDir'], { cwd: surf, stdio: 'inherit' });
mkdirSync(join(out, 'images'), { recursive: true });
for (const f of ['index.html', 'images', 'title.woff2', 'wave.woff2', 'OFL.txt']) cpSync(join(here, f), join(out, f), { recursive: true });
console.log('완성: ' + out);
