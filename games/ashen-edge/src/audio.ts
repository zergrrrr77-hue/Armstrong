import manifest from './audio-manifest.json';
import type { GameEvent } from './sim/world.ts';
import { ATTACKS } from './sim/tuning.ts';
import type { AttackId } from './sim/tuning.ts';

// 음원과 manifest는 asset-studio/audio/build.py가 만든다. 소리마다 mix 안의 음량을 재서 gain에 적어 둔다.
export type SfxName = keyof typeof manifest.sfx;
export type MusicState = keyof typeof manifest.music | 'off';
export type Who = 'player' | 'boss';
type Piece = { gain: number; beat: number; loopStart?: number; loopEnd?: number };
type Playing = { state: MusicState; source: AudioBufferSourceNode; level: GainNode; start: number; beat: number };
type Emit = { x?: number; z?: number; who?: Who; delay?: number; gain?: number; rate?: number; vary?: number; near?: boolean; swing?: Who };

export const SFX = Object.keys(manifest.sfx) as SfxName[];
export const MUSIC = Object.keys(manifest.music) as Exclude<MusicState, 'off'>[];

/** 완벽 패링이 이어질 때 칼 울림이 오르는 음. 배경 음악과 같은 라단조 음계다. */
const STREAK = [0, 2, 3, 5, 7, 8, 10, 12];
const TELEGRAPH: Partial<Record<AttackId, [SfxName, number?]>> = {
  slash: ['tg_slash'], backslash: ['tg_quick'], counter: ['tg_quick', 1.15], thrust: ['tg_thrust'], overhead: ['tg_overhead'],
  leap: ['tg_leap'], flurryR: ['tg_flurry'], flurryL: ['tg_flurry', 1.1], delay: ['tg_delay'], wave: ['tg_wave'],
};
const HEAVY = new Set<AttackId>(['heavy', 'light3', 'deathblow', 'overhead', 'sweep', 'leap', 'delay']);
/** 음원이 없을 때 대신 울리는 음: [주파수, 길이(초)] */
const BACKUP: Partial<Record<SfxName, [number, number]>> = {
  parry_ring: [1175, 0.9], parry_hit: [90, 0.25], parry: [800, 0.25], guard: [260, 0.12], guard_boss: [220, 0.12],
  hit: [130, 0.15], hit_heavy: [90, 0.25], hit_riposte: [130, 0.2], hurt: [75, 0.3], deathblow: [55, 0.9],
  tg_perilous: [440, 0.5], broken_boss: [147, 0.9], broken_player: [110, 0.6],
};
const semitones = (n: number) => 2 ** (n / 12);

export class Sound {
  volume = 0.7;
  musicVolume = 1;
  private ctx: BaseAudioContext | null;
  private fetchFile: (file: string) => Promise<ArrayBuffer>;
  private buffers = new Map<string, { data: AudioBuffer; onset: number }>();
  private loading: Promise<void> | null = null;
  private master!: GainNode;
  private limiter!: DynamicsCompressorNode;
  private room!: ConvolverNode;
  private duckNode!: GainNode;
  private musicBus!: GainNode;
  private last: Partial<Record<SfxName, number>> = {};
  private swings: Record<Who, { gain: GainNode; source: AudioBufferSourceNode }[]> = { player: [], boss: [] };
  private ear = { x: 0, z: 0, yaw: 0, set: false };
  private at: Partial<Record<Who, { x: number; z: number }>> = {};
  private want: MusicState = 'off';
  private now: Playing | null = null;

  /** context는 화면 없는 검사(OfflineAudioContext)에서, fetchFile은 파일을 HTML에 묻을 때 쓴다. */
  constructor(options: { context?: BaseAudioContext; fetchFile?: (file: string) => Promise<ArrayBuffer> } = {}) {
    this.ctx = options.context ?? null;
    this.fetchFile = options.fetchFile ?? (async file => {
      const r = await fetch(`${import.meta.env.BASE_URL}assets/audio/${file}`, { signal: AbortSignal.timeout(30000) });
      if (!r.ok) throw new Error(`${file}: ${r.status}`);
      return r.arrayBuffer();
    });
    if (this.ctx) this.build(this.ctx);
  }

