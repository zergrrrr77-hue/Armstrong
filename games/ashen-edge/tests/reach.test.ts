import test from 'node:test';
import assert from 'node:assert/strict';
import { ATTACKS } from '../src/sim/tuning.ts';
import type { AttackId } from '../src/sim/tuning.ts';
import { World } from '../src/sim/world.ts';
import { Body } from '../src/view/body.ts';

const PLAYER_MOVES: AttackId[] = ['light1', 'light2', 'light3', 'heavy', 'riposte', 'deathblow'];
test('판정 거리가 화면에 보이는 칼끝과 맞는다', () => {
  const bad: string[] = [];
  for (const id of Object.keys(ATTACKS) as AttackId[]) {
    if (id === 'wave') continue; // 투사체
    const mine = PLAYER_MOVES.includes(id), body = new Body(mine ? 'player' : 'boss');
    const f = new World(1).player, a = ATTACKS[id];
    f.x = f.z = f.yaw = 0; f.state = 'attack'; f.attack = id;
    let reach = 0;
    for (f.t = 0; f.t < a.startup + a.active; f.t += 8) { body.update(f, 8, f.t); if (f.t >= a.startup - 40) reach = Math.max(reach, Math.hypot(body.tip.x, body.tip.z)); }
    const gap = a.range - reach;
    // 보스는 칼보다 길면 억울하고, 플레이어는 조금 후한 편이 좋다.
if (gap > (mine ? 0.35 : 0.12) || gap < -0.3) bad.push(`${id}: 판정 ${a.range}m, 칼끝 ${reach.toFixed(2)}m`);
  }
  assert.deepEqual(bad, []);
});
