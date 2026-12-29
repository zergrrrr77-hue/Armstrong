// 전투장 뷰어. 주소 인자: ?cam=이름&phase=2&quality=low&clean
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { loadArena } from '../src/view/arena.ts';
import { Post } from '../src/view/post.ts';
import { SUN } from '../src/view/arena/atmosphere.ts';
import type { Quality } from '../src/view/contracts.ts';

const $ = (id: string) => document.getElementById(id)!;
const query = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ canvas: $('view') as HTMLCanvasElement, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75)); renderer.shadowMap.enabled = true; renderer.info.autoReset = false;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(56, 1, 0.1, 900);
const post = new Post(renderer), center = new THREE.Vector2(0.5, 0.5); // 게임과 같은 후처리
const orbit = new OrbitControls(camera, renderer.domElement); orbit.enableDamping = true; orbit.maxDistance = 60;
const arena = await loadArena(renderer, (a, b) => { $('stats').textContent = `불러오는 중 ${a}/${b}`; });
scene.add(arena.group); scene.fog = arena.fog; scene.environment = arena.environment;

// 크기와 가독성을 보기 위한 인형: 플레이어 1.8 m, 보스 1.22배
function dummy(color: number, scale: number): THREE.Group {
  const g = new THREE.Group(), m = new THREE.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.45 }), blade = new THREE.MeshStandardMaterial({ color: 0xb8c0c8, roughness: 0.25, metalness: 0.9 });
  const part = (r: number, l: number, x: number, y: number, z: number, rx = 0, rz = 0) => { const o = new THREE.Mesh(new THREE.CapsuleGeometry(r, l, 6, 14), m); o.position.set(x, y, z); o.rotation.set(rx, 0, rz); o.castShadow = o.receiveShadow = true; g.add(o); };
  part(0.17, 0.42, 0, 1.2, 0); part(0.11, 0.06, 0, 1.67, 0); part(0.085, 0.7, 0.13, 0.46, 0.08, -0.15); part(0.085, 0.7, -0.13, 0.46, -0.08, 0.15); part(0.06, 0.5, 0.27, 1.2, 0.1, -0.5, 0.25); part(0.06, 0.5, -0.27, 1.2, 0.1, -0.5, -0.25);
  const b = new THREE.Mesh(new THREE.BoxGeometry(0.035, 1.05, 0.012), blade); b.position.set(0.05, 1.45, 0.62); b.rotation.x = 0.75; b.castShadow = true; g.add(b); g.scale.setScalar(scale); return g;
}
const player = dummy(0x4a5560, 1), boss = dummy(0x4b3d38, 1.22); scene.add(player, boss);
let game = true;
/** 게임 카메라: 플레이어 자리와 바라보는 방위(도). 보스는 앞쪽 distance에 선다. */
function view(x: number, z: number, yaw: number, distance = 4): void {
  const a = yaw * Math.PI / 180, s = Math.sin(a), c = Math.cos(a), pitch = 0.2, back = 4.3 + Math.min(1.4, distance * 0.12), ahead = Math.min(1.5, distance * 0.24);
  player.position.set(x, 0, z); player.rotation.y = a; boss.position.set(x + s * distance, 0, z + c * distance); boss.rotation.y = a + Math.PI; player.visible = boss.visible = true;
  const fx = x + s * ahead, fz = z + c * ahead; camera.position.set(fx - s * back * Math.cos(pitch) - c * 0.6, 1.7 + Math.sin(pitch) * back, fz - c * back * Math.cos(pitch) + s * 0.6);
  orbit.target.set(fx - c * 0.42, 1.35, fz + s * 0.42); camera.lookAt(orbit.target); orbit.update(); game = true;
}
const CAMS: Record<string, () => void> = {
  시작: () => view(0, -5, 0, 9), 북동: () => view(0, 0, 45), 동: () => view(0, 0, 90), 남동: () => view(0, 0, 135), 남: () => view(0, 5, 180, 9), 남서: () => view(0, 0, 225), 서: () => view(0, 0, 270), 북서: () => view(0, 0, 315),
  끝남: () => view(0, -13.6, 0), 끝북: () => view(0, 13.6, 180), 끝동: () => view(13.6, 0, 270), 끝서: () => view(-13.6, 0, 90), 가장자리: () => view(8, 8, 45),
  조감: () => { camera.position.set(-20, 26, -34); orbit.target.set(0, 0, 0); game = false; }, 위: () => { camera.position.set(0, 40, -0.1); orbit.target.set(0, 0, 0); game = false; },
};
function row(id: string, names: string[], pick: (n: string) => void, start: string): void {
  for (const n of names) { const b = document.createElement('button'); b.textContent = n; b.setAttribute('aria-pressed', String(n === start)); b.onclick = () => { for (const o of $(id).children) o.setAttribute('aria-pressed', String(o === b)); pick(n); }; $(id).append(b); }
  pick(start);
}
row('cams', Object.keys(CAMS), n => CAMS[n](), query.get('cam') ?? '시작');
row('phase', ['1단계', '2단계'], n => arena.setPhase(n === '1단계' ? 1 : 2), query.get('phase') === '2' ? '2단계' : '1단계');
row('quality', ['low', 'medium', 'high'], n => { arena.setQuality(n as Quality); post.setQuality(n as Quality); resize(); }, query.get('quality') ?? 'high');
row('misc', ['인형 보기', '인형 숨기기'], n => { player.visible = boss.visible = n === '인형 보기'; }, '인형 보기');
if (query.has('clean')) $('panel').style.display = 'none';
function resize(): void { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); const s = renderer.getDrawingBufferSize(new THREE.Vector2()); post.resize(s.x, s.y); }
addEventListener('resize', resize); resize();

let last = performance.now(), frames = 0, since = last;
function frame(now: number, dt = Math.min(100, now - last)): void {
  last = now; if (!game) orbit.update(); else orbit.update();
  arena.update(dt, now, camera); renderer.info.reset(); camera.updateMatrixWorld(); post.render(scene, camera, SUN, now, center); frames++;
  if (now - since > 500) { const i = renderer.info.render; $('stats').textContent = `${(frames * 1000 / (now - since)).toFixed(0)} fps\n그리기 ${i.calls}회 · 삼각형 ${(i.triangles / 1000).toFixed(0)}k (그림자, 후처리 포함)`; frames = 0; since = now; }
}
if (!query.has('still')) renderer.setAnimationLoop(t => frame(t));
Object.assign(window, { viewer: { THREE, scene, camera, renderer, post, arena, orbit, cams: CAMS, view, player, boss, frame, ready: true } });
