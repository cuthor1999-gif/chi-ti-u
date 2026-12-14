// 2D explainer: "Vì sao bão hiếm khi qua được xích đạo" — 1920x1080, 30fps
const C = document.getElementById('c'), X = C.getContext('2d');
const W = 1920, H = 1080, FPS = 30, TAU = Math.PI * 2, D2R = Math.PI / 180;
const INK = '#1d1d2b', YEL = '#ffd23f', RED = '#ff3b5c', PINK = '#e63973', CYAN = '#4ee6ff';
const LN = {}; TL.lines.forEach(l => LN[l.id] = l);
const S = id => LN[id].start, E = id => LN[id].end;
const at = (id, fr) => S(id) + (E(id) - S(id)) * fr;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, k) => a + (b - a) * k;
const prog = (t, a, b) => clamp((t - a) / (b - a));
const easeIO = x => x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
const easeOut = x => 1 - Math.pow(1 - x, 3);
const easeBack = x => { const c1 = 1.9, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
const fadeWin = (t, a, b, f = 0.3) => Math.min(prog(t, a, a + f), 1 - prog(t, b - f, b));
const env = t => TL.env[Math.floor(t * FPS)] || 0;
function rng(seed) { let s = seed; return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }

const T_IRIS1 = S('L3') - 0.45, T_IRIS2 = S('L8') - 0.5, IRIS_D = 0.6;

// ---------------------------------------------------------------- helpers
function rr(x, y, w, h, r) { X.beginPath(); X.moveTo(x + r, y); X.arcTo(x + w, y, x + w, y + h, r); X.arcTo(x + w, y + h, x, y + h, r); X.arcTo(x, y + h, x, y, r); X.arcTo(x, y, x + w, y, r); X.closePath(); }
function circ(x, y, r) { X.beginPath(); X.arc(x, y, r, 0, TAU); }
function fs(c) { X.fillStyle = c; X.fill(); }
function st(c, w) { X.strokeStyle = c; X.lineWidth = w; X.stroke(); }
function font(sz, fam = 'Nunito', wt = 900) { X.font = `${wt} ${sz}px ${fam}`; }
function text(s, x, y, o = {}) {
  font(o.size || 40, o.fam || 'Nunito', o.wt || 900);
  X.textAlign = o.align || 'center'; X.textBaseline = 'middle'; X.lineJoin = 'round';
  if (o.stroke) { X.strokeStyle = o.stroke; X.lineWidth = o.sw || 8; X.strokeText(s, x, y); }
  X.fillStyle = o.color || '#fff'; X.fillText(s, x, y);
}
// rich line: segs = [[text,color],...]
function richLine(segs, cx, y, size, fam = 'Nunito') {
  font(size, fam, fam === 'Baloo' ? 800 : 900);
  X.textBaseline = 'middle'; X.textAlign = 'left';
  const ws = segs.map(s => X.measureText(s[0]).width), tw = ws.reduce((a, b) => a + b, 0);
  let x = cx - tw / 2;
  segs.forEach((s, i) => { X.fillStyle = s[1]; X.fillText(s[0], x, y); x += ws[i]; });
}
function arrowHead(x, y, dx, dy, s, color) {
  const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
  X.beginPath(); X.moveTo(x + dx * s, y + dy * s);
  X.lineTo(x - dx * s * 0.6 - dy * s * 0.75, y - dy * s * 0.6 + dx * s * 0.75);
  X.lineTo(x - dx * s * 0.6 + dy * s * 0.75, y - dy * s * 0.6 - dx * s * 0.75);
  X.closePath(); fs(color);
}
// circular arrow; dir +1 = counter-clockwise on screen, -1 = clockwise
function rotArrow(x, y, rad, dir, phase, color, lw, n = 2, span = 2.0) {
  X.lineCap = 'round';
  for (let k = 0; k < n; k++) {
    const a0 = phase + k * TAU / n, a1 = a0 - dir * span;
    X.beginPath(); X.arc(x, y, rad, a0, a1, dir > 0); st(color, lw);
    const tx = dir > 0 ? Math.sin(a1) : -Math.sin(a1), ty = dir > 0 ? -Math.cos(a1) : Math.cos(a1);
    arrowHead(x + rad * Math.cos(a1), y + rad * Math.sin(a1), tx, ty, lw * 2.4, color);
  }
}
function pill(s, x, y, o = {}) {
  const size = o.size || 30; font(size, 'Nunito', 900);
  const w = X.measureText(s).width + size * 1.2, h = size * 1.6;
  let x0 = o.align === 'right' ? x - w : o.align === 'left' ? x : x - w / 2;
  rr(x0, y - h / 2, w, h, h / 2); fs(o.bg || RED); if (o.border) st(o.border, 4);
  text(s, x0 + w / 2, y + 1, { size, color: o.fg || '#fff' });
}
function clock(x, y, r, dir, t, col) {
  circ(x, y, r); fs('#fff'); st(INK, 5);
  for (let i = 0; i < 12; i++) { const a = i * TAU / 12; X.beginPath(); X.moveTo(x + Math.cos(a) * r * 0.78, y + Math.sin(a) * r * 0.78); X.lineTo(x + Math.cos(a) * r * 0.9, y + Math.sin(a) * r * 0.9); st(INK, 3); }
  X.lineCap = 'round';
  const ha = -Math.PI / 2 + 0.9; X.beginPath(); X.moveTo(x, y); X.lineTo(x + Math.cos(ha) * r * 0.45, y + Math.sin(ha) * r * 0.45); st(INK, 5);
  const ma = -Math.PI / 2 + 0.3; X.beginPath(); X.moveTo(x, y); X.lineTo(x + Math.cos(ma) * r * 0.68, y + Math.sin(ma) * r * 0.68); st(INK, 4);
  rotArrow(x, y, r * 1.32, dir, -dir * t * 2.2, col, 7, 1, 4.2);
}

// ---------------------------------------------------------------- data
const STARS = (() => { const r = rng(11), a = []; for (let i = 0; i < 260; i++) a.push({ x: r() * W, y: r() * H, s: r() * 2.2 + 0.5, p: r() * TAU, f: 0.6 + r() * 2.2 }); return a; })();
const LAND = [
  [[-168, 66], [-160, 71], [-140, 70], [-120, 73], [-95, 72], [-80, 74], [-62, 62], [-56, 52], [-66, 45], [-70, 42], [-76, 35], [-81, 30], [-80, 25], [-83, 29], [-90, 30], [-97, 27], [-97, 21], [-92, 18], [-88, 15], [-83, 9], [-79, 8], [-85, 12], [-92, 15], [-105, 20], [-110, 24], [-117, 32], [-124, 40], [-124, 48], [-135, 58], [-150, 60], [-165, 60]],
  [[-55, 60], [-44, 60], [-20, 70], [-20, 80], [-40, 83], [-60, 81], [-70, 77], [-56, 70]],
  [[-80, 8], [-72, 12], [-60, 10], [-50, 0], [-35, -5], [-38, -13], [-40, -22], [-48, -26], [-58, -35], [-65, -42], [-68, -53], [-74, -52], [-72, -40], [-71, -30], [-70, -18], [-76, -14], [-81, -5], [-80, 1]],
  [[-17, 21], [-10, 30], [-5, 36], [10, 37], [20, 32], [32, 31], [35, 28], [43, 12], [51, 12], [42, 0], [40, -10], [40, -15], [35, -25], [28, -33], [20, -35], [17, -30], [12, -18], [13, -8], [9, 0], [9, 4], [0, 5], [-8, 4], [-13, 8], [-17, 14]],
  [[-10, 36], [-9, 43], [-2, 44], [-5, 48], [0, 50], [5, 53], [8, 57], [5, 62], [15, 69], [25, 71], [40, 68], [60, 70], [70, 73], [80, 73], [100, 78], [115, 74], [140, 72], [160, 70], [180, 68], [175, 62], [160, 60], [155, 55], [140, 50], [135, 43], [128, 38], [122, 40], [120, 32], [122, 25], [115, 22], [108, 21], [106, 17], [109, 12], [105, 9], [100, 13], [103, 2], [98, 8], [98, 16], [94, 17], [90, 22], [80, 15], [77, 8], [73, 20], [67, 25], [57, 25], [56, 27], [50, 30], [48, 29], [57, 22], [52, 16], [44, 12], [40, 15], [35, 28], [33, 31], [28, 37], [26, 40], [22, 37], [18, 40], [12, 44], [15, 38], [10, 44], [3, 43], [-5, 36]],
  [[114, -22], [122, -18], [130, -12], [137, -12], [142, -10], [146, -19], [153, -26], [150, -37], [140, -38], [132, -32], [115, -34]],
  [[109, 2], [117, 7], [119, 1], [116, -4], [110, -3]], [[95, 5], [106, -6], [103, -5], [95, 2]], [[131, -1], [141, -3], [150, -10], [141, -9], [132, -4]],
  [[44, -13], [50, -15], [47, -25], [43, -22]], [[-6, 50], [2, 51], [-2, 58], [-6, 58]], [[130, 31], [136, 34], [141, 41], [142, 45], [139, 38], [132, 33]],
];
function pip(x, y, P) { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [xi, yi] = P[i], [xj, yj] = P[j]; if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c; } return c; }
const DOTS = []; for (let lat = -60; lat <= 82; lat += 3) { const step = 3 / Math.max(0.3, Math.cos(lat * D2R)); for (let lon = -180; lon < 180; lon += step) if (LAND.some(p => pip(lon, lat, p))) DOTS.push([lon * D2R, lat * D2R]); }

