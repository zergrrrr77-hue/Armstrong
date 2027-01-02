'use strict';
const VERSION = '새버전 23 기록 지우기 (2027-01-02)';
const { format, plain, calc, inRange, toSpeech, Tracker } = BoxWeight;
const $ = (id) => document.getElementById(id);

/* ---------- 저장 ---------- */
const STORE = 'boxscan.book.v3', OLD = ['boxscan.book.v2', 'boxscan.items.v1']; // 예전 기록은 0.1kg 단위
const COUNT = { shop: '팩', back: '박스' };
const sumOf = (items) => items.reduce((a, i) => a + i.w, 0);
// 박스와 팩을 나눠서 센 글. 예: 박스 2 · 팩 3
const countText = (items) => ['back', 'shop'].map((l) => [COUNT[l], items.filter((i) => i.loc === l).length]).filter((c) => c[1]).map((c) => c.join(' ')).join(' · ') || '없음';
function load() {
  try {
    const now = localStorage.getItem(STORE);
    if (now) return new Book(JSON.parse(now));
    // 이전 버전 기록을 g 단위로 바꿔 이어받는다.
    const v2 = JSON.parse(localStorage.getItem(OLD[0])) || { items: JSON.parse(localStorage.getItem(OLD[1])) || [] };
    v2.items = v2.items.map((i) => (i ? { ...i, w: i.w * 100 } : i));
    return new Book(v2);
  } catch (e) { return new Book(); } // 저장된 내용이 깨졌으면 빈 목록으로 시작
}
const book = load();
// 앱을 두 창에서 열면 서로 덮어쓰므로, 마지막에 연 창에서만 적을 수 있다.
const OWNER = 'boxscan.owner', me = Date.now().toString(36) + Math.random().toString(36).slice(2);
let stale = false;
try { localStorage.setItem(OWNER, me); } catch (e) { /* save()가 알려준다 */ }
function owned() {
  if (stale) return false;
  let who = me;
  try { who = localStorage.getItem(OWNER) || me; } catch (e) { /* 확인할 수 없으면 그대로 쓴다 */ }
  if (who === me) return true;
  popup('다른 창에서 BoxScan을 열었어요', '두 창에서 같이 적으면 기록이 사라질 수 있어서 이 창은 멈췄어요. 방금 이 창에서 누른 것이 있으면 저장되지 않았으니 다시 확인해 주세요.', [['이 창에서 이어서 하기', () => location.reload()]]);
  stale = true;
  if (stream) stopCamera('다른 창에서 쓰고 있어요.');
  return false;
}
window.addEventListener('storage', (e) => { if (e.key === OWNER) owned(); });
window.addEventListener('pageshow', () => owned());
document.addEventListener('visibilitychange', () => { if (!document.hidden) owned(); });
let saveWarned = false;
function save() {
  if (!owned()) return;
  Sheet.tidy(rows(), book);
  keepSoon();
  try { localStorage.setItem(STORE, JSON.stringify(book)); }
  catch (e) {
    if (saveWarned) return;
    saveWarned = true;
    popup('저장이 안 되고 있어요', '화면을 닫으면 목록이 사라질 수 있어요. 끝나면 바로 공유하기로 보내두세요.', [['알겠어요']]);
  }
}

/* ---------- 조사표 저장: { date, rows, pdf(글자로 바꾼 원본) } ---------- */
const SHEET = 'boxscan.sheet.v1';
let sheet = null;
try { sheet = JSON.parse(localStorage.getItem(SHEET)); if (!sheet || !Array.isArray(sheet.rows) || !sheet.pdf) sheet = null; } catch (e) { sheet = null; }
const rows = () => (sheet ? sheet.rows : []);

// 회사 상품 목록(바코드 → 상품). 조사표에 없는 바코드에만 쓰고, 이 폰에만 둔다.
const GOODS = 'boxscan.goods.v1';
let list = null;
try { list = JSON.parse(localStorage.getItem(GOODS)); if (!list || !list.map || typeof list.map !== 'object') list = null; } catch (e) { list = null; }

/* ---------- 날짜별 기록에 자동 저장 ---------- */
const RUN = 'boxscan.run.v1';
let run = null; // 지금 하는 재고조사 { id, start }
try { run = JSON.parse(localStorage.getItem(RUN)); } catch (e) { /* 아래에서 새로 만든다 */ }
if (!run || !run.id || !Number.isInteger(run.start)) setRun(Archive.newId(Date.now()), (book.items[0] || {}).at || Date.now());
function setRun(id, start) {
  run = { id, start };
  try { localStorage.setItem(RUN, JSON.stringify(run)); } catch (e) { /* save()가 알려준다 */ }
}
let keepTimer = 0, keepWarned = false, keptAt = 0;
function keepSoon() { clearTimeout(keepTimer); keepTimer = setTimeout(() => keep().catch(keepFailed), 300); }
// 지금 기록을 날짜별 기록에 저장한다. 실패하면 오류를 던져서, 저장되지 않은 채 비워지는 일이 없게 한다.
async function keep() {
  clearTimeout(keepTimer);
  if (!owned()) throw new Error('다른 창에서 쓰는 중');
  if (book.empty() && !sheet) return;
  if (sheet && !sheet.id) sheet.id = Archive.sheetId(sheet);
  const rec = { id: run.id, start: run.start, saved: Date.now(), date: sheet ? sheet.date : Archive.day(run.start), sheetId: sheet ? sheet.id : null, book: JSON.parse(JSON.stringify(book)) }, s = sheet;
  const had = await Archive.get(rec.id);
  if (had && had.sheetId === rec.sheetId && JSON.stringify(had.book) === JSON.stringify(rec.book)) rec.saved = had.saved; // 바뀐 것이 없으면 저장 시각도 그대로
  else await Archive.put(rec, s);
  keptAt = rec.saved;
  if (!$('past').hidden && !pastMode) $('pastInfo').textContent = keptText();
}
const keptText = () => (keptAt ? `자동 저장됨 ${Archive.time(keptAt)}` : '적는 대로 자동 저장돼요');
function keepFailed(e) {
  if (stale) return;
  stat.err = String(e);
  if (keepWarned) return;
  keepWarned = true;
  popup('지난 기록에 저장이 안 되고 있어요', '지금 화면의 기록은 그대로 있어요. 끝나면 바로 파일로 만들어 보내두세요.', [['알겠어요']]);
}
// 지금 기록이 확실히 저장된 뒤에만 다음 일을 한다.
async function afterKeep(next) {
  popup('저장하는 중이에요', '잠시만 기다려주세요.', []);
  try { await keep(); } catch (e) {
    stat.err = String(e);
    return popup('저장하지 못해서 멈췄어요', '지금 기록은 그대로 있어요. 폰 저장 공간을 확인하고 다시 눌러주세요.', [['알겠어요']]);
  }
  hidePop();
  return next();
}

/* ---------- 화면 ---------- */
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) write(e, text);
  return e;
};
// 글을 쓰면서 한우 등급(1++, 1+, 1)은 색 표로 구분한다. '1등급이상'은 등급이 섞인 상품이라 표시하지 않는다. 글자는 그대로 남는다.
const GRADE = /(1\+\+|1\+|1)등급(?!이상)/g;
function write(node, text) {
  const t = String(text), parts = [];
  let at = 0;
  for (const m of t.matchAll(GRADE)) {
    const mark = document.createElement('mark');
    mark.className = 'g' + m[1].length; mark.textContent = m[0];
    parts.push(t.slice(at, m.index), mark); at = m.index + m[0].length;
  }
  node.replaceChildren(...parts, t.slice(at));
}
const countNow = () => (book.countRow ? rows().find((r) => r.id === book.countRow) || null : null);
function render(plus = '') {
  const here = book.items.filter((i) => i.loc === book.loc);
  // 큰 숫자는 지금 상품의, 지금 고른 칸(후방 또는 매장) 합계. '다음 상품'을 누르면 0부터 보인다.
  const mine = book.next ? [] : here.filter((i) => i.pid === book.current);
  $('sum').textContent = format(sumOf(mine));
  $('count').textContent = `${Sheet.LOCS[book.loc]} ${mine.length}${COUNT[book.loc]}`;
  $('whole').textContent = `${Sheet.LOCS[book.loc]} 전체 ${here.length}${COUNT[book.loc]} · ${format(sumOf(here))} kg`;
  $('sum2').textContent = format(book.total());
  $('count2').textContent = countText(book.items);
  $('plus').textContent = plus;
  // 낱개 상품을 세는 중이면 큰 숫자는 그 상품의 개수
  const row = countNow(), v = row ? (book.counts[row.id] || {})[book.loc] : null;
  $('sumUnit').textContent = row ? '개' : 'kg';
  if (row) {
    $('sum').textContent = String(v || 0);
    $('count').textContent = `${Sheet.LOCS[book.loc]} ${Number.isInteger(v) ? Sheet.countWords(row, v).replace(/^\d+개 \((.*)\)$/, '$1') : '빈칸'}`;
  }
  $('startSheet').hidden = !!sheet;
  $('startBtn').className = 'btn ' + (sheet ? 'primary' : 'glass');
  if (!stream && $('startMsg').dataset.first !== undefined) $('startMsg').textContent = sheet ? '라벨의 바코드를 비추면 중량이 조사표에 자동으로 들어가요.' : '먼저 회사 조사표 PDF를 넣어주세요. 스캔한 중량이 알맞은 칸에 들어가요.';
  $('undo').disabled = !book.items.length && !book.countUndo;
  $('share').disabled = !book.items.length;
  $('reset').disabled = book.empty();
  write($('nowName'), book.next ? '상품을 찍어주세요' : row ? row.name : book.label(book.current));
  const line = nowRow(), p = book.product(book.current);
  $('nowCode').textContent = book.next ? '' : line ? `${line.code} · ${Sheet.barText(line)}` : p && p.codes[0] ? `매입바코드 ${p.codes[0]}` : '';
  $('now').disabled = $('next').disabled = book.next;
  $('locBack').className = book.loc === 'back' ? 'on' : '';
  $('locShop').className = book.loc === 'shop' ? 'on' : '';
  document.querySelector('main').className = book.loc;
}
for (const [id, loc] of [['locBack', 'back'], ['locShop', 'shop']]) $(id).onclick = () => {
  if (book.loc === loc) return;
  book.loc = loc; save(); render();
  tip(`이제 ${Sheet.LOCS[loc]} 칸에 더해요`); say(Sheet.LOCS[loc]);
  tipHold = performance.now() + 1500;
};
function renderGroups() {
  const box = $('groups');
  box.textContent = '';
  if (!book.items.length) box.append(el('p', '', '아직 더한 기록이 없어요.'));
  for (const g of book.groups()) {
    const card = el('div', 'glass card'), name = el('button', 'name');
    name.append(el('b', '', g.name), el('span', '', '메모·수정'));
    name.onclick = () => openItem(g.pid);
    card.append(name);
    if (g.memo) card.append(el('p', 'memo', '메모: ' + g.memo));
    // 회사 프로그램에 붙여넣기 좋게 쉼표나 단위 없이 숫자만 복사한다.
    for (const loc of ['shop', 'back']) {
      const its = g.items.filter((i) => i.loc === loc), where = Sheet.LOCS[loc];
      if (!its.length) continue;
      const row = el('div', 'row');
      row.append(el('span', 'where', where));
      for (const [value, unit, what] of [[plain(sumOf(its)), 'kg', '중량'], [String(its.length), COUNT[loc], COUNT[loc] + ' 수']]) {
        const b = el('button', 'copy');
        b.append(el('b', '', value), el('span', '', unit));
        b.setAttribute('aria-label', `${g.name} ${where} ${what} ${value} 복사`);
        b.onclick = () => copy(value, `${value} 복사했어요`);
        row.append(b);
      }
      card.append(row);
    }
    box.append(card);
  }
}
let shown = null; // 품목 정보 화면에 열린 품목 id
function openItem(pid) { shown = pid; renderItem(true); $('item').hidden = false; }
function renderItem(fields) {
  const g = book.group(shown), box = $('items');
  if (fields) {
    $('itemName').value = (book.product(shown) || {}).name || '';
    $('itemMemo').value = book.memo(shown);
  }
  const row = Sheet.rowOf(rows(), book.product(shown));
  $('itemRow').hidden = !sheet;
  write($('itemRow').firstChild, row ? `조사표 ${row.cat} ${row.no}번 · ${row.name}` : '조사표에 연결 안 됨');
  $('itemSum').textContent = format(g.sum);
  $('itemCount').textContent = countText(g.items);
  box.textContent = '';
  if (!g.count) box.append(el('p', '', '이 품목에 남은 기록이 없어요.'));
  for (let n = g.items.length - 1; n >= 0; n--) {
    const it = g.items[n], b = el('button');
    b.append(el('span', '', `${n + 1} · ${Sheet.LOCS[it.loc]} · ${it.by}`), el('b', '', format(it.w) + ' kg'));
    b.onclick = () => openPad(it);
    box.append(b);
  }
}
function commitName() {
  if ($('item').hidden) return;
  shown = book.rename(shown, $('itemName').value);
  save(); render(); renderItem(true);
}
$('itemRow').onclick = () => { commitName(); pickRow((row) => { shown = link(shown, row); renderItem(true); }); };
$('itemName').onchange = commitName;
$('itemMemo').oninput = () => { book.setMemo(shown, $('itemMemo').value); save(); };
document.querySelectorAll('input').forEach((i) => (i.onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) i.blur(); }));
$('now').onclick = () => (countNow() ? $('openSheet').onclick() : openItem(book.current));
$('next').onclick = () => {
  book.startNext(); justAdded = false; save(); render();
  tip('앞 상품은 저장됐어요. 다음 상품을 찍어주세요'); say('다음 상품');
  tipHold = performance.now() + 2000;
};

// 고른 분류 버튼이 화면 밖에 숨지 않게 가운데로 옮긴다.
function showTab(box) {
  const on = box.querySelector('.on');
  if (on) box.scrollLeft = on.offsetLeft - box.offsetLeft - (box.clientWidth - on.offsetWidth) / 2;
}

