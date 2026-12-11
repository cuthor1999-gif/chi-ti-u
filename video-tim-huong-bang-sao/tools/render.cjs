#!/usr/bin/env node
/*
 * Xuất video: chạy index.html trong Chromium (Playwright), chụp từng khung hình,
 * tạo nhạc nền (tools/make_audio.py) rồi ghép bằng ffmpeg thành MP4 dọc 1080×1920.
 *
 *   node tools/render.cjs                     # xuất toàn bộ → output/tim-huong-bang-sao_9x16.mp4
 *   node tools/render.cjs --snap 1.2,5,12.5   # chỉ chụp vài khung hình PNG → build/snap/
 *   node tools/render.cjs --workers 4         # số tiến trình Chromium chạy song song
 *   node tools/render.cjs --cues-only         # chỉ ghi build/cues.json (mốc thời gian cho âm thanh)
 */
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const BUILD = path.join(ROOT, 'build');
const OUT_DIR = path.join(ROOT, 'output');
const OUT_FILE = path.join(OUT_DIR, 'tim-huong-bang-sao_9x16.mp4');

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  return i >= 0 ? args[i + 1] : def;
};

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.woff2': 'font/woff2', '.css': 'text/css' };
function serve() {
  return new Promise(resolve => {
    const srv = http.createServer((req, res) => {
      const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
      const file = path.join(ROOT, rel);
      if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
      fs.createReadStream(file).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

async function openPage(port) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text()); });
  page.on('pageerror', e => console.log('[page error]', e.message));
  await page.goto(`http://127.0.0.1:${port}/index.html?render=1`);
  await page.waitForFunction(() => window.ready === true, null, { timeout: 60000 });
  return { browser, page };
}

async function grab(page, t) {
  await page.evaluate(tt => window.renderFrame(tt), t);
  return page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: 1080, height: 1920 } });
}

function run(cmd, cmdArgs) {
  console.log('$', cmd, cmdArgs.join(' '));
  const r = spawnSync(cmd, cmdArgs, { stdio: 'inherit' });
  if (r.status !== 0) throw new Error(`${cmd} failed (${r.status})`);
}

async function main() {
  const srv = await serve();
  const port = srv.address().port;
  fs.mkdirSync(BUILD, { recursive: true });

  if (args.includes('--cues-only')) {
    const { browser, page } = await openPage(port);
    const cues = await page.evaluate(() => window.CUES);
    fs.writeFileSync(path.join(BUILD, 'cues.json'), JSON.stringify(cues, null, 2));
    console.log('cues →', path.join(BUILD, 'cues.json'));
    await browser.close();
    srv.close();
    return;
  }

  const snap = opt('snap', null);
  if (snap) {
    const dir = path.join(BUILD, 'snap');
    fs.mkdirSync(dir, { recursive: true });
    const { browser, page } = await openPage(port);
    for (const s of snap.split(',')) {
      const t = parseFloat(s);
      const buf = await grab(page, t);
      const f = path.join(dir, `t_${t.toFixed(2).padStart(5, '0')}.png`);
      fs.writeFileSync(f, buf);
      console.log('snap', f);
    }
    await browser.close();
    srv.close();
    return;
  }

  // --- toàn bộ video ---
  const workers = parseInt(opt('workers', '4'), 10);
  const probe = await openPage(port);
  const info = await probe.page.evaluate(() => ({ video: window.VIDEO, cues: window.CUES }));
  await probe.browser.close();
  const { FPS, DURATION } = info.video;
  const total = Math.round(FPS * DURATION);
  fs.writeFileSync(path.join(BUILD, 'cues.json'), JSON.stringify(info.cues, null, 2));

  const framesDir = path.join(BUILD, 'frames');
  fs.rmSync(framesDir, { recursive: true, force: true });
  fs.mkdirSync(framesDir, { recursive: true });

  const t0 = Date.now();
  let done = 0;
  await Promise.all(Array.from({ length: workers }, async (_, w) => {
    const { browser, page } = await openPage(port);
    for (let i = w; i < total; i += workers) {
      const buf = await grab(page, i / FPS);
      fs.writeFileSync(path.join(framesDir, `f_${String(i).padStart(4, '0')}.png`), buf);
      done++;
      if (done % 60 === 0) console.log(`  ${done}/${total} khung hình (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
    }
    await browser.close();
  }));
  srv.close();
  console.log(`Đã dựng ${total} khung hình trong ${((Date.now() - t0) / 1000).toFixed(0)}s`);

  const audio = path.join(BUILD, 'audio.wav');
  run('python3', [path.join(__dirname, 'make_audio.py'), path.join(BUILD, 'cues.json'), audio]);

  fs.mkdirSync(OUT_DIR, { recursive: true });
  run('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-nostats', '-thread_queue_size', '64',
    '-framerate', String(FPS), '-i', path.join(framesDir, 'f_%04d.png'),
    '-i', audio,
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-profile:v', 'high', '-level:v', '4.2',
    '-x264-params', 'aq-mode=3:aq-strength=0.9',
    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
    '-movflags', '+faststart', '-shortest',
    OUT_FILE]);
  console.log('Xong:', OUT_FILE);
}

main().catch(e => { console.error(e); process.exit(1); });
