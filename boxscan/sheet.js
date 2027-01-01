// 재고조사표(회사 PDF)를 읽고, 값을 채우고, PDF와 엑셀 파일로 만드는 파일.
// 회사 자료는 이 폰 안에서만 처리하고 어디에도 올리지 않는다.
(function (root) {
  'use strict';
  const LOCS = { shop: '매장', back: '후방' };
  // 양식의 칸 경계(가로 위치, pt). 양식이 바뀌면 아래 검사에 걸려 읽지 않는다.
  const COLS = { no: [0, 29], cat: [29, 100], sub: [100, 172], code: [172, 225], bar: [225, 300], name: [300, 555], unit: [555, 587], pack: [587, 638], price: [638, 690], stock: [690, 740], shop: [740, 784], back: [784, 842] };
  const HEAD = { cat: '대분류명', code: '상품코드', bar: '매입바코드', unit: '기본단위', stock: '실시간재고', shop: '매장', back: '후방' };
  const inside = (i, k) => i.x >= COLS[k][0] && i.x < COLS[k][1];
  const fail = (m) => { throw Object.assign(new Error(m), { name: 'SheetError' }); };

  // pages: 쪽마다 [{ s: 글자, x, y }]. 조금이라도 이상하면 오류를 낸다.
  function parse(pages) {
    const rows = [], last = {};
    let date = '';
    pages.forEach((items, page) => {
      items = items.filter((i) => i.s.trim());
      for (const k in HEAD) if (!items.some((i) => i.s.trim() === HEAD[k] && inside(i, k))) fail('재고조사표 양식이 아니에요');
      const headY = items.find((i) => i.s.trim() === HEAD.code).y;
      const top = items.filter((i) => i.y > headY && i.x < 200).map((i) => i.s).join(' ');
      const d = (top.match(/\d{4}-\d{2}-\d{2}/) || [''])[0];
      if (page && d !== date) fail('쪽마다 실사일자가 달라요');
      date = d;
      const body = items.filter((i) => i.y < headY - 5);
      const nos = body.filter((i) => inside(i, 'no') && /^\d+$/.test(i.s.trim()));
      for (const n of nos) {
        const line = body.filter((i) => Math.abs(i.y - n.y) < 6).sort((a, b) => a.x - b.x);
        const r = { page, y: n.y };
        for (const k in COLS) r[k] = line.filter((i) => inside(i, k)).map((i) => i.s).join('').replace(/\s+/g, ' ').trim();
        r.no = Number(r.no);
        if (!/^\d{7}$/.test(r.code) || !/^\d{13}$/.test(r.bar) || !/^(KG|EA)$/.test(r.unit) || !r.name) fail(`${page + 1}쪽 ${n.s}번 줄을 읽지 못했어요`);
        if (r.no !== (last[r.cat] || 0) + 1) fail(`${r.cat} ${r.no}번 앞에 빠진 줄이 있어요`);
        last[r.cat] = r.no;
        r.id = r.code + '-' + r.bar;
        r.auto = r.shop === '자동적용' || r.back === '자동적용';
        rows.push(r);
      }
      // 순번 없이 남은 줄이 있으면 놓친 것이므로 멈춘다.
      if (body.filter((i) => inside(i, 'bar') && /^\d{13}$/.test(i.s.trim())).length !== nos.length) fail(`${page + 1}쪽의 줄 수가 맞지 않아요`);
    });
    if (!rows.length) fail('상품이 없는 조사표예요');
    if (new Set(rows.map((r) => r.id)).size !== rows.length) fail('같은 상품이 두 번 들어 있어요');
    return { date, rows };
  }

  /* ---------- 회사 프로그램의 '신선재고조사 입력 결과표' ---------- */
  const RCOLS = { no: [0, 39], cat: [39, 85], sub: [85, 138], bar: [138, 209], name: [209, 325], way: [325, 348], kind: [348, 388], unit: [388, 428], qty: [428, 470], cost: [470, 521], amount: [521, 595] };
  const RHEAD = { bar: '매입코드', unit: '매입단위', qty: '실사수량', cost: '재고단가', amount: '합계금액' };
  const isResult = (pages) => !!pages.length && pages[0].some((i) => i.s.includes('결과표')) && pages[0].some((i) => i.s.trim() === RHEAD.qty);
  // 숫자를 1000배 정수로 바꾼다(kg은 g이 된다). 음수는 앞이나 뒤에 -가 붙는다.
  function milli(s) {
    const m = String(s).replace(/[,\s]/g, '').match(/^(-?)(\d+)(?:\.(\d{1,3}))?(-?)$/);
    if (!m) return null;
    const n = Number(m[2]) * 1000 + Number((m[3] || '').padEnd(3, '0'));
    return (m[1] || m[4]) && n ? -n : n;
  }
  // 읽은 줄을 모두 더해 결과표에 찍힌 분류별 합계와 똑같을 때만 돌려준다.
  function parseResult(pages) {
    const list = [], sums = {}, totals = {};
    let date = '';
    pages.forEach((items, page) => {
      items = items.filter((i) => i.s.trim());
      const at = `${page + 1}쪽`, head = items.find((i) => i.s.trim() === RHEAD.bar);
      const cell = (line, k) => line.filter((i) => i.x >= RCOLS[k][0] && i.x < RCOLS[k][1]).sort((a, b) => a.x - b.x).map((i) => i.s).join('').replace(/\s+/g, ' ').trim();
      if (!isResult([items]) || !head) fail('입력 결과표 양식이 아니에요');
      const heads = items.filter((i) => Math.abs(i.y - head.y) < 6);
      for (const k in RHEAD) if (cell(heads, k) !== RHEAD[k]) fail('입력 결과표의 칸 위치가 달라졌어요');
      const d = (items.filter((i) => i.y > head.y).sort((a, b) => b.y - a.y || a.x - b.x).map((i) => i.s).join(' ').match(/실사일자\s*:\s*(\d{4}-\d{2}-\d{2})/) || [])[1] || '';
      if (!d || (page && d !== date)) fail('쪽마다 실사일자가 달라요');
      date = d;
      const team = items.filter((i) => i.y > head.y && i.s.trim() === '대분류')[0], cat = team ? items.filter((i) => Math.abs(i.y - team.y) < 3 && i.x > team.x && i.x < 300).sort((a, b) => a.x - b.x).map((i) => i.s).join('').replace(/^[\s:]*\d+[\s-]*/, '').trim() : '';
      if (!cat) fail(`${at}의 대분류를 읽지 못했어요`);
      const s = sums[cat] = sums[cat] || { n: 0, qty: 0, amount: 0 };
      const body = items.filter((i) => i.y < head.y - 5), nos = body.filter((i) => i.x < RCOLS.no[1] && /^\d+$/.test(i.s.trim())).sort((a, b) => b.y - a.y);
      for (const n of nos) {
        const line = body.filter((i) => Math.abs(i.y - n.y) < 6), r = { cat };
        for (const k of ['bar', 'name', 'unit']) r[k] = cell(line, k);
        r.unit = { 킬로그램: 'KG', 개: 'EA' }[r.unit];
        const q = milli(cell(line, 'qty')), amount = milli(cell(line, 'amount'));
        r.cost = milli(cell(line, 'cost'));
        if (!/^\d{13}$/.test(r.bar) || !r.name || !r.unit || q === null || amount === null || r.cost === null || (r.unit === 'EA' && q % 1000)) fail(`${at} ${n.s}번 줄을 읽지 못했어요`);
        if (Number(n.s) !== ++s.n) fail(`${cat} ${n.s}번 앞에 빠진 줄이 있어요`);
        r.qty = r.unit === 'EA' ? q / 1000 : q; r.cost /= 1000;
        s.qty += q; s.amount += amount;
        list.push(r);
      }
      const end = body.find((i) => i.s.replace(/\s/g, '') === '합계');
      if (end) {
        const line = body.filter((i) => Math.abs(i.y - end.y) < 6 && i.x > RCOLS.name[1]).sort((a, b) => a.x - b.x).map((i) => milli(i.s)).filter((v) => v !== null);
        totals[cat] = { qty: line[0], amount: line[line.length - 1] };
      }
    });
    for (const c in sums) if (!totals[c] || totals[c].qty !== sums[c].qty || totals[c].amount !== sums[c].amount) fail(`${c}의 합계가 읽은 줄과 맞지 않아요. 쪽이 빠졌는지 확인해 주세요`);
    if (!list.length) fail('상품이 없는 결과표예요');
    if (new Set(list.map((r) => r.bar)).size !== list.length) fail('같은 매입코드가 두 번 들어 있어요');
    return { date, list };
  }
  // 앱에 적은 값(매장 + 후방)과 결과표의 실사수량을 비교한다. 금액 차이가 큰 순서.
  // wrong 다름, miss 앱에 기록 없음, zero 0으로 입력했는데 전산에는 있음, near 0.1kg보다 작은 차이, ok 같음
  function compare(rows, cells, list) {
    const left = new Map(list.map((x) => [x.bar, x])), out = [], twice = new Set(rows.map((r) => r.bar).filter((b, i, a) => a.indexOf(b) !== i));
    for (const row of rows) {
      const { shop, back } = cells.get(row.id), app = shop === null && back === null ? null : (shop || 0) + (back || 0), x = left.get(row.bar), stock = stockOf(row);
      const d = { row, name: row.name, unit: row.unit, shop, back, app, stock, result: x ? x.qty : null, cost: x ? x.cost : 0, why: '' };
      if (!x) { d.state = app ? 'wrong' : ''; d.why = '결과표에 없는 상품이에요'; }
      else if (x.unit !== row.unit || twice.has(row.bar)) { d.state = 'wrong'; d.why = x.unit !== row.unit ? '조사표와 결과표의 단위가 달라요' : '조사표에 같은 매입바코드가 두 줄 있어요'; }
      else if (app === null) d.state = x.qty ? 'miss' : stock > 0 ? 'zero' : '';
      else if (app === x.qty) d.state = 'ok';
      else d.state = row.unit === 'KG' && x.qty && app && Math.abs(app - x.qty) < 100 ? 'near' : 'wrong';
      out.push(d);
    }
    const known = new Set(rows.map((r) => r.bar));
    for (const x of list) if (!known.has(x.bar) && x.qty) out.push({ row: null, name: x.name, unit: x.unit, shop: null, back: null, app: null, stock: null, result: x.qty, cost: x.cost, state: 'wrong', why: '조사표에 없는 상품이에요' });
    const size = (d) => Math.abs((d.state === 'zero' ? d.stock : (d.result || 0) - (d.app || 0))) / (d.unit === 'KG' ? 1000 : 1) * (d.cost || 1);
    return out.sort((a, b) => size(b) - size(a));
  }

  // 화면에서 보는 분류. PDF와 엑셀의 순서와 분류명은 회사 양식 그대로 둔다.
  const SUBS = ['미국산', '호주산', '와규', '자유방목', '양고기', '기타'];
  function group(r) {
    const s = r.sub + ' ' + r.name;
    if (s.includes('냉동')) return { tab: '냉동', sub: '' };
    if (r.cat !== '수입육') return { tab: r.cat, sub: '' };
    const sub = s.includes('양고기') ? '양고기' : ['와규', '자유방목', '미국산'].find((k) => s.includes(k)) || (s.includes('호주') ? '호주산' : '기타');
    return { tab: r.cat, sub };
  }
  // 분류 버튼 목록. 냉동은 양념육 앞에 둔다. 상품이 어느 탭에도 안 보이는 일이 없게 실제 상품에서 만든다.
  function tabs(rows) {
    const list = [...new Set(rows.map((r) => group(r).tab))].filter((t) => t !== '냉동'), at = list.findIndex((t) => t.startsWith('양념'));
    if (rows.some((r) => group(r).tab === '냉동')) list.splice(at < 0 ? list.length : at, 0, '냉동');
    return list;
  }
  const subs = (rows, tab) => SUBS.filter((s) => rows.some((r) => group(r).tab === tab && group(r).sub === s));

  const usable = (r) => r.unit === 'KG' && !r.auto;
  const prefix = (r) => r.bar.slice(0, 6);
  // 라벨의 PC 바코드에 해당하는 상품. 조사표 이름이 '(원)'으로 시작한다.
  const pcOnly = (r) => /^\(원\)/.test(r.name);
  // 읽은 박스가 어느 품목인지 정한다. 한 라벨에 조사표 상품이 둘 이상 걸리면 정하지 않고 hit로 돌려줘 물어보게 한다.
  function place(rows, book, box, list = null) {
    const there = (c) => c && rows.some((r) => usable(r) && prefix(r) === c); // 이번 조사표에 있는 상품일 때만 예전 선택을 따른다
    let codes = [...new Set(box.codes.map((c) => { const a = book.alias[box.vendor + ':' + c]; return there(a) || !there(c) ? a || c : c; }))];
    let hit = rows.filter((r) => usable(r) && codes.includes(prefix(r)));
    const tr = hit.filter((r) => !pcOnly(r));
    if (hit.length > 1 && tr.length === 1) hit = tr; // 한 라벨에 TR과 PC 바코드가 다 있으면 TR 상품이다
    if (hit.length > 1) return { pid: null, hit };
    const other = hit.length ? clash(rows, book, hit[0], codes) : null;
    if (other) return { pid: null, hit: [hit[0], other], clash: true };
    // 조사표에도 없고 직접 골라둔 적도 없는 번호는 상품 목록에서 찾는다. 바코드 이름까지 같을 때만 묻지 않고 넣는다.
    if (!hit.length && !book.products.some((p) => p.codes.some((c) => codes.includes(c)) && rowOf(rows, p))) {
      const k = known(rows, list, codes);
      if (k && k.sure) return { pid: productFor(rows, book, k.rows[0]), hit };
    }
    // 조사표에서 찾았으면 그 번호만 기억한다. TC처럼 함께 적힌 번호까지 묶으면 TR과 PC 상품이 섞일 수 있다.
    if (hit.length) codes = [prefix(hit[0])];
    const p = book.link(codes);
    if (hit.length && !p.name) p.name = hit[0].name;
    return { pid: p.id, hit };
  }
  // 회사 상품 목록에서 번호를 찾는다. rows: 조사표에 있는 후보, sure: 한 상품이고 이름도 같음, name: 목록에 적힌 이름
  const bare = (s) => s.replace(/\((RP|원|G)\)|리테일팩|\s/g, '');
  function known(rows, list, codes) {
    const found = list ? codes.filter((c) => Object.hasOwn(list.map, c)).map((c) => list.map[c]) : [];
    if (!found.length) return null;
    let hit = rows.filter((r) => usable(r) && found.some((f) => f[0] === r.code));
    const tr = hit.filter((r) => !pcOnly(r));
    if (hit.length > 1 && tr.length === 1) hit = tr;
    const mine = found.find((f) => hit.length && f[0] === hit[0].code) || found[0];
    return { rows: hit, sure: hit.length === 1 && found.some((f) => f[0] === hit[0].code && bare(f[1]) === bare(f[2])), name: mine[1], label: mine[2] };
  }
  // 매입바코드가 가리키는 상품(row)과 예전에 직접 골라둔 상품이 다르면 그 예전 상품. 조사표가 바뀌면 생길 수 있다.
  function clash(rows, book, row, codes) {
    const code = prefix(row), same = book.products.filter((p) => p.codes.includes(code));
    for (const p of same.length ? same : book.products.filter((x) => x.codes.some((c) => codes.includes(c)))) {
      const old = rows.find((r) => r.id === p.row);
      if (old && old !== row && book.alias['keep:' + code] !== old.id) return old;
    }
    return null;
  }
  // 위에서 물어본 답. 그 매입바코드는 다음부터 고른 상품에만 넣는다.
  function settle(rows, book, row, to) {
    const code = prefix(row), id = productFor(rows, book, to);
    for (const p of book.products) p.codes = p.codes.filter((c) => c !== code);
    book.product(id).codes.push(code);
    keep(rows, book, book.product(id), to);
    return id;
  }
  // 바코드와 다른 상품을 사람이 직접 고른 것을 기억해 같은 것을 다시 묻지 않는다.
  function keep(rows, book, p, to) {
    for (const r of rows) if (usable(r) && p.codes.includes(prefix(r))) { if (r === to) delete book.alias['keep:' + prefix(r)]; else book.alias['keep:' + prefix(r)] = to.id; }
  }
  // 둘 중 하나를 고르면 같은 업체의 같은 라벨은 다음부터 묻지 않는다.
  function choose(rows, book, box, hit, row) {
    for (const r of hit) if (r !== row) book.alias[box.vendor + ':' + prefix(r)] = prefix(row);
    return productFor(rows, book, row);
  }
  // 조사표 줄에 해당하는 품목. 없으면 만든다.
  function productFor(rows, book, row) {
    const p = book.products.find((x) => rowOf(rows, x) === row) || book.create(row.name, [prefix(row)]);
    p.row = row.id;
    return p.id;
  }

  // 상품 바코드 13자리(또는 상자용 14자리)를 13자리로 맞춘다. 검사 숫자가 틀리면 null.
  const check = (s) => String((10 - [...s].reverse().reduce((a, c, i) => a + c * (i % 2 ? 1 : 3), 0) % 10) % 10);
  function gtin(text) {
    if (!/^\d{13,14}$/.test(text) || check(text.slice(0, -1)) !== text.slice(-1)) return null;
    if (text.length === 13) return text;
    const body = text.slice(1, 13); // 14자리는 맨 앞에 포장 번호가 하나 더 붙는다
    return body + check(body);
  }
  const countable = (r) => r.unit === 'EA' && !r.auto;
  // 상품 바코드가 가리키는 낱개 상품 줄. 조사표의 매입바코드가 먼저고, 조사표에 없는 번호일 때만 예전에 골라둔 것을 따른다.
  const goodsRow = (rows, book, code) => rows.find((r) => countable(r) && r.bar === code) || (kgRow(rows, code) ? null : rows.find((r) => countable(r) && r.id === book.alias['ean:' + code])) || null;
  // 상품 바코드로 중량(kg) 상품 찾기. 매입바코드 전체 또는 앞 6자리가 한 줄에만 맞을 때만.
  function kgRow(rows, code) {
    const kg = rows.filter(usable), same = kg.filter((r) => r.bar === code), hit = same.length ? same : kg.filter((r) => prefix(r) === code.slice(0, 6));
    return hit.length === 1 ? hit[0] : null;
  }
  // 화면에 보여줄 매입바코드. 중량 상품은 앞 6자리가 상품을 뜻하고, 낱개 상품은 13자리가 다 필요하다.
  const barText = (r) => `매입바코드 ${r.unit === 'KG' ? prefix(r) : r.bar}`;
  // 한 박스에 든 개수. 1이거나 알 수 없으면 1
  const packOf = (r) => (/^[1-9]\d{0,2}$/.test(r.pack) ? Number(r.pack) : 1);
  // 개수를 읽기 쉽게: 17 -> 17개 (5박스 + 낱개 2개)
  function countWords(r, n) {
    const p = packOf(r), box = Math.floor(n / p), one = n % p;
    return p === 1 || !box ? `${n}개` : `${n}개 (${box}박스${one ? ` + 낱개 ${one}개` : ''})`;
  }

  // 품목이 조사표의 어느 줄인지. 직접 고른 줄이 먼저고, 바코드로는 딱 한 줄만 맞을 때만 인정한다.
  function rowOf(rows, p) {
    if (!p) return null;
    const picked = rows.find((r) => r.id === p.row);
    if (picked) return picked;
    const hit = rows.filter((r) => usable(r) && p.codes.includes(prefix(r)));
    return hit.length === 1 ? hit[0] : null;
  }

  // 적어둔 개수나 메모가 있는데 지금 조사표에는 없는 상품. 조용히 사라지지 않게 따로 보여준다.
  function lostOf(rows, book) {
    const have = new Set(rows.map((r) => r.id)), num = (v) => (Number.isInteger(v) ? v : null);
    return [...new Set([...Object.keys(book.counts), ...Object.keys(book.notes)])].filter((id) => !have.has(id))
      .map((id) => ({ id, name: book.names[id] || `상품코드 ${id.split('-')[0]}`, shop: num((book.counts[id] || {}).shop), back: num((book.counts[id] || {}).back), memo: book.notes[id] || '' }));
  }
  const lostText = (x) => Object.keys(LOCS).filter((l) => x[l] !== null).map((l) => `${LOCS[l]} ${x[l]}개`).join(' · ') || '메모만 있음';
  // 새 조사표로 바꿀 때: 상품코드와 단위가 같은 줄이 하나면 적은 것을 옮기고, 없으면 이름을 남겨둔다.
  function carry(book, before, after) {
    const have = new Set(after.map((r) => r.id));
    for (const r of before) {
      if (have.has(r.id)) continue;
      const same = after.filter((x) => x.code === r.code && x.unit === r.unit && !x.auto), to = same.length === 1 ? same[0].id : null;
      if (!to) { if (book.counts[r.id] || book.notes[r.id]) book.names[r.id] = r.name; continue; }
      for (const k of ['counts', 'notes']) if (book[k][r.id] !== undefined && book[k][to] === undefined) { book[k][to] = book[k][r.id]; delete book[k][r.id]; }
      if (book.eyes[r.id] !== undefined && book.eyes[to] === undefined) { book.eyes[to] = book.eyes[r.id]; delete book.eyes[r.id]; }
      for (const p of book.products) if (p.row === r.id) p.row = to;
      for (const k in book.alias) if (book.alias[k] === r.id) book.alias[k] = to;
      if (book.countRow === r.id) book.countRow = to;
      if (book.countUndo && book.countUndo.row === r.id) book.countUndo.row = to;
    }
    return lostOf(after, book).length;
  }
  // 박스를 넣은 칸에 남아 있는 '없음(0)' 표시를 지운다. 나중에 그 박스를 지웠을 때 센 것처럼 0이 남지 않게 한다.
  function tidy(rows, book) {
    const zero = rows.filter((r) => usable(r) && book.counts[r.id]);
    if (!zero.length) return;
    const ids = new Set(zero.map((r) => r.id)), home = new Map(book.products.map((p) => [p.id, (rowOf(rows, p) || {}).id]));
    for (const i of book.items) { const id = home.get(i.pid); if (ids.has(id) && book.counts[id]) book.setCount(id, i.loc, null); }
  }

  // 조사표에 들어갈 값. KG는 중량 합계(g 정수), EA는 개수. 안 센 칸은 null.
  // 연결 안 된 박스는 loose로 따로 돌려줘서 조용히 빠지지 않게 한다.
  function fill(rows, book) {
    const cells = new Map(rows.map((r) => [r.id, { shop: null, back: null, boxes: { shop: 0, back: 0 }, memo: [], pids: [] }]));
    for (const r of rows) {
      const c = book.counts[r.id] || {};
      for (const loc in LOCS) if (!r.auto && Number.isInteger(c[loc])) cells.get(r.id)[loc] = c[loc];
      if (book.notes[r.id]) cells.get(r.id).memo.push(book.notes[r.id]);
    }
    const loose = [], home = new Map();
    for (const pid of [...book.products.map((p) => p.id), null]) {
      const row = rowOf(rows, book.product(pid)), g = book.group(pid);
      if (!row) { if (g.count) loose.push(g); continue; }
      home.set(pid, row.id);
      const c = cells.get(row.id);
      c.pids.push(pid);
      if (g.memo) c.memo.push(g.memo);
    }
    for (const i of book.items) {
      if (!home.has(i.pid)) continue;
      const c = cells.get(home.get(i.pid));
      if (!c.boxes[i.loc]) c[i.loc] = 0; // "없음(0)" 표시보다 실제 박스가 먼저
      c.boxes[i.loc]++;
      c[i.loc] += i.w;
    }
    for (const c of cells.values()) c.memo = c.memo.join(' / ');
    return { cells, loose, lost: lostOf(rows, book) };
  }
  // g 정수를 소수 계산 없이 양식과 같은 '0.000' 글자로 바꾼다.
  const kg = (g) => `${Math.floor(g / 1000)}.${String(g % 1000).padStart(3, '0')}`;
  const cellText = (r, v) => (v === null ? '' : r.unit === 'KG' ? kg(v) : String(v));

  // 전산재고 글자를 정수(KG는 g, EA는 개)로 바꾼다. 읽을 수 없으면 null.
  function stockOf(r) {
    const m = String(r.stock).replace(/,/g, '').match(/^(-?)(\d+)(?:\.(\d{1,3}))?$/);
    if (!m || (r.unit === 'EA' && Number(m[3] || 0))) return null;
    const n = r.unit === 'KG' ? Number(m[2]) * 1000 + Number((m[3] || '').padEnd(3, '0')) : Number(m[2]);
    return m[1] && n ? -n : n;
  }
  // 재고 차이 = 실물(매장 + 후방) - 전산. 차이가 큰 순서.
  // state: full 두 칸 다 셈, half 한 칸만 셈(차이를 믿으면 안 됨), none 안 셈, bad 전산 숫자를 못 읽음
  function diff(rows, cells) {
    return rows.filter((r) => !r.auto).map((row) => {
      const { shop, back } = cells.get(row.id), stock = stockOf(row), blank = (shop === null) + (back === null);
      const real = blank === 2 ? null : (shop || 0) + (back || 0);
      const state = stock === null ? 'bad' : ['full', 'half', 'none'][blank];
      return { row, shop, back, stock, real, state, diff: real === null || stock === null ? null : real - stock };
    }).sort((a, b) => Math.abs(b.diff || 0) - Math.abs(a.diff || 0));
  }

  /* ---------- 마감 점검: 파일을 만들기 전에 사람이 다시 볼 것을 고른다. 기록은 바꾸지 않는다 ---------- */
  // 전산과 이만큼 다르면 다시 보게 한다 (KG는 g, EA는 개). ZERO는 0으로 적었는데 전산에 남아 있을 때의 기준.
  // 전산재고는 원래 실물과 많이 달라서, 실제 조사표에서 넷 중 하나쯤만 걸리는 크기로 정했다.
  const BIG = { KG: 30000, EA: 6 }, ZERO = { KG: 10000, EA: 2 };
  // 확인한 뒤에 숫자가 바뀌면 sig도 바뀌어서 다시 확인하게 된다.
  const checked = (book, x) => book.checks[x.key] === x.sig;
  function review(rows, book) {
    const { cells, loose, lost } = fill(rows, book), blank = [], gap = [], look = [], box = [];
    for (const d of diff(rows, cells)) {
      const c = cells.get(d.row.id);
      if (d.shop === null || d.back === null) { blank.push({ ...d, size: Math.abs(d.stock || 0) / BIG[d.row.unit] }); continue; }
      if (d.stock === null) continue;
      const zero = d.real === 0 && d.stock >= ZERO[d.row.unit];
      if (!zero && Math.abs(d.real - Math.max(0, d.stock)) < BIG[d.row.unit]) continue; // 전산이 마이너스인 것은 센 사람의 실수가 아니므로 0으로 보고 비교한다
      const one = d.row.unit === 'KG' ? (c.boxes.back ? c.back / c.boxes.back : 0) : packOf(d.row) > 1 ? packOf(d.row) : 0; // 한 박스의 크기
      gap.push({ ...d, zero, boxes: one ? Math.round(Math.abs(d.diff) / one) : 0, size: Math.abs(d.diff) / BIG[d.row.unit], key: 'gap:' + d.row.id, sig: [d.shop, d.back, d.stock].join('/') });
    }
    const times = new Map(), at = new Map(), home = new Map(book.products.map((p) => [p.id, rowOf(rows, p)]));
    for (const i of book.items) {
      if (i.key) times.set(i.key, (times.get(i.key) || 0) + 1);
      const row = home.get(i.pid);
      if (row) { const k = i.loc + ':' + row.id; if (!at.has(k)) at.set(k, { row, loc: i.loc, items: [] }); at.get(k).items.push(i); }
    }
    for (const [k, { row, loc, items }] of at) {
      const hand = items.filter((i) => i.by !== '바코드'), twice = items.filter((i) => i.key && times.get(i.key) > 1);
      const odd = items.filter((i) => i.key && (i.key.length === 18) !== (loc === 'shop')); // 18자리는 매장 팩 라벨
      if (hand.length || twice.length || odd.length) look.push({ row, loc, hand, twice, odd, key: 'look:' + k, sig: [hand, twice, odd].map((l) => l.map((i) => i.w).join(',')).join('/') });
    }
    for (const row of rows.filter(usable)) {
      const app = cells.get(row.id).boxes.back, eye = Number.isInteger(book.eyes[row.id]) ? book.eyes[row.id] : null;
      if (app || eye !== null) box.push({ row, app, eye, back: cells.get(row.id).back });
    }
    const big = (a, b) => b.size - a.size;
    blank.sort(big); gap.sort(big);
    const open = (l) => l.filter((x) => !checked(book, x)).length;
    const left = { loose: loose.length + lost.length, blank: blank.length, gap: open(gap), look: open(look), box: box.filter((b) => b.eye !== null && b.eye !== b.app).length };
    return { loose, lost, blank, gap, look, box, left, total: Object.values(left).reduce((a, n) => a + n, 0) };
  }

  /* ---------- 엑셀 (xlsx는 xml 파일 몇 개를 zip으로 묶은 것) ---------- */
  function crc32(b) {
    let c = ~0;
    for (const x of b) { c ^= x; for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (c & 1 ? 0xedb88320 : 0); }
    return ~c >>> 0;
  }
  function zip(files) {
    const enc = new TextEncoder(), parts = [], dir = [];
    let at = 0;
    const put = (list, sig, nums) => { // nums: [값, 바이트 수]
      const b = new Uint8Array(4 + nums.reduce((a, n) => a + n[1], 0)), v = new DataView(b.buffer);
      v.setUint32(0, sig, true);
      let o = 4;
      for (const [n, s] of nums) { if (s === 2) v.setUint16(o, n, true); else v.setUint32(o, n, true); o += s; }
      list.push(b);
      return b.length;
    };
    for (const [name, text] of files) {
      const n = enc.encode(name), d = enc.encode(text);
      const same = [[20, 2], [0x800, 2], [0, 2], [0, 2], [0x21, 2], [crc32(d), 4], [d.length, 4], [d.length, 4], [n.length, 2], [0, 2]];
      put(dir, 0x02014b50, [[20, 2], ...same, [0, 2], [0, 2], [0, 2], [0, 4], [at, 4]]);
      dir.push(n);
      at += put(parts, 0x04034b50, same) + n.length + d.length;
      parts.push(n, d);
    }
    const size = dir.reduce((a, b) => a + b.length, 0);
    put(dir, 0x06054b50, [[0, 2], [0, 2], [files.length, 2], [files.length, 2], [size, 4], [at, 4], [0, 2]]);
    const all = [...parts, ...dir], out = new Uint8Array(all.reduce((a, b) => a + b.length, 0));
    let o = 0;
    for (const b of all) { out.set(b, o); o += b.length; }
    return out;
  }
  const xml = (s) => String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function tab(rows, widths) {
    const col = (n) => String.fromCharCode(65 + n);
    const line = (r, y) => `<row r="${y + 1}">` + r.map(([v, s, num], x) => {
      const ref = `r="${col(x)}${y + 1}" s="${s}"`;
      if (v === '' || v === null) return `<c ${ref}/>`;
      return num ? `<c ${ref}><v>${v}</v></c>` : `<c ${ref} t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`;
    }).join('') + '</row>';
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' +
      widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join('') +
      `</cols><sheetData>${rows.map(line).join('')}</sheetData><autoFilter ref="A1:${col(widths.length - 1)}${rows.length}"/></worksheet>`;
  }
  // 칸 모양 번호: 0 글자, 1 제목, 2 정수, 3 중량(0.000), 4 채운 정수, 5 채운 중량
  function toXlsx(rows, { cells, loose, lost = [] }) {
    const head = (names) => names.map((n) => [n, 1]);
    const plain = (s) => s.replace(/,/g, '');
    const main = [head(['순번', '대분류명', '소분류명', '상품코드', '매입바코드', '상품/매입바코드명', '기본단위', '입수', '매가', '실시간재고', '매장', '후방', '메모'])];
    for (const r of rows) {
      const c = cells.get(r.id), isKg = r.unit === 'KG';
      const num = (s, style) => (/^-?\d+(\.\d+)?$/.test(plain(s)) ? [plain(s), style, true] : [s, 0]);
      const val = (loc) => (r.auto ? [r[loc], 0] : [cellText(r, c[loc]), isKg ? 5 : 4, true]);
      main.push([[r.no, 2, true], [r.cat, 0], [r.sub, 0], [r.code, 2, true], [r.bar, 2, true], [r.name, 0], [r.unit, 0], num(r.pack, 2), num(r.price, 2), num(r.stock, isKg ? 3 : 2), val('shop'), val('back'), [c.memo, 0]]);
    }
    const names = ['재고조사표'], sheets = [tab(main, [6, 11, 18, 10, 16, 40, 9, 6, 10, 12, 11, 11, 30])];
    if (loose.length || lost.length) {
      const extra = [head(['품목', '매장 kg', '매장 팩', '후방 kg', '후방 박스', '메모'])];
      for (const g of loose) {
        const sum = (loc) => { const i = g.items.filter((x) => x.loc === loc); return [[kg(i.reduce((a, x) => a + x.w, 0)), 3, true], [i.length, 2, true]]; };
        extra.push([[g.name, 0], ...sum('shop'), ...sum('back'), [g.memo, 0]]);
      }
      for (const x of lost) extra.push([[x.name, 0], ['', 0], ['', 0], ['', 0], ['', 0], [[lostText(x), x.memo].filter(Boolean).join(' / '), 0]]);
      names.push('조사표에 없는 품목');
      sheets.push(tab(extra, [40, 11, 11, 11, 11, 30]));
    }
    const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', P = 'http://schemas.openxmlformats.org/', O = P + 'officeDocument/2006/relationships';
    const edge = ['left', 'right', 'top', 'bottom'].map((e) => `<${e} style="thin"><color rgb="FF999999"/></${e}>`).join('');
    const xf = (fmt, font, fill) => `<xf numFmtId="${fmt}" fontId="${font}" fillId="${fill}" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/>`;
    return zip([
      ['[Content_Types].xml', `${X}<Types xmlns="${P}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('')}</Types>`],
      ['_rels/.rels', `${X}<Relationships xmlns="${P}package/2006/relationships"><Relationship Id="rId1" Type="${O}/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
      ['xl/workbook.xml', `${X}<workbook xmlns="${P}spreadsheetml/2006/main" xmlns:r="${O}"><sheets>${names.map((n, i) => `<sheet name="${n}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets></workbook>`],
      ['xl/_rels/workbook.xml.rels', `${X}<Relationships xmlns="${P}package/2006/relationships">${sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="${O}/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('')}<Relationship Id="rId9" Type="${O}/styles" Target="styles.xml"/></Relationships>`],
      ['xl/styles.xml', `${X}<styleSheet xmlns="${P}spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" formatCode="0.000"/></numFmts><fonts count="2"><font><sz val="11"/><name val="맑은 고딕"/></font><font><b/><sz val="11"/><name val="맑은 고딕"/></font></fonts><fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD4D4D4"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFFFF6D6"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border>${edge}<diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="6">${xf(0, 0, 0)}${xf(0, 1, 2)}${xf(1, 0, 0)}${xf(164, 0, 0)}${xf(1, 1, 3)}${xf(164, 1, 3)}</cellXfs></styleSheet>`],
      ...sheets.map((s, i) => [`xl/worksheets/sheet${i + 1}.xml`, s]),
    ]);
  }

  /* ---------- PDF (브라우저에서만. 필요할 때 도구를 불러온다) ---------- */
  let pdfjs = null;
  async function readPages(bytes) {
    pdfjs = pdfjs || await import(new URL('vendor/pdf.min.mjs', document.baseURI).href);
    pdfjs.GlobalWorkerOptions.workerSrc = new URL('vendor/pdf.worker.min.mjs', document.baseURI).href;
    const task = pdfjs.getDocument({ data: bytes.slice(), cMapUrl: new URL('vendor/cmaps/', document.baseURI).href, cMapPacked: true, isEvalSupported: false, verbosity: 0 });
    try {
      const doc = await task.promise, pages = [];
      for (let n = 1; n <= doc.numPages; n++) {
        const t = await (await doc.getPage(n)).getTextContent();
        pages.push(t.items.map((i) => ({ s: i.str, x: i.transform[4], y: i.transform[5] })));
      }
      return pages;
    } finally { task.destroy(); }
  }
  const readPdf = async (bytes) => parse(await readPages(bytes));
  // 조사표인지 입력 결과표인지 스스로 알아본다.
  async function readAny(bytes) {
    const pages = await readPages(bytes);
    return isResult(pages) ? { kind: 'result', ...parseResult(pages) } : { kind: 'form', ...parse(pages) };
  }
  function loadPdfLib() {
    if (root.PDFLib) return Promise.resolve();
    return new Promise((ok, no) => {
      const s = document.createElement('script');
      s.src = 'vendor/pdf-lib.min.js';
      s.onload = ok;
      s.onerror = () => { s.remove(); no(new Error('pdf-lib')); };
      document.head.append(s);
    });
  }
  // 원본 PDF의 매장·후방 칸에 숫자를 쓴 뒤, 만든 파일을 다시 읽어 값이 똑같은지 확인한다.
  async function toPdf(bytes, rows, { cells }) {
    await loadPdfLib();
    const doc = await PDFLib.PDFDocument.load(bytes), font = await doc.embedFont(PDFLib.StandardFonts.HelveticaBold);
    const want = (r, loc) => (r.auto ? r[loc] : cellText(r, cells.get(r.id)[loc]));
    for (const r of rows) for (const loc in LOCS) {
      const text = want(r, loc);
      if (r.auto || !text) continue;
      const size = Math.min(9, 9 * 40 / font.widthOfTextAtSize(text, 9)), right = loc === 'shop' ? 782 : 828;
      doc.getPage(r.page).drawText(text, { x: right - font.widthOfTextAtSize(text, size), y: r.y, size, font });
    }
    const out = await doc.save(), back = await readPdf(out);
    const bad = back.rows.length !== rows.length || back.rows.some((b, i) => b.id !== rows[i].id || ['shop', 'back'].some((l) => b[l] !== want(rows[i], l)));
    if (bad) fail('만든 PDF의 숫자가 앱과 달라서 멈췄어요');
    return out;
  }

  const api = { LOCS, review, checked, gtin, countable, goodsRow, kgRow, barText, packOf, countWords, group, tabs, subs, parse, usable, place, known, choose, settle, keep, pcOnly, productFor, rowOf, fill, carry, tidy, lostText, stockOf, diff, kg, cellText, parseResult, compare, toXlsx, readPdf, readAny, toPdf };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Sheet = api;
})(typeof self !== 'undefined' ? self : this);
