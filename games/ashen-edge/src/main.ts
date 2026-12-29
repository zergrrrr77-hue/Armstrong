import * as THREE from 'three';
import './style.css';
import { Controls } from './input.ts';
import { Sound } from './audio.ts';
import { Stage } from './view/stage.ts';
import { loadArena } from './view/arena.ts';
import { loadWarriors } from './view/warrior.ts';
import type { Quality } from './view/contracts.ts';
import { World } from './sim/world.ts';
import type { GameEvent } from './sim/world.ts';
import { ATTACKS, BOSS, DIFFICULTY, PLAYER } from './sim/tuning.ts';
import type { Difficulty } from './sim/tuning.ts';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const STEP = 1000 / 120, INTRO = 4600;
type Mode = 'loading' | 'title' | 'intro' | 'fight' | 'paused' | 'ending' | 'result';

// ---- 저장 ----
const defaults = { quality: 'high' as Quality, auto: true, speed: 100, parry: 100, shake: 100, volume: 80, music: 60, difficulty: 'normal' as Difficulty, learned: 0, best: {} as Partial<Record<Difficulty, number>> };
const saved = structuredClone(defaults);
try { Object.assign(saved, JSON.parse(localStorage.getItem('ashen-edge') ?? '{}')); } catch { /* 저장소를 못 쓰면 기본값으로 진행 */ }
const save = () => { try { localStorage.setItem('ashen-edge', JSON.stringify(saved)); } catch { /* 위와 같음 */ } };

const canvas = $<HTMLCanvasElement>('view');
let stage: Stage;
try { stage = new Stage(canvas); } catch (error) {
  $('lead').textContent = '3D 화면을 열 수 없습니다. 브라우저 설정에서 하드웨어 가속을 켠 뒤 새로고침해 주세요.'; $('loading').hidden = true;
  throw error;
}
const sound = new Sound();
let mode: Mode = 'loading';
const controls = new Controls(() => mode === 'fight' || mode === 'intro');
let world = new World(1);

// ---- 설정 ----
const TEXT: Record<Difficulty, string> = {
  story: '패링이 너그럽고 피해가 작습니다. 처음이라면 여기서 시작하세요.',
  normal: '몇 번 쓰러지며 배우는 난이도입니다.',
  master: '빠르고 가혹합니다. 실수 네 번이면 끝납니다.',
};
for (const key of ['speed', 'parry', 'shake', 'volume', 'music'] as const) {
  const el = $<HTMLInputElement>('set-' + key);
  const apply = () => {
    saved[key] = Number(el.value); $('out-' + key).textContent = el.value + '%';
    stage.shakeScale = saved.shake / 100; sound.setVolume(saved.volume / 100); sound.setMusicVolume(saved.music / 100); save();
  };
  el.value = String(saved[key]); el.addEventListener('input', apply); apply();
}
const quality = $<HTMLSelectElement>('set-quality'), auto = $<HTMLInputElement>('set-auto');
quality.value = saved.quality; auto.checked = saved.auto;
quality.addEventListener('change', () => { saved.quality = quality.value as Quality; stage.setQuality(saved.quality); save(); });
auto.addEventListener('change', () => { saved.auto = stage.autoScale = auto.checked; if (!auto.checked) { stage.scale = 1; stage.setQuality(saved.quality); } save(); });
stage.autoScale = saved.auto;
const describe = () => {
  const best = saved.best[saved.difficulty];
  $('difftext').textContent = TEXT[saved.difficulty] + (best ? ` 최고 기록 ${clock(best)}` : '');
};
document.querySelectorAll<HTMLInputElement>('input[name=difficulty]').forEach(el => {
  el.checked = el.value === saved.difficulty;
  el.addEventListener('change', () => { saved.difficulty = el.value as Difficulty; describe(); save(); });
});
const clock = (ms: number) => { const s = Math.round(ms / 1000); return s < 60 ? `${s}초` : `${Math.floor(s / 60)}분 ${s % 60}초`; };

