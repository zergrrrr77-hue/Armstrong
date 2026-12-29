import type { Cue, RideState } from '../view/contracts.ts';
import type { Move } from './tuning.ts';
import { AIR, G, JUDGE, NOSE, RIDE } from './tuning.ts';
import type { Local } from './wave.ts';
import { RIDE_HIGH, RIDE_LOW, Wave, clamp, point, smooth, tubeOpen } from './wave.ts';

/** 엄지 입력. x: 왼쪽(-1)은 파도 벽을 오르고 오른쪽(+1)은 내려간다. y: 위(+1)는 가속, 아래(-1)는 감속 */
export interface Input { x: number; y: number; held: boolean; /** 빠르게 두 번 누른 채로 있는 동안. 노즈로 걸어간다 */ step?: boolean }
export type RideEvent =
  | { type: 'cue'; cue: Cue; power: number; step: number }
  | { type: 'move'; move: Move; label: string; points: number; step: number; repeat: number }
  | { type: 'end'; clean: boolean };

const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const P = { z: 0, y: 0 }, Q = { z: 0, y: 0 }, L: Local = { d: 0, height: 0, hollow: 0 };

/** 파도 하나를 타는 동안의 모든 규칙. 화면을 모른다. */
export class Ride {
  readonly wave: Wave;
  readonly local: Local = { d: 0, height: 0, hollow: 0 };
  time = 0;
  state: RideState = 'paddle';
  t = 0;
  x = 6;
  /** 벽에서의 높이 0(골) ~ 1(입술) */
  r = .62;
  y = 0; z = 0;
  speed = 6;
  /** 진행 방향. 0은 앞, +는 벽 위쪽, -는 아래쪽 */
  heading = 0;
  turning = 0;
  tube = 0;
  tubeTime = 0;
  wobble = 0;
  /** 노즈까지 걸어간 정도 0~1과, 두 발을 다 거는 행 텐의 정도 0~1 */
  nose = 0; ten = 0; noseTime = 0;
  /** 연속 기술로 오르는 흐름 0~1 */
  flow = 0;
  combo = 0;
  total = 0;
  assist: number;
  events: RideEvent[] = [];
  best: { move: Move; label: string; points: number } | null = null;
  log: { move: Move; label: string; points: number }[] = [];
  // 공중
  air = { t: 0, length: 1, x: 0, y: 0, z: 0, vx: 0, vy: 0, zEnd: 0, rEnd: 0, spin: 0, rate: 0, height: 0 };
  cause = '';
  private used: Partial<Record<string, number>> = {};
  private topAt = -9; private topHeading = 0; private topSpeed = 0;
  private bottomAt = -9; private bottomSpeed = 0;
  private cutAt = -9; private cutFrom = 0;
  private tubeBest = 0; private tubeGap = 0; private closing = false; private squeeze = 0; private lipAt = 0;
  private noseBest = 0; private tenTime = 0; private walking = false; private calm = 0; private bail = 0;

  constructor(wave: Wave, assist = 1) { this.wave = wave; this.assist = assist; this.x = wave.peel(0) + 7; this.place(); }

  /** 심판 점수 0~10 */
  get score(): number { return 10 * (1 - Math.exp(-(this.total + this.pending) / JUDGE.scale)); }
  /** 아직 배럴 안에서 쌓이는 중인 점수. 빠져나와야 다 받는다 */
  get pending(): number { return (this.tubeTime > .45 ? JUDGE.tube * .4 * (1 - Math.exp(-this.tubeBest / JUDGE.tube)) : 0) + this.noseWorth * .4; }
  private get noseWorth(): number { return this.noseTime > .3 ? JUDGE.nose * (1 - Math.exp(-this.noseBest / JUDGE.nose)) : 0; }
  get noseLabel(): string { return this.tenTime > .5 ? '행 텐' : '행 파이브'; }
  /** 끝 구간까지 남은 정도 */
  get progress(): number { return clamp(this.x / (this.wave.length - 40)); }

