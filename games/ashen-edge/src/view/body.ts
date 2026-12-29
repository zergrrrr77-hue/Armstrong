// 몸의 움직임을 푸는 계산기. DOM과 에셋 없이 동작하며, 결과는 뼈마다 위치와 회전(기본 자세 기준)이다.
import { Quaternion, Vector3 } from 'three';
import { ATTACKS } from '../sim/tuning.ts';
import type { Fighter } from '../sim/world.ts';
import { BOSSGUARD, BOSSHIT, BOSSRUN, BOSSKNEEL, BROKEN, CLIPS, DEATH, DEFLECT, DEFLECT_LEFT, GUARD, HEAL, HIT, I, LANDING, LOOM, N, PARRY, PARRY_LEFT, PHASE, READY, REPELLED, RUN, mix, sample } from './poses.ts';
import type { Pose } from './poses.ts';
import { RIGS } from './warrior-rig.ts';

export type Kind = 'player' | 'boss';
export const BONES = ['hips', 'spine', 'chest', 'neck', 'head', ...['L', 'R'].flatMap(s => ['clav', 'pauld', 'upper', 'elbow', 'fore', 'wrist', 'hand', 'tasset', 'thigh', 'knee', 'shin', 'foot', 'toe'].map(b => b + s)), 'charm', 'sword'];
const B = Object.fromEntries(BONES.map((b, i) => [b, i])) as Record<string, number>;
const clamp = (x: number, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const ease = (k: number) => k * k * (3 - 2 * k);
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const decay = (rate: number, sec: number) => 1 - Math.exp(-rate * sec);
/** 구간별 선형표 */
const table = (x: number, xs: number[], ys: number[]) => { let i = 0; while (i < xs.length - 2 && x > xs[i + 1]) i++; return lerp(ys[i], ys[i + 1], clamp((x - xs[i]) / (xs[i + 1] - xs[i]))); };

// 매 프레임 새로 만들지 않도록 돌려 쓰는 임시값
const v = Array.from({ length: 24 }, () => new Vector3()), q = Array.from({ length: 10 }, () => new Quaternion());
const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0), Z = new Vector3(0, 0, 1);

/** y축과 보조축으로 만드는 회전 */
const bx = new Vector3(), by = new Vector3(), bz = new Vector3();
function basis(out: Quaternion, y: Vector3, hint: Vector3): Quaternion {
  by.copy(y).normalize(); bz.copy(hint).addScaledVector(by, -hint.dot(by));
  if (bz.lengthSq() < 1e-8) { bz.set(by.y, by.z, by.x); bz.addScaledVector(by, -bz.dot(by)); }
  bz.normalize(); bx.crossVectors(by, bz);
  const m00 = bx.x, m10 = bx.y, m20 = bx.z, m01 = by.x, m11 = by.y, m21 = by.z, m02 = bz.x, m12 = bz.y, m22 = bz.z, t = m00 + m11 + m22;
  if (t > 0) { const s = 0.5 / Math.sqrt(t + 1); return out.set((m21 - m12) * s, (m02 - m20) * s, (m10 - m01) * s, 0.25 / s); }
  if (m00 > m11 && m00 > m22) { const s = 2 * Math.sqrt(1 + m00 - m11 - m22); return out.set(0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s); }
  if (m11 > m22) { const s = 2 * Math.sqrt(1 + m11 - m00 - m22); return out.set((m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s); }
  const s = 2 * Math.sqrt(1 + m22 - m00 - m11); return out.set((m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s);
}
/** 두 관절 IK. mid에 가운데 관절, end는 닿을 수 있는 거리로 당겨진다. */
const jd = new Vector3(), jb = new Vector3();
function twoBone(a: Vector3, end: Vector3, l1: number, l2: number, pole: Vector3, mid: Vector3): void {
  jd.copy(end).sub(a); const d = clamp(jd.length(), Math.abs(l1 - l2) + 0.02, (l1 + l2) * 0.9985); jd.normalize(); end.copy(a).addScaledVector(jd, d);
  const x = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - x * x));
  jb.copy(pole).addScaledVector(jd, -pole.dot(jd)); if (jb.lengthSq() < 1e-8) jb.set(0, 0, 1); jb.normalize();
  mid.copy(a).addScaledVector(jd, x).addScaledVector(jb, h);
}

interface Side {
  s: 1 | -1; clav: number; pauld: number; upper: number; elbow: number; fore: number; wrist: number; hand: number; tasset: number; thigh: number; knee: number; shin: number; foot: number; toe: number;
  clavOff: Vector3; upperOff: Vector3; upperRest: Quaternion; foreRest: Quaternion; upperLen: number; foreLen: number; foreAxis: Vector3;
  handRest: Quaternion; gripOff: Vector3; knuckle: Vector3;
  thighOff: Vector3; thighRest: Quaternion; shinRest: Quaternion; thighLen: number; shinLen: number; ankle: number; ballOff: Vector3; footYaw: number;
}
interface Foot { pos: Vector3; from: Vector3; to: Vector3; k: number; dur: number; down: boolean; lift: number; pitch: number; yaw: number; stance: number; stride: string }

