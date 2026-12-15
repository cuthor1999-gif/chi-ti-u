// Đạo diễn hình ảnh: ghép 5 cảnh + chuyển cảnh liền mạch.
//   Cảnh 1–2: một cú máy liên tục (zoom out lộ hố đen → máy quay bám theo phi hành gia)
//   2 → 3   : vạch quét biến khung hình điện ảnh thành sơ đồ khoa học
//   3 → 4   : zoom xuyên qua biểu tượng hố đen vào hố đen thật
//   4 → 5   : tối dần → chia đôi màn hình → hợp nhất → lặn sâu vào bóng tối → kéo ra toàn cảnh
import {
  W, H, TAU, clamp, lerp, smooth, easeInOutCubic, easeOutCubic, easeInCubic, easeOutExpo,
  easeInOutSine, easeOutBack, noise1, mulberry32, makeCanvas, rgba,
} from "./util.js";
import { activeChunk, chunkT } from "./timeline.js";
import { Sky } from "./starfield.js";
import { BlackHole, R, applyCam, worldToScreen } from "./blackhole.js";
import { drawAstronaut } from "./astronaut.js";
import { drawHeadline, drawSubtitle, drawLabel } from "./text.js";
import { C, S } from "./cues.js";

const sky = new Sky(7);
const bh = new BlackHole(11);
const FULL = { vx: 0, vy: 0, vw: W, vh: H };
const mkCam = (x, y, zoom, rot = 0, ax = W / 2, ay = H / 2, view = FULL) => ({ x, y, zoom, rot, ax, ay, ...view });
const bhScreen = (c) => { const [x, y] = worldToScreen(c, 0, 0); return { x, y, R: R * c.zoom }; };
const lerpAngle = (a, b, k) => a + ((((b - a + Math.PI) % TAU) + TAU) % TAU - Math.PI) * k;
const logLerp = (a, b, k) => Math.exp(lerp(Math.log(a), Math.log(b), k));

// =====================================================================
// CẢNH 1–2: phi hành gia trôi → bị hút về hố đen
// =====================================================================
const A0 = { x: 170, y: 820 };
const r0 = Math.hypot(A0.x, A0.y), phi0 = Math.atan2(A0.y, A0.x);
const rEnd = 300, phiEnd = 0.42;
const ASTRO_W = 0.45; // kích thước phi hành gia trong thế giới

function astroA(t) {
  const fx = noise1(t * 0.45) * 16, fy = noise1(t * 0.45 + 7) * 16;
  const u = clamp((t - C.pull) / (S.gravity.end - C.pull));
  const r = lerp(r0, rEnd, Math.pow(u, 1.45));
  const phi = lerp(phi0, phiEnd, Math.pow(u, 1.3));
  return { x: r * Math.cos(phi) + fx * (1 - u), y: r * Math.sin(phi) + fy * (1 - u), u };
}

function camA(t, a) {
  const k = easeInOutCubic((t - C.zoomOutA) / (C.zoomOutB - C.zoomOutA));
  const zIntro = logLerp(2.6, 0.68, k);
  const kc = easeInOutCubic((t - C.zoomOutA - 0.05) / (C.zoomOutB - C.zoomOutA + 0.1));
  const cx = lerp(A0.x, 40, kc), cy = lerp(A0.y - 20, 420, kc);
  const d = Math.hypot(a.x, a.y);
  const zF = clamp(560 / d, 0.68, 1.55);
  const f = smooth((t - 2.8) / 1.8);
  const zoom = logLerp(zIntro, zF, f);
  const shake = smooth((t - 4.5) / 4) * 4 + Math.exp(-Math.pow((t - C.pull) / 0.25, 2)) * 6;
  return mkCam(
    lerp(cx, a.x * 0.55, f) + (noise1(t * 9) * shake) / zoom,
    lerp(cy, a.y * 0.55, f) + (noise1(t * 9 + 3) * shake) / zoom,
    zoom,
    -0.03 + 0.05 * Math.sin(t * 0.45) * f,
  );
}

function speedLines(ctx, x, y, vx, vy, amount, seed, len0 = 1) {
  const sp = Math.hypot(vx, vy);
  if (sp < 1 || amount <= 0.01) return;
  const ux = -vx / sp, uy = -vy / sp; // phía sau chuyển động
  const r = mulberry32(seed);
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  for (let i = 0; i < 14; i++) {
    const off = (r() - 0.5) * 150, st = 40 + r() * 90;
    const len = (70 + r() * 200) * len0 * amount;
    const px = x - uy * off + ux * st, py = y + ux * off + uy * st;
    const g = ctx.createLinearGradient(px, py, px + ux * len, py + uy * len);
    g.addColorStop(0, rgba(190, 225, 255, 0.55 * amount));
    g.addColorStop(1, rgba(190, 225, 255, 0));
    ctx.strokeStyle = g;
    ctx.lineWidth = 2 + r() * 3;
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px + ux * len, py + uy * len); ctx.stroke();
  }
  ctx.restore();
}

