'use strict';
const VERSION = '새버전 3 품목 (2026-12-30)';
const { format, parseManual, toSpeech, Tracker } = BoxWeight;
const $ = (id) => document.getElementById(id);

/* ---------- 저장 ---------- */
const STORE = 'boxscan.book.v2', OLD = 'boxscan.items.v1';
function load() {
  try {
    const now = localStorage.getItem(STORE);
    if (now) return new Book(JSON.parse(now));
    return new Book({ items: JSON.parse(localStorage.getItem(OLD) || '[]') }); // 이전 버전 기록 이어받기
  } catch (e) { return new Book(); } // 저장된 내용이 깨졌으면 빈 목록으로 시작
}
const book = load();
let saveWarned = false;
function save() {
  try { localStorage.setItem(STORE, JSON.stringify(book)); }
  catch (e) {
    if (saveWarned) return;
    saveWarned = true;
    popup('저장이 안 되고 있어요', '화면을 닫으면 목록이 사라질 수 있어요. 끝나면 바로 공유하기로 보내두세요.', [['알겠어요']]);
  }
}

/* ---------- 화면 ---------- */
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
function render(plus = '') {
  $('sum').textContent = $('sum2').textContent = format(book.total());
  $('count').textContent = '전체 ' + book.items.length + '박스';
  $('count2').textContent = book.items.length + '박스';
  $('plus').textContent = plus;
  $('undo').disabled = $('reset').disabled = $('share').disabled = !book.items.length;
  const g = book.group(book.current);
  $('now').hidden = !g.count;
  $('nowName').textContent = g.name;
  $('nowSum').textContent = `${g.count}박스 · ${format(g.sum)} kg`;
}
function renderGroups() {
  const box = $('groups');
  box.textContent = '';
  if (!book.items.length) box.append(el('p', '', '아직 더한 박스가 없어요.'));
  for (const g of book.groups()) {
    const card = el('div', 'glass card'), name = el('button', 'name'), row = el('div', 'row');
    name.append(el('b', '', g.name), el('span', '', '메모·수정'));
    name.onclick = () => openItem(g.pid);
    card.append(name);
    if (g.memo) card.append(el('p', 'memo', '메모: ' + g.memo));
    // 회사 프로그램에 붙여넣기 좋게 쉼표나 단위 없이 숫자만 복사한다.
    for (const [value, unit, what] of [[`${Math.floor(g.sum / 10)}.${g.sum % 10}`, 'kg', '중량'], [String(g.count), '박스', '박스 수']]) {
      const b = el('button', 'copy');
      b.append(el('b', '', value), el('span', '', unit + ' 복사'));
      b.setAttribute('aria-label', `${g.name} ${what} ${value} 복사`);
      b.onclick = () => copy(value, `${value} 복사했어요`);
      row.append(b);
    }
    card.append(row);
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
  $('itemSum').textContent = format(g.sum);
  $('itemCount').textContent = g.count + '박스';
  box.textContent = '';
  if (!g.count) box.append(el('p', '', '이 품목에 남은 박스가 없어요.'));
  for (let n = g.items.length - 1; n >= 0; n--) {
    const it = g.items[n], b = el('button');
    b.append(el('span', '', `${n + 1} · ${it.by}`), el('b', '', format(it.w) + ' kg'));
    b.onclick = () => openPad(it);
    box.append(b);
  }
}
function commitName() {
  if ($('item').hidden) return;
  shown = book.rename(shown, $('itemName').value);
  save(); render(); renderItem(true);
}
$('itemName').onchange = commitName;
$('itemMemo').oninput = () => { book.setMemo(shown, $('itemMemo').value); save(); };
document.querySelectorAll('input').forEach((i) => (i.onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) i.blur(); }));
$('now').onclick = () => openItem(book.current);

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
function add(w, by, pid = null, key = null, more = '') {
  book.add(w, by, pid, key, Date.now());
  save(); render('+' + format(w)); beep(true); say(toSpeech(w) + more);
  if (navigator.vibrate) navigator.vibrate(60);
}
function tip(text, kind = '', action = null) {
  $('tip').textContent = text;
  $('tip').className = kind === 'warn' ? 'warn' : '';
  $('tip').disabled = !action;
  $('tip').onclick = action;
  $('frame').className = kind;
}

