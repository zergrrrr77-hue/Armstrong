// 화면이 버벅이지 않도록 바코드 읽기를 뒤에서 처리하는 파일.
importScripts('vendor/zxing-reader.js');
ZXingWASM.prepareZXingModule({
  overrides: { locateFile: (path, prefix) => (path.endsWith('.wasm') ? 'vendor/zxing_reader.wasm' : prefix + path) },
  fireImmediately: true,
}).then(() => postMessage({ ready: true }), (e) => postMessage({ fatal: String(e) }));

// 화면마다 한 가지씩 돌아가며 시도한다. [기울기(도), 세로 번짐 보정]
const TRIES = [[0, false], [0, true], [4, false], [-4, false], [8, false], [-8, false], [4, true], [-4, true], [8, true], [-8, true]];

// 세로로 붙은 바코드는 화면 전체를 90도 돌린 그림으로 온다. 이때는 바코드 가운데가 네모 안(keep)에 있을 때만 인정한다.
const middle = (r) => (r.position.topLeft.x + r.position.topRight.x + r.position.bottomLeft.x + r.position.bottomRight.x) / 4;

// 빨간 펜 자국은 빨간색 값만 보면 흰 종이처럼 밝아져서 사라진다.
function redOnly(img) {
  const out = new Uint8ClampedArray(img.width * img.height);
  for (let i = 0, p = 0; i < out.length; i++, p += 4) out[i] = img.data[p];
  return { d: out, w: img.width, h: img.height };
}
function rotate({ d, w, h }, deg) {
  const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a), cx = w / 2, cy = h / 2;
  const out = new Uint8ClampedArray(w * h).fill(200);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const sx = c * (x - cx) - s * (y - cy) + cx, sy = s * (x - cx) + c * (y - cy) + cy;
    const x0 = Math.floor(sx), y0 = Math.floor(sy);
    if (x0 < 0 || y0 < 0 || x0 >= w - 1 || y0 >= h - 1) continue;
    const fx = sx - x0, fy = sy - y0, i = y0 * w + x0;
    out[y * w + x] = (d[i] * (1 - fx) + d[i + 1] * fx) * (1 - fy) + (d[i + w] * (1 - fx) + d[i + w + 1] * fx) * fy;
  }
  return { d: out, w, h };
}
// 세로로 평균을 내서 구김과 인쇄 번짐을 줄이고 명암을 또렷하게 한다.
function smooth({ d, w, h }) {
  const k = 12, out = new Uint8ClampedArray(w * h);
  let mean = 0;
  for (let i = 0; i < d.length; i += 7) mean += d[i];
  mean /= Math.ceil(d.length / 7);
  for (let x = 0; x < w; x++) {
    let sum = 0;
    for (let y = 0; y < h; y++) {
      sum += d[y * w + x];
      if (y >= k) sum -= d[(y - k) * w + x];
      out[y * w + x] = (sum / Math.min(k, y + 1) - mean) * 3 + 128;
    }
  }
  return { d: out, w, h };
}
function toImage({ d, w, h }) {
  const img = new ImageData(w, h);
  for (let i = 0, p = 0; i < d.length; i++, p += 4) {
    img.data[p] = img.data[p + 1] = img.data[p + 2] = d[i];
    img.data[p + 3] = 255;
  }
  return img;
}

onmessage = async ({ data }) => {
  const [deg, soft] = TRIES[data.n % TRIES.length];
  const t0 = performance.now();
  try {
    let g = redOnly(data.img);
    if (deg) g = rotate(g, deg);
    if (soft) g = smooth(g);
    const found = await ZXingWASM.readBarcodes(toImage(g), {
      formats: ['Code128', 'EAN13', 'ITF'], tryHarder: true, tryRotate: true, maxNumberOfSymbols: 12, textMode: 'Plain',
    });
    postMessage({ texts: found.filter((r) => r.isValid && (!data.keep || (middle(r) > data.keep[0] && middle(r) < data.keep[1]))).map((r) => r.text), ms: Math.round(performance.now() - t0) });
  } catch (e) {
    postMessage({ texts: [], error: String(e), ms: 0 });
  }
};
