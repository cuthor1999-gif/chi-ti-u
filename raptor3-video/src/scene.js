'use strict';
/*
 * Raptor 3 – mô phỏng động cơ (video dọc 1080x1920, 25 giây).
 * Toàn bộ hình ảnh là hàm thuần của thời gian: render(t). Không dùng Math.random,
 * nên mỗi frame luôn giống nhau khi render lại.
 *
 * Dòng thời gian
 *   0.0 –  3.0  HOOK: "Chỉ nặng 1,5 tấn – nhưng đẩy được 280 tấn"
 *   3.0 –  6.0  Quét X-quang, tiêu đề RAPTOR 3, chú thích các bộ phận
 *   6.0 – 10.0  01 Bơm turbo (LOX + CH4 chảy vào, bơm quay)
 *  10.0 – 14.0  02 Hai buồng đốt sơ bộ, tuabin, FULL-FLOW
 *  14.0 – 18.0  03 Buồng đốt chính, làm mát tái sinh, đánh lửa + luồng phụt
 *  18.0 – 21.5  04 Raptor 1 / 2 / 3: lực đẩy & khối lượng
 *  21.5 – 25.0  33 động cơ trên Super Heavy + kêu gọi theo dõi
 */
(() => {
const W = 1080, H = 1920, DUR = 25, FPS = 30;
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');

/* ------------------------------------------------------------------ math */
const TAU = Math.PI * 2;
const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
const lerp = (a, b, t) => a + (b - a) * t;
const pr = (t, a, b) => clamp((t - a) / (b - a));
const sstep = (a, b, t) => { const x = pr(t, a, b); return x * x * (3 - 2 * x); };
const eio = x => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const eo = x => 1 - Math.pow(1 - x, 3);
const ei = x => x * x * x;
const eback = x => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
const eexpo = x => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x));
const win = (t, a, b, fi = 0.3, fo = 0.3) =>
  (t < a || t > b) ? 0 : Math.min(fi > 0 ? clamp((t - a) / fi) : 1, fo > 0 ? clamp((b - t) / fo) : 1);
function hash(n) { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453123; return s - Math.floor(s); }
function noise(x) { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u); }
function fbm(x) { return noise(x) * 0.6 + noise(x * 2.13 + 5.2) * 0.28 + noise(x * 4.37 + 1.7) * 0.12; }
const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
const mixc = (a, b, t) => [lerp(a[0], b[0], t) | 0, lerp(a[1], b[1], t) | 0, lerp(a[2], b[2], t) | 0];
const fmtVN = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.');

// global alpha multiplier so whole groups can fade
let GA = 1;
const ga = a => { ctx.globalAlpha = clamp(GA * a); };
function withAlpha(a, fn) { const g = GA; GA = g * a; fn(); GA = g; }

/* ---------------------------------------------------------------- colours */
const COL = {
  lox: [70, 200, 255], ch4: [255, 168, 64], oxHot: [220, 110, 255], fuHot: [255, 84, 60],
  cyan: [130, 215, 255], gold: [255, 190, 80], orange: [255, 140, 40], white: [255, 255, 255],
  violet: [150, 110, 255], pink: [255, 150, 210],
};
function glowSprite(col, size, white) {
  const c = document.createElement('canvas'); c.width = c.height = size;
  const g = c.getContext('2d'), r = size / 2;
  const gr = g.createRadialGradient(r, r, 0, r, r, r);
  if (white) { gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.16, rgba(col, 1)); }
  else gr.addColorStop(0, rgba(col, 1));
  gr.addColorStop(0.5, rgba(col, 0.28));
  gr.addColorStop(1, rgba(col, 0));
  g.fillStyle = gr; g.fillRect(0, 0, size, size);
  return c;
}
const SPR = {}, SOFT = {};
for (const k of Object.keys(COL)) { SPR[k] = glowSprite(COL[k], 64, true); SOFT[k] = glowSprite(COL[k], 128, false); }

/* ------------------------------------------------------------------ paths */
const bz = (p0, p1, p2, p3, t) => { const u = 1 - t; return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3; };
class Path {
  constructor(pts) {
    this.p = pts; this.L = [0];
    for (let i = 1; i < pts.length; i++) this.L.push(this.L[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    this.len = this.L[this.L.length - 1];
    this.p2d = new Path2D();
    pts.forEach((q, i) => (i ? this.p2d.lineTo(q[0], q[1]) : this.p2d.moveTo(q[0], q[1])));
  }
  at(s) {
    s = clamp(s, 0, this.len);
    let lo = 0, hi = this.L.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (this.L[m] < s) lo = m; else hi = m; }
    const seg = (this.L[hi] - this.L[lo]) || 1, u = (s - this.L[lo]) / seg, a = this.p[lo], b = this.p[hi];
    return [lerp(a[0], b[0], u), lerp(a[1], b[1], u), Math.atan2(b[1] - a[1], b[0] - a[0])];
  }
  stroke(s0, s1) {
    s0 = Math.max(0, s0); s1 = Math.min(this.len, s1);
    if (s1 <= s0) return;
    ctx.beginPath();
    const a = this.at(s0); ctx.moveTo(a[0], a[1]);
    for (let i = 0; i < this.p.length; i++) {
      if (this.L[i] <= s0) continue;
      if (this.L[i] >= s1) break;
      ctx.lineTo(this.p[i][0], this.p[i][1]);
    }
    const b = this.at(s1); ctx.lineTo(b[0], b[1]);
    ctx.stroke();
  }
}
function pb(x, y) {
  const pts = [[x, y]];
  const api = {
    l(x2, y2) {
      const [x0, y0] = pts[pts.length - 1];
      const n = Math.max(2, Math.ceil(Math.hypot(x2 - x0, y2 - y0) / 8));
      for (let i = 1; i <= n; i++) pts.push([lerp(x0, x2, i / n), lerp(y0, y2, i / n)]);
      return api;
    },
    c(x1, y1, x2, y2, x3, y3) {
      const [x0, y0] = pts[pts.length - 1];
      for (let i = 1; i <= 40; i++) { const s = i / 40; pts.push([bz(x0, x1, x2, x3, s), bz(y0, y1, y2, y3, s)]); }
      return api;
    },
    done() { return new Path(pts); },
  };
  return api;
}

/* -------------------------------------------------------- engine geometry */
// World units: engine centre line at x = 0, y grows downward. Nozzle exit at y = 640.
const G = { yInj: -140, yChEnd: 15, yTh: 95, yEx: 640, rCh: 100, rTh: 50, rEx: 300 };
const PUMP_L = { x: -150, y: -470, r: 76 }, PUMP_R = { x: 150, y: -470, r: 76 };
const TURB_L = { x: -150, y: -322, r: 60 }, TURB_R = { x: 150, y: -322, r: 60 };
const PB_L = { x: -308, y: -350, w: 66, h: 176 }, PB_R = { x: 308, y: -350, w: 66, h: 176 };

// inner contour (y, radius) of chamber + nozzle
const CT = [];
for (let y = G.yInj; y < G.yChEnd; y += 10) CT.push([y, G.rCh]);
for (let i = 0; i <= 24; i++) { const s = i / 24; CT.push([bz(G.yChEnd, G.yChEnd + 45, G.yTh - 26, G.yTh, s), bz(G.rCh, G.rCh, G.rTh + 7, G.rTh, s)]); }
for (let i = 1; i <= 72; i++) { const s = i / 72; CT.push([bz(G.yTh, G.yTh + 48, G.yEx - 300, G.yEx, s), bz(G.rTh, G.rTh + 40, G.rEx - 40, G.rEx, s)]); }
function rIn(y) {
  if (y <= CT[0][0]) return CT[0][1];
  for (let i = 1; i < CT.length; i++) if (CT[i][0] >= y) { const a = CT[i - 1], b = CT[i]; return lerp(a[1], b[1], (y - a[0]) / ((b[0] - a[0]) || 1)); }
  return CT[CT.length - 1][1];
}
const wallTh = y => (y < G.yTh ? 18 : lerp(18, 9, pr(y, G.yTh, G.yEx)));

function capsule(b) {
  const p = new Path2D(), x = b.x - b.w / 2, y = b.y - b.h / 2, r = b.w / 2;
  p.moveTo(x, y + r); p.arc(b.x, y + r, r, Math.PI, TAU); p.lineTo(x + b.w, y + b.h - r);
  p.arc(b.x, y + b.h - r, r, 0, Math.PI); p.closePath();
  return p;
}
const P2 = {};
(function buildShapes() {
  const mk = (fnA, fnB) => { const p = new Path2D(); CT.forEach(([y, r], i) => { const x = fnA(y, r); i ? p.lineTo(x, y) : p.moveTo(x, y); }); for (let i = CT.length - 1; i >= 0; i--) { const [y, r] = CT[i]; p.lineTo(fnB(y, r), y); } p.closePath(); return p; };
  P2.wallR = mk((y, r) => r, (y, r) => r + wallTh(y));
  P2.wallL = mk((y, r) => -r, (y, r) => -(r + wallTh(y)));
  P2.cav = mk((y, r) => r, (y, r) => -r);
  P2.outer = mk((y, r) => r + wallTh(y), (y, r) => -(r + wallTh(y)));
  const line = fn => { const p = new Path2D(); CT.forEach(([y, r], i) => (i ? p.lineTo(fn(y, r), y) : p.moveTo(fn(y, r), y))); return p; };
  P2.innerR = line((y, r) => r); P2.innerL = line((y, r) => -r);
  P2.outerR = line((y, r) => r + wallTh(y)); P2.outerL = line((y, r) => -(r + wallTh(y)));
  const d = new Path2D();
  d.moveTo(-118, -140); d.lineTo(-118, -172); d.bezierCurveTo(-118, -205, -62, -216, 0, -216);
  d.bezierCurveTo(62, -216, 118, -205, 118, -172); d.lineTo(118, -140); d.closePath();
  P2.dome = d;
  P2.pbL = capsule(PB_L); P2.pbR = capsule(PB_R);
})();

function regenPath(side) {
  const pts = [];
  for (let i = CT.length - 1; i >= 0; i--) { const [y, r] = CT[i]; if (y < G.yInj + 4) break; pts.push([side * (r + wallTh(y) * 0.5), y]); }
  return new Path(pts);
}
const PATHS = {
  loxIn: pb(-150, -800).l(-150, -548).done(),
  ch4In: pb(150, -800).l(150, -548).done(),
  loxToPb: pb(-222, -492).c(-262, -506, -308, -500, -308, -440).done(),
  oxPbToTurb: pb(-282, -292).c(-262, -292, -236, -300, -212, -314).done(),
  oxTurbToInj: pb(-150, -264).c(-150, -238, -84, -240, -82, -207).done(),
  ch4Down: pb(222, -492).c(300, -512, 392, -500, 392, -430).l(392, 600).c(392, 630, 372, 644, 334, 644).done(),
  ch4ToPb: pb(118, -152).c(210, -152, 308, -176, 308, -264).done(),
  fuPbToTurb: pb(282, -400).c(262, -392, 234, -356, 212, -334).done(),
  fuTurbToInj: pb(150, -264).c(150, -238, 84, -240, 82, -207).done(),
  regenR: regenPath(1), regenL: regenPath(-1),
};
const PIPE_W = { loxIn: 44, ch4In: 44, loxToPb: 32, oxPbToTurb: 40, oxTurbToInj: 50, ch4Down: 28, ch4ToPb: 28, fuPbToTurb: 40, fuTurbToInj: 50 };
const PIPE_ORDER = ['ch4Down', 'ch4ToPb', 'loxIn', 'ch4In', 'loxToPb', 'oxPbToTurb', 'fuPbToTurb', 'oxTurbToInj', 'fuTurbToInj'];
// [path, colour, start time, speed (u/s), particle spacing]
const FLOWS = [
  ['loxIn', 'lox', 6.25, 280, 22], ['ch4In', 'ch4', 6.45, 280, 22],
  ['loxToPb', 'lox', 7.15, 240, 18], ['ch4Down', 'ch4', 7.35, 760, 26],
  ['ch4ToPb', 'ch4', 10.05, 480, 20],
  ['oxPbToTurb', 'oxHot', 10.45, 380, 15], ['fuPbToTurb', 'fuHot', 10.7, 380, 15],
  ['oxTurbToInj', 'oxHot', 10.7, 380, 17], ['fuTurbToInj', 'fuHot', 10.95, 380, 17],
];
// shaft speed (rev/s) keyframes – pump & turbine share a shaft
const W_L = [[6.3, 0], [7.3, 0.6], [10.55, 0.6], [11.6, 1.9], [18.0, 1.9], [18.6, 0]];
const W_R = [[6.5, 0], [7.5, 0.6], [10.8, 0.6], [11.8, 1.9], [18.0, 1.9], [18.6, 0]];
function wAt(k, t) {
  if (t <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++) if (t <= k[i][0]) return lerp(k[i - 1][1], k[i][1], (t - k[i - 1][0]) / (k[i][0] - k[i - 1][0]));
  return k[k.length - 1][1];
}
function integ(k, t) { // angle travelled = integral of piecewise-linear speed
  let a = 0;
  if (t <= k[0][0]) return 0;
  for (let i = 1; i < k.length; i++) {
    const [ta, wa] = k[i - 1], [tb, wb] = k[i];
    if (t <= tb) { const u = t - ta, wt = wa + (wb - wa) * u / (tb - ta); return a + (wa + wt) / 2 * u; }
    a += (wa + wb) / 2 * (tb - ta);
  }
  const [tl, wl] = k[k.length - 1];
  return a + wl * (t - tl);
}
// extra external plumbing for the older engines in the line-up
function makeClutter(n, seed) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const h = k => hash(seed * 131 + i * 17.3 + k * 3.1);
    const side = h(1) < 0.5 ? -1 : 1;
    const x0 = side * (40 + h(2) * 300), y0 = -600 + h(3) * 360;
    const y1 = -170 + h(5) * 420;
    const bulge = side * (250 + h(6) * 110);
    out.push({
      p: pb(x0, y0).c(bulge, lerp(y0, y1, 0.25), bulge * (0.85 + h(8) * 0.3), lerp(y0, y1, 0.75), side * (rIn(clamp(y1, -140, 640)) + 20), y1).done(),
      w: 14 + h(7) * 16,
    });
  }
  return out;
}
const CLUT = { 1: makeClutter(10, 2), 2: makeClutter(26, 5) };

