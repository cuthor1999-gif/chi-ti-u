/* Cảnh 1–4: mở đầu, bài toán, ví dụ 8 lọ, vì sao 8 que là đủ. */
(() => {
const V = window.V;
const { W, C, nb, seg, lerp, E, clamp, bit, hash, txt, rich, ring, panel, bottle, bottleFast, strip, flyDrop, skull, spinner, chip, font } = V;

// ---------- bố cục dùng chung ----------
const G = (V.G = { x0: 120, y0: 140, cell: 45, bh: 38 });
const cellC = (V.cellC = n => ({ x: G.x0 + (n & 15) * G.cell + G.cell / 2, y: G.y0 + (n >> 4) * G.cell + G.cell / 2 }));
const S = (V.S = { x0: 1040, dx: 104, w: 60, top: 215, h: 360 });
const sx = (V.sx = k => S.x0 + k * S.dx);
V.padY = S.top + S.w * 0.16 + S.h * 0.27 / 2;
V.PX = (sx(0) + sx(7)) / 2; // tâm khu que thử
V.grid = (ctx, f) => {
  for (let n = 0; n < 256; n++) {
    const o = f(n); if (!o) continue;
    const c = cellC(n);
    bottleFast(ctx, c.x, c.y + G.bh / 2, G.bh, o.label ?? '', o.a ?? 1, o.s ?? 1);
  }
};
// công thức hiện dần từng phần: parts = [{s, c}]
V.formula = (ctx, parts, x, y, size, t, t0, dt) => {
  ctx.font = font(size, 800);
  const ws = parts.map(p => ctx.measureText(p.s).width);
  let cx = x - ws.reduce((a, b) => a + b, 0) / 2;
  parts.forEach((p, i) => {
    const u = seg(t, t0 + i * dt, t0 + i * dt + 0.35);
    if (u > 0) {
      ctx.save(); ctx.translate(cx + ws[i] / 2, y); const s = E.back(u); ctx.scale(s, s);
      txt(ctx, p.s, 0, 0, size, { w: 800, c: p.c || C.ink, a: 'center', b: 'middle', alpha: clamp(u * 2) });
      ctx.restore();
    }
    cx += ws[i];
  });
};
const SC = (V.SCENES = []);

// ================= 1. Mở đầu =================
SC.push({
  id: 'mo-dau', name: 'Mở đầu', dur: 6, fadeIn: false,
  draw(ctx, t, P) {
    const a1 = E.out(seg(t, 0.2, 1)), a2 = E.out(seg(t, 0.7, 1.5));
    txt(ctx, '256 lọ nước, 1 lọ có độc', W / 2, 300 - (1 - a1) * 30, 92, { w: 800, a: 'center', alpha: a1 });
    rich(ctx, 'Tìm ra lọ độc chỉ với {y:8 que thử}, trong đúng {y:1 lượt thử}', W / 2, 385 - (1 - a2) * 20, 44, { w: 500, c: C.mute, alpha: a2 });
    const labels = ['0', '1', '2', '3', '…', '252', '253', '254', '255'];
    labels.forEach((l, i) => {
      const u = seg(t, 1 + i * 0.07, 1.5 + i * 0.07); if (u <= 0) return;
      const s = E.back(u), h = 130 * s;
      bottle(ctx, 230 + i * 100, 830, h, { label: s > 0.6 ? l : '' });
    });
    for (let k = 0; k < 8; k++) {
      const u = E.out(seg(t, 1.4 + k * 0.06, 2 + k * 0.06)); if (u <= 0) continue;
      const res = E.out(seg(t, 3.7 + k * 0.08, 4.2 + k * 0.08));
      strip(ctx, 1190 + k * 80, 590 + (1 - u) * 300, 50, 240, { alpha: u, wet: seg(t, 2.6, 3.4), res, color: bit(P, k) ? 'r' : 'g', dev: t > 3.1 && t < 4.4 ? t * 1.4 : null });
    }
    for (let i = 0; i < 6; i++) {
      const b = [0, 2, 3, 5, 6, 8][i], k = [1, 6, 3, 0, 4, 7][i];
      flyDrop(ctx, t, 2.2 + i * 0.12, 0.7, 230 + b * 100, 712, 1190 + k * 80, 640, 9, 120);
    }
  },
  caps: [[0.3, 5.9, null]], // chỉ có lời đọc, chữ đã ở trên màn hình
  sfx: () => [[0.25, 'whoosh'], ...[...Array(9)].map((_, i) => [1 + i * 0.07, 'pop', 0.8 + i * 0.04]), [1.4, 'whoosh'],
    ...[0, 1, 2, 3, 4, 5].map(i => [2.9 + i * 0.12, 'drip', 0.9 + i * 0.05]), [4.2, 'chime']]
});

// ================= 2. Bài toán =================
const legend = (ctx, t, x, poison, t0) => {
  bottle(ctx, x, 852, 120);
  if (poison) skull(ctx, x, 852 - 120 * 0.3, 40, 1);
  const res = E.out(seg(t, t0 + 0.8, t0 + 1.3));
  strip(ctx, x + 95, 690, 44, 165, { wet: seg(t, t0 + 0.7, t0 + 0.8), res, color: poison ? 'r' : 'g' });
  flyDrop(ctx, t, t0, 0.7, x, 735, x + 95, 712, 8, 70);
  txt(ctx, poison ? 'Nước có độc' : 'Nước sạch', x + 140, 762, 30, { w: 700 });
  rich(ctx, poison ? '→ que {r:ĐỎ}' : '→ que {g:XANH}', x + 140, 808, 30, { w: 500, a: 'left' });
};
SC.push({
  id: 'bai-toan', name: 'Bài toán', dur: 22,
  draw(ctx, t, P) {
    V.grid(ctx, n => {
      const d = ((n >> 4) + (n & 15)) * 0.045, u = seg(t, 0.15 + d, 0.55 + d);
      return u > 0 ? { s: E.back(u) } : null;
    });
    // kính lúp đi tìm
    const ma = seg(t, 2.3, 2.8) * (1 - seg(t, 5.4, 5.9));
    if (ma > 0) {
      const q = t * 0.9, mx = 480 + Math.sin(q * 1.3) * 230, my = 500 + Math.sin(q * 2.1 + 1) * 200;
      ctx.save(); ctx.globalAlpha = ma;
      ctx.beginPath(); ctx.arc(mx, my, 70, 0, Math.PI * 2); ctx.fillStyle = 'rgba(10,24,32,.55)'; ctx.fill();
      ctx.lineWidth = 9; ctx.strokeStyle = C.ink; ctx.stroke();
      ctx.lineCap = 'round'; ctx.lineWidth = 16; ctx.beginPath(); ctx.moveTo(mx + 52, my + 52); ctx.lineTo(mx + 110, my + 110); ctx.stroke(); ctx.lineCap = 'butt';
      txt(ctx, '?', mx, my + 4, 80, { w: 800, a: 'center', b: 'middle', c: C.yellow });
      ctx.restore();
    }
    // 8 que
    const sa = seg(t, 5.6, 6.1);
    txt(ctx, '8 que thử', V.PX, 150, 32, { w: 700, a: 'center', alpha: sa });
    const glow = t > 17.6 && t < 21.4 ? 0.5 + 0.5 * Math.sin((t - 17.6) * 5) : 0;
    for (let k = 0; k < 8; k++) {
      const u = E.out(seg(t, 5.6 + k * 0.07, 6.3 + k * 0.07)); if (u <= 0) continue;
      strip(ctx, sx(k) + (1 - u) * 500, S.top, S.w, S.h, { alpha: u, glow });
      txt(ctx, 'Que ' + (k + 1), sx(k) + (1 - u) * 500, S.top + S.h + 36, 22, { a: 'center', c: C.mute, alpha: u });
    }
    // chú thích màu
    const la = seg(t, 7.8, 8.3) * (1 - seg(t, 12.3, 12.7));
    if (la > 0) {
      ctx.save(); ctx.globalAlpha = la;
      panel(ctx, 1010, 640, 788, 240);
      legend(ctx, t, 1068, false, 8.6);
      legend(ctx, t, 1452, true, 10);
      ctx.restore();
    }
    // thử riêng từng lọ?
    const na = seg(t, 12.6, 13.1) * (1 - seg(t, 16.9, 17.3));
    if (na > 0) {
      ctx.save(); ctx.globalAlpha = na;
      panel(ctx, 1010, 640, 788, 240);
      txt(ctx, 'Thử riêng từng lọ?', V.PX, 704, 32, { a: 'center', c: C.mute, w: 500 });
      txt(ctx, 'Cần tới 255 que', V.PX, 784, 62, { a: 'center', w: 800 });
      const sk = E.io(seg(t, 14.1, 14.6));
      if (sk > 0) { ctx.strokeStyle = C.red; ctx.lineWidth = 8; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(V.PX - 240, 764); ctx.lineTo(V.PX - 240 + 480 * sk, 764); ctx.stroke(); ctx.lineCap = 'butt'; }
      txt(ctx, 'Nhưng chỉ có 8 que!', V.PX, 850, 38, { a: 'center', w: 800, c: C.yellow, alpha: seg(t, 14.9, 15.3) });
      ctx.restore();
    }
    // chỉ 1 lượt
    const oa = seg(t, 17.2, 17.7);
    if (oa > 0) {
      ctx.save(); ctx.globalAlpha = oa;
      panel(ctx, 1010, 640, 788, 240);
      const cx = 1110, cy = 760;
      ctx.beginPath(); ctx.arc(cx, cy, 54, 0, Math.PI * 2); ctx.fillStyle = C.label; ctx.fill();
      ctx.lineWidth = 6; ctx.strokeStyle = C.mute; ctx.stroke();
      ctx.strokeStyle = C.labelInk; ctx.lineCap = 'round';
      const a1 = (t - 17.2) * 2.4, a2 = (t - 17.2) * 0.4;
      ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.sin(a1) * 40, cy - Math.cos(a1) * 40); ctx.stroke();
      ctx.lineWidth = 8; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.sin(a2) * 26, cy - Math.cos(a2) * 26); ctx.stroke();
      ctx.lineCap = 'butt';
      txt(ctx, 'Que cần thời gian mới hiện màu', 1196, 742, 30, { c: C.mute, w: 500 });
      rich(ctx, 'Chỉ thử {y:1 lượt}: 8 que cùng lúc', 1196, 798, 36, { a: 'left', w: 600 });
      ctx.restore();
    }
  },
  caps: [
    [0.3, 5.6, 'Có 256 lọ nước lọc trông giống hệt nhau, nhưng chỉ đúng {r:1 lọ} có độc.'],
    [5.8, 12.4, 'Ta có 8 que thử. Nhỏ nước lên que rồi chờ: không độc thì que {g:XANH}, có độc thì que {r:ĐỎ}.'],
    [12.6, 17, 'Nếu thử riêng từng lọ thì cần tới 255 que (lọ cuối cùng tự suy ra được). Nhưng ta chỉ có 8!'],
    [17.2, 21.6, 'Que cần thời gian mới hiện màu, nên ta muốn thử đúng {y:1 lượt}: cả 8 que cùng lúc.']
  ],
  sfx: () => [...[...Array(14)].map((_, i) => [0.2 + i * 0.11, 'pop', 0.7 + i * 0.05]), [2.4, 'whoosh'], [5.6, 'whoosh'],
    [9.3, 'drip'], [9.6, 'green'], [10.7, 'drip'], [11, 'red'], [14.1, 'bonk'], [14.95, 'pop', 1.3],
    ...[0, 1, 2, 3, 4].map(i => [17.7 + i * 0.5, 'tick'])]
});

