// 실행: node --test boxscan/tests/*.test.js  (상품과 번호는 모두 지어낸 것)
const test = require('node:test');
const assert = require('node:assert/strict');
const { Book } = require('../book.js');
const S = require('../sheet.js');

const X = { no: 18, cat: 31, sub: 102, code: 181, bar: 229, name: 303, unit: 566, pack: 588, price: 666, stock: 709, shop: 750, back: 800 };
const HEAD = [['대분류명', 45], ['상품코드', 176], ['매입바코드', 237], ['기본단위', 557], ['실시간재고', 692], ['매장', 753], ['후방', 798]];
function page(lines, date = '2026-01-31') {
  const items = [{ s: ': ' + date, x: 58, y: 509 }, ...HEAD.map(([s, x]) => ({ s, x, y: 463 }))];
  lines.forEach((l, n) => { for (const k in l) items.push({ s: l[k], x: X[k], y: 440 - n * 22 }); });
  return items;
}
const line = (no, code, name, unit = 'KG', more = {}) => ({ no: String(no), cat: '가육', sub: '등심', code: '100000' + no, bar: unit === 'KG' ? code + '0000000' : code, name, unit, pack: '1', price: '1,000', stock: '-1.5', ...more });
const LINES = [line(1, '111111', '가 등심'), line(2, '222222', '나 등심'), line(3, '8800000000001', '다 세트', 'EA'), line(4, '8800000000002', '라 세트', 'EA', { shop: '자동적용', back: '자동적용' })];
const rows = S.parse([page(LINES)]).rows;
const box = (codes, vendor = 'v') => ({ codes, vendor });

