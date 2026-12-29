// 자세 데이터. 모든 위치는 키 1.8m 몸 기준 [오른쪽, 위, 앞] m, 각도는 라디안이다.
import type { AttackId } from '../sim/tuning.ts';
import { ATTACKS } from '../sim/tuning.ts';

/**
 * 채널
 * g: 오른손 위치, b: 칼끝 방향, e: 날이 향하는 방향(0이면 팔뚝을 따른다)
 * h: 골반 이동(y가 음수면 웅크림), hyaw/hpit/hrol: 골반 회전, yaw/lean/side: 가슴 회전(+오른쪽, +앞, +오른쪽)
 * nyaw/npit/nrol: 고개, look: 상대를 바라보는 정도, two: 왼손이 칼자루를 잡는 정도, l: 빈 왼손(왼어깨 기준 [바깥, 위, 앞])
 * er/el: 팔꿈치를 드는 정도, fl/fr: 발 자리 [오른쪽, 앞], hl/hr: 뒤꿈치를 드는 각도
 */
export const CHANNELS = ['gx', 'gy', 'gz', 'bx', 'by', 'bz', 'ex', 'ey', 'ez', 'hx', 'hy', 'hz', 'hyaw', 'hpit', 'hrol', 'yaw', 'lean', 'side', 'nyaw', 'npit', 'nrol', 'look', 'two', 'lx', 'ly', 'lz', 'er', 'el', 'flx', 'flz', 'frx', 'frz', 'hl', 'hr'] as const;
export type Channel = typeof CHANNELS[number];
export type Pose = Float32Array;
export const N = CHANNELS.length;
export const I = Object.fromEntries(CHANNELS.map((c, i) => [c, i])) as Record<Channel, number>;

type V3 = [number, number, number];
interface Spec {
  g?: V3; b?: V3; e?: V3; h?: V3; hip?: V3; chest?: V3; neck?: V3; l?: V3; fl?: [number, number]; fr?: [number, number];
  look?: number; two?: number; er?: number; el?: number; hl?: number; hr?: number;
}
const GROUPS: Record<string, Channel[]> = {
  g: ['gx', 'gy', 'gz'], b: ['bx', 'by', 'bz'], e: ['ex', 'ey', 'ez'], h: ['hx', 'hy', 'hz'], hip: ['hyaw', 'hpit', 'hrol'], chest: ['yaw', 'lean', 'side'],
  neck: ['nyaw', 'npit', 'nrol'], l: ['lx', 'ly', 'lz'], fl: ['flx', 'flz'], fr: ['frx', 'frz'],
};
export function pose(from: Pose | null, s: Spec): Pose {
  const p = from ? from.slice() : new Float32Array(N);
  for (const [k, v] of Object.entries(s)) {
    if (Array.isArray(v)) GROUPS[k].forEach((c, i) => { p[I[c]] = v[i]; }); else p[I[k as Channel]] = v as number;
  }
  return p;
}
export function mix(out: Pose, a: Pose, b: Pose, k: number): Pose { for (let i = 0; i < N; i++) out[i] = a[i] + (b[i] - a[i]) * k; return out; }

