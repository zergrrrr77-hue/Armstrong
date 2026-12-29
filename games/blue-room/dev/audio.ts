// 사운드보드: 연속음, 효과음, 음악을 하나씩 들어 보고 40초짜리 가상 라이딩을 재생한다.
// asset-studio/surf-audio/render.mjs는 같은 대본을 화면 없이 렌더해 음량을 잰다.
import { CUES, Sound } from '../src/audio.ts';
import type { MusicState } from '../src/audio.ts';
import type { Cue, Spot, SurfMix } from '../src/view/contracts.ts';

const CALM: SurfMix = { speed: 0, carve: 0, curl: 24, tube: 0, air: 0, under: 0 };
const CUE_NAMES: Record<Cue, string> = {
  ui: '버튼', start: '시작', popup: '일어서기', carve: '카빙', spray: '물보라', lip: '입술이 떨어짐', launch: '도약', grab: '보드 잡기', land: '착지', landHard: '거친 착지',
  tubeIn: '배럴 진입', tubeOut: '배럴 탈출', close: '파도가 닫힘', wobble: '흔들림', wipeout: '와이프아웃', score: '점수 (누를수록 상승)', best: '최고 기록', result: '결과',
};
const SPOTS: Record<Spot, string> = { dawn: '새벽', noon: '한낮', night: '밤' };
const STATES: Record<MusicState, string> = { title: '타이틀', ride: '라이딩', flow: '몰입', result: '결과', off: '끄기' };

// ---------- 40초 대본 ----------
type Key = [t: number, value: number];
const at = (keys: Key[], t: number) => {
  let i = keys.findIndex(k => k[0] > t);
  if (i < 0) return keys[keys.length - 1]![1];
  if (i === 0) return keys[0]![1];
  const [a, x] = keys[i - 1]!, [b, y] = keys[i]!, k = (t - a) / (b - a);
  return x + (y - x) * k * k * (3 - 2 * k);
};
const SPEED: Key[] = [[0, 0.5], [2, 2.5], [3, 6], [5, 9], [6, 7.5], [8, 11], [9, 8.5], [11.8, 13], [13.3, 11], [17, 9], [22, 12], [24, 14], [27, 10], [30, 13], [31.6, 8], [34, 6], [34.4, 1], [40, 0]];
const CARVE: Key[] = [[4.4, 0], [4.9, 0.7], [5.6, 0], [7, 0], [7.5, 0.9], [8.3, 0], [9.6, 0], [10.2, 1], [11, 0], [14.6, 0], [15.1, 0.8], [15.8, 0], [25.6, 0], [26.1, 1], [27, 0], [28.2, 0], [28.6, 0.8], [29.2, 0], [32, 0], [32.4, 0.5], [33.4, 0]];
const CURL: Key[] = [[0, 22], [3, 12], [8, 9], [12, 11], [16, 5], [18, 1.5], [23.5, 1.5], [25, 8], [30, 9], [33, 3], [34, 0], [36, 12], [40, 24]];
const TUBE: Key[] = [[17.9, 0], [18.9, 1], [23.7, 1], [24.1, 0]];
const AIR: Key[] = [[11.9, 0], [12.1, 1], [13.2, 1], [13.35, 0], [30, 0], [30.2, 1], [31.5, 1], [31.6, 0]];
const UNDER: Key[] = [[34.2, 0], [34.5, 1], [36.4, 1], [37.4, 0]];
export const rideMix = (t: number): SurfMix => ({ speed: at(SPEED, t), carve: at(CARVE, t), curl: at(CURL, t), tube: at(TUBE, t), air: at(AIR, t), under: at(UNDER, t) });
export const RIDE: [t: number, run: (s: Sound) => void][] = [
  ...([
    [0.3, 'start', 1], [2.6, 'popup', 0.8], [4.7, 'carve', 0.6], [5, 'spray', 0.5], [5.4, 'score', 0.6, 0], [7.3, 'carve', 0.9], [7.6, 'spray', 0.8], [7.9, 'score', 0.7, 1], [9.2, 'lip', 0.6], [10, 'carve', 1], [10.3, 'spray', 1], [10.6, 'score', 0.8, 2],
    [11.95, 'launch', 0.9], [12.4, 'grab', 0.8], [13.3, 'land', 0.8], [13.5, 'score', 0.9, 3], [14.9, 'carve', 0.8], [15.2, 'spray', 0.7], [15.5, 'score', 0.9, 4], [16.8, 'lip', 0.8], [18, 'tubeIn', 1], [19.6, 'lip', 1], [20, 'score', 0.6, 5], [21, 'score', 0.7, 6], [21.4, 'lip', 0.9], [22, 'score', 0.8, 7], [23, 'score', 0.9, 8],
    [23.9, 'tubeOut', 1], [24.4, 'best', 1], [25.9, 'carve', 1], [26.2, 'spray', 1], [28.4, 'carve', 0.7], [28.6, 'spray', 0.6], [30.05, 'launch', 1], [31.55, 'landHard', 1], [32.1, 'wobble', 0.8], [32.7, 'wobble', 1], [33.6, 'close', 1], [34.3, 'wipeout', 1], [37.6, 'result', 0.9],
  ] as [number, Cue, number, number?][]).map(([t, cue, power, step]): [number, (s: Sound) => void] => [t, s => s.play(cue, power, step)]),
  ...([[0, 'ride'], [13.8, 'flow'], [32, 'ride'], [36.9, 'result']] as [number, MusicState][]).map(([t, m]): [number, (s: Sound) => void] => [t, s => s.setMusic(m)]),
];
RIDE.sort((a, b) => a[0] - b[0]);