// ---------------------------------------------------------------- globe
function globeState(t) {
  const k = easeIO(prog(t, S('L4') - 0.15, S('L4') + 0.55));
  return { cx: lerp(960, 720, k), cy: 560, R: 330, lon0: (112 - (t - 6) * 7) * D2R };
}
const gy = (g, lat) => g.cy - g.R * Math.sin(lat * D2R);
const gx = (g, lat, off) => g.cx + off * Math.cos(lat * D2R);
function drawGlobe(g, t) {
  const { cx, cy, R } = g;
  let gr = X.createRadialGradient(cx, cy, R * 0.92, cx, cy, R * 1.28);
  gr.addColorStop(0, 'rgba(90,170,255,0.5)'); gr.addColorStop(1, 'rgba(90,170,255,0)');
  circ(cx, cy, R * 1.28); fs(gr);
  gr = X.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R);
  gr.addColorStop(0, '#4aa8ff'); gr.addColorStop(0.6, '#1a66cf'); gr.addColorStop(1, '#0b3685');
  circ(cx, cy, R); fs(gr);
  X.save(); circ(cx, cy, R); X.clip();
  X.strokeStyle = 'rgba(255,255,255,0.13)'; X.lineWidth = 2;
  for (let lon = -180; lon < 180; lon += 30) {
    const dl = lon * D2R - g.lon0; if (Math.cos(dl) <= 0) continue;
    X.beginPath(); for (let la = -90; la <= 90; la += 5) { const x = cx + R * Math.cos(la * D2R) * Math.sin(dl), y = cy - R * Math.sin(la * D2R); la === -90 ? X.moveTo(x, y) : X.lineTo(x, y); } X.stroke();
  }
  for (const la of [-60, -30, 30, 60]) { const y = gy(g, la), w = R * Math.cos(la * D2R); X.beginPath(); X.moveTo(cx - w, y); X.lineTo(cx + w, y); X.stroke(); }
  for (const [lon, lat] of DOTS) {
    const dl = lon - g.lon0, cl = Math.cos(lat), z = cl * Math.cos(dl); if (z <= 0.03) continue;
    const x = cx + R * cl * Math.sin(dl), y = cy - R * Math.sin(lat);
    X.globalAlpha = 0.35 + 0.65 * z; circ(x, y, R * 0.017 * (0.5 + 0.5 * z)); fs('#7be0a0');
  }
  X.globalAlpha = 1;
  gr = X.createRadialGradient(cx - R * 0.3, cy - R * 0.35, R * 0.2, cx, cy, R * 1.02);
  gr.addColorStop(0, 'rgba(255,255,255,0.08)'); gr.addColorStop(0.7, 'rgba(0,0,30,0.12)'); gr.addColorStop(1, 'rgba(0,0,40,0.55)');
  X.fillStyle = gr; X.fillRect(cx - R, cy - R, 2 * R, 2 * R);
  X.restore();
  circ(cx, cy, R); st('rgba(190,225,255,0.7)', 3);
}
function drawEquator(g, t, a = 1) {
  const { cx, cy, R } = g;
  X.save(); X.globalAlpha = a; X.lineCap = 'butt';
  X.beginPath(); X.moveTo(cx - R, cy); X.lineTo(cx + R, cy); st('rgba(255,59,92,0.35)', 18);
  X.setLineDash([24, 14]); X.lineDashOffset = -t * 45;
  X.beginPath(); X.moveTo(cx - R - 60, cy); X.lineTo(cx + R + 60, cy); st(RED, 6);
  X.setLineDash([]);
  pill('XÍCH ĐẠO', cx - R - 70, cy, { align: 'right', size: 30 });
  X.restore();
}
// storm: dir +1 CCW, -1 CW (on screen). ang = rotation (math sense)
function drawStorm(x, y, r, ang, dir, alpha = 1, o = {}) {
  if (alpha <= 0) return;
  const d = o.dissolve || 0;
  X.save(); X.translate(x, y); X.globalAlpha = alpha * (1 - d * 0.9);
  const rs = r * (1 + d * 0.9);
  const g = X.createRadialGradient(0, 0, rs * 0.05, 0, 0, rs * 1.15);
  g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(0.3, 'rgba(255,255,255,0.5)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  circ(0, 0, rs * 1.15); fs(g);
  X.lineCap = 'round';
  if (o.ghost) X.setLineDash([r * 0.18, r * 0.14]);
  else if (d > 0) X.setLineDash([r * 0.2, r * 0.05 + r * 0.6 * d]);
  for (let k = 0; k < 4; k++) {
    const off = k * TAU / 4; let px = null, py = null;
    for (let s = 0; s <= 1.0001; s += 0.05) {
      const rad = rs * (0.16 + 0.95 * s), th = -ang + off + dir * s * 2.6;
      const qx = rad * Math.cos(th), qy = rad * Math.sin(th);
      if (px !== null) { X.beginPath(); X.moveTo(px, py); X.lineTo(qx, qy); X.strokeStyle = o.ghost ? 'rgba(200,240,255,0.9)' : '#fff'; X.lineWidth = r * 0.24 * (1 - s * 0.75); X.stroke(); }
      px = qx; py = qy;
    }
  }
  X.setLineDash([]);
  if (!o.ghost) { circ(0, 0, r * 0.13); fs('#163d7a'); st('#fff', 3); }
  if (d > 0) { const pr = rng(5); for (let i = 0; i < 26; i++) { const a = pr() * TAU, dist = r * (0.5 + pr() * 0.6 + d * 1.6); circ(Math.cos(a) * dist, Math.sin(a) * dist, 3 + pr() * 5); fs(`rgba(255,255,255,${0.8 * (1 - d)})`); } }
  X.restore();
}

// ---------------------------------------------------------------- tea stall
function drawStool(x, sy) {
  X.beginPath(); X.moveTo(x - 76, sy + 6); X.lineTo(x + 76, sy + 6); X.lineTo(x + 60, 935); X.lineTo(x - 60, 935); X.closePath(); fs('#e63946'); st(INK, 6);
  X.beginPath(); X.moveTo(x - 30, 880); X.quadraticCurveTo(x, 840, x + 30, 880); X.closePath(); fs('#b42531');
  X.beginPath(); X.ellipse(x, sy + 6, 80, 16, 0, 0, TAU); fs('#ff5a66'); st(INK, 6);
}
function limb(pts, w, col) {
  X.lineCap = 'round'; X.lineJoin = 'round';
  X.beginPath(); pts.forEach((p, i) => i ? X.lineTo(p[0], p[1]) : X.moveTo(p[0], p[1])); st(INK, w + 12);
  X.beginPath(); pts.forEach((p, i) => i ? X.lineTo(p[0], p[1]) : X.moveTo(p[0], p[1])); st(col, w);
}
function shade(hex, amt) { const n = parseInt(hex.slice(1), 16); const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => clamp(v + amt, 0, 255) | 0); return `rgb(${c[0]},${c[1]},${c[2]})`; }
function leg(hx, hy, f, col) {
  const knee = [hx + f * 125, hy - 52], ank = [hx + f * 135, 918];
  limb([[hx, hy - 12], knee, ank], 50, col);
  X.beginPath(); X.ellipse(hx + f * 160, 930, 50, 20, 0, 0, TAU); fs('#2b2b38'); st(INK, 5);
}
function eye(x, y, o) {
  if (o.blink) { X.beginPath(); X.moveTo(x - 14, y + 2); X.quadraticCurveTo(x, y + 9, x + 14, y + 2); st(INK, 5); return; }
  X.beginPath(); X.ellipse(x, y, 15, 19, 0, 0, TAU); fs('#fff'); st(INK, 4);
  circ(x + o.lx, y + 3 + o.ly, 8.5); fs(INK); circ(x + o.lx + 3, y, 2.6); fs('#fff');
  if (o.lid) { X.save(); X.beginPath(); X.ellipse(x, y, 17, 21, 0, 0, TAU); X.clip(); X.fillStyle = o.skin; X.fillRect(x - 20, y - 24, 40, 24 * o.lid); X.restore(); X.beginPath(); X.moveTo(x - 16, y - 21 + 24 * o.lid); X.lineTo(x + 16, y - 21 + 24 * o.lid); st(INK, 4); }
}
function drawHead(hx, hy, f, p, t) {
  const skin = '#f5c9a0';
  // back hair mass
  if (p.hair === 'messy') { X.beginPath(); X.arc(hx - f * 6, hy - 6, 96, Math.PI * 0.95, Math.PI * 2.05); X.closePath(); fs('#2a2230'); st(INK, 6); }
  circ(hx, hy, 88); fs(skin); st(INK, 6);
  // ear
  circ(hx - f * 64, hy + 8, 19); fs(skin); st(INK, 5);
  X.beginPath(); X.arc(hx - f * 64, hy + 8, 8, 0, TAU); st('rgba(150,80,60,0.5)', 3);
  if (p.hair === 'messy') {
    X.beginPath(); X.arc(hx, hy, 90, Math.PI * 1.0, Math.PI * 2.0);
    const pts = [[88, -22], [66, -50], [46, -42], [24, -64], [4, -50], [-18, -68], [-40, -52], [-62, -62], [-80, -30], [-90, -4]];
    pts.forEach(([dx, dy]) => X.lineTo(hx + f * dx, hy + dy));
    X.closePath(); fs('#2a2230'); st(INK, 6);
    X.beginPath(); X.moveTo(hx - f * 10, hy - 92); X.quadraticCurveTo(hx + f * 10, hy - 125, hx + f * 40, hy - 108); st(INK, 6);
  } else if (p.hair === 'cap') {
    X.beginPath(); X.arc(hx, hy - 8, 92, Math.PI * 1.0, Math.PI * 2.0); X.closePath(); fs('#e63946'); st(INK, 6);
    X.beginPath(); X.ellipse(hx + f * 92, hy - 14, 62, 15, f * 0.08, 0, TAU); fs('#c62f3b'); st(INK, 6);
    circ(hx, hy - 98, 9); fs('#c62f3b'); st(INK, 4);
    X.beginPath(); X.moveTo(hx - f * 92, hy - 4); X.lineTo(hx - f * 78, hy + 22); st('#2a2230', 10);
  }
  const blink = ((t * 1000 + p.blinkOff) % 3300) < 110;
  const mood = p.mood, lid = mood === 'sad' ? 0.45 : (mood === 'smug' || mood === 'meh') ? 0.5 : 0;
  const lx = f * 5 + (p.lookX || 0), ly = (p.lookY || 0);
  const e1 = [hx + f * 10, hy - 6], e2 = [hx + f * 52, hy - 6];
  eye(e1[0], e1[1], { blink, lx, ly, lid, skin }); eye(e2[0], e2[1], { blink, lx, ly, lid, skin });
  // brows
  X.lineCap = 'round';
  const brow = (x, inner, outerDy, innerDy) => { X.beginPath(); X.moveTo(x - inner * 16, hy - 40 + outerDy); X.lineTo(x + inner * 16, hy - 40 + innerDy); st(INK, 8); };
  if (mood === 'sad') { brow(e1[0], f, 6, -8); brow(e2[0], -f, 6, -8); }
  else if (mood === 'smug') { brow(e1[0], f, 0, 4); brow(e2[0], -f, -10, -4); }
  else if (mood === 'meh') { brow(e1[0], f, 0, 0); brow(e2[0], -f, 0, 0); }
  else { brow(e1[0], f, -2, -6); brow(e2[0], -f, -2, -6); }
  // nose
  X.beginPath(); X.arc(hx + f * 74, hy + 14, 11, -Math.PI / 2, Math.PI / 2, f < 0); st(INK, 5);
  // blush
  X.globalAlpha = 0.35; X.beginPath(); X.ellipse(hx + f * 58, hy + 30, 16, 9, 0, 0, TAU); fs('#ff7b8a'); X.globalAlpha = 1;
  // mouth
  const mx = hx + f * 34, my = hy + 46, o = p.talk || 0;
  if (o > 0.06) {
    X.beginPath(); X.ellipse(mx, my, 17 + o * 5, 5 + o * 17, 0, 0, TAU); fs('#7a1f2b'); st(INK, 4);
    X.save(); X.beginPath(); X.ellipse(mx, my, 17 + o * 5, 5 + o * 17, 0, 0, TAU); X.clip(); circ(mx, my + 6 + o * 14, 12); fs('#e86a7a'); X.restore();
  } else if (mood === 'grin') {
    X.beginPath(); X.moveTo(mx - 26, my - 6); X.quadraticCurveTo(mx, my + 44, mx + 26, my - 6); X.closePath(); fs('#7a1f2b'); st(INK, 5);
    X.beginPath(); X.moveTo(mx - 22, my - 4); X.lineTo(mx + 22, my - 4); X.lineTo(mx + 18, my + 4); X.lineTo(mx - 18, my + 4); X.closePath(); fs('#fff');
  } else if (mood === 'sad') {
    X.beginPath(); X.arc(mx, my + 20, 20, Math.PI * 1.2, Math.PI * 1.8); st(INK, 6);
  } else if (mood === 'smug') {
    X.beginPath(); X.moveTo(mx - f * 20, my + 2); X.quadraticCurveTo(mx + f * 4, my + 12, mx + f * 24, my - 10); st(INK, 6);
  } else { X.beginPath(); X.moveTo(mx - 16, my + 4); X.lineTo(mx + 16, my + 4); st(INK, 6); }
  if (p.sweat) { const sx = hx - f * 58, sy2 = hy - 60 + p.sweat * 30; X.beginPath(); X.moveTo(sx, sy2 - 26); X.quadraticCurveTo(sx + 16, sy2, sx, sy2 + 10); X.quadraticCurveTo(sx - 16, sy2, sx, sy2 - 26); fs('#8fd3ff'); st(INK, 4); }
  if (p.tear) { const tx = e2[0] - f * 4, ty = e2[1] + 20 + p.tear * 60; X.beginPath(); X.moveTo(tx, ty - 16); X.quadraticCurveTo(tx + 11, ty + 2, tx, ty + 8); X.quadraticCurveTo(tx - 11, ty + 2, tx, ty - 16); fs('#8fd3ff'); st(INK, 3); }
}
function hand(x, y, pointDir) {
  if (pointDir) { X.lineCap = 'round'; X.beginPath(); X.moveTo(x, y); X.lineTo(x + pointDir[0] * 42, y + pointDir[1] * 42); st(INK, 18); X.beginPath(); X.moveTo(x, y); X.lineTo(x + pointDir[0] * 42, y + pointDir[1] * 42); st('#f5c9a0', 9); }
  circ(x, y, 22); fs('#f5c9a0'); st(INK, 5);
}
function drawPerson(p, t) {
  const f = p.face, x = p.x, sy = 800, bob = p.bob || 0;
  drawStool(x, sy);
  leg(x - f * 22, sy - 10, f, shade(p.pants, -28));
  // back arm resting
  limb([[x - f * 30, 610 + bob], [x + f * 10, 700], [x + f * 95, 735]], 34, shade(p.shirt, -30)); circ(x + f * 95, 735, 20); fs('#e2b289'); st(INK, 5);
  rr(x - 90, 552 + bob, 180, 268, 72); fs(p.shirt); st(INK, 6);
  if (p.logo) p.logo(x, 650 + bob);
  leg(x + f * 6, sy, f, p.pants);
  drawHead(x + f * 14, 466 + bob, f, p, t);
  const sh = [x + f * 44, 610 + bob];
  if (p.arm === 'point') { const hx = x + f * 250, hy = 585 + Math.sin(t * 9) * 6; limb([sh, [x + f * 150, 640], [hx, hy]], 34, p.shirt); hand(hx, hy, [f, -0.15]); }
  else if (p.arm === 'finger') { const hx = x + f * 150, hy = 420 + Math.sin(t * 7) * 6; limb([sh, [x + f * 150, 600], [hx, hy]], 34, p.shirt); hand(hx, hy, [0.1 * f, -1]); }
  else if (p.arm === 'facepalm') { const hx = x + f * 66, hy = 452 + bob; limb([sh, [x + f * 130, 600], [hx, hy]], 34, p.shirt); circ(hx, hy, 30); fs('#f5c9a0'); st(INK, 5); }
  else { limb([sh, [x + f * 80, 690], [x + f * 128, 728]], 34, p.shirt); circ(x + f * 128, 728, 21); fs('#f5c9a0'); st(INK, 5); }
}
function bubble(cx, cy, w, h, tx, ty, sc, draw) {
  if (sc <= 0.01) return;
  X.save(); X.translate(tx, ty); X.scale(sc, sc); X.translate(-tx, -ty);
  const bx = clamp(tx, cx - w / 2 + 70, cx + w / 2 - 70);
  const shape = () => { rr(cx - w / 2, cy - h / 2, w, h, 46); X.moveTo(bx - 34, cy + h / 2 - 2); X.lineTo(tx, ty); X.lineTo(bx + 30, cy + h / 2 - 2); };
  X.save(); X.translate(8, 10); shape(); fs('rgba(0,0,0,0.18)'); X.restore();
  rr(cx - w / 2, cy - h / 2, w, h, 46); st(INK, 12);
  X.beginPath(); X.moveTo(bx - 36, cy + h / 2 - 4); X.lineTo(tx, ty); X.lineTo(bx + 32, cy + h / 2 - 4); X.closePath(); fs('#fff'); st(INK, 7);
  rr(cx - w / 2, cy - h / 2, w, h, 46); fs('#fff');
  X.beginPath(); X.moveTo(bx - 30, cy + h / 2 - 8); X.lineTo(bx + 26, cy + h / 2 - 8); st('#fff', 10);
  draw(); X.restore();
}
function miniGlobe(x, y, r, t) {
  circ(x, y, r); fs('#2a7ee8'); st(INK, 5);
  X.save(); circ(x, y, r); X.clip();
  X.beginPath(); X.ellipse(x - r * 0.3, y - r * 0.35, r * 0.35, r * 0.25, 0.4, 0, TAU); fs('#7be0a0');
  X.beginPath(); X.ellipse(x + r * 0.4, y + r * 0.45, r * 0.3, r * 0.22, -0.3, 0, TAU); fs('#7be0a0');
  X.restore();
  X.setLineDash([8, 6]); X.beginPath(); X.moveTo(x - r - 6, y); X.lineTo(x + r + 6, y); st(RED, 5); X.setLineDash([]);
  drawStorm(x - r * 0.15, y - r * 0.42, r * 0.33, t * 4, 1, 1);
}
function nameTag(s, x, y, col) { pill(s, x, y, { size: 30, bg: col, fg: '#fff', border: INK }); }
function drawStall(t, phase) {
  // wall
  let g = X.createLinearGradient(0, 0, 0, 700); g.addColorStop(0, '#f4bd4d'); g.addColorStop(1, '#e3982f'); X.fillStyle = g; X.fillRect(0, 0, W, 700);
  const pr = rng(3); X.fillStyle = 'rgba(160,90,20,0.12)'; for (let i = 0; i < 9; i++) { rr(pr() * 1800, 120 + pr() * 420, 60 + pr() * 140, 30 + pr() * 60, 20); X.fill(); }
  X.fillStyle = '#c9782a'; X.fillRect(0, 610, W, 90); X.fillStyle = 'rgba(0,0,0,0.12)'; X.fillRect(0, 606, W, 6);
  // shutter door
  rr(110, 130, 330, 480, 8); fs('#2f7d6d'); st(INK, 6);
  for (let y = 160; y < 600; y += 28) { X.beginPath(); X.moveTo(120, y); X.lineTo(430, y); st('rgba(0,0,0,0.25)', 4); }
  // sign
  X.save(); X.translate(960, 455); X.rotate(-0.04);
  rr(-200, -95, 400, 190, 10); fs('#d2a774'); st(INK, 6);
  text('TRÀ ĐÁ', 0, -22, { size: 86, fam: 'Baloo', wt: 800, color: '#6b2f0c' });
  text('hướng dương • thuốc lào', 0, 52, { size: 28, color: '#6b2f0c' });
  X.restore();
  // string lights
  X.beginPath(); for (let x = -20; x <= W + 20; x += 20) { const y = 70 + 55 * (1 - Math.pow((x - 960) / 980, 2)); x === -20 ? X.moveTo(x, y) : X.lineTo(x, y); } st('#3a2a1a', 4);
  for (let i = 0; i < 13; i++) {
    const x = 60 + i * 150, y = 70 + 55 * (1 - Math.pow((x - 960) / 980, 2)) + 16;
    const fl = 0.85 + 0.15 * Math.sin(t * 7 + i * 1.7);
    const gl = X.createRadialGradient(x, y, 2, x, y, 60); gl.addColorStop(0, `rgba(255,230,150,${0.55 * fl})`); gl.addColorStop(1, 'rgba(255,230,150,0)');
    circ(x, y, 60); fs(gl); circ(x, y, 11); fs('#fff1b8'); st(INK, 3);
  }
  // floor
  g = X.createLinearGradient(0, 700, 0, H); g.addColorStop(0, '#b8b1a6'); g.addColorStop(1, '#8c857a'); X.fillStyle = g; X.fillRect(0, 700, W, H - 700);
  X.strokeStyle = 'rgba(0,0,0,0.09)'; X.lineWidth = 3;
  for (const y of [735, 785, 850, 935, 1040]) { X.beginPath(); X.moveTo(0, y); X.lineTo(W, y); X.stroke(); }
  for (let i = -10; i <= 10; i++) { X.beginPath(); X.moveTo(960 + i * 130, 700); X.lineTo(960 + i * 330, H); X.stroke(); }
  X.beginPath(); X.moveTo(0, 700); X.lineTo(W, 700); st(INK, 5);
  // shadows
  X.fillStyle = 'rgba(0,0,0,0.18)';
  for (const [x, w] of [[560, 200], [960, 190], [1360, 200]]) { X.beginPath(); X.ellipse(x, 940, w, 22, 0, 0, TAU); X.fill(); }

  const talk1 = (t >= S('L1') && t <= E('L1') + 0.05) ? env(t) : 0;
  const talk2 = (t >= S('L2') && t <= E('L2') + 0.05) ? env(t) : 0;
  const talk8 = (t >= S('L8') && t <= E('L8') + 0.05) ? env(t) : 0;
  const end8 = E('L8');
  const friend = {
    x: 560, face: 1, shirt: '#3aa76d', pants: '#2f3e5c', hair: 'cap', blinkOff: 400,
    mood: phase === 1 ? 'grin' : 'meh', talk: talk1, arm: phase === 1 ? (t < E('L1') + 0.6 ? 'point' : 'rest') : (t > end8 + 0.15 ? 'facepalm' : 'rest'),
    bob: talk1 * 5 * Math.sin(t * 14), sweat: phase === 2 ? prog(t, S('L8') + 1.0, S('L8') + 2.2) : 0,
    logo: (x, y) => { text('HN', x, y + 8, { size: 58, fam: 'Baloo', wt: 800, color: '#2a7a4f' }); },
  };
  const me = {
    x: 1360, face: -1, shirt: '#5468ff', pants: '#3b3b4f', hair: 'messy', blinkOff: 1500,
    mood: phase === 1 ? 'sad' : 'smug', talk: phase === 1 ? talk2 : talk8, arm: phase === 2 && t < end8 + 0.1 ? 'finger' : 'rest',
    bob: (talk2 + talk8) * 5 * Math.sin(t * 13), lookY: phase === 1 ? 4 : 0,
    tear: phase === 2 ? prog(t, end8 + 0.3, end8 + 1.4) : 0,
    logo: (x, y) => { circ(x, y, 34); st('#fff', 6); X.beginPath(); X.moveTo(x - 10, y - 20); X.lineTo(x + 6, y - 2); X.lineTo(x - 6, y + 4); X.lineTo(x + 10, y + 22); st('#fff', 6); },
  };
  drawPerson(friend, t); drawPerson(me, t);
  // table + tea
  rr(800, 770, 320, 30, 10); fs('#2b6cb0'); st(INK, 6);
  for (const lx of [825, 1075]) { rr(lx, 798, 20, 135, 6); fs('#245a94'); st(INK, 5); }
  for (const gx0 of [890, 1030]) {
    X.beginPath(); X.moveTo(gx0 - 30, 690); X.lineTo(gx0 + 30, 690); X.lineTo(gx0 + 23, 770); X.lineTo(gx0 - 23, 770); X.closePath(); fs('rgba(255,255,255,0.35)');
    X.beginPath(); X.moveTo(gx0 - 28, 708); X.lineTo(gx0 + 28, 708); X.lineTo(gx0 + 23, 770); X.lineTo(gx0 - 23, 770); X.closePath(); fs('rgba(205,120,40,0.85)');
    for (const [dx, dy] of [[-12, 718], [8, 726], [-4, 745]]) { rr(gx0 + dx - 9, dy - 9, 18, 18, 4); fs('rgba(255,255,255,0.65)'); }
    X.beginPath(); X.moveTo(gx0 - 30, 690); X.lineTo(gx0 + 30, 690); X.lineTo(gx0 + 23, 770); X.lineTo(gx0 - 23, 770); X.closePath(); st(INK, 4);
    X.beginPath(); X.moveTo(gx0 - 20, 700); X.lineTo(gx0 - 16, 760); st('rgba(255,255,255,0.7)', 4);
  }
  // name tags
  nameTag('THẰNG BẠN', 560, 1010, '#2a9d62');
  nameTag(phase === 1 ? 'MÀY' : 'TAO', 1360, 1010, '#4a5cf0');

  if (phase === 1) {
    // rain cloud of sadness
    const ca = 1 - prog(t, S('L2') - 0.2, S('L2') + 0.1);
    if (ca > 0) {
      X.save(); X.globalAlpha = ca; const cx = 1350, cy = 300 + Math.sin(t * 3) * 6;
      X.strokeStyle = '#7fb6ff'; X.lineWidth = 5; X.lineCap = 'round';
      for (let i = 0; i < 7; i++) { const x = cx - 75 + i * 25, ph = ((t * 2.2 + i * 0.37) % 1); const y = cy + 40 + ph * 70; X.globalAlpha = ca * (1 - ph); X.beginPath(); X.moveTo(x, y); X.lineTo(x - 4, y + 16); X.stroke(); }
      X.globalAlpha = ca;
      X.beginPath(); X.arc(cx - 60, cy + 10, 38, 0, TAU); X.arc(cx, cy - 15, 52, 0, TAU); X.arc(cx + 60, cy + 10, 40, 0, TAU); fs('#7d8597');
      rr(cx - 98, cy + 5, 196, 45, 22); fs('#7d8597');
      X.restore();
      // broken heart
      const hx = 1200, hy = 330 + Math.sin(t * 4) * 5; X.save(); X.globalAlpha = ca * prog(t, 0.6, 1.0); X.translate(hx, hy); X.scale(1.1, 1.1);
      for (const s of [-1, 1]) { X.save(); X.translate(s * 7, 0); X.rotate(s * 0.15); X.beginPath(); X.moveTo(0, 30); X.bezierCurveTo(s * -0, 30, s * 45, 0, s * 38, -18); X.bezierCurveTo(s * 30, -38, s * 6, -36, 0, -18); X.lineTo(s * 8, -4); X.lineTo(s * -4, 8); X.lineTo(s * 6, 18); X.closePath(); fs(PINK); st(INK, 4); X.restore(); }
      X.restore();
    }
    const b1 = easeBack(prog(t, S('L1') + 0.05, S('L1') + 0.4));
    bubble(560, 200, 720, 200, 610, 362, b1, () => {
      richLine([['Đố mày vượt qua nỗi đau', INK]], 560, 160, 50);
      richLine([['nhớ ', INK], ['người yêu cũ!', PINK]], 560, 232, 50);
    });
    const b2 = easeBack(prog(t, S('L2') + 0.02, S('L2') + 0.37));
    bubble(1380, 200, 840, 200, 1300, 362, b2, () => {
      richLine([['Còn khó hơn bão thổi', INK]], 1300, 160, 50);
      richLine([['qua ', INK], ['xích đạo!', '#e0233f']], 1300, 232, 50);
      miniGlobe(1700, 200, 62, t);
    });
  } else {
    const b3 = easeBack(prog(t, S('L8') + 0.0, S('L8') + 0.35));
    bubble(1110, 190, 1220, 220, 1300, 365, b3, () => {
      richLine([['Khi nào ', INK], ['bão thổi qua xích đạo', '#e0233f']], 1110, 148, 58);
      richLine([['thì tao quên ', INK], ['người yêu cũ.', PINK]], 1110, 230, 58);
    });
    const b4 = easeBack(prog(t, end8 + 0.25, end8 + 0.55));
    bubble(360, 330, 200, 110, 470, 395, b4, () => { richLine([['...', INK]], 360, 318, 70, 'Baloo'); });
  }
}

