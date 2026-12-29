import * as THREE from 'three';
import type { Wave } from '../sim/world.ts';
import { WAVE } from '../sim/tuning.ts';

/** 칼끝과 밑동을 부드러운 곡선으로 이어 그리는 검의 궤적 */
export class Trail {
  readonly mesh: THREE.Mesh;
  private samples: { a: THREE.Vector3; b: THREE.Vector3; age: number }[] = [];
  private geometry = new THREE.BufferGeometry();
  private static readonly KEYS = 14;
  private static readonly SUB = 5;
  private static readonly ROWS = (Trail.KEYS - 1) * Trail.SUB + 1;

  constructor(color: THREE.ColorRepresentation, intensity: number) {
    const n = Trail.ROWS, index: number[] = [];
    this.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 6), 3).setUsage(THREE.DynamicDrawUsage));
    this.geometry.setAttribute('fade', new THREE.BufferAttribute(new Float32Array(n * 4), 2).setUsage(THREE.DynamicDrawUsage));
    for (let i = 0; i < n - 1; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    this.geometry.setIndex(index);
    this.mesh = new THREE.Mesh(this.geometry, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      uniforms: { color: { value: new THREE.Color(color).multiplyScalar(intensity) } },
      vertexShader: 'attribute vec2 fade; varying vec2 f; varying float near; void main(){ f = fade; near = smoothstep(1.6, 3.4, -(modelViewMatrix * vec4(position, 1.)).z); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `uniform vec3 color; varying vec2 f; varying float near;
        void main(){ float edge = pow(f.y, 3.) + pow(f.y, 24.) * 2.2; float streak = .75 + .25 * sin(f.y * 70. + f.x * 5.);
          gl_FragColor = vec4(color * edge * streak * f.x * f.x * near, 1.); }`,
    }));
    this.mesh.frustumCulled = false; this.mesh.visible = false;
  }

  /** 칼이 튕기면 궤적을 끊는다. */
  clear(): void { this.samples.length = 0; this.mesh.visible = false; }

  update(live: boolean, hilt: THREE.Vector3, tip: THREE.Vector3, dt: number): void {
    for (const s of this.samples) s.age += dt;
    while (this.samples.length && this.samples[this.samples.length - 1].age > 130) this.samples.pop();
    if (live && dt > 2) {
      const s = this.samples.length >= Trail.KEYS ? this.samples.pop()! : { a: new THREE.Vector3(), b: new THREE.Vector3(), age: 0 };
      s.a.lerpVectors(hilt, tip, 0.25); s.b.copy(tip); s.age = 0; this.samples.unshift(s);
    }
    const n = this.samples.length;
    this.mesh.visible = n > 2;
    if (n < 3) return;
    const pos = this.geometry.attributes.position as THREE.BufferAttribute, fade = this.geometry.attributes.fade as THREE.BufferAttribute;
    const at = (i: number) => this.samples[Math.min(n - 1, Math.max(0, i))];
    for (let r = 0; r < Trail.ROWS; r++) {
      const u = r / (Trail.ROWS - 1) * (n - 1), i = Math.min(n - 2, Math.floor(u)), t = u - i;
      const p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2);
      curve(A, p0.a, p1.a, p2.a, p3.a, t); curve(B, p0.b, p1.b, p2.b, p3.b, t);
      pos.setXYZ(r * 2, A.x, A.y, A.z); pos.setXYZ(r * 2 + 1, B.x, B.y, B.z);
      const age = p1.age + (p2.age - p1.age) * t, f = Math.max(0, 1 - age / 130) * (1 - u / (n - 1) * 0.5);
      fade.setXY(r * 2, f, 0); fade.setXY(r * 2 + 1, f, 1);
    }
    pos.needsUpdate = fade.needsUpdate = true;
  }
}
const A = new THREE.Vector3(), B = new THREE.Vector3();
function curve(out: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3, d: THREE.Vector3, t: number): void {
  const t2 = t * t, t3 = t2 * t;
  const f = (p: number, q: number, r: number, s: number) => 0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t2 + (3 * q - p - 3 * r + s) * t3);
  out.set(f(a.x, b.x, c.x, d.x), f(a.y, b.y, c.y, d.y), f(a.z, b.z, c.z, d.z));
}

const NOISE = /* glsl */`
float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1,0)), f.x), mix(h(i + vec2(0,1)), h(i + 1.), f.x), f.y); }
float fbm(vec2 p){ return n(p) * .5 + n(p * 2.1 + 3.) * .3 + n(p * 4.3 + 7.) * .2; }`;

/** 바닥을 달리는 불의 검기 */
export class Waves {
  readonly group = new THREE.Group();
  private pool: { root: THREE.Group; uniforms: { time: THREE.IUniform<number>; tint: THREE.IUniform<THREE.Color>; life: THREE.IUniform<number> } }[] = [];
  readonly light = new THREE.PointLight(0xff6a20, 0, 11, 1.7);

  constructor() {
    this.group.add(this.light);
    const wall = new THREE.PlaneGeometry(1, 1, 40, 8), scorch = new THREE.PlaneGeometry(WAVE.halfWidth * 2.6, 2.6);
    const p = wall.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const u = p.getX(i) * 2, v = p.getY(i) + 0.5;
      // 앞으로 볼록한 초승달. 위로 갈수록 뒤로 눕는다.
      p.setXYZ(i, u * WAVE.halfWidth, v * 1.55, -u * u * 0.95 - v * v * 0.55);
    }
    for (let i = 0; i < 4; i++) {
      const uniforms = { time: { value: 0 }, tint: { value: new THREE.Color() }, life: { value: 1 } };
      const material = (fragment: string) => new THREE.ShaderMaterial({
        uniforms, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
        vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
        fragmentShader: `varying vec2 u; uniform float time, life; uniform vec3 tint; ${NOISE}\n${fragment}`,
      });
      const flame = new THREE.Mesh(wall, material(`void main(){ float side = 1. - pow(abs(u.x * 2. - 1.), 3.);
        float f = fbm(vec2(u.x * 7., u.y * 2.6 - time * 5.)); float body = smoothstep(0., .5, side * (1.15 - u.y) - f * .85 * (u.y + .25));
        float core = smoothstep(.45, 1., body) * (1. - u.y * .7); gl_FragColor = vec4((tint * body * 1.5 + vec3(1., .62, .25) * core * core * 1.8) * life, 1.); }`));
      const ground = new THREE.Mesh(scorch, material(`void main(){ vec2 q = u * 2. - 1.; float d = max(0., 1. - length(q * vec2(.95, 1.05)));
        gl_FragColor = vec4(tint * d * d * (.7 + fbm(u * 9. - vec2(0., time * 2.)) ) * .7 * life, 1.); }`));
      ground.rotation.x = -Math.PI / 2; ground.position.set(0, 0.03, -0.7);
      const root = new THREE.Group(); root.add(flame, ground); root.visible = false; this.group.add(root); this.pool.push({ root, uniforms });
    }
  }

  update(waves: Wave[], now: number, dt: number): void {
    let lit = 0;
    this.pool.forEach((slot, i) => {
      const w = waves[i]; slot.root.visible = !!w;
      if (!w) return;
      slot.root.position.set(w.x, 0, w.z); slot.root.rotation.y = w.yaw;
      const life = Math.min(1, w.t / 90) * Math.min(1, (WAVE.life - w.t) / 250);
      slot.uniforms.time.value = now * 0.001 + i * 3; slot.uniforms.life.value = Math.max(0, life);
      slot.uniforms.tint.value.set(w.reflected ? 0x58b8ff : 0xff4a10);
      if (!lit) { this.light.position.set(w.x, 0.9, w.z); this.light.color.set(w.reflected ? 0x6fc4ff : 0xff6a20); lit = life; }
    });
    this.light.intensity += (lit * 34 - this.light.intensity) * (1 - Math.exp(-dt * 0.02));
  }
}

/** 튀는 불똥과 쇠가 부딪힌 섬광 */
export class Impacts {
  readonly group = new THREE.Group();
  dark = 0;
  private static readonly COUNT = 420;
  private pos = new Float32Array(Impacts.COUNT * 3);
  private vel = new Float32Array(Impacts.COUNT * 3);
  private life = new Float32Array(Impacts.COUNT);
  private span = new Float32Array(Impacts.COUNT);
  private next = 0;
  private sparks: THREE.LineSegments;
  private flare: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  private ring: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private light = new THREE.PointLight(0xffb266, 0, 12, 1.7);
  private flash = 0;
  private size = 1;
  private dust: { mesh: THREE.Sprite; v: THREE.Vector3; life: number }[] = [];

  constructor() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(Impacts.COUNT * 6), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(Impacts.COUNT * 6), 3).setUsage(THREE.DynamicDrawUsage));
    this.sparks = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.sparks.frustumCulled = false;
    this.flare = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: star(), transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.ring = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { k: { value: 0 } },
      vertexShader: 'varying vec2 u; void main(){ u = uv * 2. - 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: 'varying vec2 u; uniform float k; void main(){ float r = length(u); float w = mix(.07, .012, k); float a = smoothstep(w, 0., abs(r - .9)) * pow(1. - k, 2.); gl_FragColor = vec4(vec3(3., 1.9, .9) * a, 1.); }',
    }));
    this.flare.renderOrder = this.ring.renderOrder = 5; this.flare.visible = this.ring.visible = false;
    this.group.add(this.sparks, this.flare, this.ring, this.light);
    const map = puff();
    for (let i = 0; i < 24; i++) {
      const mesh = new THREE.Sprite(new THREE.SpriteMaterial({ map, color: 0x6f665e, transparent: true, depthWrite: false, opacity: 0 }));
      mesh.visible = false; this.group.add(mesh); this.dust.push({ mesh, v: new THREE.Vector3(), life: 0 });
    }
  }

  clash(at: THREE.Vector3, power: number): void {
    this.flare.position.copy(at); this.ring.position.copy(at); this.flash = 1; this.size = power;
    this.flare.userData.roll = Math.random() * Math.PI; if (power >= 1) this.dark = 1;
  }

  burst(at: THREE.Vector3, count: number, power: number, light: number, direction?: THREE.Vector3): void {
    for (let n = 0; n < count; n++) {
      const i = this.next = (this.next + 1) % Impacts.COUNT, speed = power * (0.25 + Math.random() ** 2 * 1.1);
      D.set(Math.random() - 0.5, Math.random() * 0.75 - 0.1, Math.random() - 0.5).normalize();
      if (direction) D.addScaledVector(direction, 0.8).normalize();
      this.pos.set([at.x, at.y, at.z], i * 3); this.vel.set([D.x * speed, D.y * speed, D.z * speed], i * 3);
      this.life[i] = this.span[i] = 0.22 + Math.random() * 0.5;
    }
    this.light.position.copy(at); this.light.intensity = Math.max(this.light.intensity, light);
  }

  puff(x: number, z: number, count: number, spread: number): void {
    for (const d of this.dust) {
      if (count <= 0) break;
      if (d.life > 0) continue;
      count--; d.life = 1; d.mesh.position.set(x + (Math.random() - 0.5) * spread * 0.5, 0.12, z + (Math.random() - 0.5) * spread * 0.5);
      d.v.set((Math.random() - 0.5) * spread, 0.25 + Math.random() * 0.4, (Math.random() - 0.5) * spread); d.mesh.material.rotation = Math.random() * 6;
    }
  }

  update(dt: number, camera: THREE.Camera, frozen: boolean): void {
    const sec = dt / 1000, p = this.sparks.geometry.attributes.position as THREE.BufferAttribute, c = this.sparks.geometry.attributes.color as THREE.BufferAttribute;
    for (let i = 0; i < Impacts.COUNT; i++) {
      const j = i * 3;
      if (this.life[i] > 0) {
        this.life[i] -= sec;
        const drag = Math.exp(-2.2 * sec);
        this.vel[j] *= drag; this.vel[j + 1] = this.vel[j + 1] * drag - 11 * sec; this.vel[j + 2] *= drag;
        for (let k = 0; k < 3; k++) this.pos[j + k] += this.vel[j + k] * sec;
        if (this.pos[j + 1] < 0.02) { this.pos[j + 1] = 0.02; this.vel[j + 1] *= -0.4; }
      }
      const f = Math.max(0, this.life[i] / (this.span[i] || 1)), s = 0.022;
      p.setXYZ(i * 2, this.pos[j], this.pos[j + 1], this.pos[j + 2]);
      p.setXYZ(i * 2 + 1, this.pos[j] - this.vel[j] * s, this.pos[j + 1] - this.vel[j + 1] * s, this.pos[j + 2] - this.vel[j + 2] * s);
      c.setXYZ(i * 2, 9 * f, 5.2 * f * f + f, 2.4 * f * f * f); c.setXYZ(i * 2 + 1, 1.6 * f, 0.5 * f * f, 0);
    }
    p.needsUpdate = c.needsUpdate = true;

    this.flash = Math.max(0, this.flash - sec * 5.2); const f = this.flash;
    this.flare.visible = f > 0; this.ring.visible = f > 0 && this.size >= 1;
    this.flare.quaternion.copy(camera.quaternion).multiply(ROLL.setFromAxisAngle(Z, this.flare.userData.roll ?? 0)); this.ring.quaternion.copy(camera.quaternion);
    this.flare.scale.setScalar(this.size * (0.7 + 2.2 * f)); this.flare.material.color.setRGB(5, 3.3, 1.7).multiplyScalar(f * f);
    this.ring.material.uniforms.k.value = 1 - f; this.ring.scale.setScalar(0.5 + 3.6 * (1 - f ** 3));
    if (!frozen) this.dark *= Math.exp(-9 * sec);
    this.light.intensity *= Math.exp(-13 * sec);
    for (const d of this.dust) {
      if (d.life <= 0) { d.mesh.visible = false; continue; }
      d.life -= sec * 1.3; d.mesh.visible = true; d.mesh.position.addScaledVector(d.v, sec); d.v.multiplyScalar(Math.exp(-2 * sec));
      d.mesh.scale.setScalar(0.5 + (1 - d.life) * 1.5); d.mesh.material.opacity = Math.max(0, d.life) * 0.2;
    }
  }
}
const D = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1), ROLL = new THREE.Quaternion();

function canvasTexture(size: number, draw: (g: CanvasRenderingContext2D) => void): THREE.Texture {
  const c = document.createElement('canvas'); c.width = c.height = size; draw(c.getContext('2d')!); return new THREE.CanvasTexture(c);
}
function star(): THREE.Texture {
  return canvasTexture(256, g => {
    g.translate(128, 128); g.globalCompositeOperation = 'lighter';
    const core = g.createRadialGradient(0, 0, 0, 0, 0, 58);
    core.addColorStop(0, '#fff'); core.addColorStop(0.2, 'rgba(255,225,170,.5)'); core.addColorStop(1, 'rgba(255,150,50,0)');
    g.fillStyle = core; g.fillRect(-128, -128, 256, 256);
    for (let i = 0; i < 11; i++) {
      const length = 40 + (i * 53 % 86), ray = g.createLinearGradient(0, 0, length, 0);
      ray.addColorStop(0, 'rgba(255,245,220,.9)'); ray.addColorStop(1, 'rgba(255,170,70,0)');
      g.save(); g.rotate(i * 2.4); g.fillStyle = ray; g.beginPath(); g.moveTo(0, -2.6); g.lineTo(length, 0); g.lineTo(0, 2.6); g.fill(); g.restore();
    }
  });
}
function puff(): THREE.Texture {
  return canvasTexture(128, g => {
    for (let i = 0; i < 26; i++) {
      const a = i * 2.4, r = Math.sqrt(i / 26) * 34, x = 64 + Math.cos(a) * r, y = 64 + Math.sin(a) * r, s = 26 - r * 0.3;
      const b = g.createRadialGradient(x, y, 0, x, y, s); b.addColorStop(0, 'rgba(255,255,255,.16)'); b.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = b; g.fillRect(0, 0, 128, 128);
    }
  });
}
