// Cách đọc: phụ đề hiển thị chữ gốc ("neutron", "20 km"), còn giọng Adam nhận dạng chữ
// đọc tiếng Việt ("nơ-tron", "hai mươi ki-lô-mét") khai báo ở script.json → "pronounce".
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function makeSay(pronounce = {}) {
  const rules = Object.entries(pronounce)
    .filter(([k]) => !k.startsWith("_"))
    .sort((a, b) => b[0].length - a[0].length)
    .map(([k, v]) => [new RegExp(`(?<![\\p{L}\\p{N}])${esc(k)}(?![\\p{L}\\p{N}])`, "giu"), v]);
  return (text) => rules.reduce((s, [re, v]) => s.replace(re, v), text.normalize("NFC"));
}

/** Số âm tiết nói thật của một cụm (dùng để chia thời gian phụ đề). */
export const spokenSyllables = (say, text) =>
  say(text.replace(/\*/g, "")).trim().split(/[\s-]+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;
