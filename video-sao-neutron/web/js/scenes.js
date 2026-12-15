// Đạo diễn hình ảnh: 5 cảnh + chuyển cảnh liền mạch.
//   Cảnh 1: sao siêu khổng lồ đỏ → siêu tân tinh → lõi sụp đổ → sao neutron (máy quay lao vào lõi)
//   1 → 2 : sao neutron bay lên đĩa cân, Mặt Trời rơi xuống đĩa bên kia
//   Cảnh 2: cân nghiêng về phía sao neutron → sao phóng to sau đường chân trời thành phố, thước 20 km
//   2 → 3 : vạch quét biến khung hình thành bản vẽ khoa học
//   Cảnh 3: nguyên tử bị ép, electron + proton → neutron → khối "viên đường" nặng 1 tỷ tấn
//   3 → 4 : zoom xuyên vào khối vật chất → sao xung
//   Cảnh 4: sao xung quay, chùm sóng quét như hải đăng, nhịp tín hiệu, từ trường cực mạnh
//   4 → 5 : chớp sáng của chùm tia
//   Cảnh 5: hai sao neutron xoắn ốc (sóng hấp dẫn) → va chạm (kilonova) → vàng, bạch kim → nhẫn vàng
import {
  W, H, TAU, clamp, lerp, smooth, easeInOutCubic, easeOutCubic, easeInCubic, easeOutExpo,
  easeInQuad, easeOutBack, noise1, mulberry32, makeCanvas, rgba, glowSprite, roundRect, window01,
} from "./util.js";
import { activeChunk } from "./timeline.js";
import { Sky } from "./starfield.js";
import { drawNS, drawField, drawBeams, beamFlash } from "./neutronstar.js";
import { drawHeadline, drawSubtitle, drawLabel, FONT } from "./text.js";
import { C, S, spinPhase, PULSES, binary, BIN } from "./cues.js";

const sky = new Sky(7);
const FULL = { vx: 0, vy: 0, vw: W, vh: H };
const mkCam = (x, y, zoom, rot = 0, ax = W / 2, ay = H / 2) => ({ x, y, zoom, rot, ax, ay, ...FULL });
const w2s = (c, wx, wy) => {
  const dx = (wx - c.x) * c.zoom, dy = (wy - c.y) * c.zoom;
  const co = Math.cos(c.rot), si = Math.sin(c.rot);
  return [c.ax + dx * co - dy * si, c.ay + dx * si + dy * co];
};
const logLerp = (a, b, k) => Math.exp(lerp(Math.log(a), Math.log(b), k));
const gauss = (t, t0, w) => Math.exp(-Math.pow((t - t0) / w, 2));
const font = (w, s) => `${w} ${s}px ${FONT}`;

const SPR = {
  white: glowSprite(64, "rgba(255,255,255,1)", 0.1),
  warm: glowSprite(64, "rgba(255,150,70,1)", 0.0),
  pink: glowSprite(64, "rgba(255,90,170,1)", 0.0),
  cyan: glowSprite(64, "rgba(110,210,255,1)", 0.0),
  violet: glowSprite(64, "rgba(150,90,255,1)", 0.0),
  gold: glowSprite(64, "rgba(255,205,90,1)", 0.08),
  red: glowSprite(64, "rgba(255,70,40,1)", 0.0),
};
/** đốm sáng mềm; độ trong suốt nhân với globalAlpha hiện tại rồi trả lại như cũ */
function sprite(ctx, s, x, y, r, a) {
  if (a <= 0.005 || r <= 0.3) return;
  const pa = ctx.globalAlpha;
  ctx.globalAlpha = pa * Math.min(1, a);
  ctx.drawImage(s, x - r, y - r, r * 2, r * 2);
  ctx.globalAlpha = pa;
}

/** mũi tên có viền tối */
function arrow(ctx, x0, y0, x1, y1, w, col, a = 1) {
  if (a <= 0.01) return;
  const len = Math.hypot(x1 - x0, y1 - y0);
  if (len < 2) return;
  const ang = Math.atan2(y1 - y0, x1 - x0);
  const hw = w * 1.9, hl = Math.min(len * 0.6, w * 2.3);
  ctx.save();
  ctx.globalAlpha = a;
  ctx.translate(x0, y0);
  ctx.rotate(ang);
  ctx.beginPath();
  ctx.moveTo(0, -w / 2); ctx.lineTo(len - hl, -w / 2); ctx.lineTo(len - hl, -hw); ctx.lineTo(len, 0);
  ctx.lineTo(len - hl, hw); ctx.lineTo(len - hl, w / 2); ctx.lineTo(0, w / 2); ctx.closePath();
  ctx.lineJoin = "round";
  ctx.lineWidth = 7; ctx.strokeStyle = "rgba(3,6,20,0.9)"; ctx.stroke();
  const g = ctx.createLinearGradient(0, 0, len, 0);
  g.addColorStop(0, rgba(col[0], col[1], col[2], 0.35)); g.addColorStop(1, rgba(col[0], col[1], col[2], 1));
  ctx.fillStyle = g;
  ctx.shadowColor = rgba(col[0], col[1], col[2], 0.9); ctx.shadowBlur = 16;
  ctx.fill();
  ctx.restore();
}

/** nhãn dạng viên thuốc */
function pill(ctx, text, x, y, o = {}) {
  const { size = 40, fg = "#ffffff", bg = "rgba(6,12,34,0.82)", border = "rgba(120,210,255,0.9)", alpha = 1, scale = 1, weight = 800, glow = null } = o;
  if (alpha <= 0.01) return;
  text = text.normalize("NFC");
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.font = font(weight, size);
  const w = ctx.measureText(text).width + size * 1.1, h = size * 1.55;
  roundRect(ctx, -w / 2, -h / 2, w, h, h / 2);
  ctx.fillStyle = bg; ctx.fill();
  ctx.lineWidth = 3; ctx.strokeStyle = border; ctx.stroke();
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = size * 0.6; }
  ctx.fillStyle = fg;
  ctx.fillText(text, 0, size * 0.04);
  ctx.restore();
}

function fullFlash(ctx, a, col = [255, 250, 235]) {
  if (a <= 0.003) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.fillStyle = rgba(col[0], col[1], col[2], Math.min(1, a));
  ctx.fillRect(0, 0, W, H);
  ctx.restore();
}

// =====================================================================
// CẢNH 1: sao siêu khổng lồ → siêu tân tinh → sao neutron
// =====================================================================
const SG_R = 330; // bán kính sao khổng lồ (đơn vị thế giới)
const HOOK_AY = 880;
const rH = mulberry32(31);
const pick = (arr) => arr[Math.floor(rH() * arr.length)];
const EJ_COLS = [[255, 150, 70], [255, 90, 150], [110, 215, 255], [255, 225, 160], [170, 110, 255], [255, 110, 60]];
const SHELL = Array.from({ length: 240 }, () => ({ th: rH() * TAU, v: 0.65 + rH() * 0.7, len: 0.1 + rH() * 0.3, col: pick(EJ_COLS), w: 1.5 + rH() * 3.5, curl: (rH() - 0.5) * 0.3 }));
const WISPS = Array.from({ length: 80 }, () => ({ th: rH() * TAU, v: 0.1 + rH() * 0.32, len: 0.3 + rH() * 0.5, bend: (rH() - 0.5) * 1.4, col: pick(EJ_COLS), w: 2 + rH() * 4 }));
const SPARKS = Array.from({ length: 150 }, () => ({ th: rH() * TAU, v: 500 + rH() * 1500, s: 3 + rH() * 7 }));
const CELLS = Array.from({ length: 48 }, () => ({ th: rH() * TAU, rf: Math.sqrt(rH()) * 0.92, s: 0.09 + rH() * 0.17, ph: rH() * 10, dark: rH() < 0.45 }));
const BLOBS = Array.from({ length: 40 }, () => ({ th: rH() * TAU, v: 0.12 + rH() * 0.7, s: 70 + rH() * 170, col: pick(["warm", "pink", "cyan", "violet", "red"]), a: 0.07 + rH() * 0.12 }));

function camHook(t) {
  const zPush = lerp(0.9, 1.0, smooth(t / C.boom));
  const kC = easeInOutCubic((t - C.collapseA + 0.1) / (C.collapseB - C.collapseA + 0.5));
  const zoom = zPush * logLerp(1, 3.3, kC) * (1 + 0.05 * smooth((t - C.collapseB) / 2.5));
  const e = t - C.boom;
  const shake = e > 0 ? 18 * Math.exp(-e / 0.45) : 3 * smooth((t - C.boom + 0.7) / 0.7);
  return mkCam(noise1(t * 13) * shake / zoom, noise1(t * 13 + 5) * shake / zoom, zoom, 0.025 * Math.sin(t * 0.4), W / 2, HOOK_AY);
}

const coreR = (t) => {
  const k = clamp((t - C.collapseA) / (C.collapseB - C.collapseA));
  return lerp(120, 18, 0.8 * easeInCubic(k) + 0.2 * k);
};

function drawGiant(ctx, x, y, r, t, a, heat) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.globalCompositeOperation = "lighter";
  let g = ctx.createRadialGradient(x, y, r * 0.8, x, y, r * 1.9);
  g.addColorStop(0, rgba(255, 110 + 80 * heat, 40 + 60 * heat, 0.5));
  g.addColorStop(0.4, rgba(255, 70, 20, 0.16));
  g.addColorStop(1, "rgba(255,40,10,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r * 1.9, 0, TAU); ctx.fill();
  ctx.globalCompositeOperation = "source-over";
  g = ctx.createRadialGradient(x - r * 0.25, y - r * 0.25, r * 0.05, x, y, r);
  g.addColorStop(0, rgba(255, 215 + 40 * heat, 140 + 110 * heat, 1));
  g.addColorStop(0.5, rgba(255, 135 + 60 * heat, 50 + 60 * heat, 1));
  g.addColorStop(0.86, rgba(205, 58, 22, 1));
  g.addColorStop(1, rgba(120, 22, 10, 1));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
  // tế bào đối lưu sôi sục trên bề mặt
  ctx.save();
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.clip();
  for (const c of CELLS) {
    const th = c.th + noise1(t * 0.4 + c.ph) * 0.2;
    const cx = x + Math.cos(th) * c.rf * r, cy = y + Math.sin(th) * c.rf * r;
    const s = c.s * r * (1 + 0.3 * noise1(t * 1.6 + c.ph * 3));
    const edge = Math.sqrt(Math.max(0, 1 - c.rf * c.rf));
    const gg = ctx.createRadialGradient(cx, cy, 0, cx, cy, s);
    if (c.dark) { gg.addColorStop(0, "rgba(100,15,5,0.38)"); gg.addColorStop(1, "rgba(100,15,5,0)"); }
    else { gg.addColorStop(0, rgba(255, 225, 160, 0.4 * edge)); gg.addColorStop(1, "rgba(255,200,120,0)"); }
    ctx.fillStyle = gg;
    ctx.fillRect(cx - s, cy - s, 2 * s, 2 * s);
  }
  // lõi nóng dần lên ngay trước khi nổ
  if (heat > 0.01) {
    ctx.globalCompositeOperation = "lighter";
    const hg = ctx.createRadialGradient(x, y, 0, x, y, r * 0.6);
    hg.addColorStop(0, rgba(255, 255, 230, 0.9 * heat));
    hg.addColorStop(1, "rgba(255,200,120,0)");
    ctx.fillStyle = hg;
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  ctx.restore();
  ctx.restore();
}

function drawCore(ctx, x, y, r, t, a, blue) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.globalCompositeOperation = "lighter";
  let g = ctx.createRadialGradient(x, y, r * 0.5, x, y, r * 3);
  g.addColorStop(0, rgba(lerp(255, 160, blue), lerp(220, 210, blue), lerp(150, 255, blue), 0.6));
  g.addColorStop(1, "rgba(255,160,60,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r * 3, 0, TAU); ctx.fill();
  ctx.globalCompositeOperation = "source-over";
  g = ctx.createRadialGradient(x - r * 0.2, y - r * 0.25, 0, x, y, r);
  g.addColorStop(0, "#ffffff");
  g.addColorStop(0.6, rgba(lerp(255, 200, blue), lerp(236, 228, blue), lerp(170, 255, blue), 1));
  g.addColorStop(1, rgba(lerp(255, 90, blue), lerp(160, 140, blue), lerp(60, 240, blue), 1));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r * (1 + 0.03 * Math.sin(t * 40)), 0, TAU); ctx.fill();
  ctx.restore();
}