// ---- 기본 자세 ----
export const READY = pose(null, {
  g: [0.12, 1.04, 0.34], b: [-0.12, 0.62, 0.78], h: [0, -0.07, 0], hip: [0.34, 0.04, 0], chest: [0.30, 0.10, 0.02], look: 1, two: 1, l: [0.16, -0.42, 0.16],
  er: 0.12, el: 0.10, fl: [-0.13, 0.21], fr: [0.15, -0.23], hr: 0.18,
});
/** 보스: 칼을 늘어뜨리고 천천히 다가온다 */
export const LOOM = pose(null, {
  g: [0.40, 0.90, 0.10], b: [0.20, -0.60, 0.78], h: [0, -0.045, 0], hip: [0.16, 0.02, 0], chest: [0.16, 0.10, 0.05], neck: [0, 0.06, 0], look: 1, two: 0, l: [0.20, -0.45, 0.08],
  er: 0.30, el: 0.30, fl: [-0.17, 0.16], fr: [0.18, -0.16], hr: 0.08,
});
export const RUN = pose(READY, { g: [0.36, 0.92, 0.02], b: [0.30, -0.22, -0.92], h: [0, -0.045, 0.02], hip: [0, 0.10, 0], chest: [0.05, 0.26, 0], two: 0, l: [0.13, -0.36, 0.14], er: 0.25, fl: [-0.09, 0], fr: [0.09, 0], hr: 0 });
export const BOSSRUN = pose(LOOM, { g: [0.44, 0.98, -0.08], b: [0.36, -0.36, -0.85], h: [0, -0.09, 0.02], hip: [0, 0.10, 0], chest: [0.10, 0.28, 0], l: [0.18, -0.36, 0.14], fl: [-0.12, 0], fr: [0.12, 0], hr: 0 });
export const GUARD = pose(READY, { g: [0.20, 1.18, 0.38], b: [-0.93, 0.34, 0.12], e: [0.05, 0.25, 1], h: [0, -0.12, -0.03], hip: [0.22, 0.05, 0], chest: [0.16, 0.06, 0.04], er: 0.45, el: 0.30, fl: [-0.15, 0.24], fr: [0.18, -0.25], hr: 0.25 });
export const BOSSGUARD = pose(LOOM, { g: [0.26, 1.24, 0.36], b: [-0.80, -0.52, 0.18], e: [0.05, 0.2, 1], h: [0, -0.10, -0.03], hip: [0.25, 0.03, 0], chest: [0.30, 0.02, 0.05], two: 1, er: 0.7, el: 0.1, fl: [-0.17, 0.24], fr: [0.19, -0.24] });
export const PARRY = pose(READY, { g: [0.06, 1.26, 0.44], b: [-0.66, 0.72, 0.16], e: [0.5, 0.2, 0.85], h: [0, -0.10, 0.05], hip: [-0.05, 0.05, 0], chest: [-0.22, 0.12, -0.05], er: 0.4, el: 0.3, fl: [-0.14, 0.27], fr: [0.17, -0.24], hr: 0.3 });
export const PARRY_LEFT = pose(PARRY, { g: [-0.12, 1.24, 0.42], b: [0.62, 0.74, 0.18], e: [-0.6, 0.2, 0.8], hip: [0.25, 0.05, 0], chest: [0.35, 0.12, 0.06], er: 0.6 });
/** 쳐낸 직후 칼을 밀어낸 순간 */
export const DEFLECT = pose(PARRY, { g: [0.28, 1.34, 0.46], b: [0.52, 0.76, 0.40], e: [0.9, -0.2, 0.3], h: [0.02, -0.14, 0.10], hip: [0.30, 0.10, 0], chest: [0.48, 0.20, 0.08], neck: [-0.1, 0.05, 0], hr: 0.55 });
export const DEFLECT_LEFT = pose(PARRY_LEFT, { g: [-0.26, 1.32, 0.42], b: [-0.56, 0.74, 0.38], e: [-0.9, -0.2, 0.3], h: [-0.02, -0.14, 0.10], hip: [-0.20, 0.10, 0], chest: [-0.46, 0.20, -0.08], neck: [0.1, 0.05, 0], hr: 0.55 });
/** 칼이 튕겨 올라가 몸이 열린 순간 */
export const REPELLED = pose(LOOM, { g: [0.46, 1.62, -0.06], b: [0.52, 0.62, -0.58], e: [0.3, 0.6, 0.6], h: [0.03, -0.06, -0.14], hip: [0.35, -0.10, 0.05], chest: [0.62, -0.34, 0.16], neck: [-0.25, -0.20, -0.1], two: 0, l: [0.40, -0.10, 0.05], er: 0.7, el: 0.7, fl: [-0.18, 0.16], fr: [0.20, -0.34], hl: 0.35 });
export const HIT = pose(READY, { g: [0.40, 0.98, 0.14], b: [0.72, 0.10, 0.50], h: [0, -0.10, -0.12], hip: [-0.25, -0.12, 0.05], chest: [-0.50, -0.30, 0.18], neck: [0.25, 0.30, 0.2], look: 0.2, two: 0, l: [0.34, -0.20, 0.18], er: 0.5, el: 0.7, fl: [-0.16, 0.14], fr: [0.19, -0.32], hl: 0.3 });
export const BOSSHIT = pose(LOOM, { g: [0.46, 1.04, 0.06], b: [0.70, -0.10, 0.45], h: [0, -0.10, -0.12], hip: [-0.2, -0.08, 0.05], chest: [-0.42, -0.24, 0.16], neck: [0.2, 0.25, 0.15], look: 0.3, l: [0.38, -0.22, 0.10], er: 0.4, el: 0.6, fr: [0.20, -0.32] });
/** 한쪽 무릎을 꿇고 칼에 기댄다 */
export const BROKEN = pose(READY, { g: [0.13, 0.90, 0.44], b: [0.06, -0.98, 0.12], e: [0, 0.1, 1], h: [0, -0.46, -0.06], hip: [0.15, 0.20, 0], chest: [0.12, 0.48, 0.03], neck: [0, 0.30, 0.05], look: 0.15, two: 1, er: 0.4, el: 0.4, fl: [-0.15, 0.32], fr: [0.14, -0.36], hr: 1.05 });
export const HEAL = pose(READY, { g: [0.38, 0.86, 0.10], b: [0.35, -0.62, 0.62], h: [0, -0.07, 0], hip: [0.2, 0, 0], chest: [0.16, -0.05, 0], neck: [0, -0.28, 0], look: 0.35, two: 0, l: [-0.13, 0.13, 0.20], er: 0.2, el: 0.35 });
export const ROAR = pose(LOOM, { g: [0.62, 1.12, -0.12], b: [0.76, 0.34, -0.50], h: [0, -0.16, 0], hip: [0, -0.10, 0], chest: [0, -0.40, 0], neck: [0, -0.42, 0], look: 0.1, two: 0, l: [0.52, -0.20, -0.08], er: 0.5, el: 0.5, fl: [-0.24, 0.10], fr: [0.24, -0.12] });
export const GATHER = pose(LOOM, { g: [0.26, 0.86, 0.30], b: [0.10, -0.90, 0.35], h: [0, -0.34, 0], hip: [0, 0.22, 0], chest: [0, 0.72, 0], neck: [0, 0.35, 0], look: 0, two: 0, l: [-0.02, -0.30, 0.24], er: 0.5, el: 0.6, fl: [-0.18, 0.18], fr: [0.18, -0.24], hr: 0.5 });
export const KNEEL = pose(READY, { g: [0.20, 0.66, 0.40], b: [0.30, -0.62, 0.70], h: [0, -0.50, -0.02], hip: [0.05, 0.04, 0], chest: [0.05, 0.30, 0.10], neck: [0.1, 0.55, 0.15], look: 0, two: 0, l: [0.08, -0.48, 0.10], er: 0.15, el: 0.15, fl: [-0.12, -0.36], fr: [0.13, -0.38], hl: 1.25, hr: 1.25 });
export const PRONE = pose(KNEEL, { g: [0.42, 0.10, 0.92], b: [0.75, 0.0, 0.65], h: [0.04, -0.815, 0.22], hip: [0.10, 1.42, 0.10], chest: [0.24, 1.50, 0.10], neck: [0.75, 0.10, 0.2], l: [0.22, -0.02, 0.36], er: 0.9, el: 0.9, fl: [-0.14, -0.62], fr: [0.16, -0.60], hl: 1.35, hr: 1.35 });
/** 보스의 마지막: 칼을 세워 짚은 채 무너져 앉는다 */
export const BOSSKNEEL = pose(LOOM, { g: [0.06, 0.98, 0.42], b: [0.0, -0.99, 0.10], e: [0, 0.1, 1], h: [0, -0.50, -0.04], hip: [0.05, 0.10, 0], chest: [0.06, 0.40, 0.02], neck: [0, 0.25, 0], look: 0, two: 1, er: 0.35, el: 0.35, fl: [-0.16, -0.36], fr: [0.17, -0.38], hl: 1.25, hr: 1.25 });
export const BOSSDEAD = pose(BOSSKNEEL, { g: [0.08, 0.80, 0.46], b: [0.06, -0.94, 0.30], h: [0, -0.555, -0.10], hip: [0.05, 0.20, 0.03], chest: [0.12, 0.78, 0.10], neck: [0.12, 0.70, 0.18], er: 0.1, el: 0.1 });