// Super Heavy: 3 + 10 + 20 engines (metres from centre)
const BOOST = [];
for (let i = 0; i < 3; i++) BOOST.push({ r: 0.78, a: -Math.PI / 2 + i * TAU / 3, ring: 0, k: i });
for (let i = 0; i < 10; i++) BOOST.push({ r: 2.35, a: -Math.PI / 2 + i * TAU / 10 + TAU / 20, ring: 1, k: i });
for (let i = 0; i < 20; i++) BOOST.push({ r: 3.95, a: -Math.PI / 2 + i * TAU / 20, ring: 2, k: i });

/* ----------------------------------------------------------------- camera */
const CAMK = [ // t, x, y, zoom, easing of the segment that ends here
  [0.00, 0, 470, 1.55],
  [1.40, 0, -560, 0.55, 'out'],
  [2.95, 0, -662, 0.56, 'inout'],
  [3.75, 0, -60, 0.64, 'inout'],
  [6.00, 0, -60, 0.68, 'linear'],
  [6.90, 0, -435, 1.45, 'inout'],
  [10.00, 0, -425, 1.50, 'linear'],
  [10.80, 0, -330, 1.28, 'inout'],
  [14.00, 0, -320, 1.32, 'linear'],
  [14.90, 0, 60, 1.00, 'inout'],
  [16.00, 0, 75, 1.03, 'linear'],
  [16.90, 0, 150, 0.58, 'out'],
  [18.00, 0, 165, 0.56, 'linear'],
  [18.90, -840, 644, 0.36, 'inout'],
  [21.50, -840, 630, 0.37, 'linear'],
  [21.85, 0, 520, 1.50, 'in'],
];
const EASE = { out: eo, inout: eio, linear: x => x, in: ei };
function camAt(t) {
  if (t <= CAMK[0][0]) return { x: CAMK[0][1], y: CAMK[0][2], z: CAMK[0][3] };
  for (let i = 1; i < CAMK.length; i++) {
    const k1 = CAMK[i];
    if (t <= k1[0]) {
      const k0 = CAMK[i - 1];
      const u = EASE[k1[4] || 'inout']((t - k0[0]) / (k1[0] - k0[0]));
      return { x: lerp(k0[1], k1[1], u), y: lerp(k0[2], k1[2], u), z: Math.exp(lerp(Math.log(k0[3]), Math.log(k1[3]), u)) };
    }
  }
  const k = CAMK[CAMK.length - 1];
  return { x: k[1], y: k[2], z: k[3] };
}
let CAM = { x: 0, y: 0, z: 1 };
const SH = { x: 0, y: 0 };
function applyCam() { ctx.setTransform(CAM.z, 0, 0, CAM.z, W / 2 - CAM.x * CAM.z + SH.x, H / 2 - CAM.y * CAM.z + SH.y); }
function w2s(x, y) { return [(x - CAM.x) * CAM.z + W / 2 + SH.x, (y - CAM.y) * CAM.z + H / 2 + SH.y]; }
function shakeAmp(t) {
  let a = 3.5 * (1 - sstep(3.0, 3.4, t));
  a += 24 * Math.exp(-Math.max(0, t) * 5);
  if (t >= 1.5) a += 30 * Math.exp(-(t - 1.5) * 6);
  if (t >= 16) a += 26 * Math.exp(-(t - 16) * 4) + (t < 18.05 ? 3.5 : 0);
  if (t >= 22) a += 32 * Math.exp(-(t - 22) * 2.6) + 5 * (1 - sstep(23.5, 24.8, t));
  if (t >= 22.27) a += 16 * Math.exp(-(t - 22.27) * 4);
  return a;
}

/* ------------------------------------------------------------------ state */
function stateAt(t) {
  const st = {};
  st.scan = (t >= 3.0 && t <= 3.75) ? lerp(-830, 730, eio(pr(t, 3.0, 3.75))) : null;
  st.xray = t > 3.75;
  const hookP = t < 3.7 ? sstep(-0.12, 0.08, t) * (1 + 0.22 * sstep(1.5, 1.62, t)) * (1 - sstep(3.3, 3.62, t)) : 0;
  const ign = sstep(16.0, 16.2, t) * (1 - sstep(18.0, 18.35, t));
  st.plume = hookP + ign * (1 + (t >= 16 ? 0.35 * Math.exp(-(t - 16) * 5) : 0));
  st.sparks = t < 3.3 || (t > 16 && t < 18.2);
  st.flowA = 1 - sstep(18.0, 18.5, t);
  const off = 1 - sstep(18.0, 18.4, t);
  st.pbL = sstep(10.4, 10.55, t) * off;
  st.pbR = sstep(10.65, 10.8, t) * off;
  st.hotL = sstep(10.6, 10.8, t) * st.flowA;
  st.hotR = sstep(10.85, 11.05, t) * st.flowA;
  st.liqL = sstep(7.0, 7.4, t) * st.flowA;
  st.liqR = sstep(7.2, 7.6, t) * st.flowA;
  st.angL = TAU * integ(W_L, t); st.angR = -TAU * integ(W_R, t);
  st.wL = wAt(W_L, t); st.wR = wAt(W_R, t);
  st.jets = (sstep(10.95, 11.4, t) * 0.5 + sstep(15.2, 16.0, t) * 0.5) * off;
  st.cham = (0.22 * sstep(15.2, 16.0, t) + 0.78 * sstep(16.0, 16.1, t)) * off;
  return st;
}

/* ------------------------------------------------------------- primitives */
function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }
const SILVER = [[0, [14, 15, 18]], [0.12, [43, 45, 51]], [0.30, [112, 116, 128]], [0.41, [180, 185, 196]], [0.52, [106, 110, 121]], [0.78, [42, 44, 50]], [1, [11, 12, 14]]];
const BRONZE = [[0, [16, 12, 10]], [0.12, [54, 41, 34]], [0.30, [120, 97, 80]], [0.41, [176, 150, 128]], [0.52, [112, 90, 74]], [0.78, [46, 35, 28]], [1, [12, 9, 7]]];
function cylGrad(x0, x1, b = 0, dark = 1) {
  const g = ctx.createLinearGradient(x0, 0, x1, 0);
  for (let i = 0; i < SILVER.length; i++) {
    const s = SILVER[i][1], z = BRONZE[i][1];
    g.addColorStop(SILVER[i][0], `rgb(${(lerp(s[0], z[0], b) * dark) | 0},${(lerp(s[1], z[1], b) * dark) | 0},${(lerp(s[2], z[2], b) * dark) | 0})`);
  }
  return g;
}
function tube(path, w, b = 0) {
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ga(1); ctx.strokeStyle = b ? '#2b231e' : '#24262b'; ctx.lineWidth = w; ctx.stroke(path.p2d);
  ctx.save(); ctx.translate(-w * 0.1, -w * 0.08);
  ga(0.9); ctx.strokeStyle = b ? '#6f5c4e' : '#686c76'; ctx.lineWidth = w * 0.6; ctx.stroke(path.p2d);
  ctx.translate(-w * 0.1, -w * 0.08);
  ga(0.55); ctx.strokeStyle = '#d2d7e0'; ctx.lineWidth = w * 0.15; ctx.stroke(path.p2d);
  ctx.restore();
}
function sphere(x, y, r, b = 0) {
  const g = ctx.createRadialGradient(x - r * 0.38, y - r * 0.42, r * 0.05, x, y, r);
  g.addColorStop(0, b ? '#eadbcf' : '#eef1f6'); g.addColorStop(0.22, b ? '#a8917f' : '#a9aeb9');
  g.addColorStop(0.6, b ? '#4a3a30' : '#4b4f58'); g.addColorStop(1, b ? '#140f0c' : '#141518');
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ga(1); ctx.fillStyle = g; ctx.fill();
  ctx.lineWidth = 1.5 / CAM.z; ctx.strokeStyle = 'rgba(0,0,0,0.6)'; ctx.stroke();
}

