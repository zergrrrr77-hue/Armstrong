import type { GameEvent } from './sim/world.ts';

/** 녹음 파일 없이 WebAudio로 합성하는 임시 효과음. */
export class Sound {
  private ctx: AudioContext | null = null;
  private out!: GainNode;
  private noise!: AudioBuffer;
  private room!: ConvolverNode;
  volume = 0.7;

  unlock(): void {
    if (this.ctx) { void this.ctx.resume(); return; }
    const c = this.ctx = new AudioContext({ latencyHint: 'interactive' });
    const comp = c.createDynamicsCompressor();
    this.out = c.createGain(); this.out.gain.value = this.volume;
    this.out.connect(comp).connect(c.destination);
    // 돌 마당 같은 짧은 잔향
    const ir = c.createBuffer(2, c.sampleRate * 1.6, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const r = ir.getChannelData(ch); for (let i = 0; i < r.length; i++) r[i] = (Math.random() * 2 - 1) * (1 - i / r.length) ** 5; }
    this.room = c.createConvolver(); this.room.buffer = ir;
    const wet = c.createGain(); wet.gain.value = 0.5; this.room.connect(wet).connect(this.out);
    this.noise = c.createBuffer(1, c.sampleRate, c.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }

  setVolume(v: number): void { this.volume = v; if (this.ctx) this.out.gain.value = v; }

  private env(peak: number, length: number, delay = 0): [GainNode, number] {
    const g = this.ctx!.createGain(), t = this.ctx!.currentTime + delay;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + 0.004);
    g.gain.exponentialRampToValueAtTime(0.0001, t + length);
    g.connect(this.out);
    return [g, t];
  }
  private hiss(peak: number, length: number, from: number, to: number, q = 1): void {
    const [g, t] = this.env(peak * 3.2, length);
    const s = this.ctx!.createBufferSource(), f = this.ctx!.createBiquadFilter();
    s.buffer = this.noise; f.type = 'bandpass'; f.Q.value = q;
    f.frequency.setValueAtTime(from, t); f.frequency.exponentialRampToValueAtTime(to, t + length);
    s.connect(f).connect(g); s.start(t, Math.random() * 0.5, length);
  }
  private tone(peak: number, length: number, from: number, to = from, type: OscillatorType = 'sine', delay = 0): void {
    const [g, t] = this.env(peak, length, delay);
    const o = this.ctx!.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(from, t); o.frequency.exponentialRampToValueAtTime(to, t + length);
    o.connect(g); o.start(t); o.stop(t + length);
  }
  /** 금속 막대의 비정수 배음. 쇠가 부딪히는 소리의 핵심이다. */
  private metal(peak: number, length: number, base: number): void {
    [1, 2.76, 5.4, 8.93].forEach((m, i) => this.tone(peak * 2.4 / (i + 1), length / (1 + i * 0.6), base * m * (0.99 + Math.random() * 0.02)));
  }

  /** 칼날끼리의 충돌: 날카로운 접촉음 + 맑게 우는 배음 + 묵직한 저음 + 잔향 */
  private clash(perfect: boolean, streak: number): void {
    const c = this.ctx!, t = c.currentTime;
    const pitch = (perfect ? 1 : 0.72) * 2 ** (Math.min(streak - 1, 7) / 12) * (0.99 + Math.random() * 0.02);
    const bus = c.createGain(); bus.gain.value = perfect ? 1.7 : 1.2; bus.connect(this.out); bus.connect(this.room);
    const ring = perfect ? 1.5 : 0.4;
    for (const [ratio, gain, decay] of [[1, .2, 1], [1.007, .16, .9], [1.52, .13, .7], [2.31, .15, .8], [2.33, .1, .6], [3.87, .12, .45], [5.12, .09, .3], [7.4, .06, .18]]) {
      const o = c.createOscillator(), g = c.createGain(); o.frequency.value = 1180 * ratio * pitch;
      g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.0001, t + ring * decay);
      o.connect(g).connect(bus); o.start(t); o.stop(t + ring * decay);
    }
    const crack = c.createBufferSource(), high = c.createBiquadFilter(), g = c.createGain();
    crack.buffer = this.noise; high.type = 'highpass'; high.frequency.value = 2600;
    g.gain.setValueAtTime(1.1, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.045);
    crack.connect(high).connect(g).connect(bus); crack.start(t, Math.random() * 0.5, 0.06);
    if (perfect) { this.tone(1, 0.26, 170, 42); this.tone(0.5, 0.09, 420, 120, 'triangle'); }
    else this.tone(0.5, 0.12, 180, 70);
  }

  play(e: GameEvent): void {
    if (!this.ctx) return;
    const vary = 0.94 + Math.random() * 0.12;
    switch (e.type) {
      case 'swing': { const big = e.who === 'boss' || e.attack === 'heavy'; this.hiss(big ? 0.5 : 0.35, big ? 0.28 : 0.18, 500 * vary, big ? 1500 : 2600); break; }
      case 'hit': this.tone(0.9, 0.2, 150 * vary, 45); this.hiss(0.6, 0.12, 1800, 400); if (e.attack === 'deathblow') this.tone(0.8, 0.9, 70, 28); break;
      case 'guard': this.metal(0.18, 0.22, 420 * vary); this.hiss(0.35, 0.08, 1500, 700); break;
      case 'parry': this.clash(e.perfect, e.streak); break;
      case 'telegraph': if (e.perilous) { this.tone(0.22, 0.5, 330, 311, 'sawtooth'); this.tone(0.22, 0.5, 466, 440, 'sawtooth', 0.06); } break;
      case 'broken': this.metal(0.4, 1.4, 240); this.tone(0.9, 0.7, 95, 30); break;
      case 'dodge': this.hiss(0.25, 0.2, 900, 300, 0.6); break;
      case 'evade': this.hiss(0.2, 0.3, 3000, 6000, 2); break;
      case 'heal': this.tone(0.2, 0.5, 520, 780); this.tone(0.14, 0.7, 780, 1040, 'sine', 0.1); break;
      case 'phase': this.tone(0.9, 1.4, 75, 38, 'sawtooth'); this.hiss(0.6, 1.2, 300, 120); break;
      case 'end': (e.won ? [262, 392, 523] : [196, 156, 98]).forEach((f, i) => this.tone(0.25, 1.8, f, f, 'triangle', i * 0.18));
    }
  }
}
