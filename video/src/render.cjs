// Render toàn bộ video (chưa có tiếng) + xuất timeline.json cho phần âm thanh.
//   node render.cjs                 -> build/video_noaudio.mp4 + build/timeline.json
//   node render.cjs --timeline-only -> chỉ build/timeline.json
//   --timing build/timing.json      -> dùng lịch có lời thuyết minh (time-warp + đoạn kết dài hơn)
//   --timeline <file> --video <file> -> đổi tên file ra
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const BUILD = path.join(ROOT, 'build');
fs.mkdirSync(BUILD, { recursive: true });
const WORKERS = parseInt(process.env.WORKERS || '3', 10);
const Q = parseFloat(process.env.JPEGQ || '0.95');
const PAGE = 'file://' + path.join(__dirname, 'index.html');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const TIMING = arg('--timing', null);
const TL_OUT = path.resolve(arg('--timeline', path.join(BUILD, 'timeline.json')));
const VID_OUT = path.resolve(arg('--video', path.join(BUILD, 'video_noaudio.mp4')));
const INIT = TIMING ? `window.TIMING = ${fs.readFileSync(TIMING, 'utf8')};` : '';

function run(cmd, args) {
  return new Promise((res, rej) => {
    const p = spawn(cmd, args, { stdio: ['ignore', 'inherit', 'inherit'] });
    p.on('close', (c) => (c === 0 ? res() : rej(new Error(`${cmd} exited ${c}`))));
  });
}

async function openPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  if (INIT) await ctx.addInitScript({ content: INIT });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('pageerror:', e.message));
  await page.goto(PAGE);
  await page.evaluate(() => window.READY);
  return { ctx, page };
}

async function renderRange(browser, w, a, b, fps) {
  const { ctx, page } = await openPage(browser);
  const out = path.join(BUILD, `seg_${w}.mp4`);
  const ff = spawn('ffmpeg', [
    '-y', '-loglevel', 'error',
    '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-',
    '-vf', 'scale=in_color_matrix=bt601:in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-threads', '2',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    out,
  ], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let i = a; i < b; i++) {
    const data = await page.evaluate(([tt, q]) => { window.renderFrame(tt); return document.getElementById('c').toDataURL('image/jpeg', q); }, [i / fps, Q]);
    const buf = Buffer.from(data.slice(data.indexOf(',') + 1), 'base64');
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    if ((i - a) % 90 === 0) console.log(`[w${w}] ${i - a}/${b - a} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await new Promise((res, rej) => ff.on('close', (c) => (c === 0 ? res() : rej(new Error('ffmpeg ' + c)))));
  await ctx.close();
  console.log(`[w${w}] done in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  return out;
}

(async () => {
  const browser = await chromium.launch();
  const { ctx, page } = await openPage(browser);
  const tl = await page.evaluate(() => window.exportTimeline());
  fs.writeFileSync(TL_OUT, JSON.stringify(tl));
  await ctx.close();
  console.log(`timeline: ${tl.duration.toFixed(2)} s, ${tl.bangs.length} bangs, ${tl.cues.length} cues -> ${path.basename(TL_OUT)}`);
  if (process.argv.includes('--timeline-only')) { await browser.close(); return; }

  const N = Math.round(tl.duration * tl.fps);
  const chunk = Math.ceil(N / WORKERS);
  const jobs = [];
  for (let w = 0; w < WORKERS; w++) {
    const a = w * chunk, b = Math.min(N, a + chunk);
    if (a < b) jobs.push(renderRange(browser, w, a, b, tl.fps));
  }
  const segs = await Promise.all(jobs);
  await browser.close();
  const list = path.join(BUILD, 'segs.txt');
  fs.writeFileSync(list, segs.map((s) => `file '${s}'`).join('\n') + '\n');
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', VID_OUT]);
  console.log(path.basename(VID_OUT) + ' written');
})().catch((e) => { console.error(e); process.exit(1); });