  place(): void { this.wave.at(this.x, this.time, this.local); point(this.local, RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * this.r, P); this.z = P.z; this.y = P.y; }
  private cue(cue: Cue, power = 1): void { this.events.push({ type: 'cue', cue, power: clamp(power), step: this.combo }); }
  private award(move: Move, label: string, points: number): void {
    const n = this.used[label] ?? 0; this.used[label] = n + 1; points *= JUDGE.repeat ** n * (1 + Math.min(6, this.combo) * .06);
    if (points < .15) return;
    this.combo++; this.total += points; this.flow = Math.min(1, this.flow + .10 + points * .035);
    const e = { move, label, points }; this.log.push(e); if (!this.best || points > this.best.points) this.best = e;
    this.events.push({ type: 'move', ...e, step: this.combo, repeat: n }); this.cue('score', points / 6);
  }
  private enter(s: RideState): void { this.state = s; this.t = 0; }
  private fall(cause: string): void {
    if (this.state === 'wipeout' || this.state === 'done') return;
    if (this.tubeTime > .5) this.award('barrel', '배럴', JUDGE.tube * .4 * (1 - Math.exp(-this.tubeBest / JUDGE.tube)));
    if (this.noseTime > .3) this.award('nose', this.noseLabel, this.noseWorth * .4); this.nose = this.ten = this.noseTime = 0; this.walking = false;
    this.tubeTime = 0; this.cause = cause; this.flow = 0; this.combo = 0; this.enter('wipeout'); this.cue('wipeout');
  }
  private shake(amount: number, cause: string): void { this.wobble += amount; this.flow *= .55; if (this.wobble >= 1) this.fall(cause); else this.cue('wobble', amount); }

  step(dt: number, input: Input): void {
    this.time += dt; this.t += dt;
    switch (this.state) {
      case 'paddle': this.paddle(dt, input); break;
      case 'popup': case 'ride': this.ride(dt, input); break;
      case 'air': this.fly(dt, input); break;
      case 'wipeout': this.tumble(dt); break;
    }
    if (this.state !== 'air') this.wobble = Math.max(0, this.wobble - dt * .55);
    this.flow = Math.max(0, this.flow - dt * .035);
  }

  private paddle(dt: number, input: Input): void {
    // 손을 대면 일어선다. 늦으면 알아서 일어난다.
    this.speed = 6.2; this.x += this.speed * dt; this.r += (.80 - this.r) * dt * .8; this.place();
    if (this.t > .5 && input.held || this.t > 2.6) { this.enter('popup'); this.heading = -.7; this.speed = 7.4; this.cue('popup'); }
  }

