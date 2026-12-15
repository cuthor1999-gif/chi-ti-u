// Các mốc thời gian (giây) cho hoạt ảnh VÀ hiệu ứng âm thanh — tính từ timeline lời đọc thật,
// nên nếu giọng đọc thay đổi, toàn bộ hình ảnh/âm thanh tự căn lại.
import { scene, chunkT } from "./timeline.js";

export const S = {
  hook: scene("hook"),
  gravity: scene("gravity"),
  stretch: scene("stretch"),
  horizon: scene("horizon"),
  ending: scene("ending"),
};

export const C = {
  // Cảnh 1 — câu hook
  zoomOutA: 0.3,
  zoomOutB: 2.2,
  reveal: 1.45, // khoảnh khắc hố đen hiện ra rõ nhất
  pull: 2.15, // bắt đầu bị hút
  // Cảnh 2 — lực hấp dẫn
  gravityIn: S.gravity.start,
  gridIn: chunkT("gravity", 2) - 0.1, // "khiến không gian…"
  raysIn: chunkT("gravity", 2) + 0.55, // "…và ánh sáng"
  warp: chunkT("gravity", 3), // "…bị biến dạng"
  // Chuyển cảnh 2 → 3 (quét sơ đồ)
  scanA: S.stretch.start - 0.2,
  scanB: S.stretch.start + 0.45,
  // Cảnh 3 — kéo giãn
  arrows: chunkT("stretch", 0) + 0.15,
  stretch1: chunkT("stretch", 1) + 0.1,
  squeeze: chunkT("stretch", 1) + 0.45,
  noodle: chunkT("stretch", 2) + 0.25,
  term: chunkT("stretch", 4) + 0.15,
  // Chuyển cảnh 3 → 4 (zoom xuyên)
  zoomA: S.horizon.start - 0.25,
  zoomB: S.horizon.start + 0.35,
  // Cảnh 4 — chân trời sự kiện
  horizonRing: chunkT("horizon", 0) + 0.1,
  boundary: chunkT("horizon", 1) + 0.2,
  cross: chunkT("horizon", 1) + 0.8,
  capture: chunkT("horizon", 2),
  darkA: S.ending.start - 1.0,
  // Cảnh 5 — kết thúc
  split: S.ending.start,
  fade: chunkT("ending", 1),
  cross2: chunkT("ending", 1) + 0.35,
  merge: chunkT("ending", 2),
  back: chunkT("ending", 3),
  endTitle: chunkT("ending", 3) + 0.25,
};
