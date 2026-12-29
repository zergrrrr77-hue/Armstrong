// Renders scenes through the game's own audio engine in headless Chromium and writes raw stereo float files.
//   node mixtest.mjs <output folder> [dev server port]     then: python measure.py <output folder>
import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
const require = createRequire(import.meta.url), { chromium } = require('playwright');
const [out = '/tmp/ashen-mix', port = '5331'] = process.argv.slice(2), game = new URL('../../games/ashen-edge/', import.meta.url).pathname;
mkdirSync(out, { recursive: true });
const { createServer } = await import(new URL('../../games/ashen-edge/node_modules/vite/dist/node/index.js', import.meta.url));
// its own cache folder, so it can run beside another dev server of the same project
const server = await createServer({ root: game, configFile: false, base: './', cacheDir: `${out}/.vite`, logLevel: 'error', server: { port: +port, strictPort: true, hmr: false, watch: null } });
await server.listen();
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const page = await browser.newPage(), errors = [];
  page.on('pageerror', e => errors.push(String(e))); page.on('console', m => m.type() === 'error' && errors.push(m.text()));
  await page.goto(`http://localhost:${port}/dev/audio.html`); await page.waitForFunction(() => window.audioLab);
  await page.waitForFunction(() => document.getElementById('log').textContent === '모두 받았습니다', null, { timeout: 120000 });
  await page.screenshot({ path: `${out}/soundboard.png`, fullPage: true });
  const save = async (name, fn, arg) => { const r = await page.evaluate(fn, arg); writeFileSync(`${out}/${name}.f32`, Buffer.from(r.pcm, 'base64')); console.log(name, 'peak', r.peak.toFixed(3)); };

  const at = { x: 0, z: 5 }, boss = { x: 0, z: 6 };
  const events = {
    perfect_parry: { type: 'parry', melee: true, perfect: true, streak: 1, ...at }, perfect_parry_x5: { type: 'parry', melee: true, perfect: true, streak: 5, ...at },
    wave_reflected: { type: 'parry', melee: false, perfect: true, streak: 1, ...at }, deathblow: { type: 'hit', on: 'boss', attack: 'deathblow', damage: 170, ...boss },
    boss_broken: { type: 'broken', who: 'boss', ...boss }, perilous: { type: 'telegraph', attack: 'sweep', perilous: true },
    player_hit: { type: 'hit', on: 'player', attack: 'slash', damage: 16, ...at }, normal_parry: { type: 'parry', melee: true, perfect: false, streak: 0, ...at },
    heavy_hit: { type: 'hit', on: 'boss', attack: 'heavy', damage: 36, ...boss }, light_hit: { type: 'hit', on: 'boss', attack: 'light1', damage: 14, ...boss },
    guard: { type: 'guard', on: 'player', ...at }, telegraph_slash: { type: 'telegraph', attack: 'slash', perilous: false }, telegraph_delay: { type: 'telegraph', attack: 'delay', perilous: false },
    boss_swing: { type: 'swing', who: 'boss', attack: 'slash' }, player_swing: { type: 'swing', who: 'player', attack: 'light1' }, phase: { type: 'phase' },
  };
  const setup = s => { s.setListener(0, 0, 0); s.setSource('player', 0, 4.2); s.setSource('boss', 0, 6); };
  for (const music of ['off', 'fight2']) {
    const list = Object.entries(events);
    await save(`events_${music}`, ([list, music, setup]) => { // one event every 4 s, music 3 s ahead
      const place = eval(setup);
      return audioLab.render(3 + list.length * 4, [{ t: 0, run: s => { place(s); s.setMusic(music); } }, ...list.map(([, e], i) => ({ t: 3 + i * 4, run: s => s.play(e) })), { t: 2 + list.length * 4, run: s => s.footstep('player', 5.4) }]);
    }, [list, music, setup.toString()]);
  }
  writeFileSync(`${out}/events.json`, JSON.stringify(Object.keys(events)));
  const bars = await page.evaluate(async () => {
    const frames = audioLab.recordFight(7), end = frames.at(-1).t; window.frames = frames;
    return { seconds: end, events: frames.flatMap(f => f.events.map(e => ({ t: f.t, ...e }))) };
  });
  writeFileSync(`${out}/fight.json`, JSON.stringify(bars));
  await save('fight', () => audioLab.render(Math.min(240, frames.at(-1).t + 14), [{ t: 0, run: s => s.setMusic('fight1') }, ...frames.map(f => ({ t: f.t, run: s => audioLab.playFrame(s, f) }))]));
  for (const m of ['title', 'fight1', 'fight2']) await save(`loop_${m}`, m => audioLab.render(84, [{ t: 0, run: s => s.setMusic(m) }]), m);
  await save('transitions', () => audioLab.render(40, [['title', 0], ['fight1', 5.3], ['fight2', 12.7], ['victory', 20.2], ['title', 27], ['off', 33]].map(([m, t]) => ({ t, run: s => s.setMusic(m) }))));
  // every file missing: nothing may throw, and the key events must still make a sound
  await save('all_missing', e => audioLab.render(3, [{ t: .1, run: s => { s.setMusic('fight1'); s.play(e); } }], () => Promise.reject(new Error('missing'))), events.perfect_parry);
  await save('dense', ([list, setup]) => { const place = eval(setup); return audioLab.render(8, [{ t: 0, run: s => { place(s); s.setMusic('fight2'); } }, ...[2, 2.09, 2.18].flatMap((t, k) => list.map(([, e]) => ({ t: t + k * 1.1, run: s => s.play(e) })))]); }, [Object.entries(events), setup.toString()]);
  // click through the soundboard on a live context
  for (const b of await page.$$('#board button')) await b.click();
  if (errors.length) throw new Error(errors.join('\n'));
  console.log('soundboard: every button pressed, no page errors');
} finally { await browser.close(); await server.close(); }