function drawEjecta(ctx, c, t, amount = 1) {
  const e = t - C.boom;
  if (e <= 0 || amount <= 0.01) return;
  const [ox, oy] = w2s(c, 0, 0);
  const z = c.zoom;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  // mây tinh vân
  for (const b of BLOBS) {
    const r = SG_R * 0.3 + b.v * SG_R * 2.0 * easeOutCubic(e / 2.2) + b.v * 40 * e;
    const s = b.s * z * (0.6 + 0.6 * easeOutCubic(e / 2));
    sprite(ctx, SPR[b.col], ox + Math.cos(b.th) * r * z, oy + Math.sin(b.th) * r * z, s, b.a * smooth(e / 0.3) * (1 - 0.5 * smooth((e - 1.5) / 2)) * amount);
  }
  // sợi vật chất bắn ra (lớp vỏ ngoài)
  const fade = (1 - 0.7 * smooth((e - 0.6) / 2.2)) * amount;
  for (const f of SHELL) {
    const r = SG_R * (0.35 + f.v * 3.0 * easeOutCubic(e / 2.4)) + f.v * e * 140;
    const r0 = r * (1 - f.len * smooth(e / 0.4));
    const th1 = f.th + f.curl * Math.min(1, e);
    const x0 = ox + Math.cos(f.th) * r0 * z, y0 = oy + Math.sin(f.th) * r0 * z;
    const x1 = ox + Math.cos(th1) * r * z, y1 = oy + Math.sin(th1) * r * z;
    if ((x0 < -60 && x1 < -60) || (x0 > W + 60 && x1 > W + 60) || (y0 < -60 && y1 < -60) || (y0 > H + 60 && y1 > H + 60)) continue;
    const g = ctx.createLinearGradient(x0, y0, x1, y1);
    g.addColorStop(0, rgba(f.col[0], f.col[1], f.col[2], 0));
    g.addColorStop(1, rgba(f.col[0], f.col[1], f.col[2], 0.85 * fade));
    ctx.strokeStyle = g;
    ctx.lineWidth = f.w * clamp(z * 0.9, 0.8, 2.4);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  }
  // tia lửa
  for (const s of SPARKS) {
    const d = SG_R * 0.5 + s.v * 0.9 * (1 - Math.exp(-e / 0.9));
    const d0 = Math.max(SG_R * 0.5, d - 140 * Math.exp(-e / 0.6));
    const x = ox + Math.cos(s.th) * d * z, y = oy + Math.sin(s.th) * d * z;
    const xb = ox + Math.cos(s.th) * d0 * z, yb = oy + Math.sin(s.th) * d0 * z;
    const a = Math.exp(-e / 1.2) * amount;
    ctx.strokeStyle = rgba(255, 240, 210, 0.7 * a);
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(xb, yb); ctx.lineTo(x, y); ctx.stroke();
    sprite(ctx, SPR.white, x, y, s.s * 1.6, a);
  }
  ctx.globalAlpha = 1;
  // sóng xung kích
  for (const [delay, col, wd] of [[0, [210, 240, 255], 30], [0.12, [255, 170, 90], 18]]) {
    const k = clamp((e - delay) / 1.3);
    if (k <= 0 || k >= 1) continue;
    ctx.strokeStyle = rgba(col[0], col[1], col[2], 0.85 * (1 - k) * amount);
    ctx.lineWidth = (wd * (1 - k) + 3) * z;
    ctx.beginPath(); ctx.arc(ox, oy, SG_R * (0.9 + 5 * easeOutCubic(k)) * z, 0, TAU); ctx.stroke();
  }
  ctx.restore();
}

/** tinh vân tàn dư kiểu Con Cua: các sợi cong quanh sao neutron */
function drawWisps(ctx, c, t, amount = 1) {
  const e = t - C.boom;
  if (e <= 0 || amount <= 0.01) return;
  const [ox, oy] = w2s(c, 0, 0);
  const z = c.zoom;
  const grow = easeOutCubic((e - 0.1) / 2.4);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  const a0 = smooth((e - 0.1) / 0.6) * amount;
  for (const w of WISPS) {
    const r1 = 22 + w.v * (330 * grow + 35 * e);
    const r0 = r1 * (1 - w.len);
    const th = w.th + 0.03 * Math.sin(t * 0.7 + w.th * 5);
    const x0 = ox + Math.cos(th) * r0 * z, y0 = oy + Math.sin(th) * r0 * z;
    const x1 = ox + Math.cos(th) * r1 * z, y1 = oy + Math.sin(th) * r1 * z;
    const mx = (x0 + x1) / 2 - Math.sin(th) * w.bend * (r1 - r0) * z * 0.5;
    const my = (y0 + y1) / 2 + Math.cos(th) * w.bend * (r1 - r0) * z * 0.5;
    ctx.strokeStyle = rgba(w.col[0], w.col[1], w.col[2], 0.42 * a0);
    ctx.lineWidth = w.w * clamp(z * 0.7, 0.8, 2.6);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(mx, my, x1, y1); ctx.stroke();
  }
  // gió sao xung (quầng xanh quanh sao neutron)
  const g = ctx.createRadialGradient(ox, oy, 0, ox, oy, 150 * z);
  g.addColorStop(0, rgba(120, 200, 255, 0.35 * a0));
  g.addColorStop(1, "rgba(80,140,255,0)");
  ctx.fillStyle = g;
  ctx.fillRect(ox - 150 * z, oy - 150 * z, 300 * z, 300 * z);
  ctx.restore();
}

function drawHook(ctx, t, o = {}) {
  const { ns = true, remnant = 1 } = o;
  const c = camHook(t);
  const [ox, oy] = w2s(c, 0, 0);
  sky.draw(ctx, c, null, t, { lens: 0, brightness: 1 });
  sky.drawDust(ctx, c, t, 0.8);
  drawEjecta(ctx, c, t, remnant);
  drawWisps(ctx, c, t, remnant);
  const e = t - C.boom;
  // sao siêu khổng lồ đỏ: phập phồng, co lại ngay trước khi nổ
  const pre = smooth((t - (C.boom - 0.45)) / 0.45);
  const rr = SG_R * c.zoom * (1 + 0.018 * Math.sin(t * 3.1) + 0.012 * Math.sin(t * 7.3)) * (1 - 0.07 * pre) * (1 + Math.max(0, e) * 2.5);
  const giantA = e < 0 ? 1 : 1 - smooth(e / 0.22);
  drawGiant(ctx, ox, oy, rr, t, giantA, pre * 0.8 + 0.12 * smooth(t / C.boom));
  if (!ns) return;
  // lõi → sụp đổ → sao neutron
  const k = clamp((t - C.collapseA) / (C.collapseB - C.collapseA));
  const cr = coreR(t) * c.zoom;
  if (e > 0) {
    const coreA = smooth(e / 0.15) * (1 - smooth((k - 0.8) / 0.2));
    drawCore(ctx, ox, oy, cr, t, coreA, k);
    const nsA = smooth((k - 0.75) / 0.25);
    const reveal = gauss(t, C.nsLabel, 0.35);
    drawNS(ctx, ox, oy, cr, t, { spin: -t * 2.2, glow: (1.1 + 0.7 * reveal + 1.4 * gauss(t, C.collapseB, 0.2)) * nsA, alpha: nsA, halo: 3.0 });
  }
  // mũi tên sụp đổ
  const aw = window01(t, C.collapseA - 0.08, C.collapseB + 0.15, 0.15, 0.2);
  if (aw > 0.01) {
    for (let i = 0; i < 8; i++) {
      const th = (i / 8) * TAU + 0.2;
      const rOut = cr * 1.25 + 150 + 40 * Math.sin(t * 9 + i), rIn = cr * 1.2 + 25;
      arrow(ctx, ox + Math.cos(th) * rOut, oy + Math.sin(th) * rOut, ox + Math.cos(th) * rIn, oy + Math.sin(th) * rIn, 16, [130, 225, 255], aw);
    }
  }
  // nảy lõi: vòng sóng sáng
  const eb = t - C.collapseB;
  if (eb > 0 && eb < 0.8) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const kb = eb / 0.8;
    ctx.strokeStyle = rgba(190, 235, 255, 0.9 * (1 - kb));
    ctx.lineWidth = 22 * (1 - kb) + 2;
    ctx.beginPath(); ctx.arc(ox, oy, cr + 520 * easeOutCubic(kb), 0, TAU); ctx.stroke();
    ctx.restore();
  }
  fullFlash(ctx, (e > 0 ? 0.95 * Math.exp(-e / 0.13) : 0) + 0.35 * gauss(t, C.boom - 0.02, 0.06));
  fullFlash(ctx, eb > 0 ? 0.45 * Math.exp(-eb / 0.1) : 0, [200, 235, 255]);
}

