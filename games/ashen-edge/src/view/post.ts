// HDR 후처리: 주변광 차폐 → 블룸 → 빛줄기 → 톤매핑과 색 보정.
// three r188에서 WebGL용 AO 패스가 빠져 필요한 것만 직접 구현했다.
import * as THREE from 'three';
import type { Quality } from './contracts.ts';

const VERT = /* glsl */`
out vec2 vUv;
void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
const HEAD = /* glsl */`
precision highp float; precision highp sampler2D;
in vec2 vUv; layout(location=0) out vec4 o;
`;

const AO = HEAD + /* glsl */`
uniform sampler2D tDepth; uniform mat4 proj, invProj; uniform vec2 size; uniform float radius;
vec3 view(vec2 uv){ float d = texture(tDepth, uv).r; vec4 p = invProj * vec4(vec3(uv, d) * 2. - 1., 1.); return p.xyz / p.w; }
void main(){
  float d0 = texture(tDepth, vUv).r;
  if (d0 >= .99999) { o = vec4(1., 1e4, 0., 1.); return; }
  vec3 p = view(vUv); vec2 px = 1. / size;
  // 깊이가 끊기는 쪽을 피해 법선을 복원한다.
  vec3 l = p - view(vUv - vec2(px.x, 0.)), r = view(vUv + vec2(px.x, 0.)) - p;
  vec3 b = p - view(vUv - vec2(0., px.y)), t = view(vUv + vec2(0., px.y)) - p;
  vec3 n = normalize(cross(abs(l.z) < abs(r.z) ? l : r, abs(b.z) < abs(t.z) ? b : t));
  float noise = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
  float reach = radius * proj[1][1] * .5 / -p.z; reach = min(reach, .16);
  float sum = 0.;
  for (int i = 0; i < SAMPLES; i++) {
    float a = (float(i) + noise) * 2.39996, k = sqrt((float(i) + .5) / float(SAMPLES));
    vec2 uv = vUv + vec2(cos(a) * size.y / size.x, sin(a)) * k * reach;
    vec3 v = view(uv) - p; float dd = dot(v, v);
    sum += max(0., dot(v, n) - .012 * -p.z * .25) / (dd + .02) * smoothstep(radius * radius, 0., dd);
  }
  float ao = 1. - clamp(sum * 2.1 * radius / float(SAMPLES), 0., 1.);
  o = vec4(mix(ao, 1., smoothstep(22., 40., -p.z)), -p.z, 0., 1.);
}`;
const AO_BLUR = HEAD + /* glsl */`
uniform sampler2D tMap; uniform vec2 dir;
void main(){
  vec2 c = texture(tMap, vUv).rg; float s = c.r, w = 1.;
  for (int i = -3; i <= 3; i++) { if (i == 0) continue;
    vec2 q = texture(tMap, vUv + dir * float(i)).rg;
    float k = exp(-float(i * i) * .12) * max(0., 1. - abs(q.g - c.g) * 4. / (1. + c.g * .12)); s += q.r * k; w += k; }
  o = vec4(s / w, c.g, 0., 1.);
}`;
const DOWN = HEAD + /* glsl */`
uniform sampler2D tMap; uniform vec2 px; uniform float first;
vec3 s(float x, float y){ vec3 c = min(texture(tMap, vUv + px * vec2(x, y)).rgb, vec3(60.));
  if (first > .5) { float l = max(c.r, max(c.g, c.b)); c *= smoothstep(.85, 1.7, l); c /= 1. + l * .06; } return c; }
