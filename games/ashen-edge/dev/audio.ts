// 사운드보드: 모든 사건과 곡을 눌러 들어 보고, 봇이 치른 전투를 그대로 재생한다.
// 다른 페이지에서는 mountSoundboard(요소, new Sound())로 다시 쓴다.
import { MUSIC, SFX, Sound } from '../src/audio.ts';
import type { MusicState, SfxName } from '../src/audio.ts';
import { World } from '../src/sim/world.ts';
import type { GameEvent } from '../src/sim/world.ts';
import type { AttackId } from '../src/sim/tuning.ts';
import { fight } from '../tests/bots.ts';

type Frame = { t: number; player: { x: number; z: number }; boss: { x: number; z: number }; yaw: number; events: GameEvent[]; steps: ['player' | 'boss', number][] };

/** 봇 전투를 돌려 사건, 위치, 발걸음을 실제 시간 순서로 기록한다. */
export function recordFight(seed: number, errorMs = 28, missRate = 0.12): Frame[] {
  const frames: Frame[] = [], original = World.prototype.step, stride = { player: 0, boss: 0 };
  let t = 0;
  World.prototype.step = function (dt, input) {
    original.call(this, dt, input); t += dt / 1000;
    const steps: Frame['steps'] = [];
    if (this.hitstop <= 0) for (const who of ['player', 'boss'] as const) {
      const f = this[who], v = Math.hypot(f.vx, f.vz);
      if (f.state !== 'move' && f.state !== 'guard') continue;
      if ((stride[who] += v * dt / 1000) > (who === 'boss' ? 1.15 : 1.5)) { stride[who] = 0; steps.push([who, v]); }
    }
    if (this.events.length || steps.length) frames.push({
      t, steps, events: [...this.events], player: { x: this.player.x, z: this.player.z }, boss: { x: this.boss.x, z: this.boss.z },
      yaw: Math.atan2(this.boss.x - this.player.x, this.boss.z - this.player.z),
    });
  };
  try { fight(seed, { errorMs, missRate }); } finally { World.prototype.step = original; }
  return frames;
}

export function playFrame(sound: Sound, f: Frame): void {
  sound.setSource('player', f.player.x, f.player.z); sound.setSource('boss', f.boss.x, f.boss.z);
  sound.setListener(f.player.x - Math.sin(f.yaw) * 4.2, f.player.z - Math.cos(f.yaw) * 4.2, f.yaw); // 플레이어 뒤의 카메라
  for (const e of f.events) {
    sound.play(e);
    if (e.type === 'phase') sound.setMusic('fight2');
    if (e.type === 'end') sound.setMusic(e.won ? 'victory' : 'defeat');
  }
  for (const [who, v] of f.steps) sound.footstep(who, v);
}