// =====================================================================
// CẢNH 2: nặng hơn Mặt Trời — nhưng chỉ rộng 20 km
// =====================================================================
const BAL = { px: 540, py: 700, half: 330, hang: 165, baseY: 1150 };
const SUN_R = 112, NS_PLATE_R = 30;
const LAND = () => C.balanceIn + 0.75;
function balAngle(t) {
  let th = -0.13 * easeOutBack(clamp((t - LAND()) / 0.45), 2.2);
  const k = clamp((t - C.tilt) / 1.4);
  if (k > 0) th = lerp(th, 0.16, 1 - Math.exp(-5 * k) * Math.cos(7.5 * k));
  return th + 0.004 * Math.sin(t * 3);
}
function plates(t) {
  const th = balAngle(t);
  const c = Math.cos(th), s = Math.sin(th);
  const L = [BAL.px - BAL.half * c, BAL.py - BAL.half * s], R = [BAL.px + BAL.half * c, BAL.py + BAL.half * s];
  return { th, L, R, Lp: [L[0], L[1] + BAL.hang], Rp: [R[0], R[1] + BAL.hang] };
}
function drawSun(ctx, x, y, r, t, a = 1) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.globalCompositeOperation = "lighter";
  let g = ctx.createRadialGradient(x, y, r * 0.8, x, y, r * 2.1);
  g.addColorStop(0, "rgba(255,200,80,0.55)"); g.addColorStop(1, "rgba(255,140,30,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r * 2.1, 0, TAU); ctx.fill();
  ctx.globalCompositeOperation = "source-over";
  g = ctx.createRadialGradient(x - r * 0.25, y - r * 0.3, r * 0.05, x, y, r);
  g.addColorStop(0, "#fffbe6"); g.addColorStop(0.55, "#ffd45a"); g.addColorStop(0.9, "#ff9a22"); g.addColorStop(1, "#e8701a");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
  ctx.save();
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.clip();
  for (let i = 0; i < 18; i++) {
    const th = i * 2.4 + t * 0.15, rf = 0.25 + ((i * 0.37) % 0.65);
    const cx = x + Math.cos(th) * rf * r, cy = y + Math.sin(th) * rf * r;
    const s = r * (0.12 + 0.05 * Math.sin(t * 2 + i));
    const gg = ctx.createRadialGradient(cx, cy, 0, cx, cy, s);
    gg.addColorStop(0, i % 3 ? "rgba(255,255,220,0.35)" : "rgba(230,110,20,0.3)"); gg.addColorStop(1, "rgba(255,200,100,0)");
    ctx.fillStyle = gg; ctx.fillRect(cx - s, cy - s, 2 * s, 2 * s);
  }
  ctx.restore();
  ctx.restore();
}

function drawBalance(ctx, t, a) {
  if (a <= 0.01) return;
  const { th, L, R, Lp, Rp } = plates(t);
  ctx.save();
  ctx.globalAlpha = a;
  // chân cân
  const g = ctx.createLinearGradient(BAL.px - 30, 0, BAL.px + 30, 0);
  g.addColorStop(0, "#5c6f9e"); g.addColorStop(0.5, "#c9d6ff"); g.addColorStop(1, "#5c6f9e");
  ctx.fillStyle = g;
  ctx.fillRect(BAL.px - 12, BAL.py, 24, BAL.baseY - BAL.py);
  ctx.beginPath();
  ctx.moveTo(BAL.px - 150, BAL.baseY + 34); ctx.lineTo(BAL.px + 150, BAL.baseY + 34); ctx.lineTo(BAL.px + 70, BAL.baseY); ctx.lineTo(BAL.px - 70, BAL.baseY); ctx.closePath();
  ctx.fill();
  // đòn cân
  ctx.save();
  ctx.translate(BAL.px, BAL.py);
  ctx.rotate(th);
  const gb = ctx.createLinearGradient(0, -10, 0, 10);
  gb.addColorStop(0, "#e9efff"); gb.addColorStop(1, "#6f80b3");
  ctx.fillStyle = gb;
  roundRect(ctx, -BAL.half - 14, -9, BAL.half * 2 + 28, 18, 9); ctx.fill();
  ctx.restore();
  ctx.fillStyle = "#ffd45a";
  ctx.beginPath(); ctx.arc(BAL.px, BAL.py, 17, 0, TAU); ctx.fill();
  // kim chỉ
  ctx.strokeStyle = "#ffd45a"; ctx.lineWidth = 6; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(BAL.px, BAL.py); ctx.lineTo(BAL.px + Math.sin(-th) * -110, BAL.py - Math.cos(th) * 110); ctx.stroke();
  // dây + đĩa cân
  for (const [top, p] of [[L, Lp], [R, Rp]]) {
    ctx.strokeStyle = "rgba(200,215,255,0.85)"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(top[0], top[1]); ctx.lineTo(p[0] - 95, p[1]); ctx.moveTo(top[0], top[1]); ctx.lineTo(p[0] + 95, p[1]); ctx.stroke();
    const pg = ctx.createLinearGradient(0, p[1] - 8, 0, p[1] + 14);
    pg.addColorStop(0, "#dfe7ff"); pg.addColorStop(1, "#5c6f9e");
    ctx.fillStyle = pg;
    ctx.beginPath(); ctx.ellipse(p[0], p[1] + 4, 110, 16, 0, 0, TAU); ctx.fill();
  }
  ctx.restore();
}

const rC = mulberry32(77);
const CITY = (() => {
  const out = [];
  for (const layer of [0, 1]) {
    let x = layer ? -10 : 20;
    while (x < W + 20) {
      const w = (layer ? 60 : 44) + rC() * (layer ? 70 : 80);
      const mid = Math.max(0, 1 - Math.abs(x + w / 2 - W / 2) / 520);
      const h = layer ? 160 + rC() * 260 + mid * 120 : 80 + Math.pow(rC(), 1.3) * 250 + mid * 90;
      out.push({ layer, x, w, h, seed: Math.floor(rC() * 1e6), spire: rC() < 0.22 });
      x += w + (layer ? 2 : 6) + rC() * 10;
    }
  }
  return out;
})();
function drawCity(ctx, t, base, a) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  // ánh đèn thành phố hắt lên bầu trời
  const hg = ctx.createLinearGradient(0, base - 520, 0, base);
  hg.addColorStop(0, "rgba(255,150,80,0)"); hg.addColorStop(1, "rgba(255,140,80,0.22)");
  ctx.fillStyle = hg; ctx.fillRect(0, base - 520, W, 520);
  for (const layer of [1, 0]) {
    for (const b of CITY) {
      if (b.layer !== layer) continue;
      const top = base - b.h * (layer ? 1.05 : 1);
      const g = ctx.createLinearGradient(0, top, 0, base);
      g.addColorStop(0, layer ? "#141c3f" : "#0b1131"); g.addColorStop(1, layer ? "#0b1029" : "#050818");
      ctx.fillStyle = g;
      ctx.fillRect(b.x, top, b.w, base - top + 2);
      if (b.spire) {
        ctx.fillStyle = layer ? "#141c3f" : "#0b1131";
        ctx.fillRect(b.x + b.w / 2 - 3, top - 46, 6, 46);
        const blink = 0.5 + 0.5 * Math.sin(t * 4 + b.seed);
        sprite(ctx, SPR.red, b.x + b.w / 2, top - 48, 10, 0.4 + 0.6 * blink);
      }
      // cửa sổ sáng
      const r = mulberry32(b.seed);
      for (let wy = top + 14; wy < base - 12; wy += layer ? 22 : 18) {
        for (let wx = b.x + 8; wx < b.x + b.w - 10; wx += layer ? 16 : 13) {
          const on = r();
          if (on > (layer ? 0.32 : 0.42)) continue;
          const tw = on < 0.04 ? 0.5 + 0.5 * Math.sin(t * 3 + wx) : 1;
          ctx.fillStyle = layer ? rgba(255, 200, 120, 0.4 * tw) : rgba(255, 214, 130, 0.85 * tw);
          ctx.fillRect(wx, wy, layer ? 7 : 6, layer ? 9 : 8);
        }
      }
    }
  }
  ctx.fillStyle = "#04060f";
  ctx.fillRect(0, base, W, H - base);
  ctx.restore();
}

const CITY_NS = { x: 540, y: 845, r: 255 };
/** sao neutron của cảnh 2: từ tâm cảnh 1 → đĩa cân phải → phóng to sau thành phố */
function drawSizeNS(ctx, t) {
  const kIn = easeInOutCubic((t - C.balanceIn) / 0.7);
  const kCity = easeInOutCubic((t - C.cityIn) / 0.75);
  const hookR = coreR(C.collapseB) * camHook(C.balanceIn).zoom;
  const Pm = plates(t);
  const x = lerp(lerp(W / 2, Pm.Rp[0], kIn), CITY_NS.x, kCity);
  const y = lerp(lerp(HOOK_AY, Pm.Rp[1] - NS_PLATE_R - 4, kIn), CITY_NS.y, kCity);
  const r = lerp(lerp(hookR, NS_PLATE_R, kIn), CITY_NS.r, kCity);
  drawNS(ctx, x, y, r, t, { spin: -t * 1.6, glow: 1.1 + 0.4 * gauss(t, C.tilt + 0.3, 0.3), halo: lerp(3.0, 1.55, kCity) });
}

