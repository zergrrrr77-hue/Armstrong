// 인물: 종마다 다른 골격 치수(미터)와 두개골 옆모습을 가진 하나의 뼈대.
// 모든 값이 숫자라서 두 종 사이를 그대로 보간하면 변형(모핑)이 된다.
const D2R = Math.PI / 180, TAU = Math.PI * 2;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const frac = x => x - Math.floor(x);
const hash = n => frac(Math.sin(n * 127.1 + 311.7) * 43758.5453);
function mix(a, b, t) {
  if (typeof a === 'number') return a + (b - a) * t;
  if (Array.isArray(a)) return a.map((v, i) => mix(v, b[i], t));
  const o = {}; for (const k in a) o[k] = mix(a[k], b[k], t); return o;
}

// 머리 옆모습: 목덜미→뒤통수→정수리→이마→눈썹뼈→코→입→턱→목. 원점은 두개골 바닥
const HEAD = {
  sahel: [[-.055,-.045],[-.084,-.003],[-.088,.024],[-.056,.052],[-.006,.062],[.034,.052],[.058,.045],[.09,.042],[.079,.018],[.093,-.01],[.116,-.028],[.142,-.05],[.131,-.072],[.1,-.084],[.072,-.09],[.028,-.088],[-.006,-.052]],
  austral: [[-.05,-.05],[-.076,-.005],[-.082,.026],[-.053,.061],[-.004,.073],[.036,.061],[.06,.046],[.082,.037],[.074,.018],[.092,-.008],[.112,-.026],[.137,-.046],[.127,-.067],[.099,-.08],[.074,-.088],[.032,-.088],[-.004,-.055]],
  habilis: [[-.05,-.05],[-.082,-.005],[-.092,.03],[-.062,.072],[-.005,.088],[.044,.075],[.07,.056],[.09,.041],[.08,.022],[.101,-.006],[.108,-.022],[.124,-.042],[.116,-.06],[.096,-.073],[.077,-.086],[.036,-.088],[-.002,-.055]],
  erectus: [[-.06,-.055],[-.102,-.005],[-.115,.032],[-.077,.08],[-.01,.099],[.05,.083],[.08,.063],[.11,.052],[.096,.028],[.123,-.008],[.118,-.024],[.13,-.042],[.122,-.06],[.105,-.075],[.09,-.092],[.045,-.096],[0,-.06]],
  neander: [[-.06,-.06],[-.106,-.005],[-.131,.036],[-.087,.096],[-.01,.119],[.055,.098],[.088,.07],[.115,.05],[.102,.028],[.145,-.01],[.121,-.026],[.123,-.042],[.115,-.058],[.101,-.071],[.09,-.092],[.05,-.099],[0,-.06]],
  sapiens: [[-.055,-.06],[-.085,-.01],[-.101,.045],[-.077,.107],[-.01,.139],[.055,.122],[.088,.08],[.095,.046],[.089,.028],[.119,-.005],[.1,-.02],[.106,-.034],[.101,-.05],[.092,-.062],[.097,-.086],[.06,-.1],[.005,-.06]],
};
const BASE = {
  thigh:.44, shin:.43, ank:.075, foot:.25, spine:.53, neck:.105, uarm:.31, farm:.26, hand:.17,
  lean:3, neckAng:14, head:0, hipK:.985, step:.31, lift:.05, thick:1, belly:0, glute:1, chest:1,
  armBase:0, armAmp:18, elbow:18, nArm:0, nSh:0, nEl:0, fArm:0, fSh:0, fEl:0,
  fur:0, hair:.012, stone:0, torch:0, spear:0, cloak:0, tunic:0, modern:0,
};
const SPECIES = {
  sahel:   {...BASE, headP:HEAD.sahel, thigh:.27, shin:.245, ank:.06, foot:.225, spine:.46, neck:.07, uarm:.29, farm:.29, hand:.19, lean:27, neckAng:52, head:-4, hipK:.86, step:.17, lift:.05, thick:.93, belly:.03, glute:.45, chest:1.08, armBase:4, armAmp:14, elbow:22, fur:1, hair:.006},
  austral: {...BASE, headP:HEAD.austral, thigh:.285, shin:.265, ank:.06, foot:.215, spine:.42, neck:.075, uarm:.255, farm:.24, hand:.165, lean:12, neckAng:36, head:-2, hipK:.94, step:.2, lift:.05, thick:.86, belly:.035, glute:.65, chest:.98, armBase:2, armAmp:17, elbow:20, fur:.75, hair:.006},
  habilis: {...BASE, headP:HEAD.habilis, thigh:.32, shin:.3, ank:.06, foot:.22, spine:.42, neck:.08, uarm:.265, farm:.235, hand:.165, lean:9, neckAng:30, head:0, hipK:.955, step:.22, thick:.86, belly:.02, glute:.75, chest:.96, armAmp:14, elbow:30, nArm:1, nSh:26, nEl:78, fArm:1, fSh:30, fEl:66, fur:.5, hair:.01, stone:1},
  erectus: {...BASE, headP:HEAD.erectus, thigh:.44, shin:.42, spine:.5, neck:.095, lean:5, neckAng:22, head:0, step:.31, thick:.97, glute:.95, chest:1.05, nArm:1, nSh:34, nEl:72, hair:.014, torch:1},
  sapiens: {...BASE, headP:HEAD.sapiens, nArm:1, nSh:12, nEl:66, hair:.022, thick:.92, spear:1},
  ice:     {...BASE, headP:HEAD.sapiens, nArm:1, nSh:12, nEl:66, hair:.016, spear:1, cloak:1, lean:6},
  farmer:  {...BASE, headP:HEAD.sapiens, hair:.02, tunic:1, thick:.95},
  modern:  {...BASE, headP:HEAD.sapiens, hair:.017, modern:1, lean:2, armAmp:19, elbow:22},
  neander: {...BASE, headP:HEAD.neander, thigh:.4, shin:.35, spine:.53, neck:.075, uarm:.29, farm:.235, lean:8, neckAng:32, hipK:.965, step:.265, thick:1.17, chest:1.14, hair:.02, cloak:.85, armAmp:18, elbow:26},
};
// 골격 치수에서 계산한 걸음 길이: 발이 땅에서 미끄러지지 않도록 배경 속도와 묶는다
const STANCE = .62;
const strideLen = s => 2 * s.step / STANCE;

