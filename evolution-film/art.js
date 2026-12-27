// 배경 재료: 노이즈 구름, 능선, 나무, 동물, 건물. 전부 수식과 좌표로 그린다.
const W = 1080, H = 1920, GY = 1440;
const cache = {};
function mk(key, w, h, draw) {
  if (cache[key]) return cache[key];
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); return cache[key] = c;
}
const mod = (a, n) => ((a % n) + n) % n;
function wrap(c, img, x, y, w = img.width, h = img.height) { for (let X = -mod(x, w); X < W; X += w) c.drawImage(img, X, y, w, h); }
// 가로로 이어지는(타일링) 1D/2D 값 노이즈
const vn = (x, per, sd) => { const i = Math.floor(x), f = x - i, u = f*f*(3-2*f); return lerp(hash(mod(i, per) + sd*57.3), hash(mod(i+1, per) + sd*57.3), u); };
function fbm1(u, f0, oct, sd, gain = .5) { let a = 1, s = 0, n = 0, f = f0; for (let o = 0; o < oct; o++) { s += a * vn(u*f, f, sd + o); n += a; a *= gain; f *= 2; } return s / n; }
function lg(c, x0, y0, x1, y1, stops) { const g = c.createLinearGradient(x0, y0, x1, y1); stops.forEach(([p, k]) => g.addColorStop(p, k)); return g; }
function rg(c, x, y, r, stops) { const g = c.createRadialGradient(x, y, 0, x, y, r); stops.forEach(([p, k]) => g.addColorStop(p, k)); return g; }
function sky(c, stops) { c.fillStyle = lg(c, 0, 0, 0, GY, stops); c.fillRect(0, 0, W, H); }
function glow(c, x, y, r, rgb, a, mode = 'screen') {
  c.save(); c.globalCompositeOperation = mode; c.globalAlpha = a;
  c.fillStyle = rg(c, x, y, r, [[0, `rgba(${rgb},1)`], [.25, `rgba(${rgb},.55)`], [.55, `rgba(${rgb},.18)`], [1, `rgba(${rgb},0)`]]); c.fillRect(x-r, y-r, 2*r, 2*r); c.restore();
}
function disc(c, x, y, r, a, b) { c.fillStyle = lg(c, 0, y-r, 0, y+r, [[0, a], [1, b]]); c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); }

// 구름 텍스처: 도메인 워핑한 fbm, 색은 틴트로
function cloudTex(sd, lo, hi, sx = 4, sy = 5) {
  return mk(`cl${sd}_${lo}_${sx}`, 768, 384, (c, w, h) => {
    const im = c.createImageData(w, h), P = 64, tab = new Float32Array(P*P*4).map((_, i) => hash(i + sd*991));
    const n2 = (x, y, px) => { const i = Math.floor(x), j = Math.floor(y), f = x-i, g = y-j, u = f*f*(3-2*f), v = g*g*(3-2*g), q = (a, b) => tab[mod(a, px) + mod(b, 128)*128 % (P*P*4)]; return lerp(lerp(q(i,j), q(i+1,j), u), lerp(q(i,j+1), q(i+1,j+1), u), v); };
    const f = (x, y, o) => { let s = 0, a = .5, k = 1, n = 0; for (; o--;) { s += a*n2(x*k, y*k, sx*k); n += a; a *= .52; k *= 2; } return s/n; };
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const u = x/w*sx, v = y/h*sy, wx = f(u+1.7, v+9.2, 3) - .5, d = f(u + wx*.9, v + wx*.6, 5);
      const e = Math.sin(Math.PI*y/h), a = smooth(lo, hi, d) * Math.pow(e, .8), i = (y*w+x)*4;
      im.data[i] = im.data[i+1] = im.data[i+2] = 255; im.data[i+3] = a*255;
    }
    c.putImageData(im, 0, 0);
  });
}
function tint(img, key, col) { return mk(key + col, img.width, img.height, c => { c.drawImage(img, 0, 0); c.globalCompositeOperation = 'source-in'; c.fillStyle = col; c.fillRect(0, 0, img.width, img.height); }); }
function clouds(c, sd, col, x, y, w, h, a, lo = .48, hi = .78, sx = 4) { c.globalAlpha = a; wrap(c, tint(cloudTex(sd, lo, hi, sx), `t${sd}_${lo}_${sx}`, col), x, y, w, h); c.globalAlpha = 1; }

function ridge(key, w, h, o, extra) {
  return mk(key, w, h, c => {
    const Y = x => h - o.base - o.amp * Math.pow(fbm1(mod(x, w)/w, o.f || 3, o.oct || 6, o.sd, o.gain || .48), o.pow || 1);
    c.fillStyle = lg(c, 0, 0, 0, h, [[0, o.c0], [1, o.c1]]); c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w; x += 2) c.lineTo(x, Y(x)); c.lineTo(w, h); c.fill();
    if (extra) extra(c, Y, w, h);
  });
}
const around = (w, x, f) => { for (const d of [-w, 0, w]) f(x + d); };

