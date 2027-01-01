// 품목, 박스 기록, 메모를 관리하는 파일. 화면과 상관없는 계산만 있어 자동 테스트가 쉽다.
(function (root) {
  'use strict';
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, 40);

  class Book {
    // products: [{ id, name, codes: [바코드 앞 6자리], row: 직접 고른 조사표 줄, off: 조사표에 없음 }]  초기화해도 남는다
    // items: [{ w: g 정수, by, key, pid: 품목 id 또는 null, at, loc: 'shop'(매장) 또는 'back'(후방) }]
    // memos: { 품목 id 또는 'none': 글 }
    // counts: { 조사표 줄: { shop, back } }  낱개(EA) 개수, 또는 KG 상품의 '없음(0)' 표시.  notes: { 조사표 줄: 메모 }
    constructor(d = {}) {
      this.products = Array.isArray(d.products) ? d.products.filter((p) => p && p.id && Array.isArray(p.codes)) : [];
      const ids = new Set(this.products.map((p) => p.id));
      this.items = (Array.isArray(d.items) ? d.items : [])
        .filter((i) => i && Number.isInteger(i.w) && i.w > 0)
        .map((i) => ({ ...i, pid: ids.has(i.pid) ? i.pid : null, loc: i.loc === 'shop' ? 'shop' : 'back' }));
      this.memos = d.memos && typeof d.memos === 'object' ? { ...d.memos } : {};
      this.counts = d.counts && typeof d.counts === 'object' ? { ...d.counts } : {};
      this.notes = d.notes && typeof d.notes === 'object' ? { ...d.notes } : {};
      this.alias = d.alias && typeof d.alias === 'object' ? { ...d.alias } : {}; // { '업체:상품번호': 대신 쓸 상품번호 }
      this.names = d.names && typeof d.names === 'object' ? { ...d.names } : {}; // 새 조사표에 없는 줄의 상품 이름 { 줄: 이름 }
      this.checks = d.checks && typeof d.checks === 'object' ? { ...d.checks } : {}; // 마감 점검에서 '확인했어요'를 누른 것 { '종류:줄': 그때의 숫자 }
      this.eyes = d.eyes && typeof d.eyes === 'object' ? { ...d.eyes } : {}; // 눈으로 센 후방 박스 수 { 조사표 줄: 박스 수 }
      this.loc = d.loc === 'shop' ? 'shop' : 'back';
      this.current = ids.has(d.current) ? d.current : null;
      this.countRow = typeof d.countRow === 'string' ? d.countRow : null; // 지금 개수를 세는 조사표 줄(낱개 상품)
      this.countUndo = d.countUndo && d.countUndo.row ? d.countUndo : null; // 마지막으로 적은 개수를 되돌릴 값 { row, loc, before }
      this.next = d.next === true || (!this.items.length && !this.countRow); // 다음 상품을 기다리는 중 (화면만 0, 기록은 그대로)
    }
    toJSON() { return { products: this.products, items: this.items, memos: this.memos, counts: this.counts, notes: this.notes, names: this.names, alias: this.alias, checks: this.checks, eyes: this.eyes, loc: this.loc, current: this.current, next: this.next, countRow: this.countRow, countUndo: this.countUndo }; }

    product(pid) { return this.products.find((p) => p.id === pid) || null; }
    label(pid) {
      const p = this.product(pid);
      if (!p) return '품목 없음';
      return p.name || `이름 없는 품목 (${p.codes[0] || ''})`;
    }
    create(name, codes = []) {
      const next = 1 + Math.max(0, ...this.products.map((p) => Number(p.id.slice(1)) || 0));
      const p = { id: 'p' + next, name: clean(name), codes: [...codes] };
      this.products.push(p);
      return p;
    }
    // 한 라벨에서 함께 읽힌 상품 번호들을 한 품목으로 묶고 그 품목을 돌려준다.
    link(codes) {
      const hit = this.products.filter((p) => codes.some((c) => p.codes.includes(c)));
      if (!hit.length) return this.create('', codes);
      const named = hit.filter((p) => p.name);
      if (named.length > 1) return hit.find((p) => p.codes.includes(codes[0])) || hit[0]; // 이름이 서로 다르면 멋대로 합치지 않음
      const keep = named[0] || hit[0];
      for (const p of hit) if (p !== keep) this.merge(p.id, keep.id);
      for (const c of codes) if (!keep.codes.includes(c)) keep.codes.push(c);
      return keep;
    }
    merge(from, to) {
      const a = this.product(from), b = this.product(to);
      if (a) {
        for (const c of a.codes) if (!b.codes.includes(c)) b.codes.push(c);
        if (!b.row && a.row) b.row = a.row;
        this.products = this.products.filter((p) => p !== a);
      }
      for (const i of this.items) if (i.pid === from) i.pid = to;
      const k = from || 'none';
      if (this.memos[k]) this.memos[to] = [this.memos[to], this.memos[k]].filter(Boolean).join(' / ');
      delete this.memos[k];
      if (this.current === from) this.current = to;
    }
    // 이름 정하기. 같은 이름의 품목이 이미 있으면 합친다. 최종 품목 id를 돌려준다.
    rename(pid, name) {
      name = clean(name);
      const p = this.product(pid);
      if (!name) return pid;
      const same = this.products.find((x) => x.name === name && x.id !== pid);
      if (same) { this.merge(pid, same.id); return same.id; }
      if (p) { p.name = name; return pid; }
      const made = this.create(name);
      this.merge(null, made.id);
      return made.id;
    }
    add(w, by, pid, key, at, loc = this.loc) {
      const it = { w, by, key: key || null, pid: this.product(pid) ? pid : null, at, loc };
      this.items.push(it);
      this.current = it.pid;
      this.next = false;
      this.countRow = this.countUndo = null;
      return it;
    }
    // 다음 상품으로 넘어간다. 앞 상품의 기록은 지우지 않는다.
    startNext() { this.current = null; this.countRow = null; this.next = true; }
    // 낱개 상품의 개수를 적는다. 마지막 취소로 한 번 되돌릴 수 있다.
    count(row, loc, n) {
      const before = (this.counts[row] || {})[loc];
      this.setCount(row, loc, n);
      this.countUndo = { row, loc, before: Number.isInteger(before) ? before : null };
      this.countRow = row; this.current = null; this.next = false;
    }
    undoCount() {
      const u = this.countUndo;
      if (u) { this.setCount(u.row, u.loc, u.before); this.countUndo = null; this.countRow = u.row; this.current = null; this.next = false; }
      return u;
    }
    undo() {
      let it = this.items.pop() || null;
      // 계산기로 한꺼번에 더한 박스들은 한꺼번에 취소한다.
      if (it && it.batch) {
        const all = this.items.filter((i) => i.batch === it.batch);
        this.items = this.items.filter((i) => i.batch !== it.batch);
        it = { ...it, w: all.reduce((a, i) => a + i.w, it.w), n: all.length + 1 };
      }
      const last = this.items[this.items.length - 1];
      if (it) { this.current = last ? last.pid : null; this.next = !last; this.countRow = null; }
      return it;
    }
    remove(it) { this.items = this.items.filter((i) => i !== it); }
    // 조사표 한 칸에 들어간 박스들 (row를 가리키는 품목인지는 is가 판단)
    inCell(loc, is) { return this.items.filter((i) => i.loc === loc && is(this.product(i.pid))); }
    memo(pid) { return this.memos[pid || 'none'] || ''; }
    setMemo(pid, text) {
      text = String(text).slice(0, 200);
      if (text.trim()) this.memos[pid || 'none'] = text; else delete this.memos[pid || 'none'];
    }
    group(pid) {
      const items = this.items.filter((i) => i.pid === pid);
      return { pid, name: this.label(pid), memo: this.memo(pid).trim(), count: items.length, sum: items.reduce((a, i) => a + i.w, 0), items };
    }
    groups() { return [...new Set(this.items.map((i) => i.pid))].map((pid) => this.group(pid)); }
    total() { return this.items.reduce((a, i) => a + i.w, 0); }
    setCount(row, loc, n) {
      const c = { ...this.counts[row] };
      if (n === null) delete c[loc]; else c[loc] = n;
      if (Object.keys(c).length) this.counts[row] = c; else delete this.counts[row];
    }
    setNote(row, text) {
      text = String(text).trim().slice(0, 200);
      if (text) this.notes[row] = text; else delete this.notes[row];
    }
    // 품목을 조사표의 한 줄에 연결한다. 그 줄에 이미 연결된 품목(same)이 있으면 합친다. 최종 품목 id를 돌려준다.
    assign(pid, row, name, same = null) {
      if (same && same !== pid) this.merge(pid, same);
      const p = this.product(same || pid) || this.create(name);
      if (!same && !this.product(pid)) this.merge(null, p.id);
      p.row = row; delete p.off;
      if (!p.name) p.name = clean(name);
      return p.id;
    }
    // 다른 기록에서 배운 품목 이름과 연결을 이어받는다. 이 기록의 중량과 품목은 바꾸지 않는다.
    adopt(other) {
      for (const p of other.products) {
        const same = this.products.find((x) => (p.name && x.name === p.name) || (p.row && x.row === p.row) || x.codes.some((c) => p.codes.includes(c)));
        if (same) { if (!same.name) same.name = p.name; continue; }
        const made = this.create(p.name, p.codes);
        if (p.row) made.row = p.row;
        if (p.off) made.off = true;
      }
      this.alias = { ...other.alias, ...this.alias };
    }
    empty() { return !this.items.length && !Object.keys(this.counts).length && !Object.keys(this.memos).length && !Object.keys(this.notes).length; }
    keys() { return new Set(this.items.map((i) => i.key).filter(Boolean)); }
    clear() { this.items = []; this.memos = {}; this.counts = {}; this.notes = {}; this.names = {}; this.checks = {}; this.eyes = {}; this.countUndo = null; this.startNext(); }
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { Book };
  else root.Book = Book;
})(typeof self !== 'undefined' ? self : this);
