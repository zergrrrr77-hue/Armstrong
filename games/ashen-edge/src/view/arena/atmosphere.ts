import * as THREE from 'three';

/** 해 방향. 보스 뒤 오른쪽으로 8도, 고도 10도. 하늘, 안개, 주광이 함께 쓴다. */
export const SUN = new THREE.Vector3().setFromSphericalCoords(1, THREE.MathUtils.degToRad(90 - 10), THREE.MathUtils.degToRad(8));
const glv = (v: THREE.Vector3) => `vec3(${v.x.toFixed(5)},${v.y.toFixed(5)},${v.z.toFixed(5)})`;

// 방향에 따라 색이 달라지는 안개: 해 쪽은 따뜻하고 반대쪽은 차갑다. 하늘과 산도 같은 식을 쓴다.
const HAZE = /* glsl */`
#ifndef ARENA_HAZE
#define ARENA_HAZE
vec3 arenaHaze(vec3 base, vec3 dir){
  float s = max(dot(dir, ${glv(SUN)}), 0.0);
  return base * (vec3(1.0) + vec3(4.6, 1.75, 0.35) * (s*s*0.24 + pow(s, 7.0)*0.42));
}
#endif`;

let patched = false;
/** three의 안개를 방향성 안개와 낮게 깔린 연무로 바꾼다. 안개를 쓰는 모든 재질(캐릭터 포함)에 적용된다.
 *  재질이 컴파일되기 전에 불러야 한다. */
export function patchFog(): void {
  if (patched) return; patched = true;
  const c = THREE.ShaderChunk;
  c.fog_pars_vertex = '#ifdef USE_FOG\nvarying vec3 vFogView;\n#endif';
  c.fog_vertex = '#ifdef USE_FOG\nvFogView = mvPosition.xyz;\n#endif';
  c.fog_pars_fragment = `#ifdef USE_FOG
uniform vec3 fogColor; varying vec3 vFogView;
#ifdef FOG_EXP2
uniform float fogDensity;
#else
uniform float fogNear; uniform float fogFar;
#endif
${HAZE}
#endif`;
  c.fog_fragment = `#ifdef USE_FOG
{ vec3 fd = (vec4(vFogView, 0.0) * viewMatrix).xyz; float dist = max(length(fd), 1e-3);
#ifdef FOG_EXP2
  float a = fogDensity * dist, y0 = max(cameraPosition.y, 0.0) / 1.7, y1 = max(cameraPosition.y + fd.y, 0.0) / 1.7, dy = y1 - y0;
  float low = abs(dy) < 1e-3 ? exp(-y0) : (exp(-y0) - exp(-y1)) / dy;
  float f = 1.0 - exp(-a * a - fogDensity * 0.9 * low * max(dist - 14.0, 0.0));
#else
  float f = smoothstep(fogNear, fogFar, dist);
#endif
  gl_FragColor.rgb = mix(gl_FragColor.rgb, arenaHaze(fogColor, fd / dist), f); }
#endif`;
}