let toastTimer = 0;
function toast(text) {
  $('toast').textContent = text;
  $('toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($('toast').hidden = true), 1600);
}
async function copy(text, done) {
  try { await navigator.clipboard.writeText(text); toast(done); }
  catch (e) { toast('복사하지 못했어요. 숫자를 보고 적어주세요'); }
}
function add(w, by, pid = null, key = null, more = '', loc = book.loc) {
  const it = book.add(w, by, pid, key, Date.now(), loc);
  justAdded = true;
  save(); render('+' + format(w)); beep(true); say(toSpeech(w) + more);
  if (navigator.vibrate) navigator.vibrate(60);
  return it;
}
function tip(text, kind = '', action = null) {
  $('tip').textContent = text;
  $('tip').className = kind === 'warn' ? 'warn' : '';
  $('tip').disabled = !action;
  $('tip').onclick = action;
  $('frame').className = kind;
}

/* ---------- 두 번 누름 막기 ---------- */
// 창이 열리거나 닫힌 직후 같은 자리를 또 누르면, 밑에 있던 다른 버튼이 눌리지 않게 버린다.
// 스캔 때문에 저절로 뜬 팝업도 뜨자마자 눌린 것은 버린다.
let tapAt = -1e4, tapX = 0, tapY = 0, layerAt = -1e4, popAt = -1e4;
const layer = () => { layerAt = performance.now(); };
document.addEventListener('click', (e) => {
  if (!e.isTrusted || !e.detail) return; // 코드나 자판으로 누른 것
  const now = performance.now(), again = now - tapAt < 500 && Math.hypot(e.clientX - tapX, e.clientY - tapY) < 40 && layerAt >= tapAt;
  if (again || now - popAt < 350) { e.preventDefault(); e.stopPropagation(); return; }
  tapAt = now; tapX = e.clientX; tapY = e.clientY;
}, true);

/* ---------- 자체 팝업 ---------- */
let popOpen = false;
const DANGER = /지우기|지우고|비우기|취소하기/; // 기록이 사라지는 버튼은 빨강
const WARN = /확인|못|이미|안 되고|다른 창|부족|없는/; // 살펴봐야 하는 제목은 주황
function popup(title, text, buttons, withInput = false, value = '') {
  if (stale) return; // 멈춘 창에서는 안내를 바꾸지 않는다
  if (!popOpen && performance.now() - tapAt > 1000) popAt = performance.now();
  layer();
  popOpen = true;
  $('popI').hidden = !withInput;
  $('popI').value = value;
  $('pop').className = buttons.some(([b]) => DANGER.test(b)) ? 'danger' : WARN.test(title) ? 'warn' : '';
  write($('popT'), title);
  write($('popP'), text);
  $('popB').textContent = '';
  buttons.forEach(([label, fn], i) => {
    const b = document.createElement('button');
    b.className = 'btn ' + (DANGER.test(label) ? 'glass del' : i === 0 ? 'primary' : 'glass');
    write(b, label);
    b.onclick = () => { layer(); popOpen = false; $('shade').hidden = true; resumeScan(); if (fn) fn(); if (!busy()) fromScan = false; };
    $('popB').append(b);
  });
  $('shade').hidden = false;
}
const hidePop = () => { if (stale) return; popOpen = false; $('shade').hidden = true; };
document.querySelectorAll('[data-close]').forEach((b) => (b.onclick = () => closePage(b.closest('.page'))));
function closePage(page) {
  layer();
  if (page === $('item')) commitName();
  page.hidden = true;
  refresh();
  resumeScan();
}
function refresh() { // 열려 있는 화면을 최신 기록으로 다시 그린다
  if (!$('item').hidden) renderItem(false);
  if (!$('list').hidden) renderGroups();
  if (!$('sheet').hidden) renderSheet();
  if (!$('past').hidden) renderPast();
  if (!$('closing').hidden) renderClosing();
}
const busy = () => popOpen || [...document.querySelectorAll('.page')].some((p) => !p.hidden);

// 지금 세는 상품의 조사표 줄. '다음 상품'을 누른 뒤이거나 조사표에 없으면 null
const nowRow = () => (book.next ? null : countNow() || Sheet.rowOf(rows(), book.product(book.current)));
function goGroup(r) { // 그 상품이 보이는 분류로 바꾼다
  const g = Sheet.group(r);
  if (sub !== ALL) sub = g.sub || ALL;
  cat = g.tab; onlyBlank = '';
}
const toLine = (r) => { const line = document.getElementById('line-' + r.id); if (line) line.scrollIntoView({ block: 'center' }); };
$('openSheet').onclick = async () => {
  const r = nowRow();
  if (r) goGroup(r);
  else if (!book.next) cat = LOOSE; // 아직 조사표에 연결 안 된 상품
  $('sheet').hidden = false; renderSheet();
  if (!r) return loadPrev();
  toLine(r);
  const at = $('rows').scrollTop, c = cat;
  await loadPrev(); // 지난번 숫자가 끼어들면 줄 위치가 밀리므로, 그사이 화면을 움직이지 않았으면 다시 맞춘다
  if (cat === c && Math.abs($('rows').scrollTop - at) < 2) toLine(r);
};
$('openList').onclick = $('openList2').onclick = () => { renderGroups(); $('list').hidden = false; };
// 방금 넣은 것은 바로 취소하고, 그보다 앞의 기록은 무엇이 지워지는지 보여주고 묻는다.
let justAdded = false;
$('undo').onclick = () => {
  if (justAdded) return undoLast();
  const u = book.countUndo, last = book.items[book.items.length - 1];
  if (!u && !last) return;
  let what;
  if (u) {
    const row = rows().find((r) => r.id === u.row), v = (book.counts[u.row] || {})[u.loc];
    what = `${row ? row.name : '낱개 상품'}\n${Sheet.LOCS[u.loc]} ${Number.isInteger(v) ? v + '개' : '빈칸'} → ${u.before === null ? '빈칸' : u.before + '개'}`;
  } else {
    const all = last.batch ? book.items.filter((i) => i.batch === last.batch) : [last];
    what = `${book.label(last.pid)}\n${Sheet.LOCS[last.loc]} ${all.length > 1 ? all.length + COUNT[last.loc] + ' ' : ''}${format(sumOf(all))} kg`;
  }
  popup('앞의 기록을 취소할까요?', what, [['그대로 두기'], ['취소하기', undoLast]]);
};
function undoLast() {
  justAdded = false;
  const u = book.undoCount();
  if (u) {
    const row = rows().find((r) => r.id === u.row), was = u.before === null ? '빈칸' : u.before + '개';
    save(); render(); say('개수 취소'); tip(`${row ? row.name + ' ' : ''}${Sheet.LOCS[u.loc]}을 ${was}로 되돌렸어요`.replace('빈칸로', '빈칸으로'));
    tipHold = performance.now() + 2500;
    return;
  }
  const last = book.undo();
  if (!last) return;
  save(); render('−' + format(last.w)); say(toSpeech(last.w) + ' 취소'); tip(`${Sheet.LOCS[last.loc]} ${last.n ? last.n + COUNT[last.loc] + ' ' : ''}${format(last.w)} kg을 취소했어요`);
  tipHold = performance.now() + 2000;
}
$('reset').onclick = () => popup('새 재고조사를 시작할까요?', `지금 기록(${countText(book.items)}, ${format(book.total())} kg)은 '지난 기록'에 저장되고, 화면은 0부터 시작해요. 품목 이름과 조사표는 남아요.`, [
  ['계속하기'],
  ['저장하고 새로 시작', () => afterKeep(() => { freshRun(); render(); renderGroups(); toast('새 재고조사를 시작했어요'); })],
]);
function freshRun() { setRun(Archive.newId(Date.now()), Date.now()); book.clear(); justAdded = false; save(); loadPrev(); }
$('share').onclick = async () => {
  const d = new Date();
  const text = `재고조사 ${d.getFullYear()}.${d.getMonth() + 1}.${d.getDate()}\n\n` +
    book.groups().map((g) => `${g.name}\n${['shop', 'back'].map((l) => [l, g.items.filter((i) => i.loc === l)]).filter((x) => x[1].length).map(([l, x]) => `${Sheet.LOCS[l]} ${format(sumOf(x))} kg / ${x.length}${COUNT[l]}`).join('\n')}${g.memo ? '\n메모: ' + g.memo : ''}`).join('\n\n') +
    `\n\n전체 ${format(book.total())} kg / ${countText(book.items)}`;
  try {
    if (navigator.share) await navigator.share({ text });
    else { await navigator.clipboard.writeText(text); popup('복사했어요', '카톡이나 메모에 붙여넣으세요.', [['알겠어요']]); }
  } catch (e) {
    if (e.name !== 'AbortError') popup('공유하지 못했어요', '잠시 뒤 다시 눌러주세요. 목록은 그대로 있어요.', [['알겠어요']]);
  }
};

/* ---------- 숫자 키패드 ---------- */
let pad = '', padPid = null, editing = null, fresh = false, padLoc = 'back', counting = null; // counting: 개수를 적는 조사표 줄
let replacing = [], asOne = false; // replacing: 저장할 때 대신 지울 박스들, asOne: 여러 박스 식을 한 박스로 저장
function openPad(item = null, pid = book.current, loc = book.loc) {
  editing = item; counting = null; replacing = []; asOne = false;
  padLoc = item ? item.loc : loc;
  padPid = item ? item.pid : pid; // 직접 입력은 방금 찍은 품목이 기본. 화면에 보여주고 바꿀 수 있다
  pad = item ? format(item.w) : '';
  fresh = !!item; // 수정할 때 첫 숫자를 누르면 새로 입력
  $('padTitle').textContent = item ? '중량 수정' : '직접 입력';
  $('padDel').hidden = !item;
  drawPad();
  layer();
  $('keypad').hidden = false;
}
// 개수 입력: 박스 수 × 입수 + 낱개. base는 앞서 적은 개수에 더할 때만 쓴다.
let cnt = { box: '', one: '' }, field = 'box', base = 0;
// 칸에 적은 식의 값. 비었으면 0, 덜 적었거나 음수면 null
const cntOf = (f) => { if (!cnt[f]) return 0; const c = calc(cnt[f]); return c && c.value >= 0 && c.value % 1000 === 0 ? c.value / 1000 : null; };
function cntTotal() {
  const box = cntOf('box'), one = cntOf('one');
  return box === null || one === null ? null : base + box * Sheet.packOf(counting) + one;
}
function openCount(row, loc, from = 0) {
  editing = null; counting = row; padLoc = loc; base = from; replacing = [];
  cnt = { box: '', one: '' };
  field = Sheet.packOf(row) > 1 && loc !== 'shop' ? 'box' : 'one'; // 매장은 낱개로, 후방은 박스로 세는 일이 많다
  $('padTitle').textContent = from ? '개수 더하기' : '개수 입력';
  $('padDel').hidden = !!from || !Number.isInteger((book.counts[row.id] || {})[loc]);
  drawPad();
  layer();
  $('keypad').hidden = false;
}
// 이미 적은 상품이면 더할지 고칠지 먼저 묻는다.
function beginCount(row, loc = book.loc) {
  const v = (book.counts[row.id] || {})[loc];
  if (!v) return openCount(row, loc);
  popup('이미 적은 상품이에요', `${row.name}\n${Sheet.LOCS[loc]} ${Sheet.countWords(row, v)}`, [
    ['여기에 더하기', () => openCount(row, loc, v)],
    ['처음부터 새로 적기', () => openCount(row, loc)],
    ['개수 지우기 (빈칸으로)', () => { book.count(row.id, loc, null); justAdded = true; save(); render(); refresh(); toast('개수를 지웠어요'); }],
    ['그만두기'],
  ]);
}
for (const [id, f] of [['padBox', 'box'], ['padOne', 'one']]) $(id).onclick = () => { field = f; drawPad(); };
function drawPad() {
  $('padLoc').textContent = Sheet.LOCS[padLoc];
  $('padLoc').className = 'glass ' + padLoc;
  $('keypad').className = 'page ' + padLoc;
  $('padLoc').disabled = !!counting || !!replacing.length;
  $('padItem').disabled = $('padItemHint').hidden = !!replacing.length;
  $('padAs').hidden = $('padExp').hidden = true;
  $('padUnit').textContent = counting ? '개' : 'kg';
  dotKey.disabled = !!counting; // 개수에는 소수점이 없다
  $('padSplit').hidden = !counting || Sheet.packOf(counting) === 1;
  $('padDel').textContent = counting ? '비우기' : '삭제';
  if (counting) {
    write($('padItemName'), counting.name);
    const p = Sheet.packOf(counting), typed = cnt.box !== '' || cnt.one !== '', total = cntTotal(), ok = typed && total !== null && total <= 9999;
    for (const [id, f] of [['padBox', 'box'], ['padOne', 'one']]) {
      $(id).className = 'glass' + (field === f ? ' on' : '') + (cnt[f].length > 6 ? ' long' : '');
      $(id).querySelector('b').textContent = cnt[f] || '0';
    }
    if (p === 1 && OPS.test(cnt.one)) { $('padExp').hidden = false; $('padExp').textContent = cnt.one; }
    $('padVal').textContent = total === null ? '…' : String(total);
    $('padOk').disabled = !ok;
    $('padOk').textContent = ok ? `${total}개로 저장` : '저장';
    const box = cntOf('box'), one = cntOf('one');
    $('padMsg').textContent = total === null ? '계산식을 마저 적어주세요' : total > 9999 ? '9999개까지만 적을 수 있어요'
      : (base ? `앞서 적은 ${base}개 + ` : '') + (p > 1 ? `${box}박스 × ${p}개 + 낱개 ${one}개` : base ? `${one}개` : typed ? '' : '낱개로 센 전체 개수를 적어주세요. 없으면 0');
    return;
  }
  write($('padItemName'), book.label(padPid));
  const t = typedWeights(), unit = COUNT[padLoc], shop = padLoc === 'shop';
  $('padExp').hidden = !OPS.test(pad); $('padExp').textContent = pad;
  $('padVal').textContent = OPS.test(pad) ? (t.sum === null ? '…' : t.sum < 0 ? '−' + format(-t.sum) : format(t.sum)) : pad || '0';
  $('padOk').disabled = !t.list;
  $('padOk').textContent = !t.list ? (editing ? '수정' : '더하기') : `${t.list.length > 1 ? `${t.list.length}${unit} ` : ''}${format(t.sum)} kg${editing ? '로 수정' : replacing.length ? '로 바꾸기' : ' 더하기'}`;
  $('padAs').hidden = !t.many;
  if (t.many) {
    $('asMany').textContent = `${t.many.length}${unit}로 저장`; $('asOne').textContent = `1${unit}로 저장`;
    $('asMany').className = t.list && t.list.length > 1 ? 'on' : ''; $('asOne').className = t.list && t.list.length === 1 ? 'on' : '';
    $('asOne').disabled = !t.one;
  }
  $('padMsg').textContent = !pad ? (replacing.length ? `지금 ${replacing.length}${unit} ${format(sumOf(replacing))} kg 대신 넣을 중량을 적어주세요` : '')
    : t.sum === null ? (OPS.test(pad.slice(-1)) ? '이어서 적어주세요' : '소수 셋째 자리까지만 나오게 적어주세요')
      : !t.list ? `한 ${shop ? '팩' : '박스'}는 ${shop ? '0.05' : '1'}~50 kg만 넣을 수 있어요` : '';
}
const OPS = /[+−×]/;
// 적은 식을 저장할 중량 목록으로 바꾼다. many: 여러 박스로 나눈 값, one: 한 박스로 넣을 수 있는지
function typedWeights() {
  const c = calc(pad), shop = padLoc === 'shop';
  if (!c) return { sum: null, list: null, many: null };
  const one = inRange(c.value, shop), many = !editing && c.parts && c.parts.every((w) => inRange(w, shop)) ? c.parts : null;
  return { sum: c.value, one, many, list: many && !(asOne && one) ? many : one ? [c.value] : null };
}
$('asMany').onclick = () => { asOne = false; drawPad(); };
$('asOne').onclick = () => { asOne = true; drawPad(); };
// 식 뒤에 글자 하나를 붙인다. 붙일 수 없으면 그대로 돌려준다.
function typeKey(s, k, dot) {
  if (k === '지우기') return s.slice(0, -1);
  if (k === '모두 지움') return '';
  if (s.length >= 40) return s;
  if (OPS.test(k)) return !s ? s : OPS.test(s.slice(-1)) ? s.slice(0, -1) + k : s + k; // 기호를 잇달아 누르면 바꾼다
  const [, head, op, num] = (s + k).match(/^(.*?)([+−×]?)([^+−×]*)$/s);
  const most = !dot ? 4 : op === '×' ? 3 : 2; // 정수 자리 수
  if (!new RegExp(`^\\d{1,${most}}${dot ? '(\\.\\d{0,3})?' : ''}$`).test(num)) return s;
  return head + op + (/^0\d/.test(num) ? num.replace(/^0+(?=\d)/, '') : num);
}
let dotKey = null;
for (const k of ['1', '2', '3', '+', '4', '5', '6', '−', '7', '8', '9', '×', '.', '0', '지우기', '모두 지움']) {
  const b = el('button', 'glass' + (OPS.test(k) ? ' op' : k.length > 1 ? ' word' : '') + (k.startsWith('모두') ? ' del' : ''), k);
  if (k === '.') dotKey = b;
  b.onclick = () => {
    if (counting) cnt[field] = typeKey(cnt[field], k, false);
    else {
      pad = typeKey(fresh && /[\d.]/.test(k) ? '' : pad, k, true);
      if (!OPS.test(pad)) asOne = false;
    }
    fresh = false;
    drawPad();
  };
  $('keys').append(b);
}
// 다음 상품을 기다리는 중에는 어떤 상품인지 먼저 골라야 앞 상품에 잘못 더해지지 않는다.
$('manual').onclick = () => {
  if (countNow()) return beginCount(countNow());
  if (book.next && (sheet || book.products.length)) return openPick((pid) => openPad(null, pid), beginCount);
  openPad();
};
$('padLoc').onclick = () => { padLoc = padLoc === 'back' ? 'shop' : 'back'; drawPad(); };
$('padOk').onclick = () => {
  if (counting) {
    const n = cntTotal();
    if ((cnt.box === '' && cnt.one === '') || n === null || n > 9999) return;
    book.count(counting.id, padLoc, n); justAdded = true; save(); render(); beep(true); say(`${n}개 저장했어요`);
    tip(`${Sheet.LOCS[padLoc]} ${n}개로 적었어요`, 'ok'); tipHold = performance.now() + 1500;
    return closePage($('keypad'));
  }
  const { list, sum } = typedWeights(), w = sum;
  if (!list) return;
  if (editing) {
    if (editing.w !== w) { editing.w = w; editing.by = '직접 수정'; }
    if (editing.pid !== padPid) { editing.pid = padPid; editing.set = true; }
    editing.loc = padLoc;
    justAdded = false; save(); render();
  } else {
    const batch = list.length > 1 ? Date.now() : 0, n = list.length + COUNT[padLoc];
    for (const it of replacing) book.remove(it);
    for (const x of list) { const it = book.add(x, '직접 입력', padPid, null, Date.now(), padLoc); if (batch) it.batch = batch; }
    justAdded = true;
    save(); render('+' + format(sum)); beep(true); say(toSpeech(sum) + (batch ? `, ${n}` : ''));
    tip(`${Sheet.LOCS[padLoc]}에 ${batch ? n + ' ' : ''}${format(sum)} kg을 적었어요`, 'ok'); tipHold = performance.now() + 1500;
  }
  closePage($('keypad'));
};
$('padDel').onclick = () => {
  if (counting) { book.count(counting.id, padLoc, null); justAdded = true; save(); render(); return closePage($('keypad')); }
  const it = editing;
  popup(`${format(it.w)} kg을 지울까요?`, '합계에서도 빠져요.', [
    ['그대로 두기'],
    ['지우기', () => { book.remove(it); justAdded = false; save(); render(); closePage($('keypad')); }],
  ]);
};

/* ---------- 품목 고르기 ---------- */
let picked = null, choices = [];
function showPick(list, canAdd) {
  choices = list;
  $('find').value = '';
  $('find').hidden = list.length < 8;
  $('pickNew').hidden = !canAdd;
  drawPick();
  $('pick').hidden = false;
}
function drawPick() {
  const q = $('find').value.replace(/\s/g, '').toLowerCase();
  $('picks').textContent = '';
  for (const c of choices) {
    if (q && !(c.name + c.code + (c.bar || '')).replace(/\s/g, '').toLowerCase().includes(q)) continue;
    const b = el('button');
    b.append(el('b', '', c.name));
    if (c.code) b.append(el('span', '', c.code));
    b.onclick = () => { closePage($('pick')); c.go(); refresh(); };
    $('picks').append(b);
  }
}
$('find').oninput = drawPick;
const codeText = (r) => `${r.code} · ${Sheet.barText(r)}`;
const kgRows = () => rows().filter(Sheet.usable);
// 품목 고르기. 조사표가 있으면 조사표 상품이 먼저 나온다.
const eaRows = () => rows().filter(Sheet.countable);
// 낱개 상품 줄 고르기
const pickGoods = (fn) => showPick(eaRows().map((r) => ({ name: r.name, code: codeText(r), bar: r.bar, go: () => fn(r) })), false);
function openPick(fn, onGoods = null) { // onGoods가 있으면 낱개 상품도 함께 보여준다
  picked = fn;
  const extra = [...book.products.filter((p) => !Sheet.rowOf(rows(), p)).map((p) => p.id), null];
  showPick([
    ...kgRows().map((r) => ({ name: r.name, code: codeText(r), bar: r.bar, go: () => { const pid = Sheet.productFor(rows(), book, r); save(); fn(pid); } })),
    ...(onGoods ? eaRows().map((r) => ({ name: r.name, code: codeText(r), bar: r.bar, go: () => onGoods(r) })) : []),
    ...extra.map((pid) => ({ name: book.label(pid), code: '', go: () => fn(pid) })),
  ], true);
}
// 조사표 줄 고르기
const pickRow = (fn) => showPick(kgRows().map((r) => ({ name: r.name, code: codeText(r), bar: r.bar, go: () => fn(r) })), false);
function link(pid, row) {
  const same = book.products.find((p) => p.id !== pid && Sheet.rowOf(rows(), p) === row);
  pid = book.assign(pid, row.id, row.name, same ? same.id : null);
  Sheet.keep(rows(), book, book.product(pid), row);
  save(); render($('plus').textContent);
  return pid;
}
$('pickNew').onclick = () => popup('새 품목', '품목 이름을 적어주세요.', [
  ['저장', () => {
    const name = $('popI').value.trim();
    if (!name) return toast('이름이 비어 있어요');
    const same = book.products.find((p) => p.name === name);
    const pid = (same || book.create(name)).id;
    save(); closePage($('pick')); picked(pid);
  }],
  ['그만두기'],
], true);
// 개수를 적다가 중량 상품으로, 또는 그 반대로도 바꿀 수 있다. (이미 넣은 박스를 고칠 때는 중량 상품끼리만)
$('padItem').onclick = () => openPick((pid) => { if (counting) return openPad(null, pid, padLoc); padPid = pid; drawPad(); }, editing ? null : (r) => beginCount(r, padLoc));

// 조사표에서 못 찾은 박스를 어디에 넣을지 묻는다. 중량은 이미 합계에 들어가 있다.
let later = []; // [{ it, box, hit, at }] 라벨의 다른 바코드가 읽힐 시간을 준 뒤 묻는다
function askLater(q) {
  const { it, box, hit, clash } = q;
  if (!book.items.includes(it) || it.set) return;
  fromScan = !!stream;
  if (clash) {
    const pick = (r) => () => {
      it.pid = Sheet.settle(rows(), book, hit[0], r); it.set = true;
      if (book.items[book.items.length - 1] === it) book.current = it.pid;
      save(); render($('plus').textContent);
    };
    popup('상품을 확인해 주세요', `${format(it.w)} kg은 더했어요. 이 매입바코드(${hit[0].bar.slice(0, 6)})는 조사표에서\n‘${hit[0].name}’인데,\n예전에는 ‘${hit[1].name}’에 넣으셨어요.`, [
      [`${hit[0].name}\n${codeText(hit[0])}`, pick(hit[0])], [`${hit[1].name}\n${codeText(hit[1])}`, pick(hit[1])], ['나중에 고르기'],
    ]);
    return;
  }
  if (hit.length > 1) {
    popup('어느 상품인가요?', `${format(it.w)} kg은 더했어요. 이 라벨에는 조사표 상품이 ${hit.length}개 걸려요. 고르면 같은 업체 라벨은 다음부터 자동으로 넣어요.`, [
      ...hit.map((r) => [`${r.name} (${r.bar.slice(0, 6)})`, () => {
        it.pid = Sheet.choose(rows(), book, box, hit, r); it.set = true;
        if (book.items[book.items.length - 1] === it) book.current = it.pid;
        save(); render($('plus').textContent);
      }]),
      ['나중에 고르기'],
    ]);
    return;
  }
  const p = book.product(it.pid);
  if (!p || p.off || Sheet.rowOf(rows(), p)) return;
  const k = Sheet.known(rows(), list, p.codes), choose = (text) => [text, () => pickRow((row) => link(p.id, row))], wait = ['나중에 고르기'];
  const off = () => { p.off = true; if (k && !p.name) p.name = k.name.slice(0, 40); save(); render($('plus').textContent); if (!p.name) askName(p.id, it.w); };
  if (k && k.rows.length) { // 상품 목록에 있지만 이름이 다르거나 후보가 둘 이상
    return popup('이 상품이 맞나요?', `${format(it.w)} kg은 더했어요. 조사표에 없는 바코드라 상품 목록에서 찾았어요.\n바코드 이름: ${k.label}`, [
      ...k.rows.map((r) => [`${r.name}\n${codeText(r)}`, () => link(p.id, r)]), choose('다른 상품 고르기'), ['조사표에 없는 상품', off], wait,
    ]);
  }
  if (k) return popup('조사표에 없는 상품이에요', `${k.name}\n${format(it.w)} kg은 더했어요. 이번 조사표에는 이 상품을 적을 줄이 없어요.`, [['따로 모아두기', off], choose('조사표에서 고르기'), wait]);
  popup('조사표에서 못 찾았어요', `${format(it.w)} kg은 더했어요. 어떤 상품인지 한 번만 골라주세요.${p.name ? '\n지금 이름: ' + p.name : ''}`, [
    choose('조사표에서 고르기'), ['조사표에 없는 상품', off], wait,
  ]);
}
setInterval(() => { if (later.length && !busy() && performance.now() > later[0].at) askLater(later.shift()); }, 100);

// 처음 보는 품목은 중량을 더한 뒤 이름을 한 번만 묻는다.
const asked = new Set();
function askName(pid, w) {
  asked.add(pid);
  fromScan = !!stream;
  const buttons = [
    ['이름 저장', () => {
      const name = $('popI').value;
      if (!name.trim()) return askName(pid, w);
      book.rename(pid, name); save(); render($('plus').textContent);
    }],
    ['나중에 적기'],
  ];
  if (book.products.some((p) => p.name)) buttons.splice(1, 0, ['있는 품목에서 고르기', () => openPick((to) => {
    if (to && to !== pid) { book.merge(pid, to); save(); render($('plus').textContent); }
  })]);
  popup('처음 보는 품목이에요', `${format(w)} kg은 더했어요. 이름을 적어두면 다음부터 자동으로 나눠요.`, buttons, true);
}
// 아이폰 자판이 올라와도 팝업이 가려지지 않게 보이는 높이에 맞춘다.
if (window.visualViewport) {
  const fit = () => {
    $('shade').style.height = visualViewport.height + 'px';
    $('shade').style.top = visualViewport.offsetTop + 'px';
  };
  visualViewport.addEventListener('resize', fit);
  visualViewport.addEventListener('scroll', fit);
}

/* ---------- 소리 (버튼을 누른 순간 준비해야 아이폰에서 막히지 않음) ---------- */
let audio = null, beepEnd = 0;
function initAudio() {
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) { /* 없는 폰은 그대로 */ } // 아이폰이 무음이어도 들리게
  try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); audio.resume(); } catch (e) { audio = null; }
}
function beep(good) {
  if (!audio) return;
  for (const [f, at] of good ? [[1175, 0]] : [[330, 0], [262, 0.16]]) {
    const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + at;
    o.frequency.value = f;
    g.gain.setValueAtTime(0.35, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.14);
    o.connect(g).connect(audio.destination);
    o.start(t); o.stop(t + 0.15);
    beepEnd = t + 0.12;
  }
}

