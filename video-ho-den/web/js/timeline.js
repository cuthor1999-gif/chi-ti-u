// Truy vấn timeline (sinh từ âm thanh thật của giọng Adam — xem scripts/timeline.mjs).
export const TL = window.TIMELINE;

export const scene = (id) => TL.scenes.find((s) => s.id === id);
export const chunksOf = (id) => TL.chunks.filter((c) => c.scene === id);
export const sentencesOf = (id) => TL.sentences.filter((s) => s.scene === id);

/** Thời điểm bắt đầu cụm phụ đề thứ i trong cảnh (đếm từ 0). */
export const chunkT = (id, i) => chunksOf(id)[i].start;

export function activeChunk(t) {
  for (let i = TL.chunks.length - 1; i >= 0; i--) {
    const c = TL.chunks[i];
    if (t >= c.start && t < c.hold) return { ...c, i };
  }
  return null;
}

export function sceneAt(t) {
  for (const s of TL.scenes) if (t >= s.start && t < s.end) return s;
  return TL.scenes[TL.scenes.length - 1];
}
