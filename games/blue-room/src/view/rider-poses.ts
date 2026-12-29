// 자세의 재료. 70년대 캘리포니아 롱보더처럼 느슨하고 연극적으로 탄다: 엉덩이를 내밀고, 등을 젖히고, 손목을 늘어뜨리고, 컷백에서 뒷무릎을 떨군다.
// 숫자 묶음 하나가 몸 전체의 목표이고, 스프링이 그 사이를 잇는다.
// 방향: n은 노즈 쪽, y는 위, w는 파도 벽(발가락) 쪽이다. 각도는 도, 길이는 m.
export const CHANNELS = [
  'pn', 'ph', 'pw',            // 골반 자리. 두 발의 가운데에서, 높이는 데크에서 잰다
  'open', 'pitch', 'roll',     // 골반: 노즈 쪽으로 연 각도, 앞으로 숙임, 몸의 오른쪽으로 기울임
  'cOpen', 'cPitch', 'cRoll',  // 골반에 대한 가슴
  'gOpen', 'gPitch', 'gRoll',  // 시선(몸틀 기준). 90이면 노즈를 본다. gPitch는 위가 +
  'fn', 'fy', 'fw', 'fSwivel', 'fTurn', 'fFlex', 'fCurl', // 앞손(오른손): 어깨에서 손목까지, 팔꿈치 돌림, 손목 비틀기와 굽힘, 손가락
  'bn', 'by', 'bw', 'bSwivel', 'bTurn', 'bFlex', 'bCurl', // 뒷손(왼손)
  'ffx', 'ffz', 'ffOpen', 'ffLift', 'ffHeel', 'fKnee',    // 앞발: 보드 위 자리, 발끝 방향, 뜬 높이, 뒤꿈치 들기, 무릎 방향
  'bfx', 'bfz', 'bfOpen', 'bfLift', 'bfHeel', 'bKnee',
  'fln', 'fly', 'flw', 'bln', 'bly', 'blw', // 보드에서 떨어졌을 때 발목 자리(골반에서, 몸통 방향 기준: n은 몸의 오른쪽, w는 앞)
  'attach',                    // 1이면 발이 데크에 붙는다
  'prone',                     // 1이면 엎드린다
  'free',                      // 1이면 보드가 아니라 구르는 틀을 따른다
  'tilt',                      // 몸틀을 벽 쪽(+)이나 바깥쪽(-)으로 눕히는 각도
  'deckF', 'deckB',            // 손바닥으로 데크를 짚는 정도
  'shaka', 'smile', 'jaw', 'brow', 'lid',
] as const;
export type Channel = typeof CHANNELS[number];
export type Pose = Float64Array;
export const N = CHANNELS.length;
export const C = Object.fromEntries(CHANNELS.map((c, i) => [c, i])) as Record<Channel, number>;
export type Part = Partial<Record<Channel, number>>;