export class Body {
  readonly kind: Kind;
  readonly scale: number;
  /** 뼈 위치(월드, 크기 적용)와 회전 */
  readonly pos = BONES.map(() => new Vector3());
  readonly rot = BONES.map(() => new Quaternion());
  readonly rest: Vector3[];
  readonly tip = new Vector3(0, 1, 0);
  readonly hilt = new Vector3(0, 1, 0);
  /** 몸이 선 자리 (천 시뮬레이션의 기준점) */
  readonly base = new Vector3();
  /** 바라볼 월드 좌표. 없으면 정면 */
  look: Vector3 | null = null;
  readonly pose: Pose;
  private goal: Pose = new Float32Array(N);
  private raw: Pose = new Float32Array(N);
  private offset: Pose = new Float32Array(N);
  private speedOffset: Pose = new Float32Array(N);
  private last: Pose = new Float32Array(N);
  private rate = 20;
  private key = '';
  private lastT = 0;
  private started = false;
  private jolt: { pose: Pose; t: number; hold: number; fade: number; amount: number } | null = null;
  private joltW = 0;
  private mirror = false;
  private sides: Side[];
  private feet: Foot[];
  private phase = 0;
  private gait = 0;
  private speed = 0;
  private vel = new Vector3();
  private accel = new Vector3();
  private localVel = new Vector3();
  private dodge = new Vector3(0, 0, -1);
  private headYaw = 0;
  private headPitch = 0;
  private kick = new Vector3();
  private kickV = new Vector3();
  private charm = new Vector3();
  private charmV = new Vector3();
  private lag = new Vector3();
  private lagV = new Vector3();
  private yaw = 0;
  private spine: { hip: Vector3; spine: Vector3; chest: Vector3; neck: Vector3; charm: Vector3 };
  private blade: number;
  private guardLen: number;
  private leftGrip: number;
  private airborne = 0;

  constructor(kind: Kind) {
    this.kind = kind; this.scale = kind === 'boss' ? 1.22 : 1;
    this.pose = (kind === 'boss' ? LOOM : READY).slice();
    this.blade = kind === 'boss' ? 1.27 : 1.07; this.guardLen = kind === 'boss' ? 0.155 : 0.10; this.leftGrip = kind === 'boss' ? -0.155 : -0.115;
    const rig = RIGS[kind], J = (b: string) => new Vector3().fromArray(rig.joints[b]), sub = (a: string, b: string) => J(a).sub(J(b));
    this.rest = BONES.map(J);
    this.spine = { hip: J('hips'), spine: sub('spine', 'hips'), chest: sub('chest', 'spine'), neck: sub('neck', 'chest'), charm: sub('charm', 'hips') };
    this.sides = (['L', 'R'] as const).map(n => {
      const s = n === 'L' ? 1 : -1, id = (b: string) => B[b + n], flip = (a: number[]) => new Vector3(a[0] * s, a[1], a[2]);
      const ua = sub('elbow' + n, 'upper' + n), fa = sub('hand' + n, 'fore' + n), normal = new Vector3().crossVectors(ua, fa).normalize(), leg = sub('knee' + n, 'thigh' + n), shin = sub('foot' + n, 'shin' + n), toe = sub('toe' + n, 'foot' + n);
      return {
        s: s as 1 | -1, clav: id('clav'), pauld: id('pauld'), upper: id('upper'), elbow: id('elbow'), fore: id('fore'), wrist: id('wrist'), hand: id('hand'), tasset: id('tasset'), thigh: id('thigh'), knee: id('knee'), shin: id('shin'), foot: id('foot'), toe: id('toe'),
        clavOff: sub('clav' + n, 'chest'), upperOff: sub('upper' + n, 'clav' + n), upperRest: basis(new Quaternion(), ua, normal).invert(), foreRest: basis(new Quaternion(), fa, normal).invert(), upperLen: ua.length(), foreLen: fa.length(), foreAxis: fa.clone().normalize(),
        handRest: basis(new Quaternion(), flip(rig.grip.axis), flip(rig.grip.knuckle)).invert(), gripOff: flip(rig.grip.center).sub(J('hand' + n)), knuckle: flip(rig.grip.knuckle),
        thighOff: sub('thigh' + n, 'hips'), thighRest: basis(new Quaternion(), leg, Z).invert(), shinRest: basis(new Quaternion(), shin, Z).invert(), thighLen: leg.length(), shinLen: shin.length(), ankle: rig.joints['foot' + n][1], ballOff: toe.clone().setY(-rig.joints['foot' + n][1] + 0.012), footYaw: Math.atan2(toe.x, toe.z),
      };
    });
    this.feet = [0, 1].map(() => ({ pos: new Vector3(NaN), from: new Vector3(), to: new Vector3(), k: 1, dur: 200, down: true, lift: 0, pitch: 0, yaw: 0, stance: 0, stride: '' }));
  }

  /** 패링 성공: 주인공은 칼을 밀어내고, 보스는 칼이 튕겨 몸이 열린다. */
  deflect(perfect: boolean): void {
    this.jolt = { pose: this.mirror ? DEFLECT_LEFT : DEFLECT, t: 0, hold: 70, fade: perfect ? 260 : 170, amount: perfect ? 1 : 0.6 };
    this.mirror = !this.mirror;
  }
  repelled(perfect: boolean): void { this.jolt = { pose: REPELLED, t: 0, hold: perfect ? 130 : 50, fade: perfect ? 340 : 190, amount: perfect ? 1 : 0.5 }; this.kickV.z -= perfect ? 5 : 2.5; }
  /** 맞은 충격을 상체와 머리에 준다. */
  hurt(): void { this.kickV.z -= 4.5; this.kickV.x += this.mirror ? 3 : -3; this.mirror = !this.mirror; }

