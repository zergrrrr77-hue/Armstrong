import * as THREE from 'three';
import type { Spot } from './contracts.ts';

/** 장소의 빛과 색. 모두 선형 색 공간 */
export interface Look {
  sun: THREE.Vector3; sunColor: THREE.Color; zenith: THREE.Color; horizon: THREE.Color; glow: THREE.Color; cloud: THREE.Color;
  deep: THREE.Color; mid: THREE.Color; lip: THREE.Color; foam: THREE.Color; land: THREE.Color; exposure: number; night: number; ridge: number; clouds: number;
}
const c = (r: number, g: number, b: number) => new THREE.Color(r, g, b), dir = (az: number, el: number) => new THREE.Vector3(Math.cos(el) * Math.cos(az), Math.sin(el), Math.cos(el) * Math.sin(az));
export const LOOKS: Record<Spot, Look> = {
  // 해가 파도 뒤 앞쪽에 낮게 떠 얇은 입술을 뚫고 들어온다
  dawn: { sun: dir(-.42, .15), sunColor: c(5.2, 2.7, 1.2), zenith: c(.10, .20, .42), horizon: c(1.05, .56, .36), glow: c(1.5, .62, .22), cloud: c(1.1, .55, .45), deep: c(.006, .045, .075), mid: c(.02, .17, .20), lip: c(.42, .56, .30), foam: c(1.0, .80, .70), land: c(.12, .10, .15), exposure: 1.02, night: 0, ridge: .085, clouds: .62 },
  noon: { sun: dir(-.75, .82), sunColor: c(4.6, 4.2, 3.6), zenith: c(.045, .20, .62), horizon: c(.42, .72, .95), glow: c(.6, .6, .5), cloud: c(1.3, 1.32, 1.35), deep: c(.0, .075, .15), mid: c(.0, .32, .36), lip: c(.10, .85, .70), foam: c(1.15, 1.2, 1.22), land: c(.035, .13, .07), exposure: .92, night: 0, ridge: .17, clouds: .5 },
  night: { sun: dir(-.35, .42), sunColor: c(.62, .78, 1.15), zenith: c(.004, .008, .028), horizon: c(.020, .048, .095), glow: c(.05, .08, .14), cloud: c(.035, .05, .085), deep: c(.001, .005, .014), mid: c(.002, .022, .042), lip: c(.01, .16, .24), foam: c(.085, .15, .22), land: c(.003, .006, .012), exposure: 1.35, night: 1, ridge: .12, clouds: .45 },
};

/** 이음매 없는 잡음. R 큰 덩어리, G 거품 세포, B 잔물결 높이, A 결이 긴 줄무늬 */
export function noise(size = 256): THREE.DataTexture {
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, S = size;
  const value = (nx: number, ny: number) => { const g = Float32Array.from({ length: nx * ny }, rnd); return (x: number, y: number) => { const X = x * nx, Y = y * ny, i = Math.floor(X), j = Math.floor(Y); let a = X - i, b = Y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b); const at = (p: number, q: number) => g[(q % ny) * nx + p % nx]; return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b; }; };
  const fbm = (nx: number, ny: number, o: number) => { const l = Array.from({ length: o }, (_, k) => value(nx << k, ny << k)); return (x: number, y: number) => { let s = 0, w = 0; l.forEach((f, k) => { s += f(x, y) / 2 ** k; w += 1 / 2 ** k; }); return s / w; }; };
  const cells = (n: number) => { const p = Array.from({ length: n * n }, () => [rnd(), rnd()]); return (x: number, y: number) => { const X = x * n, Y = y * n, i = Math.floor(X), j = Math.floor(Y); let a = 9, b = 9; for (let q = -1; q < 2; q++) for (let r = -1; r < 2; r++) { const o = p[((j + q + n) % n) * n + (i + r + n) % n], d = Math.hypot(i + r + o[0] - X, j + q + o[1] - Y); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return b - a; }; };
  const big = fbm(4, 4, 5), wa = fbm(8, 8, 3), wb = fbm(8, 8, 3), c1 = cells(7), c2 = cells(17), rip = fbm(9, 9, 4), streak = fbm(26, 3, 3), d = new Uint8Array(S * S * 4);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const u = x / S, v = y / S, n = (y * S + x) * 4, wx = (u + (wa(u, v) - .5) * .12 + 1) % 1, wy = (v + (wb(u, v) - .5) * .12 + 1) % 1;
    d[n] = big(u, v) * 255; d[n + 1] = Math.min(1, Math.max(0, 1 - c1(wx, wy) * 1.5) * .62 + Math.max(0, 1 - c2(wx, wy) * 1.7) * .38) * 255; d[n + 2] = rip(u, v) * 255; d[n + 3] = streak(u, v) * 255; }
  const t = new THREE.DataTexture(d, S, S); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}

