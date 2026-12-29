import test from 'node:test';
import assert from 'node:assert/strict';
import { Quaternion, Vector3 } from 'three';
import { CLIPS, Smoother, makePose } from '../dev/rider-demo.ts';
import type { RiderPose, RideState } from '../src/view/contracts.ts';
import { legCheck, legGap } from '../dev/leg-check.ts';
import { BONES, COUNT, I, REST, RiderSolver, SOLE, halfWidth } from '../src/view/rider-solver.ts';

/** 한 동작을 정한 프레임 수로 돌린다. */
function play(name: string, fps: number, each: (s: RiderSolver, p: RiderPose, t: number) => void, length = CLIPS[name].length): RiderSolver {
  const s = new RiderSolver(), p = makePose(), q = new Smoother(), n = Math.round(length * fps);
  for (let i = 0; i <= n; i++) { const t = Math.min(i / fps, CLIPS[name].length - 1e-6); CLIPS[name].at(p, t); q.apply(p, i ? 1 / fps : 0); s.update(p, 1 / fps); each(s, p, t); }
  return s;
}
const check = (s: RiderSolver, where: string) => { for (let i = 0; i < COUNT; i++) { const p = s.pos[i], q = s.rot[i]; assert.ok(p.length() < 4 && Math.abs(q.length() - 1) < 1e-3, `${where}: ${BONES[i]} ${p.toArray()} ${q.toArray()}`); } for (const p of s.leash.at) assert.ok(p.length() < 5, `${where}: 리쉬 ${p.toArray()}`); };

test('모든 동작이 30, 60, 120fps에서 유한하고 회전은 단위 길이다', () => { for (const n in CLIPS) for (const f of [30, 60, 120]) play(n, f, (s, _, t) => check(s, `${n} ${f}fps ${t.toFixed(2)}초`)); });

test('타는 동안 두 발바닥은 데크에 붙어 있다', () => {
  const at = new Vector3(); let worst = 0;
  for (const n of ['서기', '바텀 턴', '탑 턴', '컷백', '펌핑', '배럴', '에어', '착지', '휘청']) play(n, 60, (s, p, t) => {
    if (t < 0.3) return;
    for (const side of [0, 1] as const) for (const k of ['ball', 'tip'] as const) { // 뒤꿈치는 들릴 수 있으므로 앞꿈치와 발끝을 본다
      s.soleOnBoard(side, SOLE[side][k], at); const gap = at.y - RiderSolver.surface(at.x); if (k === 'ball') { worst = Math.max(worst, Math.abs(gap)); assert.ok(Math.abs(gap) < 0.012, `${n} ${t.toFixed(2)}초 ${side ? '뒷발' : '앞발'} 앞꿈치가 ${(gap * 1000).toFixed(1)}mm`); } assert.ok(gap < 0.09 && Math.abs(at.z) < halfWidth(at.x) + 0.02, `${n} ${k}가 데크 밖 ${at.toArray()}`);
    }
    void p;
  });
  console.log(`앞꿈치 최대 오차 ${(worst * 1000).toFixed(1)}mm`);
});

test('팔다리 길이는 변하지 않고 손발은 관절에 이어져 있다', () => {
  for (const n in CLIPS) play(n, 60, (s, _, t) => { for (const side of 'LR') for (const [a, b] of [['upper', 'fore'], ['fore', 'hand'], ['thigh', 'shin'], ['shin', 'foot']]) { const i = I[a + side], j = I[b + side], want = REST[i].distanceTo(REST[j]), got = s.pos[i].distanceTo(s.pos[j]); assert.ok(Math.abs(got - want) < 0.006, `${n} ${t.toFixed(2)}초 ${a}${side}: ${got.toFixed(4)} / ${want.toFixed(4)}`); } });
});

test('프레임 수가 달라도 같은 자세가 나온다', () => {
  for (const n of ['바텀 턴', '탑 턴', '배럴', '에어', '일어서기', '넘어짐']) for (const t of [0.5, 1, 1.5]) {
    const r = [30, 60, 120].map(f => play(n, f, () => {}, t)); for (const s of r.slice(0, 2)) for (const b of ['hips', 'head', 'handL', 'handR', 'footL', 'footR']) { const d = s.pos[I[b]].distanceTo(r[2].pos[I[b]]); assert.ok(d < 0.10, `${n} ${t}초 ${b}: ${(d * 100).toFixed(1)}cm`); }
  }
});

test('상태가 갑자기 바뀌어도 몸이 튀지 않는다', () => {
  const states: RideState[] = ['paddle', 'popup', 'ride', 'air', 'wipeout', 'done']; let far = 0, who = ''; const real = ['paddle→popup', 'popup→ride', 'ride→air', 'air→ride', 'ride→wipeout', 'air→wipeout', 'popup→wipeout', 'wipeout→done', 'ride→done'];
  for (const a of states) for (const b of states) if (a !== b) {
    const s = new RiderSolver(), p = makePose(), old = REST.map(() => new Vector3()); p.state = a; for (let i = 0; i < 60; i++) { p.t = i / 60; s.update(p, 1 / 60); }
    p.state = b; for (let i = 0; i < 90; i++) { s.pos.forEach((v, k) => old[k].copy(v)); p.t = i / 60; s.update(p, 1 / 60); check(s, `${a}→${b}`);
      for (const n of ['hips', 'chest', 'head', 'handL', 'handR', 'footL', 'footR']) { const d = s.pos[I[n]].distanceTo(old[I[n]]); assert.ok(d < 0.42, `${a}→${b} ${n}: ${d}`); if (d > far && real.includes(`${a}→${b}`)) { far = d; who = `${a}→${b} ${n} ${i}프레임`; } } }
  }
  console.log(`한 프레임 최대 이동 ${(far * 100).toFixed(1)}cm (${who})`); assert.ok(far < 0.28, who);
});

