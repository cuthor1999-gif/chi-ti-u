// Sao neutron: quả cầu nóng trắng–xanh có bề mặt quay (chiếu 3D → 2D), mũ cực từ nóng,
// đường sức từ lưỡng cực và hai chùm sóng vô tuyến phát ra từ hai cực từ.
//
// Hệ trục của sao: trục quay = trục y. Trục từ lệch α so với trục quay.
// Người xem nhìn theo trục z; trục quay nghiêng về phía người xem một góc i.
// Khi α + i = 90°, chùm tia quét qua người xem mỗi vòng quay → một "nhịp" (sao xung).
import { TAU, clamp, mulberry32, rgba } from "./util.js";

export const ALPHA = 1.0; // độ lệch trục từ (rad)
export const INCL = Math.PI / 2 - ALPHA; // độ nghiêng trục quay về phía người xem

const rnd = mulberry32(404);
const PATCHES = Array.from({ length: 70 }, () => {
  const u = rnd() * 2 - 1, lon = rnd() * TAU;
  const s = Math.sqrt(1 - u * u);
  return { p: [s * Math.cos(lon), u, s * Math.sin(lon)], size: 0.06 + rnd() * 0.16, b: rnd() < 0.55 ? 1 : -1, a: 0.25 + rnd() * 0.5 };
});

/** quay quanh trục y (góc s) rồi nghiêng về phía người xem (góc i quanh trục x) */
export function toView([x, y, z], s, i = INCL) {
  const c = Math.cos(s), n = Math.sin(s);
  const x1 = x * c + z * n, z1 = -x * n + z * c;
  const ci = Math.cos(i), si = Math.sin(i);
  return [x1, y * ci - z1 * si, y * si + z1 * ci];
}

/** trục từ và hai vector vuông góc, trong hệ người xem */
export function magFrame(s, alpha = ALPHA, i = INCL) {
  const m = toView([Math.sin(alpha), Math.cos(alpha), 0], s, i);
  const e1 = toView([Math.cos(alpha), -Math.sin(alpha), 0], s, i);
  const e2 = toView([0, 0, 1], s, i);
  return { m, e1, e2 };
}

/**
 * Vẽ sao neutron tại (x, y) bán kính r (pixel màn hình).
 * o.spin: góc quay; o.glow: độ sáng quầng; o.hot: độ sáng mũ cực từ; o.tint: 0 xanh → 1 vàng;
 * o.stretch: {k, ang} biến dạng thuỷ triều; o.alpha: độ trong suốt tổng.
 */
