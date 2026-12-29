import * as THREE from 'three';
import './style.css';
import { Controls } from './input.ts';
import { Sound } from './audio.ts';
import { Stage } from './view/stage.ts';
import { World } from './sim/world.ts';
import type { GameEvent } from './sim/world.ts';
import { BOSS, PLAYER } from './sim/tuning.ts';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const STEP = 1000 / 120;

const canvas = $<HTMLCanvasElement>('view');
let stage: Stage;
try { stage = new Stage(canvas); } catch (error) {
  $('menu').innerHTML = '<h1>3D 화면을 열 수 없습니다</h1><p>브라우저 설정에서 하드웨어 가속을 켠 뒤 새로고침해 주세요.</p>';
  throw error;
}
const sound = new Sound();
let playing = false;
const controls = new Controls(() => playing);

const defaults = { speed: 100, parry: 100, shake: 100, volume: 70 };
type Settings = typeof defaults;
const settings: Settings = { ...defaults };
try { Object.assign(settings, JSON.parse(localStorage.getItem('ashen-edge') ?? '{}')); } catch { /* 저장소를 못 쓰면 기본값으로 진행 */ }
let world = newWorld();

function newWorld(): World { return new World((Math.random() * 2 ** 32) >>> 0, settings.parry / 100); }

for (const key of Object.keys(defaults) as (keyof Settings)[]) {
  const el = $<HTMLInputElement>('set-' + key), out = $('out-' + key);
  const apply = () => {
    settings[key] = Number(el.value); out.textContent = el.value + '%';
    stage.shakeScale = settings.shake / 100; sound.setVolume(settings.volume / 100);
    try { localStorage.setItem('ashen-edge', JSON.stringify(settings)); } catch { /* 위와 같음 */ }
  };
  el.value = String(settings[key]); el.addEventListener('input', apply); apply();
}

