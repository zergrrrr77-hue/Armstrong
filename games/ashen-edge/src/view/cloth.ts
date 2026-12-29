// 망토, 치마, 문장 천의 흔들림. 몸이 선 자리를 원점으로 두고 풀어서 급히 움직여도 천이 늘어지지 않는다.
import { Vector3 } from 'three';
import { BONES } from './body.ts';
import type { Body } from './body.ts';
import type { ClothSpec } from './warrior-rig.ts';

const MAX_STEP = 1 / 100, MIN_STEP = 0.003, ITERATIONS = 5;
interface Capsule { a: number; b: number; ox: number; oy: number; oz: number; px: number; py: number; pz: number; r: number }
const id = (b: string) => BONES.indexOf(b);
const cap = (a: string, b: string, r: number, o: number[] = [0, 0, 0], p: number[] = [0, 0, 0]): Capsule => ({ a: id(a), b: id(b), ox: o[0], oy: o[1], oz: o[2], px: p[0], py: p[1], pz: p[2], r });
const v = new Vector3(), w = new Vector3();

/** 천 한 장: 세로 줄 i(0..nu), 가로 줄 j(0..nv). j=0이 뼈에 붙은 줄이다. */
class Sheet {
  readonly spec: ClothSpec; readonly nu: number; readonly nv: number; readonly n: number;
  readonly x: Float64Array; readonly vel: Float64Array; private prev: Float64Array; private rest: Float32Array; private pin: Float64Array; private pinPrev: Float64Array;
  private near = new Uint8Array(16); private inv = new Float64Array(16);
  private links: Uint16Array; private length: Float64Array; private stiff: Float64Array; private share: Float64Array; private tether: Float32Array;
  private bone: number; private local: Vector3[]; readonly margin: number;
  /** 촘촘한 그물: 캣멀롬 가중치 */
  readonly fu: number; readonly fv: number; private wu: Float32Array; private iu: Uint8Array; private wv: Float32Array; private iv: Uint8Array; private mid: Float64Array;

  constructor(spec: ClothSpec, rest: Vector3[], scale: number, margin: number, fullness: number) {
    this.spec = spec; this.nu = spec.nu; this.nv = spec.nv; const n = this.n = spec.nu * spec.nv; this.margin = margin;
    this.x = new Float64Array(n * 3); this.vel = new Float64Array(n * 3); this.prev = new Float64Array(n * 3); this.pin = new Float64Array(n * 3); this.pinPrev = new Float64Array(n * 3);
    this.rest = Float32Array.from(spec.points, p => p * scale); this.bone = id(spec.pinBone);
    this.local = Array.from({ length: n }, (_, i) => new Vector3().fromArray(spec.points, i * 3).sub(rest[this.bone]).multiplyScalar(scale));
    const links: number[] = [], length: number[] = [], stiff: number[] = [], share: number[] = [], add = (a: number, b: number, k: number, more = 1) => { const pa = a % this.nv ? 1 : 0, pb = b % this.nv ? 1 : 0; if (!pa && !pb) return; links.push(a * 3, b * 3); share.push(pa / (pa + pb), pb / (pa + pb)); length.push(this.dist(a, b) * more); stiff.push(k); };
    for (let i = 0; i < this.nu; i++) for (let j = 0; j < this.nv; j++) {
      const a = i * this.nv + j, full = 1 + fullness * j / (this.nv - 1);
      if (j + 1 < this.nv) add(a, a + 1, 1); if (i + 1 < this.nu) add(a, a + this.nv, 0.9, full);
      if (i + 1 < this.nu && j + 1 < this.nv) { add(a, a + this.nv + 1, 0.35, 1 + (full - 1) * 0.6); add(a + 1, a + this.nv, 0.35, 1 + (full - 1) * 0.6); }
      if (j + 2 < this.nv) add(a, a + 2, 0.16); if (i + 2 < this.nu) add(a, a + 2 * this.nv, 0.05, full);
    }
    this.links = Uint16Array.from(links); this.share = Float64Array.from(share); this.length = Float64Array.from(length); this.stiff = Float64Array.from(stiff);
    this.tether = new Float32Array(n); for (let i = 0; i < this.nu; i++) for (let j = 1; j < this.nv; j++) this.tether[i * this.nv + j] = this.tether[i * this.nv + j - 1] + this.dist(i * this.nv + j, i * this.nv + j - 1) * 1.02;
    this.fu = (this.nu - 1) * 3 + 1; this.fv = (this.nv - 1) * 2 + 1; [this.wu, this.iu] = spline(this.nu, this.fu); [this.wv, this.iv] = spline(this.nv, this.fv); this.mid = new Float64Array(this.fu * this.nv * 3);
  }
  private dist(a: number, b: number): number { const r = this.rest; return Math.hypot(r[a * 3] - r[b * 3], r[a * 3 + 1] - r[b * 3 + 1], r[a * 3 + 2] - r[b * 3 + 2]); }

