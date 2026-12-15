// Máy chủ tĩnh tối giản (font và module ES cần được phục vụ qua http, không chạy được từ file://).
import http from "node:http";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json", ".ttf": "font/ttf", ".wav": "audio/wav",
  ".mp4": "video/mp4", ".png": "image/png", ".srt": "text/plain; charset=utf-8",
};

export function startServer(port = 0) {
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, "http://x");
      let p = decodeURIComponent(url.pathname);
      if (p === "/") { res.writeHead(302, { Location: "/web/index.html" }); return res.end(); }
      const file = path.join(ROOT, path.normalize(p));
      if (!file.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
      const body = await readFile(file);
      res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
      res.end(body);
    } catch {
      res.writeHead(404); res.end("Not found");
    }
  });
  return new Promise((resolve) =>
    server.listen(port, "127.0.0.1", () => {
      const { port: p } = server.address();
      resolve({ url: `http://127.0.0.1:${p}`, close: () => server.close() });
    }),
  );
}

// Chạy trực tiếp: npm run preview
if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  const port = Number(process.env.PORT || 5173);
  const { url } = await startServer(port);
  console.log(`Xem trước: ${url}/web/index.html  (Ctrl+C để dừng)`);
}
