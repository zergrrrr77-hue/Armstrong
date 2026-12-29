// 모든 전투 수치. 시간은 ms, 거리는 m, 각도는 도.
// 출발값은 Knowledge/combat-and-game-feel.md의 제안표이며 플레이테스트로 조정한다.
export type AttackId =
  | 'light1' | 'light2' | 'light3' | 'heavy' | 'riposte' | 'deathblow'
  | 'slash' | 'backslash' | 'thrust' | 'overhead' | 'sweep' | 'leap' | 'counter'
  | 'flurryR' | 'flurryL' | 'delay' | 'wave';

export interface Attack {
  startup: number; active: number; recovery: number;
  damage: number; posture: number;
  /** 공격자 중심에서 칼끝까지. 화면의 칼 길이와 맞춘다 (tests/reach.test.ts) */
  range: number; arc: number;
  /** startup 동안 전진하는 거리 */
  lunge: number;
  hitstop: number;
  /** true면 막기와 패링이 통하지 않는다. 회피해야 한다. */
  perilous?: boolean;
  next?: AttackId;
}

export const ATTACKS: Record<AttackId, Attack> = {
  light1: { startup: 180, active: 100, recovery: 320, damage: 14, posture: 6, range: 1.8, arc: 120, lunge: 1.0, hitstop: 60, next: 'light2' },
  light2: { startup: 170, active: 100, recovery: 320, damage: 14, posture: 6, range: 1.8, arc: 120, lunge: 0.9, hitstop: 60, next: 'light3' },
  light3: { startup: 240, active: 110, recovery: 420, damage: 22, posture: 11, range: 1.85, arc: 90, lunge: 1.1, hitstop: 85, next: 'light1' },
  heavy: { startup: 450, active: 130, recovery: 520, damage: 36, posture: 18, range: 1.9, arc: 100, lunge: 1.6, hitstop: 110 },
  /** 완벽한 패링 직후에만 나가는 번개 같은 반격 */
  riposte: { startup: 110, active: 90, recovery: 300, damage: 30, posture: 9, range: 1.85, arc: 120, lunge: 1.4, hitstop: 105, next: 'light2' },
  deathblow: { startup: 260, active: 120, recovery: 620, damage: 170, posture: 0, range: 2.0, arc: 160, lunge: 2.8, hitstop: 200 },

  slash: { startup: 520, active: 110, recovery: 420, damage: 16, posture: 24, range: 2.0, arc: 130, lunge: 2.2, hitstop: 70 },
  backslash: { startup: 400, active: 110, recovery: 520, damage: 16, posture: 24, range: 2.0, arc: 130, lunge: 1.8, hitstop: 70 },
  thrust: { startup: 640, active: 120, recovery: 680, damage: 24, posture: 32, range: 2.25, arc: 40, lunge: 3.4, hitstop: 90 },
  overhead: { startup: 900, active: 120, recovery: 820, damage: 32, posture: 45, range: 2.1, arc: 70, lunge: 2.2, hitstop: 120 },
  sweep: { startup: 820, active: 170, recovery: 780, damage: 26, posture: 0, range: 1.9, arc: 240, lunge: 1.8, hitstop: 100, perilous: true },
  leap: { startup: 860, active: 130, recovery: 760, damage: 28, posture: 40, range: 2.05, arc: 140, lunge: 6.5, hitstop: 130 },
  counter: { startup: 360, active: 100, recovery: 480, damage: 13, posture: 20, range: 2.0, arc: 130, lunge: 1.6, hitstop: 70 },
  // 2단계 전용
  flurryR: { startup: 300, active: 90, recovery: 460, damage: 11, posture: 15, range: 2.0, arc: 130, lunge: 1.0, hitstop: 55 },
  flurryL: { startup: 270, active: 90, recovery: 460, damage: 11, posture: 15, range: 2.0, arc: 130, lunge: 1.0, hitstop: 55 },
  /** 들어 올린 채 한 박자 멈췄다 내려친다. 성급한 패링을 노린다. */
  delay: { startup: 1250, active: 120, recovery: 820, damage: 32, posture: 42, range: 2.05, arc: 70, lunge: 2.6, hitstop: 120 },
  /** 불의 검기. 칼 자체의 판정은 없고 투사체가 날아간다. */
  wave: { startup: 760, active: 100, recovery: 620, damage: 22, posture: 26, range: 0, arc: 0, lunge: 0, hitstop: 80 },
};
export const WAVE = { speed: 13, halfWidth: 1.5, depth: 0.55, life: 1700, spawn: 1.4 };

