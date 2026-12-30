'use strict';
const VERSION = '새버전 2 음성 (2026-12-30)';
const { format, parseManual, toSpeech, Tracker } = BoxWeight;
const $ = (id) => document.getElementById(id);

/* ---------- 저장 ---------- */
const STORE = 'boxscan.items.v1';
let items = []; // { w: 0.1kg 단위 정수, by: '바코드'|'직접 입력', key: 박스 번호 또는 null, at: 시각 }
try {
  const saved = JSON.parse(localStorage.getItem(STORE) || '[]');
  if (Array.isArray(saved)) items = saved.filter((i) => i && Number.isInteger(i.w) && i.w > 0);
} catch (e) { /* 저장된 내용이 깨졌으면 빈 목록으로 시작 */ }
let saveWarned = false;
function save() {
  try { localStorage.setItem(STORE, JSON.stringify(items)); }
  catch (e) {
    if (saveWarned) return;
    saveWarned = true;
    popup('저장이 안 되고 있어요', '화면을 닫으면 목록이 사라질 수 있어요. 끝나면 바로 공유하기로 보내두세요.', [['알겠어요']]);
  }
}
const known = () => new Set(items.map((i) => i.key).filter(Boolean));

/* ---------- 화면 ---------- */
function render(plus = '') {
  const sum = format(items.reduce((a, i) => a + i.w, 0));
  $('sum').textContent = $('sum2').textContent = sum;
  $('count').textContent = $('count2').textContent = items.length + '박스';
  $('plus').textContent = plus;
  $('undo').disabled = !items.length;
  $('reset').disabled = $('share').disabled = !items.length;
}
function renderList() {
  const box = $('items');
  box.textContent = '';
  if (!items.length) {
    const p = document.createElement('p');
    p.textContent = '아직 더한 박스가 없어요.';
    box.append(p);
  }
  for (let n = items.length - 1; n >= 0; n--) {
    const it = items[n], b = document.createElement('button'), s = document.createElement('span'), w = document.createElement('b');
    s.textContent = `${n + 1} · ${it.by}`;
    w.textContent = format(it.w) + ' kg';
    b.append(s, w);
    b.onclick = () => openPad(it);
    box.append(b);
  }
}
function add(w, by, key = null) {
  items.push({ w, by, key, at: Date.now() });
  save(); render('+' + format(w)); beep(true); say(toSpeech(w));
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
function popup(title, text, buttons) {
  popOpen = true;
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
function closePage(page) { page.hidden = true; if (!$('list').hidden) renderList(); tracker.resume(performance.now()); }
const busy = () => popOpen || !$('list').hidden || !$('keypad').hidden;

$('openList').onclick = () => { renderList(); $('list').hidden = false; };
$('undo').onclick = () => {
  const last = items.pop();
  if (!last) return;
  save(); render('−' + format(last.w)); say(toSpeech(last.w) + ' 취소'); tip(`${format(last.w)} kg을 취소했어요`);
  tipHold = performance.now() + 2000;
};
$('reset').onclick = () => popup('전부 지울까요?', `${items.length}박스, ${$('sum').textContent} kg이 사라지고 되돌릴 수 없어요.`, [
  ['그대로 두기'],
  ['전부 지우기', () => { items = []; save(); render(); renderList(); }],
]);
$('share').onclick = async () => {
  const d = new Date();
  const text = `BoxScan ${d.getFullYear()}.${d.getMonth() + 1}.${d.getDate()}\n합계 ${$('sum').textContent} kg / ${items.length}박스\n\n` +
    items.map((i, n) => `${n + 1}. ${format(i.w)} kg${i.by === '바코드' ? '' : ' (직접 입력)'}`).join('\n');
  try {
    if (navigator.share) await navigator.share({ text });
    else { await navigator.clipboard.writeText(text); popup('복사했어요', '카톡이나 메모에 붙여넣으세요.', [['알겠어요']]); }
  } catch (e) {
    if (e.name !== 'AbortError') popup('공유하지 못했어요', '잠시 뒤 다시 눌러주세요. 목록은 그대로 있어요.', [['알겠어요']]);
  }
};

/* ---------- 숫자 키패드 ---------- */
let pad = '', editing = null, fresh = false;
function openPad(item = null) {
  editing = item;
  pad = item ? format(item.w) : '';
  fresh = !!item; // 수정할 때 첫 숫자를 누르면 새로 입력
  $('padTitle').textContent = item ? '중량 수정' : '직접 입력';
  $('padDel').hidden = !item;
  drawPad();
  $('keypad').hidden = false;
}
function drawPad() {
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
  if (editing) { if (editing.w !== w) { editing.w = w; editing.by = '직접 수정'; } save(); render(); }
  else add(w, '직접 입력');
  closePage($('keypad'));
};
$('padDel').onclick = () => {
  const it = editing;
  popup(`${format(it.w)} kg을 지울까요?`, '합계에서도 빠져요.', [
    ['그대로 두기'],
    ['지우기', () => { items = items.filter((i) => i !== it); save(); render(); closePage($('keypad')); }],
  ]);
};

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
  const r = tracker.feed(texts, now, known());
  if (r.type === 'add') {
    add(r.box.tenths, '바코드', r.box.key);
    tip(`${format(r.box.tenths)} kg 더했어요`, 'ok');
    tipHold = now + 1200;
  } else if (r.type === 'duplicate') { beep(false); say('이미 찍은 바코드예요'); askDuplicate(r.box); }
  else if (now < tipHold) return;
  else if (r.type === 'held') tip('방금 찍은 박스예요. 다른 박스면 여기를 누르세요', 'ok', () => askDuplicate(r.box));
  else if (r.type === 'multi' || r.type === 'range') {
    tip(r.type === 'multi' ? '박스가 두 개 보여요. 하나만 비춰주세요' : '1~50 kg이 아니에요. 직접 입력해 주세요', 'warn');
    if (now - lastBad > 2500) { beep(false); say(r.type === 'multi' ? '박스가 두 개 보여요' : '중량을 직접 입력해 주세요'); }
    lastBad = now; tipHold = now + 700;
  } else if (r.type === 'none' && !tracker.held) tip('바코드 양끝이 다 보이게 비춰주세요');
}
function askDuplicate(box) {
  popup('이미 찍은 바코드예요', `${format(box.tenths)} kg, 아직 더하지 않았어요. 바코드가 똑같은 다른 박스일 때만 더해주세요.`, [
    ['같은 박스예요 (더하지 않기)'],
    [`다른 박스예요 (+${format(box.tenths)})`, () => add(box.tenths, '바코드', box.key)],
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
