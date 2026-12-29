// 화면과 무관한 전투 시뮬레이션. 같은 seed와 입력이면 항상 같은 결과가 나온다.
import { ARENA_RADIUS, ATTACKS, BOSS, CHAINS, HITSTOP, PLAYER, REST } from './tuning.ts';
import type { Attack, AttackId } from './tuning.ts';

export type Action = 'light' | 'heavy' | 'parry' | 'dodge' | 'heal';
export type State =
  | 'move' | 'attack' | 'parry' | 'guard' | 'dodge' | 'heal'
  | 'hit' | 'broken' | 'recoil' | 'phase' | 'dead';

export interface Input {
  /** 월드 좌표 이동 방향. 길이 0~1 */
  x: number; z: number;
  guard: boolean;
  pressed: Action[];
  lockOn: boolean;
}

export interface Fighter {
  x: number; z: number; vx: number; vz: number; yaw: number;
  hp: number; posture: number; postureWait: number;
  state: State; t: number;
  attack: AttackId | null; landed: boolean;
  radius: number;
}

export type GameEvent =
  | { type: 'swing'; who: 'player' | 'boss'; attack: AttackId }
  | { type: 'telegraph'; attack: AttackId; perilous: boolean }
  | { type: 'hit'; on: 'player' | 'boss'; attack: AttackId; x: number; z: number; damage: number }
  | { type: 'guard'; on: 'player' | 'boss'; x: number; z: number }
  | { type: 'parry'; perfect: boolean; streak: number; x: number; z: number }
  | { type: 'broken'; who: 'player' | 'boss'; x: number; z: number }
  | { type: 'evade' } | { type: 'dodge' } | { type: 'heal' } | { type: 'phase' }
  | { type: 'end'; won: boolean };

const RAD = Math.PI / 180;
export const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const approach = (v: number, to: number, d: number) => v < to ? Math.min(v + d, to) : Math.max(v - d, to);

function fighter(z: number, yaw: number, hp: number, radius: number): Fighter {
  return { x: 0, z, vx: 0, vz: 0, yaw, hp, posture: 0, postureWait: 0, state: 'move', t: 0, attack: null, landed: false, radius };
}

export class World {
  player = fighter(-5, 0, PLAYER.hp, PLAYER.radius);
  boss = fighter(4, Math.PI, BOSS.hp, BOSS.radius);
  phase: 1 | 2 = 1;
  hitstop = 0;
  time = 0;
  heals = PLAYER.heals;
  over: 'won' | 'lost' | null = null;
  events: GameEvent[] = [];
  stats = { parries: 0, perfects: 0, hitsTaken: 0, deathblows: 0 };

  private seed: number;
  private assist: number;
  private buffer: { action: Action; left: number } | null = null;
  private invuln = 0;
  private dodgeX = 0;
  private dodgeZ = 1;
  private healed = false;
  private evaded = false;
  private chain: AttackId[] = [];
  private rest = 1200;
  private strafe = 1;
  private guarded = 0;
  /** 맞지 않고 이어 간 완벽 패링 횟수 */
  streak = 0;
  /** 반격이 가능한 남은 시간 */
  riposte = 0;
  private lastParry = -Infinity;
  /** 이번 패링의 판정 배율. 헛친 직후 연타하면 절반이 된다. */
  private parryScale = 1;

  /** assist: 패링 판정 배율. 접근성 옵션에서 쓴다. */
  constructor(seed = 1, assist = 1) { this.seed = seed >>> 0; this.assist = assist; }