function drawSize(ctx, t, o = {}) {
  const { ns = true } = o;
  // nền: bầu trời + chút tinh vân tàn dư
  const cs = mkCam(0, t * 14, 1.0, 0.02 * Math.sin(t * 0.3));
  sky.draw(ctx, cs, null, t, { lens: 0, brightness: 1 });
  sky.drawDust(ctx, cs, t, 0.6);
  drawWisps(ctx, camHook(t), t, 0.55 * (1 - smooth((t - C.balanceIn) / 1.6)));
  const kCity = easeInOutCubic((t - C.cityIn) / 0.75);
  const balA = 1 - smooth((t - C.cityIn) / 0.6);
  // cân (trượt lên khi chuyển sang thành phố)
  ctx.save();
  ctx.translate(0, -900 * easeInCubic(clamp((t - C.cityIn) / 0.9)));
  const P = plates(t);
  drawBalance(ctx, t, balA * smooth((t - C.balanceIn) / 0.4));
  // Mặt Trời rơi xuống đĩa trái
  const fall = easeInQuad(clamp((t - (C.balanceIn + 0.2)) / (LAND() - C.balanceIn - 0.2)));
  const sunY = lerp(-300, P.Lp[1] - SUN_R + 2, fall);
  drawSun(ctx, P.Lp[0], sunY, SUN_R, t, balA);
  drawLabel(ctx, "Mặt Trời", P.Lp[0], P.Lp[1] + 58, { size: 38, color: "#ffe08a", alpha: balA * smooth((t - LAND()) / 0.3) });
  drawLabel(ctx, "Sao neutron", P.Rp[0], P.Rp[1] + 58, { size: 38, color: "#bfe6ff", alpha: balA * smooth((t - LAND()) / 0.3) });
  const massA = balA * smooth((t - C.tilt - 0.15) / 0.3);
  pill(ctx, "nặng 1,4–2 lần Mặt Trời", P.Rp[0] - 90, P.Rp[1] + 125, { size: 32, alpha: massA, scale: lerp(0.7, 1, easeOutBack(clamp((t - C.tilt - 0.15) / 0.4))), fg: "#ffe08a", border: "rgba(255,210,90,0.9)" });
  ctx.restore();
  if (ns) drawSizeNS(ctx, t);
  // thành phố
  drawCity(ctx, t, 1290 + (1 - kCity) * 560, smooth((t - C.cityIn) / 0.3));
  // thước đo 20 km
  const kr = easeOutCubic((t - C.ruler) / 0.55);
  if (kr > 0.01) {
    const yR = CITY_NS.y - CITY_NS.r - 60, xL = CITY_NS.x - CITY_NS.r, xR = CITY_NS.x + CITY_NS.r;
    ctx.save();
    ctx.strokeStyle = "rgba(255,255,255,0.95)"; ctx.lineWidth = 5; ctx.lineCap = "round";
    ctx.shadowColor = "rgba(120,210,255,0.9)"; ctx.shadowBlur = 14;
    ctx.beginPath(); ctx.moveTo(CITY_NS.x - CITY_NS.r * kr, yR); ctx.lineTo(CITY_NS.x + CITY_NS.r * kr, yR); ctx.stroke();
    ctx.setLineDash([10, 9]); ctx.lineWidth = 3;
    ctx.globalAlpha = smooth((kr - 0.7) / 0.3);
    ctx.beginPath(); ctx.moveTo(xL, yR - 22); ctx.lineTo(xL, CITY_NS.y); ctx.moveTo(xR, yR - 22); ctx.lineTo(xR, CITY_NS.y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    for (const sgn of [-1, 1]) {
      const ex = CITY_NS.x + sgn * CITY_NS.r * kr;
      ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.moveTo(ex, yR); ctx.lineTo(ex - sgn * 24, yR - 13); ctx.lineTo(ex - sgn * 24, yR + 13); ctx.closePath(); ctx.fill();
    }
    ctx.restore();
    pill(ctx, "≈ 20 km", CITY_NS.x, yR - 2, { size: 48, scale: lerp(0.6, 1, easeOutBack(clamp((t - C.ruler - 0.2) / 0.4))), alpha: smooth((t - C.ruler - 0.15) / 0.2), fg: "#ffffff", glow: "rgba(120,210,255,0.9)" });
    pill(ctx, "≈ cỡ một thành phố", CITY_NS.x, 1215, { size: 40, fg: "#ffd27a", border: "rgba(255,210,122,0.9)", alpha: smooth((t - C.ruler - 0.15) / 0.3), scale: lerp(0.7, 1, easeOutBack(clamp((t - C.ruler - 0.15) / 0.4))) });
  }
}

// =====================================================================
// CẢNH 3: sơ đồ khoa học — nguyên tử bị ép thành neutron, viên đường 1 tỷ tấn
// =====================================================================
function drawBlueprint(ctx, t) {
  sky.draw(ctx, mkCam(t * 30, 0, 1), null, t, { lens: 0, brightness: 0.45 });
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "rgba(6,13,38,0.8)"); g.addColorStop(0.45, "rgba(10,23,69,0.74)"); g.addColorStop(1, "rgba(4,9,24,0.82)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  const off = (t * 12) % 40;
  ctx.lineWidth = 1;
  ctx.strokeStyle = "rgba(110,180,255,0.07)";
  ctx.beginPath();
  for (let x = -40 + off; x < W + 40; x += 40) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
  for (let y = -40 + off; y < H + 40; y += 40) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
  ctx.stroke();
  ctx.strokeStyle = "rgba(110,180,255,0.16)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  for (let x = -200 + ((t * 12) % 200); x < W + 200; x += 200) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
  for (let y = -200 + ((t * 12) % 200); y < H + 200; y += 200) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
  ctx.stroke();
}

const A = { x: 540, y: 840 };
const NUC = Array.from({ length: 8 }, (_, k) => ({ x: 31 * Math.sqrt(k + 0.4) * Math.cos(k * 2.4), y: 31 * Math.sqrt(k + 0.4) * Math.sin(k * 2.4), proton: k % 2 === 0 }));
const PROTONS = NUC.filter((n) => n.proton);
const CAPTURE = PROTONS.map((_, j) => C.convert + 0.17 * j);
const orbitR = (t) => lerp(300, 105, easeInOutCubic((t - C.squeeze) / (C.convert - C.squeeze + 0.2)));
const ELEC_T0 = S.density.start - 1;
const elecTable = (() => {
  const dt = 1 / 600, n = Math.ceil((C.zoomB - ELEC_T0) / dt) + 2;
  const a = new Float64Array(n);
  for (let i = 1; i < n; i++) a[i] = a[i - 1] + 2.4 * Math.pow(300 / orbitR(ELEC_T0 + i * dt), 0.9) * dt;
  return { a, dt };
})();
const elecAngle = (t) => {
  const x = clamp((t - ELEC_T0) / elecTable.dt, 0, elecTable.a.length - 2);
  const i = Math.floor(x);
  return elecTable.a[i] + (elecTable.a[i + 1] - elecTable.a[i]) * (x - i);
};
function electronPos(j, t) {
  const psi = (j * Math.PI) / 4 + 0.3;
  const R = orbitR(t), th = elecAngle(t) * (j % 2 ? 1 : -1) * (1 + 0.12 * j) + j * 1.7;
  const ex = R * Math.cos(th), ey = R * 0.38 * Math.sin(th);
  return [A.x + ex * Math.cos(psi) - ey * Math.sin(psi), A.y + ex * Math.sin(psi) + ey * Math.cos(psi)];
}
const SEA = (() => {
  const out = [];
  const d = 42;
  for (let i = -8; i <= 8; i++) for (let j = -8; j <= 8; j++) {
    const x = (i + (j % 2 ? 0.5 : 0)) * d, y = j * d * 0.866;
    const r = Math.hypot(x, y);
    if (r < 215) out.push({ x, y, r });
  }
  return out.sort((a, b) => a.r - b.r);
})();

function ball(ctx, x, y, r, col, letter = null, a = 1) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  const g = ctx.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r);
  g.addColorStop(0, rgba(Math.min(255, col[0] + 90), Math.min(255, col[1] + 90), Math.min(255, col[2] + 90), 1));
  g.addColorStop(1, rgba(col[0] * 0.6, col[1] * 0.6, col[2] * 0.6, 1));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
  ctx.strokeStyle = "rgba(4,8,24,0.8)"; ctx.lineWidth = 2; ctx.stroke();
  if (letter) {
    ctx.fillStyle = "#ffffff";
    ctx.font = font(800, r * 1.15);
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(letter, x, y + r * 0.05);
  }
  ctx.restore();
}
const P_COL = [235, 70, 75], N_COL = [140, 160, 195], E_COL = [70, 170, 255];

function drawAtom(ctx, t, a) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = a;
  const R = orbitR(t);
  const orbA = 1 - smooth((t - C.convert - 0.2) / 0.5);
  // quỹ đạo electron
  for (let j = 0; j < 4; j++) {
    const psi = (j * Math.PI) / 4 + 0.3;
    ctx.save();
    ctx.translate(A.x, A.y); ctx.rotate(psi);
    ctx.strokeStyle = rgba(110, 190, 255, 0.35 * orbA * a);
    ctx.lineWidth = 2; ctx.setLineDash([8, 8]); ctx.lineDashOffset = -t * 20;
    ctx.beginPath(); ctx.ellipse(0, 0, R, R * 0.38, 0, 0, TAU); ctx.stroke();
    ctx.restore();
  }
  // hạt nhân
  const sc = 1;
  for (const n of NUC) {
    let col = n.proton ? P_COL : N_COL, plus = n.proton ? 1 : 0;
    if (n.proton) {
      const j = PROTONS.indexOf(n);
      const kc = smooth((t - CAPTURE[j]) / 0.25);
      col = [lerp(P_COL[0], N_COL[0], kc), lerp(P_COL[1], N_COL[1], kc), lerp(P_COL[2], N_COL[2], kc)];
      plus = 1 - kc;
    }
    ball(ctx, A.x + n.x * sc, A.y + n.y * sc, 27, col, plus > 0.5 ? "+" : "n", a);
  }
  // electron (bị kéo vào proton)
  for (let j = 0; j < 4; j++) {
    const tc = CAPTURE[j];
    if (t > tc) continue;
    let [x, y] = electronPos(j, t);
    const u = clamp((t - (tc - 0.42)) / 0.42);
    if (u > 0) {
      const p = PROTONS[j];
      const tx = A.x + p.x * sc, ty = A.y + p.y * sc;
      const sw = (1 - u) * 40;
      x = lerp(x, tx, easeInCubic(u)) + Math.cos(t * 30 + j) * sw * u;
      y = lerp(y, ty, easeInCubic(u)) + Math.sin(t * 30 + j) * sw * u;
    }
    ctx.globalCompositeOperation = "lighter";
    sprite(ctx, SPR.cyan, x, y, 46, 0.55);
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = a;
    ball(ctx, x, y, 18, E_COL, "−", a);
  }
  // chớp sáng khi bắt electron + hạt neutrino bay đi
  ctx.globalCompositeOperation = "lighter";
  PROTONS.forEach((p, j) => {
    const e = t - CAPTURE[j];
    if (e < 0 || e > 0.7) return;
    const px = A.x + p.x * sc, py = A.y + p.y * sc;
    sprite(ctx, SPR.white, px, py, 40 + 110 * e, 0.9 * (1 - e / 0.7));
    const th = j * 2.1 + 0.7, d = 40 + 900 * e;
    sprite(ctx, SPR.white, px + Math.cos(th) * d, py + Math.sin(th) * d, 9, 1 - e / 0.7);
  });
  ctx.restore();
}

function drawSea(ctx, t, a, scale = 1, cx = A.x, cy = A.y) {
  if (a <= 0.01) return;
  const n = Math.floor(SEA.length * easeOutCubic((t - (C.convert + 0.5)) / 0.75));
  for (let i = 0; i < n; i++) {
    const s = SEA[i];
    const pop = easeOutBack(clamp((t - (C.convert + 0.5) - (i / SEA.length) * 0.6) / 0.25));
    ball(ctx, cx + s.x * scale, cy + s.y * scale, 19.5 * scale * pop, N_COL, scale > 0.6 ? "n" : null, a);
  }
}

function drawEquation(ctx, t, a) {
  if (a <= 0.01) return;
  const y = 1218, sc = lerp(0.8, 1, easeOutBack(clamp((t - (C.neutronWord - 0.35)) / 0.4)));
  ctx.save();
  ctx.globalAlpha = a;
  ctx.translate(W / 2, y);
  ctx.scale(sc, sc);
  roundRect(ctx, -420, -82, 840, 164, 40);
  ctx.fillStyle = "rgba(6,12,34,0.86)"; ctx.fill();
  ctx.strokeStyle = "rgba(120,210,255,0.85)"; ctx.lineWidth = 3; ctx.stroke();
  ball(ctx, -330, -12, 40, P_COL, "p", a);
  drawLabel(ctx, "+", -250, -12, { size: 64, alpha: a });
  ball(ctx, -172, -12, 32, E_COL, "e", a);
  // mũi tên vẽ tay (không phụ thuộc phông chữ)
  ctx.globalAlpha = a;
  ctx.strokeStyle = "#ffd84a"; ctx.lineWidth = 9; ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.beginPath(); ctx.moveTo(-115, -12); ctx.lineTo(-20, -12); ctx.moveTo(-44, -36); ctx.lineTo(-18, -12); ctx.lineTo(-44, 12); ctx.stroke();
  ball(ctx, 50, -12, 40, N_COL, "n", a);
  drawLabel(ctx, "+ neutrino", 238, -12, { size: 44, color: "rgba(210,225,255,0.9)", alpha: a, weight: 600 });
  drawLabel(ctx, "proton", -330, 54, { size: 30, color: "#ff9a9a", alpha: a, weight: 700, stroke: false });
  drawLabel(ctx, "electron", -172, 54, { size: 30, color: "#9fd4ff", alpha: a, weight: 700, stroke: false });
  drawLabel(ctx, "neutron", 50, 54, { size: 30, color: "#d5def0", alpha: a, weight: 700, stroke: false });
  ctx.restore();
}