  // ---- 준비 ----
  /** 모든 소리를 받는다. 효과음과 타이틀 곡이 먼저 오고, 실패한 파일은 건너뛰므로 거절되지 않는다. */
  load(progress?: (loaded: number, total: number) => void): Promise<void> {
    return this.loading ??= this.fetchAll(progress);
  }

  private async fetchAll(progress?: (loaded: number, total: number) => void): Promise<void> {
    const c = this.context();
    if (!c) return;
    const sfx = SFX.flatMap(name => Array.from({ length: manifest.sfx[name].n }, (_, i) => `${name}_${i}`));
    const total = sfx.length + MUSIC.length + 1;
    let done = 0;
    const get = async (key: string) => {
      try {
        const data = await c.decodeAudioData(await this.fetchFile(key + '.mp3'));
        if (key === 'courtyard') this.room.buffer = data;
        else this.buffers.set(key, { data, onset: key.startsWith('music') ? 0 : onset(data) });
      } catch (error) { console.warn('소리를 불러오지 못했습니다', key, error); }
      progress?.(++done, total);
      if (key === 'music_' + this.want) this.startMusic();
    };
    await Promise.all([...sfx, 'courtyard', 'music_title'].map(get));
    for (const name of MUSIC) if (name !== 'title') await get('music_' + name);
  }

  private context(): BaseAudioContext | null {
    if (!this.ctx) try { this.build(this.ctx = new AudioContext({ latencyHint: 'interactive' })); } catch (error) { console.warn('소리를 쓸 수 없습니다', error); }
    return this.ctx;
  }

  private build(c: BaseAudioContext): void {
    this.master = c.createGain(); this.master.gain.value = this.volume; this.master.connect(c.destination);
    this.limiter = new DynamicsCompressorNode(c, { threshold: -4, knee: 3, ratio: 20, attack: 0.001, release: 0.12 });
    // 압축기가 놓친 순간 최고점은 부드럽게 깎아 절대 찌그러지지 않게 한다. 곡선은 입력 ±2를 다룬다.
    const half = c.createGain(), curve = new Float32Array(4097).map((_, i) => {
      const x = (i / 2048 - 1) * 2, a = Math.abs(x);
      return Math.sign(x) * (a < 0.8 ? a : 0.8 + 0.18 * Math.tanh((a - 0.8) / 0.18));
    });
    half.gain.value = 0.5;
    this.limiter.connect(half).connect(new WaveShaperNode(c, { curve })).connect(this.master);
    this.room = c.createConvolver(); this.room.normalize = false;
    const wet = c.createGain(); wet.gain.value = manifest.roomGain; this.room.connect(wet).connect(this.limiter);
    this.duckNode = c.createGain(); this.musicBus = c.createGain(); this.musicBus.gain.value = this.musicVolume;
    this.duckNode.connect(this.musicBus).connect(this.limiter);
  }

  /** 사용자의 클릭이나 키 입력 안에서 부른다. */
  unlock(): void {
    const c = this.context();
    if (c && 'baseLatency' in c && c.state !== 'running') void (c as AudioContext).resume().catch(() => {});
    void this.load();
  }

  setVolume(v: number): void { this.volume = v; if (this.ctx) this.master.gain.setTargetAtTime(v, this.ctx.currentTime, 0.02); }
  /** 1이 효과음과 균형을 맞춰 둔 크기다. */
  setMusicVolume(v: number): void { this.musicVolume = v; if (this.ctx) this.musicBus.gain.setTargetAtTime(v, this.ctx.currentTime, 0.02); }

  // ---- 위치 ----
  /** 카메라 위치와 바라보는 방향. yaw는 시뮬레이션과 같이 (sin, cos)이 앞이다. */
  setListener(x: number, z: number, yaw: number): void { this.ear = { x, z, yaw, set: true }; }
  /** 좌표가 없는 사건(휘두르기, 예고, 발소리)이 들릴 위치 */
  setSource(who: Who, x: number, z: number): void { this.at[who] = { x, z }; }

