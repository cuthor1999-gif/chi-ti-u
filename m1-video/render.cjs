#!/usr/bin/env node
/* Xuất video MP4 (H.264, 1080×1920) từ index.html bằng Chromium không giao diện + ffmpeg.
 *
 *   node render.cjs                         → out/m1-chip-zoom.mp4 (30 fps, nhoè chuyển động 4 mẫu)
 *   node render.cjs --fps 60 --blur 2       → mượt hơn, file nặng hơn
 *   node render.cjs --stills 1,6.5,18.8     → chỉ xuất vài khung hình PNG để xem nhanh (out/stills)
 *   node render.cjs --from 8 --to 12        → chỉ xuất một đoạn
 */
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');

let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  console.error('Chưa có Playwright. Chạy: npm install && npx playwright install chromium');
  process.exit(1);
}

const argv = process.argv.slice(2), args = {};
for (let i = 0; i < argv.length; i++) {
  if (!argv[i].startsWith('--')) continue;
  const next = argv[i + 1];
  args[argv[i].slice(2)] = next !== undefined && !next.startsWith('--') ? (i++, next) : true;
}
const fps = Number(args.fps || 30);
const blur = Number(args.blur || 4);
const crf = String(args.crf || 18);
const out = path.resolve(__dirname, args.out || 'out/m1-chip-zoom.mp4');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('[trang]', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('[trang]', m.text()); });
  await page.goto('file://' + path.join(__dirname, 'index.html') + '?render=1');
  await page.evaluate(() => window.M1.ready);
  const duration = await page.evaluate(() => window.M1.DURATION);
  const clip = { x: 0, y: 0, width: 1080, height: 1920 };
  const draw = t => page.evaluate(([t, n, f]) => window.M1.renderFrame(t, n, 0.5, f), [t, blur, fps]);

  if (args.stills) {
    const dir = path.resolve(__dirname, args.dir || 'out/stills');
    fs.mkdirSync(dir, { recursive: true });
    for (const s of String(args.stills).split(',')) {
      const t = Number(s);
      await draw(t);
      await page.screenshot({ path: path.join(dir, `t${t.toFixed(2).padStart(5, '0')}.png`), clip });
    }
    await browser.close();
    console.log('Đã lưu khung hình vào', dir);
    return;
  }

  const from = Number(args.from || 0), to = args.to !== undefined ? Number(args.to) : duration;
  const frames = Math.round((to - from) * fps);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const ff = spawn('ffmpeg', [
    '-y', '-loglevel', 'error',
    '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', crf, '-profile:v', 'high',
    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
    '-movflags', '+faststart', out,
  ], { stdio: ['pipe', 'inherit', 'inherit'] });
  const finished = new Promise((res, rej) => ff.on('close', c => (c === 0 ? res() : rej(new Error('ffmpeg lỗi, mã ' + c)))));

  const t0 = Date.now();
  for (let i = 0; i < frames; i++) {
    await draw(from + i / fps);
    const png = await page.screenshot({ type: 'png', clip });
    if (!ff.stdin.write(png)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % fps === 0) process.stdout.write(`\r  khung ${i}/${frames} · ${((Date.now() - t0) / 1000).toFixed(0)} giây`);
  }
  ff.stdin.end();
  await finished;
  await browser.close();
  console.log(`\nXong: ${out} (${frames} khung, ${fps} fps)`);
})().catch(e => { console.error(e); process.exit(1); });