// ================= 3. Ví dụ nhỏ: 8 lọ, 3 que =================
const SB = { x0: 150, dx: 128, yb: 600, h: 150 };
const SS = { x0: 1330, dx: 170, w: 76, top: 290, h: 400 };
const SV = [4, 2, 1];
const sb = (n, j) => (n >> (2 - j)) & 1;
const bx = i => SB.x0 + i * SB.dx, ssx = j => SS.x0 + j * SS.dx;
const spadY = SS.top + SS.w * 0.16 + SS.h * 0.27 / 2;
// lịch nhỏ giọt: lọ 5 chậm, các lọ khác nhanh
const smallDrops = (() => {
  const out = [];
  [[5, 0, 14.4, 0.9], [5, 2, 14.9, 0.9]].forEach(([i, j, t0, d]) => out.push({ i, j, t0, d }));
  [1, 2, 3, 4, 6, 7].forEach((i, idx) => {
    let m = 0;
    for (let j = 0; j < 3; j++) if (sb(i, j)) out.push({ i, j, t0: 17.2 + idx * 0.5 + m++ * 0.12, d: 0.6 });
  });
  return out;
})();
SC.push({
  id: 'vi-du-nho', name: 'Ví dụ nhỏ: 8 lọ, 3 que', dur: 36,
  draw(ctx, t) {
    const P5 = 5;
    // lọ
    for (let i = 0; i < 8; i++) {
      const u = seg(t, 0.2 + i * 0.09, 0.65 + i * 0.09); if (u <= 0) continue;
      const s = E.back(u);
      const desc = 6.9 + i * 0.7;
      const hi = (seg(t, desc, desc + 0.15) * (1 - seg(t, desc + 0.6, desc + 0.75)));
      const hi5 = i === P5 ? seg(t, 13.6, 13.9) * (1 - seg(t, 16.9, 17.2)) : 0;
      if (hi + hi5 > 0) ring(ctx, bx(i), SB.yb - SB.h * 0.47, SB.h * 0.58, C.yellow, 4, Math.max(hi, hi5));
      const win = i === P5 ? seg(t, 28.9, 29.4) : 0;
      if (win > 0) {
        ctx.save(); ctx.shadowColor = C.yellow; ctx.shadowBlur = 40 * win;
        ring(ctx, bx(i), SB.yb - SB.h * 0.47, SB.h * 0.58, C.yellow, 6, win); ctx.restore();
      }
      bottle(ctx, bx(i), SB.yb, SB.h * s, { label: s > 0.5 ? String(i) : '' });
      if (i === P5) skull(ctx, bx(i) + SB.h * 0.27, SB.yb - SB.h * 0.95, 54 * E.back(seg(t, 21, 21.4)), seg(t, 21, 21.1));
      // ô mã 4-2-1
      const ca = seg(t, desc, desc + 0.3);
      if (ca > 0) {
        const rc = E.out(seg(t, 30.5 + i * 0.08, 31 + i * 0.08));
        for (let j = 0; j < 3; j++) {
          const on = sb(i, j), x = bx(i) + (j - 1) * 36, y = 648;
          const lit = on ? E.out(seg(t, desc + 0.15 + j * 0.08, desc + 0.4 + j * 0.08)) : 0;
          let fill = lit > 0 ? V.mix('#20323b', C.yellow, lit) : '#20323b';
          if (rc > 0) fill = V.mix(fill.startsWith('#') ? fill : '#ffd23f', on ? C.red : C.green, rc);
          chip(ctx, x, y, 32, 34, String(SV[j]), fill, lit > 0.5 || rc > 0.5 ? C.labelInk : C.mute, ca);
        }
        if (i === P5 && rc > 0) { V.rr(ctx, bx(i) - 58, 622, 116, 52, 12); ctx.lineWidth = 4; ctx.strokeStyle = C.yellow; ctx.globalAlpha = rc; ctx.stroke(); ctx.globalAlpha = 1; }
        const parts = SV.filter((_, j) => sb(i, j));
        txt(ctx, parts.length ? parts.join('+') : '0', bx(i), 716, 30, { w: 700, a: 'center', alpha: seg(t, desc + 0.35, desc + 0.6), c: parts.length ? C.ink : C.mute });
      }
    }
    // que thử
    const cnt = [0, 0, 0];
    smallDrops.forEach(d => { if (t >= d.t0 + d.d) cnt[d.j]++; });
    for (let j = 0; j < 3; j++) {
      const u = E.out(seg(t, 1 + j * 0.1, 1.6 + j * 0.1)); if (u <= 0) continue;
      const x = ssx(j) + (1 - u) * 400;
      txt(ctx, String(SV[j]), x, 266, 52, { w: 800, a: 'center', c: C.yellow, alpha: u });
      const res = E.out(seg(t, 24.4 + j * 0.25, 24.9 + j * 0.25));
      strip(ctx, x, SS.top, SS.w, SS.h, { alpha: u, wet: cnt[j] / 4, res, color: sb(P5, j) ? 'r' : 'g', dev: t > 22 && t < 24.9 ? t * 1.3 : null });
      txt(ctx, cnt[j] + ' giọt', x, 730, 26, { a: 'center', c: C.mute, alpha: u * seg(t, 14, 14.4) });
    }
    smallDrops.forEach(d => flyDrop(ctx, t, d.t0, d.d, bx(d.i), SB.yb - SB.h * 0.86, ssx(d.j), spadY - 20, 11, 150));
    const wa = seg(t, 22, 22.3) * (1 - seg(t, 24.8, 25.1));
    spinner(ctx, ssx(0) - 10, 808, 18, t, wa);
    txt(ctx, 'Đang chờ kết quả…', ssx(0) + 22, 818, 30, { c: C.mute, alpha: wa });
    V.formula(ctx, [{ s: '4', c: C.red }, { s: ' + ' }, { s: '1', c: C.red }, { s: ' = ' }, { s: '5', c: C.yellow }], ssx(1), 826, 68, t, 27.8, 0.3);
  },
  caps: [
    [0.3, 6.4, 'Thử bài toán nhỏ trước: 8 lọ đánh số từ 0 đến 7, và 3 que thử ghi giá trị {y:4}, {y:2}, {y:1}.'],
    [6.6, 13.2, 'Mỗi số từ 0 đến 7 đều là tổng của vài số trong {y:4, 2, 1}, và chỉ có đúng một cách viết.'],
    [13.4, 20.6, `Nhỏ một giọt từ mỗi lọ lên các que có trong tổng của nó. Ví dụ ${nb('lọ 5 = 4 + 1')} → nhỏ lên que 4 và que 1.`],
    [20.8, 27.4, 'Giả sử lọ 5 có độc. Thử cả 3 que cùng lúc rồi chờ: que 4 {r:ĐỎ}, que 2 {g:XANH}, que 1 {r:ĐỎ}.'],
    [27.6, 35.4, `Cộng giá trị các que {r:ĐỎ}: ${nb('4 + 1 = 5')}, đúng là lọ số 5! Mỗi lọ có một kiểu màu riêng, không lọ nào trùng.`]
  ],
  sfx: () => [...[...Array(8)].map((_, i) => [0.2 + i * 0.09, 'pop', 0.8 + i * 0.05]), [1, 'whoosh'],
    ...[...Array(8)].map((_, i) => [6.9 + i * 0.7, 'tick', 1 + i * 0.04]),
    ...smallDrops.map(d => [d.t0 + d.d, 'drip', 0.9 + d.j * 0.12]), [21, 'bonk'],
    [24.4, 'red'], [24.65, 'green'], [24.9, 'red'], [27.8, 'tick'], [28.4, 'tick'], [28.9, 'chime'], [30.5, 'whoosh']]
});