// ---------------------------------------------------------------- space scene
function drawSpaceBG(t) {
  const g = X.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#0a1433'); g.addColorStop(1, '#1b1046'); X.fillStyle = g; X.fillRect(0, 0, W, H);
  const n = X.createRadialGradient(1500, 250, 10, 1500, 250, 700); n.addColorStop(0, 'rgba(120,80,220,0.25)'); n.addColorStop(1, 'rgba(120,80,220,0)'); X.fillStyle = n; X.fillRect(0, 0, W, H);
  for (const s of STARS) { X.globalAlpha = 0.45 + 0.55 * Math.abs(Math.sin(t * s.f + s.p)); circ(s.x, s.y, s.s); fs('#fff'); }
  X.globalAlpha = 1;
}
const TITLES = [['L3', 'VÌ SAO BÃO KHÔNG QUA ĐƯỢC XÍCH ĐẠO?'], ['L4', 'BÍ MẬT: LỰC CORIOLIS'], ['L5', 'HAI BÁN CẦU – HAI CHIỀU XOÁY'], ['L6', 'CÀNG GẦN XÍCH ĐẠO, LỰC CÀNG YẾU'], ['L7', 'QUA XÍCH ĐẠO = PHẢI ĐẢO CHIỀU']];
function drawTitle(t) {
  for (let i = 0; i < TITLES.length; i++) {
    const a = i === 0 ? T_IRIS1 + 0.2 : S(TITLES[i][0]) - 0.1, b = i < TITLES.length - 1 ? S(TITLES[i + 1][0]) - 0.1 : 99;
    if (t < a || t > b) continue;
    const k = easeOut(prog(t, a, a + 0.35)), out = prog(t, b - 0.12, b);
    X.save(); X.globalAlpha = k * (1 - out); X.translate(960, 112 - (1 - k) * 40);
    text(TITLES[i][1], 0, 0, { size: 68, fam: 'Baloo', wt: 800, color: YEL, stroke: '#10142b', sw: 12 });
    X.restore();
  }
}
const SUBS = {
  L3: 'Mà công nhận, bão gần như chẳng bao giờ vượt được xích đạo. Vì sao?',
  L4: 'Bão xoáy được là nhờ lực Coriolis, sinh ra do Trái Đất tự quay.',
  L5: 'Ở Bắc bán cầu, bão xoáy ngược chiều kim đồng hồ. Nam bán cầu thì xoáy thuận.',
  L6: 'Càng gần xích đạo, lực này càng yếu, đến xích đạo thì gần như bằng không.',
  L7: 'Bão mất lực xoáy, tự tan. Muốn sang bên kia, nó còn phải đảo chiều quay. Gần như không tưởng.',
};
const SUBCHUNKS = (() => {
  const out = [];
  for (const id in SUBS) {
    let parts = SUBS[id].match(/[^.?]+[.?]?/g).map(s => s.trim()).filter(Boolean);
    const merged = []; parts.forEach(p => { if (merged.length && (merged[merged.length - 1].length + p.length < 26)) merged[merged.length - 1] += ' ' + p; else merged.push(p); });
    const tot = merged.reduce((a, s) => a + s.length, 0); let acc = 0;
    merged.forEach(s => { const a = S(id) + (E(id) - S(id)) * acc / tot; acc += s.length; const b = S(id) + (E(id) - S(id)) * acc / tot; out.push({ s, a: a - 0.08, b: b + 0.05 }); });
  }
  return out;
})();
function drawSubs(t) {
  const c = SUBCHUNKS.find(c => t >= c.a && t < c.b); if (!c) return;
  text(c.s, 960, 1000, { size: 50, color: '#fff', stroke: 'rgba(10,14,35,0.95)', sw: 12 });
}
function stormAngleNear(t0, t1, latFn, base) { let a = 0; const dt = 1 / 60; for (let tt = t0; tt < t1; tt += dt) a += dt * base * (0.12 + Math.abs(Math.sin(latFn(tt) * D2R)) * 1.9); return a; }

