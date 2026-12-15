#!/usr/bin/env node
// Kiểm tra video sau khi xuất: định dạng, thời lượng, khung hình đen/đứng hình, âm thanh,
// sự có mặt của giọng đọc trong từng câu, phụ đề, giọng Adam. Ghi báo cáo output/bao-cao-kiem-tra.md
import { readFile, writeFile, mkdir, readdir } from "node:fs/promises";
import { spawn } from "node:child_process";
import path from "node:path";
import { ROOT } from "./server.mjs";

const SCRIPT = JSON.parse(await readFile(path.join(ROOT, "script.json"), "utf8"));
const FINAL = path.join(ROOT, "output", SCRIPT.output);

// Nạp SAYDI_API_KEY từ file .env (nếu có) — key không bao giờ nằm trong mã nguồn.
try {
  const env = await readFile(path.join(ROOT, ".env"), "utf8");
  for (const line of env.split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*"?([^"]*)"?\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2];
  }
} catch {}
const TL = JSON.parse(await readFile(path.join(ROOT, "output/timeline.json"), "utf8"));
const results = [];
const check = (name, ok, detail = "") => { results.push({ name, ok: !!ok, detail }); console.log(`${ok ? "✓" : "✗"} ${name}${detail ? " — " + detail : ""}`); };

const run = (cmd, argv) => new Promise((resolve, reject) => {
  const p = spawn(cmd, argv);
  let out = "", err = "";
  p.stdout.on("data", (d) => (out += d)); p.stderr.on("data", (d) => (err += d));
  p.on("close", (c) => (c === 0 ? resolve({ out, err }) : reject(new Error(err.slice(-2000)))));
});

// 1. Định dạng
const probe = JSON.parse((await run("ffprobe", ["-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", FINAL])).out);
const v = probe.streams.find((s) => s.codec_type === "video");
const a = probe.streams.find((s) => s.codec_type === "audio");
check("Độ phân giải 1080×1920 (dọc 9:16)", v.width === 1080 && v.height === 1920, `${v.width}×${v.height}`);
check("Tốc độ khung hình 30 FPS", v.r_frame_rate === "30/1" && v.avg_frame_rate === "30/1", v.avg_frame_rate);
check("Đủ 900 khung hình", Number(v.nb_read_frames) === 900, `${v.nb_read_frames} khung`);
check("Video H.264 High, yuv420p", v.codec_name === "h264" && v.profile === "High" && v.pix_fmt === "yuv420p", `${v.codec_name} ${v.profile} ${v.pix_fmt}, ${(Number(v.bit_rate) / 1e6).toFixed(1)} Mbps`);
check("Âm thanh AAC 48 kHz stereo", a && a.codec_name === "aac" && a.sample_rate === "48000" && a.channels === 2, a ? `${a.codec_name} ${a.sample_rate} Hz ${a.channels} kênh` : "không có");
const dF = Number(probe.format.duration), dV = Number(v.duration), dA = Number(a.duration);
check("Tổng thời lượng đúng 30 giây", Math.abs(dF - 30) <= 0.05 && Math.abs(dV - 30) <= 0.01 && Math.abs(dA - 30) <= 0.05, `file ${dF.toFixed(3)} s · hình ${dV.toFixed(3)} s · tiếng ${dA.toFixed(3)} s`);
const head = (await readFile(FINAL)).subarray(0, 4 << 20);
const moov = head.indexOf("moov"), mdat = head.indexOf("mdat");
check("faststart (phát ngay khi tải lên)", moov >= 0 && (mdat < 0 || moov < mdat));
check("Dung lượng phù hợp TikTok/Shorts", Number(probe.format.size) < 287e6, `${(Number(probe.format.size) / 1e6).toFixed(1)} MB`);

// 2. Khung hình đen / đứng hình
const bd = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", FINAL, "-vf", "blackdetect=d=0.07:pic_th=0.97:pix_th=0.08", "-an", "-f", "null", "-"]);
const blacks = [...bd.err.matchAll(/black_start:([\d.]+) black_end:([\d.]+)/g)].map((m) => `${m[1]}–${m[2]} s`);
check("Không có khung hình đen bất thường", blacks.length === 0, blacks.join(", ") || "0 đoạn");
const fz = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", FINAL, "-vf", "freezedetect=n=-60dB:d=0.4", "-an", "-f", "null", "-"]);
const freezes = [...fz.err.matchAll(/freeze_start: ([\d.]+)/g)].map((m) => m[1]);
check("Chuyển động liên tục (không đứng hình ≥ 0,4 s)", freezes.length === 0, freezes.length ? "đứng tại " + freezes.join(", ") : "0 đoạn");