// ---- 공격 ----
/** at: 0~1 준비, 1~2 판정, 2~3 후딜. hold면 그 자세에서 속도가 0이 된다. */
interface Mark { at: number; pose: Pose; hold?: boolean }
export interface Clip { t: Float32Array; poses: Pose[]; hold: boolean[] }
const R = READY, L = LOOM;
const cut = (whip: number, wind: Pose, side: Pose, front: Pose, end: Pose, over: Pose, rest: Pose, peak = 0.55): Mark[] => [
  { at: peak, pose: wind }, { at: 1 - whip, pose: mix(new Float32Array(N), wind, over, -0.05), hold: true }, { at: 1 - whip * 0.30, pose: side }, { at: 1.30, pose: front }, { at: 1.95, pose: end }, { at: 2.28, pose: over, hold: true }, { at: 3, pose: rest, hold: true },
];

// 주인공: 오른쪽 위에서 왼쪽 아래로 베고, 되돌려 베고, 머리 위에서 내려친다. 뒷발이 앞으로 나간다.
const L1W = pose(R, { g: [0.34, 1.36, 0.02], b: [0.42, 0.62, -0.62], e: [0.7, 0.4, 0.4], h: [0.03, -0.10, -0.06], hip: [0.62, 0.02, 0], chest: [0.86, 0.02, 0.10], er: 0.6, el: 0.35, fl: [-0.13, 0.24], fr: [0.17, -0.24], hr: 0.1 });
const L1S = pose(L1W, { g: [0.36, 1.26, 0.38], b: [0.90, 0.30, 0.36], e: [-0.2, -0.3, 1], h: [0.01, -0.12, 0.05], hip: [0.05, 0.08, 0], chest: [0.28, 0.16, 0.04] });
const L1F = pose(L1S, { g: [0.05, 1.12, 0.56], b: [0.02, -0.02, 1], e: [-1, -0.35, 0], h: [0, -0.15, 0.08], hip: [-0.25, 0.10, 0], chest: [-0.20, 0.22, -0.04], fl: [-0.13, -0.24], fr: [0.13, 0.28], hl: 0.55, hr: 0 });
const L1E = pose(L1F, { g: [-0.34, 0.90, 0.30], b: [-0.84, -0.34, 0.28], e: [-0.4, -0.5, -0.8], hip: [-0.45, 0.10, 0], chest: [-0.72, 0.24, -0.10], hl: 0.75 });
const L1O = pose(L1E, { g: [-0.38, 0.86, 0.14], b: [-0.72, -0.40, -0.40], chest: [-0.84, 0.22, -0.10], hip: [-0.5, 0.08, 0] });
const L2W = pose(L1E, { g: [-0.32, 1.10, 0.12], b: [-0.70, 0.36, -0.55], e: [-0.7, 0.2, 0.5], h: [-0.03, -0.12, -0.02], hip: [-0.45, 0.04, 0], chest: [-0.92, 0.06, -0.08], er: 0.7, el: 0.5, fl: [-0.13, -0.22], fr: [0.13, 0.24], hl: 0.3 });
const L2S = pose(L2W, { g: [-0.24, 1.16, 0.42], b: [-0.86, 0.14, 0.42], e: [0.2, -0.1, 1], hip: [-0.05, 0.08, 0], chest: [-0.36, 0.16, 0] });
const L2F = pose(L2S, { g: [0.06, 1.16, 0.56], b: [0.05, 0.03, 1], e: [1, 0.1, 0], h: [0, -0.14, 0.08], hip: [0.30, 0.10, 0], chest: [0.16, 0.20, 0.03], fl: [-0.13, 0.28], fr: [0.15, -0.24], hl: 0, hr: 0.55 });
const L2E = pose(L2F, { g: [0.42, 1.20, 0.30], b: [0.88, 0.26, 0.10], e: [0.2, 0.2, -1], hip: [0.55, 0.08, 0], chest: [0.74, 0.16, 0.08], hr: 0.75, er: 0.5 });
const L2O = pose(L2E, { g: [0.42, 1.24, 0.12], b: [0.72, 0.36, -0.50], chest: [0.90, 0.10, 0.10] });
const OW = pose(R, { g: [0.10, 1.66, 0.02], b: [0.10, 0.42, -0.90], e: [0, 1, 0.3], h: [0, -0.02, -0.06], hip: [0.30, -0.10, 0], chest: [0.22, -0.22, 0.02], neck: [0, 0.12, 0], er: 0.75, el: 0.75, fl: [-0.12, 0.22], fr: [0.14, -0.22], hr: 0.5, hl: 0.12 });
const OS = pose(OW, { g: [0.08, 1.66, 0.36], b: [0.03, 0.88, 0.30], e: [0, 0.2, 1], h: [0, -0.06, 0.06], hip: [0.05, 0.06, 0], chest: [0.05, 0.10, 0] });
const OF = pose(OS, { g: [0.05, 1.24, 0.60], b: [0, 0.10, 0.99], e: [0, -1, 0], h: [0, -0.16, 0.10], hip: [-0.2, 0.16, 0], chest: [-0.10, 0.36, -0.03], er: 0.2, el: 0.2, fl: [-0.13, -0.26], fr: [0.13, 0.30], hl: 0.7, hr: 0 });
const OE = pose(OF, { g: [0.00, 0.78, 0.46], b: [-0.06, -0.52, 0.84], e: [0, -0.9, -0.4], h: [0, -0.24, 0.10], hip: [-0.25, 0.22, 0], chest: [-0.20, 0.54, -0.05], neck: [0, -0.12, 0], hl: 0.95 });
const OO = pose(OE, { g: [-0.02, 0.76, 0.42], b: [-0.08, -0.58, 0.80], h: [0, -0.26, 0.09], chest: [-0.2, 0.58, -0.05] });
const HW = pose(OW, { g: [0.22, 1.60, -0.10], b: [0.34, 0.10, -0.94], h: [0.03, -0.12, -0.12], hip: [0.62, -0.06, 0], chest: [0.82, -0.12, 0.12], hr: 0.1 });
const TW = pose(R, { g: [0.30, 1.14, -0.12], b: [-0.12, 0.02, 0.99], e: [0, 1, 0], h: [0.02, -0.18, -0.12], hip: [0.62, 0.06, 0], chest: [0.92, 0.08, 0.06], er: 0.7, el: 0.3, fl: [-0.12, 0.26], fr: [0.16, -0.28], hr: 0.1 });
const TF = pose(TW, { g: [0.05, 1.18, 0.66], b: [0, 0.02, 1], e: [0, 1, 0], h: [0, -0.24, 0.16], hip: [-0.15, 0.18, 0], chest: [-0.35, 0.34, -0.04], er: 0.2, fl: [-0.12, -0.34], fr: [0.12, 0.36], hl: 0.9, hr: 0 });
const TE = pose(TF, { g: [0.03, 1.18, 0.70], b: [0, 0.06, 1], h: [0, -0.26, 0.18], chest: [-0.42, 0.38, -0.04] });
// 보스: 무게를 싣는 큰 동작. 예비 동작이 길고 멈춤이 분명하다.
const BSW = pose(L, { g: [0.42, 1.30, -0.10], b: [0.55, 0.52, -0.66], e: [0.7, 0.4, 0.3], h: [0.05, -0.12, -0.10], hip: [0.72, 0, 0.04], chest: [1.05, 0.02, 0.14], two: 1, er: 0.65, el: 0.3, fl: [-0.18, 0.24], fr: [0.20, -0.26], hr: 0 });
const BSS = pose(BSW, { g: [0.42, 1.20, 0.26], b: [0.94, 0.16, 0.24], e: [-0.2, -0.2, 1], h: [0.02, -0.14, 0.02], hip: [0.15, 0.08, 0], chest: [0.42, 0.16, 0.06] });
const BSF = pose(BSS, { g: [0.08, 1.06, 0.46], b: [0.02, -0.03, 1], e: [-1, -0.2, 0], h: [0, -0.18, 0.08], hip: [-0.25, 0.10, 0], chest: [-0.18, 0.24, -0.04], fl: [-0.17, -0.28], fr: [0.17, 0.30], hl: 0.6 });
const BSE = pose(BSF, { g: [-0.32, 0.94, 0.26], b: [-0.92, -0.22, 0.12], e: [-0.2, -0.3, -1], hip: [-0.5, 0.10, 0], chest: [-0.80, 0.26, -0.10], hl: 0.8 });
const BSO = pose(BSE, { g: [-0.36, 0.92, 0.10], b: [-0.74, -0.22, -0.62], chest: [-0.98, 0.24, -0.12] });
const BBW = pose(BSE, { g: [-0.34, 1.16, 0.06], b: [-0.72, 0.30, -0.62], e: [-0.7, 0.2, 0.4], h: [-0.04, -0.14, -0.05], hip: [-0.5, 0.02, 0], chest: [-1.05, 0.06, -0.12], er: 0.7, el: 0.5, fl: [-0.18, -0.26], fr: [0.18, 0.26], hl: 0.2 });
const BBS = pose(BBW, { g: [-0.30, 1.14, 0.34], b: [-0.92, 0.10, 0.34], e: [0.2, -0.1, 1], hip: [-0.05, 0.08, 0], chest: [-0.45, 0.16, 0] });
const BBF = pose(BBS, { g: [0.06, 1.10, 0.46], b: [0.04, 0.0, 1], e: [1, 0.1, 0], h: [0, -0.17, 0.08], hip: [0.28, 0.10, 0], chest: [0.16, 0.22, 0.03], fl: [-0.18, 0.30], fr: [0.19, -0.28], hl: 0, hr: 0.6 });
const BBE = pose(BBF, { g: [0.44, 1.16, 0.22], b: [0.93, 0.22, -0.06], e: [0.1, 0.2, -1], hip: [0.6, 0.08, 0], chest: [0.86, 0.16, 0.10], hr: 0.8, er: 0.5 });
const BBO = pose(BBE, { g: [0.44, 1.20, 0.06], b: [0.70, 0.30, -0.64], chest: [1.0, 0.10, 0.12] });
const BOW = pose(L, { g: [0.12, 1.70, -0.02], b: [0.12, 0.30, -0.94], e: [0, 1, 0.3], h: [0, -0.02, -0.10], hip: [0.32, -0.12, 0], chest: [0.24, -0.28, 0.03], neck: [0, 0.18, 0], two: 1, er: 0.8, el: 0.8, fl: [-0.17, 0.26], fr: [0.19, -0.26], hl: 0.25, hr: 0 });
const BOS = pose(BOW, { g: [0.08, 1.66, 0.32], b: [0.03, 0.92, 0.20], e: [0, 0.2, 1], h: [0, -0.08, 0.06], hip: [0.05, 0.08, 0], chest: [0.05, 0.12, 0], hl: 0, hr: 0.4 });
const BOF = pose(BOS, { g: [0.05, 1.16, 0.50], b: [0, -0.02, 1], e: [0, -1, 0], h: [0, -0.22, 0.10], hip: [-0.2, 0.18, 0], chest: [-0.10, 0.42, -0.03], neck: [0, -0.1, 0], er: 0.2, el: 0.2, fl: [-0.17, -0.30], fr: [0.17, 0.32], hl: 0.8, hr: 0 });
const BOE = pose(BOF, { g: [0.00, 0.74, 0.42], b: [-0.04, -0.46, 0.88], e: [0, -0.9, -0.4], h: [0, -0.34, 0.08], hip: [-0.25, 0.26, 0], chest: [-0.18, 0.64, -0.05], neck: [0, -0.2, 0], hl: 1.0 });
const BOO = pose(BOE, { g: [0.00, 0.78, 0.40], h: [0, -0.31, 0.07], chest: [-0.18, 0.60, -0.05] });
const BTW = pose(L, { g: [0.36, 1.18, -0.26], b: [-0.12, -0.02, 0.99], e: [0, 1, 0], h: [0.04, -0.22, -0.18], hip: [0.75, 0.06, 0], chest: [1.10, 0.10, 0.08], two: 0.0, l: [0.05, -0.10, 0.52], er: 0.8, el: 0.5, fl: [-0.16, 0.30], fr: [0.20, -0.32], hr: 0 });
const BTF = pose(BTW, { g: [0.08, 1.16, 0.56], b: [0, 0, 1], h: [0, -0.28, 0.16], hip: [-0.2, 0.18, 0], chest: [-0.40, 0.34, -0.04], l: [0.36, -0.22, -0.20], er: 0.3, fl: [-0.16, -0.40], fr: [0.15, 0.40], hl: 0.95 });
const BTE = pose(BTF, { g: [0.05, 1.16, 0.60], b: [0, 0.03, 1], h: [0, -0.30, 0.18], chest: [-0.48, 0.38, -0.04] });
const SWW = pose(L, { g: [0.46, 0.80, -0.20], b: [0.74, -0.18, -0.64], e: [0.7, 0, 0.6], h: [0.05, -0.36, -0.08], hip: [0.8, 0.14, 0], chest: [1.25, 0.34, 0.12], neck: [0, -0.2, 0], two: 1, er: 0.45, el: 0.1, fl: [-0.20, 0.26], fr: [0.24, -0.28], hr: 0.2 });
const SWS = pose(SWW, { g: [0.44, 0.66, 0.22], b: [0.98, -0.12, 0.14], e: [-0.2, 0, 1], hip: [0.25, 0.16, 0], chest: [0.55, 0.42, 0.05] });
const SWF = pose(SWS, { g: [0.06, 0.60, 0.44], b: [0, -0.16, 0.99], e: [-1, 0, 0], h: [0, -0.40, 0.04], hip: [-0.2, 0.18, 0], chest: [-0.15, 0.50, -0.03], hr: 0.6 });
const SWE = pose(SWF, { g: [-0.36, 0.64, 0.16], b: [-0.96, -0.12, -0.10], e: [-0.1, 0, -1], hip: [-0.65, 0.14, 0], chest: [-1.10, 0.42, -0.08], hr: 1.0 });
const SWO = pose(SWE, { g: [-0.34, 0.72, -0.02], b: [-0.58, -0.02, -0.80], h: [0, -0.34, 0], chest: [-1.30, 0.36, -0.08] });
const LPW = pose(BOW, { g: [0.10, 1.74, -0.10], b: [0.06, 0.05, -1], h: [0, 0.0, 0], hip: [0.1, -0.05, 0], chest: [0.1, -0.30, 0], fl: [-0.16, 0.12], fr: [0.17, -0.30], hl: 0.9, hr: 1.0 });
const LPC = pose(L, { g: [0.34, 0.80, -0.06], b: [0.40, -0.40, -0.80], h: [0, -0.40, -0.06], hip: [0.2, 0.24, 0], chest: [0.3, 0.52, 0], neck: [0, -0.35, 0], two: 1, fl: [-0.19, 0.20], fr: [0.20, -0.22], hr: 0.4 });
const LPE = pose(BOE, { g: [0.00, 0.66, 0.44], b: [-0.02, -0.38, 0.92], h: [0, -0.42, 0.06], chest: [-0.12, 0.70, 0] });
// 격노 연타: 한 손으로 빠르게, 몸통 회전이 작고 칼이 어깨 높이를 지난다.
const FRW = pose(BSW, { g: [0.44, 1.30, 0.02], b: [0.80, 0.36, -0.40], hip: [0.45, 0.06, 0], chest: [0.72, 0.12, 0.10], h: [0.03, -0.16, 0], two: 0, l: [0.26, -0.24, 0.16] });
const FRF = pose(BSF, { g: [0.10, 1.18, 0.44], b: [0.02, -0.06, 1], two: 0, l: [0.34, -0.30, -0.12], chest: [-0.12, 0.28, -0.04], h: [0, -0.20, 0.10] });
const FRS = pose(BSS, { g: [0.42, 1.26, 0.28], two: 0, l: [0.30, -0.26, 0.0], h: [0.02, -0.18, 0.06] });
const FRE = pose(BSE, { g: [-0.26, 1.06, 0.30], b: [-0.90, -0.10, 0.25], two: 0, l: [0.36, -0.30, -0.18], chest: [-0.62, 0.28, -0.10], h: [0, -0.20, 0.10], er: 0.55 });
const FLW = pose(BBW, { g: [-0.28, 1.28, 0.14], b: [-0.78, 0.44, -0.30], chest: [-0.78, 0.14, -0.10], two: 0, l: [0.34, -0.26, -0.10], h: [-0.03, -0.17, 0.02], er: 0.85 });
const FLS = pose(BBS, { g: [-0.24, 1.24, 0.36], two: 0, l: [0.32, -0.28, -0.05], er: 0.7, h: [0, -0.18, 0.06] });
const FLF = pose(BBF, { g: [0.08, 1.16, 0.46], b: [0.03, -0.04, 1], two: 0, l: [0.28, -0.28, 0.08], h: [0, -0.20, 0.10] });
const FLE = pose(BBE, { g: [0.44, 1.12, 0.26], b: [0.92, -0.04, 0.12], two: 0, l: [0.24, -0.24, 0.16], chest: [0.66, 0.24, 0.10], h: [0, -0.20, 0.10] });
// 지연 강타: 칼을 곧게 세워 하늘로 치켜든 채 멈춘다.
const DW1 = pose(L, { g: [0.24, 1.10, 0.20], b: [0.10, 0.80, 0.10], h: [0, -0.16, -0.04], chest: [0.35, 0.14, 0.05], two: 1, er: 0.5, el: 0.3 });
const DW2 = pose(BOW, { g: [0.13, 1.76, 0.12], b: [0.06, 0.985, -0.14], e: [0, 0.1, 1], h: [0, 0.015, -0.08], hip: [0.30, -0.10, 0], chest: [0.26, -0.22, 0.03], neck: [0, 0.20, 0], hl: 0.0, hr: 0.45 });
const DW3 = pose(DW2, { g: [0.13, 1.80, 0.04], b: [0.06, 0.93, -0.34], h: [0, 0.025, -0.10], chest: [0.28, -0.28, 0.03], hr: 0.6 });
// 검기: 땅을 긁으며 크게 휘둘러 불을 던진다.
const WW = pose(L, { g: [0.40, 0.92, -0.26], b: [0.40, -0.44, -0.80], e: [0.5, -0.6, 0.6], h: [0.05, -0.30, -0.14], hip: [0.85, 0.10, 0], chest: [1.30, 0.26, 0.16], neck: [0, -0.1, 0], two: 1, er: 0.35, el: 0.1, fl: [-0.20, 0.30], fr: [0.22, -0.30] });
const WS = pose(WW, { g: [0.44, 0.70, 0.18], b: [0.84, -0.44, 0.30], e: [-0.2, 0.3, 1], hip: [0.2, 0.14, 0], chest: [0.55, 0.36, 0.05], h: [0.02, -0.32, 0.02] });
const WF = pose(WS, { g: [0.10, 0.86, 0.50], b: [-0.02, 0.02, 1], e: [-0.9, 0.5, 0], h: [0, -0.24, 0.10], hip: [-0.3, 0.08, 0], chest: [-0.25, 0.20, -0.06], fl: [-0.18, -0.24], fr: [0.18, 0.30], hl: 0.6 });
const WE = pose(WF, { g: [-0.30, 1.36, 0.26], b: [-0.72, 0.62, 0.20], e: [-0.4, 0.6, -0.7], h: [0, -0.10, 0.08], hip: [-0.6, 0, 0], chest: [-0.95, -0.04, -0.14], er: 0.7, el: 0.4, hl: 0.9 });
const WO = pose(WE, { g: [-0.32, 1.42, 0.12], b: [-0.62, 0.66, -0.36], chest: [-1.08, -0.08, -0.14] });

