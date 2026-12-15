// Nhân vật phi hành gia — MỘT thiết kế duy nhất dùng cho toàn bộ video.
// Vẽ vào canvas phụ (độ phân giải theo kích thước thật trên màn hình) rồi ghép vào cảnh,
// để có thể kéo giãn, nhuộm đỏ (dịch chuyển đỏ) và làm mờ dần mà không lỗi đường viền.
import { makeCanvas, noise1, clamp, TAU } from "./util.js";

const INK = "#141a33";
const SUIT = "#f5f7fc";
const SUIT_SHADE = "#c9d2e6";
const ACCENT = "#ff8a3d";
const off = makeCanvas(16, 16);
const octx = off.getContext("2d");

// Khung xương cục bộ: đầu ở -Y, chân ở +Y. Chiều cao tổng ~ 250 đơn vị.
export const ASTRO_HEIGHT = 250;

function limb(g, pts, width) {
  g.lineCap = "round";
  g.lineJoin = "round";
  g.beginPath();
  pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.strokeStyle = INK;
  g.lineWidth = width + 10;
  g.stroke();
  g.strokeStyle = SUIT;
  g.lineWidth = width;
  g.stroke();
  // bóng đổ một bên
  g.save();
  g.translate(3, 3);
  g.strokeStyle = "rgba(150,165,200,0.55)";
  g.lineWidth = width * 0.35;
  g.beginPath();
  pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.stroke();
  g.restore();
}

function rr(g, x, y, w, h, r) {
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}

