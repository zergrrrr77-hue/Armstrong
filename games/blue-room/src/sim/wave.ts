// 파도의 모양. 화면(정점 셰이더)과 판정이 같은 표를 읽는다. 좌표계는 view/contracts.ts 참고.

/** 단면을 이루는 조절점 수. 앞바다 → 골 → 벽 → 천장 → 입술 끝 → 마루 → 뒤쪽 순서 */
const POINTS = 15;
/** 표의 크기: 가로는 무너지는 지점까지의 거리 d, 세로는 단면을 따라간 자리 v(0~1) */
export const COLS = 160, ROWS = 96;
export const D_MIN = -16, D_MAX = 24;
/** 서퍼가 탈 수 있는 구간(조절점 번호). 골 바로 위에서 입술 바로 아래까지 */
export const RIDE_LOW = 2.1 / (POINTS - 1), RIDE_HIGH = 6.9 / (POINTS - 1);

type P = [number, number];
interface Stage { d: number; p: P[] }
const far0: P = [16, 0], far1: P = [3.2, 0], end: P = [-7, -.05];
/** 속이 빈 파도. [z, y]는 파도 높이를 1로 본 값 */
const HOLLOW: Stage[] = [
  { d: 20, p: [far0, far1, [1.60, .01], [1.00, .04], [.55, .11], [.20, .20], [-.08, .28], [-.30, .33], [-.42, .345], [-.50, .35], [-.58, .35], [-.75, .345], [-1.7, .22], [-3.6, .06], end] },
  { d: 11, p: [far0, far1, [1.20, .01], [.66, .05], [.28, .17], [.02, .33], [-.18, .48], [-.33, .59], [-.40, .62], [-.45, .635], [-.52, .64], [-.68, .63], [-1.5, .40], [-3.3, .10], end] },
  { d: 5.5, p: [far0, far1, [.92, .0], [.40, .05], [.06, .22], [-.13, .46], [-.23, .69], [-.27, .86], [-.28, .92], [-.30, .955], [-.36, .97], [-.52, .95], [-1.4, .60], [-3.1, .14], end] },
  { d: 2.4, p: [far0, far1, [.86, .0], [.32, .035], [-.10, .20], [-.34, .47], [-.38, .75], [-.24, .94], [-.06, .985], [.07, .97], [.02, 1.04], [-.28, 1.03], [-1.3, .66], [-3.0, .15], end] },
  { d: .3, p: [far0, far1, [.98, .0], [.42, .015], [-.12, .13], [-.46, .43], [-.47, .77], [-.20, .985], [.20, .955], [.52, .70], [.50, .86], [.02, 1.09], [-1.2, .70], [-3.0, .16], end] },
  { d: -1.3, p: [far0, far1, [1.02, .0], [.46, .005], [-.12, .10], [-.50, .41], [-.50, .76], [-.18, .985], [.34, .88], [.84, .10], [1.00, .34], [.30, 1.07], [-1.2, .70], [-3.0, .16], end] },
  { d: -6.6, p: [far0, far1, [.98, .0], [.44, .005], [-.08, .09], [-.42, .36], [-.42, .66], [-.12, .86], [.34, .76], [.82, .02], [1.12, .36], [.34, .97], [-1.2, .66], [-3.0, .16], end] },
  { d: -9, p: [far0, far1, [1.10, .0], [.72, .01], [.42, .05], [.22, .15], [.18, .27], [.30, .35], [.48, .32], [.82, .10], [1.22, .40], [.50, .78], [-1.1, .55], [-3.0, .15], end] },
  { d: -12, p: [far0, far1, [1.45, .0], [1.30, .03], [1.20, .09], [1.12, .17], [1.05, .26], [.98, .34], [.90, .40], [.80, .44], [.66, .47], [.30, .50], [-1.1, .38], [-3.0, .12], end] },
  { d: -16, p: [far0, far1, [1.60, .0], [1.45, .03], [1.33, .08], [1.22, .14], [1.12, .20], [1.00, .25], [.88, .29], [.74, .32], [.56, .34], [.20, .35], [-1.1, .27], [-3.0, .09], end] },
];
/** 힘이 약한 파도. 입술이 던져지지 않고 마루에서 흘러내린다. */
const SOFT: Stage[] = [
  HOLLOW[0], HOLLOW[1],
  { d: 5.5, p: [far0, far1, [1.05, .0], [.58, .05], [.24, .19], [.02, .38], [-.14, .57], [-.26, .72], [-.32, .78], [-.36, .81], [-.42, .82], [-.60, .81], [-1.5, .52], [-3.2, .12], end] },
  { d: 2.4, p: [far0, far1, [1.00, .0], [.52, .045], [.16, .19], [-.08, .41], [-.22, .63], [-.30, .80], [-.32, .87], [-.32, .91], [-.38, .93], [-.56, .92], [-1.4, .58], [-3.1, .14], end] },
  { d: .3, p: [far0, far1, [1.00, .0], [.52, .04], [.14, .18], [-.10, .40], [-.22, .62], [-.24, .79], [-.18, .86], [-.10, .86], [-.16, .94], [-.48, .95], [-1.4, .62], [-3.1, .15], end] },
  { d: -1.3, p: [far0, far1, [1.02, .0], [.56, .035], [.20, .17], [-.02, .37], [-.10, .56], [-.06, .70], [.06, .72], [.18, .66], [.14, .80], [-.36, .91], [-1.3, .62], [-3.0, .15], end] },
  { d: -6.6, p: [far0, far1, [1.15, .0], [.80, .03], [.56, .11], [.42, .24], [.38, .38], [.42, .48], [.48, .50], [.52, .48], [.44, .62], [-.05, .74], [-1.2, .55], [-3.0, .14], end] },
  { d: -9, p: [far0, far1, [1.30, .0], [1.05, .03], [.88, .10], [.78, .20], [.74, .31], [.74, .40], [.74, .44], [.72, .46], [.58, .54], [.12, .61], [-1.1, .47], [-3.0, .13], end] },
  HOLLOW[8], HOLLOW[9],
];

