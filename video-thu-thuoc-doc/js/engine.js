/* Dòng thời gian (kéo giãn theo lời đọc), hàm render(T), âm thanh tổng hợp bằng Web Audio và giọng đọc. */
(() => {
const V = window.V;
const { seg } = V;

// ---------- dòng thời gian ----------
// Mỗi phụ đề: [bắt đầu, kết thúc, chữ (có thể là hàm của P, hoặc null nếu chỉ có lời đọc), lời đọc?].
// Lời đọc mặc định là đoạn "<id cảnh>/<số thứ tự>" trong V.VOICE; cũng có thể là hàm của P trả về
// tên một đoạn hoặc danh sách đoạn để ghép (số = khoảng lặng, tính bằng giây).
// Khi lời đọc dài hơn khoảng thời gian dành cho nó, phần hình của đoạn đó được kéo giãn đều.
const LEAD = 0.15, GAP = 0.45, TAIL = 0.9, DUCK = 0.4;
V.voiceLine = spec => {
  const items = []; let t = 0;
  for (const p of Array.isArray(spec) ? spec : [spec]) {
    if (typeof p === 'number') { t += p; continue; }
    const c = V.VOICE && V.VOICE.clips[p];
    if (!c) return null; // thiếu một đoạn thì bỏ cả câu
    items.push({ f: c[0], o: c[1], d: c[2], at: t }); t += c[2];
  }
  return items.length ? { items, dur: t } : null;
};
const lineFor = (s, c, i, P) => {
  let v = c.length > 3 ? c[3] : `${s.id}/${i}`;
  if (typeof v === 'function') v = v(P);
  return v == null ? null : V.voiceLine(v);
};
// nội suy tuyến tính theo các điểm neo [thời gian gốc, thời gian mới]
const interp = (kn, x, from, to) => {
  for (let i = 1; i < kn.length; i++) {
    const p = kn[i - 1], q = kn[i];
    if (x <= q[from] || i === kn.length - 1) {
      const span = q[from] - p[from];
      return span > 1e-9 ? p[to] + ((x - p[from]) * (q[to] - p[to])) / span : q[to];
    }
  }
  return x;
};
V.build = (P = V.P) => {
  let acc = 0;
  const vc = [];
  V.SCENES.forEach(s => {
    if (s.dur0 === undefined) s.dur0 = s.dur;
    const n = s.caps.length, lines = s.caps.map((c, i) => lineFor(s, c, i, P));
    const kn = [[0, 0]];
    let shift = 0;
    s.caps.forEach((c, i) => {
      const a = c[0], next = i + 1 < n ? s.caps[i + 1][0] : s.dur0;
      kn.push([a, a + shift]);
      if (lines[i]) shift += Math.max(0, LEAD + lines[i].dur + (i + 1 < n ? GAP : TAIL) - (next - a));
    });
    kn.push([s.dur0, s.dur0 + shift]);
    s.warp = t => interp(kn, t, 1, 0); // thời gian mới → thời gian gốc của hình
    s.inv = t => interp(kn, t, 0, 1); // thời gian gốc → thời gian mới
    s.start = acc; s.dur = s.dur0 + shift; acc += s.dur;
    s.capN = s.caps.map((c, i) => {
      const a = s.inv(c[0]), next = i + 1 < n ? s.inv(s.caps[i + 1][0]) : s.dur;
      let b = s.inv(c[1]);
      if (lines[i]) b = Math.max(b, a + LEAD + lines[i].dur + 0.35);
      return [a, Math.min(b, next - 0.2), c[2]];
    });
    lines.forEach((L, i) => L && L.items.forEach(it => vc.push({ t: s.start + s.capN[i][0] + LEAD + it.at, f: it.f, o: it.o, d: it.d })));
  });
  V.TOTAL = acc; V.builtP = P; V._vc = vc.sort((a, b) => a.t - b.t);
};
const ensure = P => { if (V.builtP !== P) V.build(P); };
V.P = 178;
V.build(V.P);
V.sceneAt = T => V.SCENES.find(s => T < s.start + s.dur) || V.SCENES[V.SCENES.length - 1];
V.capAt = (T, P = V.P) => {
  ensure(P);
  const s = V.sceneAt(T), t = T - s.start;
  for (const [a, b, x] of s.capN) {
    if (x != null && t >= a - 0.1 && t <= b + 0.1) {
      return { text: typeof x === 'function' ? x(P) : x, a: Math.min(seg(t, a - 0.1, a + 0.1), 1 - seg(t, b - 0.1, b + 0.1)) };
    }
  }
  return null;
};
V.cues = (P = V.P) => {
  ensure(P);
  const out = [];
  V.SCENES.forEach(s => (s.sfx ? s.sfx(P) : []).forEach(([t, type, p]) => out.push({ t: s.start + s.inv(t), type, p })));
  return out.sort((a, b) => a.t - b.t);
};
V.vcues = (P = V.P) => { ensure(P); return V._vc; };

// ---------- vẽ một khung hình tại thời điểm T (giây) ----------
V.render = (ctx, T, o = {}) => {
  const P = o.P ?? V.P;
  ensure(P);
  T = Math.max(0, Math.min(V.TOTAL - 1e-3, T));
  ctx.setTransform(V.scale, 0, 0, V.scale, 0, 0);
  ctx.globalAlpha = 1;
  V.background(ctx);
  const s = V.sceneAt(T), t = T - s.start;
  ctx.save(); s.draw(ctx, s.warp(t), P); ctx.restore();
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
// bus.voice: giọng đọc; bus (chính nó): hiệu ứng, đi qua nén rồi bị hạ nhỏ (duck) khi có lời đọc
V.makeBus = ac => {
  const out = ac.createDynamicsCompressor(); // chặn đỉnh cho cả bản phối
  out.threshold.value = -5; out.knee.value = 2; out.ratio.value = 12; out.attack.value = 0.002; out.release.value = 0.12;
  const trim = ac.createGain(); trim.gain.value = 0.9; out.connect(trim); trim.connect(ac.destination);
  const comp = ac.createDynamicsCompressor();
  comp.threshold.value = -10; comp.knee.value = 6; comp.ratio.value = 8; comp.attack.value = 0.003; comp.release.value = 0.2;
  const duck = ac.createGain(); comp.connect(duck); duck.connect(out);
  const g = ac.createGain(); g.gain.value = 3.2; g.connect(comp);
  const voice = ac.createGain(); voice.gain.value = 1.2; voice.connect(out);
  g.duck = duck; g.voice = voice; g.out = trim;
  return g;
};
V.schedule = (ac, bus, cues, fromT, rate, at) => {
  for (const c of cues) {
    if (c.t < fromT - 0.01) continue;
    const f = SFX[c.type]; if (f) f(ac, bus, at + (c.t - fromT) / rate, c.p);
  }
};
// lời đọc: bufs = { tên file: AudioBuffer }; trả về các nguồn đã hẹn giờ
V.scheduleVoice = (ac, bus, vc, bufs, fromT, rate, at) => {
  const srcs = [], spans = [];
  for (const c of vc) {
    const buf = bufs[c.f];
    if (!buf || c.t + c.d <= fromT) continue;
    const skip = Math.max(0, fromT - c.t), when = at + Math.max(0, c.t - fromT) / rate;
    const src = ac.createBufferSource();
    src.buffer = buf; src.playbackRate.value = rate; src.connect(bus.voice);
    src.start(when, c.o + skip, c.d - skip);
    srcs.push(src);
    const end = when + (c.d - skip) / rate, last = spans[spans.length - 1];
    if (last && when - last[1] < 0.6) last[1] = end; else spans.push([when, end]);
  }
  const g = bus.duck.gain;
  spans.forEach(([a, b]) => { g.setTargetAtTime(DUCK, Math.max(at, a - 0.1), 0.04); g.setTargetAtTime(1, b + 0.05, 0.15); });
  return srcs;
};
// kết xuất toàn bộ âm thanh (hiệu ứng + lời đọc) ra WAV (base64) cho bản MP4
V.renderWav = async (P = V.P, bufs = {}) => {
  ensure(P);
  const sr = 44100, len = Math.ceil((V.TOTAL + 0.5) * sr);
  const ac = new OfflineAudioContext(1, len, sr), bus = V.makeBus(ac);
  V.schedule(ac, bus, V.cues(P), 0, 1, 0);
  V.scheduleVoice(ac, bus, V.vcues(P), bufs, 0, 1, 0);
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
