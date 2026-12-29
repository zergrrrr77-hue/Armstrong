import { fight } from './bots.ts';
import type { Bot } from './bots.ts';
const N = Number(process.argv[2] ?? 200);
const bots: [string, Bot][] = [
  ['가만히 있기', 'idle'], ['공격 연타', 'masher'], ['막기만', 'turtle'],
  ['초보 (오차 110ms, 놓침 25%)', { errorMs: 110, missRate: 0.25 }],
  ['보통 (오차 70ms, 놓침 12%)', { errorMs: 70, missRate: 0.12 }],
  ['숙련 (오차 40ms, 놓침 4%)', { errorMs: 40, missRate: 0.04 }],
];
for (const difficulty of ['story', 'normal', 'master'] as const) {
console.log(`== ${difficulty}`);
for (const [name, bot] of bots) {
  const r = Array.from({ length: N }, (_, i) => fight(i + 1, bot, 300_000, difficulty));
  const avg = (k: 'seconds' | 'bossHp' | 'hitsTaken' | 'perfects' | 'deathblows') => (r.reduce((s, x) => s + x[k], 0) / N).toFixed(1);
  const pct = (v: string) => (r.filter(x => x.result === v).length / N * 100).toFixed(0) + '%';
  console.log(`${name}: 승 ${pct('won')} 패 ${pct('lost')} 시간초과 ${pct('timeout')} | ${avg('seconds')}초, 피격 ${avg('hitsTaken')}, 완벽패링 ${avg('perfects')}, 처형 ${avg('deathblows')}, 남은 보스HP ${avg('bossHp')}`);
}
}
