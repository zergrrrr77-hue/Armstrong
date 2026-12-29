// 사람을 흉내 낸 봇. 반응 오차를 조절해 난이도 곡선을 측정한다.
import { World } from '../src/sim/world.ts';
import type { Action, Input } from '../src/sim/world.ts';
import { ATTACKS, PLAYER } from '../src/sim/tuning.ts';

export type Bot = 'idle' | 'masher' | 'turtle' | { errorMs: number; missRate: number };

export function fight(seed: number, bot: Bot, limitMs = 300_000) {
  const w = new World(seed), dt = 1000 / 120;
  let s = seed * 7919 + 13;
  const rnd = () => ((s = Math.imul(s, 1103515245) + 12345 >>> 0) >>> 8) / 16777216;
  const gauss = () => (rnd() + rnd() + rnd() + rnd() - 2) * 1.73;
  let lastAttack = -1, plan: { action: Action; at: number } | null = null, press = 0;
  while (!w.over && w.time < limitMs) {
    const b = w.boss, p = w.player, d = w.distance();
    const input: Input = { x: 0, z: 0, guard: false, pressed: [], lockOn: true };
    const toward = d > 1.9 ? 1 : 0;
    const ux = (b.x - p.x) / d, uz = (b.z - p.z) / d;
    press -= dt;
    if (bot === 'masher') {
      input.x = ux * toward; input.z = uz * toward;
      if (press <= 0) { input.pressed.push('light'); press = 110; }
    } else if (bot === 'turtle') input.guard = true;
    else if (typeof bot === 'object') {
      if (w.riposte > 0 && w.riposte < PLAYER.riposteWindow - 80 && press <= 0) { input.pressed.push('light'); press = 200; }
      if (b.state === 'attack') {
        const a = ATTACKS[b.attack!], key = w.time - b.t;
        if (Math.abs(key - lastAttack) > 20) {
          lastAttack = key;
          const miss = rnd() < bot.missRate;
          // 패링은 판정 60ms 전, 회피는 110ms 전에 누르는 것을 목표로 한다.
          plan = miss ? null : { action: a.perilous ? 'dodge' : 'parry', at: a.startup - (a.perilous ? 110 : 60) + gauss() * bot.errorMs };
        }
        if (plan && b.t >= plan.at) { input.pressed.push(plan.action); plan = null; }
        const over = b.t - a.startup - a.active;
        if (over > 60 && press <= 0) { input.pressed.push('light'); press = 200; }
      } else {
        plan = null;
        input.x = ux * toward; input.z = uz * toward;
        if (p.hp < 45 && w.heals > 0 && d > 2 && b.state === 'move') { if (press <= 0) { input.pressed.push('heal'); press = 900; } }
        else if ((b.state === 'broken' || b.state === 'recoil') && press <= 0) { input.pressed.push('light'); press = 200; }
      }
    }
    w.step(dt, input);
    w.events.length = 0;
  }
  return { result: w.over ?? 'timeout', seconds: w.time / 1000, bossHp: w.boss.hp, playerHp: w.player.hp, ...w.stats, healsUsed: PLAYER.heals - w.heals };
}
