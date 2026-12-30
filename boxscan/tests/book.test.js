// 실행: node --test boxscan/tests/book.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const { Book } = require('../book.js');

test('품목별 합계의 합은 전체 합계와 같다', () => {
  const b = new Book();
  const x = b.link(['111111']), y = b.link(['222222']);
  b.add(233, '바코드', x.id, 'k1'); b.add(140, '바코드', y.id, 'k2'); b.add(222, '바코드', x.id, 'k3'); b.add(100, '직접 입력', null);
  const g = b.groups();
  assert.deepEqual(g.map((i) => [i.count, i.sum]), [[2, 455], [1, 140], [1, 100]]);
  assert.equal(g.reduce((a, i) => a + i.sum, 0), b.total());
});
test('이름은 한 번만 정하면 다음에도 기억하고 초기화해도 남는다', () => {
  let b = new Book();
  b.rename(b.link(['111111']).id, ' 살치살 ');
  b.add(233, '바코드', b.link(['111111']).id, 'k'); b.setMemo('p1', '찢어짐');
  b.clear();
  b = new Book(JSON.parse(JSON.stringify(b)));
  assert.equal(b.link(['111111']).name, '살치살');
  assert.equal(b.items.length, 0); assert.equal(b.memo('p1'), '');
});
test('한 라벨의 여러 상품 번호는 한 품목이 된다', () => {
  const b = new Book();
  const p = b.link(['111111']); b.add(173, '바코드', p.id, 'a'); b.rename(p.id, '삼겹살');
  const q = b.link(['222222']); b.add(180, '바코드', q.id, 'b');
  assert.equal(b.groups().length, 2);
  b.link(['222222', '111111']);
  assert.equal(b.groups().length, 1);
  assert.equal(b.groups()[0].sum, 353);
  assert.equal(b.link(['222222']).name, '삼겹살');
});
test('이름이 다른 두 품목은 자동으로 합치지 않는다', () => {
  const b = new Book();
  b.rename(b.link(['111111']).id, '가'); b.rename(b.link(['222222']).id, '나');
  assert.equal(b.link(['222222', '111111']).name, '나');
  assert.equal(b.products.length, 2);
});
test('같은 이름을 적으면 합쳐지고 메모도 남는다', () => {
  const b = new Book();
  const x = b.link(['111111']), y = b.link(['222222']);
  b.rename(x.id, '목살'); b.add(100, '바코드', x.id, 'a'); b.add(200, '바코드', y.id, 'b');
  b.setMemo(x.id, '하나'); b.setMemo(y.id, '둘');
  assert.equal(b.rename(y.id, '목살'), x.id);
  assert.deepEqual([b.group(x.id).sum, b.memo(x.id), b.current], [300, '하나 / 둘', x.id]);
});
test('품목 없는 기록에 이름을 붙일 수 있다', () => {
  const b = new Book({ items: [{ w: 233, by: '바코드', key: 'old' }] });
  b.setMemo(null, '메모');
  const id = b.rename(null, '등심');
  assert.deepEqual([b.group(id).sum, b.memo(id), b.groups().length], [233, '메모', 1]);
});
test('취소와 깨진 저장 내용', () => {
  const b = new Book({ items: [{ w: 'x' }, null, { w: 100, pid: '없는품목' }], products: 'x', memos: null });
  assert.equal(b.items.length, 1); assert.equal(b.items[0].pid, null);
  assert.equal(b.undo().w, 100); assert.equal(b.undo(), null); assert.equal(b.total(), 0);
});
test('다음 상품: 화면만 비우고 기록은 남기며, 다시 찍으면 이어진다', () => {
  let b = new Book();
  assert.equal(b.next, true);
  const x = b.link(['111111']), y = b.link(['222222']);
  b.add(100, '바코드', x.id, 'a'); assert.equal(b.next, false);
  b.startNext();
  b = new Book(JSON.parse(JSON.stringify(b)));
  assert.deepEqual([b.next, b.current, b.total(), b.keys().has('a')], [true, null, 100, true]);
  b.add(200, '바코드', y.id, 'b'); b.add(300, '바코드', x.id, 'c');
  assert.deepEqual([b.next, b.current, b.group(x.id).sum, b.group(y.id).sum], [false, x.id, 400, 200]);
  b.startNext(); b.undo();
  assert.deepEqual([b.next, b.current, b.total()], [false, y.id, 300]);
  b.undo(); b.undo(); assert.equal(b.next, true);
});
test('다음 상품 표시가 없는 예전 기록은 마지막 상품을 이어서 보여준다', () => {
  const b = new Book({ products: [{ id: 'p1', name: '가', codes: [] }], items: [{ w: 100, pid: 'p1' }], current: 'p1' });
  assert.deepEqual([b.next, b.current], [false, 'p1']);
});
test('개수를 적은 뒤 마지막 취소는 중량이 아니라 그 개수를 되돌린다', () => {
  let b = new Book(); b.add(1000, '바코드', b.link(['111111']).id, 'a');
  b.count('r1', 'back', 15); b.count('r1', 'back', 17);
  b = new Book(JSON.parse(JSON.stringify(b)));
  assert.deepEqual([b.countRow, b.next, b.counts.r1.back], ['r1', false, 17]);
  b.undoCount(); assert.deepEqual([b.counts.r1.back, b.items.length, b.undoCount()], [15, 1, null]);
  b.count('r2', 'shop', 1); b.undoCount(); assert.equal(b.counts.r2, undefined);
  b.count('r1', 'back', 3); b.add(2000, '바코드', 'p1', 'b'); assert.deepEqual([b.countRow, b.countUndo], [null, null]);
  b.clear(); assert.deepEqual([b.next, b.countRow], [true, null]);
});
test('한꺼번에 더한 박스는 한꺼번에 취소하고, 한 칸의 박스만 고를 수 있다', () => {
  const b = new Book(), p = b.create('가').id;
  b.add(1000, '바코드', p, 'k', 1, 'back'); b.add(5000, '바코드', p, 'm', 1, 'shop');
  for (const w of [2000, 3000]) b.add(w, '직접 입력', p, null, 1, 'back').batch = 7;
  assert.equal(b.inCell('back', (x) => x && x.id === p).length, 3);
  const c = new Book(JSON.parse(JSON.stringify(b))), u = c.undo();
  assert.deepEqual([u.w, u.n, c.total()], [5000, 2, 6000]);
  assert.deepEqual([c.undo().w, c.undo().w, c.undo()], [5000, 1000, null]);
});