  /** 상태에 맞는 목표 자세를 out에 쓴다. */
  private target(out: Pose, f: Fighter, now: number): void {
    const boss = this.kind === 'boss', idle = boss ? LOOM : READY; this.rate = 16;
    switch (f.state) {
      case 'attack': sample(out, CLIPS[f.attack!], f.t, boss ? 55 : 32); this.rate = boss ? 17 : 26; break;
      case 'parry': out.set(this.mirror ? PARRY_LEFT : PARRY); this.rate = 48; break;
      case 'guard': out.set(boss ? BOSSGUARD : GUARD); this.rate = 24; break;
      case 'dodge': this.evade(out, f); this.rate = 30; break;
      case 'hit': mix(out, HIT, READY, ease(clamp((f.t - 120) / 300))); this.rate = 34; break;
      case 'recoil': mix(out, BOSSHIT, LOOM, ease(clamp((f.t - 260) / 390))); this.rate = 28; break;
      case 'broken': {
        const end = boss ? 2500 : 1300, up = ease(clamp((f.t - end + 420) / 420)); mix(out, boss ? BOSSKNEEL : BROKEN, idle, up);
        out[I.lean] += Math.sin(now * 0.0062) * 0.035 * (1 - up); out[I.npit] += Math.sin(now * 0.0062 + 0.7) * 0.05 * (1 - up);
        this.rate = 11; break;
      }
      case 'dead': sample(out, DEATH[this.kind], f.t, 40); this.rate = 16; break;
      case 'heal': {
        const k = ease(clamp(f.t / 260)) * (1 - ease(clamp((f.t - 640) / 210))); mix(out, READY, HEAL, k); this.rate = 18;
        out[I.npit] -= 0.18 * ease(clamp((f.t - 300) / 250)) * k; break;
      }
      case 'phase': sample(out, PHASE, f.t, 40); this.rate = 18;
        if (f.t > 950 && f.t < 1560) { const s = Math.sin(now * 0.055) * 0.03; out[I.nyaw] += s; out[I.lean] += s * 0.5; out[I.ly] += s; } break;
      default: { const w = ease(clamp((this.speed - (boss ? 2.7 : 2.2)) / 2)); mix(out, idle, boss ? BOSSRUN : RUN, w); this.rate = 13; }
    }
  }

  /** 회피: 몸을 낮춰 이동 방향으로 던지고, 앞발로 착지해 미끄러지며 선다. */
  private evade(out: Pose, f: Fighter): void {
    const t = f.t / 550, d = this.dodge, launch = ease(clamp(t / 0.14)), land = ease(clamp((t - 0.52) / 0.22)), up = ease(clamp((t - 0.70) / 0.30)), a = launch * (1 - land), side = d.x, fwd = d.z;
    out.set(READY);
    out[I.hy] = -0.07 - 0.20 * a - 0.27 * land * (1 - up); out[I.hz] = fwd * 0.10 * a; out[I.hx] = -side * 0.12 * a;
    out[I.lean] = 0.18 + fwd * 0.52 * a + 0.34 * land * (1 - up) + (fwd < 0 ? 0.24 * a : 0); out[I.side] = -side * 0.62 * a - side * -0.20 * land * (1 - up);
    out[I.hpit] = 0.10 + fwd * 0.30 * a; out[I.hrol] = -side * 0.30 * a; out[I.hyaw] = lerp(0.34, -side * 0.55, a); out[I.yaw] = lerp(0.30, 0.55 - side * 0.35, a);
    out[I.nrol] = side * 0.35 * a; out[I.npit] = -0.12 * a; out[I.two] = up; out[I.lx] = 0.30; out[I.ly] = -0.24; out[I.lz] = 0.16 - 0.22 * a;
    out[I.gx] = lerp(0.12, 0.38, 1 - up); out[I.gy] = lerp(1.04, 0.98, 1 - up); out[I.gz] = lerp(0.34, 0.06, 1 - up); out[I.bx] = lerp(-0.12, 0.62, 1 - up); out[I.by] = lerp(0.62, -0.12, 1 - up); out[I.bz] = lerp(0.78, -0.62, 1 - up);
    out[I.er] = 0.4; out[I.el] = 0.6;
  }