  private random(): number {
    this.seed = (this.seed + 0x6d2b79f5) >>> 0;
    let t = this.seed;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  distance(): number { return Math.hypot(this.boss.x - this.player.x, this.boss.z - this.player.z); }

  step(dt: number, input: Input): void {
    // 정지 중 입력도 버퍼에 남고, 버퍼 시간은 정지가 풀린 뒤부터 흐른다.
    for (const action of input.pressed) {
      const defense = action === 'parry' || action === 'dodge';
      this.buffer = { action, left: defense ? PLAYER.bufferDefense : PLAYER.bufferAttack };
    }
    if (this.hitstop > 0) { this.hitstop = Math.max(0, this.hitstop - dt); return; }
    this.time += dt;
    this.invuln = Math.max(0, this.invuln - dt);
    this.riposte = Math.max(0, this.riposte - dt);
    this.stepPlayer(dt, input);
    this.stepBoss(dt);
    this.resolve(this.player, this.boss);
    this.resolve(this.boss, this.player);
    this.separate();
    this.regen(this.player, dt, PLAYER.postureRegen * (input.guard ? 1.3 : 1));
    this.regen(this.boss, dt, BOSS.postureRegen * (0.35 + 0.65 * this.boss.hp / BOSS.hp));
    if (this.buffer && (this.buffer.left -= dt) <= 0) this.buffer = null;
  }

  private parryWindow(): number { return PLAYER.parryWindow * this.parryScale; }

  private enter(f: Fighter, state: State, attack: AttackId | null = null): void {
    f.state = state; f.t = 0; f.attack = attack; f.landed = false;
  }

  // ---- 플레이어 ----
  private stepPlayer(dt: number, input: Input): void {
    const p = this.player;
    p.t += dt;
    if (p.state === 'dead') { this.slide(p, 0, 0, dt, 20); return; }
    this.consume(input);

    const toBoss = Math.atan2(this.boss.x - p.x, this.boss.z - p.z);
    const moving = Math.hypot(input.x, input.z) > 0.15;
    const moveYaw = Math.atan2(input.x, input.z);

    switch (p.state) {
      case 'move':
        if (input.guard) { this.enter(p, 'guard'); break; }
        this.slide(p, input.x * PLAYER.run, input.z * PLAYER.run, dt, PLAYER.accel);
        if (input.lockOn) this.face(p, toBoss, PLAYER.turn, dt);
        else if (moving) this.face(p, moveYaw, PLAYER.turn, dt);
        break;
      case 'guard':
        if (!input.guard) { this.enter(p, 'move'); break; }
        this.slide(p, input.x * PLAYER.guardWalk, input.z * PLAYER.guardWalk, dt, PLAYER.accel);
        this.face(p, input.lockOn || !moving ? toBoss : moveYaw, PLAYER.turn, dt);
        break;
      case 'parry': {
        this.slide(p, 0, 0, dt, PLAYER.accel);
        this.face(p, toBoss, PLAYER.turn, dt);
        const window = this.parryWindow();
        if (p.t >= window && input.guard) this.enter(p, 'guard');
        else if (p.t >= window + PLAYER.parryRecovery) this.enter(p, 'move');
        break;
      }
      case 'dodge': {
        // 처음에 빠르고 끝에서 감속한다. 적분하면 dodgeDistance가 된다.
        const k = Math.min(1, p.t / PLAYER.dodge);
        const speed = PLAYER.dodgeDistance / (PLAYER.dodge / 1000) * 2 * (1 - k);
        p.vx = this.dodgeX * speed; p.vz = this.dodgeZ * speed;
        this.integrate(p, dt);
        if (input.lockOn) this.face(p, toBoss, PLAYER.turn, dt);
        if (p.t >= PLAYER.dodge) this.enter(p, 'move');
        break;
      }
      case 'attack': {
        const a = ATTACKS[p.attack!];
        const aim = input.lockOn || this.distance() < 4 ? toBoss : moving ? moveYaw : p.yaw;
        if (p.t < a.startup) this.face(p, aim, PLAYER.turn, dt);
        this.lunge(p, a, dt, this.boss);
        if (p.t >= a.startup + a.active + a.recovery) this.enter(p, 'move');
        break;
      }
      case 'heal':
        this.slide(p, input.x * 1.6, input.z * 1.6, dt, PLAYER.accel);
        if (!this.healed && p.t >= PLAYER.healAt) {
          this.healed = true; this.heals--;
          p.hp = Math.min(PLAYER.hp, p.hp + PLAYER.healAmount);
          this.events.push({ type: 'heal' });
        }
        if (p.t >= PLAYER.healTime) this.enter(p, 'move');
        break;
      case 'hit':
        this.slide(p, 0, 0, dt, 22);
        if (p.t >= PLAYER.hitstun) this.enter(p, 'move');
        break;
      case 'broken':
        this.slide(p, 0, 0, dt, 22);
        if (p.t >= PLAYER.guardBreak) { p.posture = 0; this.enter(p, 'move'); }
        break;
    }
  }

  /** 버퍼에 있는 행동을 지금 실행할 수 있으면 실행한다. */
  private consume(input: Input): void {
    if (!this.buffer) return;
    const p = this.player, action = this.buffer.action;
    let free = p.state === 'move' || p.state === 'guard';
    let combo: AttackId = 'light1';
    if (p.state === 'attack') {
      const a = ATTACKS[p.attack!];
      const recovering = p.t - a.startup - a.active;
      const defense = action === 'dodge' || action === 'parry';
      // 판정 중에는 취소 불가. 준비 동작 초반과 후딜은 방어로 취소할 수 있다.
      if (defense) free = recovering >= 0 || p.t < Math.min(120, a.startup * 0.5);
      else free = recovering >= 90;
      if (a.next) combo = a.next;
    } else if (p.state === 'parry') {
      // 패링 성공(landed) 뒤에는 즉시 반격할 수 있다.
      free = p.landed || (action === 'dodge' && p.t >= this.parryWindow());
    } else if (p.state === 'dodge') free = p.t >= PLAYER.dodgeCancel;
    else if (p.state === 'hit') free = action === 'dodge' && p.t >= PLAYER.hitstun * 0.7;
    if (!free) return;
    if (action === 'heal' && (this.heals <= 0 || p.hp >= PLAYER.hp)) { this.buffer = null; return; }
    this.buffer = null;

    if (action === 'dodge') {
      const len = Math.hypot(input.x, input.z);
      if (len > 0.15) { this.dodgeX = input.x / len; this.dodgeZ = input.z / len; }
      else { this.dodgeX = -Math.sin(p.yaw); this.dodgeZ = -Math.cos(p.yaw); }
      if (!input.lockOn && len > 0.15) p.yaw = Math.atan2(this.dodgeX, this.dodgeZ);
      this.evaded = false;
      this.enter(p, 'dodge'); this.events.push({ type: 'dodge' });
    } else if (action === 'parry') {
      const spam = this.time - this.lastParry < PLAYER.parrySpam;
      this.parryScale = this.assist * (spam ? 0.5 : 1);
      this.lastParry = this.time;
      this.enter(p, 'parry');
    }
    else if (action === 'heal') { this.healed = false; this.enter(p, 'heal'); }
    else {
      const finish = this.boss.state === 'broken' && this.distance() < 4.2;
      const id: AttackId = finish ? 'deathblow' : this.riposte > 0 ? 'riposte' : action === 'heavy' ? 'heavy' : combo;
      this.riposte = 0;
      this.enter(p, 'attack', id); this.events.push({ type: 'swing', who: 'player', attack: id });
    }
  }

  // ---- 보스 ----
  private stepBoss(dt: number): void {
    const b = this.boss, p = this.player;
    b.t += dt;
    const yaw = Math.atan2(p.x - b.x, p.z - b.z);
    switch (b.state) {
      case 'move': case 'guard': {
        this.face(b, yaw, BOSS.turn, dt);
        if (this.over) { this.slide(b, 0, 0, dt, 20); break; }
        if (b.state === 'guard' && b.t > 380) this.enter(b, 'move');
        const d = this.distance();
        this.rest -= dt;
        // 간격 3m를 유지하며 옆으로 돈다. 쉬는 시간이 끝나면 거리에 맞는 연속기를 고른다.
        const speed = d > 5 ? BOSS.chase : BOSS.walk;
        const forward = d > 3.4 ? 1 : d < 2.2 ? -0.8 : 0;
        const side = d < 5 ? this.strafe * 0.7 : 0;
        const fx = Math.sin(yaw), fz = Math.cos(yaw);
        this.slide(b, (fx * forward + fz * side) * speed, (fz * forward - fx * side) * speed, dt, 24);
        if (this.rest <= 0) {
          const options = CHAINS[this.phase].filter(c => d >= c.min && d <= c.max);
          let roll = this.random() * options.reduce((s, c) => s + c.weight, 0);
          const pick = options.find(c => (roll -= c.weight) <= 0);
          if (pick) this.startChain(pick.moves);
        }
        break;
      }
      case 'attack': {
        const a = ATTACKS[b.attack!];
        if (b.t < a.startup - BOSS.trackUntil) this.face(b, yaw, BOSS.turn * 0.7, dt);
        this.lunge(b, a, dt, p);
        if (b.t >= a.startup && b.t - dt < a.startup) this.events.push({ type: 'swing', who: 'boss', attack: b.attack! });
        const recovery = this.chain.length ? Math.min(120, a.recovery) : a.recovery;
        if (b.t >= a.startup + a.active + recovery) this.nextMove();
        break;
      }
      case 'recoil':
        this.slide(b, 0, 0, dt, 18);
        if (b.t >= BOSS.recoil) this.relax();
        break;
      case 'broken':
        this.slide(b, 0, 0, dt, 18);
        if (b.t >= BOSS.broken) { b.posture = 0; this.relax(); }
        break;
      case 'phase':
        this.slide(b, 0, 0, dt, 18);
        if (b.t >= BOSS.phaseChange) this.startChain(this.distance() > 5 ? ['leap', 'backslash'] : ['slash', 'backslash', 'overhead']);
        break;
      case 'dead': this.slide(b, 0, 0, dt, 18);
    }
  }

  private startChain(moves: AttackId[]): void { this.chain = [...moves]; this.guarded = 0; this.nextMove(); }

  private nextMove(): void {
    const id = this.chain.shift();
    if (!id || this.over) { this.relax(); return; }
    this.enter(this.boss, 'attack', id);
    this.events.push({ type: 'telegraph', attack: id, perilous: !!ATTACKS[id].perilous });
  }

  private relax(): void {
    this.chain = [];
    const [min, max] = REST[this.phase];
    this.rest = min + this.random() * (max - min);
    this.strafe = this.random() < 0.5 ? -1 : 1;
    this.enter(this.boss, 'move');
  }

  // ---- 판정 ----
  private resolve(from: Fighter, to: Fighter): void {
    if (from.state !== 'attack' || from.landed) return;
    const id = from.attack!, a = ATTACKS[id];
    if (from.t < a.startup || from.t >= a.startup + a.active) return;
    const dx = to.x - from.x, dz = to.z - from.z;
    if (Math.hypot(dx, dz) > a.range + to.radius) return;
    if (Math.abs(wrap(Math.atan2(dx, dz) - from.yaw)) > a.arc / 2 * RAD) return;
    if (to.state === 'dead') return;
    if (from === this.player) this.hitBoss(id, a); else this.hitPlayer(id, a);
  }

  private hitBoss(id: AttackId, a: Attack): void {
    const p = this.player, b = this.boss;
    p.landed = true;
    if (b.state === 'phase') return;
    const x = b.x, z = b.z;
    const guarding = id !== 'deathblow' && (b.state === 'move' || b.state === 'guard');
    if (guarding) {
      b.hp -= a.damage * BOSS.guardDamage;
      this.enter(b, 'guard');
      this.hitstop = HITSTOP.guard;
      this.events.push({ type: 'guard', on: 'boss', x, z });
      this.addBossPosture(a.posture * BOSS.guardPosture);
      if (this.boss.state === 'guard' && ++this.guarded >= BOSS.guardedHitsBeforeCounter) this.startChain(['counter']);
    } else {
      b.hp -= a.damage;
      this.hitstop = a.hitstop;
      this.events.push({ type: 'hit', on: 'boss', attack: id, x, z, damage: a.damage });
      if (id === 'deathblow') { this.stats.deathblows++; b.posture = 0; this.enter(b, 'recoil'); }
      else if (b.state !== 'broken') this.addBossPosture(a.posture);
    }
    if (b.hp <= 0) { b.hp = 0; this.enter(b, 'dead'); this.finish(true); }
    else if (this.phase === 1 && b.hp <= BOSS.hp * BOSS.phase2At) {
      this.phase = 2; this.chain = []; b.posture = 0;
      this.enter(b, 'phase'); this.events.push({ type: 'phase' });
    }
  }

  private addBossPosture(amount: number): void {
    const b = this.boss;
    b.posture = Math.min(BOSS.posture, b.posture + amount);
    b.postureWait = BOSS.postureDelay;
    if (b.posture < BOSS.posture || b.state === 'broken') return;
    this.chain = [];
    this.enter(b, 'broken');
    this.hitstop = HITSTOP.broken;
    this.events.push({ type: 'broken', who: 'boss', x: b.x, z: b.z });
  }

  private hitPlayer(id: AttackId, a: Attack): void {
    const p = this.player, b = this.boss;
    if (p.state === 'dodge' && p.t >= PLAYER.dodgeInvulnFrom && p.t <= PLAYER.dodgeInvulnTo) {
      if (!this.evaded) { this.evaded = true; this.events.push({ type: 'evade' }); }
      return; // 무적이 먼저 끝나면 남은 판정에는 맞는다.
    }
    if (this.invuln > 0) return;
    const facing = Math.abs(wrap(Math.atan2(b.x - p.x, b.z - p.z) - p.yaw)) <= PLAYER.guardArc / 2 * RAD;
    const x = (p.x + b.x) / 2, z = (p.z + b.z) / 2;
    const inWindow = p.state === 'parry' && p.t <= this.parryWindow();

    if (!a.perilous && facing && inWindow) {
      const perfect = p.t <= PLAYER.parryPerfect * this.parryScale;
      b.landed = true; p.landed = true; this.lastParry = -Infinity;
      p.postureWait = PLAYER.postureDelay;
      if (!perfect) p.posture = Math.min(PLAYER.posture - 1, p.posture + a.posture * 0.25);
      this.streak = perfect ? this.streak + 1 : 0;
      if (perfect) this.riposte = PLAYER.riposteWindow;
      // 서로 튕겨 나간다. 완벽할수록 보스가 크게 밀린다.
      const push = Math.atan2(b.x - p.x, b.z - p.z), k = perfect ? 1 : 0.5;
      b.vx = Math.sin(push) * BOSS.parryPush * k; b.vz = Math.cos(push) * BOSS.parryPush * k;
      p.vx = -Math.sin(push) * PLAYER.parryPush; p.vz = -Math.cos(push) * PLAYER.parryPush;
      this.stats.parries++; if (perfect) this.stats.perfects++;
      this.hitstop = perfect ? HITSTOP.perfect : HITSTOP.parry;
      this.events.push({ type: 'parry', perfect, streak: this.streak, x, z });
      const last = this.chain.length === 0;
      this.addBossPosture(perfect ? BOSS.perfectPosture : BOSS.parryPosture);
      if (last && perfect && b.state === 'attack') this.enter(b, 'recoil');
      return;
    }
    b.landed = true;
    const away = Math.atan2(p.x - b.x, p.z - b.z);
    if (!a.perilous && facing && (p.state === 'guard' || p.state === 'parry')) {
      p.posture += a.posture; p.postureWait = PLAYER.postureDelay;
      p.vx = Math.sin(away) * 4; p.vz = Math.cos(away) * 4;
      this.hitstop = HITSTOP.guard;
      this.events.push({ type: 'guard', on: 'player', x, z });
      if (p.posture >= PLAYER.posture) {
        p.posture = PLAYER.posture; this.enter(p, 'broken');
        this.events.push({ type: 'broken', who: 'player', x: p.x, z: p.z });
      }
      return;
    }
    this.streak = 0; this.riposte = 0;
    p.hp -= a.damage;
    p.vx = Math.sin(away) * 7; p.vz = Math.cos(away) * 7;
    this.hitstop = a.hitstop; this.stats.hitsTaken++;
    this.invuln = PLAYER.hitstun + PLAYER.invulnAfterHit;
    this.events.push({ type: 'hit', on: 'player', attack: id, x: p.x, z: p.z, damage: a.damage });
    if (p.hp <= 0) { p.hp = 0; this.enter(p, 'dead'); this.finish(false); } else this.enter(p, 'hit');
  }

  private finish(won: boolean): void { this.over = won ? 'won' : 'lost'; this.events.push({ type: 'end', won }); }

  // ---- 이동 ----
  private face(f: Fighter, yaw: number, rate: number, dt: number): void {
    f.yaw = wrap(f.yaw + wrap(yaw - f.yaw) * (1 - Math.exp(-rate * dt / 1000)));
  }

  private slide(f: Fighter, vx: number, vz: number, dt: number, accel: number): void {
    const d = accel * dt / 1000;
    f.vx = approach(f.vx, vx, d); f.vz = approach(f.vz, vz, d);
    this.integrate(f, dt);
  }

  /** 준비 동작 후반부에 전진하되 상대를 밀어내지 않도록 앞에서 멈춘다. */
  private lunge(f: Fighter, a: Attack, dt: number, target: Fighter): void {
    const from = a.startup * 0.45, to = a.startup + a.active * 0.5;
    const gap = Math.hypot(target.x - f.x, target.z - f.z) - f.radius - target.radius;
    const go = f.t >= from && f.t < to && gap > 0.55;
    const speed = go ? a.lunge / ((to - from) / 1000) : 0;
    this.slide(f, Math.sin(f.yaw) * speed, Math.cos(f.yaw) * speed, dt, go ? 200 : 40);
  }

  private integrate(f: Fighter, dt: number): void {
    f.x += f.vx * dt / 1000; f.z += f.vz * dt / 1000;
    const r = Math.hypot(f.x, f.z), max = ARENA_RADIUS - f.radius;
    if (r > max) { f.x *= max / r; f.z *= max / r; }
  }

  private separate(): void {
    const p = this.player, b = this.boss;
    const dx = p.x - b.x, dz = p.z - b.z, d = Math.hypot(dx, dz) || 0.001, min = p.radius + b.radius;
    if (d < min) { p.x = b.x + dx / d * min; p.z = b.z + dz / d * min; }
  }

  private regen(f: Fighter, dt: number, rate: number): void {
    if (f.state === 'broken') return;
    f.postureWait = Math.max(0, f.postureWait - dt);
    if (f.postureWait === 0) f.posture = Math.max(0, f.posture - rate * dt / 1000);
  }
}
