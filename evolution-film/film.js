// 타임라인과 장면. 108BPM: 한 걸음 = 한 박, 한 장면 = 2마디. 모든 프레임은 t만의 함수라 병렬 렌더가 가능하다.
const STRIDE = 60/108*2, BAR = STRIDE*2, DUR = BAR*20, FPS = 30, FRAMES = Math.round(DUR*FPS);
const NAMES = ['sahel','austral','habilis','erectus','sapiens','ice','farmer','modern'];
const START = [2,4,6,8,10,12,15,17].map(b => b*BAR);
const PPM = [540,530,505,420,415,375,400,420];
const RW0 = STRIDE*2.5, RW1 = BAR*2;                    // 되감기 구간
const ease = x => { x = clamp(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x+2, 3)/2; };

function era(t, half) {                                  // 연속적인 장면 번호
  if (t < RW0) return 7;
  if (t < RW1) return 7 * (1 - ease((t-RW0)/(RW1-RW0)));
  let e = 0; for (let i = 1; i < 8; i++) e += smooth(START[i]-half, START[i]+half, t); return e;
}
const sample = (arr, e) => { const i = Math.min(arr.length-2, Math.floor(e)); return mix(arr[i], arr[i+1], e-i); };
const SP = NAMES.map(n => SPECIES[n]);
const pull = t => { const l = t - START[7]; return smooth(.5, 2.2, l) * (1 - smooth(5.5, 6.6, l)); };   // 마지막 장면의 카메라 후퇴
const phase = t => t/STRIDE + (t < RW0 ? 0 : -6*ease((t-RW0)/(RW1-RW0)));
const ppmAt = t => sample(PPM, era(t, .6)) * lerp(1, .56, pull(t));
const scroll = (() => {                                  // 발 속도를 적분한 이동 거리(px)
  const n = Math.ceil(DUR*120)+2, a = new Float64Array(n);
  for (let i = 1; i < n; i++) { const t = i/120; a[i] = a[i-1] + (phase(t)-phase(t-1/120)) * strideLen(sample(SP, era(t, .6))) * ppmAt(t); }
  return t => { const x = clamp(t, 0, DUR)*120, i = Math.floor(x); return lerp(a[i], a[Math.min(n-1, i+1)], x-i); };
})();

// ───────── 공통 지면 ─────────
function ground(c, X, o) {
  c.fillStyle = lg(c, 0, GY-4, 0, H, [[0, o.g0], [.16, o.g1], [.75, o.g2], [1, o.g2]]); c.fillRect(0, GY-3, W, H-GY+3);
  if (o.dots) for (let i = 0; i < 170; i++) {
    const d = hash(i*1.37+3), k = .92 + d*1.5, x = mod(hash(i*2.9)*1500 - X*k, 1500) - 200, y = GY + 10 + d*d*400, s = 2 + d*11*hash(i*5.1);
    c.globalAlpha = .55*(1-d*.6); c.fillStyle = i%3 ? o.dots : o.lite || o.dots; c.beginPath(); c.ellipse(x, y, s*2.2, s*.55, 0, 0, TAU); c.fill();
  }
  c.globalAlpha = 1;
}
function tuft(key, col, n, h0, h1, lw) { return mk(key+col, 1600, h1+20, (c, w, h) => { c.fillStyle = col; grass(c, w, h, n, h0, h1, n, lw); }); }
function fore(key, col, draw) { return mk('fore'+key, 2400, 620, (c, w, h) => { c.filter = 'blur(7px)'; c.fillStyle = c.strokeStyle = col; draw(c, w, h); }); }
const foreGrass = (key, col, h1 = 300) => fore(key, col, (c, w, h) => { for (let k = 0; k < 5; k++) { const cx = (k+.5)*480; for (let i = 0; i < 26; i++) { const x = cx + (hash(k*31+i)-.5)*300, l = 90 + hash(k*7+i*3)*h1, b = (hash(i*5+k)-.4)*220; c.beginPath(); c.moveTo(x-8, h); c.quadraticCurveTo(x, h-l*.6, x+b, h-l); c.quadraticCurveTo(x+16, h-l*.5, x+9, h); c.fill(); } } });
function motes(c, t, n, col, a, vx, vy, sz) { c.fillStyle = col; for (let i = 0; i < n; i++) { const z = .4+hash(i*3.3), x = mod(hash(i)*1200 + (vx*t + 30*Math.sin(t*.7+i))*z, 1200)-60, y = mod(hash(i*1.7)*H + (vy*t + 24*Math.cos(t*.6+i*2))*z, H); c.globalAlpha = a*(.35+.65*Math.abs(Math.sin(t*1.3+i*1.9))); c.beginPath(); c.arc(x, y, sz*z, 0, TAU); c.fill(); } c.globalAlpha = 1; }