/** khối "viên đường" vật chất neutron (vẽ phối cảnh đồng trục) */
function drawCube(ctx, x, y, s, t, a, glow = 1) {
  if (a <= 0.01 || s < 1) return;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.globalCompositeOperation = "lighter";
  sprite(ctx, SPR.cyan, x, y, s * 1.8, 0.55 * glow);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = a;
  const h = s * 0.5, d = s * 0.42;
  const top = [[x - h, y - h + d * 0.0], [x - h + d, y - h - d], [x + h + d, y - h - d], [x + h, y - h]];
  const right = [[x + h, y - h], [x + h + d, y - h - d], [x + h + d, y + h - d], [x + h, y + h]];
  const front = [[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]];
  const face = (pts, c0, c1) => {
    const g = ctx.createLinearGradient(pts[0][0], pts[0][1], pts[2][0], pts[2][1]);
    g.addColorStop(0, c0); g.addColorStop(1, c1);
    ctx.fillStyle = g;
    ctx.beginPath(); pts.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py))); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "rgba(230,250,255,0.9)"; ctx.lineWidth = 2.5; ctx.stroke();
  };
  face(front, "#d9f3ff", "#6fa8e8");
  face(right, "#7fb4ec", "#3d6cc0");
  face(top, "#ffffff", "#b8e2ff");
  // hạt neutron li ti trên mặt
  ctx.fillStyle = "rgba(40,80,150,0.35)";
  for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) {
    ctx.beginPath(); ctx.arc(x - h + (i + 0.5) * (s / 5), y - h + (j + 0.5) * (s / 5), s * 0.045, 0, TAU); ctx.fill();
  }
  ctx.restore();
}

const SCALE = { x: 320, top: 1050, w: 470 };
const MOUNT = { x: 860, base: 1160, h: 400, w: 380 };
const CUBE_S = 150;
function cubeState(t) {
  // khối hiện ra ở tâm nguyên tử, bay lên, rồi rơi xuống bàn cân
  const k = easeInOutCubic((t - C.cube) / 0.65);
  const s = lerp(0, CUBE_S, easeOutBack(clamp((t - C.cube) / 0.5), 1.6));
  let x = lerp(A.x, SCALE.x, k), y = lerp(A.y, 700, k);
  const restY = SCALE.top - CUBE_S / 2 + squash(t);
  const fall = easeInQuad(clamp((t - C.drop) / 0.22));
  y = lerp(y, restY, fall);
  return { x, y, s };
}
function squash(t) {
  const e = t - (C.drop + 0.22);
  return e < 0 ? 0 : 22 * Math.exp(-e / 0.35) * Math.cos(e * 22) * 0.5 + 16 * smooth(e / 0.1);
}
function drawScale(ctx, t, a) {
  if (a <= 0.01) return;
  const slide = (1 - easeOutCubic((t - (C.cube + 0.2)) / 0.6)) * 450;
  const sq = squash(t);
  ctx.save();
  ctx.globalAlpha = a;
  ctx.translate(0, slide);
  const { x, top, w } = SCALE;
  // thân cân
  roundRect(ctx, x - w / 2 + 20, top + 22, w - 40, 140, 16);
  const g = ctx.createLinearGradient(0, top, 0, top + 160);
  g.addColorStop(0, "#2a3f7a"); g.addColorStop(1, "#111a3c");
  ctx.fillStyle = g; ctx.fill();
  ctx.strokeStyle = "rgba(120,190,255,0.8)"; ctx.lineWidth = 3; ctx.stroke();
  // mặt cân (bị ép lún)
  roundRect(ctx, x - w / 2, top - 4 + sq, w, 24, 10);
  ctx.fillStyle = "#c9d6ff"; ctx.fill();
  ctx.strokeStyle = "rgba(4,8,24,0.9)"; ctx.lineWidth = 3; ctx.stroke();
  // vết nứt
  const kc = smooth((t - C.drop - 0.22) / 0.25);
  if (kc > 0) {
    ctx.strokeStyle = rgba(20, 30, 60, 0.9 * kc); ctx.lineWidth = 2.5;
    const r = mulberry32(5);
    for (let i = 0; i < 6; i++) {
      let px = x + (r() - 0.5) * 60, py = top + sq + 6;
      ctx.beginPath(); ctx.moveTo(px, py);
      const dir = r() < 0.5 ? -1 : 1;
      for (let s = 0; s < 4; s++) { px += dir * (18 + r() * 30) * kc; py += (r() - 0.3) * 8; ctx.lineTo(px, py); }
      ctx.stroke();
    }
  }
  // màn hình số
  const ly = top + 92;
  roundRect(ctx, x - 200, ly - 44, 400, 88, 14);
  ctx.fillStyle = "#06150f"; ctx.fill();
  ctx.strokeStyle = "rgba(90,255,170,0.6)"; ctx.lineWidth = 2; ctx.stroke();
  const kv = easeOutExpo(clamp((t - C.drop - 0.25) / 0.75));
  const val = Math.round(1e9 * kv);
  const txt = val.toLocaleString("de-DE"); // dấu chấm ngăn cách hàng nghìn (kiểu Việt Nam)
  ctx.font = font(800, 50);
  ctx.textAlign = "right"; ctx.textBaseline = "middle";
  ctx.shadowColor = "rgba(90,255,170,0.9)"; ctx.shadowBlur = 14;
  ctx.fillStyle = "#7dffc0";
  ctx.fillText(txt, x + 105, ly + 2);
  ctx.font = font(700, 36);
  ctx.textAlign = "left";
  ctx.fillText("tấn", x + 120, ly + 5);
  ctx.restore();
}
function drawMountain(ctx, t) {
  const k = easeOutCubic((t - C.mountain) / 0.55);
  if (k <= 0.01) return;
  const { x, base, h, w } = MOUNT;
  ctx.save();
  ctx.beginPath(); ctx.rect(0, base - h * k - 10, W, h + 20); ctx.clip();
  const pts = [[x - w / 2, base], [x - w * 0.18, base - h * 0.62], [x - w * 0.06, base - h * 0.55], [x + w * 0.05, base - h], [x + w * 0.22, base - h * 0.7], [x + w / 2, base]];
  ctx.beginPath(); pts.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py))); ctx.closePath();
  const g = ctx.createLinearGradient(0, base - h, 0, base);
  g.addColorStop(0, "#3c5aa8"); g.addColorStop(1, "#162452");
  ctx.fillStyle = g; ctx.fill();
  ctx.strokeStyle = "rgba(150,210,255,0.9)"; ctx.lineWidth = 3; ctx.stroke();
  // tuyết trên đỉnh
  ctx.beginPath();
  ctx.moveTo(x - w * 0.09, base - h * 0.78); ctx.lineTo(x + w * 0.05, base - h); ctx.lineTo(x + w * 0.16, base - h * 0.78);
  ctx.lineTo(x + w * 0.08, base - h * 0.82); ctx.lineTo(x + w * 0.02, base - h * 0.74); ctx.closePath();
  ctx.fillStyle = "#eef6ff"; ctx.fill();
  ctx.restore();
  drawLabel(ctx, "≈", (SCALE.x + SCALE.w / 2 + x - w / 2) / 2, 985, { size: 96, color: "#ffd84a", alpha: k, weight: 900 });
  drawLabel(ctx, "≈ một ngọn núi", x, base + 52, { size: 40, color: "#d6e6ff", alpha: k });
}

function drawDensity(ctx, t) {
  drawBlueprint(ctx, t);
  const atomA = 1 - smooth((t - C.cube) / 0.45);
  // mũi tên lực hấp dẫn ép vào
  const aw = window01(t, C.squeeze - 0.45, C.convert + 0.75, 0.3, 0.35);
  if (aw > 0.01) {
    const comp = easeInOutCubic((t - C.squeeze) / (C.convert - C.squeeze));
    for (let i = 0; i < 8; i++) {
      const th = (i / 8) * TAU + Math.PI / 8;
      const ro = lerp(430, 300, comp) + 12 * Math.sin(t * 8 + i), ri = ro - 110;
      arrow(ctx, A.x + Math.cos(th) * ro, A.y + Math.sin(th) * ro, A.x + Math.cos(th) * ri, A.y + Math.sin(th) * ri, 20, [255, 150, 60], aw);
    }
  }
  drawAtom(ctx, t, atomA * smooth((t - C.scanA) / 0.4));
  // nhãn hạt
  const la = window01(t, S.density.start + 0.25, C.convert - 0.1, 0.3, 0.3);
  if (la > 0.01) {
    const [ex, ey] = electronPos(1, t);
    const lines = [
      ["electron", 870, 560, ex, ey, "#9fd4ff"],
      ["proton", 170, 600, A.x + PROTONS[0].x, A.y + PROTONS[0].y, "#ff9a9a"],
      ["neutron", 190, 1110, A.x + NUC[3].x, A.y + NUC[3].y, "#d5def0"],
    ];
    for (const [txt, lx, ly, px, py, col] of lines) {
      ctx.save();
      ctx.globalAlpha = la * 0.8;
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.setLineDash([6, 6]);
      ctx.beginPath(); ctx.moveTo(lx, ly + (ly < py ? 24 : -24)); ctx.lineTo(px, py); ctx.stroke();
      ctx.restore();
      drawLabel(ctx, txt, lx, ly, { size: 44, color: col, alpha: la });
    }
  }
  // biển neutron
  const seaShrink = easeInOutCubic((t - C.cube) / 0.5);
  drawSea(ctx, t, (1 - smooth((t - C.cube - 0.25) / 0.3)) * smooth((t - C.convert - 0.4) / 0.2), lerp(1, 0.35, seaShrink));
  drawLabel(ctx, "toàn neutron, ép sát nhau", A.x, A.y + 250, { size: 42, color: "#d5def0", alpha: window01(t, C.neutronWord - 0.2, C.cube + 0.1, 0.3, 0.25) });
  drawEquation(ctx, t, window01(t, C.neutronWord - 0.35, C.cube + 0.15, 0.3, 0.3));
  // viên đường + cân + núi
  drawScale(ctx, t, smooth((t - C.cube - 0.2) / 0.3));
  if (t > C.cube) {
    const cs = cubeState(t);
    drawCube(ctx, cs.x, cs.y, cs.s, t, 1, 1 + 0.8 * gauss(t, C.drop + 0.22, 0.12));
    const tagA = window01(t, C.cubeTag, C.drop + 0.1, 0.25, 0.2);
    if (tagA > 0.01) {
      ctx.save(); ctx.globalAlpha = tagA; ctx.strokeStyle = "rgba(255,216,74,0.9)"; ctx.lineWidth = 3; ctx.setLineDash([7, 6]);
      ctx.beginPath(); ctx.moveTo(cs.x + 100, cs.y - 20); ctx.lineTo(cs.x + 190, cs.y - 80); ctx.stroke(); ctx.restore();
      pill(ctx, "cỡ 1 viên đường", cs.x + 350, cs.y - 92, { size: 42, alpha: tagA, fg: "#ffd84a", border: "rgba(255,216,74,0.9)" });
    }
    // bụi khi rơi
    const e = t - C.drop - 0.22;
    if (e > 0 && e < 0.9) {
      ctx.save(); ctx.globalCompositeOperation = "lighter";
      for (let i = 0; i < 14; i++) {
        const dir = i % 2 ? 1 : -1, sp = 60 + i * 14;
        sprite(ctx, SPR.cyan, cs.x + dir * (70 + sp * e * 2), SCALE.top - 4 - 40 * e * (i % 3), 16 + 22 * e, 0.45 * (1 - e / 0.9));
      }
      ctx.restore();
    }
  }
  drawMountain(ctx, t);
}