/* ---------- 음성 안내 ---------- */
let utter = null; // 아이폰에서 말하는 도중 사라지지 않게 붙잡아 둔다
function phoneSay(text) {
  try {
    const synth = window.speechSynthesis;
    if (!synth) return;
    if (synth.speaking || synth.pending) synth.cancel(); // 밀린 말은 버리고 최신 값만 말한다
    utter = new SpeechSynthesisUtterance(text);
    utter.lang = 'ko-KR';
    const voice = synth.getVoices().find((v) => v.lang.replace('_', '-') === 'ko-KR');
    if (voice) utter.voice = voice;
    utter.rate = 1.1;
    synth.speak(utter);
  } catch (e) { /* 음성이 안 되어도 스캔은 계속된다 */ }
}
// 목소리 고르기. 여자·남자는 미리 만들어 둔 음성이고, 준비되지 않았거나 못 읽는 말은 폰 음성으로 말한다.
const VOICE = 'boxscan.voice', VOICES = { f: '여자 목소리', m: '남자 목소리', phone: '폰 기본 목소리' };
let voice = 'f', sayId = 0;
try { const v = localStorage.getItem(VOICE); if (Object.hasOwn(VOICES, v)) voice = v; } catch (e) { /* 처음 값으로 쓴다 */ }
const loadVoice = () => (voice === 'phone' ? Promise.resolve() : Voice.load(voice).catch((e) => { stat.err = String(e); }));
function say(text) {
  const id = ++sayId;
  Voice.stop();
  if (voice === 'phone' || !Voice.ready(voice)) { loadVoice(); return phoneSay(text); }
  try { if (window.speechSynthesis) speechSynthesis.cancel(); } catch (e) { /* 폰 음성이 없어도 된다 */ }
  if (!audio || audio.state !== 'running') initAudio();
  Voice.play(audio, voice, text, beepEnd).catch((e) => { stat.err = String(e); return false; }).then((ok) => { if (!ok && id === sayId) phoneSay(text); });
}
function openSettings() {
  popup('설정', '중량을 말해주는 목소리를 골라주세요. 누르면 바로 들려드려요. 여자·남자 목소리는 컴퓨터로 만든 음성이에요.', [
    ...Object.entries(VOICES).map(([k, label]) => [(k === voice ? '✓ ' : '') + label, async () => {
      voice = k;
      try { localStorage.setItem(VOICE, k); } catch (e) { stat.err = String(e); }
      initAudio(); openSettings();
      await loadVoice();
      if (voice === k) say(toSpeech(23300));
    }]),
    ['닫기', () => { Voice.stop(); }],
  ]);
  Object.keys(VOICES).forEach((k, i) => { const b = $('popB').children[i]; b.className = 'btn ' + (k === voice ? 'primary' : 'glass'); b.setAttribute('aria-pressed', k === voice); });
}
$('settings').onclick = openSettings;

