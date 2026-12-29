import test from 'node:test';
import assert from 'node:assert/strict';
import { World } from '../src/sim/world.ts';
import type { Action, Input } from '../src/sim/world.ts';
import { ATTACKS, DIFFICULTY, PLAYER } from '../src/sim/tuning.ts';
import { fight } from './bots.ts';

const DT = 1000 / 120;
const input = (over: Partial<Input> = {}): Input => ({ x: 0, z: 0, guard: false, pressed: [], lockOn: true, ...over });

/** 보스가 1.5m 앞에서 지정한 공격을 시작하도록 놓는다. */
function duel(attack: 'slash' | 'sweep') {
  const w = new World(1);
  w.player.z = 0; w.boss.z = 1.8; w.player.yaw = 0;
  w.boss.state = 'attack'; w.boss.attack = attack; w.boss.t = 0;
  return w;
}
/** 공격 판정이 시작되기 lead(ms) 전에 행동을 누르고 첫 결과 이벤트를 돌려준다. */
function respond(attack: 'slash' | 'sweep', action: Action, lead: number, dt = DT, z = 0): string {
  const w = duel(attack); let pressed = false;
  for (let i = 0; i < 400; i++) {
    const go = !pressed && w.boss.t + dt >= ATTACKS[attack].startup - lead;
    if (go) pressed = true;
    w.step(dt, input({ z, pressed: go ? [action] : [] }));
    for (const e of w.events) {
      if (e.type === 'parry') return e.perfect ? 'perfect' : 'parry';
      if (e.type === 'evade') return 'evade';
      if (e.type === 'hit') return 'hit';
      if (e.type === 'guard') return 'guard';
    }
    w.events.length = 0;
  }
  return 'none';
}

test('패링: 빠르면 완벽, 조금 이르면 일반, 너무 이르면 맞는다', () => {
  assert.equal(respond('slash', 'parry', 50), 'perfect');
  assert.equal(respond('slash', 'parry', 160), 'parry');
  assert.equal(respond('slash', 'parry', 450), 'hit');
});
test('붉은 공격은 패링할 수 없고 회피로 피한다', () => {
  assert.equal(respond('sweep', 'parry', 50), 'hit');
  assert.equal(respond('sweep', 'dodge', 100, DT, 1), 'evade'); // 안으로 파고들면 무적으로 통과
  assert.equal(respond('sweep', 'dodge', 100), 'none'); // 뒤로 피하면 칼이 닿지 않는다
});
test('판정은 시뮬레이션 간격이 달라져도 같다', () => {
  for (const dt of [1000 / 60, 1000 / 120, 1000 / 240]) assert.equal(respond('slash', 'parry', 50, dt), 'perfect');
});
test('역경직 중에 누른 입력이 사라지지 않는다', () => {
  const w = new World(1); w.hitstop = 200;
  w.step(DT, input({ pressed: ['dodge'] }));
  for (let i = 0; i < 30; i++) w.step(DT, input());
  assert.equal(w.player.state, 'dodge');
});
test('회피 거리가 설정값과 맞는다', () => {
  const w = new World(1); w.boss.z = 12;
  const x0 = w.player.x;
  w.step(DT, input({ x: 1, pressed: ['dodge'] }));
  while (w.player.state === 'dodge') w.step(DT, input());
  assert.ok(Math.abs(w.player.x - x0 - PLAYER.dodgeDistance) < 0.25, String(w.player.x - x0));
});
test('같은 seed는 같은 결과를 낸다', () => {
  assert.deepEqual(fight(42, { errorMs: 60, missRate: 0.1 }), fight(42, { errorMs: 60, missRate: 0.1 }));
});
test('실력이 승패를 가른다', () => {
  const wins = (bot: Parameters<typeof fight>[1]) => Array.from({ length: 80 }, (_, i) => fight(i + 1, bot)).filter(r => r.result === 'won').length / 80;
  assert.equal(wins('masher'), 0); assert.equal(wins('turtle'), 0); assert.equal(wins('idle'), 0);
  const novice = wins({ errorMs: 110, missRate: 0.25 }), expert = wins({ errorMs: 40, missRate: 0.04 });
  assert.ok(expert > 0.85 && novice < 0.4 && novice < expert, `초보 ${novice}, 숙련 ${expert}`);
});

test('완벽한 패링 직후의 공격은 반격이 되고, 일반 패링 뒤에는 되지 않는다', () => {
  for (const [lead, expected] of [[50, 'riposte'], [160, 'light1']] as const) {
    const w = duel('slash'); let parried = false, pressed = false, swing = '';
    for (let i = 0; i < 400 && !swing; i++) {
      const go = !pressed && w.boss.t + DT >= ATTACKS.slash.startup - lead;
      if (go) pressed = true;
      w.step(DT, input({ pressed: go ? ['parry'] : parried ? ['light'] : [] }));
      for (const e of w.events) { if (e.type === 'parry') parried = true; if (e.type === 'swing' && e.who === 'player') swing = e.attack; }
      w.events.length = 0;
    }
    assert.equal(swing, expected);
  }
});

test('검기: 완벽하게 쳐내면 되돌아가 보스의 자세를 깎고, 그냥 서 있으면 맞는다', () => {
  for (const parry of [true, false]) {
    const w = new World(1); w.player.z = -4; w.boss.z = 4;
    w.boss.state = 'attack'; w.boss.attack = 'wave'; w.boss.t = 0;
    const seen: string[] = []; let pressed = false;
    for (let i = 0; i < 500; i++) {
      const v = w.waves[0], go = parry && !pressed && !!v && v.z - w.player.z < 1.5;
      if (go) pressed = true;
      w.step(DT, input({ pressed: go ? ['parry'] : [] }));
      for (const e of w.events) seen.push(e.type);
      if (parry ? seen.includes('waveHit') : seen.includes('hit')) break;
      w.events.length = 0;
    }
    if (parry) { assert.ok(!seen.includes('hit')); assert.ok(w.boss.posture > 0, seen.join()); assert.equal(w.stats.perfects, 1); }
    else assert.equal(w.player.hp, PLAYER.hp - ATTACKS.wave.damage * DIFFICULTY.normal.damage);
  }
});