// ───────── 장면 ─────────  back: 인물 뒤, front: 인물 앞
const SCN = [
{ // 0 안개 낀 숲
  body:'#04100f', far:'#0d2523', rim:'255,240,180', l:[.55,-.83], ink:'#f6f0d8', shadow:.5,
  back(c, t, X) {
    sky(c, [[0,'#0b2a2c'],[.35,'#1f5650'],[.68,'#7fae86'],[.9,'#e9e2a8'],[1,'#f3e6b0']]);
    glow(c, 700, 980, 900, '255,240,170', .75);
    const L = (k, col, n, w0, h, par, y, a, leaf) => { const im = mk('jt'+k, 2000, 1500, (g, w) => { g.fillStyle = g.strokeStyle = col; for (let i = 0; i < n; i++) around(w, (i+.2+.6*hash(i+k*9))*w/n, x => jungleTree(g, x, 1490, h*(.85+.3*hash(i*3+k)), w0*(.7+.7*hash(i+k)), i*11+k*37+1, leaf)); for (let i = 0; i < n*2; i++) around(w, hash(i*7+k)*w, x => foliage(g, x, 1500-h*.92+hash(i)*110, 190, 90, 150, i+k*50, leaf*1.2)); }); c.globalAlpha = a; wrap(c, im, X*par, y-1490); c.globalAlpha = 1; };
    L(1, '#7fae8c', 12, 22, 1050, .07, GY-60, .75, 13); clouds(c, 3, '#e8edb8', X*.09+t*14, 900, 1700, 620, .55, .4, .75);
    L(2, '#417a68', 9, 34, 1250, .17, GY-30, .92, 17); clouds(c, 4, '#dfe9b0', X*.2+t*22, 1060, 1500, 480, .5, .42, .75);
    c.save(); c.globalCompositeOperation = 'screen';           // 빛줄기
    for (let i = 0; i < 7; i++) { const x = 330 + i*135 + 26*Math.sin(t*.3+i*2), w = 26 + 60*hash(i*7), a = (.1 + .13*hash(i+3)) * (.7+.3*Math.sin(t*.8+i*1.7)); c.fillStyle = lg(c, 0, 260, 0, GY, [[0,`rgba(255,246,190,0)`],[.25,`rgba(255,246,190,${a})`],[1,'rgba(255,246,190,0)']]); c.beginPath(); c.moveTo(x+260, 200); c.lineTo(x+260+w, 200); c.lineTo(x-280+w*3.2, GY); c.lineTo(x-280, GY); c.fill(); }
    c.restore();
    L(3, '#17403b', 5, 50, 1420, .42, GY+4, 1, 21);
    ground(c, X, {g0:'#b9c98a', g1:'#3f6a50', g2:'#071716', dots:'#0d2b27', lite:'#a9c98c'});
    wrap(c, tuft('g0', '#0d2b27', 420, 14, 74, 5), X, GY-88);
    motes(c, t, 34, '#fdf6c0', .8, 12, -16, 3.4);
  },
  front(c, t, X) { wrap(c, fore('0', '#030c0c', (g, w, h) => { for (let k = 0; k < 4; k++) for (let i = 0; i < 9; i++) { const x = (k+.4)*600, a = -Math.PI/2 + (i-4)*.3, l = 330 + 110*hash(i+k); g.lineWidth = 9; g.beginPath(); g.moveTo(x, h+40); const ex = x+Math.cos(a)*l, ey = h+30+Math.sin(a)*l*.8; g.quadraticCurveTo(x+Math.cos(a)*l*.4, h-l*.7, ex, ey+70); g.stroke(); for (let q = .25; q < 1; q += .07) for (const s of [-1,1]) { const u = 1-q, px = u*u*x+2*u*q*(x+Math.cos(a)*l*.4)+q*q*ex, py = u*u*(h+40)+2*u*q*(h-l*.7)+q*q*(ey+70); g.beginPath(); g.ellipse(px+s*16, py+16, 34*(1.1-q), 7, s*.75, 0, TAU); g.fill(); } } }), X*1.7, H-560); },
},
{ // 1 화산이 있는 황금 사바나
  body:'#1c0b04', far:'#4a2410', rim:'255,214,130', l:[.7,-.7], ink:'#fff1d2', shadow:.5,
  back(c, t, X) {
    sky(c, [[0,'#9a3d1c'],[.3,'#d9752a'],[.62,'#f6b44c'],[.88,'#fde3a0'],[1,'#fff0c2']]);
    glow(c, 800, 1010, 760, '255,236,170', .9); disc(c, 800, 1010, 92, '#fffbe6', '#ffeeb4');
    clouds(c, 5, '#ffd98c', X*.03+t*8, 640, 1900, 330, .55, .5, .8);
    c.save(); c.translate(-X*.035, 0);                         // 화산
    for (let i = 0; i < 26; i++) { const q = frac(i/26 + t*.018), r = 34 + q*170, x = 300 - q*330 + 24*Math.sin(i*2.4), y = 962 - Math.pow(q,.62)*380; c.globalAlpha = .34*Math.sin(Math.PI*Math.pow(q,.4)); c.fillStyle = rg(c, x, y, r, [[0,'#7d3a24'],[.6,'rgba(142,70,40,.7)'],[1,'rgba(150,80,40,0)']]); c.fillRect(x-r, y-r, 2*r, 2*r); }
    c.globalAlpha = 1; c.fillStyle = lg(c, 0, 960, 0, 1330, [[0,'#b8602f'],[1,'#f0b765']]);
    c.beginPath(); c.moveTo(-420,1340); c.bezierCurveTo(-60,1300,140,1130,246,968); c.lineTo(268,975); c.lineTo(300,966); c.lineTo(330,976); c.lineTo(352,966); c.bezierCurveTo(470,1140,680,1290,1120,1340); c.fill(); c.restore();
    glow(c, 300-X*.035, 965, 120, '255,120,40', .5+.2*Math.sin(t*5));
    wrap(c, ridge('r1', 2200, 300, {base:60, amp:170, f:4, sd:3, c0:'#e2984a', c1:'#f3c070'}), X*.06, GY-330);
    wrap(c, mk('ac1', 2200, 420, (g, w, h) => { g.fillStyle = g.strokeStyle = '#a4552a'; g.fillRect(0, h-46, w, 46); for (let i = 0; i < 10; i++) around(w, (i+hash(i))*w/10, x => acacia(g, x, h-42, 130+90*hash(i*3), i*7+2)); }), X*.16, GY-410);
    c.fillStyle = '#8a4420'; [[250,215,0],[430,245,.3],[1080,190,.6]].forEach(([x, s, o]) => { c.strokeStyle = '#8a4420'; giraffe(c, mod(x-X*.2+300, 1500)-200, GY-52, s, t*.45+o); });
    wrap(c, mk('ac2', 2600, 700, (g, w, h) => { g.fillStyle = g.strokeStyle = '#5a2a12'; for (let i = 0; i < 4; i++) around(w, (i+.3+.4*hash(i+4))*w/4, x => acacia(g, x, h-10, 470+130*hash(i*3+1), i*17+5)); }), X*.42+700, GY-694);
    ground(c, X, {g0:'#f3b95c', g1:'#b5672a', g2:'#2a1007', dots:'#6b3416', lite:'#ffd98a'});
    wrap(c, tuft('g1', '#5a2a12', 520, 20, 105, 5), X, GY-118);
    motes(c, t, 26, '#fff0bd', .7, -30, -10, 2.8);
  },
  front(c, t, X) { wrap(c, foreGrass('1', '#1c0a04'), X*1.7, H-600); },
},
{ // 2 홍학이 있는 호숫가
  body:'#1a0f1f', far:'#46324a', rim:'255,205,180', l:[-.55,-.83], ink:'#fff4ea', shadow:.45,
  back(c, t, X) {
    sky(c, [[0,'#31557e'],[.32,'#7b86a8'],[.6,'#e29a93'],[.8,'#ffc9a0'],[1,'#ffe3bf']]);
    glow(c, 270, 1120, 720, '255,214,170', .85); disc(c, 270, 1096, 74, '#fffaf0', '#ffe0b8');
    clouds(c, 7, '#ffd0c0', X*.03+t*9, 560, 2000, 420, .6, .47, .8); clouds(c, 8, '#fff0e0', X*.05+t*14, 850, 1500, 240, .5, .5, .8);
    const m1 = ridge('r2a', 2200, 300, {base:20, amp:270, f:3, sd:11, pow:1.4, c0:'#a77c98', c1:'#e6a9a2'}), m2 = ridge('r2b', 2200, 200, {base:12, amp:160, f:5, sd:14, c0:'#6f5478', c1:'#a87388'});
    wrap(c, m1, X*.04, 1200-300); wrap(c, m2, X*.09, 1200-198);
    c.fillStyle = lg(c, 0, 1200, 0, GY, [[0,'#ffd3ae'],[.35,'#d99aa0'],[1,'#5d6c92']]); c.fillRect(0, 1200, W, GY-1200);
    c.save(); c.beginPath(); c.rect(0, 1200, W, GY-1200); c.clip(); c.translate(0, 2400); c.scale(1, -1); c.globalAlpha = .42; wrap(c, m1, X*.04, 900); wrap(c, m2, X*.09, 1002); c.restore();
    c.save(); c.globalCompositeOperation = 'screen';
    for (let i = 0; i < 90; i++) { const d = hash(i*1.9), y = 1206+d*d*226, sx = Math.abs(hash(i*7)-.5)*2, wd = 14+d*60, x = 270 + (hash(i*3.3)-.5)*(90+d*330) + 12*Math.sin(t*1.7+i); c.globalAlpha = (.25+.55*Math.abs(Math.sin(t*2.1+i*2.6)))*(1-sx*.4); c.fillStyle = '#ffe9c9'; c.fillRect(x-wd/2, y, wd, 1.5+d*3); }
    for (let i = 0; i < 60; i++) { const d = hash(i*2.9), y = 1206+d*d*226, x = mod(hash(i*4.1)*1300-X*(.1+.4*d), 1300)-100; c.globalAlpha = .16; c.fillStyle = '#fff'; c.fillRect(x, y, 40+110*d, 1.5+d*2); }
    c.restore();
    for (let i = 0; i < 9; i++) { const x = mod(i*171+90*hash(i)-X*.24, 1540)-160, y = 1262+hash(i*3)*62, s = 118+44*hash(i*5); c.fillStyle = c.strokeStyle = '#c2506c'; flamingo(c, x, y, s, hash(i*9) > .5 ? 1 : -1); c.save(); c.globalAlpha = .28; c.translate(0, 2*y); c.scale(1, -1); flamingo(c, x, y, s*.8, hash(i*9) > .5 ? 1 : -1); c.restore(); }
    c.fillStyle = '#6a3f63'; for (let i = 0; i < 11; i++) bird(c, 1240-(t-START[2])*105-Math.abs(i-4)*48-i*12, 800+(i-4)*27+10*Math.sin(t*2+i), 25, t*2.3+i*.13);
    ground(c, X, {g0:'#d9a58c', g1:'#7c5568', g2:'#170e1c', dots:'#4d3448', lite:'#ffd9bd'});
    wrap(c, mk('reed', 1900, 330, (g, w, h) => { g.fillStyle = '#3b2540'; for (let k = 0; k < 5; k++) for (let i = 0; i < 24; i++) { const x = (k+.5)*380+(hash(k*9+i)-.5)*150, l = 80+hash(i*3+k)*230, b = (hash(i*7+k)-.4)*60; g.beginPath(); g.moveTo(x-3, h); g.quadraticCurveTo(x, h-l*.6, x+b, h-l); g.quadraticCurveTo(x+6, h-l*.6, x+4, h); g.fill(); if (i%5 === 0) { g.beginPath(); g.ellipse(x+b, h-l, 6, 24, b*.004, 0, TAU); g.fill(); } } }), X*.96, GY-326);
  },
  front(c, t, X) { wrap(c, foreGrass('2', '#120a17', 250), X*1.7+300, H-590); },
},
{ // 3 별밤과 횃불
  body:'#05060f', far:'#141a33', rim:'255,170,80', l:[.9,-.4], ink:'#fbf0dc', shadow:.2,
  back(c, t, X, env) {
    sky(c, [[0,'#050918'],[.4,'#0e1c40'],[.75,'#28406f'],[1,'#5b6c94']]);
    c.drawImage(mk('stars', W, 1500, g => { for (let i = 0; i < 1500; i++) { const b = hash(i*3.1), y = hash(i*1.3)*1500, band = i < 800 ? 540 + (y-700)*-.55 + (hash(i*5.5)+hash(i*8.8)-1)*260 : hash(i*2.2)*W; g.globalAlpha = (.2+.8*b*b)*(1-y/1700); g.fillStyle = ['#fff','#cfe0ff','#ffe8c8'][i%3]; g.beginPath(); g.arc(band, y, .7+1.9*Math.pow(b,7), 0, TAU); g.fill(); } }), 0, 0);
    c.save(); c.translate(540, 700); c.rotate(-1.07); clouds2(c, t); c.restore();
    c.fillStyle = '#fff'; for (let i = 0; i < 40; i++) { c.globalAlpha = .75*Math.pow(Math.abs(Math.sin(t*(1+hash(i))+i*2)), 3); c.beginPath(); c.arc(hash(i*9.1)*W, hash(i*4.7)*1000, 2.3, 0, TAU); c.fill(); } c.globalAlpha = 1;
    glow(c, 210, 930, 330, '200,220,255', .55); disc(c, 210, 930, 50, '#f6f8ff', '#cdd9f2');
    wrap(c, ridge('r3a', 2200, 420, {base:70, amp:340, f:3, sd:21, pow:1.5, c0:'#2b4270', c1:'#46598a'}), X*.05, GY-440);
    const r = ridge('r3b', 2400, 300, {base:80, amp:130, f:2, oct:4, sd:25, c0:'#131f42', c1:'#1b2a52'}); wrap(c, r, X*.12, GY-290);
    for (let i = 0; i < 6; i++) {                               // 멀리 능선을 넘는 무리
      const wx = 1010 - i*128 - X*.03, q = mod(wx + X*.12, 2400), y = GY-290 + 300-80-130*fbm1(q/2400, 2, 4, 25, .48) + 4;
      if (wx < -80 || wx > W+80) continue; c.save(); c.translate(wx, y); c.scale(58, 58); const f = drawFigure(c, i%2 ? env.er0 : SPECIES.erectus, t/STRIDE+i*.31, {color:'#0a122c'}); c.restore();
      if (f.tip && i%2 === 0) { const tx = wx+f.tip[0]*58, ty = y+f.tip[1]*58; glow(c, tx, ty, 78, '255,150,50', .75+.2*Math.sin(t*17+i)); flame(c, tx, ty, 13, t+i); }
    }
    ground(c, X, {g0:'#2a3358', g1:'#141b38', g2:'#04060f', dots:'#0a1028', lite:'#3c4872'});
    glow(c, env.fx, GY+30, 620, '255,130,45', .52+.05*Math.sin(t*13)+.03*Math.sin(t*29));
    wrap(c, tuft('g3', '#0a1028', 420, 14, 84, 5), X, GY-98);
  },
  front(c, t, X, env) {
    glow(c, env.fx, env.fy, 460, '255,140,50', .5+.06*Math.sin(t*15)+.04*Math.sin(t*31)); flame(c, env.fx, env.fy, 62, t);
    c.save(); c.globalCompositeOperation = 'screen'; for (let i = 0; i < 46; i++) { const q = frac(t*.55+hash(i)), x = env.fx - q*330*(.4+hash(i*3)) + 26*Math.sin(q*9+i), y = env.fy - q*430*(.4+hash(i*7)); c.globalAlpha = (1-q)*.95; c.fillStyle = q < .4 ? '#ffd27a' : '#ff7a2c'; c.beginPath(); c.arc(x, y, 3.2*(1-q*.6), 0, TAU); c.fill(); } c.restore(); c.globalAlpha = 1;
    wrap(c, foreGrass('3', '#02030a'), X*1.7, H-600);
  },
},
{ // 4 붉은 해돋이
  body:'#160406', far:'#4a1212', rim:'255,190,110', l:[.35,-.94], ink:'#fff0dc', shadow:.55,
  back(c, t, X) {
    sky(c, [[0,'#4a0f22'],[.35,'#a3252a'],[.68,'#e8562c'],[.9,'#ffa552'],[1,'#ffc878']]);
    glow(c, 590, 1090, 980, '255,170,80', .75); disc(c, 590, 1090-(t-START[4])*7, 300, '#fff3c4', '#ff9d42');
    clouds(c, 9, '#7c1a26', X*.03+t*7, 600, 1900, 420, .55, .5, .8); clouds(c, 10, '#ffb060', X*.04+t*10, 880, 1700, 250, .6, .5, .82);
    wrap(c, ridge('r4a', 2200, 320, {base:40, amp:210, f:3, sd:31, c0:'#c2412a', c1:'#f08a48'}), X*.05, GY-320);
    const bao = (g, x, y, s, sd) => { g.lineCap = 'round'; blob(g, [[x-s*.17,y+4],[x-s*.12,y-s*.2],[x-s*.12,y-s*.48],[x-s*.07,y-s*.62],[x+s*.07,y-s*.62],[x+s*.12,y-s*.45],[x+s*.12,y-s*.2],[x+s*.19,y+4]]); for (let i = 0; i < 6; i++) branch(g, x+(i-2.5)*s*.03, y-s*.52, -Math.PI/2+(i-2.5)*.38, s*.19, s*.06, 4, sd+i*3, s*.022); };
    wrap(c, mk('bao1', 2400, 640, (g, w, h) => { g.fillStyle = g.strokeStyle = '#7d1f1c'; g.fillRect(0, h-34, w, 34); [[260,330],[900,250],[1420,390],[2050,280]].forEach(([x, s], i) => bao(g, x, h-30, s, i*9+3)); }), X*.16-100, GY-628);
    c.save(); for (let i = 0; i < 5; i++) { const x = 1000-i*165-(t-START[4])*14, y = GY-34; c.save(); c.translate(x, y); c.scale(112, 112); drawFigure(c, i === 3 ? {...SPECIES.sapiens, spear:0, nArm:0} : SPECIES.sapiens, t/STRIDE+i*.37, {color:'#6b1719'}); c.restore(); } c.restore();
    ground(c, X, {g0:'#ff9a50', g1:'#a4321f', g2:'#1f0608', dots:'#6b1719', lite:'#ffb873'});
    wrap(c, tuft('g4', '#4d1010', 520, 18, 95, 5), X, GY-108); motes(c, t, 30, '#ffe0a0', .8, -22, -26, 3);
  },
  front(c, t, X) { wrap(c, foreGrass('4', '#140305'), X*1.7, H-600); },
},
{ // 5 빙하기
  body:'#101c2c', far:'#3d5268', rim:'255,255,255', l:[-.5,-.86], ink:'#10243a', shadow:.32, dark:1,
  back(c, t, X) {
    sky(c, [[0,'#8fb0c9'],[.4,'#b9cfdd'],[.75,'#dfe8ec'],[1,'#f4f4ef']]);
    glow(c, 300, 900, 620, '255,250,232', .9); disc(c, 300, 900, 58, '#fffef8', '#fffdf2');
    wrap(c, ridge('r5a', 2200, 620, {base:120, amp:640, f:4, sd:41, pow:1.7, gain:.55, c0:'#90aec4', c1:'#dbe6ea'}, (g, Y, w, h) => { g.globalCompositeOperation = 'source-atop'; for (let i = 0; i < 900; i++) { const x = hash(i)*w, y = Y(x) + hash(i*3)*170; g.globalAlpha = .28; g.fillStyle = i%2 ? '#fff' : '#6f92ad'; g.beginPath(); g.moveTo(x, y-20); g.lineTo(x+(i%2 ? -1 : 1)*(14+30*hash(i*7)), y+50+70*hash(i*5)); g.lineTo(x+4, y+24); g.fill(); } }), X*.04, GY-640);
    clouds(c, 11, '#ffffff', X*.06+t*50, 960, 1700, 420, .75, .4, .75);
    [[930,250,0],[640,205,.4],[1190,170,.7]].forEach(([x, s, o]) => { c.fillStyle = c.strokeStyle = '#7f98ab'; mammoth(c, mod(x-(t-START[5])*22+400, 1900)-400, GY-86, s, t*.42+o, '#e9eff0'); });
    wrap(c, ridge('r5b', 2400, 220, {base:60, amp:110, f:3, oct:4, sd:45, c0:'#c4d5df', c1:'#e9eff1'}), X*.2, GY-190);
    clouds(c, 12, '#f8fbfc', X*.25+t*90, 1190, 1500, 300, .8, .42, .75);
    ground(c, X, {g0:'#f1f5f5', g1:'#cfdde4', g2:'#6f8ba0', dots:'#b4c8d3', lite:'#ffffff'});
    snow(c, t, X, 150, 0);
  },
  front(c, t, X) { wrap(c, tint(cloudTex(12, .42, .75), 't12b', '#f4f8fa'), X*1.2+t*160, GY-20, 1700, 420); snow(c, t, X, 90, 1); },
},
{ // 6 문명의 타임랩스
  body:'#0c0a14', far:'#2c2636', rim:'255,215,160', l:[.6,-.8], ink:'#fff4e2', shadow:.45,
  back(c, t, X, env) {
    const p = env.civ, day = .5+.5*Math.cos(p*TAU*3), A = ['#101734','#2d3763','#87607e','#e0936f'], B = ['#4a8bab','#8ab8bd','#f1d9a5','#ffe9bd'];
    sky(c, A.map((a, i) => [[0,.4,.8,1][i], mixCol(a, B[i], day)]));
    const sa = p*3*TAU; for (const [o, r, a, b, g] of [[0,80,'#fffbe8','#ffe2a0','255,225,160'],[Math.PI,46,'#f4f7ff','#cfd9f0','190,205,240']]) { const x = 540+Math.sin(sa+o)*560, y = 1250-Math.cos(sa+o)*420; glow(c, x, y, 520, g, .6); disc(c, x, y, r, a, b); }
    clouds(c, 13, mixCol('#5a5478', '#fff0d8', Math.round(day*4)/4), t*420, 620, 1800, 400, .5, .5, .8);
    const haze = mixCol('#4d4668', '#c99c7c', Math.round(day*6)/6), dk = mixCol('#1b1730', '#6b4438', Math.round(day*6)/6);
    wrap(c, tint(ridge('r6', 2200, 260, {base:40, amp:180, f:3, sd:51, c0:'#fff', c1:'#fff'}), 'r6t', haze), t*110, GY-250);
    const cam = p*3560; c.fillStyle = c.strokeStyle = dk; c.fillRect(0, GY-34, W, 40);
    const rise = (x, w, f) => { const sx = x-cam; if (sx > W+40 || sx+w < -60) return; const k = 1-ease((W+30-sx)/360); c.save(); c.beginPath(); c.rect(sx-80, 0, w+160, GY-20); c.clip(); c.translate(sx, GY-26+k*420); f(); c.restore(); };
    [[180,190],[380,160],[560,210],[760,170]].forEach(([x, s], i) => rise(x, s, () => { blob(c, [[0,0],[s*.1,-s*.3],[s*.5,-s*.85],[s*.9,-s*.3],[s,0]]); c.lineWidth = 6; c.beginPath(); c.moveTo(s*.44,-s*.85); c.lineTo(s*.54,-s*.62); c.moveTo(s*.58,-s*.85); c.lineTo(s*.46,-s*.62); c.stroke(); }));
    rise(40, 1000, () => { for (let i = 0; i < 150; i++) { const x = i*6.6, h = 46+26*hash(i); c.lineWidth = 2; c.beginPath(); c.moveTo(x, 0); c.quadraticCurveTo(x, -h*.7, x+7, -h); c.stroke(); c.beginPath(); c.ellipse(x+7, -h, 3, 10, .4, 0, TAU); c.fill(); } });
    [[1060,420],[1360,300]].forEach(([x, s]) => rise(x, s, () => { c.beginPath(); c.moveTo(0,0); c.lineTo(s/2,-s*.64); c.lineTo(s,0); c.fill(); c.save(); c.globalAlpha = .25; c.fillStyle = '#ffd9a0'; c.beginPath(); c.moveTo(s/2,-s*.64); c.lineTo(s*.62,0); c.lineTo(s,0); c.fill(); c.restore(); }));
    rise(1700, 330, () => { c.fillRect(0,-26,330,26); c.fillRect(14,-190,302,26); for (let i = 0; i < 7; i++) c.fillRect(20+i*45,-170,20,150); c.beginPath(); c.moveTo(0,-188); c.lineTo(165,-258); c.lineTo(330,-188); c.fill(); });
    rise(2080, 340, () => { c.fillRect(20,-190,300,190); for (const [x, h, w] of [[0,290,64],[130,390,80],[276,310,64]]) { c.fillRect(x,-h,w,h); c.beginPath(); c.moveTo(x-9,-h); c.lineTo(x+w/2,-h-120); c.lineTo(x+w+9,-h); c.fill(); } for (let i = 0; i < 8; i++) c.fillRect(24+i*38,-206,20,18); });
    rise(2480, 420, () => { for (let i = 0; i < 4; i++) { c.beginPath(); c.moveTo(i*80,-120); c.lineTo(i*80+80,-185); c.lineTo(i*80+80,0); c.lineTo(i*80,0); c.fill(); } for (const x of [340,390]) { c.beginPath(); c.moveTo(x,0); c.lineTo(x+7,-400); c.lineTo(x+29,-400); c.lineTo(x+36,0); c.fill(); for (let q = 0; q < 12; q++) { const u = frac(q/12+t*.35), r = 18+u*75; const sx = x+18-u*230+9*Math.sin(q*3), sy = -405-u*170, R = r*1.5; c.save(); c.globalAlpha = .55*(1-u)*Math.min(1, u*8); c.fillStyle = rg(c, sx, sy, R, [[0, haze], [.45, haze+'aa'], [1, haze+'00']]); c.fillRect(sx-R, sy-R, 2*R, 2*R); c.restore(); } } });
    for (let i = 0; i < 26; i++) { const w = 80+60*hash(i*3), x = 2960+i*66; rise(x, w, () => tower(c, 0, 0, w, 260+hash(i*7)*560*Math.min(1, .4+i/12), i+60, 'rgba(255,222,150,.85)', .42)); }
    ground(c, X, {g0:mixCol('#4a3f5c', '#d8a878', day), g1:mixCol('#231e36', '#7d5344', day), g2:'#0d0a14', dots:'#30263c', lite:'#c09878'});
  }, front(c, t, X) { wrap(c, foreGrass('6', '#08060d', 200), X*1.7, H-580); },
},
{ // 7 오늘
  body:'#120c22', far:'#43305a', rim:'255,214,170', l:[.3,-.95], ink:'#fff6ea', shadow:.5,
  back(c, t, X) {
    sky(c, [[0,'#2b2f6b'],[.3,'#6a4d92'],[.58,'#e0768a'],[.8,'#ffae7d'],[1,'#ffdca6']]);
    glow(c, 560, 1010, 1000, '255,190,130', .8); disc(c, 560, 1010, 330, '#fff6d6', '#ffa974');
    clouds(c, 14, '#ff9f98', X*.03, 560, 2000, 400, .5, .5, .8); clouds(c, 15, '#fff0d0', X*.045, 1000, 1700, 200, .5, .52, .82);
    const city = (k, col, n, h0, h1, par, y, lit, la) => wrap(c, mk('ct'+k, 2400, 900, (g, w, h) => { g.fillStyle = col; for (let i = 0; i < n; i++) { const bw = w/n*(.75+.6*hash(i+k)); around(w, i*w/n, x => tower(g, x, h, bw, h0+(h1-h0)*Math.pow(hash(i*3+k*5), 1.8), i*7+k*13, lit, la)); } }), X*par, y-900);
    city(1, '#d98a98', 34, 120, 520, .04, GY-20, 0, 0); clouds(c, 16, '#ffc9a0', X*.05, 1120, 1600, 360, .7, .4, .75);
    city(2, '#9a5f88', 26, 90, 430, .09, GY-10, 'rgba(255,226,170,.7)', .14); city(3, '#5b3b70', 20, 60, 270, .18, GY, 'rgba(255,222,150,.9)', .24);
    ground(c, X, {g0:'#e9a184', g1:'#7a4a72', g2:'#130c24', dots:'#523560', lite:'#ffcf9f'});
    wrap(c, mk('rail', 1200, 640, (g, w, h) => { g.fillStyle = g.strokeStyle = '#2c1c45'; g.fillRect(0, h-104, w, 9); g.fillRect(0, h-18, w, 8); for (let i = 0; i < 40; i++) g.fillRect(i*30, h-100, 4, 100); for (let i = 0; i < 4; i++) g.fillRect(i*300, h-112, 13, 112); g.fillRect(600, h-560, 11, 560); g.lineWidth = 9; g.beginPath(); g.moveTo(605, h-555); g.quadraticCurveTo(610, h-610, 690, h-606); g.stroke(); g.fillRect(676, h-612, 62, 11); g.fillStyle = '#ffe9b8'; g.fillRect(682, h-601, 50, 5); }), X*.97, GY-636);
  }, front(c, t, X) { wrap(c, foreGrass('7', '#0c0718', 170), X*1.7, H-570); },
}];
const hex = h => [1,3,5].map(i => parseInt(h.slice(i, i+2), 16));
const mixCol = (a, b, t) => { const A = hex(a), B = hex(b); return '#' + A.map((v, i) => Math.round(lerp(v, B[i], t)).toString(16).padStart(2, '0')).join(''); };
function clouds2(c, t) { c.globalCompositeOperation = 'screen'; for (const [sd, lo, col, h, a, o] of [[17,.36,'#8fa6e0',440,.4,0],[18,.46,'#ffd9c4',250,.34,300],[21,.5,'#b9a0e8',330,.3,620]]) { const im = tint(cloudTex(sd, lo, .85, 5), 'mw'+sd, col); c.globalAlpha = a; for (let x = -1700+o; x < 1300; x += 860) c.drawImage(im, x, -h/2, 860, h); } c.globalAlpha = 1; }
function snow(c, t, X, n, f) { c.fillStyle = '#fff'; for (let i = 0; i < n; i++) { const z = f ? 1.3+hash(i)*1.6 : .3+hash(i)*.8, x = mod(hash(i*3.1)*1300 - X*(f ? 1.2 : .5)*z*.7 - t*230*z + 40*Math.sin(t*1.4+i), 1300)-100, y = mod(hash(i*5.7)*H + t*210*z, H+40)-20; c.globalAlpha = f ? .6 : .85; c.beginPath(); c.ellipse(x, y, (f ? 5.4 : 3.6)*z, (f ? 4 : 3.2)*z, .5, 0, TAU); c.fill(); } c.globalAlpha = 1; }
function flame(c, x, y, s, t) {
  c.save(); c.globalCompositeOperation = 'screen';
  for (const [k, col, a] of [[1,'#ff5a18',.85],[.72,'#ff9a2e',.95],[.42,'#fff0b0',1]]) { const f = n => Math.sin(t*n)*.5+Math.sin(t*n*1.7+1)*.5, h = s*2.5*k*(1+.13*f(19)), w = s*.62*k, sw = -s*.6*k + s*.2*f(9); c.globalAlpha = a; c.fillStyle = col; blob(c, [[x-w*.7,y+s*.12],[x-w*1.15,y-h*.22],[x-w*.6+sw*.4,y-h*.55],[x+sw,y-h],[x+w*.45+sw*.4,y-h*.5+s*.1*f(23)],[x+w*1.1,y-h*.2],[x+w*.6,y+s*.14]]); }
  c.restore();
}