  // ---- 효과음 ----
  /** 소리 하나를 낸다. 보통은 play를 쓴다. */
  emit(name: SfxName, o: Emit = {}): void {
    const c = this.ctx;
    if (!c) return;
    const info = manifest.sfx[name], t = c.currentTime + (o.delay ?? 0);
    const vary = o.vary ?? 0.035, rate = (o.rate ?? 1) * (1 + (Math.random() * 2 - 1) * vary);
    const place = o.x !== undefined && o.z !== undefined ? { x: o.x, z: o.z } : o.who && this.at[o.who];
    let pan = 0, level = info.gain * (o.gain ?? 1) * (vary ? 0.94 + Math.random() * 0.12 : 1), cutoff = 0;
    if (place && this.ear.set) {
      const dx = place.x - this.ear.x, dz = place.z - this.ear.z, d = Math.hypot(dx, dz), { yaw } = this.ear;
      pan = (dz * Math.sin(yaw) - dx * Math.cos(yaw)) / Math.max(d, 2) * (o.near ? 0.35 : 0.75);
      if (!o.near) {
        level *= Math.min(1, (6 / Math.max(d, 1)) ** 0.6);
        const behind = Math.max(0, -(dx * Math.sin(yaw) + dz * Math.cos(yaw)) / Math.max(d, 1));
        if (behind > 0.2 || d > 9) cutoff = 14000 / (1 + behind * 1.6 + Math.max(0, d - 9) * 0.08);
      }
    }
    const n = info.n, i = n > 1 ? ((this.last[name] ?? 0) + 1 + Math.floor(Math.random() * (n - 1))) % n : 0;
    this.last[name] = i;
    const found = this.buffers.get(`${name}_${i}`), gain = c.createGain(), panner = c.createStereoPanner();
    if (!found) { this.backup(name, t, pan, rate); return; }
    gain.gain.value = level; panner.pan.value = pan;
    const source = new AudioBufferSourceNode(c, { buffer: found.data, playbackRate: rate });
    if (cutoff) source.connect(new BiquadFilterNode(c, { type: 'lowpass', frequency: cutoff, Q: 0.5 })).connect(gain);
    else source.connect(gain);
    gain.connect(panner).connect(this.limiter);
    if (info.send && this.room.buffer) { const send = c.createGain(); send.gain.value = info.send; panner.connect(send).connect(this.room); }
    source.start(t, found.onset);
    if (o.swing) {
      const list = this.swings[o.swing], voice = { gain, source };
      list.push(voice); source.onended = () => { const k = list.indexOf(voice); if (k >= 0) list.splice(k, 1); };
    }
  }

  private backup(name: SfxName, t: number, pan: number, rate: number): void {
    const spec = BACKUP[name], c = this.ctx!;
    if (!spec) return;
    const o = new OscillatorNode(c, { type: 'triangle', frequency: spec[0] * rate }), g = c.createGain(), p = new StereoPannerNode(c, { pan });
    g.gain.setValueAtTime(0.5, t); g.gain.exponentialRampToValueAtTime(0.0001, t + spec[1]);
    o.connect(g).connect(p).connect(this.limiter); o.start(t); o.stop(t + spec[1]);
  }

  /** 칼이 막히거나 동작이 끊기면 바람 소리도 끊긴다. */
  private choke(who: Who): void {
    const t = this.ctx!.currentTime;
    for (const { gain, source } of this.swings[who].splice(0)) { gain.gain.setTargetAtTime(0, t, 0.012); try { source.stop(t + 0.08); } catch { /* 이미 끝난 소리 */ } }
  }

  /** 음악을 depth배로 눌렀다가 hold초 뒤 release초에 걸쳐 되돌린다. */
  private duck(depth: number, hold: number, release: number): void {
    const g = this.duckNode.gain, t = this.ctx!.currentTime, from = g.value;
    g.cancelScheduledValues(t); g.setValueAtTime(from, t);
    g.linearRampToValueAtTime(Math.min(depth, from), t + 0.015);
    g.setTargetAtTime(1, t + hold, release / 3);
  }

