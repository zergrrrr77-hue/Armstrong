// 중량 판별 규칙. 화면이나 카메라와 상관없는 계산만 모아 둔 파일이라 자동 테스트가 쉽다.
// 중량은 소수 오차를 피하려고 g 단위 정수로 다룬다. (23.3kg = 23300)
(function (root) {
  'use strict';
  const MIN = 1000;      // 박스 최소 1kg
  const MIN_PACK = 50;   // 매장 팩 최소 0.05kg
  const MAX = 50000;     // 50kg

  // 확인된 중량 바코드는 네 가지뿐이다. 박스 라벨의 중량은 0.1kg, 매장 팩은 g 단위다.
  //   30자리: 상품6 + 중량6 + 업체6 + 이력12
  //   37자리: 상품6 + 중량6 + 업체6 + (0 또는 L)1 + 묶음번호14 + 끝번호4
  //   34자리(한우): 상품6 + 중량6 + 업체6 + 이력번호12(002로 시작) + 도축장4
  //   18자리(매장 팩): 상품6 + 가격6 + 숫자1 + 중량(g)5
  const PACK = /^\d{18}$/;
  const SHAPES = [/^\d{30}$/, /^\d{18}[0L]\d{18}$/, /^\d{18}002\d{13}$/];

  function parseBarcode(text) {
    if (PACK.test(text)) {
      const w = Number(text.slice(13));
      return { w, key: text, code: text.slice(0, 6), vendor: 'pack', pack: true, ok: w >= MIN_PACK && w <= MAX };
    }
    if (!SHAPES.some((re) => re.test(text))) return null; // 중량 바코드가 아님
    const w = Number(text.slice(6, 12)) * 100;
    // 37자리와 34자리 라벨에는 상품 번호만 다른 바코드가 여러 개 붙는다. 상품 번호를 뺀 나머지가 같으면 같은 박스로 본다.
    // 30자리는 라벨에 하나뿐이므로 전체가 같아야 같은 박스다.
    const key = text.length === 30 ? text : text.slice(6).replace('L', '0');
    return { w, key, code: text.slice(0, 6), vendor: text.slice(12, 18), pack: false, ok: w >= MIN && w <= MAX };
  }

  // 직접 입력한 글자를 중량으로 바꾼다. 애매하면 null.
  function parseManual(s, pack = false) {
    if (!/^\d{1,2}(\.\d{0,3})?$/.test(s)) return null;
    const [a, b] = s.split('.');
    const w = Number(a) * 1000 + Number((b || '').padEnd(3, '0'));
    return w >= (pack ? MIN_PACK : MIN) && w <= MAX ? w : null;
  }

  // 계산식(+ − ×)을 푼다. 곱하기를 먼저 한다. 소수 오차가 없게 1/1000 단위 정수로 계산한다.
  // 덜 적은 식이거나 1/1000 아래가 남으면(몰래 반올림하지 않으려고) null.
  // parts: 12.5+13.2나 12.5×3처럼 여러 박스로 나눌 수 있으면 박스별 중량, 아니면 null
  const NUM = '\\d{1,4}(?:\\.\\d{0,3})?', EXPR = new RegExp(`^${NUM}(?:[+−×]${NUM})*$`);
  const milli = (s) => { const [a, b = ''] = s.split('.'); return Number(a) * 1000 + Number(b.padEnd(3, '0')); };
  function calc(s) {
    if (!EXPR.test(s)) return null;
    let sum = 0n, parts = [];
    for (const [, sign, term] of s.matchAll(/([+−]?)([^+−]+)/g)) {
      const f = term.split('×').map(milli), scale = 1000n ** BigInt(f.length - 1), p = f.reduce((a, x) => a * BigInt(x), 1n);
      if (p % scale) return null;
      sum += (sign === '−' ? -1n : 1n) * (p / scale);
      let w = f[0], n = 1;
      if (f.length === 2) [w, n] = f[1] % 1000 === 0 ? [f[0], f[1] / 1000] : [f[1], f[0] / 1000];
      if (sign === '−' || f.length > 2 || !Number.isInteger(n) || n < 1 || n > 100) parts = null;
      if (parts) parts.push(...Array(n).fill(w));
    }
    return { value: Number(sum), parts: parts && parts.length > 1 && parts.length <= 100 ? parts : null };
  }
  const inRange = (w, pack = false) => w >= (pack ? MIN_PACK : MIN) && w <= MAX;

  // 0.1kg로 떨어지면 23.3, 아니면 1.336처럼 g까지 보여준다.
  const decimals = (g) => (g % 100 ? String(g % 1000).padStart(3, '0') : String((g % 1000) / 100));
  const plain = (g) => Math.floor(g / 1000) + '.' + decimals(g); // 쉼표 없는 숫자(복사·엑셀용)
  const format = (g) => Math.floor(g / 1000).toLocaleString('ko-KR') + '.' + decimals(g);

  // 음성용 한글 읽기. 23300 -> "이십삼점삼". 단위는 말하지 않는다 (폰마다 숫자를 다르게 읽지 않도록 직접 바꾼다)
  const DIGIT = ['영', '일', '이', '삼', '사', '오', '육', '칠', '팔', '구'];
  const whole = (n) => (n ? [...String(n)].reverse().map((c, i) => (c === '0' ? '' : (c === '1' && i ? '' : DIGIT[c]) + ['', '십', '백', '천'][i])).reverse().join('') : DIGIT[0]);
  function toSpeech(g) {
    const d = String(g % 1000).padStart(3, '0').replace(/0+$/, '') || '0'; // 딱 떨어져도 "이십점영". "이", "십"만으로는 잘못 듣기 쉽다
    return whole(Math.floor(g / 1000)) + '점' + [...d].map((x) => DIGIT[x]).join('');
  }

  // 연속 스캔 판단. 카메라가 읽은 결과를 계속 받아서 "더할지 말지"를 정한다.
  class Tracker {
    constructor() {
      this.need = 2;          // 같은 값을 두 번 읽어야 인정
      this.pendingMs = 1500;  // 두 번째 읽기를 기다리는 시간
      this.leaveMs = 2500;    // 이만큼 안 보이면 박스가 지나간 것으로 봄
      this.pending = null;
      this.held = null;
    }
    // texts: 이번 화면에서 읽은 바코드들, known: 이미 더한 박스 번호(Set)
    feed(texts, now, known) {
      if (this.held && now - this.held.seen > this.leaveMs) this.held = null;
      const boxes = new Map();
      for (const t of texts) {
        const p = parseBarcode(t);
        if (!p) continue;
        const same = boxes.get(p.key);
        if (!same) boxes.set(p.key, { ...p, codes: [p.code] });
        else if (!same.codes.includes(p.code)) same.codes.push(p.code);
      }
      if (boxes.size === 0) return { type: 'none' };
      if (boxes.size > 1) { this.pending = null; return { type: 'multi' }; }
      const box = [...boxes.values()][0];
      if (!box.ok) { this.pending = null; return { type: 'range' }; }
      // 같은 라벨에서 읽은 상품 번호를 모은다. 겹치는 번호가 있을 때만 같은 라벨로 본다(중량이 같은 다른 박스와 섞이지 않게).
      const seen = this.held && this.held.key === box.key ? this.held : this.pending && this.pending.key === box.key ? this.pending : null;
      if (seen && box.codes.some((c) => seen.codes.includes(c))) box.codes = [...new Set([...seen.codes, ...box.codes])];
      if (this.held && this.held.key === box.key) {
        this.held.seen = now; this.held.codes = box.codes;
        return { type: 'held', box };
      }
      const p = this.pending;
      if (p && p.key === box.key && now - p.at <= this.pendingMs) { p.count++; p.at = now; p.codes = box.codes; }
      else this.pending = { key: box.key, count: 1, at: now, codes: box.codes };
      if (this.pending.count < this.need) return { type: 'reading', box };
      this.pending = null;
      this.held = { key: box.key, seen: now, codes: box.codes };
      return { type: known.has(box.key) ? 'duplicate' : 'add', box };
    }
    // 팝업이 떠 있던 시간은 "안 보인 시간"으로 치지 않는다.
    resume(now) { this.pending = null; if (this.held) this.held.seen = now; }
  }

  const api = { parseBarcode, parseManual, calc, inRange, format, plain, whole, toSpeech, Tracker, MIN, MAX };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.BoxWeight = api;
})(typeof self !== 'undefined' ? self : this);