function lensFlare(ctx, x, y, a, w = 1000) {
  if (a <= 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.translate(x, y);
  ctx.scale(1, 0.03);
  const g = ctx.createRadialGradient(0, 0, 0, 0, 0, w);
  g.addColorStop(0, rgba(255, 235, 200, 0.9 * a));
  g.addColorStop(0.3, rgba(255, 150, 70, 0.35 * a));
  g.addColorStop(1, "rgba(255,100,40,0)");
  ctx.fillStyle = g;
  ctx.fillRect(-w, -w, w * 2, w * 2);
  ctx.restore();
}

function drawWorldA(ctx, t) {
  const a = astroA(t);
  const c = camA(t, a);
  const b = bhScreen(c);
  sky.draw(ctx, c, b, t, { lens: 1 });
  const gridA = smooth((t - C.gridIn) / 0.9);
  bh.drawGrid(ctx, c, t, gridA * (0.75 + 0.25 * smooth((t - C.warp) / 0.6)));
  bh.draw(ctx, c, t, { spin: 1, glow: 1 + 0.25 * Math.exp(-Math.pow((t - C.reveal) / 0.5, 2)) });
  bh.drawRays(ctx, c, t, 0.95 * smooth((t - C.raysIn) / 0.8), { rot: 0.35, speed: 560 });
  lensFlare(ctx, b.x, b.y, 0.15 + 0.7 * Math.exp(-Math.pow((t - C.reveal) / 0.45, 2)), 1100);

  // phi hành gia
  const [sx, sy] = worldToScreen(c, a.x, a.y);
  const a2 = astroA(t - 0.06);
  const [sx2, sy2] = worldToScreen(c, a2.x, a2.y);
  const vx = (sx - sx2) / 0.06, vy = (sy - sy2) / 0.06;
  const wFall = smooth((t - C.pull + 0.2) / 2.4);
  const feet = Math.atan2(a.x, -a.y);
  const rot = lerpAngle(0.12 + 0.22 * Math.sin(t * 0.55), feet + 0.35 * Math.sin(t * 1.1), wFall) + c.rot;
  speedLines(ctx, sx, sy, vx, vy, clamp((Math.hypot(vx, vy) - 40) / 260), 5, 1.2);
  drawAstronaut(ctx, sx, sy, ASTRO_W * c.zoom, {
    rot, t, stretch: 1 + 0.14 * a.u * a.u, squeeze: 1 - 0.05 * a.u * a.u,
    flail: lerp(0.25, 0.95, wFall), reflect: 0.3 + 0.6 * smooth((t - 1.0) / 1.0), glow: 0.2,
  });
  sky.drawDust(ctx, c, t, 1);
}

// =====================================================================
// CẢNH 3: sơ đồ khoa học — hiện tượng kéo giãn kiểu mì ống
// =====================================================================
const D = { bx: 1015, by: 860, br: 165, axisY: 860, headX: 100, px: 0.95 };

function arrow(ctx, x0, y0, x1, y1, w, col, k, t) {
  if (k <= 0.01) return;
  const len = Math.hypot(x1 - x0, y1 - y0) * k;
  const ang = Math.atan2(y1 - y0, x1 - x0);
  const hw = w * 1.9, hl = w * 2.2;
  ctx.save();
  ctx.translate(x0, y0);
  ctx.rotate(ang);
  ctx.beginPath();
  ctx.moveTo(0, -w / 2); ctx.lineTo(len - hl, -w / 2); ctx.lineTo(len - hl, -hw); ctx.lineTo(len, 0);
  ctx.lineTo(len - hl, hw); ctx.lineTo(len - hl, w / 2); ctx.lineTo(0, w / 2); ctx.closePath();
  ctx.lineJoin = "round";
  ctx.lineWidth = 8; ctx.strokeStyle = "rgba(3,6,20,0.9)"; ctx.stroke();
  ctx.shadowColor = col; ctx.shadowBlur = 24;
  ctx.fillStyle = col; ctx.fill();
  ctx.shadowBlur = 0;
  // vạch chạy bên trong mũi tên (dòng lực)
  ctx.save();
  ctx.clip();
  ctx.fillStyle = "rgba(255,255,255,0.55)";
  for (let s = ((t * 140) % 46) - 46; s < len; s += 46) {
    ctx.beginPath(); ctx.moveTo(s, -w); ctx.lineTo(s + 14, 0); ctx.lineTo(s, w); ctx.lineTo(s - 8, w); ctx.lineTo(s + 6, 0); ctx.lineTo(s - 8, -w); ctx.fill();
  }
  ctx.restore();
  ctx.restore();
}

function drawBlueprint(ctx, t) {
  // sao mờ phía sau + phủ màu xanh bản vẽ
  sky.draw(ctx, mkCam(t * 30, 0, 1), null, t, { lens: 0, brightness: 0.45 });
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "rgba(6,13,38,0.78)"); g.addColorStop(0.45, "rgba(10,23,69,0.72)"); g.addColorStop(1, "rgba(4,9,24,0.8)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  // lưới bản vẽ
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

function drawBHIcon(ctx, t) {
  const { bx, by, br } = D;
  // đường sức hấp dẫn: vòng tròn đồng tâm chảy vào trong
  ctx.save();
  ctx.setLineDash([14, 12]);
  for (let i = 0; i < 9; i++) {
    let r = br + 40 + ((i * 115 - t * 55) % 1035 + 1035) % 1035;
    const a = 0.42 * Math.pow(1 - (r - br) / 1100, 1.6);
    ctx.strokeStyle = rgba(100, 210, 255, a);
    ctx.lineWidth = 3;
    ctx.lineDashOffset = t * 30;
    ctx.beginPath(); ctx.arc(bx, by, r, 0, TAU); ctx.stroke();
  }
  ctx.restore();
  // quầng sáng
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  let g = ctx.createRadialGradient(bx, by, br * 0.9, bx, by, br * 2.6);
  g.addColorStop(0, "rgba(255,130,50,0.55)"); g.addColorStop(1, "rgba(255,80,20,0)");
  ctx.fillStyle = g;
  ctx.fillRect(bx - br * 3, by - br * 3, br * 6, br * 6);
  // đĩa bồi tụ (nửa sau)
  const drawDisk = (a0, a1) => {
    for (let i = 0; i < 10; i++) {
      const rr = br * (1.35 + i * 0.09);
      ctx.strokeStyle = rgba(255, 150 - i * 9, 60 - i * 4, 0.75 - i * 0.06);
      ctx.lineWidth = 7;
      ctx.setLineDash([40 + i * 6, 18]);
      ctx.lineDashOffset = -t * (120 - i * 7);
      ctx.beginPath(); ctx.ellipse(bx, by, rr, rr * 0.2, -0.18, a0, a1); ctx.stroke();
    }
    ctx.setLineDash([]);
  };
  drawDisk(Math.PI, TAU);
  ctx.restore();
  ctx.fillStyle = "#000";
  ctx.beginPath(); ctx.arc(bx, by, br, 0, TAU); ctx.fill();
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  ctx.strokeStyle = "rgba(255,225,180,0.95)";
  ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(bx, by, br + 3, 0, TAU); ctx.stroke();
  drawDisk(0, Math.PI);
  ctx.restore();
}

function stretchAt(t) {
  const s1 = easeInOutCubic((t - C.stretch1) / 1.35);
  const s2 = easeInOutCubic((t - C.noodle + 0.1) / 1.2);
  let s = 1 + 0.62 * s1 + 0.36 * s2;
  s *= 1 + 0.02 * Math.sin(t * 5.5) * s1;
  const q = 1 - 0.16 * s1 - 0.08 * s2;
  return { s, q, s1, s2 };
}

function drawDiagram(ctx, t) {
  ctx.save();
  // máy quay "thở" nhẹ trên sơ đồ
  const k = smooth((t - S.stretch.start) / (S.stretch.end - S.stretch.start));
  const z = 1 + 0.045 * k;
  ctx.translate(W / 2, D.axisY);
  ctx.scale(z, z);
  ctx.translate(-W / 2 - 10 * k, -D.axisY);
  drawBlueprint(ctx, t);

  // dải màu: lực hút tăng dần khi lại gần hố đen
  const band = ctx.createLinearGradient(40, 0, 900, 0);
  band.addColorStop(0, "rgba(70,170,255,0.0)");
  band.addColorStop(0.5, "rgba(140,120,255,0.10)");
  band.addColorStop(1, "rgba(255,110,50,0.26)");
  ctx.fillStyle = band;
  ctx.fillRect(40, D.axisY - 150, 900, 300);

  drawBHIcon(ctx, t);
  drawLabel(ctx, "HỐ ĐEN", D.bx - 30, D.by + D.br + 62, { size: 38, color: "#ffb08a", alpha: smooth((t - S.stretch.start - 0.3) / 0.5), weight: 900 });

  const { s, q, s1, s2 } = stretchAt(t);
  const px = D.px;
  const cx = D.headX + 200 * px * s;
  const headX = D.headX, feetX = D.headX + 352 * px * s;
  // bóng mờ: kích thước ban đầu (để so sánh)
  drawAstronaut(ctx, D.headX + 200 * px, D.axisY, px, { rot: -Math.PI / 2, t, alpha: 0.16 * s1, flail: 0.1, reflect: 0 });
  // phi hành gia bị kéo giãn
  drawAstronaut(ctx, cx, D.axisY, px, {
    rot: -Math.PI / 2 + 0.03 * Math.sin(t * 1.3), t, stretch: s, squeeze: q, flail: 0.15 + 0.2 * s1,
    reflect: 0.8, glow: 0.15,
  });

  // mũi tên lực: gần hố đen (chân) bị hút mạnh hơn xa hố đen (đầu)
  const ka = easeOutBack((t - C.arrows) / 0.5);
  const kb = easeOutBack((t - C.arrows - 0.35) / 0.5);
  const ay = D.axisY - 175;
  const hx = headX + 75, fx = Math.min(feetX + 55, 860);
  arrow(ctx, headX + 25, ay, headX + 125, ay, 22, "#53c8ff", ka, t);
  arrow(ctx, feetX - 60, ay, feetX + 170, ay, 30, "#ff7438", kb, t * 1.6);
  drawLabel(ctx, "Lực hút yếu", hx, ay - 62, { size: 38, color: "#8fdcff", alpha: clamp(ka) });
  drawLabel(ctx, "Lực hút mạnh", fx, ay - 66, { size: 42, color: "#ffb08a", alpha: clamp(kb), weight: 800 });
  // đường chỉ dẫn: chênh lệch lực hấp dẫn giữa đầu và chân
  const kd = smooth((t - C.arrows - 0.75) / 0.45);
  if (kd > 0) {
    const ly = ay - 150;
    ctx.save();
    ctx.globalAlpha = kd;
    ctx.strokeStyle = "rgba(235,240,255,0.85)"; ctx.lineWidth = 3;
    ctx.setLineDash([10, 9]); ctx.lineDashOffset = -t * 30;
    ctx.beginPath();
    ctx.moveTo(540 - 150, ly + 26); ctx.lineTo(hx, ay - 100);
    ctx.moveTo(540 + 150, ly + 26); ctx.lineTo(fx, ay - 104);
    ctx.stroke();
    ctx.restore();
    drawLabel(ctx, "CHÊNH LỆCH LỰC HẤP DẪN", 540, ly, { size: 40, color: "#ffffff", alpha: kd, weight: 900, glow: "rgba(120,200,255,0.8)" });
  }

  // mũi tên bị ép hai bên
  const kq = easeOutBack((t - C.squeeze) / 0.45);
  const mid = (headX + feetX) / 2;
  const sq = 6 * Math.sin(t * 6);
  arrow(ctx, mid, D.axisY - 200 - sq, mid, D.axisY - 125, 14, "#b6c2ff", kq, t);
  arrow(ctx, mid, D.axisY + 200 + sq, mid, D.axisY + 125, 14, "#b6c2ff", kq, t);
  drawLabel(ctx, "bị ép lại", mid + 120, D.axisY + 175, { size: 34, color: "#cdd5ff", alpha: clamp(kq) });

  // thước đo chiều dài
  const km = smooth((t - C.stretch1) / 0.4);
  if (km > 0) {
    const yb = D.axisY + 205;
    ctx.save();
    ctx.globalAlpha = km;
    ctx.strokeStyle = "#ffd84a"; ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(headX, yb - 16); ctx.lineTo(headX, yb + 16);
    ctx.moveTo(headX, yb); ctx.lineTo(feetX, yb);
    ctx.moveTo(feetX, yb - 16); ctx.lineTo(feetX, yb + 16);
    ctx.stroke();
    ctx.restore();
    const val = (s / 1).toFixed(1).replace(".", ",");
    drawLabel(ctx, `dài gấp ${val} lần`, (headX + feetX) / 2, yb + 46, { size: 40, color: "#ffe37a", alpha: km, weight: 800 });
  }

  // sợi mì
  const kn = clamp((t - C.noodle) / 0.7);
  if (kn > 0) {
    const y0 = D.axisY + 335, x0 = 110, x1 = 740;
    ctx.save();
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    const path = new Path2D();
    const xe = lerp(x0, x1, easeOutCubic(kn));
    for (let x = x0; x <= xe; x += 6) {
      const y = y0 + Math.sin(x / 34 - t * 5) * 16 * (0.6 + 0.4 * Math.sin(x / 140));
      x === x0 ? path.moveTo(x, y) : path.lineTo(x, y);
    }
    ctx.strokeStyle = "rgba(3,6,20,0.9)"; ctx.lineWidth = 24; ctx.stroke(path);
    ctx.shadowColor = "rgba(255,190,60,0.9)"; ctx.shadowBlur = 18;
    ctx.strokeStyle = "#ffd84a"; ctx.lineWidth = 14; ctx.stroke(path);
    ctx.shadowBlur = 0;
    ctx.strokeStyle = "rgba(255,255,255,0.6)"; ctx.lineWidth = 4;
    ctx.translate(-2, -3); ctx.stroke(path);
    ctx.restore();
    drawLabel(ctx, "≈ sợi mì", 880, y0, { size: 46, color: "#ffe37a", alpha: smooth((t - C.noodle - 0.3) / 0.4), weight: 900 });
  }
  // tia lấp lánh khi thuật ngữ được gọi tên
  const kt = (t - C.term) / 0.9;
  if (kt > 0 && kt < 1) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const rs = mulberry32(42);
    for (let i = 0; i < 26; i++) {
      const ang = rs() * TAU, sp = 120 + rs() * 260;
      const x = cx + Math.cos(ang) * sp * easeOutCubic(kt) * (1 + s * 0.3), y = D.axisY + Math.sin(ang) * sp * easeOutCubic(kt) * 0.7;
      ctx.fillStyle = rgba(255, 220, 120, (1 - kt) * 0.9);
      ctx.beginPath(); ctx.arc(x, y, 3 + rs() * 5, 0, TAU); ctx.fill();
    }
    ctx.restore();
  }
  ctx.restore();
}

// =====================================================================
// CẢNH 4: chân trời sự kiện
// =====================================================================
function camB(t) {
  const e = easeOutCubic((t - C.zoomA) / (C.zoomB - C.zoomA + 0.35));
  const z = lerp(1.25, 2.0, e) * lerp(1, 1.36, easeInOutSine((t - C.zoomB) / (S.ending.start - C.zoomB)));
  return mkCam(0, 34, z, -0.04 + 0.03 * Math.sin(t * 0.35));
}

function astroB(t) {
  const t0 = S.horizon.start + 0.15, tc = C.cross;
  const r = t < tc ? lerp(470, R, easeInOutSine((t - t0) / (tc - t0))) : lerp(R, R * 0.3, easeOutCubic((t - tc) / 1.6));
  const phi = 0.95 + 0.45 * clamp((t - t0) / (tc + 1.6 - t0));
  return { x: r * Math.cos(phi), y: r * Math.sin(phi), r };
}

function horizonRing(ctx, c, t, k, flash = 0, label = 0) {
  if (k <= 0) return;
  ctx.save();
  applyCam(ctx, c);
  ctx.globalCompositeOperation = "lighter";
  const end = TAU * easeOutCubic(k);
  ctx.rotate(t * 0.18 - Math.PI / 2);
  ctx.strokeStyle = rgba(90, 220, 255, 0.28 + 0.3 * flash);
  ctx.lineWidth = (18 + 20 * flash) / c.zoom;
  ctx.beginPath(); ctx.arc(0, 0, R, 0, end); ctx.stroke();
  ctx.strokeStyle = rgba(200, 245, 255, 0.95);
  ctx.lineWidth = (5 + 3 * flash) / c.zoom;
  ctx.setLineDash([26 / c.zoom, 16 / c.zoom]);
  ctx.beginPath(); ctx.arc(0, 0, R, 0, end); ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();
  void label;
}

function shockRing(ctx, c, t, t0) {
  const e = (t - t0) / 0.9;
  if (e <= 0 || e >= 1) return;
  ctx.save();
  applyCam(ctx, c);
  ctx.globalCompositeOperation = "lighter";
  ctx.strokeStyle = rgba(160, 235, 255, 0.85 * (1 - e));
  ctx.lineWidth = (14 * (1 - e) + 2) / c.zoom;
  ctx.beginPath(); ctx.arc(0, 0, R * (1 + 1.4 * easeOutCubic(e)), 0, TAU); ctx.stroke();
  ctx.restore();
}

// Minh hoạ: ánh sáng phát ra bên trong chân trời bị kéo ngược lại (cam),
// ánh sáng ngay bên ngoài vẫn thoát ra được (xanh).
function lightDemo(ctx, c, t, a) {
  if (a <= 0.01) return;
  ctx.save();
  applyCam(ctx, c);
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  const z = c.zoom;
  const comet = (pts, col, w) => {
    for (let k = 1; k < pts.length; k++) {
      const f = k / (pts.length - 1);
      ctx.strokeStyle = rgba(col[0], col[1], col[2], a * f * 0.9);
      ctx.lineWidth = (w * (0.3 + 0.7 * f)) / z;
      ctx.beginPath(); ctx.moveTo(...pts[k - 1]); ctx.lineTo(...pts[k]); ctx.stroke();
    }
    const [hx, hy] = pts[pts.length - 1];
    ctx.fillStyle = rgba(255, 255, 255, a);
    ctx.beginPath(); ctx.arc(hx, hy, (w * 0.75) / z, 0, TAU); ctx.fill();
  };
  for (let i = 0; i < 8; i++) {
    const ang = (i / 8) * TAU + 0.3;
    // bên trong: bay ra, chậm lại, rơi ngược vào
    const P = 1.6;
    const ph0 = (((t - C.capture) + i * 0.23) % P) / P;
    const rIn = (p) => R * (0.5 + 0.44 * Math.sin(Math.PI * clamp(p)));
    const tr = [];
    for (let k = 0; k <= 10; k++) {
      const p = ph0 - (10 - k) * 0.018;
      if (p < 0) continue;
      const rr = rIn(p), aa = ang + 0.18 * p;
      tr.push([rr * Math.cos(aa), rr * Math.sin(aa)]);
    }
    if (tr.length > 1) comet(tr, [255, 140, 60], 17);
    // bên ngoài: thoát ra xa
    const P2 = 1.3;
    const q0 = (((t - C.capture) + i * 0.17) % P2) / P2;
    const ang2 = ang + TAU / 16;
    const tr2 = [];
    for (let k = 0; k <= 10; k++) {
      const q = q0 - (10 - k) * 0.02;
      if (q < 0) continue;
      const rr = R * (1.08 + 1.6 * q);
      tr2.push([rr * Math.cos(ang2), rr * Math.sin(ang2)]);
    }
    if (tr2.length > 1) comet(tr2, [120, 220, 255], 15);
  }
  ctx.restore();
}

function drawWorldB(ctx, t) {
  const c = camB(t);
  const b = bhScreen(c);
  sky.draw(ctx, c, b, t, { lens: 1 });
  bh.draw(ctx, c, t, { spin: 1.1, glow: 1.1 });
  const flash = Math.exp(-Math.pow((t - C.cross) / 0.25, 2));
  horizonRing(ctx, c, t, clamp((t - C.horizonRing) / 0.9), flash);
  shockRing(ctx, c, t, C.cross);
  const ca = smooth((t - C.capture) / 0.6);
  bh.drawRays(ctx, c, t, ca * 0.6, { rot: -0.55, mode: "capture", speed: 620 });
  lightDemo(ctx, c, t, ca * (1 - smooth((t - C.darkA - 0.4) / 0.6)));
  const kc = smooth((t - C.capture - 0.35) / 0.4) * (1 - smooth((t - C.darkA) / 0.5));
  drawLabel(ctx, "ánh sáng bị kéo ngược lại", b.x, b.y - 10, { size: 40, color: "#ffb27a", alpha: kc, weight: 800 });

  // nhãn ranh giới
  const kl = smooth((t - C.boundary) / 0.4) * (1 - smooth((t - C.capture - 0.2) / 0.4));
  if (kl > 0) {
    const ang = -2.45;
    const [px, py] = worldToScreen(c, R * Math.cos(ang), R * Math.sin(ang));
    ctx.save();
    ctx.globalAlpha = kl;
    ctx.strokeStyle = "#bff3ff"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px - 60, py - 90); ctx.lineTo(px - 140, py - 90); ctx.stroke();
    ctx.fillStyle = "#bff3ff"; ctx.beginPath(); ctx.arc(px, py, 7, 0, TAU); ctx.fill();
    ctx.restore();
    drawLabel(ctx, "ranh giới", Math.max(px - 140, 150), py - 128, { size: 40, color: "#bff3ff", alpha: kl, weight: 800 });
  }

  // phi hành gia vượt qua ranh giới
  const a = astroB(t);
  const [sx, sy] = worldToScreen(c, a.x, a.y);
  const fade = smooth((t - C.cross) / 1.1);
  drawAstronaut(ctx, sx, sy, 0.2 * c.zoom, {
    rot: Math.atan2(a.x, -a.y) + c.rot + 0.2 * Math.sin(t * 1.2), t, stretch: 1.18, squeeze: 0.94, flail: 0.8,
    alpha: 1 - 0.95 * fade, red: 0.65 * smooth((t - C.cross + 0.3) / 1.0), reflect: 0.9,
  });
  sky.drawDust(ctx, c, t, 0.8);
  // tối dần trước khi chia màn hình
  const dk = smooth((t - C.darkA) / 1.0);
  if (dk > 0) {
    ctx.fillStyle = rgba(0, 0, 0, 0.72 * dk);
    ctx.fillRect(0, 0, W, H);
  }
}