export const PLAYER = {
  hp: 100, posture: 100, radius: 0.35,
  run: 5.4, guardWalk: 2.0, accel: 48, turn: 16,
  parryPerfect: 100, parryWindow: 200, parryRecovery: 150, parrySpam: 400, guardArc: 150,
  dodge: 550, dodgeInvulnFrom: 30, dodgeInvulnTo: 330, dodgeCancel: 400, dodgeDistance: 4.0,
  hitstun: 420, guardBreak: 1300, invulnAfterHit: 350,
  riposteWindow: 700, parryPush: 1.6,
  bufferAttack: 150, bufferDefense: 120,
  postureRegen: 26, postureDelay: 900,
  healTime: 850, healAt: 560, healAmount: 50,
};

export const BOSS = {
  hp: 1300, posture: 100, radius: 0.45,
  walk: 2.0, chase: 4.6, turn: 9, trackUntil: 130,
  broken: 2500, recoil: 650, phaseChange: 1700, phase2At: 0.5,
  postureRegen: 7, postureDelay: 1600,
  parryPosture: 9, perfectPosture: 17,
  parryPush: 3.2,
  guardDamage: 0.2, guardPosture: 0.6, guardedHitsBeforeCounter: 2,
};

export const HITSTOP = { guard: 45, parry: 90, perfect: 140, broken: 220 };
export const ARENA_RADIUS = 14;

export type Chain = { moves: AttackId[]; min: number; max: number; weight: number };
export const CHAINS: Record<1 | 2, Chain[]> = {
  1: [
    { moves: ['slash', 'backslash'], min: 0, max: 4.5, weight: 4 },
    { moves: ['slash'], min: 0, max: 4.5, weight: 2 },
    { moves: ['overhead'], min: 0, max: 4.2, weight: 2 },
    { moves: ['thrust'], min: 2.4, max: 6, weight: 3 },
    { moves: ['sweep'], min: 0, max: 3.4, weight: 1.5 },
    { moves: ['leap'], min: 6, max: 11, weight: 3 },
  ],
  2: [
    { moves: ['slash', 'backslash', 'overhead'], min: 0, max: 4.5, weight: 4 },
    { moves: ['backslash', 'slash', 'thrust'], min: 0, max: 4.5, weight: 3 },
    { moves: ['slash', 'sweep'], min: 0, max: 4, weight: 3 },
    { moves: ['thrust', 'backslash'], min: 2.4, max: 6, weight: 3 },
    { moves: ['leap', 'backslash'], min: 5, max: 11, weight: 4 },
    { moves: ['flurryR', 'flurryL', 'flurryR', 'delay'], min: 0, max: 4.2, weight: 4 },
    { moves: ['delay'], min: 0, max: 4.5, weight: 2 },
    { moves: ['wave', 'wave', 'leap'], min: 5, max: 28, weight: 4 },
    { moves: ['wave', 'thrust'], min: 3.6, max: 9, weight: 2 },
  ],
};
/** 연속기가 끝난 뒤 다음 공격까지 거리를 재는 시간 [최소, 최대] */
export const REST: Record<1 | 2, [number, number]> = { 1: [650, 1400], 2: [350, 900] };

export type Difficulty = 'story' | 'normal' | 'master';
/** damage: 받는 피해 배율, parry: 패링 판정 배율, rest: 보스가 쉬는 시간 배율 */
export const DIFFICULTY: Record<Difficulty, { damage: number; parry: number; heals: number; rest: number }> = {
  story: { damage: 0.45, parry: 1.6, heals: 6, rest: 1.5 },
  normal: { damage: 0.75, parry: 1.15, heals: 4, rest: 1 },
  master: { damage: 1.15, parry: 1, heals: 3, rest: 0.75 },
};
