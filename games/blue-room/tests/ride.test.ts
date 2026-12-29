import assert from 'node:assert/strict';
import test from 'node:test';
import { Ride } from '../src/sim/ride.ts';
import { SPOTS, STEP } from '../src/sim/tuning.ts';
import { D_MAX, D_MIN, Wave, profile, tubeOpen } from '../src/sim/wave.ts';
import type { Bot } from './bots.ts';
import { idle, mash, seeded, straight, surfer } from './bots.ts';
const run = (spot: number, wave: number, bot: Bot, check?: (r: Ride) => void) => { const r = new Ride(new Wave(SPOTS[spot].waves[wave]), 1.15); while (r.state !== 'done' && r.time < 90) { r.step(STEP, bot(r, STEP)); check?.(r); } return r; };
const mean = (spot: number, make: (s: number) => Bot, n = 24) => { let s = 0; for (let i = 0; i < n; i++) s += run(spot, i % 3, make(i * 31 + 2)).score; return s / n; };

test('파도 표면은 어디서나 끊기지 않는다', () => { const p = { z: 0, y: 0 }, q = { z: 0, y: 0 }; for (const h of [0, .5, 1]) for (let d = D_MIN; d < D_MAX; d += .1) for (let v = 0; v <= 1; v += .02) { profile(d, v, h, p); profile(d + .1, v, h, q); assert.ok(Number.isFinite(p.z + p.y)); assert.ok(Math.hypot(p.z - q.z, p.y - q.y) < .2, `d=${d} v=${v}`); } });
test('배럴은 속이 빈 파도에서만 열린다', () => { assert.ok(tubeOpen({ d: -3, height: 3, hollow: 1 }) > .95); assert.equal(tubeOpen({ d: -3, height: 3, hollow: .3 }), 0); assert.equal(tubeOpen({ d: 6, height: 3, hollow: 1 }), 0); });
test('같은 입력은 같은 결과를 낸다', () => { const a = run(1, 1, surfer(.7, seeded(9))), b = run(1, 1, surfer(.7, seeded(9))); assert.equal(a.total, b.total); assert.equal(a.x, b.x); });
test('마구 문질러도 값이 깨지지 않고 반드시 끝난다', () => { for (let i = 0; i < 40; i++) { const r = run(i % 3, i % 3, mash(seeded(i)), q => assert.ok(Number.isFinite(q.x + q.y + q.z + q.speed + q.heading + q.total))); assert.equal(r.state, 'done'); } });
test('손을 떼거나 앞으로만 가면 점수가 거의 없다', () => { for (let s = 0; s < 3; s++) { assert.ok(mean(s, () => idle, 3) < 1.5); assert.ok(mean(s, () => straight, 3) < 1.5); } });
test('잘 탈수록 점수가 높다', () => { for (let s = 0; s < 3; s++) { const a = mean(s, q => mash(seeded(q))), b = mean(s, q => surfer(.5, seeded(q))), c = mean(s, q => surfer(.95, seeded(q))); assert.ok(a + 1 < b, `${a} ${b}`); assert.ok(b < c, `${b} ${c}`); assert.ok(c > 6 && c < 9, `${c}`); } });
test('모든 기술이 실제로 나온다', () => { const seen = new Set<string>(); for (let i = 0; i < 30; i++) for (const m of run(i % 3, i % 3, surfer(.3 + (i % 7) / 10, seeded(i))).log) seen.add(m.move); for (const m of ['bottom', 'snap', 'cutback', 'barrel', 'air', 'nose', 'exit']) assert.ok(seen.has(m), m); });

/** 긴 벽에서 노즈로 걸어간다. leave: 물이 이만큼 따라오면 손을 뗀다 */
const nose = (leave: number, steer: (r: Ride) => number, ten = 0) => { const r = new Ride(new Wave({ height: 3, pace: .95, hollow: .9, sections: [['takeoff', 20], ['wall', 400], ['close', 40]] })); r.state = 'ride'; r.time = 8; r.x = r.wave.peel(8) + 6.2; r.r = .5; r.speed = 8; r.place(); let off = false; while (r.time < 24 && r.state === 'ride' && !(off && r.nose === 0)) { off ||= r.local.d < leave; r.step(STEP, off ? { x: 0, y: 0, held: false } : { x: steer(r), y: ten, held: true, step: true }); } return r; };
const keep = (r: Ride) => (r.r - .54) * 2.5;
test('노즈라이딩은 물이 가까울 때까지 버틸수록 높고, 늦으면 잃는다', () => {
  const early = nose(5, keep), late = nose(1.5, keep), ten = nose(1.5, keep, 1), greedy = nose(-9, keep, 1); assert.equal(early.log[0].label, '행 파이브'); assert.equal(ten.log[0].label, '행 텐');
  assert.ok(early.total * 1.5 < late.total && late.total < ten.total, `${early.total} ${late.total} ${ten.total}`); assert.equal(greedy.state, 'wipeout'); assert.ok(greedy.total < ten.total * .6); });
test('노즈에서 높이를 놓치면 물에 박힌다', () => { const r = nose(-9, r => r.nose > 0 ? -.7 : 0); assert.equal(r.cause, '노즈가 물에 박혔습니다'); });
test('두 번 눌러 바로 꺾으면 턴이지 걷기가 아니다', () => { const r = nose(-9, () => -1); assert.equal(r.noseTime, 0); assert.ok(!r.log.some(m => m.move === 'nose')); });
test('놀라서 엄지를 끝까지 밀면 넘어지지 않고 걸어 돌아온다', () => { for (const x of [-1, 1]) { const r = new Ride(new Wave(SPOTS[0].waves[0])); r.state = 'ride'; r.time = 8; r.x = r.wave.peel(8) + 5; r.r = .5; r.speed = 8; r.place(); let t = 0; while (t < 4 && (t < 1.2 || r.nose > 0)) { r.step(STEP, { x: t < 1.2 ? 0 : x, y: 0, held: true, step: true }); t += STEP; } assert.equal(r.state, 'ride'); assert.ok(t > 1.3 && r.nose === 0, `${x} ${t}`); } });
test('두 번 누르지 않으면 노즈로 가지 않는다', () => { for (let i = 0; i < 9; i++) run(i % 3, i % 3, mash(seeded(i)), r => assert.equal(r.nose, 0)); });
