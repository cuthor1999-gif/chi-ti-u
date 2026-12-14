const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
(async () => {
  const [,, outDir, a, b, step, scale] = process.argv;
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const errs = []; page.on('pageerror', e => errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto('file://' + path.resolve(__dirname, 'index.html'));
  await page.evaluate(() => window.ready);
  const canvas = await page.$('canvas');
  for (let i = +a; i < +b; i += (+step || 1)) {
    const t = i / 30;
    await page.evaluate(t => window.render(t), t);
    await canvas.screenshot({ path: path.join(outDir, `f${String(i).padStart(4, '0')}.png`) });
  }
  if (errs.length) console.log('ERRORS', errs.slice(0, 5));
  await browser.close();
})();
