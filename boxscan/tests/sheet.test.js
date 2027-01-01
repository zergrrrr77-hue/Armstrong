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
  b.alias['ean:4006381333931'] = 'c'; assert.equal(S.goodsRow(list, b, '4006381333931'), null); // 조사표의 매입바코드가 예전 선택보다 먼저
  b.alias['ean:5901234123457'] = 'c'; assert.equal(S.goodsRow(list, b, '5901234123457').id, 'c'); // 조사표에 없는 번호는 골라둔 것을 따른다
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

const RX = { no: 28, cat: 43, sub: 91, bar: 152, name: 213, way: 332, kind: 351, unit: 392, qty: 450, cost: 498, amount: 540 };
const rpage = (lines, total, cat = '가육', date = '2026-01-31') => {
  const items = [{ s: ' 결과표', x: 330, y: 789 }, { s: '실사일자', x: 30, y: 734 }, { s: ': ' + date, x: 90, y: 734 }, { s: '작업일자', x: 300, y: 734 }, { s: ': 2026-02-09', x: 350, y: 734 },
    { s: '대분류', x: 30, y: 711 }, { s: ' : 2140', x: 90, y: 711 }, { s: ' ' + cat, x: 130, y: 711 }, { s: '작업시간', x: 300, y: 711 },
    ...[['매입코드', 158], ['매입단위', 392], ['실사수량', 433], ['재고단가', 480], ['합계금액', 534]].map(([s, x]) => ({ s, x, y: 681 }))];
  lines.forEach((l, n) => { const v = { cat, sub: '등심', way: 'TC', kind: '제품', ...l }; for (const k in v) items.push({ s: String(v[k]), x: RX[k], y: 660 - n * 20 }); });
  if (total) items.push({ s: '합계', x: 307, y: 60 }, { s: total[0], x: 440, y: 60 }, { s: total[1], x: 531, y: 60 });
  return items;
};
const rl = (no, bar, name, unit, qty, cost, amount) => ({ no, bar, name, unit, qty, cost, amount });
const RL = [rl(1, '1111110000000', '가 등심', '킬로그램', '12.30', '1,000', '12,300'), rl(2, '2222220000000', '나 등심', '킬로그램', '0.00', '2,000', '0'), rl(3, '8800000000001', '다 세트', '개', '4.00', '500', '2,000')];
test('입력 결과표를 읽고, 합계가 안 맞으면 읽지 않는다', () => {
  const r = S.parseResult([rpage(RL.slice(0, 2)), rpage(RL.slice(2), ['16.30', '14,300'])]);
  assert.equal(r.date, '2026-01-31');
  assert.deepEqual(r.list.map((x) => [x.bar, x.unit, x.qty, x.cost, x.cat]), [['1111110000000', 'KG', 12300, 1000, '가육'], ['2222220000000', 'KG', 0, 2000, '가육'], ['8800000000001', 'EA', 4, 500, '가육']]);
  const bad = (p, m) => assert.throws(() => S.parseResult(p), m);
  bad([rpage(RL, ['16.31', '14,300'])], /합계/);
  bad([rpage(RL, ['16.30', '14,301'])], /합계/);
  bad([rpage(RL)], /합계/);                                        // 마지막 쪽이 없음
  bad([rpage([RL[0], RL[2]], ['16.30', '14,300'])], /빠진 줄/);
  bad([rpage([{ ...RL[0], qty: '12.3O' }], ['12.30', '12,300'])], /읽지 못했어요/);
  bad([page(LINES)], /결과표 양식/);
});
test('앱 기록과 결과표를 비교한다', () => {
  const b = new Book(), id = (n) => rows[n].id, st = (cells, q) => {
    const list = rows.slice(0, 3).map((r, n) => ({ bar: r.bar, unit: r.unit, name: r.name, qty: q[n], cost: 1 }));
    const got = S.compare(rows, cells, list); return rows.slice(0, 3).map((r) => got.find((d) => d.row === r).state);
  };
  const cells = () => S.fill(rows, b).cells;
  assert.deepEqual(st(cells(), [5000, 0, 3]), ['miss', '', 'miss']);
  b.setCount(id(0), 'shop', 0); b.setCount(id(2), 'back', 3);
  b.add(12370, 'x', S.productFor(rows, b, rows[1]), null, 1, 'back');
  assert.deepEqual(st(cells(), [0, 12370, 3]), ['ok', 'ok', 'ok']);
  assert.deepEqual(st(cells(), [100, 12300, 4]), ['wrong', 'near', 'wrong']);
  assert.deepEqual(st(cells(), [50, 12270, 0]), ['wrong', 'wrong', 'wrong']); // 0과의 차이는 작아도 알린다
  const stock = rows.map((r, n) => (n ? r : { ...r, stock: '7.5' })), blank = S.fill(stock, new Book()).cells;
  assert.equal(S.compare(stock, blank, [{ bar: stock[0].bar, unit: 'KG', name: '', qty: 0, cost: 1 }]).find((d) => d.row === stock[0]).state, 'zero');
  const more = S.compare(rows, cells(), [{ bar: '9999990000000', unit: 'KG', name: '없는 상품', qty: 10, cost: 1 }]);
  assert.match(more.find((d) => !d.row).why, /조사표에 없는/);
  assert.match(more.find((d) => d.row === rows[2]).why, /결과표에 없는/);
});

