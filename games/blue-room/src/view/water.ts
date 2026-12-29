import * as THREE from 'three';
import type { Local } from '../sim/wave.ts';
import { COLS, D_MAX, D_MIN, ROWS, TABLE, Wave, point } from '../sim/wave.ts';
import { SKY } from './look.ts';
import type { Uniforms } from './look.ts';

const WINDOW = 256, START = -30;
/** 단면을 따라간 길이. 물결 무늬가 벽을 타고 고르게 흐르게 한다 */
const ARC = (() => { const a = new Float32Array(ROWS), l: Local = { d: .6, height: 1, hollow: .8 }, p = { z: 0, y: 0 }, q = { z: 0, y: 0 }; point(l, 0, p); for (let i = 1; i < ROWS; i++) { point(l, i / (ROWS - 1), q); a[i] = a[i - 1] + Math.hypot(q.z - p.z, q.y - p.y); p.z = q.z; p.y = q.y; } return a; })();

const SURFACE = /* glsl */`
uniform highp sampler2D tShape, tLine; uniform highp float uOrigin, uLineX;
vec4 lineAt(float x){ return texture2D(tLine, vec2((x - uLineX) / ${(Wave.STEP * WINDOW).toFixed(1)} + ${(0.5 / WINDOW).toFixed(6)}, .5)); }
vec2 shape(vec4 l, float v){ vec2 uv = vec2(((l.x - (${D_MIN}.)) / ${D_MAX - D_MIN}. * ${COLS - 1}. + .5) / ${COLS}., (v * ${ROWS - 1}. + .5) / ${ROWS}.); vec4 t = texture2D(tShape, uv); return mix(t.zw, t.xy, l.z) * l.y; }
`;
const VERTEX = /* glsl */`
precision highp float; ${SURFACE}
attribute vec2 grid; attribute float arc; uniform highp sampler2D tNoise; uniform highp float uTime;
varying vec3 vP, vN; varying vec4 vL; varying vec2 vUv; varying float vV, vChurn;
void main(){
  float x = grid.x + uOrigin, v = grid.y; vec4 l = lineAt(x); vec2 p = shape(l, v), a = shape(l, max(v - .007, 0.)), b = shape(l, min(v + .007, 1.)), e = shape(lineAt(x + .3), v), w = shape(lineAt(x - .3), v);
  vec3 es = vec3(0., b.y - a.y, b.x - a.x), ex = vec3(.6, e.y - w.y, e.x - w.x); vec3 n = normalize(cross(ex, es) + vec3(0., 1e-5, 0.)); if (dot(n, n) < .5) n = vec3(0., 1., 0.);
  // 무너진 물은 울퉁불퉁하게 끓어오른다
  float idx = v * 14.; float churn = smoothstep(-4.5, -9.5, l.x) * smoothstep(2.4, 4., idx) * smoothstep(13., 11., idx) + smoothstep(-.4, -2.2, l.x) * smoothstep(8.6, 9.4, idx) * smoothstep(12., 10.4, idx);
  vec2 uv = vec2(x, arc * l.y - uTime * 6.2); vec2 bw = vec2(x, p.x * .8 + p.y); float boil = texture2D(tNoise, bw * vec2(.075, .09) - vec2(0., uTime * .16)).r * .7 + texture2D(tNoise, bw * .24 + vec2(uTime * .07, -uTime * .3)).r * .3 - .42; vec3 P = vec3(grid.x, p.y, p.x) + n * boil * churn * 2.1 * min(1., l.y * .4);
  P.y += (texture2D(tNoise, vec2(x * .021, p.x * .03 + uTime * .02)).r - .5) * .22 * smoothstep(3., 1., idx);
  vP = P; vN = n; vL = l; vUv = uv; vV = idx; vChurn = churn; gl_Position = projectionMatrix * modelViewMatrix * vec4(P, 1.);
}`;
const FRAGMENT = /* glsl */`
precision highp float; ${SKY}
uniform vec3 uDeep, uMid, uLip, uFoam, uEye; uniform vec4 uBoard; uniform float uInside;
varying vec3 vP, vN; varying vec4 vL; varying vec2 vUv; varying float vV, vChurn;
void main(){
  // 카메라와 서퍼 사이를 가리는 물은 성글게 걷어 낸다
  vec3 cb = uBoard.xyz + vec3(0., .6, 0.) - uEye; float ct = clamp(dot(vP - uEye, cb) / dot(cb, cb), 0., .86), cd = distance(vP, uEye + cb * ct); float hide = (1. - smoothstep(.35, 1.15, cd)) * step(8.2, vV) + (1. - smoothstep(.5, 1.5, distance(vP, uEye))); if (hide > .02 && texture2D(tNoise, vUv * vec2(.30, .12)).a * .75 + texture2D(tNoise, vUv * vec2(.9, .5)).b * .35 < hide) discard;
  vec3 V = normalize(uEye - vP), N = normalize(vN); float far = length(uEye - vP), facing = dot(N, V); 
  float near = smoothstep(60., 6., far);
  // 벽을 타고 오르는 결
  vec2 u1 = vUv * vec2(.19, .065), u2 = vUv * vec2(.52, .21) + vec2(uTime * .03, 0.); float h1 = texture2D(tNoise, u1).a, h2 = texture2D(tNoise, u2).b;
  vec2 g = vec2(texture2D(tNoise, u1 + vec2(.006, 0.)).a - h1, texture2D(tNoise, u1 + vec2(0., .006)).a - h1) * 2.2 + vec2(texture2D(tNoise, u2 + vec2(.008, 0.)).b - h2, texture2D(tNoise, u2 + vec2(0., .008)).b - h2) * 2.0;
  vec3 up = normalize(cross(N, vec3(1., 0., 0.))); N = normalize(N - (vec3(1., 0., 0.) * g.x + up * g.y) * mix(.35, 1.15, near));
  if (dot(N, V) < 0.) N = normalize(N - V * dot(N, V) * 1.05);
  float fres = .02 + .98 * pow(1. - max(dot(N, V), 0.), 5.); vec3 R = reflect(-V, N); 
  // 벽 안쪽을 보는 반사는 하늘이 아니라 물이다
  float occl = smoothstep(-.25, .35, R.y) * mix(1., .35, uInside); vec3 refl = mix(uMid * .7 + uDeep, skyBase(normalize(vec3(R.x, max(R.y, .02), R.z))), occl);
  float height = clamp(vP.y / max(vL.y, .1), 0., 1.), thin = smoothstep(4.6, 8.2, vV) * smoothstep(11.5, 9.4, vV), wall = smoothstep(2.2, 4.5, vV) * smoothstep(12., 10., vV);
  float through = pow(max(dot(-V, uSun), 0.), 3.) * .75 + .25; float light = clamp(.35 + .65 * uSun.y + .25, 0., 1.);
  vec3 body = mix(uDeep, uMid, clamp(height * .85 + .10 + (h1 - .5) * .35, 0., 1.)); body += uLip * uSunColor * .20 * (thin * .95 + wall * height * height * .34) * through * (.75 + .5 * h1);
  vec3 c = mix(body, refl, fres * mix(.9, .62, wall));
  float spec = pow(max(dot(normalize(V + uSun), N), 0.), mix(90., 420., near)); c += uSunColor * spec * mix(.8, 2.2, near) * smoothstep(-.1, .2, uSun.y);
  // ---- 거품
  float d = vL.x, z = vP.z / max(vL.y, .1);
  float crash = smoothstep(-6.8, -9.4, d) * smoothstep(1.9, 2.8, vV) * smoothstep(13.6, 11.5, vV);
  float outer = smoothstep(-.2, -2.4, d) * smoothstep(9.0, 9.8, vV) * smoothstep(12.6, 10.6, vV);
  float tip = smoothstep(3.6, .8, d) * smoothstep(8.0, 9.0, vV) * smoothstep(10.6, 9.4, vV) * mix(.65, 1., smoothstep(1., -.5, d));
  float splash = smoothstep(-.6, -2.2, d) * smoothstep(.62, .95, z) * smoothstep(3.6, 1.2, z) * step(vV, 3.);
  float curtain = smoothstep(.6, -1.6, d) * smoothstep(7.4, 8.8, vV) * step(vV, 9.6) * .55;
  float lace = (smoothstep(10., 1.5, d) * .20 + .09) * smoothstep(7.5, 3., vV) + smoothstep(9., 3., d) * smoothstep(6.2, 7.6, vV) * smoothstep(10.5, 8.5, vV) * .34;
  float amount = max(max(max(crash, outer), max(tip, splash)), max(curtain, lace)); float cell = texture2D(tNoise, vUv * vec2(.23, .15)).g * .62 + texture2D(tNoise, vUv * vec2(.61, .42) + .3).g * .38; float edge = 1. - amount * 1.04;
  float foam = smoothstep(edge - .04, edge + .20, cell) * smoothstep(.0, .12, amount); foam = max(foam, smoothstep(.72, 1., amount) * .92);
  // 부서진 물: 뭉게뭉게 끓는 덩어리와 그 위의 잔거품. 늘어난 단면 좌표 대신 공간 좌표를 쓴다
  float heap = max(max(crash, outer * .8), splash); vec2 w = vec2(vUv.x, vP.y * 1.25 - vP.z * .85), roll = vec2(uTime * .10, -uTime * .55);
  float relief = mix(texture2D(tNoise, vUv * vec2(.31, .26) + vec2(0., uTime * .1)).r, texture2D(tNoise, w * .17 + roll * .5).r * .55 + texture2D(tNoise, w * .43 + roll).r * .45, heap);
  float bubble = texture2D(tNoise, w * .62 + roll * 1.3).g * .6 + texture2D(tNoise, w * 1.7 + roll * 2.).g * .4, puff = smoothstep(.30, .68, relief);
  float shade = clamp(dot(N, uSun) * .5 + .5, 0., 1.); vec3 white = uFoam * (mix(.24, .78, shade * shade) * (.42 + .95 * relief)) + uGlow * .07 * shade;
  vec3 cloud = mix(uFoam * .40 + uMid * .55 + uDeep * .5, uFoam * 1.02 + uSunColor * .035, puff * (.45 + .55 * shade)) * (.80 + .34 * bubble * near); white = mix(white, cloud, heap);
  white = mix(white, white * (uMid * 2. + .35), uInside * .55 * (1. - heap)); c = mix(c, white, foam);
  // 보드가 스치는 자리의 어두운 그늘
  c *= 1. - .45 * smoothstep(uBoard.w, uBoard.w * .2, distance(vP, uBoard.xyz)) * (1. - foam);
  // ---- 밤바다의 생물 발광: 물이 흔들리는 곳만 빛난다
  if (uNight > .5) { float stir = foam * foam * .62 + tip * .5 + lace * cell * cell * .55 + smoothstep(.62, .9, cell) * smoothstep(7., .5, d) * .13; float spark = pow(texture2D(tNoise, vUv * vec2(1.7, 1.3)).b, 6.) * 5.; c += vec3(.02, .52, 1.05) * stir * (.24 + spark * 1.2) + vec3(.0, .30, .55) * smoothstep(3.2, .2, distance(vP, uBoard.xyz)) * (cell * cell) * .9; }
  // 배럴 안: 빛은 출구에서만 들어온다
  float deepIn = smoothstep(-.5, -6.5, d) * step(vV, 9.) * smoothstep(1.9, 2.4, vV); c *= 1. - deepIn * .42;
  c = mix(c, uHorizon * .92 + uGlow * pow(max(dot(-V, uSun), 0.), 5.) * .35, 1. - exp(-pow(far / 210., 1.6)));
  gl_FragColor = vec4(c, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

/** 파도와 그 주변 바다. 판정과 같은 표를 정점 셰이더가 읽는다. */
export class Water {
  readonly group = new THREE.Group();
  readonly uniforms: Uniforms;
  private line = new Uint16Array(WINDOW * 4);
  private lineTexture: THREE.DataTexture;
  private local: Local = { d: 0, height: 0, hollow: 0 };

  constructor(shared: Uniforms) {
    const half = new Uint16Array(TABLE.length); for (let i = 0; i < half.length; i++) half[i] = THREE.DataUtils.toHalfFloat(TABLE[i]);
    const shape = new THREE.DataTexture(half, COLS, ROWS, THREE.RGBAFormat, THREE.HalfFloatType); shape.magFilter = shape.minFilter = THREE.LinearFilter; shape.needsUpdate = true;
    this.lineTexture = new THREE.DataTexture(this.line, WINDOW, 1, THREE.RGBAFormat, THREE.HalfFloatType); this.lineTexture.magFilter = this.lineTexture.minFilter = THREE.LinearFilter;
    this.uniforms = { ...shared, tShape: { value: shape }, tLine: { value: this.lineTexture }, uOrigin: { value: 0 }, uLineX: { value: 0 }, uEye: { value: new THREE.Vector3() }, uBoard: { value: new THREE.Vector4(0, -99, 0, 1) }, uInside: { value: 0 } };
    const xs: number[] = []; for (let x = START + 2; x < 92;) { xs.push(x); const a = Math.abs(x - 3); x += a < 12 ? .30 : a < 22 ? .55 : a < 40 ? 1.2 : 3; }
    // 마루와 입술에 점을 몰아 준다
    const vs: number[] = []; for (let i = 0; i <= 14; i++) { const n = [2, 3, 5, 6, 6, 6, 6, 7, 7, 7, 6, 4, 3, 2][i]; for (let k = 0; k < (n ?? 1); k++) vs.push((i + k / (n ?? 1)) / 14); }
    const grid = new Float32Array(xs.length * vs.length * 2), arc = new Float32Array(xs.length * vs.length), index: number[] = [], C = vs.length;
    xs.forEach((x, i) => vs.forEach((v, j) => { const n = i * C + j; grid[n * 2] = x; grid[n * 2 + 1] = Math.min(1, v); const u = Math.min(1, v) * (ROWS - 1), k = Math.min(ROWS - 2, Math.floor(u)); arc[n] = ARC[k] + (ARC[k + 1] - ARC[k]) * (u - k); if (i && j) index.push(n - C - 1, n - 1, n - C, n - C, n - 1, n); }));
    const g = new THREE.BufferGeometry(); g.setAttribute('grid', new THREE.BufferAttribute(grid, 2)); g.setAttribute('arc', new THREE.BufferAttribute(arc, 1)); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(arc.length * 3), 3)); g.setIndex(index);
    const material = new THREE.ShaderMaterial({ uniforms: this.uniforms, vertexShader: VERTEX, fragmentShader: FRAGMENT, side: THREE.DoubleSide }), wave = new THREE.Mesh(g, material); wave.frustumCulled = false;
    // 멀리까지 이어지는 바다
    const flat = new THREE.Mesh(new THREE.PlaneGeometry(1300, 1300, 1, 1).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ uniforms: this.uniforms, side: THREE.DoubleSide, fragmentShader: FRAGMENT, vertexShader: `uniform float uOrigin, uTime; varying vec3 vP, vN; varying vec4 vL; varying vec2 vUv; varying float vV, vChurn;
      void main(){ vec3 p = position; p.y = -.22; vP = p; vN = vec3(0., 1., 0.); vL = vec4(24., 1., 0., 0.); vUv = vec2(p.x + uOrigin, -p.z - uTime * 6.2); vV = 1.; vChurn = 0.; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }` })); flat.frustumCulled = false; flat.renderOrder = 1;
    this.group.add(wave, flat);
  }
  /** origin: 화면의 원점이 되는 파도 위 자리 x */
  update(wave: Wave, time: number, origin: number, eye: THREE.Vector3): void {
    const start = Math.floor((origin + START) / Wave.STEP) * Wave.STEP, l = this.local, h = THREE.DataUtils.toHalfFloat;
    for (let i = 0; i < WINDOW; i++) { wave.at(start + i * Wave.STEP, time, l); const n = i * 4; this.line[n] = h(Math.max(-60, Math.min(60, l.d))); this.line[n + 1] = h(l.height); this.line[n + 2] = h(l.hollow); this.line[n + 3] = 0; }
    this.lineTexture.needsUpdate = true; this.uniforms.uOrigin.value = origin; this.uniforms.uLineX.value = start; this.uniforms.uEye.value.copy(eye);
  }
}