// =====================================================================
// CẢNH 4: sao xung — hải đăng vũ trụ
// =====================================================================
const PUL = { x: 540, y: 860, r: 100 };
const spinAt = (t) => -spinPhase(t);
function drawPulsar(ctx, t, frame) {
  const z = lerp(0.9, 1.0, easeOutCubic((t - C.zoomA) / 0.9)) * (1 + 0.07 * smooth((t - C.beacon) / 4));
  const cam = mkCam(0, t * 10, 1, t * 0.015);
  sky.draw(ctx, cam, null, t, { lens: 0, brightness: 0.95 });
  sky.drawDust(ctx, cam, t, 0.7);
  const r = PUL.r * z;
  const spin = spinAt(t);
  const beamA = smooth((t - C.zoomA) / 0.6) * (0.6 + 0.4 * smooth((t - C.beacon) / 0.4));
  const fk = smooth((t - C.field) / 0.6);
  const fieldOpts = {
    amount: 0.68 + 0.42 * fk, width: 3.2 * (1 + 0.7 * fk), flow: 1 + 1.4 * fk,
    Ls: fk > 0.02 ? [1.6, 2.2, 3.0, 4.1, 5.6] : [1.7, 2.4, 3.3, 4.5], nAz: fk > 0.02 ? 8 : 6,
  };
  const flash = beamFlash(spinAt, t) * beamA;
  drawBeams(ctx, PUL.x, PUL.y, r, spin, { amount: beamA, front: false });
  drawField(ctx, PUL.x, PUL.y, r, spin, t, { ...fieldOpts, back: true });
  drawNS(ctx, PUL.x, PUL.y, r, t, { spin, glow: 1.1 + 0.6 * flash + 0.3 * fk, hot: 1, halo: 2.6 });
  drawField(ctx, PUL.x, PUL.y, r, spin, t, { ...fieldOpts, back: false });
  drawBeams(ctx, PUL.x, PUL.y, r, spin, { amount: beamA, front: true });
  // tia lửa điện trong từ trường cực mạnh
  if (fk > 0.02) {
    const rr = mulberry32(frame * 13 + 7);
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.lineCap = "round";
    for (let i = 0; i < 7; i++) {
      if (rr() > 0.75) continue;
      const th = rr() * TAU, d0 = r * (1.05 + rr() * 0.3), d1 = r * (1.6 + rr() * 1.3);
      let x = PUL.x + Math.cos(th) * d0, y = PUL.y + Math.sin(th) * d0;
      ctx.strokeStyle = rgba(190, 240, 255, 0.85 * fk);
      ctx.lineWidth = 2 + rr() * 2;
      ctx.beginPath(); ctx.moveTo(x, y);
      for (let s = 1; s <= 6; s++) {
        const d = lerp(d0, d1, s / 6), a = th + (rr() - 0.5) * 0.35;
        x = PUL.x + Math.cos(a) * d; y = PUL.y + Math.sin(a) * d;
        ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    ctx.restore();
  }
  // chớp sáng khi chùm tia quét qua người xem
  if (flash > 0.01) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const g = ctx.createRadialGradient(PUL.x, PUL.y, r, PUL.x, PUL.y, 1300);
    g.addColorStop(0, rgba(210, 240, 255, 0.75 * flash));
    g.addColorStop(0.4, rgba(120, 200, 255, 0.25 * flash));
    g.addColorStop(1, "rgba(80,160,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
    ctx.restore();
  }
  drawPulsarInfo(ctx, t);
}

function drawPulsarInfo(ctx, t) {
  // a) bộ đếm vòng quay
  const ca = window01(t, C.spinUp - 0.1, C.beacon + 0.1, 0.25, 0.25);
  if (ca > 0.01) {
    const n = Math.round(716 * easeOutCubic((t - C.spinUp) / 1.0));
    ctx.save();
    ctx.globalAlpha = ca;
    ctx.translate(W / 2, 1205);
    ctx.scale(lerp(0.85, 1, easeOutBack(clamp((t - C.spinUp + 0.1) / 0.4))), lerp(0.85, 1, easeOutBack(clamp((t - C.spinUp + 0.1) / 0.4))));
    roundRect(ctx, -300, -82, 600, 164, 28);
    ctx.fillStyle = "rgba(6,12,34,0.8)"; ctx.fill();
    ctx.strokeStyle = "rgba(120,210,255,0.85)"; ctx.lineWidth = 3; ctx.stroke();
    ctx.restore();
    drawLabel(ctx, `${n} vòng/giây`, W / 2, 1180, { size: 66, weight: 900, color: "#ffffff", alpha: ca, glow: "rgba(120,210,255,0.9)" });
    drawLabel(ctx, "kỷ lục đo được · hình đã quay chậm lại", W / 2, 1250, { size: 30, weight: 600, color: "rgba(200,225,255,0.9)", alpha: ca, stroke: false });
  }
  // b) nhịp tín hiệu vô tuyến
  const ga = window01(t, C.beacon - 0.05, C.field + 0.3, 0.3, 0.3);
  if (ga > 0.01) {
    const x0 = 120, x1 = 960, y0 = 1150, y1 = 1290, base = 1268;
    ctx.save();
    ctx.globalAlpha = ga;
    roundRect(ctx, x0, y0, x1 - x0, y1 - y0, 20);
    ctx.fillStyle = "rgba(6,12,34,0.8)"; ctx.fill();
    ctx.strokeStyle = "rgba(120,210,255,0.7)"; ctx.lineWidth = 3; ctx.stroke();
    ctx.beginPath(); ctx.rect(x0 + 6, y0 + 6, x1 - x0 - 12, y1 - y0 - 12); ctx.clip();
    ctx.globalCompositeOperation = "lighter";
    ctx.strokeStyle = "rgba(130,230,255,0.95)"; ctx.lineWidth = 3.5; ctx.lineJoin = "round";
    ctx.shadowColor = "rgba(120,220,255,0.9)"; ctx.shadowBlur = 10;
    ctx.beginPath();
    for (let x = x0 + 8; x <= x1 - 18; x += 3) {
      const tx = t - (x1 - 18 - x) / 420;
      let v = 0;
      for (const p of PULSES) if (Math.abs(tx - p) < 0.08) v += Math.exp(-Math.pow((tx - p) / 0.016, 2));
      v += noise1(tx * 90) * 0.05;
      const y = base - v * 100;
      x === x0 + 8 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
    drawLabel(ctx, "tín hiệu thu trên Trái Đất", x0 + 18, y0 - 28, { size: 34, align: "left", color: "#bfe6ff", alpha: ga });
  }
  // c) so sánh từ trường với Trái Đất
  const ea = window01(t, C.field + 0.35, C.flashT + 0.4, 0.3, 0.3);
  if (ea > 0.01) {
    const ex = 170, ey = 1200, er = 54;
    ctx.save();
    ctx.globalAlpha = ea;
    ctx.strokeStyle = "rgba(120,210,255,0.45)"; ctx.lineWidth = 2; ctx.setLineDash([5, 6]);
    for (const L of [1.7, 2.4]) {
      for (const sgn of [-1, 1]) {
        ctx.beginPath();
        for (let k = 0; k <= 30; k++) {
          const th = 0.45 + (k / 30) * (Math.PI - 0.9);
          const rr = er * L * Math.sin(th) ** 2;
          const px = ex + sgn * rr * Math.sin(th), py = ey - rr * Math.cos(th);
          k ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.stroke();
      }
    }
    ctx.setLineDash([]);
    const g = ctx.createRadialGradient(ex - 14, ey - 16, 4, ex, ey, er);
    g.addColorStop(0, "#7fd0ff"); g.addColorStop(0.7, "#2266cc"); g.addColorStop(1, "#123a80");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(ex, ey, er, 0, TAU); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(ex, ey, er, 0, TAU); ctx.clip();
    ctx.fillStyle = "#3fae5a";
    for (const [dx, dy, rx, ry] of [[-14, -12, 16, 11], [12, 6, 14, 18], [-6, 20, 10, 7]]) {
      ctx.beginPath(); ctx.ellipse(ex + dx + Math.sin(t) * 3, ey + dy, rx, ry, 0.4, 0, TAU); ctx.fill();
    }
    ctx.restore();
    ctx.restore();
    drawLabel(ctx, "Trái Đất", ex, ey + 92, { size: 34, color: "#bfe6ff", alpha: ea });
    drawLabel(ctx, "từ trường mạnh gấp", 630, 1132, { size: 36, color: "#bfe6ff", alpha: ea * smooth((t - C.earth + 0.4) / 0.3) });
    const txt = "× 1.000.000.000.000";
    const nChars = Math.floor([...txt].length * clamp((t - C.earth) / 0.6));
    if (nChars > 0) {
      ctx.font = font(900, 64);
      const x0 = 630 - ctx.measureText(txt).width / 2;
      drawLabel(ctx, [...txt].slice(0, nChars).join(""), x0, 1208, { size: 64, weight: 900, color: "#ffd84a", alpha: ea, glow: "rgba(255,160,40,0.9)", align: "left" });
    }
    drawLabel(ctx, "(hàng nghìn tỷ lần)", 630, 1282, { size: 32, weight: 600, color: "rgba(220,230,255,0.85)", alpha: ea * smooth((t - C.earth - 0.5) / 0.3), stroke: false });
  }
}

// =====================================================================
// CẢNH 5: hai sao neutron va chạm → kilonova → vàng
// =====================================================================
const rG = mulberry32(909);
const GOLD = Array.from({ length: 300 }, (_, i) => ({
  th: rG() * TAU, v: 160 + Math.pow(rG(), 0.7) * 560, s: 2.5 + rG() * 5, tw: rG() * TAU,
  col: rG() < 0.7 ? [255, 205, 90] : rG() < 0.5 ? [255, 150, 70] : [240, 240, 255], ring: i < 170,
}));
const KN = Array.from({ length: 46 }, () => ({ th: rG() * TAU, v: 0.3 + rG() * 0.8, s: 60 + rG() * 140, col: ["red", "warm", "violet", "pink", "gold"][Math.floor(rG() * 5)], a: 0.12 + rG() * 0.18 }));
const RING = { x: 540, y: 1075, R: 168, h: 58 };

function goldCenter(t) {
  const k = easeInOutCubic((t - (C.ringA - 0.15)) / 0.9);
  return { x: 540, y: lerp(820, 560, k), s: lerp(1, 0.72, k) };
}
/** tư thế nhẫn: đứng thẳng, xoay qua lại quanh trục dọc để thấy độ dày của đai */
function ringPose(t) {
  return { x: RING.x, y: RING.y + 6 * Math.sin(t * 1.7), yaw: 0.95 + 0.3 * Math.sin(t * 0.85), pitch: 0.22 + 0.05 * Math.sin(t * 0.6) };
}
/** điểm trên nhẫn: góc th trên vòng tròn, off dọc theo trục nhẫn; trả về [x, y, z] (z > 0 hướng về người xem) */
function ringPoint(P, th, off = 0, rad = RING.R) {
  const x = rad * Math.cos(th), y = rad * Math.sin(th), z = off;
  const cy = Math.cos(P.yaw), sy = Math.sin(P.yaw);
  const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
  const cp = Math.cos(P.pitch), sp = Math.sin(P.pitch);
  return [P.x + x1, P.y + y * cp - z1 * sp, y * sp + z1 * cp];
}
function goldParticlePos(p, t, O) {
  const e = Math.max(0, t - C.merge);
  const tau = 0.9;
  const d = p.v * tau * (1 - Math.exp(-e / tau)) * O.s;
  return [O.x + Math.cos(p.th) * d, O.y + Math.sin(p.th) * d * 0.85];
}

function drawGW(ctx, t, O) {
  // sóng hấp dẫn: hai nhánh xoắn ốc lan ra (theo pha quỹ đạo tại thời điểm phát)
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  const c = 620;
  for (let arm = 0; arm < 2; arm++) {
    let prev = null;
    for (let rr = 70; rr < 1250; rr += 10) {
      const tr = t - rr / c;
      if (tr > C.merge || tr < BIN.t0 - 1.5) { prev = null; continue; }
      const b = binary(tr);
      const th = b.phi + arm * Math.PI;
      const x = O.x + Math.cos(th) * rr, y = O.y + Math.sin(th) * rr * 0.45;
      const amp = Math.pow(BIN.a0 / b.a, 0.9);
      const a = Math.min(0.85, 0.3 * amp) * (1 - rr / 1250) * smooth((t - (C.flashT - 0.1)) / 0.4);
      if (prev && a > 0.01) {
        ctx.strokeStyle = rgba(150, 170, 255, a);
        ctx.lineWidth = 3 + 5 * Math.min(1, amp / 4);
        ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(x, y); ctx.stroke();
      }
      prev = [x, y];
    }
  }
  ctx.restore();
}

function drawBinary(ctx, t, O) {
  const b = binary(t);
  const vis = 1 - smooth((t - C.merge) / 0.08);
  if (vis <= 0.01) return;
  // vệt quỹ đạo
  ctx.save();
  ctx.strokeStyle = "rgba(150,190,255,0.25)"; ctx.lineWidth = 2; ctx.setLineDash([6, 10]);
  ctx.beginPath(); ctx.ellipse(O.x, O.y, b.a / 2, (b.a / 2) * 0.45, 0, 0, TAU); ctx.stroke();
  ctx.restore();
  const stars = [0, 1].map((k) => {
    const ph = b.phi + k * Math.PI;
    const x = O.x + Math.cos(ph) * b.a / 2, y = O.y + Math.sin(ph) * (b.a / 2) * 0.45;
    return { x, y, z: Math.sin(ph), ph };
  }).sort((p, q) => p.z - q.z);
  const tidal = 0.42 * smooth((220 - b.a) / 130);
  for (const s of stars) {
    // vệt chuyển động
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (let k = 1; k <= 8; k++) {
      const bb = binary(t - k * 0.012);
      const ph = bb.phi + (s.ph - b.phi);
      sprite(ctx, SPR.cyan, O.x + Math.cos(ph) * bb.a / 2, O.y + Math.sin(ph) * (bb.a / 2) * 0.45, 50 * (1 - k / 9), 0.25 * (1 - k / 9) * vis);
    }
    ctx.restore();
    const other = stars.find((q) => q !== s);
    const ang = Math.atan2(other.y - s.y, other.x - s.x);
    drawNS(ctx, s.x, s.y, 58 * (1 + 0.08 * s.z), t, { spin: -t * 3, glow: 1 + 0.8 * tidal, halo: 2.6, alpha: vis, stretch: tidal > 0.01 ? { k: tidal, ang } : null });
  }
}

function drawKilonova(ctx, t, O) {
  const e = t - C.merge;
  if (e <= 0) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  // mây kilonova (đỏ – cam – tím: dấu hiệu của nguyên tố nặng)
  const R = (90 + 430 * easeOutCubic(e / 2.6)) * O.s;
  let g = ctx.createRadialGradient(O.x, O.y, 0, O.x, O.y, R);
  g.addColorStop(0, rgba(255, 245, 220, 0.85));
  g.addColorStop(0.18, rgba(255, 190, 90, 0.55));
  g.addColorStop(0.5, rgba(255, 90, 60, 0.28));
  g.addColorStop(0.8, rgba(150, 60, 200, 0.14));
  g.addColorStop(1, "rgba(80,30,160,0)");
  ctx.fillStyle = g;
  ctx.fillRect(O.x - R, O.y - R, 2 * R, 2 * R);
  for (const b of KN) {
    const d = (40 + b.v * 330 * easeOutCubic(e / 2.4) + b.v * 18 * e) * O.s;
    sprite(ctx, SPR[b.col], O.x + Math.cos(b.th) * d, O.y + Math.sin(b.th) * d * 0.85, b.s * O.s * (0.6 + 0.5 * easeOutCubic(e / 2)), b.a * smooth(e / 0.25));
  }
  // vòng xung kích
  for (const [delay, col, wd] of [[0, [255, 230, 170], 26], [0.15, [190, 160, 255], 14]]) {
    const k = clamp((e - delay) / 1.6);
    if (k <= 0 || k >= 1) continue;
    ctx.strokeStyle = rgba(col[0], col[1], col[2], 0.8 * (1 - k));
    ctx.lineWidth = wd * (1 - k) + 2;
    ctx.beginPath(); ctx.ellipse(O.x, O.y, (60 + 1300 * easeOutCubic(k)) * O.s, (60 + 1300 * easeOutCubic(k)) * O.s * 0.85, 0, 0, TAU); ctx.stroke();
  }
  // tàn dư sáng ở tâm
  sprite(ctx, SPR.white, O.x, O.y, (70 + 50 * Math.exp(-e / 0.4)) * O.s, 0.9);
  ctx.restore();
}

function drawGoldParticles(ctx, t, O, R) {
  const e = t - C.merge;
  if (e <= 0) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  GOLD.forEach((p, i) => {
    let [x, y] = goldParticlePos(p, t, O);
    let a = smooth(e / 0.2) * (0.6 + 0.4 * Math.sin(t * 6 + p.tw));
    if (p.ring) {
      const ts = C.ringA + 0.75 * (i / 170);
      const u = clamp((t - ts) / 0.85);
      if (u > 0) {
        const [sx, sy] = goldParticlePos(p, ts, goldCenter(ts));
        const [tx, ty] = ringPoint(R, i * 2.39996, ((i * 0.618) % 1 - 0.5) * RING.h);
        const cx = lerp(sx, tx, 0.5) + 220 * Math.sin(i), cy = lerp(sy, ty, 0.5) - 60;
        const k = easeInOutCubic(u);
        x = (1 - k) * (1 - k) * sx + 2 * (1 - k) * k * cx + k * k * tx;
        y = (1 - k) * (1 - k) * sy + 2 * (1 - k) * k * cy + k * k * ty;
        a *= 1 - smooth((u - 0.85) / 0.15) * 0.8;
      }
    } else {
      a *= 1 - 0.6 * smooth((t - C.ringA) / 1.2);
    }
    sprite(ctx, SPR.gold, x, y, p.s * 3.2, a * 0.75);
    ctx.globalAlpha = Math.min(1, a);
    ctx.fillStyle = rgba(p.col[0], p.col[1], p.col[2], 1);
    ctx.fillRect(x - p.s / 2, y - p.s / 2, p.s, p.s);
    ctx.globalAlpha = 1;
  });
  ctx.restore();
}

function elementCard(ctx, t, tIn, sym, num, name, tx, ty, metal, O) {
  const k = easeOutBack(clamp((t - tIn) / 0.55), 1.4);
  if (k <= 0.01) return;
  const out = easeInCubic(clamp((t - (C.ringA - 0.1)) / 0.55));
  const x = lerp(O.x, tx, Math.min(1, k)) + (tx < W / 2 ? -1 : 1) * 700 * out;
  const y = lerp(O.y, ty, Math.min(1, k)) + 6 * Math.sin(t * 2 + num);
  const s = lerp(0.2, 1, Math.min(1.1, k));
  ctx.save();
  ctx.globalAlpha = clamp(k) * (1 - out);
  ctx.translate(x, y);
  ctx.rotate(0.05 * Math.sin(t * 1.5 + num) + (tx < W / 2 ? -0.05 : 0.05));
  ctx.scale(s, s);
  ctx.shadowColor = metal === "gold" ? "rgba(255,190,60,0.9)" : "rgba(200,220,255,0.8)";
  ctx.shadowBlur = 40;
  roundRect(ctx, -105, -125, 210, 250, 22);
  const g = ctx.createLinearGradient(-105, -125, 105, 125);
  if (metal === "gold") { g.addColorStop(0, "#fff1b8"); g.addColorStop(0.45, "#f5c445"); g.addColorStop(1, "#b07a12"); }
  else { g.addColorStop(0, "#ffffff"); g.addColorStop(0.45, "#cfd6e6"); g.addColorStop(1, "#7d879e"); }
  ctx.fillStyle = g; ctx.fill();
  ctx.shadowBlur = 0;
  ctx.lineWidth = 5; ctx.strokeStyle = "rgba(255,255,255,0.9)"; ctx.stroke();
  // ánh kim lướt qua
  ctx.save();
  ctx.clip();
  const sx = ((t * 260 + num * 40) % 700) - 350;
  const sh = ctx.createLinearGradient(sx - 60, -125, sx + 60, 125);
  sh.addColorStop(0, "rgba(255,255,255,0)"); sh.addColorStop(0.5, "rgba(255,255,255,0.55)"); sh.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = sh; ctx.fillRect(-105, -125, 210, 250);
  ctx.restore();
  ctx.fillStyle = "#2a1a00";
  ctx.textBaseline = "middle";
  ctx.font = font(800, 34); ctx.textAlign = "left";
  ctx.fillText(String(num), -88, -92);
  ctx.font = font(900, 104); ctx.textAlign = "center";
  ctx.fillText(sym, 0, -4);
  ctx.font = font(800, 34);
  ctx.fillText(name, 0, 86);
  ctx.restore();
}

function drawRing(ctx, t, P, a) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  sprite(ctx, SPR.gold, P.x, P.y, RING.R * 2.3, 0.5 * a);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = a;
  // đai nhẫn = dải tứ giác; vẽ từ xa đến gần, tô sáng theo hướng mặt so với nguồn sáng
  const N = 72, hh = RING.h / 2;
  const L = [-0.45, -0.6, 0.66];
  const quads = [];
  for (let k = 0; k < N; k++) {
    const t0 = (k / N) * TAU, t1 = ((k + 1) / N) * TAU, tm = (t0 + t1) / 2;
    const p = [ringPoint(P, t0, -hh), ringPoint(P, t1, -hh), ringPoint(P, t1, hh), ringPoint(P, t0, hh)];
    const c = ringPoint(P, tm, 0), o = ringPoint(P, tm, 0, RING.R + 10);
    const n = [(o[0] - c[0]) / 10, (o[1] - c[1]) / 10, (o[2] - c[2]) / 10]; // pháp tuyến hướng ra ngoài
    const outer = n[2] > 0; // nhìn thấy mặt ngoài (nửa trước) hay mặt trong (nửa sau)
    const nn = outer ? n : [-n[0], -n[1], -n[2]];
    const diff = Math.max(0, nn[0] * L[0] + nn[1] * L[1] + nn[2] * L[2]);
    const spec = Math.pow(Math.max(0, nn[2] * 0.85 + diff * 0.5 - 0.35), 6) * 2.2;
    quads.push({ p, z: c[2], outer, diff, spec });
  }
  quads.sort((u, v) => u.z - v.z);
  for (const q of quads) {
    const b = (q.outer ? 0.42 : 0.22) + (q.outer ? 0.6 : 0.4) * q.diff;
    const r = Math.min(255, 255 * Math.min(1, b + 0.1) + 120 * q.spec);
    const g = Math.min(255, 190 * b + 70 * q.spec + 20);
    const bl = Math.min(255, 50 * b + 150 * q.spec);
    ctx.fillStyle = rgba(r, g, bl, 1);
    ctx.strokeStyle = ctx.fillStyle;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    q.p.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath(); ctx.fill(); ctx.stroke();
  }
  // mép đai sáng ở nửa trước
  ctx.lineWidth = 3; ctx.lineCap = "round";
  for (const off of [-hh, hh]) {
    ctx.strokeStyle = "rgba(255,246,200,0.85)";
    ctx.beginPath();
    let on = false;
    for (let k = 0; k <= N; k++) {
      const [x, y, z] = ringPoint(P, (k / N) * TAU, off);
      if (z > 0) { on ? ctx.lineTo(x, y) : ctx.moveTo(x, y); on = true; } else on = false;
    }
    ctx.stroke();
  }
  // lấp lánh 4 cánh trên nửa trước
  ctx.globalCompositeOperation = "lighter";
  const rr = mulberry32(Math.floor(t * 5));
  for (let k = 0; k < 3; k++) {
    const [x, y, z] = ringPoint(P, rr() * TAU, (rr() - 0.5) * RING.h);
    if (z < 0) continue;
    const s = 22 + rr() * 30;
    sprite(ctx, SPR.white, x, y, s * 0.8, 0.8);
    ctx.strokeStyle = "rgba(255,255,240,0.9)"; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(x - s, y); ctx.lineTo(x + s, y); ctx.moveTo(x, y - s); ctx.lineTo(x, y + s); ctx.stroke();
  }
  ctx.restore();
}

function drawTrail(ctx, t, O, R) {
  const k = easeOutCubic((t - C.trail) / 0.7);
  if (k <= 0.01) return;
  const p0 = [O.x + 60, O.y + 70], p2 = [R.x + 70, R.y - RING.R - 18], p1 = [900, 830];
  ctx.save();
  ctx.strokeStyle = "rgba(255,216,74,0.85)"; ctx.lineWidth = 4; ctx.setLineDash([12, 12]); ctx.lineDashOffset = -t * 60;
  ctx.beginPath();
  for (let i = 0; i <= 40 * k; i++) {
    const u = i / 40;
    const x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0];
    const y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1];
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
  }
  ctx.stroke();
  ctx.restore();
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  for (let j = 0; j < 4; j++) {
    const u = ((t * 0.55 + j / 4) % 1) * k;
    const x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0];
    const y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1];
    sprite(ctx, SPR.gold, x, y, 22, 0.9);
  }
  ctx.restore();
  const la = smooth((t - C.trail - 0.35) / 0.3);
  ctx.save();
  ctx.globalAlpha = la;
  roundRect(ctx, 640, 720, 400, 112, 24);
  ctx.fillStyle = "rgba(20,12,4,0.78)"; ctx.fill();
  ctx.strokeStyle = "rgba(255,216,74,0.85)"; ctx.lineWidth = 3; ctx.stroke();
  ctx.restore();
  drawLabel(ctx, "từ trước cả khi", 840, 756, { size: 36, color: "#ffe6a0", alpha: la });
  drawLabel(ctx, "Trái Đất ra đời", 840, 798, { size: 36, color: "#ffe6a0", alpha: la });
}