// =====================================================================
// CẢNH 5: chia đôi màn hình → lặn vào bóng tối → toàn cảnh hố đen
// =====================================================================
function drawShip(ctx, x, y, s, t) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-0.35 + 0.04 * Math.sin(t * 1.3));
  ctx.scale(s, s);
  // động cơ
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  const fl = 0.8 + 0.2 * Math.sin(t * 30);
  const g = ctx.createRadialGradient(-78, 0, 0, -78, 0, 60 * fl);
  g.addColorStop(0, "rgba(120,220,255,0.9)"); g.addColorStop(1, "rgba(60,140,255,0)");
  ctx.fillStyle = g; ctx.fillRect(-150, -60, 100, 120);
  ctx.restore();
  ctx.lineJoin = "round";
  ctx.lineWidth = 6; ctx.strokeStyle = "#141a33";
  // cánh
  ctx.fillStyle = "#ff8a3d";
  ctx.beginPath(); ctx.moveTo(-40, -20); ctx.lineTo(-70, -62); ctx.lineTo(-20, -22); ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-40, 20); ctx.lineTo(-70, 62); ctx.lineTo(-20, 22); ctx.closePath(); ctx.fill(); ctx.stroke();
  // thân
  ctx.fillStyle = "#e9edf8";
  ctx.beginPath(); ctx.ellipse(0, 0, 80, 32, 0, 0, TAU); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#c9d2e6"; ctx.fillRect(-72, -5, 50, 10);
  // cửa sổ
  ctx.fillStyle = "#16204a";
  ctx.beginPath(); ctx.arc(34, -2, 17, 0, TAU); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "rgba(120,220,255,0.85)";
  ctx.beginPath(); ctx.arc(30, -7, 6, 0, TAU); ctx.fill();
  ctx.restore();
}