/* ---------- 자체 팝업 ---------- */
let popOpen = false;
function popup(title, text, buttons, withInput = false) {
  popOpen = true;
  $('popI').hidden = !withInput;
  $('popI').value = '';
  $('popT').textContent = title;
  $('popP').textContent = text;
  $('popB').textContent = '';
  buttons.forEach(([label, fn], i) => {
    const b = document.createElement('button');
    b.className = 'btn ' + (i === 0 ? 'primary' : 'glass');
    b.textContent = label;
    b.onclick = () => { popOpen = false; $('shade').hidden = true; tracker.resume(performance.now()); if (fn) fn(); };
    $('popB').append(b);
  });
  $('shade').hidden = false;
}
document.querySelectorAll('[data-close]').forEach((b) => (b.onclick = () => closePage(b.closest('.page'))));
function closePage(page) {
  if (page === $('item')) commitName();
  page.hidden = true;
  if (!$('item').hidden) renderItem(false);
  if (!$('list').hidden) renderGroups();
  tracker.resume(performance.now());
}
const busy = () => popOpen || [...document.querySelectorAll('.page')].some((p) => !p.hidden);

$('openList').onclick = () => { renderGroups(); $('list').hidden = false; };
$('undo').onclick = () => {
  const last = book.undo();
  if (!last) return;
  save(); render('−' + format(last.w)); say(toSpeech(last.w) + ' 취소'); tip(`${format(last.w)} kg을 취소했어요`);
  tipHold = performance.now() + 2000;
};
$('reset').onclick = () => popup('전부 지울까요?', `${book.items.length}박스, ${$('sum').textContent} kg과 메모가 사라지고 되돌릴 수 없어요. 품목 이름은 남아요.`, [
  ['그대로 두기'],
  ['전부 지우기', () => { book.clear(); save(); render(); renderGroups(); }],
]);
$('share').onclick = async () => {
  const d = new Date();
  const text = `재고조사 ${d.getFullYear()}.${d.getMonth() + 1}.${d.getDate()}\n\n` +
    book.groups().map((g) => `${g.name}\n${format(g.sum)} kg / ${g.count}박스${g.memo ? '\n메모: ' + g.memo : ''}`).join('\n\n') +
    `\n\n전체 ${format(book.total())} kg / ${book.items.length}박스`;
  try {
    if (navigator.share) await navigator.share({ text });
    else { await navigator.clipboard.writeText(text); popup('복사했어요', '카톡이나 메모에 붙여넣으세요.', [['알겠어요']]); }
  } catch (e) {
    if (e.name !== 'AbortError') popup('공유하지 못했어요', '잠시 뒤 다시 눌러주세요. 목록은 그대로 있어요.', [['알겠어요']]);
  }
};