  /** 뼈를 따라가는 목표 위치. 위쪽 세 줄은 모양을 조금 기억한다. */
  follow(body: Body, all = false): void {
    this.pinPrev.set(this.pin); const p = body.pos[this.bone], r = body.rot[this.bone];
    for (let i = 0; i < this.nu; i++) for (let j = 0; j < (all ? this.nv : 3); j++) { const k = i * this.nv + j; v.copy(this.local[k]).applyQuaternion(r).add(p).sub(body.base); v.y += body.base.y; v.toArray(this.pin, k * 3); }
  }
  reset(): void { this.x.set(this.pin); this.prev.set(this.pin); this.pinPrev.set(this.pin); this.vel.fill(0); }
  hold(): void { for (let i = 0; i < this.nu; i++) { const k = i * this.nv * 3; this.x[k] = this.pin[k]; this.x[k + 1] = this.pin[k + 1]; this.x[k + 2] = this.pin[k + 2]; } }

  step(h: number, k: number, wind: Vector3, push: Vector3, caps: Capsule[], ends: Float32Array, time: number): void {
    const { x, vel, prev, pin, pinPrev, nv, n, links, length, stiff, share } = this, damp = Math.exp(-1.1 * h);
    prev.set(x);
    for (let i = 0; i < n; i++) {
      const j = i % nv, a = i * 3;
      if (j === 0) { for (let c = 0; c < 3; c++) x[a + c] = pinPrev[a + c] + (pin[a + c] - pinPrev[a + c]) * k; continue; }
      // 바람은 자리마다 조금씩 다르게 불어 천이 너울거린다.
      const g = 1 + 0.55 * Math.sin(time * 2.3 + x[a] * 5 + x[a + 1] * 3.1) + 0.35 * Math.sin(time * 5.1 + x[a + 2] * 7 - x[a + 1] * 6), dr = 2.1;
      vel[a] = (vel[a] + (push.x + (wind.x * g - vel[a]) * dr) * h) * damp; vel[a + 1] = (vel[a + 1] + (-13 - vel[a + 1] * dr * 0.45) * h) * damp; vel[a + 2] = (vel[a + 2] + (push.z + (wind.z * g - vel[a + 2]) * dr) * h) * damp;
      const s = Math.sqrt(vel[a] ** 2 + vel[a + 1] ** 2 + vel[a + 2] ** 2), m = s > 9 ? 9 / s : 1; for (let c = 0; c < 3; c++) x[a + c] += vel[a + c] * m * h;
      if (j < 3) { const t = 1 - Math.exp(-(j === 1 ? 40 : 6) * h); for (let c = 0; c < 3; c++) x[a + c] += (pinPrev[a + c] + (pin[a + c] - pinPrev[a + c]) * k - x[a + c]) * t; }
    }
    for (let it = 0; it < ITERATIONS; it++) {
      for (let l = 0; l < length.length; l++) {
        const a = links[l * 2], b = links[l * 2 + 1], wa = share[l * 2], wb = share[l * 2 + 1];
        const dx = x[b] - x[a], dy = x[b + 1] - x[a + 1], dz = x[b + 2] - x[a + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9, f = (d - length[l]) / d * stiff[l];
        x[a] += dx * f * wa; x[a + 1] += dy * f * wa; x[a + 2] += dz * f * wa; x[b] -= dx * f * wb; x[b + 1] -= dy * f * wb; x[b + 2] -= dz * f * wb;
      }
      if (it === 2) this.collide(caps, ends);
    }
    for (let i = 0; i < n; i++) { // 붙은 줄에서 천 길이보다 멀어지지 못한다.
      const j = i % nv; if (!j) continue; const a = i * 3, b = (i - j) * 3, dx = x[a] - x[b], dy = x[a + 1] - x[b + 1], dz = x[a + 2] - x[b + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz), m = this.tether[i];
      if (d > m) { const f = m / d; x[a] = x[b] + dx * f; x[a + 1] = x[b + 1] + dy * f; x[a + 2] = x[b + 2] + dz * f; }
    }
    this.collide(caps, ends);
    for (let i = 0; i < n * 3; i++) vel[i] = (x[i] - prev[i]) / h;
    for (let i = 0; i < n; i++) if (x[i * 3 + 1] < 0.025) { vel[i * 3] *= 0.6; vel[i * 3 + 2] *= 0.6; }
  }

  private collide(caps: Capsule[], ends: Float32Array): void {
    const x = this.x, nv = this.nv, p = this.prev, near = this.near; let count = 0;
    // 천을 감싸는 상자에 닿는 캡슐만 고른다.
    let x0 = 9, x1 = -9, y0 = 9, y1 = -9, z0 = 9, z1 = -9; for (let i = 0; i < x.length; i += 3) { const a = x[i], b = x[i + 1], c = x[i + 2]; if (a < x0) x0 = a; if (a > x1) x1 = a; if (b < y0) y0 = b; if (b > y1) y1 = b; if (c < z0) z0 = c; if (c > z1) z1 = c; }
    for (let c = 0; c < caps.length; c++) { const e = c * 7, r = ends[e + 6] + this.margin, bx = ends[e] + ends[e + 3], by = ends[e + 1] + ends[e + 4], bz = ends[e + 2] + ends[e + 5]; if (Math.min(ends[e], bx) - r < x1 && Math.max(ends[e], bx) + r > x0 && Math.min(ends[e + 1], by) - r < y1 && Math.max(ends[e + 1], by) + r > y0 && Math.min(ends[e + 2], bz) - r < z1 && Math.max(ends[e + 2], bz) + r > z0) { near[count++] = c; this.inv[c] = 1 / (ends[e + 3] ** 2 + ends[e + 4] ** 2 + ends[e + 5] ** 2 + 1e-9); } }
    for (let i = 0; i < this.n; i++) {
      if (i % nv === 0) continue; const a = i * 3; let X = x[a], Y = x[a + 1], Z = x[a + 2];
      for (let l = 0; l < count; l++) {
        const c = near[l], e = c * 7, ax = ends[e], ay = ends[e + 1], az = ends[e + 2], bx = ends[e + 3], by = ends[e + 4], bz = ends[e + 5], r = ends[e + 6] + this.margin, px = X - ax, py = Y - ay, pz = Z - az;
        const t = Math.min(1, Math.max(0, (px * bx + py * by + pz * bz) * this.inv[c])), dx = px - bx * t, dy = py - by * t, dz = pz - bz * t, d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < r * r) { const d = Math.sqrt(d2) + 1e-6, f = (r - d) / d; X += dx * f; Y += dy * f; Z += dz * f; }
      }
      Y = Math.max(0.018, Y); // 밀려난 만큼은 속도로 남기지 않아 무릎에 차여 튀지 않는다.
      p[a] += (X - x[a]) * 0.75; p[a + 1] += (Y - x[a + 1]) * 0.75; p[a + 2] += (Z - x[a + 2]) * 0.75; x[a] = X; x[a + 1] = Y; x[a + 2] = Z;
    }
  }