function observerPanel(ctx, t, shift) {
  const view = { vx: shift, vy: 0, vw: 540, vh: H };
  const c = mkCam(0, 0, 0.5, 0.02, 270 + shift, 860, view);
  const b = bhScreen(c);
  sky.draw(ctx, c, b, t, { lens: 1, brightness: 0.9 });
  bh.draw(ctx, c, t, { spin: 1 });
  horizonRing(ctx, c, t, 1, 0);
  // phi hành gia "đóng băng" sát chân trời: chậm dần, đỏ dần, mờ dần
  const tl = t - C.split;
  const tFrozen = C.split + (1 - Math.exp(-tl * 1.3)) / 1.3; // thời gian của phi hành gia chậm lại
  const rr = R * (1.12 + 1.3 * Math.exp(-tl * 1.5));
  const phi = 0.85;
  const [sx, sy] = worldToScreen(c, rr * Math.cos(phi), rr * Math.sin(phi));
  const red = smooth((tl - 0.2) / 2.0);
  const alpha = lerp(1, 0.1, smooth((tl - 0.4) / 2.2));
  // tầm nhìn từ tàu quan sát
  const shipX = 120 + shift, shipY = 1190;
  ctx.save();
  ctx.strokeStyle = rgba(140, 230, 255, 0.55);
  ctx.lineWidth = 3;
  ctx.setLineDash([12, 12]);
  ctx.lineDashOffset = -t * 40;
  ctx.beginPath(); ctx.moveTo(shipX + 20, shipY - 20); ctx.lineTo(sx, sy); ctx.stroke();
  ctx.restore();
  drawAstronaut(ctx, sx, sy, 0.5 * c.zoom, {
    rot: Math.atan2(rr * Math.cos(phi), -rr * Math.sin(phi)) + 0.2, t: tFrozen, flail: 0.6,
    alpha, red, reflect: 0.6, glow: 0.3 * (1 - red),
  });
  drawShip(ctx, shipX, shipY, 0.85, t);
  sky.drawDust(ctx, c, t, 0.6);
  const kf = smooth((t - C.fade) / 0.4);
  const g = ctx.createLinearGradient(shift + 120, 0, shift + 420, 0);
  g.addColorStop(0, "#ffd1a8"); g.addColorStop(1, "#ff4a2a");
  drawLabel(ctx, "mờ dần · đỏ dần", 270 + shift, 1060, { size: 38, color: g, alpha: kf, weight: 800 });
}

