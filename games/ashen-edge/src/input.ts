import type { Action } from './sim/world.ts';

const KEYS: Record<string, Action> = { Space: 'dodge', KeyF: 'heavy', KeyR: 'heal' };
const PAD: [number, Action][] = [[5, 'light'], [7, 'heavy'], [4, 'parry'], [1, 'dodge'], [12, 'heal']];

/** 키보드·마우스와 표준 배열 게임패드를 하나의 입력으로 합친다. */
export class Controls {
  pressed: Action[] = [];
  lookX = 0; lookY = 0;
  toggleLock = false;
  onPad: () => void = () => {};
  private keys = new Set<string>();
  private guardMouse = false;
  private padHeld = new Set<number>();
  private active: () => boolean;

  constructor(active: () => boolean) {
    this.active = active;
    addEventListener('keydown', e => {
      if (!active()) return;
      if (e.code === 'Space' || e.code === 'Tab') e.preventDefault();
      if (e.repeat) return;
      this.keys.add(e.code);
      if (KEYS[e.code]) this.pressed.push(KEYS[e.code]);
      if (e.code === 'KeyQ' || e.code === 'Tab') this.toggleLock = true;
    });
    addEventListener('keyup', e => this.keys.delete(e.code));
    addEventListener('mousedown', e => {
      if (!active()) return;
      if (e.button === 0) this.pressed.push('light');
      if (e.button === 2) { this.pressed.push('parry'); this.guardMouse = true; }
    });
    addEventListener('mouseup', e => { if (e.button === 2) this.guardMouse = false; });
    addEventListener('mousemove', e => {
      if (!active()) return;
      this.lookX += e.movementX * 0.0024; this.lookY += e.movementY * 0.0024;
    });
    addEventListener('contextmenu', e => e.preventDefault());
    addEventListener('blur', () => this.clear());
  }

  clear(): void { this.keys.clear(); this.guardMouse = false; this.pressed.length = 0; this.padHeld.clear(); this.lookX = this.lookY = 0; }

  /** 매 프레임 호출. x는 오른쪽, y는 앞쪽. */
  poll(dt: number): { x: number; y: number; guard: boolean } {
    const k = (c: string) => this.keys.has(c) ? 1 : 0;
    let x = k('KeyD') - k('KeyA'), y = k('KeyW') - k('KeyS');
    let guard = this.guardMouse;
    const pad = gamepads().find(p => p?.connected && p.mapping === 'standard');
    if (pad) {
      const [sx, sy] = stick(pad.axes[0], pad.axes[1]), [rx, ry] = stick(pad.axes[2], pad.axes[3]);
      if (sx || sy) { x = sx; y = -sy; }
      this.lookX += rx * dt * 0.0034; this.lookY += ry * dt * 0.0024;
      pad.buttons.forEach((b, i) => {
        if (!b.pressed) { this.padHeld.delete(i); return; }
        if (this.padHeld.has(i)) return;
        this.padHeld.add(i);
        if (!this.active()) { if (i === 0 || i === 9) this.onPad(); return; }
        const hit = PAD.find(p => p[0] === i);
        if (hit) this.pressed.push(hit[1]);
        if (i === 11) this.toggleLock = true;
      });
      guard ||= this.active() && pad.buttons[4].pressed;
    }
    const len = Math.hypot(x, y);
    if (len > 1) { x /= len; y /= len; }
    return { x, y, guard };
  }

  rumble(strong: number, weak: number, duration: number): void {
    const pad = gamepads().find(p => p?.connected);
    pad?.vibrationActuator?.playEffect('dual-rumble', { strongMagnitude: strong, weakMagnitude: weak, duration }).catch(() => {});
  }
}

function stick(x: number, y: number): [number, number] {
  const len = Math.hypot(x, y), dead = 0.16;
  if (len < dead) return [0, 0];
  const k = Math.min(1, (len - dead) / (1 - dead)) / len;
  return [x * k, y * k];
}

/** 일부 웹 환경은 게임패드 접근을 예외로 막는다. 그때는 키보드와 마우스만 쓴다. */
let padBlocked = false;
function gamepads(): (Gamepad | null)[] {
  if (padBlocked) return [];
  try { return [...navigator.getGamepads()]; } catch { padBlocked = true; return []; }
}
