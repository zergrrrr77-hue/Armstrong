import { Ride } from '../src/sim/ride.ts'; import { SPOTS, STEP } from '../src/sim/tuning.ts'; import { Wave } from '../src/sim/wave.ts';
import { idle, mash, seeded, straight, surfer } from './bots.ts';
const N = +(process.argv[2] ?? 60);
const bots = { '손 떼기': () => idle, '앞으로만': () => straight, '마구 문지르기': (s: number) => mash(seeded(s)), '초보': (s: number) => surfer(.15, seeded(s)), '보통': (s: number) => surfer(.5, seeded(s)), '숙련': (s: number) => surfer(.95, seeded(s)) };
for (const spot of SPOTS) { console.log(`== ${spot.name}`);
  for (const [name, make] of Object.entries(bots)) { let score = 0, done = 0, time = 0, max = 0; const moves: Record<string, number> = {}, why: Record<string, number> = {}; let n = 0;
    for (let i = 0; i < N; i++) { const r = new Ride(new Wave(spot.waves[i % 3]), 1.15), bot = make(i * 97 + 5); while (r.state !== 'done' && r.time < 120) r.step(STEP, bot(r, STEP)); n++; score += r.score; max = Math.max(max, r.score); time += r.time; if (r.cause) why[r.cause] = (why[r.cause] ?? 0) + 1; else done++; for (const m of r.log) moves[m.label] = (moves[m.label] ?? 0) + 1; }
    console.log(`${name}: 평균 ${(score / n).toFixed(2)} 최고 ${max.toFixed(2)} 완주 ${(done / n * 100).toFixed(0)}% ${(time / n).toFixed(0)}초 | ${Object.entries(moves).map(([k, v]) => `${k} ${(v / n).toFixed(1)}`).join(', ')} | ${Object.entries(why).map(([k, v]) => `${k} ${v}`).join(', ')}`); } }
