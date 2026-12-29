import * as THREE from 'three';
import { ARENA_RADIUS } from '../sim/tuning.ts';
import type { World } from '../sim/world.ts';
import { wrap } from '../sim/world.ts';
import { Body } from './body.ts';

/** 회색 공간, 조명, 카메라, 불꽃 */
export class Stage {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(58, 1, 0.1, 120);
  readonly renderer: THREE.WebGLRenderer;
  player = new Body(0x9fb0bf, 0x9fd8ff, 1);
  boss = new Body(0x6b5a55, 0xff8a4a, 1.22);
  yaw = 0; pitch = 0.22;
  lockOn = true;
  shakeScale = 1;
  private shake = 0;
  private kick = 0;
  private focus = new THREE.Vector3(0, 1.4, -5);
  private sparks: { v: THREE.Vector3; life: number }[] = [];
  private sparkMesh: THREE.InstancedMesh;
  private sparkIndex = 0;
  private light = new THREE.PointLight(0xffc27a, 0, 9, 1.8);

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    const s = this.scene;
    s.background = new THREE.Color(0x8d949b); s.fog = new THREE.Fog(0x8d949b, 16, 52);
    s.add(new THREE.HemisphereLight(0xcfdcec, 0x4a443e, 1.5));
    const sun = new THREE.DirectionalLight(0xfff0dc, 3.2);
    sun.position.set(-9, 15, -7); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = 0.03;
    Object.assign(sun.shadow.camera, { left: -17, right: 17, top: 17, bottom: -17, far: 45 });
    s.add(sun, this.light);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(60, 64), new THREE.MeshStandardMaterial({ color: 0x75787a, roughness: 0.95 }));
    floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; s.add(floor);
    const grid = new THREE.GridHelper(56, 56, 0x5c6063, 0x686c6f); grid.position.y = 0.004; s.add(grid);
    const ring = new THREE.Mesh(new THREE.RingGeometry(ARENA_RADIUS, ARENA_RADIUS + 0.12, 96), new THREE.MeshBasicMaterial({ color: 0x3e4347 }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.008; s.add(ring);
    const pillar = new THREE.MeshStandardMaterial({ color: 0x5f6468, roughness: 0.9 });
    for (let i = 0; i < 14; i++) {
      const a = i / 14 * Math.PI * 2, h = 3 + (i * 7 % 5);
      const m = new THREE.Mesh(new THREE.BoxGeometry(1.4, h, 1.4), pillar);
      m.position.set(Math.sin(a) * (ARENA_RADIUS + 6), h / 2, Math.cos(a) * (ARENA_RADIUS + 6)); m.rotation.y = a; m.castShadow = m.receiveShadow = true; s.add(m);
    }
    this.sparkMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.014, 0.014, 0.12), new THREE.MeshBasicMaterial({ color: 0xffd9a0, toneMapped: false }), 180);
    this.sparkMesh.frustumCulled = false;
    for (let i = 0; i < 180; i++) { this.sparks.push({ v: new THREE.Vector3(), life: 0 }); this.sparkMesh.setMatrixAt(i, new THREE.Matrix4().makeScale(0, 0, 0)); }
    s.add(this.sparkMesh, this.player.root, this.boss.root);
    addEventListener('resize', () => this.resize()); this.resize();
  }

  reset(): void {
    this.scene.remove(this.player.root, this.boss.root);
    this.player = new Body(0x9fb0bf, 0x9fd8ff, 1); this.boss = new Body(0x6b5a55, 0xff8a4a, 1.22);
    this.scene.add(this.player.root, this.boss.root);
    this.yaw = 0; this.pitch = 0.22; this.lockOn = true; this.shake = this.kick = 0;
  }

  private resize(): void {
    this.renderer.setSize(innerWidth, innerHeight, false);
    this.camera.aspect = innerWidth / innerHeight; this.camera.updateProjectionMatrix();
  }

  impact(shake: number, kick = 0): void { this.shake = Math.max(this.shake, shake); this.kick = Math.max(this.kick, kick); }

  burst(at: THREE.Vector3, count: number, power: number, flash: number): void {
    const m = new THREE.Matrix4().makeTranslation(at.x, at.y, at.z);
    for (let n = 0; n < count; n++) {
      const i = this.sparkIndex = (this.sparkIndex + 1) % this.sparks.length;
      this.sparks[i].v.set(Math.random() - 0.5, Math.random() * 0.8, Math.random() - 0.5).normalize().multiplyScalar(power * (0.4 + Math.random()));
      this.sparks[i].life = 0.25 + Math.random() * 0.35;
      this.sparkMesh.setMatrixAt(i, m);
    }
    this.light.position.copy(at); this.light.intensity = flash;
  }

  render(w: World, dt: number, frozen: boolean, now: number): void {
    const body = frozen ? 0 : dt, sec = dt / 1000;
    this.player.update(w.player, body, now); this.boss.update(w.boss, body, now);

    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), z = new THREE.Vector3(0, 0, 1);
    this.sparks.forEach((s, i) => {
      if (s.life <= 0) return;
      s.life -= sec; this.sparkMesh.getMatrixAt(i, m); p.setFromMatrixPosition(m);
      s.v.y -= 14 * sec; p.addScaledVector(s.v, sec);
      if (p.y < 0.02) { p.y = 0.02; s.v.y *= -0.35; }
      q.setFromUnitVectors(z, s.v.clone().normalize());
      const k = s.life > 0 ? Math.min(1, s.life * 5) : 0;
      this.sparkMesh.setMatrixAt(i, m.compose(p, q, new THREE.Vector3(k, k, k)));
    });
    this.sparkMesh.instanceMatrix.needsUpdate = true;
    this.light.intensity *= Math.exp(-14 * sec);

    // 카메라: 고정 시 보스를 정면에 두고, 두 사람 사이를 바라본다.
    const pl = w.player, b = w.boss, d = w.distance();
    if (this.lockOn) {
      const want = Math.atan2(b.x - pl.x, b.z - pl.z);
      this.yaw = wrap(this.yaw + wrap(want - this.yaw) * (1 - Math.exp(-(d < 1.4 ? 5 : 8) * sec)));
      this.pitch += (0.2 - this.pitch) * (1 - Math.exp(-4 * sec));
    }
    const ahead = this.lockOn ? Math.min(1.5, d * 0.24) : 0;
    const goal = new THREE.Vector3(pl.x + Math.sin(this.yaw) * ahead, 1.35, pl.z + Math.cos(this.yaw) * ahead);
    this.focus.lerp(goal, 1 - Math.exp(-11 * sec));
    const back = (this.lockOn ? 4.3 + Math.min(1.4, d * 0.12) : 4.3) - this.kick * 0.5;
    const cp = Math.cos(this.pitch);
    // 어깨 너머로 봐서 주인공이 보스를 가리지 않게 한다.
    const shoulder = 0.6;
    this.camera.position.set(
      this.focus.x - Math.sin(this.yaw) * back * cp - Math.cos(this.yaw) * shoulder,
      Math.max(0.3, this.focus.y + 0.35 + Math.sin(this.pitch) * back),
      this.focus.z - Math.cos(this.yaw) * back * cp + Math.sin(this.yaw) * shoulder,
    );
    const target = this.focus.clone().add(new THREE.Vector3(-Math.cos(this.yaw) * shoulder * 0.7, 0, Math.sin(this.yaw) * shoulder * 0.7));
    this.camera.lookAt(target);
    this.shake *= Math.exp(-9 * sec); this.kick *= Math.exp(-8 * sec);
    const amp = this.shake * this.shakeScale;
    this.camera.rotateX(Math.sin(now * 0.083) * amp * 0.022); this.camera.rotateY(Math.sin(now * 0.097 + 1) * amp * 0.022); this.camera.rotateZ(Math.sin(now * 0.071) * amp * 0.016);
    this.renderer.render(this.scene, this.camera);
  }
}
