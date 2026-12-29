import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import type { Arena, Progress, Quality } from './contracts.ts';
import { patchFog, Sky, SUN } from './arena/atmosphere.ts';
import { noiseTexture, weather } from './arena/materials.ts';
import { ashfall, banners, embers, flames, grass, shared, smoke } from './arena/effects.ts';
import type { Banner } from './arena/effects.ts';

type V3 = [number, number, number];
const QUALITY = {
  low: { shadow: [1024, 1024], grass: 0.25, particles: 0.35, smoke: false, lights: 2, aniso: 2 },
  medium: { shadow: [2048, 2048], grass: 0.6, particles: 0.7, smoke: true, lights: 4, aniso: 4 },
  high: { shadow: [4096, 2048], grass: 1, particles: 1, smoke: true, lights: 4, aniso: 8 },
} as const;
const GRASS = 5000, ASH = 1500, EMBERS = 520;

/** 1단계와 2단계의 색. phase 0에서 1로 섞는다. */
const MOOD = {
  sun: [new THREE.Color(1, 0.50, 0.21), new THREE.Color(1, 0.33, 0.12)], sunPower: [11, 11.5],
  fog: [new THREE.Color(0.060, 0.080, 0.112), new THREE.Color(0.098, 0.052, 0.050)], density: [0.0115, 0.0135],
  sky: [new THREE.Color(0.42, 0.56, 0.80), new THREE.Color(0.66, 0.42, 0.44)], ground: [new THREE.Color(0.17, 0.16, 0.17), new THREE.Color(0.24, 0.11, 0.09)], fill: [0.75, 0.75],
  fire: [30, 52],
};

