// Bầu trời nhiều lớp tạo chiều sâu:
//   lớp 0: nền không gian tối
//   lớp 1: tinh vân (thị sai rất chậm)
//   lớp 2: hàng nghìn ngôi sao — bị THẤU KÍNH HẤP DẪN bẻ cong quanh hố đen
//   lớp 4: bụi vũ trụ ở gần (thị sai nhanh, mờ)
import { mulberry32, makeCanvas, glowSprite, clamp, TAU, tempColor, rgba } from "./util.js";

const FX = 1400, FY = 2100; // nửa kích thước trường sao (đơn vị màn hình khi zoom bầu trời = 1)

export class Sky {
  constructor(seed = 7) {
    const r = mulberry32(seed);
    this.stars = [];
    for (let i = 0; i < 3600; i++) {
      const m = Math.pow(r(), 3.2); // phần lớn sao mờ, ít sao sáng
      const k = r();
      const col = k < 0.15 ? [255, 190, 150] : k < 0.55 ? [255, 245, 235] : k < 0.85 ? [200, 220, 255] : [160, 190, 255];
      this.stars.push({
        x: (r() * 2 - 1) * FX, y: (r() * 2 - 1) * FY,
        size: 1.1 + m * 3.4, b: 0.25 + m * 0.75, col,
        tw: r() * TAU, tws: 0.6 + r() * 2.2,
      });
    }
    this.dust = [];
    for (let i = 0; i < 70; i++) {
      this.dust.push({ x: (r() * 2 - 1) * FX, y: (r() * 2 - 1) * FY, s: 18 + r() * 60, a: 0.04 + r() * 0.08, hue: r() });
    }
    this.sprite = glowSprite(32, "rgba(255,255,255,1)", 0.12);
    this.spriteBig = glowSprite(64, "rgba(255,255,255,1)", 0.05);
    this.dustSprite = glowSprite(64, "rgba(150,180,255,0.9)", 0.0);
    this.dustSpriteWarm = glowSprite(64, "rgba(255,170,110,0.9)", 0.0);
    this.nebula = this.buildNebula(seed + 1);
    this.faint = this.buildFaintTile(seed + 2);
  }

  buildNebula(seed) {
    const r = mulberry32(seed);
    const c = makeCanvas(1300, 2200);
    const g = c.getContext("2d");
    g.fillStyle = "#03040b";
    g.fillRect(0, 0, c.width, c.height);
    const palette = [
      [90, 40, 150], [40, 60, 160], [20, 110, 140], [150, 40, 110], [60, 30, 110], [200, 90, 60],
    ];
    g.globalCompositeOperation = "lighter";
    for (let i = 0; i < 46; i++) {
      const [cr, cg, cb] = palette[Math.floor(r() * palette.length)];
      const x = r() * c.width, y = r() * c.height, rad = 120 + r() * 520;
      const grd = g.createRadialGradient(x, y, 0, x, y, rad);
      const a = 0.05 + r() * 0.09;
      grd.addColorStop(0, rgba(cr, cg, cb, a));
      grd.addColorStop(0.5, rgba(cr, cg, cb, a * 0.45));
      grd.addColorStop(1, rgba(cr, cg, cb, 0));
      g.fillStyle = grd;
      g.beginPath(); g.ellipse(x, y, rad, rad * (0.4 + r() * 0.6), r() * TAU, 0, TAU); g.fill();
    }
    // vệt bụi tối
    g.globalCompositeOperation = "source-over";
    for (let i = 0; i < 14; i++) {
      const x = r() * c.width, y = r() * c.height, rad = 160 + r() * 380;
      const grd = g.createRadialGradient(x, y, 0, x, y, rad);
      grd.addColorStop(0, "rgba(2,2,8,0.55)");
      grd.addColorStop(1, "rgba(2,2,8,0)");
      g.fillStyle = grd;
      g.beginPath(); g.ellipse(x, y, rad * 1.6, rad * 0.5, r() * TAU, 0, TAU); g.fill();
    }
    return c;
  }