export const FRONT_X = 0.10, BACK_X = -0.65; // 앞발과 뒷발이 서는 자리(보드의 x)
const BASE: Part = {
  pn: -0.055, ph: 0.695, pw: -0.045, open: 40, pitch: 12, roll: -5, cOpen: 24, cPitch: 5, cRoll: 0, gOpen: 84, gPitch: -4, gRoll: 0,
  fn: 0.42, fy: -0.09, fw: 0.17, fSwivel: 20, fTurn: 0, fFlex: 46, fCurl: 0.24,
  bn: -0.40, by: -0.03, bw: 0.10, bSwivel: 26, bTurn: 0, bFlex: 50, bCurl: 0.24,
  ffx: FRONT_X, ffz: 0.012, ffOpen: 38, ffLift: 0, ffHeel: 0, fKnee: 0, bfx: BACK_X, bfz: 0.004, bfOpen: 10, bfLift: 0, bfHeel: 0, bKnee: 6,
  fln: 0.16, fly: -0.66, flw: 0.02, bln: -0.16, bly: -0.62, blw: 0.02,
  attach: 1, prone: 0, free: 0, tilt: 0, deckF: 0, deckB: 0, shaka: 0, smile: 0.12, jaw: 0, brow: 0, lid: 0.20,
};
export function make(part: Part, from?: Pose): Pose {
  const p = from ? Float64Array.from(from) : new Float64Array(N);
  if (!from) for (const k in BASE) p[C[k as Channel]] = BASE[k as Channel]!;
  for (const k in part) p[C[k as Channel]] = part[k as Channel]!;
  return p;
}
export const STANCE = make({});
/** 선 자세와 완전히 웅크린 자세. crouch가 둘 사이를 잇는다. */
export const TALL = make({ ph: 0.80, pn: -0.065, pw: 0.035, open: 46, pitch: -5, cPitch: -9, cOpen: 24, cRoll: 5, roll: -7, gPitch: 3, gRoll: 5, fn: 0.34, fy: -0.30, fw: 0.10, fSwivel: 10, fFlex: 34, bn: -0.36, by: -0.22, bw: -0.10, bSwivel: 10, bFlex: 34, ffHeel: 0, smile: 0.2 });
export const LOW = make({ ph: 0.475, pw: -0.105, pn: -0.05, open: 38, pitch: 27, cPitch: 12, cOpen: 24, roll: -6, gPitch: 0, fn: 0.43, fy: -0.03, fw: 0.18, fSwivel: 24, bn: -0.40, by: 0.05, bw: 0.10, bSwivel: 30, bKnee: 14, fKnee: 0, bfHeel: 16, bfOpen: 16 });
/** 바텀 턴: 벽 쪽으로 깊게 눕고 뒷손이 물을 스친다. 앞손이 갈 곳을 가리킨다. */
export const TOESIDE = make({ ph: 0.575, pw: 0.01, pn: -0.03, open: 42, pitch: 27, roll: 2, cOpen: 18, cPitch: 20, cRoll: -6, gOpen: 60, gPitch: 24, gRoll: -8, fn: 0.36, fy: 0.22, fw: 0.24, fSwivel: 30, fFlex: 40, bn: -0.20, by: -0.40, bw: 0.20, bSwivel: -6, bFlex: -10, bCurl: 0.06, bKnee: 10, fKnee: 0, bfHeel: 8, tilt: 25, brow: 0.35, jaw: 0.10 });
/** 탑 턴과 컷백: 드롭니. 앞발 위로 무게를 옮기고 뒷무릎을 데크 쪽으로 떨구며, 상체는 편 채 두 팔을 투우사처럼 휘두른다. */
export const HEELSIDE = make({ ph: 0.545, pw: -0.10, pn: 0.01, open: 58, pitch: 6, roll: -9, cOpen: 40, cPitch: -3, cRoll: 12, gOpen: 124, gPitch: -8, gRoll: 10, fn: 0.20, fy: 0.16, fw: -0.36, fSwivel: 20, fFlex: 40, bn: -0.02, by: 0.26, bw: 0.40, bSwivel: 40, bFlex: 52, bfOpen: 34, bKnee: 14, fKnee: 0, ffHeel: 0, bfHeel: 34, tilt: -19, smile: 0.25, brow: 0.2 });
/** 배럴: 낮게 접고 뒤팔을 앞으로 모은다. */
export const TUBE = make({ ph: 0.44, pw: -0.10, pn: 0.0, open: 46, pitch: 32, roll: 1, cOpen: 26, cPitch: 15, cRoll: 4, gOpen: 88, gPitch: 6, gRoll: 5, fn: 0.42, fy: -0.02, fw: 0.18, fSwivel: 24, fFlex: 42, bn: -0.06, by: -0.05, bw: 0.45, bSwivel: 26, bFlex: 30, bfOpen: 22, bKnee: 14, fKnee: 0, bfHeel: 22, tilt: 4, smile: 0.35, brow: 0.3 });
/** 공중 잡기: 뒷손이 발가락 쪽 레일을 잡고 앞팔은 균형을 위해 높이 던진다. */
export const GRAB = make({ ph: 0.350, pw: -0.05, pn: -0.03, open: 20, pitch: 54, roll: -14, cOpen: 6, cPitch: 42, cRoll: -20, gOpen: 74, gPitch: -6, fn: 0.33, fy: 0.36, fw: -0.12, fSwivel: 30, fFlex: 6, fCurl: 0.04, bKnee: 12, fKnee: -4, bCurl: 0.8, tilt: 6, smile: 0.45, jaw: 0.2 });
/** 떠 있는 동안의 기본: 무릎을 당기고 팔을 넓게 */
export const AIR = make({ ph: 0.47, pw: -0.09, open: 36, pitch: 30, cPitch: 20, cOpen: 20, gOpen: 88, gPitch: -16, fn: 0.35, fy: 0.20, fw: 0.10, bn: -0.35, by: 0.24, bw: 0.02, bKnee: 10, fKnee: 0, smile: 0.25, jaw: 0.12 });