/* ---------- 숫자 키패드 ---------- */
let pad = '', padPid = null, editing = null, fresh = false;
function openPad(item = null) {
  editing = item;
  padPid = item ? item.pid : book.current; // 직접 입력은 방금 찍은 품목이 기본. 화면에 보여주고 바꿀 수 있다
  pad = item ? format(item.w) : '';
  fresh = !!item; // 수정할 때 첫 숫자를 누르면 새로 입력
  $('padTitle').textContent = item ? '중량 수정' : '직접 입력';
  $('padDel').hidden = !item;
  drawPad();
  $('keypad').hidden = false;
}
function drawPad() {
  $('padItemName').textContent = book.label(padPid);
  const w = parseManual(pad);
  $('padVal').textContent = pad || '0';
  $('padOk').disabled = w === null;
  $('padOk').textContent = w === null ? '더하기' : `${format(w)} kg${editing ? '로 수정' : ' 더하기'}`;
  $('padMsg').textContent = pad && w === null ? '1~50 kg만 넣을 수 있어요' : '';
}
for (const k of ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', '지우기']) {
  const b = document.createElement('button');
  b.className = 'glass';
  b.textContent = k;
  b.onclick = () => {
    if (k === '지우기') pad = pad.slice(0, -1);
    else {
      const next = (fresh ? '' : pad) + k;
      if (/^\d{1,2}(\.\d?)?$/.test(next)) pad = next; // 소수 첫째 자리까지만
    }
    fresh = false;
    drawPad();
  };
  $('keys').append(b);
}
$('manual').onclick = () => openPad();
$('padOk').onclick = () => {
  const w = parseManual(pad);
  if (w === null) return;
  if (editing) {
    if (editing.w !== w) { editing.w = w; editing.by = '직접 수정'; }
    editing.pid = padPid;
    save(); render();
  } else add(w, '직접 입력', padPid);
  closePage($('keypad'));
};
$('padDel').onclick = () => {
  const it = editing;
  popup(`${format(it.w)} kg을 지울까요?`, '합계에서도 빠져요.', [
    ['그대로 두기'],
    ['지우기', () => { book.remove(it); save(); render(); closePage($('keypad')); }],
  ]);
};

/* ---------- 품목 고르기 ---------- */
let picked = null;
function openPick(fn) {
  picked = fn;
  $('picks').textContent = '';
  for (const pid of [...book.products.map((p) => p.id), null]) {
    const b = el('button', '', book.label(pid));
    b.onclick = () => { closePage($('pick')); picked(pid); };
    $('picks').append(b);
  }
  $('pick').hidden = false;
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
$('padItem').onclick = () => openPick((pid) => { padPid = pid; drawPad(); });

// 처음 보는 품목은 중량을 더한 뒤 이름을 한 번만 묻는다.
const asked = new Set();
function askName(pid, w) {
  asked.add(pid);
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
let audio = null;
function initAudio() {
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
  }
}

/* ---------- 음성 안내 ---------- */
let utter = null; // 아이폰에서 말하는 도중 사라지지 않게 붙잡아 둔다
function say(text) {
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

/* ---------- 바코드 결과 처리 ---------- */
const tracker = new Tracker();
let tipHold = 0, lastBad = 0;
function onTexts(texts) {
  const now = performance.now();
  if (busy()) return;
  const r = tracker.feed(texts, now, book.keys());
  if (r.type === 'add') {
    addBox(r.box);
    tip(`${format(r.box.tenths)} kg 더했어요`, 'ok');
    tipHold = now + 1200;
  } else if (r.type === 'duplicate') { beep(false); say('이미 찍은 바코드예요'); askDuplicate(r.box); }
  else if (r.type === 'held' && r.box.codes.length > 1 && linkMore(r.box.codes)) return;
  else if (now < tipHold) return;
  else if (r.type === 'held') tip('방금 찍은 박스예요. 다른 박스면 여기를 누르세요', 'ok', () => askDuplicate(r.box));
  else if (r.type === 'multi' || r.type === 'range') {
    tip(r.type === 'multi' ? '박스가 두 개 보여요. 하나만 비춰주세요' : '1~50 kg이 아니에요. 직접 입력해 주세요', 'warn');
    if (now - lastBad > 2500) { beep(false); say(r.type === 'multi' ? '박스가 두 개 보여요' : '중량을 직접 입력해 주세요'); }
    lastBad = now; tipHold = now + 700;
  } else if (r.type === 'none' && !tracker.held) tip('바코드 양끝이 다 보이게 비춰주세요');
}
function addBox(box) {
  const p = book.link(box.codes);
  const isNew = !p.name && !asked.has(p.id);
  add(box.tenths, '바코드', p.id, box.key, isNew ? ', 처음 보는 품목이에요' : '');
  if (isNew) askName(p.id, box.tenths);
}
// 같은 라벨의 다른 상품 번호가 나중에 읽히면 같은 품목으로 기억한다.
function linkMore(codes) {
  const before = JSON.stringify(book.products);
  book.link(codes);
  if (JSON.stringify(book.products) !== before) { save(); render($('plus').textContent); }
  return false;
}
function askDuplicate(box) {
  popup('이미 찍은 바코드예요', `${format(box.tenths)} kg, 아직 더하지 않았어요. 바코드가 똑같은 다른 박스일 때만 더해주세요.`, [
    ['같은 박스예요 (더하지 않기)'],
    [`다른 박스예요 (+${format(box.tenths)})`, () => addBox(box)],
  ]);
}

/* ---------- 카메라 ---------- */
const video = $('video'), canvas = document.createElement('canvas'), ctx = canvas.getContext('2d', { willReadFrequently: true });
let stream = null, worker = null, ready = false, waiting = false, n = 0, opening = false, sentAt = 0;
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
async function startCamera() {
  if (stream || opening) return;
  opening = true;
  initAudio(); say('스캔을 시작할게요'); startWorker(); // 누른 순간 말해야 이후 음성이 막히지 않음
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
    $('start').hidden = true;
    tip('바코드 양끝이 다 보이게 비춰주세요');
    if (navigator.wakeLock) navigator.wakeLock.request('screen').catch(() => {});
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
  $('torch').hidden = true;
  $('startMsg').textContent = msg;
  $('startBtn').textContent = '다시 시작';
  $('start').hidden = false;
}
$('startBtn').onclick = startCamera;
let torchOn = false;
$('torch').onclick = async () => {
  try {
    await stream.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: !torchOn }] });
    torchOn = !torchOn;
    $('torch').textContent = torchOn ? '조명 끄기' : '조명 켜기';
  } catch (e) { $('torch').hidden = true; }
};
document.addEventListener('visibilitychange', () => {
  if (document.hidden && stream) { torchOn = false; stopCamera('잠시 멈췄어요. 합계는 그대로 있어요.'); }
});

