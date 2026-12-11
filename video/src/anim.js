'use strict';
/* =====================================================================
   ĐỘNG CƠ 2 KỲ — video giải thích 2D (1080x1920, 30 fps, ~55 s)
   window.renderFrame(t)  : vẽ 1 khung hình tại thời điểm t (giây, thời gian video)
   window.exportTimeline(): danh sách sự kiện (tiếng nổ, cue) cho phần âm thanh (thời gian video)
   ===================================================================== */
const W = 1080, H = 1920, FPS = 30;
/* Lịch thời gian khi có lời thuyết minh: build/timing.json (narration.py tạo, render.cjs nạp vào
   window.TIMING). Không có thì giữ nguyên bản gốc 55.5 s. */
const TIMING = window.TIMING || {};
const DUR = TIMING.durA || 55.5;                          // độ dài theo thời gian hoạt hình
const OUT_Q = TIMING.outroQ || 52.7, OUT_CTA = TIMING.outroCta || 53.3;
const FADE0 = TIMING.fade0 || 55.1, FADE1 = TIMING.fade1 || 55.5;
// time-warp: các điểm [giây video, giây hoạt hình]; độ dốc < 1 = hình chậm lại cho kịp lời đọc
const WARP = TIMING.warp && TIMING.warp.length ? TIMING.warp : [[0, 0]];
function warpMap(x, src, dst) {
  let i = 0;
  while (i < WARP.length - 1 && WARP[i + 1][src] <= x) i++;
  if (i === WARP.length - 1) return WARP[i][dst] + (x - WARP[i][src]);
  const p = WARP[i], q = WARP[i + 1];
  return p[dst] + ((q[dst] - p[dst]) * (x - p[src])) / (q[src] - p[src]);
}
const animT = (v) => warpMap(v, 0, 1);    // video -> hoạt hình
const videoT = (a) => warpMap(a, 1, 0);   // hoạt hình -> video
const slopeAt = (v) => (animT(v + 0.001) - animT(v - 0.001)) / 0.002;
const DUR_V = videoT(DUR);
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const off = document.createElement('canvas');
off.width = W; off.height = H;
const octx = off.getContext('2d');

/* ---------------- utils ---------------- */
const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
const lerp = (a, b, t) => a + (b - a) * t;
const inv = (a, b, x) => clamp((x - a) / (b - a));
const smooth = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
const eOut = (t) => 1 - Math.pow(1 - clamp(t), 3);
const eIn = (t) => Math.pow(clamp(t), 3);
const eIO = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const eBack = (t) => { t = clamp(t); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };
const fract = (x) => x - Math.floor(x);
const hash = (n) => fract(Math.sin(n * 127.1 + 311.7) * 43758.5453123);
const mod = (a, n) => ((a % n) + n) % n;
const D2R = Math.PI / 180, TAU = Math.PI * 2;
const win = (t, a, b, fi = 0.25, fo = 0.25) => Math.min(inv(a, a + fi, t), 1 - inv(b - fo, b, t));
const noise1 = (x) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i) * 2 - 1, hash(i + 1) * 2 - 1, u); };