test('조사표가 바뀌어 매입바코드와 예전 선택이 어긋나면 묻는다', () => {
  const old = rows.slice(1), b = new Book(); // 첫 조사표에는 111111 상품이 없다
  const first = S.place(old, b, box(['111111']));
  b.product(first.pid).name = '나 등심'; b.product(first.pid).row = rows[1].id;
  const p = S.place(rows, b, box(['111111']));
  assert.equal(p.pid, null); assert.ok(p.clash); assert.deepEqual(p.hit, [rows[0], rows[1]]);
  const b2 = new Book(JSON.parse(JSON.stringify(b)));
  S.settle(rows, b, rows[0], rows[0]);
  assert.equal(S.rowOf(rows, b.product(S.place(rows, b, box(['111111'])).pid)), rows[0]);
  assert.equal(S.rowOf(rows, b.product(S.place(rows, b, box(['222222'])).pid)), rows[1]);
  S.settle(rows, b2, rows[0], rows[1]); // 예전 상품이 맞다고 하면 다시 묻지 않는다
  assert.equal(S.rowOf(rows, b2.product(S.place(rows, b2, box(['111111'])).pid)), rows[1]);
});
test('낱개 상품은 조사표의 매입바코드가 예전 선택보다 먼저다', () => {
  const b = new Book(), ea = rows.find(S.countable), two = { ...ea, id: 'z', code: 'z', bar: '8800000000019' };
  b.alias['ean:8800000000019'] = ea.id;
  assert.equal(S.goodsRow([ea], b, '8800000000019'), ea);
  assert.equal(S.goodsRow([ea, two], b, '8800000000019'), two);
});

test('TR과 PC 바코드가 함께 있으면 TR 상품에 넣는다', () => {
  const pc = { ...rows[0], id: 'pc', code: 'pc', bar: '3333330000000', name: '(원)가 등심' }, list = [pc, ...rows], row = (b, codes) => { const r = S.place(list, b, box(codes)); return r.pid && S.rowOf(list, b.product(r.pid)); };
  const b = new Book();
  assert.equal(row(b, ['333333']), pc); // PC만 읽히면 (원) 상품
  assert.equal(row(b, ['555555', '333333']), pc);
  assert.equal(row(b, ['333333', '555555', '111111']), rows[0]); // TR이 뒤이어 읽히면 TR 상품
  assert.equal(row(b, ['333333']), pc); // 서로 섞이지 않는다
  assert.equal(row(b, ['555555']), null); // TC처럼 조사표에 없는 번호만으로는 정하지 않는다
  assert.equal(S.place(list, b, box(['111111', '222222', '333333'])).hit.length, 3); // TR이 아닌 이유로 둘이면 묻는다
});

