/* Trình phát: nút điều khiển, tua, chương, âm thanh và lời đọc, chọn lọ độc, và móc nối để xuất MP4. */
(() => {
const V = window.V;
const $ = id => document.getElementById(id);
const cv = $('cv'), ctx = cv.getContext('2d');
const qs = new URLSearchParams(location.search);
const EXPORT = qs.has('export');
let P = 178;
try { const s = localStorage.getItem('thu-doc-p'); if (s !== null && /^\d+$/.test(s) && +s < 256) P = +s; } catch (e) {}
if (qs.has('p')) P = Math.max(0, Math.min(255, parseInt(qs.get('p'), 10) || 0));
V.P = P;
V.build(P);

let T = 0, playing = false, rate = 1, last = 0, dirty = true, muted = false, poster = false;
let ac = null, bus = null, srcs = [], cues = V.cues(P), vcues = V.vcues(P);
const fmt = s => { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };

// ---------- kích thước canvas ----------
function fit() {
  if (EXPORT) { cv.width = V.W; cv.height = V.H; V.scale = 1; dirty = true; return; }
  const r = cv.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = Math.max(320, Math.min(2560, Math.round(r.width * dpr)));
  if (w !== cv.width) { cv.width = w; cv.height = Math.round(w * 9 / 16); V.scale = w / V.W; dirty = true; }
}
const ro = new ResizeObserver(fit);
ro.observe(cv);
fit();

// ---------- phụ đề HTML cho màn hình hẹp ----------
const capEl = $('cap');
let capText = null;
const esc = s => s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const richHTML = s => V.parseRich(s).map(r => (r.s ? `<b class="${r.s}">${esc(r.t)}</b>` : esc(r.t))).join('');
const narrow = () => !document.fullscreenElement && cv.getBoundingClientRect().width < 640;

// ---------- vẽ ----------
const seekEl = $('seek'), timeEl = $('time'), playBtn = $('play'), bigBtn = $('big'), playerEl = $('player');
function draw() {
  const nar = !EXPORT && narrow();
  playerEl.classList.toggle('narrow', nar);
  V.render(ctx, T, { P, captions: !nar });
  const c = V.capAt(T, P), txt = c && c.a > 0.2 ? c.text : '', sc0 = V.sceneAt(T);
  const key = txt || sc0.id;
  if (key !== capText) { capText = key; capEl.innerHTML = txt ? richHTML(txt) : `<span class="muted">${esc(sc0.name)}</span>`; }
  seekEl.value = T; seekEl.style.setProperty('--p', (T / V.TOTAL) * 100 + '%');
  timeEl.textContent = fmt(T) + ' / ' + fmt(V.TOTAL);
  const sc = V.sceneAt(T);
  document.querySelectorAll('#chapters button').forEach(b => b.setAttribute('aria-current', b.dataset.id === sc.id ? 'true' : 'false'));
}
function loop(now) {
  if (playing) {
    T += Math.min(0.1, (now - last) / 1000) * rate;
    if (T >= V.TOTAL) { T = V.TOTAL; pause(); }
    dirty = true;
  }
  last = now;
  if (dirty) { dirty = false; draw(); }
  requestAnimationFrame(loop);
}

// ---------- âm thanh ----------
// lời đọc: tải và giải mã các file mp3 mà lọ độc đang chọn cần đến
const vbufs = {}, vload = {};
function loadVoice() {
  if (!V.VOICE || !window.fetch) return Promise.resolve();
  const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  if (!OAC) return Promise.resolve();
  const need = [...new Set(vcues.map(c => c.f))];
  return Promise.all(need.map(f => vload[f] || (vload[f] = fetch(V.VOICE.files[f])
    .then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
    .then(ab => new Promise((ok, no) => { const p = new OAC(1, 1, 44100).decodeAudioData(ab, ok, no); if (p && p.then) p.then(ok, no); }))
    .then(b => { vbufs[f] = b; if (playing) startSound(); })
    .catch(() => {}))));
}
function stopSound() {
  srcs.forEach(x => { try { x.stop(); } catch (e) {} }); srcs = [];
  if (bus) { try { bus.out.disconnect(); } catch (e) {} bus = null; }
}
function startSound() {
  stopSound();
  if (muted || !ac) return;
  bus = V.makeBus(ac);
  const at = ac.currentTime + 0.03;
  V.schedule(ac, bus, cues, T, rate, at);
  srcs = V.scheduleVoice(ac, bus, vcues, vbufs, T, rate, at);
}
function play() {
  if (poster || T >= V.TOTAL - 0.05) T = 0; // khung hình đại diện ở giây 3,2 nhưng bấm phát thì xem từ đầu
  poster = false;
  try {
    if (navigator.audioSession) navigator.audioSession.type = 'playback'; // iPhone: vẫn có tiếng khi gạt nút im lặng
    if (!ac) { const A = window.AudioContext || window.webkitAudioContext; if (A) ac = new A(); }
    if (ac && ac.state === 'suspended') ac.resume().then(() => { if (playing) startSound(); }, () => {});
  } catch (e) { ac = null; }
  playing = true; last = performance.now();
  startSound();
  playBtn.setAttribute('aria-label', 'Tạm dừng'); playBtn.dataset.state = 'pause';
  bigBtn.hidden = true; dirty = true;
}
function pause() {
  playing = false; stopSound();
  playBtn.setAttribute('aria-label', 'Phát'); playBtn.dataset.state = 'play';
  dirty = true;
}
function seek(t) { poster = false; T = Math.max(0, Math.min(V.TOTAL, t)); if (playing) startSound(); dirty = true; }
V.player = { seek, play, pause, get t() { return T; }, get voice() { return Object.keys(vbufs); } };

// ---------- nút điều khiển ----------
playBtn.addEventListener('click', () => (playing ? pause() : play()));
bigBtn.addEventListener('click', play);
cv.addEventListener('click', () => (playing ? pause() : play()));
seekEl.addEventListener('input', () => seek(+seekEl.value));
$('speed').addEventListener('change', e => { rate = +e.target.value; if (playing) startSound(); });
const muteBtn = $('mute');
muteBtn.addEventListener('click', () => {
  muted = !muted; muteBtn.setAttribute('aria-pressed', String(muted));
  muteBtn.querySelector('span').textContent = muted ? 'Đã tắt tiếng' : 'Âm thanh';
  if (playing) startSound();
});
const fsBtn = $('fs'), screen = $('screen');
if (!document.fullscreenEnabled) fsBtn.hidden = true;
fsBtn.addEventListener('click', () => {
  const p = document.fullscreenElement ? document.exitFullscreen() : screen.requestFullscreen();
  if (p && p.catch) p.catch(() => {});
});
document.addEventListener('fullscreenchange', () => { fit(); dirty = true; });
document.addEventListener('keydown', e => {
  if (e.target.closest('input, select, textarea')) return;
  if (e.key === ' ' || e.key === 'k') { e.preventDefault(); playing ? pause() : play(); }
  else if (e.key === 'ArrowRight') { e.preventDefault(); seek(T + 5); }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); seek(T - 5); }
  else if (e.key === 'f' && !fsBtn.hidden) fsBtn.click();
  else if (e.key === 'm') muteBtn.click();
});