// 3. Âm thanh tổng
const eb = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", FINAL, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]);
const I = Number(eb.err.match(/I:\s+(-?[\d.]+) LUFS/g).pop().match(/-?[\d.]+/)[0]);
const TP = Number(eb.err.match(/Peak:\s+(-?[\d.]+) dBFS/g).pop().match(/-?[\d.]+/)[0]);
check("Độ to chuẩn mạng xã hội (-14 LUFS ±1)", Math.abs(I + 14) <= 1, `${I} LUFS`);
check("Không bị vỡ tiếng (true peak ≤ -1 dBTP)", TP <= -1.0, `${TP} dBTP`);
const sd = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", FINAL, "-af", "silencedetect=n=-50dB:d=0.5", "-f", "null", "-"]);
const sil = [...sd.err.matchAll(/silence_start: ([\d.]+)/g)].map((m) => Number(m[1]).toFixed(2));
check("Không bị mất tiếng (không có khoảng lặng ≥ 0,5 s)", sil.length === 0, sil.length ? "lặng tại " + sil.join(", ") : "0 đoạn");

// 4. Giọng đọc có mặt đúng chỗ, nổi hơn nền
async function meanDb(s, d) {
  const { err } = await run("ffmpeg", ["-hide_banner", "-nostats", "-ss", s.toFixed(3), "-t", d.toFixed(3), "-i", FINAL, "-af", "volumedetect", "-f", "null", "-"]);
  return Number(err.match(/mean_volume: (-?[\d.]+) dB/)[1]);
}
const sentDb = [];
for (const s of TL.sentences) sentDb.push(await meanDb(s.start + 0.05, s.end - s.start - 0.1));
const gaps = [];
for (let i = 1; i < TL.sentences.length; i++) {
  const g0 = TL.sentences[i - 1].end + 0.04, g1 = TL.sentences[i].start - 0.04;
  if (g1 - g0 >= 0.12) gaps.push(await meanDb(g0, g1 - g0));
}
const avgS = sentDb.reduce((x, y) => x + y, 0) / sentDb.length;
const avgG = gaps.reduce((x, y) => x + y, 0) / gaps.length;
check(`Giọng Adam có mặt ở cả ${TL.sentences.length} câu`, sentDb.every((d) => d > -32), sentDb.map((d) => d.toFixed(1)).join(" / ") + " dB");
check("Giọng đọc nổi rõ trên nhạc nền", avgS - avgG >= 6, `lời ${avgS.toFixed(1)} dB vs khoảng nghỉ ${avgG.toFixed(1)} dB (chênh ${(avgS - avgG).toFixed(1)} dB)`);

// 5. Giọng Adam
const metas = [];
for (const f of (await readdir(path.join(ROOT, "assets/audio/adam"))).filter((f) => f.endsWith(".json")).sort())
  metas.push(JSON.parse(await readFile(path.join(ROOT, "assets/audio/adam", f), "utf8")));
check("Đúng giọng vi-adam (header X-OV-Voice) ở mọi câu", metas.length === TL.sentences.length && metas.every((m) => m.voice === "vi-adam"), `${metas.length} câu`);
const sims = metas.map((m) => m.verify?.similarity ?? 0);
check("Phát âm đúng lời (nhận dạng lại giọng nói)", sims.every((x) => x >= 0.9), `khớp thấp nhất ${(Math.min(...sims) * 100).toFixed(0)}%`);

