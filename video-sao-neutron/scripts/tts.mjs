#!/usr/bin/env node
// Tạo giọng thuyết minh Adam (SaydiVoice, voice_id "vi-adam") cho từng câu trong script.json.
//
// - API key: đọc từ biến môi trường SAYDI_API_KEY. KHÔNG ghi key vào mã nguồn.
//   (Trong môi trường cloud có cổng mạng tự chèn khoá, biến này có thể để trống.)
// - Không tự ý đổi giọng: nếu máy chủ trả về giọng khác "vi-adam" (header X-OV-Voice),
//   script dừng lại và báo lỗi thay vì dùng giọng thay thế.
// - Mỗi câu được lưu thành một file WAV riêng + file .json ghi lại thông số, để
//   bước dựng timeline đo thời lượng thực tế của từng câu.
// - Clip đã có (cùng nội dung, giọng, tốc độ) được dùng lại, không gọi API lại.
//
// Dùng:  node scripts/tts.mjs [--speed=1.05] [--force] [--only=3] [--verify]

import { readFile, writeFile, mkdir, access } from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { makeSay } from "./pron.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OUT_DIR = path.join(ROOT, "assets/audio/adam");

// Nạp SAYDI_API_KEY từ file .env (nếu có) — key không bao giờ nằm trong mã nguồn.
try {
  const env = await readFile(path.join(ROOT, ".env"), "utf8");
  for (const line of env.split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*"?([^"]*)"?\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2];
  }
} catch {}

const args = Object.fromEntries(
  process.argv.slice(2).map((a) => {
    const [k, v] = a.replace(/^--/, "").split("=");
    return [k, v === undefined ? true : v];
  }),
);

const script = JSON.parse(await readFile(path.join(ROOT, "script.json"), "utf8"));
const cfg = script.voice;
const speed = args.speed ? Number(args.speed) : cfg.speed;
const KEY = process.env.SAYDI_API_KEY;
const say = makeSay(script.pronounce);

if (process.env.HTTPS_PROXY && !process.env.NODE_USE_ENV_PROXY) {
  console.warn("! HTTPS_PROXY đang bật nhưng NODE_USE_ENV_PROXY chưa đặt — hãy chạy qua `npm run tts`.");
}

function authHeaders() {
  // Nếu có SAYDI_API_KEY thì gửi; nếu không, để cổng mạng của môi trường tự chèn khoá.
  return KEY ? { Authorization: `Bearer ${KEY}` } : {};
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function speak(text) {
  const body = {
    model: cfg.model,
    voice: cfg.voiceId,
    input: text,
    response_format: cfg.format,
    speed,
  };
  for (let attempt = 0; attempt < 5; attempt++) {
    const res = await fetch(cfg.baseUrl + cfg.endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(body),
    });
    const ctype = res.headers.get("content-type") || "";
    if (res.ok && !ctype.includes("json")) {
      const voice = res.headers.get("x-ov-voice");
      if (voice && voice !== cfg.voiceId) {
        throw new Error(
          `Máy chủ dùng giọng "${voice}" thay vì "${cfg.voiceId}". Dừng lại — không tự ý đổi giọng.`,
        );
      }
      return {
        audio: Buffer.from(await res.arrayBuffer()),
        meta: {
          voice,
          voiceSource: res.headers.get("x-ov-voice-source"),
          chars: Number(res.headers.get("x-ov-chars")),
          audioDuration: Number(res.headers.get("x-audio-duration")),
          generationTime: Number(res.headers.get("x-generation-time")),
          contentType: ctype,
        },
      };
    }
    const errText = await res.text();
    if (res.status === 401) {
      throw new Error(
        "401: khoá API không hợp lệ hoặc chưa có. Đặt biến môi trường SAYDI_API_KEY " +
          "(ví dụ trong file .env ở thư mục dự án) rồi chạy lại.\n" + errText,
      );
    }
    if (res.status === 429 || res.status >= 500) {
      const wait = Number(res.headers.get("retry-after") || 3) * 1000 * 2 ** attempt;
      console.warn(`  ${res.status}, thử lại sau ${(wait / 1000).toFixed(0)} giây…`);
      await sleep(wait);
      continue;
    }
    throw new Error(`HTTP ${res.status}: ${errText}`);
  }
  throw new Error("Hết số lần thử lại.");
}

