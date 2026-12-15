// Hố đen 2D: bóng tối, vành photon, đĩa bồi tụ xoay, ảnh thấu kính của mặt sau đĩa,
// lưới không-thời gian bị uốn và các tia sáng bị bẻ cong.
//
// Đơn vị thế giới: bán kính bóng tối R = 150. Các tia sáng được tích phân từ phương trình
// quỹ đạo photon Schwarzschild (đơn vị M = 1, chân trời r = 2M, tham số va chạm tới hạn
// b = 3√3·M ≈ 5,2M): tia có b nhỏ hơn bị nuốt, tia lớn hơn bị bẻ cong rồi thoát ra.
import { mulberry32, TAU, tempColor, rgba, clamp, lerp } from "./util.js";

export const R = 150;
const M_TO_WORLD = R / 2; // chân trời (r = 2M) trùng bóng tối vẽ trên màn hình

export function applyCam(ctx, cam) {
  ctx.translate(cam.ax, cam.ay);
  ctx.rotate(cam.rot);
  ctx.scale(cam.zoom, cam.zoom);
  ctx.translate(-cam.x, -cam.y);
}

export function worldToScreen(cam, wx, wy) {
  const dx = (wx - cam.x) * cam.zoom, dy = (wy - cam.y) * cam.zoom;
  const c = Math.cos(cam.rot), s = Math.sin(cam.rot);
  return [cam.ax + dx * c - dy * s, cam.ay + dx * s + dy * c];
}

function integrateRay(b) {
  // Lực hiệu dụng của photon: a = -3·M·h²·r⃗ / r⁵  (tương đương phương trình Binet u'' + u = 3Mu²)
  let x = -32, y = b, vx = 1, vy = 0;
  const h2 = b * b;
  const pts = [[x, y]];
  const acc = (x, y) => {
    const r2 = x * x + y * y, r5 = r2 * r2 * Math.sqrt(r2);
    const k = (-3 * h2) / r5;
    return [k * x, k * y];
  };
  let captured = false;
  for (let i = 0; i < 6000; i++) {
    const ds = Math.min(0.08, 0.02 * Math.hypot(x, y));
    const [ax1, ay1] = acc(x, y);
    const [ax2, ay2] = acc(x + vx * ds / 2, y + vy * ds / 2);
    const [ax3, ay3] = acc(x + (vx + ax1 * ds / 2) * ds / 2, y + (vy + ay1 * ds / 2) * ds / 2);
    const [ax4, ay4] = acc(x + (vx + ax2 * ds / 2) * ds, y + (vy + ay2 * ds / 2) * ds);
    const nvx = vx + (ds / 6) * (ax1 + 2 * ax2 + 2 * ax3 + ax4);
    const nvy = vy + (ds / 6) * (ay1 + 2 * ay2 + 2 * ay3 + ay4);
    x += (ds / 6) * (vx + 2 * (vx + ax1 * ds / 2) + 2 * (vx + ax2 * ds / 2) + (vx + ax3 * ds));
    y += (ds / 6) * (vy + 2 * (vy + ay1 * ds / 2) + 2 * (vy + ay2 * ds / 2) + (vy + ay3 * ds));
    vx = nvx; vy = nvy; // (không chuẩn hoá |v|: hình dạng quỹ đạo chỉ đúng khi giữ nguyên mô-men động lượng h)
    if (i % 3 === 0) pts.push([x, y]);
    const r = Math.hypot(x, y);
    if (r < 2.0) { captured = true; break; }
    if (r > 36) break;
  }
  pts.push([x, y]);
  // độ dài tích luỹ (để chạy xung sáng dọc tia)
  let L = 0;
  const lens = [0];
  for (let i = 1; i < pts.length; i++) {
    L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    lens.push(L);
  }
  return { b, pts: pts.map(([px, py]) => [px * M_TO_WORLD, py * M_TO_WORLD]), captured, length: L * M_TO_WORLD };
}

export class BlackHole {
  constructor(seed = 11) {
    const r = mulberry32(seed);
    this.rin = R * 1.55;
    this.rout = R * 4.3;
    this.flat = 0.2;
    this.clumps = [];
    for (let i = 0; i < 700; i++) {
      const rr = this.rin + (this.rout - this.rin) * Math.pow(r(), 1.7);
      this.clumps.push({
        r: rr, th: r() * TAU, w: 1.25 * Math.pow(this.rin / rr, 1.5),
        len: 0.06 + r() * 0.32, width: 1.2 + r() * 4.5, b: 0.25 + r() * 0.75,
      });
    }
    const bs = [2.6, 3.9, 4.7, 5.05, 5.35, 5.75, 6.5, 7.8, 9.6, 12];
    this.rays = [];
    for (const b of bs) { this.rays.push(integrateRay(b)); this.rays.push(integrateRay(-b)); }
  }

