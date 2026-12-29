import * as THREE from 'three';
import { ATTACKS } from '../sim/tuning.ts';
import type { Fighter, World } from '../sim/world.ts';
import { wrap } from '../sim/world.ts';
import type { ActorView, Arena, Quality } from './contracts.ts';
import { Post } from './post.ts';
import { Impacts, Trail, Waves } from './vfx.ts';

export type Shot = 'title' | 'intro' | 'fight' | 'end';
const smooth = (k: number) => { k = Math.min(1, Math.max(0, k)); return k * k * (3 - 2 * k); };

/** 장면, 카메라 연출, 효과를 묶는다. 시뮬레이션은 읽기만 한다. */
export class Stage {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(56, 1, 0.1, 900);
  readonly renderer: THREE.WebGLRenderer;
  readonly post: Post;
  readonly impacts = new Impacts();
  player!: ActorView;
  boss!: ActorView;
  arena!: Arena;
  yaw = 0; pitch = 0.2; lockOn = true; shakeScale = 1;
  shot: Shot = 'title';
  shotTime = 0;
  /** 지금 해상도 배율. 프레임이 밀리면 자동으로 낮춘다. */
  scale = 1;
  autoScale = true;
  frameTime = 16;
  private make!: (kind: 'player' | 'boss') => ActorView;
  private waves = new Waves();
  private trails = { player: new Trail(0xbfd9ff, 1.5), boss: new Trail(0xffa56a, 1.9) };
  private shake = 0;
  private kick = 0;
  private focus = new THREE.Vector3(0, 1.4, -5);
  private want = new THREE.Vector3();
  private wantLook = new THREE.Vector3();
  private center = new THREE.Vector2(0.5, 0.5);
  private sunDirection = new THREE.Vector3(0, 0.2, 1);
  private quality: Quality = 'high';
  private slowFrames = 0;
  private fastFrames = 0;
  private wasDodging = false;

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    this.renderer.shadowMap.enabled = true; this.renderer.info.autoReset = false;
    this.post = new Post(this.renderer);
    this.scene.add(this.impacts.group, this.waves.group, this.trails.player.mesh, this.trails.boss.mesh);
    addEventListener('resize', () => this.resize());
  }

  setup(arena: Arena, make: (kind: 'player' | 'boss') => ActorView): void {
    this.arena = arena; this.make = make;
    this.scene.add(arena.group); this.scene.environment = arena.environment; this.scene.fog = arena.fog;
    this.setQuality(this.quality); this.reset();
  }

  setQuality(q: Quality): void { this.quality = q; this.arena?.setQuality(q); this.post.setQuality(q); this.resize(); }

  reset(): void {
    for (const actor of [this.player, this.boss]) if (actor) { this.scene.remove(actor.root); actor.dispose(); }
    this.player = this.make('player'); this.boss = this.make('boss');
    this.scene.add(this.player.root, this.boss.root);
    // 역광에서도 두 사람의 형태가 읽히도록 하늘빛을 배경보다 강하게 받는다.
    for (const actor of [this.player, this.boss]) actor.root.traverse(o => {
      const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
      if (m?.isMeshStandardMaterial) { m.envMap = this.arena.environment; m.envMapIntensity = 2.1; }
    });
    this.arena.setPhase(1);
    this.yaw = 0; this.pitch = 0.2; this.lockOn = true; this.shake = this.kick = 0; this.post.drain = 0;
  }

  setShot(shot: Shot): void { this.shot = shot; this.shotTime = 0; }

  private resize(): void {
    const cap = this.quality === 'high' ? 2 : this.quality === 'medium' ? 1.25 : 1;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, cap) * this.scale);
    this.renderer.setSize(innerWidth, innerHeight, false);
    const s = this.renderer.getDrawingBufferSize(new THREE.Vector2()); this.post.resize(s.x, s.y);
    this.camera.aspect = innerWidth / innerHeight; this.camera.updateProjectionMatrix();
  }

  /** 60fps를 지키도록 해상도를 천천히 조절한다. */
  adapt(dt: number): void {
    this.frameTime += (dt - this.frameTime) * 0.05;
    if (!this.autoScale) return;
    if (dt > 19.5) { this.slowFrames++; this.fastFrames = 0; } else { this.fastFrames++; this.slowFrames = Math.max(0, this.slowFrames - 0.5); }
    if (this.slowFrames > 45 && this.scale > 0.55) { this.scale = Math.max(0.55, this.scale - 0.12); this.slowFrames = 0; this.resize(); }
    else if (this.fastFrames > 1800 && this.scale < 1) { this.scale = Math.min(1, this.scale + 0.08); this.fastFrames = 0; this.resize(); }
  }

  impact(shake: number, kick = 0): void { this.shake = Math.max(this.shake, shake); this.kick = Math.max(this.kick, kick); }

  cutTrail(who: 'player' | 'boss'): void { this.trails[who].clear(); }

  private trail(who: 'player' | 'boss', f: Fighter, dt: number): void {
    const a = f.state === 'attack' ? ATTACKS[f.attack!] : null, actor = this[who];
    this.trails[who].update(!!a && f.t > a.startup - 75 && f.t < a.startup + a.active + 45, actor.hilt, actor.tip, dt);
  }

  render(w: World, dt: number, frozen: boolean, now: number): void {
    const body = frozen ? dt * 0.04 : dt, sec = dt / 1000;
    this.shotTime += dt;
    this.player.update(w.player, body, now); this.boss.update(w.boss, body, now);
    this.trail('player', w.player, body); this.trail('boss', w.boss, body);
    const tremble = frozen && w.hitstop > 0 ? 0.016 * this.shakeScale : 0;
    this.player.root.position.x = Math.sin(now * 0.31) * tremble; this.boss.root.position.x = Math.sin(now * 0.37 + 2) * tremble * 1.5;
    const dodging = w.player.state === 'dodge';
    if (dodging && !this.wasDodging) this.impacts.puff(w.player.x, w.player.z, 5, 1.4);
    this.wasDodging = dodging;
    this.waves.update(w.waves, now, dt);

    this.aim(w, sec);
    this.camera.position.copy(this.want); this.camera.lookAt(this.wantLook);
    this.shake *= Math.exp(-9 * sec); this.kick *= Math.exp(-8 * sec);
    const amp = this.shake * this.shakeScale;
    this.camera.rotateX(Math.sin(now * 0.083) * amp * 0.02); this.camera.rotateY(Math.sin(now * 0.097 + 1) * amp * 0.02); this.camera.rotateZ(Math.sin(now * 0.071) * amp * 0.014);
    this.camera.updateMatrixWorld();

    this.impacts.update(dt, this.camera, frozen); this.arena.update(dt, now, this.camera);
    const post = this.post;
    post.exposure = 1 - this.impacts.dark * 0.6; post.punch = Math.min(1.4, this.kick) * this.shakeScale;
    const hurt = this.shot === 'fight' ? Math.max(0, 1 - w.player.hp / 100 * 2.6) : 0;
    post.danger += (hurt * (0.75 + 0.25 * Math.sin(now * 0.005)) - post.danger) * (1 - Math.exp(-5 * sec));
    post.drain += ((w.over === 'lost' ? 0.85 : 0) - post.drain) * (1 - Math.exp(-1.6 * sec));
    P.set((w.player.x + w.boss.x) / 2, 1.2, (w.player.z + w.boss.z) / 2).project(this.camera);
    this.center.set(THREE.MathUtils.clamp(P.x * 0.5 + 0.5, 0.2, 0.8), THREE.MathUtils.clamp(P.y * 0.5 + 0.5, 0.2, 0.8));
    this.sunDirection.copy(this.arena.sun.position).sub(this.arena.sun.target.position).normalize();
    this.renderer.info.reset();
    post.render(this.scene, this.camera, this.sunDirection, now, this.center);
  }

  /** 장면마다 카메라가 있을 곳(want)과 바라볼 곳(wantLook)을 정한다. */
  private aim(w: World, sec: number): void {
    const p = w.player, b = w.boss, t = this.shotTime / 1000;
    let fov = 52;
    if (this.shot === 'title') {
      // 보스의 등 뒤 역광을 천천히 훑는다.
      const a = 0.62 + Math.sin(t * 0.06) * 0.22;
      this.want.set(b.x - Math.sin(a) * 5.2, 0.75, b.z - Math.cos(a) * 5.2); this.wantLook.set(b.x + 1.5, 1.75, b.z); fov = 42;
    } else if (this.shot === 'intro') {
      if (t < 2.6) { const k = smooth(t / 2.6); this.want.set(b.x + 1.1 - k * 0.7, 0.5 + k * 1.5, b.z - 2.3 - k * 0.5); this.wantLook.set(b.x, 1.1 + k * 0.95, b.z); fov = 38; }
      else { const k = smooth((t - 2.6) / 2); this.fight(w, 1); this.want.lerp(P.set(p.x - 1.25, 1.25, p.z + 2.5), 1 - k); this.wantLook.lerp(P.set(p.x, 1.4, p.z), 1 - k); fov = 44 + 8 * k; }
    } else if (this.shot === 'end') {
      const f = w.over === 'won' ? p : b, a = f.yaw + Math.PI * 0.82 + t * 0.09, d = 4.4 - smooth(t / 5) * 0.8;
      P.set(f.x + Math.sin(a) * d, 0.9 + smooth(t / 6) * 0.5, f.z + Math.cos(a) * d);
      const k = 1 - Math.exp(-1.8 * sec); this.want.lerp(P, k); this.wantLook.lerp(P.set(f.x, 1.3, f.z), k); fov = 48;
    } else this.fight(w, sec);
    fov -= this.kick * 8;
    if (Math.abs(fov - this.camera.fov) > 0.02) { this.camera.fov = fov; this.camera.updateProjectionMatrix(); }
  }

  private fight(w: World, sec: number): void {
    const p = w.player, b = w.boss, d = w.distance();
    if (this.lockOn) {
      // 어깨 너머로 비스듬히 본다: 주인공이 보스의 칼을 가리지 않는다.
      const yaw = Math.atan2(b.x - p.x, b.z - p.z) + 0.40 * Math.min(1, 3.2 / Math.max(d, 1));
      this.yaw = wrap(this.yaw + wrap(yaw - this.yaw) * (1 - Math.exp(-(d < 1.4 ? 5 : 8) * sec)));
      this.pitch += (0.235 - this.pitch) * (1 - Math.exp(-4 * sec));
    }
    const ahead = this.lockOn ? Math.min(1.7, d * 0.26) : 0, sy = Math.sin(this.yaw), cy = Math.cos(this.yaw), shoulder = 0.55;
    this.focus.lerp(P.set(p.x + sy * ahead, 1.45, p.z + cy * ahead), 1 - Math.exp(-11 * sec));
    const back = 4.0 + (this.lockOn ? Math.min(1.5, d * 0.13) : 0) - this.kick * 0.6, cp = Math.cos(this.pitch);
    this.want.set(this.focus.x - sy * back * cp - cy * shoulder, Math.max(0.3, this.focus.y + 0.25 + Math.sin(this.pitch) * back), this.focus.z - cy * back * cp + sy * shoulder);
    this.wantLook.set(this.focus.x - cy * shoulder * 0.7, this.focus.y, this.focus.z + sy * shoulder * 0.7);
  }

  /** 월드 좌표를 화면 픽셀로. 화면 밖이면 null */
  project(x: number, y: number, z: number): [number, number] | null {
    P.set(x, y, z).project(this.camera);
    return P.z > 1 || Math.abs(P.x) > 1 || Math.abs(P.y) > 1 ? null : [(P.x * 0.5 + 0.5) * innerWidth, (0.5 - P.y * 0.5) * innerHeight];
  }
}
const P = new THREE.Vector3();