test('마감 점검은 다시 볼 것만 고르고, 숫자가 바뀌면 다시 확인하게 한다', () => {
  const two = [{ ...rows[0], stock: '100' }, { ...rows[1], stock: '20' }, { ...rows[2], stock: '5' }, rows[3]], b = new Book();
  const pa = S.productFor(two, b, two[0]), pb = S.productFor(two, b, two[1]), key = (n) => String(n).padStart(24, '0'), v = () => S.review(two, b);
  assert.deepEqual(v().left, { loose: 0, blank: 3, gap: 0, look: 0, box: 0 }); // 자동적용 줄은 빼고 센다
  b.add(20000, '바코드', pa, key(1), 0, 'back'); b.add(20000, '바코드', pa, key(2), 0, 'back'); b.setCount(two[0].id, 'shop', 0);
  b.setCount(two[1].id, 'shop', 0); b.setCount(two[1].id, 'back', 0); b.setCount(two[2].id, 'shop', 0); b.setCount(two[2].id, 'back', 4);
  let r = v();
  assert.equal(r.left.blank, 0);
  assert.deepEqual(r.gap.map((d) => [d.row.id, d.diff, d.zero, d.boxes]), [[two[0].id, -60000, false, 3], [two[1].id, -20000, true, 0]]); // 낱개 1개 차이는 안 나온다
  b.checks[r.gap[0].key] = r.gap[0].sig;
  assert.equal(v().left.gap, 1);
  b.add(20000, '바코드', pa, key(3), 0, 'back');
  assert.equal(v().left.gap, 2); // 확인한 뒤에 한 박스가 늘었다
  // 손으로 적은 것, 같은 바코드 두 번, 칸이 바뀐 것
  assert.equal(v().left.look, 0);
  b.add(5000, '직접 입력', pb, null, 0, 'back'); b.add(20000, '바코드', pa, key(3), 0, 'back'); b.add(1500, '바코드', pb, '2'.repeat(18), 0, 'back'); b.add(1500, '바코드', pb, '3'.repeat(18), 0, 'shop');
  r = v();
  assert.deepEqual(r.look.map((x) => [x.row.id, x.loc, x.hand.length, x.twice.length, x.odd.length]), [[two[0].id, 'back', 0, 2, 0], [two[1].id, 'back', 1, 0, 1]]);
  b.checks[r.look[1].key] = r.look[1].sig;
  assert.equal(v().left.look, 1);
  // 눈으로 센 박스 수. 안 적은 상품은 틀린 것으로 세지 않는다
  assert.equal(v().left.box, 0);
  b.eyes[two[0].id] = 5; assert.equal(v().left.box, 1);
  b.eyes[two[0].id] = 4; assert.equal(v().left.box, 0);
  b.add(3000, '직접 입력', null, null, 0, 'back'); assert.equal(v().left.loose, 1);
  const again = new Book(JSON.parse(JSON.stringify(b)));
  assert.deepEqual([again.checks, again.eyes], [b.checks, b.eyes]);
  const minus = [{ ...rows[0], stock: '-74' }], z = new Book(); z.setCount(rows[0].id, 'shop', 0); z.setCount(rows[0].id, 'back', 0);
  assert.equal(S.review(minus, z).left.gap, 0); // 전산이 마이너스인 상품을 0으로 적은 것은 맞다
  const before = JSON.stringify(b); v(); assert.equal(JSON.stringify(b), before); // 보기만 해서는 기록이 안 바뀐다
  b.clear(); assert.deepEqual([b.checks, b.eyes], [{}, {}]);
});
test('새 조사표에서 줄이 바뀌어도 눈으로 센 수가 따라간다', () => {
  const b = new Book(), moved = [{ ...rows[0], id: 'new' }];
  b.eyes[rows[0].id] = 7;
  S.carry(b, [rows[0]], moved);
  assert.deepEqual(b.eyes, { new: 7 });
});
