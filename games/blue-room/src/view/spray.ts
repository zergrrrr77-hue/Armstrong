import * as THREE from 'three';
import type { Uniforms } from './look.ts';

/** 물방울과 물안개. 하나의 점 묶음으로 그려 휴대폰에서도 가볍다. x는 파도 위 절대 자리 */
export class Spray {
  readonly points: THREE.Points;
  private n: number; private head = 0;
  private p: Float32Array; private v: Float32Array; private life: Float32Array; private look: Float32Array; private at: Float32Array;
  private g = new THREE.BufferGeometry();
  readonly uniforms: Uniforms;
  /** 1보다 작으면 덜 뿌린다 */
  density = 1; private debt = 0;

  constructor(shared: Uniforms, n = 900) {
    this.n = n; this.p = new Float32Array(n * 3); this.v = new Float32Array(n * 3); this.life = new Float32Array(n * 2); this.look = new Float32Array(n * 4); this.at = new Float32Array(n * 3);
    this.uniforms = { ...shared, uScale: { value: 800 } };
    this.g.setAttribute('position', new THREE.BufferAttribute(this.at, 3).setUsage(THREE.DynamicDrawUsage)); this.g.setAttribute('look', new THREE.BufferAttribute(this.look, 4).setUsage(THREE.DynamicDrawUsage));
    this.points = new THREE.Points(this.g, new THREE.ShaderMaterial({ uniforms: this.uniforms, transparent: true, depthWrite: false, premultipliedAlpha: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      vertexShader: 'attribute vec4 look; uniform float uScale; varying vec4 k; varying vec3 vp; void main(){ k = look; vp = position; vec4 m = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * m; float s = look.x * uScale / max(.4, -m.z); k.y *= smoothstep(.5, 1.6, -m.z) * min(1., s / 1.6); gl_PointSize = look.y < .004 ? 0. : clamp(s, 1.6, uScale * .42); }',
      fragmentShader: `precision highp float; uniform sampler2D tNoise; uniform vec3 uFoam, uSunColor, uGlow; uniform float uNight; varying vec4 k; varying vec3 vp;
        void main(){ vec2 q = gl_PointCoord - .5; float r = length(q) * 2.; if (r > 1.) discard; float a = k.y; float drop = smoothstep(1., .25, r);
          float n = texture2D(tNoise, q * .22 + vec2(k.w, k.w * 1.7)).r; float mist = smoothstep(1., .1, r + (n - .5) * 1.1) * smoothstep(.30, .62, n + (1. - r) * .32); a *= mix(drop, mist, k.z);
          vec3 c = uFoam * (.72 + .34 * (.5 - q.y)) + uGlow * .22 + uSunColor * .02; if (uNight > .5) c += vec3(.02, .38, .80) * (1. - k.z * .72);
          gl_FragColor = vec4(c, 1.);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
          gl_FragColor = vec4(gl_FragColor.rgb * a, a); }` }));
    this.points.frustumCulled = false; this.points.renderOrder = 8;
  }
  emit(x: number, y: number, z: number, vx: number, vy: number, vz: number, size: number, alpha: number, life: number, mist: number): void {
    const i = this.head = (this.head + 1) % this.n, a = i * 3; this.p[a] = x; this.p[a + 1] = y; this.p[a + 2] = z; this.v[a] = vx; this.v[a + 1] = vy; this.v[a + 2] = vz; this.life[i * 2] = 0; this.life[i * 2 + 1] = life;
    const b = i * 4; this.look[b] = size; this.look[b + 1] = alpha; this.look[b + 2] = mist; this.look[b + 3] = Math.random(); this.alpha[i] = alpha; this.size[i] = size;
  }
  private alpha = new Float32Array(2000); private size = new Float32Array(2000);
  /** 초당 rate개꼴로 fn을 부른다 */
  flow(rate: number, dt: number, fn: () => void): void { this.debt += rate * this.density * dt; while (this.debt > 1) { this.debt--; fn(); } }
  update(dt: number, origin: number): void {
    for (let i = 0; i < this.n; i++) { const L = this.life[i * 2 + 1]; if (!L) { this.look[i * 4 + 1] = 0; continue; }
      const t = this.life[i * 2] += dt, k = t / L, a = i * 3; if (k >= 1) { this.life[i * 2 + 1] = 0; this.look[i * 4 + 1] = 0; continue; }
      const mist = this.look[i * 4 + 2], drag = Math.exp(-(mist > .5 ? 1.9 : .5) * dt); this.v[a] *= drag; this.v[a + 1] = this.v[a + 1] * drag - (mist > .5 ? 2.0 : 8.5) * dt; this.v[a + 2] *= drag;
      for (let c = 0; c < 3; c++) this.p[a + c] += this.v[a + c] * dt; if (this.p[a + 1] < .02 && mist < .5) this.life[i * 2 + 1] = 0;
      this.at[a] = this.p[a] - origin; this.at[a + 1] = this.p[a + 1]; this.at[a + 2] = this.p[a + 2]; this.look[i * 4] = this.size[i] * (mist > .5 ? .55 + 1.5 * Math.sqrt(k) : 1 - k * .5); this.look[i * 4 + 1] = this.alpha[i] * Math.min(1, k * 12) * (1 - k) ** (mist > .5 ? 1.4 : .7); }
    this.g.attributes.position.needsUpdate = this.g.attributes.look.needsUpdate = true;
  }
  clear(): void { this.life.fill(0); }
}