const spline = (a: number, b: number, c: number, d: number, t: number) =>
  0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);

/** 단계 사이는 단조롭게, 단면은 매끄러운 곡선으로 잇는다. */
function bake(stages: Stage[], out: Float32Array, channel: number): void {
  const row: P[] = Array.from({ length: POINTS }, () => [0, 0]);
  for (let i = 0; i < COLS; i++) {
    const d = D_MIN + (D_MAX - D_MIN) * i / (COLS - 1);
    let k = 0; while (k < stages.length - 2 && d < stages[k + 1].d) k++;
    const a = stages[k], b = stages[k + 1], before = stages[Math.max(0, k - 1)], after = stages[Math.min(stages.length - 1, k + 2)];
    const t = Math.min(1, Math.max(0, (a.d - d) / (a.d - b.d))), h00 = 2 * t ** 3 - 3 * t * t + 1, h10 = t ** 3 - 2 * t * t + t, h01 = -2 * t ** 3 + 3 * t * t, h11 = t ** 3 - t * t, span = a.d - b.d;
    for (let j = 0; j < POINTS; j++) for (let c = 0; c < 2; c++) {
      // 넘침을 막는 기울기(Fritsch-Carlson의 단순한 꼴)
      const s0 = (a.p[j][c] - before.p[j][c]) / Math.max(1e-3, before.d - a.d), s1 = (b.p[j][c] - a.p[j][c]) / span, s2 = (after.p[j][c] - b.p[j][c]) / Math.max(1e-3, b.d - after.d);
      const limit = (x: number, y: number) => x * y <= 0 ? 0 : 2 * x * y / (x + y);
      const m0 = k === 0 ? s1 : limit(s0, s1), m1 = k >= stages.length - 2 ? s1 : limit(s1, s2);
      row[j][c] = h00 * a.p[j][c] + h10 * m0 * span + h01 * b.p[j][c] + h11 * m1 * span;
    }
    for (let r = 0; r < ROWS; r++) {
      const u = r / (ROWS - 1) * (POINTS - 1), j = Math.min(POINTS - 2, Math.floor(u)), f = u - j;
      const q = (n: number) => row[Math.min(POINTS - 1, Math.max(0, n))];
      for (let c = 0; c < 2; c++) out[(r * COLS + i) * 4 + channel + c] = spline(q(j - 1)[c], q(j)[c], q(j + 1)[c], q(j + 2)[c], f);
    }
  }
}
/** RGBA = 빈 파도의 z, y, 약한 파도의 z, y */
export const TABLE = new Float32Array(COLS * ROWS * 4);
bake(HOLLOW, TABLE, 0); bake(SOFT, TABLE, 2);

