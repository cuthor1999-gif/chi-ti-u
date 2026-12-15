// Nhạc nền + hiệu ứng âm thanh, tổng hợp hoàn toàn bằng Web Audio (OfflineAudioContext).
// Video: sao neutron. Nhịp "tích" của sao xung và tiếng "chirp" sóng hấp dẫn lấy từ chính mô phỏng trong cues.js.
// Mọi hiệu ứng được đặt theo các mốc C (cues.js) — tức là theo lời đọc thật của giọng Adam.
// Nhạc và hiệu ứng xuất thành 2 file riêng để bước trộn (ffmpeg) tự "nén nhường" (ducking)
// khi giọng đọc vang lên, giữ lời thuyết minh luôn rõ ràng.
import { C, S, PULSES, binary, BIN } from "./cues.js";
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
// NHẠC NỀN — Rê thứ bí ẩn → Rê trưởng rực rỡ khi vàng ra đời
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

  const chords = [
    { t: 0, n: ["D2", "A2", "D3", "F3", "A3", "E4"] }, // Dm(add9) — sao khổng lồ sắp chết
    { t: C.boom, n: ["Bb1", "F2", "D3", "F3", "A3", "D4"] }, // B♭maj7 — vụ nổ
    { t: S.size.start, n: ["F2", "C3", "F3", "A3", "C4", "G4"] }, // F(add9) — ngạc nhiên
    { t: S.density.start, n: ["G1", "D2", "Bb2", "D3", "F3", "A3"] }, // Gm9 — sơ đồ
    { t: C.cube, n: ["Eb2", "Bb2", "G3", "Bb3", "D4"] }, // E♭maj7
    { t: S.pulsar.start, n: ["A1", "E2", "G3", "C4", "E4"] }, // Am7 — hải đăng
    { t: C.field, n: ["Bb1", "F2", "D3", "F3", "C4"] }, // B♭(add9) — từ trường
    { t: S.gold.start, n: ["A1", "E2", "A2", "D3", "E3", "G3"] }, // A7sus4 — căng thẳng trước va chạm
    { t: C.merge, n: ["D2", "A2", "D3", "F#3", "A3", "E4"] }, // D(add9) — vàng ra đời
    { t: C.ringA, n: ["G1", "D2", "B2", "D3", "F#3", "A3"] }, // Gmaj9
    { t: C.endTitle + 0.6, n: ["D2", "A2", "D3", "F#3", "A3", "D4", "F#4"] }, // D trưởng — kết
  ];
  chords.forEach((ch, i) => {
    const t0 = Math.max(0, ch.t - 0.25);
    const t1 = i + 1 < chords.length ? chords[i + 1].t + 0.6 : DUR + 1;
    ch.n.forEach((nn, k) => {
      const f = hz(nn);
      const lvl = 0.05 / Math.sqrt(ch.n.length) * (f < 100 ? 1.3 : 1);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0, t0);
      g.gain.linearRampToValueAtTime(lvl, t0 + Math.min(1.1, Math.max(0.3, (t1 - t0) * 0.4)));
      g.gain.setValueAtTime(lvl, Math.max(t0 + 1.1, t1 - 0.9));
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

  // ---- arpeggio lấp lánh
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
    const quiet = (t > C.boom - 0.1 && t < C.boom + 0.8) || (t > C.merge - 0.1 && t < C.merge + 0.6);
    const step = t < C.boom ? 0.375 : t < S.density.start ? 0.25 : t < S.pulsar.start ? 0.25 : t < C.spinUp ? 0.375 : t < S.gold.start ? 0.1875 : t < C.merge ? 0.25 : t < C.ringA ? 0.25 : 0.1875;
    const ch = chordAt(t).n;
    const upper = ch.slice(2);
    let f = hz(upper[Math.floor(rnd() * upper.length)]) * (rnd() < 0.55 ? 2 : 4);
    if (t > C.ringA) f = hz(upper[Math.floor(((t - C.ringA) / step) % upper.length)]) * 4; // đi lên ở kết
    const amp = t > C.ringA ? 0.03 : 0.026;
    if (!quiet && rnd() < 0.82) pluck(t, f, amp, rnd() < 0.5 ? "triangle" : "sine", 0.9);
    t += step;
  }

  // ---- trống trầm nhẹ giữ nhịp ở cảnh sao xung & trước va chạm
  for (let t = C.beacon; t < C.merge - 0.1; t += 0.75) {
    const o = ctx.createOscillator(); o.type = "sine";
    o.frequency.setValueAtTime(80, t); o.frequency.exponentialRampToValueAtTime(40, t + 0.2);
    const g = ctx.createGain(); env(g, t, 0.004, t > S.gold.start ? 0.26 : 0.18, 0, 0.3);
    o.connect(g).connect(master); o.start(t); o.stop(t + 0.4);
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
  const sparkle = (t0, n, amp, seed, spread = 0.8) => {
    const r = mulberry32(seed);
    for (let i = 0; i < n; i++) tone(t0 + r() * spread, 0.5 + r() * 0.5, 2200 + r() * 3200, 2600 + r() * 3000, amp * (0.5 + r() * 0.5));
  };
  const bell = (t0, f, amp, dec = 1.6) => { // chuông kim loại: các hoạ âm không điều hoà
    for (const [m, a] of [[1, 1], [2.76, 0.5], [5.4, 0.28], [8.93, 0.12]]) {
      const o = ctx.createOscillator(); o.type = "sine"; o.frequency.value = f * m;
      const g = ctx.createGain(); env(g, t0, 0.003, amp * a, 0, dec / Math.sqrt(m));
      o.connect(g).connect(bus); o.start(t0); o.stop(t0 + dec + 0.1);
    }
  };
  const click = (t0, amp, f = 3200) => {
    const s = ctx.createBufferSource(); s.buffer = WN;
    const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.frequency.value = f; bp.Q.value = 3;
    const g = ctx.createGain(); env(g, t0, 0.001, amp, 0, 0.05);
    s.connect(bp).connect(g).connect(bus); s.start(t0, (t0 * 0.37) % 3); s.stop(t0 + 0.08);
  };
  const crack = (t0, amp) => {
    const s = ctx.createBufferSource(); s.buffer = WN;
    const hp = ctx.createBiquadFilter(); hp.type = "highpass"; hp.frequency.value = 1800;
    const g = ctx.createGain(); env(g, t0, 0.002, amp, 0.02, 0.25);
    s.connect(hp).connect(g).connect(bus); s.start(t0, 1.3); s.stop(t0 + 0.35);
  };
  const riser = (t0, dur, amp) => {
    whoosh(t0, dur, 180, 5200, amp, -0.3, 0.3);
    tone(t0, dur, 90, 420, amp * 0.5, "sawtooth");
  };
  const rumble = (t0, t1, amp, fc = 90) => {
    const s = ctx.createBufferSource(); s.buffer = WN; s.loop = true;
    const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = fc; lp.Q.value = 2;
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

  // ---- Cảnh 1: sao khổng lồ sôi sục → nổ → lõi sụp đổ → sao neutron
  rumble(0.05, C.boom + 0.05, 0.22, 70);
  riser(0.35, C.boom - 0.3, 0.1);
  boom(C.boom, 0.9, 70, 22, 3.0);
  crack(C.boom, 0.18);
  whoosh(C.boom, 1.6, 4500, 300, 0.18, 0, 0); // sóng xung kích lan ra
  whoosh(C.collapseA - 0.05, C.collapseB - C.collapseA + 0.1, 300, 5200, 0.16, 0.5, -0.5); // bị hút vào
  tone(C.collapseA, C.collapseB - C.collapseA, 420, 70, 0.08, "triangle");
  boom(C.collapseB, 0.4, 95, 40, 1.2); // lõi nảy lại
  tone(C.collapseB, 0.9, 1760, 1760, 0.04, "sine");
  sparkle(C.nsLabel - 0.1, 10, 0.03, 4);
  tone(C.nsLabel, 1.4, 880, 880, 0.03); tone(C.nsLabel + 0.04, 1.4, 1318, 1318, 0.02);

  // ---- Cảnh 2: cân & thành phố
  whoosh(C.balanceIn, 0.75, 900, 3500, 0.1, -0.2, 0.7); // sao neutron bay sang đĩa cân
  tone(C.balanceIn + 0.75, 0.25, 520, 380, 0.05, "triangle"); // đặt lên đĩa
  whoosh(C.balanceIn + 0.15, 0.6, 2500, 400, 0.08, -0.7, -0.4); // Mặt Trời rơi xuống
  boom(C.balanceIn + 0.75, 0.3, 90, 45, 0.6);
  boom(C.tilt + 0.08, 0.42, 75, 35, 0.8); // cân nghiêng hẳn về sao neutron
  tone(C.tilt + 0.1, 0.7, 240, 180, 0.04, "sawtooth"); // tiếng cót két
  whoosh(C.cityIn, 0.8, 300, 2600, 0.1, 0, 0);
  blip(C.ruler, 660, 0.06); blip(C.ruler + 0.25, 990, 0.06);
  tone(C.ruler + 0.45, 1.1, 1320, 1320, 0.035); // "ding" 20 km

  // ---- Chuyển 2 → 3: vạch quét
  tone(C.scanA, 0.65, 300, 2400, 0.045, "sine");
  whoosh(C.scanA, 0.7, 600, 5000, 0.09, 0, 0);

  // ---- Cảnh 3: nguyên tử bị ép
  rumble(C.squeeze - 0.3, C.convert + 0.4, 0.2, 110);
  tone(C.squeeze, C.convert - C.squeeze, 160, 320, 0.04, "sawtooth");
  [0, 1, 2, 3].forEach((j) => blip(C.convert + 0.17 * j, 660 * Math.pow(1.19, j), 0.06)); // electron + proton → neutron
  sparkle(C.neutronWord - 0.2, 8, 0.025, 6, 0.6);
  tone(C.cube, 0.6, 600, 1500, 0.04, "triangle"); // khối vật chất hiện ra
  whoosh(C.drop, 0.25, 800, 3000, 0.08, 0, 0);
  boom(C.drop + 0.22, 0.7, 85, 30, 1.4); // rơi xuống cân — nặng khủng khiếp
  crack(C.drop + 0.22, 0.14);
  for (let k = 0; k < 18; k++) { // bộ đếm số chạy
    const tt = C.drop + 0.25 + 0.75 * Math.pow(k / 18, 1.6);
    click(tt, 0.06, 2400 + k * 60);
  }
  blip(C.drop + 1.0, 1320, 0.05);
  boom(C.mountain, 0.3, 60, 30, 1.2);

  // ---- Chuyển 3 → 4
  whoosh(C.zoomA - 0.2, 0.95, 250, 4200, 0.2, -0.2, 0.2);
  boom(C.zoomB, 0.35, 55, 24, 2.0);

  // ---- Cảnh 4: sao xung — mỗi lần chùm tia quét qua là một tiếng "tích"
  for (const tp of PULSES) {
    if (tp < S.pulsar.start) continue;
    const loud = tp >= C.beacon - 0.05 ? 1 : 0.6;
    click(tp, 0.12 * loud, 3000);
    tone(tp, 0.09, 1250, 1180, 0.05 * loud, "sine");
  }
  riser(C.spinUp - 0.1, 1.2, 0.07);
  whoosh(C.field - 0.1, 0.8, 300, 4000, 0.1, -0.4, 0.4);
  for (let k = 0; k < 26; k++) { // tia điện lách tách
    const r = mulberry32(300 + k);
    const tt = C.field + 0.2 + r() * (C.flashT - C.field - 0.5);
    crack(tt, 0.03 + r() * 0.04);
  }
  for (let k = 0; k < 8; k++) click(C.earth + k * 0.075, 0.05, 2000 + k * 120); // chữ số hiện ra
  blip(C.earth + 0.65, 880, 0.05);

  // ---- Chuyển 4 → 5: chớp sáng
  whoosh(C.flashT - 0.45, 0.7, 500, 8000, 0.16, 0, 0);
  sparkle(C.flashT - 0.05, 8, 0.03, 9, 0.4);

  // ---- Cảnh 5: "chirp" sóng hấp dẫn (tần số tăng theo quỹ đạo thật của mô phỏng) → va chạm
  {
    const t0 = C.flashT, t1 = C.merge;
    const n = 400;
    const curve = new Float32Array(n), gcurve = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const tt = t0 + ((t1 - t0) * i) / (n - 1);
      const { fOrb } = binary(tt);
      const ratio = fOrb / BIN.f0;
      curve[i] = 70 * Math.pow(ratio, 1.05);
      gcurve[i] = 0.035 * Math.min(4, Math.pow(ratio, 0.7));
    }
    for (const [type, mult, a] of [["sine", 1, 1], ["triangle", 2, 0.35]]) {
      const o = ctx.createOscillator(); o.type = type;
      o.frequency.setValueCurveAtTime(curve.map((f) => f * mult), t0, t1 - t0);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0, t0);
      g.gain.setValueCurveAtTime(gcurve.map((v) => v * a), t0 + 0.001, t1 - t0 - 0.002);
      g.gain.setValueAtTime(0.0001, t1 + 0.01);
      o.connect(g).connect(bus); o.start(t0); o.stop(t1 + 0.05);
    }
  }
  boom(C.merge, 0.95, 72, 22, 3.2);
  crack(C.merge, 0.16);
  whoosh(C.merge, 1.8, 6000, 250, 0.16, 0, 0);
  sparkle(C.merge + 0.2, 14, 0.035, 8, 1.2);
  bell(C.au, hz("C6"), 0.05, 1.8); // Au
  bell(C.pt, hz("G5"), 0.045, 1.8); // Pt
  whoosh(C.ringA + 0.1, 1.1, 1200, 7000, 0.08, 0.6, 0); // bụi vàng bay về
  sparkle(C.ringA + 0.2, 16, 0.03, 12, 1.0);
  bell(C.ringB, hz("D6"), 0.05, 2.4); // nhẫn vàng thành hình
  bell(C.ringB + 0.12, hz("A6"), 0.03, 2.0);
  whoosh(C.trail, 0.9, 2000, 600, 0.05, 0.4, -0.2);
  sparkle(C.endTitle + 0.1, 12, 0.03, 15, 1.0);
  tone(C.endTitle + 0.3, 2.2, 1175, 1175, 0.025); tone(C.endTitle + 0.35, 2.2, 1760, 1760, 0.018);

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
