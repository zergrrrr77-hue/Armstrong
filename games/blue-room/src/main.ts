import { Sound } from './audio.ts';
import { Thumb } from './input.ts';
import { Ride } from './sim/ride.ts';
import type { RideEvent } from './sim/ride.ts';
import { NOSE, SPOTS, STEP } from './sim/tuning.ts';
import type { SpotSpec } from './sim/tuning.ts';
import { Wave, clamp } from './sim/wave.ts';
import type { SectionKind } from './sim/wave.ts';
import type { Cue } from './view/contracts.ts';
import { loadRider } from './view/rider.ts';
import { Stage } from './view/stage.ts';

type Screen = 'load' | 'title' | 'ride' | 'wave' | 'end' | 'rest';
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const frame = $('frame'), sound = new Sound(), thumb = new Thumb(frame, $('stick')), stage = new Stage($<HTMLCanvasElement>('sea'));

// ---- 저장
interface Save { best: Record<string, number>; taught: number; fx: number; music: number; easy: boolean; buzz: boolean; nosed: boolean }
const save: Save = { best: {}, taught: 0, fx: 80, music: 60, easy: false, buzz: true, nosed: false };
try { Object.assign(save, JSON.parse(localStorage.getItem('blue-room') ?? '{}')); } catch { /* 저장이 막힌 곳 */ }
const store = () => { try { localStorage.setItem('blue-room', JSON.stringify(save)); } catch { /* 저장이 막힌 곳 */ } };
const buzz = (p: number | number[]) => { if (save.buzz) try { navigator.vibrate?.(p); } catch { /* 진동이 없는 기기 */ } };

// ---- 상태
let screen: Screen = 'load', back: Screen = 'title', spot: SpotSpec = SPOTS[0], heat: number[] = [], number = 0, ride = demo(), slow = 1, freeze = 0, acc = 0, last = 0, shown = 0, ended = 0, wet = 0, sunk = 0, lesson = 0, lessonTime = 0, lessonUp = 0, ahead: unknown = null;
const text = (id: string, v: string) => { const e = $(id); if (e.textContent !== v) e.textContent = v; };
function demo(): Ride { const r = new Ride(new Wave({ height: 3.3, pace: .9, hollow: 1, sections: [['takeoff', 10], ['barrel', 2400], ['close', 40]] })); r.state = 'ride'; r.speed = 8; return r; }
function show(s: Screen): void { screen = s; frame.dataset.screen = s; thumb.enabled = s === 'ride'; if (s !== 'ride') thumb.release(); }
const dark = (fn: () => void) => { $('dark').classList.remove('off'); setTimeout(() => { fn(); requestAnimationFrame(() => $('dark').classList.add('off')); }, 420); };