  buildFaintTile(seed) {
    // ô sao li ti lặp lại — thêm hàng nghìn ngôi sao rất mờ cho cảm giác sâu thẳm
    const r = mulberry32(seed);
    const c = makeCanvas(1024, 1024);
    const g = c.getContext("2d");
    for (let i = 0; i < 2600; i++) {
      const a = 0.12 + Math.pow(r(), 2) * 0.5;
      g.fillStyle = `rgba(${200 + r() * 55},${210 + r() * 45},255,${a})`;
      const s = r() < 0.9 ? 1 : 1.6;
      g.fillRect(r() * 1024, r() * 1024, s, s);
    }
    return c;
  }

  /**
   * Vẽ bầu trời trong khung nhìn.
   * cam: {x, y, zoom, rot, ax, ay}; bh: {x, y, R} toạ độ MÀN HÌNH của hố đen + bán kính bóng tối, hoặc null.
   */
  draw(ctx, cam, bh, t, opts = {}) {
    const { lens = 1, brightness = 1, starSpeed = 0 } = opts;
    const zSky = clamp(Math.pow(cam.zoom, 0.32), 0.62, 2.2);
    const par = 0.22;
    // --- nền + tinh vân
    ctx.fillStyle = "#020309";
    ctx.fillRect(cam.vx, cam.vy, cam.vw, cam.vh);
    const zN = 1.0 * Math.pow(cam.zoom, 0.12);
    const nw = this.nebula.width * zN, nh = this.nebula.height * zN;
    ctx.globalAlpha = 0.95 * brightness;
    ctx.drawImage(this.nebula, cam.ax - nw / 2 - cam.x * 0.04, cam.ay - nh / 2 - cam.y * 0.04 - t * 4, nw, nh);
    ctx.globalAlpha = 1;

    // --- lớp sao li ti (mẫu lặp)
    ctx.save();
    const pat = ctx.createPattern(this.faint, "repeat");
    const fz = zSky * 0.85;
    pat.setTransform(new DOMMatrix().translateSelf(cam.ax - cam.x * par * 0.5 * fz, cam.ay - cam.y * par * 0.5 * fz - t * 6).scaleSelf(fz, fz));
    ctx.globalAlpha = 0.55 * brightness;
    ctx.fillStyle = pat;
    ctx.fillRect(cam.vx, cam.vy, cam.vw, cam.vh);
    ctx.restore();

    // làm tối vùng ngay quanh hố đen (ánh sáng nền bị "nuốt")
    if (bh && lens > 0) {
      const g = ctx.createRadialGradient(bh.x, bh.y, bh.R * 0.9, bh.x, bh.y, bh.R * 2.4);
      g.addColorStop(0, `rgba(0,0,0,${0.95 * lens})`);
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(cam.vx, cam.vy, cam.vw, cam.vh);
    }

    // --- các ngôi sao có thấu kính hấp dẫn
    const thetaE = bh ? bh.R * 1.6 * lens : 0;
    const cos = Math.cos(cam.rot), sin = Math.sin(cam.rot);
    const sprite = this.sprite;
    const x0 = cam.vx - 20, x1 = cam.vx + cam.vw + 20, y0 = cam.vy - 20, y1 = cam.vy + cam.vh + 20;
    ctx.globalCompositeOperation = "lighter";
    for (const s of this.stars) {
      // vị trí không thấu kính (có thị sai + quấn vòng vô hạn)
      let ox = s.x - cam.x * par, oy = s.y - cam.y * par - t * (8 + starSpeed);
      ox = ((((ox + FX) % (2 * FX)) + 2 * FX) % (2 * FX)) - FX;
      oy = ((((oy + FY) % (2 * FY)) + 2 * FY) % (2 * FY)) - FY;
      let px = cam.ax + (ox * cos - oy * sin) * zSky;
      let py = cam.ay + (ox * sin + oy * cos) * zSky;
      const tw = 0.75 + 0.25 * Math.sin(t * s.tws + s.tw);
      let a = s.b * tw * brightness;
      if (thetaE > 0) {
        const dx = px - bh.x, dy = py - bh.y;
        const beta = Math.hypot(dx, dy) + 1e-3;
        const root = Math.sqrt(beta * beta + 4 * thetaE * thetaE);
        const u = beta / thetaE;
        const mu = (u * u + 2) / (2 * u * Math.sqrt(u * u + 4));
        const ux = dx / beta, uy = dy / beta;
        // ảnh chính
        const tp = (beta + root) / 2;
        this.drawStar(ctx, bh.x + ux * tp, bh.y + uy * tp, s, a * Math.min(mu + 0.5, 4), mu + 0.5, ux, uy, x0, x1, y0, y1);
        // ảnh phụ (phía đối diện, bên trong vòng Einstein)
        const tm = (beta - root) / 2;
        if (-tm > bh.R * 1.04 && mu - 0.5 > 0.06) {
          this.drawStar(ctx, bh.x + ux * tm, bh.y + uy * tm, s, a * Math.min(mu - 0.5, 3), mu - 0.5, ux, uy, x0, x1, y0, y1);
        }
      } else {
        this.drawStar(ctx, px, py, s, a, 1, 0, 1, x0, x1, y0, y1);
      }
    }
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
    void sprite;
  }