// 5b. Nghe thử bản trộn cuối: nhận dạng giọng nói trên chính âm thanh của video
//     (giọng + nhạc + hiệu ứng) để chắc chắn nhạc nền không che lời. Cần mạng; lỗi mạng → bỏ qua.
try {
  const mp3 = path.join(ROOT, ".render/qa-mix.mp3");
  await mkdir(path.dirname(mp3), { recursive: true });
  await run("ffmpeg", ["-y", "-hide_banner", "-i", FINAL, "-vn", "-ac", "1", "-ar", "24000", "-b:a", "96k", mp3]);
  const fd = new FormData();
  fd.append("audio", new Blob([await readFile(mp3)], { type: "audio/mpeg" }), "mix.mp3");
  fd.append("lang", "vi");
  const headers = process.env.SAYDI_API_KEY ? { Authorization: `Bearer ${process.env.SAYDI_API_KEY}` } : {};
  const res = await fetch("https://voice.saydi.ai/api/voice/transcribe", { method: "POST", headers, body: fd });
  if (!res.ok) throw new Error("HTTP " + res.status);
  const j = await res.json();
  const norm = (s) => s.toLowerCase().normalize("NFC").replace(/[^\p{L}\p{N}\s]/gu, " ").split(/\s+/).filter(Boolean);
  const y = norm(j.transcript || "");
  const lcs = (x) => {
    const dp = Array.from({ length: x.length + 1 }, () => new Array(y.length + 1).fill(0));
    for (let i = 1; i <= x.length; i++) for (let k = 1; k <= y.length; k++) dp[i][k] = x[i - 1] === y[k - 1] ? dp[i - 1][k - 1] + 1 : Math.max(dp[i - 1][k], dp[i][k - 1]);
    return dp[x.length][y.length] / x.length;
  };
  // so với chữ hiển thị và chữ đọc ("neutron"/"nơ-tron", "20 km"/"hai mươi ki-lô-mét")
  const sim = Math.max(lcs(norm(TL.sentences.map((s) => s.text).join(" "))), lcs(norm(TL.sentences.map((s) => s.say || s.text).join(" "))));
  check("Lời đọc nghe rõ trong bản trộn cuối (nhận dạng lại)", sim >= 0.9, `khớp ${(sim * 100).toFixed(0)}% — "${(j.transcript || "").slice(0, 80)}…"`);
} catch (e) {
  console.log(`- Bỏ qua nhận dạng bản trộn cuối (${e.message})`);
}

// 6. Phụ đề
const srt = await readFile(path.join(ROOT, "output/phu-de.srt"), "utf8");
const ts = (x) => { const [h, m, r] = x.split(":"); const [s, ms] = r.split(","); return +h * 3600 + +m * 60 + +s + +ms / 1000; };
const cues = srt.trim().split(/\n\n+/).map((b) => { const l = b.split("\n"); const [s, e] = l[1].split(" --> ").map(ts); return { s, e, text: l.slice(2).join(" ") }; });
const mono = cues.every((c, i) => c.e > c.s && c.s >= 0 && c.e <= 30 && (i === 0 || c.s >= cues[i - 1].e - 0.001));
check("Phụ đề: thời gian tăng dần, không chồng lấn, trong 0–30 s", mono, `${cues.length} cụm`);
const strip = (x) => x.normalize("NFC").replace(/\*/g, "").replace(/\s+/g, " ").trim();
const textOk = TL.sentences.every((s) => strip(TL.chunks.filter((c) => c.sentence === s.index).map((c) => c.text).join(" ")) === strip(s.text));
check("Phụ đề khớp từng chữ với lời thuyết minh", textOk);
check("Chữ tiếng Việt chuẩn Unicode NFC (không lỗi dấu)", cues.every((c) => c.text === c.text.normalize("NFC")) && TL.scenes.every((s) => s.headline === s.headline.normalize("NFC")));
const syncOk = TL.chunks.every((c) => { const s = TL.sentences.find((x) => x.index === c.sentence); return c.start >= s.start - 0.001 && c.end <= s.end + 0.001; });
check("Phụ đề đồng bộ trong khoảng lời đọc của từng câu", syncOk);

// 7. Ảnh tổng hợp để soát bằng mắt
await mkdir(path.join(ROOT, "output/kiem-tra"), { recursive: true });
const pick = [...TL.chunks.map((c) => (c.start + c.end) / 2), 0.05, 29.9].sort((x, y) => x - y).slice(0, 24);
const sel = pick.map((t) => `eq(n\\,${Math.min(899, Math.round(t * 30))})`).join("+");
await run("ffmpeg", ["-y", "-hide_banner", "-i", FINAL, "-vf", `select='${sel}',scale=270:480,tile=8x3`, "-frames:v", "1", "-q:v", "3", path.join(ROOT, "output/kiem-tra/contact-sheet.jpg")]);
check(`Ảnh tổng hợp ${pick.length} khung hình (ô trống cuối là phần đệm)`, true, "output/kiem-tra/contact-sheet.jpg");

// Báo cáo
const pass = results.filter((r) => r.ok).length;
const md = `# Báo cáo kiểm tra video

File: \`output/${SCRIPT.output}\` · Kết quả: **${pass}/${results.length} đạt**

| # | Hạng mục | Kết quả | Chi tiết |
|---|---|---|---|
${results.map((r, i) => `| ${i + 1} | ${r.name} | ${r.ok ? "✅ Đạt" : "❌ Lỗi"} | ${r.detail} |`).join("\n")}

![Ảnh tổng hợp](kiem-tra/contact-sheet.jpg)
`;
await writeFile(path.join(ROOT, "output/bao-cao-kiem-tra.md"), md);
console.log(`\n${pass}/${results.length} hạng mục đạt → output/bao-cao-kiem-tra.md`);
process.exit(pass === results.length ? 0 : 1);