  update(f: Fighter, dt: number, now: number): void {
    const S = this.scale, sec = Math.min(dt, 100) / 1000, boss = this.kind === 'boss';
    const key = f.state + (f.attack && f.state === 'attack' ? f.attack : ''), entered = key !== this.key || f.t < this.lastT - 1; this.lastT = f.t;
    // 속도와 가속도 (월드, 부드럽게)
    if (sec > 0) {
      const k = decay(14, sec), px = this.vel.x, pz = this.vel.z; this.vel.x += (f.vx - px) * k; this.vel.z += (f.vz - pz) * k; const ka = decay(12, sec);
      this.accel.x += (clamp((this.vel.x - px) / sec, -40, 40) - this.accel.x) * ka; this.accel.z += (clamp((this.vel.z - pz) / sec, -40, 40) - this.accel.z) * ka;
      let turn = f.yaw - this.yaw; turn = Math.atan2(Math.sin(turn), Math.cos(turn)); this.lagV.y += -turn * 5; this.yaw = f.yaw;
    }
    this.speed = Math.hypot(this.vel.x, this.vel.z) / S;
    const cy = Math.cos(f.yaw), sy = Math.sin(f.yaw);
    // 몸 기준 속도: x 왼쪽, z 앞
    this.localVel.set(this.vel.x * cy - this.vel.z * sy, 0, this.vel.x * sy + this.vel.z * cy).divideScalar(S);
    if (entered && f.state === 'dodge') { const l = Math.hypot(f.vx, f.vz) || 1; this.dodge.set((f.vx * cy - f.vz * sy) / l, 0, (f.vx * sy + f.vz * cy) / l); if (l === 1) this.dodge.set(0, 0, -1); }

    // ---- 자세: 새 상태로 넘어갈 때 남은 차이를 관성으로 줄인다 ----
    this.target(this.raw, f, now);
    if (!this.started) { this.pose.set(this.raw); this.last.set(this.raw); this.started = true; }
    else if (entered) for (let i = 0; i < N; i++) {
      this.offset[i] = this.last[i] + this.offset[i] - this.raw[i];
    }
    this.last.set(this.raw); this.key = key;
    const w = this.rate, e = Math.exp(-w * sec);
    for (let i = 0; i < N; i++) {
      const o = this.offset[i], s = this.speedOffset[i], j = s + w * o;
      this.offset[i] = (o + j * sec) * e; this.speedOffset[i] = (s - w * j * sec) * e; this.goal[i] = this.raw[i] + this.offset[i];
      if (entered) this.speedOffset[i] *= 0.6;
    }
    if (this.jolt) {
      const j = this.jolt; j.t += dt; const want = j.amount * (j.t < j.hold ? 1 : 1 - ease(clamp((j.t - j.hold) / j.fade)));
      this.joltW = j.t < j.hold ? this.joltW + (want - this.joltW) * decay(75, sec) : want;
      mix(this.goal, this.goal, j.pose, this.joltW); if (j.t > j.hold + j.fade) { this.jolt = null; this.joltW = 0; }
    }
    const p = this.pose; p.set(this.goal);

    // ---- 걸음 ----
    const air = f.state === 'attack' && f.attack === 'leap' ? Math.sin(clamp((f.t - 330) / 530) * Math.PI) * 1.3 : 0;
    this.airborne = air; this.base.set(f.x, air, f.z);
    const moving = (f.state === 'move' || f.state === 'guard' || f.state === 'heal') && this.speed > 0.35;
    this.gait += ((moving ? 1 : 0) - this.gait) * decay(moving ? 14 : 18, sec);
    this.steps(f, p, dt, cy, sy, moving);
    const g = this.gait, run = clamp((this.speed - 2.4) / 2), c1 = this.phase * Math.PI * 2, lv = this.localVel, sp = Math.max(0.01, this.speed);
    const back = lv.z < -0.35 * sp ? -1 : 1, strafe = Math.atan2(lv.x * back, Math.abs(lv.z) + 0.001) * clamp(this.speed / 2) * g;
    // 왼발 디딤 중앙에서 cos가 1
    const duty = this.duty(), L = Math.cos(c1 - duty * Math.PI), bounce = Math.cos(2 * (c1 - duty * Math.PI));
    p[I.hy] += g * (lerp(0.012, -0.035, run) * bounce - 0.02 * run); p[I.hx] += -L * 0.022 * g * (1 - run * 0.5);
    p[I.hrol] += L * 0.05 * g; p[I.hyaw] += -strafe * 0.72 + Math.sin(c1 - duty * Math.PI) * lerp(0.08, 0.20, run) * g * back; p[I.yaw] += -strafe * 0.16 - Math.sin(c1 - duty * Math.PI) * lerp(0.05, 0.20, run) * g * back;
    p[I.side] += -L * 0.03 * g; p[I.lz] += Math.sin(c1 - duty * Math.PI) * -0.26 * run * g * (1 - p[I.two]); p[I.ly] += Math.abs(Math.sin(c1)) * 0.10 * run * g;
    p[I.gz] += Math.sin(c1 - duty * Math.PI) * 0.09 * run * g; p[I.gy] += bounce * 0.02 * run * g;
    // 숨: 가만히 있을 때 가슴이 부풀고 칼끝이 늦게 따라온다. 보스는 느리고 깊다.
    const calm = (1 - g) * (f.state === 'move' ? 1 : 0.4), bf = boss ? 0.0016 : 0.0023, br = Math.sin(now * bf), br2 = Math.sin(now * bf - 0.9);
    p[I.lean] += -br * 0.022 * calm; p[I.hy] += br * 0.006 * calm; p[I.gy] += br2 * 0.011 * calm; p[I.by] += br2 * 0.03 * calm; p[I.hx] += Math.sin(now * bf * 0.43) * 0.016 * calm; p[I.nyaw] += Math.sin(now * bf * 0.31) * 0.05 * calm;
    // 가속하는 쪽으로 기울고, 충격은 용수철처럼 되돌아온다.
    const ax = (this.accel.x * cy - this.accel.z * sy) / S, az = (this.accel.x * sy + this.accel.z * cy) / S, free = f.state === 'move' || f.state === 'guard' ? 1 : 0.25;
    p[I.lean] += clamp(az * 0.010 + lv.z * 0.012, -0.22, 0.26) * free; p[I.side] -= clamp(ax * 0.010 + lv.x * 0.020, -0.24, 0.24) * free;
    const n = Math.max(1, Math.ceil(sec / 0.008)), h = sec / n;
    for (let i = 0; i < n; i++) {
      this.kickV.addScaledVector(this.kick, -190 * h).multiplyScalar(Math.exp(-15 * h)); this.kick.addScaledVector(this.kickV, h);
      this.lagV.addScaledVector(this.lag, -110 * h).multiplyScalar(Math.exp(-11 * h)); this.lag.addScaledVector(this.lagV, h);
    }
    p[I.lean] += clamp(this.kick.z, -0.35, 0.35); p[I.yaw] += clamp(this.kick.x, -0.3, 0.3); p[I.npit] -= clamp(this.kick.z, -0.4, 0.4) * 0.8;

    this.solve(f, p, sec, cy, sy);
  }

  private duty(): number { return table(this.speed, [0.5, 2, 4, 5.4], [0.66, 0.60, 0.40, 0.33]); }