  /** 굵은 격자를 매끈하게 나눠 위치와 법선을 쓴다. */
  write(pos: Float32Array, nor: Float32Array, at: number, base: Vector3): void {
    const { x, nv, fu, fv, wu, iu, wv, iv, mid } = this;
    for (let i = 0; i < fu; i++) for (let j = 0; j < nv; j++) { const o = (i * nv + j) * 3; let X = 0, Y = 0, Z = 0; for (let k = 0; k < 4; k++) { const s = (iu[i * 4 + k] * nv + j) * 3, f = wu[i * 4 + k]; X += x[s] * f; Y += x[s + 1] * f; Z += x[s + 2] * f; } mid[o] = X; mid[o + 1] = Y; mid[o + 2] = Z; }
    for (let i = 0; i < fu; i++) for (let j = 0; j < fv; j++) { const o = (at + i * fv + j) * 3; let X = 0, Y = 0, Z = 0; for (let k = 0; k < 4; k++) { const s = (i * nv + iv[j * 4 + k]) * 3, f = wv[j * 4 + k]; X += mid[s] * f; Y += mid[s + 1] * f; Z += mid[s + 2] * f; } pos[o] = X + base.x; pos[o + 1] = Y; pos[o + 2] = Z + base.z; }
    for (let i = 0; i < fu; i++) for (let j = 0; j < fv; j++) {
      const o = (at + i * fv + j) * 3, l = (at + Math.max(0, i - 1) * fv + j) * 3, r = (at + Math.min(fu - 1, i + 1) * fv + j) * 3, u = (at + i * fv + Math.max(0, j - 1)) * 3, d = (at + i * fv + Math.min(fv - 1, j + 1)) * 3;
      const ax = pos[d] - pos[u], ay = pos[d + 1] - pos[u + 1], az = pos[d + 2] - pos[u + 2], bx = pos[r] - pos[l], by = pos[r + 1] - pos[l + 1], bz = pos[r + 2] - pos[l + 2], nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx, m = 1 / (Math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12);
      nor[o] = nx * m; nor[o + 1] = ny * m; nor[o + 2] = nz * m;
    }
  }
}