export type Uniforms = Record<string, THREE.IUniform>;
/** 하늘, 물, 물보라가 함께 쓰는 값 */
export function skyUniforms(tex: THREE.Texture): Uniforms {
  return { tNoise: { value: tex }, uTime: { value: 0 }, uSun: { value: new THREE.Vector3() }, uSunColor: { value: new THREE.Color() }, uZenith: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uGlow: { value: new THREE.Color() }, uCloud: { value: new THREE.Color() }, uLand: { value: new THREE.Color() }, uNight: { value: 0 }, uRidge: { value: 0 }, uClouds: { value: 0 },
    uDeep: { value: new THREE.Color() }, uMid: { value: new THREE.Color() }, uLip: { value: new THREE.Color() }, uFoam: { value: new THREE.Color() } };
}
export function applyLook(u: Uniforms, l: Look): void {
  u.uSun.value.copy(l.sun); u.uSunColor.value.copy(l.sunColor); u.uZenith.value.copy(l.zenith); u.uHorizon.value.copy(l.horizon); u.uGlow.value.copy(l.glow); u.uCloud.value.copy(l.cloud); u.uLand.value.copy(l.land); u.uNight.value = l.night; u.uRidge.value = l.ridge; u.uClouds.value = l.clouds;
  u.uDeep.value.copy(l.deep); u.uMid.value.copy(l.mid); u.uLip.value.copy(l.lip); u.uFoam.value.copy(l.foam);
}
export const SKY = /* glsl */`
uniform highp sampler2D tNoise; uniform highp float uTime; uniform vec3 uSun, uSunColor, uZenith, uHorizon, uGlow, uCloud, uLand; uniform float uNight, uRidge, uClouds;
vec3 skyBase(vec3 d){
  float h = max(d.y, 0.); vec3 c = mix(uHorizon, uZenith, 1. - exp(-h * 4.2)); float s = max(dot(d, uSun), 0.);
  return c + uGlow * (pow(s, 6.) * .45 + pow(s, 40.) * .8) * exp(-h * 1.6);
}
`;
export const SKY_FRAGMENT = /* glsl */`
precision highp float; varying vec3 vDir; ${SKY}
float ridge(float a, float k){ return texture2D(tNoise, vec2(a * k, .37 * k)).r; }
void main(){
  vec3 d = normalize(vDir), c = skyBase(d); float s = max(dot(d, uSun), 0.);
  vec2 q = d.xz / (d.y + .16); float n = texture2D(tNoise, q * .11 + uTime * .0011).r * .65 + texture2D(tNoise, q * vec2(.31, .37) - uTime * .0016).r * .35;
  float cloud = smoothstep(uClouds - .02, uClouds + .20, n) * smoothstep(.015, .16, d.y), lit = smoothstep(uClouds + .28, uClouds - .02, n);
  c = mix(c, uCloud * (.45 + .75 * lit) + uGlow * pow(s, 5.) * 1.1, cloud * .82);
  if (uNight > .5) { vec2 g = vec2(atan(d.z, d.x) * 34., asin(clamp(d.y, -1., 1.)) * 34.), i = floor(g); vec3 r = fract(sin(vec3(dot(i, vec2(127.1, 311.7)), dot(i, vec2(269.5, 183.3)), dot(i, vec2(419.2, 371.9)))) * 43758.5453); float st = smoothstep(.085, .0, length(fract(g) - .2 - .6 * r.xy)) * step(.62, r.z);
    c += vec3(.75, .88, 1.1) * st * (.65 + .35 * sin(uTime * 2. + r.x * 50.)) * (1. - cloud) * smoothstep(.03, .3, d.y); float band = exp(-pow((d.y - .55 - d.z * .4) * 3.2, 2.)); c += vec3(.018, .026, .050) * band * (.4 + n); }
  float disc = smoothstep(uNight > .5 ? .99925 : .99945, uNight > .5 ? .99945 : .99975, s); c += uSunColor * disc * (uNight > .5 ? 2.2 : 5.) * (1. - cloud * .7); c += uSunColor * (pow(s, 380.) * .55 + pow(s, 60.) * .05);
  // 먼 산: 뒤에서 앞으로 세 겹
  float a = atan(d.z, d.x) / 6.2831853; for (int k = 0; k < 3; k++) { float f = float(k), m = .35 + .65 * smoothstep(-.02, .16, a + f * .015) * smoothstep(.42, .22, a), top = uRidge * m * (1.25 - f * .38) * max(0., (ridge(a + f * .31, 3. + f) - .36) * 2.5 + (ridge(a + f * .17, 11. + f * 4.) - .5) * .42 + .10);
    float e = smoothstep(top + .0016, top - .0016, d.y); vec3 haze = mix(uHorizon * .8 + uGlow * pow(s, 4.) * .3, uLand, .34 + f * .28); haze *= .82 + .36 * texture2D(tNoise, vec2(a * 40., d.y * 22.)).r; c = mix(c, haze, e * step(0., top)); }
  if (uNight > .5) { vec2 g = vec2(a * 620., d.y * 420.), i = floor(g); float r = fract(sin(dot(i, vec2(12.98, 78.23))) * 43758.5); c += vec3(1.5, .8, .3) * step(.93, r) * smoothstep(.45, .1, length(fract(g) - .5)) * smoothstep(.0, .004, d.y) * smoothstep(.024, .008, d.y) * smoothstep(.03, .07, a) * smoothstep(.30, .22, a); }
  gl_FragColor = vec4(c, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;
export function sky(u: Uniforms): THREE.Mesh {
  const m = new THREE.Mesh(new THREE.SphereGeometry(600, 32, 20), new THREE.ShaderMaterial({ uniforms: u, side: THREE.BackSide, depthWrite: false, vertexShader: 'varying vec3 vDir; void main(){ vDir = position; vec4 p = projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }', fragmentShader: SKY_FRAGMENT }));
  m.frustumCulled = false; m.renderOrder = -5; return m;
}
