import * as THREE from 'three';
import { ATTACKS } from '../sim/tuning.ts';
import type { Fighter } from '../sim/world.ts';
import { BROKEN, DEFLECT, DEFLECT_LEFT, DODGE, GUARD, HEAL, HIT, PARRY, PARRY_LEFT, READY, REPELLED, ROAR, RUN, SWINGS, blend } from './poses.ts';
import type { Pose, V3 } from './poses.ts';

const UP = new THREE.Vector3(0, 1, 0);
const easeOut = (k: number) => 1 - (1 - k) ** 3;
const clamp = (k: number) => Math.min(1, Math.max(0, k));

/** 두 관절 IK. 끝점에 닿도록 가운데 관절 위치를 구한다. */
function joint(a: THREE.Vector3, b: THREE.Vector3, l1: number, l2: number, pole: THREE.Vector3): THREE.Vector3 {
  const dir = b.clone().sub(a), d = Math.min(dir.length(), (l1 + l2) * 0.999);
  dir.normalize(); b.copy(a).addScaledVector(dir, d);
  const x = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - x * x));
  const bend = pole.clone().addScaledVector(dir, -pole.dot(dir)).normalize();
  return a.clone().addScaledVector(dir, x).addScaledVector(bend, h);
}

interface Foot { pos: THREE.Vector3; from: THREE.Vector3; to: THREE.Vector3; k: number; side: number }

/**
 * 키 포즈와 IK로 움직이는 회색 인체.
 * 발은 땅에 고정돼 있다가 몸이 멀어지면 한 발씩 내딛으므로 이동 중 미끄러지지 않는다.
 */
export class Body {
  readonly root = new THREE.Group();
  readonly tip = new THREE.Vector3();
  readonly hilt = new THREE.Vector3();
  private limbs = new Map<string, THREE.Mesh>();
  private current: Pose = READY;
  private feet: Foot[];
  private scale: number;
  private head: THREE.Mesh;
  private blade: THREE.Mesh;
  private trail: THREE.Mesh;
  private trailPoints: [THREE.Vector3, THREE.Vector3][] = [];
  private cloth: THREE.MeshStandardMaterial;
  private bladeMat: THREE.MeshStandardMaterial;
  private flash = 0;
  private lean = new THREE.Vector2();

