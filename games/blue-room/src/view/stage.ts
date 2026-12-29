import * as THREE from 'three';
import type { Ride } from '../sim/ride.ts';
import { RIDE } from '../sim/tuning.ts';
import type { Local } from '../sim/wave.ts';
import { RIDE_HIGH, RIDE_LOW, clamp, point, smooth, tubeOpen } from '../sim/wave.ts';
import type { RiderPose, RiderView, Spot } from './contracts.ts';
import { LOOKS, applyLook, noise, sky, skyUniforms } from './look.ts';
import { Spray } from './spray.ts';
import { under } from './under.ts';
import { Water } from './water.ts';

const V = () => new THREE.Vector3(), X = V(), Y = V(), Z = V(), A = V(), B = V(), M = new THREE.Matrix4(), QT = new THREE.Quaternion(), P = { z: 0, y: 0 }, Q = { z: 0, y: 0 };
const TRAIL = 40;

export class Stage {
  readonly renderer: THREE.WebGLRenderer; readonly scene = new THREE.Scene(); readonly camera = new THREE.PerspectiveCamera(66, .5, .12, 1500);
  readonly shared = skyUniforms(noise()); readonly water = new Water(this.shared); readonly spray = new Spray(this.shared);
  readonly under = under(this.shared); sunk = 0;
  rider: RiderView | null = null; spot: Spot = 'dawn'; origin = 0; scale = 1; autoScale = true; frameTime = 16; shot: 'title' | 'ride' | 'end' = 'title'; shotTime = 0;
  readonly pose: RiderPose = { state: 'paddle', t: 0, position: V(), quaternion: new THREE.Quaternion(), speed: 6, lean: 0, crouch: .3, twist: 0, tube: 0, touch: 0, wall: V(), grab: 0, wobble: 0, nose: 0, ten: 0 };
  /** 화면 흔들림과 순간 확대 */
  shake = 0; kick = 0; carve = 0;
  private eye = V(); private look = V(); private fresh = true; private roll = 0; private env: THREE.WebGLRenderTarget | null = null; private l: Local = { d: 0, height: 0, hollow: 0 }; private slow = 0; private fast = 0; private sun = new THREE.DirectionalLight(); private hemi = new THREE.HemisphereLight();
  private trail: { x: number; r: number; w: number; t: number }[] = []; private trailMesh: THREE.Mesh; private trailAt = 0; private wasTube = 0; inside = 0;

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', alpha: false }); this.renderer.toneMapping = THREE.ACESFilmicToneMapping; this.renderer.info.autoReset = true;
    this.scene.add(sky(this.shared), this.water.group, this.spray.points, this.under, this.sun, this.sun.target, this.hemi);
    const g = new THREE.BufferGeometry(), index: number[] = []; g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(TRAIL * 9), 3).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('k', new THREE.BufferAttribute(new Float32Array(TRAIL * 9), 3).setUsage(THREE.DynamicDrawUsage)); for (let i = 0; i < TRAIL - 1; i++) for (let s = 0; s < 2; s++) { const a = i * 3 + s; index.push(a, a + 1, a + 3, a + 1, a + 4, a + 3); } g.setIndex(index);
    this.trailMesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: this.shared, transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, vertexShader: 'attribute vec3 k; varying vec3 f; void main(){ f = k; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: 'precision highp float; uniform sampler2D tNoise; uniform vec3 uFoam; uniform float uNight; varying vec3 f; void main(){ float side = abs(f.x); vec2 q = vec2(f.z * .23, f.x * .20 + f.z * .04); float n = texture2D(tNoise, q).g * .6 + texture2D(tNoise, q * 2.7 + .4).g * .4, m = texture2D(tNoise, q * .7).r; float core = smoothstep(.75, .0, side) * f.y; float a = smoothstep(.62, .95, n * .8 + core * .52 + (m - .5) * .5) * smoothstep(1., .7, side) * smoothstep(0., .25, f.y); vec3 c = uFoam * (.62 + .5 * m); if (uNight > .5) c += vec3(.05, .75, 1.4) * f.y; gl_FragColor = vec4(c, a * .82);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}' }));
    this.trailMesh.frustumCulled = false; this.trailMesh.renderOrder = 3; this.scene.add(this.trailMesh); this.setSpot('dawn'); this.resize(); addEventListener('resize', () => this.resize());
  }
  setRider(r: RiderView): void { if (this.rider) { this.scene.remove(this.rider.root); this.rider.dispose(); } this.rider = r; this.scene.add(r.root); r.setLight(this.env?.texture ?? null, 1); }
  setSpot(spot: Spot): void {
    this.spot = spot; const l = LOOKS[spot]; applyLook(this.shared, l); this.renderer.toneMappingExposure = l.exposure; this.sun.position.copy(l.sun).multiplyScalar(30); this.sun.color.copy(l.sunColor); this.sun.intensity = l.night ? 2.4 : 1.0;
    this.hemi.color.copy(l.horizon).lerp(l.zenith, .35); this.hemi.groundColor.copy(l.mid).lerp(l.foam, l.night ? 0 : .32); this.hemi.intensity = l.night ? 15 : 1.5;
    const s = new THREE.Scene(), tone = this.renderer.toneMapping; s.add(sky(this.shared)); this.renderer.toneMapping = THREE.NoToneMapping; const pm = new THREE.PMREMGenerator(this.renderer), old = this.env; this.env = pm.fromScene(s, 0, .1, 1000); pm.dispose(); this.renderer.toneMapping = tone; this.scene.environment = this.env.texture; this.rider?.setLight(this.env.texture, l.night ? 3 : 1); old?.dispose();
  }
  resize(): void { const el = this.renderer.domElement.parentElement!, w = el.clientWidth || innerWidth, h = el.clientHeight || innerHeight; this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2, Math.sqrt(1.25e6 / (w * h))) * this.scale); this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); this.spray.uniforms.uScale.value = h * this.renderer.getPixelRatio() * .75; }
  /** 60fps를 지키도록 해상도를 조절한다. 뜨거워진 휴대폰에서도 부드럽게 */
  adapt(ms: number): void { this.frameTime += (ms - this.frameTime) * .05; if (!this.autoScale || ms > 200) return; if (ms > 19.5) { this.slow++; this.fast = 0; } else { this.fast++; this.slow = Math.max(0, this.slow - .5); } if (this.slow > 40 && this.scale > .5) { this.scale = Math.max(.5, this.scale - .1); this.slow = 0; this.resize(); } else if (this.fast > 1500 && this.scale < 1) { this.scale = Math.min(1, this.scale + .06); this.fast = 0; this.resize(); } }
  begin(): void { this.fresh = true; this.trail.length = 0; this.spray.clear(); this.wasTube = 0; this.inside = 0; this.rider?.reset?.(); }
  setShot(s: 'title' | 'ride' | 'end'): void { this.shot = s; this.shotTime = 0; this.rider?.lookAt?.(s === 'end' ? this.camera.position : null); }

  update(r: Ride, dt: number, now: number): void {
    this.shotTime += dt; this.shared.uTime.value = r.time; const ox = this.origin = r.x, l = r.local;
    this.board(r, dt, ox); this.wake(r, dt, ox); this.splash(r, dt, ox); this.film(r, dt, now);
    this.water.update(r.wave, r.time, ox, this.camera.position); this.water.uniforms.uBoard.value.set(this.pose.position.x, this.pose.position.y, this.pose.position.z, 1.2); this.water.uniforms.uInside.value = r.tube * tubeOpen(l);
    const w = this.under; w.visible = this.sunk > .01; w.material.uniforms.uSunk.value = this.sunk; w.material.uniforms.uNow.value = now / 1000 % 1000; w.material.uniforms.uAspect.value = this.camera.aspect; this.water.group.visible = this.sunk < .99;
    this.spray.update(dt, ox); this.renderer.render(this.scene, this.camera);
  }
  private frameAt(l: Local, v: number, heading: number, lean: number): void {
    point(l, v - .012, P); point(l, v + .012, Q); A.set(0, Q.y - P.y, Q.z - P.z).normalize(); B.set(1, 0, 0); const c = Math.cos(heading), s = Math.sin(heading); X.copy(B).multiplyScalar(c).addScaledVector(A, s).normalize(); Y.crossVectors(B, A).normalize(); const side = Z.crossVectors(X, Y).clone(); Y.addScaledVector(side, lean).normalize(); Z.crossVectors(X, Y).normalize(); X.crossVectors(Y, Z).normalize();
  }
  private board(r: Ride, dt: number, ox: number): void {
    const p = this.pose, l = r.local, ease = (k: number) => 1 - Math.exp(-k * dt), air = r.state === 'air', v = RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * r.r;
    if (p.state !== r.state) p.state = r.state; p.t = r.t; p.speed = r.speed;
    const turn = clamp(r.turning / RIDE.turn, -1, 1); p.lean += ((air ? 0 : -turn) - p.lean) * ease(14); p.twist += (clamp(-r.turning / 3.5, -1, 1) - p.twist) * ease(20); p.tube = r.tube; p.nose = r.nose; p.ten = smooth(0, 1, r.ten); p.wobble += (r.wobble - p.wobble) * ease(12);
    const press = air ? .75 * smooth(.1, .3, r.air.t / r.air.length) * smooth(1, .8, r.air.t / r.air.length) : r.state === 'ride' && r.t < .35 && this.lastAir ? 1 : Math.max(.25 + .5 * Math.abs(turn) * (r.r < .4 ? 1 : .2), r.tube * .95); p.crouch += (press - p.crouch) * ease(11); this.lastAir = air || this.lastAir && r.t < .35;
    p.grab += ((air && Math.abs(r.air.rate) > 1.5 ? 1 : 0) - p.grab) * ease(10); p.touch += ((r.tube > .5 && !air ? 1 : 0) - p.touch) * ease(6);
    p.position.set(r.x - ox, r.y, r.z);
    if (air) { const k = r.air.t / r.air.length, vy = r.air.vy - 11 * r.air.t; QT.setFromAxisAngle(Y.set(0, 1, 0), -r.air.spin); X.set(1, clamp(vy * .10, -.5, .75), 0).normalize(); Z.set(0, 0, 1).addScaledVector(Y.set(0, 1, 0), .35 * Math.sin(k * Math.PI)).normalize(); Y.crossVectors(Z, X).normalize(); Z.crossVectors(X, Y).normalize(); M.makeBasis(X, Y, Z); B.setFromMatrixColumn(M, 0); const q = new THREE.Quaternion().setFromRotationMatrix(M).premultiply(QT); p.quaternion.slerp(q, ease(18)); }
    else { this.frameAt(l, v, r.heading, turn * .55); p.position.addScaledVector(Y, .05); M.makeBasis(X, Y, Z); QT.setFromRotationMatrix(M); if (this.fresh) p.quaternion.copy(QT); else p.quaternion.slerp(QT, ease(22)); }
    point(l, Math.min(RIDE_HIGH, v + .055), P); p.wall.set(p.position.x + .25, P.y, P.z); this.rider?.update(p, dt);
  }
  private lastAir = false;

  private wake(r: Ride, dt: number, ox: number): void {
    this.trailAt += dt; const T = this.trail, riding = r.state === 'ride' || r.state === 'popup' || r.state === 'paddle'; const w = riding ? .22 + .5 * Math.min(1, Math.abs(r.turning) / 3) : 0;
    for (const q of T) { q.t += dt; q.r += dt * .16; } if (this.trailAt > .045 || !T.length) { this.trailAt = 0; T.unshift({ x: r.x, r: r.r, w, t: 0 }); if (T.length > TRAIL) T.pop(); } else { T[0].x = r.x; T[0].r = r.r; T[0].w = w; }
    const g = this.trailMesh.geometry, pos = g.attributes.position as THREE.BufferAttribute, k = g.attributes.k as THREE.BufferAttribute;
    for (let i = 0; i < TRAIL; i++) { const q = T[Math.min(i, T.length - 1)], b = T[Math.min(i + 1, T.length - 1)], a = T[Math.max(0, Math.min(i - 1, T.length - 1))]; r.wave.at(q.x, r.time, this.l); const h = Math.atan2((a.r - b.r) * 3.4, Math.max(.05, a.x - b.x)); this.frameAt(this.l, RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * clamp(q.r), h, 0); const v = RIDE_LOW + (RIDE_HIGH - RIDE_LOW) * clamp(q.r); point(this.l, v, P); const half = .10 + q.w * (.45 + q.t * .8), fade = q.w > 0 ? Math.min(1, .55 + q.w) * Math.max(0, 1 - q.t / 1.6) * (q.r < 1 ? 1 : 0) : 0;
      for (let s = -1; s <= 1; s++) { const n = i * 3 + s + 1; pos.setXYZ(n, q.x - ox + Z.x * s * half + Y.x * .035, P.y + Z.y * s * half + Y.y * .035, P.z + Z.z * s * half + Y.z * .035); k.setXYZ(n, s, fade, q.x + q.r * 3); } }
    pos.needsUpdate = k.needsUpdate = true;
  }
  private splash(r: Ride, dt: number, ox: number): void {
    const s = this.spray, w = r.wave, l = this.l, rnd = (a: number, b: number) => a + Math.random() * (b - a), t = r.time, peel = r.x - r.local.d; void ox;
    // 바람이 입술에서 물을 벗겨 뒤로 날린다
    s.flow(80, dt, () => { const x = r.x + rnd(-6, 26); w.at(x, t, l); if (l.d < -1.5 || l.d > 7) return; point(l, rnd(8.6, 10) / 14, P); s.emit(x, P.y, P.z, rnd(6, 8), rnd(1.4, 3.2), rnd(-6.5, -3), rnd(.10, .5), rnd(.10, .26), rnd(.6, 1.3), Math.random() < .6 ? 1 : 0); });
    // 입술이 떨어져 폭발하는 자리
    s.flow(120, dt, () => { const x = peel + rnd(-9, -.8); w.at(x, t, l); if (l.d > -.8 || l.height < .8) return; point(l, 9.4 / 14, P); const big = Math.random() < .5; s.emit(x, Math.max(.1, P.y), P.z + rnd(-.2, .5), rnd(5, 8.5), rnd(2, 6.2) * l.height / 3, rnd(.4, 3.4), big ? rnd(.6, 1.35) : rnd(.04, .11), big ? rnd(.22, .5) : .9, rnd(.5, 1.1), big ? 1 : 0); });
    // 뒤에서 구르는 물거품
    s.flow(55, dt, () => { const x = peel + rnd(-26, -9); w.at(x, t, l); point(l, rnd(4, 11) / 14, P); s.emit(x, P.y, P.z, rnd(4, 7), rnd(.8, 3), rnd(-.4, 1.4), rnd(.9, 1.9), rnd(.22, .42), rnd(.6, 1.2), 1); });
    // 보드가 긁는 물
    if (r.state === 'ride' || r.state === 'popup') { const power = clamp(Math.abs(r.turning) / 3.2) * clamp((r.speed - 3) / 7); this.carve += (power - this.carve) * (1 - Math.exp(-12 * dt)); const sign = Math.sign(r.turning) || 1, q = this.pose;
      Z.set(0, 0, 1).applyQuaternion(q.quaternion); X.set(1, 0, 0).applyQuaternion(q.quaternion); Y.set(0, 1, 0).applyQuaternion(q.quaternion);
      s.flow(30 + 420 * this.carve * this.carve, dt, () => { const b = rnd(-.85, .1), mist = Math.random() < .22 ? 1 : 0, e = rnd(1.2, 6.5) * (.3 + this.carve); s.emit(r.x + X.x * b, r.y + X.y * b, r.z + X.z * b, r.speed * .62 * X.x + Z.x * sign * e + rnd(-.6, .6), r.speed * .5 * X.y + Z.y * sign * e + Y.y * e * .6 + rnd(0, 1.6), r.speed * .5 * X.z + Z.z * sign * e + Y.z * e * .6 + rnd(-.6, .6), mist ? rnd(.25, .6) : rnd(.018, .07), mist ? .28 : .92, rnd(.35, .85), mist); });
    } else this.carve *= Math.exp(-8 * dt);
    if (r.state === 'wipeout' && r.t < .7) s.flow(260, dt, () => s.emit(r.x + rnd(-.7, .7), Math.max(.2, r.y), r.z + rnd(-.6, .6), rnd(3, 8), rnd(1, 7), rnd(-2, 3), Math.random() < .4 ? rnd(.5, 1.2) : rnd(.03, .1), .7, rnd(.5, 1.2), Math.random() < .4 ? 1 : 0));
    // 배럴이 숨을 내쉰다
    if (this.wasTube > .6 && r.tube > .3 && r.tube < this.wasTube && tubeOpen(r.local) < .7) this.spit(r, 14); this.wasTube = r.tube;
  }
  spit(r: Ride, n = 60): void { for (let i = 0; i < n; i++) this.spray.emit(r.x - 1 - Math.random() * 2, .5 + Math.random() * 1.4, r.z + (Math.random() - .5) * 1.4, r.speed + 5 + Math.random() * 9, Math.random() * 1.6 - .2, Math.random() * 2, .3 + Math.random() * .6, .16, .4 + Math.random() * .6, 1); }
  /** 착지처럼 한 번에 튀는 물 */
  burst(r: Ride, n: number, power: number): void { for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, e = (.5 + Math.random()) * power, mist = Math.random() < .3 ? 1 : 0; this.spray.emit(r.x, r.y + .05, r.z, r.speed * .7 + Math.cos(a) * e, Math.random() * e * 1.1, Math.sin(a) * e + .5, mist ? .4 + Math.random() * .6 : .02 + Math.random() * .07, mist ? .3 : .9, .4 + Math.random() * .6, mist); } }

  private near = 0;
  private film(r: Ride, dt: number, now: number): void {
    const l = r.local, H = l.height, tube = r.tube * tubeOpen(l), ease = (k: number) => this.fresh ? 1 : 1 - Math.exp(-k * dt); let fov = 66;
    if (this.shot === 'title') { // 파도 앞바다에서 배럴을 들여다본다
      const a = Math.sin(this.shotTime * .12); A.set(7.2 + a * .8, 1.15 + .25 * Math.sin(this.shotTime * .4), 2.6 + a * .5); B.set(-3, H * .52, .2); fov = 62;
    } else if (this.shot === 'end') { const a = this.shotTime * .16 + .7; A.set(4.6 * Math.cos(a), r.y + 1.5, r.z + 3.4 * Math.sin(a) + 1); B.set(0, r.y - 1.0, r.z); fov = 58; }
    else { const air = r.state === 'air' ? Math.sin(clamp(r.air.t / r.air.length) * Math.PI) : 0;
      // 평소에는 파도 앞바다 쪽에서 앞 구간이 보이게 따라가고, 배럴에서는 떨어지는 물을 뚫고 안으로 들어간다
      const want = r.state !== 'air' && l.hollow > .55 && l.d < (this.inside > .5 ? 3.4 : 2.0) && r.state !== 'wipeout' ? 1 : 0; this.inside += (want - this.inside) * ease(want ? 6 : r.state === 'air' ? 9 : 3.2);
      const sunk = smooth(2.5, -1, l.d) * (r.state === 'wipeout' ? 1 : 0); // 넘어지면 물거품 위로 물러난다
      const i = smooth(0, 1, this.inside), out = Math.max(1.42 * H + .4, 3.8); A.set(-5.2 - air * 1.2, 1.55 + r.y * .32 + air * .35, out); B.set(1.75, r.y * .62 + .72 + air * .25, r.z * .6 - .3);
      // 노즈라이딩: 옆으로 다가가 발끝과 뒤에서 따라오는 물을 함께 담는다
      const nose = smooth(.2, 1, r.nose); this.near += (nose - this.near) * ease(2.6); const k = smooth(0, 1, this.near) * (1 - i); A.x += k * 6.8; A.y += k * (.05 + r.y * .10); A.z *= 1 + .14 * k; B.x -= k * 1.55; B.y += k * .30;
      A.x += sunk * 4.5; A.y += sunk * 2.2; A.z += sunk * 1.6;
      if (i > .001) { const back = Math.max(2.0, Math.min(3.3, l.d + 6.6)); r.wave.at(r.x - back, r.time, this.l); point(this.l, 3.1 / 14, P); point(this.l, 7.1 / 14, Q); const y = P.y + (Q.y - P.y) * .47; X.set(-back, Math.max(.75, y), P.z * .3 + r.z * .7 + .2); Y.set(3.2, r.y * .72 + .7, r.z * .86 + .1); A.lerp(X, i); B.lerp(Y, i); }
      fov = 60 + clamp((r.speed - 8) / 7) * 8 + i * 18 - air * 3; }
    this.eye.lerp(A, ease(this.shot === 'ride' ? 7 : 2.5)); this.look.lerp(B, ease(this.shot === 'ride' ? 8 : 2.5)); this.camera.position.copy(this.eye); this.camera.lookAt(this.look);
    this.roll += ((this.shot === 'ride' ? clamp(r.turning / 4, -1, 1) * .07 : 0) - this.roll) * ease(5); this.camera.rotateZ(this.roll); this.shake *= Math.exp(-6 * dt); this.kick *= Math.exp(-7 * dt); const m = this.shake + tube * .10; this.camera.rotateX(Math.sin(now * .061) * m * .012); this.camera.rotateY(Math.sin(now * .047 + 1) * m * .012);
    this.camera.fov += (fov - this.kick * 7 - this.camera.fov) * ease(5); this.camera.updateProjectionMatrix(); this.camera.updateMatrixWorld(); this.fresh = false;
  }
}