const rot = (x, y, a) => { const c = Math.cos(a), s = Math.sin(a); return [x * c - y * s, x * s + y * c]; };
const dir = a => [Math.sin(a * D2R), Math.cos(a * D2R)];

function legFoot(s, ph) {
  const p = frac(ph), A = s.step, hr = 46, hs = 17;
  const ball = .52 * s.foot, heel = -.24 * s.foot;
  const at = u => {
    const pitch = u < .14 ? lerp(hs, 0, u / .14) : u < .5 ? 0 : -hr * Math.pow((u - .5) / .5, 1.7);
    const x = A - 2 * A * u, px = pitch > 0 ? heel : ball;
    const v = rot(-px, -s.ank, -pitch * D2R);
    return { x: x + px + v[0], y: v[1], pitch };
  };
  if (p < STANCE) return at(p / STANCE);
  const w = (p - STANCE) / (1 - STANCE), a = at(1), b = at(0), m = -2 * A * (1 - STANCE) / STANCE;
  const w2 = w * w, w3 = w2 * w;
  return {
    x: (2*w3 - 3*w2 + 1) * a.x + (w3 - 2*w2 + w) * m + (3*w2 - 2*w3) * b.x + (w3 - w2) * m,
    y: lerp(a.y, b.y, smooth(0, 1, w)) - Math.sin(Math.PI * w) * s.lift * .7,
    pitch: lerp(a.pitch, b.pitch, smooth(0, .85, w)),
  };
}
function solve(s, ph, over = {}) {
  const L = s.thigh + s.shin, nF = legFoot(s, ph), fF = legFoot(s, ph + .5);
  let hy = -(s.hipK * L + s.ank);
  for (const f of [nF, fF]) {                       // 다리가 닿지 않으면 골반을 낮춘다
    const need = f.y - Math.sqrt(Math.max(.01, (.992 * L) ** 2 - f.x * f.x)), k = .012;
    const d = (need - hy) / k; hy = hy + k * (d > 30 ? d : Math.log(1 + Math.exp(d)));
  }
  const hip = [0, hy];
  const knee = f => {
    const dx = f.x - hip[0], dy = f.y - hip[1], d = Math.min(Math.hypot(dx, dy), L * .999);
    const a = Math.acos(clamp((s.thigh ** 2 + d * d - s.shin ** 2) / (2 * s.thigh * d), -1, 1));
    const th = Math.atan2(dx, dy) + a;
    return [hip[0] + Math.sin(th) * s.thigh, hip[1] + Math.cos(th) * s.thigh];
  };
  const ln = s.lean + 1.2 * Math.cos(ph * TAU * 2), up = [Math.sin(ln * D2R), -Math.cos(ln * D2R)];
  const front = [-up[1], up[0]];
  const nb = [hip[0] + up[0] * s.spine, hip[1] + up[1] * s.spine];
  const na = s.neckAng * D2R, sk = [nb[0] + Math.sin(na) * s.neck, nb[1] - Math.cos(na) * s.neck];
  const sh = [hip[0] + up[0] * s.spine * .86, hip[1] + up[1] * s.spine * .86];
  const arm = (sg, w, shA, elA) => {
    const c = -Math.cos(ph * TAU) * sg;
    const a1 = lerp(s.armBase + s.armAmp * c, shA + s.armAmp * .22 * c, w);
    const a2 = a1 + lerp(s.elbow + 6 * c, elA + 3 * c, w);
    const d1 = dir(a1), d2 = dir(a2), e = [sh[0] + d1[0] * s.uarm, sh[1] + d1[1] * s.uarm];
    return { s: sh, e, h: [e[0] + d2[0] * s.farm, e[1] + d2[1] * s.farm], a: a2 };
  };
  return { hip, up, front, nb, sk, sh, nF, fF, nK: knee(nF), fK: knee(fF),
    nA: arm(1, s.nArm, s.nSh + (over.nSh || 0), s.nEl + (over.nEl || 0)), fA: arm(-1, s.fArm, s.fSh, s.fEl) };
}

