import manifest from './audio-manifest.json' with { type: 'json' };
import type { Cue, Progress, Spot, SurfMix, SurfSound } from './view/contracts.ts';

declare global {
  interface ImportMetaEnv { BASE_URL: string }
  interface ImportMeta { readonly env: ImportMetaEnv }
}

// 음원과 manifest는 asset-studio/surf-audio/build.py가 만든다. 소리마다 mix 안의 음량을 재서 gain에 적어 둔다.
export type MusicState = Parameters<SurfSound['setMusic']>[0];
type Bed = 'rush' | 'rail' | 'roar' | 'tube' | 'wind' | 'under';
type Part = 'title' | 'ride' | 'flow' | 'result';
type Group = 'title' | 'ride' | 'result';
type Theme = { beat: number; key: number } & Record<Part, { gain: number; length: number }>;
const DATA = manifest as unknown as {
  wrap: number;
  beds: Partial<Record<Bed, { gain: number; length: number }>>;
  sfx: Partial<Record<Cue, { n: number; gain: number }>>;
  music: Partial<Record<Spot, Theme>>;
};

const BEDS: Bed[] = ['rush', 'rail', 'roar', 'tube', 'wind', 'under'];
export const CUES: Cue[] = ['ui', 'start', 'popup', 'carve', 'spray', 'lip', 'launch', 'grab', 'land', 'landHard', 'tubeIn', 'tubeOut', 'close', 'wobble', 'wipeout', 'score', 'best', 'result'];
/** 단계마다 풀어 둔 음악만 남긴다. 나머지는 압축된 채로 들고 있다가 필요할 때 푼다. */
const KEEP: Record<Group | 'off', Part[]> = { title: ['title', 'ride', 'flow'], off: ['title', 'ride', 'flow'], ride: ['ride', 'flow', 'result'], result: ['result', 'ride', 'flow'] };
/** 음이 있는 효과음. 곡의 조에 맞춰 옮기고, 물속에서도 먹먹해지지 않는다. */
const TUNED = new Set<Cue>(['start', 'score', 'best', 'result']);
const DRY = new Set<Cue>(['ui', 'start', 'score', 'best', 'result']);
/** 장조 5음 음계. 밤은 같은 음을 쓰는 단조라 세 장소 모두 어울린다. */
const LADDER = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24];
/** 같은 소리가 겹쳐 뭉개지지 않는 최소 간격(초) */
const GAP: Partial<Record<Cue, number>> = { carve: 0.14, spray: 0.09, lip: 0.22, wobble: 0.25, score: 0.04, land: 0.1 };
/** 큰 소리가 날 때 음악을 누르는 [크기, 유지, 회복] */
const DUCK: Partial<Record<Cue, [number, number, number]>> = {
  lip: [0.72, 0.1, 0.5], landHard: [0.6, 0.1, 0.5], tubeIn: [0.5, 0.5, 1.4], tubeOut: [0.7, 0.12, 0.7], close: [0.45, 0.5, 1.2],
  wipeout: [0.3, 0.7, 1.8], best: [0.5, 1.1, 1.2], result: [0.55, 0.7, 1.2],
};
const SPREAD: Partial<Record<Cue, number>> = { spray: 0.4, carve: 0.22, wobble: 0.2, land: 0.12, popup: 0.1, launch: 0.12 };
/** 게임이 mix를 부르지 않는 동안(메뉴) 들리는 먼 파도 */
const IDLE: SurfMix = { speed: 0, carve: 0, curl: 24, tube: 0, air: 0, under: 0 };

const semitones = (n: number) => 2 ** (n / 12);
const unit = (v: number) => (v > 0 ? Math.min(1, v) : 0); // NaN도 0이 된다
/** a에서 b까지 비율로 잇는다. 주파수는 이렇게 움직여야 고르게 들린다. */
const between = (a: number, b: number, k: number) => a * (b / a) ** k;

interface Playing { spot: Spot; group: Group; start: number; beat: number; level: GainNode; sources: AudioBufferSourceNode[]; flow: GainNode | null }
interface Layer { gain: GainNode; filter: BiquadFilterNode; sources: AudioBufferSourceNode[] }

