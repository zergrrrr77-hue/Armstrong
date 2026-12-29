// 뷰어와 시험이 함께 쓰는 자세 곡선. 파도 벽을 단순한 비탈로 흉내 낸다.
import { Matrix4, Quaternion, Vector3 } from 'three';
import type { RiderPose, RideState } from '../src/view/contracts.ts';

const A = new Vector3(), B = new Vector3(1, 0, 0), X = new Vector3(), Y = new Vector3(), Z = new Vector3(), M = new Matrix4(), Q = new Quaternion(), UP = new Vector3(0, 1, 0);
const ss = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); }, bump = (a: number, b: number, c: number, d: number, t: number) => ss(a, b, t) * (1 - ss(c, d, t));
export const makePose = (): RiderPose => ({ state: 'ride', t: 0, position: new Vector3(), quaternion: new Quaternion(), speed: 9, lean: 0, crouch: 0.3, twist: 0, tube: 0, touch: 0, wall: new Vector3(), grab: 0, wobble: 0, nose: 0, ten: 0 });
/** 비탈(라디안) 위에서 heading만큼 벽을 오르고 lean만큼 기운 보드 */
function face(q: Quaternion, slope: number, heading: number, lean: number): void {
  A.set(0, Math.sin(slope), -Math.cos(slope)); X.copy(B).multiplyScalar(Math.cos(heading)).addScaledVector(A, Math.sin(heading)).normalize(); Y.crossVectors(B, A).normalize(); Z.crossVectors(X, Y); Y.addScaledVector(Z, lean).normalize(); Z.crossVectors(X, Y).normalize(); q.setFromRotationMatrix(M.makeBasis(X, Y, Z));
}
interface Clip { length: number; at(p: RiderPose, t: number): void }
const base = (p: RiderPose, state: RideState, t: number) => { p.state = state; p.t = t; p.position.set(0, 0, 0); p.speed = 9; p.lean = p.twist = p.tube = p.touch = p.grab = p.wobble = p.nose = p.ten = 0; p.crouch = 0.3; };
const ride = (p: RiderPose, t: number, slope: number, heading: number, lean: number, crouch: number, twist = lean) => { base(p, 'ride', t); p.lean = lean; p.twist = twist; p.crouch = crouch; face(p.quaternion, slope, heading, -lean * 0.55); };
export const CLIPS: Record<string, Clip> = {
  젓기: { length: 5, at: (p, t) => { base(p, 'paddle', t); p.speed = 6; face(p.quaternion, 0.15, -0.05, 0); } },
  일어서기: { length: 2.2, at: (p, t) => { base(p, t < 0.55 ? 'popup' : 'ride', t < 0.55 ? t : t - 0.55); face(p.quaternion, 0.35, -0.5, 0); } },
  서기: { length: 5, at: (p, t) => ride(p, t, 0.45, 0, 0, 0.28) },
  '바텀 턴': { length: 2, at: (p, t) => { const k = bump(0.3, 0.7, 1.1, 1.6, t); ride(p, t, 0.35, -0.7 + 1.7 * ss(0.4, 1.5, t), -k, 0.3 + 0.5 * k, -bump(0.15, 0.5, 1.0, 1.5, t)); } },
  '탑 턴': { length: 2, at: (p, t) => { const k = bump(0.4, 0.65, 0.95, 1.4, t); ride(p, t, 0.95, 0.9 - 1.7 * ss(0.4, 1.2, t), k, 0.35 + 0.1 * k, bump(0.25, 0.5, 0.9, 1.3, t)); p.position.y = 0.5 * Math.sin(t * 1.6); } },
  컷백: { length: 3, at: (p, t) => { const k = bump(0.3, 0.7, 1.8, 2.4, t); ride(p, t, 0.6, 0.3 - 2.4 * bump(0.4, 1.9, 2.1, 3, t), k, 0.45, bump(0.15, 0.55, 1.7, 2.3, t)); } },
  펌핑: { length: 3, at: (p, t) => { const s = Math.sin(t * 5.5); ride(p, t, 0.6, 0.3 * Math.cos(t * 5.5), -0.35 * s, 0.4 + 0.35 * s); p.position.y = 0.25 * Math.sin(t * 5.5 - 1); } },
  배럴: { length: 5, at: (p, t) => { ride(p, t, 0.85, 0.04 * Math.sin(t * 2), 0, 0.3 + 0.65 * ss(0.2, 1, t)); p.tube = ss(0.2, 1, t); p.touch = ss(0.5, 1.2, t); p.wall.set(0.25, 0.42, -0.42).add(p.position); } },
  노즈: { length: 7, at: (p, t) => { ride(p, t, 0.6, 0.05 * Math.sin(t * 1.9), 0.05 * Math.sin(t * 1.9 + 1), 0.25); p.nose = Math.min(1, Math.max(0, t < 5.4 ? (t - 0.5) / 1.0 : 1 - (t - 5.4) / 0.65)); p.ten = bump(3, 3.4, 4.8, 5.2, t); } },
  에어: { length: 2.4, at: (p, t) => {
    if (t < 0.4) { ride(p, t, 1.0, 1.0, -0.2, 0.5); return; } const T = 1.2, k = (t - 0.4) / T; if (k > 1) { const u = t - 0.4 - T; ride(p, u, 0.4, -0.5, 0, 1 - 0.7 * ss(0.3, 0.7, u)); return; }
    base(p, 'air', t - 0.4); p.crouch = 0.75 * bump(0.1, 0.3, 0.8, 1, k); p.grab = bump(0.15, 0.35, 0.65, 0.85, k); p.position.set(0, 3.4 * k * (1 - k) * 1.4, 0); X.set(1, 0.75 - 1.25 * k, 0).normalize(); Z.set(0, 0.35 * Math.sin(k * Math.PI), 1).normalize(); Y.crossVectors(Z, X).normalize(); Z.crossVectors(X, Y); p.quaternion.setFromRotationMatrix(M.makeBasis(X, Y, Z)).premultiply(Q.setFromAxisAngle(UP, -Math.PI * 2 * ss(0.05, 0.95, k))); } },
  착지: { length: 1.6, at: (p, t) => ride(p, t, 0.4, -0.3, 0, 1 - 0.75 * ss(0.3, 0.8, t)) },
  휘청: { length: 4, at: (p, t) => { ride(p, t, 0.5, 0.1 * Math.sin(t * 3), 0.15 * Math.sin(t * 4), 0.4); p.wobble = 0.9; } },
  넘어짐: { length: 2.4, at: (p, t) => { base(p, 'wipeout', t); p.speed = 8 * Math.exp(-1.6 * t); p.wobble = 0.9 * Math.exp(-2 * t); face(p.quaternion, 0.5, 0, 0); } },
  '걸터앉기': { length: 6, at: (p, t) => { base(p, t < 2.4 ? 'wipeout' : 'done', t < 2.4 ? t : t - 2.4); p.speed = 0.3; face(p.quaternion, 0.25, 0, 0); } },
  완주: { length: 6, at: (p, t) => { base(p, t < 0.3 ? 'ride' : 'done', t < 0.3 ? t : t - 0.3); p.speed = 6; face(p.quaternion, 0.25, 0, 0); } },
};
const ORDER = ['젓기', '일어서기', '바텀 턴', '탑 턴', '펌핑', '컷백', '노즈', '배럴', '에어', '휘청', '넘어짐', '걸터앉기'];
CLIPS['한 판'] = { length: ORDER.reduce((s, n) => s + (n === '젓기' ? 2.4 : CLIPS[n].length), 0), at: (p, t) => { for (const n of ORDER) { const l = n === '젓기' ? 2.4 : CLIPS[n].length; if (t < l || n === '걸터앉기') { if (n === '걸터앉기') t = Math.min(l, t) + 2.4; CLIPS[n].at(p, t); return; } t -= l; } } };
/** 급히 바뀌는 자세 값과 방향을 게임처럼 부드럽게 잇는다 */
export class Smoother {
  private readonly q = new Quaternion(); private started = false;
  apply(p: RiderPose, dt: number): void { if (!this.started) this.q.copy(p.quaternion); this.started = true; this.q.slerp(p.quaternion, 1 - Math.exp(-22 * dt)); p.quaternion.copy(this.q); }
}
