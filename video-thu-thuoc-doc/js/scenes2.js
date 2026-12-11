/* Cảnh 5–8: 256 lọ và 8 que, thử và đọc kết quả, vì sao luôn đúng, tóm tắt. */
(() => {
const V = window.V;
const { C, nb, seg, lerp, E, clamp, bit, code, hash, VAL, txt, rich, ring, panel, bottle, strip, flyDrop, skull, spinner, chip, font, G, S, cellC, sx } = V;
const SC = V.SCENES;
const terms = P => VAL.filter((_, k) => bit(P, k));
// lời đọc riêng cho lọ P nếu có sẵn (lọ 178, lọ 0), nếu không thì ghép từ các đoạn số
const vk = (base, P, make) => (V.VOICE && V.VOICE.clips[`${base}@${P}`] ? `${base}@${P}` : make());
const fitSize = (ctx, s, size, maxW) => { ctx.font = font(size, 800); return size * Math.min(1, maxW / ctx.measureText(s).width); };

// ================= 5. 256 lọ, 8 que =================
const EX = [{ n: 13, t0: 7 }, { n: 200, t0: 12.8 }, { n: 0, t0: 17.4, t1: 19.6 }];
EX.forEach((e, i) => { e.t1 = e.t1 || EX[i + 1].t0; e.drops = []; let m = 0; for (let k = 0; k < 8; k++) if (bit(e.n, k)) e.drops.push({ k, t0: e.t0 + 1.4 + m++ * 0.22, d: 0.8 }); });
const WIN = k => 19.9 + k * 1.3;
const STREAM = [...Array(8)].map((_, k) => {
  const pool = []; for (let n = 0; n < 256; n++) if (bit(n, k)) pool.push(n);
  return [...Array(30)].map((_, m) => ({ n: pool[Math.floor(hash(k * 97 + m * 13) * 128)], t0: WIN(k) + 0.1 + m * 0.025, d: 0.55 }));
});
const exCount = (k, t) => EX.reduce((a, e) => a + e.drops.filter(d => d.k === k && t >= d.t0 + d.d).length, 0);
const hlK = (k, t) => seg(t, WIN(k), WIN(k) + 0.25) * (1 - seg(t, WIN(k) + 1.25, WIN(k) + 1.5));
SC.push({
  id: 'tam-que', name: '256 lọ, 8 que: mỗi que một giá trị', dur: 32, fadeIn: false, fadeOut: false,
  draw(ctx, t) {
    const hl = [...Array(8)].map((_, k) => hlK(k, t));
    const any = hl.some(h => h > 0);
    if (any) {
      for (let n = 0; n < 256; n++) {
        let h = 0; for (let k = 0; k < 8; k++) if (bit(n, k)) h += hl[k];
        if (h <= 0) continue;
        const c = cellC(n);
        ctx.fillStyle = `rgba(255,210,63,${0.17 * clamp(h)})`;
        ctx.fillRect(c.x - G.cell / 2 + 1.5, c.y - G.cell / 2 + 1.5, G.cell - 3, G.cell - 3);
      }
    }
    V.grid(ctx, n => {
      const tl = 0.7 + n * 0.008, u = seg(t, tl, tl + 0.25);
      let dim = 0; if (any) for (let k = 0; k < 8; k++) if (!bit(n, k)) dim += hl[k];
      return { label: u > 0.3 ? String(n) : '', s: 1 + 0.25 * Math.sin(Math.PI * u), a: 1 - 0.62 * clamp(dim) };
    });
    // vòng chọn ví dụ
    EX.forEach(e => {
      const a = seg(t, e.t0, e.t0 + 0.3) * (1 - seg(t, e.t1 - 0.3, e.t1));
      if (a > 0) { const c = cellC(e.n); ring(ctx, c.x, c.y - 2, 30 + 3 * Math.sin(t * 6), C.yellow, 4, a); }
    });
    // que
    for (let k = 0; k < 8; k++) {
      const u = E.out(seg(t, 0.2 + k * 0.08, 0.8 + k * 0.08)); if (u <= 0) continue;
      const x = sx(k) + (1 - u) * 400;
      let cnt = exCount(k, t);
      if (t > WIN(k) + 0.1) cnt = Math.round(lerp(cnt, 128, seg(t, WIN(k) + 0.1, WIN(k) + 1.15)));
      txt(ctx, String(VAL[k]), x, 196, 40, { w: 800, a: 'center', c: C.yellow, alpha: u });
      strip(ctx, x, S.top, S.w, S.h, { alpha: u, wet: cnt ? 0.15 + 0.85 * cnt / 128 : 0, glow: hl[k] });
      txt(ctx, cnt + ' giọt', x, S.top + S.h + 34, 21, { a: 'center', c: C.mute, alpha: u * seg(t, 7, 7.4) });
    }
    // ví dụ: số = tổng, chữ số nhị phân dưới mỗi que
    EX.forEach(e => {
      const a = seg(t, e.t0 + 0.2, e.t0 + 0.5) * (1 - seg(t, e.t1 - 0.3, e.t1));
      if (a <= 0) return;
      const tr = terms(e.n);
      const line = tr.length ? `Lọ ${e.n} = ${tr.join(' + ')}` : 'Lọ 0: không nhỏ lên que nào';
      txt(ctx, line, V.PX, 820, 44, { w: 700, a: 'center', alpha: a });
      for (let k = 0; k < 8; k++) {
        const u = seg(t, e.t0 + 0.4 + k * 0.06, e.t0 + 0.7 + k * 0.06);
        const on = bit(e.n, k);
        chip(ctx, sx(k), 700, 58, 64, String(on), on ? C.yellow : '#20323b', on ? C.labelInk : C.mute, a * clamp(u * 2), E.back(u));
      }
      const c = cellC(e.n);
      e.drops.forEach(d => flyDrop(ctx, t, d.t0, d.d, c.x, c.y - G.bh / 2, sx(d.k), V.padY - 16, 9, 140));
    });
    // dòng giọt cho cả 256 lọ
    STREAM.forEach((list, k) => {
      if (t < WIN(k) || t > WIN(k) + 1.6) return;
      list.forEach(d => { const c = cellC(d.n); flyDrop(ctx, t, d.t0, d.d, c.x, c.y - G.bh / 2, sx(k), V.padY - 12, 6, 90); });
    });
  },
  caps: [
    [0.3, 6.6, 'Đánh số các lọ từ 0 đến 255. Ghi lên 8 que các giá trị {y:128, 64, 32, 16, 8, 4, 2, 1}.'],
    [6.8, 12.6, `Mỗi số là tổng của vài giá trị đó theo đúng một cách (hệ nhị phân). ${nb('Lọ 13 = 8 + 4 + 1')} → nhỏ lên que 8, 4, 1.`],
    [12.8, 19.6, `${nb('Lọ 200 = 128 + 64 + 8')} → nhỏ lên 3 que đó. Còn lọ 0 thì không nhỏ lên que nào.`],
    [19.8, 25.4, 'Làm như vậy cho cả 256 lọ. Que 128 nhận giọt từ nửa dưới của lưới: các lọ từ 128 trở lên.'],
    [25.6, 31.8, 'Mỗi que nhận giọt từ đúng 128 lọ, tạo thành các sọc. Que 1 nhận từ mọi lọ số lẻ.']
  ],
  sfx: () => [[0.2, 'whoosh'], ...[...Array(12)].map((_, i) => [0.7 + i * 0.17, 'pop', 0.8 + i * 0.05]),
    ...EX.map(e => [e.t0 + 0.4, 'pop', 1.1]), ...EX.flatMap(e => e.drops.map(d => [d.t0 + d.d, 'drip', 0.9 + d.k * 0.05])),
    ...[...Array(8)].flatMap((_, k) => [0, 1, 2, 3, 4].map(m => [WIN(k) + 0.65 + m * 0.13, 'drip', 0.8 + k * 0.06 + m * 0.03]))]
});

// ================= 6. Thử và đọc kết quả =================
const EL = k => 12.2 + k * 0.85;
SC.push({
  id: 'doc-ket-qua', name: 'Thử một lượt và đọc kết quả', dur: 30,
  draw(ctx, t, P) {
    const rv = E.out(seg(t, 24.6, 25.6));
    V.grid(ctx, n => {
      if (n === P && rv > 0) return null;
      let a = 1;
      for (let k = 0; k < 8; k++) if (bit(n, k) !== bit(P, k)) a = Math.min(a, 1 - 0.9 * E.io(seg(t, EL(k), EL(k) + 0.45)));
      return { label: String(n), a };
    });
    for (let k = 0; k < 8; k++) {
      const res = E.out(seg(t, 3.2 + k * 0.12, 3.7 + k * 0.12));
      const glow = seg(t, EL(k), EL(k) + 0.15) * (1 - seg(t, EL(k) + 0.7, EL(k) + 0.85));
      txt(ctx, String(VAL[k]), sx(k), 196, 40, { w: 800, a: 'center', c: C.yellow });
      strip(ctx, sx(k), S.top, S.w, S.h, { wet: 1, res, color: bit(P, k) ? 'r' : 'g', dev: t > 0.6 && t < 3.9 + k * 0.12 ? t * 1.3 + k * 0.1 : null, glow });
      txt(ctx, '128 giọt', sx(k), S.top + S.h + 34, 21, { a: 'center', c: C.mute, alpha: 1 - seg(t, 0, 0.5) });
      const u = seg(t, 6 + k * 0.15, 6.3 + k * 0.15), on = bit(P, k);
      chip(ctx, sx(k), 700, 58, 64, String(on), on ? C.red : C.green, on ? '#fff' : C.labelInk, clamp(u * 2), E.back(u));
    }
    const wa = seg(t, 0.6, 0.9) * (1 - seg(t, 3.8, 4.1));
    spinner(ctx, V.PX - 150, 690, 18, t, wa);
    txt(ctx, 'Đang chờ kết quả…', V.PX - 118, 700, 32, { c: C.mute, alpha: wa });
    // còn lại bao nhiêu lọ
    const ca = seg(t, 12, 12.3);
    if (ca > 0) {
      let done = 0; for (let k = 0; k < 8; k++) if (t >= EL(k) + 0.45) done++;
      const N = 256 >> done;
      rich(ctx, `Còn lại: {y:${N}} ${N > 1 ? 'lọ' : 'lọ duy nhất'}`, V.PX, 790, 42, { w: 600, alpha: ca });
    }
    // công thức tổng
    const tr = terms(P);
    const parts = tr.length ? [...tr.flatMap((v, i) => (i ? [{ s: ' + ' }, { s: String(v), c: C.red }] : [{ s: String(v), c: C.red }])), { s: ' = ' }, { s: String(P), c: C.yellow }] : [{ s: 'Tổng = ' }, { s: '0', c: C.yellow }];
    const fs = fitSize(ctx, parts.map(p => p.s).join(''), 54, 760);
    V.formula(ctx, parts, V.PX, 862, fs, t, 19.8, Math.min(0.3, 2.6 / parts.length));
    // lọ độc phóng to
    if (rv > 0) {
      const c = cellC(P), x = lerp(c.x, lerp(c.x, 480, 0.35), rv), y = lerp(c.y + G.bh / 2, lerp(c.y, 520, 0.35) + 60, rv);
      const h = lerp(G.bh, 150, rv);
      ctx.save(); ctx.shadowColor = C.yellow; ctx.shadowBlur = 50 * rv;
      ring(ctx, x, y - h * 0.48, h * 0.62, C.yellow, 5, rv); ctx.restore();
      ctx.beginPath(); ctx.arc(x, y - h * 0.48, h * 0.6, 0, Math.PI * 2); ctx.fillStyle = `rgba(10,24,32,${0.75 * rv})`; ctx.fill();
      bottle(ctx, x, y, h, { label: String(P) });
      const sa = seg(t, 25.4, 25.8);
      skull(ctx, x + h * 0.36, y - h * 0.98, 60 * E.back(sa), sa);
    }
  },
  caps: [
    [0.2, 5.6, 'Thử cả 8 que cùng một lúc rồi chờ. Que nào từng nhận giọt từ lọ độc sẽ chuyển {r:ĐỎ}.'],
    [5.8, 11.6, P => `Đọc từ trái sang phải: {r:ĐỎ} là 1, {g:XANH} là 0. Ta được mã {y:${code(P)}}.`,
      P => vk('doc-ket-qua/1', P, () => ['doc-ket-qua/1', 0.15, 'q/' + code(P).slice(0, 4), 0.25, 'q/' + code(P).slice(4)])],
    [11.8, 19.4, 'Mỗi que cho biết lọ độc ở nửa nào, nên loại được một nửa số lọ: 256 → 128 → 64 → … → 1.'],
    [19.6, 24.8, P => (P ? `Hoặc cộng nhanh giá trị các que {r:ĐỎ}: ${nb(terms(P).join(' + ') + ' =')}\u00a0{y:${P}}.` : 'Không que nào {r:ĐỎ}: tổng bằng 0, tức là {y:lọ số 0}.'),
      P => vk('doc-ket-qua/3', P, () => {
        // ghép: "Hoặc cộng nhanh…: 128" "cộng 32" "cộng 16" "cộng 2 bằng" "178" (số nhỏ đọc kèm chữ bên cạnh)
        const tr = terms(P), k = tr.length - 1, small = P <= 10;
        const out = tr[0] >= 16 ? ['doc-ket-qua/3', 0.12, (k ? 'n/' : 'nb/') + tr[0]] : ['doc-ket-qua/3+' + tr[0]];
        tr.slice(1).forEach((v, i) => out.push(0.04, (i === k - 1 && !small ? 'cb/' : 'c/') + v));
        return small ? out.concat(0.06, 'b/' + P) : out.concat(0.1, 'n/' + P);
      })],
    [25, 29.4, P => `Lọ có độc chính là {y:lọ số ${P}}!`, P => vk('doc-ket-qua/4', P, () => (P > 10 ? ['doc-ket-qua/4', 0.05, 'n/' + P] : ['doc-ket-qua/4s', 0.05, 'so/' + P]))]
  ],
  sfx: P => [[0.6, 'whoosh'], ...[...Array(8)].map((_, k) => [3.35 + k * 0.12, bit(P, k) ? 'rblip' : 'gblip']),
    ...[...Array(8)].map((_, k) => [6 + k * 0.15, 'tick', 1 + k * 0.03]), ...[...Array(8)].map((_, k) => [EL(k), 'swish']),
    [19.8, 'tick'], [21.4, 'tick'], [24.8, 'tada']]
});

// ================= 7. Vì sao luôn đúng =================
const pads = (ctx, x, y, w, h, gap, n, a = 1, digits = true, colorFor = null) => {
  for (let k = 0; k < 8; k++) {
    const on = colorFor ? colorFor(k) : bit(n, k);
    chip(ctx, x + k * (w + gap) + w / 2, y, w, h, digits ? String(on) : '', on ? C.red : C.green, on ? '#fff' : C.labelInk, a);
  }
};
SC.push({
  id: 'luon-dung', name: 'Vì sao luôn đúng?', dur: 16,
  draw(ctx, t, P) {
    panel(ctx, 110, 140, 800, 730);
    txt(ctx, 'Bảng mã: mỗi lọ một kiểu màu', 150, 200, 32, { w: 700 });
    const base = [0, 1, 2, 3, 254, 255]; if (!base.includes(P)) base.push(P);
    base.sort((a, b) => a - b);
    const rows = []; base.forEach((n, i) => { if (i && n - base[i - 1] > 1) rows.push('…'); rows.push(n); });
    rows.forEach((n, r) => {
      const y = 262 + r * (rows.length > 9 ? 56 : 64), a = seg(t, 0.4 + r * 0.22, 0.7 + r * 0.22);
      if (n === '…') { txt(ctx, '⋮', 520, y + 12, 34, { a: 'center', c: C.mute, alpha: a }); return; }
      txt(ctx, 'Lọ ' + n, 290, y + 12, 30, { a: 'right', w: 700, alpha: a, c: n === P ? C.yellow : C.ink });
      pads(ctx, 320, y, 50, 40, 10, n, a);
      if (n === P && a > 0) { V.rr(ctx, 310, y - 28, 490, 56, 12); ctx.lineWidth = 4; ctx.strokeStyle = C.yellow; ctx.globalAlpha = a; ctx.stroke(); ctx.globalAlpha = 1; skull(ctx, 852, y, 46, a); }
    });
    const f1 = seg(t, 5.8, 6.2), f2 = seg(t, 6.6, 7);
    rich(ctx, 'Cả 8 que {g:XANH}', 1010, 214, 34, { a: 'left', w: 600, alpha: f1 });
    pads(ctx, 1010, 268, 56, 46, 10, 0, f1, false);
    txt(ctx, '→ lọ số 0', 1560, 282, 40, { w: 800, c: C.yellow, alpha: f1 });
    rich(ctx, 'Cả 8 que {r:ĐỎ}', 1010, 384, 34, { a: 'left', w: 600, alpha: f2 });
    pads(ctx, 1010, 438, 56, 46, 10, 255, f2, false);
    txt(ctx, '→ lọ số 255', 1560, 452, 40, { w: 800, c: C.yellow, alpha: f2 });
    const g = seg(t, 10.9, 11.3);
    if (g > 0) {
      ctx.save(); ctx.globalAlpha = g;
      panel(ctx, 1010, 540, 800, 330);
      txt(ctx, 'n que phân biệt được 2ⁿ lọ', 1050, 600, 34, { w: 700 });
      [[8, '256'], [10, '1 024'], [20, '1 048 576']].forEach(([n, v], i) => {
        const a = seg(t, 11.2 + i * 0.4, 11.5 + i * 0.4);
        rich(ctx, `${n} que → {y:${v}} lọ`, 1050, 680 + i * 70, 40, { a: 'left', w: 600, alpha: a });
      });
      ctx.restore();
    }
  },
  caps: [
    [0.3, 5.4, 'Que chỉ {r:ĐỎ} khi nhận giọt từ lọ độc, nên kiểu màu của 8 que chính là mã của lọ độc.'],
    [5.6, 10.6, 'Không có hai lọ nào trùng mã, nên kết quả luôn chỉ ra đúng một lọ, kể cả khi cả 8 que đều {g:XANH}.'],
    [10.8, 15.6, `Tổng quát: n que phân biệt được 2ⁿ lọ. 10 que → ${nb('1 024')} lọ, 20 que → hơn 1 triệu lọ!`]
  ],
  sfx: () => [...[...Array(9)].map((_, r) => [0.4 + r * 0.22, 'tick', 1 + r * 0.03]), [5.8, 'pop', 1], [6.6, 'pop', 1.1],
    [10.9, 'whoosh'], [11.2, 'pop', 1], [11.6, 'pop', 1.1], [12, 'pop', 1.25]]
});

// ================= 8. Tóm tắt =================
const STEPS = [
  'Đánh số các lọ từ 0 đến 255.',
  'Viết số của lọ thành tổng các giá trị 128, 64, 32, 16, 8, 4, 2, 1.',
  'Nhỏ giọt từ mỗi lọ lên các que có trong tổng, rồi thử cả 8 que cùng lúc.',
  'Cộng giá trị các que {r:ĐỎ} là ra số của lọ độc.'
];
SC.push({
  id: 'tom-tat', name: 'Tóm tắt', dur: 12,
  draw(ctx, t, P) {
    STEPS.forEach((s, i) => {
      const u = E.out(seg(t, 0.3 + i * 0.6, 0.9 + i * 0.6)); if (u <= 0) return;
      const x = 100 + i * 440, cx = x + 200, y = 140 + (1 - u) * 40;
      ctx.save(); ctx.globalAlpha = u;
      panel(ctx, x, y, 400, 720);
      txt(ctx, 'Bước ' + (i + 1), x + 32, y + 56, 24, { c: C.mute, w: 600 });
      if (i === 0) {
        bottle(ctx, cx - 112, y + 420, 110, { label: '0' });
        bottle(ctx, cx, y + 430, 190, { label: String(P) });
        bottle(ctx, cx + 112, y + 420, 110, { label: '255' });
      } else if (i === 1) {
        txt(ctx, P + ' =', cx, y + 190, 50, { w: 800, a: 'center' });
        const tr = terms(P), s2 = tr.length ? tr.join(' + ') : '(không có)';
        txt(ctx, s2, cx, y + 260, fitSize(ctx, s2, 34, 340), { w: 800, a: 'center', c: C.yellow });
        for (let k = 0; k < 8; k++) { const on = bit(P, k); chip(ctx, x + 38 + k * 42 + 18, y + 360, 36, 46, String(on), on ? C.yellow : '#20323b', on ? C.labelInk : C.mute); }
      } else if (i === 2) {
        bottle(ctx, x + 70, y + 250, 120, { label: String(P) });
        for (let k = 0; k < 8; k++) {
          strip(ctx, x + 150 + k * 31, y + 250, 24, 150, { wet: 0.5 });
          if (bit(P, k)) { const lt = (t * 0.8 + k * 0.13) % 1.4; if (lt < 0.8) { const p = V.arcPos(x + 70, y + 160, x + 150 + k * 31, y + 262, E.io(lt / 0.8), 70); V.drop(ctx, p.x, p.y, 6); } }
        }
      } else {
        for (let k = 0; k < 8; k++) strip(ctx, x + 60 + k * 40, y + 170, 30, 160, { res: 1, color: bit(P, k) ? 'r' : 'g' });
        txt(ctx, '= ' + P, cx, y + 420, 60, { w: 800, a: 'center', c: C.yellow });
      }
      rich(ctx, s, x + 32, y + 540, 30, { a: 'left', maxW: 340, lh: 42, w: 600 });
      ctx.restore();
    });
  },
  caps: [[0.6, 11.4, 'Tóm lại, chỉ cần 8 que và 1 lượt thử là tìm ra lọ độc trong 256 lọ. Đó là sức mạnh của hệ nhị phân!']],
  sfx: () => [...[0, 1, 2, 3].map(i => [0.3 + i * 0.6, 'pop', 0.9 + i * 0.1]), [3, 'chime']]
});
})();