// ───────── 인물 합성: 실루엣 + 역광 테두리 + 바닥 그림자 ─────────
const FW = 1100, FH = 1200, FX = 540, FY = 1100, fA = mk('_fa', FW, FH, () => {}), fB = mk('_fb', FW, FH, () => {});
function putFigure(c, s, ph, x, ppm, sc, o = {}) {
  const a = fA.getContext('2d'), b = fB.getContext('2d'); a.clearRect(0, 0, FW, FH); a.save(); a.translate(FX, FY); a.scale(ppm, ppm);
  const j = drawFigure(a, s, ph, {color: sc.body, far: sc.far, ...o}); a.restore();
  const al = o.alpha ?? 1; c.save(); c.globalAlpha = sc.shadow*al; c.translate(x, GY); c.transform(1, 0, -sc.l[0]*-.35, -.62, 0, 2); c.drawImage(fA, -FX, -FY); c.restore();
  c.globalAlpha = .5*al; c.fillStyle = rg(c, 0, 0, 1, [[0, sc.body], [1, 'rgba(0,0,0,0)']]); c.save(); c.translate(x, GY+4); c.scale(ppm*.42, 15); c.beginPath(); c.arc(0, 0, 1, 0, TAU); c.fill(); c.restore();
  c.globalAlpha = al; c.drawImage(fA, x-FX, GY-FY);
  for (const [w, al2] of [[4, .95], [15, .22]]) {
    b.globalCompositeOperation = 'source-over'; b.clearRect(0, 0, FW, FH); b.drawImage(fA, 0, 0); b.globalCompositeOperation = 'source-in'; b.fillStyle = `rgb(${sc.rim})`; b.fillRect(0, 0, FW, FH);
    b.globalCompositeOperation = 'destination-out'; b.drawImage(fA, -sc.l[0]*w, -sc.l[1]*w);
    c.globalAlpha = al*al2*(o.rim ?? 1); c.drawImage(fB, x-FX, GY-FY);
  }
  c.globalAlpha = 1; return j;
}