function hex(h) { h = h.replace('#', ''); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; }
const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const rgba = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${clamp(a)})`;

const C = {
  bg1: hex('#0c1733'), bg2: hex('#060a16'),
  cavity: hex('#0a0f1e'),
  fresh: hex('#38bdf8'), freshLt: hex('#9be7ff'), freshDp: hex('#1d6fd6'),
  core: hex('#fffbe8'), flY: hex('#ffe066'), flO: hex('#ff8a1f'), flR: hex('#e8361b'),
  hot: hex('#ff7a1a'), ember: hex('#8a2c0d'), smoke: hex('#6f6862'), smokeLt: hex('#b7b0aa'),
  white: hex('#ffffff'), text: hex('#f1f5f9'), muted: hex('#9fb0c8'),
  orange: hex('#ff8a1f'), yellow: hex('#ffd23f'), green: hex('#34d399'), red: hex('#fb4f6b'),
  cyan: hex('#22d3ee'), blue: hex('#5fb4ff'), grey: hex('#c9c4be'),
};
const HI = { y: C.yellow, o: C.orange, g: C.grey, f: hex('#7fd8ff'), r: C.red, gr: C.green, w: C.white };

const FD = (w, s) => `${w} ${s}px "Inter Display", "Inter", sans-serif`;
const FU = (w, s) => `${w} ${s}px "Inter", sans-serif`;

/* ---------------- engine geometry ---------------- */
const G = {
  r: 95, l: 300, pinFromCrown: 95, pLen: 262, pHalf: 124.5, bore: 125,
  deck: -505, dome: -552, squish: 84,
  exTop: -371, exBot: -296, trTop: -338, trBot: -296, inTop: -205, inBot: -154,
  ccR: 175, ccOut: 236, plugTip: -530,
};
function kin(thDeg) {
  const a = thDeg * D2R, s = Math.sin(a), c = Math.cos(a);
  const pinY = -(G.r * c + Math.sqrt(G.l * G.l - G.r * G.r * s * s));
  const crown = pinY - G.pinFromCrown;
  return { cpx: G.r * s, cpy: -G.r * c, pinY, crown, skirt: crown + G.pLen };
}
function ports(k) {
  return {
    ex: clamp((k.crown - G.exTop) / (G.exBot - G.exTop)),
    tr: clamp((k.crown - G.trTop) / (G.trBot - G.trTop)),
    in: clamp((G.inBot - k.skirt) / (G.inBot - G.inTop)),
  };
}
function chamberTop(x) {
  const ax = Math.abs(x);
  if (ax >= G.squish) return G.deck;
  return G.deck - (G.deck - G.dome) * Math.sqrt(1 - (ax / G.squish) ** 2);
}
// trạng thái khí trong xi-lanh theo góc quay (0 = ĐCT)
function gasPhase(th) {
  const o = { flame: 0, hot: 0, scav: 0, comp: 0, spark: 0, burning: false };
  if (th >= 265) o.comp = inv(265, 352, th);
  else if (th < 30) o.comp = 1 - inv(0, 30, th) * 0.3;
  o.spark = th >= 337 && th < 351 ? Math.sin(Math.PI * inv(337, 351, th)) : 0;
  if (th >= 345 || th < 25) {
    const a = th >= 345 ? th - 345 : th + 15;
    o.flame = smooth(a / 40); o.hot = 1; o.burning = true;
  } else if (th < 265) {
    o.flame = 1;
    o.hot = th < 118 ? lerp(1, 0.42, inv(25, 118, th)) : lerp(0.42, 0.1, inv(118, 215, th));
    o.scav = th < 118 ? 0 : smooth(inv(118, 252, th));
  }
  return o;
}

/* ---------------- timeline: góc quay trục khuỷu ---------------- */
// [t, Θ (độ, cộng dồn), ω (độ/giây)]  — nội suy Hermite
const KEYS = [
  [0.00, -36, 360], [0.10, 0, 380], [0.95, 360, 440], [1.70, 720, 560],
  [3.00, 2310, 1900], [4.70, 3870, 0],
  [11.4, 3870, 0], [15.0, 4290, 0], [15.6, 4290, 0],
  [16.6, 4303, 9], [18.0, 4335, 30], [20.6, 4405, 20], [23.4, 4440, 10], [25.6, 4500, 30],
  [29.2, 4615, 25], [32.4, 4660, 12], [34.4, 4700, 40],
  [36.0, 4860, 260], [38.6, 5800, 450], [41.488, 7566, 672], [55.6, 17049.3, 672],
];
function hermite(k0, k1, t) {
  const h = k1[0] - k0[0], s = (t - k0[0]) / h, s2 = s * s, s3 = s2 * s;
  return (2 * s3 - 3 * s2 + 1) * k0[1] + (s3 - 2 * s2 + s) * h * k0[2] + (-2 * s3 + 3 * s2) * k1[1] + (s3 - s2) * h * k1[2];
}
function thetaAt(t) {
  if (t <= KEYS[0][0]) return KEYS[0][1] + (t - KEYS[0][0]) * KEYS[0][2];
  for (let i = 0; i < KEYS.length - 1; i++) if (t <= KEYS[i + 1][0]) return hermite(KEYS[i], KEYS[i + 1], t);
  const k = KEYS[KEYS.length - 1];
  return k[1] + (t - k[0]) * k[2];
}
const omegaAt = (t) => (thetaAt(t + 0.002) - thetaAt(t - 0.002)) / 0.004;

// mức hiển thị dòng khí (0..1)
function gasOn(t) {
  if (t < 4.6) return 1;
  if (t < 5.2) return 1 - inv(4.6, 5.2, t);
  if (t < 15.2) return 0;
  return inv(15.2, 15.6, t);
}
const explain = (t) => (t >= 15.2 && t < 35.0 ? 1 : 0);

/* ---------------- camera ---------------- */
const CAMK = [
  [0.0, 525, 1385, 0.9], [2.8, 525, 1365, 0.96], [3.6, 525, 1345, 1.0],
  [15.1, 525, 1345, 1.0], [15.9, 525, 1620, 1.32], [18.5, 525, 1620, 1.32], [19.6, 525, 1345, 1.0],
  [31.9, 525, 1345, 1.0], [32.6, 525, 1500, 1.16], [34.2, 525, 1500, 1.16], [35.2, 525, 1345, 1.0],
  [40.9, 525, 1345, 1.0], [41.9, 540, 800, 0.56], [50.2, 540, 800, 0.56],
  [51.1, 540, 1112, 0.66], [55.6, 540, 1105, 0.68],
];
function camAt(t) {
  if (t <= CAMK[0][0]) return { x: CAMK[0][1], y: CAMK[0][2], s: CAMK[0][3] };
  for (let i = 0; i < CAMK.length - 1; i++) {
    const a = CAMK[i], b = CAMK[i + 1];
    if (t <= b[0]) { const u = eIO(inv(a[0], b[0], t)); return { x: lerp(a[1], b[1], u), y: lerp(a[2], b[2], u), s: lerp(a[3], b[3], u) }; }
  }
  const k = CAMK[CAMK.length - 1];
  return { x: k[1], y: k[2], s: k[3] };
}

/* ---------------- precompute: dòng chảy & tiếng nổ ---------------- */
const DT = 1 / 600, NS = Math.ceil((DUR + 1) / DT);
const FIN = new Float32Array(NS), FTR = new Float32Array(NS), FEX = new Float32Array(NS);
const AIN = new Float32Array(NS), ATR = new Float32Array(NS), AEX = new Float32Array(NS);
const BANGS = [];
(function precompute() {
  let fin = 0, ftr = 0, fex = 0, ain = 0, atr = 0, aex = 0, prev = thetaAt(0);
  const kk = 1 - Math.exp(-DT / 0.12);
  for (let i = 0; i < NS; i++) {
    const t = i * DT, Th = thetaAt(t), th = mod(Th, 360);
    const dth = Math.abs(Th - prev);
    const p = ports(kin(th));
    const eff = Math.min(dth / DT, 260) * DT + 48 * explain(t) * DT;
    fin += p.in * (th > 180 ? 1 : 0.55) * eff;
    ftr += p.tr * eff;
    fex += p.ex * (th < 130 ? 2.1 : 1) * eff;
    ain += (p.in - ain) * kk; atr += (p.tr - atr) * kk; aex += (p.ex - aex) * kk;
    FIN[i] = fin; FTR[i] = ftr; FEX[i] = fex; AIN[i] = ain; ATR[i] = atr; AEX[i] = aex;
    // tiếng nổ: Θ vượt qua 360k + 6°
    if (i > 0) {
      const k0 = Math.floor((prev - 6) / 360), k1 = Math.floor((Th - 6) / 360);
      if (k1 > k0 && gasOn(t) > 0.5) BANGS.push({ t, n: k1, w: omegaAt(t) });
    }
    prev = Th;
  }
})();
function samp(arr, t) {
  const x = clamp(t / DT, 0, NS - 1.001), i = Math.floor(x), f = x - i;
  return arr[i] + (arr[i + 1] - arr[i]) * f;
}

/* ---------------- cues cho âm thanh ---------------- */
const CUES = [];
const cue = (t, type, extra) => { CUES.push(Object.assign({ t, type }, extra || {})); return t; };

/* ---------------- drawing helpers ---------------- */
let PAT = null;
function hatchPattern(g) {
  if (PAT) return PAT;
  const c = document.createElement('canvas'); c.width = c.height = 14;
  const h = c.getContext('2d');
  h.strokeStyle = 'rgba(255,255,255,0.075)'; h.lineWidth = 2;
  h.beginPath(); h.moveTo(-2, 16); h.lineTo(16, -2); h.moveTo(-2, 2); h.lineTo(2, -2); h.moveTo(12, 16); h.lineTo(16, 12); h.stroke();
  PAT = g.createPattern(c, 'repeat');
  return PAT;
}
function rr(g, x, y, w, h, r) { g.roundRect(x, y, w, h, r); }

function textW(g, str, font) { g.font = font; return g.measureText(str).width; }

// văn bản có tô màu: "Hòa khí {CHÁY NỔ|o}" ; xuống dòng bằng \n
function parseRich(str) {
  return str.split('\n').map((line) => {
    const segs = []; const re = /\{([^|}]+)\|([^}]+)\}/g; let last = 0, m;
    while ((m = re.exec(line))) {
      if (m.index > last) segs.push({ t: line.slice(last, m.index), c: null });
      segs.push({ t: m[1], c: m[2] }); last = re.lastIndex;
    }
    if (last < line.length) segs.push({ t: line.slice(last), c: null });
    return segs;
  });
}
function layoutRich(g, str, o) {
  const lines = parseRich(str);
  let size = o.size;
  const fN = (s) => FU(o.weight || 650, s), fH = (s) => FU(o.hiWeight || 800, s);
  const measure = (s) => lines.map((segs) => segs.reduce((w, sg) => w + textW(g, sg.t, sg.c ? fH(s) : fN(s)), 0));
  let widths = measure(size);
  const mw = Math.max(...widths);
  if (o.maxW && mw > o.maxW) { size = Math.floor(size * o.maxW / mw); widths = measure(size); }
  return { lines, widths, size, fN, fH, lineH: size * (o.lh || 1.28) };
}
function drawRich(g, L, cx, cy, o = {}) {
  const n = L.lines.length;
  g.textBaseline = 'middle'; g.textAlign = 'left';
  L.lines.forEach((segs, i) => {
    let x = cx - L.widths[i] / 2;
    const y = cy + (i - (n - 1) / 2) * L.lineH;
    for (const sg of segs) {
      const f = sg.c ? L.fH(L.size) : L.fN(L.size);
      g.font = f;
      const col = sg.c ? HI[sg.c] || C.white : o.color || C.text;
      if (sg.c && o.glow !== false) { g.shadowColor = rgba(col, 0.55); g.shadowBlur = 18; }
      else { g.shadowColor = 'rgba(0,0,0,0.55)'; g.shadowBlur = 10; }
      g.fillStyle = rgba(col, 1);
      g.fillText(sg.t, x, y);
      x += g.measureText(sg.t).width;
    }
  });
  g.shadowBlur = 0; g.shadowColor = 'transparent';
}

/* ---------------- background ---------------- */
function drawBG(g, t, st) {
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, rgba(C.bg1)); gr.addColorStop(1, rgba(C.bg2));
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  // lưới kỹ thuật
  g.save();
  g.strokeStyle = 'rgba(140,170,220,0.055)'; g.lineWidth = 1;
  const sp = 60, oy = (t * 6) % sp;
  g.beginPath();
  for (let x = 30; x < W; x += sp) { g.moveTo(x + 0.5, 0); g.lineTo(x + 0.5, H); }
  for (let y = -sp + oy; y < H; y += sp) { g.moveTo(0, y + 0.5); g.lineTo(W, y + 0.5); }
  g.stroke();
  g.restore();
  // quầng sáng sau động cơ
  const cam = st.cam;
  const ex = cam.x, ey = cam.y - 300 * cam.s;
  let rg = g.createRadialGradient(ex, ey, 10, ex, ey, 760 * cam.s + 200);
  rg.addColorStop(0, 'rgba(60,130,255,0.16)'); rg.addColorStop(1, 'rgba(60,130,255,0)');
  g.fillStyle = rg; g.fillRect(0, 0, W, H);
  if (st.flash > 0.01) {
    const fx = cam.x, fy = cam.y - 470 * cam.s;
    rg = g.createRadialGradient(fx, fy, 10, fx, fy, 900);
    rg.addColorStop(0, rgba(C.flO, 0.55 * st.flash)); rg.addColorStop(0.5, rgba(C.flR, 0.18 * st.flash)); rg.addColorStop(1, rgba(C.flR, 0));
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
  }
  // vignette
  rg = g.createRadialGradient(W / 2, H * 0.48, H * 0.3, W / 2, H * 0.48, H * 0.75);
  rg.addColorStop(0, 'rgba(0,0,0,0)'); rg.addColorStop(1, 'rgba(0,0,0,0.55)');
  g.fillStyle = rg; g.fillRect(0, 0, W, H);
}

/* ---------------- engine: khối máy ---------------- */
function pathBlock(g) {
  g.beginPath();
  g.moveTo(G.ccOut, 0); g.arc(0, 0, G.ccOut, 0, TAU);
  rr(g, -246, -505, 422, 450, 12);           // thân xi-lanh
  rr(g, -214, -612, 428, 114, 16);           // nắp máy
  rr(g, -46, -652, 92, 48, 8);               // bệ bugi
  g.rect(170, -391, 136, 115);               // vách cổ xả
  rr(g, 296, -410, 20, 154, 4);              // mặt bích
  g.rect(312, -389, 40, 111);                // ống xả
  g.rect(170, -223, 126, 87);                // vách cổ nạp
  rr(g, 256, -252, 78, 146, 12);             // bộ chế hòa khí
  g.moveTo(330, -224); g.lineTo(362, -246); g.lineTo(362, -113); g.lineTo(330, -135); g.closePath(); // loa hút
}
function pathFins(g) {
  g.beginPath();
  for (let i = 0; i < 10; i++) rr(g, -296, -497 + i * 25, 60, 11, 3);
  for (let i = 0; i < 4; i++) rr(g, 166, -497 + i * 25, 70, 11, 3);
  for (const y of [-648, -628]) { rr(g, -198, y, 160, 10, 3); rr(g, 38, y, 160, 10, 3); }
}
function pathCavities(g) {
  g.beginPath();
  g.moveTo(-G.bore, -100); g.lineTo(-G.bore, G.deck); g.lineTo(-G.squish, G.deck);
  g.ellipse(0, G.deck, G.squish, G.deck - G.dome, 0, Math.PI, TAU);
  g.lineTo(G.bore, G.deck); g.lineTo(G.bore, -100); g.closePath();
  g.moveTo(G.ccR, 0); g.arc(0, 0, G.ccR, 0, TAU);
  pathChannel(g);
  g.rect(-162, G.trTop, 40, G.trBot - G.trTop);
  g.rect(122, G.exTop, 230, G.exBot - G.exTop);
  g.rect(122, G.inTop, 210, G.inBot - G.inTop);
  g.moveTo(330, G.inTop); g.lineTo(362, G.inTop - 22); g.lineTo(362, G.inBot + 22); g.lineTo(330, G.inBot); g.closePath();
}
function pathChannel(g) {
  g.moveTo(-206, -352); g.lineTo(-160, -352); g.lineTo(-160, -110);
  g.quadraticCurveTo(-160, -78, -128, -62); g.lineTo(-150, -14);
  g.quadraticCurveTo(-206, -36, -206, -120); g.closePath();
}
function pathCyl(g, crown) {
  g.beginPath();
  g.moveTo(-G.bore, crown); g.lineTo(-G.bore, G.deck); g.lineTo(-G.squish, G.deck);
  g.ellipse(0, G.deck, G.squish, G.deck - G.dome, 0, Math.PI, TAU);
  g.lineTo(G.bore, G.deck); g.lineTo(G.bore, crown); g.closePath();
}
function pathLower(g, k) {
  g.beginPath();
  g.moveTo(G.ccR, 0); g.arc(0, 0, G.ccR, 0, TAU);
  g.rect(-G.bore, k.crown, 2 * G.bore, -100 - k.crown);
  pathChannel(g);
  g.rect(-162, G.trTop, 40, G.trBot - G.trTop);
  g.rect(122, G.inTop, 210, G.inBot - G.inTop);
  g.moveTo(330, G.inTop); g.lineTo(362, G.inTop - 22); g.lineTo(362, G.inBot + 22); g.lineTo(330, G.inBot); g.closePath();
}

function drawBlock(g) {
  // bóng đổ
  g.save();
  g.shadowColor = 'rgba(0,0,0,0.5)'; g.shadowBlur = 40; g.shadowOffsetY = 20;
  pathBlock(g); g.fillStyle = '#323d4f'; g.fill();
  g.restore();
  // cánh tản nhiệt
  pathFins(g);
  let gr = g.createLinearGradient(-300, 0, 240, 0);
  gr.addColorStop(0, '#3a4659'); gr.addColorStop(0.5, '#56657c'); gr.addColorStop(1, '#3a4659');
  g.strokeStyle = 'rgba(160,180,210,0.35)'; g.lineWidth = 3; g.stroke();
  g.fillStyle = gr; g.fill();
  // thân (mặt cắt)
  pathBlock(g);
  g.strokeStyle = 'rgba(170,190,220,0.45)'; g.lineWidth = 5; g.stroke();
  gr = g.createLinearGradient(0, -660, 0, 240);
  gr.addColorStop(0, '#62728b'); gr.addColorStop(0.5, '#4f5d73'); gr.addColorStop(1, '#3c475a');
  g.fillStyle = gr; g.fill();
  g.save(); g.clip(); g.fillStyle = hatchPattern(g); g.fillRect(-320, -680, 700, 940); g.restore();
  // lòng máy (khoang rỗng)
  pathCavities(g);
  g.save();
  g.strokeStyle = 'rgba(0,0,0,0.6)'; g.lineWidth = 6; g.stroke();
  g.fillStyle = rgba(C.cavity); g.fill();
  g.clip();
  const cg = g.createRadialGradient(0, -260, 40, 0, -260, 520);
  cg.addColorStop(0, 'rgba(40,60,100,0.35)'); cg.addColorStop(1, 'rgba(10,15,30,0)');
  g.fillStyle = cg; g.fillRect(-260, -600, 640, 860);
  g.restore();
  // bu-lông nắp máy
  for (const x of [-176, 176]) {
    g.fillStyle = '#8b98ad'; g.beginPath(); g.roundRect(x - 14, -626, 28, 16, 3); g.fill();
    g.fillStyle = '#2c3546'; g.fillRect(x - 5, -612, 10, 30);
  }
}

/* ---------------- engine: khí ---------------- */
function freshCol(comp) { return mix(C.fresh, C.freshLt, comp * 0.55); }
function burntCol(hot) {
  return hot > 0.42 ? mix(C.ember, C.hot, inv(0.42, 1, hot)) : mix(C.smoke, C.ember, inv(0.1, 0.42, hot));
}
const LOOP = [[-112, -300], [-96, -380], [-84, -470], [-40, -522], [40, -522], [84, -470], [96, -380], [120, -330]];
let LOOP_LEN = 0;
for (let i = 1; i < LOOP.length; i++) LOOP_LEN += Math.hypot(LOOP[i][0] - LOOP[i - 1][0], LOOP[i][1] - LOOP[i - 1][1]);

function drawGases(g, st) {
  const { k, ga, ph, t } = st;
  if (ga <= 0.001) return;
  // khí dưới các-te (luôn là hòa khí)
  const th = st.th;
  let ccP = 0.45;
  if (th < 118) ccP = lerp(0.5, 0.72, inv(0, 118, th));       // bị nén sơ bộ
  else if (th < 245) ccP = lerp(0.72, 0.42, inv(118, 245, th));
  else ccP = lerp(0.42, 0.5, inv(245, 360, th));
  pathLower(g, k);
  g.fillStyle = rgba(mix(C.cavity, C.freshDp, 0.55 * ga * ccP + 0.05)); g.fill();
  // cổ xả
  let exC, exA;
  if (th >= 95 && th < 140) { exC = mix(C.hot, C.smoke, inv(95, 140, th)); exA = 0.85; }
  else if (th >= 140 && th < 270) { exC = mix(C.smoke, C.fresh, 0.35 * inv(190, 265, th)); exA = 0.6; }
  else { exC = C.smoke; exA = lerp(0.55, 0.38, inv(270, 360, th)); }
  g.beginPath(); g.rect(122, G.exTop, 230, G.exBot - G.exTop);
  g.fillStyle = rgba(mix(C.cavity, exC, exA * ga)); g.fill();

  // buồng đốt
  g.save();
  pathCyl(g, k.crown); g.clip();
  const fc = freshCol(ph.comp);
  if (th >= 265 && th < 345) {
    g.fillStyle = rgba(mix(C.cavity, fc, (0.45 + 0.35 * ph.comp) * ga)); g.fillRect(-130, -560, 260, 270);
  } else if (ph.burning) {
    g.fillStyle = rgba(mix(C.cavity, fc, 0.8 * ga)); g.fillRect(-130, -560, 260, 270);
    drawFlame(g, st, ph.flame);
  } else {
    // khí cháy đang giãn nở / khí thải
    const bc = burntCol(ph.hot);
    const flick = 0.9 + 0.1 * noise1(t * 18);
    const gr = g.createRadialGradient(0, -520, 10, 0, -470, 260);
    gr.addColorStop(0, rgba(mix(C.cavity, mix(bc, C.flY, 0.35 * ph.hot), 0.95 * ga * flick)));
    gr.addColorStop(1, rgba(mix(C.cavity, bc, 0.78 * ga)));
    g.fillStyle = gr; g.fillRect(-130, -560, 260, 270);
    if (ph.scav > 0) {
      // hòa khí quét vòng (loop scavenging)
      g.lineCap = 'round'; g.lineJoin = 'round';
      g.setLineDash([LOOP_LEN * ph.scav * 1.15, 4000]);
      g.beginPath(); g.moveTo(LOOP[0][0], LOOP[0][1]);
      for (let i = 1; i < LOOP.length; i++) g.lineTo(LOOP[i][0], LOOP[i][1]);
      g.strokeStyle = rgba(mix(C.cavity, C.fresh, 0.62 * ga)); g.lineWidth = 196; g.stroke();
      g.setLineDash([]);
      const fin = inv(0.8, 1, ph.scav);
      if (fin > 0) { g.fillStyle = rgba(mix(C.cavity, fc, 0.45 * ga), fin); g.fillRect(-130, -560, 260, 270); }
    }
  }
  g.restore();
}

function drawFlame(g, st, f) {
  const R = 12 + f * 330, cx = 0, cy = G.plugTip + 4, t = st.t;
  const gr = g.createRadialGradient(cx, cy, 0, cx, cy, R);
  gr.addColorStop(0, rgba(C.core, 1));
  gr.addColorStop(0.3, rgba(C.flY, 0.98));
  gr.addColorStop(0.7, rgba(C.flO, 0.95));
  gr.addColorStop(0.9, rgba(C.flR, 0.9));
  gr.addColorStop(1, rgba(C.flR, 0));
  g.fillStyle = gr;
  g.beginPath();
  for (let i = 0; i <= 64; i++) {
    const a = (i / 64) * TAU;
    const rr2 = R * (1 + 0.07 * Math.sin(5 * a + t * 9) + 0.05 * Math.sin(11 * a - t * 14) + 0.04 * noise1(a * 3 + t * 6));
    const x = cx + Math.cos(a) * rr2, y = cy + Math.sin(a) * rr2;
    i ? g.lineTo(x, y) : g.moveTo(x, y);
  }
  g.closePath(); g.fill();
}

/* ---------------- engine: hạt (phân tử khí) ---------------- */
function mkPath(pts) {
  const L = [0];
  for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  return { pts, L, total: L[L.length - 1] };
}
function pathAt(P, u) {
  const d = clamp(u) * P.total;
  let i = 1;
  while (i < P.L.length - 1 && P.L[i] < d) i++;
  const seg = P.L[i] - P.L[i - 1] || 1, f = (d - P.L[i - 1]) / seg;
  const a = P.pts[i - 1], b = P.pts[i];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, -(b[1] - a[1]) / seg, (b[0] - a[0]) / seg];
}
const P_IN = mkPath([[380, -180], [330, -180], [250, -180], [170, -180], [126, -178], [96, -160], [66, -126], [30, -96], [-20, -74], [-70, -52], [-110, -20]]);
const P_TR = mkPath([[-20, -30], [-80, -36], [-128, -44], [-160, -66], [-183, -118], [-183, -220], [-183, -300], [-174, -322], [-148, -327],
  [-116, -332], [-100, -362], [-92, -432], [-62, -492], [0, -516], [62, -492], [92, -432], [102, -388], [124, -360], [170, -348], [250, -340], [345, -336]]);
const P_EX = mkPath([[-30, -452], [30, -432], [80, -398], [116, -366], [150, -350], [210, -342], [280, -336], [350, -334], [430, -330]]);
const P_SMOKE = mkPath([[352, -334], [400, -340], [450, -362], [490, -400], [515, -450], [528, -510]]);

function mkParts(n, seed, w) {
  const a = [];
  for (let i = 0; i < n; i++) a.push({ u: hash(i * 13.71 + seed), o: (hash(i * 5.31 + seed * 2) - 0.5) * w, r: 3.6 + hash(i * 2.9 + seed) * 2.6, ph: hash(i * 7.7 + seed) * TAU });
  return a;
}
const S_IN = mkParts(28, 11, 34), S_TR = mkParts(44, 23, 30), S_EX = mkParts(32, 37, 50), S_SM = mkParts(14, 51, 30);
const MOL = [];
for (let i = 0; i < 58; i++) {
  const u = hash(i * 3.17 + 1), v = hash(i * 7.31 + 2);
  let s = mod(Math.atan2(v - 0.62, u - 0.5) * 180 / Math.PI - 141, 360) / 258;
  s = clamp(s + (hash(i * 9.1) - 0.5) * 0.14);
  MOL.push({ u, v, s, ph: hash(i * 1.77 + 3) * TAU, r: 4 + hash(i * 4.4) * 2 });
}
const CMOL = [];
for (let i = 0; i < 40; i++) CMOL.push({ rho: 58 + 104 * Math.sqrt(hash(i * 2.71 + 5)), a: hash(i * 4.13 + 6) * TAU, r: 3.8 + hash(i * 6.1) * 2, ph: hash(i * 8.3) * TAU });

function dot(g, x, y, r, col, a) {
  if (a <= 0.01) return;
  g.fillStyle = rgba(col, a * 0.22); g.beginPath(); g.arc(x, y, r * 2.3, 0, TAU); g.fill();
  g.fillStyle = rgba(col, a); g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
}

function drawStream(g, P, parts, F, pxPerDeg, colFn, alphaFn) {
  for (const p of parts) {
    const u = fract(p.u + (F * pxPerDeg) / P.total);
    const [x0, y0, nx, ny] = pathAt(P, u);
    const x = x0 + nx * p.o, y = y0 + ny * p.o;
    const edge = Math.min(inv(0, 0.05, u), 1 - inv(0.9, 1, u));
    const a = alphaFn(x, y, u) * edge;
    if (a > 0.01) dot(g, x, y, p.r, colFn(x, y, u), a);
  }
}

function drawParticles(g, st) {
  const { k, ga, ph, t, th } = st;
  if (ga <= 0.01) return;
  // các-te
  const sw = st.Th * D2R * 0.22 + t * 0.25;
  for (const m of CMOL) {
    const a = m.a + sw, rho = m.rho + 5 * Math.sin(t * 2 + m.ph);
    dot(g, Math.cos(a) * rho, Math.sin(a) * rho, m.r, C.freshLt, 0.75 * ga);
  }
  // dòng nạp
  const fIn = samp(FIN, t), fTr = samp(FTR, t), fEx = samp(FEX, t);
  const aIn = samp(AIN, t), aTr = samp(ATR, t), aEx = samp(AEX, t);
  drawStream(g, P_IN, S_IN, fIn, 2.3, () => C.freshLt, (x, y, u) => (x > 124 ? 0.95 : aIn) * ga * (1 - inv(0.75, 1, u)));
  // dòng quét
  drawStream(g, P_TR, S_TR, fTr, 2.3, (x) => (x > 124 ? mix(C.freshLt, C.smokeLt, 0.3) : C.freshLt),
    (x, y) => {
      if (x > 124) return 0.55 * aTr * ga;
      if (y < -300 && x > -140) return aTr * ga;
      return 0.95 * ga;
    });
  // dòng xả
  const exCol = th >= 95 && th < 150 ? mix(C.flY, C.smokeLt, inv(100, 150, th)) : C.smokeLt;
  drawStream(g, P_EX, S_EX, fEx, 2.6, () => exCol, (x) => (x < 124 ? aEx : 0.8) * ga);
  // khói
  drawSmoke(g, st, fEx);
  // phân tử trong xi-lanh
  const R = 12 + ph.flame * 330;
  for (const m of MOL) {
    const x = -108 + 216 * m.u + 5 * Math.sin(t * 2.3 + m.ph);
    const top = chamberTop(x) + 10, bot = k.crown - 10;
    if (bot - top < 4) continue;
    const y = top + (bot - top) * m.v + 3 * Math.cos(t * 1.9 + m.ph * 1.3);
    let col, a = 0.9;
    if (th >= 265 && th < 345) col = mix(C.freshLt, C.white, ph.comp * 0.35);
    else if (ph.burning) {
      const d = Math.hypot(x, y - G.plugTip);
      col = d < R * 0.92 ? mix(C.white, C.flY, inv(0, R, d)) : C.freshLt;
    } else {
      col = m.s < ph.scav * 1.08 ? C.freshLt : mix(burntCol(ph.hot), C.flY, ph.hot * 0.5);
      if (!(m.s < ph.scav * 1.08)) a = lerp(0.9, 0.55, inv(95, 200, th));
    }
    dot(g, x, y, m.r, col, a * ga);
  }
}

function drawSmoke(g, st, fEx) {
  const amt = st.smokeBoost;
  for (const p of S_SM) {
    const u = fract(p.u + fEx * 1.1 / P_SMOKE.total);
    const [x0, y0] = pathAt(P_SMOKE, u);
    const x = x0 + p.o * u * 2.2 + Math.sin(st.t * 1.3 + p.ph) * 8 * u, y = y0 + p.o * u;
    const r = 10 + u * 46 * (0.7 + amt * 0.5);
    const a = (1 - u) * inv(0, 0.08, u) * (0.22 + 0.3 * amt) * st.ga;
    if (a < 0.01) continue;
    const col = mix(C.smokeLt, hex('#a9c2e6'), amt * 0.6);
    g.fillStyle = rgba(col, a); g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
  }
}

/* ---------------- engine: chi tiết chuyển động ---------------- */
function drawCrank(g, st) {
  const a = st.Th * D2R;
  g.save(); g.rotate(a);
  const gr = g.createRadialGradient(-40, -50, 10, 0, 0, 152);
  gr.addColorStop(0, '#6a778b'); gr.addColorStop(1, '#2c3545');
  g.fillStyle = gr; g.beginPath(); g.arc(0, 0, 150, 0, TAU); g.fill();
  // đối trọng
  g.fillStyle = 'rgba(10,14,24,0.5)';
  g.beginPath(); g.arc(0, 0, 142, 0.12 * Math.PI, 0.88 * Math.PI); g.arc(0, 0, 66, 0.88 * Math.PI, 0.12 * Math.PI, true); g.closePath(); g.fill();
  g.strokeStyle = 'rgba(255,255,255,0.14)'; g.lineWidth = 3; g.beginPath(); g.arc(0, 0, 147, 0, TAU); g.stroke();
  // lỗ cân bằng
  g.fillStyle = 'rgba(8,12,20,0.75)';
  for (const s of [-1, 1]) { g.beginPath(); g.arc(s * 72, 70, 16, 0, TAU); g.fill(); }
  // má khuỷu quanh chốt
  g.fillStyle = '#56637a'; g.beginPath(); g.arc(0, -G.r, 52, 0, TAU); g.fill();
  g.restore();
  if (st.motion > 0.05) {
    g.strokeStyle = rgba(C.freshLt, 0.12 * st.motion); g.lineWidth = 10;
    g.beginPath(); g.arc(0, 0, 120, a - Math.PI / 2 - 1.2, a - Math.PI / 2); g.stroke();
  }
  // cổ trục chính
  const sg = g.createRadialGradient(-10, -10, 2, 0, 0, 34);
  sg.addColorStop(0, '#eef2f7'); sg.addColorStop(1, '#7c889b');
  g.fillStyle = sg; g.beginPath(); g.arc(0, 0, 32, 0, TAU); g.fill();
  g.save(); g.rotate(a); g.fillStyle = '#3b4556'; g.fillRect(-5, -32, 10, 14); g.restore();
}
function drawRod(g, st) {
  const k = st.k, sx = 0, sy = k.pinY, bx = k.cpx, by = k.cpy;
  const dx = bx - sx, dy = by - sy, L = Math.hypot(dx, dy), nx = -dy / L, ny = dx / L;
  const w1 = 17, w2 = 26;
  const gr = g.createLinearGradient(sx + nx * 30, sy + ny * 30, sx - nx * 30, sy - ny * 30);
  gr.addColorStop(0, '#7f8ba0'); gr.addColorStop(0.45, '#e4e9f0'); gr.addColorStop(1, '#6d798d');
  g.fillStyle = gr;
  g.beginPath();
  g.moveTo(sx + nx * w1, sy + ny * w1); g.lineTo(bx + nx * w2, by + ny * w2);
  g.lineTo(bx - nx * w2, by - ny * w2); g.lineTo(sx - nx * w1, sy - ny * w1); g.closePath();
  g.moveTo(sx + 31, sy); g.arc(sx, sy, 31, 0, TAU);
  g.moveTo(bx + 47, by); g.arc(bx, by, 47, 0, TAU);
  g.strokeStyle = 'rgba(20,26,38,0.9)'; g.lineWidth = 4; g.stroke();
  g.fill();
  // rãnh chữ I
  g.fillStyle = 'rgba(70,82,100,0.55)';
  g.beginPath();
  const s1 = 44, s2 = L - 60;
  g.moveTo(sx + dx / L * s1 + nx * 6, sy + dy / L * s1 + ny * 6); g.lineTo(sx + dx / L * s2 + nx * 10, sy + dy / L * s2 + ny * 10);
  g.lineTo(sx + dx / L * s2 - nx * 10, sy + dy / L * s2 - ny * 10); g.lineTo(sx + dx / L * s1 - nx * 6, sy + dy / L * s1 - ny * 6);
  g.closePath(); g.fill();
  // ổ đầu to + chốt khuỷu
  g.fillStyle = '#3a4455'; g.beginPath(); g.arc(bx, by, 30, 0, TAU); g.fill();
  const cg = g.createRadialGradient(bx - 8, by - 8, 2, bx, by, 26);
  cg.addColorStop(0, '#f3f6fa'); cg.addColorStop(1, '#8792a5');
  g.fillStyle = cg; g.beginPath(); g.arc(bx, by, 24, 0, TAU); g.fill();
}
function drawPiston(g, st) {
  const k = st.k, x0 = -G.pHalf, w = G.pHalf * 2, top = k.crown, bot = k.skirt;
  const gr = g.createLinearGradient(x0, 0, x0 + w, 0);
  gr.addColorStop(0, '#8994a8'); gr.addColorStop(0.22, '#eef2f7'); gr.addColorStop(0.55, '#cbd3df'); gr.addColorStop(1, '#78849a');
  g.fillStyle = gr;
  g.beginPath(); g.roundRect(x0, top, w, bot - top, [5, 5, 3, 3]); g.fill();
  // lòng piston (mặt cắt, hở đáy)
  const ig = g.createLinearGradient(0, top + 30, 0, bot);
  ig.addColorStop(0, '#3e4859'); ig.addColorStop(1, '#232a36');
  g.fillStyle = ig;
  g.beginPath(); g.roundRect(x0 + 17, top + 31, w - 34, bot - top - 31, [16, 16, 0, 0]); g.fill();
  // bệ chốt
  g.fillStyle = '#9aa6b8'; g.beginPath(); g.roundRect(-106, k.pinY - 25, 212, 50, 10); g.fill();
  g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(-106, k.pinY + 15, 212, 10);
  // rãnh xéc-măng
  for (const yy of [top + 9, top + 20]) {
    g.fillStyle = '#2b3442'; g.fillRect(x0, yy, 10, 6); g.fillRect(x0 + w - 10, yy, 10, 6);
    g.fillStyle = '#c9d1dc'; g.fillRect(x0, yy + 2, 8, 2.5); g.fillRect(x0 + w - 8, yy + 2, 8, 2.5);
  }
  // đỉnh piston sáng
  g.fillStyle = 'rgba(255,255,255,0.65)'; g.fillRect(x0 + 4, top, w - 8, 3);
  g.strokeStyle = 'rgba(255,255,255,0.28)'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(x0, top, w, bot - top, [5, 5, 3, 3]); g.stroke();
}
function drawPin(g, st) {
  const k = st.k;
  const pg = g.createRadialGradient(-6, k.pinY - 6, 2, 0, k.pinY, 18);
  pg.addColorStop(0, '#ffffff'); pg.addColorStop(1, '#8a96a9');
  g.fillStyle = pg; g.beginPath(); g.arc(0, k.pinY, 16, 0, TAU); g.fill();
  g.strokeStyle = 'rgba(20,26,38,0.8)'; g.lineWidth = 2; g.stroke();
}
function drawPlug(g) {
  // ren
  g.fillStyle = '#9aa5b6'; g.fillRect(-17, -606, 34, 54);
  g.strokeStyle = 'rgba(40,48,62,0.7)'; g.lineWidth = 2;
  g.beginPath(); for (let y = -602; y < -556; y += 7) { g.moveTo(-17, y); g.lineTo(17, y + 4); } g.stroke();
  // lục giác
  let gr = g.createLinearGradient(-36, 0, 36, 0);
  gr.addColorStop(0, '#7d889b'); gr.addColorStop(0.35, '#e3e8ef'); gr.addColorStop(1, '#6f7a8d');
  g.fillStyle = gr; g.beginPath(); g.roundRect(-36, -688, 72, 38, 4); g.fill();
  g.strokeStyle = 'rgba(30,36,48,0.6)'; g.beginPath(); g.moveTo(-12, -688); g.lineTo(-12, -650); g.moveTo(12, -688); g.lineTo(12, -650); g.stroke();
  // sứ cách điện
  gr = g.createLinearGradient(-22, 0, 22, 0);
  gr.addColorStop(0, '#cfd6df'); gr.addColorStop(0.4, '#ffffff'); gr.addColorStop(1, '#b8c1cd');
  g.fillStyle = gr; g.beginPath(); g.roundRect(-21, -742, 42, 56, 8); g.fill();
  g.strokeStyle = 'rgba(120,130,150,0.6)'; g.lineWidth = 2;
  g.beginPath(); for (const y of [-732, -721, -710, -699]) { g.moveTo(-21, y); g.lineTo(21, y); } g.stroke();
  // đầu cực
  g.fillStyle = '#d7dde6'; g.beginPath(); g.roundRect(-10, -762, 20, 22, 4); g.fill();
  g.fillStyle = '#aab4c3'; g.fillRect(-14, -752, 28, 6);
  // điện cực
  g.fillStyle = '#c7ced9'; g.fillRect(-4, -553, 8, 17);
  g.fillStyle = '#b3bcc9'; g.fillRect(-19, -553, 6, 27); g.fillRect(-19, -527, 25, 6);
}
function drawSpark(g, st, s) {
  if (s <= 0.01) return;
  const x = 0, y = -532, f = Math.floor(st.t * FPS);
  g.save(); g.globalCompositeOperation = 'lighter';
  const R0 = 150 * s + 30;
  const gr = g.createRadialGradient(x, y, 0, x, y, R0);
  gr.addColorStop(0, `rgba(255,255,255,${s})`); gr.addColorStop(0.18, `rgba(190,235,255,${0.8 * s})`); gr.addColorStop(0.5, `rgba(90,170,255,${0.3 * s})`); gr.addColorStop(1, 'rgba(80,160,255,0)');
  g.fillStyle = gr; g.beginPath(); g.arc(x, y, R0, 0, TAU); g.fill();
  g.strokeStyle = `rgba(230,248,255,${s})`; g.lineWidth = 3.2; g.lineCap = 'round'; g.lineJoin = 'round';
  for (let b = 0; b < 5; b++) {
    const a0 = (b / 5) * TAU + hash(f * 3.1 + b) * 1.2;
    const len = 30 + 40 * hash(f * 7.7 + b * 2) * s;
    g.beginPath(); g.moveTo(x, y);
    for (let j = 1; j <= 4; j++) {
      const rr2 = (len * j) / 4, aj = a0 + (hash(f * 11.3 + b * 5 + j) - 0.5) * 0.9;
      g.lineTo(x + Math.cos(aj) * rr2, y + Math.sin(aj) * rr2);
    }
    g.stroke();
  }
  g.restore();
}
function arrow(g, x1, y1, x2, y2, w, head, col, a) {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L, nx = -uy, ny = ux;
  const hx = x2 - ux * head, hy = y2 - uy * head;
  g.fillStyle = rgba(col, a);
  g.beginPath();
  g.moveTo(x1 + nx * w / 2, y1 + ny * w / 2); g.lineTo(hx + nx * w / 2, hy + ny * w / 2); g.lineTo(hx + nx * head * 0.75, hy + ny * head * 0.75);
  g.lineTo(x2, y2); g.lineTo(hx - nx * head * 0.75, hy - ny * head * 0.75); g.lineTo(hx - nx * w / 2, hy - ny * w / 2); g.lineTo(x1 - nx * w / 2, y1 - ny * w / 2);
  g.closePath(); g.fill();
}

/* ---------------- engine: tổng hợp ---------------- */
function drawEngine(g, st) {
  const cam = st.cam;
  g.save();
  g.translate(cam.x + st.shx, cam.y + st.shy);
  g.scale(cam.s, cam.s);
  drawBlock(g);
  drawGases(g, st);
  drawCrank(g, st);
  if (st.ga > 0.01) {
    g.save(); g.beginPath(); g.arc(0, 0, G.ccR, 0, TAU); g.clip();
    g.fillStyle = rgba(C.fresh, 0.13 * st.ga); g.fillRect(-180, -180, 360, 360);
    g.restore();
  }
  drawParticles(g, st);
  drawPiston(g, st);
  drawRod(g, st);
  drawPin(g, st);
  drawPlug(g);
  drawSpark(g, st, st.ph.spark * st.ga);
  if (st.portHi > 0) drawPortHighlights(g, st);
  if (st.movHi > 0) drawMovingHighlight(g, st);
  // lực đẩy khi nổ
  if (st.ga > 0.3 && st.th < 100 && Math.abs(st.w) < 300) {
    const a = (1 - inv(35, 100, st.th)) * inv(0, 6, st.th) * st.ga;
    const bob = 6 * Math.sin(st.t * 12);
    for (const x of [-62, 0, 62]) arrow(g, x, st.k.crown - 92 + bob, x, st.k.crown - 14 + bob, 16, 30, C.yellow, a * 0.95);
  }
  g.restore();
}
function drawPortHighlights(g, st) {
  const p = st.p, a = st.portHi;
  const box = (x, y, w, h, col, open) => {
    g.save();
    g.shadowColor = rgba(col, 0.9); g.shadowBlur = 24 * open;
    g.strokeStyle = rgba(col, a * (0.35 + 0.65 * open)); g.lineWidth = 6;
    g.beginPath(); g.roundRect(x, y, w, h, 6); g.stroke();
    g.fillStyle = rgba(col, a * 0.28 * open); g.fill();
    g.restore();
  };
  box(118, G.exTop - 4, 62, G.exBot - G.exTop + 8, C.orange, p.ex);
  box(-168, G.trTop - 4, 54, G.trBot - G.trTop + 8, C.cyan, p.tr);
  box(118, G.inTop - 4, 62, G.inBot - G.inTop + 8, C.blue, p.in);
}
function drawMovingHighlight(g, st) {
  const a = st.movHi * (0.55 + 0.45 * Math.sin(st.t * 7));
  const k = st.k;
  g.save();
  g.strokeStyle = rgba(C.yellow, a); g.lineWidth = 7; g.shadowColor = rgba(C.yellow, 0.9); g.shadowBlur = 20;
  g.beginPath(); g.roundRect(-G.pHalf - 4, k.crown - 4, G.pHalf * 2 + 8, G.pLen + 8, 8); g.stroke();
  g.beginPath(); g.arc(0, 0, 156, 0, TAU); g.stroke();
  const dx = k.cpx, dy = k.cpy - k.pinY, L = Math.hypot(dx, dy);
  g.save(); g.translate(0, k.pinY); g.rotate(Math.atan2(dy, dx));
  g.beginPath(); g.roundRect(-40, -38, L + 90, 76, 38); g.stroke();
  g.restore();
  g.restore();
}

/* ---------------- overlays: nhãn, chú thích ---------------- */
function toScreen(st, x, y) { return [st.cam.x + st.cam.s * x + st.shx, st.cam.y + st.cam.s * y + st.shy]; }

function pillText(g, txt, x, y, o) {
  const size = o.size || 38, font = FU(o.weight || 800, size);
  g.font = font;
  const tw = g.measureText(txt).width, pw = tw + size * 1.0, ph = size * 1.55;
  g.save();
  g.translate(x, y); g.scale(o.s ?? 1, o.s ?? 1);
  g.shadowColor = 'rgba(0,0,0,0.5)'; g.shadowBlur = 16;
  g.fillStyle = o.bg || 'rgba(10,16,32,0.88)';
  g.beginPath(); g.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); g.fill();
  g.shadowBlur = 0;
  g.strokeStyle = rgba(o.col || C.white, 0.85); g.lineWidth = 3; g.stroke();
  g.fillStyle = rgba(o.tcol || C.white); g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText(txt, 0, 2);
  g.restore();
  return pw;
}

function drawLabel(g, st, L) {
  const t = st.t, a = win(t, L.t0, L.t1, 0.3, 0.3);
  if (a <= 0) return;
  const [ax, ay] = toScreen(st, L.at[0], L.at[1]);
  const [lx, ly] = L.pos;
  const grow = eOut(inv(L.t0, L.t0 + 0.28, t));
  g.save(); g.globalAlpha = a;
  const col = L.col || C.yellow;
  g.strokeStyle = rgba(col, 0.95); g.lineWidth = 3.5; g.lineCap = 'round';
  g.beginPath(); g.moveTo(ax, ay);
  if (L.elbow) { const ex = lerp(ax, L.elbow[0], grow), ey = lerp(ay, L.elbow[1], grow); g.lineTo(ex, ey); if (grow >= 1) g.lineTo(lx, ly); }
  else g.lineTo(lerp(ax, lx, grow), lerp(ay, ly, grow));
  g.stroke();
  const pulse = 1 + 0.25 * Math.sin(t * 6);
  g.fillStyle = rgba(col); g.beginPath(); g.arc(ax, ay, 7, 0, TAU); g.fill();
  g.strokeStyle = rgba(col, 0.45); g.lineWidth = 3; g.beginPath(); g.arc(ax, ay, 13 * pulse, 0, TAU); g.stroke();
  const s = eBack(inv(L.t0 + 0.14, L.t0 + 0.46, t));
  if (s > 0.01) {
    const pw = pillText(g, L.text, lx, ly, { size: L.size || 38, col, s });
    if (L.status) {
      const open = L.status(st) > 0.04;
      pillText(g, open ? 'MỞ' : 'ĐÓNG', lx, ly + 60, { size: 30, weight: 900, s, col: open ? C.green : C.red, bg: rgba(open ? hex('#064e3b') : hex('#4c0519'), 0.95), tcol: open ? hex('#a7f3d0') : hex('#fecdd3') });
    }
  }
  g.restore();
}

function drawHeader(g, t, h) {
  const a = win(t, h.t0, h.t1, 0.3, 0.25);
  if (a <= 0) return;
  const y = 292 - 40 * (1 - eOut(inv(h.t0, h.t0 + 0.35, t)));
  g.save(); g.globalAlpha = a;
  g.textBaseline = 'middle';
  const fT = FD(850, 42), fB = FD(900, 40);
  g.font = fT; g.letterSpacing = '2px';
  const tw = g.measureText(h.text).width;
  g.font = fB;
  const bw = h.badge ? g.measureText(h.badge).width + 40 : 0;
  const aw = h.arrow ? 46 : 0;
  const total = bw + (h.badge ? 18 : 0) + tw + aw + 56;
  let x = W / 2 - total / 2;
  g.fillStyle = 'rgba(12,20,40,0.82)'; g.strokeStyle = 'rgba(255,255,255,0.14)'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(x, y - 40, total, 80, 40); g.fill(); g.stroke();
  x += 14;
  if (h.badge) {
    g.fillStyle = rgba(h.col || C.orange);
    g.beginPath(); g.roundRect(x, y - 28, bw, 56, 28); g.fill();
    g.fillStyle = '#0b1020'; g.font = fB; g.textAlign = 'center'; g.fillText(h.badge, x + bw / 2, y + 2);
    x += bw + 18;
  } else x += 14;
  g.font = fT; g.textAlign = 'left'; g.fillStyle = '#ffffff'; g.fillText(h.text, x, y + 2);
  x += tw + 12;
  if (h.arrow) {
    const up = h.arrow === 'up', bob = 5 * Math.sin(t * 6);
    arrow(g, x + 16, y + (up ? 22 : -22) + bob, x + 16, y + (up ? -24 : 24) + bob, 10, 22, h.col || C.orange, 1);
  }
  g.letterSpacing = '0px';
  g.restore();
}

function drawCaption(g, t, c) {
  const a = win(t, c.t0, c.t1, 0.28, 0.22);
  if (a <= 0) return;
  const y0 = c.y || 462;
  const y = y0 + 26 * (1 - eOut(inv(c.t0, c.t0 + 0.35, t)));
  const L = layoutRich(g, c.text, { size: c.size || 50, maxW: c.maxW || 900, weight: c.weight || 650, hiWeight: 850 });
  g.save(); g.globalAlpha = a;
  if (c.panel !== false) {
    const pw = Math.max(...L.widths) + 64, ph = L.lines.length * L.lineH + 40;
    g.fillStyle = 'rgba(8,13,28,0.74)'; g.strokeStyle = 'rgba(255,255,255,0.10)'; g.lineWidth = 2;
    g.beginPath(); g.roundRect(W / 2 - pw / 2, y - ph / 2, pw, ph, 26); g.fill(); g.stroke();
  }
  drawRich(g, L, W / 2, y, { color: c.color });
  g.restore();
}

/* ---------------- kịch bản (schedule) ---------------- */
const HEADERS = [
  { t0: 6.0, t1: 10.3, text: 'CẤU TẠO' },
  { t0: 10.4, t1: 15.1, text: 'BÍ MẬT: 3 CỬA', col: C.cyan },
  { t0: 15.2, t1: 25.55, badge: 'KỲ 1', text: 'PÍT-TÔNG ĐI XUỐNG', arrow: 'down', col: C.orange },
  { t0: 25.6, t1: 34.95, badge: 'KỲ 2', text: 'PÍT-TÔNG ĐI LÊN', arrow: 'up', col: C.blue },
  { t0: 35.0, t1: 41.4, text: 'TÓM LẠI', col: C.yellow },
  { t0: 41.5, t1: 50.4, text: 'ƯU & NHƯỢC ĐIỂM' },
  { t0: 50.5, t1: DUR + 0.1, text: 'THƯỜNG GẶP Ở' },
];
HEADERS.forEach((h) => cue(h.t0, 'whoosh'));

const CAPS = [
  { t0: 6.2, t1: 8.55, text: 'Cấu tạo đơn giản\nđến {bất ngờ|y}' },
  { t0: 8.65, t1: 10.3, text: 'Chỉ {3 chi tiết|y} chuyển động chính:\npít-tông, thanh truyền, trục khuỷu' },
  { t0: 10.55, t1: 12.5, text: 'Không {xu-páp|y}, không {trục cam|y}:\nthành xi-lanh có {3 cửa|y}' },
  { t0: 12.6, t1: 15.1, text: 'Pít-tông chạy lên xuống\ntự {ĐÓNG|r} / {MỞ|gr} các cửa' },
  { t0: 15.35, t1: 17.4, text: 'Hòa khí đã được nén,\n{BUGI|y} bật tia lửa điện' },
  { t0: 17.5, t1: 20.5, text: 'Hòa khí {CHÁY NỔ|o}, đẩy pít-tông\nđi xuống → {SINH CÔNG|o}' },
  { t0: 20.6, t1: 23.3, text: 'Pít-tông mở {CỬA XẢ|g}:\n{khí thải|g} thoát ra ngoài' },
  { t0: 23.4, t1: 25.5, text: 'Mở {CỬA QUÉT|f}: hòa khí từ các-te\ntràn lên, đẩy khí thải ra' },
  { t0: 25.7, t1: 29.1, text: 'Pít-tông đi lên, đóng các cửa\nvà {NÉN|f} hòa khí lại' },
  { t0: 29.2, t1: 32.3, text: 'Phía dưới: các-te {HÚT|f} hòa khí mới\nvào qua {cửa nạp|f}' },
  { t0: 32.4, t1: 34.9, text: '{BUGI|y} lại đánh lửa →\nchu trình {lặp lại|y}!' },
];
CAPS.forEach((c) => cue(c.t0, 'tick'));

// toạ độ màn hình dùng camera chuẩn (525, 1262, 0.9)
const LABELS = [
  { t0: 6.25, t1: 10.2, text: 'Bugi', at: [0, -735], pos: [270, 640] },
  { t0: 6.65, t1: 10.2, text: 'Xi-lanh', at: [-270, -430], pos: [125, 830] },
  { t0: 7.05, t1: 10.2, text: 'Pít-tông', at: [-60, -330], pos: [125, 1000] },
  { t0: 7.45, t1: 10.2, text: 'Thanh truyền', at: [-46, -150], pos: [165, 1165] },
  { t0: 7.85, t1: 10.2, text: 'Trục khuỷu', at: [0, 0], pos: [150, 1325] },
  { t0: 8.25, t1: 10.2, text: 'Các-te', at: [160, 160], pos: [880, 1500] },
];
const PORT_LABELS = [
  { t0: 10.8, t1: 15.05, text: 'Cửa xả', at: [330, -389], pos: [862, 812], col: C.orange, status: (st) => st.p.ex },
  { t0: 11.1, t1: 15.05, text: 'Cửa quét', at: [-183, -320], pos: [150, 950], col: C.cyan, status: (st) => st.p.tr },
  { t0: 11.4, t1: 15.05, text: 'Cửa nạp', at: [330, -108], pos: [862, 1320], col: C.blue, status: (st) => st.p.in },
];
LABELS.concat(PORT_LABELS).forEach((l) => cue(l.t0 + 0.14, 'pop'));
// nhãn phụ trong lúc giải thích
const NOTES = [
  { t0: 18.7, t1: 22.6, text: 'các-te bị ép', at: [120, 100], pos: [870, 1490], col: C.cyan },
  { t0: 26.4, t1: 29.0, text: 'NÉN', at: [0, -470], pos: [870, 760], col: C.cyan },
  { t0: 30.0, t1: 32.3, text: 'HÚT VÀO', at: [235, -180], pos: [872, 1330], col: C.cyan },
];
NOTES.forEach((l) => cue(l.t0 + 0.14, 'pop'));

/* ---------------- HOOK (0–3 s) ---------------- */
function crossIcon(g, x, y, r, a) {
  g.save(); g.globalAlpha *= a;
  g.fillStyle = rgba(C.red); g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
  g.strokeStyle = '#fff'; g.lineWidth = r * 0.24; g.lineCap = 'round';
  const d = r * 0.42;
  g.beginPath(); g.moveTo(x - d, y - d); g.lineTo(x + d, y + d); g.moveTo(x + d, y - d); g.lineTo(x - d, y + d); g.stroke();
  g.restore();
}
function slamText(g, t, t0, txt, x, y, size, o = {}) {
  const u = inv(t0, t0 + 0.16, t);
  if (u <= 0) return;
  const s = lerp(o.from || 1.9, 1, eOut(u)) * (o.scale || 1);
  const a = clamp(u * 3) * (o.alpha ?? 1);
  g.save(); g.translate(x, y); g.scale(s, s); g.globalAlpha = a;
  g.font = FD(900, size); g.textAlign = 'center'; g.textBaseline = 'middle';
  g.lineJoin = 'round'; g.lineWidth = size * 0.16; g.strokeStyle = 'rgba(5,8,18,0.95)';
  if (o.icon) {
    const tw = g.measureText(txt).width, r = size * 0.42, gap = size * 0.25;
    const total = tw + 2 * r + gap, ix = -total / 2 + r;
    crossIcon(g, ix, 0, r, 1);
    g.strokeText(txt, ix + r + gap + tw / 2, 4);
    g.fillStyle = '#ffffff'; g.fillText(txt, ix + r + gap + tw / 2, 4);
  } else {
    g.strokeText(txt, 0, 4);
    if (o.grad) {
      const gr = g.createLinearGradient(0, -size / 2, 0, size / 2);
      gr.addColorStop(0, '#fff3a8'); gr.addColorStop(0.45, '#ffd23f'); gr.addColorStop(1, '#ff7a1a');
      g.fillStyle = gr; g.shadowColor = 'rgba(255,120,20,0.8)'; g.shadowBlur = 36;
    } else g.fillStyle = '#ffffff';
    g.fillText(txt, 0, 4);
  }
  g.restore();
}
cue(-0.06, 'slam'); cue(0.9, 'slam'); cue(1.66, 'bigslam');
cue(2.78, 'whoosh');
function drawHook(g, t) {
  if (t > 3.15) return;
  const out = 1 - eIn(inv(2.82, 3.08, t));
  if (out <= 0) return;
  g.save(); g.globalAlpha = out;
  // tag
  const ta = inv(-0.2, 0.05, t);
  pillText(g, 'ĐỘNG CƠ 2 KỲ', W / 2, 262, { size: 34, weight: 900, col: C.orange, tcol: hex('#ffd6a8'), s: ta });
  // dòng 1, 2 → bay lên & mờ khi chữ lớn xuất hiện
  const shift = eIO(inv(1.58, 1.74, t));
  const la = 1 - shift;
  if (la > 0.01) {
    slamText(g, t, -0.06, 'KHÔNG XU-PÁP', W / 2, 395 - 80 * shift, 92, { icon: true, alpha: la });
    slamText(g, t, 0.9, 'KHÔNG TRỤC CAM', W / 2, 505 - 80 * shift, 86, { icon: true, alpha: la });
  }
  slamText(g, t, 1.66, 'NỔ MỖI', W / 2, 392, 132, { grad: true, from: 2.4 });
  slamText(g, t, 1.72, 'VÒNG QUAY!', W / 2, 525, 124, { grad: true, from: 2.4 });
  g.restore();
}

/* ---------------- TITLE (3–6 s) ---------------- */
cue(3.0, 'titlehit');
function drawTitle(g, t) {
  const a = win(t, 3.0, 6.05, 0.2, 0.3);
  if (a <= 0) return;
  g.save(); g.globalAlpha = a;
  const u = eBack(inv(3.0, 3.35, t)), s = lerp(0.6, 1, u);
  g.translate(W / 2, 395); g.scale(s, s);
  g.font = FD(900, 126); g.textAlign = 'center'; g.textBaseline = 'middle';
  g.lineJoin = 'round'; g.lineWidth = 18; g.strokeStyle = 'rgba(5,8,18,0.9)'; g.strokeText('ĐỘNG CƠ 2 KỲ', 0, 0);
  const gr = g.createLinearGradient(0, -60, 0, 60);
  gr.addColorStop(0, '#fff3a8'); gr.addColorStop(0.5, '#ffc23f'); gr.addColorStop(1, '#ff7a1a');
  g.fillStyle = gr; g.shadowColor = 'rgba(255,140,30,0.6)'; g.shadowBlur = 30;
  g.fillText('ĐỘNG CƠ 2 KỲ', 0, 0);
  g.restore();
  const b = win(t, 3.3, 6.05, 0.3, 0.3);
  g.save(); g.globalAlpha = b;
  g.font = FU(650, 56); g.textAlign = 'center'; g.textBaseline = 'middle';
  g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 12; g.fillStyle = '#e8eef7';
  g.fillText('hoạt động thế nào?', W / 2, 500 + 20 * (1 - eOut(inv(3.3, 3.7, t))));
  g.restore();
}

/* ---------------- RECAP (35–41.5 s) ---------------- */
cue(35.15, 'pop'); cue(35.75, 'pop'); cue(38.5, 'pop'); cue(39.1, 'pop');
function bangCount(t0, t) { let n = 0; for (const b of BANGS) if (b.t > t0 && b.t <= t) n++; return n; }
function lastBang(t) { let lb = -99; for (const b of BANGS) if (b.t <= t) lb = b.t; return lb; }
function drawDial(g, t, st, x, y, label, every, col, a) {
  if (a <= 0) return;
  g.save(); g.globalAlpha = a;
  const R = 70;
  g.fillStyle = 'rgba(10,16,32,0.85)'; g.beginPath(); g.arc(x, y, R + 16, 0, TAU); g.fill();
  g.strokeStyle = 'rgba(255,255,255,0.15)'; g.lineWidth = 2; g.stroke();
  // vòng tiến độ
  const Th = st.Th, rev = Th / 360;
  const cyc = every === 1 ? fract(rev) : fract(rev / 2);
  g.strokeStyle = rgba(col, 0.25); g.lineWidth = 10; g.beginPath(); g.arc(x, y, R, 0, TAU); g.stroke();
  g.strokeStyle = rgba(col, 0.95); g.beginPath(); g.arc(x, y, R, -Math.PI / 2, -Math.PI / 2 + cyc * TAU); g.stroke();
  // kim
  const ang = Th * D2R - Math.PI / 2;
  g.strokeStyle = '#fff'; g.lineWidth = 5; g.lineCap = 'round';
  g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(ang) * (R - 18), y + Math.sin(ang) * (R - 18)); g.stroke();
  g.fillStyle = '#fff'; g.beginPath(); g.arc(x, y, 7, 0, TAU); g.fill();
  // nổ
  let nb = 0, lt = -99;
  for (const b of BANGS) if (b.t > 35.0 && b.t <= t) { nb++; if (every === 1 || nb % 2 === 0) lt = b.t; }
  const fl = Math.exp(-(t - lt) / 0.18);
  if (fl > 0.06) {
    g.save(); g.globalCompositeOperation = 'lighter';
    const gr = g.createRadialGradient(x, y - R, 0, x, y - R, 60);
    gr.addColorStop(0, rgba(C.flY, 0.9 * fl)); gr.addColorStop(1, rgba(C.flO, 0));
    g.fillStyle = gr; g.beginPath(); g.arc(x, y - R, 60, 0, TAU); g.fill();
    g.restore();
    g.font = FD(900, 30); g.textAlign = 'center'; g.fillStyle = rgba(C.yellow, fl); g.fillText('NỔ!', x, y - R - 46);
  }
  g.font = FD(900, 34); g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = rgba(col);
  g.fillText(label, x, y + R + 46);
  const cnt = every === 1 ? nb : Math.floor(nb / 2);
  g.font = FU(700, 28); g.fillStyle = '#dbe4f0';
  g.fillText(`số lần nổ: ${cnt}`, x, y + R + 84);
  g.restore();
}
function drawRecap(g, t, st) {
  const A = win(t, 35.1, 38.35, 0.3, 0.25);
  if (A > 0) {
    g.save(); g.globalAlpha = A;
    const s1 = eBack(inv(35.1, 35.4, t));
    g.translate(W / 2, 400); g.scale(s1, s1);
    g.font = FD(900, 70); g.textAlign = 'center'; g.textBaseline = 'middle';
    g.lineWidth = 12; g.lineJoin = 'round'; g.strokeStyle = 'rgba(5,8,18,0.9)';
    g.strokeText('2 KỲ = 1 VÒNG QUAY', 0, 0); g.fillStyle = '#fff'; g.fillText('2 KỲ = 1 VÒNG QUAY', 0, 0);
    g.restore();
    const s2 = eBack(inv(35.7, 36.0, t));
    if (s2 > 0) {
      g.save(); g.globalAlpha = A; g.translate(W / 2, 505); g.scale(s2, s2);
      g.font = FD(900, 84); g.textAlign = 'center'; g.textBaseline = 'middle';
      g.lineWidth = 14; g.lineJoin = 'round'; g.strokeStyle = 'rgba(5,8,18,0.9)'; g.strokeText('= 1 LẦN NỔ!', 0, 0);
      const gr = g.createLinearGradient(0, -40, 0, 40); gr.addColorStop(0, '#fff3a8'); gr.addColorStop(1, '#ff7a1a');
      g.fillStyle = gr; g.shadowColor = 'rgba(255,120,20,0.7)'; g.shadowBlur = 26; g.fillText('= 1 LẦN NỔ!', 0, 0);
      g.restore();
    }
  }
  drawCaption(g, t, { t0: 38.45, t1: 41.4, text: 'Động cơ 4 kỳ: {2 vòng|g} mới nổ 1 lần\n→ 2 kỳ nổ {NHIỀU GẤP ĐÔI!|o}', size: 52 });
  const da = win(t, 35.3, 41.3, 0.3, 0.3);
  drawDial(g, t, st, 165, 1395, '2 KỲ', 1, C.orange, da);
  drawDial(g, t, st, 890, 1395, '4 KỲ', 2, C.muted, win(t, 38.5, 41.3, 0.3, 0.3));
}

/* ---------------- ƯU / NHƯỢC (41.5–50.5 s) ---------------- */
const PROS = { t0: 41.9, title: 'ƯU ĐIỂM', col: C.green, y: 975, items: [[42.6, 'Nhẹ, gọn, ít chi tiết'], [43.5, 'Bốc: vòng quay nào cũng sinh công']] };
const CONS = { t0: 45.0, title: 'NHƯỢC ĐIỂM', col: C.red, y: 1262, items: [[45.7, 'Hao xăng: hòa khí lọt ra ống xả'], [46.6, 'Nhiều khói: phải pha nhớt vào xăng']] };
cue(PROS.t0, 'whoosh'); PROS.items.forEach((i) => cue(i[0], 'good'));
cue(CONS.t0, 'whoosh'); CONS.items.forEach((i) => cue(i[0], 'bad'));
function checkIcon(g, x, y, r, col, good) {
  g.fillStyle = rgba(col); g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
  g.strokeStyle = '#0b1020'; g.lineWidth = r * 0.26; g.lineCap = 'round'; g.lineJoin = 'round';
  g.beginPath();
  if (good) { g.moveTo(x - r * 0.45, y + r * 0.02); g.lineTo(x - r * 0.1, y + r * 0.38); g.lineTo(x + r * 0.5, y - r * 0.35); }
  else { const d = r * 0.38; g.moveTo(x - d, y - d); g.lineTo(x + d, y + d); g.moveTo(x + d, y - d); g.lineTo(x - d, y + d); }
  g.stroke();
}
function drawCard(g, t, cd, good) {
  const a = win(t, cd.t0, 50.35, 0.3, 0.3);
  if (a <= 0) return;
  const x = 60, w = 900, h = 262, y = cd.y + 40 * (1 - eOut(inv(cd.t0, cd.t0 + 0.4, t)));
  g.save(); g.globalAlpha = a;
  g.fillStyle = 'rgba(10,17,34,0.88)'; g.strokeStyle = rgba(cd.col, 0.55); g.lineWidth = 3;
  g.beginPath(); g.roundRect(x, y, w, h, 28); g.fill(); g.stroke();
  g.fillStyle = rgba(cd.col); g.beginPath(); g.roundRect(x, y + 24, 10, h - 48, 5); g.fill();
  checkIcon(g, x + 66, y + 54, 26, cd.col, good);
  g.font = FD(900, 46); g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillStyle = rgba(cd.col);
  g.fillText(cd.title, x + 108, y + 56);
  cd.items.forEach(([ti, txt], i) => {
    const b = inv(ti, ti + 0.3, t);
    if (b <= 0) return;
    const yy = y + 132 + i * 78, xx = x + 52 + 30 * (1 - eOut(b));
    g.globalAlpha = a * clamp(b * 1.5);
    g.fillStyle = rgba(cd.col); g.beginPath(); g.arc(xx + 14, yy, 9, 0, TAU); g.fill();
    g.font = FU(650, 42); g.fillStyle = '#eef3fa'; g.fillText(txt, xx + 42, yy + 2);
  });
  g.restore();
}

/* ---------------- OUTRO (50.5–55.5 s) ---------------- */
const CHIPS = [[50.75, 'Xe máy 2 thì đời cũ', 0, 395], [51.0, 'Máy cưa xích', 1, 395], [51.25, 'Máy cắt cỏ', 0, 492], [51.5, 'Xuồng máy', 1, 492]];
CHIPS.forEach((c) => cue(c[0], 'pop'));
cue(OUT_Q, 'pop'); cue(OUT_CTA, 'final');
function drawOutro(g, t) {
  if (t < 50.6) return;
  const cw = CHIPS.map((c) => textW(g, c[1], FU(750, 40)) + 40);
  for (let i = 0; i < CHIPS.length; i++) {
    const [t0, txt, side, y] = CHIPS[i];
    const row = i - side, wA = cw[row], wB = cw[row + 1], gap = 26, x0 = W / 2 - (wA + wB + gap) / 2;
    const x = side === 0 ? x0 + wA / 2 : x0 + wA + gap + wB / 2;
    const s = eBack(inv(t0, t0 + 0.32, t));
    if (s <= 0) continue;
    pillText(g, txt, x, y, { size: 40, weight: 750, col: C.cyan, s, bg: 'rgba(8,30,48,0.9)' });
  }
  const q = win(t, OUT_Q, DUR + 1, 0.35, 0.2);
  if (q > 0) {
    g.save(); g.globalAlpha = q;
    g.font = FU(700, 48); g.textAlign = 'center'; g.textBaseline = 'middle';
    g.shadowColor = 'rgba(0,0,0,0.6)'; g.shadowBlur = 12; g.fillStyle = '#ffffff';
    g.fillText('Bạn từng chạy xe 2 thì chưa?', W / 2, 1365 + 20 * (1 - eOut(inv(OUT_Q, OUT_Q + 0.4, t))));
    g.restore();
  }
  const s = eBack(inv(OUT_CTA, OUT_CTA + 0.35, t));
  if (s > 0) {
    g.save();
    const pulse = 1 + 0.03 * Math.sin((t - OUT_CTA) * 6);
    g.translate(W / 2, 1462); g.scale(s * pulse, s * pulse);
    g.font = FD(900, 50); g.textAlign = 'center'; g.textBaseline = 'middle';
    const txt = 'LƯU LẠI & CHIA SẺ NHÉ!', tw = g.measureText(txt).width;
    const gr = g.createLinearGradient(-tw / 2, 0, tw / 2, 0); gr.addColorStop(0, '#ffb020'); gr.addColorStop(1, '#ff6a1a');
    g.shadowColor = 'rgba(255,120,20,0.6)'; g.shadowBlur = 30;
    g.fillStyle = gr; g.beginPath(); g.roundRect(-tw / 2 - 44, -50, tw + 88, 100, 50); g.fill();
    g.shadowBlur = 0; g.fillStyle = '#1a0d02'; g.fillText(txt, 0, 3);
    g.restore();
  }
}

/* ---------------- legend ---------------- */
function drawLegend(g, t) {
  const a = win(t, 15.5, 34.9, 0.4, 0.3);
  if (a <= 0) return;
  g.save(); g.globalAlpha = a;
  const items = [[C.freshLt, 'Hòa khí'], [C.flO, 'Cháy nổ'], [C.smokeLt, 'Khí thải']];
  g.fillStyle = 'rgba(8,13,28,0.72)'; g.strokeStyle = 'rgba(255,255,255,0.1)'; g.lineWidth = 2;
  g.beginPath(); g.roundRect(44, 1300, 222, 178, 22); g.fill(); g.stroke();
  items.forEach(([c, s], i) => {
    const y = 1342 + i * 48;
    dot(g, 80, y, 11, c, 1);
    g.font = FU(650, 32); g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillStyle = '#e6edf6';
    g.fillText(s, 106, y + 1);
  });
  g.restore();
}

/* ---------------- frame state ---------------- */
function frameState(t) {
  const Th = thetaAt(t), th = mod(Th, 360), k = kin(th), p = ports(k), w = omegaAt(t);
  const cam = camAt(t);
  // rung & loé sáng theo tiếng nổ
  let shake = 0, flash = 0;
  for (const b of BANGS) {
    if (b.t > t) break;
    const dt = t - b.t;
    if (dt > 0.6) continue;
    const big = b.t < 2.0 ? 1 : (b.t > 15 && b.t < 35 ? 1.25 : b.t < 4.8 ? 0.45 : 0.12);
    shake += big * 20 * Math.exp(-dt / 0.09);
    flash += big * Math.exp(-dt / 0.16);
  }
  const ga = gasOn(t);
  const ph = gasPhase(th);
  // loé khi đang cháy
  if (ph.burning) flash = Math.max(flash, ga * 0.6 * ph.flame * (Math.abs(w) < 200 ? 1 : 0.5));
  else if (th < 60 && ga > 0) flash = Math.max(flash, ga * 0.6 * (1 - th / 60) * (Math.abs(w) < 200 ? 1 : 0.4));
  const shx = shake * noise1(t * 45), shy = shake * noise1(t * 45 + 17);
  const portHi = win(t, 10.7, 15.1, 0.4, 0.35);
  const movHi = win(t, 8.7, 10.25, 0.3, 0.3);
  const smokeBoost = win(t, 46.6, 50.4, 0.6, 0.5);
  return { t, Th, th, k, p, w, cam, ga, ph, shx, shy, flash: Math.min(flash, 1.3), portHi, movHi, smokeBoost, motion: clamp((Math.abs(w) - 500) / 1200) };
}

/* ---------------- scene draw ---------------- */
function drawScene(g, t) {
  const st = frameState(t);
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
  drawBG(g, t, st);
  drawEngine(g, st);
  // nhãn
  for (const L of LABELS) drawLabel(g, st, L);
  for (const L of PORT_LABELS) drawLabel(g, st, L);
  for (const L of NOTES) drawLabel(g, st, L);
  drawLegend(g, t);
  // chữ
  drawHook(g, t);
  drawTitle(g, t);
  for (const h of HEADERS) drawHeader(g, t, h);
  for (const c of CAPS) drawCaption(g, t, c);
  drawRecap(g, t, st);
  drawCard(g, t, PROS, true);
  drawCard(g, t, CONS, false);
  drawOutro(g, t);
  // loé trắng khi chữ lớn đập vào
  const wf = Math.max(Math.exp(-Math.max(0, t - 1.66) / 0.07) * (t >= 1.66 ? 0.55 : 0), t >= 3.0 ? Math.exp(-(t - 3.0) / 0.08) * 0.35 : 0);
  if (wf > 0.01) { g.fillStyle = `rgba(255,245,225,${wf})`; g.fillRect(0, 0, W, H); }
  // fade cuối
  const fo = inv(FADE0, FADE1, t);
  if (fo > 0) { g.fillStyle = `rgba(0,0,0,${fo})`; g.fillRect(0, 0, W, H); }
}

// tv: thời gian video; nhoè chuyển động tính theo màn trập 180° của video (qua time-warp)
function renderFrame(tv) {
  const t = animT(tv);
  const w = Math.abs(omegaAt(t)) * slopeAt(tv);
  const shutter = 0.5 / FPS;
  const n = w > 420 ? Math.min(8, Math.max(2, Math.ceil((w * shutter) / 5))) : 1;
  if (n === 1) { drawScene(octx, t); ctx.globalCompositeOperation = 'copy'; ctx.globalAlpha = 1; ctx.drawImage(off, 0, 0); ctx.globalCompositeOperation = 'source-over'; return n; }
  ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < n; i++) {
    const ts = animT(tv - shutter / 2 + (shutter * (i + 0.5)) / n);
    drawScene(octx, ts);
    ctx.globalAlpha = 1 / n;
    ctx.drawImage(off, 0, 0);
  }
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  return n;
}

// mọi mốc thời gian xuất ra đều là thời gian video (đã qua time-warp)
function exportTimeline() {
  const step = 0.01, NV = Math.ceil(DUR_V / step);
  const omega = [], theta = [], flows = [];
  for (let k = 0; k <= NV; k++) {
    const v = k * step, a = animT(v);
    omega.push(+(omegaAt(a) * slopeAt(v)).toFixed(2));
    theta.push(+thetaAt(a).toFixed(3));
    flows.push([+samp(AIN, a).toFixed(3), +samp(ATR, a).toFixed(3), +samp(AEX, a).toFixed(3), +gasOn(a).toFixed(3)]);
  }
  const near = (x) => BANGS.reduce((m, b) => (Math.abs(b.t - x) < Math.abs(m.t - x) ? b : m)).t;
  const V = (a) => +videoT(a).toFixed(4);
  return {
    fps: FPS, duration: +DUR_V.toFixed(4),
    bangs: BANGS.map((b) => ({ t: V(b.t), w: +(b.w * slopeAt(videoT(b.t))).toFixed(1) })),
    cues: CUES.map((c) => Object.assign({}, c, { t: V(c.t) })).sort((a, b) => a.t - b.t),
    omega, omegaDt: step, theta, flows,
    // các mốc cảnh cho phần nhạc (thay cho số cố định)
    marks: {
      bang1: V(near(17.7)), bang2: V(near(34.0)), break1: V(15.2), rise1: V(15.65), break2: V(32.4), rise2: V(32.45),
      explain0: V(15.0), explain1: V(35.0), recap: V(35.0), puttSoft: V(41.4), ohatEnd: V(41.5), outro: V(50.5),
      final: TIMING.finalA != null ? V(TIMING.finalA) : null, end: V(DUR),
    },
    warp: WARP,
  };
}

window.renderFrame = renderFrame;
window.exportTimeline = exportTimeline;
window.DUR = DUR_V; window.FPS = FPS;
window.READY = document.fonts.load(FD(900, 40)).then(() => Promise.all([
  document.fonts.load(FD(850, 40)), document.fonts.load(FU(650, 40)), document.fonts.load(FU(800, 40)),
  document.fonts.load(FU(700, 40)), document.fonts.load(FU(750, 40)), document.fonts.load(FU(850, 40)),
])).then(() => true);
// xem nhanh: index.html#t=12.5
if (location.hash.startsWith('#t=')) window.READY.then(() => renderFrame(parseFloat(location.hash.slice(3))));
