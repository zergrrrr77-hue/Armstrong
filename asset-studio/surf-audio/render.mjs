// 게임 엔진으로 장면을 렌더해 f32 파일로 저장한다:  node render.mjs <출력 폴더> [포트]
import { mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = fileURLToPath(new URL('../../games/blue-room/', import.meta.url)), { chromium } = createRequire(import.meta.url)('playwright');
const { createServer } = await import(pathToFileURL(createRequire(root).resolve('vite')).href.replace('/index.cjs', '/dist/node/index.js'));
const out = process.argv[2], port = Number(process.argv[3] ?? 5362); mkdirSync(out, { recursive: true });
const server = await createServer({ root, logLevel: 'error', server: { port, strictPort: true, hmr: false, watch: null }, cacheDir: `${out}/.vite` }); await server.listen();
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const errors = [], notes = {}, open = async () => {
    const page = await browser.newPage(); page.on('pageerror', e => errors.push(e.stack)); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto(`http://localhost:${port}/dev/audio.html`); await page.waitForFunction(() => window.audioLab); return page;
  };
  const save = async (page, name, run, arg) => {
    const [text, memory] = await page.evaluate(async ([run, arg]) => {
      const r = await (0, eval)(`(${run})`)(arg), n = r.channels[0].length, x = new Float32Array(n * 2); for (let i = 0; i < n; i++) { x[2 * i] = r.channels[0][i]; x[2 * i + 1] = r.channels[1][i]; }
      const b = new Uint8Array(x.buffer); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return [btoa(s), r.memory];
    }, [run.toString(), arg]);
    writeFileSync(`${out}/${name}.f32`, Buffer.from(text, 'base64')); notes[name] = { memory }; console.log(name, `${(memory / 1e6).toFixed(1)} MB`);
  };
  await Promise.all([
    (async () => { const p = await open(); for (const spot of ['dawn', 'noon', 'night']) await save(p, `ride_${spot}`, spot => audioLab.render(42, audioLab.RIDE, { spot, mix: audioLab.rideMix }), spot); })(),
    (async () => {
      const p = await open(), cues = await p.evaluate(() => audioLab.CUES); notes.order = cues;
      await save(p, 'cues', () => audioLab.render(audioLab.CUES.length * 3, audioLab.CUES.map((c, i) => [i * 3 + .1, s => s.play(c, 1, 0)]), { mix: () => ({ speed: 0, carve: 0, curl: 1e6, tube: 0, air: 0, under: 0 }) }));
      await save(p, 'scale', () => audioLab.render(11, Array.from({ length: 11 }, (_, i) => [i + .1, s => s.play('score', 1, i)])));
      const beds = { still: {}, rush: { speed: 15 }, rushSlow: { speed: 5 }, rail: { speed: 12, carve: 1 }, roar: { curl: 0 }, roarFar: { curl: 20 }, tube: { tube: 1, curl: 1.5, speed: 12 }, wind: { air: 1, speed: 13 }, under: { under: 1, curl: 5 } }; notes.beds = beds;
      for (const [name, m] of Object.entries(beds)) await save(p, `bed_${name}`, m => audioLab.render(9, [], { mix: () => ({ speed: 0, carve: 0, curl: 1e6, tube: 0, air: 0, under: 0, ...m }) }), m);
      // 가장 거친 조작: 매 프레임 0과 1을 오간다. 딸깍거림이 있으면 고역에 드러난다.
      await save(p, 'flip', () => audioLab.render(8, [], { mix: t => { const k = Math.floor(t * 4) % 2; return { speed: k * 16, carve: k, curl: k ? 0 : 30, tube: Math.floor(t * 2) % 2, air: 0, under: 0 }; } }));
      await save(p, 'dense', () => audioLab.render(8, [[0, s => s.setMusic('flow')], ...[1, 2.4, 3.8].flatMap(t => audioLab.CUES.map((c, i) => [t + i * .012, s => s.play(c, 1, i)]))], { spot: 'night', mix: () => ({ speed: 16, carve: 1, curl: 0, tube: .5, air: 0, under: 0 }) }));
      await save(p, 'missing', () => audioLab.render(2, [[0, s => s.setMusic('flow')], ...audioLab.CUES.map((c, i) => [.1 + i * .05, s => s.play(c)])], { missing: true, mix: audioLab.rideMix }));
      await save(p, 'rate44', () => audioLab.render(42, audioLab.RIDE, { spot: 'noon', mix: audioLab.rideMix, rate: 44100 }));
    })(),
    (async () => {
      const p = await open();
      for (const spot of ['dawn', 'noon', 'night']) {
        for (const state of ['title', 'ride', 'flow', 'result']) await save(p, `music_${spot}_${state}`, ([spot, state]) => audioLab.render(spot === 'dawn' ? 46 : 42, [[0, s => s.setMusic(state)]], { spot, volume: [0, 1] }), [spot, state]);
        await save(p, `change_${spot}`, spot => audioLab.render(34, [[0, s => s.setMusic('title')], [3.3, s => s.setMusic('ride')], [11.1, s => s.setMusic('flow')], [17.7, s => s.setMusic('ride')], [23.9, s => s.setMusic('result')], [30, s => s.setMusic('off')]], { spot, volume: [0, 1] }), spot);
      }
    })(),
  ]);
  writeFileSync(`${out}/notes.json`, JSON.stringify(notes));
  if (errors.length) { console.error(errors.join('\n')); process.exitCode = 1; } else console.log('페이지 오류 없음');
} finally { await browser.close(); await server.close(); }
