import * as THREE from 'three';
import { SUN } from './atmosphere.ts';

const SUN_GLSL = `vec3(${SUN.toArray().map(v => v.toFixed(5)).join(', ')})`;

/** 넓은 얼룩, 재, 그을음에 쓰는 이음매 없는 잡음. r 큰 무늬, g 중간, b 잔무늬 */
export function noiseTexture(size = 256): THREE.DataTexture {
  const d = new Uint8Array(size * size * 4); let seed = 11;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const layer = (n: number) => { const g = Float32Array.from({ length: n * n }, rnd); return (x: number, y: number) => {
    const X = x * n, Y = y * n, i = Math.floor(X), j = Math.floor(Y); let a = X - i, b = Y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b);
    const at = (p: number, q: number) => g[(q % n) * n + p % n]; return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b; }; };
  const make = (n: number) => { const l = [layer(n), layer(n * 2), layer(n * 4), layer(n * 8)]; return (x: number, y: number) => (l[0](x, y) * 8 + l[1](x, y) * 4 + l[2](x, y) * 2 + l[3](x, y)) / 15; };
  const f = [make(4), make(8), make(16), make(5)];
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) for (let c = 0; c < 4; c++) d[(y * size + x) * 4 + c] = f[c](x / size, y / size) * 255;
  const t = new THREE.DataTexture(d, size, size); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.needsUpdate = true; return t;
}