const clamp = (x: number, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

/** 단면 위의 점(높이 1 기준) */
export function profile(d: number, v: number, hollow: number, out: { z: number; y: number }): void {
  const u = clamp((d - D_MIN) / (D_MAX - D_MIN)) * (COLS - 1), w = clamp(v) * (ROWS - 1);
  const i = Math.min(COLS - 2, Math.floor(u)), j = Math.min(ROWS - 2, Math.floor(w)), a = u - i, b = w - j;
  const n = (j * COLS + i) * 4, m = n + COLS * 4;
  const at = (c: number) => (TABLE[n + c] * (1 - a) + TABLE[n + 4 + c] * a) * (1 - b) + (TABLE[m + c] * (1 - a) + TABLE[m + 4 + c] * a) * b;
  out.z = at(2) + (at(0) - at(2)) * hollow; out.y = at(3) + (at(1) - at(3)) * hollow;
}

export type SectionKind = 'takeoff' | 'wall' | 'ramp' | 'barrel' | 'fat' | 'fast' | 'close';
export interface Section { kind: SectionKind; x: number; length: number }
const KIND: Record<SectionKind, { speed: number; hollow: number; height: number }> = {
  takeoff: { speed: 6.4, hollow: .35, height: .92 }, wall: { speed: 7.6, hollow: .45, height: 1 }, ramp: { speed: 7.9, hollow: .62, height: 1.04 },
  barrel: { speed: 8.0, hollow: 1, height: 1.10 }, fat: { speed: 6.0, hollow: .10, height: .86 }, fast: { speed: 9.8, hollow: .78, height: 1.02 }, close: { speed: 22, hollow: .7, height: .95 },
};
export interface WaveSpec { height: number; pace: number; hollow: number; sections: [SectionKind, number][] }

/** 파도 하나. 자리 x마다 무너지는 시각이 정해져 있어 화면과 판정이 언제나 같다. */
export class Wave {
  readonly spec: WaveSpec;
  readonly sections: Section[] = [];
  readonly length: number;
  static readonly STEP = 0.5;
  static readonly BACK = 40;
  /** 자리마다 [무너지는 시각, 높이, 빈 정도] */
  private readonly line: Float32Array;
  readonly count: number;

  constructor(spec: WaveSpec) {
    this.spec = spec; let x = 0;
    for (const [kind, length] of spec.sections) { this.sections.push({ kind, x, length }); x += length; }
    this.length = x;
    const n = this.count = Math.ceil((x + Wave.BACK + 90) / Wave.STEP), raw = [new Float32Array(n), new Float32Array(n), new Float32Array(n)];
    for (let i = 0; i < n; i++) {
      const at = i * Wave.STEP - Wave.BACK, s = this.sectionAt(at), k = KIND[s.kind];
      raw[0][i] = 1 / (k.speed * spec.pace); raw[1][i] = k.height * spec.height; raw[2][i] = clamp(k.hollow * spec.hollow);
    }
    // 구간의 경계를 넓게 풀어 이어지는 하나의 파도로 만든다.
    const blur = (a: Float32Array, radius: number) => { for (let pass = 0; pass < 2; pass++) { const c = a.slice(); for (let i = 0; i < n; i++) { let sum = 0, w = 0; for (let j = -radius; j <= radius; j++) { const q = Math.min(n - 1, Math.max(0, i + j)); sum += c[q]; w++; } a[i] = sum / w; } } };
    blur(raw[0], 5); blur(raw[1], 9); blur(raw[2], 7);
    this.line = new Float32Array(n * 3); let time = 0; const zero = Math.round(Wave.BACK / Wave.STEP);
    for (let i = 1; i < n; i++) { time += raw[0][i] * Wave.STEP; this.line[i * 3] = time; }
    const origin = this.line[zero * 3];
    for (let i = 0; i < n; i++) { this.line[i * 3] -= origin; this.line[i * 3 + 1] = raw[1][i]; this.line[i * 3 + 2] = raw[2][i]; }
  }
  sectionAt(x: number): Section { let s = this.sections[0]; for (const q of this.sections) if (x >= q.x) s = q; return s; }

  /** 자리 x, 시각 t에서 무너짐까지의 거리 d(m), 높이, 빈 정도 */
  at(x: number, t: number, out: Local): void {
    const u = clamp((x + Wave.BACK) / Wave.STEP, 0, this.count - 1.001), i = Math.floor(u), f = u - i, L = this.line, n = i * 3;
    out.d = (L[n] + (L[n + 3] - L[n]) * f - t) * 7.6; out.height = L[n + 1] + (L[n + 4] - L[n + 1]) * f; out.hollow = L[n + 2] + (L[n + 5] - L[n + 2]) * f;
  }
  /** 지금 무너지고 있는 자리 */
  peel(t: number): number { let a = 0, b = this.count - 1; while (b - a > 1) { const m = (a + b) >> 1; if (this.line[m * 3] < t) a = m; else b = m; } return a * Wave.STEP - Wave.BACK; }
}
export interface Local { d: number; height: number; hollow: number }

/** 단면 위 실제 좌표(m) */
const Q = { z: 0, y: 0 };
export function point(l: Local, v: number, out: { z: number; y: number }): void { profile(l.d, v, l.hollow, Q); out.z = Q.z * l.height; out.y = Q.y * l.height; }
/** 배럴이 열려 있는 정도. 입술이 떨어진 자리부터 닫히는 자리까지 */
export function tubeOpen(l: Local): number { return smooth(.45, .8, l.hollow) * smooth(2.0, -.6, l.d) * smooth(-8.4, -6.8, l.d); }
export { clamp, smooth };