  private steps(f: Fighter, p: Pose, dt: number, cy: number, sy: number, moving: boolean): void {
    const S = this.scale, sec = dt / 1000, sp = Math.max(this.speed, 0.4), stepLen = table(sp, [0.5, 2, 4, 5.4], [0.34, 0.70, 1.12, 1.42]), cycle = 2 * stepLen / sp, duty = this.duty();
    const dodge = f.state === 'dodge' && f.t < 300, loose = this.airborne > 0.02 || dodge, kneel = f.state === 'dead' || f.state === 'broken' || f.state === 'phase';
    if (moving) this.phase = (this.phase + sec / cycle) % 1;
    const bx = f.x, bz = f.z;
    this.feet.forEach((foot, i) => {
      const left = i === 0, hx = p[left ? I.flx : I.frx], hz = p[left ? I.flz : I.frz], width = moving ? lerp(1, 0.75, clamp(this.speed / 5)) : 1, stand = moving ? clamp(1 - (this.speed - 0.4) / 1.6) * 0.6 : 1;
      // 발 자리: 몸 기준 [오른쪽, 앞]
      let r = hx * width, a = hz * stand;
      if (dodge) { const d = this.dodge, lead = (d.x > 0.3 ? left : d.x < -0.3 ? !left : left === d.z > 0) ? 1 : -1, k = ease(clamp(f.t / 110)); r = lerp(hx, -d.x * lead * 0.46 + hx * 0.6, k); a = lerp(hz, d.z * lead * 0.50, k); }
      const wx = bx + (-r * cy + a * sy) * S, wz = bz + (r * sy + a * cy) * S, home = v[0].set(wx, 0, wz);
      if (Number.isNaN(foot.pos.x) || foot.pos.distanceTo(home) > 2.2 * S) { foot.pos.copy(home); foot.k = 1; foot.down = true; }
      const wantYaw = kneel ? 0 : (left ? 0.16 : -0.30) * (moving ? 0.35 : 1);
      if (loose) { // 떠 있는 동안 발은 몸을 따라간다.
        foot.pos.lerp(home, decay(26, sec)); foot.down = false; foot.k = 0.999; foot.lift = lerp(foot.lift, dodge ? 0.05 + 0.05 * Math.sin(clamp(f.t / 300) * Math.PI) : 0, decay(20, sec)); foot.pitch = lerp(foot.pitch, 0.7, decay(12, sec)); foot.yaw = lerp(foot.yaw, wantYaw, decay(10, sec)); foot.from.copy(foot.pos); return;
      }
      if (moving) {
        const ph = (this.phase + (left ? 0 : 0.5)) % 1, stanceT = duty * cycle;
        if (ph < duty) { if (!foot.down) { foot.down = true; foot.k = 1; } foot.stance = ph / duty; }
        else {
          if (foot.down) { foot.down = false; foot.from.copy(foot.pos); }
          const k = (ph - duty) / (1 - duty), leftT = (1 - k) * (1 - duty) * cycle + stanceT * 0.5; foot.k = k;
          foot.to.copy(home); foot.to.x += this.vel.x * leftT; foot.to.z += this.vel.z * leftT; const e = k < 0.5 ? 2 * k * k : 1 - 2 * (1 - k) * (1 - k); foot.pos.lerpVectors(foot.from, foot.to, lerp(k, e, 0.75));
        }
        const run = clamp((this.speed - 2.2) / 2.4), fwd = this.localVel.z >= -0.3 * sp ? 1 : -0.4, k = foot.down ? 0 : foot.k;
        const liftGoal = foot.down ? 0 : Math.sin(Math.PI * Math.pow(k, 0.72)) * lerp(0.075, 0.27, run);
        // 뒤꿈치 → 발바닥 → 발끝 순으로 구른다.
        const pitch = foot.down ? (foot.stance < 0.16 ? lerp(-0.26 * fwd, 0, foot.stance / 0.16) * (1 - run * 0.7) : foot.stance > 0.55 ? ease((foot.stance - 0.55) / 0.45) * lerp(0.55, 0.85, run) : 0) : lerp(lerp(0.55, 0.95, run), -0.26 * fwd, ease(clamp(k * 1.25)));
        const s = decay(60, sec); foot.lift += (liftGoal - foot.lift) * s; foot.pitch += (pitch - foot.pitch) * s; foot.yaw += (wantYaw + (this.localVel.z > -0.35 * sp ? 1 : -1) * Math.atan2(this.localVel.x, Math.abs(this.localVel.z) + 0.3) * 0.6 * clamp(this.speed / 2) - foot.yaw) * decay(14, sec);
        return;
      }
      if (this.stride(foot, i, f, dt, cy, sy, wantYaw)) return;
      // 멈췄거나 공격 중: 자리가 어긋난 발부터 한 발씩 옮긴다.
      const other = this.feet[1 - i], off = Math.hypot(foot.pos.x - wx, foot.pos.z - wz) / S, fast = f.state === 'attack' || f.state === 'dodge' || f.state === 'parry' || f.state === 'hit' || this.speed > 1.2, offOther = other.down ? this.off(1 - i, p, bx, bz, cy, sy) : 0;
      if (!foot.down && foot.k >= 0.999) { foot.from.copy(foot.pos); foot.k = 0; foot.dur = 110; }
      if (foot.down && off > (kneel ? 0.05 : fast ? 0.13 : 0.07) && (other.down ? off >= offOther * 0.98 : other.k > (fast ? 0.55 : 0.85))) { foot.down = false; foot.k = 0; foot.from.copy(foot.pos); foot.dur = kneel ? 320 : fast ? clamp(110 + off * 90, 120, 210) : 260; }
      let lift = 0;
      if (!foot.down) {
        foot.k = Math.min(1, foot.k + dt / foot.dur); const ahead = (1 - foot.k) * foot.dur / 1000; foot.to.set(wx + this.vel.x * ahead, 0, wz + this.vel.z * ahead); foot.pos.lerpVectors(foot.from, foot.to, ease(foot.k)); lift = Math.sin(foot.k * Math.PI) * clamp(foot.from.distanceTo(foot.to) * 0.16, 0.02, 0.11);
        if (foot.k >= 1) foot.down = true;
      }
      const s = decay(kneel ? 9 : 24, sec); foot.lift += (lift - foot.lift) * Math.min(1, s * 2); foot.pitch += (p[left ? I.hl : I.hr] - foot.pitch) * s; if (!foot.down || kneel) foot.yaw += (wantYaw - foot.yaw) * s;
    });
  }
  /** 공격의 내딛는 걸음: 앞발은 칼이 닿을 때 맞춰 착지하고 뒷발은 끌려온다. */
  private stride(foot: Foot, i: number, f: Fighter, dt: number, cy: number, sy: number, yaw: number): boolean {
    if (f.state !== 'attack' || f.attack === 'leap') { foot.stride = ''; return false; }
    const a = ATTACKS[f.attack!], S = this.scale, E = LANDING[f.attack!], lead = E[3] > E[1] ? 1 : 0, go = a.startup * 0.42, land = a.startup + a.active * 0.1, stop = a.startup + a.active * 0.5, t = f.t, sec = dt / 1000;
    if (t < go || t > stop + 60) return false;
    const start = a.startup * 0.45, moving = Math.hypot(f.vx, f.vz) > 0.1 || t < start, left = moving ? a.lunge * clamp((stop - t) / (stop - start)) : 0, r = E[i * 2] * S, z = E[i * 2 + 1] * S, s = decay(22, sec);
    foot.yaw += (yaw - foot.yaw) * s;
    if (i === lead) {
      if (!foot.stride) { foot.stride = 'go'; foot.from.copy(foot.pos); }
      const k = clamp((t - go) / (land - go)); if (k >= 1) { foot.down = true; foot.k = 1; foot.lift += -foot.lift * Math.min(1, s * 2); foot.pitch += -foot.pitch * s; if (foot.stride === 'go') { foot.stride = 'down'; foot.pos.lerp(foot.to, 0.8); } return true; }
      foot.down = false; foot.k = k; foot.to.set(f.x - r * cy + (z + left) * sy, 0, f.z + r * sy + (z + left) * cy); foot.pos.lerpVectors(foot.from, foot.to, ease(k));
      foot.lift += (Math.sin(Math.pow(k, 0.8) * Math.PI) * clamp(foot.from.distanceTo(foot.to) * 0.11, 0.03, 0.17) - foot.lift) * Math.min(1, s * 2.5); foot.pitch += (lerp(0.6, -0.22, ease(clamp(k * 1.2))) - foot.pitch) * s; return true;
    }
    foot.down = true; foot.k = 1; foot.lift += -foot.lift * Math.min(1, s * 2);
    const dx = foot.pos.x - f.x, dz = foot.pos.z - f.z, back = dx * sy + dz * cy, side = -dx * cy + dz * sy, max = -(0.60 * S), nr = side + (r - side) * decay(9, sec), nb = Math.max(back, max);
    if (back < max + 0.12) foot.pitch += (1.0 - foot.pitch) * s; else foot.pitch += (0.55 - foot.pitch) * s * 0.6;
    if (nb !== back) { foot.pos.x = f.x - nr * cy + nb * sy; foot.pos.z = f.z + nr * sy + nb * cy; } return true;
  }
  private off(i: number, p: Pose, bx: number, bz: number, cy: number, sy: number): number {
    const r = p[i ? I.frx : I.flx], a = p[i ? I.frz : I.flz], S = this.scale, foot = this.feet[i]; return Math.hypot(foot.pos.x - bx - (-r * cy + a * sy) * S, foot.pos.z - bz - (r * sy + a * cy) * S) / S;
  }

