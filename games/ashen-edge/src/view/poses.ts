import type { AttackId } from '../sim/tuning.ts';

/** 몸 기준 좌표 [오른쪽, 위, 앞]. grip은 칼자루 위치, blade는 칼끝 방향. */
export type V3 = [number, number, number];
export interface Pose { grip: V3; blade: V3; twist: number; lean: number; crouch: number }
const pose = (grip: V3, blade: V3, twist = 0, lean = 0, crouch = 0): Pose => ({ grip, blade, twist, lean, crouch });

export const READY = pose([0.14, 1.02, 0.34], [-0.15, 0.75, 0.65], 0.25, 0.08, 0.06);
export const RUN = pose([0.34, 0.86, 0.02], [0.35, -0.25, -0.9], 0.1, 0.26, 0.05);
export const GUARD = pose([0.2, 1.22, 0.4], [-0.95, 0.25, 0.15], 0.15, 0.02, 0.1);
export const PARRY = pose([0.02, 1.36, 0.52], [-0.75, 0.62, 0.1], -0.25, 0.1, 0.05);
/** 반대쪽으로 쳐내는 패링. 연속으로 막을 때 번갈아 쓴다. */
export const PARRY_LEFT = pose([-0.14, 1.34, 0.5], [0.75, 0.62, 0.1], 0.35, 0.1, 0.05);
/** 쳐낸 직후 칼을 밀어낸 순간 */
export const DEFLECT = pose([0.3, 1.42, 0.62], [0.55, 0.75, 0.45], 0.45, 0.24, 0.12);
export const DEFLECT_LEFT = pose([-0.3, 1.42, 0.58], [-0.55, 0.75, 0.45], -0.45, 0.24, 0.12);
/** 칼이 튕겨 올라가 몸이 열린 순간 */
export const REPELLED = pose([0.5, 1.72, -0.06], [0.6, 0.6, -0.65], 0.6, -0.42, 0.04);
export const DODGE = pose([0.3, 0.8, 0.1], [0.5, -0.1, -0.85], 0.3, 0.5, 0.34);
export const HIT = pose([0.4, 0.98, 0.12], [0.8, 0.2, 0.3], -0.45, -0.32, 0.1);
export const BROKEN = pose([0.34, 0.6, 0.3], [0.3, -0.7, 0.6], 0.2, 0.62, 0.38);
export const HEAL = pose([0.4, 0.8, 0.1], [0.4, -0.7, 0.4], 0.3, -0.14, 0.08);
export const ROAR = pose([0.62, 1.1, -0.1], [0.75, 0.3, -0.55], 0, -0.36, 0.16);

export interface Swing { windup: Pose; mid: Pose; end: Pose }
const rightToLeft: Swing = {
  windup: pose([0.48, 1.24, -0.12], [0.62, 0.45, -0.64], 0.75, 0.02, 0.08),
  mid: pose([0.1, 1.12, 0.6], [0.05, 0.02, 1], 0, 0.2, 0.12),
  end: pose([-0.46, 0.94, 0.2], [-0.88, -0.2, -0.3], -0.8, 0.22, 0.14),
};
const leftToRight: Swing = {
  windup: pose([-0.42, 1.12, 0.02], [-0.74, 0.25, -0.6], -0.8, 0.04, 0.1),
  mid: pose([0.06, 1.14, 0.6], [0.05, 0.05, 1], 0, 0.2, 0.12),
  end: pose([0.52, 1.18, 0.16], [0.9, 0.25, -0.3], 0.75, 0.16, 0.1),
};
const overhead: Swing = {
  windup: pose([0.1, 1.86, -0.08], [0.05, 0.35, -0.94], 0.15, -0.22, 0),
  mid: pose([0.06, 1.42, 0.6], [0, 0.45, 0.9], 0, 0.26, 0.12),
  end: pose([0.02, 0.72, 0.52], [-0.05, -0.55, 0.83], -0.1, 0.55, 0.28),
};
const thrust: Swing = {
  windup: pose([0.34, 1.12, -0.34], [-0.1, 0.05, 1], 0.95, 0.02, 0.2),
  mid: pose([0.12, 1.2, 0.5], [0, 0, 1], 0, 0.3, 0.2),
  end: pose([0.02, 1.2, 0.76], [0, -0.03, 1], -0.35, 0.42, 0.24),
};
const sweep: Swing = {
  windup: pose([0.5, 0.72, -0.22], [0.8, -0.1, -0.6], 1.05, 0.3, 0.4),
  mid: pose([0.06, 0.55, 0.6], [0, -0.08, 1], 0, 0.45, 0.42),
  end: pose([-0.52, 0.62, 0.05], [-0.9, -0.05, -0.42], -1.05, 0.4, 0.38),
};
const stab: Swing = { windup: thrust.windup, mid: thrust.mid, end: pose([0, 1.24, 0.8], [0, 0.08, 1], -0.5, 0.5, 0.22) };

export const SWINGS: Record<AttackId, Swing> = {
  light1: rightToLeft, light2: leftToRight, light3: overhead, heavy: overhead, riposte: rightToLeft, deathblow: stab,
  slash: rightToLeft, backslash: leftToRight, thrust, overhead, sweep, leap: overhead, counter: leftToRight,
};

const mix3 = (a: V3, b: V3, k: number): V3 => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
export function blend(a: Pose, b: Pose, k: number): Pose {
  const m = (x: number, y: number) => x + (y - x) * k;
  return { grip: mix3(a.grip, b.grip, k), blade: mix3(a.blade, b.blade, k), twist: m(a.twist, b.twist), lean: m(a.lean, b.lean), crouch: m(a.crouch, b.crouch) };
}
