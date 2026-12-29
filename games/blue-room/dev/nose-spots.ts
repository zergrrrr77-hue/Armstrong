// 노즈라이딩만 되풀이하면 장소마다 얼마나 되는지 잰다: node dev/nose-spots.ts
import { Ride } from '../src/sim/ride.ts'; import { SPOTS, STEP } from '../src/sim/tuning.ts'; import { Wave } from '../src/sim/wave.ts';
for (const spot of SPOTS) spot.waves.forEach((w, i) => { const r = new Ride(new Wave(w), 1.15); let go = false; while (r.state !== 'done' && r.time < 120) { const k = r.wave.sectionAt(r.x + 5).kind, d = r.local.d; if (r.nose === 0) go = d > 4 && d < 8 && r.r > .3 && r.r < .75; if (d < 2 || k === 'close' || k === 'barrel') go = false;
  r.step(STEP, go ? { x: Math.max(-.5, Math.min(.5, (r.r - .54) * 2.5)), y: 1, held: true, step: true } : r.nose > 0 ? { x: 0, y: 0, held: false } : { x: (r.r - .5) * 2, y: d < 4.5 ? 1 : d > 6.5 ? -1 : 0, held: true }); }
  console.log(spot.name, i + 1, `점수 ${r.score.toFixed(1)}`, r.cause || '완주', r.log.map(m => `${m.label} ${m.points.toFixed(1)}`).join(', ')); });
