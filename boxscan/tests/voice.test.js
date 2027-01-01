'use strict';
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path');
const Voice = require('../voice.js'), W = require('../weight.js');
const read = (f) => { const b = fs.readFileSync(path.join(__dirname, '../voice', f)); return Voice.unpack(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const native = (t) => t.replace(/^\d+/, (n) => W.whole(Number(n))).replace(/[ ,]/g, '');

test('조각을 이으면 언제나 원래 말과 같고, 모르는 말은 null', () => {
  const has = (k) => ['일점삼', '삼', '육', '백', '이십점영', '취소', '3박스', '박스', '삼십오'].includes(k);
  assert.deepEqual(Voice.split('일점삼삼육', has), ['일점삼', '삼', '육']);
  assert.deepEqual(Voice.split('백이십점영, 3박스', has), ['백', '이십점영', null, '3박스']);
  assert.deepEqual(Voice.split('일점삼 취소', has), ['일점삼', '취소']);
  assert.deepEqual(Voice.split('35박스', has), ['삼십오', '박스']);
  assert.equal(Voice.split('모르는 말', has), null);
});

for (const f of ['f.bin', 'm.bin']) test(`${f}: 앱이 하는 말을 모두 말할 수 있다`, () => {
  const p = read(f), has = (k) => Object.hasOwn(p.map, k);
  const ok = (t) => { const k = Voice.split(t, has); assert.ok(k, t); assert.equal(k.filter(Boolean).map(native).join(''), t.split(', ').map(native).join(''), t); return k; };
  for (let w = 1000; w <= 50000; w += 100) assert.equal(ok(W.toSpeech(w)).length, 1, '박스 중량은 한 번에 말한다');
  for (let w = 1; w < 60000; w += 7) ok(W.toSpeech(w));
  for (let w = 50000; w < 9999000; w += 12300) { ok(W.toSpeech(w)); ok(W.toSpeech(w) + ', 12박스'); ok(W.toSpeech(w) + ' 취소'); }
  for (let n = 0; n <= 9999; n++) ok(`${n}개 저장했어요`);
  for (let n = 1; n <= 100; n++) { ok(`${n}박스`); ok(`${n}팩`); }
  // app.js가 말하는 나머지 문장
  const src = fs.readFileSync(path.join(__dirname, '../app.js'), 'utf8');
  const said = ['중량을 적어주세요', '박스 수를 적어주세요', '개수를 적어주세요', '라벨이 두 개 보여요', '중량을 직접 입력해 주세요', '어떤 상품인지 골라주세요', '처음 보는 품목이에요', '후방', '매장'];
  for (const m of src.matchAll(/say\('([^']+)'\)/g)) said.push(m[1]);
  for (const t of [...said, '후방에 넣었어요', '매장에 넣었어요']) ok(t);
  // 조각이 파일 안에 모두 있다
  for (const [at, len] of Object.values(p.map)) assert.ok(len > 200 && p.base + at + len <= p.buf.byteLength);
});
