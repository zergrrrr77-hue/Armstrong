import type { Input, Ride } from '../src/sim/ride.ts';
import { clamp } from '../src/sim/wave.ts';
export type Bot = (r: Ride, dt: number) => Input;
const HOLD = (x: number, y: number): Input => ({ x: clamp(x, -1, 1), y: clamp(y, -1, 1), held: true }), OFF: Input = { x: 0, y: 0, held: false };

/** 사람처럼 반응이 늦고 거리 감각이 흔들리는 봇. skill 0~1 */
export function surfer(skill: number, random: () => number, style: 'turns' | 'all' = 'all'): Bot {
  const lag = .30 - .20 * skill; let phase: 'down' | 'up' = 'down', next = 0, out = OFF, noise = 0, spinGoal = 0, wasAir = false;
  const queue: { at: number; input: Input }[] = [];
  const think = (r: Ride): Input => {
    const d = r.local.d, section = r.wave.sectionAt(r.x + 3).kind; noise += (random() - .5) * 3 * (1 - skill) - noise * .15;
    if (r.state === 'paddle') return HOLD(0, 0);
    if (r.state === 'air') { const a = r.air; if (!wasAir) { wasAir = true; const possible = Math.floor((a.length - .3) * 7.2 / 6.28); spinGoal = random() < .35 + .6 * skill ? possible : 0; } return a.spin < spinGoal * 6.28 - .9 && spinGoal ? HOLD(1, 0) : OFF; }
    wasAir = false; const e = d + noise;
    if (style === 'all' && (section === 'barrel' || r.tube > .3) && r.local.hollow > .55) { // 배럴: 깊이를 맞춘다
      const goal = -.9 - 1.9 * skill * (r.local.hollow > .85 ? 1 : .4), x = (r.r - .36) * 2.2; return HOLD(x, clamp((goal - e) * .8 + (r.tube > .2 && section !== 'barrel' ? 1 : 0), -.9, 1) * (e < goal ? 1 : 1)); }
    // 노즈라이딩: 벽이 길게 열리면 걸어갔다가 물거품이 따라잡기 전에 돌아온다
    if (style === 'all' && skill > .35 && (r.nose > 0 || section === 'wall' && e > 4.2 && e < 7.5 && r.r > .35 && r.r < .72 && Math.abs(r.heading) < .75 && r.log.filter(m => m.move === 'nose').length < 1 && r.wave.sectionAt(r.x + 16).kind === 'wall')) { const go = e > 3.4 - 1.8 * skill; return go ? { ...HOLD((r.r - .52) * 2.4, skill > .7 ? .7 : 0), step: true } : OFF; }
    if (e < 1.2) return HOLD(r.r > .5 ? .5 : 0, 1);
    if (e > 8.5 && section === 'fat' && skill > .4) return HOLD(.75, -.8);
    if (e > 9) return HOLD((r.r - .5) * 1.5, -.8);
    if (phase === 'down') { if (r.r < .24 + noise * .04) phase = 'up'; return HOLD(.85, .3); }
    const jump = style === 'all' && section === 'ramp' && skill > .25 && (skill < .6 || r.log.filter(m => m.move === 'air').length < 2); if (r.r > (jump ? 1.2 : .84 - noise * .05)) phase = 'down'; if (r.heading < 0 && r.r > .9) phase = 'down'; return HOLD(-.95, .4);
  };
  return (r, dt) => { next -= dt; if (next <= 0) { next = .05; queue.push({ at: r.time + lag, input: think(r) }); } while (queue.length && queue[0].at <= r.time) out = queue.shift()!.input; return out; };
}
export const idle: Bot = r => r.state === 'paddle' ? HOLD(0, 0) : OFF;
export const straight: Bot = () => HOLD(0, 1);
export function mash(random: () => number): Bot { let x = 0, y = 0, n = 0; return (_, dt) => { n -= dt; if (n <= 0) { n = .25; x = random() * 2 - 1; y = random() * 2 - 1; } return HOLD(x, y); }; }
export function seeded(seed: number): () => number { return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
