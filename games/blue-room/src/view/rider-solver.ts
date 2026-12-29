// 서퍼의 몸을 푸는 계산기. DOM과 에셋 없이 동작한다.
// 결과는 뼈마다 위치와 회전(기본 자세 기준)이며, 원점은 보드 중심(pose.position), 축은 월드와 나란하다.
import { Matrix4, Quaternion, Vector3 } from 'three';
import type { RiderPose } from './contracts.ts';
import { AIR, BACK_X, C, CHEER, FRONT_X, GRAB, HEELSIDE, LOW, N, POPUP, PRONE, PROUD, SIT, STANCE, TALL, TOESIDE, TUBE, TUMBLE, blend, play, HANGTEN, WALK } from './rider-poses.ts';
import type { Pose } from './rider-poses.ts';
import { RIG } from './rider-rig.ts';
import { Strand } from './rider-strands.ts';

const V = (x = 0, y = 0, z = 0) => new Vector3(x, y, z), RAD = Math.PI / 180;
const clamp = (x: number, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const finite = (x: number, or: number) => Number.isFinite(x) ? x : or;
export const BONES = RIG.bones, COUNT = BONES.length;
export const I = Object.fromEntries(BONES.map((b, i) => [b, i])) as Record<string, number>;
export const REST: readonly Vector3[] = BONES.map(b => new Vector3().fromArray(RIG.joints[b]));
const J = (b: string) => REST[I[b]];

// ---- 보드 표면 ----
function table(a: number[], x: number): number { const u = clamp((x - RIG.board.x0) / RIG.board.step, 0, a.length - 1.001), i = Math.floor(u); return a[i] + (a[i + 1] - a[i]) * (u - i); }
export const deckHeight = (x: number): number => table(RIG.board.deck, x);
export const halfWidth = (x: number): number => table(RIG.board.half, x);
export const PAD = 0; // 뒷발 패드의 두께. 지금 보드에는 패드가 없다
const surfaceAt = (x: number): number => deckHeight(x) + PAD * smooth(-0.42, -0.47, x);

// ---- 스프링: 목표가 직선으로 움직인다고 보고 정확한 해로 적분해 프레임 간격에 매이지 않는다 ----
interface Rate { w: number; z: number }
const RATES: Rate[] = Array.from({ length: N }, () => ({ w: 15, z: 1 }));
const rate = (names: string[], w: number, z: number) => { for (const n of names) RATES[C[n as keyof typeof C]] = { w, z }; };
rate(['pn', 'ph', 'pw'], 15, 0.86); rate(['open', 'pitch', 'roll', 'tilt'], 15, 0.92); rate(['cOpen', 'cPitch', 'cRoll'], 12.5, 0.72); rate(['gOpen', 'gPitch', 'gRoll'], 13, 0.95);
rate(['fn', 'fy', 'fw', 'fSwivel'], 11, 0.62); rate(['bn', 'by', 'bw', 'bSwivel'], 10, 0.60); rate(['fTurn', 'fFlex', 'fCurl', 'bTurn', 'bFlex', 'bCurl'], 9, 0.60);
rate(['ffx', 'ffz', 'ffOpen', 'ffLift', 'ffHeel', 'bfx', 'bfz', 'bfOpen', 'bfLift', 'bfHeel', 'attach'], 24, 1); rate(['fKnee', 'bKnee'], 14, 0.9); rate(['fln', 'fly', 'flw', 'bln', 'bly', 'blw'], 9, 0.75);
rate(['free'], 11, 1); rate(['smile', 'brow'], 8, 1); rate(['jaw', 'lid'], 16, 1); rate(['prone'], 17, 1);
const UNIT = new Set(['attach', 'free', 'prone', 'deckF', 'deckB', 'lid', 'jaw', 'shaka', 'fCurl', 'bCurl'].map(k => C[k as keyof typeof C]));

/** x'' = -2zw x' - w²x 의 정확한 전이 행렬 */
function transition(w: number, z: number, h: number): [number, number, number, number] {
  const e = Math.exp(-z * w * h);
  if (z > 0.999) return [e * (1 + w * h), e * h, -e * w * w * h, e * (1 - w * h)];
  const d = w * Math.sqrt(1 - z * z), c = Math.cos(d * h), s = Math.sin(d * h) / d; return [e * (c + z * w * s), e * s, -e * w * w * s, e * (c - z * w * s)];
}

// ---- 계산용 임시값 ----
const A = V(), B = V(), D = V(), E = V(), F = V(), G = V(), H = V(), P = V(), R = V(), U = V(), T = V(), M = new Matrix4(), M2 = new Matrix4(), QA = new Quaternion(), QB = new Quaternion(), QC = new Quaternion(), QD = new Quaternion(), QE = new Quaternion();
const X = V(1, 0, 0), Y = V(0, 1, 0), Z = V(0, 0, 1), ID = new Quaternion();
const euler = (q: Quaternion, open: number, pitch: number, roll: number) => q.setFromAxisAngle(Y, -open * RAD).multiply(QE.setFromAxisAngle(X, pitch * RAD)).multiply(QE.setFromAxisAngle(Z, roll * RAD));
/** 두 축(a: 주된 방향, b: 대략의 옆 방향)으로 만든 틀 */
function basis(q: Quaternion, a: Vector3, b: Vector3): Quaternion { T.copy(a).normalize(); U.crossVectors(T, b); if (U.lengthSq() < 1e-10) U.crossVectors(T, Math.abs(T.y) < 0.9 ? Y : X); U.normalize(); R.crossVectors(U, T); return q.setFromRotationMatrix(M2.makeBasis(T, R, U)); }
const PRONEQ = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(V(0, 0, 1), V(-1, 0, 0), V(0, -1, 0)));