export class Sound implements SurfSound {
  private ctx: BaseAudioContext | null;
  private refused = false;
  private fetchFile: (file: string) => Promise<ArrayBuffer>;
  private files = new Map<string, Promise<ArrayBuffer>>();
  private shots = new Map<string, { data: AudioBuffer; onset: number }>();
  private pieces = new Map<string, AudioBuffer>();
  private beds: Partial<Record<Bed, Layer>> = {};
  private loading: Promise<void> | null = null;
  private targets = new WeakMap<AudioParam, number>();
  private fx!: GainNode;
  private shotBus!: GainNode;
  private shotFilter!: BiquadFilterNode;
  private dryBus!: GainNode;
  private water!: GainNode;
  private waterFilter!: BiquadFilterNode;
  private echo!: GainNode;
  private duckNode!: GainNode;
  private musicFilter!: BiquadFilterNode;
  private musicBus!: GainNode;
  private volume = { effects: 1, music: 1 };
  private lastShot: Partial<Record<Cue, number>> = {};
  private lastPick: Partial<Record<Cue, number>> = {};
  private voices = 0;
  private spot: Spot = 'dawn';
  private want: MusicState = 'off';
  private now: Playing | null = null;
  private busy = false;
  private leaving = 0;
  private again = false;
  private failed = new Set<string>();
  private hidden = false;
  private unlocked = false;
  private mixedAt = -1;
  private askedAt = -1e9;
  private patience: number;
  private progress: Progress | null = null;

