/* Dòng thời gian, hàm render(T) và âm thanh tổng hợp bằng Web Audio. */
(() => {
const V = window.V;
const { seg } = V;

// ---------- dòng thời gian ----------
let acc = 0;
V.SCENES.forEach(s => { s.start = acc; acc += s.dur; });
V.TOTAL = acc;
V.P = 178;
V.sceneAt = T => V.SCENES.find(s => T < s.start + s.dur) || V.SCENES[V.SCENES.length - 1];
V.capAt = (T, P = V.P) => {
  const s = V.sceneAt(T), t = T - s.start;
  for (const [a, b, x] of s.caps) {
    if (t >= a - 0.25 && t <= b + 0.25) {
      return { text: typeof x === 'function' ? x(P) : x, a: Math.min(seg(t, a - 0.25, a + 0.05), 1 - seg(t, b - 0.05, b + 0.25)) };
    }
  }
  return null;
};
V.cues = (P = V.P) => {
  const out = [];
  V.SCENES.forEach(s => (s.sfx ? s.sfx(P) : []).forEach(([t, type, p]) => out.push({ t: s.start + t, type, p })));
  return out.sort((a, b) => a.t - b.t);
};

// ---------- vẽ một khung hình tại thời điểm T (giây) ----------
V.render = (ctx, T, o = {}) => {
  const P = o.P ?? V.P;
  T = Math.max(0, Math.min(V.TOTAL - 1e-3, T));
  ctx.setTransform(V.scale, 0, 0, V.scale, 0, 0);
  ctx.globalAlpha = 1;
  V.background(ctx);
  const s = V.sceneAt(T), t = T - s.start;
  ctx.save(); s.draw(ctx, t, P); ctx.restore();
  ctx.globalAlpha = 1;
  let f = 1;
  if (s.fadeIn !== false) f = Math.min(f, seg(t, 0, 0.5));
  if (s.fadeOut !== false) f = Math.min(f, 1 - seg(t, s.dur - 0.6, s.dur));
  if (f < 1) V.background(ctx, 1 - f);
  if (s.id !== 'mo-dau') {
    const ha = seg(t, 0.1, 0.5) * (1 - seg(t, s.dur - 0.4, s.dur)) * f;
    V.txt(ctx, s.name, 80, 86, 34, { w: 700, alpha: ha });
  }
  if (o.captions !== false) { const c = V.capAt(T, P); if (c) V.caption(ctx, c.text, c.a); }
};

// ---------- âm thanh ----------
function tone(ac, out, t, o) {
  const osc = ac.createOscillator(), g = ac.createGain();
  osc.type = o.type || 'sine';
  osc.frequency.setValueAtTime(o.f, t);
  if (o.f2) osc.frequency.exponentialRampToValueAtTime(o.f2, t + (o.glide || o.dur));
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(o.gain ?? 0.1, t + (o.attack ?? 0.006));
  g.gain.exponentialRampToValueAtTime(0.0001, t + o.dur);
  let node = osc;
  if (o.lp) { const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = o.lp; osc.connect(f); node = f; }
  node.connect(g); g.connect(out);
  osc.start(t); osc.stop(t + o.dur + 0.05);
}
const noiseBufs = new WeakMap();
function noise(ac, out, t, o) {
  let buf = noiseBufs.get(ac);
  if (!buf) {
    const n = ac.sampleRate; buf = ac.createBuffer(1, n, n);
    const d = buf.getChannelData(0); let s = 7;
    for (let i = 0; i < n; i++) { s = (s * 16807) % 2147483647; d[i] = (s / 2147483647) * 2 - 1; }
    noiseBufs.set(ac, buf);
  }
  const src = ac.createBufferSource(); src.buffer = buf;
  const bp = ac.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = o.q || 0.9;
  bp.frequency.setValueAtTime(o.f, t); bp.frequency.exponentialRampToValueAtTime(o.f2 || o.f, t + o.dur);
  const g = ac.createGain();
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(o.gain, t + o.dur * 0.4); g.gain.exponentialRampToValueAtTime(0.0001, t + o.dur);
  src.connect(bp); bp.connect(g); g.connect(out);
  src.start(t, 0.1); src.stop(t + o.dur + 0.05);
}
const SFX = (V.SFX = {
  pop: (ac, o, t, p = 1) => tone(ac, o, t, { f: 480 * p, f2: 820 * p, glide: 0.06, dur: 0.1, gain: 0.08 }),
  drip: (ac, o, t, p = 1) => tone(ac, o, t, { f: 620 * p, f2: 1500 * p, glide: 0.05, dur: 0.09, gain: 0.1 }),
  tick: (ac, o, t, p = 1) => tone(ac, o, t, { f: 1500 * p, dur: 0.045, gain: 0.04, type: 'triangle' }),
  green: (ac, o, t) => { tone(ac, o, t, { f: 784, dur: 0.5, gain: 0.08, type: 'triangle' }); tone(ac, o, t + 0.07, { f: 1175, dur: 0.6, gain: 0.07, type: 'triangle' }); },
  red: (ac, o, t) => tone(ac, o, t, { f: 220, f2: 174, dur: 0.42, gain: 0.13, type: 'square', lp: 900 }),
  gblip: (ac, o, t) => tone(ac, o, t, { f: 1047, dur: 0.22, gain: 0.06, type: 'triangle' }),
  rblip: (ac, o, t) => tone(ac, o, t, { f: 262, f2: 220, dur: 0.24, gain: 0.08, type: 'square', lp: 800 }),
  bonk: (ac, o, t) => tone(ac, o, t, { f: 200, f2: 110, dur: 0.3, gain: 0.15, type: 'triangle' }),
  whoosh: (ac, o, t) => noise(ac, o, t, { f: 500, f2: 2600, dur: 0.55, gain: 0.07, q: 0.7 }),
  swish: (ac, o, t) => noise(ac, o, t, { f: 1800, f2: 700, dur: 0.3, gain: 0.05, q: 1.2 }),
  chime: (ac, o, t) => [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => tone(ac, o, t + i * 0.075, { f, dur: 0.7, gain: 0.055, type: 'triangle' })),
  tada: (ac, o, t) => {
    [523.25, 659.25, 783.99, 1046.5, 1318.5].forEach((f, i) => tone(ac, o, t + i * 0.06, { f, dur: 1.2, gain: 0.055, type: 'triangle' }));
    tone(ac, o, t + 0.3, { f: 261.63, dur: 1.4, gain: 0.08 });
  }
});
V.makeBus = ac => {
  const comp = ac.createDynamicsCompressor();
  comp.threshold.value = -10; comp.knee.value = 6; comp.ratio.value = 8; comp.attack.value = 0.003; comp.release.value = 0.2;
  comp.connect(ac.destination);
  const g = ac.createGain(); g.gain.value = 3.2; g.connect(comp);
  return g;
};
V.schedule = (ac, bus, cues, fromT, rate, at) => {
  for (const c of cues) {
    if (c.t < fromT - 0.01) continue;
    const f = SFX[c.type]; if (f) f(ac, bus, at + (c.t - fromT) / rate, c.p);
  }
};
// kết xuất toàn bộ âm thanh ra WAV (base64) cho bản MP4
V.renderWav = async (P = V.P) => {
  const sr = 44100, len = Math.ceil((V.TOTAL + 0.5) * sr);
  const ac = new OfflineAudioContext(1, len, sr);
  V.schedule(ac, V.makeBus(ac), V.cues(P), 0, 1, 0.05);
  const d = (await ac.startRendering()).getChannelData(0);
  const n = d.length, dv = new DataView(new ArrayBuffer(44 + n * 2));
  const w = (o, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); dv.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
  dv.setUint32(24, sr, true); dv.setUint32(28, sr * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
  w(36, 'data'); dv.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) dv.setInt16(44 + i * 2, Math.max(-1, Math.min(1, d[i])) * 32767, true);
  const bytes = new Uint8Array(dv.buffer); let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
};
})();