interface Limb { a: number; half: number; mid: number; low: number; twist: number; end: number; l1: number; l2: number; hinge: Vector3; q1: Quaternion; q2: Quaternion }
/** 기본 자세의 뼈 방향과 굽힘축. mid는 굽힘의 절반을 맡는 관절 뼈다. */
function limb(s: string, names: [string, string, string, string, string, string], hinge?: Vector3): Limb {
  const [half, a, mid, low, twist, end] = names.map(n => I[n + s]), u = REST[low].clone().sub(REST[a]), v = REST[end].clone().sub(REST[low]), h = hinge ? hinge.clone() : V().crossVectors(u, v).normalize();
  return { a, half, mid, low, twist, end, l1: u.length(), l2: v.length(), hinge: h, q1: basis(new Quaternion(), u, h).clone().invert(), q2: basis(new Quaternion(), v, h).clone().invert() };
}
const ARMS = ['R', 'L'].map(s => limb(s, ['delt', 'upper', 'elbow', 'fore', 'wrist', 'hand'])), LEGS = ['R', 'L'].map(s => limb(s, ['glute', 'thigh', 'knee', 'shin', 'calf', 'foot'], V(1, 0, 0)));
export const LEG = LEGS[0].l1 + LEGS[0].l2, ARM = ARMS[0].l1 + ARMS[0].l2;
const HANDS = ['R', 'L'].map(s => { const w = J('hand' + s), f = new Vector3().fromArray(RIG.mid[s]).sub(w), len = f.length(), curl = new Vector3().fromArray(RIG.curl[s]).normalize(); f.normalize(); const palm = V().crossVectors(curl, f).normalize(), axis = w.clone().sub(J('fore' + s)).normalize(); return { f, palm, curl, axis, rest: basis(new Quaternion(), f, palm).clone().invert(), contact: f.clone().multiplyScalar(len * 0.85).addScaledVector(palm, 0.016) }; });
/** 발바닥의 기준점(기본 자세). 앞발, 뒷발 순서 */
export const SOLE = ['R', 'L'].map(s => { const k = s === 'R' ? -1 : 1, q = RIG.sole; return { center: V(k * q.ball[0], 0, (q.heel[2] + q.tip[2]) / 2), heel: V(k * q.heel[0], 0, q.heel[2] + 0.02), ball: V(k * q.ball[0], 0, q.ball[2]), tip: V(k * q.tip[0], 0, q.tip[2]) }; });
const SIDES = ['R', 'L'];

export class RiderSolver {
  readonly pos = REST.map(v => v.clone());
  readonly rot = REST.map(() => new Quaternion());
  readonly boardPos = V(); readonly boardQuat = new Quaternion();
  /** 머리카락과 리쉬 */
  readonly pony = new Strand(RIG.hair.pony.map(p => new Vector3().fromArray(p)), 0.30);
  readonly locks = [new Strand(RIG.hair.lockR.map(p => new Vector3().fromArray(p)), 0.55), new Strand(RIG.hair.lockL.map(p => new Vector3().fromArray(p)), 0.55)];
  readonly leash = Strand.rope(13, 1.55);
  readonly value: Pose = Float64Array.from(STANCE);
  /** 시선을 끄는 곳(월드). null이면 갈 길을 본다 */
  gaze: Vector3 | null = null;
  time = 0;
  private readonly speed = new Float64Array(N); private readonly goal: Pose = Float64Array.from(STANCE); private readonly last: Pose = Float64Array.from(STANCE); private readonly temp: Pose = new Float64Array(N);
  private readonly rates = new Map<number, [number, number, number, number][]>();
  private started = false; private state: RiderPose['state'] = 'ride'; private before: RiderPose['state'] = 'ride'; private fallSide = 1; private fell = false; private gazeOn = 0; private wreck = 0; private wrecked = 0;
  private readonly lastPos = V(); private readonly velocity = V(); private readonly accel = V(); private readonly push = V(); private readonly move = V();
  private readonly frameQ = new Quaternion(); private readonly frameP = V(); private readonly stanceQ = new Quaternion(); private readonly fallQ = new Quaternion(); private readonly quat = new Quaternion();
  private readonly headP = V(); private readonly headQ = new Quaternion(); private readonly ankleP = V(); private readonly tailP = V(); private readonly touchP = V(); private lean = 0;
  private readonly hands = [V(), V()]; private readonly shoulders = [V(), V()];

  /** 스프링과 머리카락을 지금 자세에 바로 맞춘다. 새 판을 시작할 때처럼 위치가 튈 때 쓴다. */
  restart(): void { this.started = false; }
  reset(p: RiderPose): void { this.started = false; this.update(p, 1 / 60); }

  update(p: RiderPose, dtSeconds: number): void {
    const dt = clamp(finite(dtSeconds, 0), 0, 0.1); let first = !this.started; this.started = true;
    A.set(finite(p.position.x, 0), finite(p.position.y, 0), finite(p.position.z, 0)); this.move.copy(A).sub(this.lastPos); if (this.move.length() > 2.5) { this.move.set(0, 0, 0); first ||= p.state === 'paddle'; } this.lastPos.copy(A);
    this.quat.copy(p.quaternion); if (!(this.quat.lengthSq() > 1e-6)) this.quat.identity(); this.quat.normalize();
    if (first) { this.move.set(0, 0, 0); this.velocity.set(0, 0, 0); this.accel.set(0, 0, 0); this.state = p.state; this.fell = p.state === 'wipeout'; this.fallQ.copy(this.quat).multiply(QA.setFromAxisAngle(Y, Math.PI)); }
    if (p.state !== this.state) {
      this.before = this.state; this.state = p.state;
      if (p.state === 'wipeout') { this.fell = true; this.fallSide = this.lean > 0 ? -1 : 1; this.fallQ.copy(this.frameQ); } else if (p.state === 'paddle' || p.state === 'popup' || p.state === 'ride') this.fell = false;
    }
    this.lean = clamp(finite(p.lean, 0), -1, 1);
    // 가속도: 보드의 움직임을 두 번 거른다. 관성으로 몸이 눌리고 팔이 뒤처진다.
    if (dt > 1e-5) { const k = 1 - Math.exp(-14 * dt); A.copy(this.velocity); this.velocity.lerp(B.copy(this.move).divideScalar(dt), k); this.accel.lerp(A.subVectors(this.velocity, A).divideScalar(dt).clampLength(0, 30), 1 - Math.exp(-9 * dt)); }
    const n = first ? 1 : Math.max(1, Math.ceil(dt * 120 - 1e-6)), h = dt / n; this.time += dt;
    this.last.set(this.goal); this.target(p, this.goal);
    if (first) { this.value.set(this.goal); this.speed.fill(0); }
    else if (h > 0) { const m = this.matrices(h); for (let i = 0; i < N; i++) { let x = this.value[i], v = this.speed[i]; const [a, b, c, d] = m[i], step = (this.goal[i] - this.last[i]) / n, { w, z } = RATES[i], slope = step / h, lag = 2 * z / w * slope; let g = this.last[i]; // 직선으로 가는 목표의 정상 상태는 lag만큼 뒤처진다
      for (let k = 0; k < n; k++) { const e = x - g + lag, f = v - slope; x = a * e + b * f; v = c * e + d * f + slope; g += step; x += g - lag; } this.value[i] = finite(x, this.goal[i]); this.speed[i] = finite(v, 0); } }
    for (const i of UNIT) if (this.value[i] < 0) this.value[i] = 0; else if (this.value[i] > 1) this.value[i] = 1;
    this.board(p, dt); this.body(p, first ? 1 : dt); this.strands(p, dt, n, first);
  }

