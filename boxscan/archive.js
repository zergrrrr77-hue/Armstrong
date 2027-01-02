// 재고조사 기록을 날짜별로 폰 안(IndexedDB)에 쌓아두는 파일. 외부 서버로는 보내지 않는다.
// records: { id, start(시작 시각), saved(마지막 저장), date(실사일자), sheetId, book, gone(휴지통에 넣은 시각) }
// sheets:  { id, date, rows, pdf }  조사표 원본은 크기가 커서 같은 것은 한 번만 저장한다.
(function (root) {
  'use strict';
  const newId = (now) => 'r' + now.toString(36) + Math.random().toString(36).slice(2, 6);
  const pad = (n) => String(n).padStart(2, '0');
  const day = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
  const time = (ms) => { const d = new Date(ms); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
  // 조사표 원본이 같은지 알아보는 짧은 번호
  function sheetId(s) {
    let h = 0x811c9dc5;
    for (let i = 0; i < s.pdf.length; i++) h = Math.imul(h ^ s.pdf.charCodeAt(i), 0x01000193);
    return `${s.date}-${s.pdf.length}-${(h >>> 0).toString(16)}`;
  }
  const byNew = (a, b) => b.start - a.start;
  // 비교할 '지난번': 이 기록보다 먼저 시작했고 조사표가 있으며 적은 것이 있는 기록 중 가장 최근 것
  const previous = (records, run) => records
    .filter((r) => r.id !== run.id && r.start < run.start && r.sheetId && !new root.Book(r.book).empty()).sort(byNew)[0] || null;

  /* ---------- 백업 파일 ---------- */
  const pack = (records, sheets, now) => JSON.stringify({ app: 'boxscan', v: 1, made: now, records, sheets });
  // 백업 파일을 검사한다. 조금이라도 이상하면 아무것도 넣지 않는다.
  function unpack(text) {
    const bad = () => { throw Object.assign(new Error('BoxScan 백업 파일이 아니거나 내용이 깨졌어요'), { name: 'BackupError' }); };
    let d;
    try { d = JSON.parse(text); } catch (e) { bad(); }
    if (!d || d.app !== 'boxscan' || d.v !== 1 || !Array.isArray(d.records) || !Array.isArray(d.sheets)) bad();
    for (const s of d.sheets) if (!s || typeof s.pdf !== 'string' || !Array.isArray(s.rows) || s.id !== sheetId(s)) bad();
    const ids = new Set(d.sheets.map((s) => s.id));
    for (const r of d.records) {
      if (!r || typeof r.id !== 'string' || !Number.isInteger(r.start) || !Number.isInteger(r.saved) || !r.book || !Array.isArray(r.book.items) || (r.sheetId && !ids.has(r.sheetId))) bad();
      if (new root.Book(r.book).items.length !== r.book.items.length) bad(); // 읽을 수 없는 중량이 섞여 있으면 멈춘다
    }
    return d;
  }
  // 이미 있는 기록은 절대 덮어쓰지 않는다. 같은 기록인데 내용이 다르면 따로 하나 더 넣는다.
  function plan(have, incoming) {
    // 휴지통에 있는 같은 기록은 되살린다. have에는 휴지통 기록도 들어 있어야 한다.
    const mine = new Map(have.map((r) => [r.id, r])), add = [];
    const equal = (a, b) => JSON.stringify([a.book, a.sheetId]) === JSON.stringify([b.book, b.sheetId]);
    let same = 0, copies = 0;
    for (const r of incoming) {
      const old = mine.get(r.id), copy = r.id + '~' + r.saved, twin = mine.get(copy);
      if (!old || (old.gone && equal(old, r))) { add.push(r); mine.set(r.id, r); continue; }
      if (equal(old, r) || (twin && !twin.gone)) { same++; continue; }
      const c = { ...r, id: copy }; add.push(c); mine.set(copy, c); copies++;
    }
    return { add, same, copies };
  }

  /* ---------- 저장소 ---------- */
  let db = null;
  const ask = (req) => new Promise((ok, no) => { req.onsuccess = () => ok(req.result); req.onerror = () => no(req.error); });
  const connect = (name) => new Promise((ok, no) => {
    const q = indexedDB.open(name, 1);
    q.onupgradeneeded = () => { q.result.createObjectStore('records', { keyPath: 'id' }); q.result.createObjectStore('sheets', { keyPath: 'id' }); };
    q.onsuccess = () => {
      const d = q.result, names = ['records', 'sheets'];
      if (!names.every((n) => d.objectStoreNames.contains(n)) || !names.every((n) => d.transaction(n).objectStore(n).keyPath === 'id')) { d.close(); return no(new DOMException('옛 앱의 저장소', 'VersionError')); }
      d.onclose = d.onversionchange = () => { d.close(); db = null; };
      ok(d);
    };
    q.onerror = () => no(q.error);
  });
  // 같은 주소에서 쓰던 옛 앱이 같은 이름의 저장소를 남겼으면, 그것은 그대로 두고 다른 이름을 쓴다.
  function open() {
    db = db || connect('boxscan').catch((e) => { if (e.name !== 'VersionError') throw e; return connect('boxscan-book'); }).catch((e) => { db = null; throw e; });
    return db;
  }
  // 아이폰은 앱을 오래 내려두면 저장소 연결이 끊길 수 있어서 한 번 더 연결해 본다. 쓰기가 완전히 끝나야 성공이다.
  async function run(mode, work) {
    const once = async () => {
      const t = (await open()).transaction(['records', 'sheets'], mode);
      const done = new Promise((ok, no) => { t.oncomplete = ok; t.onabort = t.onerror = () => no(t.error || new Error('저장 중단')); });
      done.catch(() => {});
      const out = await work(t.objectStore('records'), t.objectStore('sheets'));
      await done;
      return out;
    };
    try { return await once(); } catch (e) { db = null; return once(); }
  }
  // 어느 기록에서도(휴지통 포함) 안 쓰는 조사표 원본을 정리한다.
  async function sweep(r, s, liveSheet) {
    const used = new Set((await ask(r.getAll())).map((x) => x.sheetId).concat(liveSheet || []));
    for (const k of await ask(s.getAllKeys())) if (!used.has(k)) { s.delete(k); kept.delete(k); }
  }
  const change = (ids, work) => run('readwrite', async (r) => { for (const id of ids) { const x = await ask(r.get(id)); if (x) { work(x); r.put(x); } } });
  const KEEP_DAYS = 30, DAY = 864e5; // 휴지통에 두는 날
  const daysLeft = (rec, now) => Math.min(KEEP_DAYS, Math.ceil((rec.gone + KEEP_DAYS * DAY - now) / DAY));
  const kept = new Set(); // 이번에 이미 저장한 조사표
  const api = {
    newId, day, time, sheetId, previous, pack, unpack, plan, byNew, daysLeft, KEEP_DAYS,
    every: () => run('readonly', (r) => ask(r.getAll())).then((x) => x.sort(byNew)), // 휴지통까지 모두
    all: () => api.every().then((x) => x.filter((r) => !r.gone)),
    trashed: () => api.every().then((x) => x.filter((r) => r.gone).sort((a, b) => b.gone - a.gone)),
    get: (id) => run('readonly', (r) => ask(r.get(id))),
    sheet: (id) => (id ? run('readonly', (r, s) => ask(s.get(id))) : Promise.resolve(null)),
    sheets: () => run('readonly', (r, s) => ask(s.getAll())),
    async put(rec, sheet) {
      await run('readwrite', (r, s) => { if (sheet && !kept.has(sheet.id)) s.put(sheet); r.put(rec); });
      if (sheet) kept.add(sheet.id);
    },
    addAll: (records, sheets) => run('readwrite', async (r, s) => { sheets.forEach((x) => s.put(x)); 
      for (const x of records) { const old = await ask(r.get(x.id)); if (old && old.gone) r.put(x); else r.add(x); } }),
    trash: (ids, now) => change(ids, (x) => { x.gone = now; }),
    untrash: (ids) => change(ids, (x) => { delete x.gone; }),
    // 휴지통에 있는 기록만 완전히 지운다.
    remove: (ids, liveSheet) => run('readwrite', async (r, s) => {
      for (const id of ids) { const x = await ask(r.get(id)); if (x && x.gone) r.delete(id); }
      await sweep(r, s, liveSheet);
    }),
  };
  if (typeof module !== 'undefined' && module.exports) { root.Book = root.Book || require('./book.js').Book; module.exports = api; }
  else root.Archive = api;
})(typeof self !== 'undefined' ? self : globalThis);