// ---- 흐름 ----
function capture(): void {
  if (document.pointerLockElement) return;
  // 게임패드로 시작했거나 페이지 안에 들어간 화면이면 거절될 수 있다. 시점 고정 덕분에 그래도 플레이된다.
  try { (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(() => {}); } catch { /* 위와 같음 */ }
}
function start(): void {
  if (mode === 'loading' || mode === 'fight' || mode === 'intro') return;
  sound.unlock(); controls.clear(); capture(); $('menu').hidden = true; $('hud').hidden = false;
  if (mode === 'paused') { mode = resume; sound.setMusic(world.phase === 2 ? 'fight2' : 'fight1'); return; }
  const first = mode === 'title';
  world = new World((Math.random() * 2 ** 32) >>> 0, saved.parry / 100, saved.difficulty);
  stage.reset(); accumulator = slow = 0; hintAt = 0; $('hurt').classList.remove('on'); hideCard();
  $('heals').replaceChildren(...Array.from({ length: world.heals }, () => document.createElement('i')));
  sound.setMusic('fight1');
  if (first) { mode = 'intro'; stage.setShot('intro'); document.body.classList.add('cinema'); showCard('재의 검객', '', ''); }
  else begin();
}
let resume: Mode = 'fight';
function begin(): void { mode = 'fight'; stage.setShot('fight'); document.body.classList.remove('cinema'); hideCard(); controls.clear(); }
function openMenu(title: string, text: string, button: string): void {
  controls.clear(); $('title').textContent = title; $('lead').textContent = text; $('start').textContent = button; $('menu').hidden = false; $('hud').hidden = true;
  $('difficulty').hidden = mode === 'paused'; $('menu').scrollTop = 0; describe();
  if (document.pointerLockElement) document.exitPointerLock();
  $('start').focus();
}
function pause(): void {
  if (mode !== 'fight' && mode !== 'intro') return;
  resume = mode; mode = 'paused'; openMenu('일시정지', '패링 판정 설정은 다음 결투부터 적용됩니다.', '계속하기');
}
$('start').addEventListener('click', start); controls.onPad = start;
canvas.addEventListener('mousedown', () => { if (mode === 'fight') capture(); });
document.addEventListener('pointerlockchange', () => { if (!document.pointerLockElement) pause(); });
document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
addEventListener('blur', pause);
addEventListener('keydown', e => {
  if (e.code === 'Escape') { if (mode === 'paused') start(); else pause(); }
  if (e.code === 'F3') { e.preventDefault(); $('perf').hidden = !$('perf').hidden; }
});
function showCard(title: string, text: string, kind: string): void { $('cardtitle').textContent = title; $('cardtext').textContent = text; $('card').className = 'on ' + kind; }
function hideCard(): void { $('card').classList.remove('on'); }

let noticeTimer = 0;
function notice(text: string, kind: string, ms = 700): void {
  const el = $('notice'); el.textContent = text; el.className = kind; clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { el.className = ''; el.textContent = ''; }, ms);
}

// ---- 처음 하는 사람을 위한 안내. 해낼 때마다 다음으로 넘어간다. ----
const HINTS: [string, (e: GameEvent) => boolean][] = [
  ['<kbd>오른쪽 클릭</kbd> 칼이 닿기 직전에 눌러 패링', e => e.type === 'parry'],
  ['패링 직후 <kbd>왼쪽 클릭</kbd> 반격', e => e.type === 'swing' && e.attack === 'riposte'],
  ['칼이 붉게 빛나면 패링할 수 없습니다. <kbd>Space</kbd> 회피', e => e.type === 'dodge'],
  ['보스 이름 아래 노란 자세 막대를 가득 채우면 무너집니다', e => e.type === 'broken' && e.who === 'boss'],
];
let hintAt = 0;
function learn(e: GameEvent): void { const h = HINTS[saved.learned]; if (h?.[1](e)) { saved.learned++; hintAt = world.time + 900; save(); } }
function showHint(): void {
  const h = HINTS[saved.learned], on = !!h && mode === 'fight' && world.time > Math.max(900, hintAt) && !world.over, el = $('hint');
  if (h && on && el.dataset.i !== String(saved.learned)) { el.innerHTML = h[0]; el.dataset.i = String(saved.learned); }
  el.classList.toggle('on', on);
}