function drawGold(ctx, t) {
  const O = goldCenter(t);
  const shake = t > C.merge ? 16 * Math.exp(-(t - C.merge) / 0.35) : 0;
  const z = 1 + 0.06 * smooth((t - C.flashT) / (C.merge - C.flashT));
  const cam = mkCam(noise1(t * 14) * shake, t * 12 + noise1(t * 14 + 4) * shake, 1, -t * 0.01);
  sky.draw(ctx, cam, null, t, { lens: 0, brightness: 0.95 });
  sky.drawDust(ctx, cam, t, 0.6);
  ctx.save();
  ctx.translate(W / 2 + noise1(t * 14 + 9) * shake, O.y + noise1(t * 14 + 2) * shake);
  ctx.scale(z, z);
  ctx.translate(-W / 2, -O.y);
  drawGW(ctx, t, O);
  drawBinary(ctx, t, O);
  drawKilonova(ctx, t, O);
  ctx.restore();
  const R = ringPose(t);
  drawTrail(ctx, t, O, R);
  drawRing(ctx, t, R, smooth((t - (C.ringA + 0.45)) / 0.8));
  drawGoldParticles(ctx, t, O, R);
  elementCard(ctx, t, C.au, "Au", 79, "Vàng", 300, 1150, "gold", O);
  elementCard(ctx, t, C.pt, "Pt", 78, "Bạch kim", 780, 1150, "silver", O);
  const e = t - C.merge;
  fullFlash(ctx, e > 0 ? 0.9 * Math.exp(-e / 0.16) : 0, [255, 240, 200]);
}