void main(){
  vec3 c = s(0.,0.) * .125;
  c += (s(-1.,-1.) + s(1.,-1.) + s(-1.,1.) + s(1.,1.)) * .125;
  c += (s(-2.,-2.) + s(2.,-2.) + s(-2.,2.) + s(2.,2.)) * .03125;
  c += (s(0.,-2.) + s(-2.,0.) + s(2.,0.) + s(0.,2.)) * .0625;
  o = vec4(c, 1.);
}`;
const UP = HEAD + /* glsl */`
uniform sampler2D tMap; uniform vec2 px; uniform float gain;
void main(){
  vec3 c = texture(tMap, vUv).rgb * 4.;
  c += (texture(tMap, vUv + px * vec2(-1.,0.)).rgb + texture(tMap, vUv + px * vec2(1.,0.)).rgb + texture(tMap, vUv + px * vec2(0.,-1.)).rgb + texture(tMap, vUv + px * vec2(0.,1.)).rgb) * 2.;
  c += texture(tMap, vUv + px * vec2(-1.,-1.)).rgb + texture(tMap, vUv + px * vec2(1.,-1.)).rgb + texture(tMap, vUv + px * vec2(-1.,1.)).rgb + texture(tMap, vUv + px * vec2(1.,1.)).rgb;
  o = vec4(c / 16. * gain, 1.);
}`;
const RAYS = HEAD + /* glsl */`
uniform sampler2D tDepth, tMap; uniform vec2 sun; uniform float amount, aspect;
void main(){
  vec2 d = (sun - vUv) / 40.; float n = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
  vec2 uv = vUv + d * n; float w = 1., t = 0.; vec3 s = vec3(0.);
  for (int i = 0; i < 40; i++) {
    float sky = step(.99995, texture(tDepth, uv).r);
    float disc = exp(-6. * length((uv - sun) * vec2(aspect, 1.)));
    s += min(texture(tMap, uv).rgb, vec3(4.)) * sky * disc * w; t += w; w *= .965; uv += d;
  }
  o = vec4(s / t * amount, 1.);
}`;
const FINAL = HEAD + /* glsl */`
uniform sampler2D tMap, tAO, tBloom, tRays;
uniform float exposure, bloom, vignette, punch, drain, time, grain, danger; uniform vec2 center, size;
// AgX (Troy Sobotka) 근사
vec3 agx(vec3 v){
  const mat3 i = mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
  v = clamp((log2(max(i * v, 1e-10)) + 12.47393) / 16.5, 0., 1.);
  vec3 a = v * v, b = a * a;
  return 15.5 * b * a - 40.14 * b * v + 31.96 * b - 6.868 * a * v + .4298 * a + .1191 * v - .00232;
}
vec3 agxEnd(vec3 v){
  const mat3 m = mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116);
  return pow(max(m * v, 0.), vec3(2.2));
}
// 1/4 해상도 빛줄기의 디더 무늬를 넓은 16탭으로 지운다.
vec3 rays(){ vec2 px = 1. / vec2(textureSize(tRays, 0)); vec3 s = vec3(0.);
  for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) s += texture(tRays, vUv + (vec2(x, y) - 1.5) * px * 1.5).rgb; return s / 16.; }
