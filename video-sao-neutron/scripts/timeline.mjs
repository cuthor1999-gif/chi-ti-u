#!/usr/bin/env node
// Dựng timeline từ âm thanh thực tế của giọng Adam.
//
// 1. Đọc từng clip assets/audio/adam/sNN.wav, đo chính xác điểm bắt đầu / kết thúc lời nói
//    và các khoảng ngắt bên trong câu (dấu phẩy…).
// 2. Xếp các câu nối tiếp nhau với khoảng nghỉ tự nhiên, co giãn đều để lời đọc kết thúc
//    trước mốc 30 giây (KHÔNG thay đổi tốc độ đọc).
// 3. Ghép thành một file thuyết minh hoàn chỉnh: assets/audio/narration.wav
// 4. Tính thời điểm từng cảnh + từng cụm phụ đề, xuất:
//      output/timeline.json, web/js/timeline-data.js, output/phu-de.srt, output/phu-de-theo-cau.srt

import { readFile, writeFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { makeSay, spokenSyllables } from "./pron.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const script = JSON.parse(await readFile(path.join(ROOT, "script.json"), "utf8"));
const { duration: DURATION, fps: FPS } = script.video;
const T = script.timing;
const say = makeSay(script.pronounce);

// ---------- WAV ----------
function parseWav(buf) {
  if (buf.toString("ascii", 0, 4) !== "RIFF" || buf.toString("ascii", 8, 12) !== "WAVE")
    throw new Error("Không phải file WAV");
  let off = 12, fmt = null, data = null;
  while (off + 8 <= buf.length) {
    const id = buf.toString("ascii", off, off + 4);
    let size = buf.readUInt32LE(off + 4);
    const body = off + 8;
    if (id === "data" && (size === 0xffffffff || body + size > buf.length)) size = buf.length - body;
    if (id === "fmt ") {
      fmt = {
        format: buf.readUInt16LE(body),
        channels: buf.readUInt16LE(body + 2),
        sampleRate: buf.readUInt32LE(body + 4),
        bits: buf.readUInt16LE(body + 14),
      };
    } else if (id === "data") data = buf.subarray(body, body + size);
    off = body + size + (size & 1);
  }
  if (!fmt || !data) throw new Error("WAV thiếu fmt/data");
  if (fmt.bits !== 16 || fmt.format !== 1) throw new Error(`Chỉ hỗ trợ PCM 16-bit (gặp ${fmt.bits}-bit)`);
  const frames = data.length / 2 / fmt.channels;
  const samples = new Float32Array(frames);
  for (let i = 0; i < frames; i++) {
    let s = 0;
    for (let c = 0; c < fmt.channels; c++) s += data.readInt16LE((i * fmt.channels + c) * 2);
    samples[i] = s / fmt.channels / 32768;
  }
  return { sampleRate: fmt.sampleRate, samples };
}

function writeWav(samples, sampleRate) {
  const buf = Buffer.alloc(44 + samples.length * 2);
  buf.write("RIFF", 0); buf.writeUInt32LE(36 + samples.length * 2, 4); buf.write("WAVE", 8);
  buf.write("fmt ", 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(sampleRate, 24); buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32); buf.writeUInt16LE(16, 34);
  buf.write("data", 36); buf.writeUInt32LE(samples.length * 2, 40);
  for (let i = 0; i < samples.length; i++) {
    const v = Math.max(-1, Math.min(1, samples[i]));
    buf.writeInt16LE(Math.round(v * 32767), 44 + i * 2);
  }
  return buf;
}

// ---------- Phân tích năng lượng: tìm lời nói & khoảng ngắt ----------
function analyse({ samples, sampleRate }) {
  const win = Math.round(sampleRate * 0.01); // cửa sổ 10 ms
  const db = [];
  for (let i = 0; i + win <= samples.length; i += win) {
    let e = 0;
    for (let j = i; j < i + win; j++) e += samples[j] * samples[j];
    db.push(10 * Math.log10(e / win + 1e-12));
  }
  const TH = -40;
  const first = db.findIndex((d) => d > TH);
  let last = db.length - 1;
  while (last > 0 && db[last] <= TH) last--;
  const speechStart = Math.max(0, first * 0.01 - 0.02);
  const speechEnd = Math.min(samples.length / sampleRate, (last + 1) * 0.01 + 0.04);
  // khoảng ngắt bên trong ≥ 120 ms
  const pauses = [];
  let run = -1;
  for (let k = first; k <= last; k++) {
    if (db[k] <= TH) { if (run < 0) run = k; }
    else if (run >= 0) {
      if (k - run >= 12) pauses.push({ start: run * 0.01 - speechStart, end: k * 0.01 - speechStart });
      run = -1;
    }
  }
  return { speechStart, speechEnd, speech: speechEnd - speechStart, pauses };
}

const syllables = (c) => spokenSyllables(say, c);

// ---------- Đọc các clip ----------
const sentences = [];
let n = 0;
for (const [si, scene] of script.scenes.entries()) {
  for (const s of scene.sentences) {
    n++;
    const file = path.join(ROOT, "assets/audio/adam", `s${String(n).padStart(2, "0")}.wav`);
    const meta = JSON.parse(await readFile(file.replace(/\.wav$/, ".json"), "utf8"));
    if (meta.voice !== script.voice.voiceId) throw new Error(`s${n}: giọng ${meta.voice} ≠ ${script.voice.voiceId}`);
    if (meta.text !== s.text) throw new Error(`s${n}: clip không khớp lời trong script.json — chạy lại npm run tts`);
    const wav = parseWav(await readFile(file));
    sentences.push({ index: n, sceneIndex: si, scene: scene.id, ...s, wav, ...analyse(wav) });
  }
}

// ---------- Xếp lịch ----------
const speechTotal = sentences.reduce((a, s) => a + s.speech, 0);
const gapsAt = sentences.map((s, i) =>
  i === 0 ? T.leadIn : s.sceneIndex !== sentences[i - 1].sceneIndex ? T.gapBetweenScenes : T.gapInScene,
);
const gapTotal = gapsAt.reduce((a, b) => a + b, 0);
let g = (DURATION - T.tailTarget - speechTotal) / gapTotal;
g = Math.max(0.6, Math.min(1.4, g));
let t = 0;
for (const [i, s] of sentences.entries()) {
  t += gapsAt[i] * g;
  s.start = t;
  s.end = t + s.speech;
  t = s.end;
}
const tail = DURATION - t;
console.log(`Tổng lời nói: ${speechTotal.toFixed(2)} s · hệ số khoảng nghỉ: ${g.toFixed(3)} · kết thúc lời: ${t.toFixed(2)} s · còn lại: ${tail.toFixed(2)} s`);
if (tail < T.tailMin) {
  const need = speechTotal / (DURATION - T.tailMin - gapTotal * 0.6);
  console.error(
    `✗ Lời đọc quá dài cho ${DURATION} giây. Hãy tạo lại giọng với tốc độ ≈ ${need.toFixed(2)}:\n` +
      `   npm run tts -- --speed=${need.toFixed(2)}`,
  );
  process.exit(1);
}

// ---------- Ghép file thuyết minh hoàn chỉnh ----------
const SR = sentences[0].wav.sampleRate;
const out = new Float32Array(Math.round(DURATION * SR));
for (const s of sentences) {
  if (s.wav.sampleRate !== SR) throw new Error("Các clip khác tần số lấy mẫu");
  const a = Math.round(s.speechStart * SR), b = Math.round(s.speechEnd * SR);
  const at = Math.round(s.start * SR);
  const fin = Math.round(0.008 * SR), fout = Math.round(0.03 * SR);
  for (let i = a; i < b; i++) {
    let v = s.wav.samples[i];
    const k = i - a, r = b - i;
    if (k < fin) v *= k / fin;
    if (r < fout) v *= r / fout;
    out[at + k] += v;
  }
}
await mkdir(path.join(ROOT, "assets/audio"), { recursive: true });
await writeFile(path.join(ROOT, "assets/audio/narration.wav"), writeWav(out, SR));

// ---------- Cụm phụ đề ----------
const chunks = [];
for (const s of sentences) {
  const w = s.chunks.map((c) => syllables(c) + (/[,;:]$/.test(c.replace(/\*/g, "")) ? 0.6 : 0));
  // 1) ước lượng theo số âm tiết; 2) điểm cắt nào gần một khoảng ngắt thật thì bám vào đó;
  // 3) các điểm cắt còn lại nội suy theo âm tiết GIỮA các điểm đã bám (không tính từ đầu câu).
  const cum = [0];
  for (const x of w) cum.push(cum[cum.length - 1] + x);
  const W2 = cum[cum.length - 1];
  const anchor = new Array(cum.length).fill(null);
  anchor[0] = 0; anchor[cum.length - 1] = s.speech;
  for (let j = 1; j < cum.length - 1; j++) {
    const e = (s.speech * cum[j]) / W2;
    let best = null;
    for (const p of s.pauses) {
      const m = (p.start + p.end) / 2;
      if (Math.abs(m - e) < 0.45 && (!best || Math.abs(m - e) < Math.abs(best - e))) best = m;
    }
    anchor[j] = best;
  }
  const bounds = anchor.map((a, j) => {
    if (a != null) return a;
    let i0 = j - 1; while (anchor[i0] == null) i0--;
    let i1 = j + 1; while (anchor[i1] == null) i1++;
    return anchor[i0] + ((anchor[i1] - anchor[i0]) * (cum[j] - cum[i0])) / (cum[i1] - cum[i0]);
  });
  s.chunks.forEach((c, j) =>
    chunks.push({
      sentence: s.index, scene: s.scene, j,
      text: c.normalize("NFC"),
      start: s.start + bounds[j], end: s.start + bounds[j + 1],
    }),
  );
}
// Giữ phụ đề trên màn hình tới khi cụm kế tiếp xuất hiện (tránh nhấp nháy)
for (let i = 0; i < chunks.length; i++) {
  const next = chunks[i + 1];
  chunks[i].hold = next ? (next.start - chunks[i].end < 0.6 ? next.start : chunks[i].end + 0.35) : chunks[i].end + 0.4;
}

// ---------- Cảnh ----------
const scenes = script.scenes.map((sc, i) => {
  const ss = sentences.filter((s) => s.sceneIndex === i);
  return {
    id: sc.id, name: sc.name, headline: sc.headline.normalize("NFC"), reveal: sc.reveal?.normalize("NFC"), target: sc.target,
    speechStart: ss[0].start, speechEnd: ss[ss.length - 1].end,
  };
});
scenes.forEach((sc, i) => {
  sc.start = i === 0 ? 0 : scenes[i].speechStart - T.sceneLead;
  sc.end = i === scenes.length - 1 ? DURATION : scenes[i + 1].speechStart - T.sceneLead;
});

const r3 = (x) => Math.round(x * 1000) / 1000;
const timeline = {
  duration: DURATION, fps: FPS, width: script.video.width, height: script.video.height,
  voice: script.voice.voiceId,
  scenes: scenes.map((s) => ({ ...s, start: r3(s.start), end: r3(s.end), speechStart: r3(s.speechStart), speechEnd: r3(s.speechEnd) })),
  sentences: sentences.map((s) => ({
    index: s.index, scene: s.scene, text: s.text.normalize("NFC"), say: say(s.text), start: r3(s.start), end: r3(s.end),
    pauses: s.pauses.map((p) => ({ start: r3(s.start + p.start), end: r3(s.start + p.end) })),
  })),
  chunks: chunks.map((c) => ({ ...c, start: r3(c.start), end: r3(c.end), hold: r3(c.hold) })),
};

await mkdir(path.join(ROOT, "output"), { recursive: true });
await writeFile(path.join(ROOT, "output/timeline.json"), JSON.stringify(timeline, null, 2));
await writeFile(
  path.join(ROOT, "web/js/timeline-data.js"),
  "// Tự sinh bởi scripts/timeline.mjs — không sửa tay.\nwindow.TIMELINE = " + JSON.stringify(timeline, null, 1) + ";\n",
);

// ---------- SRT ----------
const ts = (x) => {
  const ms = Math.round(x * 1000);
  const h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60, s = Math.floor(ms / 1000) % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(ms % 1000).padStart(3, "0")}`;
};
const srt = (items) => items.map((c, i) => `${i + 1}\n${ts(c.start)} --> ${ts(c.end)}\n${c.text}\n`).join("\n");
await writeFile(path.join(ROOT, "output/phu-de.srt"), srt(chunks.map((c) => ({ start: c.start, end: c.hold, text: c.text.replace(/\*/g, "") }))));
await writeFile(path.join(ROOT, "output/phu-de-theo-cau.srt"), srt(timeline.sentences));

for (const sc of timeline.scenes)
  console.log(`  Cảnh ${sc.id.padEnd(8)} ${sc.start.toFixed(2).padStart(6)} → ${sc.end.toFixed(2).padStart(6)} s  (lời: ${sc.speechStart.toFixed(2)}–${sc.speechEnd.toFixed(2)})`);
console.log(`✓ narration.wav, timeline.json, timeline-data.js, phu-de.srt (${chunks.length} cụm)`);