  private ride(dt: number, input: Input): void {
    const { local } = this, was = this.r;
    if (this.state === 'popup' && this.t > .55) this.enter('ride');
    // ---- 엄지의 방향이 곧 가고 싶은 방향이다
    let want: number; const mag = input.held ? Math.min(1, Math.hypot(input.x, input.y)) : 0;
    const tuck = input.held ? clamp(input.y) : 0, stall = input.held ? clamp(-input.y - .15) / .85 : 0;
    if (mag > .16) {
      want = -input.x * (input.x < 0 ? RIDE.up : RIDE.down);
      // 오른쪽 아래로 당기면 무너지는 쪽으로 되돌아가는 컷백
      if (input.x > .25 && input.y < -.35) want = -RIDE.down - (RIDE.cutback - RIDE.down) * smooth(.35, .8, -input.y);
    } else want = clamp((.46 - this.r) * 1.5, -.5, .5) * (1 - .75 * this.tube); // 손을 떼면 벽 가운데를 따라간다
    // 배럴 안에서는 물이 위로 감아올리고 이리저리 민다. 깊을수록 세다
    if (this.tube > .3) { const deep = clamp(-local.d / 5); want += this.tube * (.10 + .22 * deep + (.16 + .34 * deep) * Math.sin(this.time * 2.1 + Math.sin(this.time * .83) * 2)); }
    this.stroll(dt, input); const n = this.nose;
    if (n > 0) { // 노즈에서는 크게 꺾을 수 없다. 물결이 보드를 위아래로 밀고, 엄지로 높이를 지킨다
      const calm = mag > .16 ? -input.x * NOSE.steer : clamp((.54 - this.r) * 1.2, -.2, .2); want += (calm + (.16 + .08 * this.ten) * Math.sin(this.time * 1.9 + Math.sin(this.time * .7) * 2) - want) * smooth(0, .4, n); }
    if (this.state === 'popup') want = Math.min(want, -.25);
    // 골에서는 더 내려갈 수 없고, 입술에서는 힘이 모자라면 떨어진다
    if (this.r < .10 && want < 0 && want > -1.6) want = 0;
    const slack = local.d > 7 ? .55 : 1, rate = (RIDE.turn - (RIDE.turn - RIDE.turnFast) * clamp((this.speed - 6) / 8)) * slack;
    let delta = clamp((want - this.heading) * 7, -rate, rate);
    this.turning += (delta - this.turning) * (1 - Math.exp(-16 * dt)); this.heading += this.turning * dt;
    // ---- 속력: 내려가면 빨라지고 올라가면 느려진다. 무너지는 자리가 민다
    const v = RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * this.r, e = .012; point(local, v - e, P); point(local, v + e, Q);
    const ds = Math.hypot(Q.z - P.z, Q.y - P.y) || 1e-3, slope = (Q.y - P.y) / ds, arc = Math.max(.7, ds / (2 * e) * (RIDE_HIGH - RIDE_LOW));
    const near = smooth(11, 2.2, local.d) * (local.d < -.5 ? 1 : 1), power = RIDE.shoulder + (RIDE.pocket - RIDE.shoulder) * near * (.72 + .28 * smooth(0, .3, this.r));
    let target = power * (1 + (RIDE.tuck - 1) * tuck) * (1 - (1 - RIDE.stall) * stall) * (1 + this.flow * .06) * Math.sqrt(local.height / 3);
    if (n > 0) { this.wave.at(this.x + 1, this.time, L); const peel = 7.6 / Math.max(.4, L.d - local.d); target += (peel - NOSE.drag - NOSE.dragTen * this.ten - target) * n; } // 무너지는 물이 천천히 따라잡는다
    this.speed += (target - this.speed) * (RIDE.drive * (stall > .1 && n === 0 ? 2.6 : 1) + 2.4 * n) * dt;
    this.speed += (-G * RIDE.gravity * slope * Math.sin(this.heading) - RIDE.drag * this.speed * Math.abs(this.turning) * 3) * dt;
    this.speed = clamp(this.speed, RIDE.minSpeed, RIDE.maxSpeed);
    // ---- 이동
    const up = this.speed * Math.sin(this.heading); this.x += this.speed * Math.cos(this.heading) * dt; this.r += up / arc * dt;
    if (this.r < .04) { this.r = .04; if (was >= .04 && up < -3) this.cue('carve', -up / 9); }
    this.wave.at(this.x, this.time, local);
    // ---- 입술
    if (this.r >= .97) {
      const covered = tubeOpen(local) > .35;
      if (!covered && up > RIDE.launch && local.height > 1.6 && local.d < 9 && n < .1 && (input.x < -.3 || !input.held)) { this.r = 1; this.place(); this.launch(up); return; }
      this.r = .97; if (this.heading > 0) this.heading = Math.max(-.2, this.heading - 9 * dt);
      if (covered) this.squeeze += dt * 2.0;
    }
    this.moves(up); this.barrel(dt); this.place(); this.hang(dt);
    if (this.state === 'wipeout') return;
    // ---- 삼켜짐
    const limit = RIDE.foamSoft + (RIDE.foam - RIDE.foamSoft) * smooth(.45, .8, local.hollow);
    if (local.d < limit) this.fall(this.tubeTime > .4 ? '배럴이 닫혔습니다' : '물거품에 잡혔습니다');
    else if (local.d < limit + 1.1) this.wobble = Math.min(.95, this.wobble + dt * 1.1);
    if (this.squeeze > 0) { this.squeeze = Math.max(0, this.squeeze - dt * .7); if (this.squeeze > 1) this.fall('입술에 맞았습니다'); }
    // ---- 마지막 구간이 한꺼번에 무너지기 전에 빠져나간다
    if (this.x > this.wave.length - 46 && !this.closing) { this.closing = true; this.cue('close'); }
    if (this.x > this.wave.length - 34) { if (this.tubeTime > .35) this.leaveTube(); this.leaveNose(); this.award('exit', '완주', 2.4); this.enter('done'); this.cue('best'); this.events.push({ type: 'end', clean: true }); }
  }