/* ---------- 바코드 결과 처리 ---------- */
const tracker = new Tracker();
let tipHold = 0, lastBad = 0;
// 상품 바코드: goods는 이미 물어본 것 { code, seen }, maybe는 확인하는 중인 것 { code, n, seen }.
// 카메라가 어쩌다 다른 번호로 잘못 읽을 수 있어서, 연달아 같은 값이 나올 때만 바꾼다.
let goods = null, maybe = null;
function resumeScan() { tracker.resume(performance.now()); maybe = null; if (goods) goods.seen = performance.now(); }
// 낱개 상품의 바코드(13·14자리)를 읽으면 개수 입력을 연다. 중량 바코드가 보이면 언제나 중량이 먼저다.
function onGoods(texts, now) {
  if (goods && now - goods.seen > 2500) goods = null;
  if (maybe && now - maybe.seen > 1500) maybe = null;
  if (!sheet || tracker.held || tracker.pending) return false;
  const codes = [...new Set(texts.map((t) => Sheet.gtin(t) || (/^\d{13}$/.test(t) && rows().some((r) => r.bar === t) ? t : null)).filter(Boolean))], find = (c) => Sheet.goodsRow(rows(), book, c) || Sheet.kgRow(rows(), c);
  if (!codes.length) return !!goods && now < tipHold;
  const hits = codes.filter(find);
  if (new Set(hits.map(find)).size > 1) { maybe = null; tip('바코드가 두 개 보여요. 하나만 비춰주세요', 'warn'); tipHold = now + 700; return true; }
  const code = hits[0] || codes[0], row = find(code);
  const ask = () => { fromScan = true; go(); };
  const go = () => (row && row.unit === 'KG' ? (() => { const pid = Sheet.productFor(rows(), book, row); save(); openPad(null, pid); })() : row ? beginCount(row) : pickGoods((r) => { book.alias['ean:' + code] = r.id; save(); beginCount(r); }));
  const show = () => {
    tipHold = now + 700;
    if (row) tip('방금 찍은 상품이에요. 더 적으려면 여기를 누르세요', 'ok', ask);
    else tip('처음 보는 상품 바코드예요. 여기를 눌러 상품을 골라주세요', 'warn', ask);
  };
  if (goods && goods.code === code) { goods.seen = now; maybe = null; show(); return true; }
  maybe = maybe && maybe.code === code ? { code, n: maybe.n + 1, seen: now } : { code, n: 1, seen: now };
  if (maybe.n < (row ? 2 : 4)) return true; // 조사표에 없는 번호는 잘못 읽은 것일 수 있어 더 확인한다
  goods = { code, seen: now }; maybe = null;
  if (row) { beep(true); used = now; say(row.unit === 'KG' ? '중량을 적어주세요' : Sheet.packOf(row) > 1 && book.loc !== 'shop' ? '박스 수를 적어주세요' : '개수를 적어주세요'); ask(); } else { beep(false); show(); }
  return true;
}
// 바코드는 읽히는데 쓸 수 없는 번호일 때. 같은 번호가 1.2초 넘게 이어지면 이유와 할 일을 알려준다.
let odd = null; // { text, n, from, seen }
function unknown(texts, now) {
  const text = [...texts].sort().find((t) => t.length >= 6);
  if (!text) return false;
  odd = odd && odd.text === text && now - odd.seen < 3000 ? { ...odd, n: odd.n + 1, seen: now } : { text, n: 1, from: now, seen: now };
  if (odd.n < 4 || now - odd.from < 1200) return false;
  if (!sheet && Sheet.gtin(text)) tip('낱개 상품은 조사표가 있어야 찍을 수 있어요. 여기를 눌러 넣어주세요', 'warn', () => $('openSheet').onclick());
  else tip('바코드는 읽었는데 중량을 알 수 없는 번호예요. 다른 바코드를 비추거나 여기를 눌러 직접 입력해 주세요', 'warn', () => $('manual').onclick());
  if (now - lastBad > 6000) beep(false);
  lastBad = now; tipHold = now + 1500;
  return true;
}
function onTexts(texts) {
  const now = performance.now();
  if (busy()) return;
  const r = tracker.feed(texts, now, book.keys());
  if (r.type !== 'none') odd = null;
  if (r.type === 'none' && onGoods(texts, now)) return;
  if (r.type === 'add' || r.type === 'duplicate') used = now;
  if (r.type === 'add') {
    addBox(r.box);
    const twin = trTwin(book.items[book.items.length - 1]);
    if (twin) tip('PC로 넣었어요. TR 바코드가 있으면 비춰주세요', 'warn');
    else tip(`${format(r.box.w)} kg, ${Sheet.LOCS[book.loc]}에 더했어요`, 'ok');
    tipHold = now + (twin ? 3000 : 1200);
    return;
  }
  if (r.type === 'held') linkMore(r.box);
  if (r.type === 'duplicate') { beep(false); say('이미 찍은 바코드예요'); askDuplicate(r.box); }
  else if (now < tipHold) return;
  else if (r.type === 'held') tip('방금 찍은 라벨이에요. 다른 상품이면 여기를 누르세요', 'ok', () => askDuplicate(r.box));
  else if (r.type === 'multi' || r.type === 'range') {
    tip(r.type === 'multi' ? '라벨이 두 개 보여요. 하나만 비춰주세요' : '중량이 이상해요. 직접 입력해 주세요', 'warn');
    if (now - lastBad > 2500) { beep(false); say(r.type === 'multi' ? '라벨이 두 개 보여요' : '중량을 직접 입력해 주세요'); }
    lastBad = now; tipHold = now + 700;
  } else if (r.type === 'none' && !tracker.held && !unknown(texts, now)) tip('바코드 양끝이 다 보이게 비춰주세요');
}
// PC 바코드('(원)' 상품)로 들어간 박스인데 조사표에 같은 이름의 TR 상품도 있으면 그 상품
function trTwin(it) {
  const row = it && Sheet.rowOf(rows(), book.product(it.pid));
  return row && Sheet.pcOnly(row) ? rows().find((r) => Sheet.usable(r) && r.name === row.name.slice(3)) || null : null;
}
function addBox(box) {
  // 매장 팩을 후방에, 박스를 매장에 넣을 때는 칸을 소리로 알려준다.
  const odd = box.pack !== (book.loc === 'shop') ? `, ${Sheet.LOCS[book.loc]}에 넣었어요` : '';
  const { pid, hit, clash } = Sheet.place(rows(), book, box, list), p = book.product(pid);
  if (sheet) {
    const isNew = !Sheet.rowOf(rows(), p) && !(p && (p.off || asked.has(p.id)));
    const it = add(box.w, '바코드', pid, box.key, isNew ? ', 어떤 상품인지 골라주세요' : odd);
    if (p && isNew) asked.add(p.id);
    // 34·37자리 라벨은 바코드가 여러 개라서, 조사표에 있는 번호가 뒤이어 읽히는지 잠깐 기다린다.
    if (isNew) later.push({ it, box, hit, clash, at: performance.now() + (hit.length > 1 ? 0 : 1500) });
    return;
  }
  const isNew = !p.name && !asked.has(p.id);
  add(box.w, '바코드', p.id, box.key, isNew ? ', 처음 보는 품목이에요' : odd);
  if (isNew) askName(p.id, box.w);
}
// 같은 라벨의 다른 상품 번호가 뒤이어 읽히면 품목을 다시 확인한다.
function linkMore(box) {
  const it = book.items.filter((i) => i.key === box.key).pop();
  if (!it || it.set || it.seen >= box.codes.length || box.codes.length < 2) return;
  it.seen = box.codes.length;
  const { pid, hit, clash } = Sheet.place(rows(), book, box, list);
  const last = book.items[book.items.length - 1] === it;
  if (hit.length > 1) {
    it.pid = null;
    if (!later.some((q) => q.it === it && q.hit.length > 1)) later = [...later.filter((q) => q.it !== it), { it, box, hit, clash, at: 0 }];
  } else {
    const was = trTwin(it);
    it.pid = pid;
    if (was && was === Sheet.rowOf(rows(), book.product(pid))) { tip('TR 상품으로 바꿔 넣었어요', 'ok'); tipHold = performance.now() + 2000; }
  }
  if (last) book.current = it.pid;
  save(); render($('plus').textContent);
}
function askDuplicate(box) {
  popup('이미 찍은 바코드예요', `${format(box.w)} kg, 아직 더하지 않았어요. 바코드가 똑같은 다른 상품일 때만 더해주세요.`, [
    ['같은 거예요 (더하지 않기)'],
    [`다른 거예요 (+${format(box.w)})`, () => addBox(box)],
  ]);
}

/* ---------- 카메라 ---------- */
const video = $('video'), canvas = document.createElement('canvas'), ctx = canvas.getContext('2d', { willReadFrequently: true });
let good = false; // 방금 바코드를 읽은 방법은 한 번 더 써서 두 번째 확인을 빨리 끝낸다
let stream = null, worker = null, ready = false, waiting = false, n = 0, opening = false, sentAt = 0;
// 배터리: 카메라는 찍는 동안만 켠다. 다른 화면을 열거나 30초 동안 새로 읽은 것이 없으면 끈다.
const IDLE = 30000;
let used = 0, fromScan = false, back = false, lock = null; // fromScan: 찍어서 열린 창인지, back: 그 창을 닫으면 카메라를 다시 켤지
const pageOpen = () => [...document.querySelectorAll('.page')].some((p) => !p.hidden);
document.addEventListener('pointerdown', () => { used = performance.now(); });
const stat = { reads: 0, ms: 0, last: '', err: '' };

function startWorker() {
  if (worker) return;
  worker = new Worker('decode-worker.js');
  worker.onmessage = ({ data }) => {
    if (data.ready) { ready = true; return; }
    if (data.fatal) return workerFailed(data.fatal);
    waiting = false;
    stat.reads++; stat.ms = data.ms; stat.err = data.error || '';
    if (data.texts.length) stat.last = data.texts.join('\n');
    good = data.texts.some((t) => BoxWeight.parseBarcode(t) || (sheet && !goods && Sheet.gtin(t))) && !tracker.held;
    if (stream) onTexts(data.texts);
  };
  worker.onerror = (e) => workerFailed(e.message);
}
function workerFailed(msg) {
  stat.err = String(msg);
  if (worker) worker.terminate();
  worker = null; ready = waiting = false;
  stopCamera('바코드 읽기를 준비하지 못했어요. 인터넷 연결을 확인하고 다시 눌러주세요.');
}
async function startCamera(again = false) { // again: 찍어서 열린 창을 닫고 이어서 찍는 경우
  if (stream || opening) return;
  opening = true; back = false;
  if (!again) { goods = null; initAudio(); say('스캔을 시작할게요'); }
  startWorker(); // 누른 순간 말해야 이후 음성이 막히지 않음
  try {
    if (!navigator.mediaDevices) throw Object.assign(new Error(), { name: 'Insecure' });
    const s = await navigator.mediaDevices.getUserMedia({
      audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
    });
    stream = s;
    video.srcObject = s;
    await video.play();
    const track = s.getVideoTracks()[0];
    track.onended = () => stopCamera('카메라가 꺼졌어요. 다시 눌러주세요.');
    const caps = track.getCapabilities ? track.getCapabilities() : {};
    $('torch').hidden = !caps.torch;
    $('torch').textContent = '조명 켜기';
    $('start').hidden = true; $('camOff').hidden = false;
    resumeScan(); used = performance.now();
    if (!again) tip('바코드 양끝이 다 보이게 비춰주세요');
    if (navigator.wakeLock) navigator.wakeLock.request('screen').then((l) => { if (stream === s) lock = l; else l.release(); }).catch(() => {});
    if (document.hidden) stopCamera('잠시 멈췄어요. 합계는 그대로 있어요.');
  } catch (e) {
    stat.err = e.name + ' ' + e.message;
    stopCamera({
      NotAllowedError: '카메라 사용이 막혀 있어요. 주소창의 설정에서 카메라를 허용한 뒤 다시 눌러주세요.',
      NotFoundError: '카메라를 찾지 못했어요.',
      Insecure: '이 주소에서는 카메라를 쓸 수 없어요. https로 시작하는 주소로 열어주세요.',
    }[e.name] || '카메라를 켜지 못했어요. 다시 눌러주세요.');
  }
  opening = false;
}
function stopCamera(msg) {
  if (stream) stream.getTracks().forEach((t) => { t.onended = null; t.stop(); });
  stream = null; video.srcObject = null; tracker.pending = null;
  if (lock) lock.release().catch(() => {}); // 화면이 다시 저절로 꺼질 수 있게 한다
  lock = null; torchOn = back = false;
  $('torch').hidden = $('camOff').hidden = true;
  delete $('startMsg').dataset.first;
  $('startMsg').textContent = msg;
  $('startBtn').textContent = '스캔 시작';
  $('start').hidden = false;
}
$('startBtn').onclick = () => startCamera();
$('camOff').onclick = () => stopCamera('카메라를 껐어요. 찍을 때 다시 눌러주세요.');
let torchOn = false;
$('torch').onclick = async () => {
  try {
    await stream.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: !torchOn }] });
    torchOn = !torchOn;
    $('torch').textContent = torchOn ? '조명 끄기' : '조명 켜기';
  } catch (e) { $('torch').hidden = true; }
};
document.addEventListener('visibilitychange', () => {
  if (document.hidden && stream) { stopCamera('잠시 멈췄어요. 합계는 그대로 있어요.'); }
});

// 네모 근처를 읽는다. 바코드 끝이 조금만 잘려도 못 읽으므로 좌우는 보이는 화면 전체, 위아래는 네모보다 조금 넓게 쓴다.
// 세로 바코드용(turned)은 보이는 화면 전체를 90도 돌려서 읽고, keep으로 네모 안의 것만 받는다.
function grab(turned) {
  const v = video.getBoundingClientRect(), f = $('frame').getBoundingClientRect();
  const vw = video.videoWidth, vh = video.videoHeight;
  const s = Math.max(v.width / vw, v.height / vh); // object-fit: cover 배율
  const ox = (vw - v.width / s) / 2, oy = (vh - v.height / s) / 2;
  const top = Math.max(v.top, f.top - f.height * 0.1), bottom = Math.min(v.bottom, f.bottom + f.height * 0.1);
  const x = Math.max(0, ox), w = Math.min(vw - x, v.width / s);
  if (turned) {
    const y = Math.max(0, oy), h = Math.min(vh - y, v.height / s), k = Math.min(2, 1800 / h); // 세로 바코드는 작게 잡히므로 더 키운다
    canvas.width = Math.round(h * k); canvas.height = Math.round(w * k);
    ctx.setTransform(0, -1, 1, 0, 0, canvas.height); // 왼쪽으로 90도
    ctx.drawImage(video, x, y, w, h, 0, 0, w * k, h * k);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    return { img: ctx.getImageData(0, 0, canvas.width, canvas.height), keep: [(top - v.top) / s * k, (bottom - v.top) / s * k] };
  }
  const y = Math.max(0, oy + (top - v.top) / s), h = Math.min(vh - y, (bottom - top) / s);
  const k = Math.min(2, 1300 / w); // 바코드 선이 충분히 굵어지도록 크기를 맞춤
  canvas.width = Math.round(w * k); canvas.height = Math.round(h * k);
  ctx.drawImage(video, x, y, w, h, 0, 0, canvas.width, canvas.height);
  return { img: ctx.getImageData(0, 0, canvas.width, canvas.height) };
}
setInterval(() => {
  if (!$('diag').hidden) $('diag').textContent = `${VERSION}\n영상 ${video.videoWidth}x${video.videoHeight} 자른 크기 ${canvas.width}x${canvas.height}\n읽기 ${stat.reads}회, ${stat.ms}ms\n${stat.last}\n${stat.err}`;
  const now = performance.now();
  if (waiting && now - sentAt > 8000) return workerFailed('읽기 응답 없음');
  if (stream && !opening && pageOpen()) {
    const again = fromScan;
    stopCamera('배터리를 아끼려고 카메라를 껐어요. 찍을 때 눌러주세요.');
    back = again; fromScan = false;
  } else if (stream && !opening && now - used > IDLE) stopCamera('30초 동안 찍지 않아서 카메라를 껐어요. 찍을 때 눌러주세요.');
  else if (back && !busy() && !document.hidden) startCamera(true);
  if (!stream || !ready || waiting || busy() || !video.videoWidth) return;
  if (!good) n++;
  const { img, keep } = grab(n % 3 === 2); // 세 번에 한 번은 세로 바코드를 찾는다
  waiting = true; sentAt = now;
  worker.postMessage({ img, keep, n: n % 3 === 2 ? (n - 2) / 3 : n - Math.floor(n / 3) }, [img.data.buffer]);
}, 60);