// ───────── 자막 ─────────
const F1 = 'Hahmlet', F2 = 'Noto Sans KR';
function text(c, s, x, y, size, w, fam, col, a, dark, ls = 0) {
  if (a <= .004) return 0; c.save(); c.globalAlpha = a; c.font = `${w} ${size}px "${fam}"`; c.letterSpacing = ls + 'px'; c.fillStyle = col;
  c.shadowColor = dark ? 'rgba(255,255,255,.55)' : 'rgba(0,0,0,.5)'; c.shadowBlur = dark ? 22 : 26; c.fillText(s, x, y); const m = c.measureText(s).width; c.restore(); return m;
}
const YEARS = [[START[0],7e6],[START[1]-.45,6.7e6],[START[1]+.25,3.2e6],[START[2]-.45,3e6],[START[2]+.25,2.4e6],[START[3]-.45,2.2e6],[START[3]+.25,1.9e6],[START[4]-.45,1e6],[START[4]+.25,3e5],[START[5]-.45,2e5],[START[5]+.25,5e4],[START[5]+3.1,4.6e4],[START[5]+3.8,4e4],[START[6]-.45,3.6e4],[START[6]+.25,1e4],[START[6]+1.45,5e3],[START[6]+2.7,250],[START[6]+3.7,30],[START[7],0]];
function years(t) {
  if (t < RW1) { const Y = [7e6,3.2e6,2.4e6,1.9e6,3e5,5e4,5e3,1], e = era(t, .3), i = Math.min(6, Math.floor(e)); return Y[i]*Math.pow(Y[i+1]/Y[i], e-i) - (e > 6.99 ? 1 : 0); }
  for (let i = 1; i < YEARS.length; i++) if (t < YEARS[i][0]) { const [a, y0] = YEARS[i-1], [b, y1] = YEARS[i]; return y0*Math.pow(Math.max(y1,1)/y0, smooth(a, b, t)); } return 0;
}
function counter(c, y, x, by, col, a, dark) {
  const st = y > 1e6 ? 1e4 : y > 1e5 ? 1e3 : y > 1e4 ? 100 : y > 1000 ? 10 : 1, s = (Math.round(y/st)*st).toLocaleString('en-US'), ds = []; let px = x;
  for (const ch of s) { const w = ch === ',' ? 34 : 80; c.save(); c.font = `800 128px "${F1}"`; const m = c.measureText(ch).width; c.restore(); ds.push([ch, px+(w-m)/2]); px += w; }
  c.save(); c.globalAlpha = a; c.font = `800 128px "${F1}"`; c.fillStyle = col;             // 그림자를 먼저 깔고 숫자를 얹는다
  for (const pass of [0, 1]) { c.shadowColor = pass ? 'transparent' : dark ? 'rgba(255,255,255,.55)' : 'rgba(0,0,0,.5)'; c.shadowBlur = pass ? 0 : 24; for (const [ch, x1] of ds) c.fillText(ch, x1, by); } c.restore();
  text(c, '년 전', px+16, by, 56, 700, F1, col, a, dark);
}
const CAP = [
  [0, 4.4, '사헬란트로푸스', '두 발로 걸었을지도 모르는 인류', '뇌 용량 약 370cc'],
  [1, 4.4, '오스트랄로피테쿠스', '숲을 나와 두 발로 걷다', '뇌 용량 약 450cc'],
  [2, 4.4, '호모 하빌리스', '돌을 깨 도구를 만들다', '뇌 용량 약 600cc'],
  [3, 4.4, '호모 에렉투스', '아프리카를 떠나고, 불을 다루다', '뇌 용량 약 900cc'],
  [4, 4.4, '호모 사피엔스', '우리와 같은 인류가 나타나다', '뇌 용량 약 1,350cc'],
  [5, 3.2, '네안데르탈인을 만나다', '같은 시대를 산 가까운 친척', '뇌 용량 약 1,500cc'],
  [5.5, 3.3, '그들은 사라졌지만', '아프리카 밖 사람들의 DNA에', '약 2%로 남았다'],
];
function titles(c, t) {
  const X0 = 84, win = (a, b, i = .4, o = .35) => smooth(a, a+i, t) * (1-smooth(b-o, b, t));
  let a = win(-1, RW0+.25, .1, .3); const up = (a, k = 26) => (1-a)*k;
  text(c, '당신의 이 걸음은', X0, 350, 84, 800, F1, '#fff6ea', a, 0, -2); const a2 = a*smooth(.55, .95, t); text(c, '700만 년 전에', X0, 470+up(a2), 100, 800, F1, '#ffe0a8', a2, 0, -2); text(c, '시작됐다', X0, 590+up(a2), 100, 800, F1, '#ffe0a8', a2, 0, -2);
  const e = era(t, .3), ca = win(RW0+.15, START[7]+.1, .3, .3); if (ca > 0) { const s = SCN[Math.round(e)]; counter(c, years(t), X0-6, 350, s.ink, ca, s.dark); }
  for (const [id, d, n, l, b] of CAP) {
    const s0 = START[Math.floor(id)] + (id % 1 ? 3.3 : .12), k = [0,.16,.34].map(o => win(s0+o, s0+d, .4, .3)), sc = SCN[Math.floor(id)];
    text(c, n, X0, 452+up(k[0]), 66, 700, F1, sc.ink, k[0], sc.dark, -1); text(c, l, X0, 528+up(k[1]), 43, 700, F2, sc.ink, k[1], sc.dark, -.5); text(c, b, X0, 594+up(k[2]), id % 1 ? 43 : 36, id % 1 ? 700 : 500, F2, sc.ink, k[2]*(id % 1 ? 1 : .86), sc.dark, -.5);
  }
  [['농사를 짓고',.12,1.5],['도시를 세우고',1.4,2.75],['기계를 돌리며',2.65,3.8],['오늘에 이르다',3.7,4.75]].forEach(([s, p, q]) => { const k = win(START[6]+p, START[6]+q, .25, .2); text(c, s, X0, 452+up(k), 66, 700, F1, '#fff4e2', k, 0, -1); });
  const z = START[7]; a = win(z+.9, z+6.35, .5, .35); text(c, '700만 년의 걸음이', X0, 350+up(a), 84, 800, F1, '#fff6ea', a, 0, -2); a = win(z+1.7, z+6.35, .5, .35); text(c, '지금, 당신이다', X0, 470+up(a), 100, 800, F1, '#ffe0a8', a, 0, -2);
  a = win(z+2.7, z+6.35, .5, .35); text(c, '진화는 한 줄이 아니라 여러 갈래로 뻗은 나무입니다', X0, 556, 34, 500, F2, '#fff6ea', a*.92, 0, -.5);
}