/* --------------------------------------------------------------- text kit */
const FAM = {
  BV: '"Be Vietnam Pro", "Inter", sans-serif',
  BC: '"Barlow Condensed", "Inter", sans-serif',
  JM: '"JetBrains Mono", monospace',
};
const setFont = (size, weight, fam) => { ctx.font = `${weight} ${size}px ${FAM[fam]}`; };
function txt(s, x, y, o = {}) {
  ctx.save();
  setFont(o.size || 40, o.weight || 700, o.fam || 'BV');
  ctx.textAlign = o.align || 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.letterSpacing = (o.ls || 0) + 'px';
  ga(o.alpha == null ? 1 : o.alpha);
  if (o.glow) { ctx.shadowColor = o.glow; ctx.shadowBlur = o.glowB || 24; }
  if (o.shadow) { ctx.shadowColor = o.shadow; ctx.shadowBlur = o.shadowB || 18; ctx.shadowOffsetY = o.shadowY || 4; }
  ctx.fillStyle = o.color || '#fff';
  ctx.fillText(s, x, y);
  ctx.restore();
}
function tw(s, size, weight = 700, fam = 'BV', ls = 0) {
  ctx.save(); setFont(size, weight, fam); ctx.letterSpacing = ls + 'px';
  const w = ctx.measureText(s).width; ctx.restore(); return w;
}
// segments: [text, size, weight, family, colour]
function richCenter(cx, y, segs, sh = true) {
  const ws = segs.map(s => tw(s[0], s[1], s[2], s[3]));
  let x = cx - ws.reduce((a, b) => a + b, 0) / 2;
  segs.forEach((s, i) => {
    txt(s[0], x, y, { size: s[1], weight: s[2], fam: s[3], color: s[4], shadow: sh ? 'rgba(0,0,0,0.85)' : null, shadowB: 12, shadowY: 2 });
    x += ws[i];
  });
}
function arrowDown(x, y, s, col) {
  ctx.save(); ga(1); ctx.strokeStyle = col; ctx.lineWidth = s * 0.24; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.moveTo(x, y - s); ctx.lineTo(x, y + s);
  ctx.moveTo(x - s * 0.62, y + s * 0.38); ctx.lineTo(x, y + s); ctx.lineTo(x + s * 0.62, y + s * 0.38);
  ctx.stroke(); ctx.restore();
}

/* ------------------------------------------------------------- background */
function drawBackground(t) {
  const bp = sstep(2.95, 3.8, t), boost = sstep(21.75, 21.95, t);
  ctx.setTransform(1, 0, 0, 1, 0, 0); GA = 1;
  ga(1); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
  if (bp < 1) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#06060a'); g.addColorStop(0.6, '#0c0810'); g.addColorStop(1, '#170b12');
    ga(1 - bp); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  if (bp > 0 && boost < 1) {
    const a = bp * (1 - boost);
    const g = ctx.createRadialGradient(W / 2, H * 0.46, 80, W / 2, H * 0.46, 1250);
    g.addColorStop(0, '#0d2340'); g.addColorStop(0.55, '#071426'); g.addColorStop(1, '#02060c');
    ga(a); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    drawGrid(a); drawDust(t, a);
  }
  if (boost > 0) {
    const g = ctx.createRadialGradient(W / 2, 1040, 100, W / 2, 1040, 1200);
    g.addColorStop(0, '#151019'); g.addColorStop(1, '#030305');
    ga(boost); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  ga(1);
}
function drawGrid(a) {
  applyCam();
  const z = CAM.z;
  const x0 = CAM.x - (W / 2 + 80) / z, x1 = CAM.x + (W / 2 + 80) / z;
  const y0 = CAM.y - (H / 2 + 80) / z, y1 = CAM.y + (H / 2 + 80) / z;
  ctx.lineWidth = 1 / z;
  for (const [step, al] of [[50, 0.05], [250, 0.11]]) {
    ctx.beginPath();
    for (let x = Math.floor(x0 / step) * step; x <= x1; x += step) { ctx.moveTo(x, y0); ctx.lineTo(x, y1); }
    for (let y = Math.floor(y0 / step) * step; y <= y1; y += step) { ctx.moveTo(x0, y); ctx.lineTo(x1, y); }
    ga(a); ctx.strokeStyle = `rgba(120,200,255,${al})`; ctx.stroke();
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}
function drawDust(t, a) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 46; i++) {
    const sp = 12 + hash(i * 3.7) * 30;
    const x = (hash(i * 1.91) * W + Math.sin(t * 0.3 + i) * 20 + W) % W;
    const y = ((hash(i * 7.3) * H - t * sp) % H + H) % H;
    const s = 2 + hash(i * 5.1) * 5;
    ga(a * (0.25 + 0.35 * hash(i * 2.2))); ctx.drawImage(SPR.cyan, x - s, y - s, s * 2, s * 2);
  }
  ctx.restore();
}

/* ----------------------------------------------------------- solid engine */
function drawSolid(t, st) {
  const z = CAM.z;
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  // struts + downcomer behind everything
  ga(1); ctx.lineWidth = 12; ctx.strokeStyle = '#3a3d44';
  ctx.beginPath(); ctx.moveTo(-58, -662); ctx.lineTo(-112, -530); ctx.moveTo(58, -662); ctx.lineTo(112, -530); ctx.stroke();
  tube(PATHS.ch4Down, PIPE_W.ch4Down);
  // chamber + bell, horizontal strips with cylindrical shading
  ctx.save(); ctx.clip(P2.outer);
  const step = 5;
  for (let y = G.yInj - 2; y < G.yEx + 2; y += step) {
    const R = Math.max(rIn(y) + wallTh(y), rIn(y + step) + wallTh(y + step)) + 2;
    ctx.fillStyle = cylGrad(-R, R, sstep(60, 220, y));
    ga(1); ctx.fillRect(-R, y, 2 * R, step + 0.7);
  }
  for (const y of [30, 150, 240, 330, 420, 505, 580]) {
    const R = rIn(y) + wallTh(y);
    ctx.beginPath(); ctx.moveTo(-R, y); ctx.quadraticCurveTo(0, y - R * 0.18, R, y);
    ga(0.5); ctx.strokeStyle = '#000'; ctx.lineWidth = 3 / z; ctx.stroke();
    const o = 2.5 / z;
    ctx.beginPath(); ctx.moveTo(-R, y + o); ctx.quadraticCurveTo(0, y + o - R * 0.18, R, y + o);
    ga(0.14); ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.6 / z; ctx.stroke();
  }
  const I = Math.min(1, st.plume);
  if (I > 0) {
    ctx.globalCompositeOperation = 'lighter';
    const lg = ctx.createLinearGradient(0, G.yEx, 0, G.yEx - 420);
    lg.addColorStop(0, `rgba(255,150,120,${0.5 * I})`); lg.addColorStop(0.3, `rgba(180,110,255,${0.2 * I})`); lg.addColorStop(1, 'rgba(0,0,0,0)');
    ga(1); ctx.fillStyle = lg; ctx.fillRect(-400, G.yEx - 420, 800, 420);
  }
  ctx.restore();
  // exit opening (seen slightly from below)
  const Re = G.rEx + wallTh(G.yEx);
  ctx.beginPath(); ctx.ellipse(0, G.yEx, Re, Re * 0.15, 0, 0, TAU);
  ga(1); ctx.fillStyle = '#060507'; ctx.fill();
  if (I > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    ctx.beginPath(); ctx.ellipse(0, G.yEx, Re * 0.97, Re * 0.14, 0, 0, TAU); ctx.clip();
    const eg = ctx.createRadialGradient(0, G.yEx - 4, 0, 0, G.yEx, Re);
    eg.addColorStop(0, `rgba(255,255,255,${I})`); eg.addColorStop(0.45, `rgba(240,200,255,${0.85 * I})`); eg.addColorStop(1, `rgba(150,100,255,${0.6 * I})`);
    ga(1); ctx.fillStyle = eg; ctx.fillRect(-Re, G.yEx - Re * 0.2, 2 * Re, Re * 0.4);
    ctx.restore();
  }
  ctx.beginPath(); ctx.ellipse(0, G.yEx, Re, Re * 0.15, 0, 0, TAU);
  ga(1); ctx.lineWidth = 5 / z; ctx.strokeStyle = '#8a7462'; ctx.stroke();
  if (I > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    ga(0.6 * I); ctx.strokeStyle = 'rgb(255,140,80)'; ctx.lineWidth = 7 / z; ctx.stroke();
    ctx.restore();
  }
  // manifold + chamber flanges
  for (const sd of [1, -1]) { ctx.fillStyle = cylGrad(sd > 0 ? 296 : -336, sd > 0 ? 336 : -296, 0.3); ga(1); rrect(sd > 0 ? 296 : -336, G.yEx - 18, 40, 30, 8); ctx.fill(); }
  for (const y of [G.yInj, 12]) { const R = G.rCh + 25; ctx.fillStyle = cylGrad(-R, R, 0); ga(1); rrect(-R, y - 6, 2 * R, 12, 4); ctx.fill(); }
  // injector dome + thrust column
  const dg = ctx.createRadialGradient(-40, -215, 10, 0, -180, 150);
  dg.addColorStop(0, '#eef1f6'); dg.addColorStop(0.35, '#9aa0ab'); dg.addColorStop(1, '#2a2c31');
  ga(1); ctx.fillStyle = dg; ctx.fill(P2.dome); ctx.lineWidth = 1.5 / z; ctx.strokeStyle = 'rgba(0,0,0,0.6)'; ctx.stroke(P2.dome);
  ctx.fillStyle = cylGrad(-24, 24, 0, 0.9); ctx.fillRect(-24, -662, 48, 446);
  // ducts
  tube(PATHS.ch4ToPb, PIPE_W.ch4ToPb);
  tube(PATHS.oxTurbToInj, PIPE_W.oxTurbToInj, 1); tube(PATHS.fuTurbToInj, PIPE_W.fuTurbToInj, 1);
  tube(PATHS.loxToPb, PIPE_W.loxToPb);
  tube(PATHS.oxPbToTurb, PIPE_W.oxPbToTurb, 1); tube(PATHS.fuPbToTurb, PIPE_W.fuPbToTurb, 1);
  for (const [b, p] of [[PB_L, P2.pbL], [PB_R, P2.pbR]]) {
    ctx.fillStyle = cylGrad(b.x - b.w / 2, b.x + b.w / 2, 0.25); ga(1); ctx.fill(p);
    ctx.strokeStyle = 'rgba(0,0,0,0.6)'; ctx.lineWidth = 1.5 / z; ctx.stroke(p);
  }
  for (const sd of [-1, 1]) { ctx.fillStyle = cylGrad(sd * 150 - 20, sd * 150 + 20, 0); ga(1); ctx.fillRect(sd * 150 - 20, -402, 40, 30); }
  sphere(TURB_L.x, TURB_L.y, TURB_L.r, 0.45); sphere(TURB_R.x, TURB_R.y, TURB_R.r, 0.45);
  sphere(PUMP_L.x, PUMP_L.y, PUMP_L.r, 0); sphere(PUMP_R.x, PUMP_R.y, PUMP_R.r, 0);
  for (const p of [PUMP_L, PUMP_R]) { ctx.beginPath(); ctx.arc(p.x, p.y, p.r * 0.7, Math.PI * 0.9, Math.PI * 2.1); ga(0.35); ctx.strokeStyle = '#000'; ctx.lineWidth = 3 / z; ctx.stroke(); }
  // inlets + flanges
  for (const sd of [-1, 1]) {
    ctx.save(); ctx.beginPath(); ctx.rect(-1000, -722, 2000, 1000); ctx.clip();
    tube(sd < 0 ? PATHS.loxIn : PATHS.ch4In, 44); ctx.restore();
    ctx.fillStyle = cylGrad(sd * 150 - 34, sd * 150 + 34, 0); ga(1);
    rrect(sd * 150 - 34, -730, 68, 14, 4); ctx.fill();
    rrect(sd * 150 - 30, -566, 60, 12, 4); ctx.fill();
  }
  // gimbal
  const gg = ctx.createLinearGradient(0, -735, 0, -660);
  gg.addColorStop(0, '#c4c9d2'); gg.addColorStop(0.5, '#5c606a'); gg.addColorStop(1, '#202227');
  ga(1); ctx.fillStyle = gg; rrect(-72, -708, 144, 48, 12); ctx.fill();
  sphere(0, -712, 24, 0);
}

