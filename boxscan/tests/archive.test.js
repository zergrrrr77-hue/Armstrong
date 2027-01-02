const test = require('node:test'), assert = require('node:assert/strict');
const { Book } = require('../book.js'), A = require('../archive.js');
const s1 = { date: '2026-01-05', rows: [{ id: 'a' }], pdf: 'QUJD' }; s1.id = A.sheetId(s1);
const rec = (id, start, w = 1000, more = {}) => ({ id, start, saved: start + 5, date: '2026-01-05', sheetId: s1.id, book: JSON.parse(JSON.stringify(new Book({ items: w ? [{ w, by: '바코드', key: 'k' + id }] : [] }))), ...more });
test('비교할 지난번은 먼저 시작한 것 중 가장 최근의 내용 있는 기록', () => {
  const all = [rec('a', 1), rec('b', 2), rec('empty', 3, 0), rec('nosheet', 4, 1000, { sheetId: null }), rec('now', 5), rec('later', 6)];
  assert.equal(A.previous(all, { id: 'now', start: 5 }).id, 'b');
  assert.equal(A.previous(all, { id: 'a', start: 1 }), null);
});
test('백업은 그대로 되돌아오고 깨진 파일은 막는다', () => {
  const text = A.pack([rec('a', 1)], [s1], 9), d = A.unpack(text);
  assert.deepEqual([d.records, d.sheets], [[rec('a', 1)], [s1]]);
  const broken = (f) => { const x = JSON.parse(text); f(x); return JSON.stringify(x); };
  for (const t of ['', 'hello', '{}', text.slice(0, -5), broken((x) => (x.sheets = [])), broken((x) => (x.sheets[0].pdf = 'QUJE')), broken((x) => (x.records[0].book.items[0].w = 1.5)), broken((x) => (x.records[0].start = null))])
    assert.throws(() => A.unpack(t), { name: 'BackupError' });
});
test('불러오기는 있는 기록을 덮어쓰지 않고, 두 번 불러와도 늘지 않는다', () => {
  const have = [rec('a', 1), rec('b', 2, 7000)], got = [rec('a', 1), rec('b', 2, 8000), rec('c', 3)];
  const p = A.plan(have, got);
  assert.deepEqual([p.add.map((r) => r.id), p.same, p.copies], [['b~7', 'c'], 1, 1]);
  const again = A.plan([...have, ...p.add], got);
  assert.deepEqual([again.add.length, again.same], [0, 3]);
});
test('이름은 이어받아도 이 기록의 중량과 연결은 그대로다', () => {
  const b = new Book(), x = b.link(['111111']); b.add(1000, '바코드', x.id, 'a');
  const o = new Book(), y = o.create('목살', ['222222']); o.rename(o.link(['111111']).id, '등심'); y.row = 'r1'; o.alias = { 'v:1': '2' };
  b.adopt(o); b.adopt(o);
  assert.deepEqual([b.product(x.id).name, b.group(x.id).sum, b.products.length, b.link(['222222']).row, b.alias['v:1']], ['등심', 1000, 2, 'r1', '2']);
});
test('백업을 불러오면 휴지통의 같은 기록은 되살리고, 내용이 다르면 따로 넣는다', () => {
  const bin = [rec('a', 1, 1000, { gone: 50 }), rec('b', 2, 7000, { gone: 50 })], p = A.plan(bin, [rec('a', 1), rec('b', 2, 8000)]);
  assert.deepEqual([p.add.map((r) => [r.id, r.gone]), p.same, p.copies], [[['a', undefined], ['b~7', undefined]], 0, 1]);
  const twice = A.plan([rec('b', 2, 7000), rec('b~7', 2, 8000, { gone: 50 })], [rec('b', 2, 8000)]);
  assert.deepEqual([twice.add.map((r) => r.id), twice.same], [['b~7'], 0]);
});
test('휴지통은 30일 뒤에 비운다', () => {
  const day = 864e5, r = { gone: 100 * day };
  assert.deepEqual([0, 1, 29, 29.5, 30, 31, -5].map((n) => A.daysLeft(r, (100 + n) * day)), [30, 29, 1, 1, 0, -1, 30]);
});