/* ---------- 조사표 화면 ---------- */
const LOOSE = '연결 필요';
const ALL = '전체';
let cat = '', sub = ALL, onlyBlank = ''; // onlyBlank: 'shop'이나 'back'이면 그 칸이 빈 상품만 본다
// 분류 버튼 한 줄을 그린다. names: [이름, 보여줄 글자, 색]
function drawTabs(box, names, now, pick) {
  box.hidden = !names.length;
  box.textContent = '';
  for (const [n, label = n, cls = ''] of names) {
    const b = el('button', n === now ? 'on' : cls, label);
    b.onclick = () => pick(n);
    box.append(b);
  }
  showTab(box);
}
// 둘째 줄(수입육의 미국산, 호주산 등). 없는 분류면 전체로 돌린다.
function drawSubs(box, list, tab, now, pick) {
  const names = Sheet.subs(list, tab);
  if (!names.includes(now)) now = ALL;
  drawTabs(box, names.length ? [[ALL], ...names.map((n) => [n])] : [], now, pick);
  return now;
}
const inTab = (r, tab, sub) => { const g = Sheet.group(r); return g.tab === tab && (sub === ALL || g.sub === sub); };
// 냉동 탭에는 여러 분류가 섞이므로 순번 앞에 원래 분류를 붙인다.
const unitLine = (r) => `${r.code} · ${r.unit === 'KG' ? 'kg' : Sheet.packOf(r) > 1 ? `1박스 ${r.pack}개` : '낱개'} · 전산 ${r.stock}`;
const lineName = (r) => `${Sheet.group(r).tab === r.cat ? '' : r.cat + ' '}${r.no}. ${r.name}`;
function renderSheet() {
  $('noSheet').hidden = !!sheet; $('hasSheet').hidden = !sheet; $('openList2').hidden = !!sheet;
  if (!sheet) return;
  const { cells, loose, lost } = Sheet.fill(sheet.rows, book), names = Sheet.tabs(sheet.rows), need = loose.length + lost.length;
  const open = sheet.rows.filter((r) => !r.auto), blank = (r) => cells.get(r.id)[onlyBlank] === null;
  const live = nowRow();
  if (cat === LOOSE ? !need : !names.includes(cat)) cat = names[0];
  $('sheetInfo').textContent = sheet.date.replace(/^\d+-0?(\d+)-0?(\d+)$/, '$1월 $2일');
  for (const [id, loc] of [['blankShop', 'shop'], ['blankBack', 'back']]) {
    const n = open.filter((r) => cells.get(r.id)[loc] === null).length, b = $(id);
    b.textContent = n ? `${Sheet.LOCS[loc]} 빈칸 ${n}` : `${Sheet.LOCS[loc]} 완료`;
    b.className = `glass ${loc}` + (onlyBlank === loc ? ' on' : '') + (n ? '' : ' done');
    b.setAttribute('aria-pressed', onlyBlank === loc);
  }
  const pick = (n, m = ALL) => { cat = n; sub = m; renderSheet(); $('rows').scrollTop = 0; };
  drawTabs($('cats'), [...(need ? [[LOOSE, `${LOOSE} ${need}`, 'need']] : []), ...names.map((n) => [n])], cat, (n) => pick(n));
  sub = drawSubs($('subs'), sheet.rows, cat, sub, (m) => pick(cat, m));
  const box = $('rows'), top = box.scrollTop;
  box.textContent = '';
  if (cat === LOOSE) for (const x of lost) { // 새 조사표에 없는 상품에 적어둔 개수
    const card = el('div', 'glass line'), name = el('button', 'name', x.name), row = el('div', 'row'), move = el('button', 'cell'), del = el('button', 'cell del');
    name.append(el('span', '', `${Sheet.lostText(x)}${x.memo ? ' · ' + x.memo : ''}`), el('span', 'warn', '지금 조사표에 없는 상품이에요'));
    name.disabled = true;
    move.append(el('span', '', '다른 상품으로 옮기기')); del.append(el('span', '', '지우기'));
    move.onclick = () => pickGoods((r) => moveLost(x, r));
    del.onclick = () => popup('이 기록을 지울까요?', `${x.name}\n${Sheet.lostText(x)}`, [['그대로 두기'], ['지우기', () => { dropLost(x); refresh(); }]]);
    row.append(move, del); card.append(name, row); box.append(card);
  }
  if (cat === LOOSE) for (const g of loose) {
    const card = el('div', 'glass line'), name = el('button', 'name', g.name), row = el('div', 'row'), b = el('button', 'cell');
    name.append(el('span', '', `${countText(g.items)} · ${format(g.sum)} kg${g.memo ? ' · ' + g.memo : ''}`));
    name.onclick = () => openItem(g.pid);
    b.append(el('span', '', '조사표에서 고르기'));
    b.onclick = () => pickRow((r) => link(g.pid, r));
    row.append(b); card.append(name, row); box.append(card);
  } else for (const r of sheet.rows) {
    if (!inTab(r, cat, sub) || (onlyBlank && (r.auto || !blank(r)))) continue;
    const c = cells.get(r.id), card = el('div', 'glass line'), name = el('button', 'name', lineName(r)), row = el('div', 'row');
    card.id = 'line-' + r.id;
    if (r === live) { card.classList.add('now'); name.prepend(el('span', 'tag', '지금 세는 상품')); }
    name.append(el('span', '', unitLine(r)), el('span', '', Sheet.barText(r)));
    if (c.memo) name.append(el('span', 'memo', '메모: ' + c.memo));
    const before = lastTime(r);
    if (before) name.append(el('span', 'before', before));
    name.onclick = () => (Sheet.usable(r) && c.pids.length ? openItem(c.pids[0]) : popup('메모', r.name, [
      ['저장', () => { book.setNote(r.id, $('popI').value); save(); render(); renderSheet(); }], ['그만두기'],
    ], true, book.notes[r.id] || ''));
    for (const loc in Sheet.LOCS) {
      const v = r.auto ? '자동' : c[loc] === null ? '' : r.unit === 'KG' ? format(c[loc]) : String(c[loc]), b = el('button', `cell ${loc}` + (v && !r.auto ? ' full' : ''));
      b.append(el('span', '', Sheet.LOCS[loc]), el('b', '', v));
      b.disabled = r.auto;
      b.onclick = () => (r.unit === 'EA' ? beginCount(r, loc) : openCell(r, loc, c));
      row.append(b);
    }
    card.append(name, row); box.append(card);
  }
  if (!box.firstChild) box.append(el('p', 'hint', '빈칸이 없어요.'));
  box.scrollTop = top;
}
// 한 칸의 중량을 통째로 지운다. 되돌릴 수 없으므로 한 번 더 확인한다.
function clearCell(r, loc) {
  const its = cellItems(r, loc);
  popup('이 칸을 비울까요?', `${r.name} · ${Sheet.LOCS[loc]}\n${its.length}${COUNT[loc]}, ${format(sumOf(its))} kg이 합계에서 빠지고 빈칸이 돼요.`, [
    ['그대로 두기'],
    ['비우기', () => { for (const it of its) book.remove(it); justAdded = false; book.setCount(r.id, loc, null); save(); render(); refresh(); toast('칸을 비웠어요'); }],
  ]);
}
const cellItems = (r, loc) => book.inCell(loc, (p) => Sheet.rowOf(rows(), p) === r);
function dropLost(x) { delete book.counts[x.id]; delete book.notes[x.id]; delete book.names[x.id]; justAdded = false; book.countUndo = null; save(); render(); }
function moveLost(x, r) {
  const c = book.counts[r.id] || {}, full = Object.keys(Sheet.LOCS).filter((l) => x[l] !== null && Number.isInteger(c[l]));
  if (full.length) return popup('이미 적은 칸이 있어요', `${r.name} ${full.map((l) => `${Sheet.LOCS[l]} ${c[l]}개`).join(' · ')}\n덮어쓰지 않았어요. 그 칸에서 직접 고쳐주세요.`, [['알겠어요']]);
  for (const l in Sheet.LOCS) if (x[l] !== null) book.setCount(r.id, l, x[l]);
  if (x.memo) book.setNote(r.id, [book.notes[r.id], x.memo].filter(Boolean).join(' / '));
  dropLost(x); refresh(); toast('옮겼어요');
}
function openCell(r, loc, c) {
  const again = () => { save(); render(); renderSheet(); }, n = c.boxes[loc];
  const text = n ? `${n}${COUNT[loc]}, ${format(c[loc])} kg` : c[loc] === 0 ? '0으로 적었어요.' : '아직 비어 있어요. 0도 적어야 센 것으로 표시돼요.';
  popup(`${r.name} · ${Sheet.LOCS[loc]}`, text, [
    ['중량 직접 더하기', () => { const pid = Sheet.productFor(rows(), book, r); save(); openPad(null, pid, loc); }],
    ...(n ? [['지우고 새로 적기', () => {
      const pid = Sheet.productFor(rows(), book, r); save();
      openPad(null, pid, loc); replacing = cellItems(r, loc); drawPad(); // 저장을 눌러야 앞의 중량이 지워진다
    }]] : []),
    ...(n ? [['이 칸 비우기', () => clearCell(r, loc)]] : []),
    ...(n ? [['숫자 복사', () => copy(plain(c[loc]), `${plain(c[loc])} 복사했어요`)]] : []),
    ...(n ? [['하나씩 보기·수정', () => (c.pids.length > 1 ? $('openList').onclick() : openItem(c.pids[0]))]] : []),
    ...(!n && c[loc] === null ? [['없음 (0)으로 적기', () => { book.setCount(r.id, loc, 0); again(); }]] : []),
    ...(!n && c[loc] === 0 ? [['0 지우기', () => { book.setCount(r.id, loc, null); again(); }]] : []),
    ['닫기'],
  ]);
}
// 지금 분류에 빈칸이 없으면 빈칸이 있는 첫 분류로 간다.
function showBlank(loc) {
  onlyBlank = loc; sub = ALL;
  const cells = Sheet.fill(rows(), book).cells, left = rows().filter((r) => !r.auto && cells.get(r.id)[loc] === null);
  if (left.length && !left.some((r) => Sheet.group(r).tab === cat)) cat = Sheet.group(left[0]).tab;
  renderSheet(); $('rows').scrollTop = 0;
}
for (const [id, loc] of [['blankShop', 'shop'], ['blankBack', 'back']]) $(id).onclick = () => { if (onlyBlank === loc) { onlyBlank = ''; renderSheet(); } else showBlank(loc); };

/* ---------- 조사표 넣기 ---------- */
const toText = (u8) => { let s = ''; for (let i = 0; i < u8.length; i += 8192) s += String.fromCharCode(...u8.subarray(i, i + 8192)); return btoa(s); };
const toBytes = (t) => Uint8Array.from(atob(t), (c) => c.charCodeAt(0));
document.querySelectorAll('[data-import]').forEach((b) => (b.onclick = () => { $('file').value = ''; $('file').click(); }));
$('openFiles').onclick = () => popup('무엇을 넣을까요?', list ? `상품 목록: 바코드 ${list.bars}개 (${list.day}에 넣음)` : '상품 목록은 조사표에 없는 바코드를 찾을 때 써요. 한 번만 넣으면 돼요.', [
  ['새 조사표 PDF', () => { $('file').value = ''; $('file').click(); }],
  [list ? '상품 목록 엑셀 바꾸기' : '상품 목록 엑셀', () => { $('goodsFile').value = ''; $('goodsFile').click(); }],
  ...(list ? [['상품 목록 지우기', () => popup('상품 목록을 지울까요?', '조사표와 적은 기록은 그대로 있어요.', [['그대로 두기'], ['지우기', () => { list = null; localStorage.removeItem(GOODS); toast('상품 목록을 지웠어요'); }]])]] : []),
  ['닫기'],
]);
$('goodsFile').onchange = async () => {
  const f = $('goodsFile').files[0];
  if (!f) return;
  popup('상품 목록을 읽는 중이에요', '잠시만 기다려주세요.', []);
  try {
    const made = await Goods.read(new Uint8Array(await f.arrayBuffer()));
    made.day = Archive.day(Date.now());
    localStorage.setItem(GOODS, JSON.stringify(made));
    list = made;
  } catch (e) {
    stat.err = String(e);
    return popup('상품 목록을 넣지 못했어요', e.name === 'SheetError' ? e.message + '.' : e.name === 'QuotaExceededError' ? '폰 저장 공간이 부족해요.' : '파일을 읽지 못했어요. 아이폰 iOS 16.4 이상인지 확인해 주세요.', [['알겠어요']]);
  }
  const have = new Set(rows().filter(Sheet.usable).map((r) => r.bar.slice(0, 6))), more = Object.keys(list.map).filter((c) => !have.has(c)).map((c) => Sheet.known(rows(), list, [c])).filter((k) => k.rows.length), sure = more.filter((k) => k.sure).length;
  popup('상품 목록을 넣었어요', `상품 ${list.items}개, 바코드 ${list.bars}개예요.` + (sheet ? `\n지금 조사표에서 못 찾던 바코드 ${more.length}개를 더 찾을 수 있어요. ${sure}개는 바로 넣고, 이름이 조금 다른 ${more.length - sure}개는 처음에 한 번 물어봐요.` : '') + (list.twice ? `\n두 상품에 겹친 번호 ${list.twice}개는 뺐어요.` : ''), [['알겠어요']]);
};
$('file').onchange = async () => {
  const f = $('file').files[0];
  if (!f) return;
  popup('조사표를 읽는 중이에요', '잠시만 기다려주세요.', []);
  let made;
  try {
    const bytes = new Uint8Array(await f.arrayBuffer());
    made = await Sheet.readAny(bytes);
    if (made.kind === 'result') return gotResult(made, liveCheck());
    delete made.kind; made.pdf = toText(bytes);
  } catch (e) {
    stat.err = String(e);
    return popup('조사표를 읽지 못했어요', e.name === 'SheetError' ? e.message + '. 지금 조사표와 기록은 그대로 있어요.' : '파일이 PDF가 맞는지, 인터넷이 연결됐는지 확인하고 다시 넣어주세요.', [['알겠어요']]);
  }
  const use = () => {
    try { localStorage.setItem(SHEET, JSON.stringify(made)); }
    catch (e) { return popup('저장 공간이 부족해요', '조사표를 폰에 저장하지 못했어요. 지금 기록은 그대로 있어요.', [['알겠어요']]); }
    const lost = Sheet.carry(book, rows(), made.rows);
    sheet = made; cat = ''; onlyBlank = '';
    if (book.countRow && !countNow()) book.startNext(); // 새 조사표에 없는 상품이면 다음 상품부터
    save(); render(); renderSheet(); loadPrev();
    toast(`상품 ${made.rows.length}개를 넣었어요`);
    if (lost) popup('새 조사표에 없는 상품이 있어요', `개수나 메모를 적어둔 상품 ${lost}개가 새 조사표에 없어요. 지우지 않고 조사표의 ‘${LOOSE}’에 모아뒀어요.`, [['알겠어요']]);
  };
  if (book.empty()) { hidePop(); return use(); }
  popup('지금까지 적은 기록은 어떻게 할까요?', `새 조사표: ${made.date}, 상품 ${made.rows.length}개\n지금 기록: ${countText(book.items)}, ${format(book.total())} kg`, [
    ['그대로 두고 이어서 하기', use],
    ['저장하고 새로 시작', () => afterKeep(() => { freshRun(); use(); })],
    ['그만두기'],
  ]);
};