// ---- 노즈라이딩: 뒷발이 앞발 앞으로 엇갈리는 크로스 스텝으로 걸어가 발가락을 건다 ----
const stroll: Part = { ph: 0.79, pn: -0.02, pw: 0.0, pitch: 2, roll: -3, cPitch: -4, cOpen: 18, gPitch: -8, bfHeel: 0, bKnee: 0, fn: 0.34, fy: -0.16, fw: 0.16, bn: -0.36, by: -0.10, bw: 0.02, fFlex: 44, bFlex: 48 };
const gather = make({ ...stroll, ph: 0.74, open: 46, bfx: -0.24, bfOpen: 30, ffOpen: 44 });
const cross = make({ ...stroll, pn: 0.03, open: 56, bfx: 0.09, bfz: -0.200, bfOpen: 42, bfLift: 0.085, ffOpen: 52, ffz: 0.035, fy: -0.08, by: -0.02 });
const crossed = make({ ...stroll, ph: 0.755, open: 60, bfx: 0.37, bfz: -0.105, bfOpen: 48, ffOpen: 56, ffz: 0.045, ffHeel: 14 });
const pass = make({ ...stroll, pn: 0.02, open: 60, bfx: 0.37, bfz: -0.075, bfOpen: 46, ffx: 0.40, ffz: 0.135, ffLift: 0.075, ffOpen: 62 });
/** 행 파이브: 앞발의 발가락만 걸고, 엉덩이를 내밀며 등을 활처럼 젖힌다. */
export const HANGFIVE = make({ ph: 0.80, pn: -0.12, pw: 0.045, open: 58, pitch: -9, roll: -4, cOpen: 20, cPitch: -13, cRoll: 5, gOpen: 90, gPitch: -12, gRoll: 6, fn: 0.20, fy: -0.36, fw: 0.22, fSwivel: 12, fFlex: 40, bn: -0.40, by: -0.06, bw: -0.14, bSwivel: 18, bFlex: 54, ffx: 0.80, ffz: 0.010, ffOpen: 76, bfx: 0.40, bfz: -0.01, bfOpen: 34, bfHeel: 0, bKnee: 8, smile: 0.5 });
/** 행 텐: 두 발을 나란히 걸고 노즈를 마주 본다. 팔은 뒤로 흘린다. */
export const HANGTEN = make({ ph: 0.80, pn: -0.17, pw: 0.0, open: 84, pitch: -10, roll: 0, cOpen: 4, cPitch: -18, cRoll: 0, gOpen: 92, gPitch: -6, gRoll: 4, fn: -0.22, fy: -0.14, fw: -0.36, fSwivel: 14, fFlex: 50, bn: -0.20, by: -0.06, bw: 0.38, bSwivel: 14, bFlex: 54, ffx: 0.795, ffz: 0.058, ffOpen: 84, bfx: 0.79, bfz: -0.056, bfOpen: 88, bfHeel: 0, bKnee: 0, fKnee: 0, smile: 0.9, jaw: 0.15, brow: 0.3 });
export const WALK: readonly (readonly [number, Pose])[] = [[0, STANCE], [0.20, gather], [0.38, cross], [0.54, crossed], [0.74, pass], [1, HANGFIVE]];

