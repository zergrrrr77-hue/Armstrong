// 두 전투원의 겉모습. 자세는 body.ts가, 천은 cloth.ts가 풀고 여기서는 메시와 재질만 다룬다.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { Fighter } from '../sim/world.ts';
import { BONES, Body } from './body.ts';
import type { Kind } from './body.ts';
import { Cloth } from './cloth.ts';
import type { ActorView, Progress } from './contracts.ts';
import { RIGS } from './warrior-rig.ts';

const HEAD = BONES.indexOf('head');
interface Assets { body: THREE.BufferGeometry; shawl: THREE.BufferGeometry; steel: THREE.MeshStandardMaterial; cloth: THREE.MeshStandardMaterial }
interface Glow { heat: THREE.IUniform<number>; time: THREE.IUniform<number>; flash: THREE.IUniform<number>; danger: THREE.IUniform<number>; rim: THREE.IUniform<THREE.Color> }

const HEAT = /* glsl */`
uniform float uHeat, uTime, uFlash, uDanger; uniform vec3 uRim;
float ember(vec2 p){ return .5 + .25 * sin(p.x * 31. + uTime * 1.7) * sin(p.y * 27. - uTime * 1.3) + .25 * sin(p.x * 83. - p.y * 61. + uTime * 3.1); }
vec3 blackbody(float k){ return vec3(3.2, .62, .07) * k + vec3(2.6, 1.7, .55) * k * k * k; }
`;
/** 표준 재질에 불씨 균열, 맞은 순간의 번쩍임, 윤곽 빛을 더한다. */
function dress(m: THREE.MeshStandardMaterial, u: Glow, burning: boolean): void {
  m.onBeforeCompile = s => {
    s.uniforms.uHeat = u.heat; s.uniforms.uTime = u.time; s.uniforms.uFlash = u.flash; s.uniforms.uDanger = u.danger; s.uniforms.uRim = u.rim;
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + HEAT)
      .replace('#include <emissivemap_fragment>', burning
        ? (m.emissiveMap ? 'float crack = texture2D(emissiveMap, vEmissiveMapUv).r; float beat = ember(vEmissiveMapUv * 3.); totalEmissiveRadiance = blackbody(crack * uHeat * (.45 + .55 * beat)) + vec3(1.6, .10, .03) * uDanger * crack;'
          : 'float edge = smoothstep(.70, .53, diffuseColor.a) * ember(vMapUv * 6.); totalEmissiveRadiance = blackbody(edge * uHeat * .75);')
        : 'totalEmissiveRadiance = vec3(0.);')
      // 갑옷 모서리에 점점이 튀는 빛을 누른다.
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.directSpecular = min(reflectedLight.directSpecular, vec3(1.1));')
      .replace('#include <opaque_fragment>', /* glsl */`
        float facing = saturate(dot(normal, normalize(vViewPosition))); float rim = pow(1. - facing, 3.2) * (.45 + .55 * saturate(inverseTransformDirection(normal, viewMatrix).y + .35));
        outgoingLight += (uRim * rim + vec3(1.4, .06, .02) * uDanger * pow(1. - facing, 2.) + vec3(1., .72, .5) * uFlash * (.12 + .5 * rim)) * (.35 + diffuseColor.rgb * 2.);
        #ifdef USE_ALPHATEST
        diffuseColor.a = 1.;
        #endif
        #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => `warrior-${burning}-${!!m.emissiveMap}`;
}

class Warrior implements ActorView {
  readonly root = new THREE.Group();
  readonly body: Body;
  readonly tip: THREE.Vector3;
  readonly hilt: THREE.Vector3;
  private cloth: Cloth;
  private geometry = new THREE.BufferGeometry();
  private bones: THREE.Bone[];
  private skeleton: THREE.Skeleton;
  private materials: THREE.Material[];
  private glow: Glow;
  private phase: 1 | 2 = 1;
  private threat = false;
  private kind: Kind;
  private live: Partial<Record<Kind, Warrior>>;
  readonly face = new THREE.Vector3();

  constructor(kind: Kind, a: Assets, live: Partial<Record<Kind, Warrior>>) {
    this.kind = kind; this.live = live; live[kind] = this; const body = this.body = new Body(kind); this.tip = body.tip; this.hilt = body.hilt;
    const boss = kind === 'boss'; this.glow = { heat: { value: boss ? 0.004 : 0 }, time: { value: 0 }, flash: { value: 0 }, danger: { value: 0 }, rim: { value: boss ? new THREE.Color(0.62, 0.40, 0.26) : new THREE.Color(0.40, 0.46, 0.58) } };
    const steel = a.steel.clone(), cloth = a.cloth.clone(); this.materials = [steel, cloth]; dress(steel, this.glow, boss); dress(cloth, this.glow, boss);
    this.bones = BONES.map((name, i) => { const b = new THREE.Bone(); b.name = name; b.position.copy(body.rest[i]); b.scale.setScalar(body.scale); return b; });
    this.skeleton = new THREE.Skeleton(this.bones, body.rest.map(r => new THREE.Matrix4().makeTranslation(-r.x, -r.y, -r.z))); this.root.add(...this.bones);
    for (const [g, m] of [[a.body, steel], [a.shawl, cloth]] as const) { const mesh = new THREE.SkinnedMesh(g, m); mesh.bind(this.skeleton, new THREE.Matrix4()); this.show(mesh); }
    const c = this.cloth = new Cloth(body, RIGS[kind].cloth), G = this.geometry;
    G.setAttribute('position', new THREE.BufferAttribute(c.positions, 3).setUsage(THREE.DynamicDrawUsage)); G.setAttribute('normal', new THREE.BufferAttribute(c.normals, 3).setUsage(THREE.DynamicDrawUsage)); G.setAttribute('uv', new THREE.BufferAttribute(c.uvs, 2)); G.setIndex(new THREE.BufferAttribute(c.index, 1));
    this.show(new THREE.Mesh(G, cloth));
  }
  private show(m: THREE.Mesh): void { m.castShadow = m.receiveShadow = true; m.frustumCulled = false; this.root.add(m); }

  /** 2단계 불씨를 켜거나 끈다. 부르지 않아도 포효 상태를 보면 스스로 켜진다. */
  setPhase(phase: 1 | 2): void { this.phase = phase; }
  hurt(): void { this.body.hurt(); this.glow.flash.value = 1; }
  deflect(perfect: boolean): void { this.body.deflect(perfect); }
  repelled(perfect: boolean): void { this.body.repelled(perfect); }
  danger(on: boolean): void { this.threat = on; }

  update(f: Fighter, dt: number, now: number): void {
    const { body, glow } = this, other = this.live[this.kind === 'player' ? 'boss' : 'player'], sec = dt / 1000;
    body.look = other && other.face.lengthSq() > 0 ? other.face : null; body.update(f, dt, now); this.face.copy(body.pos[HEAD]); this.face.y += 0.1 * body.scale;
    for (let i = 0; i < this.bones.length; i++) { this.bones[i].position.copy(body.pos[i]); this.bones[i].quaternion.copy(body.rot[i]); }
    this.cloth.update(dt); this.geometry.attributes.position.needsUpdate = this.geometry.attributes.normal.needsUpdate = true;
    if (f.state === 'phase' && f.t > 850) this.phase = 2;
    const want = this.kind === 'player' ? 0 : f.state === 'dead' ? Math.max(0.02, 0.9 - f.t / 3200) : this.phase === 2 ? (f.state === 'phase' ? 1.5 : 0.85) : 0.004;
    glow.heat.value += (want - glow.heat.value) * (1 - Math.exp(-(f.state === 'phase' ? 7 : 2.2) * sec)); glow.time.value = now / 1000;
    glow.flash.value *= Math.exp(-11 * sec); glow.danger.value += ((this.threat ? 1 : 0) - glow.danger.value) * (1 - Math.exp(-14 * sec));
  }
  dispose(): void { this.geometry.dispose(); this.skeleton.dispose(); for (const m of this.materials) m.dispose(); if (this.live[this.kind] === this) delete this.live[this.kind]; }
}

export async function loadWarriors(renderer: THREE.WebGLRenderer, progress?: Progress): Promise<(kind: Kind) => ActorView & { setPhase(phase: 1 | 2): void }> {
  const base = `${import.meta.env?.BASE_URL ?? './'}assets/warriors/`, gltf = new GLTFLoader(), images = new THREE.TextureLoader(); let done = 0; const total = 13;
  const step = <T>(p: Promise<T>): Promise<T> => p.then(r => { progress?.(++done, total); return r; });
  const image = (name: string, color = false) => step(images.loadAsync(`${base}${name}.webp`).then(t => { t.flipY = false; t.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); renderer.initTexture(t); return t; }));
  const load = async (kind: Kind): Promise<Assets> => {
    const [model, map, normalMap, orm, clothMap, clothNormal, glow] = await Promise.all([step(gltf.loadAsync(`${base}${kind}.glb`)), image(`${kind}_color`, true), image(`${kind}_normal`), image(`${kind}_orm`), image(`${kind}_cloth`, true), image(`${kind}_clothn`), kind === 'boss' ? image('boss_glow') : null]);
    const mesh = (n: string) => (model.scene.getObjectByName(n) as THREE.Mesh).geometry;
    const steel = new THREE.MeshStandardMaterial({ map, normalMap, aoMap: orm, roughnessMap: orm, metalnessMap: orm, roughness: 1, metalness: 1, emissiveMap: glow, emissive: 0xffffff });
    const cloth = new THREE.MeshStandardMaterial({ map: clothMap, normalMap: clothNormal, roughness: 0.93, metalness: 0, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, alphaTest: 0.5 });
    return { body: mesh('body'), shawl: mesh('shawl'), steel, cloth };
  };
  const [player, boss] = await Promise.all([load('player'), load('boss')]), live: Partial<Record<Kind, Warrior>> = {};
  return kind => new Warrior(kind, kind === 'player' ? player : boss, live);
}