const overhead = (whip: number, w: Pose, s: Pose, f: Pose, e: Pose, o: Pose, rest: Pose, peak = 0.5): Mark[] => cut(whip, w, s, f, e, o, rest, peak);
const MARKS: Record<AttackId, Mark[]> = {
  light1: cut(0.42, L1W, L1S, L1F, L1E, L1O, R, 0.36), light2: cut(0.42, L2W, L2S, L2F, L2E, L2O, R, 0.34), light3: overhead(0.38, OW, OS, OF, OE, OO, R, 0.42),
  heavy: [{ at: 0.30, pose: mix(new Float32Array(N), R, HW, 0.55) }, ...overhead(0.24, HW, OS, OF, OE, OO, R, 0.55)],
  riposte: cut(0.52, L1W, L1S, L1F, L1E, L1O, R, 0.28),
  deathblow: [{ at: 0.42, pose: TW }, { at: 0.60, pose: TW, hold: true }, { at: 1.15, pose: TF }, { at: 2.02, pose: TE, hold: true }, { at: 2.45, pose: TE }, { at: 2.62, pose: pose(TF, { g: [0.10, 1.10, 0.30], h: [0, -0.16, 0.0], chest: [0.1, 0.16, 0] }) }, { at: 3, pose: R, hold: true }],
  slash: cut(0.24, BSW, BSS, BSF, BSE, BSO, L), backslash: cut(0.28, BBW, BBS, BBF, BBE, BBO, L, 0.50), counter: cut(0.30, BBW, BBS, BBF, BBE, BBO, L, 0.42),
  thrust: [{ at: 0.45, pose: BTW }, { at: 0.80, pose: pose(BTW, { g: [0.38, 1.18, -0.32], chest: [1.18, 0.08, 0.08], h: [0.04, -0.25, -0.22] }), hold: true }, { at: 1.12, pose: BTF }, { at: 1.9, pose: BTE, hold: true }, { at: 2.25, pose: BTE }, { at: 3, pose: L, hold: true }],
  overhead: overhead(0.17, BOW, BOS, BOF, BOE, BOO, L), sweep: cut(0.20, SWW, SWS, SWF, SWE, SWO, L, 0.5),
  leap: [{ at: 0.22, pose: LPC }, { at: 0.36, pose: LPC }, { at: 0.60, pose: LPW }, { at: 0.86, pose: LPW, hold: true }, { at: 0.96, pose: BOS }, { at: 1.10, pose: BOF }, { at: 1.8, pose: LPE, hold: true }, { at: 2.25, pose: LPE }, { at: 3, pose: L, hold: true }],
  flurryR: cut(0.42, FRW, FRS, FRF, FRE, pose(FRE, { g: [-0.30, 1.10, 0.20], b: [-0.90, 0.05, -0.10] }), L, 0.32), flurryL: cut(0.44, FLW, FLS, FLF, FLE, pose(FLE, { g: [0.46, 1.16, 0.14], b: [0.86, 0.05, -0.30] }), L, 0.30),
  delay: [{ at: 0.16, pose: DW1 }, { at: 0.36, pose: DW2 }, { at: 0.44, pose: DW2 }, { at: 0.895, pose: DW3, hold: true }, { at: 0.965, pose: BOS }, { at: 1.22, pose: BOF }, { at: 1.8, pose: BOE }, { at: 2.12, pose: BOO, hold: true }, { at: 3, pose: L, hold: true }],
  wave: cut(0.20, WW, WS, WF, WE, WO, L, 0.52),
};
const ms = (id: AttackId, at: number): number => {
  const a = ATTACKS[id]; return at < 1 ? at * a.startup : at < 2 ? a.startup + (at - 1) * a.active : a.startup + a.active + (at - 2) * a.recovery;
};
const clip = (marks: { t: number; pose: Pose; hold?: boolean }[]): Clip => ({ t: Float32Array.from(marks, m => m.t), poses: marks.map(m => m.pose), hold: marks.map(m => !!m.hold) });
export const CLIPS = Object.fromEntries((Object.keys(MARKS) as AttackId[]).map(id => [id, clip(MARKS[id].map(m => ({ ...m, t: ms(id, m.at) })))])) as Record<AttackId, Clip>;

