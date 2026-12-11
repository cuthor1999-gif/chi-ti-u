#!/usr/bin/env node
// Render src/index.html frame by frame with Playwright, then encode with ffmpeg.
//
//   node render.mjs                     full video  -> out/raptor3_9x16_25s.mp4 (muxes out/audio.m4a if present)
//   node render.mjs --mux-only          only re-mux out/video_noaudio.mp4 with a new out/audio.m4a
//                                       (and out/audio_cho-long-tieng.m4a -> ..._cho-long-tieng.mp4)
//   node render.mjs --stills 0.4,8.5    still PNGs  -> out/stills/t_0.40.png ...
//   options: --fps 30  --workers 3  --from 0  --to 25  --frames-dir <dir>
//
// Needs: playwright (+ its Chromium) and ffmpeg on PATH.
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, arr) => {
  if (a.startsWith('--')) acc.push([a.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : true]);
  return acc;
}, []));
const FPS = Number(args.fps || 30);
const WORKERS = Number(args.workers || 3);
const OUT = path.join(ROOT, 'out');
const FRAMES = path.resolve(args['frames-dir'] || path.join(ROOT, 'frames'));
fs.mkdirSync(OUT, { recursive: true });

// put the soundtracks from audio.py (already AAC) on the silent video, no re-encode:
// the finished mix, and the bed with room for a voice-over (if loi-thoai/loi-thoai.srt exists)
function muxAudio() {
  const silent = path.join(OUT, 'video_noaudio.mp4');
  const done = path.join(OUT, 'raptor3_9x16_25s.mp4');
  if (!fs.existsSync(silent) && fs.existsSync(done)) {   // fresh clone: reuse the committed video stream
    if (spawnSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-i', done, '-map', '0:v', '-c', 'copy', silent], { stdio: 'inherit' }).status !== 0)
      throw new Error('ffmpeg could not extract the video stream');
  }
  const pairs = [['audio.m4a', 'raptor3_9x16_25s.mp4'], ['audio_cho-long-tieng.m4a', 'raptor3_9x16_25s_cho-long-tieng.mp4']];
  if (!fs.existsSync(path.join(OUT, pairs[0][0]))) return console.log('wrote', silent, '(no out/audio.m4a yet – run: python3 audio.py)');
  for (const [a, v] of pairs) {
    if (!fs.existsSync(path.join(OUT, a))) continue;
    const final = path.join(OUT, v);
    const mux = spawnSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-i', silent, '-i', path.join(OUT, a),
      '-map', '0:v', '-map', '1:a', '-c', 'copy', '-shortest', '-movflags', '+faststart', final], { stdio: 'inherit' });
    if (mux.status !== 0) throw new Error('ffmpeg mux failed');
    console.log('wrote', final);
  }
}
if (args['mux-only']) {
  muxAudio();
  process.exit(0);
}

// CommonJS resolution so a globally installed playwright (NODE_PATH) is found too
const { chromium } = createRequire(import.meta.url)('playwright');

// tiny static server (fonts do not load reliably from file://)
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
  fs.readFile(p, (e, d) => {
    if (e) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
    res.end(d);
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const url = `http://127.0.0.1:${server.address().port}/src/index.html?render=1`;

const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
async function openPage() {
  const context = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.on('pageerror', e => console.error('[page error]', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('[console]', m.text()); });
  await page.goto(url);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 60000 });
  return page;
}
const grab = async (page, t) => Buffer.from((await page.evaluate(tt => window.__frame(tt), t)).split(',')[1], 'base64');

try {
  if (args.stills) {
    const page = await openPage();
    const dir = path.join(OUT, 'stills');
    fs.mkdirSync(dir, { recursive: true });
    for (const s of String(args.stills).split(',')) {
      const t = Number(s), t0 = Date.now();
      const file = path.join(dir, `t_${t.toFixed(2)}.png`);
      fs.writeFileSync(file, await grab(page, t));
      console.log(`${file}  (${Date.now() - t0} ms)`);
    }
  } else {
    const DUR = 25;
    const from = Number(args.from || 0), to = Number(args.to || DUR);
    const f0 = Math.round(from * FPS), f1 = Math.round(to * FPS);
    fs.rmSync(FRAMES, { recursive: true, force: true });
    fs.mkdirSync(FRAMES, { recursive: true });
    const pages = await Promise.all(Array.from({ length: WORKERS }, openPage));
    const start = Date.now();
    let done = 0;
    await Promise.all(pages.map(async (page, w) => {
      for (let f = f0 + w; f < f1; f += WORKERS) {
        fs.writeFileSync(path.join(FRAMES, `f_${String(f - f0).padStart(5, '0')}.png`), await grab(page, f / FPS));
        if (++done % 60 === 0) console.log(`${done}/${f1 - f0} frames  ${((Date.now() - start) / 1000).toFixed(1)}s`);
      }
    }));
    console.log(`rendered ${done} frames in ${((Date.now() - start) / 1000).toFixed(1)}s`);
    const silent = path.join(OUT, 'video_noaudio.mp4');
    const enc = spawnSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(FRAMES, 'f_%05d.png'),
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-x264-params', 'aq-mode=3', '-pix_fmt', 'yuv420p',
      '-profile:v', 'high', '-level', '4.2', '-r', String(FPS), '-movflags', '+faststart', silent], { stdio: 'inherit' });
    if (enc.status !== 0) throw new Error('ffmpeg encode failed');
    muxAudio();
  }
} finally {
  await browser.close();
  server.close();
}
