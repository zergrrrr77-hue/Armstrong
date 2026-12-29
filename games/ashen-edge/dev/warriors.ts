// 전투원 뷰어. 주소 인자: ?who=boss&clip=slash&cam=게임&phase=2&plain&clean&still
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { ATTACKS, BOSS, PLAYER } from '../src/sim/tuning.ts';
import type { AttackId } from '../src/sim/tuning.ts';
import { World } from '../src/sim/world.ts';
import type { Fighter, State } from '../src/sim/world.ts';
import { Post } from '../src/view/post.ts';
import { loadWarriors } from '../src/view/warrior.ts';

type Kind = 'player' | 'boss';
type Actor = ReturnType<Awaited<ReturnType<typeof loadWarriors>>>;
const $ = (id: string) => document.getElementById(id)!, query = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ canvas: $('view') as HTMLCanvasElement, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75)); renderer.shadowMap.enabled = true; renderer.info.autoReset = false;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1, 0.1, 900), post = new Post(renderer), center = new THREE.Vector2(0.5, 0.5), sunDirection = new THREE.Vector3(0.35, 0.32, 0.88).normalize();
const orbit = new OrbitControls(camera, renderer.domElement); orbit.enableDamping = true;

// ---- 배경: 기본은 게임 전투장, plain이면 색을 보기 좋은 단순 무대 ----
let arena: { update(dt: number, now: number, c: THREE.Camera): void } | null = null;
if (!query.has('plain')) {
  const { loadArena } = await import('../src/view/arena.ts'), a = await loadArena(renderer); arena = a;
  scene.add(a.group); scene.fog = a.fog; scene.environment = a.environment; a.setPhase(query.get('phase') === '2' ? 2 : 1); a.setQuality('high'); sunDirection.copy(a.sun.position).sub(a.sun.target.position).normalize();
} else {
  const sun = new THREE.DirectionalLight(0xffb27a, 4.2); sun.position.copy(sunDirection).multiplyScalar(20); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 1, far: 50 }); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
  const sky = new THREE.Mesh(new THREE.SphereGeometry(100, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { s: { value: sunDirection } }, vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 d;uniform vec3 s;void main(){vec3 n=normalize(d);float k=max(0.,dot(n,s));vec3 c=mix(vec3(.42,.25,.17),vec3(.13,.17,.25),smoothstep(-.05,.6,n.y));gl_FragColor=vec4(mix(vec3(.06,.05,.045),c,smoothstep(-.1,.02,n.y))+vec3(5.,2.4,1.)*pow(k,60.)+vec3(.8,.35,.12)*pow(k,5.),1.);}' }));
  const floor = new THREE.Mesh(new THREE.CircleGeometry(40, 48), new THREE.MeshStandardMaterial({ color: 0x4a443d, roughness: 0.95 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true;
  const grid = new THREE.GridHelper(40, 40, 0x000000, 0x000000); (grid.material as THREE.Material).transparent = true; (grid.material as THREE.Material).opacity = 0.25; grid.position.y = 0.002;
  scene.add(sun, sun.target, floor, grid, sky, new THREE.HemisphereLight(0x8fa8c8, 0x2a2420, 0.35)); scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new THREE.Scene().add(sky.clone())).texture;
}

// ---- 동작 목록: 시뮬레이션과 같은 속도로 몸을 옮긴다 ----
interface Clip { ms: number; state?: State; attack?: AttackId; move?: [number, number]; speed?: number; after?: number; fire?: 'deflect' | 'repelled' | 'hurt' }
const walks = (s: number, state: State = 'move'): Record<string, Clip> => ({ 앞: { ms: 2400, move: [0, 1], speed: s, state }, 뒤: { ms: 2000, move: [0, -1], speed: s, state }, 왼쪽: { ms: 2000, move: [1, 0], speed: s, state }, 오른쪽: { ms: 2000, move: [-1, 0], speed: s, state } });
const rename = (a: string, r: Record<string, Clip>) => Object.fromEntries(Object.entries(r).map(([k, c]) => [`${a} ${k}`, c]));
const attacks = (ids: AttackId[]) => Object.fromEntries(ids.map(id => [id, { ms: ATTACKS[id].startup + ATTACKS[id].active + ATTACKS[id].recovery, state: 'attack', attack: id, after: 300 } as Clip]));
const CLIPS: Record<Kind, Record<string, Clip>> = {
  player: { 대기: { ms: 4000 }, ...rename('달리기', walks(PLAYER.run)), ...rename('방어 걸음', walks(PLAYER.guardWalk, 'guard')), 방어: { ms: 900, state: 'guard' }, 패링: { ms: 350, state: 'parry', after: 300 }, '패링 성공': { ms: 700, state: 'parry', fire: 'deflect' },
    ...rename('회피', Object.fromEntries(Object.entries(walks(0, 'dodge')).map(([k, c]) => [k, { ...c, ms: PLAYER.dodge, after: 300 }]))), 회복: { ms: PLAYER.healTime, state: 'heal', after: 300 }, 맞음: { ms: PLAYER.hitstun, state: 'hit', after: 300, fire: 'hurt' }, 무너짐: { ms: PLAYER.guardBreak, state: 'broken', after: 300 }, 죽음: { ms: 2600, state: 'dead' }, ...attacks(['light1', 'light2', 'light3', 'heavy', 'riposte', 'deathblow']) },
  boss: { 대기: { ms: 4000 }, ...rename('걷기', walks(BOSS.walk)), '추격 앞': { ms: 2400, move: [0, 1], speed: BOSS.chase }, 방어: { ms: 900, state: 'guard' }, 튕김: { ms: BOSS.recoil, state: 'recoil', after: 300, fire: 'repelled' }, 무너짐: { ms: BOSS.broken, state: 'broken', after: 300 }, 포효: { ms: BOSS.phaseChange, state: 'phase', after: 500 }, 죽음: { ms: 4000, state: 'dead' },
    ...attacks(['slash', 'backslash', 'thrust', 'overhead', 'sweep', 'leap', 'counter', 'flurryR', 'flurryL', 'delay', 'wave']) },
};
const make = await loadWarriors(renderer, (a, b) => { $('stats').textContent = `불러오는 중 ${a}/${b}`; });
const PRE = 700; // 앞선 대기 시간
let actors: Record<Kind, Actor>, f: Record<Kind, Fighter>, who = (query.get('who') as Kind) ?? 'player', clip = query.get('clip') ?? '대기', at = -PRE, clock = 0, phase: 1 | 2 = query.get('phase') === '2' ? 2 : 1, both = true, fired = false, cpu = 0, loop = true, gap = 3.2;

function restart(): void {
  if (actors) for (const a of Object.values(actors)) { scene.remove(a.root); a.dispose(); }
  actors = { player: make('player'), boss: make('boss') }; const w = new World(1); f = { player: w.player, boss: w.boss }; scene.add(actors.player.root, actors.boss.root); actors.boss.setPhase(phase);
  const o = who === 'player' ? 'boss' : 'player'; f[who].x = f[who].z = 0; f[who].yaw = 0; f[o].x = 0; f[o].z = gap; f[o].yaw = Math.PI; actors[o].root.visible = both; at = -PRE; clock = 0; fired = false;
}
/** 고정 간격으로 ms만큼 진행한다. */
function advance(ms: number, step = 1000 / 120): void {
  const me = f[who], c = CLIPS[who][clip];
  for (let left = ms; left > 1e-6; left -= step) {
    const dt = Math.min(step, left), t = at + dt; at = t; clock += dt; me.vx = me.vz = 0;
    if (t < 0 || t > c.ms) { me.state = c.state === 'dead' && t > 0 ? 'dead' : 'move'; me.attack = null; me.t = c.state === 'dead' ? t : 0; }
    else {
      me.state = c.state ?? 'move'; me.attack = c.attack ?? null; me.t = t; if (c.fire && !fired) { fired = true; if (c.fire === 'hurt') actors[who].hurt(); else actors[who][c.fire](true); }
      let s = c.speed ?? 0; if (c.state === 'dodge') s = PLAYER.dodgeDistance / (PLAYER.dodge / 1000) * 2 * (1 - t / PLAYER.dodge);
      if (c.move) { me.vx = c.move[0] * s; me.vz = c.move[1] * s; }
      if (c.attack) { const a = ATTACKS[c.attack], from = a.startup * 0.45, to = a.startup + a.active * 0.5; if (t > from && t < to) me.vz = a.lunge / ((to - from) / 1000) * (query.has('stay') ? 0 : 1); }
    }
    me.x += me.vx * dt / 1000; me.z += me.vz * dt / 1000;
    const begin = performance.now(); for (const k of ['player', 'boss'] as const) actors[k].update(f[k], dt, clock); cpu += (performance.now() - begin - cpu) * 0.02;
  }
}
function select(k: Kind, name: string, p: 1 | 2 = phase): void { who = k; clip = name; phase = p; restart(); }
function seek(t: number): void { restart(); advance(t + PRE); }

// ---- 카메라 ----
let cam = query.get('cam') ?? '게임';
const CAMS: Record<string, (c: THREE.Vector3, l: THREE.Vector3, S: number) => void> = {
  게임: (c, l) => { c.set(-0.6, 2.56, -4.2); l.set(-0.42, 1.35, 0.8); }, 정면: (c, l, S) => { c.set(0, 1.25 * S, 3.4 * S); l.set(0, 0.95 * S, 0); }, 비스듬히: (c, l, S) => { c.set(2.1 * S, 1.3 * S, 2.7 * S); l.set(0, 0.95 * S, 0); }, 옆: (c, l, S) => { c.set(-3.6 * S, 1.1 * S, 0.3); l.set(0, 0.9 * S, 0.3); }, 뒤: (c, l, S) => { c.set(-1.0 * S, 1.4 * S, -3.2 * S); l.set(0, 0.95 * S, 0); },
  얼굴: (c, l, S) => { c.set(0.45 * S, 1.66 * S, 1.35 * S); l.set(0, 1.52 * S, 0); }, 상체: (c, l, S) => { c.set(0.9 * S, 1.5 * S, 1.7 * S); l.set(0, 1.25 * S, 0); }, 등: (c, l, S) => { c.set(-0.7 * S, 1.6 * S, -1.8 * S); l.set(0, 1.2 * S, 0); }, 다리: (c, l, S) => { c.set(1.0 * S, 0.7 * S, 1.5 * S); l.set(0, 0.45 * S, 0); }, 자유: () => {},
};
const P = new THREE.Vector3();
function place(): void { const g = CAMS[cam]; if (cam === '자유') { orbit.update(); return; } const S = who === 'boss' && cam !== '게임' ? 1.22 : 1; g(camera.position, orbit.target, S); P.set(f[who].x, 0, f[who].z); camera.position.add(P); orbit.target.add(P); camera.lookAt(orbit.target); }
orbit.addEventListener('start', () => { cam = '자유'; press('cams', cam); });
function press(id: string, name: string): void { for (const b of $(id).children) b.setAttribute('aria-pressed', String(b.textContent === name)); }
function row(id: string, names: string[], pick: (n: string) => void, start: string): void { $(id).replaceChildren(...names.map(n => { const b = document.createElement('button'); b.textContent = n; b.onclick = () => { press(id, n); pick(n); }; return b; })); press(id, start); }
function clips(): void { row('clips', Object.keys(CLIPS[who]), n => { select(who, n); playing = true; }, clip); }

let playing = !query.has('still'), speed = 1;
row('who', ['검사', '재의 검객', '재의 검객 2단계'], n => { select(n === '검사' ? 'player' : 'boss', '대기', n.endsWith('2단계') ? 2 : 1); clips(); }, who === 'player' ? '검사' : phase === 2 ? '재의 검객 2단계' : '재의 검객');
row('cams', Object.keys(CAMS), n => { cam = n; }, cam); row('misc', ['상대 보기', '상대 숨기기'], n => { both = n === '상대 보기'; actors[who === 'player' ? 'boss' : 'player'].root.visible = both; }, '상대 보기');
row('speed', ['1', '0.5', '0.2', '0.05'], n => { speed = Number(n); }, '1');
$('play').onclick = () => { playing = !playing; $('play').textContent = playing ? '멈춤' : '재생'; };
const slider = $('time') as HTMLInputElement; slider.oninput = () => { playing = false; $('play').textContent = '재생'; const c = CLIPS[who][clip]; seek(Number(slider.value) * (c.ms + (c.after ?? 0))); };
if (query.has('clean')) $('panel').style.display = $('bar').style.display = 'none';
function resize(): void { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); const s = renderer.getDrawingBufferSize(new THREE.Vector2()); post.resize(s.x, s.y); }
addEventListener('resize', resize); post.setQuality('high'); resize(); restart(); clips();

function draw(dt: number): void {
  place(); camera.updateMatrixWorld(); arena?.update(dt, clock, camera); renderer.info.reset(); post.render(scene, camera, sunDirection, clock, center);
  const c = CLIPS[who][clip], a = c.attack ? ATTACKS[c.attack] : null; slider.value = String(Math.max(0, at) / (c.ms + (c.after ?? 0)));
  $('label').textContent = `${clip} ${Math.max(0, at).toFixed(0)} / ${c.ms}ms${a ? at < a.startup ? ' 준비' : at < a.startup + a.active ? ' 판정' : ' 후딜' : ''}`;
  const i = renderer.info.render; $('stats').textContent = `그리기 ${i.calls}회 · 삼각형 ${(i.triangles / 1000).toFixed(0)}k\n두 전투원 계산 ${cpu.toFixed(2)}ms`;
}
let last = performance.now();
if (!query.has('still')) renderer.setAnimationLoop(now => {
  const dt = Math.min(50, now - last); last = now;
  if (playing) { advance(dt * speed, dt * speed || 1); const c = CLIPS[who][clip]; if (loop && at > c.ms + (c.after ?? 0) + (c.state === 'dead' ? 1500 : 0)) restart(); }
  draw(dt);
});
Object.assign(window, { viewer: { select, seek, advance, draw, restart, clips: CLIPS, camera, orbit, renderer, scene, get actors() { return actors; }, get cpu() { return cpu; }, set cam(n: string) { cam = n; }, set both(b: boolean) { both = b; }, set gap(g: number) { gap = g; }, ready: true } });