  /** context는 화면 없는 검사(OfflineAudioContext)에서, fetchFile은 파일을 HTML에 묻을 때 쓴다. */
  constructor(options: { context?: BaseAudioContext; fetchFile?: (file: string) => Promise<ArrayBuffer> } = {}) {
    this.ctx = null;
    this.patience = options.context ? 60000 : 8000;
    this.fetchFile = options.fetchFile ?? (async file => {
      const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 30000);
      try {
        const r = await fetch(`${import.meta.env.BASE_URL}assets/audio/${file}`, { signal: stop.signal });
        if (!r.ok) throw new Error(`${file}: ${r.status}`);
        return await r.arrayBuffer();
      } finally { clearTimeout(timer); }
    });
    if (options.context) { this.build(options.context); this.ctx = options.context; }
  }

  // ---- 준비 ----
  /** 연속음, 효과음, 지금 장소의 타이틀 곡까지 받으면 끝난다. 나머지는 뒤에서 이어 받는다. 거절되지 않고, 느려도 8초 넘게 붙잡지 않는다. */
  load(progress?: Progress): Promise<void> {
    if (progress) this.progress = progress;
    if (this.loading) return this.loading;
    let late = false, timer: ReturnType<typeof setTimeout>;
    const report: Progress = (a, b) => { if (!late) try { this.progress?.(a, b); } catch (error) { console.warn(error); } };
    const all = this.fetchAll(report).catch(error => { console.warn('소리를 준비하지 못했습니다', error); }).finally(() => clearTimeout(timer));
    return this.loading = Promise.race([all, new Promise<void>(done => { timer = setTimeout(() => { report(1, 1); late = true; done(); }, this.patience); })]);
  }

  private async fetchAll(progress?: Progress): Promise<void> {
    const c = this.context();
    if (!c) { progress?.(1, 1); return; }
    const shots = CUES.flatMap(cue => Array.from({ length: DATA.sfx[cue]?.n ?? 0 }, (_, i) => `${cue}_${i}`));
    const beds = BEDS.filter(b => DATA.beds[b]), total = shots.length + beds.length + 1;
    let done = 0;
    const step = () => progress?.(++done, total);
    const get = async (file: string, use: (data: AudioBuffer) => void) => {
      try { use(await this.decode(file)); this.files.delete(file); } catch (error) { console.warn('소리를 불러오지 못했습니다', file, error); }
      step();
    };
    const first = this.settle(1).then(step);
    await Promise.all([
      first,
      ...shots.map(key => get(key, data => this.shots.set(key, { data, onset: onset(data) }))),
      ...beds.map(bed => get('bed_' + bed, data => this.startBed(bed, data))),
    ]);
    void this.settle();
  }

  private file(name: string): Promise<ArrayBuffer> {
    let f = this.files.get(name);
    if (!f) { f = this.fetchFile(name + '.mp3'); this.files.set(name, f); f.catch(() => this.files.delete(name)); }
    return f;
  }
  /** 압축된 원본은 다시 풀 수 있게 남기고 사본을 푼다. */
  private async decode(name: string): Promise<AudioBuffer> { return this.ctx!.decodeAudioData((await this.file(name)).slice(0)); }

  private context(): BaseAudioContext | null {
    if (this.ctx || this.refused) return this.ctx;
    try {
      const c = new AudioContext({ latencyHint: 'interactive' });
      this.build(c); this.ctx = c;
      // 전화나 Siri가 끊은 뒤에는 상태가 바뀔 때와 다음 손길에서 다시 켠다.
      c.onstatechange = () => this.resume();
      for (const type of ['touchend', 'pointerup', 'click', 'keydown']) window.addEventListener(type, () => { this.unlocked = true; this.resume(); }, { capture: true, passive: true });
      window.addEventListener('pageshow', () => this.resume());
      setInterval(() => { if (c.state === 'running' && c.currentTime - this.mixedAt > 0.4) this.apply(IDLE, 0.35); }, 300);
    } catch (error) { this.refused = true; console.warn('소리를 쓸 수 없습니다', error); }
    return this.ctx;
  }

  private build(c: BaseAudioContext): void {
    const limiter = new DynamicsCompressorNode(c, { threshold: -7, knee: 5, ratio: 20, attack: 0.002, release: 0.16 });
    // 압축기가 놓친 순간 최고점은 부드럽게 깎는다. 곡선은 입력 ±2를 다루고 출력은 0.87(-1.2dB)을 넘지 않는다.
    // 압축기는 스스로 약 3dB를 키우므로 그 일부를 되돌린다.
    const half = new GainNode(c, { gain: 0.42 }), curve = new Float32Array(4097).map((_, i) => {
      const x = (i / 2048 - 1) * 2, a = Math.abs(x);
      return Math.sign(x) * (a < 0.65 ? a : 0.65 + 0.22 * Math.tanh((a - 0.65) / 0.22));
    });
    limiter.connect(half).connect(new WaveShaperNode(c, { curve })).connect(c.destination);
    const low = (frequency: number) => new BiquadFilterNode(c, { type: 'lowpass', frequency, Q: 0.4 });
    this.fx = new GainNode(c, { gain: this.volume.effects }); this.fx.connect(limiter);
    this.water = new GainNode(c); this.waterFilter = low(20000); this.water.connect(this.waterFilter).connect(this.fx);
    this.shotBus = new GainNode(c); this.shotFilter = low(20000); this.shotBus.connect(this.shotFilter).connect(this.fx);
    this.dryBus = new GainNode(c); this.dryBus.connect(this.fx);
    const room = new ConvolverNode(c, { disableNormalization: true, buffer: tubeSpace(c) });
    this.echo = new GainNode(c, { gain: 0 });
    this.waterFilter.connect(this.echo); this.shotFilter.connect(this.echo); this.echo.connect(room).connect(this.fx);
    this.duckNode = new GainNode(c); this.musicFilter = low(20000); this.musicBus = new GainNode(c, { gain: this.volume.music });
    this.duckNode.connect(this.musicFilter).connect(this.musicBus).connect(limiter);
  }

  /** 같은 녹음을 다른 자리에서 두 번 틀어 좌우로 벌린다. 메모리는 절반이고 반복도 드러나지 않는다. */
  private startBed(bed: Bed, data: AudioBuffer): void {
    const c = this.ctx!, info = DATA.beds[bed]!, gain = new GainNode(c, { gain: 0 }), filter = new BiquadFilterNode(c, { type: 'lowpass', frequency: 18000, Q: 0.3 });
    const sources = [-1, 1].map((side, i) => {
      const s = new AudioBufferSourceNode(c, { buffer: data, loop: true, loopStart: DATA.wrap, loopEnd: DATA.wrap + info.length, playbackRate: 1 - i * 0.017 });
      s.connect(new StereoPannerNode(c, { pan: side * 0.75 })).connect(filter); s.start(c.currentTime, DATA.wrap + i * info.length * 0.47);
      return s;
    });
    filter.connect(gain).connect(bed === 'wind' || bed === 'under' ? this.fx : this.water);
    this.beds[bed] = { gain, filter, sources };
  }

  /** 첫 손가락 입력에서 부른다. iOS는 손을 뗄 때 비로소 허락하므로 그 순간도 따로 듣는다. */
  unlock(): void {
    this.unlocked = true;
    if (this.context()) this.resume();
    void this.load();
  }
  private resume(): void {
    const c = this.ctx;
    if (!c || !('baseLatency' in c) || !this.unlocked || this.hidden || c.state === 'running' || c.state === 'closed') return;
    this.askedAt = performance.now();
    try { (c as AudioContext).resume().catch(() => {}); } catch { /* 다음 손길에서 다시 시도한다 */ }
  }
  suspend(on: boolean): void {
    this.hidden = on;
    const c = this.ctx;
    if (!c || !('baseLatency' in c)) return;
    if (!on) this.resume();
    else if (c.state === 'running') try { (c as AudioContext).suspend().catch(() => {}); } catch { /* 이미 멈춘 상태 */ }
  }

  setVolume(effects: number, music: number): void {
    this.volume = { effects: unit(effects), music: unit(music) };
    if (this.ctx) { this.glide(this.fx.gain, this.volume.effects, 0.03); this.glide(this.musicBus.gain, this.volume.music, 0.03); }
  }

  /** 풀어 둔 소리가 쓰는 메모리(바이트) */
  get memory(): number {
    const size = (b: AudioBuffer | null) => (b ? b.length * b.numberOfChannels * 4 : 0);
    let sum = 0;
    for (const s of this.shots.values()) sum += size(s.data);
    for (const p of this.pieces.values()) sum += size(p);
    for (const b of Object.values(this.beds)) sum += size(b.sources[0]!.buffer);
    return sum;
  }

  // ---- 연속음 ----
  /** 목표가 달라졌을 때만 예약한다. 지수 곡선으로 따라가 계단이 들리지 않는다. */
  private glide(param: AudioParam, value: number, tau: number): void {
    const last = this.targets.get(param);
    if (last !== undefined && Math.abs(last - value) <= Math.max(1e-4, Math.abs(last) * 0.004)) return;
    this.targets.set(param, value); param.setTargetAtTime(value, this.ctx!.currentTime, tau);
  }

  mix(m: SurfMix): void {
    if (!this.ctx) return;
    this.mixedAt = this.ctx.currentTime;
    this.apply(m, 0.05);
  }

  private apply(m: SurfMix, tau: number): void {
    const s = unit(m.speed / 15), carve = unit(m.carve), tube = unit(m.tube), air = unit(m.air), under = unit(m.under), g = (p: AudioParam, v: number, k = 1) => this.glide(p, v, tau * k);
    const near = 1 / (1 + (Math.max(0, m.curl || 0) / 7) ** 1.7), wet = (1 - air) ** 1.5, dry = 1 - under;
    const set = (bed: Bed, level: number, cutoff: number, rate: number) => {
      const l = this.beds[bed];
      if (!l) return;
      g(l.gain.gain, level * DATA.beds[bed]!.gain); g(l.filter.frequency, cutoff);
      l.sources.forEach((source, i) => g(source.playbackRate, rate * (1 - i * 0.017), 2));
    };
    set('rush', s ** 1.25 * wet * (1 - 0.3 * tube), between(1100, 13000, s), 0.78 + 0.42 * s);
    set('rail', carve ** 1.15 * (0.2 + 0.8 * s) * wet, between(3200, 15000, carve * (0.4 + 0.6 * s)), 0.85 + 0.3 * s);
    set('roar', (0.1 + 0.9 * near) * (1 - 0.72 * air) * (1 - 0.3 * tube), between(1300, 9000, near), 0.92 + 0.12 * near);
    set('tube', tube ** 1.3 * (1 - air), between(900, 5200, tube), 0.94 + 0.12 * s);
    set('wind', air ** 1.2 * (0.55 + 0.45 * s) * dry, between(2500, 12000, 0.4 + 0.6 * s), 0.85 + 0.35 * s);
    set('under', under, 9000, 1);
    // 배럴 안은 바깥이 먹먹해지고 울림이 길어진다. 물속은 거의 다 막힌다.
    g(this.waterFilter.frequency, between(between(20000, 3400, tube), 420, under));
    g(this.water.gain, 1 - 0.45 * under);
    g(this.shotFilter.frequency, between(between(20000, 5200, tube), 900, under));
    g(this.musicFilter.frequency, between(between(20000, 1900, tube ** 1.5), 380, under));
    g(this.echo.gain, 0.32 * tube * dry);
  }

  // ---- 효과음 ----
  play(cue: Cue, power = 0.7, step = 0): void {
    const c = this.ctx, info = DATA.sfx[cue];
    if (!c || !info) return;
    // 멈춘 동안의 소리가 나중에 한꺼번에 터지지 않게 한다. 방금 켜 달라고 한 순간의 첫 단추 소리는 살린다.
    if ('baseLatency' in c && c.state !== 'running' && (this.hidden || performance.now() - this.askedAt > 250)) return;
    const t = c.currentTime, k = unit(power), n = info.n;
    if (t - (this.lastShot[cue] ?? -9) < (GAP[cue] ?? 0.03) || (this.voices >= 22 && !DRY.has(cue))) return;
    this.lastShot[cue] = t;
    let pick = n > 1 ? ((this.lastPick[cue] ?? 0) + 1 + Math.floor(Math.random() * (n - 1))) % n : 0, rate: number;
    if (TUNED.has(cue)) {
      // 원음은 F장조. 곡의 으뜸음으로 옮기고, 점수는 단계마다 음계를 오른다. score_1은 한 옥타브 위 녹음이다.
      let shift = DATA.music[this.spot]?.key ?? 0;
      if (cue === 'score') {
        shift += LADDER[Math.max(0, Math.min(LADDER.length - 1, Math.floor(step) || 0))]!;
        pick = shift > 9 && n > 1 ? 1 : 0; if (pick) shift -= 12;
      }
      rate = semitones(shift);
    } else rate = (1 + (Math.random() * 2 - 1) * 0.05) * (cue === 'ui' ? 1 : 1.06 - 0.12 * k);
    this.lastPick[cue] = pick;
    const found = this.shots.get(`${cue}_${pick}`);
    if (!found) return;
    const source = new AudioBufferSourceNode(c, { buffer: found.data, playbackRate: rate }), gain = new GainNode(c, { gain: info.gain * (DRY.has(cue) ? 0.7 + 0.3 * k : 0.35 + 0.65 * k ** 1.2) });
    // 약한 동작은 작을 뿐 아니라 어둡다.
    source.connect(new BiquadFilterNode(c, { type: 'lowpass', frequency: DRY.has(cue) ? 20000 : between(2600, 20000, k), Q: 0.3 })).connect(gain)
      .connect(new StereoPannerNode(c, { pan: (Math.random() * 2 - 1) * (SPREAD[cue] ?? 0) })).connect(DRY.has(cue) ? this.dryBus : this.shotBus);
    this.voices++; source.onended = () => { this.voices--; gain.disconnect(); };
    source.start(t, found.onset);
    const duck = DUCK[cue];
    if (duck) this.duck(1 - (1 - duck[0]) * (0.4 + 0.6 * k), duck[1], duck[2]);
  }

  private duck(depth: number, hold: number, release: number): void {
    const g = this.duckNode.gain, t = this.ctx!.currentTime;
    g.cancelScheduledValues(t); g.setTargetAtTime(depth, t, 0.02); g.setTargetAtTime(1, t + 0.06 + hold, release / 3);
  }

  // ---- 음악 ----
  setSpot(spot: Spot): void {
    if (spot === this.spot) return;
    this.spot = spot; this.failed.clear();
    if (this.ctx) { this.startMusic(); if (this.loading) void this.settle(); }
  }

  /** 다음 마디에서 곡을 바꾼다. flow는 ride 위에 박자를 맞춰 얹힌다. */
  setMusic(state: MusicState): void {
    if (state === this.want) return;
    this.want = state; this.failed.clear();
    if (this.ctx) { this.startMusic(); if (this.loading) void this.settle(); }
  }

  private get group(): Group | 'off' { return this.want === 'flow' ? 'ride' : this.want; }

  /** 지금 필요한 곡만 푼다. 필요 없는 곡을 먼저 버리고 하나씩 풀어 메모리 봉우리를 막는다. */
  private async settle(limit = Infinity): Promise<void> {
    if (this.busy) { this.again = true; return; }
    this.busy = true;
    try {
      for (let i = 0; i < limit || this.again; i++) {
        this.again = false;
        const spot = this.spot, group = this.group, keep = KEEP[group].map(p => `music_${spot}_${p}`);
        const sounding = this.now && `music_${this.now.spot}_${this.now.group}`;
        for (const key of this.pieces.keys()) if (!keep.includes(key) && key !== sounding) this.pieces.delete(key);
        const order = group === 'off' ? keep : [`music_${spot}_${group}`, ...keep];
        const next = DATA.music[spot] && order.find(key => !this.pieces.has(key) && !this.failed.has(key));
        if (!next || (this.leaving && !next.endsWith('_' + group))) break; // 물러나는 곡이 다 끝나면 나머지를 푼다
        try {
          const data = await this.decode(next);
          if (this.spot === spot) { this.pieces.set(next, data); this.startMusic(); }
        } catch (error) { this.failed.add(next); console.warn('음악을 불러오지 못했습니다', next, error); }
      }
    } finally { this.busy = false; }
    if (this.again) { this.again = false; void this.settle(); }
  }

  private piece(part: Part, at: number, into: AudioNode, offset = 0): AudioBufferSourceNode | null {
    const c = this.ctx!, data = this.pieces.get(`music_${this.spot}_${part}`), info = DATA.music[this.spot]?.[part];
    if (!data || !info) return null;
    const s = new AudioBufferSourceNode(c, { buffer: data, loop: true, loopStart: DATA.wrap, loopEnd: DATA.wrap + info.length });
    s.connect(new GainNode(c, { gain: info.gain })).connect(into); s.start(at, DATA.wrap + offset % info.length);
    return s;
  }

  private startMusic(): void {
    const c = this.ctx!, group = this.group, old = this.now, t = c.currentTime + 0.03;
    if (old && old.spot === this.spot && old.group === group) { this.joinFlow(old); return; }
    const theme = DATA.music[this.spot];
    if (group !== 'off' && (!theme || !this.pieces.has(`music_${this.spot}_${group}`))) {
      if (old && old.spot !== this.spot) this.stopMusic(old, t, 0.8); // 다른 장소의 곡은 바로 물러난다
      return; // 풀리는 대로 다시 불린다
    }
    let at = t;
    if (old) {
      const span = old.beat * (group === 'result' ? 2 : 4), together = old.spot === this.spot;
      if (group !== 'off' && together) at = old.start + Math.max(0, Math.ceil((t - old.start) / span)) * span;
      this.stopMusic(old, at, group === 'off' ? 1.5 : together ? (group === 'title' ? 1.2 : 0.5) : 0.8);
    }
    if (group === 'off' || !theme) return;
    const level = new GainNode(c, { gain: 0 }), soft = group === 'title' ? 0.6 : 0.012;
    level.gain.setValueAtTime(0, at); level.gain.linearRampToValueAtTime(1, at + soft); level.connect(this.duckNode);
    const main = this.piece(group, at, level);
    if (!main) return;
    this.now = { spot: this.spot, group, start: at, beat: theme.beat, level, sources: [main], flow: null };
    this.joinFlow(this.now);
  }

  /** flow 층은 늘 ride와 함께 돌고, 크기만 다음 박자에서 오르내린다. */
  private joinFlow(p: Playing): void {
    if (p.group !== 'ride') return;
    const c = this.ctx!, t = c.currentTime + 0.03, beats = Math.max(0, Math.ceil((t - p.start) / p.beat)), at = p.start + beats * p.beat, on = this.want === 'flow';
    if (!p.flow) {
      const gain = new GainNode(c, { gain: 0 }), source = this.piece('flow', at, gain, beats * p.beat);
      if (!source) return;
      gain.connect(p.level); p.flow = gain; p.sources.push(source);
    }
    if (this.targets.get(p.flow.gain) === (on ? 1 : 0)) return;
    this.targets.set(p.flow.gain, on ? 1 : 0); p.flow.gain.setTargetAtTime(on ? 1 : 0, at, on ? p.beat * 0.3 : p.beat * 0.8);
  }

  private stopMusic(p: Playing, at: number, fade: number): void {
    this.now = null;
    const g = p.level.gain;
    if (at <= p.start) { g.cancelScheduledValues(0); g.value = 0; fade = 0; } // 아직 울리지 않은 곡
    else g.setTargetAtTime(0, at, fade / 5);
    for (const s of p.sources) s.stop(Math.max(at, p.start) + fade * 1.4);
    this.leaving++;
    p.sources[0]!.onended = () => { this.leaving--; p.level.disconnect(); if (this.loading) void this.settle(); };
  }
}

