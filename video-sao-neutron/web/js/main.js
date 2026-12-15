// Khởi động: nạp font, tạo âm thanh, xem trước có tiếng, và cung cấp API cho bước xuất video.
import { renderFrame } from "./scenes.js";
import { renderMusic, renderSfx, encodeWav } from "./audio.js";

const RENDER = new URLSearchParams(location.search).has("render");
if (RENDER) document.body.classList.add("render");

const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d", { alpha: false });
const DUR = window.TIMELINE.duration;

async function loadFonts() {
  const weights = [500, 600, 700, 800, 900];
  await Promise.all(weights.map((w) => document.fonts.load(`${w} 40px BVP`, "Tiếng Việt: ẤẦẨẪẬ ỚỜỞỠỢ ỨỪỬỮỰ đĐ")));
  await document.fonts.ready;
  const ok = weights.every((w) => document.fonts.check(`${w} 40px BVP`, "ỰẪ"));
  if (!ok) throw new Error("Không nạp được font Be Vietnam Pro");
}

const ready = loadFonts().then(() => {
  renderFrame(ctx, 0, 0);
  return true;
});

// ---------- API cho scripts/render.mjs ----------
function toBase64(ab) {
  const bytes = new Uint8Array(ab);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
window.__video = {
  ready,
  duration: DUR,
  fps: window.TIMELINE.fps,
  renderFrame: (t, frame) => renderFrame(ctx, t, frame),
  capture: (type = "image/png", q = 0.95) => canvas.toDataURL(type, q).split(",")[1],
  renderAudio: async () => {
    const [m, s] = await Promise.all([renderMusic(), renderSfx()]);
    return { music: toBase64(encodeWav(m)), sfx: toBase64(encodeWav(s)) };
  },
};

// ---------- Xem trước có âm thanh ----------
if (!RENDER) {
  const btn = document.getElementById("play");
  const seek = document.getElementById("seek");
  const time = document.getElementById("time");
  const status = document.getElementById("status");
  let actx = null, buffers = null, sources = [], playing = false, startAt = 0, offset = 0;

  const fmt = (x) => x.toFixed(2).replace(".", ",");
  const now = () => (playing ? actx.currentTime - startAt : offset);

  async function prepare() {
    status.textContent = "Đang tạo nhạc nền & hiệu ứng…";
    actx = new AudioContext({ sampleRate: 48000 });
    const [music, sfx, voice] = await Promise.all([
      renderMusic(),
      renderSfx(),
      fetch("../assets/audio/narration.wav").then((r) => r.arrayBuffer()).then((b) => actx.decodeAudioData(b)),
    ]);
    buffers = { music, sfx, voice };
    status.textContent = "Giọng Adam + nhạc nền";
  }

  function stop() {
    sources.forEach((s) => { try { s.stop(); } catch {} });
    sources = [];
  }
  function play() {
    stop();
    if (offset >= DUR - 0.05) offset = 0;
    const gains = { voice: 1.0, music: 0.35, sfx: 0.45 };
    for (const [k, buf] of Object.entries(buffers)) {
      const s = actx.createBufferSource();
      s.buffer = buf;
      const g = actx.createGain();
      g.gain.value = gains[k];
      s.connect(g).connect(actx.destination);
      s.start(0, offset);
      sources.push(s);
    }
    startAt = actx.currentTime - offset;
    playing = true;
    btn.textContent = "❚❚ Dừng";
  }
  function pause() {
    offset = now();
    stop();
    playing = false;
    btn.textContent = "▶ Phát";
  }

  btn.addEventListener("click", async () => {
    if (!buffers) { btn.disabled = true; await prepare(); btn.disabled = false; }
    if (actx.state === "suspended") await actx.resume();
    playing ? pause() : play();
  });
  seek.addEventListener("input", () => {
    offset = Number(seek.value);
    if (playing) play();
  });

  function loop() {
    let t = now();
    if (t >= DUR) { pause(); offset = DUR - 1 / 30; t = offset; }
    renderFrame(ctx, t, Math.floor(t * 30));
    seek.value = String(t);
    time.textContent = `${fmt(t)} / ${fmt(DUR)} s`;
    requestAnimationFrame(loop);
  }
  ready.then(() => {
    btn.disabled = false;
    btn.textContent = "▶ Phát";
    requestAnimationFrame(loop);
  }).catch((e) => { status.textContent = "Lỗi: " + e.message; });
}