// 점들을 부드럽게 잇는 닫힌 곡선
function blob(c, p) {
  const n = p.length; c.beginPath(); c.moveTo((p[n-1][0] + p[0][0]) / 2, (p[n-1][1] + p[0][1]) / 2);
  for (let i = 0; i < n; i++) { const q = p[(i + 1) % n]; c.quadraticCurveTo(p[i][0], p[i][1], (p[i][0] + q[0]) / 2, (p[i][1] + q[1]) / 2); }
  c.closePath(); c.fill();
}
function spline(c, p, move = true) {              // 점을 정확히 지나는 곡선(두개골용)
  const n = p.length; c.beginPath(); c.moveTo(...p[0]);
  for (let i = 0; i < n; i++) {
    const a = p[(i-1+n)%n], b = p[i], d = p[(i+1)%n], e = p[(i+2)%n], k = 1/6;
    c.bezierCurveTo(b[0]+(d[0]-a[0])*k, b[1]+(d[1]-a[1])*k, d[0]-(e[0]-b[0])*k, d[1]-(e[1]-b[1])*k, d[0], d[1]);
  }
  c.closePath(); c.fill();
}
// 뼈를 따라 앞/뒤 두께를 준 근육 형태
function limb(c, a, b, prof, th, fur, seed) {
  { const p0 = prof[0], p1 = prof.at(-1); prof = [[-.07,p0[1]*.8,p0[2]*.8], ...prof, [1.07,p1[1]*.8,p1[2]*.8]]; }
  const dx = b[0]-a[0], dy = b[1]-a[1], l = Math.hypot(dx, dy) || 1, ux = dx/l, uy = dy/l, fx = uy, fy = -ux;
  const F = prof.map(([t, f]) => [a[0]+dx*t+fx*f*th, a[1]+dy*t+fy*f*th]);
  const B = prof.map(([t, , k]) => [a[0]+dx*t-fx*k*th, a[1]+dy*t-fy*k*th]).reverse();
  blob(c, [...F, ...B]);
  for (const [p, r] of [[a, (prof[1][1]+prof[1][2])/2], [b, (prof.at(-2)[1]+prof.at(-2)[2])/2]]) { c.beginPath(); c.arc(p[0], p[1], r*th*.86, 0, TAU); c.fill(); }
  if (fur > .02) { hairs(c, F, 1, fur, seed, [ux, uy]); B._sg = 1; hairs(c, B, 1, fur, seed + 50, [ux, uy]); }
}
function hairs(c, pts, _n, amt, seed, flow, len = .026) {
  c.lineWidth = .0046; c.lineCap = 'round'; c.beginPath();
  let k = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i], [bx, by] = pts[i+1], d = Math.hypot(bx-ax, by-ay), n = Math.ceil(d / .0045);
    const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length;
    let nx = (by-ay)/d, ny = -(bx-ax)/d;
    for (let j = 0; j < n; j++, k++) {
      const t = (j + hash(seed + k)) / n, x = lerp(ax, bx, t), y = lerp(ay, by, t), L = len * amt * (.35 + .75 * hash(seed + k * 3.3));
      const s = pts._sg || 1;
      c.moveTo(x - nx*.012*s, y - ny*.012*s);
      const q = .12 + .42 * hash(seed + k * 7.7), z = L * (hash(seed + k * 1.9) > .86 ? 1.7 : 1);
      c.quadraticCurveTo(x + (nx*s*q*1.3 + flow[0]*.4) * z, y + (ny*s*q*1.3 + flow[1]*.4) * z, x + (nx*s*q + flow[0]) * z, y + (ny*s*q + flow[1]) * z);
    }
  }
  c.stroke();
}

