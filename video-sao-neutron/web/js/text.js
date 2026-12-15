// Chữ trên màn hình: tiêu đề động của từng cảnh + phụ đề đồng bộ giọng đọc.
// Font: Be Vietnam Pro (hỗ trợ đầy đủ dấu tiếng Việt). Mọi chuỗi được chuẩn hoá NFC
// để mỗi chữ có dấu là MỘT ký tự (vẽ từng chữ không bị tách dấu).
import { W, clamp, easeOutBack, easeOutCubic, smooth, TAU, lerp } from "./util.js";

export const FONT = "BVP";
const font = (weight, size) => `${weight} ${size}px ${FONT}`;

function splitLines(ctx, words, maxW, maxLines) {
  // chia dòng cân đối: thử mọi điểm cắt, chọn cách có dòng dài nhất ngắn nhất
  const width = (ws) => ctx.measureText(ws.join(" ")).width;
  if (maxLines === 1 || width(words) <= maxW) return [words];
  let best = null;
  for (let i = 1; i < words.length; i++) {
    const a = words.slice(0, i), b = words.slice(i);
    const m = Math.max(width(a), width(b));
    if (!best || m < best.m) best = { m, lines: [a, b] };
  }
  return best.lines;
}

/** Tách "*từ khoá*" thành token {w, key} */
function tokens(text) {
  const out = [];
  let key = false;
  for (const part of text.normalize("NFC").split(/(\*)/)) {
    if (part === "*") { key = !key; continue; }
    // dấu câu đứng ngay sau từ khoá ("*hố đen*?") phải dính vào từ trước, không thành từ riêng
    const lead = part.match(/^[^\s\p{L}\p{N}]+/u);
    let rest = part;
    if (lead && out.length) { out[out.length - 1].w += lead[0]; rest = part.slice(lead[0].length); }
    for (const w of rest.split(/\s+/).filter(Boolean)) out.push({ w, key });
  }
  return out;
}

// ---------------- Tiêu đề ----------------
/**
 * style: pop | warp | stretch | glow | shimmer
 * tIn / tOut: thời điểm xuất hiện / biến mất. y: tâm khối chữ.
 */
export function drawHeadline(ctx, text, t, tIn, tOut, style = "pop", opts = {}) {
  if (t < tIn || t > tOut + 0.01) return;
  const { y = 300, size0 = 96, maxW = 940, pulseAt = null, color = null } = opts;
  text = text.normalize("NFC");
  const words = text.split(" ");
  let size = size0, lines;
  for (;;) {
    ctx.font = font(900, size);
    lines = splitLines(ctx, words, maxW, 2);
    if (Math.max(...lines.map((l) => ctx.measureText(l.join(" ")).width)) <= maxW || size < 40) break;
    size -= 4;
  }
  const lh = size * 1.28;
  const local = t - tIn;
  const exitK = smooth((tOut - t) / 0.28); // 1 → 0 khi biến mất
  const pulse = pulseAt != null ? Math.exp(-Math.pow((t - pulseAt) / 0.22, 2)) : 0;
  let idx = 0;
  ctx.save();
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  lines.forEach((ws, li) => {
    const line = ws.join(" ");
    ctx.font = font(900, size);
    const lw = ctx.measureText(line).width;
    const by = y + (li - (lines.length - 1) / 2) * lh;
    let x0 = W / 2 - lw / 2;
    if (style === "stretch") {
      const s = 1 + 0.06 * Math.sin(local * 2.4) + 0.18 * pulse;
      x0 = W / 2 - (lw * s) / 2;
      ctx.save();
      ctx.translate(W / 2, by);
      ctx.scale(s, 1 - 0.05 * pulse);
      ctx.translate(-W / 2, -by);
      x0 = W / 2 - lw / 2;
    }
    const chars = [...line];
    let prefix = "";
    for (const ch of chars) {
      const cx = x0 + ctx.measureText(prefix).width;
      const cw = ctx.measureText(ch).width;
      prefix += ch;
      const i = idx++;
      if (ch === " ") continue;
      const d = local - i * 0.028;
      let k = clamp(d / 0.42);
      if (k <= 0) continue;
      let sc = easeOutBack(k, 2.2);
      let dy = (1 - easeOutCubic(k)) * 40 - (1 - exitK) * 30;
      let rot = 0;
      if (style === "warp") {
        dy += Math.sin(i * 0.55 - local * 4.2) * 14;
        rot = Math.cos(i * 0.55 - local * 4.2) * 0.12;
      } else if (style === "pop") {
        const sh = Math.exp(-Math.max(0, local - 0.35) * 4) * 4;
        dy += Math.sin(local * 60 + i) * sh;
      } else if (style === "glow") {
        sc *= 1 + 0.03 * Math.sin(local * 3 + i * 0.3);
      }
      sc *= 1 + 0.12 * pulse;
      const alpha = Math.min(1, k * 2) * exitK;
      ctx.save();
      ctx.translate(cx + cw / 2, by + dy);
      ctx.rotate(rot);
      ctx.scale(sc, sc);
      ctx.globalAlpha = alpha;
      // bóng + viền
      ctx.fillStyle = "rgba(0,0,0,0.55)";
      ctx.fillText(ch, -cw / 2 + 3, 7);
      ctx.strokeStyle = "#0b0f24";
      ctx.lineWidth = size * 0.16;
      ctx.strokeText(ch, -cw / 2, 0);
      let fill;
      if (style === "shimmer") {
        const g = ctx.createLinearGradient(-cw / 2 - 200 + ((local * 500 + i * 20) % 900), -size / 2, -cw / 2 + ((local * 500 + i * 20) % 900), size / 2);
        g.addColorStop(0, "#ffd27a"); g.addColorStop(0.5, "#ffffff"); g.addColorStop(1, "#ffb15a");
        fill = g;
      } else {
        const g = ctx.createLinearGradient(0, -size / 2, 0, size / 2);
        const top = color ? color[0] : "#ffffff", bot = color ? color[1] : "#ffe3a3";
        g.addColorStop(0, top); g.addColorStop(1, bot);
        fill = g;
      }
      if (style === "glow" || style === "shimmer" || pulse > 0.05) {
        ctx.shadowColor = style === "glow" ? "rgba(90,220,255,0.95)" : "rgba(255,170,60,0.9)";
        ctx.shadowBlur = size * (0.35 + 0.25 * Math.sin(local * 4) + pulse * 0.6);
      }
      ctx.fillStyle = fill;
      ctx.fillText(ch, -cw / 2, 0);
      ctx.restore();
    }
    if (style === "stretch") ctx.restore();
  });
  ctx.restore();
}

