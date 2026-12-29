import test from 'node:test';
import assert from 'node:assert/strict';
import { ATTACKS, PLAYER } from '../src/sim/tuning.ts';
import type { AttackId } from '../src/sim/tuning.ts';
import { World } from '../src/sim/world.ts';
import { Body } from '../src/view/body.ts';
import { Cloth } from '../src/view/cloth.ts';
import { RIGS } from '../src/view/warrior-rig.ts';

/** 실제 전투를 돌리며 두 몸과 천을 함께 갱신한다. */
function fight(fps: number, seconds: number, each: (body: Body, cloth: Cloth, dt: number) => void): void {
  const w = new World(3), a = [new Body('player'), new Body('boss')], c = a.map(b => new Cloth(b, RIGS[b.kind].cloth)), dt = 1000 / fps; let left = 0;
  for (let i = 0; i < seconds * fps; i++) {
    const t = i * dt; let first = true; // 달리고, 피하고, 베고, 막는다.
    for (left += dt; left >= 5; left -= 5) { w.step(5, { x: Math.sin(t / 700), z: Math.cos(t / 900), guard: t % 5000 > 4200, lockOn: true, pressed: first && i % Math.round(fps * 0.7) === 0 ? [(['light', 'dodge', 'heavy', 'light', 'parry'] as const)[Math.floor(t / 700) % 5]] : [] }); first = false; w.player.hp = Math.max(w.player.hp, 60); w.events.length = 0; }
    const frame = w.hitstop > 0 ? dt * 0.04 : dt; [w.player, w.boss].forEach((f, k) => { a[k].update(f, frame, t); c[k].update(frame); each(a[k], c[k], frame); });
  }
}
test('천은 30~144fps와 역경직에서 터지지 않는다', () => {
  for (const fps of [30, 60, 144]) fight(fps, 25, (b, c) => {
    for (let i = 0; i < c.positions.length; i += 3) {
      const d = Math.hypot(c.positions[i] - b.base.x, c.positions[i + 2] - b.base.z);
      if (!(d < 2.2 * b.scale && c.positions[i + 1] > -0.06 && c.positions[i + 1] < 3.2 + b.base.y)) assert.fail(`${fps}fps ${b.kind}: 천이 몸에서 ${d.toFixed(2)}m, 높이 ${c.positions[i + 1].toFixed(2)}m`);
    }
  });
});
test('관절은 팔다리 길이를 지키고 칼끝은 바닥을 뚫지 않는다', () => {
  fight(60, 40, b => {
    const id = (n: string) => ['clavL', 'pauldL', 'upperL', 'elbowL', 'foreL', 'wristL', 'handL', 'tassetL', 'thighL', 'kneeL', 'shinL', 'footL', 'toeL'].indexOf(n) + 5;
    for (const [p, q] of [['upperL', 'foreL'], ['foreL', 'handL'], ['thighL', 'shinL'], ['shinL', 'footL']]) for (const side of [0, 13]) {
      const i = id(p) + side, j = id(q) + side, want = b.rest[i].distanceTo(b.rest[j]) * b.scale, got = b.pos[i].distanceTo(b.pos[j]); assert.ok(Math.abs(got - want) < 0.012, `${b.kind} ${p}: ${got.toFixed(3)} / ${want.toFixed(3)}`);
    }
    assert.ok(b.tip.y > -0.02, `칼끝 ${b.tip.y}`);
  });
});
test('디딘 발은 미끄러지지 않는다', () => {
  for (const [kind, v] of [['player', PLAYER.run], ['player', 2], ['boss', 2], ['boss', 4.6]] as const) for (const a of [0, Math.PI / 2, Math.PI]) {
    const b = new Body(kind), f = new World(1).player, foot = 5 + 12; f.x = f.z = f.yaw = 0; f.state = 'move'; let slide = 0, down = 0; const last = { x: 0, z: 0, y: 1 };
    for (let i = 0; i < 300; i++) { f.vx = Math.sin(a) * v; f.vz = Math.cos(a) * v; f.x += f.vx / 60; f.z += f.vz / 60; b.update(f, 1000 / 60, i * 16.7); const p = b.pos[foot], low = p.y < b.rest[foot].y * b.scale + 0.012; if (i > 90 && low && last.y < b.rest[foot].y * b.scale + 0.012) { slide += Math.hypot(p.x - last.x, p.z - last.z); down++; } last.x = p.x; last.y = p.y; last.z = p.z; }
    assert.ok(down > 20 && slide / down * 60 < v * 0.22, `${kind} ${v}m/s 방향 ${a.toFixed(1)}: 디딘 동안 ${(slide / down * 60).toFixed(2)}m/s (${down}프레임)`);
  }
});
test('판정 동안 칼끝은 상대 쪽에 있다', () => {
  for (const id of Object.keys(ATTACKS) as AttackId[]) {
    const mine = ['light1', 'light2', 'light3', 'heavy', 'riposte', 'deathblow'].includes(id), b = new Body(mine ? 'player' : 'boss'), f = new World(1).player, a = ATTACKS[id]; f.x = f.z = f.yaw = 0; f.state = 'move'; for (let i = 0; i < 30; i++) b.update(f, 16, i * 16);
    f.state = 'attack'; f.attack = id; let best = 9; for (f.t = 0; f.t <= a.startup + a.active; f.t += 8) { b.update(f, 8, 500 + f.t); if (f.t >= a.startup) best = Math.min(best, Math.abs(Math.atan2(b.tip.x, b.tip.z))); }
    assert.ok(best < 0.30, `${id}: 칼끝이 정면에서 ${(best * 57.3).toFixed(0)}도`);
  }
});