const THIGH = [[0,.078,.082],[.3,.084,.074],[.65,.066,.055],[1,.05,.046]];
const SHIN = [[0,.049,.044],[.25,.041,.064],[.55,.034,.046],[.88,.029,.029],[1,.031,.033]];
const UARM = [[0,.047,.05],[.35,.046,.045],[.7,.038,.038],[1,.034,.034]];
const FARM = [[0,.035,.035],[.25,.038,.036],[.7,.028,.026],[1,.022,.022]];

function drawLeg(c, s, hip, K, F, fur, seed) {
  const m = s.modern, th = s.thick, w = 1 + .16 * m;
  limb(c, hip, K, THIGH, th * w, fur, seed);
  const an = [F.x, F.y];
  limb(c, K, an, SHIN, th * w, fur, seed + 100);
  if (m > .02) limb(c, K, [lerp(K[0], an[0], .97), lerp(K[1], an[1], .97)], [[0,.055,.05],[.4,.05,.062],[1,.05,.056]], m, 0, 0);
  c.save(); c.translate(...an); c.rotate(-F.pitch * D2R);
  const f = s.foot, a = s.ank, k = 1 + .1 * m;
  const flex = clamp(-F.pitch - 8, 0, 40) * D2R * .8;           // 발가락은 땅에 남는다
  const toe = (x, y) => { const v = rot(x - .52*f, y - a, -flex); return [v[0] + .52*f, v[1] + a]; };
  blob(c, [[-.03,-.045],[-.24*f*k,.2*a],[-.27*f*k,a*.75],[-.2*f,a*1.03],[.1*f,a*.95],[.5*f,a*1.02],[.56*f,a*.55],[.3*f,.12*a],[.035,-.05]]);
  blob(c, [[.36*f,a*.35],[.36*f,a*1.02],toe(.55*f,a*1.02),toe(.76*f*k,a*1.02),toe(.78*f*k,a*.72),toe(.62*f,a*.5)]);
  if (m > .02) { blob(c, [[-.31*f,a*.45],[-.33*f,a*1.12],[-.1*f,a*1.12],[.3*f,a*1.1],[.56*f,a*1.1],[.56*f,a*.8],[.2*f,a*.5]]); }
  c.restore();
  c.beginPath(); c.arc(an[0], an[1], .034 * th, 0, TAU); c.fill();
}
function drawArm(c, s, A, fur, seed, grip) {
  const m = Math.max(s.modern, s.cloak * .8), th = s.thick * (1 + .28 * m);
  limb(c, A.s, A.e, UARM, th, fur, seed); limb(c, A.e, A.h, FARM, th, fur, seed + 77);
  c.save(); c.translate(...A.h); c.rotate(-A.a * D2R);           // 로컬 +y가 손끝, +x가 앞
  const h = s.hand;
  const open = [[-.022,-.02],[-.026,.3*h],[-.022,.6*h],[-.004,.95*h],[.014,1.0*h],[.02,.7*h],[.026,.35*h],[.02,-.02]];
  const fist = [[-.022,-.02],[-.034,.2*h],[-.034,.42*h],[-.014,.52*h],[.016,.52*h],[.034,.4*h],[.034,.18*h],[.02,-.02]];
  blob(c, mix(open, fist, grip));
  if (grip < .9) { c.lineWidth = .016; c.lineCap = 'round'; c.beginPath(); c.moveTo(.014,.15*h); c.quadraticCurveTo(.04,.35*h,.032,.58*h); c.stroke(); }
  c.restore();
}