// ---------- 화면 없는 렌더 ----------
/** events를 정해진 시각에 실행하며 게임과 똑같은 엔진으로 렌더한다. mix를 주면 초당 60번 부른다. */
export async function render(seconds: number, events: [number, (s: Sound) => void][], options: { spot?: Spot; mix?: (t: number) => SurfMix; rate?: number; missing?: boolean; volume?: [number, number] } = {}) {
  const rate = options.rate ?? 48000, c = new OfflineAudioContext(2, Math.round(seconds * rate), rate);
  const s = new Sound({ context: c, ...(options.missing ? { fetchFile: () => Promise.reject(new Error('없는 파일')) } : {}) });
  if (options.spot) s.setSpot(options.spot);
  if (options.volume) s.setVolume(...options.volume);
  await s.load();
  const ready = async () => { const all = s as unknown as { busy: boolean; again: boolean }; while (all.busy || all.again) await new Promise(r => setTimeout(r, 5)); };
  await ready();
  const slots = new Map<number, ((s: Sound) => void)[]>(), add = (t: number, run: (s: Sound) => void) => { const k = Math.round(t * rate / 128); slots.set(k, [...(slots.get(k) ?? []), run]); };
  if (options.mix) for (let t = 0; t < seconds - 0.02; t += 1 / 60) add(t, s => s.mix(options.mix!(t)));
  for (const [t, run] of events) add(t, run);
  let memory = s.memory;
  for (const [k, runs] of slots) {
    const go = async () => { for (const run of runs) run(s); await ready(); memory = Math.max(memory, s.memory); };
    if (k === 0) await go(); else void c.suspend(k * 128 / rate).then(async () => { await go(); void c.resume(); });
  }
  const out = await c.startRendering();
  return { channels: [out.getChannelData(0), out.getChannelData(1)], memory };
}