  play(e: GameEvent & { x?: number; z?: number }): void {
    if (!this.ctx) return;
    const at = { x: e.x, z: e.z };
    switch (e.type) {
      case 'swing': {
        const heavy = HEAVY.has(e.attack), flurry = e.attack.startsWith('flurry');
        if (e.who === 'boss') { this.emit(heavy ? 'swing_boss_heavy' : flurry ? 'swing_flurry' : 'swing_boss', { ...at, who: 'boss', swing: 'boss' }); break; }
        // 플레이어의 사건은 동작을 시작할 때 온다. 칼이 가장 빠른 순간에 맞춰 늦춘다.
        const delay = Math.max(0, ATTACKS[e.attack].startup / 1000 - (heavy ? 0.19 : 0.11));
        this.choke('player');
        this.emit(heavy ? 'swing_heavy' : 'swing', { ...at, who: 'player', swing: 'player', delay, rate: e.attack === 'riposte' ? 1.18 : 1 });
        this.emit('cloth', { ...at, who: 'player' });
        break;
      }
      case 'telegraph': {
        if (e.perilous) { this.duck(0.45, 0.6, 0.6); this.emit('tg_perilous', { ...at, who: 'boss', near: true, vary: 0 }); break; }
        const [name, rate] = TELEGRAPH[e.attack] ?? ['tg_slash'];
        this.emit(name, { ...at, who: 'boss', rate });
        break;
      }
      case 'parry':
        this.choke('boss');
        if (e.perfect) {
          this.duck(0.28, 0.32, 0.9);
          this.emit('parry_hit', { ...at, near: true, vary: 0.012 });
          this.emit('parry_ring', { ...at, near: true, vary: 0, rate: semitones(STREAK[Math.min(Math.max(e.streak, 1), STREAK.length) - 1]!) });
          if (!e.melee) this.emit('wave_reflect', { ...at, delay: 0.05 });
        } else { this.duck(0.65, 0.08, 0.35); this.emit('parry', { ...at, near: true }); }
        break;
      case 'guard':
        this.choke(e.on === 'player' ? 'boss' : 'player');
        this.emit(e.on === 'player' ? 'guard' : 'guard_boss', at);
        break;
      case 'hit':
        if (e.on === 'boss') {
          if (e.attack === 'deathblow') { this.duck(0.12, 0.9, 1.8); this.emit('deathblow', { ...at, near: true, vary: 0.01 }); }
          else this.emit(e.attack === 'riposte' ? 'hit_riposte' : HEAVY.has(e.attack) ? 'hit_heavy' : 'hit', at);
        } else {
          this.choke('player'); this.duck(0.55, 0.12, 0.6);
          this.emit('hurt', { ...at, near: true });
          if (HEAVY.has(e.attack)) this.emit('hit_heavy', { ...at, gain: 0.45, rate: 0.85 });
        }
        break;
      // 자세 붕괴는 패링이나 타격과 같은 순간에 온다. 살짝 늦춰 두 소리를 모두 들리게 한다.
      case 'broken': this.duck(0.2, 0.6, 1.4); this.emit(e.who === 'boss' ? 'broken_boss' : 'broken_player', { ...at, near: true, delay: 0.09, vary: 0.01 }); break;
      case 'wave': this.emit('wave', at); break;
      case 'waveHit': this.emit('wave_hit', at); break;
      case 'dodge': this.choke('player'); this.emit('dodge', { ...at, who: 'player' }); break;
      case 'evade': this.emit('evade', { ...at, who: 'player', near: true }); break;
      case 'heal': this.emit('heal', { ...at, who: 'player', near: true, vary: 0 }); break;
      case 'phase': this.emit('phase', { ...at, who: 'boss', near: true, vary: 0 }); break;
      case 'end': { const who = e.won ? 'boss' : 'player'; this.emit(who === 'boss' ? 'fall_boss' : 'fall_player', { ...at, who, delay: 0.25 }); }
    }
  }