function drawSpace(t) {
  drawSpaceBG(t);
  const g = globeState(t);
  // L4 earth axis behind globe
  const axA = fadeWin(t, at('L4', 0.45), S('L5') + 0.2, 0.3);
  if (axA > 0) { X.save(); X.globalAlpha = axA; X.setLineDash([14, 10]); X.beginPath(); X.moveTo(g.cx, g.cy - g.R - 70); X.lineTo(g.cx, g.cy + g.R + 50); st('rgba(255,255,255,0.7)', 4); X.setLineDash([]); X.restore(); }
  drawGlobe(g, t);
  // hemisphere tints (L5)
  const tn = fadeWin(t, S('L5'), S('L6') + 0.2, 0.4), ts = fadeWin(t, at('L5', 0.58), S('L6') + 0.2, 0.4);
  if (tn > 0 || ts > 0) {
    X.save(); circ(g.cx, g.cy, g.R); X.clip();
    X.globalAlpha = tn * 0.16; X.fillStyle = YEL; X.fillRect(g.cx - g.R, g.cy - g.R, 2 * g.R, g.R);
    X.globalAlpha = ts * 0.16; X.fillStyle = CYAN; X.fillRect(g.cx - g.R, g.cy, 2 * g.R, g.R);
    X.restore();
  }
  drawEquator(g, t, 1);
  if (axA > 0) {
    X.save(); X.globalAlpha = axA; const ex = g.cx, ey = g.cy - g.R * 0.86, rx = g.R * 0.62, ry = g.R * 0.13;
    X.beginPath(); X.ellipse(ex, ey, rx, ry, 0, Math.PI * 0.92, Math.PI * 0.1, true); st(YEL, 8);
    const a1 = Math.PI * 0.1; arrowHead(ex + rx * Math.cos(a1), ey + ry * Math.sin(a1), rx * Math.sin(a1), -ry * Math.cos(a1), 20, YEL);
    text('Trái Đất tự quay', ex + rx + 20, ey - 40, { size: 34, align: 'left', color: '#fff', stroke: '#10142b', sw: 8 });
    X.restore();
  }

  // ---- L3: storm runs at the equator and bounces back
  {
    const a = fadeWin(t, T_IRIS1 + 0.15, S('L4') + 0.25, 0.3);
    if (a > 0) {
      const tb = at('L3', 0.5);
      let lat = t < tb ? lerp(32, 5, easeIO(prog(t, T_IRIS1 + 0.2, tb))) : 5 + 11 * easeOut(prog(t, tb, tb + 0.6));
      const shake = t > tb ? Math.sin(t * 60) * 8 * (1 - prog(t, tb, tb + 0.5)) : 0;
      const x = g.cx - 70 + shake, y = gy(g, lat);
      drawStorm(x, y, 66, t * 3.2, 1, a);
      const ba = 1 - prog(t, tb, tb + 0.45);
      if (t >= tb && ba > 0) {
        X.save(); X.globalAlpha = ba; X.translate(x, g.cy); X.lineCap = 'round';
        for (let i = 0; i < 10; i++) { const an = i * TAU / 10, r0 = 30 + 40 * (1 - ba), r1 = r0 + 40; X.beginPath(); X.moveTo(Math.cos(an) * r0, Math.sin(an) * r0); X.lineTo(Math.cos(an) * r1, Math.sin(an) * r1); st(YEL, 7); }
        text('BỊ CHẶN!', 0, 80, { size: 42, fam: 'Baloo', wt: 800, color: YEL, stroke: '#10142b', sw: 10 });
        X.restore();
      }
      const q = easeBack(prog(t, at('L3', 0.8), at('L3', 0.8) + 0.4));
      if (q > 0) { X.save(); X.globalAlpha = a; X.translate(g.cx + g.R + 170, g.cy - 150); X.rotate(0.12 * Math.sin(t * 5)); X.scale(q, q); text('?', 0, 0, { size: 230, fam: 'Baloo', wt: 800, color: YEL, stroke: '#10142b', sw: 14 }); X.restore(); }
    }
  }
  // ---- L4: Coriolis zoom panel
  {
    const a = fadeWin(t, S('L4') + 0.15, S('L5') + 0.15, 0.35);
    if (a > 0) {
      X.save(); X.globalAlpha = a;
      const px = 1450, py = 545, pr = 250, mx = g.cx + 60, my = gy(g, 26);
      X.setLineDash([10, 8]); X.beginPath(); X.moveTo(mx, my - 30); X.lineTo(px - 70, py - pr + 10); X.moveTo(mx, my + 30); X.lineTo(px - 70, py + pr - 10); st('rgba(255,255,255,0.45)', 3); X.setLineDash([]);
      circ(mx, my, 32); st(YEL, 5);
      circ(px, py, pr); const pg = X.createRadialGradient(px, py, 10, px, py, pr); pg.addColorStop(0, '#2a7ee8'); pg.addColorStop(1, '#123f8f'); fs(pg); st('#fff', 6);
      X.save(); circ(px, py, pr - 3); X.clip();
      const p = prog(t, at('L4', 0.04), at('L4', 0.42)), spin = -Math.max(0, t - at('L4', 0.42)) * 0.9;
      for (let k = 0; k < 4; k++) {
        const a0 = k * Math.PI / 2 + Math.PI / 4 + spin; let last = null, prev = null;
        X.beginPath();
        for (let s = 0; s <= p + 1e-6; s += 0.02) { const r = 225 * (1 - s * 0.72), an = a0 - 1.5 * Math.pow(s, 1.25); const q = [px + r * Math.cos(an), py + r * Math.sin(an)]; s === 0 ? X.moveTo(q[0], q[1]) : X.lineTo(q[0], q[1]); prev = last; last = q; }
        X.lineCap = 'round'; st('#fff', 12);
        if (last && prev) arrowHead(last[0], last[1], last[0] - prev[0], last[1] - prev[1], 22, '#fff');
      }
      const sa = prog(t, at('L4', 0.36), at('L4', 0.6));
      drawStorm(px, py, 85 * (0.6 + 0.4 * sa), t * 3, 1, sa);
      if (sa < 0.5) text('ÁP THẤP', px, py, { size: 34, color: '#fff', stroke: '#10142b', sw: 7 });
      X.restore();
      text('Gió lao vào tâm bị bẻ lệch, cuộn thành xoáy', px, py + pr + 48, { size: 32, color: '#fff', stroke: '#10142b', sw: 8 });
      X.restore();
    }
  }
  // ---- L5: two hemispheres, two spin directions (+ storm N travels through L6, dissolves in L7)
  const latN = tt => tt < at('L6', 0.08) ? 30 : lerp(30, 4, easeIO(prog(tt, at('L6', 0.08), at('L6', 0.85))));
  {
    const aN = Math.min(easeOut(prog(t, S('L5') - 0.05, S('L5') + 0.35)), 1 - prog(t, at('L7', 0.3), at('L7', 0.34)));
    if (aN > 0 && t < at('L7', 0.34)) {
      const lat = latN(t), x = g.cx + 40, y = gy(g, lat);
      const ang = stormAngleNear(S('L5') - 0.05, t, latN, 3.2);
      const d = prog(t, at('L7', 0.02), at('L7', 0.27));
      const sc = easeBack(prog(t, S('L5') - 0.05, S('L5') + 0.35));
      drawStorm(x, y, 62 * sc * lerp(1, 0.82, prog(t, at('L6', 0.1), at('L6', 0.85))), ang, 1, aN, { dissolve: d });
      const arA = aN * (1 - prog(t, S('L6') - 0.1, S('L6') + 0.2));
      if (arA > 0) { X.save(); X.globalAlpha = arA; rotArrow(x, y, 92, 1, -t * 2.2, YEL, 7); X.restore(); }
      const tanA = fadeWin(t, at('L7', 0.06), at('L7', 0.3), 0.15);
      if (tanA > 0) { X.save(); X.globalAlpha = tanA; text('mất xoáy, tan dần...', x + 120, y - 70, { size: 38, align: 'left', color: '#fff', stroke: '#10142b', sw: 8 }); X.restore(); }
    }
    const aS = fadeWin(t, at('L5', 0.57), S('L6') + 0.25, 0.35);
    if (aS > 0) { const x = g.cx - 20, y = gy(g, -30); drawStorm(x, y, 62 * easeBack(prog(t, at('L5', 0.57), at('L5', 0.57) + 0.35)), -t * 3.2, -1, aS); X.save(); X.globalAlpha = aS; rotArrow(x, y, 92, -1, t * 2.2, CYAN, 7); X.restore(); }
    // labels
    const lab = (a, y, head, sub, dir, col, sx, sy) => {
      if (a <= 0) return; X.save(); X.globalAlpha = a; const ox = (1 - easeOut(a)) * 60;
      X.setLineDash([8, 8]); X.beginPath(); X.moveTo(sx, sy); X.lineTo(1140 + ox, y); st('rgba(255,255,255,0.5)', 3); X.setLineDash([]);
      clock(1215 + ox, y, 48, dir, t, col);
      text(head, 1300 + ox, y - 30, { size: 46, fam: 'Baloo', wt: 800, align: 'left', color: col, stroke: '#10142b', sw: 9 });
      text(sub, 1300 + ox, y + 26, { size: 36, align: 'left', color: '#fff', stroke: '#10142b', sw: 8 });
      X.restore();
    };
    const lA = fadeWin(t, S('L5') + 0.1, S('L6') + 0.1, 0.35), lB = fadeWin(t, at('L5', 0.6), S('L6') + 0.1, 0.35);
    lab(lA, gy(g, 30), 'BẮC BÁN CẦU', 'xoáy NGƯỢC chiều kim đồng hồ', 1, YEL, g.cx + 140, gy(g, 30));
    lab(lB, gy(g, -30), 'NAM BÁN CẦU', 'xoáy THUẬN chiều kim đồng hồ', -1, CYAN, g.cx + 80, gy(g, -30));
  }
  // ---- L6: Coriolis strength by latitude
  {
    const a = fadeWin(t, S('L6') - 0.05, S('L7') + 0.2, 0.3);
    if (a > 0) {
      X.save(); X.globalAlpha = a;
      const x0 = g.cx + g.R + 50, maxL = 620;
      text('Độ mạnh lực Coriolis theo vĩ độ', x0, 200, { size: 34, align: 'left', color: '#fff', stroke: '#10142b', sw: 8 });
      const lats = [75, 60, 45, 30, 15, 0, -15, -30, -45, -60, -75];
      lats.forEach(la => {
        const y = gy(g, la), v = Math.abs(Math.sin(la * D2R));
        const delay = (1 - v) * 0.45, gp = easeOut(prog(t, at('L6', 0.02 + delay), at('L6', 0.2 + delay)));
        X.setLineDash([4, 8]); X.beginPath(); X.moveTo(g.cx + g.R * Math.cos(la * D2R) + 6, y); X.lineTo(x0 - 6, y); st('rgba(255,255,255,0.25)', 2); X.setLineDash([]);
        if (la !== 0) {
          const L = maxL * v * gp, col = `rgb(255,${Math.round(lerp(210, 120, v))},${Math.round(lerp(63, 61, v))})`;
          rr(x0, y - 11, Math.max(L, 1), 22, 11); fs(col); st('rgba(16,20,43,0.9)', 3);
          if (gp > 0.9 && Math.abs(la) >= 60) { font(24); text(`${Math.abs(la)}°`, x0 + L + 14, y, { size: 24, align: 'left', color: '#fff' }); }
        }
      });
      const zp = easeBack(prog(t, at('L6', 0.62), at('L6', 0.62) + 0.35));
      if (zp > 0) { X.save(); X.translate(x0 + 90, g.cy); X.scale(zp, zp); pill('≈ 0', 0, 0, { size: 40, bg: RED, border: '#fff' }); X.restore(); }
      X.restore();
    }
  }
  // ---- L7: crossing requires reversing spin -> nearly impossible
  {
    const a = fadeWin(t, at('L7', 0.28), T_IRIS2 + 0.6, 0.3);
    if (a > 0) {
      X.save(); X.globalAlpha = a;
      const x1 = g.cx - 40, y1 = gy(g, 24), x2 = g.cx + 40, y2 = gy(g, -24);
      drawStorm(x1, y1, 56, t * 3.2, 1, 1); rotArrow(x1, y1, 84, 1, -t * 2.2, YEL, 6);
      const p = easeIO(prog(t, at('L7', 0.32), at('L7', 0.52)));
      if (p > 0) {
        X.setLineDash([16, 12]); X.beginPath(); const N = 30; let last, prev;
        for (let i = 0; i <= N * p; i++) { const s = i / N; const q = [lerp(x1 + 70, x2 + 70, s) + Math.sin(s * Math.PI) * 120, lerp(y1, y2, s)]; i ? X.lineTo(q[0], q[1]) : X.moveTo(q[0], q[1]); prev = last; last = q; }
        st('#fff', 7); X.setLineDash([]);
        if (last && prev) arrowHead(last[0], last[1], last[0] - prev[0], last[1] - prev[1], 22, '#fff');
      }
      const ga = prog(t, at('L7', 0.48), at('L7', 0.6));
      if (ga > 0) { drawStorm(x2, y2, 56, -t * 3.2, -1, ga * 0.8, { ghost: true }); X.save(); X.globalAlpha = ga; rotArrow(x2, y2, 84, -1, t * 2.2, CYAN, 6); X.restore(); }
      const la = easeOut(prog(t, at('L7', 0.3), at('L7', 0.42)));
      if (la > 0) {
        X.save(); X.globalAlpha = la; const bx = 1150 + (1 - la) * 50;
        text('Muốn sang Nam bán cầu:', bx, 330, { size: 40, align: 'left', color: '#fff', stroke: '#10142b', sw: 8 });
        clock(bx + 70, 470, 52, 1, t, YEL);
        const fa = prog(t, at('L7', 0.48), at('L7', 0.58));
        X.globalAlpha = la * fa; X.beginPath(); X.moveTo(bx + 160, 470); X.lineTo(bx + 250, 470); st('#fff', 8); arrowHead(bx + 262, 470, 1, 0, 22, '#fff');
        clock(bx + 360, 470, 52, -1, t, CYAN);
        text('phải ĐẢO CHIỀU quay!', bx, 590, { size: 50, fam: 'Baloo', wt: 800, align: 'left', color: YEL, stroke: '#10142b', sw: 10 });
        X.restore();
      }
      const sp = prog(t, at('L7', 0.74), at('L7', 0.74) + 0.3);
      if (sp > 0) {
        const k = easeOut(sp);
        X.save(); X.translate(g.cx + 112, g.cy); X.scale(2 - k, 2 - k); X.globalAlpha = k; X.lineCap = 'round';
        X.beginPath(); X.moveTo(-42, -42); X.lineTo(42, 42); X.moveTo(42, -42); X.lineTo(-42, 42); st('#10142b', 26); st(RED, 16); X.restore();
        X.save(); X.translate(1480, 770); X.rotate(-0.09); X.scale(2.2 - 1.2 * k, 2.2 - 1.2 * k); X.globalAlpha = k;
        rr(-330, -62, 660, 124, 18); fs('rgba(255,59,92,0.15)'); st(RED, 9);
        text('GẦN NHƯ KHÔNG TƯỞNG!', 0, 6, { size: 60, fam: 'Baloo', wt: 800, color: RED, stroke: '#fff', sw: 6 });
        X.restore();
      }
      X.restore();
    }
  }
  drawTitle(t);
  drawSubs(t);
}