  private matrices(h: number): [number, number, number, number][] {
    const key = Math.round(h * 1e6); let m = this.rates.get(key); if (!m) { if (this.rates.size > 64) this.rates.clear(); m = RATES.map(r => transition(r.w, r.z, h)); this.rates.set(key, m); } return m;
  }

  // ---- 상태에서 자세로 ----
  private target(p: RiderPose, o: Pose): void {
    const t = Math.max(0, finite(p.t, 0)), now = this.time, L = this.lean, crouch = 0.22 + 0.78 * clamp(finite(p.crouch, 0)), twist = clamp(finite(p.twist, 0), -1, 1), tube = clamp(finite(p.tube, 0)), grab = clamp(finite(p.grab, 0)), wobble = clamp(finite(p.wobble, 0)), quick = smooth(3, 13, finite(p.speed, 0));
    if (p.state === 'paddle') { this.paddle(o, t, now); return; }
    if (p.state === 'wipeout') { play(o, TUMBLE, t); if (this.fallSide < 0) o[C.cRoll] *= -1; const k = 1 - 0.75 * smooth(1, 2.2, t), s = Math.sin(now * 11) * 0.05 * k, c = Math.cos(now * 9) * 0.06 * k; o[C.fy] += s; o[C.by] -= c; o[C.fln] += c; o[C.bln] += s; o[C.flw] += s * 1.5; o[C.blw] -= s * 1.5; return; }
    if (p.state === 'done' && this.fell) { o.set(SIT); const b = Math.sin(now * 1.9); o[C.cPitch] += 2.5 * b; o[C.fy] += 0.006 * b; o[C.jaw] = 0.05 + 0.05 * b; o[C.flw] += 0.05 * Math.sin(now * 1.3); o[C.blw] += 0.05 * Math.sin(now * 1.3 + 2); o[C.fly] += 0.02 * Math.sin(now * 1.7);
      const sweep = smooth(1.0, 1.5, t) * smooth(2.9, 2.3, t); if (sweep > 0) { o[C.fn] += (0.08 - o[C.fn]) * sweep; o[C.fy] += (0.30 - 0.05 * smooth(1.6, 2.4, t) - o[C.fy]) * sweep; o[C.fw] += (0.10 - o[C.fw]) * sweep; o[C.fSwivel] += 45 * sweep; o[C.gPitch] += 10 * sweep; o[C.cPitch] -= 8 * sweep; o[C.lid] += 0.5 * sweep; } return; }
    // 선 자세: 웅크림 → 턴 → 배럴 → 공중 순서로 섞는다
    const T0 = this.temp; o.set(TALL); blend(o, LOW, crouch);
    const pressed = o[C.ph], toe = smooth(0.06, 0.9, -L), heel = smooth(0.06, 0.9, L);
    T0.set(TOESIDE); T0[C.ph] = Math.min(T0[C.ph], pressed + 0.03); blend(o, T0, toe * (1 - 0.85 * tube)); T0.set(HEELSIDE); T0[C.ph] = 0.55 * T0[C.ph] + 0.45 * pressed; blend(o, T0, heel * (1 - 0.8 * tube));
    blend(o, TUBE, smooth(0.15, 0.85, tube));
    // 어깨가 턴보다 먼저 돈다. 팔은 반대로 조금 늦게 따라온다.
    o[C.cOpen] += twist * 24; o[C.open] += twist * 9; o[C.gOpen] += twist * 10; o[C.fw] -= twist * 0.09; o[C.bw] += twist * 0.09;
    if (p.state === 'air') { const u = smooth(0.04, 0.2, t); blend(o, AIR, u); o[C.ph] = Math.min(o[C.ph], pressed + 0.06); }
    blend(o, GRAB, smooth(0.05, 0.95, grab));
    const nose = clamp(finite(p.nose, 0)); // 노즈까지 걸어간 만큼 걸음 자세를 겹친다
    if (nose > 0) { play(T0, WALK, nose); blend(T0, HANGTEN, clamp(finite(p.ten, 0)) * smooth(0.9, 1, nose)); T0[C.ph] -= 0.10 * crouch * (1 - nose); blend(o, T0, smooth(0, 0.12, nose)); }
    // 물결을 타는 잔떨림과 숨
    const chop = 0.35 + 0.65 * quick, air = p.state === 'air' ? 0.2 : 1; o[C.ph] += air * (0.010 * Math.sin(now * 7.3) + 0.007 * Math.sin(now * 12.1 + 1)) * chop; o[C.fy] += 0.022 * Math.sin(now * 2.3) + 0.010 * chop * Math.sin(now * 8.7); o[C.by] += 0.024 * Math.sin(now * 2.05 + 1.4) + 0.012 * chop * Math.sin(now * 7.9 + 2); o[C.fn] += 0.012 * Math.sin(now * 1.7); o[C.cPitch] += 1.4 * Math.sin(now * 2.2); o[C.fCurl] += 0.05 * Math.sin(now * 1.9); o[C.bCurl] += 0.05 * Math.sin(now * 1.6 + 1);
    // 관성: 솟으면 눌리고, 앞으로 튀면 뒤처진다
    B.copy(this.accel).applyQuaternion(QA.copy(this.stanceQ).invert()); o[C.ph] -= clamp(B.y * 0.0045, -0.05, 0.07); o[C.fy] -= clamp(B.y * 0.008, -0.12, 0.10); o[C.by] -= clamp(B.y * 0.009, -0.12, 0.10); o[C.cPitch] += clamp(B.y * 0.35, -6, 8); o[C.roll] += clamp(B.x * 0.3, -6, 6);
    if (wobble > 0.02) { // 균형을 잃으면 두 팔이 서로 다른 박자로 원을 그린다
      const w = smooth(0.02, 0.95, wobble), a = now * 13.5, b = now * 11.2 + 1.9; o[C.fn] += w * 0.07 * Math.cos(a); o[C.fy] += w * (0.22 + 0.24 * Math.sin(a)); o[C.fw] += w * (0.16 * Math.cos(a * 0.93) - 0.08); o[C.bn] += w * 0.06 * Math.cos(b); o[C.by] += w * (0.26 + 0.26 * Math.sin(b)); o[C.bw] += w * (0.18 * Math.cos(b) - 0.06);
      o[C.roll] += w * 10 * Math.sin(now * 7.1); o[C.cRoll] += w * 15 * Math.sin(now * 8.3 + 0.9); o[C.pw] += w * 0.045 * Math.sin(now * 6.4); o[C.tilt] += w * 9 * Math.sin(now * 6.4 + 0.5); o[C.fCurl] *= 1 - w; o[C.bCurl] *= 1 - w; o[C.jaw] += 0.45 * w; o[C.brow] += 0.6 * w; o[C.smile] *= 1 - w; o[C.ph] -= 0.05 * w;
    }
    if (p.state === 'popup') { play(T0, POPUP, t); blend(o, T0, 1 - smooth(0.55, 0.85, t)); }
    if (p.state === 'done') { const u = smooth(0.05, 0.35, t); blend(o, CHEER, u * smooth(2.1, 1.5, t)); blend(o, PROUD, smooth(1.5, 2.1, t)); if (t < 2.1) { const b = Math.abs(Math.sin(t * 6.5)); o[C.fy] -= 0.07 * b * u; o[C.by] -= 0.07 * b * u; o[C.ph] -= 0.03 * b * u; } else { o[C.fTurn] += 20 * Math.sin(now * 13) * smooth(2.6, 2.9, t) * smooth(3.9, 3.5, t); } }
  }

