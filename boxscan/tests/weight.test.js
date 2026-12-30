// 실행: node --test boxscan/tests/weight.test.js  (바코드 번호는 실제 라벨과 같은 모양의 가짜 번호)
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseBarcode, parseManual, format, toSpeech, Tracker } = require('../weight.js');

const b30 = (w, item = '111111', tail = '800000000001') => item + String(w).padStart(6, '0') + '222222' + tail;
const b37 = (w, item = '111111', mark = '0', end = '0001') =>
  item + String(w).padStart(6, '0') + '222222' + mark + '12601010000001' + end;
const none = new Set();

test('30자리와 37자리에서 중량을 읽는다', () => {
  for (const w of [103, 138, 140, 168, 173, 189, 191, 222, 233, 340]) {
    assert.equal(parseBarcode(b30(w)).w, w * 100);
    assert.equal(parseBarcode(b37(w)).w, w * 100);
    assert.equal(parseBarcode(b37(w, '111111', 'L')).w, w * 100);
  }
});
test('중량이 아닌 바코드는 무시한다', () => {
  for (const t of ['', '2017', 'L12601010000001', '11111100000000000000', '8260101120000501030002',
    'PS11100011110011112026010100220173', '4231111111111L126010100000011730', b30(233) + '0', b30(233).slice(1),
    b37(233, '111111', 'X'), '23.3kg'])
    assert.equal(parseBarcode(t), null, t);
});
test('1~50kg만 인정한다', () => {
  assert.equal(parseBarcode(b30(9)).ok, false);
  assert.equal(parseBarcode(b30(10)).ok, true);
  assert.equal(parseBarcode(b30(500)).ok, true);
  assert.equal(parseBarcode(b30(501)).ok, false);
  assert.equal(parseBarcode(b30(0)).ok, false);
  assert.equal(parseBarcode(b30(123400)).ok, false);
});
test('직접 입력', () => {
  assert.equal(parseManual('23.3'), 23300);
  assert.equal(parseManual('23'), 23000);
  assert.equal(parseManual('23.'), 23000);
  assert.equal(parseManual('50'), 50000);
  for (const s of ['', '.', '.5', '0', '0.9', '50.1', '23.4567', '1234', '1,234', '-18', 'abc', '2.3.3'])
    assert.equal(parseManual(s), null, s);
});
test('합계 표시와 소수 오차', () => {
  assert.equal(format(540300), '540.3');
  assert.equal(format(1234500), '1,234.5');
  assert.equal(format(0), '0.0');
  assert.equal(format(Array(30).fill(23300).reduce((a, b) => a + b)), '699.0');
});
test('음성으로 읽을 말', () => {
  const want = { 10: '일', 100: '십', 103: '십점삼', 140: '십사', 173: '십칠점삼', 200: '이십', 222: '이십이점이', 233: '이십삼점삼', 500: '오십' };
  for (const [w, s] of Object.entries(want)) assert.equal(toSpeech(Number(w) * 100), s + ' 킬로');
});
// 매장 팩: 상품6 + 가격6 + 숫자1 + 중량(g)5,  한우: 상품6 + 중량6 + 업체6 + 002이력 + 끝4
const pack = (g, item = '111111', price = '012340', mark = '2') => item + price + mark + String(g).padStart(5, '0');
const b34 = (w, item = '111111', vendor = '222222') => item + String(w).padStart(6, '0') + vendor + '002000000001' + '0001';
test('한우 34자리와 매장 팩 18자리', () => {
  assert.equal(parseBarcode(b34(24)).w, 2400);
  assert.equal(parseBarcode('PS' + b34(24).slice(2)), null);
  assert.equal(parseBarcode(b34(24).replace('002000000001', '112000000001')), null);
  for (const g of [2370, 1336, 50]) assert.deepEqual([parseBarcode(pack(g)).w, parseBarcode(pack(g)).ok], [g, true]);
  assert.equal(parseBarcode(pack(1336, '111111', '042484', '4')).w, 1336);
  assert.equal(parseBarcode(pack(49)).ok, false);
});
test('g 단위 표시와 입력', () => {
  assert.equal(format(1336), '1.336'); assert.equal(format(2370), '2.370'); assert.equal(format(1005), '1.005'); assert.equal(format(1234050), '1,234.050');
  assert.equal(parseManual('1.336', true), 1336); assert.equal(parseManual('0.3', true), 300); assert.equal(parseManual('0.3'), null);
  assert.equal(toSpeech(1336), '일점삼삼육 킬로'); assert.equal(toSpeech(2370), '이점삼칠 킬로'); assert.equal(toSpeech(1005), '일점영영오 킬로');
});
test('상품 번호가 겹치지 않는 라벨끼리는 번호를 모으지 않는다', () => {
  const t = new Tracker();
  t.feed([b34(44, '111111')], 0, none); t.feed([b34(44, '111111')], 100, none);
  const r = t.feed([b34(44, '333333')], 200, new Set());
  assert.deepEqual([r.type, r.box.codes], ['held', ['333333']]);
  assert.deepEqual(t.feed([b34(44, '111111'), b34(44, '444444')], 300, none).box.codes, ['111111', '444444']);
});
test('두 번 읽어야 더하고, 계속 비춰도 한 번만 더한다', () => {
  const t = new Tracker();
  assert.equal(t.feed([b30(233)], 0, none).type, 'reading');
  assert.equal(t.feed([b30(233)], 200, none).type, 'add');
  const known = new Set([parseBarcode(b30(233)).key]);
  for (let n = 400; n < 20000; n += 200) assert.equal(t.feed([b30(233)], n, known).type, 'held');
});
test('한 번씩 다른 값이 읽히면 더하지 않는다', () => {
  const t = new Tracker();
  for (let i = 0; i < 20; i++) assert.equal(t.feed([b30(i % 2 ? 233 : 283)], i * 100, none).type, 'reading');
});
test('오래 전에 읽은 한 번은 합치지 않는다', () => {
  const t = new Tracker();
  t.feed([b30(233)], 0, none);
  assert.equal(t.feed([b30(233)], 1600, none).type, 'reading');
});
test('한 라벨의 여러 중량 바코드는 한 박스다', () => {
  const t = new Tracker();
  const label = [b37(173, '111111'), b37(173, '333333', 'L'), b37(173, '444444')];
  assert.equal(t.feed([label[0]], 0, none).type, 'reading');
  assert.equal(t.feed(label, 100, none).type, 'add');
  assert.equal(t.feed([label[2]], 200, none).type, 'held');
});
test('함께 읽힌 상품 번호를 모아서 알려준다', () => {
  const t = new Tracker();
  t.feed([b37(173, '111111')], 0, none);
  assert.deepEqual(t.feed([b37(173, '111111'), b37(173, '333333')], 100, none).box.codes, ['111111', '333333']);
});
test('중량이 같아도 상품 번호가 다른 30자리는 다른 박스다', () => {
  const t = new Tracker();
  assert.equal(t.feed([b30(138, '111111', '000000000000'), b30(138, '222222', '000000000000')], 0, none).type, 'multi');
});
test('두 박스가 함께 보이면 더하지 않는다', () => {
  const t = new Tracker();
  for (let i = 0; i < 5; i++) assert.equal(t.feed([b30(233), b30(189)], i * 100, none).type, 'multi');
  assert.equal(t.feed([b30(233), b30(0)], 600, none).type, 'multi');
});
test('이미 더한 박스가 다시 보이면 물어본다', () => {
  const t = new Tracker();
  const known = new Set();
  const see = (w, at) => { t.feed([b30(w)], at, known); return t.feed([b30(w)], at + 100, known); };
  let r = see(233, 0); assert.equal(r.type, 'add'); known.add(r.box.key);
  r = see(189, 300); assert.equal(r.type, 'add'); known.add(r.box.key);
  assert.equal(see(233, 600).type, 'duplicate');
  assert.equal(see(189, 5000).type, 'duplicate');
});
test('범위 밖 중량은 더하지 않는다', () => {
  const t = new Tracker();
  t.feed([b30(900)], 0, none);
  assert.equal(t.feed([b30(900)], 100, none).type, 'range');
});
test('계산식: 곱하기 먼저, 정확한 g, 박스로 나누기', () => {
  const W = require('../weight.js'), { calc } = W, v = (s) => { const c = calc(s); return c && c.value; };
  assert.deepEqual(['12.5+13.2+8.4', '12.5×3', '20−0.7', '2+3×4', '0.1+0.2', '12.', '5−7', '1.5×1.5'].map(v), [34100, 37500, 19300, 14000, 300, 12000, -2000, 2250]);
  assert.deepEqual(['', '12+', '+3', '1.2.3', '1×', '12.345×0.5', 'a'].map(v), Array(7).fill(null)); // 덜 적었거나 g 아래가 남으면 계산하지 않는다
  assert.deepEqual(calc('12.5+13.2×2').parts, [12500, 13200, 13200]);
  assert.deepEqual(calc('3×12.5').parts, [12500, 12500, 12500]);
  assert.deepEqual(['20−0.7', '12.5', '1.5×1.5', '12.5×0', '12.5×101', '2×3×4'].map((s) => calc(s).parts), Array(6).fill(null));
  for (let i = 0; i < 300; i++) { const a = 1 + i * 37 % 49999, b = 1 + i * 91 % 49999, f = (g) => (g / 1000).toFixed(3); assert.equal(v(`${f(a)}+${f(b)}`), a + b); }
  assert.deepEqual([120000, 105300, 20000, 1010000, 300].map(W.toSpeech), ['백이십 킬로', '백오점삼 킬로', '이십 킬로', '천십 킬로', '영점삼 킬로']);
});
