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
  private flare: THREE.Mesh;
  private ring: THREE.Mesh;
  private flareLife = 0;
  private flareSize = 1;
  private dark = 0;
  private light = new THREE.PointLight(0xffc27a, 0, 9, 1.8);

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    const s = this.scene;
    s.background = new THREE.Color(0x23282e); s.fog = new THREE.Fog(0x23282e, 14, 46);
    s.add(new THREE.HemisphereLight(0x9db4cc, 0x35302c, 1.15));
    const sun = new THREE.DirectionalLight(0xffdcb0, 3.4);
    sun.position.set(-9, 15, -7); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = 0.03;
    Object.assign(sun.shadow.camera, { left: -17, right: 17, top: 17, bottom: -17, far: 45 });
    s.add(sun, this.light);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(60, 64), new THREE.MeshStandardMaterial({ color: 0x54585b, roughness: 0.95 }));
    floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; s.add(floor);
    const grid = new THREE.GridHelper(56, 56, 0x44494d, 0x4a4f53); grid.position.y = 0.004; s.add(grid);
    const ring = new THREE.Mesh(new THREE.RingGeometry(ARENA_RADIUS, ARENA_RADIUS + 0.12, 96), new THREE.MeshBasicMaterial({ color: 0x3e4347 }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.008; s.add(ring);
    const pillar = new THREE.MeshStandardMaterial({ color: 0x5f6468, roughness: 0.9 });
    for (let i = 0; i < 14; i++) {
      const a = i / 14 * Math.PI * 2, h = 3 + (i * 7 % 5);
      const m = new THREE.Mesh(new THREE.BoxGeometry(1.4, h, 1.4), pillar);
      m.position.set(Math.sin(a) * (ARENA_RADIUS + 6), h / 2, Math.cos(a) * (ARENA_RADIUS + 6)); m.rotation.y = a; m.castShadow = m.receiveShadow = true; s.add(m);
    }
    this.sparkMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.016, 0.016, 0.2), new THREE.MeshBasicMaterial({ color: 0xffd9a0, toneMapped: false }), 320);
    this.sparkMesh.frustumCulled = false;
    for (let i = 0; i < 320; i++) { this.sparks.push({ v: new THREE.Vector3(), life: 0 }); this.sparkMesh.setMatrixAt(i, new THREE.Matrix4().makeScale(0, 0, 0)); }
    const glow = (geometry: THREE.BufferGeometry, map: THREE.Texture | null) => {
      const m = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: 0xffd9a0, map, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, side: THREE.DoubleSide }));
      m.visible = false; m.renderOrder = 5; return m;
    };
    this.flare = glow(new THREE.PlaneGeometry(1, 1), starTexture());
    this.ring = glow(new THREE.RingGeometry(0.93, 1, 64), null);
    s.add(this.flare, this.ring);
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

  /** 쇠가 부딪힌 지점의 섬광. power 1이 완벽한 패링 */
  clash(at: THREE.Vector3, power: number): void {
    this.flare.position.copy(at); this.ring.position.copy(at);
    this.flare.rotation.z = Math.random() * 3; this.flareLife = 1; this.flareSize = power;
    if (power >= 1) this.dark = 1;
  }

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
    const body = frozen ? dt * 0.04 : dt, sec = dt / 1000;
    this.player.update(w.player, body, now); this.boss.update(w.boss, body, now);

    // 역경직 동안 멈춘 두 몸이 힘을 받아 떤다.
    const tremble = frozen && w.hitstop > 0 && w.time > 0 ? 0.018 * this.shakeScale : 0;
    this.player.root.position.x = Math.sin(now * 0.31) * tremble; this.boss.root.position.x = Math.sin(now * 0.37 + 2) * tremble * 1.5;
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
    this.flareLife = Math.max(0, this.flareLife - sec * 5.5);
    const f = this.flareLife, grow = 1 - f;
    this.flare.visible = f > 0; this.ring.visible = f > 0 && this.flareSize >= 1;
    this.flare.quaternion.copy(this.camera.quaternion); this.ring.quaternion.copy(this.camera.quaternion);
    this.flare.scale.setScalar(this.flareSize * (1.1 + 2.2 * f)); this.ring.scale.setScalar(0.2 + 2.1 * (1 - (1 - grow) ** 3));
    (this.flare.material as THREE.MeshBasicMaterial).opacity = f * f;
    (this.ring.material as THREE.MeshBasicMaterial).opacity = f * f * 0.7;
    // 완벽한 순간 주변을 어둡게 눌러 불꽃만 남긴다.
    if (!frozen) this.dark *= Math.exp(-9 * sec);
    this.renderer.toneMappingExposure = 1 - this.dark * 0.62;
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
    const fov = 58 - this.kick * 9;
    if (Math.abs(fov - this.camera.fov) > 0.02) { this.camera.fov = fov; this.camera.updateProjectionMatrix(); }
    const back = (this.lockOn ? 4.3 + Math.min(1.4, d * 0.12) : 4.3) - this.kick * 0.7;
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

/** 가운데가 밝고 가늘게 뻗는 별 모양 섬광 */
function starTexture(): THREE.Texture {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const g = c.getContext('2d')!; g.translate(128, 128); g.globalCompositeOperation = 'lighter';
  const core = g.createRadialGradient(0, 0, 0, 0, 0, 60);
  core.addColorStop(0, '#fff'); core.addColorStop(0.25, 'rgba(255,225,170,.55)'); core.addColorStop(1, 'rgba(255,150,50,0)');
  g.fillStyle = core; g.fillRect(-128, -128, 256, 256);
  for (let i = 0; i < 9; i++) {
    const length = 60 + (i * 53 % 68), ray = g.createLinearGradient(0, 0, length, 0);
    ray.addColorStop(0, 'rgba(255,245,220,.95)'); ray.addColorStop(1, 'rgba(255,170,70,0)');
    g.save(); g.rotate(i * 2.4); g.fillStyle = ray;
    g.beginPath(); g.moveTo(0, -4); g.lineTo(length, 0); g.lineTo(0, 4); g.fill(); g.restore();
  }
  return new THREE.CanvasTexture(c);
}
