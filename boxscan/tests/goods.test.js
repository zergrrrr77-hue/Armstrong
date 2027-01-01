// 상품과 번호는 모두 지어낸 것
const test = require('node:test');
const assert = require('node:assert/strict');
const { Book } = require('../book.js');
const S = require('../sheet.js');
const G = require('../goods.js');

const row = (id, bar, name, unit = 'KG') => ({ id, code: id, bar: bar + '0000000', name, unit, auto: false, pack: '1', stock: '1', cat: '', sub: '' });
const rows = [row('c1', '111111', '가 등심'), row('c2', '222222', '(원)나 안심'), row('c3', '333333', '나 안심')];
const head = { A: '상품코드', B: '상품명', C: '판매바코드', D: '바코드명' };
const line = (A, B, c, D = B) => ({ A, B, C: c + '0000000', D });
const list = G.make([head, line('c1', '가 등심', '111111'), line('c1', '가 등심', '444444', '(RP)가 등심 리테일팩'), line('c1', '가 등심', '555555', '가 살치살'),
  line('c9', '다 목심', '666666'), line('c2', '(원)나 안심', '777777'), line('c3', '나 안심', '888888'), line('c1', '가 등심', '999999'), line('c3', '나 안심', '999999'), { A: 'c8', B: '세트', C: '8801234567893' }]);
const box = (...codes) => ({ codes, vendor: 'v' });

test('상품 목록을 만든다', () => {
  assert.deepEqual([list.bars, list.items, list.twice], [6, 4, 1]); // 두 상품에 겹친 번호와 낱개 상품은 뺀다
  assert.equal(G.make([{ A: '이름' }]), null);
});
test('조사표에 없는 바코드만 목록에서 찾고, 이름이 같을 때만 묻지 않는다', () => {
  const b = new Book(), to = (...c) => { const p = b.product(S.place(rows, b, box(...c), list).pid); return p && S.rowOf(rows, p); };
  assert.equal(to('444444'), rows[0]);
  assert.equal(to('555555'), null); assert.deepEqual([S.known(rows, list, ['555555']).rows, S.known(rows, list, ['555555']).sure], [[rows[0]], false]);
  assert.equal(to('666666'), null); assert.deepEqual([S.known(rows, list, ['666666']).rows, S.known(rows, list, ['666666']).name], [[], '다 목심']);
  assert.equal(to('999999'), null);
  assert.equal(to('777777', '888888'), rows[2]); // TR 먼저
  assert.equal(to('888888', '222222'), rows[1]); // 조사표에 있는 번호가 목록보다 먼저
  assert.equal(to('444444', '123456'), rows[0]);
  const c = new Book(); c.create('내가 고름', ['444444']).row = 'c3';
  assert.equal(S.rowOf(rows, c.product(S.place(rows, c, box('444444'), list).pid)), rows[2]); // 직접 고른 것이 먼저
  assert.equal(S.rowOf(rows, new Book().product(S.place(rows, new Book(), box('444444')).pid)), null); // 목록이 없으면 예전과 같다
});
test('우리가 만든 엑셀을 읽고, 잠긴 파일은 이유를 알려준다', async () => {
  const x = S.toXlsx([{ ...rows[0], no: 1, price: '1', shop: '', back: '' }], { cells: new Map([['c1', { shop: null, back: null, memo: '', boxes: {}, pids: [] }]]), loose: [] });
  await assert.rejects(G.read(x), { name: 'SheetError' }); // 상품명이라는 열이 없다
  await assert.rejects(G.read(new Uint8Array([0xD0, 0xCF, 0x11, 0xE0])), /보안/);
  await assert.rejects(G.read(new Uint8Array([0x25, 0x50, 0x44, 0x46])), /엑셀/);
});
