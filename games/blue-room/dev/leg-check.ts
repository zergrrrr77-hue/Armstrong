// 다리가 사람처럼 움직이는지 잰다. 시험과 조율에서 함께 쓴다.
import { Quaternion, Vector3 } from 'three';
import { I, REST, RiderSolver } from '../src/view/rider-solver.ts';

const A = new Vector3(), B = new Vector3(), C = new Vector3(), D = new Vector3(), Q = new Quaternion(), DEG = 180 / Math.PI;
export interface LegCheck { /** 무릎이 발끝 방향에서 안쪽(+)으로 어긋난 각도 */ track: number; /** 무릎을 굽힌 각도 */ flex: number; /** 골반에 대한 허벅지의 안쪽(+) 회전 */ twist: number; /** 넓적다리를 옆으로 벌린(+) 각도 */ spread: number }
const wrap = (a: number) => ((a + 540) % 360 + 360) % 360 - 180;
export function legCheck(s: RiderSolver, side: 0 | 1): LegCheck {
  const n = side ? 'L' : 'R', k = side ? 1 : -1, hip = s.pos[I['thigh' + n]], knee = s.pos[I['shin' + n]], foot = s.pos[I['foot' + n]], fq = s.rot[I['foot' + n]];
  // 발의 틀에서 정강이의 굽힘축이 향하는 쪽. 발끝은 +Z, 안쪽은 몸의 가운데
  Q.copy(fq).invert(); A.set(1, 0, 0).applyQuaternion(s.rot[I['shin' + n]]).applyQuaternion(Q); const track = wrap(Math.atan2(-A.z, A.x) * DEG) * -k;
  A.subVectors(knee, hip).normalize(); B.subVectors(foot, knee).normalize(); const flex = Math.acos(Math.min(1, Math.max(-1, A.dot(B)))) * DEG;
  // 골반에 대한 넓적다리 회전을 흔들림과 비틀림으로 나눈다. 축은 기본 자세의 넓적다리
  Q.copy(s.rot[I.hips]).invert().multiply(s.rot[I['thigh' + n]]); C.copy(REST[I['shin' + n]]).sub(REST[I['thigh' + n]]).normalize(); const w = Q.x * C.x + Q.y * C.y + Q.z * C.z; const twist = wrap(2 * Math.atan2(w, Q.w) * DEG) * k;
  D.copy(A).applyQuaternion(Q.copy(s.rot[I.hips]).invert()); const spread = Math.asin(Math.min(1, Math.max(-1, D.x * k))) * DEG; return { track, flex, twist, spread };
}
/** 두 넓적다리와 두 정강이 사이의 가장 가까운 거리(m) */
export function legGap(s: RiderSolver): number {
  let best = 9; for (const [a, b] of [['thigh', 'shin'], ['shin', 'foot']]) for (const [c, d] of [['thigh', 'shin'], ['shin', 'foot']]) for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) { if (a === 'thigh' && c === 'thigh' && i < 4 && j < 4) continue; A.lerpVectors(s.pos[I[a + 'R']], s.pos[I[b + 'R']], i / 8); B.lerpVectors(s.pos[I[c + 'L']], s.pos[I[d + 'L']], j / 8); best = Math.min(best, A.distanceTo(B)); } return best;
}