  /** 몸 기준 좌표(x 왼쪽, z 앞, 단위 크기)에서 관절을 풀고 마지막에 월드로 옮긴다. */
  private solve(f: Fighter, p: Pose, sec: number, cy: number, sy: number): void {
    const S = this.scale, P = this.pos, Q = this.rot, sp = this.spine;
    const hipQ = Q[B.hips].setFromAxisAngle(Y, -p[I.hyaw]).multiply(q[0].setFromAxisAngle(X, p[I.hpit])).multiply(q[0].setFromAxisAngle(Z, p[I.hrol]));
    const chestQ = Q[B.chest].setFromAxisAngle(Y, -p[I.yaw]).multiply(q[0].setFromAxisAngle(X, p[I.lean])).multiply(q[0].setFromAxisAngle(Z, p[I.side]));
    const hip = P[B.hips].set(-p[I.hx], sp.hip.y + p[I.hy], sp.hip.z + p[I.hz] - p[I.lean] * 0.07);
    const spineQ = Q[B.spine].slerpQuaternions(hipQ, chestQ, 0.5);
    P[B.spine].copy(sp.spine).applyQuaternion(hipQ).add(hip); P[B.chest].copy(sp.chest).applyQuaternion(spineQ).add(P[B.spine]); P[B.neck].copy(sp.neck).applyQuaternion(chestQ).add(P[B.chest]);

    // ---- 고개: 상대를 바라보되 목이 돌아가는 만큼만 ----
    let ly = 0, lp = 0;
    if (this.look) { const d = v[1].copy(this.look).sub(this.base).divideScalar(S), x = d.x * cy - d.z * sy, z = d.x * sy + d.z * cy; ly = -Math.atan2(x, z); lp = -Math.atan2(d.y - P[B.neck].y - 0.1, Math.max(0.6, Math.hypot(x, z))); if (Math.abs(ly) > 2.2) ly = 0; }
    const look = p[I.look], hk = decay(11, sec), limY = clamp(ly - p[I.yaw], -1.15, 1.15) + p[I.yaw], limP = clamp(lp - p[I.lean] * 0.9, -0.85, 0.5) + p[I.lean] * 0.9;
    this.headYaw += (lerp(p[I.yaw], limY, look) - this.headYaw) * hk; this.headPitch += (lerp(p[I.lean], limP, look) - this.headPitch) * hk;
    const headQ = Q[B.head].setFromAxisAngle(Y, -this.headYaw - p[I.nyaw]).multiply(q[0].setFromAxisAngle(X, this.headPitch + p[I.npit])).multiply(q[0].setFromAxisAngle(Z, p[I.nrol] + p[I.side] * 0.5 * (1 - look)));
    Q[B.neck].slerpQuaternions(chestQ, headQ, 0.5); P[B.head].copy(this.rest[B.head]).sub(this.rest[B.neck]).applyQuaternion(Q[B.neck]).add(P[B.neck]);

    // ---- 칼 ----
    const blade = v[2].set(-p[I.bx], p[I.by], p[I.bz]).normalize(); // 몸이 급히 돌면 칼끝이 늦게 따라온다.
    if (f.state === 'move' || f.state === 'guard') { blade.x += clamp(this.lag.y, -0.5, 0.5) * 0.5; blade.normalize(); }
    const grip = v[3].set(-p[I.gx] - p[I.hx] * 0.8, p[I.gy] + p[I.hy] * 0.65 + 0.045 * 0, p[I.gz] + p[I.hz] * 0.8);
    const edge = v[4].set(-p[I.ex], p[I.ey], p[I.ez]);
    const R = this.sides[1];
    this.clavicle(R, grip, chestQ); this.reach(R, grip, P[R.upper]);
    const floor = (0.03 - this.airborne) / S - grip.y; // 칼끝이 바닥을 뚫으면 각도를 눕힌다.
    if (blade.y * this.blade < floor) { const y = clamp(floor / this.blade, -0.98, 0.98), h = Math.hypot(blade.x, blade.z) || 1e-4, k = Math.sqrt(1 - y * y) / h; blade.set(blade.x * k, y, blade.z * k); }
    const swordQ = Q[B.sword]; this.arm(R, grip, blade, edge, p[I.er], chestQ, 1);
    const kn = v[5].copy(R.knuckle).applyQuaternion(q[1].copy(this.handGoal)); swordFrame(swordQ, blade, kn);
    P[B.sword].copy(grip); this.hilt.copy(grip).addScaledVector(blade, this.guardLen); this.tip.copy(grip).addScaledVector(blade, this.blade);

    const Ls = this.sides[0], two = clamp(p[I.two]), left = v[6].copy(grip).addScaledVector(blade, this.leftGrip);
    const sh = v[7].copy(Ls.clavOff).add(Ls.upperOff).applyQuaternion(chestQ).add(P[B.chest]), yawQ = q[2].setFromAxisAngle(Y, -p[I.yaw]), freeHand = v[8].set(p[I.lx], p[I.ly], p[I.lz]).applyQuaternion(yawQ).add(sh);
    left.lerp(freeHand, 1 - ease(two)); this.clavicle(Ls, left, chestQ); this.reach(Ls, left, P[Ls.upper]);
    const fa = v[9].copy(left).sub(P[Ls.upper]).normalize(), idleAxis = v[10].set(0.1, 0.55, 0.8).applyQuaternion(yawQ).addScaledVector(fa, -0.5).normalize(); idleAxis.lerp(blade, ease(two)).normalize(); edge.multiplyScalar(two);
    this.arm(Ls, left, idleAxis, edge, p[I.el], chestQ, two);

    // ---- 다리 ----
    for (let i = 0; i < 2; i++) {
      const s = this.sides[i], foot = this.feet[i], th = P[s.thigh].copy(s.thighOff).applyQuaternion(hipQ).add(hip), dx = (foot.pos.x - this.base.x) / S, dz = (foot.pos.z - this.base.z) / S;
      const fq = Q[s.toe].setFromAxisAngle(Y, -foot.yaw), footQ = Q[s.foot].copy(fq).multiply(q[3].setFromAxisAngle(X, foot.pitch));
      // 앞꿈치를 축으로 뒤꿈치를 든다. 음수면 뒤꿈치가 축이다.
      const ball = v[11].copy(s.ballOff).applyQuaternion(fq), ankle = v[12].set(dx * cy - dz * sy, s.ankle + foot.lift + (this.airborne ? 0.10 * Math.min(1, this.airborne) : 0), dx * sy + dz * cy), roll = v[13].copy(s.ballOff).applyQuaternion(footQ);
      if (foot.pitch > 0) ankle.add(ball).sub(roll); else ankle.y += Math.max(0, -Math.sin(foot.pitch) * -0.05);
      // 다리가 짧으면 뒤꿈치를 더 들어 닿게 한다.
      const reach = (s.thighLen + s.shinLen) * 0.995; for (let n = 0; n < 3 && ankle.distanceTo(th) > reach; n++) { const over = ankle.distanceTo(th) - reach; ankle.y += over * 0.9; const slide = v[14].copy(th).sub(ankle).setY(0); if (slide.lengthSq() > 1e-6) ankle.addScaledVector(slide.normalize(), over * 0.35); footQ.multiply(q[3].setFromAxisAngle(X, clamp(over * 5, 0, 0.4))); }
      const pole = v[15].set(Math.sin(-foot.yaw) * 0.7 + s.s * 0.14, 0, 1).applyQuaternion(q[4].setFromAxisAngle(Y, -p[I.hyaw] * 0.6)); if (p[I.hpit] > 0.7) pole.y -= 1.5 * (p[I.hpit] - 0.7);
      const knee = P[s.knee]; twoBone(th, ankle, s.thighLen, s.shinLen, pole, knee); P[s.shin].copy(knee); P[s.foot].copy(ankle); P[s.tasset].copy(th);
      const axis = v[16].copy(knee).sub(th), front = v[17].crossVectors(axis, v[18].copy(ankle).sub(knee)); front.crossVectors(front, axis); // 무릎이 굽는 면
      if (front.lengthSq() < 1e-7 || front.dot(pole) < 0) front.copy(pole);
      basis(Q[s.thigh], axis, front).multiply(s.thighRest); axis.copy(ankle).sub(knee); basis(Q[s.shin], axis, front).multiply(s.shinRest); Q[s.knee].slerpQuaternions(Q[s.thigh], Q[s.shin], 0.5); Q[s.tasset].slerpQuaternions(hipQ, Q[s.thigh], 0.62);
      P[s.toe].copy(this.rest[s.toe]).sub(this.rest[s.foot]).applyQuaternion(footQ).add(ankle); if (foot.pitch <= 0.02) Q[s.toe].copy(footQ); else Q[s.toe].slerp(footQ, foot.lift > 0.02 ? 0.6 : 0);
    }

    // ---- 허리에 매달린 물건 ----
    const cp = P[B.charm].copy(sp.charm).applyQuaternion(hipQ).add(hip), cq = Q[B.charm], m = Math.max(1, Math.ceil(sec / 0.008)), h = sec / m;
    for (let i = 0; i < m; i++) { this.charmV.x += (-this.charm.x * 60 - (this.accel.x * cy - this.accel.z * sy) * 1.1) * h; this.charmV.z += (-this.charm.z * 60 - (this.accel.x * sy + this.accel.z * cy) * 1.1) * h; this.charmV.multiplyScalar(Math.exp(-3.2 * h)); this.charm.addScaledVector(this.charmV, h); }
    this.charm.clampLength(0, 0.7); cp.y += 0; cq.setFromAxisAngle(Y, -p[I.hyaw]);
    if (this.kind === 'player') cq.slerpQuaternions(cq, hipQ, 0.8).multiply(q[5].setFromAxisAngle(X, -1.25 * clamp((p[I.hpit] - 0.45) / 0.95) + clamp(-this.charm.z * 0.5 + Math.min(0.4, p[I.hpit]) * 0.3 + this.gait * Math.sin(this.phase * 6.283) * 0.05, -0.5, 0.5))); else cq.multiply(q[5].setFromAxisAngle(X, -this.charm.z)).multiply(q[5].setFromAxisAngle(Z, Math.max(-0.1, this.charm.x + 0.12)));

    // ---- 월드로 ----
    const yq = q[6].setFromAxisAngle(Y, f.yaw);
    for (let i = 0; i < P.length; i++) { P[i].multiplyScalar(S).applyQuaternion(yq).add(this.base); Q[i].premultiply(yq); }
    this.tip.multiplyScalar(S).applyQuaternion(yq).add(this.base); this.hilt.multiplyScalar(S).applyQuaternion(yq).add(this.base);
  }

