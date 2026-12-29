// 서퍼와 보드의 모습. 움직임은 rider-solver.ts가 풀고, 여기서는 뼈 행렬과 재질만 다룬다. 그리기 호출은 셋(몸, 보드, 리쉬)이다.
import * as THREE from 'three';
import model64 from './rider.glb?inline'; // 스크립트에 담는다: 공개 링크에서는 .glb가 내려받기로 막힌다
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { LoadRider, RiderPose, RiderView } from './contracts.ts';
import { COUNT, REST, RiderSolver } from './rider-solver.ts';

const BASE = `${import.meta.env.BASE_URL}assets/rider/`, RING = 5, CUT = 2;
interface Assets { body: THREE.BufferGeometry; board: THREE.BufferGeometry; skin: THREE.MeshStandardMaterial; deck: THREE.MeshStandardMaterial; ink: THREE.Texture }

export class Rider implements RiderView {
  readonly root = new THREE.Group(); readonly tail = new THREE.Vector3(); readonly solver = new RiderSolver();
  private readonly body: THREE.SkinnedMesh; private readonly board: THREE.Mesh; private readonly leash: THREE.Mesh; private readonly line: THREE.MeshStandardMaterial;
  private readonly assets: Assets; private readonly glow = { value: new THREE.Color() }; private readonly fill = { value: 0 }; private readonly skeleton: THREE.Skeleton; private side = 1;
  constructor(assets: Assets) {
    this.assets = assets; const bones = REST.map(() => new THREE.Bone()); this.skeleton = new THREE.Skeleton(bones, bones.map(() => new THREE.Matrix4())); this.skeleton.computeBoneTexture(); this.skeleton.update = () => {}; // 행렬은 계산기가 바로 쓴다
    this.body = new THREE.SkinnedMesh(assets.body, assets.skin); this.body.bindMode = THREE.DetachedBindMode; this.body.bind(this.skeleton, new THREE.Matrix4());
    this.board = new THREE.Mesh(assets.board, assets.deck); this.board.matrixAutoUpdate = false;
    this.line = new THREE.MeshStandardMaterial({ color: 0xb4481f, roughness: 0.35, metalness: 0 }); this.leash = new THREE.Mesh(this.tube(), this.line);
    for (const m of [this.body, this.board, this.leash]) { m.frustumCulled = false; m.castShadow = true; m.receiveShadow = true; this.root.add(m); }
    this.root.name = 'rider'; for (const m of [assets.skin, assets.deck, this.line]) this.rim(m);
  }
  /** 결과 화면에서 바라볼 곳(월드). 보통 카메라의 위치를 준다. */
  reset(): void { this.solver.restart(); }
  lookAt(point: THREE.Vector3 | null): void { this.solver.gaze = point; }