function astroC(t) {
  const t0 = C.split - 0.1;
  const r = t < C.cross2 ? lerp(R * 2.1, R, easeInOutSine((t - t0) / (C.cross2 - t0))) : lerp(R, R * 0.25, easeOutCubic((t - C.cross2) / 2.2));
  const phi = 2.25 + 0.35 * clamp((t - t0) / 3);
  return { x: r * Math.cos(phi), y: r * Math.sin(phi) };
}

function innerSwirl(ctx, cx, cy, amount, t, vx = 0, vw = W) {
  if (amount <= 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = "lighter";
  const r = mulberry32(99);
  for (let i = 0; i < 160; i++) {
    const arm = i % 3;
    const u = r();
    const rad = 30 + Math.pow(u, 0.8) * 620;
    const ang = arm * (TAU / 3) + Math.log(rad) * 2.1 - t * 1.6 + r() * 0.5;
    const x = cx + Math.cos(ang) * rad, y = cy + Math.sin(ang) * rad * 1.05;
    const s = 2 + r() * 5;
    ctx.fillStyle = r() < 0.5 ? rgba(150, 110, 255, 0.5 * amount) : rgba(90, 190, 255, 0.45 * amount);
    ctx.beginPath(); ctx.arc(x, y, s, 0, TAU); ctx.fill();
  }
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, 520);
  g.addColorStop(0, rgba(120, 80, 255, 0.28 * amount));
  g.addColorStop(1, "rgba(40,20,120,0)");
  ctx.fillStyle = g;
  ctx.fillRect(vx, 0, vw, H);
  ctx.restore();
}