/** 실루엣을 단색으로 그린다. 좌표는 미터, 원점은 골반 아래 지면. far=true면 먼 쪽 팔다리만 */
function drawFigure(c, s, ph, o = {}) {
  const j = solve(s, ph, o), fur = s.fur, th = s.thick;
  const col = o.color || '#000', farCol = o.far || col;
  c.lineJoin = 'round';
  c.fillStyle = c.strokeStyle = farCol;
  drawLeg(c, s, j.hip, j.fK, j.fF, fur, 900);
  drawArm(c, s, j.fA, fur, 1500, s.fArm);
  if (s.stone > .05) { c.save(); c.translate(...j.fA.h); c.rotate(-j.fA.a*D2R); c.scale(s.stone, s.stone); blob(c, [[-.05,.03],[-.055,.09],[-.01,.125],[.045,.11],[.06,.06],[.03,.02]]); c.restore(); }
  c.fillStyle = c.strokeStyle = col;

  // 몸통
  const T = (t, off) => [j.hip[0] + j.up[0]*s.spine*t + j.front[0]*off, j.hip[1] + j.up[1]*s.spine*t + j.front[1]*off];
  const g = s.glute, ch = s.chest, b = s.belly, m = s.modern;
  const pf = [[-.13,.055,.05+.03*g],[0,.08,.07+.045*g],[.14,.088+b*.8,.07+.034*g],[.32,.086+b,.068],[.52,.09+b*.4,.082],[.7,.107*ch,.104*ch],[.86,.09*ch,.106*ch],[.97,.05,.075],[1.05,.02,.045]]
    .map(([t, f, k]) => [t, f*th + .018*m, k*th + .014*m]);
  const F = pf.map(([t, f]) => T(t, f)), B = pf.map(([t, , k]) => T(t, -k));
  blob(c, [...F, ...[...B].reverse()]);
  if (fur > .02) { B._sg = -1; hairs(c, B, 1, fur, 5, [-j.up[0], -j.up[1]], .036); hairs(c, F, 1, fur*.7, 9, [-j.up[0], -j.up[1]]); }
  drawLeg(c, s, j.hip, j.nK, j.nF, fur, 300);

  // 옷자락: 두 허벅지를 모두 감싸도록 밑단 위치를 매 프레임 계산
  const garment = (w, h, pad, shag, top) => {
    if (w < .02) return;
    const P = K => [lerp(j.hip[0], K[0], h), lerp(j.hip[1], K[1], h)], p1 = P(j.nK), p2 = P(j.fK);
    const fr = p1[0] > p2[0] ? p1 : p2, bk = p1[0] > p2[0] ? p2 : p1, sw = Math.sin(ph*TAU*2) * .012;
    const Fr = pf.filter(q => q[0] >= .1 && q[0] <= top).map(([t, f]) => T(t, f + pad*w)), Bk = pf.filter(q => q[0] >= .1 && q[0] <= top).map(([t, , k]) => T(t, -k - pad*w));
    const hem = [], n = 9, x0 = bk[0] - .095*th - pad*w + sw, x1 = fr[0] + .09*th + pad*w + sw, y0 = bk[1], y1 = fr[1];
    for (let i = 0; i <= n; i++) hem.push([lerp(x0, x1, i/n), lerp(y0, y1, i/n) + .02 * (hash(i + 7) - .5) * (1 + shag)]);
    c.globalAlpha = 1;
    blob(c, [...Fr, ...[...Bk].reverse(), ...hem]);
    if (shag) { hem._sg = -1; hairs(c, hem, 1, shag*w, 70, [0, 1], .06); const Bs = [...Bk]; hairs(c, Bs, 1, shag*w, 90, [0,.8], .05); hairs(c, Fr, 1, shag*w*.8, 120, [0,.8], .05); }
  };
  garment(s.cloak, .62, .034, 1, 1);
  garment(s.tunic, .72, .016, 0, 1);
  garment(m, .12, .006, 0, 1);

  // 목과 머리
  const nw = lerp(1, .97, m) * th;
  limb(c, [j.nb[0] - j.up[0]*.03, j.nb[1] - j.up[1]*.03], j.sk, [[0,.062,.078],[.5,.052,.058],[1,.05,.055]], nw, fur, 40);
  if (s.fur > .02) blob(c, [T(.8,-.1*th), T(1.02,-.075*th), [j.sk[0]-.07, j.sk[1]+.01], [j.sk[0], j.sk[1]+.02], T(1, .03)]);
  c.save(); c.translate(j.sk[0] + .012, j.sk[1] - .035); c.rotate((s.head + 1.2*Math.sin(ph*TAU*2)) * D2R);
  const H = s.headP.map(([x, y]) => [x, -y]); spline(c, H);
  if (s.hair > .001) {                                         // 머리카락
    const h = s.hair, hp = s.headP.map(([x, y], i) => { const w = [.55,1,1,1.05,1.1,1,.45,0,0,0,0,0,0,0,0,0,.0][i], r = Math.hypot(x, y); return [x + x/r*h*w, -(y + y/r*h*w)]; });
    hp[16] = [-.01, 0]; for (let i = 7; i < 16; i++) hp[i] = [lerp(hp[6][0]-.01, -.01, (i-6)/10), lerp(hp[6][1]+.004, 0, (i-6)/10)];
    spline(c, hp);
    const top = hp.slice(0, 6); top._sg = 1; hairs(c, top, 1, .35 + h*18*(1 - m*.75), 200, [-.5, .1], .02);
  }
  if (s.cloak > .02) {                                         // 털 두건 목둘레
    c.globalAlpha = 1; const r = s.cloak; blob(c, [[-.09*r,.03],[-.11*r,.09],[-.02,.13],[.085*r,.115],[.07*r,.075],[0,.05]]);
    const cl = [[-.1*r,.03],[-.12*r,.1],[-.03,.13]]; cl._sg = -1; hairs(c, cl, 1, r, 260, [-.2,.6], .04);
  }
  c.restore();

  if (m > .02) {                                               // 후드와 배낭
    blob(c, [T(.86,-.09), T(1.0,-.1-.02*m), T(1.09,-.085*m-.01), T(1.1,-.03), T(1,.0)]);
    const q = m, bx = .1*th + .01;
    blob(c, [T(.98,-bx), T(.99,-bx-.07*q), T(.93,-bx-.145*q), T(.6,-bx-.17*q), T(.25,-bx-.16*q), T(.2,-bx-.08*q), T(.24,-bx+.03)]);
  }
  // 손에 든 것
  const h = j.nA.h;
  let tip = null;
  if (s.torch > .05) {
    c.save(); c.translate(h[0]+.03, h[1]-.03); c.rotate(14*D2R); c.scale(1, s.torch);
    c.lineWidth = .026; c.beginPath(); c.moveTo(0,.17); c.lineTo(0,-.3); c.stroke();
    blob(c, [[-.02,-.26],[-.036,-.33],[-.03,-.4],[.03,-.4],[.036,-.33],[.02,-.26]]); c.restore();
    const v = rot(0, -.4*s.torch, 14*D2R); tip = [h[0]+.03+v[0], h[1]-.03+v[1]];
  }
  if (s.spear > .05) {
    c.save(); c.translate(h[0]+.03, h[1]+.01); c.rotate(9*D2R + .02*Math.sin(ph*TAU*2)); c.scale(1, s.spear);
    c.lineWidth = .02; c.beginPath(); c.moveTo(0,.62); c.lineTo(0,-.78); c.stroke();
    c.beginPath(); c.moveTo(0,-.97); c.quadraticCurveTo(.036,-.87,.016,-.76); c.lineTo(-.016,-.76); c.quadraticCurveTo(-.036,-.87,0,-.97); c.fill();
    c.lineWidth = .034; c.beginPath(); c.moveTo(0,-.77); c.lineTo(0,-.7); c.stroke(); c.restore();
  }
  drawArm(c, s, j.nA, fur, 1200, s.nArm);
  if (s.stone > .05) { c.save(); c.translate(...h); c.rotate(-j.nA.a*D2R); c.scale(s.stone, s.stone); blob(c, [[-.045,.04],[-.05,.1],[-.005,.14],[.035,.11],[.045,.06],[.02,.03]]); c.restore(); }
  return { ...j, tip };
}