test('조사표를 읽는다', () => {
  const s = S.parse([page(LINES.slice(0, 2)), page(LINES.slice(2))]);
  assert.equal(s.date, '2026-01-31');
  assert.deepEqual(s.rows.map((r) => [r.page, r.no, r.unit, r.auto]), [[0, 1, 'KG', false], [0, 2, 'KG', false], [1, 3, 'EA', false], [1, 4, 'EA', true]]);
});
test('이상한 양식은 읽지 않는다', () => {
  const bad = (p) => assert.throws(() => S.parse(p), { name: 'SheetError' });
  bad([[{ s: '아무 글', x: 1, y: 1 }]]);
  bad([page([LINES[0], LINES[2]])]);                      // 줄이 빠짐
  bad([page([{ ...LINES[0], bar: '123' }])]);             // 바코드가 짧음
  bad([page([{ ...LINES[0], no: '' }])]);                 // 순번이 없음
  bad([page([LINES[0]]), page([LINES[1]], '2026-02-28')]); // 날짜가 섞임
});
test('바코드로 줄을 찾고 매장과 후방을 나눠 더한다', () => {
  const b = new Book();
  const a = S.place(rows, b, box(['111111']));
  assert.equal(b.product(a.pid).name, '가 등심');
  b.add(16800, '바코드', a.pid, 'k1', 0, 'back'); b.add(1336, '바코드', a.pid, 'k2', 0, 'shop'); b.add(18900, '바코드', a.pid, 'k3', 0, 'back');
  b.setCount(rows[2].id, 'shop', 12); b.setCount(rows[1].id, 'back', 0);
  const { cells, loose } = S.fill(rows, b);
  assert.deepEqual(rows.map((r) => [S.cellText(r, cells.get(r.id).shop), S.cellText(r, cells.get(r.id).back)]), [['1.336', '35.700'], ['', '0.000'], ['12', ''], ['', '']]);
  assert.equal(loose.length, 0);
});
test('연결 안 된 기록은 빠지지 않고 따로 나온다', () => {
  const b = new Book();
  b.add(5000, '바코드', S.place(rows, b, box(['999999'])).pid, 'k1'); b.add(6000, '직접 입력', null);
  let f = S.fill(rows, b);
  assert.equal(f.loose.reduce((a, g) => a + g.sum, 0), 11000);
  b.assign('p1', rows[0].id, rows[0].name);
  f = S.fill(rows, b);
  assert.equal(f.cells.get(rows[0].id).back, 5000);
  assert.equal(S.place(rows, b, box(['999999'])).pid, 'p1'); // 다음부터 자동
  assert.equal(b.assign(null, rows[0].id, rows[0].name, 'p1'), 'p1');
  assert.equal(S.fill(rows, b).cells.get(rows[0].id).back, 11000);
});
test('한 라벨에 두 상품이 걸리면 정하지 않고, 고르면 같은 업체만 기억한다', () => {
  const b = new Book(), both = box(['222222', '111111', '555555']);
  const r = S.place(rows, b, both);
  assert.equal(r.pid, null); assert.equal(r.hit.length, 2);
  const pid = S.choose(rows, b, both, r.hit, rows[0]);
  assert.equal(S.place(rows, b, both).pid, pid);
  assert.equal(S.place(rows, b, box(['222222'])).pid, pid);
  assert.equal(b.product(S.place(rows, b, box(['222222'], '다른업체')).pid).name, '나 등심');
  assert.equal(new Book(JSON.parse(JSON.stringify(b))).alias['v:222222'], '111111');
});
test('엑셀은 zip 모양이고 값이 들어 있다', () => {
  const b = new Book();
  b.add(16800, '바코드', S.place(rows, b, box(['111111'])).pid, 'k1'); b.add(700, '직접 입력', null, null, 0, 'shop'); b.setMemo('p1', '<찢어짐> & "주의"');
  const x = Buffer.from(S.toXlsx(rows, S.fill(rows, b))).toString('utf8');
  assert.equal(x.slice(0, 2), 'PK');
  for (const s of ['<v>16.800</v>', '&lt;찢어짐&gt; &amp; &quot;주의&quot;', '조사표에 없는 품목', '<v>0.700</v>']) assert.ok(x.includes(s), s);
});
test('재고 차이: 정수로 계산하고, 덜 센 상품은 따로 표시한다', () => {
  const S = require('../sheet.js'), row = (id, unit, stock, auto = false) => ({ id, unit, stock, auto });
  assert.deepEqual([['KG', '1,249.439'], ['KG', '-2.186'], ['KG', '5'], ['KG', '0.5'], ['KG', '-0.000'], ['EA', '-1'], ['EA', '1.5'], ['KG', '없음'], ['KG', '']].map(([u, s]) => S.stockOf(row('', u, s))),
    [1249439, -2186, 5000, 500, 0, -1, null, null, null]);
  const rows = [row('a', 'KG', '10.300'), row('b', 'KG', '-2.000'), row('c', 'EA', '34'), row('d', 'KG', '7.000'), row('e', 'EA', '3'), row('f', 'EA', '1', true), row('g', 'KG', 'x')];
  const cells = new Map(Object.entries({ a: [100, 10100], b: [0, 5000], c: [0, 30], d: [null, 1000], e: [null, null], f: [null, null], g: [0, 0] }).map(([k, [shop, back]]) => [k, { shop, back }]));
  const out = Object.fromEntries(S.diff(rows, cells).map((d) => [d.row.id, [d.state, d.real, d.diff]]));
  assert.deepEqual(out, { a: ['full', 10200, -100], b: ['full', 5000, 7000], c: ['full', 30, -4], d: ['half', 1000, -6000], e: ['none', null, null], g: ['bad', 0, null] });
  assert.equal(S.diff(rows, cells)[0].row.id, 'b');
});
test('화면 분류: 냉동은 한 탭에, 수입육은 원산지와 종류로 나눈다', () => {
  const row = (cat, sub, name) => ({ cat, sub, name });
  const list = [row('우육', '한우등심', '가 등심'), row('우육', '한우냉동세트', '나 세트'), row('수입육', '호주산일반목심', '호주산 곡물 다'), row('수입육', '호주산일반양지', '호주산 자유방목 라'), row('수입육', '호주산브랜드양지', '호주산 와규 마'),
    row('수입육', '미국산등심', '(레디)바'), row('수입육', '미국산냉동육', '미국산 사'), row('수입육', '양고기', '호주산 램 아'), row('수입육', '새 분류', '자'), row('양념가공육', '직)양념', '차')];
  assert.deepEqual(list.map((r) => Object.values(S.group(r)).join('/')), ['우육/', '냉동/', '수입육/호주산', '수입육/자유방목', '수입육/와규', '수입육/미국산', '냉동/', '수입육/양고기', '수입육/기타', '양념가공육/']);
  assert.deepEqual(S.tabs(list), ['우육', '수입육', '냉동', '양념가공육']);
  assert.deepEqual(S.subs(list, '수입육'), ['미국산', '호주산', '와규', '자유방목', '양고기', '기타']);
  assert.deepEqual(S.subs(list, '우육'), []);
});
test('상품 바코드와 박스 환산', () => {
  assert.equal(S.gtin('8800000000015'), S.gtin('18800000000012'));
  assert.deepEqual(['8800000000015', '8800000000014', '123', '18800000000011', ''].map((t) => !!S.gtin(t)), [true, false, false, false, false]);
  const list = [{ id: 'a', unit: 'EA', bar: '8800000000015', pack: '3' }, { id: 'b', unit: 'KG', bar: '4006381333931', pack: '1' }, { id: 'c', unit: 'EA', bar: '9', pack: '', auto: false }], b = new Book();
  assert.equal(S.goodsRow(list, b, '8800000000015').id, 'a');
  assert.equal(S.goodsRow(list, b, '4006381333931'), null); // kg 상품은 개수로 세지 않는다
  b.alias['ean:4006381333931'] = 'c'; assert.equal(S.goodsRow(list, b, '4006381333931').id, 'c');
  assert.deepEqual([S.countWords(list[0], 17), S.countWords(list[0], 15), S.countWords(list[0], 2), S.countWords(list[2], 5), S.packOf(list[2])], ['17개 (5박스 + 낱개 2개)', '15개 (5박스)', '2개', '5개', 1]);
});
test('매입바코드로 중량 상품 찾기는 한 줄에만 맞을 때만', () => {
  const row = (id, bar, unit = 'KG') => ({ id, bar, unit, auto: false }), list = [row('a', '1111110000000'), row('b', '2222220000000'), row('c', '2222220000001'), row('d', '3333330000000', 'EA')];
  const f = (c) => (S.kgRow(list, c) || {}).id;
  assert.deepEqual(['1111110000000', '1111119999999', '2222220000001', '2222225555555', '3333330000000', '9999990000000'].map(f), ['a', 'a', 'c', undefined, undefined, undefined]);
  assert.deepEqual([S.barText(list[0]), S.barText(list[3])], ['매입바코드 111111', '매입바코드 3333330000000']);
});
test('새 조사표로 바꿔도 적은 개수가 사라지지 않고, 박스를 지우면 옛 0이 남지 않는다', () => {
  const row = (id, code, unit) => ({ id, code, unit, name: '상품' + code, bar: id.split('-')[1], pack: '3', auto: false });
  const a = row('1-1111110000000', '1', 'EA'), a2 = row('1-1111120000000', '1', 'EA'), b1 = row('2-2222220000000', '2', 'EA'), k = row('3-3333330000000', '3', 'KG');
  const b = new Book(); b.count(a.id, 'back', 17); b.setCount(b1.id, 'shop', 4); b.setNote(b1.id, '확인'); b.alias['ean:9'] = a.id;
  assert.equal(S.carry(b, [a, b1, k], [a2, k]), 1);
  const c = new Book(JSON.parse(JSON.stringify(b))), f = S.fill([a2, k], c);
  assert.equal(f.cells.get(a2.id).back, 17); assert.deepEqual([c.alias['ean:9'], c.countRow], [a2.id, a2.id]);
  assert.deepEqual(f.lost, [{ id: b1.id, name: '상품2', shop: 4, back: null, memo: '확인' }]);
  assert.match(S.lostText(f.lost[0]), /^매장 4개$/);
  c.setCount(k.id, 'back', 0); c.setCount(k.id, 'shop', 0);
  const it = c.add(5000, 'x', S.productFor([a2, k], c, k), null, 1, 'back'); S.tidy([a2, k], c); c.remove(it);
  assert.deepEqual([S.fill([a2, k], c).cells.get(k.id).back, S.fill([a2, k], c).cells.get(k.id).shop], [null, 0]);
});