// ================= 4. Vì sao 8 que là đủ =================
const T = { x0: 340, x1: 1800, y0: 170, dy: 78 };
const span = (T.x1 - T.x0) / 255;
const nX = (k, j) => T.x0 + ((j + 0.5) * 2 ** (8 - k) - 0.5) * span;
const nY = k => T.y0 + k * T.dy;
const LV = [1, 2.6, 4.2, 6.6, 7.5, 8.4, 9.3, 10.2];
SC.push({
  id: 'vi-sao', name: 'Vì sao 8 que là đủ', dur: 22, fadeOut: false,
  draw(ctx, t) {
    const ta = 1 - seg(t, 18.4, 19.4);
    if (ta > 0) {
      ctx.save(); ctx.globalAlpha = ta;
      ctx.beginPath(); ctx.arc(nX(0, 0), nY(0), 12 * E.back(seg(t, 0.3, 0.7)), 0, Math.PI * 2); ctx.fillStyle = C.ink; ctx.fill();
      for (let k = 1; k <= 8; k++) {
        const d = k <= 3 ? 0.9 : 0.6, u = E.out(seg(t, LV[k - 1], LV[k - 1] + d));
        if (u <= 0) continue;
        ctx.lineWidth = Math.max(1, 6.5 - k * 0.72);
        for (const side of [0, 1]) {
          ctx.beginPath();
          for (let j = side; j < 2 ** k; j += 2) {
            const px = nX(k - 1, j >> 1), py = nY(k - 1);
            ctx.moveTo(px, py); ctx.lineTo(lerp(px, nX(k, j), u), lerp(py, nY(k), u));
          }
          ctx.strokeStyle = side ? C.red : C.green; ctx.stroke();
        }
        if (u > 0.9 && k < 8) {
          ctx.fillStyle = C.ink;
          ctx.beginPath();
          for (let j = 0; j < 2 ** k; j++) { ctx.moveTo(nX(k, j) + 8 - k, nY(k)); ctx.arc(nX(k, j), nY(k), Math.max(1.6, 8 - k), 0, Math.PI * 2); }
          ctx.fill();
        }
        const la = seg(t, LV[k - 1] + 0.3, LV[k - 1] + 0.7);
        rich(ctx, `${k} que → {y:${2 ** k}}`, 300, nY(k) + 11, 30, { a: 'right', w: 600, alpha: la });
        if (k === 3) txt(ctx, '(như ví dụ 8 lọ)', 300, nY(3) + 42, 22, { a: 'right', c: C.mute, alpha: la * (1 - seg(t, 6.6, 7)) });
      }
      // công thức 2^8 = 256
      const fa = seg(t, 12.7, 13.1);
      if (fa > 0) {
        const s = E.back(fa);
        ctx.save(); ctx.translate(1800, 110); ctx.scale(s, s);
        ctx.font = font(64, 800); const w1 = ctx.measureText(' = 256').width;
        txt(ctx, ' = 256', 0, 0, 64, { w: 800, a: 'right', c: C.yellow });
        txt(ctx, '8', -w1 - 2, -30, 36, { w: 800, a: 'right', c: C.yellow });
        ctx.font = font(36, 800); const w2 = ctx.measureText('8').width;
        txt(ctx, '2', -w1 - w2 - 6, 0, 64, { w: 800, a: 'right', c: C.yellow });
        ctx.restore();
      }
      ctx.restore();
    }
    // lá → lọ
    const glow = seg(t, 12.8, 13.3);
    for (let i = 0; i < 256; i++) {
      if (t < LV[7] + 0.55) break;
      const lx = nX(8, i), ly = nY(8);
      const st = 18.5 + (i / 255) * 1 + hash(i) * 0.3, u = E.io(seg(t, st, st + 1.6));
      if (u <= 0) {
        const r = 2.6 + glow * (1.2 + Math.sin(t * 6 + i * 0.3));
        ctx.beginPath(); ctx.arc(lx, ly, r, 0, Math.PI * 2); ctx.fillStyle = i & 1 ? C.red : C.green; ctx.fill();
        continue;
      }
      const c = cellC(i), p = V.arcPos(lx, ly, c.x, c.y + G.bh / 2, u, 120);
      if (u < 0.35) { ctx.beginPath(); ctx.arc(p.x, p.y, 3, 0, Math.PI * 2); ctx.fillStyle = i & 1 ? C.red : C.green; ctx.globalAlpha = 1 - u / 0.35; ctx.fill(); ctx.globalAlpha = 1; }
      bottleFast(ctx, p.x, p.y, G.bh, '', seg(u, 0.1, 0.45), lerp(0.2, 1, u));
    }
  },
  caps: [
    [0.3, 6.2, 'Vì sao 8 que là đủ? Mỗi que chỉ có 2 kết quả: {g:XANH} hoặc {r:ĐỎ}.'],
    [6.4, 12.4, 'Mỗi que thêm vào làm số kiểu màu gấp đôi: 2, 4, 8, 16, 32, 64, 128, 256.'],
    [12.6, 18.2, '8 que cho 2⁸ = {y:256} kiểu màu khác nhau, vừa đúng bằng số lọ!'],
    [18.4, 21.8, 'Mỗi kiểu màu sẽ là {y:mã riêng} của đúng một lọ.']
  ],
  sfx: () => [[0.3, 'pop', 0.7], ...LV.map((l, k) => [l, 'pop', 0.75 + k * 0.1]), [12.8, 'chime'], [18.5, 'whoosh'],
    ...[...Array(10)].map((_, i) => [19 + i * 0.17, 'pop', 0.9 + i * 0.06])]
});
})();