  /** Vẽ toàn bộ hố đen. cam: camera thế giới. opts: {spin, glow, diskAlpha, tilt} */
  draw(ctx, cam, t, opts = {}) {
    let { spin = 1, glow = 1, diskAlpha = 1, tilt = -0.1, ringBoost = 1 } = opts;
    // zoom gần: giảm độ sáng cộng dồn để đĩa không bị "cháy" trắng
    const zf = cam.zoom > 1 ? 1 / (1 + 0.5 * (cam.zoom - 1)) : 1;
    diskAlpha *= zf;
    ringBoost *= Math.sqrt(zf);
    glow *= Math.sqrt(zf);
    const k = this.flat;
    ctx.save();
    applyCam(ctx, cam);
    ctx.rotate(tilt);
    const z = cam.zoom;

    // 1) quầng sáng lớn
    ctx.globalCompositeOperation = "lighter";
    let g = ctx.createRadialGradient(0, 0, R * 0.8, 0, 0, R * 7.5);
    g.addColorStop(0, rgba(255, 140, 60, 0.42 * glow));
    g.addColorStop(0.25, rgba(255, 90, 30, 0.16 * glow));
    g.addColorStop(1, "rgba(120,30,10,0)");
    ctx.fillStyle = g;
    ctx.fillRect(-R * 8, -R * 8, R * 16, R * 16);

    // 2) nửa sau của đĩa (phía trên)
    this.drawDiskHalf(ctx, t * spin, -1, diskAlpha, z);

    // 3) ảnh thấu kính của mặt sau đĩa: vòng sáng ôm quanh bóng tối
    for (let i = 0; i < 14; i++) {
      const f = i / 13;
      const rr = R * (1.05 + f * 0.55);
      const a = (0.55 * Math.pow(1 - f, 1.6) + 0.04) * diskAlpha * ringBoost;
      const lg = ctx.createLinearGradient(0, -rr, 0, rr);
      const [cr, cg, cb] = tempColor(0.85 - f * 0.6);
      lg.addColorStop(0, rgba(cr, cg, cb, a));
      lg.addColorStop(0.45, rgba(cr, cg, cb, a * 0.5));
      lg.addColorStop(0.62, rgba(cr, cg, cb, a * 0.12));
      lg.addColorStop(1, rgba(cr, cg, cb, a * 0.55));
      ctx.strokeStyle = lg;
      ctx.lineWidth = R * 0.05;
      if (i % 3 === 1) { ctx.setLineDash([R * 0.5, R * 0.18]); ctx.lineDashOffset = -t * spin * R * 1.1 * (1.2 - f); }
      ctx.beginPath(); ctx.arc(0, 0, rr, 0, TAU); ctx.stroke();
      ctx.setLineDash([]);
    }

    // 4) bóng tối (vùng ánh sáng không thể thoát)
    ctx.globalCompositeOperation = "source-over";
    g = ctx.createRadialGradient(0, 0, R * 0.9, 0, 0, R * 1.03);
    g.addColorStop(0, "rgba(0,0,0,1)");
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(0, 0, R * 1.03, 0, TAU); ctx.fill();
    ctx.fillStyle = "#000";
    ctx.beginPath(); ctx.arc(0, 0, R * 0.93, 0, TAU); ctx.fill();

    // 5) vành photon
    ctx.globalCompositeOperation = "lighter";
    ctx.strokeStyle = rgba(255, 200, 140, 0.28 * diskAlpha * ringBoost);
    ctx.lineWidth = R * 0.08;
    ctx.beginPath(); ctx.arc(0, 0, R * 1.04, 0, TAU); ctx.stroke();
    ctx.strokeStyle = rgba(255, 240, 215, 0.95 * diskAlpha * ringBoost);
    ctx.lineWidth = Math.max(1.6 / z, R * 0.014);
    ctx.beginPath(); ctx.arc(0, 0, R * 1.02, 0, TAU); ctx.stroke();

    // 6) nửa trước của đĩa (vắt ngang trước bóng tối)
    this.drawDiskHalf(ctx, t * spin, 1, diskAlpha * 0.95, z);

    ctx.restore();
  }