  private paddle(o: Pose, t: number, now: number): void {
    o.set(PRONE); const on = smooth(0, 0.4, t + 0.15), rate = 5.6;
    for (let s = 0; s < 2; s++) { // 두 팔이 번갈아 젓는다: 뻗고, 당기고, 물 밖으로 돌아온다
      const a = now * rate + s * Math.PI, k = s ? 1 : -1, c = Math.cos(a), i = s ? C.bn : C.fn; // 몸통 옆으로 원을 그린다
      const n = 0.06 + 0.39 * c, under = Math.sin(a) < 0 ? 1 : 0, y = under ? -0.10 + 0.33 * Math.sin(a) : -0.10 + 0.20 * Math.sin(a), w = k * (0.13 + (under ? 0.03 : 0.10) * Math.abs(Math.sin(a)));
      o[i] += (n - o[i]) * on; o[i + 1] += (y - o[i + 1]) * on; o[i + 2] += (w - o[i + 2]) * on; o[i + 3] = under ? 20 : 48; o[i + 5] = under ? 10 : -18 * Math.sin(a); o[i + 6] = under ? 0.05 : 0.3;
    }
    const roll = Math.sin(now * rate); o[C.cRoll] += 0; o[C.roll] = 0; o[C.cOpen] = 5 * roll; o[C.pitch] = 0; o[C.gOpen] = 90 + 3 * roll; o[C.ph] += 0.004 * Math.sin(now * rate * 2);
    o[C.fly] += 0.03 * Math.sin(now * 4); o[C.flw] = -0.03 + 0.05 * Math.sin(now * 5.1); o[C.blw] = -0.03 - 0.05 * Math.sin(now * 5.1);
  }

  // ---- 보드와 몸틀 ----
  private board(p: RiderPose, dt: number): void {
    const v = this.value, t = p.t; if (this.state !== 'wipeout' && !this.fell && this.wrecked < 0.002) this.wreck = 0; this.boardPos.set(0, 0, 0); this.boardQuat.copy(this.quat);
    // 몸틀: 데크 법선과 하늘 사이에서 균형을 잡고, 턴 안쪽으로 눕는다
    A.copy(X).applyQuaternion(this.quat); B.copy(Y).applyQuaternion(this.quat); const upside = smooth(-0.2, 0.5, B.y); D.copy(B).lerp(Y, 0.54 * upside); D.addScaledVector(A, -D.dot(A) * (0.66 + 0.34 * (1 - upside))).normalize();
    E.copy(A).negate(); F.crossVectors(E, D).normalize(); E.crossVectors(D, F).normalize(); this.stanceQ.setFromRotationMatrix(M.makeBasis(E, D, F));
    this.stanceQ.multiply(QA.setFromAxisAngle(X, v[C.tilt] * (1 - 0.55 * Math.abs(A.y)) * RAD)); // 보드가 곧추서면 덜 눕는다
    const mid = (v[C.ffx] * 0.5 + v[C.bfx] * 0.5), x = clamp(mid + (1 - v[C.attach]) * ((FRONT_X + BACK_X) / 2 - mid), -0.6, 0.85); this.frameP.set(x, surfaceAt(x), 0).applyQuaternion(this.quat); this.frameQ.copy(this.stanceQ);
    const down = this.state === 'wipeout' || this.fell && this.state === 'done', free = v[C.free]; if (this.state === 'wipeout') this.wreck = finite(t, 0); else if (down) this.wreck = Math.min(this.wreck + dt * (this.wreck < 2.4 ? 2.2 : 1), 60);
    this.wrecked = down ? 1 : this.wrecked * Math.exp(-7 * dt); const wreck = this.wrecked > 0.002, w = this.wreck;
    if (wreck) { // 보드는 몸과 반대로 튕겨 구르고, 끝에는 곁으로 돌아온다
      const s = this.fallSide, u = this.wrecked * smooth(0.1, 0.35, w) * (1 - smooth(1.5, 2.5, w)); A.set(-0.55, 0.30 * Math.sin(Math.PI * clamp((w - 0.1) / 0.9)) - 0.12 * smooth(0.9, 1.3, w), -0.75 * s); this.boardPos.copy(A).multiplyScalar(u);
      const roll = s * Math.PI * 2 * smooth(0.08, 1.35, w), pitch = 0.9 * Math.sin(Math.PI * clamp((w - 0.08) / 1.2)); this.boardQuat.multiply(QA.setFromAxisAngle(X, roll)).multiply(QA.setFromAxisAngle(Z, pitch));
      // 끝에는 물 위에 반듯이 뜬다
      const flat = smooth(1.5, 2.5, w); A.copy(X).applyQuaternion(this.quat); A.y *= 0.25; A.normalize(); B.crossVectors(A, Y).normalize(); D.crossVectors(B, A); QB.setFromRotationMatrix(M.makeBasis(A, D, B)); QB.multiply(QA.setFromAxisAngle(X, 0.05 * Math.sin(this.time * 1.7))).multiply(QA.setFromAxisAngle(Z, 0.03 * Math.sin(this.time * 1.3 + 1))); this.boardQuat.slerp(QB, flat); if (!down) { QA.copy(this.quat); this.boardQuat.copy(QA.slerp(this.boardQuat, this.wrecked)); } this.boardPos.y += flat * 0.02 * Math.sin(this.time * 1.7);
      E.copy(A).negate(); F.crossVectors(E, D).normalize(); QC.setFromRotationMatrix(M.makeBasis(E, D, F)); this.frameQ.slerp(QC, flat * this.wrecked); const seat = -0.22; A.set(seat, surfaceAt(seat), 0).applyQuaternion(this.boardQuat).add(this.boardPos); this.frameP.lerp(A, smooth(1.2, 2.2, w) * this.wrecked);
    }
    if (free > 1e-4) {
      const s = this.fallSide, e = 1 - Math.exp(-2.4 * Math.max(0, w - 0.08)); P.set(0.25 * e, 0.20 + 0.50 * Math.sin(Math.PI * clamp((w - 0.05) / 0.85)) - 0.62 * smooth(0.55, 1.2, w) + 0.06 * smooth(1.3, 2.1, w) + 0.03 * Math.sin(this.time * 2), 0.85 * e * s);
      const spun = Math.max(0, w - 0.03), a = Math.PI * 2 * Math.min(1, (1 - Math.exp(-2.1 * spun * spun / (spun + 0.35))) / 0.978); A.set(0.80 * s, 0.25, -0.55).normalize(); QA.setFromAxisAngle(A, a);
      // 한 바퀴를 돌면서 머리가 위인 자세로 옮겨 간다. 두 고정된 방향 사이만 이어서 뒤집히지 않는다
      A.set(0, 0, 1).applyQuaternion(this.fallQ); QC.setFromAxisAngle(Y, Math.atan2(A.x, A.z)); QB.copy(this.fallQ).slerp(QC, smooth(0.6, 1.9, w)).premultiply(QA); this.frameQ.slerp(QB, this.state === 'wipeout' ? smooth(0, 0.12, w) : free); this.frameP.lerp(P, free);
    }
  }