const SAG = pose(HIT, { h: [0, -0.24, -0.06], chest: [-0.2, 0.10, 0.10], neck: [0.1, 0.4, 0.15], hl: 0.5, hr: 0.5, fr: [0.16, -0.20], fl: [-0.14, 0.02] });
export const DEATH: Record<'player' | 'boss', Clip> = {
  player: clip([{ t: 0, pose: HIT }, { t: 260, pose: SAG }, { t: 620, pose: KNEEL }, { t: 1050, pose: pose(KNEEL, { chest: [0.08, 0.42, 0.12], h: [0, -0.51, 0] }) }, { t: 1500, pose: PRONE, hold: true }, { t: 1640, pose: pose(PRONE, { h: [0.04, -0.80, 0.22] }) }, { t: 1800, pose: PRONE, hold: true }]),
  boss: clip([{ t: 0, pose: BOSSHIT }, { t: 420, pose: pose(BOSSHIT, { h: [0, -0.16, -0.22], chest: [-0.30, -0.10, 0.12], neck: [0.1, 0.1, 0.1] }) }, { t: 1000, pose: pose(BOSSKNEEL, { h: [0, -0.34, 0], fl: [-0.16, 0.24], hl: 0, chest: [0.06, 0.50, 0.02] }) }, { t: 1500, pose: BOSSKNEEL, hold: true }, { t: 2300, pose: BOSSKNEEL }, { t: 3500, pose: BOSSDEAD, hold: true }]),
};
export const PHASE: Clip = clip([{ t: 0, pose: BOSSHIT }, { t: 380, pose: GATHER }, { t: 760, pose: pose(GATHER, { h: [0, -0.37, 0], chest: [0, 0.78, 0] }), hold: true }, { t: 980, pose: ROAR }, { t: 1120, pose: pose(ROAR, { chest: [0, -0.46, 0], neck: [0, -0.50, 0] }) }, { t: 1480, pose: ROAR, hold: true }, { t: 1700, pose: L }]);