// ---------------- Phụ đề ----------------
const KEY = "#ffd84a";
export function drawSubtitle(ctx, chunk, t, opts = {}) {
  if (!chunk) return;
  const { y = 1435, maxW = 860 } = opts;
  const toks = tokens(chunk.text);
  let size = 72, lines;
  const words = toks.map((x) => x.w);
  for (;;) {
    ctx.font = font(800, size);
    lines = splitLines(ctx, words, maxW, 2);
    if (Math.max(...lines.map((l) => ctx.measureText(l.join(" ")).width)) <= maxW || size < 36) break;
    size -= 3;
  }
  const lh = size * 1.3;
  const k = clamp((t - chunk.start) / 0.16);
  const out = clamp((chunk.hold - t) / 0.12);
  const sc = lerp(0.82, 1, easeOutBack(k, 2.4));
  const dur = Math.max(0.3, chunk.end - chunk.start);
  // từ đang được đọc (ước lượng theo âm tiết — tiếng Việt mỗi từ ≈ một âm tiết)
  const cur = Math.floor(clamp((t - chunk.start) / dur, 0, 0.999) * toks.length);
  ctx.save();
  ctx.globalAlpha = Math.min(1, k * 1.5) * out;
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  ctx.translate(W / 2, y);
  ctx.scale(sc, sc);
  // nền mờ phía sau giúp dễ đọc trên mọi khung hình
  const blockH = lines.length * lh + 34;
  const blockW = Math.max(...lines.map((l) => { ctx.font = font(800, size); return ctx.measureText(l.join(" ")).width; })) + 70;
  const bg = ctx.createRadialGradient(0, 0, 10, 0, 0, blockW * 0.62);
  bg.addColorStop(0, "rgba(3,5,18,0.55)");
  bg.addColorStop(1, "rgba(3,5,18,0)");
  ctx.fillStyle = bg;
  ctx.fillRect(-blockW, -blockH, blockW * 2, blockH * 2);

  let ti = 0;
  lines.forEach((ws, li) => {
    ctx.font = font(800, size);
    const line = ws.join(" ");
    const lw = ctx.measureText(line).width;
    const by = (li - (lines.length - 1) / 2) * lh;
    let x = -lw / 2;
    const space = ctx.measureText(" ").width;
    for (const w of ws) {
      const tok = toks[ti];
      const ww = ctx.measureText(w).width;
      const spoken = ti <= cur;
      const isCur = ti === cur;
      ctx.save();
      ctx.translate(x + ww / 2, by);
      let s = 1;
      if (isCur) s = 1.07;
      if (tok.key && spoken) s *= 1 + 0.06 * Math.sin(t * 9);
      ctx.scale(s, s);
      ctx.fillStyle = "rgba(0,0,0,0.6)";
      ctx.fillText(w, -ww / 2 + 2, 6);
      ctx.strokeStyle = "#05060f";
      ctx.lineWidth = size * 0.2;
      ctx.strokeText(w, -ww / 2, 0);
      if (tok.key) {
        ctx.shadowColor = "rgba(255,140,30,0.95)";
        ctx.shadowBlur = spoken ? 22 + 10 * Math.sin(t * 7) : 0;
        ctx.fillStyle = KEY;
      } else {
        ctx.fillStyle = spoken ? "#ffffff" : "rgba(235,238,255,0.92)";
      }
      ctx.fillText(w, -ww / 2, 0);
      ctx.shadowBlur = 0;
      if (tok.key && spoken) {
        // gạch chân chạy
        const p = easeOutCubic(clamp((t - chunk.start - (ti / toks.length) * dur) / 0.3));
        ctx.fillStyle = "rgba(255,150,40,0.95)";
        ctx.fillRect(-ww / 2, size * 0.52, ww * p, size * 0.08);
      }
      ctx.restore();
      x += ww + space;
      ti++;
    }
  });
  ctx.restore();
}

/** Nhãn nhỏ (dùng trong sơ đồ khoa học) */
export function drawLabel(ctx, text, x, y, opts = {}) {
  const { size = 40, color = "#ffffff", alpha = 1, align = "center", weight = 700, stroke = true, glow = null } = opts;
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.font = font(weight, size);
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  text = text.normalize("NFC");
  if (stroke) {
    ctx.strokeStyle = "rgba(4,6,20,0.92)";
    ctx.lineWidth = size * 0.22;
    ctx.strokeText(text, x, y);
  }
  if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = size * 0.5; }
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
  ctx.restore();
}

export { TAU };
