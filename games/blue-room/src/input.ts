import type { Input } from './sim/ride.ts';

/** 누른 자리가 중심이 되는 엄지 스틱. 화면 어디를 눌러도 된다. 마우스와 방향키도 받는다. */
export class Thumb implements Input {
  x = 0; y = 0; held = false; step = false; enabled = false;
  /** 짧게 누른 뒤 곧바로 다시 누르면 두 번 누르기로 본다(ms) */
  private downAt = -1e9; private upAt = -1e9; private short = false;
  private id = -1; private cx = 0; private cy = 0; private keys = new Set<string>(); private el: HTMLElement; private ring: HTMLElement; private dot: HTMLElement;
  constructor(el: HTMLElement, ring: HTMLElement) {
    this.el = el; this.ring = ring; this.dot = ring.firstElementChild as HTMLElement; const R = 52;
    el.addEventListener('pointerdown', e => { if (!this.enabled || this.id >= 0 || (e.target as Element).closest('button,input')) return; this.id = e.pointerId; const b = el.getBoundingClientRect(); this.cx = e.clientX - b.left; this.cy = e.clientY - b.top; this.x = this.y = 0; this.held = true; this.step = this.short && e.timeStamp - this.upAt < 300; this.downAt = e.timeStamp; this.draw(); try { el.setPointerCapture(e.pointerId); } catch { /* 이미 떨어진 손가락 */ } });
    el.addEventListener('pointermove', e => { if (e.pointerId !== this.id) return; const b = el.getBoundingClientRect(); let dx = e.clientX - b.left - this.cx, dy = e.clientY - b.top - this.cy; const n = Math.hypot(dx, dy); if (n > R) { const k = 1 - R / n; this.cx += dx * k; this.cy += dy * k; dx *= R / n; dy *= R / n; } this.x = dx / R; this.y = -dy / R; this.draw(); });
    const up = (e: PointerEvent) => { if (e.pointerId !== this.id) return; this.short = e.type === 'pointerup' && !this.step && e.timeStamp - this.downAt < 230; this.upAt = e.timeStamp; this.release(); }; el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); el.addEventListener('lostpointercapture', up);
    addEventListener('keydown', e => { if ((e.key.startsWith('Arrow') || e.key === 'Shift') && this.enabled) { this.keys.add(e.key); this.fromKeys(); e.preventDefault(); } }); addEventListener('keyup', e => { if (this.keys.delete(e.key)) this.fromKeys(); }); addEventListener('blur', () => { this.keys.clear(); this.release(); });
    for (const t of ['touchmove', 'gesturestart', 'contextmenu', 'dblclick']) document.addEventListener(t, e => { if (!(e.target as Element).closest?.('input')) e.preventDefault(); }, { passive: false });
  }
  private fromKeys(): void { const k = (a: string) => +this.keys.has('Arrow' + a); this.x = k('Right') - k('Left'); this.y = k('Up') - k('Down'); this.held = this.keys.size > 0; this.step = this.keys.has('Shift'); }
  release(): void { this.id = -1; this.x = this.y = 0; this.held = this.step = false; this.ring.classList.remove('on'); }
  private draw(): void { this.ring.classList.add('on'); this.ring.style.transform = `translate(${this.cx}px,${this.cy}px)`; this.dot.style.transform = `translate(${this.x * 44}px,${-this.y * 44}px)`; }
}