// ---- 사건에 대한 반응 ----
const AT = new THREE.Vector3(), TO = new THREE.Vector3();
function react(e: GameEvent): void {
  sound.play(e); learn(e);
  if ('x' in e) AT.set(e.x, 1.3, e.z);
  switch (e.type) {
    case 'hit': {
      const mine = e.on === 'player'; (mine ? stage.player : stage.boss).hurt();
      const heavy = ATTACKS[e.attack].damage > 29;
      TO.set(Math.sin((mine ? world.boss : world.player).yaw), 0.1, Math.cos((mine ? world.boss : world.player).yaw));
      stage.impacts.burst(AT, heavy ? 34 : 16, heavy ? 8 : 5.5, heavy ? 40 : 16, TO);
      stage.impact(mine ? 1.4 : heavy ? 1.2 : 0.5, heavy ? 0.9 : 0.25); controls.rumble(mine ? 0.9 : 0.4, 0.4, heavy ? 180 : 90);
      if (e.attack === 'deathblow') { slow = 520; stage.impacts.clash(AT, 1.3); stage.impacts.burst(AT, 90, 10, 120, TO); stage.impacts.puff(e.x, e.z, 8, 2.4); }
      if (mine) { $('hurt').classList.remove('on'); void $('hurt').offsetWidth; $('hurt').classList.add('on'); }
      break;
    }
    case 'guard': stage.impacts.clash(AT, 0.3); stage.impacts.burst(AT, 10, 4, 12); stage.impact(0.35); controls.rumble(0.2, 0.5, 60); break;
    case 'parry':
      stage.player.deflect(e.perfect); if (e.melee) { stage.cutTrail('boss'); stage.boss.repelled(e.perfect); }
      AT.y = 1.38; stage.impacts.clash(AT, e.perfect ? 1 : 0.45); stage.impacts.burst(AT, e.perfect ? 110 : 22, e.perfect ? 11 : 5.5, e.perfect ? 130 : 30);
      stage.impact(e.perfect ? 1.05 : 0.4, e.perfect ? 1 : 0.15); controls.rumble(e.perfect ? 0.8 : 0.3, 1, e.perfect ? 160 : 70);
      if (e.perfect) {
        slow = 170; if (e.streak > 1) notice(`${e.streak}연속`, 'gold', 650);
        const bar = $('bpo').parentElement!; bar.classList.remove('pulse'); void bar.offsetWidth; bar.classList.add('pulse');
      }
      break;
    case 'wave': stage.impact(0.7); stage.impacts.burst(AT.setY(0.3), 40, 7, 40); stage.impacts.puff(e.x, e.z, 6, 2.5); break;
    case 'waveHit': stage.impacts.burst(AT.setY(0.8), 60, 8, 70); stage.impacts.puff(e.x, e.z, 6, 2.5); stage.impact(0.8, 0.3); break;
    case 'swing': if (e.who === 'boss' && ['overhead', 'leap', 'delay'].includes(e.attack)) { const b = world.boss; stage.impacts.puff(b.x + Math.sin(b.yaw) * 1.8, b.z + Math.cos(b.yaw) * 1.8, 7, 2.6); stage.impact(e.attack === 'leap' ? 1 : 0.55); } break;
    case 'broken': stage.impact(1.5, 1); stage.impacts.clash(AT, 1.2); stage.impacts.burst(AT, 70, 8, 90); notice(e.who === 'boss' ? '지금 베어라' : '자세가 무너졌다', e.who === 'boss' ? 'gold' : 'red', 1600); break;
    case 'telegraph': if (e.perilous) notice('회피', 'red', 800); break;
    case 'phase': stage.impact(1.8); stage.arena.setPhase(2); sound.setMusic('fight2'); stage.impacts.puff(world.boss.x, world.boss.z, 12, 5); break;
    case 'end': finish(e.won);
  }
}