  /** 턴을 알아보고 점수를 준다. 세게, 무너지는 자리 가까이에서 할수록 높다. */
  private moves(up: number): void {
    const { heading: h, r, time, local } = this, close = .45 + .55 * smooth(9, 1.5, local.d);
    if (r < .34 && h < -.35) { this.bottomAt = time; this.bottomSpeed = this.speed; }
    if (this.bottomAt > 0 && time - this.bottomAt < .9 && h > .62) { this.bottomAt = -9; const p = clamp((this.bottomSpeed - 6) / 7); this.speed += .9 * p; this.cue('carve', .45 + .55 * p); if (p > .35) this.award('bottom', '바텀 턴', .55 * p * close); }
    if (r > .60 && h > .55) { this.topAt = time; this.topHeading = h; this.topSpeed = this.speed; this.lipAt = Math.max(this.lipAt, r); }
    if (this.topAt > 0) {
      if (time - this.topAt > 1.0) { this.topAt = -9; this.lipAt = 0; }
      else if (h < -.42) { const p = clamp((this.topSpeed - 4) / 8) * (.55 + .45 * smooth(.6, .95, this.lipAt)); const sharp = 1 - clamp((time - this.topAt - .18) / .8) * .5; this.topAt = -9; this.lipAt = 0; this.cue('spray', p * sharp); this.award('snap', p * sharp > .55 ? '스냅' : '탑 턴', (1.0 + 2.6 * p) * sharp * close); }
    }
    if (h < -1.75 && this.cutAt < 0) { this.cutAt = time; this.cutFrom = local.d; this.cue('spray', .7); }
    if (this.cutAt > 0 && h > -.7) { const gain = this.cutFrom - local.d; this.cutAt = -9; if (gain > 1) this.award('cutback', '컷백', 1.0 + clamp(gain / 7) * 2.4); }
    if (this.heading < -2.9) this.heading = -2.9; if (up > 0 && this.heading > 1.5) this.heading = 1.5;
  }

  /** 배럴: 뒤로 깊이 들어갈수록 초당 점수가 커진다. */
  private barrel(dt: number): void {
    const open = tubeOpen(this.local), inside = open * smooth(1.0, .80, this.r);
    this.tube += (inside - this.tube) * (1 - Math.exp(-7 * dt));
    if (inside > .5) {
      if (this.tubeTime === 0) { this.cue('tubeIn'); this.tubeBest = 0; }
      this.tubeTime += dt; this.tubeGap = 0; const depth = clamp(-this.local.d / 5); this.tubeBest += dt * (1.6 + 3.6 * depth);
      this.flow = Math.min(1, this.flow + dt * .16);
    } else if (this.tubeTime > 0 && (this.tubeGap += dt) > .22) this.leaveTube();
  }
  private leaveTube(): void {
    const s = this.tubeTime; this.tubeTime = 0; this.tubeGap = 0; if (s < .45) return;
    this.cue('tubeOut'); this.speed = Math.min(RIDE.maxSpeed, this.speed + 1.4); this.award('barrel', s > 3 ? '딥 배럴' : '배럴', JUDGE.tube * (1 - Math.exp(-this.tubeBest / JUDGE.tube)));
  }

  /** 두 번 눌러 버티면 노즈로 걸어가고, 손을 떼면 돌아온다. */
  private stroll(dt: number, input: Input): void {
    const { local } = this, ask = !!input.step && input.held && this.state === 'ride' && this.tube < .3 && !this.closing;
    // 방향을 틀려고 급히 다시 누른 손은 걷기로 보지 않는다. 잠깐 가만히 눌러야 하고, 먼저 크게 밀면 떼기 전까지 걷지 않는다
    this.calm = !input.step ? 0 : this.calm < 0 || !this.walking && this.nose === 0 && Math.abs(input.x) > .6 ? -1 : this.calm + dt;
    // 놀라서 크게 밀거나 아래로 당기면 넘어뜨리지 않고 걸어 돌아온다
    this.bail = this.walking && (Math.abs(input.x) > .85 || input.y < -.6) ? this.bail + dt : 0; if (this.bail > .12) this.calm = -1;
    if (!ask || this.calm < 0) this.walking = false;
    else if (!this.walking && this.nose === 0 && this.calm > .1 && local.d > NOSE.near && local.d < NOSE.far && this.r > .2 && this.r < .88 && Math.abs(this.heading) < .8) { this.walking = true; this.cue('grab', .7); }
    const was = this.nose; this.nose = clamp(this.nose + (this.walking ? dt / NOSE.walk : -dt / NOSE.back)); this.ten = clamp(this.ten + (this.nose >= 1 && input.y > .45 ? dt : -dt) / .4);
    if (was > 0 && !this.walking && this.nose < .2) this.leaveNose();
  }
  /** 노즈에 서 있는 동안: 무너지는 자리에 가까울수록, 두 발을 다 걸수록 빨리 쌓인다. 힘이 없는 자리에서는 노즈가 가라앉는다. */
  private hang(dt: number): void {
    if (this.nose < .6) return; const { local, r } = this;
    const sink = Math.max(0, NOSE.low - r) / .14 + Math.max(0, r - NOSE.high) / .12 + Math.max(0, local.d - NOSE.far) / 2.5;
    if (sink > 0 && (this.wobble += dt * (.55 + Math.min(2, sink) * 1.25)) >= 1) { this.fall('노즈가 물에 박혔습니다'); return; }
    if (this.nose < 1) return; const close = smooth(8, 1.2, local.d);
    this.noseTime += dt; this.tenTime += dt * this.ten; this.noseBest += dt * (1.1 + 2.7 * close) * (1 + .55 * this.ten); this.flow = Math.min(1, this.flow + dt * .12);
  }
  private leaveNose(): void { const worth = this.noseWorth, label = this.noseLabel; this.noseTime = this.noseBest = this.tenTime = 0; if (worth) { this.speed = Math.min(RIDE.maxSpeed, this.speed + 1.8); this.award('nose', label, worth); } }