// ---- 엎드려 젓기 ----
export const PRONE = make({ pn: 0.03, ph: 0.115, pw: 0, open: 0, pitch: 0, roll: 0, cOpen: 0, cPitch: -24, cRoll: 0, gOpen: 90, gPitch: 5, gRoll: 0, fn: 0.40, fy: -0.10, fw: -0.10, bn: 0.40, by: -0.10, bw: 0.10, fSwivel: 0, bSwivel: 0, fFlex: 0, bFlex: 0, fCurl: 0.16, bCurl: 0.16, fln: 0.045, fly: -0.78, flw: -0.03, bln: -0.045, bly: -0.78, blw: -0.03, attach: 0, prone: 1, bKnee: 0, fKnee: 0, smile: 0.05, ffLift: 0.1, bfLift: 0.1 });
// ---- 일어서기: 웅크려 모으고, 밀고, 발을 던져 넣고, 낮게 받아 낸다 ----
const push = make({ ph: 0.34, pn: -0.02, cPitch: -36, fn: -0.06, fy: -0.33, fw: -0.05, bn: -0.06, by: -0.33, bw: 0.05, deckF: 1, deckB: 1, fln: 0.05, bln: -0.05, fly: -0.80, bly: -0.80, fSwivel: 20, bSwivel: 20, gPitch: 6, brow: 0.5 }, PRONE);
const spring = make({ pn: -0.10, ph: 0.76, prone: 0.55, open: 20, pitch: 62, cPitch: 2, attach: 0.80, ffx: -0.34, ffz: 0.03, ffLift: 0.13, ffHeel: 20, bfx: BACK_X - 0.02, bfLift: 0.03, bfHeel: 26, bfOpen: 24, ffOpen: 40, bKnee: 6, fKnee: 0, fn: 0.10, fy: -0.46, fw: -0.10, bn: 0.14, by: -0.46, bw: 0.10, deckF: 1, deckB: 1, gOpen: 74, gPitch: 4, jaw: 0.2 }, PRONE);
const swing = make({ pn: -0.05, ph: 0.60, prone: 0.12, open: 30, pitch: 60, cPitch: 16, cOpen: 8, ffx: -0.05, ffLift: 0.09, ffHeel: 14, bfHeel: 18, fn: 0.20, fy: -0.42, fw: 0.10, bn: 0.02, by: -0.42, bw: 0.22, deckF: 0.7, deckB: 0.4, gOpen: 80, brow: 0.4 });
const plant = make({ ph: 0.45, pn: -0.03, open: 36, pitch: 44, cPitch: 22, cOpen: 14, fn: 0.28, fy: -0.26, fw: 0.24, bn: -0.18, by: -0.24, bw: 0.24, gOpen: 80, bKnee: 8, bfHeel: 12, brow: 0.4 });
const rise = make({ ph: 0.63, pn: -0.05, open: 42, pitch: 16, cPitch: 8, fn: 0.38, fy: 0.08, fw: 0.20, fSwivel: 30, fFlex: 56, bn: -0.32, by: 0.12, bw: 0.16, bSwivel: 38, bFlex: 60, smile: 0.25 });
export const POPUP: readonly (readonly [number, Pose])[] = [[0, PRONE], [0.09, push], [0.22, spring], [0.31, swing], [0.41, plant], [0.64, rise], [0.9, STANCE]];

// ---- 구르기: 몸을 던지고, 말고, 펴고, 떠오른다 ----
const loose: Part = { attach: 0, free: 1, tilt: 0, open: 0, roll: 0, lid: 0.7, jaw: 0.3, brow: -0.6, smile: 0 };
const throwUp = make({ ...loose, free: 0.25, ph: 0.60, pw: -0.16, pitch: -14, cPitch: -16, cRoll: 14, gOpen: 40, gPitch: 24, fn: 0.34, fy: 0.42, fw: -0.05, bn: -0.36, by: 0.40, bw: -0.10, fCurl: 0, bCurl: 0, attach: 0.6, jaw: 0.75, lid: 0, brow: 0.9 });
const star = make({ ...loose, pitch: 0, cPitch: -10, cRoll: 12, cOpen: 20, gOpen: 0, gPitch: 10, fn: 0.44, fy: 0.24, fw: 0.05, bn: -0.42, by: 0.10, bw: 0.18, fln: 0.34, fly: -0.60, flw: 0.12, bln: -0.30, bly: -0.55, blw: -0.22, jaw: 0.6 });
const ball = make({ ...loose, pitch: 10, cPitch: 38, cOpen: -14, gOpen: 0, gPitch: -34, fn: 0.02, fy: -0.20, fw: 0.36, bn: 0.10, by: 0.14, bw: 0.30, fln: 0.10, fly: -0.36, flw: 0.28, bln: -0.12, bly: -0.46, blw: 0.14, fCurl: 0.4, bCurl: 0.4, lid: 1 });
const drift = make({ ...loose, pitch: 0, cPitch: 4, cOpen: 10, gOpen: 0, gPitch: -8, fn: 0.32, fy: 0.26, fw: 0.18, bn: -0.34, by: 0.05, bw: 0.24, fln: 0.18, fly: -0.68, flw: -0.10, bln: -0.14, bly: -0.60, blw: 0.16, lid: 1 });
const surface = make({ ...loose, pitch: 6, cPitch: 8, gOpen: 0, gPitch: 22, fn: 0.22, fy: 0.10, fw: 0.38, bn: -0.24, by: 0.02, bw: 0.36, fln: 0.14, fly: -0.66, flw: 0.10, bln: -0.14, bly: -0.64, blw: -0.10, lid: 0.35, jaw: 0.55, brow: 0.3 });
export const TUMBLE: readonly (readonly [number, Pose])[] = [[0, throwUp], [0.16, throwUp], [0.42, star], [0.80, ball], [1.25, drift], [1.75, surface], [2.6, surface]];

