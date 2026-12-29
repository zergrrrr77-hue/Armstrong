import * as THREE from 'three';
import { SUN } from './atmosphere.ts';

/** 효과들이 함께 쓰는 값 */
export const shared = { time: { value: 0 }, phase: { value: 0 }, wind: { value: 1 }, sunColor: { value: new THREE.Color() } };
const rand = (() => { let s = 5; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
type V3 = [number, number, number];

const NOISE = /* glsl */`
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
float fb(vec2 p){ return vn(p)*0.5 + vn(p*2.03+7.1)*0.27 + vn(p*4.1+3.3)*0.15 + vn(p*8.3)*0.08; }`;

/** 화로 불꽃: 카메라를 보는 세로 판 하나에 두 겹의 혀를 그린다. */
export function flames(at: V3[]): THREE.InstancedMesh {
  const g = new THREE.PlaneGeometry(1.5, 2.3).translate(0, 0.93, 0);
  g.setAttribute('seed', new THREE.InstancedBufferAttribute(Float32Array.from(at, (_, i) => i * 7.31 + 1), 1));
  const m = new THREE.ShaderMaterial({
    uniforms: { time: shared.time, phase: shared.phase }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    vertexShader: `attribute float seed; varying vec2 vUv; varying float vSeed; varying float vD; uniform float phase;
void main(){ vUv = uv; vSeed = seed; vec3 o = instanceMatrix[3].xyz; vec3 to = cameraPosition - o; vec2 f = normalize(to.xz); vec3 p = position * (1.0 + 0.28 * phase);
  vec4 mv = viewMatrix * vec4(o + vec3(f.y, 0, -f.x) * p.x + vec3(0, p.y, 0) + vec3(f.x, 0, f.y) * 0.1, 1.0); vD = -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying vec2 vUv; varying float vSeed; varying float vD; uniform float time, phase; ${NOISE}
float tongue(vec2 uv, float t, float s, float w){
  float y = uv.y, k = y * y; vec2 q = vec2(uv.x * 3.2, y * 2.3 - t * 2.1) + s;
  float x = uv.x + (fb(q) - 0.5) * 0.85 * smoothstep(0.02, 0.8, y) + sin(t * 1.7 + s + y * 3.0) * 0.07 * y;
  float n = fb(vec2(x * 4.5, y * 3.0 - t * 2.9) + s * 3.1);
  float body = 1.0 - abs(x) / max(w * (1.0 - y * 0.82) * smoothstep(-0.12, 0.16, y), 0.02);
  return smoothstep(0.0, 0.55, body - k * 0.35 - (1.0 - n) * (0.35 + y * 1.35) + 0.32) * step(y, 1.1);
}
void main(){
  vec2 uv = vec2((vUv.x - 0.5) * 2.0, vUv.y * 1.06 - 0.03); float t = time * (1.0 + 0.25 * phase) + vSeed;
  float a = tongue(uv, t, vSeed, 0.62), b = tongue(vec2(uv.x * 1.25 + 0.1, uv.y * 1.35), t * 1.18 + 4.0, vSeed + 9.0, 0.5);
  float edge = smoothstep(1.0, 0.7, abs(uv.x)) * smoothstep(1.0, 0.8, uv.y) * smoothstep(0.0, 0.05, uv.y);
  float heat = (a * 0.62 + b * 0.75) * edge;
  vec3 c = mix(vec3(0.9, 0.10, 0.012), vec3(1.0, 0.36, 0.06), smoothstep(0.15, 0.75, heat)); c = mix(c, vec3(1.0, 0.72, 0.30), smoothstep(0.75, 1.3, heat) * (1.0 - uv.y));
  c *= heat * mix(1.6, 5.0, smoothstep(0.1, 1.2, heat)) * (1.0 + 0.35 * phase);
  c += vec3(1.0, 0.32, 0.07) * 0.10 * exp(-dot(uv - vec2(0, 0.3), uv - vec2(0, 0.3)) * 5.0) * smoothstep(1.0, 0.5, max(abs(uv.x), abs(uv.y * 2.0 - 1.0)));
  gl_FragColor = vec4(c * exp(-vD * 0.006), 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}` });
  const mesh = new THREE.InstancedMesh(g, m, at.length); at.forEach((p, i) => mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(...p))); mesh.frustumCulled = false; mesh.renderOrder = 6; mesh.name = 'flames'; return mesh;
}

/** 불씨. 절반은 화로에서, 나머지는 바깥 폐허에서 피어오른다. */
export function embers(count: number, fires: V3[]): THREE.Points {
  const g = new THREE.BufferGeometry(), p = new Float32Array(count * 3), s = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    if (i % 2) { const f = fires[i % fires.length], a = rand() * 6.28, r = rand() * 0.35; p.set([f[0] + Math.sin(a) * r, f[1] + 0.1, f[2] + Math.cos(a) * r], i * 3); }
    else { const a = rand() * 6.28, r = 15 + rand() * 17; p.set([Math.sin(a) * r, 0.05, Math.cos(a) * r], i * 3); }
    s.set([rand(), rand(), rand(), rand()], i * 4);
  }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('seed', new THREE.BufferAttribute(s, 4));
  const m = new THREE.ShaderMaterial({ uniforms: { time: shared.time, phase: shared.phase, px: { value: 1000 } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `attribute vec4 seed; uniform float time, phase, px; varying float vA; varying float vK;
void main(){
  float life = 3.0 + seed.x * 5.0, t = fract(time / life + seed.y), age = t * life, up = (0.7 + seed.z * 1.3) * (1.0 + 0.5 * phase);
  vec3 p = position; p.y += age * up; float w = age * 0.55 + 0.1;
  p.x += sin(time * (0.7 + seed.w) + seed.x * 40.0) * 0.28 * w + age * 0.28; p.z += cos(time * (0.9 + seed.z) + seed.w * 40.0) * 0.28 * w - age * 0.12;
  vec4 mv = viewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv;
  float on = step(seed.w, mix(0.30, 1.0, phase)); float size = (0.012 + 0.018 * seed.z) * px / max(-mv.z, 0.4);
  vA = on * smoothstep(0.0, 0.06, t) * smoothstep(1.0, 0.45, t) * (0.65 + 0.35 * sin(time * 17.0 + seed.y * 90.0)) * smoothstep(0.6, 2.2, -mv.z) * min(1.0, size / 1.6); vK = seed.z;
  gl_PointSize = on * clamp(size, 1.6, 14.0);
}`,
    fragmentShader: `varying float vA; varying float vK; void main(){ float d = length(gl_PointCoord - 0.5) * 2.0; float a = smoothstep(1.0, 0.15, d) * vA; gl_FragColor = vec4(mix(vec3(1.0, 0.22, 0.04), vec3(1.0, 0.48, 0.14), vK) * a * 6.0, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}` });
  const o = new THREE.Points(g, m); o.frustumCulled = false; o.renderOrder = 7; o.name = 'embers'; return o;
}

/** 카메라 주위 상자 안에서 되풀이되는 재 */
export function ashfall(count: number): THREE.Points {
  const g = new THREE.BufferGeometry(), p = new Float32Array(count * 3), s = new Float32Array(count * 2);
  for (let i = 0; i < count; i++) { p.set([rand(), rand(), rand()], i * 3); s.set([rand(), rand()], i * 2); }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('seed', new THREE.BufferAttribute(s, 2));
  const m = new THREE.ShaderMaterial({ uniforms: { time: shared.time, phase: shared.phase, px: { value: 1000 }, sunColor: shared.sunColor }, transparent: true, depthWrite: false,
    vertexShader: `attribute vec2 seed; uniform float time, px; varying float vA; varying float vS; varying float vR;
void main(){
  vec3 box = vec3(30.0, 13.0, 30.0), v = vec3(0.42, -0.38 - 0.35 * seed.x, -0.2);
  vec3 q = position * box + v * time + vec3(sin(time * 0.8 + seed.y * 30.0), 0.0, cos(time * 0.7 + seed.x * 30.0)) * 0.35;
  vec3 c = vec3(cameraPosition.x, 5.5, cameraPosition.z); vec3 p = mod(q - c + box * 0.5, box) + c - box * 0.5;
  vec4 mv = viewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv; float size = (0.013 + 0.022 * seed.x * seed.x) * px / max(-mv.z, 0.5);
  vS = pow(max(dot(normalize(p - cameraPosition), vec3(${SUN.x.toFixed(4)}, ${SUN.y.toFixed(4)}, ${SUN.z.toFixed(4)})), 0.0), 6.0); vR = seed.y * 6.28 + time * (seed.x - 0.5) * 3.0;
  vA = smoothstep(0.9, 3.5, -mv.z) * smoothstep(16.0, 8.0, -mv.z) * smoothstep(-0.2, 0.3, p.y) * min(1.0, size / 2.0); gl_PointSize = clamp(size, 2.0, 11.0);
}`,
    fragmentShader: `varying float vA; varying float vS; varying float vR; uniform vec3 sunColor; void main(){ vec2 q = gl_PointCoord - 0.5; float c = cos(vR), s = sin(vR); q = mat2(c, -s, s, c) * q; q.y *= 1.9; float a = smoothstep(0.5, 0.28, length(q)) * vA * 0.62;
  gl_FragColor = vec4(vec3(0.20, 0.205, 0.215) + sunColor * vS * 0.16, a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}` });
  const o = new THREE.Points(g, m); o.frustumCulled = false; o.renderOrder = 5; o.name = 'ash'; return o;
}

/** 먼 폐허에서 오르는 연기 기둥 */
export function smoke(at: [number, number, number, number, number][], haze: THREE.Color): THREE.InstancedMesh {
  const g = new THREE.PlaneGeometry(1, 1).translate(0, 0.5, 0);
  g.setAttribute('seed', new THREE.InstancedBufferAttribute(Float32Array.from(at, (_, i) => i * 3.7 + 0.4), 1));
  const m = new THREE.ShaderMaterial({ uniforms: { time: shared.time, phase: shared.phase, haze: { value: haze } }, transparent: true, depthWrite: false, side: THREE.DoubleSide,
    vertexShader: `attribute float seed; varying vec2 vUv; varying float vSeed, vS; void main(){ vUv = uv; vSeed = seed; vec3 o = instanceMatrix[3].xyz; vec2 sz = vec2(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz)); vec2 f = normalize(cameraPosition.xz - o.xz);
  vec3 p = o + vec3(f.y, 0, -f.x) * position.x * sz.x + vec3(0, position.y * sz.y, 0); vS = pow(max(dot(normalize(p - cameraPosition), vec3(${SUN.x.toFixed(4)}, ${SUN.y.toFixed(4)}, ${SUN.z.toFixed(4)})), 0.0), 5.0); gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0); }`,
    fragmentShader: `varying vec2 vUv; varying float vSeed, vS; uniform float time, phase; uniform vec3 haze; ${NOISE}
void main(){ float y = vUv.y, t = time * 0.035, x = (vUv.x - 0.5) * 2.0, c0 = y * y * 0.55 - 0.2 + (vn(vec2(y * 2.2 - t * 3.0, vSeed)) - 0.5) * 0.45 * y, w = 0.07 + 0.42 * y;
  float n = fb(vec2((x - c0) * 2.2 + vSeed, y * 3.4 - t * 5.0) + 0.35 * vn(vec2(x * 5.0, y * 7.0 - t * 9.0))); float q = (x - c0) / w;
  float a = exp(-q * q * 2.2) * smoothstep(0.30, 0.78, n + 0.1) * smoothstep(0.0, 0.1, y) * smoothstep(1.0, 0.35, y) * smoothstep(1.0, 0.75, abs(x));
  vec3 c = haze * mix(vec3(0.55), vec3(1.7, 1.15, 0.8), vS) + vec3(0.55, 0.13, 0.03) * exp(-y * 9.0) * (0.35 + phase);
  gl_FragColor = vec4(c, a * 0.45);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}` });
  const o = new THREE.InstancedMesh(g, m, at.length); at.forEach(([x, y, z, w, h], i) => o.setMatrixAt(i, new THREE.Matrix4().makeScale(w, h, 1).setPosition(x, y, z))); o.frustumCulled = false; o.renderOrder = 3; o.name = 'smoke'; return o;
}

/** 찢어지고 그을린 천. 무늬는 부러진 칼과 고리 */
function clothTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas'); c.width = 512; c.height = 1280; const g = c.getContext('2d')!;
  g.fillStyle = '#4a1716'; g.fillRect(0, 0, 512, 1280);
  g.strokeStyle = '#8a744c'; g.lineWidth = 9; g.strokeRect(34, -20, 444, 1230); g.lineWidth = 3; g.strokeRect(52, -20, 408, 1212);
  g.save(); g.translate(256, 430); g.lineWidth = 15; g.beginPath(); g.arc(0, 0, 118, 0.5, 5.9); g.stroke(); g.lineWidth = 5; g.beginPath(); g.arc(0, 0, 92, 0.2, 5.4); g.stroke();
  g.fillStyle = '#9a835a'; g.beginPath(); g.moveTo(-13, -215); g.lineTo(13, -190); g.lineTo(12, 60); g.lineTo(-4, 96); g.lineTo(-13, 70); g.fill(); g.fillRect(-62, -122, 124, 15); g.fillRect(-7, -262, 14, 50); g.restore();
  for (let i = 0; i < 2600; i++) { g.fillStyle = `rgba(${rand() < 0.5 ? '0,0,0' : '120,90,70'},${rand() * 0.07})`; const w = rand() * 90; g.fillRect(rand() * 512 - 20, rand() * 1280, w, 1 + rand() * 3); g.fillRect(rand() * 512, rand() * 1280 - 20, 1 + rand() * 3, w); }
  const soot = g.createLinearGradient(0, 500, 0, 1280); soot.addColorStop(0, 'rgba(12,9,8,0)'); soot.addColorStop(1, 'rgba(12,9,8,.88)'); g.fillStyle = soot; g.fillRect(0, 0, 512, 1280);
  g.globalCompositeOperation = 'destination-out'; g.fillStyle = '#000';
  g.beginPath(); g.moveTo(0, 1280); let x = 0; while (x < 512) { const d = 12 + rand() * 40; g.lineTo(x, 1000 + 160 * Math.sin(x * 0.011 + 1) + rand() * 100); x += d; g.lineTo(x - d * 0.4, 1180 + rand() * 60); } g.lineTo(512, 1280); g.fill();
  for (let i = 0; i < 9; i++) { const X = 40 + rand() * 430, Y = 560 + rand() * 560, r = 8 + rand() * 32; g.beginPath(); for (let k = 0; k < 11; k++) { const a = k / 11 * 6.28, q = r * (0.5 + rand() * 0.8); g.lineTo(X + Math.cos(a) * q * 0.7, Y + Math.sin(a) * q * 1.7); } g.fill(); }
  for (const s of [0, 512]) { g.beginPath(); g.moveTo(s, 200); for (let y = 200; y < 1280; y += 28) g.lineTo(s + (s ? -1 : 1) * rand() * (4 + y * 0.022), y); g.lineTo(s, 1280); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
export type Banner = [x: number, y: number, z: number, yaw: number, width: number, height: number, seed: number];
export function banners(list: Banner[]): THREE.InstancedMesh {
  const g = new THREE.PlaneGeometry(1, 1, 8, 22).translate(0, -0.5, 0);
  g.setAttribute('wave', new THREE.InstancedBufferAttribute(Float32Array.from(list.flatMap(b => [b[4], b[5], b[6] * 9])), 3));
  const m = new THREE.MeshStandardMaterial({ map: clothTexture(), side: THREE.DoubleSide, alphaTest: 0.5, roughness: 0.92, color: 0xb8a8a0 });
  m.onBeforeCompile = s => {
    s.uniforms.time = shared.time; s.uniforms.phase = shared.phase; s.uniforms.sunColor = shared.sunColor;
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nattribute vec3 wave; uniform float time, phase;
float bw(vec2 p, float s){ float k = p.y * p.y, t = time * (1.0 + 0.3 * phase); return k * (0.28 + 0.34 * sin(t * 0.7 + s) * 0.6 + 0.2 * sin(t * 1.3 + s * 2.0)) + p.y * (0.085 * sin(p.y * 7.0 - t * 3.1 + p.x * 1.8 + s) + 0.05 * sin(p.x * 6.0 + t * 2.2 + p.y * 3.0 + s)); }`)
      .replace('#include <beginnormal_vertex>', `vec2 bp = vec2(position.x, -position.y); float b0 = bw(bp, wave.z), bx = bw(bp + vec2(0.04, 0.0), wave.z), by = bw(bp + vec2(0.0, 0.04), wave.z);
vec3 objectNormal = normalize(vec3(-(bx - b0) / 0.04 / wave.x, (by - b0) / 0.04 / wave.y, 1.0));`)
      .replace('#include <begin_vertex>', 'vec3 transformed = vec3(position.xy * wave.xy, b0 * wave.y * 0.42);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 sunColor;')
      .replace('#include <opaque_fragment>', `outgoingLight += diffuseColor.rgb * sunColor * 0.22 * pow(max(dot(normalize(-vViewPosition), (viewMatrix * vec4(${SUN.x.toFixed(4)}, ${SUN.y.toFixed(4)}, ${SUN.z.toFixed(4)}, 0.0)).xyz), 0.0), 2.0);\n#include <opaque_fragment>`);
  };
  const o = new THREE.InstancedMesh(g, m, list.length); list.forEach((b, i) => o.setMatrixAt(i, new THREE.Matrix4().makeRotationY(b[3]).setPosition(b[0], b[1], b[2]))); o.frustumCulled = false; o.receiveShadow = true; o.name = 'banners'; return o;
}

/** 마른 풀. 여덟 구역으로 나눠 화면 밖 구역은 그리지 않는다. */
export function grass(total: number, height: (x: number, z: number) => number, noise: (x: number, z: number) => number): THREE.InstancedMesh[] {
  const blades = 5, P: number[] = [], N: number[] = [], H: number[] = [], I: number[] = [];
  for (let b = 0; b < blades; b++) {
    const a = b / blades * 6.28 + rand(), r = rand() * 0.09, h = 0.6 + rand() * 0.4, lean = 0.12 + rand() * 0.34, w = 0.0055 + rand() * 0.005, k = P.length / 3, dx = Math.sin(a), dz = Math.cos(a);
    for (const [t, side] of [[0, -1], [0, 1], [0.55, -1], [0.55, 1], [1, 0]]) { const o = r + lean * t * t, ww = w * (1 - t * 0.35); P.push(dx * o + dz * side * ww, h * t * (1 - 0.18 * t * lean), dz * o - dx * side * ww); N.push(dx * 0.35, 0.9, dz * 0.35); H.push(t); }
    I.push(k, k + 1, k + 2, k + 1, k + 3, k + 2, k + 2, k + 3, k + 4);
  }
  const m = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 1, envMapIntensity: 0.8 });
  m.onBeforeCompile = s => {
    s.uniforms.time = shared.time; s.uniforms.sunColor = shared.sunColor;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float tall; varying float vT; varying float vV; uniform float time;')
      .replace('#include <project_vertex>', `vT = tall; vV = instanceMatrix[3].x * 1.7 + instanceMatrix[3].z * 2.3; vec4 wp = instanceMatrix * vec4(transformed, 1.0); float gw = sin(time * 1.6 + wp.x * 0.55 + wp.z * 0.35) * 0.6 + sin(time * 3.7 + wp.x * 1.9) * 0.25 + 0.55; wp.xz += vec2(0.95, -0.35) * gw * tall * tall * 0.24 * length(instanceMatrix[1].xyz);
vec4 mvPosition = viewMatrix * modelMatrix * wp; gl_Position = projectionMatrix * mvPosition;`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vT; varying float vV; uniform vec3 sunColor;')
      .replace('#include <color_fragment>', 'float gv = fract(sin(floor(vV * 3.0) * 12.9) * 4375.5); diffuseColor.rgb = mix(vec3(0.035, 0.032, 0.026), mix(vec3(0.17, 0.145, 0.095), vec3(0.115, 0.12, 0.075), gv), smoothstep(0.0, 0.8, vT));')
      .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0; vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal;')
      .replace('#include <opaque_fragment>', `outgoingLight += diffuseColor.rgb * sunColor * vT * (0.12 + 0.5 * pow(max(dot(normalize(-vViewPosition), (viewMatrix * vec4(${SUN.x.toFixed(4)}, ${SUN.y.toFixed(4)}, ${SUN.z.toFixed(4)}, 0.0)).xyz), 0.0), 3.0));\n#include <opaque_fragment>`);
  };
  const base = new THREE.BufferGeometry(); base.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); base.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); base.setAttribute('tall', new THREE.Float32BufferAttribute(H, 1)); base.setIndex(I);
  const cells: THREE.Matrix4[][] = Array.from({ length: 8 }, () => []); const q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
  for (let i = 0, tries = 0; i < total && tries < total * 12; tries++) {
    const a = rand() * 6.2832, r = Math.sqrt(121 + rand() * (35 * 35 - 121)), x = Math.sin(a) * r, z = Math.cos(a) * r, n = noise(x, z);
    // 안쪽은 줄눈에 드문드문, 바깥은 무리 지어
    const joint = r < 14.6; if (joint ? n < 0.62 - (r - 11) * 0.03 || rand() < 0.55 : n < 0.42 + (r < 17.5 ? 0.06 : 0)) continue;
    const h = joint ? 0.05 + rand() * 0.06 : (0.16 + rand() * 0.42) * (0.6 + n * 0.8) * (r < 19 ? 0.7 : 1), w = Math.max(0.25, h * 1.5);
    cells[Math.min(7, Math.floor(a / 6.2832 * 8))].push(new THREE.Matrix4().compose(new THREE.Vector3(x, height(x, z) - 0.015, z), q.setFromAxisAngle(up, rand() * 6.28).clone(), new THREE.Vector3(w, h, w))); i++;
  }
  return cells.map((c, i) => { const o = new THREE.InstancedMesh(base, m, c.length); c.forEach((x, k) => o.setMatrixAt(k, x)); o.computeBoundingSphere(); o.receiveShadow = true; o.name = 'grass' + i; o.userData.full = c.length; return o; });
}