  update(pose: RiderPose, dtSeconds: number): void {
    const s = this.solver; s.update(pose, dtSeconds); this.root.position.copy(pose.position); s.write(this.skeleton.boneMatrices as Float32Array); if (this.skeleton.boneTexture) this.skeleton.boneTexture.needsUpdate = true;
    this.board.matrix.compose(s.boardPos, s.boardQuat, ONE); this.board.matrixWorldNeedsUpdate = true; this.sweep();
    // 물보라 자리: 파고드는 쪽 레일의 뒤
    if (Math.abs(pose.lean) > 0.05) this.side = pose.lean < 0 ? -1 : 1; this.tail.set(-0.72, -0.01, 0.15 * this.side * Math.min(1, Math.abs(pose.lean) * 2)).applyQuaternion(s.boardQuat).add(s.boardPos).add(pose.position);
  }
  /** 어두운 물 앞에서도 윤곽이 읽히도록 가장자리에 하늘빛을 얹는다 */
  private rim(m: THREE.MeshStandardMaterial): void {
    m.onBeforeCompile = s => { s.uniforms.uRim = this.glow; s.uniforms.uFill = this.fill; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uRim; uniform float uFill;').replace('#include <lights_fragment_begin>', '#include <lights_fragment_begin>\n{ float e = 1. - clamp(dot(normal, normalize(vViewPosition)), 0., 1.); totalEmissiveRadiance += diffuseColor.rgb * uFill * vec3(1.25, .98, .84) + uRim * e * e * e * (.25 + diffuseColor.rgb); }'); }; const rim = m.onBeforeCompile, ink = m === this.assets.skin;
    // 몸 텍스처는 좌우가 거울이다. 타투만 따로 담아(R 왼쪽, G 오른쪽) 양쪽을 다르게 새긴다
    if (ink) m.onBeforeCompile = (s, r) => { rim.call(m, s, r); s.uniforms.uInk = { value: this.assets.ink }; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying float vLeft;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvLeft = position.x;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uInk; varying float vLeft;').replace('#include <map_fragment>', '#include <map_fragment>\n{ vec2 t = texture2D(uInk, vMapUv).rg; diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * .10 + vec3(.004, .013, .020), .94 * (vLeft > 0. ? t.r : t.g)); }'); };
    m.customProgramCacheKey = () => ink ? 'rider-ink' : 'rider-rim';
  }
  setLight(environment: THREE.Texture | null, intensity: number): void { const dark = THREE.MathUtils.clamp((intensity - 1) / 2, 0, 1); this.fill.value = 0.11 + 0.08 * dark; this.glow.value.setRGB(0.10 + 0.12 * dark, 0.10 + 0.34 * dark, 0.10 + 0.50 * dark); for (const m of [this.assets.skin, this.assets.deck, this.line]) { m.envMap = environment; m.envMapIntensity = intensity; m.needsUpdate = true; } }
  dispose(): void { this.skeleton.dispose(); this.assets.body.dispose(); this.assets.board.dispose(); this.assets.ink.dispose(); this.leash.geometry.dispose(); this.line.dispose(); for (const m of [this.assets.skin, this.assets.deck]) { m.map?.dispose(); m.normalMap?.dispose(); m.roughnessMap?.dispose(); m.dispose(); } }

  private tube(): THREE.BufferGeometry {
    const rows = (this.solver.leash.at.length - 1) * CUT + 1, g = new THREE.BufferGeometry(), index: number[] = []; g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(rows * RING * 3), 3).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(rows * RING * 3), 3).setUsage(THREE.DynamicDrawUsage));
    for (let i = 0; i < rows - 1; i++) for (let j = 0; j < RING; j++) { const a = i * RING + j, b = i * RING + (j + 1) % RING; index.push(a, b, a + RING, b, b + RING, a + RING); } g.setIndex(index); return g;
  }
  private sweep(): void {
    const at = this.solver.leash.at, g = this.leash.geometry, p = g.attributes.position.array as Float32Array, n = g.attributes.normal.array as Float32Array, last = at.length - 1; N.set(0, 1, 0); let o = 0;
    for (let i = 0; i <= last * CUT; i++) {
      const s = Math.min(last - 1, Math.floor(i / CUT)), u = i / CUT - s, a = at[Math.max(0, s - 1)], b = at[s], c = at[s + 1], d = at[Math.min(last, s + 2)], u2 = u * u, u3 = u2 * u; // 점 사이를 캣멀롬으로 잇는다
      const k0 = -0.5 * u3 + u2 - 0.5 * u, k1 = 1.5 * u3 - 2.5 * u2 + 1, k2 = -1.5 * u3 + 2 * u2 + 0.5 * u, k3 = 0.5 * u3 - 0.5 * u2, h0 = -1.5 * u2 + 2 * u - 0.5, h1 = 4.5 * u2 - 5 * u, h2 = -4.5 * u2 + 4 * u + 0.5, h3 = 1.5 * u2 - u;
      P.set(0, 0, 0).addScaledVector(a, k0).addScaledVector(b, k1).addScaledVector(c, k2).addScaledVector(d, k3); T.set(0, 0, 0).addScaledVector(a, h0).addScaledVector(b, h1).addScaledVector(c, h2).addScaledVector(d, h3); if (T.lengthSq() < 1e-10) T.set(1, 0, 0); T.normalize();
      N.addScaledVector(T, -N.dot(T)); if (N.lengthSq() < 1e-6) N.set(T.y, -T.x, 0.1); N.normalize(); Q.crossVectors(T, N); const r = i === 0 || i === last * CUT ? 0.007 : 0.0048;
      for (let j = 0; j < RING; j++) { const x = COS[j], y = SIN[j], nx = N.x * x + Q.x * y, ny = N.y * x + Q.y * y, nz = N.z * x + Q.z * y; p[o] = P.x + nx * r; p[o + 1] = P.y + ny * r; p[o + 2] = P.z + nz * r; n[o++] = nx; n[o++] = ny; n[o++] = nz; }
    }
    g.attributes.position.needsUpdate = g.attributes.normal.needsUpdate = true;
  }
}
const ONE = new THREE.Vector3(1, 1, 1), P = new THREE.Vector3(), T = new THREE.Vector3(), N = new THREE.Vector3(), Q = new THREE.Vector3(), COS = Array.from({ length: RING }, (_, i) => Math.cos(i / RING * Math.PI * 2)), SIN = Array.from({ length: RING }, (_, i) => Math.sin(i / RING * Math.PI * 2));

export const loadRider: LoadRider = async (renderer, progress) => {
  const names = ['rider_color', 'rider_normal', 'rider_orm', 'board_color', 'board_orm', 'rider_ink'], total = names.length + 1; let loaded = 0;
  const step = <V>(p: Promise<V>) => p.then(v => { progress?.(++loaded, total); return v; }), images = new THREE.TextureLoader();
  const image = (name: string) => step(images.loadAsync(`${BASE}${name}.webp`).then(t => { t.flipY = false; t.colorSpace = name.endsWith('color') ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy()); renderer.initTexture(t); return t; }));
  const [model, map, normalMap, orm, deckMap, deckOrm, ink] = await Promise.all([step(new GLTFLoader().parseAsync(Uint8Array.from(atob(model64.slice(model64.indexOf(',') + 1)), c => c.charCodeAt(0)).buffer, '')), ...names.map(image)] as const) as unknown as [{ scene: THREE.Group }, THREE.Texture, THREE.Texture, THREE.Texture, THREE.Texture, THREE.Texture, THREE.Texture];
  const geometry = (n: string) => (model.scene.getObjectByName(n) as THREE.Mesh).geometry;
  const skin = new THREE.MeshStandardMaterial({ map, normalMap, aoMap: orm, roughnessMap: orm, roughness: 1, metalness: 0 }), deck = new THREE.MeshStandardMaterial({ map: deckMap, roughnessMap: deckOrm, roughness: 1, metalness: 0 });
  if (COUNT > 128) throw new Error('뼈가 너무 많습니다'); return new Rider({ body: geometry('body'), board: geometry('board'), skin, deck, ink });
};