  constructor(color: number, accent: number, scale: number) {
    this.scale = scale;
    this.cloth = new THREE.MeshStandardMaterial({ color, roughness: 0.75 });
    const dark = new THREE.MeshStandardMaterial({ color: new THREE.Color(color).multiplyScalar(0.55), roughness: 0.6, metalness: 0.25 });
    this.bladeMat = new THREE.MeshStandardMaterial({ color: 0xd8dde2, roughness: 0.3, metalness: 0.35, emissive: 0xff1a08, emissiveIntensity: 0 });
    const limb = (name: string, r1: number, r2: number, mat: THREE.Material) => {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r2 * scale, r1 * scale, 1, 12), mat);
      const ball = new THREE.Mesh(new THREE.SphereGeometry(r1 * scale * 1.04, 12, 8), mat);
      m.castShadow = true; m.userData.ball = ball; ball.castShadow = true;
      this.root.add(m, ball); this.limbs.set(name, m);
    };
    limb('spine', 0.135, 0.155, this.cloth); limb('chest', 0.165, 0.19, dark); limb('neck', 0.055, 0.05, this.cloth);
    for (const s of ['L', 'R']) {
      limb('clav' + s, 0.08, 0.09, dark);
      limb('upper' + s, 0.068, 0.055, this.cloth); limb('fore' + s, 0.055, 0.042, dark);
      limb('hip' + s, 0.1, 0.1, this.cloth);
      limb('thigh' + s, 0.098, 0.07, this.cloth); limb('shin' + s, 0.07, 0.05, dark); limb('foot' + s, 0.052, 0.04, dark);
    }
    this.head = new THREE.Mesh(new THREE.SphereGeometry(0.118 * scale, 20, 14), dark); this.head.scale.set(0.88, 1.12, 1); this.head.castShadow = true;
    this.blade = new THREE.Mesh(new THREE.BoxGeometry(0.045 * scale, 1, 0.014 * scale), this.bladeMat); this.blade.castShadow = true;
    limb('grip', 0.018, 0.02, dark);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(24 * 2 * 3), 3));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(24 * 2 * 4), 4));
    const index: number[] = [];
    for (let i = 0; i < 23; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    g.setIndex(index);
    this.trail = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: accent, vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending }));
    this.trail.frustumCulled = false;
    this.root.add(this.head, this.blade, this.trail);
    this.feet = [-1, 1].map(side => ({ pos: new THREE.Vector3(NaN), from: new THREE.Vector3(), to: new THREE.Vector3(), k: 1, side }));
  }

  hurt(): void { this.flash = 1; }

  private jolt: { pose: Pose; t: number; hold: number; fade: number; amount: number } | null = null;
  private mirror = false;
  /** 패링 성공: 주인공은 칼을 밀어내고, 보스는 칼이 튕겨 몸이 열린다. */
  deflect(perfect: boolean): void {
    this.jolt = { pose: this.mirror ? DEFLECT_LEFT : DEFLECT, t: 0, hold: 70, fade: perfect ? 230 : 150, amount: perfect ? 1 : 0.6 };
    this.mirror = !this.mirror;
  }
  repelled(perfect: boolean): void { this.jolt = { pose: REPELLED, t: 0, hold: perfect ? 130 : 50, fade: perfect ? 300 : 170, amount: perfect ? 1 : 0.5 }; }

  private place(name: string, a: THREE.Vector3, b: THREE.Vector3): void {
    const m = this.limbs.get(name)!, d = b.clone().sub(a), len = Math.max(0.001, d.length());
    m.position.copy(a).addScaledVector(d, 0.5); m.scale.set(1, len, 1);
    m.quaternion.setFromUnitVectors(UP, d.divideScalar(len));
    (m.userData.ball as THREE.Mesh).position.copy(a);
  }

  /** 지금 상태에 맞는 목표 포즈와 따라가는 속도 */
  private target(f: Fighter): [Pose, number] {
    switch (f.state) {
      case 'attack': {
        const a = ATTACKS[f.attack!], s = SWINGS[f.attack!];
        const strike = a.startup - Math.min(70, a.startup * 0.3);
        if (f.t < strike) {
          const k = easeOut(clamp(f.t / (strike * 0.72)));
          return [blend(this.current, s.windup, 0.25 + 0.75 * k), 18 + 14 * (1 - a.startup / 900)];
        }
        const k = clamp((f.t - strike) / (a.startup + a.active * 0.75 - strike));
        if (k < 1) return [k < 0.5 ? blend(s.windup, s.mid, k * 2) : blend(s.mid, s.end, k * 2 - 1), 90];
        const r = clamp((f.t - a.startup - a.active - a.recovery * 0.35) / (a.recovery * 0.65));
        return [blend(s.end, READY, r * r * (3 - 2 * r)), 22];
      }
      case 'parry': return [this.mirror ? PARRY_LEFT : PARRY, 55];
      case 'guard': return [GUARD, 24];
      case 'dodge': return [DODGE, 20];
      case 'hit': return [blend(HIT, READY, clamp(f.t / 420) ** 2), 32];
      case 'recoil': return [blend(HIT, READY, clamp(f.t / 650) ** 3), 26];
      case 'broken': return [BROKEN, 9];
      case 'dead': return [{ ...BROKEN, crouch: 0.6, lean: 0.95 }, 5];
      case 'heal': return [HEAL, 12];
      case 'phase': return [f.t < 500 ? BROKEN : ROAR, 9];
      default: return [blend(READY, RUN, clamp((Math.hypot(f.vx, f.vz) - 2.6) / 2.4)), 12];
    }
  }

  update(f: Fighter, dt: number, time: number): void {
    const S = this.scale, sec = dt / 1000;
    const [goal, rate] = this.target(f);
    this.current = blend(this.current, goal, 1 - Math.exp(-rate * sec));
    if (this.jolt) {
      const j = this.jolt; j.t += dt;
      const w = j.amount * (j.t < j.hold ? 1 : 1 - clamp((j.t - j.hold) / j.fade));
      this.current = blend(this.current, j.pose, w * (1 - Math.exp(-60 * sec)));
      if (j.t > j.hold + j.fade) this.jolt = null;
    }
    const p = this.current;
    const fwd = new THREE.Vector3(Math.sin(f.yaw), 0, Math.cos(f.yaw));
    const right = new THREE.Vector3(-Math.cos(f.yaw), 0, Math.sin(f.yaw));
    const speed = Math.hypot(f.vx, f.vz);
    const jump = f.state === 'attack' && f.attack === 'leap' ? Math.sin(clamp((f.t - 330) / 530) * Math.PI) * 1.3 : 0;
    const breathe = Math.sin(time * 0.0021) * 0.012;

    // 가속 방향으로 몸을 기울인다.
    const k = 1 - Math.exp(-9 * sec);
    this.lean.x += (f.vx * 0.022 - this.lean.x) * k; this.lean.y += (f.vz * 0.022 - this.lean.y) * k;

    const base = new THREE.Vector3(f.x, jump, f.z);
    this.step(base, fwd, right, speed, f, dt, jump);
    const bob = Math.abs(this.feet[0].k < 1 ? Math.sin(this.feet[0].k * Math.PI) : Math.sin(this.feet[1].k * Math.PI)) * 0.03 * Math.min(1, speed / 4);
    const hip = base.clone().addScaledVector(UP, (0.93 - p.crouch + bob) * S).addScaledVector(fwd, -p.lean * 0.12 * S);

    const spin = (a: number) => [
      fwd.clone().multiplyScalar(Math.cos(a)).addScaledVector(right, Math.sin(a)),
      right.clone().multiplyScalar(Math.cos(a)).addScaledVector(fwd, -Math.sin(a)),
    ] as const;
    const [, hipRight] = spin(p.twist * 0.35);
    const [chestFwd, chestRight] = spin(p.twist);
    const spineDir = UP.clone().multiplyScalar(Math.cos(p.lean)).addScaledVector(fwd, Math.sin(p.lean));
    spineDir.x += this.lean.x; spineDir.z += this.lean.y; spineDir.normalize();
    const waist = hip.clone().addScaledVector(UP, 0.05 * S);
    const chest = hip.clone().addScaledVector(spineDir, 0.28 * S);
    const neck = hip.clone().addScaledVector(spineDir, (0.52 + breathe) * S);
    const headBase = neck.clone().addScaledVector(spineDir, 0.07 * S).addScaledVector(UP, 0.05 * S);
    this.place('spine', waist, chest); this.place('chest', chest, neck.clone().addScaledVector(spineDir, -0.06 * S)); this.place('neck', neck, headBase);
    this.head.position.copy(headBase).addScaledVector(UP, 0.1 * S).addScaledVector(fwd, 0.03 * S);
    this.head.rotation.set(0, f.yaw, 0);

    // 칼: 웅크림과 기울기에 맞춰 상체와 함께 움직인다.
    const local = (v: V3) => right.clone().multiplyScalar(v[0]).addScaledVector(UP, v[1]).addScaledVector(fwd, v[2]);
    const grip = base.clone().add(local(p.grip).multiplyScalar(S)).addScaledVector(UP, (-p.crouch * 0.6 + breathe) * S);
    grip.x += this.lean.x * 0.4 * S; grip.z += this.lean.y * 0.4 * S;
    const dir = local(p.blade).normalize();
    const shoulders = neck.clone().addScaledVector(spineDir, -0.05 * S);
    for (const [name, side] of [['R', 1], ['L', -1]] as const) {
      const shoulder = shoulders.clone().addScaledVector(chestRight, side * 0.2 * S);
      const drink = f.state === 'heal' && side < 0;
      const free = f.state === 'dodge' || f.state === 'broken' || f.state === 'dead' || f.state === 'hit' || (f.state === 'move' && speed > 4);
      let hand = grip.clone().addScaledVector(dir, side < 0 ? -0.13 * S : 0);
      if (side < 0 && free) hand = shoulder.clone().addScaledVector(chestRight, -0.16 * S).addScaledVector(UP, -0.4 * S).addScaledVector(chestFwd, (0.12 + Math.sin(time * 0.012) * 0.1 * Math.min(1, speed / 4)) * S);
      if (drink) hand = this.head.position.clone().addScaledVector(fwd, 0.15 * S).addScaledVector(UP, -0.04 * S);
      const pole = UP.clone().multiplyScalar(-1).addScaledVector(chestRight, side * 0.7).addScaledVector(fwd, -0.3);
      const elbow = joint(shoulder, hand, 0.29 * S, 0.28 * S, pole);
      if (side > 0) grip.copy(hand); // 팔이 닿지 않으면 칼이 손을 따라온다.
      this.place('clav' + name, shoulders, shoulder); this.place('upper' + name, shoulder, elbow); this.place('fore' + name, elbow, hand);
    }
    this.place('grip', grip.clone().addScaledVector(dir, -0.2 * S), grip.clone().addScaledVector(dir, 0.08 * S));
    this.hilt.copy(grip).addScaledVector(dir, 0.08 * S); this.tip.copy(grip).addScaledVector(dir, 1.06 * S);
    if (this.tip.y < 0.03) this.tip.y = 0.03;
    const edge = this.tip.clone().sub(this.hilt), length = edge.length();
    this.blade.position.copy(this.hilt).addScaledVector(edge, 0.5); this.blade.scale.y = length;
    this.blade.quaternion.setFromUnitVectors(UP, edge.divideScalar(length));

    this.feet.forEach((foot, i) => {
      const name = i ? 'R' : 'L';
      const socket = hip.clone().addScaledVector(hipRight, foot.side * 0.1 * S);
      const lift = foot.k < 1 ? Math.sin(foot.k * Math.PI) * (0.08 + Math.min(0.14, speed * 0.03)) : 0;
      const ankle = foot.pos.clone().addScaledVector(UP, (0.08 + lift) * S);
      const knee = joint(socket, ankle, 0.45 * S, 0.44 * S, fwd.clone().addScaledVector(right, foot.side * 0.25));
      this.place('hip' + name, hip, socket); this.place('thigh' + name, socket, knee); this.place('shin' + name, knee, ankle);
      this.place('foot' + name, ankle.clone().addScaledVector(UP, -0.03 * S), ankle.clone().addScaledVector(UP, -0.04 * S).addScaledVector(fwd, 0.17 * S).addScaledVector(right, foot.side * 0.04 * S));
    });

    this.flash = Math.max(0, this.flash - sec * 7);
    this.cloth.emissive.setRGB(this.flash * 0.8, this.flash * 0.75, this.flash * 0.7);
    this.drawTrail(f);
  }

  private step(base: THREE.Vector3, fwd: THREE.Vector3, right: THREE.Vector3, speed: number, f: Fighter, dt: number, jump: number): void {
    const S = this.scale;
    const stance = f.state === 'attack' || f.state === 'guard' || f.state === 'parry' ? 0.3 : 0.17;
    const stride = (0.16 + Math.min(0.3, speed * 0.07)) * S;
    const duration = speed > 3 ? 150 : speed > 1 ? 210 : 260;
    this.feet.forEach((foot, i) => {
      const home = base.clone().setY(jump).addScaledVector(right, foot.side * (stance === 0.3 ? 0.17 : 0.13) * S).addScaledVector(fwd, -foot.side * stance * S * (speed > 3 ? 0 : 1));
      if (Number.isNaN(foot.pos.x) || jump > 0.02 || foot.pos.distanceTo(home) > 1.6 * S) { foot.pos.copy(home); foot.k = 1; return; }
      foot.pos.y = 0;
      const other = this.feet[1 - i];
      if (foot.k >= 1 && foot.pos.distanceTo(home) > stride && (other.k >= 1 || other.k > 0.75) && foot.pos.distanceTo(home) >= other.pos.distanceTo(home) * (other.k >= 1 ? 0.98 : 0)) {
        foot.from.copy(foot.pos); foot.k = 0;
      }
      if (foot.k < 1) {
        foot.k = Math.min(1, foot.k + dt / duration);
        // 착지하는 순간의 몸 위치를 앞질러 디딘다.
        const ahead = (duration * (1 - foot.k) + 70) / 1000;
        foot.to.copy(home).add(new THREE.Vector3(f.vx * ahead, 0, f.vz * ahead));
        const e = foot.k * foot.k * (3 - 2 * foot.k);
        foot.pos.lerpVectors(foot.from, foot.to, e);
      }
    });
  }

  private drawTrail(f: Fighter): void {
    const a = f.state === 'attack' ? ATTACKS[f.attack!] : null;
    const live = a && f.t > a.startup - 60 && f.t < a.startup + a.active + 40;
    if (live) this.trailPoints.unshift([this.hilt.clone().lerp(this.tip, 0.35), this.tip.clone()]);
    if (!live || this.trailPoints.length > 24) this.trailPoints.pop();
    const pos = this.trail.geometry.attributes.position, col = this.trail.geometry.attributes.color;
    const n = this.trailPoints.length;
    for (let i = 0; i < 24; i++) {
      const q = this.trailPoints[Math.min(i, n - 1)];
      if (!q) break;
      pos.setXYZ(i * 2, q[0].x, q[0].y, q[0].z); pos.setXYZ(i * 2 + 1, q[1].x, q[1].y, q[1].z);
      const alpha = i < n ? (1 - i / n) ** 2 * 0.6 : 0;
      col.setXYZW(i * 2, 1, 1, 1, 0); col.setXYZW(i * 2 + 1, 1, 1, 1, alpha);
    }
    this.trail.visible = n > 1; pos.needsUpdate = col.needsUpdate = true;
  }

  /** 붉은 공격 경고 */
  danger(on: boolean): void { this.bladeMat.emissiveIntensity = on ? 3.2 : 0; }
}
