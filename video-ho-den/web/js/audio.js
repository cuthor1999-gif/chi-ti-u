// Nhạc nền + hiệu ứng âm thanh, tổng hợp hoàn toàn bằng Web Audio (OfflineAudioContext).
// Mọi hiệu ứng được đặt theo các mốc C (cues.js) — tức là theo lời đọc thật của giọng Adam.
// Nhạc và hiệu ứng xuất thành 2 file riêng để bước trộn (ffmpeg) tự "nén nhường" (ducking)
// khi giọng đọc vang lên, giữ lời thuyết minh luôn rõ ràng.
import { C, S } from "./cues.js";
import { mulberry32 } from "./util.js";

export const SR = 48000;
export const DUR = 30;

const NOTE = { C: 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, F: 5, "F#": 6, Gb: 6, G: 7, "G#": 8, Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11 };
const hz = (n) => {
  const m = n.match(/^([A-G][b#]?)(-?\d)$/);
  const midi = (Number(m[2]) + 1) * 12 + NOTE[m[1]];
  return 440 * Math.pow(2, (midi - 69) / 12);
};

function impulse(ctx, sec, decay, seed = 3) {
  const r = mulberry32(seed);
  const len = Math.floor(sec * ctx.sampleRate);
  const buf = ctx.createBuffer(2, len, ctx.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    for (let i = 0; i < len; i++) d[i] = (r() * 2 - 1) * Math.pow(1 - i / len, decay);
  }
  return buf;
}

function noise(ctx, sec, seed = 1) {
  const r = mulberry32(seed);
  const len = Math.floor(sec * ctx.sampleRate);
  const buf = ctx.createBuffer(1, len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = r() * 2 - 1;
  return buf;
}

function env(g, t0, a, peak, hold, rel, base = 0) {
  g.gain.setValueAtTime(base, Math.max(0, t0));
  g.gain.linearRampToValueAtTime(peak, t0 + a);
  g.gain.setValueAtTime(peak, t0 + a + hold);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + a + hold + rel);
}

// =====================================================================
// NHẠC NỀN
// =====================================================================
export async function renderMusic() {
  const ctx = new OfflineAudioContext(2, SR * DUR, SR);
  const master = ctx.createGain();
  master.gain.setValueAtTime(0, 0);
  master.gain.linearRampToValueAtTime(0.85, 0.35);
  master.gain.setValueAtTime(0.85, 28.9);
  master.gain.linearRampToValueAtTime(0.0, 30);
  master.connect(ctx.destination);
  const rev = ctx.createConvolver();
  rev.buffer = impulse(ctx, 5, 2.4, 9);
  const revOut = ctx.createGain(); revOut.gain.value = 0.6;
  rev.connect(revOut).connect(master);
  const bus = ctx.createGain(); bus.gain.value = 0.7;
  bus.connect(master); bus.connect(rev);

  // ---- tiến trình hợp âm (Rê thứ — bí ẩn, khám phá)
  const mid = (S.stretch.start + S.stretch.end) / 2;
  const chords = [
    { t: 0, n: ["D2", "A2", "D3", "F3", "A3", "E4"] }, // Dm(add9)
    { t: S.gravity.start, n: ["Bb1", "F2", "D3", "F3", "A3", "C4"] }, // B♭maj9
    { t: S.stretch.start, n: ["G1", "D2", "Bb2", "D3", "F3", "A3"] }, // Gm9
    { t: mid, n: ["Eb2", "Bb2", "G3", "Bb3", "D4"] }, // E♭maj7
    { t: S.horizon.start, n: ["A1", "E2", "A2", "D3", "E3", "G3"] }, // A7sus4 (căng thẳng)
    { t: S.ending.start, n: ["D2", "A2", "F3", "A3", "C4", "E4"] }, // Dm9
    { t: C.back, n: ["Bb1", "F2", "D3", "F3", "A3", "E4"] }, // B♭maj9#11 — mở rộng
    { t: C.endTitle + 1.3, n: ["D2", "A2", "D3", "A3", "E4", "F4"] }, // Dm(add9) kết
  ];
  chords.forEach((ch, i) => {
    const t0 = Math.max(0, ch.t - 0.25);
    const t1 = i + 1 < chords.length ? chords[i + 1].t + 0.6 : DUR + 1;
    ch.n.forEach((nn, k) => {
      const f = hz(nn);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0, t0);
      g.gain.linearRampToValueAtTime(0.05 / Math.sqrt(ch.n.length) * (f < 100 ? 1.3 : 1), t0 + 1.1);
      g.gain.setValueAtTime(0.05 / Math.sqrt(ch.n.length) * (f < 100 ? 1.3 : 1), Math.max(t0 + 1.1, t1 - 0.9));
      g.gain.linearRampToValueAtTime(0, t1 + 0.9);
      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass"; lp.Q.value = 0.8;
      lp.frequency.setValueAtTime(500 + f * 1.5, t0);
      lp.frequency.linearRampToValueAtTime(1100 + f * 2, (t0 + t1) / 2);
      lp.frequency.linearRampToValueAtTime(600 + f * 1.5, t1 + 0.9);
      const pan = ctx.createStereoPanner();
      pan.pan.value = ((k % 2) * 2 - 1) * (0.25 + 0.1 * k);
      g.connect(lp).connect(pan).connect(bus);
      for (const det of [-7, 6]) {
        const o = ctx.createOscillator();
        o.type = f < 120 ? "triangle" : "sawtooth";
        o.frequency.value = f;
        o.detune.value = det;
        o.connect(g);
        o.start(t0); o.stop(t1 + 1);
      }
    });
  });

  // ---- nốt Rê trầm giữ suốt (pedal)
  for (const [f, amp] of [[hz("D1"), 0.11], [hz("D2"), 0.05]]) {
    const o = ctx.createOscillator(); o.type = "sine"; o.frequency.value = f;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(amp, 1.5);
    g.gain.setValueAtTime(amp, 29); g.gain.linearRampToValueAtTime(0, 30);
    const trem = ctx.createOscillator(); trem.frequency.value = 0.15;
    const tg = ctx.createGain(); tg.gain.value = amp * 0.3;
    trem.connect(tg).connect(g.gain);
    o.connect(g).connect(master);
    o.start(0); trem.start(0); o.stop(DUR); trem.stop(DUR);
  }

  // ---- arpeggio lấp lánh (cảm giác khám phá)
  const dly = ctx.createDelay(1); dly.delayTime.value = 0.375;
  const fb = ctx.createGain(); fb.gain.value = 0.38;
  const dOut = ctx.createGain(); dOut.gain.value = 0.5;
  dly.connect(fb).connect(dly); dly.connect(dOut).connect(bus);
  const arpBus = ctx.createGain(); arpBus.gain.value = 1;
  arpBus.connect(bus); arpBus.connect(dly);
  const rnd = mulberry32(21);
  const chordAt = (t) => { let c = chords[0]; for (const ch of chords) if (ch.t <= t + 0.01) c = ch; return c; };
  const pluck = (t, f, amp, type = "triangle", dec = 0.9) => {
    const o = ctx.createOscillator(); o.type = type; o.frequency.value = f;
    const g = ctx.createGain(); env(g, t, 0.006, amp, 0, dec);
    const p = ctx.createStereoPanner(); p.pan.value = rnd() * 1.4 - 0.7;
    o.connect(g).connect(p).connect(arpBus); o.start(t); o.stop(t + dec + 0.1);
  };
  for (let t = 0.6; t < 29.2; ) {
    const inHorizon = t > S.horizon.start && t < S.ending.start;
    const step = t < S.gravity.start ? 0.375 : t < S.stretch.start ? 0.25 : t < S.horizon.start ? 0.375 : inHorizon ? 0.75 : t < C.back ? 0.5 : 0.1875;
    const ch = chordAt(t).n;
    const upper = ch.slice(2);
    let f = hz(upper[Math.floor(rnd() * upper.length)]) * (rnd() < 0.55 ? 2 : 4);
    if (t > C.back) f = hz(upper[Math.floor(((t - C.back) / step) % upper.length)]) * 4; // đi lên ở kết
    const amp = inHorizon ? 0.018 : t > C.back ? 0.03 : 0.028;
    if (rnd() < 0.82) pluck(t, f, amp, rnd() < 0.5 ? "triangle" : "sine", inHorizon ? 1.4 : 0.9);
    t += step;
  }

  // ---- nhịp tim căng thẳng ở chân trời sự kiện
  for (let t = S.horizon.start + 0.2; t < S.ending.start - 0.1; t += 0.86) {
    for (const [dt, a] of [[0, 0.32], [0.22, 0.2]]) {
      const o = ctx.createOscillator(); o.type = "sine";
      o.frequency.setValueAtTime(75, t + dt); o.frequency.exponentialRampToValueAtTime(38, t + dt + 0.22);
      const g = ctx.createGain(); env(g, t + dt, 0.004, a, 0, 0.32);
      o.connect(g).connect(master); o.start(t + dt); o.stop(t + dt + 0.4);
    }
  }
  return ctx.startRendering();
}

// =====================================================================
// HIỆU ỨNG ÂM THANH
// =====================================================================
export async function renderSfx() {
  const ctx = new OfflineAudioContext(2, SR * DUR, SR);
  const master = ctx.createGain(); master.gain.value = 0.9;
  master.connect(ctx.destination);
  const rev = ctx.createConvolver(); rev.buffer = impulse(ctx, 3.5, 3, 5);
  const revOut = ctx.createGain(); revOut.gain.value = 0.45;
  rev.connect(revOut).connect(master);
  const bus = ctx.createGain(); bus.connect(master); bus.connect(rev);
  const WN = noise(ctx, 4, 2);

  const whoosh = (t0, dur, f0, f1, amp, pan0 = -0.6, pan1 = 0.6) => {
    const s = ctx.createBufferSource(); s.buffer = WN; s.loop = true;
    const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.Q.value = 1.3;
    bp.frequency.setValueAtTime(f0, t0); bp.frequency.exponentialRampToValueAtTime(f1, t0 + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(amp, t0 + dur * 0.62);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    const p = ctx.createStereoPanner();
    p.pan.setValueAtTime(pan0, t0); p.pan.linearRampToValueAtTime(pan1, t0 + dur);
    s.connect(bp).connect(g).connect(p).connect(bus);
    s.start(t0); s.stop(t0 + dur + 0.05);
  };
  const boom = (t0, amp, f0 = 62, f1 = 26, dec = 2.4) => {
    const o = ctx.createOscillator(); o.type = "sine";
    o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(f1, t0 + dec * 0.8);
    const g = ctx.createGain(); env(g, t0, 0.01, amp, 0.05, dec);
    o.connect(g).connect(master); o.start(t0); o.stop(t0 + dec + 0.2);
    const s = ctx.createBufferSource(); s.buffer = WN;
    const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 260;
    const g2 = ctx.createGain(); env(g2, t0, 0.005, amp * 0.6, 0, 0.9);
    s.connect(lp).connect(g2).connect(bus); s.start(t0); s.stop(t0 + 1.2);
  };
  const tone = (t0, dur, f0, f1, amp, type = "sine", toRev = true) => {
    const o = ctx.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(f1, t0 + dur);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(amp, t0 + Math.min(0.05, dur * 0.3));
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g).connect(toRev ? bus : master); o.start(t0); o.stop(t0 + dur + 0.05);
  };
  const blip = (t0, f, amp = 0.08) => { tone(t0, 0.16, f, f * 1.25, amp); tone(t0 + 0.07, 0.14, f * 1.5, f * 1.6, amp * 0.5); };
  const sparkle = (t0, n, amp, seed) => {
    const r = mulberry32(seed);
    for (let i = 0; i < n; i++) tone(t0 + r() * 0.8, 0.5 + r() * 0.5, 2200 + r() * 3200, 2600 + r() * 3000, amp * (0.5 + r() * 0.5));
  };
  const riser = (t0, dur, amp) => {
    whoosh(t0, dur, 180, 5200, amp, -0.3, 0.3);
    tone(t0, dur, 90, 420, amp * 0.5, "sawtooth");
  };
  const rumble = (t0, t1, amp) => {
    const s = ctx.createBufferSource(); s.buffer = WN; s.loop = true;
    const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 90; lp.Q.value = 2;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(amp, t1 - 0.4); g.gain.exponentialRampToValueAtTime(0.0001, t1);
    s.connect(lp).connect(g).connect(master); s.start(t0); s.stop(t1 + 0.1);
  };

  // nền "không khí" vũ trụ rất nhỏ
  {
    const s = ctx.createBufferSource(); s.buffer = WN; s.loop = true;
    const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.frequency.value = 420; bp.Q.value = 0.6;
    const g = ctx.createGain(); g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(0.025, 1); g.gain.setValueAtTime(0.025, 29); g.gain.linearRampToValueAtTime(0, 30);
    s.connect(bp).connect(g).connect(master); s.start(0); s.stop(DUR);
  }

  // Cảnh 1
  whoosh(C.zoomOutA, C.reveal - C.zoomOutA + 0.15, 300, 3800, 0.22);
  boom(C.reveal, 0.55);
  tone(C.pull - 0.05, 0.8, 110, 48, 0.18, "sine", false); // giật mạnh vì lực hút
  whoosh(C.pull, 1.0, 1800, 250, 0.1, 0.5, -0.2);
  // Cảnh 2
  rumble(S.gravity.start - 0.4, C.scanA + 0.3, 0.22);
  whoosh(S.gravity.start + 1.3, 1.6, 400, 2600, 0.12);
  tone(C.gridIn, 1.6, 220, 160, 0.05, "triangle"); // không gian uốn cong
  tone(C.gridIn + 0.05, 1.6, 330, 236, 0.035, "triangle");
  whoosh(C.raysIn, 1.1, 3000, 9000, 0.07, -0.8, 0.8); // ánh sáng lướt qua
  tone(C.warp, 1.2, 140, 70, 0.07, "sine", false);
  // Chuyển 2 → 3: vạch quét
  tone(C.scanA, 0.65, 300, 2400, 0.045, "sine");
  whoosh(C.scanA, 0.7, 600, 5000, 0.09, 0, 0);
  // Cảnh 3: sơ đồ
  blip(C.arrows, 880, 0.07);
  blip(C.arrows + 0.35, 660, 0.08);
  blip(C.arrows + 0.75, 990, 0.05);
  tone(C.stretch1, 1.35, 180, 520, 0.045, "triangle"); // âm "kéo giãn"
  tone(C.stretch1 + 0.02, 1.35, 182, 528, 0.03, "sawtooth");
  blip(C.squeeze, 520, 0.05);
  tone(C.noodle - 0.1, 1.2, 420, 760, 0.035, "triangle");
  sparkle(C.term, 9, 0.03, 4);
  // Chuyển 3 → 4: zoom xuyên
  whoosh(C.zoomA - 0.2, 0.95, 250, 4200, 0.24, -0.2, 0.2);
  boom(C.zoomB, 0.42, 55, 24, 2.6);
  // Cảnh 4
  tone(C.horizonRing, 1.4, 523, 530, 0.035); tone(C.horizonRing + 0.05, 1.4, 784, 790, 0.025);
  riser(C.boundary - 0.3, C.cross - C.boundary + 0.3, 0.08);
  boom(C.cross, 0.6, 70, 22, 3.0);
  whoosh(C.capture, 0.9, 4200, 200, 0.12, 0.6, -0.6); // ánh sáng bị hút ngược vào
  whoosh(C.capture + 1.0, 0.9, 4000, 180, 0.08, -0.6, 0.6);
  tone(C.darkA, 1.2, 98, 49, 0.12, "sine", false);
  // Cảnh 5
  whoosh(C.split - 0.1, 0.6, 800, 6000, 0.12, 0, 0);
  tone(C.split, 0.5, 900, 3200, 0.03, "sine");
  tone(C.fade, 2.0, 880, 220, 0.04, "sine"); // "dịch chuyển đỏ": âm trượt xuống
  tone(C.fade + 0.02, 2.0, 1320, 330, 0.02, "triangle");
  boom(C.cross2, 0.25, 50, 25, 1.4);
  whoosh(C.merge, 0.7, 500, 3000, 0.12, 0.6, 0);
  whoosh(C.merge + 0.4, C.back - C.merge - 0.4, 5000, 120, 0.16, 0, 0); // lặn vào bóng tối
  boom(C.back, 0.75, 60, 22, 3.2);
  whoosh(C.back, 1.3, 7000, 300, 0.12, 0, 0);
  sparkle(C.back + 0.15, 14, 0.035, 8);
  sparkle(C.endTitle + 0.1, 10, 0.03, 12);

  return ctx.startRendering();
}

// =====================================================================
// Mã hoá WAV 16-bit
// =====================================================================
export function encodeWav(buffer) {
  const ch = buffer.numberOfChannels, len = buffer.length, sr = buffer.sampleRate;
  const out = new DataView(new ArrayBuffer(44 + len * ch * 2));
  const w = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); out.setUint32(4, 36 + len * ch * 2, true); w(8, "WAVE");
  w(12, "fmt "); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, ch, true);
  out.setUint32(24, sr, true); out.setUint32(28, sr * ch * 2, true); out.setUint16(32, ch * 2, true); out.setUint16(34, 16, true);
  w(36, "data"); out.setUint32(40, len * ch * 2, true);
  const data = [...Array(ch)].map((_, i) => buffer.getChannelData(i));
  let o = 44;
  for (let i = 0; i < len; i++) for (let c = 0; c < ch; c++) {
    const v = Math.max(-1, Math.min(1, data[c][i]));
    out.setInt16(o, v < 0 ? v * 32768 : v * 32767, true); o += 2;
  }
  return out.buffer;
}