function travelerPanel(ctx, t, vx, vw, ax) {
  const view = { vx, vy: 0, vw, vh: H };
  const a = astroC(t);
  const dive = clamp((t - C.merge - 0.25) / (C.back - C.merge - 0.3));
  const zoom = logLerp(1.3, 30, Math.pow(dive, 2.2));
  const f = smooth(dive * 1.6);
  const c = mkCam(lerp(a.x * 0.45, 0, f), lerp(a.y * 0.45, 0, f), zoom, 0.05 * Math.sin(t * 0.4) + dive * 1.2, ax, 860, view);
  const b = bhScreen(c);
  sky.draw(ctx, c, b, t, { lens: 1 });
  bh.draw(ctx, c, t, { spin: 1 });
  horizonRing(ctx, c, t, 1, Math.exp(-Math.pow((t - C.cross2) / 0.25, 2)));
  shockRing(ctx, c, t, C.cross2);
  const [sx, sy] = worldToScreen(c, a.x, a.y);
  drawAstronaut(ctx, sx, sy, 0.3 * c.zoom, {
    rot: Math.atan2(a.x, -a.y) + c.rot, t, flail: 0.5, reflect: 0.9, stretch: 1.1,
    alpha: 1 - smooth((dive - 0.25) / 0.3), glow: 0.35,
  });
  // bên trong bóng tối: xoáy ánh sáng mờ ảo — "bí ẩn"
  innerSwirl(ctx, ax, 860, smooth((zoom - 3) / 6), t, vx, vw);
  sky.drawDust(ctx, c, t, 0.7 * (1 - dive));
}