  private launch(up: number): void {
    const a = this.air, vy = Math.min(8.4, 2.4 + up * .66); this.tubeTime = 0;
    a.t = 0; a.x = this.x; a.y = this.y; a.z = this.z; a.vy = vy; a.vx = Math.max(this.speed * Math.cos(this.heading), 7.4) + .4; a.spin = 0; a.rate = 0; a.height = vy * vy / (2 * AIR.gravity); a.rEnd = .42;
    // 내려앉을 벽을 미리 찾아 그 자리로 부드럽게 이끈다.
    let T = vy / AIR.gravity * 2; const l: Local = { d: 0, height: 0, hollow: 0 };
    for (let i = 0; i < 5; i++) { this.wave.at(a.x + a.vx * T, this.time + T, l); point(l, RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * a.rEnd, P); T = (vy + Math.sqrt(Math.max(.1, vy * vy - 2 * AIR.gravity * (P.y - a.y)))) / AIR.gravity; }
    // 물거품 위로 떨어지지 않게 파도의 속도에 맞춘다.
    if (l.d < 1.2) { a.vx += (1.8 - l.d) / T; this.wave.at(a.x + a.vx * T, this.time + T, l); point(l, RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * a.rEnd, P); }
    a.length = T; a.zEnd = P.z; this.enter('air'); this.cue('launch', a.height / 3.6);
  }
  private fly(dt: number, input: Input): void {
    const a = this.air; a.t += dt; const k = clamp(a.t / a.length);
    const want = input.held && Math.abs(input.x) > .2 ? input.x * AIR.spin : 0; a.rate += (want - a.rate) * (1 - Math.exp(-(want ? 9 : 5) * dt));
    a.spin += a.rate * dt;
    // 손을 떼면 가장 가까운 한 바퀴로 맞춰 준다.
    if (!want && k > .25) { const goal = Math.round(a.spin / (Math.PI * 2)) * Math.PI * 2, off = goal - a.spin; a.spin += off * (1 - Math.exp(-5.2 * this.assist * dt)); }
    this.x = a.x + a.vx * a.t; this.y = a.y + a.vy * a.t - .5 * AIR.gravity * a.t * a.t; this.z = a.z + (a.zEnd - a.z) * smooth(0, 1, k); this.speed = a.vx; this.tube *= Math.exp(-8 * dt); this.heading *= Math.exp(-3 * dt);
    this.wave.at(this.x, this.time, this.local);
    if (a.t < a.length) return;
    const turns = Math.round(a.spin / (Math.PI * 2)), off = Math.abs(wrap(a.spin)); this.r = a.rEnd; this.heading = -.55; this.turning = 0; this.speed = Math.min(RIDE.maxSpeed, a.vx + 1.6); this.enter('ride'); this.place();
    if (off > AIR.ok / Math.sqrt(this.assist) + .2) { this.fall('착지가 돌아갔습니다'); return; }
    const clean = off < AIR.clean, n = Math.abs(turns), label = n ? `에어 ${n * 360}` : '스트레이트 에어';
    this.cue(clean ? 'land' : 'landHard', a.height / 3); if (!clean) this.shake(.5, '착지가 흔들렸습니다'); if (this.state !== 'ride') return;
    this.award('air', label, (1.3 + a.height * .75 + n * 2.7) * (clean ? 1 : .55));
  }
  private tumble(dt: number): void {
    this.tube *= Math.exp(-3 * dt); this.speed *= Math.exp(-1.6 * dt); this.x += this.speed * .6 * dt; this.r += (.25 - this.r) * dt * 2; this.place();
    if (this.t > 1.9) { this.enter('done'); this.events.push({ type: 'end', clean: false }); }
  }
}