  /** 손이 가는 쪽으로 어깨를 올리고 내민다. */
  private clavicle(s: Side, hand: Vector3, chestQ: Quaternion): void {
    const P = this.pos, Q = this.rot, c = P[s.clav].copy(s.clavOff).applyQuaternion(chestQ).add(P[B.chest]), d = v[19].copy(hand).sub(c).normalize().applyQuaternion(q[7].copy(chestQ).invert());
    const up = clamp(d.y * 0.42 + 0.12, -0.05, 0.42), fwd = clamp(d.z * 0.34 - 0.12, -0.28, 0.30), across = clamp(-d.x * s.s * 0.35, 0, 0.25);
    Q[s.clav].copy(chestQ).multiply(q[7].setFromAxisAngle(Y, -s.s * (fwd + across))).multiply(q[7].setFromAxisAngle(Z, s.s * up)); P[s.upper].copy(s.upperOff).applyQuaternion(Q[s.clav]).add(c); P[s.pauld].copy(P[s.upper]);
  }
  /** 닿지 않는 손잡이 위치를 팔 길이 안으로 당긴다. */
  private reach(s: Side, grip: Vector3, shoulder: Vector3): void { const max = s.upperLen + s.foreLen + 0.045, d = v[20].copy(grip).sub(shoulder), l = d.length(); if (l > max) grip.copy(shoulder).addScaledVector(d, max / l); }