// ───────── 프레임 ─────────
const grain = [0,1,2,3].map(k => mk('gr'+k, 540, 960, c => { const im = c.createImageData(540, 960); let s = 77+k*999; for (let i = 0; i < im.data.length; i += 4) { s = (s*1103515245+12345) & 0x7fffffff; const v = (s >> 16) & 255; im.data[i] = im.data[i+1] = im.data[i+2] = v; im.data[i+3] = 255; } c.putImageData(im, 0, 0); }));
const layer = mk('_layer', W, H, () => {}), small = mk('_small', W/8, H/8, () => {});
const er0 = {...SPECIES.erectus, torch:0, nArm:0};
function strike(t) { const l = t-START[2]; let k = 0, sp = 9; for (const h of [STRIDE*1, STRIDE*1.5, STRIDE*2.5, STRIDE*3]) { const d = l-h; k += Math.exp(-Math.pow((d+.13)/.075, 2)); if (d >= 0) sp = Math.min(sp, d); } return [k, sp]; }

function renderFrame(cv, t) {
  const c = cv.getContext('2d'); c.setTransform(1,0,0,1,0,0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  const e = clamp(era(t, .42), 0, 7), me = era(t, .6), S = scroll(t), i0 = Math.min(6, Math.floor(e)), w = e-i0, rew = t > RW0 && t < RW1;
  const s = sample(SP, me), ppm = ppmAt(t), ph = phase(t), z = t-START[7], pl = pull(t), ice = smooth(START[5]-.3, START[5]+1.5, t)*(1-smooth(START[6]-.9, START[6]+.4, t));
  const wx = lerp(lerp(530, 320, ice), 812, pl) - 20*smooth(8*BAR-.4, 8*BAR+.6, t)*(1-smooth(10*BAR-.4, 10*BAR+.6, t));
  const [st, sp] = strike(t), over = {nSh: st*30*s.stone, nEl: st*22*s.stone};
  const jt = solve(s, ph, over), tv = rot(0, -.4*s.torch, 14*D2R);
  const env = { er0, fx: wx+(jt.nA.h[0]+.03+tv[0])*ppm, fy: GY+(jt.nA.h[1]-.03+tv[1])*ppm, civ: rew || t < RW0 ? 1-clamp((t-RW0)/.5) : clamp((t-START[6]+.3)/(BAR*2+.5)) };
  const loc = i => S - (i === 7 ? (t < RW1 ? 0 : scroll(DUR)) : scroll(START[i]+BAR));
  const paint = (g, fn) => { SCN[i0][fn](g, t, loc(i0), env); if (w > .004) { const l = layer.getContext('2d'); l.globalAlpha = 1; if (fn === 'front') l.clearRect(0, 0, W, H); SCN[i0+1][fn](l, t, loc(i0+1), env); } };
  // 뒤 배경(전환 중에는 두 장면을 섞는다)
  if (w > .996) SCN[i0+1].back(c, t, loc(i0+1), env); else { paint(c, 'back'); if (w > .004) { c.globalAlpha = w; c.drawImage(layer, 0, 0); c.globalAlpha = 1; } }
  if (rew) { const q = Math.sin(Math.PI*clamp((t-RW0)/(RW1-RW0))), l = layer.getContext('2d'); l.globalAlpha = 1; l.drawImage(cv, 0, 0); for (let k = 1; k < 7; k++) { c.globalAlpha = 1/(k+1); c.drawImage(layer, (k%2 ? 1 : -1)*Math.ceil(k/2)*52*q, 0); } c.globalAlpha = 1; }
  const A = SCN[i0], B = SCN[i0+1], R = A.rim.split(',').map((v, i) => Math.round(lerp(+v, +B.rim.split(',')[i], w)));
  const sc = { body: mixCol(A.body, B.body, w), far: mixCol(mixCol(A.far, B.far, w), mixCol(A.body, B.body, w), .4), rim: R.join(','), l: mix(A.l, B.l, w), shadow: lerp(A.shadow, B.shadow, w) };
  // 마지막 장면: 뒤를 따르는 조상들
  if (z > 0) ['sahel','austral','habilis','erectus'].forEach((n, i) => {
    const k = 3-i, a = smooth(1.3+k*STRIDE/2, 1.9+k*STRIDE/2, z) * (1-smooth(5.0+k*.1, 5.75+k*.1, z)); if (a < .01) return;
    const gone = smooth(5.0+k*.1, 6.1, z), sp2 = n === 'erectus' ? er0 : n === 'habilis' ? {...SPECIES.habilis, stone:0, nArm:0, fArm:0} : SPECIES[n];
    putFigure(c, sp2, ph+.17*(k+1), wx-(k+1)*172*lerp(1, .5, gone), 262, {...sc, body: mixCol(sc.body, '#8a5576', .12+.13*k), far: '#6d4068'}, {alpha: a*.94, rim: .9});
  });
  // 네안데르탈인
  const n0 = t-START[5]; if (n0 > -.2 && n0 < 6.4) { const x = lerp(1330, 745, 1-Math.pow(1-clamp((n0+.2)/2), 3)) - 760*smooth(3.5, 6.2, n0), a = 1-smooth(4.1, 5.5, n0); if (a > .01) putFigure(c, SPECIES.neander, ph+.33, x, ppm, sc, {alpha: a}); }
  putFigure(c, s, ph, wx, ppm, sc, over);
  if (s.stone > .5 && sp < .3) { const x = wx+(jt.nA.h[0]+.12)*ppm, y = GY+(jt.nA.h[1]-.03)*ppm; glow(c, x, y, 190, '255,225,170', .8*(1-sp/.3)); c.strokeStyle = '#fff2cc'; c.lineCap = 'round'; for (let i = 0; i < 16; i++) { const g = -hash(i*3)*Math.PI*1.1+.2, v = 260+420*hash(i*7), x1 = x+Math.cos(g)*v*sp, y1 = y+Math.sin(g)*v*sp+900*sp*sp; c.globalAlpha = 1-sp/.3; c.lineWidth = 3.2; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x1-Math.cos(g)*15, y1-Math.sin(g)*15); c.stroke(); } c.globalAlpha = 1; }
  // 변형될 때 몸에서 흩어지는 빛 가루
  for (let q = 1; q < 8; q++) { const d = t-START[q]+.55; if (d < 0 || d > 1.9) continue; const hgt = -jt.sk[1]*ppm; c.save(); if (!SCN[q].dark) c.globalCompositeOperation = 'screen'; c.fillStyle = SCN[q].dark ? '#5b7690' : `rgb(${sc.rim})`;
    for (let i = 0; i < 190; i++) { const b = d-hash(i*1.1)*.95, u = b/.95; if (u < 0 || u > 1) continue; const x = wx+(hash(i*2.3)-.5)*ppm*.34 - u*ppm*(.25+.75*hash(i*4.1)) + 14*Math.sin(u*7+i), y = GY-hash(i*3.7)*hgt*1.12 - u*u*110*hash(i*5.3); c.globalAlpha = Math.sin(Math.PI*Math.sqrt(u))*.9; c.beginPath(); c.arc(x, y, (1.4+3.2*hash(i*6.1))*(1-u*.5), 0, TAU); c.fill(); } c.restore(); }
  if (w > .996) SCN[i0+1].front(c, t, loc(i0+1), env); else { c.globalAlpha = 1; paint(c, 'front'); c.globalAlpha = 1; if (w > .004) { c.globalAlpha = w; c.drawImage(layer, 0, 0); c.globalAlpha = 1; } }
  // 후처리: 블룸, 비네트, 자막, 필름 그레인
  const m = small.getContext('2d'); m.globalAlpha = 1; m.filter = 'blur(5px)'; m.drawImage(cv, 0, 0, W/8, H/8); m.filter = 'none';
  c.globalCompositeOperation = 'soft-light'; c.globalAlpha = .4; c.imageSmoothingQuality = 'high'; c.drawImage(small, 0, 0, W, H); c.globalCompositeOperation = 'source-over'; c.globalAlpha = 1;
  const ice2 = i0 === 5 ? 1-w : i0 === 4 ? w : 0; c.fillStyle = lg(c, 0, 0, 0, H, [[0,`rgba(0,0,0,${.3*(1-ice2)})`],[.36,'rgba(0,0,0,0)'],[.78,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,.4)']]); c.fillRect(0, 0, W, H);
  titles(c, t);
  c.globalCompositeOperation = 'overlay'; c.globalAlpha = .07; c.drawImage(grain[Math.floor(t*FPS+.5)%4], 0, 0, W, H); c.globalCompositeOperation = 'source-over'; c.globalAlpha = 1;
}