export function drawNS(ctx, x, y, r, t, o = {}) {
  const { spin = 0, glow = 1, hot = 1, stretch = null, alpha = 1, i = INCL, magAlpha = ALPHA, halo = 3.4 } = o;
  if (alpha <= 0.01 || r < 0.5) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.translate(x, y);
  // quầng sáng
  ctx.globalCompositeOperation = "lighter";
  const hr = r * halo * (1 + 0.04 * Math.sin(t * 5.3));
  let g = ctx.createRadialGradient(0, 0, r * 0.6, 0, 0, hr);
  g.addColorStop(0, rgba(150, 205, 255, 0.55 * glow));
  g.addColorStop(0.35, rgba(90, 150, 255, 0.2 * glow));
  g.addColorStop(1, "rgba(40,80,255,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(0, 0, hr, 0, TAU); ctx.fill();
  ctx.globalCompositeOperation = "source-over";
  if (stretch) { ctx.rotate(stretch.ang); ctx.scale(1 + stretch.k, 1 - stretch.k * 0.35); ctx.rotate(-stretch.ang); }
  // thân sao
  g = ctx.createRadialGradient(-r * 0.3, -r * 0.35, r * 0.05, 0, 0, r);
  g.addColorStop(0, "#ffffff");
  g.addColorStop(0.45, "#d8ecff");
  g.addColorStop(0.85, "#79a8f2");
  g.addColorStop(1, "#4d74d8");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
  // vân bề mặt (quay theo sao) — cho thấy chuyển động quay
  ctx.save();
  ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.clip();
  for (const P of PATCHES) {
    const [px, py, pz] = toView(P.p, spin, i);
    if (pz <= 0.02) continue;
    const rr = P.size * r;
    ctx.save();
    ctx.translate(px * r, -py * r);
    ctx.rotate(Math.atan2(-py, px));
    ctx.scale(Math.max(0.15, pz), 1);
    ctx.globalAlpha = alpha * P.a * Math.min(1, pz * 2.2);
    ctx.fillStyle = P.b > 0 ? "rgba(255,255,255,0.9)" : "rgba(40,70,170,0.55)";
    ctx.beginPath(); ctx.arc(0, 0, rr, 0, TAU); ctx.fill();
    ctx.restore();
  }
  // mũ cực từ nóng sáng
  const { m } = magFrame(spin, magAlpha, i);
  for (const sgn of [1, -1]) {
    const mx = m[0] * sgn, my = m[1] * sgn, mz = m[2] * sgn;
    if (mz <= 0) continue;
    const hx = mx * r, hy = -my * r;
    ctx.globalAlpha = alpha * clamp(mz * 2.5) * hot;
    ctx.globalCompositeOperation = "lighter";
    const hg = ctx.createRadialGradient(hx, hy, 0, hx, hy, r * 0.42);
    hg.addColorStop(0, "rgba(255,255,255,1)");
    hg.addColorStop(0.4, "rgba(170,240,255,0.6)");
    hg.addColorStop(1, "rgba(120,200,255,0)");
    ctx.fillStyle = hg;
    ctx.fillRect(hx - r * 0.5, hy - r * 0.5, r, r);
    ctx.globalCompositeOperation = "source-over";
  }
  ctx.restore();
  // viền sáng (rim)
  ctx.globalAlpha = alpha;
  ctx.globalCompositeOperation = "lighter";
  g = ctx.createRadialGradient(0, 0, r * 0.82, 0, 0, r * 1.05);
  g.addColorStop(0, "rgba(120,200,255,0)");
  g.addColorStop(0.8, rgba(170, 225, 255, 0.55 * glow));
  g.addColorStop(1, "rgba(120,200,255,0)");
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(0, 0, r * 1.05, 0, TAU); ctx.fill();
  ctx.restore();
}

/**
 * Đường sức từ lưỡng cực r = L·sin²θ, vẽ theo phối cảnh (phần sau sao bị che).
 * Gọi 2 lần: back=true trước khi vẽ sao, back=false sau khi vẽ sao.
 */
export function drawField(ctx, x, y, r, spin, t, o = {}) {
  const { amount = 1, back = false, Ls = [1.7, 2.4, 3.3, 4.5], nAz = 6, width = 3, color = [110, 225, 255], flow = 1 } = o;
  if (amount <= 0.01) return;
  const { m, e1, e2 } = magFrame(spin);
  ctx.save();
  ctx.translate(x, y);
  ctx.globalCompositeOperation = "lighter";
  ctx.lineCap = "round";
  for (const L of Ls) {
    const th0 = Math.asin(Math.min(1, Math.sqrt(1 / L)));
    for (let k = 0; k < nAz; k++) {
      const psi = (k / nAz) * TAU + 0.3;
      const cp = Math.cos(psi), sp = Math.sin(psi);
      let prev = null;
      const N = 46;
      for (let j = 0; j <= N; j++) {
        const th = th0 + ((Math.PI - 2 * th0) * j) / N;
        const rr = L * Math.sin(th) ** 2;
        const a = Math.sin(th) * cp, b = Math.sin(th) * sp, c = Math.cos(th);
        const X = rr * (a * e1[0] + b * e2[0] + c * m[0]);
        const Y = rr * (a * e1[1] + b * e2[1] + c * m[1]);
        const Z = rr * (a * e1[2] + b * e2[2] + c * m[2]);
        const hidden = Z < 0 && X * X + Y * Y < 1;
        const isBack = Z < 0;
        const cur = { X: X * r, Y: -Y * r, ok: !hidden && isBack === back, Z, j };
        if (prev && prev.ok && cur.ok) {
          // "dòng chảy" sáng chạy dọc đường sức
          const pulse = 0.55 + 0.45 * Math.sin(j * 0.55 - t * 7 * flow + L * 2 + k);
          const depth = 0.55 + 0.45 * clamp((Z + 1) / 2);
          const al = amount * depth * pulse * (0.5 + 0.5 / L) * (back ? 0.55 : 1);
          ctx.strokeStyle = rgba(color[0], color[1], color[2], Math.min(1, al));
          ctx.lineWidth = width * (0.7 + 0.6 / L);
          ctx.beginPath(); ctx.moveTo(prev.X, prev.Y); ctx.lineTo(cur.X, cur.Y); ctx.stroke();
        }
        prev = cur;
      }
    }
  }
  ctx.restore();
}

/**
 * Hai chùm sóng vô tuyến dọc trục từ. Trả về độ "chớp" khi một chùm hướng thẳng vào người xem.
 * front=false: chỉ vẽ chùm hướng ra sau; front=true: chùm hướng về phía trước.
 */
export function drawBeams(ctx, x, y, r, spin, o = {}) {
  const { amount = 1, len = 1500, front = true, half = 0.17 } = o;
  if (amount <= 0.01) return;
  const { m } = magFrame(spin);
  ctx.save();
  ctx.translate(x, y);
  ctx.globalCompositeOperation = "lighter";
  for (const sgn of [1, -1]) {
    const dx = m[0] * sgn, dy = -m[1] * sgn, dz = m[2] * sgn;
    if ((dz >= 0) !== front) continue;
    const l = Math.hypot(dx, dy);
    const ux = dx / (l || 1), uy = dy / (l || 1);
    const L = len * l + r * 0.6;
    const w0 = r * 0.32, w1 = Math.max(w0, len * Math.tan(half) * (0.45 + 0.55 * l) + Math.abs(dz) * len * 0.2);
    const nx = -uy, ny = ux;
    for (const [wk, ak] of [[1.0, 0.18], [0.55, 0.32], [0.22, 0.55]]) {
      const g = ctx.createLinearGradient(ux * r * 0.5, uy * r * 0.5, ux * L, uy * L);
      g.addColorStop(0, rgba(220, 245, 255, ak * amount));
      g.addColorStop(0.35, rgba(120, 210, 255, ak * 0.6 * amount));
      g.addColorStop(1, "rgba(80,160,255,0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.moveTo(ux * r * 0.5 + nx * w0 * wk, uy * r * 0.5 + ny * w0 * wk);
      ctx.lineTo(ux * L + nx * w1 * wk, uy * L + ny * w1 * wk);
      ctx.lineTo(ux * L - nx * w1 * wk, uy * L - ny * w1 * wk);
      ctx.lineTo(ux * r * 0.5 - nx * w0 * wk, uy * r * 0.5 - ny * w0 * wk);
      ctx.closePath();
      ctx.fill();
    }
  }
  ctx.restore();
}

/** độ chớp sáng (0–1) khi chùm tia hướng vào người xem, lấy trung bình trong 1 khung hình (chống răng cưa) */
export function beamFlash(spinAt, t, dt = 1 / 30) {
  let s = 0;
  const n = 10;
  for (let k = 0; k < n; k++) {
    const { m } = magFrame(spinAt(t - dt * (k / n)));
    s += Math.exp(-(1 - m[2]) / 0.012);
  }
  return s / n;
}
