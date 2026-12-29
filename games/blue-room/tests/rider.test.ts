import test from 'node:test';
import assert from 'node:assert/strict';
import { Quaternion, Vector3 } from 'three';
import { CLIPS, Smoother, makePose } from '../dev/rider-demo.ts';
import type { RiderPose, RideState } from '../src/view/contracts.ts';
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