// 네모 근처를 읽는다. 바코드 끝이 조금만 잘려도 못 읽으므로 좌우는 보이는 화면 전체, 위아래는 네모보다 조금 넓게 쓴다.
function grab() {
  const v = video.getBoundingClientRect(), f = $('frame').getBoundingClientRect();
  const vw = video.videoWidth, vh = video.videoHeight;
  const s = Math.max(v.width / vw, v.height / vh); // object-fit: cover 배율
  const ox = (vw - v.width / s) / 2, oy = (vh - v.height / s) / 2;
  const top = Math.max(v.top, f.top - f.height * 0.1), bottom = Math.min(v.bottom, f.bottom + f.height * 0.1);
  const x = Math.max(0, ox), y = Math.max(0, oy + (top - v.top) / s);
  const w = Math.min(vw - x, v.width / s), h = Math.min(vh - y, (bottom - top) / s);
  const k = Math.min(2, 1300 / w); // 바코드 선이 충분히 굵어지도록 크기를 맞춤
  canvas.width = Math.round(w * k); canvas.height = Math.round(h * k);
  ctx.drawImage(video, x, y, w, h, 0, 0, canvas.width, canvas.height);
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}
setInterval(() => {
  if (!$('diag').hidden) $('diag').textContent = `${VERSION}\n영상 ${video.videoWidth}x${video.videoHeight} 자른 크기 ${canvas.width}x${canvas.height}\n읽기 ${stat.reads}회, ${stat.ms}ms\n${stat.last}\n${stat.err}`;
  const now = performance.now();
  if (waiting && now - sentAt > 8000) return workerFailed('읽기 응답 없음');
  if (!stream || !ready || waiting || busy() || !video.videoWidth) return;
  const img = grab();
  waiting = true; sentAt = now;
  worker.postMessage({ img, n: n++ }, [img.data.buffer]);
}, 60);

let taps = [];
$('title').onclick = () => {
  taps = [...taps.filter((t) => Date.now() - t < 2500), Date.now()];
  if (taps.length >= 5) { taps = []; $('diag').hidden = !$('diag').hidden; }
};
render();