function divider(ctx, t, a) {
  if (a <= 0.01) return;
  const h = H * easeOutCubic((t - C.split) / 0.5);
  ctx.save();
  ctx.globalAlpha = a;
  ctx.globalCompositeOperation = "lighter";
  const g = ctx.createLinearGradient(520, 0, 560, 0);
  g.addColorStop(0, "rgba(90,200,255,0)"); g.addColorStop(0.5, "rgba(140,225,255,0.55)"); g.addColorStop(1, "rgba(90,200,255,0)");
  ctx.fillStyle = g;
  ctx.fillRect(520, H / 2 - h / 2, 40, h);
  ctx.fillStyle = "rgba(235,250,255,0.95)";
  ctx.fillRect(538, H / 2 - h / 2, 4, h);
  const py = (t * 520) % H;
  const pg = ctx.createRadialGradient(540, py, 0, 540, py, 40);
  pg.addColorStop(0, "rgba(255,255,255,0.9)"); pg.addColorStop(1, "rgba(120,220,255,0)");
  ctx.fillStyle = pg;
  ctx.fillRect(500, py - 40, 80, 80);
  ctx.restore();
}

function panelLabels(ctx, t) {
  if (t < S.ending.start || t >= C.back) return;
  const m = easeInOutCubic((t - C.merge) / 0.6);
  const kl = smooth((t - C.split - 0.25) / 0.4) * (1 - m);
  drawLabel(ctx, "NGƯỜI Ở XA", 270, 250, { size: 52, color: "#9fe6ff", alpha: kl, weight: 900 });
  drawLabel(ctx, "nhìn thấy bạn", 270, 318, { size: 36, color: "#e2f2ff", alpha: kl, weight: 700 });
  drawLabel(ctx, "BẠN", 810, 250, { size: 52, color: "#ffb47a", alpha: kl, weight: 900 });
  drawLabel(ctx, "trải qua", 810, 318, { size: 36, color: "#ffe9d6", alpha: kl, weight: 700 });
}

function drawEnding(ctx, t) {
  if (t < C.back) {
    const m = easeInOutCubic((t - C.merge) / 0.6);
    if (m < 1) {
      ctx.save();
      ctx.beginPath(); ctx.rect(-540 * m, 0, 540, H); ctx.clip();
      observerPanel(ctx, t, -540 * m);
      ctx.restore();
    }
    const vx = lerp(540, 0, m);
    ctx.save();
    ctx.beginPath(); ctx.rect(vx, 0, W - vx, H); ctx.clip();
    travelerPanel(ctx, t, vx, W - vx, lerp(810, 540, m));
    ctx.restore();
    divider(ctx, t, 1 - m);
    const fadeIn = 1 - smooth((t - C.split) / 0.55);
    if (fadeIn > 0) { ctx.fillStyle = rgba(0, 0, 0, 0.72 * fadeIn); ctx.fillRect(0, 0, W, H); }
  } else {
    // kéo máy ra từ bóng tối: toàn cảnh hố đen
    const e = clamp((t - C.back) / 1.25);
    const hold = easeInOutSine((t - C.back - 1.25) / (30 - C.back - 1.25));
    const zoom = logLerp(30, 1.12, easeOutExpo(e)) * lerp(1, 1.09, hold);
    const ay = lerp(860, 960, easeOutCubic(e));
    const c = mkCam(0, lerp(0, 70, easeOutCubic(e)), zoom, lerp(1.2 + 0.05 * Math.sin(t * 0.4), 0.0, easeOutCubic(e)) - 0.03 * hold, W / 2, ay);
    const b = bhScreen(c);
    sky.draw(ctx, c, b, t, { lens: 1 });
    bh.draw(ctx, c, t, { spin: 1.05, glow: 1.15 + 0.2 * Math.sin(t * 1.5), ringBoost: 1.15 });
    innerSwirl(ctx, W / 2, ay, smooth((zoom - 3) / 6), t);
    lensFlare(ctx, b.x, b.y, 0.18 + 0.5 * Math.exp(-Math.pow((t - C.back - 0.5) / 0.5, 2)), 1200);
    sky.drawDust(ctx, c, t, 1);
    const fl = Math.exp(-Math.pow((t - C.back - 0.05) / 0.22, 2));
    if (fl > 0.01) {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";
      const g = ctx.createRadialGradient(b.x, b.y, 0, b.x, b.y, 900);
      g.addColorStop(0, rgba(255, 220, 180, 0.55 * fl)); g.addColorStop(1, "rgba(255,150,80,0)");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.restore();
    }
  }
}

