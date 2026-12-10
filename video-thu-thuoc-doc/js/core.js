/* Lõi vẽ: bảng màu, hàm tiện ích, lọ nước, que thử, giọt nước, chữ nhiều màu. */
(() => {
const V = (window.V = window.V || {});
const W = 1920, H = 1080;
V.W = W; V.H = H; V.scale = 1;
V.FONT = '"Be Vietnam Pro", Inter, -apple-system, "Segoe UI", system-ui, sans-serif';

const C = (V.C = {
  bg0: '#0a1820', bg1: '#0f2a35',
  ink: '#eef4f6', mute: '#93abb7', faint: '#36515d', line: 'rgba(238,244,246,.14)',
  glass: 'rgba(214,236,246,.8)', glassFill: 'rgba(190,225,240,.08)',
  water: '#3a9fe6', waterTop: '#8fd2fa', waterDeep: '#1f62a3',
  cap: '#5d7a88', capTop: '#8aa5b1',
  label: '#f5f1e8', labelInk: '#13232b',
  paper: '#ece6d8', paperEdge: '#b9b09c', handle: '#8fa3ad', pad: '#ddd4c0', padWet: '#c4b38b',
  green: '#38d47c', greenDeep: '#1d8f4e', red: '#ef4343', redDeep: '#a92222',
  yellow: '#ffd23f', panel: 'rgba(255,255,255,.045)', panelEdge: 'rgba(255,255,255,.1)'
});

// ---------- toán ----------
const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
const seg = (t, a, b) => clamp((t - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;
const E = {
  out: u => 1 - (1 - u) ** 3,
  in: u => u * u * u,
  io: u => (u < 0.5 ? 4 * u * u * u : 1 - ((-2 * u + 2) ** 3) / 2),
  back: u => { const c = 1.70158; return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2; }
};
const VAL = [128, 64, 32, 16, 8, 4, 2, 1];
const bit = (n, k) => (n >> (7 - k)) & 1; // k = 0 là que 128
const code = n => VAL.map((_, k) => bit(n, k)).join('');
const hash = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const rgbCache = {};
const rgb = h => rgbCache[h] || (rgbCache[h] = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)));
const mix = (a, b, u) => { const p = rgb(a), q = rgb(b); return `rgb(${p.map((v, i) => Math.round(v + (q[i] - v) * u)).join(',')})`; };
Object.assign(V, { clamp, seg, lerp, E, VAL, bit, code, hash, mix });

// ---------- hình cơ bản ----------
function rr(ctx, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
function panel(ctx, x, y, w, h, r = 18, fill = C.panel, edge = C.panelEdge) {
  rr(ctx, x, y, w, h, r); ctx.fillStyle = fill; ctx.fill();
  ctx.lineWidth = 1.5; ctx.strokeStyle = edge; ctx.stroke();
}
const font = (size, w = 600) => `${w} ${size}px ${V.FONT}`;
function txt(ctx, s, x, y, size, o = {}) {
  ctx.font = font(size, o.w || 600);
  ctx.fillStyle = o.c || C.ink;
  ctx.textAlign = o.a || 'left';
  ctx.textBaseline = o.b || 'alphabetic';
  const a = o.alpha ?? 1;
  if (a <= 0) return;
  const g = ctx.globalAlpha; ctx.globalAlpha = g * a;
  ctx.fillText(s, x, y);
  ctx.globalAlpha = g;
}
function ring(ctx, x, y, r, color, lw = 3, a = 1) {
  if (a <= 0) return;
  const g = ctx.globalAlpha; ctx.globalAlpha = g * a;
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.lineWidth = lw; ctx.strokeStyle = color; ctx.stroke();
  ctx.globalAlpha = g;
}
Object.assign(V, { rr, panel, font, txt, ring });

// ---------- chữ nhiều màu: {g:xanh} {r:đỏ} {y:vàng} {b:đậm} ----------
const STY = { g: C.green, r: C.red, y: C.yellow, b: C.ink };
function parseRich(str) {
  const out = [], re = /\{([gryb]):([^}]*)\}/g; let last = 0, m;
  while ((m = re.exec(str))) {
    if (m.index > last) out.push({ s: '', t: str.slice(last, m.index) });
    out.push({ s: m[1], t: m[2] }); last = re.lastIndex;
  }
  if (last < str.length) out.push({ s: '', t: str.slice(last) });
  return out;
}
function richLayout(ctx, str, size, maxW, w0 = 600) {
  const groups = []; let g = null;
  for (const r of parseRich(str)) {
    for (const p of r.t.split(/( +)/)) {
      if (!p) continue;
      if (/^ +$/.test(p)) { g = null; continue; }
      if (!g) { g = { parts: [], w: 0 }; groups.push(g); }
      ctx.font = font(size, r.s ? 800 : w0);
      const w = ctx.measureText(p).width;
      g.parts.push({ s: r.s, t: p, w }); g.w += w;
    }
  }
  ctx.font = font(size, w0);
  const sp = ctx.measureText(' ').width;
  const lines = []; let cur = [], w = 0;
  for (const gr of groups) {
    const add = cur.length ? sp + gr.w : gr.w;
    if (cur.length && w + add > maxW) { lines.push({ gs: cur, w }); cur = [gr]; w = gr.w; }
    else { cur.push(gr); w += add; }
  }
  if (cur.length) lines.push({ gs: cur, w });
  lines.sp = sp;
  return lines;
}
function richDraw(ctx, lines, x, y, size, lh, o = {}) {
  const w0 = o.w || 600, align = o.a || 'center';
  ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
  lines.forEach((ln, i) => {
    let cx = align === 'center' ? x - ln.w / 2 : align === 'right' ? x - ln.w : x;
    ln.gs.forEach((gr, j) => {
      if (j) cx += lines.sp;
      for (const p of gr.parts) {
        ctx.font = font(size, p.s ? 800 : w0);
        ctx.fillStyle = p.s ? STY[p.s] : o.c || C.ink;
        ctx.fillText(p.t, cx, y + i * lh);
        cx += p.w;
      }
    });
  });
}
function rich(ctx, str, x, y, size, o = {}) {
  const lines = richLayout(ctx, str, size, o.maxW || 1e9, o.w || 600);
  const a = o.alpha ?? 1; if (a <= 0) return lines;
  const g = ctx.globalAlpha; ctx.globalAlpha = g * a;
  richDraw(ctx, lines, x, y, size, o.lh || size * 1.3, o);
  ctx.globalAlpha = g;
  return lines;
}
const plain = s => parseRich(s).map(r => r.t).join('');
V.nb = s => s.replace(/ /g, '\u00a0');
Object.assign(V, { parseRich, richLayout, richDraw, rich, plain });

// ---------- lọ nước (x, y = đáy giữa; h = chiều cao) ----------
function bottle(ctx, x, y, h, o = {}) {
  const a = o.alpha ?? 1; if (a <= 0.003 || h < 1) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  const X = u => x + u * h, Y = v => y - v * h, bw = 0.34;
  // bóng đổ
  ctx.fillStyle = 'rgba(0,0,0,.3)';
  ctx.beginPath(); ctx.ellipse(x, y + h * 0.012, h * 0.38, h * 0.05, 0, 0, Math.PI * 2); ctx.fill();
  // thân
  const body = () => {
    ctx.beginPath();
    ctx.moveTo(X(-bw), Y(0.12));
    ctx.lineTo(X(-bw), Y(0.56));
    ctx.quadraticCurveTo(X(-bw), Y(0.7), X(-0.15), Y(0.74));
    ctx.lineTo(X(-0.15), Y(0.84)); ctx.lineTo(X(0.15), Y(0.84)); ctx.lineTo(X(0.15), Y(0.74));
    ctx.quadraticCurveTo(X(bw), Y(0.7), X(bw), Y(0.56));
    ctx.lineTo(X(bw), Y(0.12));
    ctx.quadraticCurveTo(X(bw), Y(0), X(bw - 0.12), Y(0));
    ctx.lineTo(X(-bw + 0.12), Y(0));
    ctx.quadraticCurveTo(X(-bw), Y(0), X(-bw), Y(0.12));
    ctx.closePath();
  };
  body(); ctx.fillStyle = C.glassFill; ctx.fill();
  ctx.save(); body(); ctx.clip();
  const gr = ctx.createLinearGradient(0, Y(0.53), 0, Y(0));
  gr.addColorStop(0, o.water2 || C.waterTop); gr.addColorStop(0.18, o.water || C.water); gr.addColorStop(1, C.waterDeep);
  ctx.fillStyle = gr; ctx.fillRect(X(-0.5), Y(0.53), h, h * 0.6);
  ctx.fillStyle = 'rgba(255,255,255,.35)'; ctx.fillRect(X(-0.5), Y(0.53), h, Math.max(1, h * 0.025));
  ctx.restore();
  body(); ctx.lineWidth = Math.max(1.1, h * 0.028); ctx.strokeStyle = C.glass; ctx.stroke();
  // vệt sáng
  ctx.strokeStyle = 'rgba(255,255,255,.5)'; ctx.lineWidth = Math.max(1, h * 0.035); ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(X(-bw + 0.09), Y(0.5)); ctx.lineTo(X(-bw + 0.09), Y(0.2)); ctx.stroke();
  ctx.lineCap = 'butt';
  // nắp
  rr(ctx, X(-0.2), Y(1), h * 0.4, h * 0.17, h * 0.045); ctx.fillStyle = C.cap; ctx.fill();
  ctx.fillStyle = C.capTop; ctx.fillRect(X(-0.2) + h * 0.03, Y(1) + h * 0.03, h * 0.34, Math.max(1, h * 0.03));
  // nhãn số
  if (o.label != null && o.label !== '') {
    const lw = h * 0.6, lh = h * 0.3, ly = Y(0.45);
    rr(ctx, x - lw / 2, ly, lw, lh, h * 0.05); ctx.fillStyle = C.label; ctx.fill();
    const s = String(o.label);
    const fs = h * (s.length > 2 ? 0.25 : 0.28);
    txt(ctx, s, x, ly + lh * 0.54, fs, { w: 800, c: C.labelInk, a: 'center', b: 'middle' });
  }
  ctx.globalAlpha = g0;
}
// bộ đệm ảnh cho lọ cỡ nhỏ (lưới 256 lọ) để vẽ nhanh
const sprites = new Map();
let spriteScale = 0;
function bottleFast(ctx, x, y, h, label, a = 1, s = 1) {
  if (a <= 0.003) return;
  if (spriteScale !== V.scale) { sprites.clear(); spriteScale = V.scale; }
  const key = h + '|' + label;
  let sp = sprites.get(key);
  if (!sp) {
    const w = Math.ceil(h * 0.9), hh = Math.ceil(h * 1.12), k = V.scale * 1.5;
    sp = document.createElement('canvas');
    sp.width = Math.ceil(w * k); sp.height = Math.ceil(hh * k);
    const g = sp.getContext('2d'); g.scale(k, k);
    bottle(g, w / 2, h * 1.04, h, { label });
    sp._w = w; sp._h = hh; sp._oy = h * 1.04;
    sprites.set(key, sp);
  }
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  ctx.drawImage(sp, x - (sp._w / 2) * s, y - sp._oy * s, sp._w * s, sp._h * s);
  ctx.globalAlpha = g0;
}
Object.assign(V, { bottle, bottleFast });

// ---------- que thử (x = tâm, top = mép trên) ----------
// o: wet 0..1, res 0..1, color 'g'|'r', dev (pha lấp lánh khi đang chờ), glow 0..1, alpha, padH
function strip(ctx, x, top, w, h, o = {}) {
  const a = o.alpha ?? 1; if (a <= 0.003) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  const l = x - w / 2, r = Math.min(9, w * 0.16);
  if (o.glow > 0) {
    ctx.save(); ctx.globalAlpha = g0 * a * o.glow;
    ctx.shadowColor = C.yellow; ctx.shadowBlur = 26;
    rr(ctx, l - 5, top - 5, w + 10, h + 10, r + 4); ctx.strokeStyle = C.yellow; ctx.lineWidth = 3; ctx.stroke();
    ctx.restore();
  }
  ctx.fillStyle = 'rgba(0,0,0,.28)'; rr(ctx, l + 5, top + 7, w, h, r); ctx.fill();
  rr(ctx, l, top, w, h, r); ctx.fillStyle = C.paper; ctx.fill();
  ctx.lineWidth = 1.5; ctx.strokeStyle = C.paperEdge; ctx.stroke();
  // tay cầm
  const hh = h * 0.2;
  ctx.save(); rr(ctx, l, top, w, h, r); ctx.clip();
  ctx.fillStyle = C.handle; ctx.fillRect(l, top + h - hh, w, hh);
  ctx.fillStyle = 'rgba(255,255,255,.25)'; ctx.fillRect(l, top + h - hh, w, 2);
  ctx.restore();
  // ô phản ứng
  const ph = o.padH || h * 0.27, px = l + w * 0.13, pw = w * 0.74, py = top + w * 0.16;
  let col = mix(C.pad, C.padWet, clamp(o.wet || 0));
  if (o.res > 0 && o.color) col = mix(col.startsWith('#') ? col : toHex(col), o.color === 'g' ? C.green : C.red, clamp(o.res));
  rr(ctx, px, py, pw, ph, 6); ctx.fillStyle = col; ctx.fill();
  if (o.wet > 0) { // chấm ướt
    const n = Math.min(14, Math.round(o.wet * 14));
    ctx.fillStyle = `rgba(80,60,20,${0.16 * (1 - 0.75 * clamp(o.res || 0))})`;
    for (let i = 0; i < n; i++) {
      ctx.beginPath(); ctx.arc(px + pw * (0.15 + 0.7 * hash(i * 3.1 + x)), py + ph * (0.15 + 0.7 * hash(i * 7.7 + x)), pw * 0.08, 0, Math.PI * 2); ctx.fill();
    }
  }
  if (o.dev != null && o.dev >= 0) { // vệt sáng chạy khi đang chờ
    ctx.save(); rr(ctx, px, py, pw, ph, 6); ctx.clip();
    const yy = py - ph * 0.4 + ((o.dev % 1) * ph * 1.8);
    const gr = ctx.createLinearGradient(0, yy - ph * 0.3, 0, yy + ph * 0.3);
    gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(0.5, 'rgba(255,255,255,.55)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = gr; ctx.fillRect(px, yy - ph * 0.3, pw, ph * 0.6);
    ctx.restore();
  }
  ctx.lineWidth = 1.2; ctx.strokeStyle = 'rgba(60,50,30,.25)'; rr(ctx, px, py, pw, ph, 6); ctx.stroke();
  ctx.globalAlpha = g0;
  return { x, y: py + ph / 2, top: py };
}
function toHex(c) { const m = c.match(/\d+/g); return '#' + m.slice(0, 3).map(v => (+v).toString(16).padStart(2, '0')).join(''); }
V.strip = strip;

// ---------- giọt nước ----------
function drop(ctx, x, y, r, a = 1) {
  if (a <= 0) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  ctx.beginPath();
  ctx.moveTo(x, y - r * 2);
  ctx.quadraticCurveTo(x + r * 1.1, y - r * 0.7, x + r, y);
  ctx.arc(x, y, r, 0, Math.PI, false);
  ctx.quadraticCurveTo(x - r * 1.1, y - r * 0.7, x, y - r * 2);
  ctx.closePath();
  ctx.fillStyle = C.water; ctx.fill();
  ctx.lineWidth = 1.2; ctx.strokeStyle = C.waterTop; ctx.stroke();
  ctx.fillStyle = 'rgba(255,255,255,.75)';
  ctx.beginPath(); ctx.ellipse(x - r * 0.35, y - r * 0.2, r * 0.22, r * 0.34, -0.4, 0, Math.PI * 2); ctx.fill();
  ctx.globalAlpha = g0;
}
// vị trí trên đường bay hình vòng cung
function arcPos(x0, y0, x1, y1, u, lift = 160) {
  const cx = (x0 + x1) / 2, cy = Math.min(y0, y1) - lift, v = 1 - u;
  return { x: v * v * x0 + 2 * v * u * cx + u * u * x1, y: v * v * y0 + 2 * v * u * cy + u * u * y1 };
}
// một giọt bay từ (x0,y0) tới (x1,y1) trong khoảng [t0, t0+d], có vòng loang khi chạm
function flyDrop(ctx, t, t0, d, x0, y0, x1, y1, r = 9, lift = 160) {
  if (t < t0) return;
  const u = (t - t0) / d;
  if (u < 1) { const p = arcPos(x0, y0, x1, y1, E.io(u), lift); drop(ctx, p.x, p.y, r); return; }
  const s = (t - t0 - d) / 0.45;
  if (s < 1) ring(ctx, x1, y1, r + s * 22, C.waterTop, 2.5, 1 - s);
}
Object.assign(V, { drop, arcPos, flyDrop });

// ---------- đầu lâu (chất độc) ----------
function skull(ctx, x, y, s, a = 1) {
  if (a <= 0) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  ctx.beginPath(); ctx.arc(x, y, s / 2, 0, Math.PI * 2); ctx.fillStyle = C.red; ctx.fill();
  ctx.lineWidth = Math.max(1.5, s * 0.05); ctx.strokeStyle = '#ffd9d9'; ctx.stroke();
  ctx.fillStyle = C.label;
  ctx.beginPath(); ctx.arc(x, y - s * 0.06, s * 0.25, 0, Math.PI * 2); ctx.fill();
  rr(ctx, x - s * 0.14, y + s * 0.07, s * 0.28, s * 0.17, s * 0.04); ctx.fill();
  ctx.fillStyle = C.redDeep;
  ctx.beginPath(); ctx.arc(x - s * 0.095, y - s * 0.06, s * 0.065, 0, Math.PI * 2); ctx.arc(x + s * 0.095, y - s * 0.06, s * 0.065, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.moveTo(x, y + s * 0.0); ctx.lineTo(x - s * 0.035, y + s * 0.06); ctx.lineTo(x + s * 0.035, y + s * 0.06); ctx.closePath(); ctx.fill();
  ctx.fillRect(x - s * 0.06, y + s * 0.15, s * 0.02, s * 0.08); ctx.fillRect(x + s * 0.04, y + s * 0.15, s * 0.02, s * 0.08);
  ctx.globalAlpha = g0;
}
// vòng quay "đang chờ"
function spinner(ctx, x, y, r, t, a = 1) {
  if (a <= 0) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  ctx.lineWidth = r * 0.28; ctx.lineCap = 'round';
  ctx.strokeStyle = 'rgba(255,255,255,.15)'; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeStyle = C.yellow; ctx.beginPath(); ctx.arc(x, y, r, t * 5, t * 5 + 1.9); ctx.stroke();
  ctx.lineCap = 'butt'; ctx.globalAlpha = g0;
}
// ô chữ số nhị phân
function chip(ctx, x, y, w, h, s, fill, ink, a = 1, sc = 1) {
  if (a <= 0) return;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc);
  rr(ctx, -w / 2, -h / 2, w, h, Math.min(12, w * 0.2)); ctx.fillStyle = fill; ctx.fill();
  txt(ctx, s, 0, 2, h * 0.62, { w: 800, c: ink, a: 'center', b: 'middle' });
  ctx.restore(); ctx.globalAlpha = g0;
}
Object.assign(V, { skull, spinner, chip });

// ---------- nền ----------
let bgCache = null, bgScale = 0;
function background(ctx, a = 1) {
  if (!bgCache || bgScale !== V.scale) {
    bgScale = V.scale;
    bgCache = document.createElement('canvas');
    bgCache.width = Math.round(W * V.scale); bgCache.height = Math.round(H * V.scale);
    const g = bgCache.getContext('2d'); g.scale(V.scale, V.scale);
    const lg = g.createLinearGradient(0, 0, 0, H); lg.addColorStop(0, C.bg0); lg.addColorStop(1, C.bg1);
    g.fillStyle = lg; g.fillRect(0, 0, W, H);
    const rg = g.createRadialGradient(W * 0.5, H * 0.4, 60, W * 0.5, H * 0.45, W * 0.62);
    rg.addColorStop(0, 'rgba(48,104,124,.33)'); rg.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(255,255,255,.035)';
    for (let yy = 30; yy < H; yy += 40) for (let xx = 30; xx < W; xx += 40) g.fillRect(xx, yy, 2, 2);
  }
  const g0 = ctx.globalAlpha; ctx.globalAlpha = a;
  ctx.drawImage(bgCache, 0, 0, W, H);
  ctx.globalAlpha = g0;
}
V.background = background;

// ---------- phụ đề ----------
function caption(ctx, str, a) {
  if (!str || a <= 0) return;
  const size = 40, lh = 54;
  const lines = richLayout(ctx, str, size, 1480, 600);
  const bw = Math.max(...lines.map(l => l.w)) + 80, bh = lines.length * lh + 34;
  const by = 1046 - bh;
  const g0 = ctx.globalAlpha; ctx.globalAlpha = g0 * a;
  rr(ctx, W / 2 - bw / 2, by, bw, bh, 20); ctx.fillStyle = 'rgba(5,14,19,.78)'; ctx.fill();
  ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgba(255,255,255,.08)'; ctx.stroke();
  richDraw(ctx, lines, W / 2, by + 17 + lh * 0.74, size, lh, { w: 600 });
  ctx.globalAlpha = g0;
}
V.caption = caption;
})();
