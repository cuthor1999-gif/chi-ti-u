// Tiện ích chung: easing, nội suy, số ngẫu nhiên có hạt giống (để mỗi lần render đều giống hệt nhau).

export const W = 1080;
export const H = 1920;
export const TAU = Math.PI * 2;

export const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
export const lerp = (a, b, t) => a + (b - a) * t;
export const invLerp = (a, b, x) => clamp((x - a) / (b - a));
export const remap = (x, a, b, c, d) => lerp(c, d, invLerp(a, b, x));
export const smooth = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
export const smoother = (t) => { t = clamp(t); return t * t * t * (t * (t * 6 - 15) + 10); };
export const easeInOutCubic = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
export const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t), 3);
export const easeInCubic = (t) => Math.pow(clamp(t), 3);
export const easeInQuad = (t) => clamp(t) * clamp(t);
export const easeOutQuad = (t) => { t = clamp(t); return 1 - (1 - t) * (1 - t); };
export const easeOutExpo = (t) => { t = clamp(t); return t === 1 ? 1 : 1 - Math.pow(2, -10 * t); };
export const easeInExpo = (t) => { t = clamp(t); return t === 0 ? 0 : Math.pow(2, 10 * t - 10); };
export const easeInOutSine = (t) => -(Math.cos(Math.PI * clamp(t)) - 1) / 2;
export const easeOutBack = (t, s = 1.70158) => { t = clamp(t) - 1; return t * t * ((s + 1) * t + s) + 1; };
export const easeOutElastic = (t) => {
  t = clamp(t);
  if (t === 0 || t === 1) return t;
  return Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * (TAU / 3)) + 1;
};
/** 0→1→0 : bật trong [a, a+fin], giữ, tắt trong [b-fout, b] */
export const window01 = (t, a, b, fin = 0.3, fout = 0.3) =>
  Math.min(smooth((t - a) / fin), smooth((b - t) / fout));

export function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Nhiễu giá trị 1D mượt (cho chuyển động trôi nổi tự nhiên)
const PERM = (() => {
  const r = mulberry32(1337);
  const p = Array.from({ length: 256 }, () => r() * 2 - 1);
  return p.concat(p);
})();
export function noise1(x) {
  const i = Math.floor(x), f = x - i;
  const a = PERM[i & 255], b = PERM[(i + 1) & 255];
  return lerp(a, b, f * f * (3 - 2 * f));
}

export function makeCanvas(w, h) {
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  return c;
}

/** Sprite đốm sáng mềm (dùng cho sao, bụi, quầng sáng) */
export function glowSprite(size, color, inner = 0.0) {
  const c = makeCanvas(size, size);
  const g = c.getContext("2d");
  const r = size / 2;
  const grd = g.createRadialGradient(r, r, 0, r, r, r);
  grd.addColorStop(0, color);
  grd.addColorStop(Math.max(inner, 0.001), color);
  grd.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, size, size);
  return c;
}

export function rgba(r, g, b, a = 1) {
  return `rgba(${r | 0},${g | 0},${b | 0},${a})`;
}

/** Nhiệt độ màu của sao / đĩa bồi tụ: 0 = đỏ cam, 1 = trắng xanh */
export function tempColor(k) {
  k = clamp(k);
  const stops = [
    [0.0, [180, 40, 10]],
    [0.25, [255, 90, 20]],
    [0.5, [255, 160, 60]],
    [0.75, [255, 225, 160]],
    [1.0, [235, 245, 255]],
  ];
  for (let i = 1; i < stops.length; i++) {
    if (k <= stops[i][0]) {
      const [k0, c0] = stops[i - 1], [k1, c1] = stops[i];
      const f = (k - k0) / (k1 - k0);
      return [lerp(c0[0], c1[0], f), lerp(c0[1], c1[1], f), lerp(c0[2], c1[2], f)];
    }
  }
  return stops[stops.length - 1][1];
}

export function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
