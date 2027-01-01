// 회사 상품 목록 엑셀(상품코드, 상품명, 바코드)을 읽는 파일. 조사표에 없는 바코드를 찍었을 때만 쓴다.
(function (root) {
  'use strict';
  const fail = (m) => { throw Object.assign(new Error(m), { name: 'SheetError' }); };
  const inflate = async (b) => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer());

  // zip에서 필요한 파일만 꺼낸다. { 이름: 글 }
  async function unzip(b, want) {
    if (b[0] === 0xD0 && b[1] === 0xCF) fail('회사 보안(DRM)으로 잠겼거나 옛날 형식인 파일이에요. 보안이 풀린 xlsx 파일이 필요해요');
    if (b[0] !== 0x50 || b[1] !== 0x4B) fail('엑셀(xlsx) 파일이 아니에요');
    const v = new DataView(b.buffer, b.byteOffset, b.byteLength), text = new TextDecoder(), out = {};
    let end = b.length - 22;
    while (end >= 0 && v.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) fail('엑셀 파일이 깨져 있어요');
    for (let n = v.getUint16(end + 10, true), p = v.getUint32(end + 16, true); n > 0; n--) {
      const how = v.getUint16(p + 10, true), size = v.getUint32(p + 20, true), len = v.getUint16(p + 28, true), at = v.getUint32(p + 42, true);
      const name = text.decode(b.subarray(p + 46, p + 46 + len));
      if (want(name)) {
        const from = at + 30 + v.getUint16(at + 26, true) + v.getUint16(at + 28, true), raw = b.subarray(from, from + size);
        out[name] = text.decode(how ? await inflate(raw) : raw);
      }
      p += 46 + len + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
    }
    return out;
  }
  const plain = (s) => s.replace(/<[^>]*>/g, '').replace(/&#(x?)([0-9a-f]+);/gi, (m, x, n) => String.fromCodePoint(parseInt(n, x ? 16 : 10))).replace(/&(lt|gt|quot|apos|amp);/g, (m, k) => ({ lt: '<', gt: '>', quot: '"', apos: "'", amp: '&' }[k]));
  const words = (xml) => [...xml.matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map((m) => plain(m[1])).join('');
  const clean = (xml) => xml.replace(/<(\/?)\w+:/g, '<$1').replace(/<rPh[\s\S]*?<\/rPh>/g, '');
  // 시트 하나를 줄마다 { 열 글자: 값 }으로 바꾼다.
  function cells(xml, shared) {
    return [...xml.matchAll(/<row(?:\s[^>]*)?>([\s\S]*?)<\/row>/g)].map((row) => {
      const out = {};
      for (const [, attr, body] of row[1].matchAll(/<c(\s[^>]*?)?(?:\/>|>([\s\S]*?)<\/c>)/g)) {
        const col = (/\sr="([A-Z]+)/.exec(attr || '') || [])[1], type = (/\st="(\w+)"/.exec(attr || '') || [])[1], v = (/<v[^>]*>([\s\S]*?)<\/v>/.exec(body || '') || [])[1];
        if (!col || !body) continue;
        out[col] = (type === 's' ? shared[Number(v)] || '' : type === 'inlineStr' ? words(body) : v === undefined ? '' : !type || type === 'n' ? (Number.isFinite(Number(v)) ? String(Number(v)) : v) : plain(v)).trim();
      }
      return out;
    });
  }

  // 줄들에서 상품 목록을 만든다. map: { 바코드 앞 6자리: [상품코드, 상품명, 바코드 이름] }
  function make(rows) {
    const at = rows.slice(0, 20).findIndex((r) => { const v = Object.values(r); return v.includes('상품코드') && v.includes('상품명') && v.some((x) => /바코드$/.test(x)); });
    if (at < 0) return null;
    const col = (...names) => Object.keys(rows[at]).find((k) => names.includes(rows[at][k]));
    const code = col('상품코드'), name = col('상품명'), bar = col('판매바코드', '매입바코드', '상품바코드', '바코드'), as = col('바코드명');
    if (!bar) return null;
    const map = {}, twice = new Set(), codes = new Set();
    for (const r of rows.slice(at + 1)) {
      const m = /^(\d{6})000000\d$/.exec(r[bar] || ''); // 중량 상품 바코드만. 낱개 상품은 조사표에 번호가 다 있다
      if (!m || !r[code] || !r[name]) continue;
      if (map[m[1]] && map[m[1]][0] !== r[code]) twice.add(m[1]);
      map[m[1]] = [r[code], r[name], r[as] || r[name]];
    }
    for (const k of twice) delete map[k]; // 두 상품이 같은 번호를 쓰면 믿을 수 없다
    for (const k in map) codes.add(map[k][0]);
    return { map, bars: Object.keys(map).length, items: codes.size, twice: twice.size };
  }
  async function read(bytes) {
    const files = await unzip(bytes, (n) => n === 'xl/sharedStrings.xml' || /^xl\/worksheets\/[^/]+\.xml$/.test(n));
    const shared = [...clean(files['xl/sharedStrings.xml'] || '').matchAll(/<si(?:\s[^>]*)?(?:\/>|>([\s\S]*?)<\/si>)/g)].map((m) => words(m[1] || ''));
    for (const n of Object.keys(files).filter((k) => k.includes('worksheets/')).sort()) {
      const made = make(cells(clean(files[n]), shared));
      if (made && made.bars) return made;
    }
    return fail('상품코드, 상품명, 바코드가 적힌 표를 찾지 못했어요');
  }

  const api = { read, make };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Goods = api;
})(typeof self !== 'undefined' ? self : this);