  /** 발이 바닥에 닿는 순간 부른다. speed는 m/s */
  footstep(who: Who, speed: number): void {
    if (speed < 0.2) return;
    const k = Math.min(1.2, speed / 5.4);
    this.emit(who === 'boss' ? 'step_boss' : 'step', { who, gain: 0.45 + 0.6 * k, rate: 0.93 + 0.1 * k, vary: 0.06 });
    if (Math.random() < 0.5) this.foley(who, 0.4 + 0.4 * k);
  }

  /** 몸을 크게 움직일 때 나는 옷자락(플레이어)과 갑옷(보스) 소리. strength는 0~1 */
  foley(who: Who, strength = 1): void { this.emit(who === 'boss' ? 'armour' : 'cloth', { who, gain: strength, vary: 0.08 }); }

  // ---- 음악 ----
  /** 다음 박자에서 곡을 바꾼다. 같은 상태를 다시 불러도 이어서 연주한다. */
  setMusic(state: MusicState): void {
    if (state === this.want && (state === 'off' || this.now?.state === state)) return;
    this.want = state;
    const c = this.context();
    if (c) this.startMusic();
  }

  private startMusic(): void {
    const c = this.ctx!, next = this.want, old = this.now, t = c.currentTime + 0.01;
    if (old?.state === next) return;
    const data = next === 'off' ? undefined : this.buffers.get('music_' + next)?.data;
    let at = t;
    if (old) {
      const elapsed = t - old.start, toRage = old.state === 'fight1' && next === 'fight2';
      if (elapsed <= 0.05) { old.source.stop(t); at = t; }
      else {
        if (next !== 'off') at = old.start + Math.ceil(elapsed / old.beat) * old.beat;
        const fade = next === 'off' ? 1.5 : toRage ? 0.6 : next === 'title' ? 1.6 : next === 'fight1' ? 0.7 : 0.9;
        old.level.gain.setValueAtTime(old.level.gain.value, at); old.level.gain.linearRampToValueAtTime(0, at + fade); old.source.stop(at + fade + 0.02);
        // 격노의 포효가 먼저 울리고, 보스가 다시 움직이는 순간 2단계 곡이 시작된다.
        if (toRage) at = t + 1.75;
      }
      this.now = null;
    }
    if (next === 'off' || !data) return; // 아직 받는 중이면 도착했을 때 다시 불린다.
    const piece: Piece = manifest.music[next], gain = c.createGain(), level = c.createGain(), soft = next === 'title' ? 1.2 : 0.02;
    const source = new AudioBufferSourceNode(c, { buffer: data });
    if (piece.loopEnd) { source.loop = true; source.loopStart = piece.loopStart!; source.loopEnd = piece.loopEnd; }
    gain.gain.setValueAtTime(0, at); gain.gain.linearRampToValueAtTime(1, at + soft); level.gain.value = piece.gain;
    // 등장은 gain, 퇴장은 level이 맡아 등장 도중에 바뀌어도 튀지 않는다.
    source.connect(level).connect(gain).connect(this.duckNode); source.start(at, piece.loopStart ?? 0);
    const playing: Playing = this.now = { state: next, source, level, start: at, beat: piece.beat };
    source.onended = () => { if (this.now === playing) this.now = null; };
  }
}

/** MP3 앞의 빈 구간은 브라우저마다 다르다. 실제 소리가 시작하는 위치를 찾아 거기서 재생한다. */
function onset(b: AudioBuffer): number {
  let peak = 0, first = Infinity;
  for (let ch = 0; ch < b.numberOfChannels; ch++) for (const v of b.getChannelData(ch)) peak = Math.max(peak, Math.abs(v));
  for (let ch = 0; ch < b.numberOfChannels; ch++) { const k = b.getChannelData(ch).findIndex(v => Math.abs(v) > peak * 0.02); if (k >= 0) first = Math.min(first, k); }
  return Number.isFinite(first) ? Math.max(0, first / b.sampleRate - 0.001) : 0;
}