/* ---------- 파일 만들기와 보내기 ---------- */
/* 마감 점검: 파일을 만들기 전에 다시 볼 것을 모아 보여준다. '0으로 적기'와 눈으로 센 박스 수 말고는 기록을 바꾸지 않는다 */
const CLOSE = { loose: '연결 필요', blank: '빈칸', gap: '큰 차이', look: '재확인', box: '박스 수' };
const CLOSE_NOTE = {
  loose: '조사표에 연결 안 된 기록이에요. PDF에는 안 들어가요.',
  blank: '아직 안 센 칸이에요. 세어보니 없으면 0을 적어주세요.',
  gap: '전산재고와 많이 다른 상품이에요. 다시 세어보고 맞으면 확인을 눌러주세요.',
  look: '손으로 적었거나, 두 번 더했거나, 칸이 바뀐 것 같은 기록이에요.',
  box: '눈으로 센 후방 박스 수를 적으면 앱이 찍은 수와 비교해요.',
};
let closeTab = '';
$('export').onclick = () => { closeTab = ''; renderClosing(); $('closes').scrollTop = 0; $('closing').hidden = false; };
function toSheet(go) { go(); closePage($('closing')); renderSheet(); }
function renderClosing() {
  const v = Sheet.review(rows(), book), box = $('closes'), top = box.scrollTop;
  const has = Object.keys(CLOSE).filter((k) => k !== 'loose' || v.left.loose);
  if (!has.includes(closeTab)) closeTab = has.find((k) => v.left[k]) || 'box';
  drawCloseHead(v, has);
  box.textContent = '';
  if (closeTab === 'loose') {
    for (const g of v.loose) closeCard(box, g.name, '', [`${g.count}개 · ${format(g.sum)} kg`]);
    for (const x of v.lost) closeCard(box, x.name, '', [Sheet.lostText(x)]);
    const b = el('button', 'btn glass solo', '조사표에서 연결하기');
    b.onclick = () => toSheet(() => { onlyBlank = ''; cat = LOOSE; });
    box.append(b);
  }
  if (closeTab === 'blank') for (const d of v.blank) {
    const r = d.row, both = d.shop === null && d.back === null, name = both ? '매장·후방' : d.shop === null ? '매장' : '후방';
    const card = closeCard(box, lineName(r), `${name} 빈칸`, [`전산 ${d.stock === null ? r.stock : amount(r, d.stock)}`, ...(both ? [] : [d.shop === null ? `후방 ${amount(r, d.back)}` : `매장 ${amount(r, d.shop)}`])], 'warn');
    closeButtons(card, r, `${both ? '둘 다 ' : ''}0으로 적기`, () => zeroBlank(d, name));
  }
  const sorted = (l) => [...l.filter((x) => !Sheet.checked(book, x)), ...l.filter((x) => Sheet.checked(book, x))]; // 확인한 것은 아래로
  if (closeTab === 'gap') for (const d of sorted(v.gap)) {
    const r = d.row, lines = [`전산 ${amount(r, d.stock)} · 실물 ${amount(r, d.real)}`, `매장 ${amount(r, d.shop)} · 후방 ${amount(r, d.back)}`];
    if (d.boxes) lines.push(`후방 박스로 약 ${d.boxes}개 크기`);
    if (d.stock < 0) lines.push('전산재고가 이미 마이너스예요');
    const card = closeCard(box, lineName(r), d.zero ? '0으로 적었는데 전산에 있음' : `${amount(r, Math.abs(d.diff))} ${d.diff < 0 ? '모자람' : '많음'}`, lines, d.diff < 0 ? 'less' : 'more');
    checkButtons(card, d);
  }
  if (closeTab === 'look') for (const x of sorted(v.look)) {
    const unit = COUNT[x.loc], lines = [];
    const few = (l) => l.slice(0, 6).map((i) => format(i.w)).join(', ') + (l.length > 6 ? ` 외 ${l.length - 6}개` : '');
    if (x.hand.length) lines.push(`손으로 적음 ${x.hand.length}${unit}: ${few(x.hand)} kg`);
    if (x.twice.length) lines.push(x.twice.length > 1 ? `바코드가 같은 기록 ${x.twice.length}개: ${few(x.twice)} kg` : `같은 바코드가 다른 칸이나 상품에도 있음: ${few(x.twice)} kg`);
    if (x.odd.length) lines.push(x.loc === 'back' ? `매장 팩 라벨인데 후방에 넣음: ${few(x.odd)} kg` : `박스 라벨인데 매장에 넣음: ${few(x.odd)} kg`);
    checkButtons(closeCard(box, lineName(x.row), Sheet.LOCS[x.loc], lines, x.loc), x);
  }
  if (closeTab === 'box') for (const b of v.box) eyeCard(box, b);
  if (!box.firstChild) box.append(el('p', '', closeTab === 'box' ? '후방에 찍은 박스가 아직 없어요.' : '여기는 확인할 것이 없어요.'));
  box.scrollTop = top;
}
function drawCloseHead(v, has) {
  $('closeTabs').textContent = '';
  for (const k of has) {
    const b = el('button', k === closeTab ? 'on' : v.left[k] ? 'need' : '', v.left[k] ? `${CLOSE[k]} ${v.left[k]}` : CLOSE[k] + (k === 'box' && !v.box.some((x) => x.eye !== null) ? '' : ' ✓'));
    b.onclick = () => { closeTab = k; renderClosing(); $('closes').scrollTop = 0; };
    $('closeTabs').append(b);
  }
  showTab($('closeTabs'));
  const seen = v.box.filter((x) => x.eye !== null).length;
  $('closeNote').textContent = CLOSE_NOTE[closeTab] + (closeTab === 'box' && v.box.length ? `\n상품 ${v.box.length}개 중 ${seen}개 비교함` : '');
  $('closeMake').textContent = v.total ? `파일 만들기 (확인할 것 ${v.total}개)` : '파일 만들기';
  $('closeMake').className = 'btn solo ' + (v.total ? 'glass' : 'primary');
}
const amount = (r, v) => (v < 0 ? '−' : '') + show(r, Math.abs(v)) + (r.unit === 'KG' ? ' kg' : '');
function closeCard(box, name, head, lines, kind = '') {
  const card = el('div', 'glass gap');
  card.append(el('b', '', name));
  if (head) card.append(el('strong', kind, head));
  for (const t of lines) card.append(el('span', '', t));
  box.append(card);
  return card;
}
function closeButtons(card, r, text, fn, on = false) {
  const row = el('div', 'row'), go = el('button', '', '조사표 보기'), ok = el('button', on ? 'on' : '', text);
  go.onclick = () => { toSheet(() => goGroup(r)); toLine(r); };
  ok.onclick = fn;
  row.append(go, ok); card.append(row);
}
function checkButtons(card, x) {
  const on = Sheet.checked(book, x);
  if (on) card.classList.add('done');
  closeButtons(card, x.row, on ? '✓ 확인함' : '확인했어요', () => { if (on) delete book.checks[x.key]; else book.checks[x.key] = x.sig; save(); renderClosing(); }, on);
}
// 안 센 칸에 0을 적는다. 전산에 남아 있는 상품은 한 번 더 묻는다.
function zeroBlank(d, name) {
  const r = d.row, put = () => {
    const now = Sheet.fill(rows(), book).cells.get(r.id);
    for (const l in Sheet.LOCS) if (now[l] === null) book.setCount(r.id, l, 0);
    book.countUndo = null; justAdded = false; save(); render(); renderClosing(); toast(`${name} 칸에 0을 적었어요`);
  };
  if (d.stock === 0 || d.real > 0) return put();
  popup('정말 하나도 없나요?', `${r.name}\n전산에는 ${d.stock === null ? r.stock : amount(r, d.stock)} 있어요. 직접 보고 없을 때만 0을 적어주세요.`, [['다시 세어볼게요'], ['없어요, 0으로 적기', put]]);
}
// 눈으로 센 수를 적기 전에는 앱의 숫자를 보여주지 않는다. 먼저 보면 그 숫자에 맞춰 세게 된다.
function eyeCard(box, { row }) {
  const card = el('div', 'glass gap eye'), name = el('b', '', lineName(row)), i = el('input'), out = el('div', 'result');
  i.type = 'text'; i.inputMode = 'numeric'; i.maxLength = 3; i.autocomplete = 'off'; i.enterKeyHint = 'done'; i.placeholder = '박스 수'; i.setAttribute('aria-label', `${row.name} 눈으로 센 박스 수`);
  const draw = () => { // 다른 칸을 누르는 중에 목록을 새로 그리면 그 누름이 사라지므로 이 상품만 고쳐 그린다
    const v = Sheet.review(rows(), book), b = v.box.find((x) => x.row === row) || { app: 0, eye: null, back: 0 };
    i.value = b.eye === null ? '' : String(b.eye);
    out.textContent = '';
    if (b.eye !== null) {
      const d = b.app - b.eye;
      out.append(el('strong', d ? 'warn' : '', !d ? `맞음 · ${b.app}박스` : d < 0 ? `앱이 ${-d}박스 적어요` : `앱이 ${d}박스 많아요`));
      if (d) {
        out.append(el('span', '', `앱 ${b.app}박스 (${format(b.back || 0)} kg) · 눈으로 ${b.eye}박스`), el('span', '', d < 0 ? '안 찍은 박스가 있거나, 여러 박스를 하나로 적었을 수 있어요.' : '두 번 찍었거나 다른 상품의 박스가 섞였을 수 있어요.'));
        const go = el('button', '', '조사표 보기');
        go.onclick = () => { toSheet(() => goGroup(row)); toLine(row); };
        out.append(go);
      }
    }
    return v;
  };
  i.oninput = () => {
    i.value = i.value.replace(/\D/g, '');
    if (i.value) book.eyes[row.id] = Number(i.value); else delete book.eyes[row.id];
    save();
  };
  i.onchange = () => { const v = draw(); drawCloseHead(v, Object.keys(CLOSE).filter((k) => k !== 'loose' || v.left.loose)); };
  i.onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) i.blur(); };
  const line = el('div', 'row'); line.append(name, i);
  card.append(line, out); box.append(card); draw();
}
$('closeMake').onclick = () => {
  const v = Sheet.review(rows(), book), n = v.left, warn = [];
  if (v.loose.length) warn.push(`조사표에 연결 안 된 기록이 ${v.loose.reduce((a, g) => a + g.count, 0)}개(${format(v.loose.reduce((a, g) => a + g.sum, 0))} kg) 있어요. PDF에는 안 들어가고 엑셀의 둘째 장에만 들어가요.`);
  if (v.lost.length) warn.push(`새 조사표에 없는 상품이 ${v.lost.length}개 있어요. PDF에는 안 들어가고 엑셀의 둘째 장에만 들어가요.`);
  if (n.blank) warn.push(`빈칸이 있는 상품: ${n.blank}개. 빈칸은 빈 채로 나가요.`);
  if (n.box) warn.push(`박스 수가 안 맞는 상품: ${n.box}개`);
  if (n.gap) warn.push(`전산과 차이가 커서 다시 볼 상품: ${n.gap}개`);
  if (n.look) warn.push(`손으로 적은 것 등 다시 볼 기록: ${n.look}개`);
  if (!warn.length) return build(sheet, book, run.id);
  popup('아직 확인할 것이 있어요', warn.join('\n'), [
    ['돌아가서 확인하기', () => { closeTab = Object.keys(CLOSE).find((k) => n[k]); renderClosing(); }],
    ['이대로 파일 만들기', () => build(sheet, book, run.id)],
  ]);
};
// 이 재고조사 하나만 담은 백업 파일. 만들지 못해도 PDF와 엑셀은 보낼 수 있게 null을 돌려준다.
async function backupOne(id) {
  try {
    if (id === run.id) await keep();
    const rec = await Archive.get(id), s = rec && rec.sheetId ? await Archive.sheet(rec.sheetId) : null;
    if (!rec || !s) return null;
    return new File([Archive.pack([rec], [s], Date.now())], `재고조사백업_${rec.date}.json`, { type: 'application/json' });
  } catch (e) { stat.err = String(e); return null; }
}
async function build(sheet, book, id) { // 지금 기록과 지난 기록에 함께 쓴다
  popup('파일을 만드는 중이에요', '잠시만 기다려주세요.', []);
  try {
    const filled = Sheet.fill(sheet.rows, book), name = `재고조사표_${sheet.date}`;
    const pdf = await Sheet.toPdf(toBytes(sheet.pdf), sheet.rows, filled);
    ready2send([
      new File([pdf], name + '.pdf', { type: 'application/pdf' }),
      new File([Sheet.toXlsx(sheet.rows, filled)], name + '.xlsx', { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }),
    ], await backupOne(id));
  } catch (e) {
    stat.err = String(e);
    popup('파일을 만들지 못했어요', e.name === 'SheetError' ? e.message : '인터넷 연결을 확인하고 다시 눌러주세요. 적은 기록은 그대로 있어요.', [['알겠어요']]);
  }
}
// 아이폰은 버튼을 누른 순간에만 공유 창을 열 수 있어서, 파일을 다 만든 뒤 버튼을 보여준다.
function download(f) {
  const a = el('a'), url = URL.createObjectURL(f);
  a.href = url; a.download = f.name;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
function ready2send(files, backup) {
  const again = () => ready2send(files, backup);
  const can = (list) => !!navigator.canShare && navigator.canShare({ files: list }), all = backup ? [...files, backup] : files;
  const send = (list) => () => navigator.share({ files: list, title: files[0].name.replace('.pdf', '') }).then(again, (e) => {
    again();
    if (e.name !== 'AbortError') toast('공유 창을 열지 못했어요');
  });
  const share = can(files), together = backup && can(all);
  const pdfOnly = !share && can([files[0]]); // 안드로이드 크롬은 PDF만 바로 보낼 수 있다
  const note = pdfOnly ? `이 폰에서는 PDF만 바로 보낼 수 있어요. ${backup ? '엑셀과 백업 파일은' : '엑셀은'} ‘이 폰에 저장하기’로 저장한 뒤 메일에 첨부해 주세요.${backup ? '' : '\n백업 파일은 만들지 못했어요. 지난 기록에서 백업을 만들어 주세요.'}`
    : !backup ? '백업 파일은 만들지 못했어요. 지난 기록에서 백업을 만들어 주세요.'
    : together ? '백업 파일은 기록이 사라졌을 때 되살리는 파일이에요. 내 메일로 보낼 때 함께 보내고, 다른 사람에게는 PDF와 엑셀만 보내세요.'
      : '백업 파일은 이 폰에서 함께 보낼 수 없어요. ‘이 폰에 저장하기’에서 따로 저장해 주세요.';
  popup('파일이 준비됐어요', `${(together || pdfOnly ? all : files).map((f) => f.name).join('\n')}\n\n${note}`, [
    ...(together ? [['백업까지 함께 보내기', send(all)]] : []),
    ...(share ? [[backup ? 'PDF·엑셀만 보내기' : '메일로 보내기·저장', send(files)]] : []),
    ...(pdfOnly ? [['PDF 메일로 보내기', send([files[0]])]] : []),
    ['이 폰에 저장하기', () => saveHere(files, backup)],
    ['닫기'],
  ]);
}

function saveHere(files, backup) { // 공유 창이 안 열릴 때도 하나씩 저장할 수 있게
  const down = (f) => () => { download(f); saveHere(files, backup); };
  popup('어떤 파일을 저장할까요?', '한 번에 하나씩 저장돼요.', [
    ['PDF 저장', down(files[0])], ['엑셀 저장', down(files[1])],
    ...(backup ? [['백업 저장', down(backup)]] : []),
    ['뒤로', () => ready2send(files, backup)],
  ]);
}

/* ---------- 지난 기록 ---------- */
let prev = null; // 비교할 지난번 { date, cells }
async function loadPrev() {
  try {
    const rec = Archive.previous(await Archive.all(), run);
    prev = rec ? await filled(rec) : null;
  } catch (e) { prev = null; stat.err = String(e); }
  if (!$('sheet').hidden) renderSheet();
}
async function filled(rec) {
  const s = await Archive.sheet(rec.sheetId), b = new Book(rec.book);
  return { rec, sheet: s, book: b, date: rec.date, ...Sheet.fill(s ? s.rows : [], b) };
}
const show = (r, v) => (v === null ? '빈칸' : r.unit === 'KG' ? format(v) : v + '개');
// 계산 없이 지난번 숫자를 나란히 보여준다.
function lastTime(r, p = prev) {
  const c = p && p.cells.get(r.id);
  return c && (c.shop !== null || c.back !== null) ? `지난번 ${p.date.slice(5)} · 매장 ${show(r, c.shop)} · 후방 ${show(r, c.back)}` : '';
}
const counted = (b) => Object.values(b.counts).length;
// pastMode: '' 목록, 'pick' 지울 기록 고르기, 'trash' 휴지통
let pastMode = '', chosen = new Set(), pastList = [];
function setPast(mode) { pastMode = mode; chosen = new Set(); pastList = []; $('pasts').scrollTop = 0; return renderPast(); }
$('openPast').onclick = () => { setPast(''); $('past').hidden = false; };
$('pastPick').onclick = () => setPast(pastMode ? '' : 'pick');
const sumText = (b) => `${countText(b.items)} · ${format(b.total())} kg`;
async function renderPast() {
  let list, bin;
  try {
    await keep();
    const every = await Archive.every(), now = Date.now(), late = every.filter((r) => r.gone && Archive.daysLeft(r, now) <= 0).map((r) => r.id);
    if (late.length) await Archive.remove(late, sheet && sheet.id); // 30일이 지난 휴지통 기록
    list = every.filter((r) => !r.gone); bin = every.filter((r) => r.gone && !late.includes(r.id)).sort((x, y) => y.gone - x.gone);
  } catch (e) { stat.err = String(e); $('pasts').replaceChildren(el('p', '', '기록을 불러오지 못했어요. 앱을 닫았다가 다시 열어주세요.')); return; }
  const mode = pastMode, trash = mode === 'trash', top = $('pasts').scrollTop, shown = trash ? bin : list, others = list.filter((r) => r.id !== run.id);
  pastList = (trash ? bin : others).map((r) => r.id);
  chosen = new Set([...chosen].filter((id) => pastList.includes(id)));
  $('pastTitle').textContent = { '': '지난 기록', pick: '지울 기록 고르기', trash: '휴지통' }[mode];
  $('pastPick').textContent = { '': '지우기', pick: '취소', trash: '지난 기록' }[mode];
  $('pastPick').hidden = !mode && !others.length;
  $('pastHint').hidden = !!mode || navigator.standalone !== false;
  $('pastKeep').hidden = !!mode; $('pastActs').hidden = !mode || !pastList.length;
  $('pasts').textContent = '';
  if (!shown.length) $('pasts').append(el('p', '', trash ? '휴지통이 비어 있어요.' : '아직 쌓인 기록이 없어요.'));
  for (const r of shown) {
    const b = new Book(r.book), live = r.id === run.id, n = counted(b), card = el('button', 'glass old' + (live ? ' live' : mode ? ' pickable' : ''));
    card.append(el('b', '', r.date + (live ? ' · 지금 하는 중' : '')),
      el('span', '', b.empty() ? '아직 적은 것이 없어요' : `${sumText(b)}${n ? ` · 직접 적은 상품 ${n}` : ''}`),
      el('span', '', trash ? `${Archive.daysLeft(r, Date.now())}일 뒤 완전히 지워져요` : live && mode ? '지금 하는 재고조사는 지울 수 없어요' : `시작 ${Archive.day(r.start).slice(5)} ${Archive.time(r.start)}${mode ? '' : ` · 저장 ${Archive.day(r.saved).slice(5)} ${Archive.time(r.saved)}`}${r.sheetId ? '' : ' · 조사표 없음'}`));
    if (mode) {
      card.disabled = live; card.dataset.id = r.id;
      card.onclick = () => { if (!chosen.delete(r.id)) chosen.add(r.id); drawPicked(); };
    } else card.onclick = () => {
      if (!live) return openOld(r);
      closePage($('past'));
      if ($('sheet').hidden) $('openSheet').onclick();
    };
    $('pasts').append(card);
  }
  if (!mode && bin.length) { const t = el('button', 'btn glass', `휴지통 ${bin.length}건`); t.id = 'openTrash'; t.onclick = () => setPast('trash'); $('pasts').append(t); }
  $('pasts').scrollTop = top;
  $('backup').disabled = !list.length;
  drawPicked();
}
function drawPicked() {
  const n = chosen.size, trash = pastMode === 'trash', all = n > 0 && n === pastList.length;
  for (const c of document.querySelectorAll('#pasts [data-id]')) { const on = chosen.has(c.dataset.id); c.classList.toggle('on', on); c.setAttribute('aria-pressed', on); }
  $('pastInfo').textContent = !pastMode ? keptText() : trash ? '지운 기록은 30일 동안 여기 있어요. 눌러서 골라주세요.' : '지울 기록을 눌러서 골라주세요.';
  $('pastLeft').textContent = trash ? '완전히 지우기' : all ? '모두 풀기' : '모두 고르기';
  $('pastLeft').className = 'btn glass' + (trash ? ' del' : ''); $('pastLeft').disabled = trash && !n;
  $('pastRight').textContent = trash ? (n ? `${n}건 되살리기` : '되살리기') : n ? `${n}건 지우기` : '지우기';
  $('pastRight').className = 'btn ' + (trash ? 'primary' : 'glass del'); $('pastRight').disabled = !n;
}
// 고른 기록의 날짜와 합계를 보여줘서 무엇을 지우는지 알게 한다.
async function pickedText() {
  const list = (await Archive.every()).filter((r) => chosen.has(r.id)), line = (r) => { const b = new Book(r.book); return `${r.date} · ${b.empty() ? '적은 것 없음' : sumText(b)}`; };
  return list.slice(0, 5).map(line).join('\n') + (list.length > 5 ? `\n그 밖에 ${list.length - 5}건` : '');
}
async function changePast(work, done, mode) {
  try { await work(); } catch (e) { stat.err = String(e); return toast('바꾸지 못했어요. 다시 눌러주세요'); }
  await setPast(mode); loadPrev(); toast(done);
}
const TRASH_NOTE = `${Archive.KEEP_DAYS}일 동안 휴지통에 있고, 그 안에는 되살릴 수 있어요.`;
$('pastRight').onclick = async () => {
  const ids = [...chosen];
  if (pastMode === 'trash') return changePast(() => Archive.untrash(ids), `기록 ${ids.length}건을 되살렸어요`, (await Archive.trashed()).length > ids.length ? 'trash' : '');
  popup(`기록 ${ids.length}건을 지울까요?`, `${await pickedText()}\n\n${TRASH_NOTE}`, [['그대로 두기'], ['지우기', () => changePast(() => Archive.trash(ids, Date.now()), `기록 ${ids.length}건을 휴지통에 넣었어요`, '')]]);
};
$('pastLeft').onclick = async () => {
  if (pastMode !== 'trash') { chosen = new Set(chosen.size === pastList.length ? [] : pastList); return drawPicked(); }
  const ids = [...chosen];
  popup(`기록 ${ids.length}건을 완전히 지울까요?`, `${await pickedText()}\n\n이 기록은 되돌릴 수 없어요. 백업 파일을 보내뒀는지 먼저 살펴봐 주세요.`, [['그대로 두기'], ['완전히 지우기', () => changePast(() => Archive.remove(ids, sheet && sheet.id), `기록 ${ids.length}건을 완전히 지웠어요`, 'trash')]]);
};
let old = null, oldCat = '', oldSub = ALL;
async function openOld(rec) {
  try {
    old = await filled(rec);
    const before = Archive.previous(await Archive.all(), rec);
    old.prev = before ? await filled(before) : null;
  } catch (e) { stat.err = String(e); return toast('기록을 열지 못했어요'); }
  if (rec.sheetId && !old.sheet) return popup('조사표 원본을 찾지 못했어요', '이 기록은 열 수 없어요. 백업 파일이 있으면 불러와 주세요.', [['알겠어요']]);
  oldCat = ''; oldSub = ALL;
  $('old').hidden = false;
  renderOld();
}
function renderOld() {
  const list = old.sheet ? old.sheet.rows : [], LOOSE = old.sheet ? '연결 안 됨' : '품목별', b = old.book;
  const names = [...Sheet.tabs(list), ...(old.loose.length + old.lost.length ? [LOOSE] : [])];
  if (!names.includes(oldCat)) oldCat = names[0];
  $('oldTitle').textContent = old.date + ' 기록';
  $('oldInfo').textContent = `${countText(b.items)} · ${format(b.total())} kg`;
  $('oldSend').hidden = $('oldDiff').hidden = !old.sheet;
  const pick = (n, m = ALL) => { oldCat = n; oldSub = m; renderOld(); $('oldRows').scrollTop = 0; };
  drawTabs($('oldCats'), names.map((n) => [n]), oldCat, (n) => pick(n));
  oldSub = drawSubs($('oldSubs'), list, oldCat, oldSub, (m) => pick(oldCat, m));
  const box = $('oldRows');
  box.textContent = '';
  const card = (title, lines, vals) => {
    const c = el('div', 'glass line'), name = el('div', 'name', title), row = el('div', 'row');
    for (const [cls, t] of lines) if (t) name.append(el('span', cls, t));
    for (const [where, v] of vals) { const x = el('div', `cell ${{ 매장: 'shop', 후방: 'back' }[where] || ''}` + (v && v !== '자동' ? ' full' : '')); x.append(el('span', '', where), el('b', '', v)); row.append(x); }
    c.append(name, row); box.append(c);
  };
  if (oldCat === LOOSE) for (const x of old.lost) card(x.name, [['memo', x.memo && '메모: ' + x.memo]], ['shop', 'back'].map((l) => [Sheet.LOCS[l], x[l] === null ? '' : x[l] + '개']));
  if (oldCat === LOOSE) for (const g of old.loose) card(g.name, [['', countText(g.items)], ['memo', g.memo && '메모: ' + g.memo]],
    ['shop', 'back'].map((l) => { const i = g.items.filter((x) => x.loc === l); return [Sheet.LOCS[l], i.length ? format(sumOf(i)) : '']; }));
  else for (const r of list) {
    if (!inTab(r, oldCat, oldSub)) continue;
    const c = old.cells.get(r.id);
    card(lineName(r), [['', unitLine(r)], ['memo', c.memo && '메모: ' + c.memo], ['before', lastTime(r, old.prev)]],
      ['shop', 'back'].map((l) => [Sheet.LOCS[l], r.auto ? '자동' : c[l] === null ? '' : r.unit === 'KG' ? format(c[l]) : String(c[l])]));
  }
  if (!box.firstChild) box.append(el('p', 'hint', '적은 것이 없어요.'));
}
$('oldSend').onclick = () => {
  const n = old.loose.reduce((a, g) => a + g.count, 0) + old.lost.length, go = () => build(old.sheet, old.book, old.rec.id);
  if (!n) return go();
  popup('보내기 전에 확인해 주세요', `조사표에 연결 안 된 기록이 ${n}개 있어요. PDF에는 안 들어가고 엑셀의 둘째 장에만 들어가요.`, [['이대로 파일 만들기', go], ['그만두기']]);
};
$('oldEdit').onclick = () => popup(`${old.date} 기록을 이어서 고칠까요?`, '지금 하던 재고조사는 지난 기록에 저장돼요. 언제든 다시 열어 이어갈 수 있어요.', [
  ['이어서 고치기', () => afterKeep(resume)],
  ['그만두기'],
]);
function resume() {
  const b = new Book(old.rec.book);
  b.adopt(book); // 그 뒤에 배운 품목 이름도 계속 쓴다
  try { if (old.sheet) localStorage.setItem(SHEET, JSON.stringify(old.sheet)); else localStorage.removeItem(SHEET); }
  catch (e) { return popup('저장 공간이 부족해요', '기록을 열지 못했어요. 지금 기록은 그대로 있어요.', [['알겠어요']]); }
  sheet = old.sheet; cat = ''; later = [];
  Object.assign(book, b);
  justAdded = false;
  setRun(old.rec.id, old.rec.start);
  save(); render();
  $('old').hidden = $('past').hidden = true;
  $('list').hidden = true;
  $('openSheet').onclick();
  toast(`${old.date} 기록을 열었어요`);
}
$('oldDel').onclick = () => popup(`${old.date} 기록을 지울까요?`, `${countText(old.book.items)}, ${format(old.book.total())} kg\n\n${TRASH_NOTE}`, [
  ['그대로 두기'],
  ['지우기', async () => {
    try { await Archive.trash([old.rec.id], Date.now()); } catch (e) { stat.err = String(e); return toast('지우지 못했어요'); }
    $('old').hidden = true; renderPast(); loadPrev(); toast('기록을 휴지통에 넣었어요');
  }],
]);

/* ---------- 재고 차이 (실물 - 전산). 보기만 하고 기록은 바꾸지 않는다 ---------- */
let diffTab = 'KG', diffOf = null; // diffOf: { rows, cells, loose, live }
function openDiff(title, rows, { cells, loose, lost }, live) {
  diffOf = { rows, cells, loose, lost, live }; diffTab = 'KG';
  $('diffTitle').textContent = title;
  renderDiff();
  $('diff').hidden = false;
}
$('openDiff').onclick = () => openDiff('재고 차이', rows(), Sheet.fill(rows(), book), true);
$('oldDiff').onclick = () => openDiff(`${old.date} 재고 차이`, old.sheet.rows, old, false);
function renderDiff() {
  const all = Sheet.diff(diffOf.rows, diffOf.cells);
  const of = { KG: all.filter((d) => d.state === 'full' && d.row.unit === 'KG'), EA: all.filter((d) => d.state === 'full' && d.row.unit === 'EA'), half: all.filter((d) => d.state === 'half'), none: all.filter((d) => d.state === 'none' || d.state === 'bad') };
  const NAME = { KG: 'kg', EA: '낱개', half: '한 칸만 셈', none: '안 셈' };
  const NOTE = {
    KG: '차이 = 매장 + 후방 − 전산. 차이가 큰 순서예요.', EA: '차이 = 매장 + 후방 − 전산. 차이가 큰 순서예요.',
    half: '한 칸이 비어 있어서 차이가 실제와 다를 수 있어요. 다 셌는데 없으면 0을 적어주세요.', none: '아직 세지 않아서 차이를 계산하지 않았어요.',
  };
  $('diffTabs').textContent = '';
  for (const k in of) {
    const b = el('button', k === diffTab ? 'on' : '', `${NAME[k]} ${of[k].length}`);
    b.onclick = () => { diffTab = k; renderDiff(); $('diffs').scrollTop = 0; };
    $('diffTabs').append(b);
  }
  showTab($('diffTabs'));
  const n = diffOf.loose.reduce((a, g) => a + g.count, 0);
  $('diffNote').textContent = NOTE[diffTab] + (n ? `\n조사표에 연결 안 된 기록 ${n}개(${format(diffOf.loose.reduce((a, g) => a + g.sum, 0))} kg)는 빠져 있어요.` : '') + (diffOf.lost.length ? `\n조사표에 없는 상품 ${diffOf.lost.length}개도 빠져 있어요.` : '');
  const box = $('diffs');
  box.textContent = '';
  for (const d of of[diffTab]) {
    const r = d.row, num = (v) => (v < 0 ? '−' : '') + show(r, Math.abs(v)) + (r.unit === 'KG' ? ' kg' : '');
    const card = el('button', 'glass gap'), name = el('b', '', `${r.cat} ${r.no}. ${r.name}`);
    card.append(name);
    if (d.diff !== null) card.append(el('strong', d.diff < 0 ? 'less' : d.diff ? 'more' : '', d.diff ? `${num(Math.abs(d.diff))} ${d.diff < 0 ? '모자람' : '많음'}` : '딱 맞음'));
    card.append(el('span', '', `전산 ${d.stock === null ? r.stock + ' (읽지 못함)' : num(d.stock)}${d.real === null ? '' : ` · 실물 ${num(d.real)}`}`));
    if (d.real !== null) card.append(el('span', '', `매장 ${show(r, d.shop)} · 후방 ${show(r, d.back)}`));
    if (d.stock < 0) card.append(el('span', 'warn', '전산재고가 이미 마이너스예요'));
    card.disabled = !diffOf.live;
    card.onclick = () => { // 다시 셀 수 있게 조사표의 그 줄로 간다
      goGroup(r); closePage($('diff'));
      toLine(r);
    };
    box.append(card);
  }
  if (!box.firstChild) box.append(el('p', '', diffTab === 'none' ? '모두 셌어요.' : '아직 여기에 해당하는 상품이 없어요.'));
}

/* ---------- 입력 검사 (앱 기록과 회사 프로그램 입력 결과표 비교). 보기만 하고 기록은 바꾸지 않는다 ---------- */
const RESULT = 'boxscan.result.v1'; // 마지막 결과표 한 장. 이 폰에만 둔다. { id: 어느 재고조사, date, list }
let checkOf = null, checkTab = 'wrong', result = null;
try { result = JSON.parse(localStorage.getItem(RESULT)); } catch (e) { stat.err = String(e); }
const liveCheck = () => ({ id: run.id, date: sheet ? sheet.date : '', live: true, get: () => ({ rows: rows(), ...Sheet.fill(rows(), book) }) });
function openCheck(of) {
  checkOf = of;
  if (result && result.id === of.id) showCheck(); else pickResult();
}
function pickResult() {
  popup('입력 결과표 PDF를 골라주세요', '회사 프로그램에 입력한 뒤 나오는 ‘신선재고조사 입력 결과표’예요. 앱에서 센 숫자와 비교해요. 파일은 이 폰에서만 읽어요.', [
    ['결과표 고르기', () => { $('resultFile').value = ''; $('resultFile').click(); }], ['그만두기'],
  ]);
}
$('openCheck').onclick = () => openCheck(liveCheck());
$('oldCheck').onclick = () => { const o = old; openCheck({ id: o.rec.id, date: o.date, live: false, get: () => ({ rows: o.sheet.rows, cells: o.cells, loose: o.loose, lost: o.lost }) }); };
$('checkAgain').onclick = pickResult;
$('resultFile').onchange = async () => {
  const f = $('resultFile').files[0], of = checkOf;
  if (!f) return;
  popup('결과표를 읽는 중이에요', '잠시만 기다려주세요.', []);
  try {
    const made = await Sheet.readAny(new Uint8Array(await f.arrayBuffer()));
    if (made.kind !== 'result') return popup('이 파일은 조사표예요', '세기 전에 받는 조사표예요. 입력을 마친 뒤 나오는 ‘입력 결과표’를 골라주세요.', [['다시 고르기', pickResult], ['그만두기']]);
    gotResult(made, of);
  } catch (e) {
    stat.err = String(e);
    popup('결과표를 읽지 못했어요', e.name === 'SheetError' ? e.message + '.' : '파일이 PDF가 맞는지, 인터넷이 연결됐는지 확인하고 다시 넣어주세요.', [['알겠어요']]);
  }
};
function gotResult(made, of) {
  if (!of.date) return popup('조사표를 먼저 넣어주세요', '이 파일은 입력 결과표예요. 조사표와 앱 기록이 있어야 비교할 수 있어요.', [['알겠어요']]);
  const go = () => {
    result = { id: of.id, date: made.date, list: made.list };
    try { localStorage.setItem(RESULT, JSON.stringify(result)); } catch (e) { stat.err = String(e); } // 못 남겨도 지금 비교는 할 수 있다
    checkOf = of; checkTab = 'wrong'; showCheck(); $('checks').scrollTop = 0;
  };
  if (made.date === of.date) { hidePop(); return go(); }
  popup('날짜가 달라요. 확인해 주세요', `결과표: ${made.date}\n조사표: ${of.date}\n다른 날 결과표면 비교가 맞지 않아요.`, [['그만두기'], ['그래도 비교하기', go]]);
}
function showCheck() {
  $('checkTitle').textContent = '입력 검사';
  renderCheck();
  $('check').hidden = false;
}
function renderCheck() {
  const { rows: list, cells, loose, lost } = checkOf.get(), all = Sheet.compare(list, cells, result.list);
  const NAME = { wrong: '다름', miss: '앱에 없음', zero: '0 확인', near: '소수 차이', ok: '맞음' };
  const NOTE = {
    wrong: '앱에서 센 숫자와 입력한 숫자가 달라요. 금액이 큰 순서예요.', miss: '앱에는 기록이 없어서 비교하지 못했어요. 다른 방법으로 센 상품이면 괜찮아요.',
    zero: '0으로 입력했는데 전산재고는 남아 있어요. 다 팔렸는지, 빠뜨렸는지 확인해 주세요.', near: '0.1 kg보다 작은 차이예요. 소수점을 줄여 적은 것으로 보여요.', ok: '앱에서 센 숫자와 입력한 숫자가 같아요.',
  };
  $('checkTabs').textContent = '';
  for (const k in NAME) {
    const n = all.filter((d) => d.state === k).length, b = el('button', k === checkTab ? 'on' : k === 'wrong' && n ? 'need' : '', `${NAME[k]} ${n}`);
    b.onclick = () => { checkTab = k; renderCheck(); $('checks').scrollTop = 0; };
    $('checkTabs').append(b);
  }
  showTab($('checkTabs'));
  const n = loose.length + lost.length;
  $('checkNote').textContent = `결과표 ${result.date} · 상품 ${result.list.length}개\n${NOTE[checkTab]}` + (n ? `\n조사표에 연결 안 된 품목 ${n}개는 비교에서 빠져 있어요.` : '');
  const box = $('checks');
  box.textContent = '';
  for (const d of all.filter((x) => x.state === checkTab)) {
    const r = d.row, num = (v) => (v === null ? '없음' : (v < 0 ? '−' : '') + show(d, Math.abs(v)) + (d.unit === 'KG' ? ' kg' : '')), diff = (d.result || 0) - (d.app || 0);
    const card = el('button', 'glass gap');
    card.append(el('b', '', r ? `${r.cat} ${r.no}. ${r.name}` : d.name));
    if (d.state === 'zero') card.append(el('strong', 'warn', `전산 ${num(d.stock)}`), el('span', '', '결과표 0 · 앱 빈칸'));
    else if (d.state === 'miss') card.append(el('strong', 'more', `결과표 ${num(d.result)}`), el('span', '', `앱 기록 없음${d.stock === null ? '' : ` · 전산 ${num(d.stock)}`}`));
    else {
      card.append(el('strong', d.state === 'wrong' ? 'warn' : '', !diff ? (d.why ? '확인 필요' : '같음') : d.result === 0 && d.app ? '0으로 입력됨' : `${num(Math.abs(diff))} ${diff < 0 ? '적게' : '많게'} 입력됨`));
      card.append(el('span', '', `앱 ${num(d.app)} · 결과표 ${num(d.result)}`));
      if (d.app !== null) card.append(el('span', '', `매장 ${d.shop === null ? '빈칸' : show(d, d.shop)} · 후방 ${d.back === null ? '빈칸' : show(d, d.back)}`));
    }
    if (d.why) card.append(el('span', 'warn', d.why));
    card.disabled = !checkOf.live || !r;
    card.onclick = () => { goGroup(r); closePage($('check')); renderSheet(); $('sheet').hidden = false; toLine(r); };
    box.append(card);
  }
  if (!box.firstChild) box.append(el('p', '', checkTab === 'wrong' ? '앱과 다르게 입력한 상품이 없어요.' : '여기에 해당하는 상품이 없어요.'));
}

/* ---------- 백업 ---------- */
$('backup').onclick = () => afterKeep(async () => {
  try {
    const records = await Archive.all(), used = new Set(records.map((r) => r.sheetId));
    const text = Archive.pack(records, (await Archive.sheets()).filter((s) => used.has(s.id)), Date.now());
    const f = new File([text], `재고조사백업_${Archive.day(Date.now())}.json`, { type: 'application/json' });
    sendBackup(f, records.length);
  } catch (e) { stat.err = String(e); popup('백업 파일을 만들지 못했어요', '기록은 그대로 있어요. 다시 눌러주세요.', [['알겠어요']]); }
});
function sendBackup(f, n) {
  const share = navigator.canShare && navigator.canShare({ files: [f] }), again = () => sendBackup(f, n);
  popup('백업 파일이 준비됐어요', `${f.name}\n기록 ${n}건 · ${Math.ceil(f.size / 1e5) / 10} MB${share ? '\n\n공유 창에서 ‘파일에 저장’이나 메일을 골라주세요.' : ''}`, [
    ...(share ? [['저장하거나 메일로 보내기', () => navigator.share({ files: [f] }).then(again, (e) => { again(); if (e.name !== 'AbortError') toast('공유 창을 열지 못했어요'); })]] : []),
    ['이 폰에 내려받기', () => { download(f); again(); }],
    ['닫기'],
  ]);
}
$('restore').onclick = () => { $('backupFile').value = ''; $('backupFile').click(); };
$('backupFile').onchange = async () => {
  const f = $('backupFile').files[0];
  if (!f) return;
  popup('백업 파일을 읽는 중이에요', '잠시만 기다려주세요.', []);
  try {
    const d = Archive.unpack(await f.text());
    await keep();
    const { add, same, copies } = Archive.plan(await Archive.every(), d.records), need = new Set(add.map((r) => r.sheetId));
    popup('이 백업을 불러올까요?', `새로 넣을 기록 ${add.length}건${copies ? ` (그중 ${copies}건은 내용이 달라 따로 넣어요)` : ''}\n이미 있는 기록 ${same}건\n\n지금 있는 기록은 바뀌지 않아요.`, [
      ...(add.length ? [['불러오기', async () => {
        try { await Archive.addAll(add, d.sheets.filter((s) => need.has(s.id))); }
        catch (e) { stat.err = String(e); return popup('불러오지 못했어요', '폰 저장 공간을 확인해 주세요. 지금 있는 기록은 그대로예요.', [['알겠어요']]); }
        book.adopt(new Book([...add].sort(Archive.byNew)[0].book));
        save(); render(); renderPast(); loadPrev(); toast(`기록 ${add.length}건을 불러왔어요`);
      }]] : []),
      ['닫기'],
    ]);
  } catch (e) {
    stat.err = String(e);
    popup('백업을 불러오지 못했어요', (e.name === 'BackupError' ? e.message + '. ' : '') + '지금 있는 기록은 그대로예요.', [['알겠어요']]);
  }
};
document.addEventListener('visibilitychange', () => { if (document.hidden) keep().catch(keepFailed); });
// 같은 주소의 옛 앱이 남긴 '옛 화면 보관' 기능을 끈다. 이 앱은 쓰지 않는다.
if (navigator.serviceWorker) navigator.serviceWorker.getRegistrations().then((l) => l.forEach((r) => r.unregister())).catch(() => {});
if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {}); // 폰이 기록을 함부로 지우지 않게 부탁한다
keepSoon();