// =====================================================================
// Lớp phủ chung: viền tối, dải tối cho chữ, hạt phim
// =====================================================================
const grain = [0, 1, 2].map((k) => {
  const c = makeCanvas(256, 256);
  const g = c.getContext("2d");
  const img = g.createImageData(256, 256);
  const r = mulberry32(500 + k);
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
  v.addColorStop(1, "rgba(0,0,0,0.62)");
  ctx.fillStyle = v;
  ctx.fillRect(0, 0, W, H);
  const top = ctx.createLinearGradient(0, 0, 0, 440);
  top.addColorStop(0, "rgba(0,0,10,0.5)");
  top.addColorStop(1, "rgba(0,0,10,0)");
  ctx.fillStyle = top;
  ctx.fillRect(0, 0, W, 440);
  const bot = ctx.createLinearGradient(0, 1250, 0, H);
  bot.addColorStop(0, "rgba(0,0,10,0)");
  bot.addColorStop(1, "rgba(0,0,10,0.5)");
  ctx.fillStyle = bot;
  ctx.fillRect(0, 1250, W, H - 1250);
  // hạt phim nhẹ (chống dải màu trong vùng tối)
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
let diagLayer = null;

export function renderFrame(ctx, t, frame = Math.round(t * 30)) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.clearRect(0, 0, W, H);

  if (t < C.scanA) {
    drawWorldA(ctx, t);
  } else if (t < C.scanB) {
    // vạch quét: phía trên là sơ đồ, phía dưới là cảnh điện ảnh
    drawWorldA(ctx, t);
    const ly = H * easeInOutCubic((t - C.scanA) / (C.scanB - C.scanA));
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, W, ly); ctx.clip();
    drawDiagram(ctx, t);
    ctx.restore();
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const g = ctx.createLinearGradient(0, ly - 70, 0, ly + 20);
    g.addColorStop(0, "rgba(80,200,255,0)"); g.addColorStop(0.85, "rgba(120,220,255,0.55)"); g.addColorStop(1, "rgba(80,200,255,0)");
    ctx.fillStyle = g; ctx.fillRect(0, ly - 70, W, 90);
    ctx.fillStyle = "rgba(230,250,255,1)"; ctx.fillRect(0, ly - 3, W, 5);
    ctx.restore();
  } else if (t < C.zoomA) {
    drawDiagram(ctx, t);
  } else if (t < C.zoomB + 0.25) {
    // zoom xuyên qua biểu tượng hố đen vào hố đen thật
    drawWorldB(ctx, t);
    if (!diagLayer) diagLayer = makeCanvas(W, H);
    const d = diagLayer.getContext("2d");
    d.setTransform(1, 0, 0, 1, 0, 0);
    d.clearRect(0, 0, W, H);
    drawDiagram(d, t);
    const e = clamp((t - C.zoomA) / (C.zoomB + 0.25 - C.zoomA));
    const s = 1 + 3.2 * easeInCubic(e);
    const target = bhScreen(camB(t));
    ctx.save();
    ctx.globalAlpha = 1 - smooth(e * 1.15);
    ctx.translate(lerp(D.bx, target.x, e), lerp(D.by, target.y, e));
    ctx.scale(s, s);
    ctx.translate(-D.bx, -D.by);
    ctx.drawImage(diagLayer, 0, 0);
    ctx.restore();
  } else if (t < S.ending.start) {
    drawWorldB(ctx, t);
  } else {
    drawEnding(ctx, t);
  }

  overlays(ctx, t, frame);
  panelLabels(ctx, t);

  // ---- chữ trên màn hình
  drawHeadline(ctx, S.hook.headline, t, 0.12, S.hook.end - 0.05, "pop");
  drawHeadline(ctx, S.gravity.headline, t, S.gravity.start + 0.12, C.scanA + 0.05, "warp");
  drawHeadline(ctx, S.stretch.headline, t, C.scanA + 0.3, C.zoomA + 0.05, "stretch", { pulseAt: C.term });
  drawHeadline(ctx, S.horizon.headline, t, chunkT("horizon", 0) + 0.1, S.ending.start - 0.12, "glow", { color: ["#ffffff", "#c4f4ff"] });
  drawHeadline(ctx, S.ending.headline, t, C.endTitle, 30.5, "shimmer", { size0: 104 });
  drawSubtitle(ctx, activeChunk(t), t);
}

export { C, S };
