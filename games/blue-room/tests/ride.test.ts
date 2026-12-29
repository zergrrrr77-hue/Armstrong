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
test('모든 기술이 실제로 나온다', () => { const seen = new Set<string>(); for (let i = 0; i < 30; i++) for (const m of run(i % 3, i % 3, surfer(.3 + (i % 7) / 10, seeded(i))).log) seen.add(m.move); for (const m of ['bottom', 'snap', 'cutback', 'barrel', 'air', 'exit']) assert.ok(seen.has(m), m); });