/* ------------------------------------------------------------ x-ray engine */
function mkStyle(col, a = 1) {
  return {
    out: rgba(col, 0.95), outDim: rgba(col, 0.42), compFill: 'rgba(5,15,28,0.9)', wallFill: 'rgba(60,110,165,0.30)',
    copper: 'rgba(255,150,90,0.8)', cav: 'rgba(0,5,12,0.62)', pipeIn: 'rgb(4,12,22)', lw: 2.2 / CAM.z, a,
  };
}
function pipeX(path, w, S) {
  ga(S.a); ctx.strokeStyle = S.out; ctx.lineWidth = w; ctx.stroke(path.p2d);
  ctx.strokeStyle = S.pipeIn; ctx.lineWidth = Math.max(1, w - 2 * S.lw); ctx.stroke(path.p2d);
}
function drawFlow(path, ck, t, ton, speed, spacing, w, A) {
  if (t < ton || A <= 0) return;
  const col = COL[ck], spr = SPR[ck];
  const travel = (t - ton) * speed, front = Math.min(path.len, travel);
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  ctx.strokeStyle = rgba(col, 1);
  ga(0.26 * A); ctx.lineWidth = w * 0.62; path.stroke(0, front);
  ga(0.5 * A); ctx.lineWidth = w * 0.18; path.stroke(0, front);
  const mMax = Math.floor(travel / spacing), mMin = Math.max(0, Math.ceil((travel - path.len) / spacing) - 1);
  for (let m = mMin; m <= mMax; m++) {
    const s = travel - m * spacing + (hash(m * 1.37 + ton) - 0.5) * spacing * 0.5;
    if (s < 0 || s > path.len) continue;
    const [x, y, ang] = path.at(s);
    const j = (hash(m * 2.71 + ton) - 0.5) * w * 0.4, nx = -Math.sin(ang), ny = Math.cos(ang);
    const sz = w * (0.8 + 0.5 * hash(m * 5.13 + ton));
    ga(0.9 * A); ctx.drawImage(spr, x + nx * j - sz / 2, y + ny * j - sz / 2, sz, sz);
    const q = path.at(s - sz * 0.7);
    ga(0.35 * A); ctx.drawImage(spr, q[0] + nx * j - sz * 0.35, q[1] + ny * j - sz * 0.35, sz * 0.7, sz * 0.7);
  }
  ctx.restore();
}
function chamberGlow(t, st) {
  const L = st.cham, fl = 0.88 + 0.12 * fbm(t * 20);
  const y2u = y => (y - G.yInj) / (G.yEx - G.yInj);
  ctx.save(); ctx.clip(P2.cav); ctx.globalCompositeOperation = 'lighter';
  const g = ctx.createLinearGradient(0, G.yInj, 0, G.yEx);
  g.addColorStop(0, `rgba(255,252,240,${0.95 * L * fl})`);
  g.addColorStop(y2u(0), `rgba(255,226,160,${0.92 * L * fl})`);
  g.addColorStop(y2u(G.yTh), `rgba(255,170,130,${0.85 * L})`);
  g.addColorStop(y2u(300), `rgba(205,130,255,${0.55 * L})`);
  g.addColorStop(1, `rgba(150,110,255,${0.4 * L})`);
  ga(1); ctx.fillStyle = g; ctx.fillRect(-320, G.yInj, 640, G.yEx - G.yInj);
  for (let i = 0; i < 7; i++) {
    const ph = (t * 1.6 + i / 7) % 1, y = lerp(G.yInj, G.yEx, ph * ph), r = rIn(y);
    ga(0.18 * L * (1 - ph)); ctx.drawImage(SOFT.white, -r, y - r * 0.4, 2 * r, r * 0.8);
  }
  ga(0.5 * L); ctx.drawImage(SOFT.white, -120, -150, 240, 260);
  ctx.restore();
}
function drawJets(t, st) {
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  for (let i = 0; i < 11; i++) {
    const x = -95 + i * 19, col = i % 2 ? COL.fuHot : COL.oxHot;
    const len = (55 + 45 * noise(t * 7 + i * 3.3)) * (0.6 + 0.4 * st.jets);
    const g = ctx.createLinearGradient(0, -141, 0, -141 + len);
    g.addColorStop(0, rgba(col, 0.9)); g.addColorStop(1, rgba(col, 0));
    ga(st.jets); ctx.strokeStyle = g; ctx.lineWidth = 7;
    ctx.beginPath(); ctx.moveTo(x, -141); ctx.lineTo(x + (i - 5) * 1.5, -141 + len); ctx.stroke();
  }
  ctx.restore();
}
function preburnerX(b, p2d, lit, ck, t, S, seed) {
  ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(p2d);
  if (lit > 0) {
    const col = COL[ck], fl = 0.82 + 0.18 * fbm(t * 16 + seed * 10);
    ctx.save(); ctx.clip(p2d); ctx.globalCompositeOperation = 'lighter';
    ctx.translate(b.x, b.y); ctx.scale(b.w * 0.75, b.h * 0.62);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, `rgba(255,255,255,${0.95 * lit * fl})`); g.addColorStop(0.35, rgba(col, 0.9 * lit * fl)); g.addColorStop(1, rgba(col, 0));
    ga(1); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, 1, 0, TAU); ctx.fill();
    ctx.restore();
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const s = b.h * 1.9; ga(0.55 * lit * fl); ctx.drawImage(SOFT[ck], b.x - s / 2, b.y - s / 2, s, s);
    ctx.restore();
  }
  ga(S.a); ctx.lineWidth = S.lw; ctx.strokeStyle = S.out; ctx.stroke(p2d);
  ctx.beginPath(); ctx.moveTo(b.x - b.w / 2 + 8, b.y - b.h / 2 + 22); ctx.lineTo(b.x + b.w / 2 - 8, b.y - b.h / 2 + 22);
  ga(S.a * 0.6); ctx.stroke();
}
function rotorX(c, ang, w, kind, ck, heat, S) {
  const col = COL[ck];
  ctx.beginPath(); ctx.arc(c.x, c.y, c.r, 0, TAU);
  ga(S.a); ctx.fillStyle = S.compFill; ctx.fill();
  if (heat > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const s = c.r * (kind === 'turb' ? 3.0 : 2.4);
    ga((kind === 'turb' ? 0.6 : 0.35) * heat); ctx.drawImage(SOFT[ck], c.x - s / 2, c.y - s / 2, s, s);
    ctx.restore();
  }
  ga(S.a); ctx.lineWidth = S.lw; ctx.strokeStyle = S.out;
  ctx.beginPath(); ctx.arc(c.x, c.y, c.r, 0, TAU); ctx.stroke();
  ctx.beginPath(); ctx.arc(c.x, c.y, c.r * 0.88, 0, TAU); ga(S.a * 0.35); ctx.stroke();
  const n = kind === 'pump' ? 7 : 14;
  const span = Math.abs(w) * TAU / FPS * 0.75;
  const ghosts = 1 + Math.min(5, Math.floor(Math.abs(w) * 2.5));
  const dir = ang < 0 ? -1 : 1;
  ctx.save(); ctx.translate(c.x, c.y); ctx.lineCap = 'round';
  ctx.strokeStyle = heat > 0.05 ? rgba(mixc(COL.cyan, col, heat), 1) : S.out;
  for (let g = 0; g < ghosts; g++) {
    const a0 = ang - dir * (ghosts > 1 ? span * g / (ghosts - 1) : 0);
    ga(S.a * (g === 0 ? 0.95 : 0.5 / Math.sqrt(ghosts)));
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const a = a0 + i * TAU / n;
      if (kind === 'pump') {
        const r0 = c.r * 0.22, r1 = c.r * 0.8, k = dir * 0.95;
        ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
        ctx.quadraticCurveTo(Math.cos(a + k * 0.45) * c.r * 0.6, Math.sin(a + k * 0.45) * c.r * 0.6, Math.cos(a + k) * r1, Math.sin(a + k) * r1);
      } else {
        const r0 = c.r * 0.46, r1 = c.r * 0.8;
        ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
        ctx.lineTo(Math.cos(a + dir * 0.2) * r1, Math.sin(a + dir * 0.2) * r1);
      }
    }
    ctx.lineWidth = c.r * (kind === 'pump' ? 0.075 : 0.06); ctx.stroke();
  }
  ctx.beginPath(); ctx.arc(0, 0, c.r * (kind === 'pump' ? 0.2 : 0.42), 0, TAU);
  ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(); ctx.lineWidth = S.lw; ctx.strokeStyle = S.out; ctx.stroke();
  ctx.beginPath(); ctx.arc(0, 0, c.r * 0.07, 0, TAU); ctx.fillStyle = S.out; ctx.fill();
  ctx.restore();
}
function drawClutter(level, S) {
  for (const c of CLUT[level]) pipeX(c.p, c.w, S);
  if (level < 2) return;
  for (let i = 0; i < 7; i++) {
    const h = k => hash(i * 9.7 + k * 1.3 + 40);
    const sd = h(1) < 0.5 ? -1 : 1;
    const x = sd * (170 + h(2) * 170), y = -600 + h(3) * 420, w = 50 + h(4) * 50, hh = 34 + h(5) * 40;
    rrect(x - w / 2, y - hh / 2, w, hh, 6); ga(S.a); ctx.fillStyle = S.compFill; ctx.fill();
    ctx.lineWidth = S.lw; ctx.strokeStyle = S.out; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x - w / 2 + 8, y); ctx.lineTo(x + w / 2 - 8, y); ga(S.a * 0.5); ctx.stroke();
  }
}
function drawXray(t, st, S, clutter) {
  const lw = S.lw;
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  // gimbal + thrust column
  ga(S.a * 0.8); ctx.strokeStyle = S.outDim; ctx.lineWidth = lw;
  ctx.setLineDash([12 / CAM.z, 9 / CAM.z]); ctx.strokeRect(-24, -662, 48, 446); ctx.setLineDash([]);
  ctx.beginPath(); ctx.moveTo(-58, -662); ctx.lineTo(-112, -530); ctx.moveTo(58, -662); ctx.lineTo(112, -530); ctx.stroke();
  rrect(-72, -708, 144, 48, 12); ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(); ctx.strokeStyle = S.out; ctx.stroke();
  ctx.beginPath(); ctx.arc(0, -708, 22, Math.PI, TAU); ctx.stroke();
  // chamber + nozzle in section
  ga(S.a); ctx.fillStyle = S.cav; ctx.fill(P2.cav);
  if (st && st.cham > 0) chamberGlow(t, st);
  ga(S.a); ctx.fillStyle = S.wallFill; ctx.fill(P2.wallR); ctx.fill(P2.wallL);
  ctx.strokeStyle = 'rgba(1,6,12,0.95)'; ctx.lineWidth = 5; ctx.stroke(PATHS.regenR.p2d); ctx.stroke(PATHS.regenL.p2d);
  ctx.lineWidth = lw; ctx.strokeStyle = S.copper; ctx.stroke(P2.innerR); ctx.stroke(P2.innerL);
  ctx.strokeStyle = S.out; ctx.stroke(P2.outerR); ctx.stroke(P2.outerL);
  const Re = G.rEx + wallTh(G.yEx);
  ctx.beginPath(); ctx.moveTo(-Re, G.yEx); ctx.lineTo(-G.rEx, G.yEx); ctx.moveTo(G.rEx, G.yEx); ctx.lineTo(Re, G.yEx); ctx.stroke();
  ga(S.a * 0.5); ctx.beginPath();
  for (const y of [150, 260, 370, 480, 580]) { const r = rIn(y) + wallTh(y); ctx.moveTo(r, y); ctx.lineTo(r + 12, y); ctx.moveTo(-r, y); ctx.lineTo(-r - 12, y); }
  ctx.stroke();
  for (const sd of [1, -1]) {
    rrect(sd > 0 ? G.rEx - 4 : -G.rEx - 34, G.yEx - 14, 38, 28, 9);
    ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(); ctx.strokeStyle = S.out; ctx.lineWidth = lw; ctx.stroke();
  }
  if (st) for (const k of ['regenR', 'regenL']) drawFlow(PATHS[k], 'ch4', t, 9.0, 760, 22, 11, st.flowA);
  // injector dome
  ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(P2.dome); ctx.strokeStyle = S.out; ctx.lineWidth = lw; ctx.stroke(P2.dome);
  ga(S.a * 0.8); ctx.beginPath(); for (let i = 0; i < 11; i++) { const x = -95 + i * 19; ctx.moveTo(x, -154); ctx.lineTo(x, -141); } ctx.stroke();
  ga(S.a * 0.5); ctx.beginPath(); ctx.moveTo(-112, -158); ctx.lineTo(112, -158); ctx.stroke();
  if (st && st.jets > 0) drawJets(t, st);
  // plumbing
  for (const k of PIPE_ORDER) pipeX(PATHS[k], PIPE_W[k], S);
  for (const sd of [-1, 1]) { rrect(sd * 150 - 34, -806, 68, 14, 4); ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(); ctx.strokeStyle = S.out; ctx.lineWidth = lw; ctx.stroke(); }
  if (st) for (const f of FLOWS) drawFlow(PATHS[f[0]], f[1], t, f[2], f[3], f[4], PIPE_W[f[0]] * 0.62, st.flowA);
  if (clutter) drawClutter(clutter, S);
  // rotating machinery
  const s = st || {};
  preburnerX(PB_L, P2.pbL, s.pbL || 0, 'oxHot', t, S, 1);
  preburnerX(PB_R, P2.pbR, s.pbR || 0, 'fuHot', t, S, 2);
  for (const sd of [-1, 1]) { rrect(sd * 150 - 20, -400, 40, 26, 6); ga(S.a); ctx.fillStyle = S.compFill; ctx.fill(); ctx.strokeStyle = S.out; ctx.lineWidth = lw; ctx.stroke(); }
  rotorX(TURB_L, s.angL || 0, s.wL || 0, 'turb', 'oxHot', s.hotL || 0, S);
  rotorX(TURB_R, s.angR || 0, s.wR || 0, 'turb', 'fuHot', s.hotR || 0, S);
  rotorX(PUMP_L, s.angL || 0, s.wL || 0, 'pump', 'lox', s.liqL || 0, S);
  rotorX(PUMP_R, s.angR || 0, s.wR || 0, 'pump', 'ch4', s.liqR || 0, S);
}

