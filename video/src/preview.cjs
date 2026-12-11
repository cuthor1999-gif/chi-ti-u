// Xuất một vài khung hình để xem thử: node preview.cjs <thư-mục-ra> t1 t2 ...
// (TIMING=build/timing.json node preview.cjs ... -> xem theo lịch có lời thuyết minh; t = thời gian video)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const outDir = process.argv[2];
  const times = process.argv.slice(3).map(Number);
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  if (process.env.TIMING) await page.addInitScript({ content: `window.TIMING = ${fs.readFileSync(process.env.TIMING, 'utf8')};` });
  page.on('console', (m) => console.log('console:', m.text()));
  page.on('pageerror', (e) => console.log('pageerror:', e.message));
  await page.goto('file://' + path.resolve(__dirname, 'index.html'));
  await page.evaluate(() => window.READY);
  for (const t of times) {
    const t0 = Date.now();
    const n = await page.evaluate((tt) => window.renderFrame(tt), t);
    const data = await page.evaluate(() => document.getElementById('c').toDataURL('image/jpeg', 0.9));
    fs.writeFileSync(path.join(outDir, `f_${t.toFixed(2).padStart(6, '0')}.jpg`), Buffer.from(data.split(',')[1], 'base64'));
    console.log(`t=${t} sub=${n} ${Date.now() - t0}ms`);
  }
  await browser.close();
})();