  // ---- 몸 풀기 ----
  private body(p: RiderPose, dt: number): void {
    const v = this.value, { pos, rot, frameQ: FQ } = this, bq = this.boardQuat, attach = smooth(0, 1, v[C.attach]), free = v[C.free];
    const dir = (o: Vector3, n: number, y: number, w: number) => o.set(-n, y, w).applyQuaternion(FQ);
    // 골반과 등뼈
    const hq = rot[I.hips]; euler(QA, v[C.open], v[C.pitch], v[C.roll]); if (v[C.prone] > 1e-4) QA.slerp(PRONEQ, v[C.prone]); hq.copy(FQ).multiply(QA);
    const hip = pos[I.hips]; dir(hip, v[C.pn], free > 0 ? v[C.ph] * (1 - free) : v[C.ph], v[C.pw]).add(this.frameP);
    const target = [P1, P2], fq = [Q1, Q2]; // 발목 목표
    for (let s = 0; s < 2; s++) {
      const o = s ? C.bfx : C.ffx, sole = SOLE[s], x = v[o], z = v[o + 1], lift = Math.max(0, v[o + 3]), heel = Math.max(0, v[o + 4]) * RAD, slope = Math.atan2(surfaceAt(x + 0.05) - surfaceAt(x - 0.05), 0.1), rest = J('foot' + SIDES[s]);
      // 데크 위: 발바닥 가운데를 자리에 두고, 뒤꿈치는 앞꿈치를 축으로 든다
      QA.copy(bq).multiply(QB.setFromAxisAngle(Z, slope)).multiply(QB.setFromAxisAngle(Y, Math.PI - v[o + 2] * RAD)); QC.copy(QA).multiply(QB.setFromAxisAngle(X, heel));
      A.set(x, surfaceAt(x) + lift, z).applyQuaternion(bq).add(this.boardPos); B.copy(sole.ball).sub(sole.center).applyQuaternion(QA).add(A); B.add(D.copy(rest).sub(sole.ball).applyQuaternion(QC)); target[s].copy(B); fq[s].copy(QC);
      if (attach < 1) { // 물속이나 공중: 골반을 기준으로 늘어뜨린다
        const f = s ? C.bln : C.fln, k = s ? 1 : -1; void k; A.set(-v[f], v[f + 1], v[f + 2]).applyQuaternion(hq).add(hip); D.copy(REST[LEGS[s].a]).sub(REST[I.hips]).applyQuaternion(hq).add(hip); E.subVectors(A, D).normalize(); QD.setFromUnitVectors(F.set(0, -1, 0).applyQuaternion(hq), E).multiply(hq).multiply(QB.setFromAxisAngle(X, 38 * RAD)); target[s].lerpVectors(A, B, attach); fq[s].copy(QD).slerp(QC, attach);
      }
    }
    // 다리가 닿도록 골반을 당기고, 너무 접히지 않게 밀어낸다
    for (let i = 0; i < 4; i++) for (let s = 0; s < 2; s++) { A.copy(REST[LEGS[s].a]).sub(REST[I.hips]).applyQuaternion(hq).add(hip); B.subVectors(target[s], A); const d = B.length(), max = LEG * 0.985, min = LEG * 0.36; if (d > max) hip.addScaledVector(B, (d - max) / d); else if (d < min && d > 1e-4) hip.addScaledVector(B, (d - min) / d * 0.7); }
    euler(QD, v[C.cOpen], v[C.cPitch], v[C.cRoll]); const sq = rot[I.spine].copy(hq).multiply(QA.copy(ID).slerp(QD, 0.45)), cq = rot[I.chest].copy(hq).multiply(QD);
    // 벽이나 레일에 손을 뻗을 때는 가슴이 함께 기운다
    this.at(I.spine, I.hips); this.at(I.chest, I.spine);
    // 머리: 시선은 몸틀에서 정하고 가슴에서 너무 꺾이지 않게 한다
    euler(QB, v[C.gOpen], -v[C.gPitch], v[C.gRoll]); QA.copy(FQ).multiply(QB); this.lookAt(QA, p, dt); QB.copy(cq).invert().multiply(QA); const ang = 2 * Math.acos(clamp(Math.abs(QB.w), 0, 1)), lim = 76 * RAD; if (ang > lim) { QC.copy(ID).slerp(QB, lim / ang); QB.copy(QC); }
    const nq = rot[I.neck].copy(cq).multiply(QC.copy(ID).slerp(QB, 0.45)), dq = rot[I.head].copy(cq).multiply(QB); this.at(I.neck, I.chest); this.at(I.head, I.neck); void sq; void nq;
    // 다리
    for (let s = 0; s < 2; s++) {
      const l = LEGS[s]; A.copy(REST[l.a]).sub(REST[I.hips]).applyQuaternion(hq).add(hip); D.set(0, 0, 1).applyQuaternion(fq[s]); E.set(0, 0, 1).applyQuaternion(hq); D.multiplyScalar(0.62).add(E.multiplyScalar(0.75)); // 무릎은 발끝과 골반 앞쪽 사이로
      B.subVectors(target[s], A); D.applyQuaternion(QA.setFromAxisAngle(E.copy(B).normalize(), (s ? 1 : -1) * v[s ? C.bKnee : C.fKnee] * RAD)); this.track(A, target[s], D, fq[s], s, attach); this.two(l, A, target[s], D, hq);
      rot[l.end].copy(fq[s]); pos[l.end].copy(target[s]);
      // 종아리 아래쪽은 발이 정강이에서 비틀린 만큼을 절반 나눠 갖는다
      E.copy(REST[l.end]).sub(REST[l.low]).normalize(); QA.copy(rot[l.low]).invert().multiply(fq[s]); let a = 2 * Math.atan2(QA.x * E.x + QA.y * E.y + QA.z * E.z, QA.w); if (a > Math.PI) a -= Math.PI * 2; if (a < -Math.PI) a += Math.PI * 2; rot[l.twist].copy(rot[l.low]).multiply(QB.setFromAxisAngle(E, clamp(a, -1.2, 1.2) * 0.5));
      const toe = I['toe' + SIDES[s]], bend = Math.max(0, v[s ? C.bfHeel : C.ffHeel]) * RAD * attach; const over = 34 * RAD * smooth(0.70, 0.80, v[s ? C.bfx : C.ffx]) * attach; rot[toe].copy(fq[s]).multiply(QA.setFromAxisAngle(X, over - bend)); // 노즈 끝에서는 발가락이 가장자리를 감싼다
      this.at(toe, l.end);
    }
    // 팔
    const touch = smooth(0, 1, clamp(finite(p.touch, 0))) * (1 - free) * (1 - v[C.prone]), grab = smooth(0.25, 1, clamp(finite(p.grab, 0))) * attach;
    for (let s = 0; s < 2; s++) {
      const l = ARMS[s], hand = HANDS[s], side = SIDES[s], o = s ? C.bn : C.fn, k = s ? 1 : -1, clav = I['clav' + side], rest = REST[l.a]; dir(D, v[o], v[o + 1], v[o + 2]);
      E.copy(D).applyQuaternion(QA.copy(cq).invert()).divideScalar(ARM); // 쇄골이 팔을 따라 오르고 앞으로 나온다
      rot[clav].copy(cq).multiply(QA.setFromAxisAngle(Z, k * clamp((E.y + 0.35) * 24, -6, 30) * RAD)).multiply(QA.setFromAxisAngle(Y, -k * clamp(E.z * 20 - 4, -10, 16) * RAD)); this.at(clav, I.chest); A.copy(rest).sub(REST[clav]).applyQuaternion(rot[clav]).add(pos[clav]); this.shoulders[s].copy(A);
      B.copy(A).add(D); let palm = 0; // 손바닥을 맞댈 면: G는 면의 바깥 법선, H는 손가락 방향
      const press = v[s ? C.deckB : C.deckF] * (1 - free);
      if (press > 0.01) { G.copy(Y).applyQuaternion(bq); H.set(1, 0, 0.12 * -k).applyQuaternion(bq); D.copy(B).sub(this.boardPos).applyQuaternion(QA.copy(bq).invert()); D.x = clamp(D.x + 0.05, -0.1, 0.5); D.z = clamp(D.z, -0.15, 0.15); D.y = surfaceAt(D.x); D.applyQuaternion(bq).add(this.boardPos); palm = smooth(0, 1, press); }
      else if (!s && touch > 0.01) { D.copy(p.wall).sub(this.lastPos); E.subVectors(D, A); const reach = ARM * 0.97 + 0.07; if (!Number.isFinite(E.x) || E.length() < 1e-3) E.copy(B).sub(A); if (E.length() > reach) E.setLength(reach); D.copy(A).add(E); G.copy(E).normalize().negate().addScaledVector(F.set(-1, 0, 0).applyQuaternion(FQ), 0.55).addScaledVector(Y, 0.35).normalize(); H.set(-0.72, 0.62, 0.1).applyQuaternion(FQ); palm = touch; }
      else if (s && grab > 0.01) { const x = -0.30; D.set(x, RIG.board.bottom[Math.round((x - RIG.board.x0) / RIG.board.step)] + 0.012, -halfWidth(x) + 0.012).applyQuaternion(bq).add(this.boardPos); G.set(0.1, -0.55, -0.85).applyQuaternion(bq).normalize(); H.set(0.12, -0.75, 0.55).applyQuaternion(bq); palm = grab; }
      if (palm > 0) { // 손바닥 접점에서 손목 자리를 거꾸로 구한다
        basis(QC, H, F.copy(G).negate()).multiply(hand.rest); E.copy(D).sub(F.copy(hand.contact).applyQuaternion(QC)); B.lerp(E, palm); QD.copy(QC);
      }
      F.set(k * 0.35, -0.75, -0.62).applyQuaternion(cq); // 팔꿈치는 아래와 뒤, 바깥으로
      F.applyQuaternion(QA.setFromAxisAngle(E.subVectors(B, A).normalize(), -k * v[o + 3] * RAD)); this.two(l, A, B, F, rot[clav]);
      // 손목: 팔뚝을 따라 비틀고 굽힌다
      const turn = v[o + 4] * k * RAD, hq2 = rot[l.end].copy(rot[l.low]).multiply(QA.setFromAxisAngle(hand.axis, turn)).multiply(QA.setFromAxisAngle(hand.curl, v[o + 5] * RAD)); if (palm > 0) hq2.slerp(QD, palm); this.hands[s].copy(pos[l.end]);
      // 팔뚝 뼈는 손의 비틀림을 절반 나눠 갖는다
      QA.copy(rot[l.low]).invert().multiply(hq2); const w2 = QA.x * hand.axis.x + QA.y * hand.axis.y + QA.z * hand.axis.z; let a2 = 2 * Math.atan2(w2, QA.w); if (a2 > Math.PI) a2 -= Math.PI * 2; if (a2 < -Math.PI) a2 += Math.PI * 2; rot[l.twist].copy(rot[l.low]).multiply(QB.setFromAxisAngle(hand.axis, clamp(a2, -2.4, 2.4) * 0.5));
      const flat = palm * (s && grab > 0.01 ? 0 : 1), sh = s ? 0 : v[C.shaka], curl = clamp(v[o + 6], 0, 1) * (1 - flat), c1 = (curl * 74 + 4) * (1 - sh) + 80 * sh, c2 = (curl * 92 + 6) * (1 - sh) + 98 * sh, g1 = (curl * 78 + 2) * (1 - sh) - 10 * sh, g2 = (curl * 88) * (1 - sh) - 4 * sh;
      const finger = (a: string, b: string, d1: number, d2: number) => { const i = I[a + side], j = I[b + side]; rot[i].copy(hq2).multiply(QA.setFromAxisAngle(hand.curl, d1 * RAD)); this.at(i, l.end); rot[j].copy(rot[i]).multiply(QA.setFromAxisAngle(hand.curl, d2 * RAD)); this.at(j, i); };
      finger('fa', 'fb', c1, c2); finger('pa', 'pb', g1, g2); const i = I['ta' + side], j = I['tb' + side], th = (curl * 34) * (1 - sh) - 26 * sh; rot[i].copy(hq2).multiply(QA.setFromAxisAngle(hand.f, k * th * RAD)); this.at(i, l.end); rot[j].copy(rot[i]).multiply(QA.setFromAxisAngle(hand.f, k * th * 0.9 * RAD)); this.at(j, i);
    }
    this.face(dq);
  }
  /** 자식 뼈의 위치: 부모를 따라간다 */
  private at(i: number, parent: number): void { this.pos[i].copy(REST[i]).sub(REST[parent]).applyQuaternion(this.rot[parent]).add(this.pos[parent]); }