/* ------------------------------------------------------------------ plume */
// The soft, glowing part of the exhaust is drawn into a quarter-resolution buffer,
// blurred there (cheap) and added back on top: a soft bloom without a full-size blur.
const PSC = 0.25;
const PB1 = document.createElement('canvas'), PB2 = document.createElement('canvas');
PB1.width = PB2.width = W * PSC; PB1.height = PB2.height = H * PSC;
const pc1 = PB1.getContext('2d'), pc2 = PB2.getContext('2d');
const PL_R = G.rEx - 4, PL_LEN = 2100, PL_SP = 1.36 * PL_R, PL_D1 = 1.05 * PL_R;
const plProf = d => (d < 1.5 * PL_R ? PL_R * (1 - 0.2 * sstep(0, 1.5 * PL_R, d)) : 0.8 * PL_R + 0.12 * (d - 1.5 * PL_R));
function drawPlume(t, I) {
  if (I <= 0.002) return;
  const y0 = G.yEx, R = PL_R, Ic = Math.min(I, 1.4), fl = 0.86 + 0.14 * fbm(t * 24), Lp = PL_LEN;
  const c = pc1, al = a => { c.globalAlpha = clamp(GA * a); };
  c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, PB1.width, PB1.height);
  const k = CAM.z * PSC;
  c.setTransform(k, 0, 0, k, (W / 2 - CAM.x * CAM.z + SH.x) * PSC, (H / 2 - CAM.y * CAM.z + SH.y) * PSC);
  c.globalCompositeOperation = 'lighter';
  // ambient light around the jet
  let g = c.createRadialGradient(0, y0 + 300, 40, 0, y0 + 300, 1300);
  g.addColorStop(0, `rgba(185,115,255,${0.24 * Ic * fl})`); g.addColorStop(0.4, `rgba(105,55,215,${0.09 * Ic})`); g.addColorStop(1, 'rgba(40,20,90,0)');
  al(1); c.fillStyle = g; c.fillRect(-1600, y0 - 1000, 3200, 2900);
  // nested jet layers
  [[1.25, 0.075, [110, 70, 255]], [1.0, 0.11, [150, 110, 255]], [0.74, 0.12, [205, 165, 255]], [0.42, 0.13, [255, 225, 250]]].forEach(([ws, a, col], li) => {
    c.beginPath(); c.moveTo(-R * ws, y0);
    for (let d = 0; d <= Lp; d += 50) c.lineTo(-plProf(d) * ws * (1 + 0.06 * (noise(d * 0.006 - t * 7 + li * 3) - 0.5)), y0 + d);
    for (let d = Lp; d >= 0; d -= 50) c.lineTo(plProf(d) * ws * (1 + 0.06 * (noise(d * 0.006 - t * 7 + li * 3 + 11) - 0.5)), y0 + d);
    c.closePath();
    const lg = c.createLinearGradient(0, y0, 0, y0 + Lp);
    lg.addColorStop(0, rgba(col, a * Ic * fl)); lg.addColorStop(0.35, rgba(col, a * 0.7 * Ic)); lg.addColorStop(1, rgba(col, 0));
    al(1); c.fillStyle = lg; c.fill();
  });
  // shock-diamond cells: converging / diverging glow between Mach disks
  let prevY = y0, prevW = R * 0.98;
  for (let i = 0; i < 7; i++) {
    const dy = y0 + PL_D1 + i * PL_SP, a = Ic * Math.max(0, 1 - i * 0.14) * (0.85 + 0.15 * noise(t * 30 + i * 3.7));
    const wMax = plProf(dy - y0) * (0.62 - i * 0.03), wDisk = plProf(dy - y0) * 0.3;
    // the cell that ends at this disk
    const cg = c.createLinearGradient(0, prevY, 0, dy);
    cg.addColorStop(0, `rgba(255,185,170,${(i ? 0.34 : 0.42) * a})`); cg.addColorStop(1, `rgba(255,130,160,${0.08 * a})`);
    c.beginPath(); c.moveTo(-prevW, prevY);
    c.quadraticCurveTo(-wMax * (i ? 1 : 0.95), lerp(prevY, dy, 0.45), -wDisk, dy);
    c.lineTo(wDisk, dy); c.quadraticCurveTo(wMax * (i ? 1 : 0.95), lerp(prevY, dy, 0.45), prevW, prevY); c.closePath();
    al(1); c.fillStyle = cg; c.fill();
    // hot blob just behind the disk
    c.save(); c.translate(0, dy + PL_SP * 0.18); c.scale(wMax * 0.9, PL_SP * 0.42);
    const bg = c.createRadialGradient(0, -0.2, 0, 0, 0, 1);
    bg.addColorStop(0, `rgba(255,240,220,${0.9 * a})`); bg.addColorStop(0.35, `rgba(255,150,120,${0.6 * a})`); bg.addColorStop(1, 'rgba(255,90,150,0)');
    c.fillStyle = bg; c.beginPath(); c.arc(0, 0, 1, 0, TAU); c.fill(); c.restore();
    prevY = dy; prevW = wDisk;
  }
  // turbulent edges
  for (let i = 0; i < 40; i++) {
    const spd = 700 + 700 * hash(i * 7.7), d = (t * spd + hash(i * 3.1) * Lp) % Lp;
    const side = hash(i * 1.3) < 0.5 ? -1 : 1, x = side * plProf(d) * (0.6 + 0.5 * hash(i * 5.3)), r = 60 + d * 0.15;
    al(0.07 * Ic * (1 - d / Lp)); c.drawImage(i % 3 ? SOFT.violet : SOFT.pink, x - r, y0 + d - r, 2 * r, 2 * r);
  }
  // white-hot exit plane + core
  al(0.6 * Math.min(1, Ic)); c.drawImage(SOFT.white, -R * 1.1, y0 - R * 0.25, R * 2.2, R * 0.7);
  const cg0 = c.createLinearGradient(0, y0, 0, y0 + PL_D1 + PL_SP * 2);
  cg0.addColorStop(0, `rgba(255,250,255,${0.28 * Math.min(1, Ic)})`); cg0.addColorStop(1, 'rgba(255,220,255,0)');
  al(1); c.fillStyle = cg0; c.fillRect(-R * 0.14, y0, R * 0.28, PL_D1 + PL_SP * 2);
  // blur the buffer and add it to the frame
  pc2.setTransform(1, 0, 0, 1, 0, 0); pc2.globalCompositeOperation = 'source-over'; pc2.globalAlpha = 1;
  pc2.clearRect(0, 0, PB2.width, PB2.height);
  pc2.filter = 'blur(2.5px)'; pc2.drawImage(PB1, 0, 0); pc2.filter = 'none';
  pc2.globalCompositeOperation = 'lighter'; pc2.globalAlpha = 0.35; pc2.drawImage(PB1, 0, 0);
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 1;
  ctx.imageSmoothingQuality = 'high'; ctx.drawImage(PB2, 0, 0, W, H);
  ctx.restore();
  // crisp details on top: Mach disks + hot core
  applyCam();
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 6; i++) {
    const dy = y0 + PL_D1 + i * PL_SP, a = Ic * Math.max(0, 0.95 - i * 0.16) * (0.8 + 0.2 * noise(t * 34 + i * 5.1));
    const wd = plProf(dy - y0) * 0.32;
    const mg = ctx.createRadialGradient(0, dy, 0, 0, dy, wd);
    mg.addColorStop(0, `rgba(255,255,255,${a})`); mg.addColorStop(0.6, `rgba(255,225,200,${0.7 * a})`); mg.addColorStop(1, 'rgba(255,180,170,0)');
    ctx.save(); ctx.translate(0, dy); ctx.scale(1, 0.16); ctx.translate(0, -dy);
    ga(1); ctx.fillStyle = mg; ctx.beginPath(); ctx.arc(0, dy, wd, 0, TAU); ctx.fill();
    ctx.restore();
  }
  ctx.restore();
}
function drawSparks(t, I) {
  if (I <= 0) return;
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  const P = 0.9;
  for (let i = 0; i < 26; i++) {
    const age = (t + hash(i * 1.7) * P) % P, life = 1 - age / P;
    const side = hash(i * 2.9) < 0.5 ? -1 : 1;
    const x0 = side * G.rEx * (0.55 + 0.4 * hash(i * 3.3)), vx = side * (250 + hash(i * 5.9) * 700), vy = 500 + hash(i * 8.1) * 900;
    const x = x0 + vx * age, y = G.yEx + 40 + vy * age + 400 * age * age;
    const sz = 2 + 2.5 * hash(i * 4.4);
    ga(life * life * Math.min(1, I)); ctx.strokeStyle = i % 3 ? 'rgb(255,190,110)' : 'rgb(255,235,200)'; ctx.lineWidth = sz;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - vx * 0.018, y - (vy + 800 * age) * 0.018); ctx.stroke();
  }
  ctx.restore();
}
function drawEngineWorld(t, st) {
  applyCam(); GA = 1;
  const S = mkStyle(mixc(COL.cyan, COL.gold, sstep(18.6, 19.3, t)));
  const lu = sstep(18.15, 18.85, t);
  if (lu > 0) {
    const SD = mkStyle([120, 175, 225], 0.9);
    for (const [dx, cl] of [[-1680, 2], [-840, 1]]) {
      ctx.save(); ctx.translate(dx - 160 * (1 - eo(lu)), 0);
      withAlpha(lu, () => drawXray(t, null, SD, cl));
      ctx.restore();
    }
  }
  if (st.scan !== null) {
    ctx.save(); ctx.beginPath(); ctx.rect(-4000, -4000, 8000, st.scan + 4000); ctx.clip(); drawXray(t, st, S, 0); ctx.restore();
    ctx.save(); ctx.beginPath(); ctx.rect(-4000, st.scan, 8000, 8000); ctx.clip(); drawSolid(t, st); ctx.restore();
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const gy = st.scan, gb = ctx.createLinearGradient(0, gy - 110, 0, gy + 6);
    gb.addColorStop(0, 'rgba(120,215,255,0)'); gb.addColorStop(0.8, 'rgba(120,215,255,0.28)'); gb.addColorStop(1, 'rgba(225,250,255,0.95)');
    ga(1); ctx.fillStyle = gb; ctx.fillRect(-560, gy - 110, 1120, 116);
    ctx.restore();
  } else if (st.xray) drawXray(t, st, S, 0);
  else drawSolid(t, st);
  drawPlume(t, st.plume);
  if (st.sparks) drawSparks(t, st.plume);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}

