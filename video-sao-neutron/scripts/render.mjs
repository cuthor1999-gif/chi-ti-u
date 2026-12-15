#!/usr/bin/env node
// Xuất video MP4 hoàn chỉnh:
//   1. Mở trang hoạt hình (Canvas 2D) trong Chromium không giao diện
//   2. Tạo nhạc nền + hiệu ứng âm thanh (Web Audio) → assets/audio/music.wav, sfx.wav
//   3. Render 900 khung hình (30 giây × 30 FPS) song song, đẩy thẳng vào ffmpeg (H.264)
//   4. Trộn âm: giọng Adam (xử lý EQ/nén nhẹ) + nhạc nền & hiệu ứng tự "nhường" khi có lời đọc,
//      chuẩn hoá độ to -14 LUFS (chuẩn YouTube/TikTok)
//   5. Ghép hình + tiếng → output/<script.json: output>
//
// Dùng: node scripts/render.mjs [--workers=3] [--audio-only] [--frames-only]
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { writeFile, mkdir, stat, readFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { startServer, ROOT } from "./server.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const args = Object.fromEntries(process.argv.slice(2).map((a) => { const [k, v] = a.replace(/^--/, "").split("="); return [k, v ?? true]; }));
const WORKERS = Number(args.workers || Math.max(1, Math.min(4, os.cpus().length - 1)));
const OUT = path.join(ROOT, "output");
const TMP = path.join(ROOT, ".render");
const SCRIPT = JSON.parse(await readFile(path.join(ROOT, "script.json"), "utf8"));
const FINAL = path.join(OUT, SCRIPT.output);
const VIDEO_ONLY = path.join(TMP, "video-only.mp4");
const A = (f) => path.join(ROOT, "assets/audio", f);

function run(cmd, argv, { input = null, capture = false } = {}) {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, argv, { stdio: [input ? "pipe" : "ignore", "pipe", "pipe"] });
    let out = "", err = "";
    p.stdout.on("data", (d) => (out += d));
    p.stderr.on("data", (d) => (err += d));
    p.on("close", (code) => (code === 0 ? resolve({ out, err }) : reject(new Error(`${cmd} lỗi (${code}):\n${err.slice(-3000)}`))));
    if (input) input(p);
    void capture;
  });
}