function finish(won: boolean): void {
  const w = world, s = w.stats; slow = 1100; mode = 'ending'; sound.setMusic(won ? 'victory' : 'defeat');
  const previous = saved.best[w.difficulty];
  const record = won && (!previous || w.time < previous); if (record) { saved.best[w.difficulty] = w.time; save(); }
  setTimeout(() => { if (world === w) { stage.setShot('end'); document.body.classList.add('cinema'); showCard(won ? '재로 돌아가다' : '쓰러지다', '', won ? 'won' : 'lost'); } }, won ? 1500 : 900);
  setTimeout(() => {
    if (world !== w) return;
    hideCard(); document.body.classList.remove('cinema'); mode = 'result';
    const detail = `${clock(w.time)}, 완벽한 패링 ${s.perfects}회, 피격 ${s.hitsTaken}회.`;
    openMenu(won ? '승리' : '패배', won ? detail + (record ? ' 새 기록입니다.' : '') : `${detail} 보스 체력 ${Math.ceil(w.boss.hp / BOSS.hp * 100)}% 남음.`, '다시 결투');
  }, won ? 5600 : 3000);
}

function hud(): void {
  const w = world, scale = (id: string, v: number) => { $(id).style.transform = `scaleX(${Math.max(0, v)})`; };
  const php = w.player.hp / PLAYER.hp, bhp = w.boss.hp / BOSS.hp, bpo = w.boss.posture / BOSS.posture;
  scale('php', php); scale('phl', php); scale('ppo', w.player.posture / PLAYER.posture); scale('bhp', bhp); scale('bhl', bhp); scale('bpo', bpo);
  $('bpo').parentElement!.classList.toggle('hot', bpo > 0.75);
  [...$('heals').children].forEach((el, i) => el.classList.toggle('used', i >= w.heals));
  const at = stage.lockOn && !w.over && mode === 'fight' ? stage.project(w.boss.x, 1.55, w.boss.z) : null;
  $('lock').hidden = !at; if (at) $('lock').style.transform = `translate(${at[0]}px,${at[1]}px)`;
  showHint();
}

