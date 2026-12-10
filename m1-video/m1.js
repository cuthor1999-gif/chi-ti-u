/* Bên trong chip Apple M1 — hoạt cảnh phóng to từ gói chip xuống tới một bóng bán dẫn FinFET.
 * Khung 1080×1920 (dọc 9:16), dài 20 giây. Mọi thứ được vẽ bằng Canvas 2D theo thời gian t,
 * nên cùng một mã dùng cho trình phát trên trình duyệt lẫn script xuất video (render.cjs).
 *
 * 6 "cấp" lồng nhau, mỗi cấp có hệ toạ độ riêng 1080×1920:
 *   0 gói chip (3D) → 1 đế silicon → 2 nhân CPU → 3 mạch logic → 4 cổng NAND → 5 FinFET (3D)
 * Cấp k+1 nằm đúng trong hình chữ nhật TR[k] của cấp k; camera phóng to theo hàm mũ nên chuyển cảnh liền mạch.
 * Sơ đồ khối là hình minh hoạ cách điệu, không phải ảnh chụp die thật.
 */
'use strict';
(function () {
  const W = 1080, H = 1920, DURATION = 20, DEG = Math.PI / 180, TAU = Math.PI * 2;
  const FONT = '"Be Vietnam Pro", "Inter", system-ui, -apple-system, sans-serif';
  const MONO = '"JetBrains Mono", ui-monospace, Menlo, monospace';

  /* =============================== tiện ích =============================== */
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
  const easeOut = t => 1 - Math.pow(1 - clamp(t), 3);
  const win = (t, a, b, fi = 0.3, fo = 0.3) => Math.min(sstep(a, a + fi, t), 1 - sstep(b - fo, b, t));
  const fract = x => x - Math.floor(x);
  function rng(seed) {
    let s = seed >>> 0;
    return () => {
      s = (s + 0x6D2B79F5) >>> 0;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const _rgb = new Map();
  function rgbOf(hex) {
    let c = _rgb.get(hex);
    if (!c) { const n = parseInt(hex.slice(1), 16); c = [(n >> 16) & 255, (n >> 8) & 255, n & 255]; _rgb.set(hex, c); }
    return c;
  }
  const rgba = (hex, a = 1) => { const c = rgbOf(hex); return `rgba(${c[0]},${c[1]},${c[2]},${a})`; };
  function shade(hex, k, a = 1) {
    const c = rgbOf(hex), f = v => (k <= 1 ? v * k : v + (255 - v) * Math.min(1, (k - 1) * 0.6)) | 0;
    return `rgba(${f(c[0])},${f(c[1])},${f(c[2])},${a})`;
  }
  function mixHex(a, b, t) {
    t = Math.round(clamp(t) * 32) / 32;
    const p = rgbOf(a), q = rgbOf(b), h = v => Math.round(v).toString(16).padStart(2, '0');
    return '#' + h(lerp(p[0], q[0], t)) + h(lerp(p[1], q[1], t)) + h(lerp(p[2], q[2], t));
  }
  // Nội suy keyframe bằng spline Hermite đơn điệu (Fritsch–Butland); vận tốc ở hai đầu = 0
  function curve(pts) {
    const n = pts.length, x = pts.map(p => p[0]), y = pts.map(p => p[1]), h = [], d = [], m = new Array(n).fill(0);
    for (let i = 0; i < n - 1; i++) { h.push(x[i + 1] - x[i]); d.push((y[i + 1] - y[i]) / h[i]); }
    for (let i = 1; i < n - 1; i++) {
      if (d[i - 1] * d[i] > 0) {
        const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1];
        m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]);
      }
    }
    return t => {
      if (t <= x[0]) return y[0];
      if (t >= x[n - 1]) return y[n - 1];
      let i = 0; while (t > x[i + 1]) i++;
      const s = (t - x[i]) / h[i], s2 = s * s, s3 = s2 * s;
      return (2 * s3 - 3 * s2 + 1) * y[i] + (s3 - 2 * s2 + s) * h[i] * m[i] + (-2 * s3 + 3 * s2) * y[i + 1] + (s3 - s2) * h[i] * m[i + 1];
    };
  }
  function makeTex(w, h, fn) { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); return c; }
  const visRect = T => ({ x0: -T.bx / T.a, y0: -T.by / T.a, x1: (W - T.bx) / T.a, y1: (H - T.by) / T.a });
  const scr = (T, x, y) => [T.a * x + T.bx, T.a * y + T.by];
  function rrect(ctx, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function glow(ctx, x, y, r, col) {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, col); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }

  /* ===================== 3D trực giao (gói chip & FinFET) ===================== */
  // yaw quay quanh trục đứng, pitch = góc nghiêng (0 = nhìn thẳng từ trên xuống)
  function view3(yaw, pitch, scale, cx, cy, T) {
    const cw = Math.cos(yaw), sw = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const k = scale * T.a, ox = T.a * cx + T.bx, oy = T.a * cy + T.by;
    return {
      k, sp,
      P(x, y, z) { const x1 = x * cw - y * sw, y1 = x * sw + y * cw; return [ox + k * x1, oy + k * (y1 * cp - z * sp)]; },
      D(x, y, z) { return (x * sw + y * cw) * sp + z * cp; },
      dir(x, y, z) { const x1 = x * cw - y * sw, y1 = x * sw + y * cw; return [k * x1, k * (y1 * cp - z * sp)]; },
      N(x, y, z) { const x1 = x * cw - y * sw, y1 = x * sw + y * cw; return [x1, y1 * cp - z * sp, y1 * sp + z * cp]; },
    };
  }
  const LIGHT = (() => { const l = [-0.35, -0.75, 0.55], n = Math.hypot(l[0], l[1], l[2]); return l.map(c => c / n); })();
  function lightK(v, nx, ny, nz) {
    const n = v.N(nx, ny, nz);
    return 0.5 + 0.9 * Math.max(0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]);
  }
  function poly(ctx, pts) {
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.closePath();
  }
  function faceXform(ctx, v, O, U, V) {
    const p = v.P(O[0], O[1], O[2]), du = v.dir(U[0], U[1], U[2]), dv = v.dir(V[0], V[1], V[2]);
    ctx.setTransform(du[0], du[1], dv[0], dv[1], p[0], p[1]);
  }
  function tint(g, k, w, h) {
    if (k < 0.995) { g.fillStyle = `rgba(0,0,0,${(1 - k) * 0.85})`; g.fillRect(0, 0, w, h); }
    else if (k > 1.005) { g.fillStyle = `rgba(255,255,255,${Math.min(0.28, (k - 1) * 0.35)})`; g.fillRect(0, 0, w, h); }
  }
  // Vẽ các mặt nhìn thấy được của một hộp thẳng trục; o.topFn vẽ mặt trên theo toạ độ cục bộ (đơn vị thế giới)
  function box(ctx, v, x0, x1, y0, y1, z0, z1, col, o = {}) {
    const side = col.side || col.top;
    const nF = v.N(0, 1, 0)[2], nR = v.N(1, 0, 0)[2], nT = v.N(0, 0, 1)[2], faces = [];
    if (nF > 1e-3) faces.push([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1], 0, 1, 0, col.front || side]);
    else if (nF < -1e-3) faces.push([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], 0, -1, 0, side]);
    if (nR > 1e-3) faces.push([[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1], 1, 0, 0, side]);
    else if (nR < -1e-3) faces.push([[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1], -1, 0, 0, col.left || side]);
    ctx.lineJoin = 'round';
    for (const f of faces) {
      poly(ctx, [v.P(...f[0]), v.P(...f[1]), v.P(...f[2]), v.P(...f[3])]);
      ctx.fillStyle = shade(f[7], lightK(v, f[4], f[5], f[6])); ctx.fill();
      ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = 0.8; ctx.stroke();
    }
    if (nT > 1e-3) {
      const k = lightK(v, 0, 0, 1);
      if (o.topFn) { ctx.save(); faceXform(ctx, v, [x0, y0, z1], [1, 0, 0], [0, 1, 0]); o.topFn(ctx, k, x1 - x0, y1 - y0); ctx.restore(); }
      else {
        poly(ctx, [v.P(x0, y0, z1), v.P(x1, y0, z1), v.P(x1, y1, z1), v.P(x0, y1, z1)]);
        ctx.fillStyle = shade(col.top, k); ctx.fill();
        ctx.strokeStyle = ctx.fillStyle; ctx.lineWidth = 0.8; ctx.stroke();
      }
    }
  }

  /* ========================= kết cấu (vẽ sẵn 1 lần) ========================= */
  const TEX = {};
  function buildTextures() {
    // Nắp kim loại của SoC: 11×11 mm, 90 px/mm
    TEX.lid = makeTex(990, 990, (g, w, h) => {
      const R = rng(11);
      let gr = g.createLinearGradient(0, 0, w, h);
      gr.addColorStop(0, '#eef1f4'); gr.addColorStop(0.45, '#c6ccd3'); gr.addColorStop(1, '#9ca4ae');
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 2600; i++) { // vân kim loại xước
        const y = R() * h, x = R() * w, len = 40 + R() * 420, a = 0.02 + R() * 0.06;
        g.fillStyle = R() < 0.5 ? `rgba(255,255,255,${a})` : `rgba(40,48,60,${a * 0.8})`;
        g.fillRect(x - len / 2, y, len, R() < 0.15 ? 2 : 1);
      }
      g.lineWidth = 10; g.strokeStyle = 'rgba(255,255,255,0.55)'; g.strokeRect(5, 5, w - 10, h - 10);
      g.lineWidth = 3; g.strokeStyle = 'rgba(60,66,76,0.35)'; g.strokeRect(13, 13, w - 26, h - 26);
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `800 340px ${FONT}`;
      if ('letterSpacing' in g) g.letterSpacing = '-8px';
      g.fillStyle = 'rgba(255,255,255,0.8)'; g.fillText('M1', w / 2, h / 2 + 5);
      gr = g.createLinearGradient(0, h / 2 - 170, 0, h / 2 + 170);
      gr.addColorStop(0, '#525a64'); gr.addColorStop(1, '#7d8690');
      g.fillStyle = gr; g.fillText('M1', w / 2, h / 2);
    });
    // Chip RAM LPDDR4X: 8.8×7 mm, 60 px/mm
    TEX.dram = makeTex(528, 420, (g, w, h) => {
      const R = rng(21);
      const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, '#202328'); gr.addColorStop(1, '#0f1113');
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 2500; i++) { g.fillStyle = `rgba(255,255,255,${R() * 0.035})`; g.fillRect(R() * w, R() * h, 2, 2); }
      g.strokeStyle = 'rgba(255,255,255,0.09)'; g.lineWidth = 4; g.strokeRect(2, 2, w - 4, h - 4);
      g.beginPath(); g.arc(36, 36, 13, 0, TAU); g.fillStyle = 'rgba(255,255,255,0.13)'; g.fill();
      g.textAlign = 'left'; g.textBaseline = 'alphabetic';
      g.font = `600 56px ${FONT}`; g.fillStyle = 'rgba(220,226,234,0.34)'; g.fillText('LPDDR4X', 62, h * 0.56);
    });
    // Đế (substrate): 23.4×18 mm, 60 px/mm
    TEX.sub = makeTex(1404, 1080, (g, w, h) => {
      const R = rng(31);
      const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, '#14261f'); gr.addColorStop(1, '#0a1511');
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.strokeStyle = 'rgba(140,200,170,0.07)'; g.lineWidth = 3;
      for (let i = 0; i < 90; i++) {
        let x = R() * w, y = R() * h; g.beginPath(); g.moveTo(x, y);
        for (let s = 0; s < 4; s++) { if (s % 2 === 0) x += (R() - 0.5) * 500; else y += (R() - 0.5) * 400; g.lineTo(x, y); }
        g.stroke();
      }
      for (let i = 0; i < 900; i++) {
        g.fillStyle = `rgba(214,170,80,${0.08 + R() * 0.2})`;
        g.beginPath(); g.arc(R() * w, R() * h, 2 + R() * 2.5, 0, TAU); g.fill();
      }
      g.strokeStyle = 'rgba(214,170,80,0.3)'; g.lineWidth = 4; g.strokeRect(14, 14, w - 28, h - 28);
      for (const [x, y] of [[40, 40], [w - 40, 40], [40, h - 40], [w - 40, h - 40]]) {
        g.beginPath(); g.arc(x, y, 12, 0, TAU); g.fillStyle = 'rgba(230,190,100,0.6)'; g.fill();
      }
    });
    TEX.noise = makeTex(512, 512, g => {
      const R = rng(5);
      for (let i = 0; i < 9000; i++) {
        g.fillStyle = R() < 0.5 ? `rgba(255,255,255,${0.03 + R() * 0.05})` : `rgba(120,160,255,${0.02 + R() * 0.05})`;
        g.fillRect(R() * 512, R() * 512, 1 + R() * 2, 1 + R() * 2);
      }
    });
    TEX.vignette = makeTex(W, H, g => {
      const gr = g.createRadialGradient(540, 940, 420, 540, 960, 1250);
      gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,0,0,0.5)');
      g.fillStyle = gr; g.fillRect(0, 0, W, H);
    });
  }

  /* ===================== CẤP 0: GÓI CHIP (3D, đơn vị mm) ===================== */
  const PK = { x0: -11.7, x1: 11.7, y0: -9, y1: 9, z1: 1.3 };
  const LID = { x0: -10.5, x1: 0.5, y0: -5.5, y1: 5.5, z0: 1.3, z1: 2.15 };
  const DRAMS = [{ x0: 1.9, x1: 10.7, y0: -8.1, y1: -1.1 }, { x0: 1.9, x1: 10.7, y0: 1.1, y1: 8.1 }];
  const DZ = [1.3, 2.25];
  const CAPS = (() => { // tụ điện SMD li ti quanh SoC
    const a = [];
    for (let i = 0; i < 12; i++) { const y = -8.25 + i * 1.5; a.push({ x0: -11.35, x1: -10.95, y0: y - 0.36, y1: y + 0.36, v: 1 }); }
    for (const yc of [-7.1, 7.1]) for (let i = 0; i < 8; i++) { const x = -9.6 + i * 1.4; a.push({ x0: x - 0.36, x1: x + 0.36, y0: yc - 0.2, y1: yc + 0.2, v: 0 }); }
    for (let i = 0; i < 12; i++) { const y = -7.7 + i * 1.4; a.push({ x0: 1.0, x1: 1.4, y0: y - 0.3, y1: y + 0.3, v: 1 }); }
    for (let i = 0; i < 5; i++) { const x = 3.0 + i * 1.7; a.push({ x0: x - 0.36, x1: x + 0.36, y0: -0.2, y1: 0.2, v: 0 }); }
    return a;
  })();
  const IV = { // góc máy 3 giây mở đầu: chip nghiêng rồi xoay về nhìn thẳng
    yaw: curve([[0, -34 * DEG], [1.9, -22 * DEG], [3, 0]]),
    pitch: curve([[0, 58 * DEG], [1.9, 50 * DEG], [3, 0]]),
    scale: curve([[0, 26.5], [1.9, 28.5], [3, 30]]),
    cy: curve([[0, 1010], [1.9, 975], [3, 930]]),
  };
  function viewL0(t, T) {
    const tt = Math.min(t, 3), rise = 70 * (1 - easeOut(t / 1.1));
    return view3(IV.yaw(tt), IV.pitch(tt), IV.scale(tt), 540, IV.cy(tt) + rise, T);
  }
  function drawCap(ctx, v, c) {
    box(ctx, v, c.x0, c.x1, c.y0, c.y1, PK.z1, PK.z1 + 0.28, { top: '#4a3e31', side: '#352c23' }, {
      topFn: (g, k, w, h) => {
        g.fillStyle = shade('#4f4234', k); g.fillRect(0, 0, w, h);
        g.fillStyle = shade('#8e97a2', k);
        if (c.v) { g.fillRect(0, 0, w, h * 0.2); g.fillRect(0, h * 0.8, w, h * 0.2); }
        else { g.fillRect(0, 0, w * 0.2, h); g.fillRect(w * 0.8, 0, w * 0.2, h); }
      },
    });
  }
  function drawLid(ctx, v, t) {
    box(ctx, v, LID.x0, LID.x1, LID.y0, LID.y1, LID.z0, LID.z1, { top: '#c9ced4', side: '#9ea6b0', front: '#aab2bb' }, {
      topFn: (g, k, w, h) => {
        g.drawImage(TEX.lid, 0, 0, w, h); tint(g, k, w, h);
        const p = (t - 0.3) / 2.0; // vệt sáng lướt qua nắp kim loại
        if (p > -0.3 && p < 1.4) {
          const dx = 0.8, dy = 0.6, c = lerp(-3, 18, p);
          const gr = g.createLinearGradient((c - 2.6) * dx, (c - 2.6) * dy, (c + 2.6) * dx, (c + 2.6) * dy);
          gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(0.5, 'rgba(255,255,255,0.55)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
          g.save(); g.globalCompositeOperation = 'lighter'; g.fillStyle = gr; g.fillRect(0, 0, w, h); g.restore();
        }
        g.strokeStyle = 'rgba(255,255,255,0.6)'; g.lineWidth = 0.05; g.strokeRect(0.025, 0.025, w - 0.05, h - 0.05);
      },
    });
  }
  function drawL0(ctx, T, t, alpha) {
    const v = viewL0(t, T);
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = alpha;
    const sh = clamp(v.sp / Math.sin(30 * DEG));
    if (sh > 0.01) { // bóng đổ xuống "sàn" khi chip đang nghiêng
      ctx.save();
      const pts = [[PK.x0, PK.y0], [PK.x1, PK.y0], [PK.x1, PK.y1], [PK.x0, PK.y1]].map(p => { const q = v.P(p[0] + 1, p[1] + 3, -9); return [q[0] + 5000, q[1]]; });
      ctx.shadowColor = `rgba(0,0,0,${0.85 * sh})`; ctx.shadowBlur = 70 * T.a; ctx.shadowOffsetX = -5000;
      ctx.fillStyle = '#000'; poly(ctx, pts); ctx.fill();
      ctx.restore();
    }
    box(ctx, v, PK.x0, PK.x1, PK.y0, PK.y1, 0, PK.z1, { top: '#13231d', side: '#22302a' }, {
      topFn: (g, k, w, h) => {
        g.drawImage(TEX.sub, 0, 0, w, h); tint(g, k, w, h);
        g.save(); g.shadowColor = 'rgba(0,0,0,0.7)'; g.shadowBlur = 16 * v.k / 30; g.fillStyle = 'rgba(0,0,0,0.55)';
        const r = b => g.fillRect(b.x0 - PK.x0 + 0.12, b.y0 - PK.y0 + 0.12, b.x1 - b.x0, b.y1 - b.y0);
        r(LID); DRAMS.forEach(r);
        g.restore();
      },
    });
    const comps = [{ d: v.D(-5, 0, LID.z1), f: () => drawLid(ctx, v, t) }];
    DRAMS.forEach(d => comps.push({
      d: v.D((d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2, DZ[1]),
      f: () => box(ctx, v, d.x0, d.x1, d.y0, d.y1, DZ[0], DZ[1], { top: '#16181b', side: '#202328' }, { topFn: (g, k, w, h) => { g.drawImage(TEX.dram, 0, 0, w, h); tint(g, k, w, h); } }),
    }));
    CAPS.forEach(c => comps.push({ d: v.D((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2, 1.6), f: () => drawCap(ctx, v, c) }));
    comps.sort((p, q) => p.d - q.d).forEach(c => c.f());
    ctx.restore();
  }

  /* ======================== CẤP 1: ĐẾ SILICON (die) ======================== */
  const DIE = { x: 110, y: 530, s: 860 };
  const COL = { p: '#38bdf8', e: '#34d399', gpu: '#a78bfa', npu: '#f472b6', cache: '#fbbf24', io: '#94a3b8' };
  const DB = {
    gpu: { x: 22, y: 22, w: 356, h: 500 },
    pcl: { x: 394, y: 22, w: 400, h: 378 },
    pcores: [0, 1, 2, 3].map(i => ({ x: 402 + i * 98, y: 30, w: 90, h: 160 })),
    pl2: { x: 402, y: 198, w: 384, h: 194 },
    ecl: { x: 394, y: 416, w: 210, h: 150 },
    ecores: [0, 1, 2, 3].map(i => ({ x: 402 + i * 49, y: 424, w: 43, h: 62 })),
    el2: { x: 402, y: 494, w: 194, h: 64 },
    slc: { x: 620, y: 416, w: 174, h: 230 },
    npu: { x: 22, y: 538, w: 356, h: 222 },
    misc: { x: 394, y: 582, w: 210, h: 256 },
    io: { x: 620, y: 662, w: 174, h: 176 },
    disp: { x: 22, y: 776, w: 356, h: 62 },
    ddr: [{ x: 810, y: 22, w: 28, h: 378 }, { x: 810, y: 416, w: 28, h: 422 }],
  };
  const gpuCores = []; for (let r = 0; r < 4; r++) for (let c = 0; c < 2; c++) gpuCores.push({ x: 30 + c * 182, y: 30 + r * 122, w: 158, h: 112 });
  const npuCores = []; for (let r = 0; r < 2; r++) for (let c = 0; c < 8; c++) npuCores.push({ x: 30 + c * 43.5, y: 548 + r * 102, w: 38, h: 92 });
  function logicSet(seed, n, wMin, wMax, hMin, hMax) {
    const R = rng(seed), a = [];
    for (let i = 0; i < n; i++) { const w = lerp(wMin, wMax, R() * R()), h = lerp(hMin, hMax, R() * R()); a.push([R() * (1 - w), R() * (1 - h), w, h, 0.08 + R() * 0.3]); }
    return a;
  }
  function drawLogic(ctx, set, x, y, w, h, col, a = 1) {
    for (const r of set) { ctx.fillStyle = rgba(col, r[4] * a); ctx.fillRect(x + r[0] * w, y + r[1] * h, r[2] * w, r[3] * h); }
  }
  // Mảng SRAM: lưới ô nhớ đều tăm tắp, chỉ hiện khi đủ lớn trên màn hình (LOD)
  function sram(ctx, S, vis, x, y, w, h, col, pitch, a = 1, part = 0) {
    ctx.fillStyle = rgba(col, 0.13 * a); ctx.fillRect(x, y, w, h);
    const x0 = Math.max(x, vis.x0), x1 = Math.min(x + w, vis.x1), y0 = Math.max(y, vis.y0), y1 = Math.min(y + h, vis.y1);
    if (x0 >= x1 || y0 >= y1) return;
    const la = a * 0.34 * sstep(2.5, 6, pitch * S);
    if (la > 0.01) {
      ctx.strokeStyle = rgba(col, la); ctx.lineWidth = Math.min(1 / S, pitch * 0.25);
      ctx.beginPath();
      for (let xx = x + pitch * Math.ceil((x0 - x) / pitch); xx <= x1; xx += pitch) { ctx.moveTo(xx, y0); ctx.lineTo(xx, y1); }
      for (let yy = y + pitch * Math.ceil((y0 - y) / pitch); yy <= y1; yy += pitch) { ctx.moveTo(x0, yy); ctx.lineTo(x1, yy); }
      ctx.stroke();
    }
    if (part) {
      ctx.fillStyle = `rgba(4,8,16,${0.55 * a})`;
      for (let xx = x + part; xx < x + w - 1; xx += part) ctx.fillRect(xx - pitch * 0.5, y, pitch, h);
      for (let yy = y + part; yy < y + h - 1; yy += part) ctx.fillRect(x, yy - pitch * 0.5, w, pitch);
    }
  }
  function outline(ctx, S, x, y, w, h, col, a = 0.8, px = 1.3) { ctx.strokeStyle = rgba(col, a); ctx.lineWidth = px / S; ctx.strokeRect(x, y, w, h); }
  const L1LOGIC = {
    gpuMid: logicSet(101, 50, 0.2, 0.9, 0.01, 0.04),
    misc: logicSet(102, 160, 0.03, 0.25, 0.02, 0.12),
    io: logicSet(103, 120, 0.03, 0.3, 0.02, 0.1),
    disp: logicSet(104, 90, 0.02, 0.15, 0.08, 0.4),
    ecore: logicSet(105, 40, 0.06, 0.4, 0.04, 0.2),
    gpuCore: logicSet(106, 30, 0.05, 0.3, 0.03, 0.15),
  };
  const L1TAGS = [
    { at: 4.8, r: DB.gpu, hl: DB.gpu, title: 'GPU', sub: '8 nhân đồ hoạ', col: COL.gpu },
    { at: 5.0, r: DB.pl2, hl: DB.pcl, title: 'CPU hiệu năng cao', sub: '4 nhân · cache L2 12 MB', col: COL.p },
    { at: 5.2, r: DB.npu, hl: DB.npu, title: 'Neural Engine', sub: '16 nhân xử lý AI', col: COL.npu },
    { at: 5.4, r: DB.ecl, hl: DB.ecl, title: 'CPU tiết kiệm điện', sub: '4 nhân', col: COL.e },
    { at: 5.6, r: DB.slc, hl: DB.slc, title: 'Cache', sub: 'hệ thống', col: COL.cache },
    { at: 5.8, r: DB.misc, hl: DB.misc, title: 'Video · Ảnh', sub: 'bảo mật', col: COL.io },
    { at: 6.0, r: DB.io, hl: DB.io, title: 'Kết nối', sub: 'USB4 · PCIe', col: COL.io },
  ];
  function drawL1(ctx, T, t, a) {
    const S = T.a, v0 = visRect(T), s = DIE.s;
    const vis = { x0: v0.x0 - DIE.x, y0: v0.y0 - DIE.y, x1: v0.x1 - DIE.x, y1: v0.y1 - DIE.y };
    ctx.save(); ctx.setTransform(S, 0, 0, S, T.bx + S * DIE.x, T.by + S * DIE.y); ctx.globalAlpha = a;
    ctx.save(); ctx.shadowColor = 'rgba(120,140,255,0.4)'; ctx.shadowBlur = Math.min(60, 40 * S); ctx.fillStyle = '#0a1120'; ctx.fillRect(0, 0, s, s); ctx.restore();
    let gr = ctx.createLinearGradient(0, 0, 0, s); gr.addColorStop(0, '#0f182b'); gr.addColorStop(1, '#0a101e');
    ctx.fillStyle = gr; ctx.fillRect(0, 0, s, s);
    ctx.globalAlpha = a * 0.55; ctx.drawImage(TEX.noise, 0, 0, s, s); ctx.globalAlpha = a;
    ctx.fillStyle = rgba('#d4af5a', 0.32); // vòng pad I/O
    for (let i = 0; i < 52; i++) { const p = 14 + i * 16; ctx.fillRect(p, 7, 8, 8); ctx.fillRect(p, s - 15, 8, 8); ctx.fillRect(7, p, 8, 8); ctx.fillRect(s - 15, p, 8, 8); }
    // GPU 8 nhân
    const G = DB.gpu;
    ctx.fillStyle = rgba(COL.gpu, 0.07); ctx.fillRect(G.x, G.y, G.w, G.h);
    drawLogic(ctx, L1LOGIC.gpuMid, 190, 30, 20, 478, COL.gpu, 0.8);
    for (const c of gpuCores) {
      ctx.fillStyle = rgba(COL.gpu, 0.16); ctx.fillRect(c.x, c.y, c.w, c.h);
      for (let i = 0; i < 4; i++) sram(ctx, S, vis, c.x + 6 + i * 37.5, c.y + 8, 32, 58, COL.gpu, 3, 0.9);
      drawLogic(ctx, L1LOGIC.gpuCore, c.x + 6, c.y + 72, c.w - 12, c.h - 80, COL.gpu, 0.9);
      outline(ctx, S, c.x, c.y, c.w, c.h, COL.gpu, 0.7);
    }
    outline(ctx, S, G.x, G.y, G.w, G.h, COL.gpu, 0.35);
    // Cụm CPU hiệu năng cao (4 nhân Firestorm + L2)
    ctx.fillStyle = rgba(COL.p, 0.05); ctx.fillRect(DB.pcl.x, DB.pcl.y, DB.pcl.w, DB.pcl.h);
    for (const c of DB.pcores) {
      const k = c.w / 600;
      ctx.save(); ctx.translate(c.x, c.y); ctx.scale(k, k);
      drawCoreBody(ctx, S * k, { x0: (vis.x0 - c.x) / k, y0: (vis.y0 - c.y) / k, x1: (vis.x1 - c.x) / k, y1: (vis.y1 - c.y) / k }, 0.9);
      ctx.restore();
    }
    sram(ctx, S, vis, DB.pl2.x, DB.pl2.y, DB.pl2.w, DB.pl2.h, COL.cache, 4, 1, 48);
    outline(ctx, S, DB.pl2.x, DB.pl2.y, DB.pl2.w, DB.pl2.h, COL.cache, 0.75);
    outline(ctx, S, DB.pcl.x, DB.pcl.y, DB.pcl.w, DB.pcl.h, COL.p, 0.35);
    // Cụm CPU tiết kiệm điện
    ctx.fillStyle = rgba(COL.e, 0.05); ctx.fillRect(DB.ecl.x, DB.ecl.y, DB.ecl.w, DB.ecl.h);
    for (const c of DB.ecores) {
      ctx.fillStyle = rgba(COL.e, 0.18); ctx.fillRect(c.x, c.y, c.w, c.h);
      sram(ctx, S, vis, c.x + 3, c.y + 3, c.w - 6, 14, COL.cache, 2, 0.8);
      drawLogic(ctx, L1LOGIC.ecore, c.x + 3, c.y + 20, c.w - 6, c.h - 23, COL.e, 0.9);
      outline(ctx, S, c.x, c.y, c.w, c.h, COL.e, 0.75);
    }
    sram(ctx, S, vis, DB.el2.x, DB.el2.y, DB.el2.w, DB.el2.h, COL.cache, 3, 1, 32);
    outline(ctx, S, DB.el2.x, DB.el2.y, DB.el2.w, DB.el2.h, COL.cache, 0.7);
    outline(ctx, S, DB.ecl.x, DB.ecl.y, DB.ecl.w, DB.ecl.h, COL.e, 0.35);
    // Cache hệ thống (SLC)
    sram(ctx, S, vis, DB.slc.x, DB.slc.y, DB.slc.w, DB.slc.h, COL.cache, 4, 1, 40);
    outline(ctx, S, DB.slc.x, DB.slc.y, DB.slc.w, DB.slc.h, COL.cache, 0.75);
    // Neural Engine 16 nhân
    ctx.fillStyle = rgba(COL.npu, 0.06); ctx.fillRect(DB.npu.x, DB.npu.y, DB.npu.w, DB.npu.h);
    for (const c of npuCores) {
      ctx.fillStyle = rgba(COL.npu, 0.15); ctx.fillRect(c.x, c.y, c.w, c.h);
      ctx.fillStyle = rgba(COL.npu, 0.32);
      const gw = (c.w - 8) / 4, gh = (c.h - 30) / 8;
      for (let i = 0; i < 4; i++) for (let j = 0; j < 8; j++) ctx.fillRect(c.x + 4 + i * gw + 0.6, c.y + 6 + j * gh + 0.6, gw - 1.2, gh - 1.2);
      sram(ctx, S, vis, c.x + 4, c.y + c.h - 20, c.w - 8, 14, COL.cache, 2, 0.8);
      outline(ctx, S, c.x, c.y, c.w, c.h, COL.npu, 0.7);
    }
    outline(ctx, S, DB.npu.x, DB.npu.y, DB.npu.w, DB.npu.h, COL.npu, 0.35);
    // Khối phụ: media/ISP/bảo mật, I/O, hiển thị, giao tiếp RAM
    for (const [b, set] of [[DB.misc, L1LOGIC.misc], [DB.io, L1LOGIC.io], [DB.disp, L1LOGIC.disp]]) {
      ctx.fillStyle = rgba(COL.io, 0.08); ctx.fillRect(b.x, b.y, b.w, b.h);
      drawLogic(ctx, set, b.x + 4, b.y + 4, b.w - 8, b.h - 8, '#cbd5e1', 0.55);
      outline(ctx, S, b.x, b.y, b.w, b.h, COL.io, 0.55);
    }
    for (const d of DB.ddr) {
      ctx.fillStyle = rgba(COL.io, 0.14); ctx.fillRect(d.x, d.y, d.w, d.h);
      ctx.fillStyle = rgba('#cbd5e1', 0.28);
      for (let yy = d.y + 3; yy < d.y + d.h - 2; yy += 6) ctx.fillRect(d.x + 3, yy, d.w - 6, 2.4);
      outline(ctx, S, d.x, d.y, d.w, d.h, COL.io, 0.6);
    }
    // nháy sáng khối khi nhãn xuất hiện
    for (const L of L1TAGS) {
      const f = win(t, L.at, L.at + 1.0, 0.15, 0.75);
      if (f > 0.01) { ctx.fillStyle = rgba(L.col, 0.16 * f); ctx.fillRect(L.hl.x, L.hl.y, L.hl.w, L.hl.h); outline(ctx, S, L.hl.x, L.hl.y, L.hl.w, L.hl.h, L.col, f, 2.5); }
    }
    // ánh óng ánh như ảnh chụp die
    const ph = Math.sin(t * 0.7) * 120;
    gr = ctx.createLinearGradient(-200 + ph, -100, s + 200 + ph, s + 100);
    gr.addColorStop(0, 'rgba(0,200,255,0.07)'); gr.addColorStop(0.35, 'rgba(160,90,255,0.08)');
    gr.addColorStop(0.65, 'rgba(255,170,60,0.05)'); gr.addColorStop(1, 'rgba(0,255,200,0.07)');
    ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = gr; ctx.fillRect(0, 0, s, s); ctx.globalCompositeOperation = 'source-over';
    outline(ctx, S, 3, 3, s - 6, s - 6, '#c7d2fe', 0.35, 1.5);
    outline(ctx, S, 0, 0, s, s, '#e2e8f0', 0.5, 1.5);
    // gợi ý đích phóng tới: nhân hiệu năng cao số 1
    const hl = win(t, 6.6, 8.4, 0.4, 0.4);
    if (hl > 0.01) {
      const c = DB.pcores[0];
      ctx.save(); ctx.shadowColor = COL.p; ctx.shadowBlur = 22;
      outline(ctx, S, c.x - 2, c.y - 2, c.w + 4, c.h + 4, '#bae6fd', hl * (0.7 + 0.3 * Math.sin(t * 10)), 3);
      ctx.restore();
    }
    ctx.restore();
  }

  /* ===================== CẤP 2: MỘT NHÂN CPU FIRESTORM ===================== */
  const CORE_O = { x: 240, y: 476.6667, w: 600, h: 1066.6667 };
  const CORE = [
    { id: 'l1i', x: 14, y: 14, w: 278, h: 196, c: COL.cache, kind: 'sram' },
    { id: 'l1i2', x: 308, y: 14, w: 278, h: 196, c: COL.cache, kind: 'sram' },
    { id: 'bp', x: 14, y: 224, w: 280, h: 110, c: '#38bdf8', kind: 'logic' },
    { id: 'fetch', x: 306, y: 224, w: 280, h: 110, c: '#60a5fa', kind: 'logic' },
    { id: 'dec', x: 14, y: 348, w: 572, h: 120, c: '#22d3ee', kind: 'lanes' },
    { id: 'rob', x: 14, y: 482, w: 572, h: 106, c: '#818cf8', kind: 'logic' },
    { id: 'alu', x: 14, y: 602, w: 284, h: 220, c: '#34d399', kind: 'alu' },
    { id: 'fpu', x: 312, y: 602, w: 274, h: 220, c: '#a78bfa', kind: 'fpu' },
    { id: 'lsu', x: 14, y: 836, w: 572, h: 86, c: '#fb923c', kind: 'logic' },
    { id: 'l1d', x: 14, y: 936, w: 572, h: 116, c: COL.cache, kind: 'sram' },
  ];
  const CORE_LOGIC = {};
  CORE.forEach((b, i) => { CORE_LOGIC[b.id] = logicSet(200 + i, b.kind === 'logic' ? 150 : 70, 0.02, 0.22, 0.03, 0.2); });
  const ROWP = 3.6, ROW_Y0 = 2.6; // sọc trong ALU khớp đúng các hàng tế bào của cấp 3
  const L2TAGS = [
    { id: 'l1i', title: 'Cache L1 lệnh', sub: '192 KB', r: { x: 14, y: 14, w: 572, h: 196 } },
    { id: 'bp', title: 'Dự đoán', sub: 'rẽ nhánh' },
    { id: 'fetch', title: 'Nạp lệnh', sub: '' },
    { id: 'dec', title: 'Giải mã', sub: '8 lệnh mỗi chu kỳ' },
    { id: 'rob', title: 'Lập lịch', sub: 'chạy nhiều lệnh song song' },
    { id: 'alu', title: 'ALU số nguyên', sub: 'cộng · trừ · so sánh', dy: 78 },
    { id: 'fpu', title: 'Số thực', sub: 'SIMD · NEON' },
    { id: 'lsu', title: 'Nạp / Lưu', sub: 'dữ liệu' },
    { id: 'l1d', title: 'Cache L1 dữ liệu', sub: '128 KB' },
  ];
  function stripes(ctx, S, vis, x, y, w, h, col, a) {
    const la = a * 0.42 * sstep(1.6, 4.5, ROWP * S);
    const y0 = Math.max(y, vis.y0), y1 = Math.min(y + h, vis.y1);
    if (la < 0.01 || y1 <= y0 || x > vis.x1 || x + w < vis.x0) return;
    ctx.strokeStyle = rgba(col, la); ctx.lineWidth = Math.min(1.2 / S, 0.9);
    ctx.beginPath();
    for (let yy = ROW_Y0 + ROWP * Math.ceil((y0 - ROW_Y0) / ROWP); yy <= y1; yy += ROWP) { ctx.moveTo(x, yy); ctx.lineTo(x + w, yy); }
    ctx.stroke();
  }
  function drawCoreBlock(ctx, S, vis, b, a) {
    const { x, y, w, h, c } = b;
    if (b.kind === 'sram') sram(ctx, S, vis, x, y, w, h, c, 5, a, 46);
    else {
      ctx.fillStyle = rgba(c, 0.14 * a); ctx.fillRect(x, y, w, h);
      if (b.kind === 'logic') drawLogic(ctx, CORE_LOGIC[b.id], x + 4, y + 4, w - 8, h - 8, c, a);
      else if (b.kind === 'lanes') {
        const lw = (w - 12) / 8;
        for (let i = 0; i < 8; i++) {
          const lx = x + 6 + i * lw;
          ctx.fillStyle = rgba(c, 0.12 * a); ctx.fillRect(lx + 2, y + 6, lw - 4, h - 12);
          drawLogic(ctx, CORE_LOGIC[b.id], lx + 3, y + 8, lw - 6, h - 16, c, 0.75 * a);
        }
      } else {
        const n = b.kind === 'alu' ? 6 : 4, gap = 4, sw = (w - 12 - gap * (n - 1)) / n;
        for (let i = 0; i < n; i++) {
          const sx = x + 6 + i * (sw + gap);
          ctx.fillStyle = rgba(c, 0.15 * a); ctx.fillRect(sx, y + 5, sw, h - 10);
          stripes(ctx, S, vis, sx, y + 5, sw, h - 10, b.kind === 'alu' ? '#a7f3d0' : '#ddd6fe', a);
          if (b.kind === 'fpu') { // mảng nhân (multiplier array)
            ctx.fillStyle = rgba(c, 0.28 * a);
            const cw = (sw - 8) / 6;
            for (let ix = 0; ix < 6; ix++) for (let iy = 0; iy < 6; iy++) ctx.fillRect(sx + 4 + ix * cw + 0.5, y + 70 + iy * cw + 0.5, cw - 1, cw - 1);
          }
          outline(ctx, S, sx, y + 5, sw, h - 10, c, 0.5 * a, 1);
        }
      }
    }
    outline(ctx, S, x, y, w, h, c, 0.75 * a);
  }
  function drawCoreBody(ctx, S, vis, a) {
    ctx.fillStyle = rgba('#0b1830', a); ctx.fillRect(0, 0, CORE_O.w, CORE_O.h);
    ctx.fillStyle = rgba(COL.p, 0.1 * a); ctx.fillRect(0, 0, CORE_O.w, CORE_O.h);
    for (const b of CORE) drawCoreBlock(ctx, S, vis, b, a);
    outline(ctx, S, 0, 0, CORE_O.w, CORE_O.h, COL.p, 0.9 * a, 1.6);
  }
  function drawL2(ctx, T, t, a) {
    const S = T.a, v0 = visRect(T);
    const vis = { x0: v0.x0 - CORE_O.x, y0: v0.y0 - CORE_O.y, x1: v0.x1 - CORE_O.x, y1: v0.y1 - CORE_O.y };
    ctx.save(); ctx.setTransform(S, 0, 0, S, T.bx + S * CORE_O.x, T.by + S * CORE_O.y); ctx.globalAlpha = a;
    ctx.save(); ctx.shadowColor = rgba(COL.p, 0.6); ctx.shadowBlur = 55; ctx.fillStyle = '#0b1830'; ctx.fillRect(0, 0, CORE_O.w, CORE_O.h); ctx.restore();
    drawCoreBody(ctx, S, vis, 1);
    const hl = win(t, 9.8, 11.4, 0.35, 0.45); // vùng ALU sắp phóng tới
    if (hl > 0.01) {
      const tr = TR[2], x = tr.o[0] - CORE_O.x, y = tr.o[1] - CORE_O.y, w = W * tr.s, h = H * tr.s;
      ctx.fillStyle = rgba('#6ee7b7', 0.12 * hl); ctx.fillRect(x, y, w, h);
      ctx.save(); ctx.shadowColor = '#34d399'; ctx.shadowBlur = 20;
      outline(ctx, S, x, y, w, h, '#a7f3d0', hl * (0.75 + 0.25 * Math.sin(t * 10)), 3);
      ctx.restore();
    }
    ctx.restore();
  }

  /* ============= CẤP 3: MẠCH LOGIC (hàng tế bào chuẩn + dây kim loại) ============= */
  const L3G = { sx: 526.5, sp: 9, ry: 994, rh: 36 };   // lưới site & hàng ở cấp 3
  const L4G = { sx: 420, sp: 80, ry: 800, rh: 320 };   // cùng lưới đó ở cấp 4 (1 đơn vị = 1 nm)
  const CELLT = [
    { n: 'INV', w: 2, c: '#2dd4bf' }, { n: 'NAND2', w: 3, c: '#38bdf8' }, { n: 'NOR2', w: 3, c: '#818cf8' },
    { n: 'BUF', w: 3, c: '#22d3ee' }, { n: 'AOI21', w: 4, c: '#60a5fa' }, { n: 'OAI22', w: 5, c: '#a78bfa' },
    { n: 'XOR2', w: 5, c: '#c084fc' }, { n: 'MUX2', w: 6, c: '#34d399' }, { n: 'DFF', w: 9, c: '#f59e0b' }, { n: 'FILL', w: 1, c: '#475569' },
  ];
  const CW = [10, 9, 7, 6, 6, 4, 3, 3, 3, 5], CWS = CW.reduce((p, q) => p + q, 0);
  function pickCell(R) { let x = R() * CWS; for (let i = 0; i < CW.length; i++) { x -= CW[i]; if (x < 0) return i; } return 0; }
  const ROWC = new Map();
  function rowCells(r) { // cùng một bộ sinh cho cấp 3 và cấp 4 → hai cấp khớp nhau khi chuyển cảnh
    let cells = ROWC.get(r);
    if (cells) return cells;
    const R = rng(9001 + (r + 100) * 7919);
    cells = [];
    if (r === 0) cells.push({ s: 0, w: 3, t: 1, nand: true, seed: 1 });
    let s = r === 0 ? 3 : 0;
    while (s < 70) { const t = pickCell(R), w = CELLT[t].w; cells.push({ s, w, t, seed: (R() * 1e9) | 0 }); s += w; }
    s = 0;
    while (s > -70) { const t = pickCell(R), w = CELLT[t].w; s -= w; cells.push({ s, w, t, seed: (R() * 1e9) | 0 }); }
    cells.sort((p, q) => p.s - q.s);
    ROWC.set(r, cells);
    return cells;
  }
  const ROUTE = (() => { // dây M2 (dọc, xanh) và M3 (ngang, màu đồng)
    const R = rng(4242), m2 = [], m3 = [];
    for (let i = -64; i <= 64; i++) {
      const x = L3G.sx + L3G.sp * i + 4.5;
      for (let r = -30; r < 28;) {
        if (R() < 0.17) { const len = 1 + Math.floor(R() * 6); m2.push([x, L3G.ry + L3G.rh * r + 18, L3G.ry + L3G.rh * (r + len) + 18]); r += len + 1 + Math.floor(R() * 3); }
        else r += 1 + Math.floor(R() * 3);
      }
    }
    for (let r = -30; r < 28; r++) for (const dy of [10, 26]) {
      const y = L3G.ry + L3G.rh * r + dy;
      for (let i = -66; i < 66;) {
        if (R() < 0.24) { const len = 3 + Math.floor(R() * 24); m3.push([y, L3G.sx + L3G.sp * i + 4.5, L3G.sx + L3G.sp * (i + len) + 4.5]); i += len + 2 + Math.floor(R() * 5); }
        else i += 2 + Math.floor(R() * 5);
      }
    }
    return { m2, m3 };
  })();
  function drawL3(ctx, T, t, a) {
    const S = T.a, vis = visRect(T);
    ctx.save(); ctx.setTransform(S, 0, 0, S, T.bx, T.by); ctx.globalAlpha = a;
    const fx0 = Math.max(-40, vis.x0), fy0 = Math.max(-80, vis.y0), fx1 = Math.min(1120, vis.x1), fy1 = Math.min(2000, vis.y1);
    ctx.fillStyle = '#081022'; ctx.fillRect(fx0, fy0, fx1 - fx0, fy1 - fy0);
    const r0 = Math.max(-30, Math.floor((fy0 - L3G.ry) / L3G.rh)), r1 = Math.min(27, Math.floor((fy1 - L3G.ry) / L3G.rh));
    const i0 = Math.floor((fx0 - L3G.sx) / L3G.sp) - 1, i1 = Math.ceil((fx1 - L3G.sx) / L3G.sp) + 1;
    const paths = CELLT.map(() => new Path2D()), gates = new Path2D(), bands = new Path2D();
    const gA = sstep(1.0, 2.2, S);
    for (let r = r0; r <= r1; r++) {
      const y = L3G.ry + L3G.rh * r;
      bands.rect(fx0, y + 4.5, fx1 - fx0, 12.5); bands.rect(fx0, y + 19, fx1 - fx0, 12.5);
      for (const c of rowCells(r)) {
        if (c.s + c.w < i0 || c.s > i1) continue;
        const x = L3G.sx + L3G.sp * c.s;
        paths[c.t].rect(x + 0.7, y + 2.4, L3G.sp * c.w - 1.4, L3G.rh - 4.8);
        if (gA > 0.01 && c.t !== 9) for (let g = 1; g < c.w; g++) gates.rect(x + L3G.sp * g - 0.6, y + 3.4, 1.2, L3G.rh - 6.8);
      }
    }
    CELLT.forEach((ct, i) => { ctx.fillStyle = rgba(ct.c, 0.4); ctx.fill(paths[i]); });
    ctx.fillStyle = 'rgba(200,220,255,0.06)'; ctx.fill(bands);
    if (gA > 0.01) { ctx.fillStyle = rgba('#a78bfa', 0.6 * gA); ctx.fill(gates); }
    // ray nguồn VDD/VSS
    ctx.fillStyle = rgba('#3f74e0', 0.75);
    for (let r = r0; r <= r1 + 1; r++) ctx.fillRect(fx0, L3G.ry + L3G.rh * r - 1.3, fx1 - fx0, 2.6);
    // dây kim loại tầng trên mờ dần khi phóng gần (như bóc từng lớp)
    const wa = 1 - sstep(2.4, 5, S);
    if (wa > 0.01) {
      const p2 = new Path2D(), p3 = new Path2D(), pv = new Path2D();
      for (const w of ROUTE.m2) if (w[0] > fx0 - 4 && w[0] < fx1 + 4 && w[2] > fy0 && w[1] < fy1) { p2.moveTo(w[0], w[1]); p2.lineTo(w[0], w[2]); pv.rect(w[0] - 1.8, w[1] - 1.8, 3.6, 3.6); pv.rect(w[0] - 1.8, w[2] - 1.8, 3.6, 3.6); }
      for (const w of ROUTE.m3) if (w[0] > fy0 - 4 && w[0] < fy1 + 4 && w[2] > fx0 && w[1] < fx1) { p3.moveTo(w[1], w[0]); p3.lineTo(w[2], w[0]); pv.rect(w[1] - 1.8, w[0] - 1.8, 3.6, 3.6); pv.rect(w[2] - 1.8, w[0] - 1.8, 3.6, 3.6); }
      ctx.lineCap = 'square';
      ctx.strokeStyle = rgba('#60a5fa', 0.62 * wa); ctx.lineWidth = 2.2; ctx.stroke(p2);
      ctx.strokeStyle = rgba('#f0a35e', 0.62 * wa); ctx.lineWidth = 2.6; ctx.stroke(p3);
      ctx.fillStyle = rgba('#e2e8f0', 0.75 * wa); ctx.fill(pv);
      ctx.fillStyle = rgba('#93c5fd', 0.07 * wa); // lưới nguồn tầng cao
      for (let x = L3G.sx - 135 * 5; x < fx1; x += 135) if (x > fx0 - 20) ctx.fillRect(x - 7, fy0, 14, fy1 - fy0);
      for (let r = -32; r < 30; r += 8) { const y = L3G.ry + L3G.rh * r; if (y > fy0 - 10 && y < fy1 + 10) ctx.fillRect(fx0, y - 5, fx1 - fx0, 10); }
    }
    const hl = win(t, 12.35, 13.9, 0.35, 0.45); // cổng NAND sắp phóng tới
    if (hl > 0.01) {
      const x = L3G.sx, y = L3G.ry, w = 3 * L3G.sp, h = L3G.rh;
      ctx.fillStyle = rgba('#fde68a', 0.25 * hl); ctx.fillRect(x, y, w, h);
      ctx.save(); ctx.shadowColor = '#fbbf24'; ctx.shadowBlur = 22;
      outline(ctx, S, x - 1, y - 1, w + 2, h + 2, '#fde68a', hl * (0.75 + 0.25 * Math.sin(t * 10)), 3);
      ctx.restore();
    }
    ctx.restore();
  }

  /* ============ CẤP 4: TẾ BÀO CHUẨN & CỔNG NAND (1 đơn vị = 1 nm) ============ */
  const C4 = { fin: '#a9bdd2', gate: '#8f6cff', dummy: '#463a7e', spacer: '#9aa7b6', con: '#e0773a', m1: '#4f8cff', rail: '#3f74e0', nreg: '#0f1d2e', preg: '#151a33', bg: '#070d19' };
  const FINS_P = [58, 94, 130], FINS_N = [190, 226, 262];
  function cellDetail(c) { // vị trí contact/dây của từng tế bào (ổn định theo seed)
    if (c.detail) return c.detail;
    const d = { pc: [], nc: [], gc: [], y: null };
    if (c.nand) { // NAND2: 2 PMOS song song (VDD–Y), 2 NMOS nối tiếp (Y–VSS)
      d.pc = [[0.5, 'rail'], [1.5, 'sig'], [2.5, 'rail']];
      d.nc = [[0.5, 'rail'], [2.5, 'sig']];
      d.gc = [1, 2]; d.y = [1.5, 2.5];
    } else if (c.t !== 9) {
      const R = rng(c.seed);
      for (let i = 0; i < c.w; i++) {
        if (R() < 0.75) d.pc.push([i + 0.5, R() < 0.4 ? 'rail' : 'sig']);
        if (R() < 0.75) d.nc.push([i + 0.5, R() < 0.4 ? 'rail' : 'sig']);
      }
      for (let g = 1; g < c.w; g++) if (R() < 0.7) d.gc.push(g);
      const ps = d.pc.filter(p => p[1] === 'sig'), ns = d.nc.filter(p => p[1] === 'sig');
      if (ps.length && ns.length) d.y = [ps[0][0], ns[ns.length - 1][0]];
    }
    c.detail = d;
    return d;
  }
  function drawRow4(ctx, r, n0, n1, fx0, fx1) {
    const top = L4G.ry + L4G.rh * r, flip = (r & 1) !== 0;
    const Y = y => top + (flip ? 320 - y : y);
    const pY = flip ? [168, 284] : [36, 152], nY = flip ? [36, 152] : [168, 284];
    ctx.fillStyle = C4.preg; ctx.fillRect(fx0, top + pY[0], fx1 - fx0, pY[1] - pY[0]);
    ctx.fillStyle = C4.nreg; ctx.fillRect(fx0, top + nY[0], fx1 - fx0, nY[1] - nY[0]);
    ctx.fillStyle = C4.fin; // vây silicon chạy ngang
    for (const fy of FINS_P) ctx.fillRect(fx0, Y(fy) - 3.5, fx1 - fx0, 7);
    for (const fy of FINS_N) ctx.fillRect(fx0, Y(fy) - 3.5, fx1 - fx0, 7);
    const cells = rowCells(r), bset = new Set(cells.map(c => c.s));
    for (let n = n0; n <= n1; n++) { // lưới cổng (gate) đều; cổng giả ở ranh giới tế bào
      const x = L4G.sx + L4G.sp * n;
      ctx.fillStyle = C4.spacer; ctx.fillRect(x - 14, top + 30, 28, 260);
      ctx.fillStyle = bset.has(n) ? C4.dummy : C4.gate; ctx.fillRect(x - 9, top + 30, 18, 260);
    }
    for (const c of cells) {
      if (c.s + c.w < n0 - 1 || c.s > n1 + 1) continue;
      const d = cellDetail(c), x0 = L4G.sx + L4G.sp * c.s;
      for (const [p, kind] of d.pc) contact4(ctx, x0 + p * 80, true, kind, top, flip);
      for (const [p, kind] of d.nc) contact4(ctx, x0 + p * 80, false, kind, top, flip);
      for (const g of d.gc) {
        const x = x0 + g * 80, y = top + (flip ? 172 : 148);
        ctx.fillStyle = '#1b2333'; ctx.fillRect(x - 8, y - 8, 16, 16);
        ctx.strokeStyle = 'rgba(255,255,255,0.75)'; ctx.lineWidth = 2; ctx.strokeRect(x - 8, y - 8, 16, 16);
      }
      if (d.y) { // dây M1 nối đầu ra
        const xa = x0 + d.y[0] * 80, xb = x0 + d.y[1] * 80;
        ctx.strokeStyle = rgba(C4.m1, 0.78); ctx.lineWidth = 12; ctx.lineJoin = 'miter'; ctx.lineCap = 'butt';
        ctx.beginPath(); ctx.moveTo(xa, Y(140)); ctx.lineTo(xa, Y(163)); ctx.lineTo(xb, Y(163)); ctx.lineTo(xb, Y(180)); ctx.stroke();
      }
    }
  }
  function contact4(ctx, x, isP, kind, top, flip) {
    let y0 = isP ? 44 : 176, y1 = isP ? 144 : 276;
    if (kind === 'rail') { if (isP) y0 = 0; else y1 = 320; }
    const a0 = flip ? 320 - y1 : y0, a1 = flip ? 320 - y0 : y1;
    ctx.fillStyle = C4.con; ctx.fillRect(x - 11, top + a0, 22, a1 - a0);
    if (kind === 'sig') { const ym = top + (a0 + a1) / 2; ctx.fillStyle = '#2a1608'; ctx.fillRect(x - 6, ym - 6, 12, 12); }
  }
  function drawL4(ctx, T, t, a) {
    const S = T.a, vis = visRect(T);
    ctx.save(); ctx.setTransform(S, 0, 0, S, T.bx, T.by); ctx.globalAlpha = a;
    const fx0 = Math.max(-120, vis.x0), fy0 = Math.max(-120, vis.y0), fx1 = Math.min(1200, vis.x1), fy1 = Math.min(2040, vis.y1);
    ctx.fillStyle = C4.bg; ctx.fillRect(fx0, fy0, fx1 - fx0, fy1 - fy0);
    const r0 = Math.floor((fy0 - L4G.ry) / L4G.rh), r1 = Math.floor((fy1 - L4G.ry) / L4G.rh);
    const n0 = Math.floor((fx0 - L4G.sx) / L4G.sp) - 1, n1 = Math.ceil((fx1 - L4G.sx) / L4G.sp) + 1;
    for (let r = r0; r <= r1; r++) drawRow4(ctx, r, n0, n1, fx0, fx1);
    for (let r = r0; r <= r1 + 1; r++) { // ray nguồn
      const y = L4G.ry + L4G.rh * r;
      ctx.fillStyle = rgba(C4.rail, 0.9); ctx.fillRect(fx0, y - 14, fx1 - fx0, 28);
      ctx.fillStyle = 'rgba(255,255,255,0.12)'; ctx.fillRect(fx0, y - 14, fx1 - fx0, 4);
    }
    // 4 bóng bán dẫn của cổng NAND sáng lần lượt
    const cross = [[500, 854, 80], [580, 854, 80], [500, 986, 80], [580, 986, 80]];
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    cross.forEach(([x, y, h], i) => {
      const f = win(t, 14.45 + i * 0.2, 16.0, 0.2, 0.35) * (i === 2 ? 1 : 1 - 0.6 * sstep(15.25, 15.6, t));
      if (f > 0.01) { ctx.fillStyle = `rgba(255,214,120,${0.42 * f})`; ctx.fillRect(x - 15, y, 30, h); }
    });
    const pulse = win(t, 15.2, 16.4, 0.3, 0.3);
    if (pulse > 0.01) { ctx.fillStyle = `rgba(125,211,252,${pulse * (0.25 + 0.2 * Math.sin(t * 11))})`; ctx.fillRect(438, 970, 124, 114); }
    ctx.restore();
    const spot = win(t, 14.2, 15.95, 0.35, 0.45);
    if (spot > 0.01) {
      const pth = new Path2D(); pth.rect(fx0, fy0, fx1 - fx0, fy1 - fy0); pth.rect(420, 804, 240, 312);
      ctx.fillStyle = `rgba(3,6,14,${0.55 * spot})`; ctx.fill(pth, 'evenodd');
    }
    const hl = win(t, 14.25, 15.5, 0.3, 0.4);
    if (hl > 0.01) {
      ctx.save(); ctx.shadowColor = '#fbbf24'; ctx.shadowBlur = 24;
      outline(ctx, S, 420, 804, 240, 312, '#fde68a', hl * 0.9, 3);
      ctx.restore();
    }
    ctx.restore();
  }

  /* ================== CẤP 5: BÓNG BÁN DẪN FinFET (3D, đơn vị nm) ================== */
  const FF = {
    bx0: -62, bx1: 62, by0: -56, by1: 58, zSub: -34, zSti: -16, fins: [-36, 0, 36], fw: 3.5, finTop: 46,
    g0: -9, g1: 9, gTop: 66, sp: 5, spTop: 60, c0: -51, c1: -29, cy0: -50, cy1: 58, cTop: 54,
  };
  const C5 = { sub: '#4a5b72', sti: '#2a3e57', stiTop: C4.nreg };
  const V5 = { // camera đứng phía Máng (x dương): khối Nguồn/Cổng ở xa, vây phía Máng ở gần
    yaw: curve([[16.45, 0], [17.65, 32 * DEG], [20, 40 * DEG]]),
    pitch: curve([[16.45, 0], [17.65, 52 * DEG], [20, 55 * DEG]]),
    scale: curve([[16.45, 7], [17.65, 4.1], [20, 4.25]]),
    cy: curve([[16.45, 1000], [17.65, 960], [20, 955]]),
  };
  const viewL5 = (t, T) => view3(V5.yaw(t), V5.pitch(t), V5.scale(t), 540, V5.cy(t), T);
  const gateOn = t => Math.max(win(t, 17.95, 18.95, 0.12, 0.12), sstep(19.3, 19.42, t));
  function electrons(ctx, v, t, on, x0, x1, fi) { // electron chạy trên một vây, từ Nguồn sang Máng
    if (on < 0.02) return;
    const fy = FF.fins[fi], N = 16;
    for (let i = 0; i < N; i++) {
      const u = fract(i / N + t * 0.45 + fi * 0.21), x = lerp(FF.c1, FF.bx1, u);
      if (x < x0 || x > x1) continue;
      const jy = Math.sin(i * 12.99 + fi * 3.1) * 1.8, jz = 2.5 + fract(Math.sin(i * 78.23 + fi) * 43758.5) * 2.5;
      const p = v.P(x, fy + jy, FF.finTop + jz), r = 3.4 * v.k, al = on * clamp((x - FF.c1) / 6) * clamp((FF.bx1 - x) / 8);
      ctx.fillStyle = `rgba(4,16,40,${0.35 * al})`; ctx.beginPath(); ctx.arc(p[0], p[1] + 0.25 * r, 0.62 * r, 0, TAU); ctx.fill();
      const g = ctx.createRadialGradient(p[0], p[1], 0, p[0], p[1], r);
      g.addColorStop(0, `rgba(240,255,255,${al})`); g.addColorStop(0.22, `rgba(125,240,255,${0.95 * al})`);
      g.addColorStop(0.5, `rgba(34,200,255,${0.38 * al})`); g.addColorStop(1, 'rgba(34,190,255,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p[0], p[1], r, 0, TAU); ctx.fill();
    }
  }
  function drawL5(ctx, T, t, a) {
    const v = viewL5(t, T), on = gateOn(t);
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = a;
    const sh = clamp(v.sp / Math.sin(30 * DEG));
    if (sh > 0.01) {
      ctx.save();
      const pts = [[FF.bx0, FF.by0], [FF.bx1, FF.by0], [FF.bx1, FF.by1], [FF.bx0, FF.by1]].map(p => { const q = v.P(p[0] - 6, p[1] + 14, -110); return [q[0] + 5000, q[1]]; });
      ctx.shadowColor = `rgba(0,0,0,${0.9 * sh})`; ctx.shadowBlur = 80; ctx.shadowOffsetX = -5000; ctx.fillStyle = '#000'; poly(ctx, pts); ctx.fill();
      ctx.restore();
    }
    box(ctx, v, FF.bx0, FF.bx1, FF.by0, FF.by1, FF.zSub, FF.zSti, { top: C5.sub, side: C5.sub });           // đế silicon
    box(ctx, v, FF.bx0, FF.bx1, FF.by0, FF.by1, FF.zSti, 0, { top: C5.stiTop, side: C5.sti });             // lớp oxit cách ly
    const nR = v.N(1, 0, 0)[2], dir = nR >= 0 ? 1 : -1, xe = dir > 0 ? FF.bx1 : FF.bx0;
    if (Math.abs(nR) > 1e-3) for (const fy of FF.fins) { // mặt cắt vây xuyên qua lớp oxit
      poly(ctx, [v.P(xe, fy - FF.fw, FF.zSti), v.P(xe, fy + FF.fw, FF.zSti), v.P(xe, fy + FF.fw, 0), v.P(xe, fy - FF.fw, 0)]);
      ctx.fillStyle = shade(C4.fin, lightK(v, dir, 0, 0) * 0.9); ctx.fill();
    }
    const finCol = mixHex(C4.fin, '#4f9fe0', 0.42 * on);
    const finSeg = (x0, x1, el) => FF.fins.forEach((fy, fi) => {
      box(ctx, v, x0, x1, fy - FF.fw, fy + FF.fw, 0, FF.finTop, { top: finCol, side: finCol });
      if (el) electrons(ctx, v, t, on, x0, x1, fi);
    });
    const slab = (x0, x1, z1, col) => box(ctx, v, x0, x1, FF.by0, FF.by1, 0, z1, { top: col, side: col });
    const gate = () => {
      if (on > 0.01) { ctx.save(); ctx.shadowColor = `rgba(167,139,250,${0.95 * on})`; ctx.shadowBlur = 50 * on; }
      slab(FF.g0, FF.g1, FF.gTop, mixHex(C4.gate, '#ddd3ff', 0.5 * on));
      if (on > 0.01) ctx.restore();
    };
    // các lát theo trục x, rời nhau: vẽ từ xa đến gần theo hướng nhìn
    const items = [
      [(FF.bx0 + FF.c0) / 2, () => finSeg(FF.bx0, FF.c0, false)],
      [(FF.c0 + FF.c1) / 2, () => box(ctx, v, FF.c0, FF.c1, FF.cy0, FF.cy1, 0, FF.cTop, { top: C4.con, side: C4.con })],
      [(FF.c1 + FF.g0 - FF.sp) / 2, () => finSeg(FF.c1, FF.g0 - FF.sp, true)],
      [FF.g0 - FF.sp / 2, () => slab(FF.g0 - FF.sp, FF.g0, FF.spTop, C4.spacer)],
      [0, gate],
      [FF.g1 + FF.sp / 2, () => slab(FF.g1, FF.g1 + FF.sp, FF.spTop, C4.spacer)],
      [(FF.g1 + FF.sp + FF.bx1) / 2, () => finSeg(FF.g1 + FF.sp, FF.bx1, true)],
    ];
    items.sort((p, q) => dir * (p[0] - q[0])).forEach(it => it[1]());
    ctx.restore();
  }

  /* ============================== CAMERA ============================== */
  const LEVELS = [drawL0, drawL1, drawL2, drawL3, drawL4, drawL5];
  // from: tâm vật thể ở cấp k; to: vị trí của nó ở cấp k+1; s: tỉ lệ cấp k+1 so với cấp k
  const TR = [
    { s: 330 / 860, from: [390, 930], to: [540, 960], fade: [0.2, 0.8] },
    { s: 0.15, from: [557, 640], to: [540, 1010], fade: [0.3, 0.78] },
    { s: 0.1, from: [366, 1188.6667], to: [540, 960], fade: [0.42, 0.86] },
    { s: 0.1125, from: [540, 1012], to: [540, 960], fade: [0.42, 0.86] },
    { s: 1 / 7, from: [500, 1026], to: [540, 1000], fade: [0.35, 0.8] },
  ];
  const LK = [0];
  TR.forEach((tr, i) => {
    tr.o = [tr.from[0] - tr.s * tr.to[0], tr.from[1] - tr.s * tr.to[1]];
    tr.P = [tr.o[0] / (1 - tr.s), tr.o[1] / (1 - tr.s)]; // điểm bất động của phép phóng
    LK.push(LK[i] + Math.log(1 / tr.s));
  });
  // độ phóng (log) theo thời gian: chậm lại ở mỗi cấp để đọc nhãn, nhanh ở giữa
  const ZC = curve([[0, 0], [3, 0], [3.55, 0.06], [5.0, LK[1]], [7.3, LK[1] + 0.14], [8.8, LK[2]], [10.4, LK[2] + 0.12],
    [11.9, LK[3]], [13.0, LK[3] + 0.1], [14.4, LK[4]], [15.5, LK[4] + 0.1], [16.6, LK[5]], [20, LK[5]]]);
  function camera(Z) {
    let k = 0; while (k < 5 && Z >= LK[k + 1] - 1e-9) k++;
    const T = new Array(6);
    let f = 0;
    if (k < 5) {
      const tr = TR[k]; f = (Z - LK[k]) / (LK[k + 1] - LK[k]);
      const sf = Math.pow(tr.s, f), a = 1 / sf;
      T[k] = { a, bx: -tr.P[0] * (1 - sf) * a, by: -tr.P[1] * (1 - sf) * a };
    } else T[5] = { a: 1, bx: 0, by: 0 };
    for (let j = k; j < 5; j++) { const tr = TR[j], q = T[j]; T[j + 1] = { a: q.a * tr.s, bx: q.a * tr.o[0] + q.bx, by: q.a * tr.o[1] + q.by }; }
    for (let j = k; j > 0; j--) { const tr = TR[j - 1], q = T[j]; T[j - 1] = { a: q.a / tr.s, bx: q.bx - q.a * tr.o[0] / tr.s, by: q.by - q.a * tr.o[1] / tr.s }; }
    return { k, f, T, Z };
  }
  const PHYS = [36e-3, 13.5e-3, 1.8e-3, 25e-6, 0.75e-6, 0.107e-6]; // bề rộng thật của khung hình ở mỗi cấp (m)
  const physWidth = cam => (cam.k >= 5 ? PHYS[5] : Math.exp(lerp(Math.log(PHYS[cam.k]), Math.log(PHYS[cam.k + 1]), cam.f)));

  /* ============================ phông nền ============================ */
  const PARTS = (() => { const R = rng(77), a = []; for (let i = 0; i < 120; i++) a.push({ ang: R() * TAU, rho: R(), sz: 0.8 + R() * 1.8, tw: R() * TAU, x: R(), y: R() }); return a; })();
  function drawBackground(ctx, t) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#04060d'); g.addColorStop(0.5, '#070a16'); g.addColorStop(1, '#04060c');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    const gi = 1 - sstep(3.0, 4.6, t), ge = sstep(16.6, 17.8, t);
    if (gi > 0.01) { glow(ctx, 540, 960, 780, `rgba(99,102,241,${0.34 * gi})`); glow(ctx, 790, 760, 520, `rgba(34,211,238,${0.16 * gi})`); }
    if (ge > 0.01) { glow(ctx, 560, 980, 760, `rgba(236,72,153,${0.2 * ge})`); glow(ctx, 360, 1160, 540, `rgba(56,189,248,${0.17 * ge})`); }
    const ba = Math.max(gi, ge);
    if (ba > 0.01) { // bụi sáng lơ lửng
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      for (const p of PARTS) {
        const x = p.x * W + Math.sin(t * 0.3 + p.tw) * 18, y = fract(p.y - t * 0.012) * H;
        const al = ba * (0.18 + 0.22 * Math.sin(t * 1.3 + p.tw * 3) ** 2);
        ctx.fillStyle = `rgba(170,200,255,${al})`; ctx.beginPath(); ctx.arc(x, y, p.sz, 0, TAU); ctx.fill();
      }
      ctx.restore();
    }
  }
  function drawStreaks(ctx, t, Z) { // vệt sáng toả ra khi đang phóng nhanh
    const dz = (ZC(t + 0.02) - ZC(t - 0.02)) / 0.04, sa = clamp((dz - 0.5) / 1.6);
    if (sa < 0.01) return;
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
    const lmin = Math.log(60), lmax = Math.log(1300);
    for (const p of PARTS) {
      const rho = lmin + fract(p.rho + Z * 0.35) * (lmax - lmin), r = Math.exp(rho), r0 = r * Math.exp(-dz * 0.07);
      const c = Math.cos(p.ang), s = Math.sin(p.ang), al = sa * 0.22 * sstep(lmin, lmin + 1, rho);
      ctx.strokeStyle = `rgba(170,220,255,${al})`; ctx.lineWidth = p.sz;
      ctx.beginPath(); ctx.moveTo(540 + c * r0, 960 + s * r0); ctx.lineTo(540 + c * r, 960 + s * r); ctx.stroke();
    }
    ctx.restore();
  }

  /* ============================ nhãn chữ ============================ */
  function measurePill(ctx, title, sub, tp, sp) {
    ctx.font = `700 ${tp}px ${FONT}`; const tw = ctx.measureText(title).width;
    let sw = 0; if (sub) { ctx.font = `500 ${sp}px ${FONT}`; sw = ctx.measureText(sub).width; }
    const padX = 18, padY = 12, dot = 22;
    return { w: Math.max(tw, sw) + padX * 2 + dot, h: tp + (sub ? sp + 10 : 0) + padY * 2, padX, padY, dot };
  }
  function drawPill(ctx, bx, by, m, title, sub, col, tp, sp) {
    rrect(ctx, bx, by, m.w, m.h, 14);
    ctx.fillStyle = 'rgba(6,10,20,0.84)'; ctx.fill();
    ctx.strokeStyle = rgba(col, 0.75); ctx.lineWidth = 1.6; ctx.stroke();
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(bx + m.padX + 6, by + m.padY + tp * 0.52, 6, 0, TAU); ctx.fill();
    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
    ctx.font = `700 ${tp}px ${FONT}`; ctx.fillStyle = '#f8fafc'; ctx.fillText(title, bx + m.padX + m.dot, by + m.padY + tp * 0.86);
    if (sub) { ctx.font = `500 ${sp}px ${FONT}`; ctx.fillStyle = '#a9b8cc'; ctx.fillText(sub, bx + m.padX + m.dot, by + m.padY + tp + 8 + sp * 0.86); }
  }
  // Nhãn có đường dẫn: anchor = điểm trên vật thể, at = điểm gắn hộp nhãn
  function callout(ctx, anchor, at, title, sub, col, a, place = 'above', tp = 30, sp = 22) {
    if (a <= 0.01) return;
    ctx.save(); ctx.globalAlpha = a;
    const m = measurePill(ctx, title, sub, tp, sp);
    let bx, by;
    if (place === 'above') { bx = at[0] - m.w / 2; by = at[1] - m.h; }
    else if (place === 'below') { bx = at[0] - m.w / 2; by = at[1]; }
    else if (place === 'left') { bx = at[0] - m.w; by = at[1] - m.h / 2; }
    else { bx = at[0]; by = at[1] - m.h / 2; }
    bx = clamp(bx, 24, W - 24 - m.w);
    const e = clamp(a * 1.4);
    ctx.strokeStyle = rgba(col, 0.9); ctx.lineWidth = 2.2;
    ctx.beginPath(); ctx.moveTo(anchor[0], anchor[1]); ctx.lineTo(lerp(anchor[0], at[0], e), lerp(anchor[1], at[1], e)); ctx.stroke();
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(anchor[0], anchor[1], 5.5, 0, TAU); ctx.fill();
    ctx.strokeStyle = rgba(col, 0.45); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(anchor[0], anchor[1], 11, 0, TAU); ctx.stroke();
    drawPill(ctx, bx, by, m, title, sub, col, tp, sp);
    ctx.restore();
  }
  // Nhãn đặt giữa một khối (tự thu nhỏ chữ cho vừa)
  function tag(ctx, cx, cy, title, sub, col, a, maxW, tp = 28, sp = 20) {
    if (a <= 0.01) return;
    let m = measurePill(ctx, title, sub, tp, sp);
    if (m.w > maxW) { const k = Math.max(0.6, maxW / m.w); tp *= k; sp *= k; m = measurePill(ctx, title, sub, tp, sp); }
    ctx.save(); ctx.globalAlpha = a;
    const sc = 0.9 + 0.1 * easeOut(a);
    ctx.translate(cx, cy); ctx.scale(sc, sc);
    drawPill(ctx, -m.w / 2, -m.h / 2, m, title, sub, col, tp, sp);
    ctx.restore();
  }
  function drawLabels(ctx, t, cam) {
    const T = cam.T;
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
    // Cấp 0: gói chip
    const a0 = win(t, 2.85, 4.1, 0.3, 0.35);
    if (a0 > 0.01) {
      const v = viewL0(t, T[0]), pl = v.P(-5, LID.y0, LID.z1), pr = v.P(6.3, DRAMS[0].y0, DZ[1]);
      callout(ctx, pl, [pl[0] - 60, 610], 'SoC M1', 'CPU · GPU · Neural Engine', COL.p, a0, 'above');
      callout(ctx, pr, [pr[0] + 40, 610], 'RAM hợp nhất', '8–16 GB · LPDDR4X', COL.cache, a0, 'above');
    }
    // Cấp 1: các khối trên die
    for (const L of L1TAGS) {
      const a = win(t, L.at, 7.75, 0.3, 0.35);
      if (a <= 0.01) continue;
      const c = scr(T[1], DIE.x + L.r.x + L.r.w / 2, DIE.y + L.r.y + L.r.h / 2);
      tag(ctx, c[0], c[1], L.title, L.sub, L.col, a, L.r.w * T[1].a - 14);
    }
    // Cấp 2: các khối trong nhân CPU
    L2TAGS.forEach((L, i) => {
      const a = win(t, 8.55 + i * 0.09, 10.7, 0.3, 0.35);
      if (a <= 0.01) return;
      const b = L.r || CORE.find(q => q.id === L.id);
      const c = scr(T[2], CORE_O.x + b.x + b.w / 2, CORE_O.y + b.y + b.h / 2 + (L.dy || 0));
      tag(ctx, c[0], c[1], L.title, L.sub, b.c || COL.cache, a, b.w * T[2].a - 16, 28, 20);
    });
    // Cấp 3: mạch logic
    const a3 = win(t, 11.75, 13.3, 0.3, 0.35);
    if (a3 > 0.01) {
      const cell = rowCells(-8).find(c => c.s <= -26 && c.s + c.w > -26);
      const p = scr(T[3], L3G.sx + L3G.sp * (cell.s + cell.w / 2), L3G.ry + L3G.rh * -8 + 18);
      callout(ctx, p, [p[0], p[1] - 120], 'Tế bào logic', 'mỗi ô là một cổng logic', '#38bdf8', a3, 'above');
      let wire = ROUTE.m3[0], bd = 1e9;
      for (const w of ROUTE.m3) if (w[1] <= 715 && w[2] >= 745 && Math.abs(w[0] - 1180) < bd) { bd = Math.abs(w[0] - 1180); wire = w; }
      const q = scr(T[3], 730, wire[0]);
      callout(ctx, q, [q[0], q[1] + 120], 'Dây đồng', 'nối các cổng với nhau', '#f0a35e', a3, 'below');
    }
    // Cấp 4: cổng NAND
    const a4 = win(t, 14.25, 15.75, 0.3, 0.35);
    if (a4 > 0.01) {
      const A = scr(T[4], 500, 834), B = scr(T[4], 580, 834), Yp = scr(T[4], 628, 963);
      callout(ctx, A, [A[0] - 40, A[1] - 90], 'A', '', '#fde68a', a4, 'above', 30, 20);
      callout(ctx, B, [B[0] + 40, B[1] - 90], 'B', '', '#fde68a', a4, 'above', 30, 20);
      callout(ctx, Yp, [Yp[0] + 70, Yp[1]], 'Y', 'đầu ra', C4.m1, a4, 'right', 30, 20);
      const P = scr(T[4], 470, 894), N = scr(T[4], 470, 1026);
      callout(ctx, P, [250, P[1]], 'PMOS × 2', 'nối song song', '#f9a8d4', a4, 'left');
      callout(ctx, N, [250, N[1]], 'NMOS × 2', 'nối tiếp', '#7dd3fc', a4, 'left');
    }
    // Cấp 5: FinFET
    if (t > 17.3) {
      const v = viewL5(t, T[5]);
      const g = v.P(0, -30, FF.gTop), s = v.P((FF.c0 + FF.c1) / 2, 4, FF.cTop);
      const d = v.P(FF.bx1, FF.fins[0], 40), f = v.P(16, FF.fins[2] + FF.fw, 30), lc = v.P(FF.bx0, FF.by1, FF.zSub);
      callout(ctx, g, [g[0] + 150, g[1] - 150], 'Cổng (Gate)', 'điều khiển bật / tắt', '#c4b5fd', win(t, 17.45, 30), 'above');
      callout(ctx, s, [s[0] - 150, s[1] - 40], 'Nguồn', 'Source', '#fb923c', win(t, 17.6, 30), 'left');
      callout(ctx, d, [d[0] + 40, d[1] - 80], 'Máng', 'Drain', '#7dd3fc', win(t, 17.75, 30), 'above');
      callout(ctx, f, [lc[0] - 20, lc[1] + 52], 'Vây silicon', 'kênh dẫn electron', '#a9bdd2', win(t, 17.9, 30), 'below');
    }
    ctx.restore();
  }

  /* ============================ HUD ============================ */
  const TITLES = [
    { t0: 2.75, t1: 4.3, kick: 'GÓI CHIP', title: 'Chip Apple M1', sub: 'SoC và RAM nằm chung một đế', col: '#67e8f9' },
    { t0: 4.5, t1: 7.8, kick: 'ĐẾ SILICON', title: 'Bên trong SoC', sub: '~120 mm² · 16 tỷ bóng bán dẫn', col: '#a78bfa' },
    { t0: 8.35, t1: 10.8, kick: 'NHÂN CPU', title: 'Nhân Firestorm', sub: 'Giải mã 8 lệnh mỗi chu kỳ · 3,2 GHz', col: '#38bdf8' },
    { t0: 11.45, t1: 13.35, kick: 'MẠCH LOGIC', title: 'Bộ tính toán ALU', sub: 'Hàng nghìn cổng logic nối bằng dây đồng', col: '#34d399' },
    { t0: 14.0, t1: 15.85, kick: 'CỔNG LOGIC', title: 'Cổng NAND', sub: '4 bóng bán dẫn tạo thành 1 cổng logic', col: '#fbbf24' },
    { t0: 16.7, t1: 21, kick: 'BÓNG BÁN DẪN', title: 'FinFET 5 nm', sub: 'Công tắc bật/tắt hàng tỷ lần mỗi giây', col: '#f472b6' },
  ];
  const SEGC = ['#67e8f9', '#a78bfa', '#38bdf8', '#34d399', '#fbbf24', '#f472b6'];
  function fmtLen(m) {
    for (const [s, n] of [[1e-2, 'cm'], [1e-3, 'mm'], [1e-6, 'µm'], [1e-9, 'nm']]) if (m >= s * 0.999) return `${+(m / s).toPrecision(3)} ${n}`;
    return `${m} m`;
  }
  function fmtMag(x) {
    if (x < 10) return x.toFixed(1).replace('.', ',');
    const d = Math.pow(10, Math.max(0, Math.floor(Math.log10(x)) - 2));
    return String(Math.round(Math.round(x / d) * d)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  }
  function spaced(ctx, s, x, y, ls) { // chữ giãn cách (không phụ thuộc ctx.letterSpacing)
    const chars = [...s], w = chars.reduce((p, ch) => p + ctx.measureText(ch).width + ls, -ls);
    let cx = ctx.textAlign === 'center' ? x - w / 2 : ctx.textAlign === 'right' ? x - w : x;
    const al = ctx.textAlign; ctx.textAlign = 'left';
    for (const ch of chars) { ctx.fillText(ch, cx, y); cx += ctx.measureText(ch).width + ls; }
    ctx.textAlign = al;
  }
  function drawHUD(ctx, t, cam) {
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.textBaseline = 'alphabetic';
    let g = ctx.createLinearGradient(0, 0, 0, 480);
    g.addColorStop(0, 'rgba(2,4,10,0.9)'); g.addColorStop(0.55, 'rgba(2,4,10,0.55)'); g.addColorStop(1, 'rgba(2,4,10,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, 480);
    g = ctx.createLinearGradient(0, 1360, 0, H); g.addColorStop(0, 'rgba(2,4,10,0)'); g.addColorStop(1, 'rgba(2,4,10,0.72)');
    ctx.fillStyle = g; ctx.fillRect(0, 1360, W, H - 1360);
    // tiêu đề mở đầu
    const ia = win(t, 0.25, 2.7, 0.45, 0.4);
    if (ia > 0.01) {
      const dy = (1 - easeOut((t - 0.25) / 0.8)) * 26;
      ctx.globalAlpha = ia; ctx.textAlign = 'center';
      ctx.font = `700 27px ${FONT}`; ctx.fillStyle = '#67e8f9'; spaced(ctx, 'HÀNH TRÌNH VÀO BÊN TRONG', 540, 292 + dy, 7);
      ctx.font = `800 104px ${FONT}`;
      const tg = ctx.createLinearGradient(0, 320, 0, 420); tg.addColorStop(0, '#ffffff'); tg.addColorStop(1, '#c7d2fe');
      ctx.fillStyle = tg; ctx.fillText('Chip Apple M1', 540, 408 + dy);
      ctx.font = `500 34px ${FONT}`; ctx.fillStyle = '#a5b4c8'; ctx.fillText('Từ con chip đến từng bóng bán dẫn', 540, 466 + dy);
      ctx.globalAlpha = 1;
    }
    // thanh tiến trình 6 cấp
    const ha = sstep(2.55, 2.95, t);
    if (ha > 0.01) {
      ctx.globalAlpha = ha;
      const x0 = 72, gap = 12, sw = (936 - gap * 5) / 6, y = 150;
      for (let i = 0; i < 6; i++) {
        const fill = i === 0 ? 1 : clamp((cam.Z - LK[i - 1]) / (LK[i] - LK[i - 1]));
        const x = x0 + i * (sw + gap);
        ctx.fillStyle = 'rgba(255,255,255,0.16)'; rrect(ctx, x, y, sw, 6, 3); ctx.fill();
        if (fill > 0.001) { ctx.fillStyle = SEGC[i]; rrect(ctx, x, y, sw * fill, 6, 3); ctx.fill(); }
      }
      ctx.globalAlpha = 1;
    }
    // tiêu đề từng cấp
    TITLES.forEach((L, i) => {
      const a = win(t, L.t0, L.t1, 0.35, 0.3);
      if (a <= 0.01) return;
      const dx = (1 - easeOut((t - L.t0) / 0.6)) * -30;
      ctx.globalAlpha = a; ctx.textAlign = 'left';
      ctx.font = `700 26px ${FONT}`; ctx.fillStyle = L.col; spaced(ctx, `${i + 1}/6  ·  ${L.kick}`, 72 + dx, 228, 4);
      ctx.font = `800 68px ${FONT}`; ctx.fillStyle = '#ffffff'; ctx.fillText(L.title, 70 + dx, 304);
      ctx.font = `500 32px ${FONT}`; ctx.fillStyle = '#a9b8cc'; ctx.fillText(L.sub, 72 + dx, 356);
      ctx.globalAlpha = 1;
    });
    // đèn trạng thái BẬT/TẮT của bóng bán dẫn
    const pa = win(t, 17.7, 30);
    if (pa > 0.01) {
      const on = gateOn(t), txt = on > 0.5 ? 'BẬT  =  1' : 'TẮT  =  0', col = on > 0.5 ? '#4ade80' : '#64748b';
      ctx.globalAlpha = pa; ctx.font = `800 34px ${MONO}`;
      const w = ctx.measureText(txt).width + 76, x = 72, y = 424;
      rrect(ctx, x, y - 32, w, 64, 32);
      ctx.fillStyle = 'rgba(6,10,20,0.85)'; ctx.fill(); ctx.strokeStyle = col; ctx.lineWidth = 2.5; ctx.stroke();
      ctx.save(); ctx.shadowColor = col; ctx.shadowBlur = on > 0.5 ? 24 : 0;
      ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x + 32, y, 10, 0, TAU); ctx.fill(); ctx.restore();
      ctx.fillStyle = '#f8fafc'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle'; ctx.fillText(txt, x + 54, y + 1);
      ctx.textBaseline = 'alphabetic'; ctx.globalAlpha = 1;
    }
    // thước tỉ lệ & độ phóng đại
    const sa = ha * (1 - sstep(16.4, 16.85, t));
    if (sa > 0.01) {
      const pw = physWidth(cam), target = pw * 230 / W, e = Math.floor(Math.log10(target)), m = target / Math.pow(10, e);
      const nice = (m >= 5 ? 5 : m >= 2 ? 2 : 1) * Math.pow(10, e), px = nice / pw * W, x0 = 72, y = 1500;
      ctx.globalAlpha = sa;
      ctx.strokeStyle = '#e2e8f0'; ctx.lineWidth = 3; ctx.lineCap = 'butt';
      ctx.beginPath(); ctx.moveTo(x0, y - 12); ctx.lineTo(x0, y); ctx.lineTo(x0 + px, y); ctx.lineTo(x0 + px, y - 12); ctx.stroke();
      ctx.textAlign = 'left'; ctx.font = `700 30px ${MONO}`; ctx.fillStyle = '#f1f5f9'; ctx.fillText(fmtLen(nice), x0, y - 24);
      ctx.textAlign = 'right'; ctx.font = `600 20px ${FONT}`; ctx.fillStyle = '#94a3b8'; spaced(ctx, 'PHÓNG ĐẠI', 1008, y - 46, 3);
      ctx.textAlign = 'right'; ctx.font = `700 40px ${MONO}`; ctx.fillStyle = '#f1f5f9'; ctx.fillText('×' + fmtMag(0.065 / pw), 1008, y);
      ctx.globalAlpha = 1;
    }
    // thông điệp kết
    const fa = win(t, 18.35, 22, 0.5, 0.3);
    if (fa > 0.01) {
      const y = 1478 + (1 - easeOut((t - 18.35) / 0.7)) * 30;
      ctx.globalAlpha = fa; ctx.textAlign = 'center';
      ctx.font = `600 32px ${FONT}`; ctx.fillStyle = '#a9b8cc'; ctx.fillText('Một chip M1 có', 540, y - 112);
      ctx.font = `800 130px ${FONT}`;
      const tg = ctx.createLinearGradient(340, 0, 740, 0); tg.addColorStop(0, '#67e8f9'); tg.addColorStop(0.5, '#a78bfa'); tg.addColorStop(1, '#f472b6');
      ctx.save(); ctx.shadowColor = 'rgba(167,139,250,0.55)'; ctx.shadowBlur = 40; ctx.fillStyle = tg; ctx.fillText('16 tỷ', 540, y); ctx.restore();
      ctx.font = `600 38px ${FONT}`; ctx.fillStyle = '#ffffff'; ctx.fillText('bóng bán dẫn như thế này', 540, y + 60);
      ctx.globalAlpha = 1;
    }
    ctx.restore();
  }

  /* ============================ dựng khung hình ============================ */
  const view = document.getElementById('c');
  const vctx = view.getContext('2d');
  const mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
  const scene = mk(), sctx = scene.getContext('2d');
  const layer = mk(), lctx = layer.getContext('2d');
  const acc = mk(), actx = acc.getContext('2d');
  function featherMask(g, x, y, w, h, F) { // giữ phần trong hình chữ nhật, mép mờ dần
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'destination-in';
    for (const horiz of [true, false]) {
      const a0 = horiz ? x : y, len = horiz ? w : h, fx = clamp(F / len, 0, 0.5);
      const gr = horiz ? g.createLinearGradient(a0, 0, a0 + len, 0) : g.createLinearGradient(0, a0, 0, a0 + len);
      gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(fx, 'rgba(0,0,0,1)'); gr.addColorStop(1 - fx, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(0, 0, W, H);
    }
    g.restore();
  }
  function drawIncoming(ctx, j, Tj, p, t) {
    lctx.setTransform(1, 0, 0, 1, 0, 0); lctx.globalAlpha = 1; lctx.globalCompositeOperation = 'source-over';
    lctx.clearRect(0, 0, W, H);
    LEVELS[j](lctx, Tj, t, 1);
    if (j === 1) { // quét từ trên xuống như soi X-quang xuyên nắp kim loại
      const y0 = Tj.a * DIE.y + Tj.by - 40, y1 = Tj.a * (DIE.y + DIE.s) + Tj.by + 40, yw = lerp(y0, y1, p), soft = 46;
      lctx.globalCompositeOperation = 'destination-in';
      const gr = lctx.createLinearGradient(0, yw - soft, 0, yw + soft); gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      lctx.fillStyle = gr; lctx.fillRect(0, 0, W, H);
      lctx.globalCompositeOperation = 'source-over';
      ctx.drawImage(layer, 0, 0);
      const la = Math.sin(Math.PI * p);
      if (la > 0.01) {
        const x0 = Tj.a * DIE.x + Tj.bx, x1 = Tj.a * (DIE.x + DIE.s) + Tj.bx;
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        const lg = ctx.createLinearGradient(0, yw - 26, 0, yw + 26);
        lg.addColorStop(0, 'rgba(103,232,249,0)'); lg.addColorStop(0.5, `rgba(103,232,249,${0.55 * la})`); lg.addColorStop(1, 'rgba(103,232,249,0)');
        ctx.fillStyle = lg; ctx.fillRect(x0 - 20, yw - 26, x1 - x0 + 40, 52);
        ctx.fillStyle = `rgba(220,250,255,${0.9 * la})`; ctx.fillRect(x0 - 20, yw - 1.5, x1 - x0 + 40, 3);
        ctx.restore();
      }
      return;
    }
    if (j === 3 || j === 4) {
      const fx = Tj.bx, fy = Tj.by, fw = Tj.a * W, fh = Tj.a * H, F = 0.14 * fw;
      if (fx > -F || fy > -F || fx + fw < W + F || fy + fh < H + F) featherMask(lctx, fx, fy, fw, fh, F);
    }
    ctx.globalAlpha = p; ctx.drawImage(layer, 0, 0); ctx.globalAlpha = 1;
  }
  function renderScene(ctx, t) {
    const Z = ZC(t), cam = camera(Z), { k, f, T } = cam;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    drawBackground(ctx, t);
    const start = k >= 4 ? 4 : k === 3 ? 3 : 0, end = Math.min(5, k + 1);
    const A = []; for (let j = 0; j <= 5; j++) A[j] = j <= k ? 1 : j === k + 1 ? sstep(TR[k].fade[0], TR[k].fade[1], f) : 0;
    for (let j = start; j <= end; j++) {
      if (A[j] <= 0.002) continue;
      if (j === k + 1) drawIncoming(ctx, j, T[j], A[j], t);
      else {
        const a = j === 4 && k === 5 ? 1 - sstep(16.45, 16.95, t) : 1;
        if (a > 0.002) LEVELS[j](ctx, T[j], t, a);
      }
      if (j + 1 <= end && A[j + 1] > 0.002) { // làm tối cấp ngoài để cấp trong nổi bật
        ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(2,4,10,${0.5 * A[j + 1]})`; ctx.fillRect(0, 0, W, H);
      }
    }
    drawStreaks(ctx, t, Z);
    drawLabels(ctx, t, cam);
    drawHUD(ctx, t, cam);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
    ctx.drawImage(TEX.vignette, 0, 0);
    if (t < 0.25) { ctx.fillStyle = `rgba(0,0,0,${0.4 * (1 - sstep(0, 0.25, t))})`; ctx.fillRect(0, 0, W, H); }
  }
  // samples > 1: nhoè chuyển động bằng cách trộn nhiều khung con trong thời gian "mở màn trập"
  function renderFrame(t, samples = 1, shutter = 0.5, fps = 30) {
    if (samples <= 1) { renderScene(vctx, t); return; }
    actx.setTransform(1, 0, 0, 1, 0, 0); actx.globalCompositeOperation = 'source-over';
    for (let i = 0; i < samples; i++) {
      renderScene(sctx, clamp(t + ((i + 0.5) / samples - 0.5) * shutter / fps, 0, DURATION));
      actx.globalAlpha = 1 / (i + 1); actx.drawImage(scene, 0, 0);
    }
    vctx.setTransform(1, 0, 0, 1, 0, 0); vctx.globalAlpha = 1; vctx.drawImage(acc, 0, 0);
  }

  /* ============================ khởi động ============================ */
  const params = new URLSearchParams(location.search);
  const RENDER = params.has('render');
  if (RENDER) document.body.classList.add('render');
  async function init() {
    if (document.fonts && document.fonts.load) {
      const probe = 'Chip ẩn ộ ữ × µ 0123';
      await Promise.all(['400 30px "Be Vietnam Pro"', '500 30px "Be Vietnam Pro"', '600 30px "Be Vietnam Pro"', '700 30px "Be Vietnam Pro"', '800 30px "Be Vietnam Pro"',
        '500 30px "JetBrains Mono"', '700 30px "JetBrains Mono"', '800 30px "JetBrains Mono"'].map(f => document.fonts.load(f, probe).catch(() => null)));
      await document.fonts.ready;
    }
    buildTextures();
    return true;
  }
  function startPlayer() {
    const bar = document.getElementById('bar'), hint = document.getElementById('hint');
    let paused = false, t = 0, last = performance.now();
    if (params.has('t')) { t = clamp(+params.get('t') || 0, 0, DURATION); paused = true; }
    const loop = now => {
      const dt = Math.min(0.1, (now - last) / 1000); last = now;
      if (!paused) { t += dt; if (t >= DURATION) t = 0; }
      renderFrame(t);
      bar.style.width = (t / DURATION * 100) + '%';
      requestAnimationFrame(loop);
    };
    view.addEventListener('click', () => { paused = !paused; });
    addEventListener('keydown', e => {
      if (e.code === 'Space') { paused = !paused; e.preventDefault(); }
      else if (e.key === 'ArrowRight') t = Math.min(DURATION - 0.01, t + 1);
      else if (e.key === 'ArrowLeft') t = Math.max(0, t - 1);
      else if (e.key === 'r' || e.key === 'R') t = 0;
    });
    setTimeout(() => { hint.style.opacity = 0; }, 3500);
    requestAnimationFrame(loop);
  }
  const ready = init().then(() => { if (!RENDER) startPlayer(); return true; });
  window.M1 = { W, H, DURATION, renderFrame, ready };
})();