type Kind = 'stone' | 'paving' | 'ground' | 'other';
/** 정점 색의 알파에 담은 AO, 위를 보는 면에 쌓인 재, 넓은 얼룩을 더한다. */
export function weather(m: THREE.MeshStandardMaterial, noise: THREE.Texture, kind: Kind): void {
  m.vertexColors = true;
  m.color.multiplyScalar(1.25); // 정점 색은 0.8배로 저장돼 있다
  m.customProgramCacheKey = () => 'arena-' + kind;
  m.onBeforeCompile = s => {
    s.uniforms.arenaNoise = { value: noise };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; varying vec3 vWN; varying vec2 vEdge; attribute vec2 uv1;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvWP = (modelMatrix * vec4(transformed, 1.0)).xyz; vWN = normalize(mat3(modelMatrix) * objectNormal); vEdge = uv1;');
    const ash = {
      stone: 'smoothstep(0.55, 0.95, vWN.y) * smoothstep(0.38, 0.6, n2.g + n1.r * 0.35 - 0.1)',
      // 판석: 가장자리로 갈수록, 그리고 줄눈에 재가 쌓인다
      paving: 'clamp(smoothstep(0.62, 0.40, vWN.y) * 0.5 + smoothstep(0.0, 0.16, n1.g * 0.62 + n2.g * 0.38 - mix(0.72, 0.44, smoothstep(4.0, 16.5, rad))), 0.0, 1.0)',
      // 결투장 안쪽 땅은 판석 위로 쌓인 고운 재
      ground: 'max(smoothstep(0.42, 0.62, n1.g * 0.6 + n2.r * 0.4) * mix(0.35, 0.8, smoothstep(14.0, 17.0, rad)), 0.62 * smoothstep(17.0, 14.0, rad) * smoothstep(-0.02, -0.004, vWP.y))',
      other: 'smoothstep(0.75, 0.98, vWN.y) * 0.45',
    }[kind];
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D arenaNoise; varying vec3 vWP; varying vec3 vWN; varying vec2 vEdge; float ashK;')
      .replace('#include <color_fragment>', `#include <color_fragment>
{ vec2 p = vWP.xz + vWP.y * vec2(0.37, 0.61); vec4 n1 = texture2D(arenaNoise, p * 0.043), n2 = texture2D(arenaNoise, p * 0.31 + 0.37); float rad = length(vWP.xz);
  diffuseColor.rgb *= mix(0.62, 1.32, n1.r) * mix(0.84, 1.14, n2.b);
  ${kind === 'stone' ? 'float damp = smoothstep(1.6, 0.0, vWP.y + n2.r * 0.9 - 0.45) * (1.0 - step(0.7, vWN.y)); diffuseColor.rgb *= mix(vec3(1.0), vec3(0.50, 0.52, 0.49), damp); float side = 1.0 - smoothstep(0.4, 0.8, abs(vWN.y)); float run = texture2D(arenaNoise, vec2((vWP.x + vWP.z) * 0.16, vWP.y * 0.017 + 0.2)).g * 0.6 + n2.r * 0.2 + n1.r * 0.2; diffuseColor.rgb *= 1.0 - 0.66 * side * smoothstep(0.44, 0.66, run);' : ''}
  ${kind === 'paving' ? 'diffuseColor.rgb *= mix(0.05, 1.0, smoothstep(0.93, 0.9995, vWN.y)); float burn = smoothstep(0.50, 0.66, n1.a * 0.7 + n2.g * 0.3); diffuseColor.rgb *= 1.0 - 0.55 * burn; diffuseColor.rgb *= mix(0.72, 1.12, smoothstep(0.35, 0.6, texture2D(arenaNoise, p * 0.9).g));' : ''}
  ${kind === 'stone' || kind === 'paving' ? `vec2 ed = min(vEdge, 1.0 - vEdge); float em = min(ed.x, ed.y) + (n2.g - 0.5) * 0.16; diffuseColor.rgb *= mix(${kind === 'paving' ? '0.30' : '0.52'}, 1.0, smoothstep(-0.02, ${kind === 'paving' ? '0.17' : '0.13'}, em)); float worn = smoothstep(0.52, 0.70, n2.r * 0.6 + n1.b * 0.4); diffuseColor.rgb *= 1.0 + 0.28 * worn;` : ''}
  ${kind === 'ground' ? 'diffuseColor.rgb *= mix(0.45, 1.2, smoothstep(0.3, 0.65, n2.r)); diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.35, 1.25, 0.8) + vec3(0.012, 0.011, 0.003), smoothstep(0.48, 0.62, n1.b));' : ''}
  ashK = ${ash}; float g = 0.78 + 0.44 * n2.b; diffuseColor.rgb = mix(diffuseColor.rgb, ${kind === 'ground' ? 'mix(vec3(0.098, 0.102, 0.110) * mix(0.55, 1.25, smoothstep(0.25, 0.7, n2.g * 0.5 + texture2D(arenaNoise, p * 1.7).b * 0.5)), vec3(0.055, 0.053, 0.052), smoothstep(13.5, 17.5, rad))' : 'vec3(0.16, 0.154, 0.146)'} * g, ashK * ${kind === 'stone' ? '0.8' : '0.72'}); }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 1.0, ashK);')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>\nnormal = normalize(mix(normal, normalize(vNormal) * faceDirection, ashK * ${kind === 'ground' ? '0.15' : '0.6'}));`)
      .replace('#include <aomap_fragment>', `#include <aomap_fragment>
{ float ba = vColor.a; reflectedLight.indirectDiffuse *= ba * mix(0.8, 1.0, ba); reflectedLight.indirectSpecular *= ba * ba; reflectedLight.directDiffuse *= mix(0.62, 1.0, ba); ${kind === 'stone' ? `float lit = mix(0.06, 1.0, smoothstep(0.12, 0.42, dot(normalize(vWN), ${SUN_GLSL}))); reflectedLight.directDiffuse *= lit; reflectedLight.directSpecular *= lit; // 역광 벽의 벽돌 모서리마다 금색 선이 그려지지 않게` : ''} ${kind === 'paving' ? 'reflectedLight.directDiffuse *= smoothstep(0.55, 0.97, vWN.y);' : ''} ${kind === 'paving' || kind === 'ground' ? 'reflectedLight.directSpecular *= 0.3; // 낮은 해가 바닥에서 하얗게 번져 전투원을 가리지 않게' : 'reflectedLight.directSpecular *= 0.6;'}\n}`);
  };
}
