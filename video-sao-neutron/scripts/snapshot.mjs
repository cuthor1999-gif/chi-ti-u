#!/usr/bin/env node
// Chụp nhanh các khung hình tại những thời điểm cho trước để kiểm tra bằng mắt.
// Dùng: node scripts/snapshot.mjs 0 1.5 5 12 ...   (ảnh lưu ở output/check/)
import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { startServer, ROOT } from "./server.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");

const times = process.argv.slice(2).map(Number);
const outDir = path.join(ROOT, "output/check");
await mkdir(outDir, { recursive: true });
const srv = await startServer();
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
await page.goto(`${srv.url}/web/index.html?render=1`);
await page.evaluate(() => window.__video.ready);
for (const t of times) {
  const t0 = Date.now();
  const b64 = await page.evaluate(([t]) => { window.__video.renderFrame(t, Math.round(t * 30)); return window.__video.capture("image/png"); }, [t]);
  const f = path.join(outDir, `t${t.toFixed(2).padStart(5, "0")}.png`);
  await writeFile(f, Buffer.from(b64, "base64"));
  console.log(`${f}  (${Date.now() - t0} ms)`);
}
if (errors.length) console.error("LỖI TRANG:\n" + errors.join("\n"));
await browser.close();
srv.close();