export class Sky {
  readonly mesh: THREE.Mesh;
  readonly uniforms;
  constructor(sky: THREE.Texture, mountain: THREE.Texture, fogColor: THREE.Color) {
    this.uniforms = { sky: { value: sky }, mountain: { value: mountain }, haze: { value: fogColor }, phase: { value: 0 }, sun: { value: 1 } };
    const m = new THREE.ShaderMaterial({
      uniforms: this.uniforms, side: THREE.BackSide, depthWrite: false, fog: false, toneMapped: true,
      vertexShader: `varying vec3 vDir; void main(){ vDir = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }`,
      fragmentShader: `uniform sampler2D sky, mountain; uniform vec3 haze; uniform float phase, sun; varying vec3 vDir;
${HAZE}
void main(){
  vec3 d = normalize(vDir); float el = degrees(asin(clamp(d.y, -1.0, 1.0)));
  // 이미지 가운데(u=.5)가 해 방향
  float az = atan(d.x, d.z) - ${Math.atan2(SUN.x, SUN.z).toFixed(5)}; float u = fract(0.5 - az / 6.2831853);
  vec2 gx = vec2(dFdx(az), dFdy(az)) / 6.2831853; gx = clamp(gx, -0.002, 0.002);
  float se = el < 10.0 ? el * 0.4 : 4.0 + (el - 10.0) * 86.0 / 80.0;
  vec2 dv = vec2(dFdx(se), dFdy(se)) / 92.0;
  vec3 x = textureGrad(sky, vec2(u, 1.0 - (90.0 - max(se, -1.5)) / 92.0), vec2(gx.x, dv.x), vec2(gx.y, dv.y)).rgb;
  x = pow(x, vec3(2.2)); x = x / max(1.0 - x, 0.03);
  float lum = dot(x, vec3(0.2126, 0.7152, 0.0722)); x = mix(vec3(lum), x, 0.6);
  float s = max(dot(d, ${glv(SUN)}), 0.0);
  // 천정은 어둡고 차갑게, 해 둘레와 지평선은 달아오르게
  x = pow(max(x, 0.0), vec3(1.5)); float cloud = clamp(lum * 0.55, 0.0, 1.6), low = exp(-max(el, 0.0) / 9.0);
  float side = max(dot(normalize(d.xz), normalize(${glv(SUN)}.xz)), 0.0);
  vec3 col = x * mix(vec3(0.052, 0.072, 0.108), vec3(0.120, 0.050, 0.045), phase);
  vec3 ember = mix(vec3(1.0, 0.40, 0.13), vec3(1.0, 0.20, 0.06), phase), sc = mix(vec3(1.0, 0.56, 0.24), vec3(1.0, 0.34, 0.12), phase);
  // 구름 아랫면에 묻는 노을
  col += ember * cloud * (pow(s, 3.5) * 0.24 + low * side * side * 0.42) + mix(vec3(0.16, 0.10, 0.10), vec3(0.22, 0.07, 0.05), phase) * low * 0.8;
  col += sc * ((pow(s, 26.0) * 0.12 + pow(s, 420.0) * 0.95) * (0.55 + 0.6 * cloud) + smoothstep(0.99975, 0.99990, s) * 16.0) * sun;
  // 산맥
  float mv = (el + 6.0) / 24.0;
  if (mv < 1.0) {
    vec2 mg = vec2(dFdx(el), dFdy(el)) / 24.0; vec4 m = mv < 0.0 ? vec4(0.0, 1.0, 0.0, 1.0) : textureGrad(mountain, vec2(u, mv), vec2(gx.x, mg.x), vec2(gx.y, mg.y));
    vec3 hz = arenaHaze(haze, d);
    vec3 rock = (haze * 0.30 + sc * m.r * 0.16) * (0.35 + m.b);
    // 가까운 능선은 짙고 먼 능선은 안개색에 묻힌다. 골짜기에는 연무가 고인다
    float h = clamp(m.g * 0.92 + 0.55 * exp(-max(el + 0.3, 0.0) / 1.5), 0.0, 1.0);
    col = mix(col, mix(rock, hz, h), m.a);
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`,
    });
    // 아래까지 덮어 지형 끝 너머도 안개색이 되게 한다
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(10, 48, 32), m); this.mesh.frustumCulled = false; this.mesh.renderOrder = 1; this.mesh.name = 'sky';
  }
  /** 하늘과 어두운 땅을 PMREM으로 굽는다. 해 원반은 주광이 맡으므로 뺀다. */
  bake(renderer: THREE.WebGLRenderer): THREE.Texture {
    const pmrem = new THREE.PMREMGenerator(renderer), s = new THREE.Scene(), old = this.uniforms.sun.value; this.uniforms.sun.value = 0.25;
    const ground = new THREE.Mesh(new THREE.CircleGeometry(60, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.075, 0.07, 0.068), fog: false })); ground.position.y = -1.2;
    const sky = new THREE.Mesh(this.mesh.geometry, this.mesh.material); sky.frustumCulled = false; s.add(sky, ground);
    const t = pmrem.fromScene(s, 0.01, 0.1, 100).texture; pmrem.dispose(); ground.geometry.dispose(); (ground.material as THREE.Material).dispose(); this.uniforms.sun.value = old; return t;
  }
}
