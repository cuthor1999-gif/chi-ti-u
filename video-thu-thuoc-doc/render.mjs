#!/usr/bin/env node
// Xuất video MP4 (1920×1080, 30 khung/giây, có âm thanh) từ chính trang index.html.
// Cần: Node 18+, gói playwright (kèm Chromium) và ffmpeg.
//   node render.mjs                         → thu-doc-256-lo.mp4 (lọ độc số 178)
//   node render.mjs --p 42 --out lo-42.mp4  → chọn lọ độc khác
//   node render.mjs --preview 3,30,120      → chỉ lưu vài khung hình PNG để xem nhanh
//   node render.mjs --audio am-thanh.wav    → chỉ xuất phần âm thanh
import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const { chromium } = createRequire(import.meta.url)('playwright');

const DIR = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2), args = {};
argv.forEach((x, i) => { if (x.startsWith('--')) args[x.slice(2)] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true; });
const OUT = path.resolve(args.out || path.join(DIR, 'thu-doc-256-lo.mp4'));
const P = Math.max(0, Math.min(255, parseInt(args.p ?? 178, 10) || 0));
const FPS = +(args.fps || 30);
const WORKERS = +(args.workers || Math.max(1, Math.min(4, os.cpus().length - 1)));
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.woff2': 'font/woff2', '.mp3': 'audio/mpeg' };

// máy chủ tĩnh nhỏ để trang tải được font và các file js
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const f = path.join(DIR, path.normalize(u === '/' ? '/index.html' : u));
  if (!f.startsWith(DIR) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const PAGE = `http://127.0.0.1:${server.address().port}/index.html?export&p=${P}`;
const browser = await chromium.launch();
const done = async code => { await browser.close(); server.close(); process.exit(code); };

async function openPage() {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error('Lỗi trong trang:', e.message));
  await page.goto(PAGE);
  await page.waitForFunction(() => window.__video);
  await page.evaluate(() => window.__video.ready);
  return page;
}
const png = d => Buffer.from(d.slice(d.indexOf(',') + 1), 'base64');
const run = (cmd, a, opts = {}) => {
  const p = spawn(cmd, a, { stdio: [opts.stdin ? 'pipe' : 'ignore', 'ignore', 'pipe'] });
  let err = ''; p.stderr.on('data', d => { err += d; if (err.length > 8000) err = err.slice(-4000); });
  p.done = new Promise((ok, no) => p.on('close', c => (c === 0 ? ok() : no(new Error(cmd + ' thoát với mã ' + c + '\n' + err)))));
  return p;
};

try {
  const first = await openPage();
  if (args.preview) {
    const dir = path.resolve(args.dir || path.join(DIR, 'preview'));
    fs.mkdirSync(dir, { recursive: true });
    for (const t of String(args.preview).split(',').map(Number)) {
      fs.writeFileSync(path.join(dir, `t${String(t).replace('.', '_')}.png`), png(await first.evaluate(t => window.__video.frame(t), t)));
    }
    console.log('Đã lưu khung hình xem thử vào', dir);
    await done(0);
  }
  if (args.audio) {
    fs.writeFileSync(path.resolve(String(args.audio)), Buffer.from(await first.evaluate(() => window.__video.wav()), 'base64'));
    console.log('Đã lưu âm thanh vào', path.resolve(String(args.audio)));
    await done(0);
  }
  const total = await first.evaluate(() => window.__video.total);
  const N = Math.ceil(total * FPS);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'thu-doc-'));
  console.log(`Video dài ${total.toFixed(1)} giây, ${N} khung hình, lọ độc số ${P}, ${WORKERS} luồng.`);

  const wav = path.join(tmp, 'audio.wav');
  fs.writeFileSync(wav, Buffer.from(await first.evaluate(() => window.__video.wav()), 'base64'));
  console.log('Đã tạo âm thanh.');

  const pages = [first];
  while (pages.length < WORKERS) pages.push(await openPage());
  const per = Math.ceil(N / WORKERS);
  let made = 0; const t0 = Date.now();
  const parts = await Promise.all(pages.map(async (page, w) => {
    const a = w * per, b = Math.min(N, a + per), file = path.join(tmp, `part${w}.mp4`);
    const ff = run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-tune', 'animation', '-crf', '18', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-r', String(FPS), file], { stdin: true });
    for (let i = a; i < b; i++) {
      const buf = png(await page.evaluate(t => window.__video.frame(t), i / FPS));
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (++made % 300 === 0) console.log(`  ${made}/${N} khung hình (${((Date.now() - t0) / 1000).toFixed(0)} giây)`);
    }
    ff.stdin.end(); await ff.done;
    return file;
  }));
  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, parts.map(f => `file '${f}'`).join('\n'));
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-i', wav,
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', OUT]).done;
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('Xong:', OUT, `(${(fs.statSync(OUT).size / 1048576).toFixed(1)} MB, ${((Date.now() - t0) / 1000).toFixed(0)} giây)`);
  await done(0);
} catch (e) {
  console.error(e); await done(1);
}