function body(g, t, o) {
  const fl = o.flail ?? 0.3; // mức độ chới với tay chân
  const n = (k) => noise1(t * 0.9 + k * 10);
  const armL = -0.9 - fl * (0.9 + 0.6 * n(1)) + 0.15 * Math.sin(t * 1.4);
  const armR = 0.9 + fl * (0.9 + 0.6 * n(2)) - 0.15 * Math.sin(t * 1.2 + 1);
  const elbL = 0.5 + 0.4 * n(3), elbR = -0.5 - 0.4 * n(4);
  const legL = 0.12 + fl * 0.35 * n(5), legR = -0.12 - fl * 0.35 * n(6);
  const kneeL = 0.2 + fl * 0.5 * Math.abs(n(7)), kneeR = -0.2 - fl * 0.5 * Math.abs(n(8));

  const seg = (x, y, a, len) => [x + Math.sin(a) * len, y + Math.cos(a) * len];

  // ba lô
  rr(g, -64, -72, 128, 118, 22);
  g.fillStyle = SUIT_SHADE; g.fill();
  g.lineWidth = 6; g.strokeStyle = INK; g.stroke();
  g.fillStyle = "#9aa6c4";
  rr(g, -54, -60, 14, 80, 6); g.fill();
  rr(g, 40, -60, 14, 80, 6); g.fill();

  // chân
  const hipL = [-24, 40], hipR = [24, 40];
  const kL = seg(...hipL, legL, 44), kR = seg(...hipR, legR, 44);
  const fL = seg(...kL, legL + kneeL, 40), fR = seg(...kR, legR + kneeR, 40);
  limb(g, [hipL, kL, fL], 34);
  limb(g, [hipR, kR, fR], 34);
  for (const [f, a] of [[fL, legL + kneeL], [fR, legR + kneeR]]) {
    g.save(); g.translate(f[0], f[1]); g.rotate(-a);
    rr(g, -22, -6, 44, 26, 10);
    g.fillStyle = "#5d6683"; g.fill(); g.lineWidth = 6; g.strokeStyle = INK; g.stroke();
    g.fillStyle = ACCENT; g.fillRect(-20, 10, 40, 5);
    g.restore();
  }

  // tay
  const shL = [-50, -40], shR = [50, -40];
  const eL = seg(...shL, armL, 40), eR = seg(...shR, armR, 40);
  const hL = seg(...eL, armL + elbL, 36), hR = seg(...eR, armR + elbR, 36);
  limb(g, [shL, eL, hL], 28);
  limb(g, [shR, eR, hR], 28);
  for (const h of [hL, hR]) {
    g.beginPath(); g.arc(h[0], h[1], 15, 0, TAU);
    g.fillStyle = "#8f9bbb"; g.fill(); g.lineWidth = 6; g.strokeStyle = INK; g.stroke();
  }

  // thân
  rr(g, -52, -66, 104, 118, 30);
  const tg = g.createLinearGradient(-52, 0, 52, 0);
  tg.addColorStop(0, "#ffffff"); tg.addColorStop(0.7, SUIT); tg.addColorStop(1, SUIT_SHADE);
  g.fillStyle = tg; g.fill();
  g.lineWidth = 7; g.strokeStyle = INK; g.stroke();
  // thắt lưng cam
  g.fillStyle = ACCENT; g.fillRect(-48, 26, 96, 12);
  g.strokeStyle = INK; g.lineWidth = 4; g.strokeRect(-48, 26, 96, 12);
  // bảng điều khiển ngực
  rr(g, -28, -30, 56, 40, 9);
  g.fillStyle = "#26304f"; g.fill(); g.lineWidth = 5; g.strokeStyle = INK; g.stroke();
  const blink = (p) => (Math.sin(t * 5 + p) > 0 ? 1 : 0.35);
  [["#ff4d5e", -14, 1], ["#3dff9a", 0, 2.1], ["#43d3ff", 14, 3.7]].forEach(([c, x, p]) => {
    g.globalAlpha = blink(p);
    g.fillStyle = c; g.beginPath(); g.arc(x, -18, 5, 0, TAU); g.fill();
  });
  g.globalAlpha = 1;
  g.fillStyle = "#7d8bb3"; g.fillRect(-18, -6, 36, 4); g.fillRect(-18, 1, 24, 4);
  // huy hiệu vai
  g.beginPath(); g.arc(-34, -46, 9, 0, TAU);
  g.fillStyle = "#3b5bdb"; g.fill(); g.lineWidth = 3; g.strokeStyle = INK; g.stroke();
  g.fillStyle = ACCENT; g.beginPath(); g.arc(-34, -46, 3.5, 0, TAU); g.fill();

  // cổ mũ
  g.beginPath(); g.ellipse(0, -66, 40, 12, 0, 0, TAU);
  g.fillStyle = "#aeb8d3"; g.fill(); g.lineWidth = 6; g.strokeStyle = INK; g.stroke();

  // mũ bảo hiểm
  g.beginPath(); g.arc(0, -112, 58, 0, TAU);
  const hg = g.createRadialGradient(-18, -132, 8, 0, -112, 62);
  hg.addColorStop(0, "#ffffff"); hg.addColorStop(0.75, SUIT); hg.addColorStop(1, SUIT_SHADE);
  g.fillStyle = hg; g.fill(); g.lineWidth = 7; g.strokeStyle = INK; g.stroke();
  // đèn + ăng-ten
  g.fillStyle = "#c3cbe0"; rr(g, 34, -170, 18, 22, 5); g.fill(); g.lineWidth = 4; g.strokeStyle = INK; g.stroke();
  g.beginPath(); g.moveTo(-26, -164); g.lineTo(-36, -194); g.lineWidth = 4; g.stroke();
  g.fillStyle = Math.sin(t * 3) > 0 ? "#ff5b5b" : "#7a2a2a";
  g.beginPath(); g.arc(-36, -196, 6, 0, TAU); g.fill(); g.lineWidth = 3; g.stroke();

  // kính mũ
  g.save();
  g.beginPath(); g.ellipse(4, -110, 42, 36, 0, 0, TAU);
  const vg = g.createLinearGradient(-30, -146, 40, -74);
  vg.addColorStop(0, "#2b2f6b"); vg.addColorStop(0.55, "#121637"); vg.addColorStop(1, "#060818");
  g.fillStyle = vg; g.fill();
  g.clip();
  // phản chiếu đĩa bồi tụ (màu cam) trên kính
  const refl = o.reflect ?? 0.7;
  if (refl > 0) {
    const rg = g.createRadialGradient(22, -88, 2, 22, -88, 46);
    rg.addColorStop(0, `rgba(255,170,80,${0.85 * refl})`);
    rg.addColorStop(0.5, `rgba(255,90,30,${0.4 * refl})`);
    rg.addColorStop(1, "rgba(255,60,20,0)");
    g.fillStyle = rg; g.fillRect(-50, -150, 100, 90);
    g.strokeStyle = `rgba(255,210,150,${0.7 * refl})`;
    g.lineWidth = 3;
    g.beginPath(); g.ellipse(18, -86, 30, 6, -0.15, 0, TAU); g.stroke();
  }
  // vệt sáng phản chiếu
  g.strokeStyle = "rgba(255,255,255,0.85)"; g.lineWidth = 7; g.lineCap = "round";
  g.beginPath(); g.arc(4, -110, 30, Math.PI * 1.08, Math.PI * 1.42); g.stroke();
  g.lineWidth = 4;
  g.beginPath(); g.arc(4, -110, 30, Math.PI * 1.5, Math.PI * 1.56); g.stroke();
  g.restore();
  g.beginPath(); g.ellipse(4, -110, 42, 36, 0, 0, TAU);
  g.lineWidth = 6; g.strokeStyle = "#f2c14e"; g.stroke();
  g.lineWidth = 3; g.strokeStyle = INK; g.beginPath(); g.ellipse(4, -110, 46, 40, 0, 0, TAU); g.stroke();
}

