import { profile } from '../src/sim/wave.ts';
let s = '<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="700" style="background:#0b2530">';
const ds = [16, 9, 5.5, 3.5, 2.4, 1.2, .3, -.6, -1.3, -3, -5, -6.3, -7.5, -9, -12], q = { z: 0, y: 0 };
for (const h of [1, .4]) ds.forEach((d, i) => { const X = 95 + (i % 5) * 300, Y = 110 + Math.floor(i / 5) * 110 + (h === 1 ? 0 : 340); let p = ''; for (let k = 8; k <= 180; k++) { profile(d, k / 200, h, q); p += `${p ? 'L' : 'M'}${(X + 50 + q.z * 75).toFixed(1)},${(Y - q.y * 75).toFixed(1)}`; } s += `<path d="${p}" fill="none" stroke="${h === 1 ? '#6ff' : '#fc8'}" stroke-width="2"/><text x="${X - 60}" y="${Y - 70}" fill="#fff" font-size="13">d=${d}</text>`; });
console.log(s + '</svg>');