  drawDiskHalf(ctx, t, half, alpha, z) {
    const { rin, rout, flat: k } = this;
    const a0 = half < 0 ? Math.PI : 0, a1 = half < 0 ? TAU : Math.PI;
    // dải nền mượt
    const N = 30;
    for (let i = 0; i < N; i++) {
      const f = i / (N - 1);
      const rr = lerp(rin, rout, Math.pow(f, 1.25));
      const [cr, cg, cb] = tempColor(1 - Math.pow(f, 0.55));
      const a = (0.5 * Math.pow(1 - f, 1.35) + 0.035) * alpha;
      const lg = ctx.createLinearGradient(-rr, 0, rr, 0);
      lg.addColorStop(0, rgba(cr * 0.85, cg * 0.7, cb * 0.7, a * 0.45)); // phía lùi xa: tối, đỏ hơn
      lg.addColorStop(0.5, rgba(cr, cg, cb, a * 0.85));
      lg.addColorStop(1, rgba(cr, cg, cb, Math.min(1, a * 1.5))); // phía tiến lại: sáng hơn (Doppler)
      ctx.strokeStyle = lg;
      ctx.lineWidth = ((rout - rin) / N) * 2.2;
      ctx.beginPath(); ctx.ellipse(0, 0, rr, rr * k, 0, a0, a1); ctx.stroke();
    }
    // các khối khí xoáy
    ctx.lineCap = "round";
    for (const c of this.clumps) {
      const th = c.th + c.w * t;
      const mid = th - c.len / 2;
      const s = Math.sin(mid);
      if ((half < 0 && s >= 0) || (half > 0 && s < 0)) continue;
      const dop = 1 + 0.6 * Math.cos(mid);
      const [cr, cg, cb] = tempColor(1.05 - (c.r - rin) / (rout - rin));
      ctx.strokeStyle = rgba(cr, cg, cb, clamp(c.b * 0.55 * dop * alpha, 0, 1));
      ctx.lineWidth = c.width;
      ctx.beginPath(); ctx.ellipse(0, 0, c.r, c.r * k, 0, th - c.len, th); ctx.stroke();
    }
    ctx.lineCap = "butt";
  }

  /** Lưới không-thời gian bị kéo lõm về phía hố đen */
  drawGrid(ctx, cam, t, alpha) {
    if (alpha <= 0.001) return;
    ctx.save();
    applyCam(ctx, cam);
    const step = 120, ext = 1800, drift = (t * 22) % step;
    const warp = (x, y) => {
      const r = Math.hypot(x, y) + 1e-6;
      const f = 1 - 0.62 * Math.exp(-r / (2.1 * R)) - 0.05 * Math.sin(r / 55 - t * 3) * Math.exp(-r / (5 * R));
      return [x * f, y * f];
    };
    const g = ctx.createRadialGradient(0, 0, R * 0.8, 0, 0, ext);
    g.addColorStop(0, rgba(90, 220, 255, 0.9 * alpha));
    g.addColorStop(0.35, rgba(90, 200, 255, 0.4 * alpha));
    g.addColorStop(1, rgba(90, 200, 255, 0));
    ctx.strokeStyle = g;
    ctx.lineWidth = 2.2 / cam.zoom;
    ctx.globalCompositeOperation = "lighter";
    ctx.beginPath();
    for (let gx = -ext + drift; gx <= ext; gx += step) {
      for (let i = 0; i <= 90; i++) {
        const y = -ext + (2 * ext * i) / 90;
        const [px, py] = warp(gx, y);
        i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
      }
    }
    for (let gy = -ext + drift; gy <= ext; gy += step) {
      for (let i = 0; i <= 90; i++) {
        const x = -ext + (2 * ext * i) / 90;
        const [px, py] = warp(x, gy);
        i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
      }
    }
    ctx.stroke();
    ctx.restore();
  }

  /** Tia sáng bị bẻ cong. mode: "all" | "capture" (nhấn mạnh tia bị nuốt) */
  drawRays(ctx, cam, t, alpha, opts = {}) {
    if (alpha <= 0.001) return;
    const { rot = 0, mode = "all", speed = 520, select = null } = opts;
    ctx.save();
    applyCam(ctx, cam);
    ctx.rotate(rot);
    ctx.globalCompositeOperation = "lighter";
    ctx.lineJoin = "round";
    this.rays.forEach((ray, idx) => {
      if (select && !select(ray)) return;
      const hot = mode === "capture" && ray.captured;
      const col = hot ? [255, 120, 70] : [170, 225, 255];
      const path = new Path2D();
      ray.pts.forEach(([x, y], i) => (i ? path.lineTo(x, y) : path.moveTo(x, y)));
      ctx.strokeStyle = rgba(col[0], col[1], col[2], (hot ? 0.45 : 0.22) * alpha);
      ctx.lineWidth = (hot ? 3.2 : 2.2) / cam.zoom;
      ctx.stroke(path);
      // xung sáng chạy dọc theo tia
      ctx.strokeStyle = rgba(255, 255, 255, 0.95 * alpha);
      ctx.lineWidth = (hot ? 5 : 4) / cam.zoom;
      ctx.setLineDash([60, 700]);
      ctx.lineDashOffset = -((t * speed + idx * 137) % 760);
      ctx.stroke(path);
      ctx.strokeStyle = rgba(col[0], col[1], col[2], 0.5 * alpha);
      ctx.lineWidth = (hot ? 13 : 10) / cam.zoom;
      ctx.stroke(path);
      ctx.setLineDash([]);
    });
    ctx.restore();
  }
}