// ---- 처음 화면
const open = (s: SpotSpec) => { const i = SPOTS.indexOf(s); return !i || (save.best[SPOTS[i - 1].id] ?? 0) >= s.goal; };
function pick(s: SpotSpec, load = true): void {
  spot = s; $('spots').replaceChildren(...SPOTS.map(q => { const b = document.createElement('button'), n = document.createElement('small'); b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', String(q === s)); b.textContent = q.name; n.textContent = !open(q) ? '잠김' : save.best[q.id] ? `최고 ${save.best[q.id].toFixed(1)}` : '첫 도전'; if (!open(q)) b.dataset.lock = ''; b.append(n); b.onclick = () => { if (q === spot) return; sound.play('ui'); dark(() => pick(q)); }; return b; }));
  text('spotline', open(s) ? s.line : `${SPOTS[SPOTS.indexOf(s) - 1].name}에서 ${s.goal}점을 넘으면 열립니다.`); $<HTMLButtonElement>('go').disabled = !open(s); $('go').style.opacity = open(s) ? '1' : '.45'; if (load) { stage.setSpot(s.id); sound.setSpot(s.id); }
}
function title(): void { ride = demo(); stage.begin(); stage.setShot('title'); pick(spot); sound.setMusic('title'); show('title'); }

// ---- 경기
function start(): void { heat = []; number = 0; paddle(); }
function paddle(): void {
  const w = spot.waves[number], e = save.easy; ride = new Ride(new Wave(e ? { ...w, pace: w.pace * .92 } : w), e ? 1.8 : 1.15); stage.begin(); stage.setShot('ride'); shown = 0; slow = 1; freeze = 0; ended = 0; ahead = null; lesson = save.taught ? 9 : 0; lessonTime = lessonUp = 0;
  [...$('waves').children].forEach((li, i) => { li.textContent = heat[i] !== undefined ? heat[i].toFixed(1) : i === number ? '타는 중' : '–'; li.className = i === number ? 'now' : ''; }); $('move').style.opacity = '0'; $('coach').classList.remove('on'); sound.setMusic('ride'); sound.play('start'); show('ride');
}
const AHEAD: Partial<Record<SectionKind, [string, string]>> = { wall: ['노즈라이딩', '빠르게 두 번 누르고 버티세요'], barrel: ['배럴', '벽 가운데에서 뒤로 당기세요'], ramp: ['도약대', '아래에서 왼쪽으로 치솟으세요'], fat: ['느린 구간', '오른쪽 아래로 컷백'], fast: ['빠른 구간', '위로 밀어 달리세요'], close: ['끝', '앞으로 빠져나가세요'] };
const HAPTIC: Partial<Record<Cue, number | number[]>> = { popup: 15, spray: 12, launch: 20, land: 35, landHard: [30, 40, 50], grab: 14, tubeIn: 25, tubeOut: [20, 30, 45], wobble: 40, wipeout: [70, 40, 90], best: [20, 40, 20, 40, 60] };
function handle(e: RideEvent): void {
  if (e.type === 'cue') {
    sound.play(e.cue, e.power, e.step); const h = HAPTIC[e.cue]; if (h) buzz(h);
    if (e.cue === 'land') { freeze = .045; stage.shake += 1.6; stage.kick = 1; stage.burst(ride, 70, 4.5); } else if (e.cue === 'landHard') { stage.shake += 2.6; stage.burst(ride, 60, 3.5); }
    else if (e.cue === 'launch') { stage.kick = .7; stage.burst(ride, 46, 3.2); } else if (e.cue === 'spray') { freeze = .03 * e.power; stage.shake += e.power; stage.burst(ride, Math.round(50 * e.power), 5.2 * e.power + 1); }
    else if (e.cue === 'tubeOut') { stage.spit(ride, 46); stage.kick = 1.3; stage.shake += 1.5; wet = .8; } else if (e.cue === 'tubeIn') wet = .45; else if (e.cue === 'wipeout') { try { $('ahead').getAnimations().forEach(a => a.cancel()); } catch { /* 오래된 브라우저 */ } freeze = .07; stage.shake += 4; wet = 1.1; } else if (e.cue === 'wobble') stage.shake += 1.2;
  } else if (e.type === 'move') {
    if (e.move === 'nose' && !save.nosed && !ride.cause) { save.nosed = true; store(); }
    const m = $('move'); m.children[0].textContent = e.label; m.children[1].textContent = `+${e.points.toFixed(1)}${e.repeat > 1 ? '  반복 감점' : e.step > 2 ? `  연속 ${e.step}` : ''}`; try { m.getAnimations().forEach(a => a.cancel()); m.animate([{ opacity: 0, transform: 'scale(.7)' }, { opacity: 1, transform: 'scale(1.08)', offset: .1 }, { opacity: 1, transform: 'none', offset: .18 }, { opacity: 1, offset: .75 }, { opacity: 0 }], { duration: 1500, easing: 'ease-out' }); } catch { /* 오래된 브라우저 */ }
  } else { ended = e.clean ? 1.5 : .05; stage.setShot('end'); $('tube').classList.remove('on'); }
}
/** 처음 타는 사람에게 필요한 순간에만 알려 준다. */
function teach(dt: number): void {
  let line = ''; slow = 1;
  if (lesson < 9 && ride.state !== 'air' && ride.state !== 'wipeout') { lessonTime += dt;
    if (lesson === 0) { line = '화면을 누른 채로 계세요'; if (ride.state === 'ride') { lesson = 1; lessonTime = 0; } }
    else if (lesson === 1) { line = '왼쪽으로 밀면 벽을 오릅니다'; slow = .55; if (thumb.x < -.45) lessonUp += dt; if (lessonUp > .35) { lesson = 2; lessonTime = lessonUp = 0; } }
    else if (lesson === 2) { line = '오른쪽으로 밀면 내려가며 빨라집니다'; slow = .6; if (thumb.x > .45) lessonUp += dt; if (lessonUp > .35) { lesson = 3; lessonTime = 0; } }
    else if (lesson === 3) { line = '내려갔다 올라가 꼭대기에서 꺾으면 점수'; if (lessonTime > 4.5 || ride.log.some(m => m.move === 'snap')) { lesson = 4; lessonTime = 0; } }
    else if (lesson === 4) { line = lessonTime < 4 ? '부서지는 물에 가까울수록 빠르고 점수가 높습니다' : ''; if (lessonTime > 4) { lesson = 9; save.taught = 1; store(); } } }
  if (lesson >= 9 && ride.state === 'air' && (save.taught < 4)) { line = '좌우로 밀면 회전, 손을 떼면 착지'; if (ride.air.t < dt * 1.5) { save.taught++; store(); } }
  // 노즈라이딩은 할 수 있는 자리에서만 알려 주고, 한 번 해내면 그만둔다
  if (lesson >= 9 && !line && !save.nosed && ride.state === 'ride') {
    if (ride.nose > .05) line = ride.noseTime > 1.6 || ride.local.d < 2.6 ? '손을 떼면 뒤로 걸어 돌아옵니다' : '좌우로 밀어 벽 가운데를 지키세요';
    else if (ride.tube < .2 && ride.local.d > NOSE.near + 1 && ride.local.d < NOSE.far - 1 && ride.wave.sectionAt(ride.x + 4).kind === 'wall') line = '빠르게 두 번 누르고 버티면 노즈로 걸어갑니다';
  }
  $('coach').classList.toggle('on', !!line); if (line) text('coach', line);
}
function hud(dt: number): void {
  shown += (ride.score - shown) * (1 - Math.exp(-7 * dt)); text('score', shown.toFixed(1)); ($('flow').firstElementChild as HTMLElement).style.transform = `scaleX(${ride.flow.toFixed(2)})`;
  const inside = ride.tubeTime > .25, hung = !inside && ride.noseTime > .1; $('tube').classList.toggle('on', inside || hung); if (inside || hung) { $('tube').children[0].textContent = (inside ? ride.tubeTime : ride.noseTime).toFixed(1); $('tube').children[1].textContent = inside ? '배럴' : ride.noseLabel; }
  const danger = ride.state === 'ride' && ride.tube < .4 ? clamp((1.2 - ride.local.d) / 3.2) : ride.tube > .4 ? clamp((-3.9 - ride.local.d) / 1.3) : 0; $('near').style.opacity = (Math.max(danger, ride.nose > .5 ? clamp((ride.wobble - .15) * 1.6) : 0) * .75).toFixed(2);
  const s = ride.wave.sectionAt(ride.x + 13); if (s !== ahead && ride.state !== 'paddle') { ahead = s; const a = AHEAD[s.kind], el = $('ahead'); if (a && lesson >= 4) { el.innerHTML = `${a[0]}<small>${a[1]}</small>`; try { el.animate([{ opacity: 0, transform: 'translateX(30px)' }, { opacity: 1, transform: 'none', offset: .1 }, { opacity: 1, offset: .85 }, { opacity: 0 }], { duration: 2300 }); } catch { /* 오래된 브라우저 */ } } }
}
function finish(): void {
  const s = Math.round(ride.score * 10) / 10; heat.push(s); text('cause', ride.cause || '끝까지 탔습니다'); text('wavescore', s.toFixed(1)); const sum = new Map<string, [number, number]>(); for (const m of ride.log) { const q = sum.get(m.label) ?? [0, 0]; sum.set(m.label, [q[0] + 1, q[1] + m.points]); }
  $('tally').replaceChildren(...[...sum].sort((a, b) => b[1][1] - a[1][1]).slice(0, 4).map(([k, [n, p]]) => { const li = document.createElement('li'), b = document.createElement('b'); li.textContent = n > 1 ? `${k} ${n}번` : k; b.textContent = `+${p.toFixed(1)}`; li.append(b); return li; }));
  text('next', number < 2 ? '다음 파도' : '결과 보기'); sound.setMusic('off'); show('wave');
}
function result(): void {
  const order = heat.map((_, i) => i).sort((a, b) => heat[b] - heat[a]), total = Math.round((heat[order[0]] + heat[order[1]]) * 10) / 10, old = save.best[spot.id] ?? 0, next = SPOTS[SPOTS.indexOf(spot) + 1], was = next && open(next);
  if (total > old) save.best[spot.id] = total; store(); $('total').innerHTML = `${total.toFixed(1)}<small>/ 20</small>`; text('verdict', total > old && old ? `새 기록입니다. 지난 최고는 ${old.toFixed(1)}` : total >= 18 ? '바다가 기억할 라이딩' : total >= 14 ? '결승에 오를 점수' : total >= 9 ? '좋은 파도를 골랐습니다' : '파도는 또 옵니다');
  $('sheet').replaceChildren(...heat.map((v, i) => { const d = document.createElement('div'); d.className = i === order[2] ? 'off' : ''; d.innerHTML = `<small>${i + 1}번 파도</small>${v.toFixed(1)}`; return d; })); text('unlock', next && !was && open(next) ? `새 장소가 열렸습니다: ${next.name}` : next && !open(next) ? `${next.goal}점을 넘으면 새 장소가 열립니다: ${next.name}` : '');
  sound.play('result'); sound.setMusic('result'); if (total > old) buzz([20, 40, 20, 40, 60]); show('end');
}

// ---- 단추
const tap = (id: string, fn: () => void) => { $(id).onclick = () => { sound.unlock(); sound.play('ui'); buzz(8); fn(); }; };
tap('go', () => { if (open(spot)) dark(start); }); tap('next', () => { if (screen !== 'wave') return; if (number < 2) dark(() => { number++; paddle(); }); else result(); }); tap('again', () => dark(start)); tap('home', () => dark(title));
const pause = () => { if (screen === 'rest' || screen === 'load') return; back = screen; $('quit').style.display = back === 'ride' ? '' : 'none'; $('rest').querySelector('h2')!.textContent = back === 'ride' ? '잠시 멈춤' : '설정'; text('resume', back === 'ride' ? '계속하기' : '닫기'); show('rest'); };
tap('pause', pause); tap('gear', pause); tap('resume', () => show(back)); tap('quit', () => dark(title));
for (const [id, key] of [['fx', 'fx'], ['music', 'music']] as const) { const e = $<HTMLInputElement>(id); e.value = String(save[key]); e.oninput = () => { save[key] = +e.value; sound.setVolume(save.fx / 100, save.music / 100); store(); }; }
for (const key of ['easy', 'buzz'] as const) { const e = $<HTMLInputElement>(key); e.checked = save[key]; e.onchange = () => { save[key] = e.checked; store(); }; }
addEventListener('pointerdown', () => sound.unlock(), { capture: true }); addEventListener('keydown', e => { sound.unlock(); if (e.key === 'Escape') { if (screen === 'ride') pause(); else if (screen === 'rest') show(back); } });
document.addEventListener('visibilitychange', () => { if (document.hidden && screen === 'ride') pause(); sound.suspend(document.hidden); last = 0; });

if (location.hash === '#hall') frame.classList.add('hall'); // 전시관 안에서는 돌아가기 단추 자리를 비운다

// ---- 매 장면
function tick(now: number): void {
  requestAnimationFrame(tick); const real = last ? now - last : 16; last = now; const dt = clamp(real / 1000, 0, .05);
  if (screen === 'rest') { sound.mix({ speed: 0, carve: 0, curl: 30, tube: 0, air: 0, under: 0 }); return; }
  stage.adapt(real); freeze -= dt; const pace = freeze > 0 ? .06 : slow * (ride.state === 'air' ? .84 : ride.state === 'wipeout' ? .62 : 1) * (screen === 'wave' || screen === 'end' ? .35 : 1), step = dt * pace;
  if (screen === 'ride') { acc += step; while (acc >= STEP) { acc -= STEP; ride.step(STEP, thumb); } for (const e of ride.events.splice(0)) handle(e); teach(dt); hud(dt); if (ended > 0 && (ended -= dt) <= 0) finish(); sound.setMusic(ended > 0 ? 'ride' : ride.flow > .55 ? 'flow' : 'ride'); }
  else if (screen === 'title') { ride.time += step; ride.x = ride.wave.peel(ride.time) - 1.5; ride.r = .34 + .05 * Math.sin(ride.time * .9); ride.heading = .04 * Math.cos(ride.time * .9); ride.wave.at(ride.x, ride.time, ride.local); ride.tube = 1; ride.speed = 7; glue(); if (ride.time > 260) ride.time = 1; }
  else { ride.time += step; ride.x += 7 * step; ride.wave.at(ride.x, ride.time, ride.local); glue(); }
  const under = (screen === 'ride' || screen === 'wave') && ride.cause && ride.local.d < 1.5 && (ride.state === 'wipeout' ? ride.t > .32 : ride.state === 'done') ? 1 : 0; sunk = under ? Math.min(1, sunk + dt * 4) : Math.max(0, sunk - dt * 5); stage.sunk = sunk;
  wet *= Math.exp(-1.9 * dt); $('wet').style.opacity = Math.min(1, wet).toFixed(2); stage.update(ride, step, now);
  sound.mix({ speed: screen === 'ride' ? ride.speed : 5, carve: screen === 'ride' ? stage.carve : 0, curl: Math.abs(ride.local.d), tube: screen === 'ride' ? ride.tube : .35, air: ride.state === 'air' ? 1 : 0, under: ride.state === 'wipeout' ? 1 : 0 });
}
const glue = () => ride.place();
(window as never as Record<string, unknown>).blue = { get ride() { return ride; }, get screen() { return screen; }, stage, thumb, save, show, finish, set spot(i: number) { spot = SPOTS[i]; } };
const bar = document.querySelector<HTMLElement>('#load .bar i')!; let a = 0, b = 0; const progress = () => { bar.style.width = `${(a * .7 + b * .3) * 100}%`; };
sound.setVolume(save.fx / 100, save.music / 100);
void Promise.all([loadRider(stage.renderer, (n, all = 1) => { a = n / all; progress(); }).then(r => stage.setRider(r)), sound.load(v => { b = v; progress(); }).catch(() => {})]).catch(e => { console.error(e); }).then(() => { title(); stage.renderer.compile(stage.scene, stage.camera); $('dark').classList.add('off'); requestAnimationFrame(tick); });