/* ---------------------------------------------------------- booster (33x) */
function drawBell(x, y, r, L) {
  const rg = ctx.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.2, x, y, r * 1.12);
  rg.addColorStop(0, '#5a5650'); rg.addColorStop(0.7, '#2b2925'); rg.addColorStop(1, '#0d0c0b');
  ctx.beginPath(); ctx.arc(x, y, r * 1.1, 0, TAU); ga(1); ctx.fillStyle = rg; ctx.fill();
  const ig = ctx.createRadialGradient(x, y, r * 0.1, x, y, r);
  ig.addColorStop(0, '#020203'); ig.addColorStop(0.75, '#141214'); ig.addColorStop(1, '#2c2826');
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fillStyle = ig; ctx.fill();
  if (L > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const s = r * 2.7; ga(0.3 * L); ctx.drawImage(SOFT.violet, x - s / 2, y - s / 2, s, s);
    const lg = ctx.createRadialGradient(x, y, 0, x, y, r);
    lg.addColorStop(0, `rgba(255,255,250,${L})`); lg.addColorStop(0.15, `rgba(255,240,200,${L})`);
    lg.addColorStop(0.36, `rgba(255,160,110,${0.85 * L})`); lg.addColorStop(0.62, `rgba(225,90,190,${0.6 * L})`);
    lg.addColorStop(0.88, `rgba(120,70,235,${0.45 * L})`); lg.addColorStop(1, `rgba(80,50,200,${0.2 * L})`);
    ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ga(1); ctx.fillStyle = lg; ctx.fill();
    ctx.beginPath(); ctx.arc(x, y, r * 0.42, 0, TAU); ga(0.35 * L); ctx.lineWidth = 2; ctx.strokeStyle = 'rgb(255,200,160)'; ctx.stroke();
    ctx.restore();
  }
  // crisp nozzle lip on top
  ctx.beginPath(); ctx.arc(x, y, r * 1.03, 0, TAU); ga(0.9); ctx.lineWidth = r * 0.11; ctx.strokeStyle = 'rgb(44,39,35)'; ctx.stroke();
  ctx.beginPath(); ctx.arc(x, y, r * 1.09, 0, TAU); ga(0.55); ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgb(225,195,165)'; ctx.stroke();
}
function drawBooster(t) {
  const A = sstep(21.76, 21.95, t) * (1 - sstep(24.6, 25.0, t));
  if (A <= 0) return;
  ctx.setTransform(1, 0, 0, 1, SH.x, SH.y);
  withAlpha(A, () => {
    const cx = 540, cy = 1040;
    const s = lerp(0.9, 1.0, eo(pr(t, 21.76, 23.0))) + 0.03 * pr(t, 23, 25);
    const px = 88 * s, Rb = 4.5 * px;
    const g = ctx.createRadialGradient(cx - Rb * 0.3, cy - Rb * 0.35, Rb * 0.1, cx, cy, Rb * 1.05);
    g.addColorStop(0, '#2a2b30'); g.addColorStop(0.7, '#15161a'); g.addColorStop(1, '#08080a');
    ctx.beginPath(); ctx.arc(cx, cy, Rb, 0, TAU); ga(1); ctx.fillStyle = g; ctx.fill();
    ctx.lineWidth = 10; ctx.strokeStyle = '#3a3b41'; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, Rb - 9, 0, TAU); ctx.lineWidth = 2; ctx.strokeStyle = 'rgba(255,255,255,0.18)'; ctx.stroke();
    ga(0.35); ctx.strokeStyle = '#000'; ctx.lineWidth = 3;
    for (const rr of [1.55, 3.15]) { ctx.beginPath(); ctx.arc(cx, cy, rr * px, 0, TAU); ctx.stroke(); }
    let total = 0;
    for (const e of BOOST) {
      const ex = cx + Math.cos(e.a) * e.r * px, ey = cy + Math.sin(e.a) * e.r * px;
      const t0 = e.ring === 0 ? 22.0 + e.k * 0.035 : e.ring === 1 ? 22.13 + e.k * 0.012 : 22.27 + e.k * 0.008;
      const L = sstep(t0, t0 + 0.09, t) * (0.88 + 0.12 * noise(t * 26 + e.k * 7.1 + e.ring * 13.3)) * (1 - 0.4 * sstep(24.4, 25, t));
      total += L;
      drawBell(ex, ey, 0.6 * px, L);
    }
    const B = total / 33;
    if (B > 0) {
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      let s2 = Rb * 3.2; ga(0.32 * B); ctx.drawImage(SOFT.violet, cx - s2 / 2, cy - s2 / 2, s2, s2);
      s2 = Rb * 1.5; ga(0.2 * B); ctx.drawImage(SOFT.pink, cx - s2 / 2, cy - s2 / 2, s2, s2);
      const hg = ctx.createLinearGradient(0, 0, W, 0);
      hg.addColorStop(0, 'rgba(160,120,255,0)'); hg.addColorStop(0.5, `rgba(230,210,255,${0.5 * B})`); hg.addColorStop(1, 'rgba(160,120,255,0)');
      ga(1); ctx.fillStyle = hg; ctx.fillRect(0, cy - 3, W, 6);
      ctx.restore();
    }
  });
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}