/* ---------- 홈 화면 아이콘으로 열도록 안내 ---------- */
// 아이폰은 홈 화면 앱, 사파리, 다른 앱 안의 창이 기록을 따로 저장한다. 사파리는 오래 안 열면 기록을 지울 수도 있다.
const HERE = 'boxscan.here'; // '오늘은 여기서 계속하기'를 누른 날
const onPhone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
const fromIcon = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
async function guideHome(asked) {
  if (!onPhone || fromIcon) return;
  $('homeTip').hidden = false;
  let skip = null, n = 0;
  try { skip = localStorage.getItem(HERE); } catch (e) { /* 물어보면 된다 */ }
  if (!asked && skip === Archive.day(Date.now())) return;
  try { n = (await Archive.all()).filter((x) => !new Book(x.book).empty()).length; } catch (e) { stat.err = String(e); }
  if (!n && !book.empty()) n = 1;
  if (popOpen || pageOpen() || stream || opening) return; // 이미 쓰기 시작했으면 끼어들지 않는다
  popup('홈 화면 아이콘으로 열어주세요', '지금은 사파리나 다른 앱 안에서 열렸어요. 아이콘으로 연 앱과 기록이 따로 저장돼서, 섞어 쓰면 기록이 사라진 것처럼 보여요.' + (n ? `\n\n여기에 재고조사 기록 ${n}건이 있어요. 먼저 백업해서 옮겨주세요.` : ''), [
    ...(n ? [['여기 기록 백업하기', () => $('backup').onclick()]] : []),
    ['아이콘으로 여는 방법', howHome],
    ['오늘은 여기서 계속하기', () => { try { localStorage.setItem(HERE, Archive.day(Date.now())); } catch (e) { stat.err = String(e); } }],
  ]);
}
function howHome() {
  popup('아이콘으로 여는 방법', '아이콘이 있으면\n이 창을 닫고 홈 화면의 BoxScan을 누르세요.\n\n아이콘이 없으면\n1. 사파리에서 이 주소를 열어요\n2. 공유 버튼(네모에 위쪽 화살표)을 눌러요\n3. ‘홈 화면에 추가’를 눌러요\n\n기록 옮기기\n아이콘으로 연 앱에서 조사표 → 지난 기록 → 백업 불러오기를 눌러요', [['알겠어요', () => guideHome(true)]]);
}
$('homeTip').onclick = () => guideHome(true);
loadVoice();
guideHome(false);

let taps = [];
$('title').onclick = () => {
  taps = [...taps.filter((t) => Date.now() - t < 2500), Date.now()];
  if (taps.length >= 5) { taps = []; $('diag').hidden = !$('diag').hidden; }
};
render();