/**
 * Vẽ phi hành gia.
 * @param x,y   vị trí tâm thân (toạ độ màn hình)
 * @param px    số pixel cho 1 đơn vị (chiều cao trên màn hình ≈ px·250)
 * @param o     { rot, t, stretch, squeeze, alpha, red, flail, reflect }
 */
export function drawAstronaut(ctx, x, y, px, o = {}) {
  const { rot = 0, t = 0, stretch = 1, squeeze = 1, alpha = 1, red = 0, glow = 0 } = o;
  if (alpha <= 0.003 || px <= 0.005) return;
  const sx = px * squeeze, sy = px * stretch;
  const w = Math.ceil(300 * sx + 20), h = Math.ceil(470 * sy + 20);
  if (off.width < w || off.height < h) {
    off.width = Math.max(off.width, w);
    off.height = Math.max(off.height, h);
  }
  octx.setTransform(1, 0, 0, 1, 0, 0);
  octx.globalCompositeOperation = "source-over";
  octx.globalAlpha = 1;
  octx.clearRect(0, 0, w, h);
  octx.translate(w / 2, h / 2 + 20 * sy);
  octx.scale(sx, sy);
  body(octx, t, o);
  octx.setTransform(1, 0, 0, 1, 0, 0);
  if (red > 0) {
    // dịch chuyển đỏ: ánh sáng từ phi hành gia bị kéo dài bước sóng
    octx.globalCompositeOperation = "source-atop";
    octx.fillStyle = `rgba(200,20,0,${clamp(red) * 0.82})`;
    octx.fillRect(0, 0, w, h);
    octx.globalCompositeOperation = "source-over";
  }
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  if (glow > 0) {
    ctx.globalAlpha = alpha * glow;
    ctx.globalCompositeOperation = "lighter";
    const gr = ctx.createRadialGradient(0, 0, 0, 0, 0, 220 * px * Math.max(stretch, 1));
    gr.addColorStop(0, "rgba(120,200,255,0.5)");
    gr.addColorStop(1, "rgba(120,200,255,0)");
    ctx.fillStyle = gr;
    ctx.fillRect(-300 * px, -300 * px * stretch, 600 * px, 600 * px * stretch);
    ctx.globalCompositeOperation = "source-over";
  }
  ctx.globalAlpha = alpha;
  ctx.drawImage(off, 0, 0, w, h, -w / 2, -h / 2 - 20 * sy, w, h); // gốc toạ độ cục bộ trùng (x, y)
  ctx.restore();
}