/* --------------------------------------------------------------- overlays */
function callout(t, t0, t1, wx, wy, lx, ly, align, title, sub, col, o = {}) {
  const A = win(t, t0, t1, 0.3, 0.3); if (A <= 0) return;
  const [ax, ay] = w2s(wx, wy);
  const tSize = o.tSize || 36, tFam = o.tFam || 'BV', tW = o.tWeight || 800;
  const sSize = o.sSize || 30, sFam = o.sFam || 'BV', sW = o.sWeight || 600;
  const wMax = Math.max(tw(title, tSize, tW, tFam, 1), sub ? tw(sub, sSize, sW, sFam) : 0) + 6;
  const ux0 = align === 'left' ? lx : lx - wMax, ux1 = align === 'left' ? lx + wMax : lx;
  const near = (ax >= ux0 && ax <= ux1) ? ax : (Math.abs(ax - ux0) < Math.abs(ax - ux1) ? ux0 : ux1);
  const p = eo(pr(t, t0, t0 + 0.45));
  withAlpha(A, () => {
    ctx.save(); ctx.lineCap = 'round';
    const pulse = ((t - t0) * 1.4) % 1;
    ctx.beginPath(); ctx.arc(ax, ay, 7, 0, TAU); ga(1); ctx.fillStyle = rgba(col, 1); ctx.fill();
    ctx.beginPath(); ctx.arc(ax, ay, 7 + 20 * pulse, 0, TAU); ga(0.8 * (1 - pulse)); ctx.strokeStyle = rgba(col, 1); ctx.lineWidth = 2; ctx.stroke();
    const d1 = Math.hypot(near - ax, ly - ay), tot = d1 + Math.max(near - ux0, ux1 - near), cur = p * tot;
    ga(0.95); ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(ax, ay);
    if (cur <= d1) { const u = d1 > 0 ? cur / d1 : 1; ctx.lineTo(lerp(ax, near, u), lerp(ay, ly, u)); ctx.stroke(); }
    else {
      ctx.lineTo(near, ly); ctx.stroke();
      const gr = cur - d1;
      ctx.beginPath(); ctx.moveTo(Math.max(ux0, near - gr), ly); ctx.lineTo(Math.min(ux1, near + gr), ly); ctx.stroke();
    }
    ctx.restore();
    const tp = eo(pr(t, t0 + 0.18, t0 + 0.55));
    withAlpha(tp, () => {
      const dy = 10 * (1 - tp), sh = { shadow: 'rgba(0,0,0,0.9)', shadowB: 14, shadowY: 2 };
      const yT = o.under ? ly + tSize + 6 : ly - 12;
      const yS = o.under ? ly + tSize + sSize + 18 : ly + sSize + 8;
      txt(title, lx, yT + dy, { size: tSize, weight: tW, fam: tFam, align, color: rgba(col, 1), ls: 1, ...sh });
      if (sub) txt(sub, lx, yS + dy, { size: sSize, weight: sW, fam: sFam, align, color: o.sCol || '#eaf3ff', ...sh });
    });
  });
}
function header(t, t0, t1, num, title, desc, col) {
  const A = win(t, t0, t1, 0.35, 0.3); if (A <= 0) return;
  const p = eo(pr(t, t0, t0 + 0.5));
  withAlpha(A, () => {
    const x = 64, y = 236, off = 40 * (1 - p);
    rrect(x - off, y, 96, 76, 16); ga(1); ctx.fillStyle = rgba(col, 1); ctx.fill();
    txt(num, x - off + 48, y + 59, { size: 54, weight: 800, fam: 'BC', align: 'center', color: '#08111c' });
    withAlpha(p, () => {
      txt(title, x + 120 + off * 0.6, y + 60, { size: 60, weight: 800, color: '#fff', shadow: 'rgba(0,0,0,0.7)', shadowB: 16 });
      txt(desc, x + 120 + off * 0.6, y + 112, { size: 33, weight: 500, color: 'rgba(214,232,255,0.92)', shadow: 'rgba(0,0,0,0.7)', shadowB: 12 });
    });
  });
}
function hudFrame(t) {
  const A = win(t, 3.4, 21.6, 0.5, 0.3) * 0.55; if (A <= 0) return;
  withAlpha(A, () => {
    ctx.save(); ctx.strokeStyle = 'rgb(130,215,255)'; ctx.lineWidth = 2; ga(1);
    const m = 36, L = 46;
    for (const [x, y, sx, sy] of [[m, 196, 1, 1], [W - m, 196, -1, 1], [m, 1500, 1, -1], [W - m, 1500, -1, -1]]) {
      ctx.beginPath(); ctx.moveTo(x, y + sy * L); ctx.lineTo(x, y); ctx.lineTo(x + sx * L, y); ctx.stroke();
    }
    ctx.restore();
    const ts = Math.max(0, t - 3);
    txt(`T+ 00:${String(Math.floor(ts)).padStart(2, '0')}.${String(Math.floor((ts % 1) * 100)).padStart(2, '0')}`, m + 8, 1488, { size: 19, weight: 500, fam: 'JM', color: 'rgb(130,215,255)' });
    txt('SIM // RAPTOR 3 // CH4-LOX', W - m - 8, 1488, { size: 19, weight: 500, fam: 'JM', align: 'right', color: 'rgb(130,215,255)' });
  });
}
function hookText(t) {
  if (t > 3.2) return;
  withAlpha(1 - sstep(2.88, 3.12, t), () => {
    txt('SPACEX  ·  RAPTOR 3', 540, 226, { size: 34, weight: 700, fam: 'BC', ls: 8, align: 'center', color: '#ffb547', shadow: 'rgba(0,0,0,0.8)' });
    const s1 = lerp(1.12, 1, eback(pr(t, 0, 0.3)));
    ctx.save(); ctx.translate(540, 400); ctx.scale(s1, s1);
    txt('CHỈ NẶNG', 0, -98, { size: 58, weight: 800, align: 'center', shadow: 'rgba(0,0,0,0.9)', shadowB: 20 });
    txt('1,5 TẤN', 0, 94, { size: 150, weight: 900, align: 'center', shadow: 'rgba(0,0,0,0.9)', shadowB: 30, shadowY: 6 });
    ctx.restore();
    if (t >= 1.5) {
      const p2 = pr(t, 1.5, 1.78), s2 = lerp(1.75, 1, eexpo(p2));
      const n = Math.round(280 * eo(pr(t, 1.5, 1.85)));
      ctx.save(); ctx.translate(540, 792); ctx.scale(s2, s2);
      withAlpha(clamp(p2 * 5), () => {
        txt('NHƯNG ĐẨY ĐƯỢC', 0, -223, { size: 56, weight: 800, align: 'center', shadow: 'rgba(0,0,0,0.9)', shadowB: 20 });
        const g = ctx.createLinearGradient(0, -140, 0, 10);
        g.addColorStop(0, '#fff1b0'); g.addColorStop(0.45, '#ffb13b'); g.addColorStop(1, '#ff5a1a');
        txt(`${n} TẤN`, 0, 0, { size: 180, weight: 900, align: 'center', color: g, glow: 'rgba(255,110,30,0.75)', glowB: 46 });
      });
      ctx.restore();
    }
    const p3 = eo(pr(t, 2.15, 2.45));
    if (p3 > 0) withAlpha(p3, () => {
      const y = 866 + 20 * (1 - p3);
      rrect(240, y - 46, 600, 84, 42); ga(0.72); ctx.fillStyle = '#000'; ctx.fill();
      ga(1); ctx.strokeStyle = 'rgba(255,180,80,0.85)'; ctx.lineWidth = 2.5; ctx.stroke();
      txt('Bí mật nằm bên trong', 515, y + 12, { size: 40, weight: 700, align: 'center' });
      arrowDown(782, y - 4 + 6 * Math.sin(t * 12), 17, '#ffb547');
    });
  });
}
function titleText(t) {
  const A = win(t, 3.25, 5.95, 0.01, 0.3);
  if (A > 0) withAlpha(A, () => {
    const word = 'RAPTOR 3', total = tw(word, 170, 800, 'BC', 10);
    let x = 540 - total / 2;
    for (let i = 0; i < word.length; i++) {
      const cw = tw(word[i], 170, 800, 'BC', 10), p = eo(pr(t, 3.3 + i * 0.045, 3.75 + i * 0.045));
      ctx.save(); ctx.beginPath(); ctx.rect(x - 12, 196, cw + 24, 180); ctx.clip();
      txt(word[i], x, 365 + 160 * (1 - p), { size: 170, weight: 800, fam: 'BC', ls: 10, glow: 'rgba(120,210,255,0.55)', glowB: 26 });
      ctx.restore();
      x += cw;
    }
    const p2 = eo(pr(t, 3.75, 4.2));
    withAlpha(p2, () => {
      txt('ĐỘNG CƠ ĐỐT TẦNG TOÀN DÒNG', 540, 428 + 14 * (1 - p2), { size: 38, weight: 800, align: 'center', color: '#8fdcff', ls: 2 });
      txt('Full-Flow Staged Combustion  ·  Mêtan + Oxy lỏng', 540, 472 + 14 * (1 - p2), { size: 27, weight: 500, align: 'center', color: 'rgba(210,228,250,0.85)' });
    });
  });
  callout(t, 4.2, 5.85, 150, -470, 1020, 600, 'right', 'Bơm turbo', null, COL.cyan);
  callout(t, 4.45, 5.85, -308, -350, 60, 640, 'left', 'Buồng đốt sơ bộ', null, COL.cyan);
  callout(t, 4.7, 5.85, -104, -40, 60, 1000, 'left', 'Buồng đốt chính', null, COL.cyan);
  callout(t, 4.95, 5.85, 285, 420, 950, 1200, 'right', 'Loa phụt', null, COL.cyan);
}
function badgeFullFlow(t) {
  const A = win(t, 12.25, 13.9, 0.25, 0.3); if (A <= 0) return;
  const p = eback(pr(t, 12.25, 12.6));
  withAlpha(A, () => {
    ctx.save(); ctx.translate(540, 1400); const s = lerp(0.7, 1, p); ctx.scale(s, s);
    rrect(-330, -70, 660, 140, 30); ga(0.82); ctx.fillStyle = 'rgb(4,10,20)'; ctx.fill();
    const bg = ctx.createLinearGradient(-330, 0, 330, 0); bg.addColorStop(0, rgba(COL.oxHot, 1)); bg.addColorStop(1, rgba(COL.fuHot, 1));
    ga(1); ctx.strokeStyle = bg; ctx.lineWidth = 3; ctx.stroke();
    txt('FULL-FLOW', 0, -8, { size: 60, weight: 800, fam: 'BC', ls: 4, align: 'center', color: '#ffd27a' });
    txt('100% nhiên liệu đi qua tuabin', 0, 44, { size: 32, weight: 600, align: 'center' });
    ctx.restore();
  });
}
function regenNote(t) {
  const A = win(t, 14.95, 15.95, 0.25, 0.25); if (A <= 0) return;
  withAlpha(A, () => {
    const wy = 390, [, sy] = w2s(0, wy);
    const [lx] = w2s(-(rIn(wy) + wallTh(wy) / 2), wy), [rx] = w2s(rIn(wy) + wallTh(wy) / 2, wy);
    ctx.save(); ga(0.9); ctx.strokeStyle = rgba(COL.ch4, 1); ctx.lineWidth = 2.5; ctx.setLineDash([6, 6]);
    ctx.beginPath(); ctx.moveTo(lx, sy); ctx.lineTo(300, sy); ctx.moveTo(780, sy); ctx.lineTo(rx, sy); ctx.stroke();
    ctx.setLineDash([]);
    for (const x of [lx, rx]) { ctx.beginPath(); ctx.arc(x, sy, 7, 0, TAU); ctx.fillStyle = rgba(COL.ch4, 1); ctx.fill(); }
    ctx.restore();
    rrect(300, sy - 60, 480, 112, 24); ga(0.85); ctx.fillStyle = 'rgb(4,10,20)'; ctx.fill();
    ga(1); ctx.strokeStyle = rgba(COL.ch4, 0.9); ctx.lineWidth = 2.5; ctx.stroke();
    txt('Mêtan lạnh chảy trong vách', 540, sy - 10, { size: 31, weight: 700, align: 'center', color: rgba(COL.ch4, 1) });
    txt('làm mát buồng đốt & loa phụt', 540, sy + 32, { size: 27, weight: 500, align: 'center', color: '#e6eef8' });
  });
}
function lineupText(t) {
  const A = win(t, 18.85, 21.5, 0.3, 0.25); if (A <= 0) return;
  const xs = [238, 540, 842], names = ['RAPTOR 1', 'RAPTOR 2', 'RAPTOR 3'];
  const thrust = [185, 230, 280], mass = [2080, 1630, 1525];
  withAlpha(A, () => {
    withAlpha(eo(pr(t, 19.05, 19.4)), () => {
      txt('LỰC ĐẨY', 540, 1074, { size: 24, weight: 700, align: 'center', color: '#8aa0b8', ls: 5 });
      txt('KHỐI LƯỢNG ĐỘNG CƠ', 540, 1204, { size: 24, weight: 700, align: 'center', color: '#8aa0b8', ls: 5 });
      ga(0.35); ctx.fillStyle = '#8aa0b8'; ctx.fillRect(120, 1040, 840, 2);
    });
    for (let i = 0; i < 3; i++) {
      const p = eo(pr(t, 18.95 + i * 0.12, 19.35 + i * 0.12)), hi = i === 2;
      withAlpha(p, () => {
        txt(names[i], xs[i], 1012 + 16 * (1 - p), { size: 44, weight: 700, fam: 'BC', ls: 3, align: 'center', color: hi ? '#ffc35c' : '#c9d6e6', shadow: 'rgba(0,0,0,0.8)', shadowB: 10 });
        const n1 = Math.round(thrust[i] * eo(pr(t, 19.1 + i * 0.12, 19.75 + i * 0.12)));
        richCenter(xs[i], 1142, [[String(n1), 68, 800, 'BC', hi ? '#ffc35c' : '#ffffff'], [' tấn', 28, 600, 'BV', '#9fb3c8']]);
        const n2 = Math.round(mass[i] * eo(pr(t, 19.35 + i * 0.12, 20.0 + i * 0.12)));
        richCenter(xs[i], 1272, [[fmtVN(n2), 58, 800, 'BC', hi ? '#ffc35c' : '#ffffff'], [' kg', 26, 600, 'BV', '#9fb3c8']]);
      });
    }
    const pc = eback(pr(t, 20.2, 20.55));
    if (pc > 0) withAlpha(clamp(pr(t, 20.2, 20.32)), () => {
      ctx.save(); ctx.translate(540, 1360); const s = lerp(0.8, 1, pc); ctx.scale(s, s);
      rrect(-310, -46, 620, 92, 30); ga(0.88); ctx.fillStyle = 'rgb(30,18,4)'; ctx.fill(); ga(1); ctx.strokeStyle = '#ffb547'; ctx.lineWidth = 2.5; ctx.stroke();
      richCenter(0, 4, [['+51% lực đẩy', 32, 800, 'BV', '#ffc35c'], ['   ·   ', 30, 600, 'BV', '#e9eef5'], ['nhẹ hơn 27%', 32, 800, 'BV', '#ffc35c']], false);
      txt('so với Raptor 1', 0, 34, { size: 21, weight: 500, align: 'center', color: '#c8b48e' });
      ctx.restore();
    });
    withAlpha(eo(pr(t, 20.4, 20.8)), () => txt('Nguồn: SpaceX (08/2024)', 540, 1440, { size: 21, weight: 500, align: 'center', color: '#7f93aa' }));
  });
}
function outroText(t) {
  const A = sstep(22.2, 22.35, t) * (1 - sstep(24.62, 24.98, t)); if (A <= 0) return;
  withAlpha(A, () => {
    const s = lerp(1.35, 1, eexpo(pr(t, 22.22, 22.5)));
    ctx.save(); ctx.translate(540, 330); ctx.scale(s, s);
    txt('33 × RAPTOR 3', 0, 0, { size: 116, weight: 800, fam: 'BC', ls: 4, align: 'center', glow: 'rgba(255,140,60,0.6)', glowB: 30 });
    ctx.restore();
    withAlpha(eo(pr(t, 22.45, 22.8)), () => {
      txt('TỔNG LỰC ĐẨY', 540, 405, { size: 34, weight: 800, align: 'center', color: '#d5e3f3', ls: 5 });
      const n = Math.round(9240 * eo(pr(t, 22.45, 23.15)));
      const g = ctx.createLinearGradient(0, 420, 0, 520);
      g.addColorStop(0, '#fff1b0'); g.addColorStop(0.5, '#ffb13b'); g.addColorStop(1, '#ff6a1f');
      txt('~' + fmtVN(n) + ' TẤN', 540, 512, { size: 104, weight: 800, fam: 'BC', align: 'center', color: g, glow: 'rgba(255,120,40,0.6)', glowB: 34 });
    });
    withAlpha(eo(pr(t, 22.9, 23.25)), () => {
      txt('Tầng đẩy Super Heavy  ·  Starship V3', 540, 564, { size: 29, weight: 600, align: 'center', color: 'rgba(225,235,248,0.92)' });
      txt('Hình minh hoạ đơn giản hoá · Số liệu: SpaceX', 540, 603, { size: 21, weight: 500, align: 'center', color: 'rgba(160,175,195,0.85)' });
    });
    const p4 = eback(pr(t, 23.45, 23.8));
    if (p4 > 0) withAlpha(clamp(pr(t, 23.45, 23.6)), () => {
      ctx.save(); ctx.translate(540, 1478); const sc = lerp(0.7, 1, p4); ctx.scale(sc, sc);
      rrect(-290, -46, 580, 92, 46); ga(0.92); ctx.fillStyle = '#0b0b0f'; ctx.fill(); ga(1); ctx.strokeStyle = '#ffb547'; ctx.lineWidth = 3; ctx.stroke();
      txt('THEO DÕI ĐỂ XEM THÊM', 0, 13, { size: 36, weight: 800, align: 'center', ls: 2 });
      ctx.restore();
    });
  });
}
function drawOverlays(t) {
  ctx.setTransform(1, 0, 0, 1, 0, 0); GA = 1;
  const tg = ctx.createLinearGradient(0, 0, 0, 620);
  tg.addColorStop(0, 'rgba(1,4,9,0.82)'); tg.addColorStop(1, 'rgba(1,4,9,0)');
  ga(1); ctx.fillStyle = tg; ctx.fillRect(0, 0, W, 620);
  const bg = ctx.createLinearGradient(0, 1480, 0, H);
  bg.addColorStop(0, 'rgba(0,0,0,0)'); bg.addColorStop(1, 'rgba(0,0,0,0.38)');
  ctx.fillStyle = bg; ctx.fillRect(0, 1480, W, H - 1480);

  hudFrame(t);
  hookText(t);
  titleText(t);
  const TEMP = { sFam: 'BC', sSize: 48, sWeight: 700 };
  header(t, 6.35, 9.9, '01', 'BƠM TURBO', 'Hút nhiên liệu siêu lạnh vào động cơ', COL.lox);
  callout(t, 6.95, 9.85, -150, -600, 40, 634, 'left', 'OXY LỎNG', 'dưới −183°C', COL.lox, TEMP);
  callout(t, 7.2, 9.85, 150, -600, 1040, 634, 'right', 'MÊTAN LỎNG', 'dưới −162°C', COL.ch4, TEMP);
  header(t, 10.35, 13.9, '02', '2 BUỒNG ĐỐT SƠ BỘ', 'Khí cháy quay tuabin – tuabin kéo bơm', COL.oxHot);
  callout(t, 10.75, 13.85, -308, -300, 60, 1206, 'left', 'GIÀU OXY', 'quay bơm oxy', COL.oxHot, { under: true, tSize: 38, sSize: 28 });
  callout(t, 11.0, 13.85, 308, -300, 950, 1206, 'right', 'GIÀU MÊTAN', 'quay bơm mêtan', COL.fuHot, { under: true, tSize: 38, sSize: 28 });
  badgeFullFlow(t);
  header(t, 14.35, 17.95, '03', 'BUỒNG ĐỐT CHÍNH', 'Khí nóng gặp khí nóng – cháy cực mạnh', COL.gold);
  regenNote(t);
  callout(t, 16.45, 17.95, -60, -60, 60, 760, 'left', '> 3.000°C', 'nhiệt độ cháy', COL.gold, { tFam: 'BC', tSize: 66, sSize: 28 });
  callout(t, 16.65, 17.95, 60, -60, 1020, 760, 'right', '> 300 bar', 'như ở đáy biển sâu 3 km', COL.gold, { tFam: 'BC', tSize: 66, sSize: 28 });
  header(t, 18.6, 21.45, '04', '3 THẾ HỆ RAPTOR', 'Mạnh hơn · Nhẹ hơn · Gọn hơn', COL.gold);
  lineupText(t);
  outroText(t);
}
const FLASHES = [[0.033, 0.75, 0.1], [1.5, 0.45, 0.1], [3.0, 0.12, 0.15], [16.0, 0.6, 0.13], [22.0, 0.28, 0.07], [22.27, 0.22, 0.09]];
function drawPost(t) {
  ctx.setTransform(1, 0, 0, 1, 0, 0); GA = 1;
  const vg = ctx.createRadialGradient(W / 2, H / 2, H * 0.32, W / 2, H / 2, H * 0.78);
  vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,0.55)');
  ga(1); ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);
  let f = 0;
  for (const [t0, a, tau] of FLASHES) if (t >= t0) f += a * Math.exp(-(t - t0) / tau);
  if (f > 0.003) { ctx.save(); ctx.globalCompositeOperation = 'lighter'; ga(Math.min(1, f)); ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, W, H); ctx.restore(); }
  const dip = Math.max(win(t, 21.55, 22.0, 0.25, 0.18), sstep(24.62, 25.0, t));
  if (dip > 0) { ga(dip); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); }
  ga(1);
}