// ---------------------------------------------------------------- compose
function zoomStall(t, phase) {
  const s = phase === 1 ? 1 + 0.035 * easeIO(prog(t, 0, T_IRIS1 + IRIS_D)) : 1 + 0.035 * easeIO(prog(t, T_IRIS2, 30));
  X.save(); X.translate(960, 560); X.scale(s, s); X.translate(-960, -560); drawStall(t, phase); X.restore(); return s;
}
function iris(cx, cy, k, drawInner) {
  const r = 2300 * Math.pow(k, 1.6);
  X.save(); circ(cx, cy, r); X.clip(); drawInner(); X.restore();
  circ(cx, cy, r); st('#fff', 10); circ(cx, cy, r + 8); st(INK, 6);
}
function render(t) {
  X.setTransform(1, 0, 0, 1, 0, 0); X.globalAlpha = 1; X.setLineDash([]);
  if (t < T_IRIS1) zoomStall(t, 1);
  else if (t < T_IRIS1 + IRIS_D) {
    const s = zoomStall(t, 1); const cx = 960 + (1700 - 960) * s, cy = 560 + (200 - 560) * s;
    iris(cx, cy, easeIO(prog(t, T_IRIS1, T_IRIS1 + IRIS_D)), () => drawSpace(t));
  } else if (t < T_IRIS2) drawSpace(t);
  else if (t < T_IRIS2 + IRIS_D) { drawSpace(t); iris(1370, 470, easeIO(prog(t, T_IRIS2, T_IRIS2 + IRIS_D)), () => zoomStall(t, 2)); }
  else zoomStall(t, 2);
  const fin = Math.max(1 - prog(t, 0, 0.15), prog(t, 29.65, 30));
  if (fin > 0) { X.globalAlpha = fin; X.fillStyle = '#000'; X.fillRect(0, 0, W, H); X.globalAlpha = 1; }
}
window.render = render;
window.ready = document.fonts.load('900 40px Nunito').then(() => document.fonts.load('800 40px Nunito')).then(() => document.fonts.load('800 40px Baloo')).then(() => document.fonts.ready).then(() => true);
