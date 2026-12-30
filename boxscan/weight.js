// 중량 판별 규칙. 화면이나 카메라와 상관없는 계산만 모아 둔 파일이라 자동 테스트가 쉽다.
// 중량은 소수 오차를 피하려고 0.1kg 단위 정수로 다룬다. (23.3kg = 233)
(function (root) {
  'use strict';
  const MIN = 10;   // 1.0kg
  const MAX = 500;  // 50.0kg

  // 확인된 중량 바코드는 두 가지뿐이다.
  //   30자리: 상품6 + 중량6 + 업체6 + 이력12
  //   37자리: 상품6 + 중량6 + 업체6 + (0 또는 L)1 + 묶음번호14 + 끝번호4
  const SHAPES = [/^\d{30}$/, /^\d{18}[0L]\d{18}$/];

  function parseBarcode(text) {
    if (!SHAPES.some((re) => re.test(text))) return null; // 중량 바코드가 아님
    const tenths = Number(text.slice(6, 12));
    // 37자리 라벨에는 상품 번호만 다른 바코드가 여러 개 붙는다. 상품 번호를 뺀 나머지가 같으면 같은 박스로 본다.
    // 30자리는 라벨에 하나뿐이므로 전체가 같아야 같은 박스다.
    const key = text.length === 37 ? text.slice(6).replace('L', '0') : text;
    return { tenths, key, code: text.slice(0, 6), ok: tenths >= MIN && tenths <= MAX };
  }

  // 직접 입력한 글자를 중량으로 바꾼다. 애매하면 null.
  function parseManual(s) {
    if (!/^\d{1,2}(\.\d?)?$/.test(s)) return null;
    const [a, b] = s.split('.');
    const tenths = Number(a) * 10 + Number(b || 0);
    return tenths >= MIN && tenths <= MAX ? tenths : null;
  }

  const format = (tenths) =>
    Math.floor(tenths / 10).toLocaleString('ko-KR') + '.' + (tenths % 10);

  // 음성용 한글 읽기. 233 -> "이십삼점삼 킬로" (폰마다 숫자를 다르게 읽지 않도록 직접 바꾼다)
  const DIGIT = ['영', '일', '이', '삼', '사', '오', '육', '칠', '팔', '구'];
  function toSpeech(tenths) {
    const n = Math.floor(tenths / 10), t = Math.floor(n / 10), o = n % 10, d = tenths % 10;
    const whole = (t ? (t > 1 ? DIGIT[t] : '') + '십' : '') + (o || !t ? DIGIT[o] : '');
    return whole + (d ? '점' + DIGIT[d] : '') + ' 킬로';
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
      if (this.held && this.held.key === box.key) {
        this.held.seen = now;
        return { type: 'held', box };
      }
      const p = this.pending;
      if (p && p.key === box.key && now - p.at <= this.pendingMs) { p.count++; p.at = now; }
      else this.pending = { key: box.key, count: 1, at: now };
      if (this.pending.count < this.need) return { type: 'reading', box };
      this.pending = null;
      this.held = { key: box.key, seen: now };
      return { type: known.has(box.key) ? 'duplicate' : 'add', box };
    }
    // 팝업이 떠 있던 시간은 "안 보인 시간"으로 치지 않는다.
    resume(now) { this.pending = null; if (this.held) this.held.seen = now; }
  }

  const api = { parseBarcode, parseManual, format, toSpeech, Tracker, MIN, MAX };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.BoxWeight = api;
})(typeof self !== 'undefined' ? self : this);