  /** 무릎은 발끝을 따라간다. 뒷무릎은 안으로 모이되 관절이 견디는 만큼만 어긋난다. */
  private track(hip: Vector3, ankle: Vector3, pole: Vector3, foot: Quaternion, side: number, weight: number): void {
    if (weight < 0.01) return; const k = side ? -1 : 1, max = (side ? 21 : 14) * RAD, min = -10 * RAD; A2.subVectors(ankle, hip).normalize(); QC.copy(foot).invert();
    for (let i = 0; i < 4; i++) { B2.copy(pole).addScaledVector(A2, -pole.dot(A2)); C2.crossVectors(B2, A2).applyQuaternion(QC); const a = Math.atan2(-C2.z, C2.x) * k, over = a > max ? a - max : a < min ? a - min : 0; if (Math.abs(over) < 0.01) return; pole.applyQuaternion(QE.setFromAxisAngle(A2, k * over * weight)); }
  }
  /** 두 마디 IK. from에서 to까지, pole 쪽으로 굽힌다. */
  private two(l: Limb, from: Vector3, to: Vector3, pole: Vector3, parent: Quaternion): void {
    const { pos, rot } = this; A2.subVectors(to, from); let d = A2.length(); if (d < 1e-5) { A2.set(0, -1, 0); d = 1e-5; } else A2.divideScalar(d); const max = (l.l1 + l.l2) * 0.999, min = Math.abs(l.l1 - l.l2) + 0.05, len = clamp(d, min, max);
    const cos = clamp((l.l1 * l.l1 + len * len - l.l2 * l.l2) / (2 * l.l1 * len), -1, 1), sin = Math.sqrt(1 - cos * cos); B2.copy(pole).addScaledVector(A2, -pole.dot(A2)); if (B2.lengthSq() < 1e-8) B2.set(0, 0, 1).applyQuaternion(parent).addScaledVector(A2, -A2.z); B2.normalize();
    pos[l.a].copy(from); C2.copy(from).addScaledVector(A2, cos * l.l1).addScaledVector(B2, sin * l.l1); pos[l.low].copy(C2); pos[l.end].copy(from).addScaledVector(A2, len);
    D2.crossVectors(B2, A2); // 굽힘축. 무릎과 팔꿈치 모두 기본 자세의 축(넓적다리 × 정강이)과 같은 쪽이어야 살이 비틀리지 않는다
    basis(QA, E2.subVectors(C2, from), D2); rot[l.a].copy(QA).multiply(l.q1); basis(QA, E2.subVectors(pos[l.end], C2), D2); rot[l.low].copy(QA).multiply(l.q2);
    rot[l.half].copy(parent).slerp(rot[l.a], 0.5); pos[l.half].copy(from); rot[l.mid].copy(rot[l.a]).slerp(rot[l.low], 0.5); pos[l.mid].copy(C2);
    if (l.twist !== l.low) pos[l.twist].copy(REST[l.twist]).sub(REST[l.low]).applyQuaternion(rot[l.low]).add(C2);
  }