// ---------- 화면 ----------
function mount(root: HTMLElement, sound: Sound): void {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', parent: HTMLElement = root) => { const n = document.createElement(tag); n.textContent = text; parent.append(n); return n; };
  const group = (title: string) => { el('h2', title); const row = el('div'); row.className = 'row'; return row; };
  const button = (row: HTMLElement, text: string, run: () => void) => { const b = el('button', text, row); b.type = 'button'; b.onclick = () => { sound.unlock(); run(); }; return b; };
  /** 하나만 눌린 상태로 남는 단추 묶음 */
  const choice = <T extends string>(title: string, names: Record<T, string>, set: (v: T) => void) => {
    const row = group(title), keys = Object.keys(names) as T[], show = (v: T) => buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(keys[i] === v)));
    const buttons = keys.map(k => button(row, names[k], () => { set(k); show(k); }));
    return show;
  };
  el('h1', 'Blue Room 사운드보드');
  const log = el('p', '단추를 누르면 소리가 켜집니다'); log.id = 'log'; log.setAttribute('role', 'status');
  let loaded = '';
  void sound.load((a, b) => { loaded = a < b ? `받는 중 ${a} / ${b}` : '받기 끝'; });

  let mix = { ...CALM }, playing = -1, next = 0, step = 0;
  const ride = group('가상 라이딩');
  const play = button(ride, '40초 라이딩 재생', () => { playing = playing < 0 ? performance.now() : -1; next = 0; play.textContent = playing < 0 ? '40초 라이딩 재생' : '멈추기'; if (playing < 0) { sound.setMusic('off'); mix = { ...CALM }; sync(); } });
  const showSpot = choice('장소', SPOTS, v => sound.setSpot(v)); showSpot('dawn');
  const showState = choice('음악', STATES, v => sound.setMusic(v)); showState('off');

  el('h2', '연속음'); const controls = el('div'); controls.className = 'controls';
  const slider = (name: string, max: number, value: number, set: (v: number) => void) => {
    const label = el('label', name, controls), out = el('output', String(value), label), input = el('input', '', label);
    input.type = 'range'; input.min = '0'; input.max = String(max); input.step = String(max / 100); input.value = String(value);
    input.oninput = () => { sound.unlock(); out.textContent = input.value; set(Number(input.value)); };
    return (v: number) => { input.value = String(v); out.textContent = v.toFixed(max > 1 ? 1 : 2); };
  };
  const LABELS: [keyof SurfMix, string, number][] = [['speed', '속력 (m/s)', 16], ['carve', '레일이 긁는 세기', 1], ['curl', '무너지는 지점까지 (m)', 30], ['tube', '배럴 안', 1], ['air', '공중', 1], ['under', '물속', 1]];
  const shows = LABELS.map(([key, name, max]) => slider(name, max, mix[key], v => { mix[key] = v; }));
  const sync = () => shows.forEach((show, i) => show(mix[LABELS[i]![0]]));

  let power = 0.8;
  const cues = group('효과음');
  for (const cue of CUES) button(cues, CUE_NAMES[cue], () => sound.play(cue, power, cue === 'score' ? step++ % 11 : 0));
  el('h2', '세기와 음량'); const levels = el('div'); levels.className = 'controls';
  const volume = { effects: 1, music: 1 }, before = controls.childElementCount;
  slider('효과음 세기', 1, power, v => { power = v; });
  slider('효과음 음량', 1, 1, v => { volume.effects = v; sound.setVolume(volume.effects, volume.music); });
  slider('음악 음량', 1, 1, v => { volume.music = v; sound.setVolume(volume.effects, volume.music); });
  levels.append(...[...controls.children].slice(before));

  document.addEventListener('visibilitychange', () => sound.suspend(document.hidden));
  const frame = () => {
    if (playing >= 0) {
      const t = (performance.now() - playing) / 1000;
      mix = rideMix(t); sync();
      while (next < RIDE.length && RIDE[next]![0] <= t) RIDE[next++]![1](sound);
      if (t > 42) play.click();
    }
    sound.mix(mix);
    log.textContent = `${loaded}, 풀린 소리 ${(sound.memory / 1e6).toFixed(1)} MB${playing >= 0 ? `, 라이딩 ${((performance.now() - playing) / 1000).toFixed(1)}초` : ''}`;
    requestAnimationFrame(frame);
  };
  frame();
}

Object.assign(window, { audioLab: { render, rideMix, RIDE, CALM, CUES } });
const board = document.getElementById('board');
if (board) mount(board, new Sound());