/* ------------------------------------------------------------------- main */
function render(t) {
  t = clamp(t, 0, DUR - 1e-6);
  GA = 1;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
  CAM = camAt(t);
  const sa = shakeAmp(t);
  SH.x = (noise(t * 21 + 3) - 0.5) * 2 * sa; SH.y = (noise(t * 19 + 71) - 0.5) * 2 * sa;
  const st = stateAt(t);
  drawBackground(t);
  if (t < 21.95) drawEngineWorld(t, st);
  if (t >= 21.75) drawBooster(t);
  drawOverlays(t);
  drawPost(t);
}

window.__render = render;
window.__frame = t => { render(t); return cv.toDataURL('image/png'); };
window.__meta = { W, H, DUR, FPS };

const CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,:;!?()/%+<>~–—·×°' +
  'ÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠẢẤẦẨẪẬẮẰẲẴẶẸẺẼẾỀỂỄỆỈỊỌỎỐỒỔỖỘỚỜỞỠỢỤỦỨỪỬỮỰỲỴỶỸ' +
  'àáâãèéêìíòóôõùúăđĩũơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ';
const loads = [];
for (const [fam, ws] of [['Be Vietnam Pro', [500, 600, 700, 800, 900]], ['Barlow Condensed', [600, 700, 800]], ['JetBrains Mono', [500, 700]]])
  for (const w of ws) loads.push(document.fonts.load(`${w} 40px "${fam}"`, CHARS));
const params = new URLSearchParams(location.search);
Promise.all(loads).then(() => document.fonts.ready).then(() => {
  window.__ready = true;
  if (params.has('render')) { document.body.classList.add('render'); render(params.has('t') ? parseFloat(params.get('t')) : 0); return; }
  // preview player: space = play/pause, arrows = seek
  let playing = !params.has('t'), t0 = performance.now(), base = params.has('t') ? parseFloat(params.get('t')) : 0;
  const now = () => (playing ? (base + (performance.now() - t0) / 1000) % DUR : base);
  addEventListener('keydown', e => {
    if (e.code === 'Space') { base = now(); playing = !playing; t0 = performance.now(); }
    if (e.code === 'ArrowRight' || e.code === 'ArrowLeft') { base = (now() + (e.code === 'ArrowRight' ? 1 : -1) + DUR) % DUR; t0 = performance.now(); }
  });
  cv.addEventListener('click', () => { base = now(); playing = !playing; t0 = performance.now(); });
  const loop = () => { render(now()); requestAnimationFrame(loop); };
  loop();
});
})();