void main(){
  vec2 to = vUv - center; float r = length(to * vec2(size.x / size.y, 1.));
  // 충격 순간의 방사형 번짐과 색 분리. 화면 가운데 전투는 선명하게 남긴다.
  vec3 c = vec3(0.); float edge = smoothstep(.12, .9, r) * punch;
  if (edge > .002) { for (int i = 0; i < 6; i++) { float k = 1. - edge * .045 * float(i); vec2 u = center + to * k;
      c += vec3(texture(tMap, u + to * edge * .012).r, texture(tMap, u).g, texture(tMap, u - to * edge * .012).b); } c /= 6.; }
  else c = texture(tMap, vUv).rgb;
  c *= mix(1., texture(tAO, vUv).r, .85);
  c += texture(tBloom, vUv).rgb * bloom + rays();
  c *= exposure;
  c = agx(c);
  // 색 보정: 그림자는 차갑게, 밝은 곳은 따뜻하게, 대비와 채도를 올린다.
  float l = dot(c, vec3(.2126, .7152, .0722));
  float hot = 1. - smoothstep(.62, .95, l); // 아주 밝은 곳은 물들이지 않는다
  c *= mix(vec3(1.), mix(vec3(.955, .99, 1.05), vec3(1.045, 1., .94), smoothstep(.18, .6, l)), hot);
  c = mix(vec3(l), c, 1. + .32 * hot - drain * (.95 + .32 * hot));
  c = mix(vec3(.42), c, 1.17);
  c = agxEnd(clamp(c, 0., 1.));
  float v = smoothstep(1.25, .35, length((vUv - .5) * vec2(1.25, 1.1)) * 1.35);
  c *= mix(1., v, vignette); c = mix(c, c * vec3(1.35, .5, .42), danger * (1. - v) * .9);
  c = mix(c * 12.92, 1.055 * pow(max(c, 1e-5), vec3(1. / 2.4)) - .055, step(.0031308, c));
  float g = fract(sin(dot(gl_FragCoord.xy + fract(time) * 91.7, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  o = vec4(c + g * grain * (1. - l * .6), 1.);
}`;

const pass = (fragment: string, uniforms: Record<string, unknown>, extra: Partial<THREE.ShaderMaterialParameters> = {}) =>
  new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: fragment, depthTest: false, depthWrite: false, toneMapped: false,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, value]) => [k, { value }])), ...extra,
  });

const LEVELS = 6;

export class Post {
  exposure = 1; bloom = 0.075; punch = 0; drain = 0; danger = 0; rays = 0.11; grain = 0.035;
  private renderer: THREE.WebGLRenderer;
  private quad: THREE.Mesh;
  private quadScene = new THREE.Scene();
  private quadCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private main!: THREE.WebGLRenderTarget;
  private ao: THREE.WebGLRenderTarget[] = [];
  private mips: THREE.WebGLRenderTarget[] = [];
  private raysTarget!: THREE.WebGLRenderTarget;
  private white: THREE.DataTexture;
  private black: THREE.DataTexture;
  private quality: Quality = 'high';
  private mats;

  constructor(renderer: THREE.WebGLRenderer) {
    this.renderer = renderer;
    const solid = (v: number) => { const t = new THREE.DataTexture(new Uint8Array([v, v, v, 255]), 1, 1); t.needsUpdate = true; return t; };
    this.white = solid(255); this.black = solid(0);
    this.mats = {
      ao: pass(AO, { tDepth: null, proj: new THREE.Matrix4(), invProj: new THREE.Matrix4(), size: new THREE.Vector2(), radius: 0.75 }, { defines: { SAMPLES: 12 } }),
      aoBlur: pass(AO_BLUR, { tMap: null, dir: new THREE.Vector2() }),
      down: pass(DOWN, { tMap: null, px: new THREE.Vector2(), first: 0 }),
      up: pass(UP, { tMap: null, px: new THREE.Vector2(), gain: 1 }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true }),
      rays: pass(RAYS, { tDepth: null, tMap: null, sun: new THREE.Vector2(), amount: 0, aspect: 1 }),
      final: pass(FINAL, { tMap: null, tAO: null, tBloom: null, tRays: null, exposure: 1, bloom: 0, vignette: 0.55, punch: 0, drain: 0, time: 0, grain: 0, danger: 0, center: new THREE.Vector2(0.5, 0.5), size: new THREE.Vector2() }),
    };
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.mats.final); this.quad.frustumCulled = false;
    this.quadScene.add(this.quad);
  }

  setQuality(q: Quality): void { this.quality = q; this.mats.ao.defines.SAMPLES = q === 'high' ? 16 : 9; this.mats.ao.needsUpdate = true; }

  /** 실제 픽셀 크기 */
  resize(w: number, h: number): void {
    this.main?.dispose(); this.main?.depthTexture?.dispose(); this.raysTarget?.dispose();
    for (const t of [...this.ao, ...this.mips]) t.dispose();
    const half = { type: THREE.HalfFloatType, depthBuffer: false } as const;
    this.main = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: this.quality === 'low' ? 0 : this.quality === 'medium' ? 2 : 4 });
    this.main.depthTexture = new THREE.DepthTexture(w, h, THREE.UnsignedIntType);
    const aw = Math.ceil(w / 2), ah = Math.ceil(h / 2);
    this.ao = [0, 1].map(() => new THREE.WebGLRenderTarget(aw, ah, half));
    this.raysTarget = new THREE.WebGLRenderTarget(Math.ceil(w / 4), Math.ceil(h / 4), half);
    this.mips = Array.from({ length: LEVELS }, (_, i) => new THREE.WebGLRenderTarget(Math.max(2, w >> (i + 1)), Math.max(2, h >> (i + 1)), half));
  }

  private run(m: THREE.ShaderMaterial, target: THREE.WebGLRenderTarget | null, clear = true): void {
    this.quad.material = m; this.renderer.setRenderTarget(target); this.renderer.autoClear = clear;
    this.renderer.render(this.quadScene, this.quadCamera); this.renderer.autoClear = true;
  }

  render(scene: THREE.Scene, camera: THREE.PerspectiveCamera, sunDirection: THREE.Vector3, now: number, center: THREE.Vector2): void {
    const r = this.renderer, m = this.mats, { width: w, height: h } = this.main;
    r.toneMapping = THREE.NoToneMapping;
    r.setRenderTarget(this.main); r.render(scene, camera);
    const depth = this.main.depthTexture;

    const useAO = this.quality !== 'low';
    if (useAO) {
      m.ao.uniforms.tDepth.value = depth; m.ao.uniforms.proj.value.copy(camera.projectionMatrix); m.ao.uniforms.invProj.value.copy(camera.projectionMatrixInverse);
      m.ao.uniforms.size.value.set(this.ao[0].width, this.ao[0].height); this.run(m.ao, this.ao[0]);
      m.aoBlur.uniforms.tMap.value = this.ao[0].texture; m.aoBlur.uniforms.dir.value.set(1 / this.ao[0].width, 0); this.run(m.aoBlur, this.ao[1]);
      m.aoBlur.uniforms.tMap.value = this.ao[1].texture; m.aoBlur.uniforms.dir.value.set(0, 1 / this.ao[0].height); this.run(m.aoBlur, this.ao[0]);
    }

    let source: THREE.Texture = this.main.texture, sw = w, sh = h;
    this.mips.forEach((mip, i) => {
      m.down.uniforms.tMap.value = source; m.down.uniforms.px.value.set(1 / sw, 1 / sh); m.down.uniforms.first.value = i === 0 ? 1 : 0;
      this.run(m.down, mip); source = mip.texture; sw = mip.width; sh = mip.height;
    });
    for (let i = LEVELS - 1; i > 0; i--) {
      const from = this.mips[i]; m.up.uniforms.tMap.value = from.texture; m.up.uniforms.px.value.set(1 / from.width, 1 / from.height);
      this.run(m.up, this.mips[i - 1], false);
    }

    // 태양이 화면 근처에 있을 때만 빛줄기를 만든다.
    const sun = SUN.copy(sunDirection).multiplyScalar(500).add(camera.position).project(camera);
    const facing = sunDirection.dot(camera.getWorldDirection(DIR));
    const amount = this.quality === 'low' ? 0 : this.rays * THREE.MathUtils.smoothstep(facing, 0.35, 0.8);
    if (amount > 0.001) {
      m.rays.uniforms.tDepth.value = depth; m.rays.uniforms.tMap.value = this.main.texture; m.rays.uniforms.sun.value.set(sun.x * 0.5 + 0.5, sun.y * 0.5 + 0.5);
      m.rays.uniforms.amount.value = amount; m.rays.uniforms.aspect.value = w / h; this.run(m.rays, this.raysTarget);
    }

    const f = m.final.uniforms;
    f.tMap.value = this.main.texture; f.tAO.value = useAO ? this.ao[0].texture : this.white; f.tBloom.value = this.mips[0].texture;
    f.tRays.value = amount > 0.001 ? this.raysTarget.texture : this.black;
    f.exposure.value = this.exposure; f.bloom.value = this.bloom; f.punch.value = this.punch; f.drain.value = this.drain; f.danger.value = this.danger;
    f.time.value = now * 0.001; f.grain.value = this.grain; f.center.value.copy(center); f.size.value.set(w, h);
    this.run(m.final, null);
  }
}
const SUN = new THREE.Vector3(), DIR = new THREE.Vector3();