function start(): void {
  if (playing) return;
  if (world.over || world.time === 0) { world = newWorld(); stage.reset(); accumulator = slow = 0; }
  sound.unlock(); controls.clear();
  $('menu').hidden = true; $('hud').hidden = false; playing = true;
  // 게임패드로 시작하면 브라우저가 마우스 고정을 거절할 수 있다. 그래도 게임은 진행된다.
  try { (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(() => {}); } catch { /* 위와 같음 */ }
}
canvas.addEventListener('mousedown', () => {
  if (!playing || document.pointerLockElement) return;
  try { (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(() => {}); } catch { /* 고정 없이도 플레이 가능 */ }
});
function pause(title: string, text: string, button: string): void {
  playing = false; controls.clear();
  $('title').textContent = title; $('lead').textContent = text; $('start').textContent = button;
  $('menu').hidden = false;
  if (document.pointerLockElement) document.exitPointerLock();
  $('start').focus();
}
const pauseMenu = () => { if (playing && !world.over) pause('일시정지', '패링 판정 변경은 다음 도전부터 적용됩니다.', '계속하기'); };
$('start').addEventListener('click', start);
controls.onPad = start;
document.addEventListener('pointerlockchange', () => { if (!document.pointerLockElement) pauseMenu(); });
document.addEventListener('visibilitychange', () => { if (document.hidden) pauseMenu(); });
addEventListener('blur', pauseMenu);
addEventListener('keydown', e => { if (e.code === 'Escape') pauseMenu(); });

let accumulator = 0, slow = 0, last = performance.now(), noticeTimer = 0;
function notice(text: string, kind: string, ms = 700): void {
  const el = $('notice'); el.textContent = text; el.className = kind; clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { el.className = ''; el.textContent = ''; }, ms);
}

function react(e: GameEvent): void {
  sound.play(e);
  const at = 'x' in e ? new THREE.Vector3(e.x, 1.25, e.z) : new THREE.Vector3();
  switch (e.type) {
    case 'hit': {
      const body = e.on === 'player' ? stage.player : stage.boss; body.hurt();
      const heavy = e.damage > 30;
      stage.burst(at, heavy ? 26 : 12, heavy ? 7 : 5, heavy ? 40 : 14);
      stage.impact(e.on === 'player' ? 1.4 : heavy ? 1.3 : 0.55, heavy ? 1 : 0.3);
      controls.rumble(e.on === 'player' ? 0.9 : 0.4, 0.4, heavy ? 180 : 90);
      if (e.attack === 'deathblow') { slow = 450; stage.burst(at, 60, 9, 90); }
      if (e.on === 'player') { $('hurt').classList.remove('on'); void $('hurt').offsetWidth; $('hurt').classList.add('on'); }
      break;
    }
    case 'guard': stage.burst(at, 8, 4, 10); stage.impact(0.4); controls.rumble(0.2, 0.5, 60); break;
    case 'parry': {
      stage.player.deflect(e.perfect); stage.boss.repelled(e.perfect);
      // 칼이 실제로 만나는 높이에서 터뜨린다.
      const hit = at.clone().setY(1.35);
      stage.clash(hit, e.perfect ? 1 : 0.4);
      stage.burst(hit, e.perfect ? 90 : 18, e.perfect ? 11 : 5, e.perfect ? 160 : 30);
      stage.impact(e.perfect ? 1.1 : 0.4, e.perfect ? 1 : 0.15);
      controls.rumble(e.perfect ? 0.8 : 0.3, 1, e.perfect ? 160 : 70);
      if (e.perfect) {
        slow = 170;
        notice(e.streak > 1 ? `완벽 ×${e.streak}` : '완벽', 'gold', 600);
        const bar = $('bpo').parentElement!; bar.classList.remove('pulse'); void bar.offsetWidth; bar.classList.add('pulse');
      }
      break;
    }
    case 'broken': stage.impact(1.6, 1); stage.burst(at, 50, 8, 80); notice(e.who === 'boss' ? '자세 붕괴! 공격해서 마무리' : '자세가 무너졌다', e.who === 'boss' ? 'gold' : 'red', 1500); break;
    case 'telegraph': if (e.perilous) notice('회피!', 'red', 800); break;
    case 'evade': notice('회피 성공', 'blue', 500); break;
    case 'phase': stage.impact(1.8, 0); break;
    case 'end': {
      slow = 900; const w = world;
      setTimeout(() => {
        if (world !== w) return;
        const s = w.stats, t = Math.round(w.time / 1000);
        pause(e.won ? '승리' : '쓰러졌습니다', `${Math.floor(t / 60)}분 ${t % 60}초 · 패링 ${s.parries}회(완벽 ${s.perfects}) · 피격 ${s.hitsTaken}회` + (e.won ? '' : ` · 보스 체력 ${Math.ceil(w.boss.hp / BOSS.hp * 100)}% 남음`), '다시 도전');
      }, 1700);
    }
  }
}

function hud(): void {
  const w = world, scale = (id: string, v: number) => { $(id).style.transform = `scaleX(${Math.max(0, v)})`; };
  scale('php', w.player.hp / PLAYER.hp); scale('ppo', w.player.posture / PLAYER.posture);
  scale('bhp', w.boss.hp / BOSS.hp); scale('bpo', w.boss.posture / BOSS.posture);
  $('heals').textContent = `회복 ${w.heals}`;
  $('bossname').textContent = w.phase === 2 ? '재의 검객 · 격노' : '재의 검객';
}

function frame(now: number): void {
  const dt = Math.min(100, now - last); last = now;
  const move = controls.poll(dt);
  let frozen = !playing;
  if (playing) {
    if (controls.toggleLock) { stage.lockOn = !stage.lockOn; controls.toggleLock = false; }
    if (!stage.lockOn) { stage.yaw -= controls.lookX; stage.pitch = Math.min(1.2, Math.max(-0.2, stage.pitch + controls.lookY)); }
    controls.lookX = controls.lookY = 0;
    // 역경직이 끝난 뒤부터 느린 화면을 센다.
    if (world.hitstop <= 0) slow = Math.max(0, slow - dt);
    const scaled = dt * settings.speed / 100 * (slow > 0 && world.hitstop <= 0 ? 0.35 : 1);
    accumulator += scaled;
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
    const b = world.boss;
    stage.boss.danger(b.state === 'attack' && b.attack === 'sweep');
    stage.render(world, slow > 0 ? dt * 0.35 : dt, frozen, now);
  } else stage.render(world, dt, world.time > 0, now);
  hud();
  requestAnimationFrame(frame);
}
requestAnimationFrame(t => { last = t; frame(t); });

// 자동 화면 검사에서만 쓰는 통로 (개발 서버 전용)
if (import.meta.env.DEV) Object.assign(window, { debug: { stage, get world() { return world; }, set world(w: World) { world = w; } } });
