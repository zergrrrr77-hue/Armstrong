// 품목, 박스 기록, 메모를 관리하는 파일. 화면과 상관없는 계산만 있어 자동 테스트가 쉽다.
(function (root) {
  'use strict';
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, 40);

  class Book {
    // products: [{ id, name, codes: [바코드 앞 6자리] }]  이름은 초기화해도 남는다
    // items: [{ w: 0.1kg 정수, by, key, pid: 품목 id 또는 null, at }]
    // memos: { 품목 id 또는 'none': 글 }
    constructor(d = {}) {
      this.products = Array.isArray(d.products) ? d.products.filter((p) => p && p.id && Array.isArray(p.codes)) : [];
      const ids = new Set(this.products.map((p) => p.id));
      this.items = (Array.isArray(d.items) ? d.items : [])
        .filter((i) => i && Number.isInteger(i.w) && i.w > 0)
        .map((i) => ({ ...i, pid: ids.has(i.pid) ? i.pid : null }));
      this.memos = d.memos && typeof d.memos === 'object' ? { ...d.memos } : {};
      this.current = ids.has(d.current) ? d.current : null;
    }
    toJSON() { return { products: this.products, items: this.items, memos: this.memos, current: this.current }; }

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
    add(w, by, pid, key, at) {
      const it = { w, by, key: key || null, pid: this.product(pid) ? pid : null, at };
      this.items.push(it);
      this.current = it.pid;
      return it;
    }
    undo() {
      const it = this.items.pop() || null;
      const last = this.items[this.items.length - 1];
      if (it) this.current = last ? last.pid : null;
      return it;
    }
    remove(it) { this.items = this.items.filter((i) => i !== it); }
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
    keys() { return new Set(this.items.map((i) => i.key).filter(Boolean)); }
    clear() { this.items = []; this.memos = {}; this.current = null; }
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { Book };
  else root.Book = Book;
})(typeof self !== 'undefined' ? self : this);