  private lookAt(q: Quaternion, p: RiderPose, dt: number): void {
    const want = this.gaze && (p.state === 'done' && (this.fell ? p.t > 0.8 : p.t > 1.6)) ? 1 : 0; this.gazeOn += (want - this.gazeOn) * (1 - Math.exp(-4 * dt)); if (this.gazeOn < 0.002 || !this.gaze) return;
    A.copy(this.gaze).sub(this.lastPos).sub(this.pos[I.chest]); A.y -= 0.35; if (A.lengthSq() < 0.01) return; A.normalize(); B.crossVectors(Y, A); if (B.lengthSq() < 1e-6) return; B.normalize(); D.crossVectors(A, B); q.slerp(QB.setFromRotationMatrix(M.makeBasis(B, D, A)), this.gazeOn);
  }

  private face(head: Quaternion): void {
    const { rot, value: v, time } = this, cycle = time % 4.7, twin = time % 11.3, dip = (x: number) => x > 0 && x < 0.2 ? Math.sin(x / 0.2 * Math.PI) : 0, blink = Math.max(dip(cycle - 1.1), dip(twin - 6.2)), lid = clamp(Math.max(v[C.lid], blink));
    for (const b of FACE) this.at(b, I.head);
    rot[I.jaw].copy(head).multiply(QA.setFromAxisAngle(X, v[C.jaw] * 15 * RAD)); for (const s of SIDES) {
      const k = s === 'L' ? 1 : -1, br = I['brow' + s], sm = I['smile' + s]; rot[I['lid' + s]].copy(head).multiply(QA.setFromAxisAngle(X, (lid * 30 - 3) * RAD)); rot[I['eye' + s]].copy(head).multiply(QA.setFromAxisAngle(X, 1.5 * RAD)).multiply(QA.setFromAxisAngle(Y, (3 * Math.sin(time * 0.9) * Math.sin(time * 0.37)) * RAD));
      rot[br].copy(head).multiply(QA.setFromAxisAngle(Z, k * Math.min(0, v[C.brow]) * 10 * RAD)); this.pos[br].add(A.set(0, v[C.brow] * 0.0045, 0).applyQuaternion(head)); rot[sm].copy(head); this.pos[sm].add(A.set(k * 0.0052, 0.0050, -0.0030).multiplyScalar(clamp(v[C.smile], -0.5, 1)).applyQuaternion(head));
    }
  }