/** 배럴의 울림: 벽 사이를 오가는 규칙적인 반사와 길고 어두운 꼬리 */
function tubeSpace(c: BaseAudioContext): AudioBuffer {
  const rate = c.sampleRate, n = Math.round(rate * 1.7), b = c.createBuffer(2, n, rate);
  let seed = 7;
  const random = () => { seed = (seed * 16807) % 2147483647; return seed / 1073741823.5 - 1; };
  for (let ch = 0; ch < 2; ch++) {
    const out = b.getChannelData(ch);
    let low = 0, floor = 0, energy = 0;
    for (let i = 0; i < n; i++) {
      const t = i / rate, k = 1 - Math.exp(-2 * Math.PI * between(5200, 900, t / 1.7) / rate); // 뒤로 갈수록 어두워진다
      low += k * (random() * Math.min(1, t / 0.05) * Math.exp(-t * 3.4) - low); floor += 0.022 * (low - floor);
      out[i] = low - floor;
    }
    for (let j = 1; j < 26; j++) { // 지름 3.5m 관: 약 10ms마다 되돌아온다
      const at = Math.round(rate * (0.0103 * j + (ch ? 0.0021 : 0) + 0.0009 * random())), a = 0.8 * 0.84 ** j * (j % 2 ? 1 : -1), w = Math.round(rate * 0.00016 * (1 + j * 0.35));
      for (let i = 0; i < w * 2 && at + i < n; i++) out[at + i]! += a * (0.5 - 0.5 * Math.cos(Math.PI * i / w)) / Math.sqrt(w);
    }
    for (const v of out) energy += v * v;
    const g = 1 / Math.sqrt(energy), end = Math.round(rate * 0.2);
    for (let i = 0; i < n; i++) out[i]! *= g * Math.min(1, (n - i) / end);
  }
  return b;
}

/** MP3 앞의 빈 구간은 브라우저마다 다르다. 실제 소리가 시작하는 위치를 찾아 거기서 재생한다. */
function onset(b: AudioBuffer): number {
  const d = b.getChannelData(0);
  let peak = 0;
  for (const v of d) peak = Math.max(peak, Math.abs(v));
  const k = d.findIndex(v => Math.abs(v) > peak * 0.01);
  return k > 0 ? Math.max(0, k / b.sampleRate - 0.002) : 0;
}