// ---- 매 프레임 ----
let accumulator = 0, slow = 0, last = performance.now(), stride = { player: 0, boss: 0 }, perfAt = 0;
function steps(dt: number): void {
  for (const who of ['player', 'boss'] as const) {
    const f = world[who], speed = Math.hypot(f.vx, f.vz);
    if ((f.state !== 'move' && f.state !== 'guard') || speed < 0.6) continue;
    stride[who] += speed * dt / 1000;
    const length = who === 'player' ? (speed > 3 ? 1.05 : 0.6) : 0.95;
    if (stride[who] > length) { stride[who] = 0; sound.footstep(who, speed); }
  }
}
function frame(now: number): void {
  requestAnimationFrame(frame);
  const raw = Math.max(0, now - last), dt = Math.min(100, raw); last = now;
  const move = controls.poll(dt), live = mode === 'fight' || mode === 'ending';
  let frozen = false;
  if (mode === 'intro') { if (stage.shotTime > 1900) hideCard(); if (controls.pressed.length && stage.shotTime > 400 || stage.shotTime > INTRO) begin(); controls.pressed.length = 0; }
  if (live) {
    if (controls.toggleLock) { stage.lockOn = !stage.lockOn; controls.toggleLock = false; }
    if (!stage.lockOn) { stage.yaw -= controls.lookX; stage.pitch = Math.min(1.2, Math.max(-0.2, stage.pitch + controls.lookY)); }
    // 역경직이 끝난 뒤부터 느린 화면을 센다.
    if (world.hitstop <= 0) slow = Math.max(0, slow - dt);
    accumulator += dt * saved.speed / 100 * (slow > 0 && world.hitstop <= 0 ? 0.35 : 1);
    const before = world.time;
    while (accumulator >= STEP) {
      accumulator -= STEP;
      // 고정 중에는 카메라가 아니라 보스 방향이 '앞'이다. 가까이서도 전진과 옆걸음이 정확하다.
      const p = world.player, facing = stage.lockOn ? Math.atan2(world.boss.x - p.x, world.boss.z - p.z) : stage.yaw;
      const fx = Math.sin(facing), fz = Math.cos(facing);
      world.step(STEP, { x: fx * move.y - fz * move.x, z: fz * move.y + fx * move.x, guard: move.guard, pressed: controls.pressed.splice(0), lockOn: stage.lockOn });
      for (const e of world.events.splice(0)) react(e);
    }
    frozen = world.time === before && world.hitstop > 0;
    if (!frozen) steps(dt);
  }
  controls.lookX = controls.lookY = 0;
  if (mode === 'loading') return;
  const b = world.boss, paused = mode === 'paused';
  stage.boss.danger(b.state === 'attack' && !!ATTACKS[b.attack!].perilous);
  stage.render(world, paused ? 0 : slow > 0 && live ? dt * 0.35 : dt, frozen, paused ? pausedAt : (pausedAt = now));
  if (mode === 'fight') stage.adapt(raw);
  for (const who of ['player', 'boss'] as const) sound.setSource(who, world[who].x, world[who].z);
  sound.setListener(stage.camera.position.x, stage.camera.position.z, stage.yaw);
  if (mode === 'fight' || mode === 'intro') hud();
  if (!$('perf').hidden && now > perfAt) {
    perfAt = now + 400; const r = stage.renderer.info.render;
    $('perf').textContent = `${(1000 / stage.frameTime).toFixed(0)}fps ${stage.frameTime.toFixed(1)}ms, 해상도 ${Math.round(stage.scale * 100)}%, 드로우콜 ${r.calls}, 삼각형 ${(r.triangles / 1000).toFixed(0)}k`;
  }
}
let pausedAt = 0;

// ---- 불러오기 ----
async function boot(): Promise<void> {
  const parts = [0, 0, 0], weight = [0.5, 0.35, 0.15];
  const report = (i: number) => (n: number, total: number) => { parts[i] = total ? n / total : 0; $('progress').style.transform = `scaleX(${parts.reduce((s, v, k) => s + v * weight[k], 0)})`; };
  try {
    const [arena, make] = await Promise.all([loadArena(stage.renderer, report(0)), loadWarriors(stage.renderer, report(1)), sound.load(report(2)).catch(() => {})]);
    $('loadtext').textContent = '장면을 준비하는 중';
    stage.setup(arena, make); stage.setQuality(saved.quality);
    await stage.renderer.compileAsync(stage.scene, stage.camera);
  } catch (error) {
    console.error(error); $('loadtext').textContent = '게임 파일을 불러오지 못했습니다. 연결을 확인하고 새로고침해 주세요.'; return;
  }
  mode = 'title'; $('loading').hidden = true; $('actions').hidden = false; describe();
  stage.setShot('title'); requestAnimationFrame(() => $('fade').classList.add('clear')); $('start').focus();
  addEventListener('pointerdown', () => { sound.unlock(); if (mode === 'title') sound.setMusic('title'); }, { once: true });
}
requestAnimationFrame(t => { last = t; frame(t); });
void boot();

// 자동 화면 검사에서만 쓰는 통로 (개발 서버 전용)
if (import.meta.env.DEV) Object.assign(window, { debug: { stage, begin, get mode() { return mode; }, get world() { return world; }, set world(w: World) { world = w; } } });