export function mountSoundboard(root: HTMLElement, sound: Sound): void {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', parent: HTMLElement = root) => { const n = document.createElement(tag); n.textContent = text; parent.append(n); return n; };
  const button = (row: HTMLElement, text: string, run: () => void, key = false) => { const b = el('button', text, row); b.type = 'button'; if (key) b.className = 'key'; b.onclick = () => { sound.unlock(); run(); log.textContent = text; }; return b; };
  const group = (title: string) => { el('h2', title); const row = el('div'); row.className = 'row'; return row; };
  let angle = 0, distance = 2, streak = 0, timer = 0;
  const spot = () => ({ x: Math.sin(angle) * distance, z: 4.2 + Math.cos(angle) * distance });
  const position = () => { const p = spot(); sound.setListener(0, 0, 0); sound.setSource('boss', p.x, p.z); sound.setSource('player', 0, 4.2); };

  el('h1', '사운드보드');
  const log = el('p', '소리를 받는 중'); log.id = 'log'; log.setAttribute('role', 'status');
  void sound.load((a, b) => { if (a < b) log.textContent = `소리를 받는 중 ${a} / ${b}`; else log.textContent = '모두 받았습니다'; });

  const controls = el('div'); controls.className = 'controls';
  const slider = (name: string, min: number, max: number, value: number, unit: string, set: (v: number) => void) => {
    const label = el('label', name, controls), out = el('output', value + unit, label), input = el('input', '', label);
    input.type = 'range'; input.min = String(min); input.max = String(max); input.value = String(value);
    input.oninput = () => { out.textContent = input.value + unit; set(Number(input.value)); };
  };
  slider('전체 음량', 0, 100, 70, '%', v => sound.setVolume(v / 100));
  slider('음악 음량', 0, 100, 100, '%', v => sound.setMusicVolume(v / 100));
  slider('보스 방향', -180, 180, 0, '°', v => { angle = -v * Math.PI / 180; position(); }); // 앞이 +z일 때 오른쪽은 -x다
  slider('보스 거리', 1, 20, 2, 'm', v => { distance = v; position(); });
  position();

  const music = group('음악'), names: Record<MusicState, string> = { title: '타이틀', fight1: '1단계 전투', fight2: '2단계 전투', victory: '승리', defeat: '패배', off: '끄기' };
  const states = [...MUSIC, 'off'] as MusicState[];
  const buttons = states.map(s => button(music, names[s], () => { sound.setMusic(s); buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(states[i] === s))); }));

  const at = () => spot(), parry = (perfect: boolean, melee = true): GameEvent => ({ type: 'parry', melee, perfect, streak: perfect ? streak = streak % 9 + 1 : streak = 0, x: 0, z: 5 });
  const defence = group('방어');
  button(defence, '완벽 패링 (누를수록 상승)', () => sound.play(parry(true)), true); button(defence, '패링', () => sound.play(parry(false)));
  button(defence, '불의 검기 반사', () => sound.play(parry(true, false)), true);
  button(defence, '막기', () => sound.play({ type: 'guard', on: 'player', x: 0, z: 5 })); button(defence, '보스가 막음', () => sound.play({ type: 'guard', on: 'boss', ...at() }));
  button(defence, '구르기', () => sound.play({ type: 'dodge' })); button(defence, '회피 성공', () => sound.play({ type: 'evade' })); button(defence, '회복', () => sound.play({ type: 'heal' }));

  const wounds = group('타격'), hit = (attack: AttackId, on: 'player' | 'boss'): GameEvent => ({ type: 'hit', on, attack, damage: 14, ...at() });
  button(wounds, '가벼운 타격', () => sound.play(hit('light1', 'boss'))); button(wounds, '강한 타격', () => sound.play(hit('heavy', 'boss'))); button(wounds, '반격', () => sound.play(hit('riposte', 'boss')));
  button(wounds, '결정타', () => sound.play(hit('deathblow', 'boss')), true); button(wounds, '맞음', () => sound.play(hit('slash', 'player'))); button(wounds, '크게 맞음', () => sound.play(hit('overhead', 'player')));
  button(wounds, '보스 자세 붕괴', () => sound.play({ type: 'broken', who: 'boss', ...at() }), true); button(wounds, '내 자세 붕괴', () => sound.play({ type: 'broken', who: 'player', x: 0, z: 4.2 }));

  const warn = group('보스 예고'), attacks: [AttackId, string][] = [['slash', '베기'], ['backslash', '되베기'], ['counter', '맞받아치기'], ['thrust', '찌르기'], ['overhead', '내려치기'], ['leap', '도약'], ['flurryR', '연타'], ['delay', '멈췄다 내려치기'], ['wave', '불의 검기']];
  button(warn, '막을 수 없는 휩쓸기', () => sound.play({ type: 'telegraph', attack: 'sweep', perilous: true }), true);
  for (const [attack, name] of attacks) button(warn, name, () => sound.play({ type: 'telegraph', attack, perilous: false }));

  const swings = group('휘두르기와 불');
  for (const [attack, name] of [['light1', '가볍게'], ['heavy', '강하게'], ['riposte', '반격']] as [AttackId, string][]) button(swings, name, () => sound.play({ type: 'swing', who: 'player', attack }));
  for (const [attack, name] of [['slash', '보스 베기'], ['overhead', '보스 내려치기'], ['flurryR', '보스 연타']] as [AttackId, string][]) button(swings, name, () => sound.play({ type: 'swing', who: 'boss', attack }));
  button(swings, '검기 발사', () => sound.play({ type: 'wave', yaw: 0, ...at() })); button(swings, '검기 폭발', () => sound.play({ type: 'waveHit', ...at() }));

  const scene = group('장면과 움직임');
  button(scene, '격노', () => sound.play({ type: 'phase' }), true); button(scene, '승리하는 순간', () => sound.play({ type: 'end', won: true })); button(scene, '쓰러지는 순간', () => sound.play({ type: 'end', won: false }));
  button(scene, '내 발소리', () => sound.footstep('player', 5.4)); button(scene, '보스 발소리', () => sound.footstep('boss', 2)); button(scene, '옷자락', () => sound.foley('player')); button(scene, '갑옷', () => sound.foley('boss'));

  const demo = group('봇이 치른 전투');
  const stop = () => { clearTimeout(timer); timer = 0; };
  button(demo, '전투 재생', () => {
    stop(); const frames = recordFight(1 + Math.floor(Math.random() * 1000)), from = performance.now(); let i = 0;
    sound.setMusic('fight1');
    const tick = () => { while (i < frames.length && frames[i]!.t * 1000 <= performance.now() - from) playFrame(sound, frames[i++]!); if (i < frames.length) timer = window.setTimeout(tick, 4); };
    tick();
  }, true);
  button(demo, '멈추기', () => { stop(); sound.setMusic('off'); position(); });

  const raw = group('개별 음원'); for (const name of SFX) button(raw, name, () => sound.emit(name as SfxName));
}

const board = document.getElementById('board');
if (board) mountSoundboard(board, new Sound());

// 화면 없는 검사용: 실제 엔진으로 장면을 렌더해 PCM을 돌려준다 (asset-studio/audio/mixtest.mjs)
type Shot = { t: number; run: (s: Sound) => void };
async function render(seconds: number, shots: Shot[], fetchFile?: (f: string) => Promise<ArrayBuffer>): Promise<{ pcm: string; peak: number }> {
  const c = new OfflineAudioContext(2, Math.ceil(seconds * 48000), 48000), sound = new Sound({ context: c, fetchFile });
  sound.setVolume(1); await sound.load();
  const slots = new Map<number, Shot[]>();
  for (const s of shots) { const k = Math.round(s.t * 375); slots.set(k, [...slots.get(k) ?? [], s]); } // 128표본 단위
  for (const [k, list] of slots) if (k / 375 < seconds) void c.suspend(k / 375).then(() => { for (const s of list) s.run(sound); return c.resume(); });
  const out = await c.startRendering(), a = out.getChannelData(0), b = out.getChannelData(1), data = new Float32Array(a.length * 2);
  let peak = 0;
  for (let i = 0; i < a.length; i++) { data[i * 2] = a[i]!; data[i * 2 + 1] = b[i]!; peak = Math.max(peak, Math.abs(a[i]!), Math.abs(b[i]!)); }
  const bytes = new Uint8Array(data.buffer); let text = '';
  for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return { pcm: btoa(text), peak };
}
if (import.meta.env.DEV) Object.assign(window, { audioLab: { render, recordFight, playFrame } });