function spline(n: number, f: number): [Float32Array, Uint8Array] {
  const w = new Float32Array(f * 4), ix = new Uint8Array(f * 4);
  for (let i = 0; i < f; i++) {
    const s = i / (f - 1) * (n - 1), a = Math.min(n - 2, Math.floor(s)), t = s - a, c = [(-t + 2 * t * t - t * t * t) / 2, (2 - 5 * t * t + 3 * t * t * t) / 2, (t + 4 * t * t - 3 * t * t * t) / 2, (-t * t + t * t * t) / 2];
    for (let k = 0; k < 4; k++) { w[i * 4 + k] = c[k]; ix[i * 4 + k] = Math.min(n - 1, Math.max(0, a - 1 + k)); }
  }
  return [w, ix];
}

export class Cloth {
  readonly positions: Float32Array; readonly normals: Float32Array; readonly uvs: Float32Array; readonly index: Uint16Array;
  private sheets: Sheet[]; private caps: Capsule[]; private ends: Float32Array; private body: Body; private ready = false; private left = 0; private time = 0;
  private last = new Vector3(); private speed = new Vector3(); private push = new Vector3(); private wind = new Vector3();

  constructor(body: Body, specs: ClothSpec[]) {
    this.body = body; const boss = body.kind === 'boss', a = boss ? 0.028 : 0;
    this.sheets = specs.map(s => new Sheet(s, body.rest, body.scale, s.name === 'cape' ? 0.035 : s.name === 'tabard' ? 0.07 : 0.012, s.name === 'cape' ? 0.14 : s.name === 'coat' ? 0.10 : 0.04));
    this.caps = [
      cap('hips', 'hips', 0.125 + a, [-0.055, 0, 0], [0.055, 0, 0]), cap('spine', 'chest', 0.135 + a), cap('upperL', 'upperR', 0.115 + a, [-0.06, -0.09, 0], [0.06, -0.09, 0]),
      ...['L', 'R'].flatMap(s => [cap('thigh' + s, 'knee' + s, 0.092 + a), cap('shin' + s, 'foot' + s, 0.068 + a * 0.6), cap('upper' + s, 'elbow' + s, 0.062 + a), cap('fore' + s, 'hand' + s, 0.052 + a * 0.6)]),
    ];
    this.ends = new Float32Array(this.caps.length * 7);
    const verts = this.sheets.reduce((n, s) => n + s.fu * s.fv, 0), quads = this.sheets.reduce((n, s) => n + (s.fu - 1) * (s.fv - 1), 0);
    this.positions = new Float32Array(verts * 3); this.normals = new Float32Array(verts * 3); this.uvs = new Float32Array(verts * 2); this.index = new Uint16Array(quads * 6);
    let at = 0, t = 0;
    for (const s of this.sheets) {
      const [u, y, W, H] = s.spec.uv;
      for (let i = 0; i < s.fu; i++) for (let j = 0; j < s.fv; j++) {
        const k = at + i * s.fv + j; this.uvs[k * 2] = u + W * (0.004 + 0.992 * i / (s.fu - 1)); this.uvs[k * 2 + 1] = y + H * (0.004 + 0.992 * j / (s.fv - 1));
        if (i + 1 < s.fu && j + 1 < s.fv) { this.index.set([k, k + 1, k + s.fv, k + 1, k + s.fv + 1, k + s.fv], t); t += 6; }
      }
      at += s.fu * s.fv;
    }
  }

