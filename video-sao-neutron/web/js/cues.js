// Các mốc thời gian (giây) cho hoạt ảnh VÀ hiệu ứng âm thanh — tính từ timeline lời đọc thật
// của giọng Adam, nên nếu giọng đọc thay đổi, toàn bộ hình ảnh/âm thanh tự căn lại.
// Ở đây cũng có 2 "mô phỏng" dùng chung cho hình và tiếng:
//   • spinPhase(t): góc quay của sao xung → thời điểm chùm sóng quét qua người xem (PULSES)
//   • binary(t):    quỹ đạo xoắn ốc của hai sao neutron trước va chạm (tần số "chirp")
import { scene, chunksOf, chunkT } from "./timeline.js";

const smooth = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };

export const S = {
  hook: scene("hook"),
  size: scene("size"),
  density: scene("density"),
  pulsar: scene("pulsar"),
  gold: scene("gold"),
};

/** thời điểm ứng với tỉ lệ f (0–1) trong cụm phụ đề i của cảnh id (ước lượng vị trí một từ) */
const at = (id, i, f) => { const c = chunksOf(id)[i]; return c.start + (c.end - c.start) * f; };

export const C = {
  // Cảnh 1 — siêu tân tinh
  boom: at("hook", 0, 0.74), // "…phát nổ"
  collapseA: chunkT("hook", 1), // "lõi của nó sụp đổ"
  collapseB: at("hook", 1, 0.85),
  nsLabel: at("hook", 2, 0.55), // "…sao neutron"
  // Cảnh 2 — kích thước
  balanceIn: S.size.start - 0.25,
  tilt: at("size", 0, 0.2), // "nặng hơn Mặt Trời"
  cityIn: chunkT("size", 1) + 0.25, // "nhưng chỉ rộng khoảng…"
  ruler: at("size", 1, 0.5), // "…20 km"
  // Chuyển 2 → 3: vạch quét thành sơ đồ
  scanA: S.density.start - 0.2,
  scanB: S.density.start + 0.45,
  // Cảnh 3 — mật độ
  squeeze: at("density", 0, 0.35), // "ép nguyên tử"
  convert: chunkT("density", 1) + 0.15, // "chặt đến mức chúng biến thành neutron"
  neutronWord: at("density", 1, 0.78),
  cube: chunkT("density", 2) - 0.15, // "chỉ một khối bằng viên đường"
  cubeTag: at("density", 2, 0.6),
  drop: chunkT("density", 3), // "cũng nặng tới một tỷ tấn"
  mountain: at("density", 3, 0.42),
  // Chuyển 3 → 4: zoom xuyên vào khối vật chất
  zoomA: S.pulsar.start - 0.25,
  zoomB: S.pulsar.start + 0.35,
  // Cảnh 4 — sao xung
  spinUp: chunkT("pulsar", 1), // "hàng trăm vòng mỗi giây"
  beacon: chunkT("pulsar", 2), // "như một ngọn hải đăng"
  field: chunkT("pulsar", 3), // "từ trường…"
  earth: chunkT("pulsar", 4), // "…hàng nghìn tỷ lần Trái Đất"
  // Chuyển 4 → 5: chớp sáng của chùm tia
  flashT: S.gold.start,
  // Cảnh 5 — va chạm, vàng
  merge: at("gold", 0, 0.8), // "…va chạm"
  au: at("gold", 1, 0.4), // "vàng"
  pt: at("gold", 1, 0.72), // "bạch kim"
  ringA: chunkT("gold", 2), // "biết đâu, vàng trên tay bạn"
  ringB: at("gold", 2, 0.75),
  trail: chunkT("gold", 3) + 0.1, // "đến từ một vụ va chạm như thế"
  endTitle: chunkT("gold", 3) + 0.3,
};

// ---------------------------------------------------------------------------
// Sao xung: tốc độ quay tăng dần (minh hoạ chậm lại để mắt theo kịp)
// ---------------------------------------------------------------------------
export const SPIN0 = C.zoomA - 0.3;
export const spinRate = (t) => 0.55 + 1.85 * smooth((t - C.spinUp) / 1.1); // vòng/giây (minh hoạ)
const DT = 1 / 2000;
const spinTable = (() => {
  const n = Math.ceil((30 - SPIN0) / DT) + 2;
  const a = new Float64Array(n);
  for (let i = 1; i < n; i++) a[i] = a[i - 1] + 2 * Math.PI * spinRate(SPIN0 + (i - 0.5) * DT) * DT;
  return a;
})();
export function spinPhase(t) {
  const x = (t - SPIN0) / DT;
  if (x <= 0) return 2 * Math.PI * spinRate(SPIN0) * (t - SPIN0);
  const i = Math.min(spinTable.length - 2, Math.floor(x)), f = x - i;
  return spinTable[i] + (spinTable[i + 1] - spinTable[i]) * f;
}
/** Chùm tia hướng thẳng vào người xem khi góc quay ≡ π/2 (mod 2π) — mỗi lần là một "nhịp" */
export const PULSES = (() => {
  const out = [];
  const t0 = S.pulsar.start - 0.1, t1 = C.flashT;
  let prev = Math.floor((spinPhase(t0) - Math.PI / 2) / (2 * Math.PI));
  for (let t = t0; t < t1; t += 0.001) {
    const k = Math.floor((spinPhase(t) - Math.PI / 2) / (2 * Math.PI));
    if (k !== prev) { out.push(t); prev = k; }
  }
  return out;
})();

// ---------------------------------------------------------------------------
// Hai sao neutron xoắn ốc vào nhau: a = a0·(1−u)^¼ (mất năng lượng do sóng hấp dẫn),
// ω ∝ a^−3/2 (định luật Kepler) → tần số tăng vọt ngay trước va chạm ("chirp").
// ---------------------------------------------------------------------------
export const BIN = { t0: C.flashT - 0.35, a0: 440, f0: 0.5 };
const binTable = (() => {
  const n = Math.ceil((C.merge - BIN.t0) / DT) + 2;
  const phi = new Float64Array(n);
  for (let i = 1; i < n; i++) {
    const tt = BIN.t0 + (i - 0.5) * DT;
    const a = binSep(tt);
    phi[i] = phi[i - 1] + 2 * Math.PI * BIN.f0 * Math.pow(BIN.a0 / a, 1.5) * DT;
  }
  return phi;
})();
function binSep(t) {
  const u = Math.min(1, Math.max(0, (t - BIN.t0) / (C.merge - BIN.t0)));
  return Math.max(BIN.a0 * Math.pow(1 - u, 0.25), 60);
}
export function binary(t) {
  const a = binSep(t);
  const x = (Math.min(t, C.merge) - BIN.t0) / DT;
  let phi;
  if (x <= 0) phi = 2 * Math.PI * BIN.f0 * (t - BIN.t0);
  else { const i = Math.min(binTable.length - 2, Math.floor(x)); phi = binTable[i] + (binTable[i + 1] - binTable[i]) * (x - i); }
  const fOrb = BIN.f0 * Math.pow(BIN.a0 / a, 1.5);
  return { a, phi, fOrb };
}