// ---- 끝: 보드에 걸터앉아 숨을 고른다 / 파도를 빠져나오며 기뻐한다 ----
export const SIT = make({ attach: 0, free: 0, pn: -0.02, ph: 0.125, pw: 0, open: 90, pitch: -6, roll: 0, cOpen: 0, cPitch: 14, cRoll: 0, gOpen: 90, gPitch: 0, fn: 0.14, fy: -0.42, fw: -0.10, bn: 0.12, by: -0.42, bw: 0.10, fSwivel: 8, bSwivel: 8, fFlex: -30, bFlex: -30, fCurl: 0.2, bCurl: 0.2, fln: 0.37, fly: -0.44, flw: 0.20, bln: -0.37, bly: -0.46, blw: 0.13, fKnee: -48, bKnee: -48, smile: 0.7, lid: 0.12 });
export const CHEER = make({ ph: 0.70, pw: -0.05, open: 44, pitch: 4, cPitch: -10, cOpen: 22, roll: -2, gOpen: 100, gPitch: 16, fn: 0.20, fy: 0.46, fw: -0.06, bn: -0.22, by: 0.45, bw: -0.06, fSwivel: 20, bSwivel: 20, fCurl: 1, bCurl: 1, fFlex: 0, bFlex: 0, smile: 1, jaw: 0.6, brow: 0.7 });
export const PROUD = make({ ph: 0.725, pw: -0.05, open: 52, pitch: 6, cPitch: 2, cOpen: 24, gOpen: 106, gPitch: 4, fn: 0.26, fy: 0.02, fw: 0.05, fSwivel: 2, fTurn: 24, fFlex: 0, shaka: 1, bn: -0.16, by: -0.44, bw: 0.06, bSwivel: 10, smile: 0.9, jaw: 0.12, brow: 0.3 });

export function blend(out: Pose, to: Pose, k: number): void { if (k <= 0) return; for (let i = 0; i < N; i++) out[i] += (to[i] - out[i]) * k; }
/** 열쇠 자세 사이를 모노톤 3차 곡선으로 잇는다. */
export function play(out: Pose, clip: readonly (readonly [number, Pose])[], t: number): void {
  let i = 0; while (i < clip.length - 2 && t >= clip[i + 1][0]) i++;
  const [t0, a] = clip[i], [t1, b] = clip[i + 1], h = t1 - t0, u = Math.min(1, Math.max(0, (t - t0) / h)), p = i > 0 ? clip[i - 1] : null, q = i + 2 < clip.length ? clip[i + 2] : null;
  const u2 = u * u, u3 = u2 * u, h1 = 3 * u2 - 2 * u3, m0 = (u3 - 2 * u2 + u) * h, m1 = (u3 - u2) * h;
  for (let c = 0; c < N; c++) {
    const s = (b[c] - a[c]) / h, l = p ? (a[c] - p[1][c]) / (t0 - p[0]) : 0, r = q ? (q[1][c] - b[c]) / (q[0] - t1) : 0;
    const d0 = l * s > 0 ? 2 * l * s / (l + s) : 0, d1 = r * s > 0 ? 2 * r * s / (r + s) : 0;
    out[c] = a[c] + (b[c] - a[c]) * h1 + d0 * m0 + d1 * m1;
  }
}