// =====================================================================
// Lớp phủ điện ảnh
// =====================================================================
const grain = [0, 1, 2].map((k) => {
  const c = makeCanvas(256, 256);
  const g = c.getContext("2d");
  const img = g.createImageData(256, 256);
  const r = mulberry32(100 + k);
  for (let i = 0; i < img.data.length; i += 4) {
    const v = 128 + (r() - 0.5) * 255;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
    img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return c;
});

function overlays(ctx, t, frame) {
  const v = ctx.createRadialGradient(W / 2, H / 2, 420, W / 2, H / 2, 1250);
  v.addColorStop(0, "rgba(0,0,0,0)");
  v.addColorStop(1, "rgba(0,0,0,0.6)");
  ctx.fillStyle = v;
  ctx.fillRect(0, 0, W, H);
  const top = ctx.createLinearGradient(0, 0, 0, 440);
  top.addColorStop(0, "rgba(0,0,10,0.5)");
  top.addColorStop(1, "rgba(0,0,10,0)");
  ctx.fillStyle = top;
  ctx.fillRect(0, 0, W, 440);
  const bot = ctx.createLinearGradient(0, 1300, 0, H);
  bot.addColorStop(0, "rgba(0,0,10,0)");
  bot.addColorStop(1, "rgba(0,0,10,0.5)");
  ctx.fillStyle = bot;
  ctx.fillRect(0, 1300, W, H - 1300);
  ctx.save();
  ctx.globalCompositeOperation = "overlay";
  ctx.globalAlpha = 0.07;
  const r = mulberry32(frame * 7 + 1);
  const pat = ctx.createPattern(grain[frame % 3], "repeat");
  pat.setTransform(new DOMMatrix().translateSelf(r() * 256, r() * 256));
  ctx.fillStyle = pat;
  ctx.fillRect(0, 0, W, H);
  ctx.restore();
}

// =====================================================================
// Khung hình tại thời điểm t
// =====================================================================
let layer = null;
const scratch = () => {
  if (!layer) layer = makeCanvas(W, H);
  const d = layer.getContext("2d");
  d.setTransform(1, 0, 0, 1, 0, 0);
  d.globalAlpha = 1;
  d.globalCompositeOperation = "source-over";
  d.clearRect(0, 0, W, H);
  return d;
};

export function renderFrame(ctx, t, frame = Math.round(t * 30)) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.clearRect(0, 0, W, H);

  if (t < C.balanceIn) {
    drawHook(ctx, t);
  } else if (t < C.balanceIn + 0.7) {
    // hoà cảnh: tinh vân của cảnh 1 mờ dần, cân hiện ra; sao neutron bay liền mạch
    drawHook(ctx, t, { ns: false });
    const d = scratch();
    drawSize(d, t, { ns: false });
    ctx.globalAlpha = smooth((t - C.balanceIn) / 0.7);
    ctx.drawImage(layer, 0, 0);
    ctx.globalAlpha = 1;
    drawSizeNS(ctx, t);
  } else if (t < C.scanA) {
    drawSize(ctx, t);
  } else if (t < C.scanB) {
    drawSize(ctx, t);
    const ly = H * easeInOutCubic((t - C.scanA) / (C.scanB - C.scanA));
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, W, ly); ctx.clip();
    drawDensity(ctx, t);
    ctx.restore();
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const g = ctx.createLinearGradient(0, ly - 70, 0, ly + 20);
    g.addColorStop(0, "rgba(80,200,255,0)"); g.addColorStop(0.85, "rgba(120,220,255,0.55)"); g.addColorStop(1, "rgba(80,200,255,0)");
    ctx.fillStyle = g; ctx.fillRect(0, ly - 70, W, 90);
    ctx.fillStyle = "rgba(230,250,255,1)"; ctx.fillRect(0, ly - 3, W, 5);
    ctx.restore();
  } else if (t < C.zoomA) {
    drawDensity(ctx, t);
  } else if (t < C.zoomB + 0.25) {
    // zoom xuyên qua khối vật chất neutron vào sao xung
    drawPulsar(ctx, t, frame);
    const d = scratch();
    drawDensity(d, t);
    const e = clamp((t - C.zoomA) / (C.zoomB + 0.25 - C.zoomA));
    const s = 1 + 5 * easeInCubic(e);
    const cs = cubeState(t);
    ctx.save();
    ctx.globalAlpha = 1 - smooth(e * 1.15);
    ctx.translate(lerp(cs.x, PUL.x, e), lerp(cs.y, PUL.y, e));
    ctx.scale(s, s);
    ctx.translate(-cs.x, -cs.y);
    ctx.drawImage(layer, 0, 0);
    ctx.restore();
  } else if (t < C.flashT) {
    drawPulsar(ctx, t, frame);
  } else {
    drawGold(ctx, t);
  }
  // chớp chuyển cảnh 4 → 5
  fullFlash(ctx, 0.95 * gauss(t, C.flashT, 0.11), [215, 238, 255]);

  overlays(ctx, t, frame);

  // ---- chữ trên màn hình
  drawHeadline(ctx, S.hook.headline, t, 0.12, C.collapseB + 0.2, "pop");
  drawHeadline(ctx, S.hook.reveal, t, C.nsLabel - 0.2, S.size.start - 0.04, "glow", { color: ["#ffffff", "#c4f4ff"], size0: 112, pulseAt: C.nsLabel + 0.25 });
  drawHeadline(ctx, S.size.headline, t, S.size.start + 0.1, C.scanA + 0.05, "pop", { pulseAt: C.ruler + 0.35 });
  drawHeadline(ctx, S.density.headline, t, C.scanA + 0.3, C.zoomA + 0.05, "stretch", { size0: 120, pulseAt: C.drop + 0.6 });
  drawHeadline(ctx, S.pulsar.headline, t, S.pulsar.start + 0.12, C.flashT - 0.08, "glow", { color: ["#ffffff", "#c4f4ff"], pulseAt: C.beacon + 0.6 });
  drawHeadline(ctx, S.gold.headline, t, C.endTitle, 30.5, "shimmer", { size0: 104 });
  drawSubtitle(ctx, activeChunk(t), t);
}

export { C, S };