function acacia(c, x, y, s, sd) {
  c.save(); c.translate(x, y); c.scale(s, s); c.lineCap = 'round';
  const tips = [], lean = (hash(sd)-.5)*.16;
  c.lineWidth = .05; c.beginPath(); c.moveTo(-.02, .03); c.quadraticCurveTo(lean, -.2, lean*1.2, -.42); c.stroke();
  for (let i = 0; i < 7; i++) {
    const a = (i-3)/3 + (hash(sd+i)-.5)*.2, tx = lean*1.2 + a*.52, ty = -.78 - hash(sd+i*3)*.1 + Math.abs(a)*.08; c.lineWidth = .022;
    c.beginPath(); c.moveTo(lean*1.1, -.34 - .05*(i%3)); c.quadraticCurveTo(lean + a*.12, -.58, tx, ty); c.stroke(); tips.push([tx, ty]);
  }
  for (const [tx, ty] of tips) for (let k = 0; k < 70; k++) {
    const r = Math.sqrt(hash(sd+k*1.3+tx*9)), a = hash(sd+k*2.7+tx*5)*TAU;
    c.beginPath(); c.ellipse(tx + Math.cos(a)*r*.23, ty - .03 + Math.sin(a)*r*.055, .035*(.5+hash(k)), .014*(.5+hash(k+9)), 0, 0, TAU); c.fill();
  }
  c.restore();
}
function branch(c, x, y, a, l, w, d, sd, leaf) {
  const x1 = x + Math.cos(a)*l, y1 = y + Math.sin(a)*l; c.lineWidth = w; c.beginPath(); c.moveTo(x, y);
  c.quadraticCurveTo(x + Math.cos(a+.2)*l*.5, y + Math.sin(a+.2)*l*.5, x1, y1); c.stroke();
  if (!d) { if (leaf) for (let k = 0; k < 9; k++) { c.beginPath(); c.ellipse(x1 + (hash(sd+k)-.5)*leaf*3, y1 + (hash(sd+k+20)-.5)*leaf*2, leaf*.42, leaf*.2, hash(sd+k+5)*3, 0, TAU); c.fill(); } return; }
  for (let i = 0; i < 2 + (hash(sd) > .6 ? 1 : 0); i++) branch(c, x1, y1, a + (hash(sd*1.7+i*13)-.5)*1.5, l*(.62+.2*hash(sd+i)), w*.62, d-1, sd*1.31+i*7+1, leaf);
}
function jungleTree(c, x, y, h, w, sd, leaf) {
  c.lineCap = 'round'; const b = (hash(sd)-.5)*w*2;
  c.beginPath(); c.moveTo(x-w*1.9, y+6); c.quadraticCurveTo(x-w*.6, y-h*.05, x-w*.5, y-h*.22); c.quadraticCurveTo(x-w*.45+b, y-h*.6, x-w*.34+b, y-h);
  c.lineTo(x+w*.34+b, y-h); c.quadraticCurveTo(x+w*.42+b, y-h*.6, x+w*.5, y-h*.22); c.quadraticCurveTo(x+w*.7, y-h*.05, x+w*2.1, y+6); c.fill();
  for (let i = 0; i < 5; i++) { const s = i%2 ? 1 : -1, yy = y - h*(.5+.1*i); branch(c, x+b*.8, yy, -Math.PI/2 + s*(.7+.4*hash(sd+i)), h*.13, w*.3, 3, sd+i*5, leaf); }
}
function foliage(c, x, y, rx, ry, n, sd, leaf) { for (let k = 0; k < n; k++) { const a = hash(sd+k*1.1)*TAU, r = Math.sqrt(hash(sd+k*2.3)); c.beginPath(); c.ellipse(x+Math.cos(a)*r*rx, y+Math.sin(a)*r*ry, leaf*(.6+hash(k)), leaf*.36*(.6+hash(k+3)), hash(sd+k*3.1)*3, 0, TAU); c.fill(); } }
function grass(c, w, y, n, hMin, hMax, sd, lw = 3) {
  for (let i = 0; i < n; i++) { const x0 = hash(sd+i)*w, h = lerp(hMin, hMax, Math.pow(hash(sd+i*2.1), 2)), b = (hash(sd+i*3.7)-.35)*h*.6;
    around(w, x0, x => { if (x < -99 || x > w+99) return; c.beginPath(); c.moveTo(x-lw/2, y); c.quadraticCurveTo(x+b*.2, y-h*.6, x+b, y-h); c.quadraticCurveTo(x+b*.2+lw, y-h*.55, x+lw/2, y); c.fill(); }); }
}
function giraffe(c, x, y, s, ph) {
  c.save(); c.translate(x, y); c.scale(s, s); c.lineCap = 'round';
  spline(c, [[-.22,-.5],[-.1,-.56],[.04,-.61],[.11,-.72],[.18,-.9],[.21,-.985],[.26,-1],[.36,-.93],[.36,-.9],[.27,-.915],[.235,-.8],[.19,-.6],[.15,-.47],[.05,-.42],[-.14,-.42],[-.23,-.43]]);
  c.lineWidth = .013; c.beginPath(); c.moveTo(.225,-.98); c.lineTo(.21,-1.04); c.moveTo(.25,-.99); c.lineTo(.245,-1.045); c.moveTo(-.22,-.5); c.quadraticCurveTo(-.28,-.4,-.26,-.27); c.stroke();
  [[-.19,0],[-.14,.5],[.09,.25],[.13,.75]].forEach(([lx, o]) => { const a = Math.sin((ph+o)*TAU)*.05; c.lineWidth = .036; c.beginPath(); c.moveTo(lx,-.46); c.lineTo(lx+a*.5,-.24); c.stroke(); c.lineWidth = .02; c.beginPath(); c.moveTo(lx+a*.5,-.24); c.lineTo(lx+a,0); c.stroke(); });
  c.restore();
}
function mammoth(c, x, y, s, ph, tusk) {
  c.save(); c.translate(x, y); c.scale(s, s); c.lineCap = 'round';
  [[-.46,0],[-.34,.5],[.06,.25],[.18,.75]].forEach(([lx, o]) => { const a = Math.sin((ph+o)*TAU)*.06; c.lineWidth = .15; c.beginPath(); c.moveTo(lx,-.35); c.lineTo(lx+a,-.075); c.stroke(); });
  spline(c, [[-.62,-.5],[-.55,-.66],[-.33,-.79],[-.06,-.93],[.09,-.93],[.2,-.87],[.29,-1.02],[.39,-1],[.47,-.82],[.53,-.6],[.55,-.36],[.555,-.17],[.62,-.1],[.6,-.05],[.51,-.06],[.475,-.2],[.455,-.4],[.4,-.47],[.31,-.46],[.24,-.3],[.08,-.22],[-.2,-.2],[-.48,-.24],[-.62,-.33]]);
  const u = [[.3,-.42],[.24,-.3],[.08,-.22],[-.2,-.2],[-.48,-.24],[-.6,-.33]]; u._sg = -1; hairs(c, u, 1, 1, 33, [0,1], .13);
  c.strokeStyle = tusk; c.lineWidth = .034; c.beginPath(); c.moveTo(.43,-.5); c.bezierCurveTo(.52,-.2,.8,-.12,.86,-.42); c.stroke(); c.restore();
}
function bird(c, x, y, s, fl) { const a = Math.sin(fl*TAU)*.5; c.beginPath(); c.moveTo(x-s, y-a*s); c.quadraticCurveTo(x-s*.4, y-s*.28-a*s*.3, x, y); c.quadraticCurveTo(x+s*.4, y-s*.28-a*s*.3, x+s, y-a*s); c.quadraticCurveTo(x+s*.4, y-s*.1-a*s*.2, x, y+s*.13); c.quadraticCurveTo(x-s*.4, y-s*.1-a*s*.2, x-s, y-a*s); c.fill(); }
function flamingo(c, x, y, s, f) {
  c.save(); c.translate(x, y); c.scale(s*f, s); c.lineCap = 'round'; c.lineWidth = .022; c.beginPath(); c.moveTo(0,-.5); c.lineTo(.01,0); c.moveTo(-.05,-.5); c.lineTo(-.09,-.27); c.lineTo(-.02,-.22); c.stroke();
  spline(c, [[-.25,-.52],[-.1,-.64],[.1,-.62],[.14,-.54],[.02,-.47],[-.12,-.48]]); c.lineWidth = .034; c.beginPath(); c.moveTo(.1,-.58); c.bezierCurveTo(.32,-.62,.04,-.84,.18,-.95); c.stroke();
  spline(c, [[.15,-.98],[.22,-.98],[.28,-.92],[.29,-.86],[.25,-.88],[.2,-.92]]); c.restore();
}
function tower(c, x, y, w, h, sd, lit, litA) {
  const t = Math.floor(hash(sd)*5); c.fillRect(x, y-h, w, h);
  if (t === 1) { c.fillRect(x+w*.18, y-h-w*.3, w*.64, w*.32); c.fillRect(x+w*.47, y-h-w*1.1, w*.05, w); }
  if (t === 2) { c.beginPath(); c.moveTo(x, y-h+1); c.lineTo(x+w, y-h+1); c.lineTo(x+w, y-h-w*.55); c.fill(); }
  if (t === 3) { c.fillRect(x+w*.12, y-h-w*.2, w*.76, w*.22); c.fillRect(x+w*.28, y-h-w*.42, w*.44, w*.25); c.beginPath(); c.moveTo(x+w*.42, y-h-w*.4); c.lineTo(x+w*.5, y-h-w*1.7); c.lineTo(x+w*.58, y-h-w*.4); c.fill(); }
  if (t === 4) { c.beginPath(); c.ellipse(x+w/2, y-h+1, w/2, w*.35, 0, Math.PI, TAU); c.fill(); }
  if (lit) { const f = c.fillStyle; c.fillStyle = lit; const n = Math.max(3, Math.floor(w/13)); for (let j = 0; j < h/17-1; j++) for (let i = 0; i < n; i++) if (hash(sd+i*3.1+j*17.7) < litA) c.fillRect(x + (i+.5)*w/n - 2.5, y-h+12+j*17, 5, 7); c.fillStyle = f; }
}