// ---------- chương ----------
// độ dài từng cảnh phụ thuộc lời đọc, nên dựng lại khi đổi lọ độc
const chapters = $('chapters'), marks = $('marks');
function layout() {
  seekEl.max = V.TOTAL;
  chapters.innerHTML = V.SCENES.map(s => `<li><button type="button" data-id="${s.id}" data-t="${s.start}"><span>${esc(s.name)}</span><span class="t">${fmt(s.start)}</span></button></li>`).join('');
  marks.innerHTML = V.SCENES.slice(1).map(s => `<i style="left:${(s.start / V.TOTAL) * 100}%"></i>`).join('');
}
layout();
chapters.addEventListener('click', e => { const b = e.target.closest('button'); if (b) { seek(+b.dataset.t + 0.01); if (!playing) play(); } });

// ---------- tự chọn lọ độc ----------
const pIn = $('p'), padsEl = $('pads'), sumEl = $('sum'), binEl = $('bin');
function showP() {
  pIn.value = P;
  padsEl.innerHTML = V.VAL.map((v, k) => { const on = V.bit(P, k); return `<div class="pad ${on ? 'r' : 'g'}"><b>${on}</b><small>${v}</small></div>`; }).join('');
  const tr = V.VAL.filter((_, k) => V.bit(P, k));
  sumEl.innerHTML = tr.length
    ? `Que đỏ: <b class="r">${tr.join(', ')}</b>. Cộng lại: ${tr.join(' + ')} = <b class="y">${P}</b>.`
    : `Không que nào đỏ, tổng bằng 0: lọ độc là <b class="y">lọ số 0</b>.`;
  binEl.textContent = `Mã nhị phân của lọ ${P}: ${V.code(P)}. Đọc từ trái sang phải, đỏ là 1, xanh là 0.`;
}
function setP(n) {
  P = Math.max(0, Math.min(255, n | 0)); V.P = P; V.build(P); cues = V.cues(P); vcues = V.vcues(P);
  T = Math.min(T, V.TOTAL); layout(); loadVoice();
  try { localStorage.setItem('thu-doc-p', String(P)); } catch (e) {}
  showP(); if (playing) startSound(); dirty = true;
}
pIn.addEventListener('change', () => setP(parseInt(pIn.value, 10) || 0));
$('rand').addEventListener('click', () => { let n; do { n = Math.floor(Math.random() * 256); } while (n === P); setP(n); });
$('goto').addEventListener('click', () => { const s = V.SCENES.find(x => x.id === 'doc-ket-qua'); seek(s.start + 0.01); play(); screen.scrollIntoView({ behavior: 'smooth', block: 'center' }); });
showP();

// ---------- khởi động: chờ font rồi vẽ ----------
const ready = Promise.race([
  Promise.all(['500', '600', '700', '800'].map(w => document.fonts.load(`${w} 40px "Be Vietnam Pro"`, 'Lọ độc ạ 0123'))).then(() => document.fonts.ready),
  new Promise(r => setTimeout(r, 2500))
]).catch(() => {});
const voiceReady = ready.then(loadVoice);
ready.then(() => {
  T = EXPORT ? 0 : 3.2; poster = !EXPORT; dirty = true;
  if (!EXPORT) requestAnimationFrame(loop);
});

// ---------- dùng khi xuất MP4 (render.mjs) ----------
window.__video = {
  ready, fps: 30, get total() { return V.TOTAL; },
  frame(t) { V.render(ctx, t, { P, captions: true }); return cv.toDataURL('image/png'); },
  wav() { return voiceReady.then(() => V.renderWav(P, vbufs)); }
};
})();