const t0 = Date.now();
const lap = (msg) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1).padStart(5)} s] ${msg}`);
await mkdir(TMP, { recursive: true });
await mkdir(OUT, { recursive: true });

const srv = await startServer();
const browser = await chromium.launch({ args: ["--disable-background-timer-throttling", "--disable-renderer-backgrounding"] });
const errors = [];
async function openPage() {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(`${srv.url}/web/index.html?render=1`);
  await page.evaluate(() => window.__video.ready);
  return page;
}

try {
  const first = await openPage();
  const { duration, fps } = await first.evaluate(() => ({ duration: window.__video.duration, fps: window.__video.fps }));
  const N = Math.round(duration * fps);

  // ---------------- 2. Nhạc nền + hiệu ứng ----------------
  if (!args["frames-only"]) {
    lap("Tạo nhạc nền & hiệu ứng âm thanh (Web Audio)…");
    const audio = await first.evaluate(() => window.__video.renderAudio());
    await writeFile(A("music.wav"), Buffer.from(audio.music, "base64"));
    await writeFile(A("sfx.wav"), Buffer.from(audio.sfx, "base64"));
    lap("✓ assets/audio/music.wav, sfx.wav");
  }

  // ---------------- 3. Khung hình → ffmpeg ----------------
  if (!args["audio-only"]) {
    lap(`Render ${N} khung hình với ${WORKERS} luồng…`);
    const pages = [first];
    while (pages.length < WORKERS) pages.push(await openPage());
    const ff = spawn("ffmpeg", [
      "-y", "-hide_banner", "-loglevel", "error",
      "-f", "image2pipe", "-framerate", String(fps), "-c:v", "png", "-i", "-",
      "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-tune", "film",
      "-maxrate", "14M", "-bufsize", "28M",
      "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
      "-r", String(fps), "-g", String(fps * 2), "-bf", "2",
      "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
      "-movflags", "+faststart", VIDEO_ONLY,
    ], { stdio: ["pipe", "inherit", "inherit"] });
    const ffDone = new Promise((res, rej) => ff.on("close", (c) => (c === 0 ? res() : rej(new Error("ffmpeg (video) lỗi " + c)))));

    const results = new Map();
    let nextWrite = 0, nextFrame = 0;
    let wake = null;
    const write = (buf) => new Promise((res) => (ff.stdin.write(buf) ? res() : ff.stdin.once("drain", res)));
    const writer = (async () => {
      while (nextWrite < N) {
        if (!results.has(nextWrite)) { await new Promise((r) => (wake = r)); continue; }
        const buf = results.get(nextWrite);
        results.delete(nextWrite);
        await write(buf);
        nextWrite++;
        if (nextWrite % 90 === 0) lap(`  ${nextWrite}/${N} khung hình`);
      }
      ff.stdin.end();
    })();
    await Promise.all(pages.map(async (page) => {
      while (true) {
        const f = nextFrame++;
        if (f >= N) break;
        while (results.size > WORKERS * 6) await new Promise((r) => setTimeout(r, 20)); // giới hạn bộ nhớ
        const b64 = await page.evaluate(([t, f]) => { window.__video.renderFrame(t, f); return window.__video.capture("image/png"); }, [f / fps, f]);
        results.set(f, Buffer.from(b64, "base64"));
        if (wake) { const w = wake; wake = null; w(); }
      }
    }));
    await writer;
    await ffDone;
    lap(`✓ Video (chưa có tiếng): ${(await stat(VIDEO_ONLY)).size / 1e6 | 0} MB`);
  }
  if (errors.length) throw new Error("Lỗi trong trang hoạt hình:\n" + errors.join("\n"));
} finally {
  await browser.close();
  srv.close();
}

// ---------------- 4. Trộn âm ----------------
async function lufs(file, pre = "") {
  const { err } = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", file, "-af", `${pre}${pre ? "," : ""}ebur128=framelog=quiet`, "-f", "null", "-"]);
  const m = err.match(/I:\s+(-?[\d.]+) LUFS/g);
  return Number(m[m.length - 1].match(/-?[\d.]+/)[0]);
}
lap("Đo độ to các lớp âm thanh…");
const VOICE_FX = "adeclip,aresample=48000,highpass=f=70,equalizer=f=140:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=2";
const [lv, lm, ls] = await Promise.all([lufs(A("narration.wav"), VOICE_FX), lufs(A("music.wav")), lufs(A("sfx.wav"))]);
// nhạc nền thấp hơn giọng ~15 dB, hiệu ứng ~13 dB (trước khi nhường thêm khi có lời)
const gM = Math.pow(10, (lv - 15 - lm) / 20), gS = Math.pow(10, (lv - 13 - ls) / 20);
lap(`  giọng ${lv} LUFS · nhạc ${lm} LUFS (×${gM.toFixed(2)}) · hiệu ứng ${ls} LUFS (×${gS.toFixed(2)})`);
const graph = (tail) => [
  `[0:a]${VOICE_FX},pan=stereo|c0=c0|c1=c0,asplit=2[v][sc]`,
  `[1:a]aresample=48000,volume=${gM.toFixed(4)}[mus]`,
  `[2:a]aresample=48000,volume=${gS.toFixed(4)}[sfx]`,
  `[mus][sfx]amix=inputs=2:normalize=0[bed]`,
  `[bed][sc]sidechaincompress=threshold=0.03:ratio=5:attack=12:release=380:knee=4[bedd]`,
  `[v][bedd]amix=inputs=2:normalize=0,atrim=0:30,asetpts=N/SR/TB,${tail}`,
].join(";");
const inputs = ["-i", A("narration.wav"), "-i", A("music.wav"), "-i", A("sfx.wav")];
const p1 = await run("ffmpeg", ["-hide_banner", "-nostats", ...inputs, "-filter_complex", graph("loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json"), "-f", "null", "-"]);
const meas = JSON.parse(p1.err.slice(p1.err.lastIndexOf("{"), p1.err.lastIndexOf("}") + 1));
const ln = `loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=${meas.input_i}:measured_TP=${meas.input_tp}:measured_LRA=${meas.input_lra}:measured_thresh=${meas.input_thresh}:offset=${meas.target_offset}:linear=true,aresample=48000`;
const MIX = A("mix.wav");
await run("ffmpeg", ["-y", "-hide_banner", "-nostats", ...inputs, "-filter_complex", graph(ln), "-c:a", "pcm_s16le", "-ar", "48000", "-t", "30", MIX]);
lap("✓ assets/audio/mix.wav (giọng Adam + nhạc nền + hiệu ứng, -14 LUFS)");

// ---------------- 5. Ghép hình + tiếng ----------------
await run("ffmpeg", [
  "-y", "-hide_banner", "-i", VIDEO_ONLY, "-i", MIX,
  "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
  "-t", "30", "-movflags", "+faststart",
  "-metadata", `title=${SCRIPT.title}`, "-metadata", "language=vie",
  "-metadata:s:a:0", "language=vie",
  FINAL,
]);
lap(`✓ ${path.relative(ROOT, FINAL)}  (${((await stat(FINAL)).size / 1e6).toFixed(1)} MB)`);
// .render/video-only.mp4 được giữ lại để có thể trộn lại âm thanh (--audio-only) mà không render lại hình.