  // ---- 머리카락과 리쉬: 몸이 멈춘 뒤에도 남아서 흔들린다 ----
  private strands(p: RiderPose, dt: number, n: number, first: boolean): void {
    const head = this.pos[I.head], hq = this.rot[I.head], foot = LEGS[1].end; A.set(-0.055, 0.10, -0.01).applyQuaternion(this.rot[foot]); G.copy(this.pos[foot]).addScaledVector(D.subVectors(this.pos[LEGS[1].low], this.pos[foot]).normalize(), 0.075); G.addScaledVector(A.set(0, 0, -0.045).applyQuaternion(this.rot[I.calfL]), 1); H.set(-0.86, deckHeight(-0.86) + 0.006, 0).applyQuaternion(this.boardQuat).add(this.boardPos);
    if (first) { this.headP.copy(head); this.headQ.copy(hq); this.ankleP.copy(G); this.tailP.copy(H); this.pony.reset(head, hq, REST[I.head]); for (const l of this.locks) l.reset(head, hq, REST[I.head]); this.leash.lay(G, H, F.set(-1, 0, 0).applyQuaternion(this.quat)); }
    const wet = this.state === 'wipeout' ? smooth(0.5, 0.9, p.t) * smooth(2.5, 1.9, p.t) : 0; // 물속에서는 느리게 떠다닌다
    this.push.copy(this.move).clampLength(0, 0.35).multiplyScalar(-0.8 / n); const wind = F.set(1, 0, 0).applyQuaternion(this.quat).multiplyScalar(-Math.min(16, Math.max(0, finite(p.speed, 0))) * (this.state === 'wipeout' ? 0.2 : this.state === 'done' ? 0.35 : 1)); wind.y += 0.5; const h = dt / n;
    if (h > 0) for (let i = 1; i <= n; i++) {
      const k = i / n; P.lerpVectors(this.headP, head, k); QD.copy(this.headQ).slerp(hq, k); const gust = 1 + 0.35 * Math.sin((this.time - dt + h * i) * 9.1) + 0.2 * Math.sin((this.time - dt + h * i) * 15.7);
      this.pony.step(h, P, QD, REST[I.head], this.push, wind, gust, wet, 17, 0.105, this.rot[I.chest], this.pos[I.chest]); for (const l of this.locks) l.step(h, P, QD, REST[I.head], this.push, wind, gust, wet, 30, 0.082, null, null);
      A.lerpVectors(this.ankleP, G, k); B.lerpVectors(this.tailP, H, k); this.leash.rope(h, A, B, this.push, wind, this.boardPos, D.set(0, 1, 0).applyQuaternion(this.boardQuat), wet);
    }
    this.headP.copy(head); this.headQ.copy(hq); this.ankleP.copy(G); this.tailP.copy(H);
    this.pony.pose(hq, this.pos, this.rot, I.pony1); this.locks[0].pose(hq, this.pos, this.rot, I.lockR1); this.locks[1].pose(hq, this.pos, this.rot, I.lockL1);
  }

  /** three의 뼈 행렬 배열(열 우선)에 바로 쓴다: T(pos) R T(-rest) */
  write(out: Float32Array): void {
    for (let i = 0; i < COUNT; i++) {
      const { x, y, z, w } = this.rot[i], r = REST[i], p = this.pos[i], o = i * 16, x2 = x + x, y2 = y + y, z2 = z + z, xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = w * x2, wy = w * y2, wz = w * z2;
      const a = 1 - yy - zz, b = xy + wz, c = xz - wy, d = xy - wz, e = 1 - xx - zz, f = yz + wx, g = xz + wy, h = yz - wx, k = 1 - xx - yy;
      out[o] = a; out[o + 1] = b; out[o + 2] = c; out[o + 3] = 0; out[o + 4] = d; out[o + 5] = e; out[o + 6] = f; out[o + 7] = 0; out[o + 8] = g; out[o + 9] = h; out[o + 10] = k; out[o + 11] = 0;
      out[o + 12] = p.x - a * r.x - d * r.y - g * r.z; out[o + 13] = p.y - b * r.x - e * r.y - h * r.z; out[o + 14] = p.z - c * r.x - f * r.y - k * r.z; out[o + 15] = 1;
    }
  }
  /** 발바닥 한 점의 자리(보드 기준). 시험과 뷰어에서 쓴다 */
  soleOnBoard(side: 0 | 1, point: Vector3, out: Vector3): Vector3 { const i = LEGS[side].end; return out.copy(point).sub(REST[i]).applyQuaternion(this.rot[i]).add(this.pos[i]).sub(this.boardPos).applyQuaternion(QA.copy(this.boardQuat).invert()); }
  static surface(x: number): number { return surfaceAt(x); }
}
const A2 = V(), B2 = V(), C2 = V(), D2 = V(), E2 = V(), P1 = V(), P2 = V(), Q1 = new Quaternion(), Q2 = new Quaternion();
const FACE = ['jaw', 'lidL', 'lidR', 'browL', 'browR', 'smileL', 'smileR', 'eyeL', 'eyeR'].map(b => I[b]);