export async function loadArena(renderer: THREE.WebGLRenderer, progress?: Progress, base = import.meta.env.BASE_URL + 'assets/arena/'): Promise<Arena> {
  patchFog();
  const names = ['stone', 'paving', 'ground', 'masonry', 'bark', 'iron', 'statue', 'boulder', 'log'] as const;
  const total = names.length * 3 + 5; let loaded = 0;
  const step = <T>(p: Promise<T>) => p.then(v => { progress?.(++loaded, total); return v; });
  progress?.(0, total);
  const images = new THREE.TextureLoader(), textures: THREE.Texture[] = [];
  const tex = (file: string, color = false) => step(images.loadAsync(base + file)).then(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; if (color) t.colorSpace = THREE.SRGBColorSpace; textures.push(t); return t; });
  const get = (file: string) => step(fetch(base + file).then(r => { if (!r.ok) throw new Error(`${file}: ${r.status}`); return r; }));
  const [sets, skyMap, mountain, gltf, layout, heights] = await Promise.all([
    Promise.all(names.map(async n => { const [map, normalMap, rough] = await Promise.all([tex(n + '_c.webp', true), tex(n + '_n.webp'), tex(n + '_r.webp')]); return [n, { map, normalMap, rough }] as const; })),
    tex('sky.jpg'), tex('mountain.webp'),
    step(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(base + 'arena.glb')),
    get('layout.json').then(r => r.json() as Promise<{ braziers: V3[]; banners: Banner[] }>),
    get('height.bin').then(r => r.arrayBuffer()).then(b => new Float32Array(b)),
  ]);
  for (const t of [skyMap, mountain]) { t.wrapT = THREE.ClampToEdgeWrapping; }

  const group = new THREE.Group(); group.name = 'arena';
  const fog = new THREE.FogExp2(0, MOOD.density[0]);
  const noise = noiseTexture();

  // ---- 재질과 정적 메시
  const materials = new Map<string, THREE.MeshStandardMaterial>();
  const scale: Record<string, number> = { stone: 1.3, paving: 1.5, ground: 1.5, masonry: 1.2, statue: 1, boulder: 1, log: 1, bark: 1, iron: 0.6 };
  for (const [n, s] of sets) {
    const m = new THREE.MeshStandardMaterial({ map: s.map, normalMap: s.normalMap, roughnessMap: s.rough, metalness: n === 'iron' ? 0.35 : 0, normalScale: new THREE.Vector2(scale[n], scale[n]) });
    if (n === 'paving') m.roughness = 1.05;
    if (n === 'ground') m.color.setScalar(0.6);
    weather(m, noise, n === 'paving' || n === 'ground' ? n : n === 'stone' || n === 'masonry' || n === 'statue' || n === 'boulder' ? 'stone' : 'other');
    materials.set(n, m);
  }
  const coal = new THREE.MeshStandardMaterial({ color: 0x0c0908, roughness: 1, emissive: new THREE.Color(1, 0.2, 0.03), emissiveMap: materials.get('boulder')!.map, emissiveIntensity: 9 }); materials.set('coal', coal);
  gltf.scene.updateMatrixWorld(true);
  const statics: THREE.Mesh[] = []; gltf.scene.traverse(o => { if ((o as THREE.Mesh).isMesh) statics.push(o as THREE.Mesh); });
  for (const o of statics) {
    const label = (o.name.match(/^(coal|[a-z]+)_/) ? o.name : o.parent!.name).split('_');
    const old = o.material as THREE.Material; o.material = materials.get(old.name) ?? materials.get(label[0])!; old.dispose();
    o.receiveShadow = true; o.castShadow = label.includes('cast') && old.name !== 'coal' && !/^\d+f$/.test(label[1]); o.matrixAutoUpdate = false;
  }
  group.add(gltf.scene);

  // ---- 하늘과 빛
  const sky = new Sky(skyMap, mountain, fog.color); group.add(sky.mesh);
  const sun = new THREE.DirectionalLight(); sun.name = 'sun'; sun.position.copy(SUN).multiplyScalar(60); sun.castShadow = true; sun.shadow.normalBias = 0.035; sun.shadow.bias = -0.0002; sun.shadow.radius = 2.2;
  // 해가 낮아 바닥이 빛 쪽에서 납작하게 보이므로 세로 폭을 줄여 해상도를 아낀다
  Object.assign(sun.shadow.camera, { left: -25, right: 25, top: 17, bottom: -5, near: 14, far: 96 });
  const hemi = new THREE.HemisphereLight(); group.add(sun, sun.target, hemi);

  // ---- 불, 재, 천, 풀
  const fires = layout.braziers, fire = flames(fires), spark = embers(EMBERS, fires), ash = ashfall(ASH), cloth = banners(layout.banners);
  const plume = smoke([[-44, 12, 16, 44, 46], [48, 0, 46, 40, 40], [13, 18, -60, 48, 48]], fog.color);
  const n = 144, at = (x: number, z: number) => { const u = Math.min(n - 2, Math.max(0, (x + 36) / 72 * (n - 1))), v = Math.min(n - 2, Math.max(0, (z + 36) / 72 * (n - 1))), i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j; return (heights[j * n + i] * (1 - a) + heights[j * n + i + 1] * a) * (1 - b) + (heights[(j + 1) * n + i] * (1 - a) + heights[(j + 1) * n + i + 1] * a) * b; };
  const nd = noise.image.data as Uint8Array, noiseAt = (x: number, z: number) => nd[((((Math.floor(z * 11) % 256) + 256) % 256) * 256 + ((Math.floor(x * 11) % 256) + 256) % 256) * 4 + 1] / 255;
  const lawn = grass(GRASS, at, noiseAt);
  group.add(fire, spark, ash, cloth, plume, ...lawn);
  const lights = Array.from({ length: 4 }, () => { const l = new THREE.PointLight(0xff8a3c, 0, 17, 1.7); group.add(l); return { l, at: -1, k: 0 }; });

  // ---- 분위기
  let phase = 0, goal = 0, time = 0, fireK = 1, wantedLights = 4;
  const mix = (c: THREE.Color, [a, b]: THREE.Color[]) => c.copy(a).lerp(b, phase), num = ([a, b]: number[]) => a + (b - a) * phase;
  const mood = () => {
    mix(sun.color, MOOD.sun); sun.intensity = num(MOOD.sunPower); shared.sunColor.value.copy(sun.color).multiplyScalar(sun.intensity * 0.2);
    mix(fog.color, MOOD.fog); fog.density = num(MOOD.density); mix(hemi.color, MOOD.sky); mix(hemi.groundColor, MOOD.ground); hemi.intensity = num(MOOD.fill);
    sky.uniforms.phase.value = shared.phase.value = phase; fireK = num(MOOD.fire);
  };
  mood();
  const environment = sky.bake(renderer);

  const arena: Arena = {
    group, sun, environment, fog,
    update(dt, _now, camera) {
      const sec = Math.min(dt, 100) / 1000; time += sec; shared.time.value = time;
      if (phase !== goal) { phase = goal > phase ? Math.min(goal, phase + sec / 2) : Math.max(goal, phase - sec / 2); mood(); }
      const px = renderer.getDrawingBufferSize(size).y / (2 * Math.tan(THREE.MathUtils.degToRad((camera as THREE.PerspectiveCamera).fov ?? 58) / 2));
      (spark.material as THREE.ShaderMaterial).uniforms.px.value = (ash.material as THREE.ShaderMaterial).uniforms.px.value = px;
      // 카메라에 가까운 화로에만 실제 조명을 붙이고, 옮길 때는 서서히 끄고 켠다
      eye.setFromMatrixPosition(camera.matrixWorld);
      const near = fires.map((f, i) => [Math.hypot(f[0] - eye.x, f[2] - eye.z), i]).sort((a, b) => a[0] - b[0]).slice(0, wantedLights).map(x => x[1]);
      lights.forEach((s, i) => {
        if (!near.includes(s.at)) { s.k = Math.max(0, s.k - sec * 2.5); if (s.k === 0) { const free = near.find(q => !lights.some(o => o.at === q)); if (free !== undefined) { s.at = free; const f = fires[free]; s.l.position.set(f[0] * 0.985, f[1] + 0.75, f[2] * 0.985); } else s.at = -1; } }
        else s.k = Math.min(1, s.k + sec * 2.5);
        s.l.intensity = fireK * s.k * (0.86 + 0.09 * Math.sin(time * 11.3 + i * 2) + 0.07 * Math.sin(time * 17.9 + i * 5) + 0.05 * Math.sin(time * 29 + i));
      });
      coal.emissiveIntensity = (8 + 5 * phase) * (0.9 + 0.1 * Math.sin(time * 5));
    },
    setPhase(p) { goal = p - 1; },
    setQuality(q: Quality) {
      const c = QUALITY[q]; const [w, h] = c.shadow;
      if (sun.shadow.mapSize.x !== w || sun.shadow.mapSize.y !== h) { sun.shadow.mapSize.set(w, h); sun.shadow.map?.dispose(); sun.shadow.map = null; }
      for (const g of lawn) g.count = Math.floor(g.userData.full * c.grass);
      ash.geometry.setDrawRange(0, Math.floor(ASH * c.particles)); spark.geometry.setDrawRange(0, Math.floor(EMBERS * c.particles));
      plume.visible = c.smoke; wantedLights = c.lights; lights.forEach((s, i) => { s.l.visible = i < c.lights; if (i >= c.lights) { s.at = -1; s.k = 0; } });
      const max = Math.min(c.aniso, renderer.capabilities.getMaxAnisotropy()); for (const t of textures) if (t.anisotropy !== max) { t.anisotropy = max; t.needsUpdate = true; }
    },
  };
  const size = new THREE.Vector2(), eye = new THREE.Vector3();
  arena.setQuality('high');
  return arena;
}