  private capsules(): void {
    const { pos, rot, base, scale: S } = this.body;
    this.caps.forEach((c, i) => {
      v.set(c.ox * S, c.oy * S, c.oz * S).applyQuaternion(rot[c.a]).add(pos[c.a]); w.set(c.px * S, c.py * S, c.pz * S).applyQuaternion(rot[c.b]).add(pos[c.b]).sub(v); v.x -= base.x; v.z -= base.z;
      const e = i * 7; this.ends[e] = v.x; this.ends[e + 1] = v.y; this.ends[e + 2] = v.z; this.ends[e + 3] = w.x; this.ends[e + 4] = w.y; this.ends[e + 5] = w.z; this.ends[e + 6] = c.r * S;
    });
  }

  update(dt: number): void {
    const { body } = this, base = body.base, sec = Math.min(dt, 100) / 1000; this.capsules();
    const moved = Math.hypot(base.x - this.last.x, base.z - this.last.z);
    if (!this.ready || moved > 1.6) {
      for (const s of this.sheets) { s.follow(body, true); s.reset(); } this.ready = true; this.last.copy(base); this.speed.set(0, 0, 0); this.simulate(0.4, 40);
    } else {
      this.left += sec;
      if (this.left >= MIN_STEP) {
        const h = this.left; v.copy(base).sub(this.last).setY(0).divideScalar(h).clampLength(0, 9); this.last.copy(base); w.copy(this.speed); this.speed.lerp(v, 1 - Math.exp(-22 * h));
        this.push.copy(w).sub(this.speed).divideScalar(h).multiplyScalar(0.22).clampLength(0, 9); // 관성
        for (const s of this.sheets) s.follow(body); this.simulate(h, Math.min(8, Math.ceil(h / MAX_STEP))); this.left = 0; this.push.set(0, 0, 0);
      } else for (const s of this.sheets) { s.follow(body); s.hold(); }
    }
    let at = 0; for (const s of this.sheets) { s.write(this.positions, this.normals, at, base); at += s.fu * s.fv; }
  }
  private simulate(sec: number, n: number): void {
    const h = sec / n; this.wind.set(0.45, 0, -0.25).addScaledVector(this.speed, -0.72);
    for (let i = 1; i <= n; i++) { this.time += h; for (const s of this.sheets) s.step(h, i / n, this.wind, this.push, this.caps, this.ends, this.time); }
  }
}