  private handGoal = new Quaternion();
  /** 손잡이 위치와 축에 맞춰 손을 놓고 팔꿈치를 푼다. hold가 0이면 손목을 자연스럽게 편다. */
  private arm(s: Side, grip: Vector3, axis: Vector3, edge: Vector3, lift: number, chestQ: Quaternion, hold: number): void {
    const P = this.pos, Q = this.rot, sh = P[s.upper], fore = v[20].copy(grip).sub(sh).normalize(), wrist = P[s.hand], elbow = P[s.elbow], pole = v[21].set(s.s * (0.55 + lift * 0.75), -1 + lift * 1.35, -0.45).applyQuaternion(chestQ), hint = v[22], gq = this.handGoal, hq = Q[s.hand];
    for (let n = 0; n < 2; n++) {
      hint.copy(edge).multiplyScalar(0.55).add(fore); basis(gq, axis, hint).multiply(s.handRest);
      // 손목이 꺾이는 각도를 줄인다. 칼 방향은 그대로 두고 손 모양만 조금 양보한다.
      const kn = v[23].copy(s.knuckle).applyQuaternion(gq), dot = clamp(kn.dot(fore), -1, 1), bend = Math.acos(dot), max = lerp(0.35, 0.95, hold);
      hq.copy(gq); if (bend > max) hq.premultiply(q[8].setFromUnitVectors(kn, fore)).slerp(gq, max / bend);
      wrist.copy(s.gripOff).applyQuaternion(hq).multiplyScalar(-1).add(grip); twoBone(sh, wrist, s.upperLen, s.foreLen, pole, elbow); fore.copy(wrist).sub(elbow).normalize();
    }
    const ua = v[20].copy(elbow).sub(sh), fa = v[21].copy(wrist).sub(elbow), nrm = v[22].crossVectors(ua, fa); if (nrm.lengthSq() < 1e-7) nrm.set(s.s, 0, 0);
    basis(Q[s.upper], ua, nrm).multiply(s.upperRest); basis(Q[s.fore], fa, nrm).multiply(s.foreRest); P[s.fore].copy(elbow); P[s.wrist].copy(elbow).lerp(wrist, 0.5);
    Q[s.elbow].slerpQuaternions(Q[s.upper], Q[s.fore], 0.5); Q[s.pauld].slerpQuaternions(Q[s.clav], Q[s.upper], 0.5);
    // 아래팔 비틀림: 손 회전에서 팔뚝 축 성분만 절반 나눠 갖는다.
    const rel = q[8].copy(Q[s.fore]).invert().multiply(hq), a = s.foreAxis, d = rel.x * a.x + rel.y * a.y + rel.z * a.z, l = Math.hypot(d, rel.w) || 1, half = Math.atan2(d / l, rel.w / l); // 전체 비틀림의 절반 각
    let tw = half * 2; tw = Math.atan2(Math.sin(tw), Math.cos(tw)); Q[s.wrist].copy(Q[s.fore]).multiply(q[8].setFromAxisAngle(a, tw * 0.55));
  }
}

const sx = new Vector3(), sz = new Vector3();
/** 칼: +Y가 칼끝, +X가 날 */
function swordFrame(out: Quaternion, blade: Vector3, edge: Vector3): void { sx.copy(edge).addScaledVector(blade, -edge.dot(blade)).normalize(); sz.crossVectors(sx, blade); basis(out, blade, sz); }