  drawStar(ctx, x, y, s, a, mu, ux, uy, x0, x1, y0, y1) {
    if (x < x0 || x > x1 || y < y0 || y > y1 || a < 0.02) return;
    const [r, g, b] = s.col;
    a = Math.min(a, 1);
    if (mu > 1.35) {
      // bị kéo dài theo phương tiếp tuyến quanh vòng Einstein
      const len = Math.min(s.size * 3 * Math.pow(mu, 1.15), 90);
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.atan2(uy, ux) + Math.PI / 2);
      ctx.globalAlpha = a;
      ctx.drawImage(this.sprite, -len, -s.size * 1.6, len * 2, s.size * 3.2);
      ctx.restore();
      return;
    }
    if (s.size > 3) {
      const d = s.size * 4.2;
      ctx.globalAlpha = a * 0.9;
      ctx.drawImage(this.spriteBig, x - d / 2, y - d / 2, d, d);
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = `rgba(${r},${g},${b},${a})`;
    const z = s.size * 0.75;
    ctx.fillRect(x - z / 2, y - z / 2, z, z);
  }

  /** Bụi vũ trụ ở tiền cảnh — trôi nhanh hơn camera tạo cảm giác chiều sâu */
  drawDust(ctx, cam, t, amount = 1) {
    if (amount <= 0) return;
    const par = 1.6;
    const z = Math.pow(cam.zoom, 0.6);
    ctx.globalCompositeOperation = "lighter";
    for (const d of this.dust) {
      let ox = d.x - cam.x * par * 0.6 + Math.sin(t * 0.3 + d.hue * 9) * 30;
      let oy = d.y - cam.y * par * 0.6 - t * 40;
      ox = ((((ox + FX) % (2 * FX)) + 2 * FX) % (2 * FX)) - FX;
      oy = ((((oy + FY) % (2 * FY)) + 2 * FY) % (2 * FY)) - FY;
      const x = cam.ax + ox * z * 0.8, y = cam.ay + oy * z * 0.8;
      const s = d.s * z;
      if (x < cam.vx - s || x > cam.vx + cam.vw + s || y < cam.vy - s || y > cam.vy + cam.vh + s) continue;
      ctx.globalAlpha = d.a * amount;
      ctx.drawImage(d.hue > 0.6 ? this.dustSpriteWarm : this.dustSprite, x - s, y - s, s * 2, s * 2);
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
  }
}

export { tempColor };
