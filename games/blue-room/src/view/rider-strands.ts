// 머리카락과 리쉬: 점을 잇는 가는 줄. 거리 구속으로 길이를 지키고, 고정된 작은 걸음으로 나눠 부른다.
import { Quaternion, Vector3 } from 'three';

const A = new Vector3(), B = new Vector3(), D = new Vector3(), E = new Vector3(), QA = new Quaternion(), FULL = new Vector3();
const SKULL = new Vector3(0, 0.055, 0.018); // 머리뼈에서 본 두개골 중심
const BACK = new Vector3(0, 0.17, -0.005); // 가슴뼈에서 본 등 윗부분의 중심

export class Strand {
  /** 점들의 자리(보드 중심 기준) */
  readonly at: Vector3[]; readonly length: number[];
  private readonly rest: Vector3[]; private readonly speed: Vector3[]; private readonly old: Vector3[]; private readonly hold: number;
  /** hold: 뿌리 쪽이 머리 모양을 지키는 정도 */
  constructor(rest: Vector3[], hold: number) {
    this.rest = rest; this.hold = hold; this.at = rest.map(p => p.clone()); this.speed = rest.map(() => new Vector3()); this.old = rest.map(p => p.clone()); this.length = rest.slice(1).map((p, i) => p.distanceTo(rest[i]));
  }
  static rope(points: number, length: number): Strand { return new Strand(Array.from({ length: points }, (_, i) => new Vector3(-i * length / (points - 1), 0, 0)), 0); }

  reset(head: Vector3, q: Quaternion, origin: Vector3): void { this.at.forEach((p, i) => { p.copy(this.rest[i]).sub(origin).applyQuaternion(q).add(head); this.old[i].copy(p); this.speed[i].set(0, 0, 0); }); }

  step(h: number, head: Vector3, q: Quaternion, origin: Vector3, push: Vector3, wind: Vector3, gust: number, wet: number, spring: number, radius: number, chestQ: Quaternion | null, chestP: Vector3 | null): void {
    const { at, rest, speed, old, length } = this, n = at.length, drag = 1.9 + wet * 5, damp = Math.exp(-drag * h);
    at[0].copy(rest[0]).sub(origin).applyQuaternion(q).add(head);
    for (let i = 1; i < n; i++) { // 바람은 공기 저항의 목표 속도, 중력, 머리 모양으로 돌아가려는 힘
      const v = speed[i], p = at[i], f = (i - 1) / (n - 1), k = spring * spring * this.hold * (1 - f) ** 1.5 * (1 - 0.7 * wet); old[i].copy(p);
      A.copy(rest[i]).sub(origin).applyQuaternion(q).add(head).sub(p); v.addScaledVector(A, k * h); v.y -= 9.8 * h * (1 - 1.05 * wet);
      D.copy(wind).multiplyScalar(gust * (0.75 + 0.25 * Math.sin(gust * 9 + i * 1.7))); v.lerp(D, 1 - damp); p.addScaledVector(v, h).add(push);
    }
    for (let it = 0; it < 3; it++) for (let i = 1; i < n; i++) {
      A.subVectors(at[i], at[i - 1]); const d = A.length() || 1e-6; A.multiplyScalar((d - length[i - 1]) / d); if (i === 1) at[i].sub(A); else { at[i].addScaledVector(A, -0.62); at[i - 1].addScaledVector(A, 0.38); }
      if (i === n - 1) { B.copy(SKULL).applyQuaternion(q).add(head); for (let j = 1; j < n; j++) this.out(at[j], B, radius); if (chestQ && chestP) { B.copy(BACK).applyQuaternion(chestQ).add(chestP); for (let j = 2; j < n; j++) this.out(at[j], B, 0.128); } }
    }
    this.settle(h, push, 9);
  }
  private out(p: Vector3, c: Vector3, r: number): void { E.subVectors(p, c); const d = E.length(); if (d < r && d > 1e-5) p.addScaledVector(E, (r - d) / d); }
  /** 옮겨진 만큼을 속도로. 튀지 않게 묶는다 */
  private settle(h: number, push: Vector3, max: number): void { for (let i = 1; i < this.at.length; i++) { const v = this.speed[i].subVectors(this.at[i], this.old[i]).sub(push).divideScalar(h); if (!(v.lengthSq() < 1e8)) v.set(0, 0, 0); v.clampLength(0, max * 2); } }

  /** 점들을 뼈의 위치와 회전으로 */
  pose(q: Quaternion, pos: Vector3[], rot: Quaternion[], first: number): void {
    for (let i = 0; i < this.at.length - 1; i++) { const parent = i ? rot[first + i - 1] : q; A.subVectors(this.rest[i + 1], this.rest[i]).normalize().applyQuaternion(parent); B.subVectors(this.at[i + 1], this.at[i]).normalize(); pos[first + i].copy(this.at[i]); rot[first + i].copy(QA.setFromUnitVectors(A, B).multiply(parent)).normalize(); }
  }

  // ---- 리쉬 ----
  lay(a: Vector3, b: Vector3, back: Vector3): void { const n = this.at.length; this.at.forEach((p, i) => { const t = i / (n - 1); p.lerpVectors(a, b, t).addScaledVector(back, Math.sin(t * Math.PI) * 0.6); this.old[i].copy(p); this.speed[i].set(0, 0, 0); }); }
  rope(h: number, a: Vector3, b: Vector3, push: Vector3, wind: Vector3, board: Vector3, up: Vector3, wet: number): void {
    const { at, speed, old, length } = this, n = at.length, damp = Math.exp(-(1.5 + wet * 3) * h); FULL.copy(wind).multiplyScalar(0.30);
    for (let i = 1; i < n - 1; i++) { const p = at[i], v = speed[i]; old[i].copy(p); v.y -= 9.8 * h * (1 - 0.8 * wet); v.lerp(FULL, 1 - damp); p.addScaledVector(v, h).add(push); }
    at[0].copy(a); at[n - 1].copy(b); old[n - 1].copy(b);
    for (let it = 0; it < 6; it++) {
      for (let i = 1; i < n; i++) { A.subVectors(at[i], at[i - 1]); const d = A.length() || 1e-6, over = d - length[i - 1]; if (over < 0) continue; A.multiplyScalar(over / d); const l = i === 1 ? 0 : i === n - 1 ? 1 : 0.5; at[i].addScaledVector(A, -(1 - l)); at[i - 1].addScaledVector(A, l); }
      // 데크와 물 위에 얹힌다
      if (wet < 0.5) for (let i = 1; i < n - 1; i++) { D.subVectors(at[i], board); const y = D.dot(up); if (y < 0.045 && y > -0.4) at[i].addScaledVector(up, (0.045 - y) * 0.6); }
    }
    this.settle(h, push, 12);
  }
}