// Kiểm tra chất lượng: nhận dạng lại giọng nói (endpoint /voice/transcribe, không tính phí ký tự)
async function transcribe(file) {
  const fd = new FormData();
  fd.append("audio", new Blob([await readFile(file)], { type: "audio/wav" }), path.basename(file));
  fd.append("lang", "vi");
  const res = await fetch(cfg.baseUrl + "/voice/transcribe", {
    method: "POST",
    headers: authHeaders(),
    body: fd,
  });
  if (!res.ok) return { ok: false, transcript: `(HTTP ${res.status})` };
  return res.json();
}

const norm = (s) =>
  s.toLowerCase().normalize("NFC").replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

function similarity(a, b) {
  // Tỉ lệ từ khớp theo thứ tự (LCS trên từ)
  const x = norm(a).split(" "), y = norm(b).split(" ");
  const dp = Array.from({ length: x.length + 1 }, () => new Array(y.length + 1).fill(0));
  for (let i = 1; i <= x.length; i++)
    for (let j = 1; j <= y.length; j++)
      dp[i][j] = x[i - 1] === y[j - 1] ? dp[i - 1][j - 1] + 1 : Math.max(dp[i - 1][j], dp[i][j - 1]);
  return dp[x.length][y.length] / Math.max(x.length, y.length);
}

const exists = (f) => access(f).then(() => true, () => false);

await mkdir(OUT_DIR, { recursive: true });
const sentences = script.scenes.flatMap((s) => s.sentences.map((x) => ({ ...x, scene: s.id })));
let charged = 0;
const report = [];

for (let i = 0; i < sentences.length; i++) {
  const n = String(i + 1).padStart(2, "0");
  if (args.only && Number(args.only) !== i + 1) continue;
  const s = sentences[i];
  const hash = createHash("sha1")
    .update(JSON.stringify([say(s.text), cfg.voiceId, cfg.model, cfg.format, speed]))
    .digest("hex")
    .slice(0, 12);
  const wav = path.join(OUT_DIR, `s${n}.wav`);
  const metaFile = path.join(OUT_DIR, `s${n}.json`);
  let meta = (await exists(metaFile)) ? JSON.parse(await readFile(metaFile, "utf8")) : null;

  if (!args.force && meta?.hash === hash && (await exists(wav))) {
    console.log(`= s${n} (đã có) ${s.text}`);
  } else {
    const spoken = say(s.text);
    process.stdout.write(`→ s${n} ${s.text}${spoken !== s.text ? `  (đọc: ${spoken})` : ""}\n`);
    const { audio, meta: m } = await speak(spoken);
    await writeFile(wav, audio);
    meta = { hash, index: i + 1, scene: s.scene, text: s.text, say: spoken, speed, model: cfg.model, ...m };
    await writeFile(metaFile, JSON.stringify(meta, null, 2));
    charged += m.chars || 0;
    console.log(`  giọng=${m.voice} | ${m.audioDuration?.toFixed(2)} s | ${m.chars} ký tự`);
  }

  if (args.verify) {
    const t = await transcribe(wav);
    // so với cả chữ hiển thị và chữ đọc (máy nhận dạng có thể trả "neutron" hoặc "nơ-tron")
    const sim = Math.max(similarity(s.text, t.transcript || ""), similarity(say(s.text), t.transcript || ""));
    meta.verify = { transcript: t.transcript, similarity: Number(sim.toFixed(3)) };
    await writeFile(metaFile, JSON.stringify(meta, null, 2));
    console.log(`  nhận dạng lại: "${t.transcript}"  → khớp ${(sim * 100).toFixed(0)}%`);
  }
  report.push(meta);
}

console.log(`\nXong ${report.length} câu. Ký tự tính phí lần này: ${charged}.`);