/** 시간 간격이 다른 캣멀롬 보간. lead는 골반, 가슴, 팔, 머리 순으로 앞서거나 뒤처지는 시간(ms) */
const LEAD = Float32Array.from(CHANNELS, c => /^h(x|y|z|yaw|pit|rol)$|^f|^hl|^hr/.test(c) ? 1 : c === 'yaw' || c === 'lean' || c === 'side' ? 0.55 : /^n/.test(c) ? -0.7 : /^l[xyz]/.test(c) ? -0.5 : 0);
export function sample(out: Pose, c: Clip, time: number, lead: number): Pose {
  const T = c.t, n = T.length;
  for (let ch = 0; ch < N; ch++) {
    const t = time + LEAD[ch] * lead; let i = 0;
    if (t <= T[0]) { out[ch] = c.poses[0][ch]; continue; }
    if (t >= T[n - 1]) { out[ch] = c.poses[n - 1][ch]; continue; }
    while (t > T[i + 1]) i++;
    const a = c.poses[i][ch], b = c.poses[i + 1][ch], d = T[i + 1] - T[i], k = (t - T[i]) / d;
    const m0 = i === 0 || c.hold[i] ? 0 : (b - c.poses[i - 1][ch]) / (T[i + 1] - T[i - 1]) * d, m1 = i + 2 >= n || c.hold[i + 1] ? 0 : (c.poses[i + 2][ch] - a) / (T[i + 2] - T[i]) * d;
    const k2 = k * k, k3 = k2 * k; out[ch] = (2 * k3 - 3 * k2 + 1) * a + (k3 - 2 * k2 + k) * m0 + (3 * k2 - 2 * k3) * b + (k3 - k2) * m1;
  }
  return out;
}
/** 칼이 닿는 순간의 발 자리 [왼 x, 왼 z, 오 x, 오 z]. 발은 이 자리로 미리 내딛는다. */
const land = new Float32Array(N);
export const LANDING = Object.fromEntries((Object.keys(CLIPS) as AttackId[]).map(id => { sample(land, CLIPS[id], ATTACKS[id].startup + ATTACKS[id].active, 0); return [id, [land[I.flx], land[I.flz], land[I.frx], land[I.frz]]]; })) as Record<AttackId, number[]>;