test('잘못된 값이 들어와도 회복한다', () => {
  const s = new RiderSolver(), p = makePose(); for (let i = 0; i < 20; i++) s.update(p, 1 / 60);
  p.lean = NaN; p.wobble = Infinity; p.position.x = NaN; p.quaternion.set(0, 0, 0, 0); p.wall.set(NaN, 0, 0); p.touch = 1; s.update(p, NaN); s.update(p, 1 / 60); Object.assign(p, makePose()); for (let i = 0; i < 60; i++) s.update(p, 1 / 60); check(s, '회복');
});

test('다리는 사람의 관절처럼 움직인다', () => {
  // 무릎뼈가 발끝을 따라가고, 넓적다리가 골반에서 비틀리지 않고, 두 다리가 겹치지 않는다
  let track = 0, twist = 0, gap = 9;
  for (const n of ['서기', '바텀 턴', '탑 턴', '컷백', '펌핑', '배럴', '에어', '착지', '휘청', '완주']) play(n, 60, (s, _, t) => {
    for (const side of [0, 1] as const) { const c = legCheck(s, side), who = `${n} ${t.toFixed(2)}초 ${side ? '뒷다리' : '앞다리'}`; track = Math.max(track, Math.abs(c.track)); twist = Math.max(twist, Math.abs(c.twist)); assert.ok(Math.abs(c.track) < 26, `${who}: 무릎이 발끝에서 ${c.track.toFixed(0)}도 어긋남`); assert.ok(Math.abs(c.twist) < 55, `${who}: 넓적다리가 ${c.twist.toFixed(0)}도 비틀림`); assert.ok(c.flex > 5 && c.flex < 150, `${who}: 무릎 ${c.flex.toFixed(0)}도`); }
    const g = legGap(s); gap = Math.min(gap, g); assert.ok(g > 0.17, `${n} ${t.toFixed(2)}초: 두 다리 간격 ${(g * 100).toFixed(0)}cm`);
  });
  console.log(`무릎 어긋남 최대 ${track.toFixed(0)}도, 넓적다리 비틀림 최대 ${twist.toFixed(0)}도, 다리 간격 최소 ${(gap * 100).toFixed(0)}cm`);
});

test('노즈에서는 발가락을 걸고, 걸을 때 발이 데크를 뚫거나 벗어나지 않는다', () => {
  const at = new Vector3(); let low = 9, gap = 9, tip = 0;
  play('노즈', 60, (s, p, t) => {
    for (const side of [0, 1] as const) {
      const c = legCheck(s, side), who = `${t.toFixed(2)}초 ${side ? '뒷다리' : '앞다리'}`; assert.ok(Math.abs(c.track) < 26 && Math.abs(c.twist) < 60 && c.flex < 150, `${who}: ${JSON.stringify(c)}`);
      s.soleOnBoard(side, SOLE[side].ball, at); const h = at.y - RiderSolver.surface(at.x); low = Math.min(low, h); assert.ok(h > -0.012 && Math.abs(at.z) < halfWidth(at.x) + 0.05, `${who}: 앞꿈치 ${at.toArray()}`);
      if (p.nose === 1 && t > 2 && (side === 0 || p.ten === 1 && t > 3.9)) { s.soleOnBoard(side, SOLE[side].tip, at); tip = Math.max(tip, at.x); assert.ok(at.x > 0.89 && at.x < 0.97, `${who}: 발끝 ${at.x.toFixed(3)}`); }
    }
    gap = Math.min(gap, legGap(s));
  });
  assert.ok(gap > 0.09, `두 다리 간격 ${(gap * 100).toFixed(1)}cm`); console.log(`노즈: 앞꿈치 최저 ${(low * 1000).toFixed(1)}mm, 다리 간격 최소 ${(gap * 100).toFixed(1)}cm, 발끝 ${tip.toFixed(3)}m(노즈 끝 0.925)`);
});

test('일어서는 동안 무릎이 데크를 짚지 않는다', () => {
  let low = 9; play('일어서기', 60, (s, _, t) => { if (t < 0.24) return; for (const n of 'LR') { const p = s.pos[I['shin' + n]].clone().sub(s.boardPos).applyQuaternion(s.boardQuat.clone().invert()), h = p.y - RiderSolver.surface(p.x); low = Math.min(low, h); assert.ok(h > 0.07, `${t.toFixed(2)}초 ${n} 무릎 높이 ${(h * 100).toFixed(0)}cm`); } }); console.log(`무릎의 가장 낮은 높이 ${(low * 100).toFixed(0)}cm`);
});
