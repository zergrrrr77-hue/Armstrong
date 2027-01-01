/* 녹음된 목소리. 폰 기본 음성 대신 미리 만들어 둔 말 조각(voice/*.bin)을 이어서 들려준다.
   파일 모양: 앞 4바이트 = 목록 길이, 목록(JSON: 말 -> [시작, 길이]), 그 뒤로 mp3 조각들 */
(function (root) {
  'use strict';
  const W = typeof module !== 'undefined' && module.exports ? require('./weight.js') : root.BoxWeight;

  // 말을 가지고 있는 조각으로 나눈다. 조각을 이으면 언제나 원래 말과 같다. 하나라도 없으면 null (그때는 폰 음성으로 말한다)
  function split(text, has) {
    const out = [];
    for (let part of text.split(', ')) {
      if (!has(part)) part = part.replace(/^\d+/, (n) => W.whole(Number(n)));
      while (part) {
        if (part[0] === ' ') { part = part.slice(1); continue; }
        let n = part.length;
        while (n && !has(part.slice(0, n))) n--;
        if (!n) return null;
        out.push(part.slice(0, n));
        part = part.slice(n);
      }
      out.push(null); // 쉼표: 잠깐 쉰다
    }
    out.pop();
    return out;
  }

  function unpack(buf) {
    const size = new DataView(buf).getUint32(0, true);
    return { map: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, size))), base: 4 + size, buf, done: new Map() };
  }

  const packs = {};
  let playing = [], turn = 0;
  async function load(name) {
    if (packs[name]) return;
    const r = await fetch(`voice/${name}.bin?1`);
    if (!r.ok) throw new Error('voice ' + r.status);
    packs[name] = unpack(await r.arrayBuffer());
  }
  // 조각 하나를 소리로 바꾼다. 앞뒤의 빈 소리를 빼야 이어 붙여도 끊기지 않는다.
  async function clip(audio, p, key) {
    if (!p.done.has(key)) {
      const [at, len] = p.map[key], b = await audio.decodeAudioData(p.buf.slice(p.base + at, p.base + at + len)), x = b.getChannelData(0);
      let s = 0, e = x.length - 1;
      while (s < e && Math.abs(x[s]) < 0.01) s++;
      while (e > s && Math.abs(x[e]) < 0.01) e--;
      const from = Math.max(0, s / b.sampleRate - 0.01);
      p.done.set(key, { b, from, len: Math.min(b.duration, e / b.sampleRate + 0.015) - from });
    }
    return p.done.get(key);
  }
  function stop() {
    turn++;
    for (const s of playing) try { s.stop(); } catch (e) { /* 이미 끝난 소리 */ }
    playing = [];
  }
  // 말했으면 true, 못 하면 false. 그사이 다른 말이 시작됐으면 말하지 않고 true
  async function play(audio, name, text, after = 0) {
    stop();
    const mine = turn, p = packs[name], keys = p && audio && split(text, (k) => Object.prototype.hasOwnProperty.call(p.map, k));
    if (!keys) return false;
    const clips = await Promise.all(keys.map((k) => k && clip(audio, p, k)));
    if (audio.state !== 'running') await Promise.race([audio.resume(), new Promise((ok) => setTimeout(ok, 400))]);
    if (mine !== turn) return true;
    if (audio.state !== 'running') return false;
    let at = Math.max(audio.currentTime + 0.01, after);
    for (const c of clips) {
      if (!c) { at += 0.12; continue; }
      const s = audio.createBufferSource();
      s.buffer = c.b; s.connect(audio.destination); s.start(at, c.from, c.len);
      at += c.len; playing.push(s);
    }
    return true;
  }

  const api = { split, unpack, load, play, stop, ready: (name) => !!packs[name] };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Voice = api;
})(typeof self !== 'undefined' ? self : this);
