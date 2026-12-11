/*
 * "Tìm hướng bằng các vì sao" — video 2D dọc 9:16, 30 giây.
 * Mọi khung hình được vẽ bằng Canvas 2D theo thời gian t (giây), nên có thể
 * xem trực tiếp trong trình duyệt hoặc xuất từng khung hình ra MP4 (tools/render.cjs).
 * Nhịp hình ảnh bám theo lời đọc (voice/voice.js, tạo bởi tools/make_voice.py).
 *
 * Toạ độ "thế giới" của bầu trời: thiên cực ở (0, 0), 26 px = 1 độ,
 * đường chân trời ở y = 16° × 26 (vĩ độ khoảng miền Trung Việt Nam).
 * Vị trí sao lấy từ toạ độ thật (J2000), chiếu phương vị đẳng cự quanh thiên cực,
 * nên tỉ lệ "kéo dài ~5 lần" (Bắc Đẩu) và "~4,5 lần" (Nam Thập Tự) đúng như thực tế.
 */
'use strict';
(function () {
  // ------------------------------------------------------------------ hằng số
  const W = 1080, H = 1920, FPS = 30, DURATION = 30;
  const TAU = Math.PI * 2;
  const K = 26;                 // px thế giới cho 1 độ
  const POLE_ALT = 16;          // độ cao thiên cực (≈ vĩ độ)
  const HOR = POLE_ALT * K;     // y của đường chân trời
  const SX = 2600;              // x của thiên cực Nam trong "toàn cảnh"
  const P_MID = 1.12, P_NEAR = 1.3;          // hệ số thị sai của đồi giữa / tiền cảnh
  const REF = { x: 0, y: 279, z: 0.95 };     // khung hình chuẩn của mặt đất (Bước 4)
  const PERSON_FEET_SCREEN_Y = 1490;         // vị trí chân người ở khung chuẩn
  const PERSON_FEET_WY = (PERSON_FEET_SCREEN_Y - H / 2) / REF.z + REF.y;

  const COL = {
    gold: '#FFD166', goldHi: '#FFE6A3', goldDeep: '#FFB52E',
    navy: '#13123A', red: '#FF4D5E', cyan: '#3EE0C8', white: '#FFFFFF',
    sub: '#C9D4FF', line: 'rgba(178,212,255,0.95)'
  };
  const FONT = '"BVP", "Inter", "Helvetica Neue", Arial, sans-serif';
  const font = (w, s) => `${w} ${s}px ${FONT}`;

  const canvas = document.getElementById('c');
  const mainCtx = canvas.getContext('2d');
  let ctx = mainCtx;

  // ------------------------------------------------------------------ tiện ích
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const seg = (t, a, b) => clamp((t - a) / (b - a));
  const ease = {
    inOut: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    out: t => 1 - Math.pow(1 - t, 3),
    in: t => t * t * t,
    outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    sine: t => -(Math.cos(Math.PI * t) - 1) / 2,
    outQuint: t => 1 - Math.pow(1 - t, 5)
  };
  // hiện vào (0→1) rồi ẩn đi (1→0)
  const inOutVis = (t, tin, tout, fin = 0.35, fout = 0.3) =>
    ease.out(seg(t, tin, tin + fin)) * (1 - ease.in(seg(t, tout - fout, tout)));
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  // ------------------------------------------------------------------ danh mục sao (J2000)
  const hms = (h, m, s) => h + m / 60 + s / 3600;
  const dms = (d, m, s) => (d < 0 ? -1 : 1) * (Math.abs(d) + m / 60 + s / 3600);

  // Chiếu phương vị đẳng cự quanh thiên cực, nhìn về phía cực (trục kinh tuyến thẳng đứng).
  function ae(ra, dec, lst, south) {
    const rho = 90 - Math.abs(dec);
    const ha = (lst - ra) * 15 * Math.PI / 180;
    return { x: (south ? 1 : -1) * rho * Math.sin(ha) * K, y: -rho * Math.cos(ha) * K };
  }
  function rotAbout(p, c, a) {
    const x = p.x - c.x, y = p.y - c.y, ca = Math.cos(a), sa = Math.sin(a);
    return { x: c.x + x * ca - y * sa, y: c.y + x * sa + y * ca };
  }

  const NORTH_CAT = {
    dubhe: [hms(11, 3, 43.7), dms(61, 45, 3), 1.79],
    merak: [hms(11, 1, 50.5), dms(56, 22, 57), 2.37],
    phecda: [hms(11, 53, 49.8), dms(53, 41, 41), 2.44],
    megrez: [hms(12, 15, 25.6), dms(57, 1, 57), 3.31],
    alioth: [hms(12, 54, 1.7), dms(55, 57, 35), 1.77],
    mizar: [hms(13, 23, 55.5), dms(54, 55, 31), 2.27],
    alkaid: [hms(13, 47, 32.4), dms(49, 18, 48), 1.86],
    kochab: [hms(14, 50, 42.3), dms(74, 9, 20), 2.08],
    pherkad: [hms(15, 20, 43.7), dms(71, 50, 2), 3.05],
    yildun: [hms(17, 32, 13), dms(86, 35, 11), 4.35],
    epsUMi: [hms(16, 45, 58), dms(82, 2, 14), 4.21],
    zetUMi: [hms(15, 44, 3.5), dms(77, 47, 40), 4.32],
    etaUMi: [hms(16, 17, 30), dms(75, 45, 19), 4.95]
  };
  const SOUTH_CAT = {
    acrux: [hms(12, 26, 35.9), dms(-63, 5, 57), 0.76],
    mimosa: [hms(12, 47, 43.3), dms(-59, 41, 19), 1.25],
    gacrux: [hms(12, 31, 9.96), dms(-57, 6, 47.6), 1.64],
    imai: [hms(12, 15, 8.7), dms(-58, 44, 56), 2.79],
    ginan: [hms(12, 21, 21.6), dms(-60, 24, 4), 3.59],
    rigil: [hms(14, 39, 36.5), dms(-60, 50, 2), -0.27],
    hadar: [hms(14, 3, 49.4), dms(-60, 22, 23), 0.61]
  };
  const DIPPER = ['dubhe', 'merak', 'phecda', 'megrez', 'alioth', 'mizar', 'alkaid'];
  const CRUX = ['gacrux', 'acrux', 'mimosa', 'imai', 'ginan'];

  const STAR = {};
  let POINTER_LEN = 0, CRUX_LEN = 0;
  (function buildStars() {
    // Bắc: thời điểm sao Thiên Xu (Dubhe) qua kinh tuyến trên — Bắc Đẩu "úp ngược" phía trên cực.
    let lst = NORTH_CAT.dubhe[0];
    for (const [id, [ra, dec, mag]] of Object.entries(NORTH_CAT)) {
      STAR[id] = Object.assign(ae(ra, dec, lst, false), { mag, grp: DIPPER.includes(id) ? 'dip' : 'umi' });
    }
    STAR.polaris = { x: 0, y: 0, mag: 1.98, grp: 'pol' };
    // Hai sao chỉ cực thẳng hàng với cực (lệch thật chỉ ~2°), Dubhe cách cực đúng 5 lần đoạn chỉ.
    let pv = { x: STAR.dubhe.x, y: STAR.dubhe.y };
    let a = Math.atan2(STAR.merak.x - pv.x, -(STAR.merak.y - pv.y));
    for (const id of DIPPER) Object.assign(STAR[id], rotAbout(STAR[id], pv, -a));
    POINTER_LEN = dist(STAR.merak, STAR.dubhe);
    let dx = -STAR.dubhe.x, dy = -5 * POINTER_LEN - STAR.dubhe.y;
    for (const id of DIPPER) { STAR[id].x += dx; STAR[id].y += dy; }

    // Nam: thời điểm sao Acrux qua kinh tuyến trên — Nam Thập Tự dựng đứng phía trên cực Nam.
    lst = SOUTH_CAT.acrux[0];
    for (const [id, [ra, dec, mag]] of Object.entries(SOUTH_CAT)) {
      STAR[id] = Object.assign(ae(ra, dec, lst, true), { mag, grp: CRUX.includes(id) ? 'crux' : 'cen' });
    }
    pv = { x: STAR.acrux.x, y: STAR.acrux.y };
    a = Math.atan2(STAR.gacrux.x - pv.x, -(STAR.gacrux.y - pv.y));
    for (const id of CRUX) Object.assign(STAR[id], rotAbout(STAR[id], pv, -a));
    CRUX_LEN = dist(STAR.gacrux, STAR.acrux);
    dx = -STAR.acrux.x; dy = -4.5 * CRUX_LEN - STAR.acrux.y;
    for (const id of CRUX) { STAR[id].x += dx; STAR[id].y += dy; }
    for (const id of Object.keys(SOUTH_CAT)) STAR[id].x += SX;
  })();

  // ------------------------------------------------------------------ kịch bản thời gian
  // Dòng thời gian bám theo lời đọc: voice/voice.js (tools/make_voice.py) cho biết độ dài
  // từng câu và thời điểm các từ khoá (giây, tính từ đầu câu), để hình ảnh xuất hiện
  // đúng lúc giọng đọc nhắc tới ("nối hai sao", "kéo dài", "Đông", "Tây", "Nam"...).
  const VO = window.VOICE;
  const VOICE = [];                                  // lịch phát lời đọc: { id, file, t }
  function say(id, t0) {
    const L = VO.lines[id];
    VOICE.push({ id, file: L.file, t: +t0.toFixed(3) });
    return { t: t0, end: t0 + L.dur, at: k => t0 + L.a[k] };
  }
  const GAP_OUT = 0.25, GAP_IN = 0.12, LEAD = 0.05;  // nghỉ sau câu / chuyển cảnh / vào lời
  const T = { titleIn: 0.15, titleOut: 2.75, meteor: 1.05, fadeOut: [29.62, 30.0] };
  say('title', 0.3);
  // Bước 1: Bắc Đẩu
  T.s1In = 3.2;
  const v1 = say('s1', T.s1In + LEAD);
  T.dipLine = [v1.at('dip0'), Math.max(v1.at('dip0') + 1.8, v1.at('gao') - 0.1)];
  T.bowl = Math.max(T.dipLine[1] + 0.1, v1.at('gao'));
  T.s1Out = Math.max(v1.end + GAP_OUT, T.bowl + 1.0);
  // Bước 2: hai sao mép ngoài gáo, kéo dài 5 lần
  T.s2In = T.s1Out + GAP_IN;
  const v2 = say('s2', T.s2In + LEAD);
  T.ptr = v2.at('ptr');
  T.ext = [v2.at('ext0'), Math.max(v2.at('ext0') + 1.6, v2.at('ext1') + 0.25)];
  T.s2Out = Math.max(v2.end, T.ext[1]) + GAP_OUT;
  // Bước 3: Sao Bắc Cực, gióng xuống là hướng Bắc
  T.s3In = T.s2Out + GAP_IN;
  const v3 = say('s3a', T.s3In + LEAD);
  T.polaris = v3.at('polaris');
  T.trails = [T.polaris + 0.35, T.polaris + 3.45];
  T.markerN = Math.max(v3.at('markerN'), T.polaris + 1.2);
  T.dropN = [Math.min(v3.at('dropN'), T.markerN - 0.5), T.markerN];
  const v3b = say('s3b', v3.end + 0.22);
  T.tip = v3b.t;
  T.s3Out = v3b.end + GAP_OUT;
  // Bước 4: hướng mặt về Sao Bắc Cực, dang tay (phải Đông, trái Tây, sau lưng Nam)
  T.s4In = T.s3Out + GAP_IN;
  const v4 = say('s4', T.s4In + LEAD);
  T.dirN = T.ring = v4.at('dirN');
  T.arms = [v4.at('arms') - 0.35, v4.at('arms') + 0.15];
  T.dirE = v4.at('dirE'); T.dirW = v4.at('dirW'); T.dirS = v4.at('dirS');
  T.s4Out = Math.max(v4.end, T.dirS + 0.45) + 0.2;
  // Xoay sang phương Nam: Nam Thập Tự
  T.pan = [T.s4Out + 0.1, T.s4Out + 1.25];
  const v5 = say('s5', T.pan[0] + 0.3);
  T.s5In = T.pan[0] + 0.7;
  T.cross = [Math.max(T.pan[1] + 0.1, v5.at('cross') - 0.1)];
  T.cross[1] = T.cross[0] + 0.85;
  T.extS = [Math.max(T.cross[1], v5.at('extS0'))];
  T.extS[1] = Math.max(T.extS[0] + 1.5, v5.at('extS1') + 0.2);
  T.poleS = T.extS[1];
  T.dropS = [Math.max(T.poleS + 0.15, v5.at('dropS'))];
  T.markerS = Math.max(T.dropS[0] + 0.45, v5.at('markerS'));
  T.dropS[1] = T.markerS;
  T.s5Out = Math.max(v5.end, T.markerS + 0.3) + 0.2;
  // Kết
  T.outro = T.s5Out + 0.15;
  T.meteor2 = T.outro + 1.2;
  say('outro', T.outro + 0.45);

  const CAM = [
    { t: 0.0, x: 0, y: 250, z: 1.06 },
    { t: 2.55, x: 0, y: 205, z: 1.0 },
    { t: 3.85, x: 348, y: -690, z: 1.12 },
    { t: T.s1Out + 0.1, x: 340, y: -700, z: 1.14 },
    { t: T.ptr + 0.65, x: 175, y: -600, z: 1.04 },
    { t: T.ext[1] + 0.25, x: 110, y: -385, z: 0.96 },
    { t: T.polaris + 0.15, x: 0, y: 50, z: 1.0 },
    { t: T.s3Out, x: 0, y: 72, z: 1.03 },
    { t: T.s4In + 0.75, x: REF.x, y: REF.y, z: REF.z },
    { t: T.pan[0], x: 0, y: 283, z: 0.96 },
    { t: T.pan[1], x: SX, y: -560, z: 1.05 },
    { t: T.cross[1] + 0.2, x: SX, y: -548, z: 1.04 },
    { t: T.poleS + 0.15, x: SX, y: -367, z: 0.9 },
    { t: DURATION, x: SX, y: -350, z: 0.87 }
  ];
  function camAt(t) {
    if (t <= CAM[0].t) return { ...CAM[0] };
    for (let i = 0; i < CAM.length - 1; i++) {
      const a = CAM[i], b = CAM[i + 1];
      if (t <= b.t) {
        const u = ease.inOut(seg(t, a.t, b.t));
        return { x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), z: lerp(a.z, b.z, u) };
      }
    }
    return { ...CAM[CAM.length - 1] };
  }

  // Đường nối Bắc Đẩu (vẽ dần từ cán sang gáo) và thời điểm mỗi sao "bừng sáng"
  const DIP_PATH = ['alkaid', 'mizar', 'alioth', 'megrez', 'phecda', 'merak', 'dubhe', 'megrez'];
  const DIP_POP = {};
  (function () {
    const lens = [0];
    for (let i = 1; i < DIP_PATH.length; i++) lens.push(lens[i - 1] + dist(STAR[DIP_PATH[i - 1]], STAR[DIP_PATH[i]]));
    const total = lens[lens.length - 1];
    DIP_PATH.forEach((id, i) => {
      if (DIP_POP[id] === undefined) DIP_POP[id] = lerp(T.dipLine[0], T.dipLine[1], lens[i] / total) - 0.05;
    });
  })();
  const CRUX_POP = { gacrux: 0, acrux: 0.3, mimosa: 0.4, imai: 0.7, ginan: 0.85 };
  for (const id in CRUX_POP) CRUX_POP[id] += T.cross[0];
  const UMI_PATH = ['polaris', 'yildun', 'epsUMi', 'zetUMi', 'kochab', 'pherkad', 'etaUMi', 'zetUMi'];

  // Các mốc để tạo âm thanh đồng bộ (tools/make_audio.py đọc qua window.CUES)
  function extTimes(t0, t1, n) {
    const out = [];
    for (let i = 1; i <= Math.ceil(n); i++) out.push(t0 + (t1 - t0) * Math.min(i, n) / n);
    return out;
  }
  const CUES = {
    duration: DURATION,
    whoosh: [0.0, 2.55, T.pan[0] + 0.1],
    softWhoosh: [T.s1In, T.s2In, T.s3In, T.s4In, T.s5In, T.outro],
    meteor: [T.meteor, T.meteor2],
    starPop: DIPPER.map(id => DIP_POP[id]).sort((a, b) => a - b),
    pointer: [T.ptr],
    tick: extTimes(T.ext[0], T.ext[1], 5),
    arrive: [T.ext[1]],
    reveal: [T.polaris],
    drop: [T.dropN[0], T.dropS[0]],
    marker: [T.markerN, T.markerS],
    dirs: [T.dirN, T.dirW, T.dirE, T.dirS],
    crossPop: Object.values(CRUX_POP).sort((a, b) => a - b),
    tickS: extTimes(T.extS[0], T.extS[1], 4.5),
    arriveS: [T.poleS],
    outro: [T.outro],
    sections: { title: 0, s1: T.s1In, s2: T.s2In, s3: T.s3In, s4: T.s4In, s5: T.s5In, outro: T.outro },
    voice: VOICE
  };

  // ------------------------------------------------------------------ nền sao ngẫu nhiên
  const BG = [];
  (function genBg() {
    const rnd = mulberry32(20261210);
    const feats = Object.values(STAR);
    const x0 = -1400, x1 = SX + 1400, y0 = -2000, y1 = HOR + 30;
    for (let i = 0; i < 2300; i++) {
      const x = x0 + rnd() * (x1 - x0), y = y0 + rnd() * (y1 - y0);
      const bright = rnd() < 0.035;
      const near = feats.some(s => Math.hypot(s.x - x, s.y - y) < (bright ? 70 : 34));
      if (near) continue;
      // tránh sao sáng nằm trên đường gióng (dễ nhầm với vạch chia)
      if (bright && ((Math.abs(x) < 70 && y > -760 && y < 30) || (Math.abs(x - SX) < 70 && y > -720 && y < 30))) continue;
      const tint = rnd();
      BG.push({
        x, y,
        r: bright ? 1.7 + rnd() * 0.7 : 0.55 + 1.3 * Math.pow(rnd(), 3.0),
        a: 0.35 + 0.6 * rnd(),
        tw: rnd() < 0.65 ? 0.18 + 0.4 * rnd() : 0,
        sp: 1.1 + rnd() * 3.4, ph: rnd() * TAU,
        c: tint < 0.68 ? 0 : tint < 0.86 ? 1 : 2,
        glow: bright
      });
    }
  })();
  const BG_COL = ['255,255,255', '200,220,255', '255,230,200'];

  // ------------------------------------------------------------------ mặt đất
  const yFar = x => HOR - (8 + 26 * Math.pow(Math.sin(x * 0.0035 + 0.6), 2) +
    11 * (0.5 + 0.5 * Math.sin(x * 0.013 + 1.7)) + 5 * (0.5 + 0.5 * Math.sin(x * 0.031 + 0.3)));
  const yMid = x => HOR + 98 - (30 * (0.5 + 0.5 * Math.sin(x * 0.0024 + 2.4)) +
    20 * (0.5 + 0.5 * Math.sin(x * 0.0071 + 0.2)) + 7 * Math.sin(x * 0.019));
  const NEAR0 = 12 * Math.sin(0.4) + 7 * Math.sin(1.1);
  const yNear = x => 820 + 12 * Math.sin(x * 0.006 + 0.4) + 7 * Math.sin(x * 0.017 + 1.1) - NEAR0;

  const MID_TREES = [], NEAR_TREES = [], TUFTS = [];
  (function genGround() {
    const rnd = mulberry32(77);
    const southMid = SX * P_MID, southNear = SX * P_NEAR;
    for (let x = -1500; x < SX * P_MID + 1500; x += 70 + rnd() * 110) {
      if (Math.abs(x) < 300 || Math.abs(x - southMid) < 300) continue;
      MID_TREES.push({ x, h: 80 + rnd() * 150, w: 0.42 + rnd() * 0.14 });
      if (rnd() < 0.45) MID_TREES.push({ x: x + 26 + rnd() * 20, h: 60 + rnd() * 80, w: 0.45 });
    }
    for (const base of [0, southNear]) {
      NEAR_TREES.push({ x: base - 640, h: 520, w: 0.4 }, { x: base - 560, h: 380, w: 0.42 },
        { x: base + 590, h: 470, w: 0.4 }, { x: base + 668, h: 600, w: 0.38 });
    }
    for (let x = -1400; x < SX * P_NEAR + 1400; x += 18 + rnd() * 30) TUFTS.push({ x, h: 10 + rnd() * 16, s: rnd() });
  })();

  // ------------------------------------------------------------------ tài nguyên dựng sẵn
  function makeGlow(rgb) {
    const c = document.createElement('canvas'); c.width = c.height = 128;
    const g = c.getContext('2d');
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, `rgba(${rgb},1)`);
    gr.addColorStop(0.1, `rgba(${rgb},0.62)`);
    gr.addColorStop(0.3, `rgba(${rgb},0.2)`);
    gr.addColorStop(0.62, `rgba(${rgb},0.05)`);
    gr.addColorStop(1, `rgba(${rgb},0)`);
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
    return c;
  }
  function makeFlare(rgb) {
    const S = 256, c = document.createElement('canvas'); c.width = c.height = S;
    const g = c.getContext('2d');
    for (const rot of [0, Math.PI / 2]) {
      g.save(); g.translate(S / 2, S / 2); g.rotate(rot);
      const lg = g.createLinearGradient(-S / 2, 0, S / 2, 0);
      lg.addColorStop(0, `rgba(${rgb},0)`);
      lg.addColorStop(0.5, `rgba(${rgb},1)`);
      lg.addColorStop(1, `rgba(${rgb},0)`);
      g.fillStyle = lg;
      g.beginPath(); g.moveTo(-S / 2, 0); g.quadraticCurveTo(0, -3.4, S / 2, 0); g.quadraticCurveTo(0, 3.4, -S / 2, 0); g.fill();
      g.restore();
    }
    return c;
  }
  const RGB = { white: '225,236,255', gold: '255,206,110', cyan: '90,235,215', red: '255,95,110', warm: '255,160,80' };
  const GLOW = {}, FLARE = {};
  for (const k of Object.keys(RGB)) { GLOW[k] = makeGlow(RGB[k]); FLARE[k] = makeFlare(RGB[k]); }

  const NOISE = document.createElement('canvas');
  NOISE.width = W; NOISE.height = H;
  (function () {
    const g = NOISE.getContext('2d'), id = g.createImageData(W, H), rnd = mulberry32(99);
    for (let i = 0; i < id.data.length; i += 4) {
      const v = rnd() * 255; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255;
    }
    g.putImageData(id, 0, 0);
  })();
  const VIGNETTE = document.createElement('canvas');
  VIGNETTE.width = W; VIGNETTE.height = H;
  (function () {
    const g = VIGNETTE.getContext('2d');
    const gr = g.createRadialGradient(W / 2, H * 0.48, H * 0.3, W / 2, H * 0.5, H * 0.72);
    gr.addColorStop(0, 'rgba(0,0,10,0)');
    gr.addColorStop(1, 'rgba(0,0,10,0.5)');
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
  })();
  const BUF = document.createElement('canvas');
  BUF.width = W; BUF.height = H;
  const bctx = BUF.getContext('2d');

  // ------------------------------------------------------------------ máy quay
  let cam = { x: 0, y: 0, z: 1 };
  const effX = p => REF.x + (cam.x - REF.x) * p;
  const effY = p => REF.y + (cam.y - REF.y) * p;
  const sx = (wx, p = 1) => (wx - effX(p)) * cam.z + W / 2;
  const sy = (wy, p = 1) => (wy - effY(p)) * cam.z + H / 2;
  const wxOf = (x, p = 1) => (x - W / 2) / cam.z + effX(p);
  const S = (s) => ({ x: sx(s.x), y: sy(s.y) });

  // ------------------------------------------------------------------ hàm vẽ cơ bản
  function drawStar(x, y, r, opt = {}) {
    const color = opt.color || 'white';
    const a = opt.alpha === undefined ? 1 : opt.alpha;
    if (a <= 0.003) return;
    const gl = opt.glow === undefined ? r * 7 : opt.glow;
    ctx.globalCompositeOperation = 'lighter';
    if (gl > 0) {
      ctx.globalAlpha = a * (opt.glowAlpha === undefined ? 0.85 : opt.glowAlpha);
      ctx.drawImage(GLOW[color], x - gl, y - gl, gl * 2, gl * 2);
    }
    if (opt.flare > 0) {
      const f = opt.flare;
      ctx.save(); ctx.translate(x, y); ctx.rotate(opt.flareRot || 0);
      ctx.globalAlpha = a * (opt.flareAlpha === undefined ? 0.9 : opt.flareAlpha);
      ctx.drawImage(FLARE[color], -f, -f, f * 2, f * 2);
      ctx.rotate(Math.PI / 4); ctx.globalAlpha *= 0.35;
      ctx.drawImage(FLARE[color], -f * 0.5, -f * 0.5, f, f);
      ctx.restore();
    }
    ctx.globalCompositeOperation = 'source-over';
    ctx.globalAlpha = a;
    ctx.fillStyle = opt.core || '#fff';
    ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
    ctx.globalAlpha = 1;
  }

  // Đường nối phát sáng, vẽ dần theo tiến độ prog (0..1) dọc theo đường gấp khúc
  function glowPath(pts, prog, rgb, width, alpha = 1, dash = null, dashOffset = 0) {
    if (prog <= 0 || alpha <= 0) return null;
    const lens = [0];
    for (let i = 1; i < pts.length; i++) lens.push(lens[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y));
    const target = lens[lens.length - 1] * clamp(prog);
    const path = new Path2D();
    path.moveTo(pts[0].x, pts[0].y);
    let head = pts[0];
    for (let i = 1; i < pts.length; i++) {
      if (lens[i] <= target) { path.lineTo(pts[i].x, pts[i].y); head = pts[i]; continue; }
      const u = (target - lens[i - 1]) / (lens[i] - lens[i - 1]);
      head = { x: lerp(pts[i - 1].x, pts[i].x, u), y: lerp(pts[i - 1].y, pts[i].y, u) };
      path.lineTo(head.x, head.y);
      break;
    }
    ctx.save();
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    if (dash) { ctx.setLineDash(dash); ctx.lineDashOffset = dashOffset; }
    ctx.globalCompositeOperation = 'lighter';
    ctx.strokeStyle = `rgba(${rgb},${0.16 * alpha})`; ctx.lineWidth = width * 4.2; ctx.stroke(path);
    ctx.strokeStyle = `rgba(${rgb},${0.28 * alpha})`; ctx.lineWidth = width * 2.1; ctx.stroke(path);
    ctx.globalCompositeOperation = 'source-over';
    ctx.strokeStyle = `rgba(${rgb},${0.95 * alpha})`; ctx.lineWidth = width; ctx.stroke(path);
    ctx.restore();
    return head;
  }

  function roundedPill(cx, cy, w, h) {
    ctx.beginPath(); ctx.roundRect(cx - w / 2, cy - h / 2, w, h, h / 2);
  }
  // Nhãn dạng viên thuốc; tail = mũi nhọn chỉ xuống
  function pill(cx, cy, text, o = {}) {
    const a = o.alpha === undefined ? 1 : o.alpha;
    if (a <= 0.003) return;
    const sc = o.scale === undefined ? 1 : o.scale;
    const fs = o.size || 36, h = o.h || fs * 1.68, ls = o.ls === undefined ? 3 : o.ls;
    ctx.save();
    ctx.translate(cx, cy); ctx.scale(sc, sc);
    ctx.globalAlpha = a;
    ctx.font = font(o.weight || 800, fs);
    ctx.letterSpacing = ls + 'px';
    const tw = ctx.measureText(text).width - ls;
    const w = tw + (o.padX || fs * 0.95) * 2;
    if (o.glow) {
      ctx.shadowColor = o.glow; ctx.shadowBlur = 30;
    }
    ctx.fillStyle = o.bg || COL.gold;
    roundedPill(0, 0, w, h); ctx.fill();
    if (o.tail) {
      ctx.beginPath(); ctx.moveTo(-13, h / 2 - 2); ctx.lineTo(0, h / 2 + 16); ctx.lineTo(13, h / 2 - 2); ctx.closePath(); ctx.fill();
    }
    ctx.shadowBlur = 0; ctx.shadowColor = 'transparent';
    if (o.stroke) { ctx.strokeStyle = o.stroke; ctx.lineWidth = 2.5; roundedPill(0, 0, w, h); ctx.stroke(); }
    ctx.fillStyle = o.fg || COL.navy;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(text, ls / 2, fs * 0.04);
    ctx.restore();
    ctx.letterSpacing = '0px';
  }

  function bubble(cx, cy, text, sc, bg, fg, alpha = 1) {
    if (sc <= 0.01 || alpha <= 0.003) return;
    ctx.save();
    ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.globalAlpha = alpha;
    ctx.font = font(800, 26);
    const tw = ctx.measureText(text).width;
    const w = Math.max(46, tw + 26);
    ctx.shadowColor = 'rgba(0,0,0,0.35)'; ctx.shadowBlur = 10;
    ctx.fillStyle = bg; roundedPill(0, 0, w, 46); ctx.fill();
    ctx.shadowBlur = 0;
    ctx.fillStyle = fg; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(text, 0, 1);
    ctx.restore();
  }

  function arrow(x0, y0, x1, y1, prog, color, width, alpha = 1) {
    if (prog <= 0 || alpha <= 0) return;
    const x = lerp(x0, x1, prog), y = lerp(y0, y1, prog);
    const ang = Math.atan2(y1 - y0, x1 - x0);
    const hl = 24, hw = 17;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(5,8,25,0.55)'; ctx.lineWidth = width + 7;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x - Math.cos(ang) * hl * 0.6, y - Math.sin(ang) * hl * 0.6); ctx.stroke();
    ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x - Math.cos(ang) * hl * 0.6, y - Math.sin(ang) * hl * 0.6); ctx.stroke();
    ctx.translate(x, y); ctx.rotate(ang);
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.moveTo(4, 0); ctx.lineTo(-hl, -hw); ctx.lineTo(-hl * 0.72, 0); ctx.lineTo(-hl, hw); ctx.closePath();
    ctx.strokeStyle = 'rgba(5,8,25,0.55)'; ctx.lineWidth = 5; ctx.lineJoin = 'round'; ctx.stroke(); ctx.fill();
    ctx.restore();
  }

  function shadowText(text, x, y, o = {}) {
    ctx.save();
    ctx.font = font(o.weight || 700, o.size || 32);
    ctx.letterSpacing = (o.ls || 0) + 'px';
    ctx.textAlign = o.align || 'center'; ctx.textBaseline = o.base || 'alphabetic';
    ctx.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    ctx.shadowColor = o.shadow || 'rgba(0,0,12,0.8)'; ctx.shadowBlur = o.blur === undefined ? 16 : o.blur;
    ctx.fillStyle = o.color || '#fff';
    ctx.fillText(text, x, y);
    ctx.restore();
    ctx.letterSpacing = '0px';
  }

  // ------------------------------------------------------------------ lớp: bầu trời
  const SKY_STOPS = [
    [HOR + 40, '#3a4a92'], [HOR - 60, '#2b3a7c'], [HOR - 260, '#1c2862'],
    [HOR - 620, '#131d4b'], [-520, '#0d1538'], [-1050, '#090f2a'], [-1700, '#050919']
  ];
  function drawSky() {
    const y0 = sy(SKY_STOPS[SKY_STOPS.length - 1][0]), y1 = sy(SKY_STOPS[0][0]);
    const gr = ctx.createLinearGradient(0, y0, 0, y1);
    for (const [wy, c] of SKY_STOPS) gr.addColorStop(clamp((sy(wy) - y0) / (y1 - y0)), c);
    ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);
    // quầng sáng mờ trên đường chân trời
    const hy = sy(HOR);
    if (hy < H + 400) {
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const rg = ctx.createRadialGradient(W / 2, hy + 40, 20, W / 2, hy + 40, 760 * cam.z);
      rg.addColorStop(0, 'rgba(110,120,210,0.22)');
      rg.addColorStop(0.5, 'rgba(80,90,180,0.08)');
      rg.addColorStop(1, 'rgba(60,70,160,0)');
      ctx.fillStyle = rg; ctx.fillRect(0, hy - 800 * cam.z, W, 900 * cam.z);
      ctx.restore();
    }
  }

  function drawBgStars(t) {
    const z = cam.z;
    const sh = camShift(t, 1);
    const mlen = Math.hypot(sh.dx, sh.dy);
    if (mlen > 1.5) {
      // máy quay đang lia: vẽ sao thành vệt ngắn (nhoè chuyển động liền mạch)
      ctx.lineCap = 'round';
      for (const s of BG) {
        const x = sx(s.x), y = sy(s.y);
        if (x < -60 || x > W + 60 || y < -60 || y > H + 60) continue;
        let a = s.a * (s.tw ? 1 - s.tw * (0.5 + 0.5 * Math.sin(t * s.sp + s.ph)) : 1);
        a *= clamp((HOR - s.y) / 150, 0.12, 1);
        const r = s.r * (0.75 + 0.25 * z) * (s.glow ? 1.25 : 1);
        ctx.globalAlpha = a * Math.sqrt(clamp((2 * r + 1) / (2 * r + 1 + mlen)));
        ctx.strokeStyle = `rgb(${BG_COL[s.c]})`;
        ctx.lineWidth = Math.max(1, 2 * r);
        ctx.beginPath(); ctx.moveTo(x - sh.dx / 2, y - sh.dy / 2); ctx.lineTo(x + sh.dx / 2, y + sh.dy / 2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      return;
    }
    for (const s of BG) {
      const x = sx(s.x), y = sy(s.y);
      if (x < -12 || x > W + 12 || y < -12 || y > H + 12) continue;
      let a = s.a * (s.tw ? 1 - s.tw * (0.5 + 0.5 * Math.sin(t * s.sp + s.ph)) : 1);
      a *= clamp((HOR - s.y) / 150, 0.12, 1);
      const r = s.r * (0.75 + 0.25 * z);
      if (s.glow) {
        drawStar(x, y, r, { glow: r * 6, alpha: a, glowAlpha: 0.55 });
      } else {
        ctx.globalAlpha = a;
        ctx.fillStyle = `rgb(${BG_COL[s.c]})`;
        ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
  }

  // Vệt sao quay quanh Sao Bắc Cực (giống ảnh phơi sáng lâu)
  function drawTrails(t) {
    const vis = ease.out(seg(t, T.trails[0], T.trails[0] + 0.5)) * (1 - ease.in(seg(t, T.trails[1] - 0.9, T.trails[1])));
    if (vis <= 0) return;
    const th = 0.5 * ease.inOut(seg(t, T.trails[0], T.trails[0] + 2.0));
    const cx = sx(0), cy = sy(0);
    ctx.save();
    ctx.lineCap = 'round';
    const n = 6;
    for (const s of BG) {
      const rr = Math.hypot(s.x, s.y);
      if (rr < 70 || rr > 760 || s.y > HOR - 20) continue;
      const x = sx(s.x), y = sy(s.y);
      if (x < -200 || x > W + 200 || y < -200 || y > H + 200) continue;
      const phi = Math.atan2(s.y, s.x);
      const R = rr * cam.z;
      ctx.lineWidth = Math.max(1.1, s.r * 1.25);
      for (let i = 0; i < n; i++) {
        const a0 = phi + th * i / n, a1 = phi + th * (i + 1) / n;
        ctx.strokeStyle = `rgba(${BG_COL[s.c]},${(0.55 * s.a * vis * (1 - i / n)).toFixed(3)})`;
        ctx.beginPath(); ctx.arc(cx, cy, R, a0, a1); ctx.stroke();
      }
    }
    ctx.restore();
  }

  function drawMeteor(t, t0, x0, y0, x1, y1, dur = 0.6) {
    const u = seg(t, t0, t0 + dur);
    if (u <= 0 || u >= 1) return;
    const p = ease.out(u);
    const hx = lerp(x0, x1, p), hy = lerp(y0, y1, p);
    const ang = Math.atan2(y1 - y0, x1 - x0);
    const len = 260 * Math.sin(Math.PI * Math.min(1, u * 1.15));
    const tx = hx - Math.cos(ang) * len, ty = hy - Math.sin(ang) * len;
    const a = Math.sin(Math.PI * u);
    const lg = ctx.createLinearGradient(tx, ty, hx, hy);
    lg.addColorStop(0, 'rgba(200,220,255,0)');
    lg.addColorStop(1, `rgba(255,255,255,${0.95 * a})`);
    ctx.save();
    ctx.strokeStyle = lg; ctx.lineWidth = 3.2; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(hx, hy); ctx.stroke();
    ctx.restore();
    drawStar(hx, hy, 2.6, { glow: 26, alpha: a });
  }

  // ------------------------------------------------------------------ lớp: chòm sao phương Bắc
  function drawNorth(t) {
    if (cam.x > SX * 0.75) return;
    const D = S(STAR.dubhe), M = S(STAR.merak), P = S(STAR.polaris);
    const z = cam.z;

    // Tiểu Hùng mờ (Sao Bắc Cực là sao cuối "cán")
    const umiA = 0.24 * ease.out(seg(t, T.polaris + 0.6, T.polaris + 1.6));
    if (umiA > 0) glowPath(UMI_PATH.map(id => S(STAR[id])), 1, '170,200,255', 2.2, umiA);

    // Bắc Đẩu
    const dimLater = 1 - 0.35 * ease.inOut(seg(t, T.s3In, T.s3In + 0.8));
    const dipProg = ease.inOut(seg(t, T.dipLine[0], T.dipLine[1]));
    if (dipProg > 0) {
      // lòng gáo
      const bowlA = ease.out(seg(t, T.bowl, T.bowl + 0.5)) * (1 - 0.6 * ease.inOut(seg(t, T.s2In, T.s2In + 0.6)));
      if (bowlA > 0) {
        ctx.save();
        ctx.globalAlpha = bowlA * dimLater;
        ctx.globalCompositeOperation = 'lighter';
        ctx.fillStyle = 'rgba(255,196,90,0.13)';
        ctx.beginPath();
        ['dubhe', 'merak', 'phecda', 'megrez'].forEach((id, i) => { const p = S(STAR[id]); i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); });
        ctx.closePath(); ctx.fill();
        ctx.restore();
      }
      glowPath(DIP_PATH.map(id => S(STAR[id])), dipProg, '160,200,255', 3.4 * Math.sqrt(z), dimLater);
      // nhãn GÁO / CÁN
      const lblA = ease.out(seg(t, T.bowl + 0.1, T.bowl + 0.5)) * (1 - ease.in(seg(t, T.s2In - 0.1, T.s2In + 0.3)));
      if (lblA > 0) {
        const c = ['dubhe', 'merak', 'phecda', 'megrez'].map(id => S(STAR[id])).reduce((a, b) => ({ x: a.x + b.x / 4, y: a.y + b.y / 4 }), { x: 0, y: 0 });
        shadowText('GÁO', c.x, c.y + 12, { size: 32 * z, weight: 800, ls: 6, color: COL.gold, alpha: lblA });
        const h1 = S(STAR.alioth), h2 = S(STAR.mizar);
        shadowText('CÁN', (h1.x + h2.x) / 2, Math.min(h1.y, h2.y) - 40 * z, { size: 32 * z, weight: 800, ls: 6, color: COL.gold, alpha: lblA });
      }
    }

    // Bước 2: hai sao "mép ngoài gáo" + đường kéo dài 5 lần
    const ptrA = ease.out(seg(t, T.ptr, T.ptr + 0.4)) * (1 - 0.5 * ease.inOut(seg(t, T.s3In, T.s3In + 0.6)));
    if (ptrA > 0) {
      glowPath([M, D], 1, '255,206,110', 5 * Math.sqrt(z), ptrA);
      for (const p of [M, D]) {
        const pulse = 0.5 + 0.5 * Math.sin((t - T.ptr) * 6);
        ctx.save();
        ctx.globalAlpha = ptrA * (0.55 + 0.45 * pulse) * (1 - seg(t, T.ext[1], T.s3In));
        ctx.strokeStyle = COL.gold; ctx.lineWidth = 3.5;
        ctx.beginPath(); ctx.arc(p.x, p.y, (22 + 5 * pulse) * z, 0, TAU); ctx.stroke();
        ctx.restore();
      }
      const lbA = ptrA * (1 - ease.in(seg(t, T.s3In - 0.2, T.s3In + 0.2)));
      shadowText('1 đoạn', D.x - 36 * z, (M.y + D.y) / 2 + 11 * z, { size: 32 * z, weight: 800, align: 'right', color: COL.gold, alpha: lbA });
    }
    drawExtension(t, D, P, 5, T.ext, '255,206,110', COL.gold, COL.navy, ['1', '2', '3', '4', '5']);

    // Bước 3: gióng xuống chân trời
    const hp = { x: sx(0), y: sy(yFar(0)) };
    const dropP = ease.inOut(seg(t, T.dropN[0], T.dropN[1]));
    if (dropP > 0) {
      const endY = lerp(P.y + 30 * z, hp.y - 12, dropP);
      glowPath([{ x: P.x, y: P.y + 30 * z }, { x: P.x, y: endY }], 1, '255,120,130', 3.6, 1, [14, 12], -t * 30);
    }
    // thước đo "1–2 nắm tay"
    const tipA = ease.out(seg(t, T.tip, T.tip + 0.45)) * (1 - ease.in(seg(t, T.s3Out - 0.35, T.s3Out)));
    if (tipA > 0) {
      const bx = sx(-104), grow = ease.inOut(seg(t, T.tip, T.tip + 0.55));
      const yb = hp.y - 4, yt = lerp(yb, P.y, grow);
      ctx.save();
      ctx.globalAlpha = tipA;
      ctx.strokeStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = 3; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(bx, yb); ctx.lineTo(bx, yt);
      ctx.moveTo(bx - 10, yb); ctx.lineTo(bx + 10, yb);
      ctx.moveTo(bx - 10, yt); ctx.lineTo(bx + 10, yt); ctx.stroke();
      ctx.restore();
      const midY = (yb + P.y) / 2;
      const la = tipA * ease.out(seg(t, T.tip + 0.3, T.tip + 0.7));
      shadowText('Ở Việt Nam chỉ cao', bx - 22, midY - 8, { size: 30, weight: 600, align: 'right', color: COL.sub, alpha: la });
      shadowText('1–2 nắm tay', bx - 22, midY + 40, { size: 42, weight: 800, align: 'right', color: COL.white, alpha: la });
    }
  }

  // Đường kéo dài có vạch chia, dùng chung cho Bắc Đẩu và Nam Thập Tự
  function drawExtension(t, A, B, n, span, rgb, bubbleBg, bubbleFg, labels) {
    const [t0, t1] = span;
    if (t < t0) return;
    const bounds = [];
    for (let i = 1; i <= Math.floor(n); i++) bounds.push(i);
    if (n > Math.floor(n)) bounds.push(n);
    const tTot = t1 - t0;
    // tiến độ theo từng đoạn (mỗi đoạn có nhịp nhanh-chậm riêng)
    let units = 0;
    let prev = 0;
    const reach = [];
    for (const b of bounds) {
      const ta = t0 + tTot * prev / n, tb = t0 + tTot * b / n;
      reach.push(tb);
      if (t >= tb) units = b;
      else if (t > ta) units = prev + (b - prev) * ease.inOut((t - ta) / (tb - ta));
      prev = b;
    }
    const north = rgb.startsWith('255');
    const fadeAll = north ? 1 - 0.5 * ease.inOut(seg(t, T.s3In - 0.2, T.s3In + 0.5)) : 1;
    const fadeMarks = north ? 1 - ease.inOut(seg(t, T.s3In - 0.3, T.s3In + 0.3)) : 1;
    const head = { x: lerp(A.x, B.x, units / n), y: lerp(A.y, B.y, units / n) };
    const start = { x: A.x, y: A.y + (B.y > A.y ? 16 : -16) * cam.z };
    if (units > 0) glowPath([start, head], 1, rgb, 4.2, fadeAll, [20, 13], -t * 40);
    // vạch chia + số đếm
    const dx = B.x - A.x, dy = B.y - A.y, L = Math.hypot(dx, dy) || 1;
    const nx = -dy / L, ny = dx / L; // pháp tuyến
    bounds.forEach((b, i) => {
      if (t < reach[i]) return;
      const p = { x: lerp(A.x, B.x, b / n), y: lerp(A.y, B.y, b / n) };
      const k = ease.outBack(seg(t, reach[i], reach[i] + 0.35));
      const last = i === bounds.length - 1;
      if (fadeMarks <= 0) return;
      if (!last) {
        ctx.save();
        ctx.globalAlpha = fadeMarks;
        ctx.strokeStyle = `rgba(${rgb},0.95)`; ctx.lineWidth = 4; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(p.x - nx * 14 * k, p.y - ny * 14 * k); ctx.lineTo(p.x + nx * 14 * k, p.y + ny * 14 * k); ctx.stroke();
        ctx.restore();
      }
      const off = last && !north ? 82 : 56;
      bubble(p.x - Math.abs(nx) * off, p.y, labels[i], k * (last ? 1.12 : 0.95) * Math.sqrt(cam.z), bubbleBg, bubbleFg, fadeMarks);
    });
    // đầu sáng chạy dọc đường
    if (units > 0 && units < n) drawStar(head.x, head.y, 3.2, { color: rgb.startsWith('255') ? 'gold' : 'cyan', glow: 34, alpha: 1 });
  }

  // ------------------------------------------------------------------ lớp: chòm sao phương Nam
  function drawSouth(t) {
    if (cam.x < SX * 0.25) return;
    const z = cam.z;
    const G = S(STAR.gacrux), A = S(STAR.acrux), Mi = S(STAR.mimosa), Im = S(STAR.imai);
    const P = { x: sx(SX), y: sy(0) };
    const crossP1 = ease.inOut(seg(t, T.cross[0], T.cross[0] + 0.45));
    const crossP2 = ease.inOut(seg(t, T.cross[0] + 0.35, T.cross[1]));
    glowPath([G, A], crossP1, '90,235,215', 4.4 * Math.sqrt(z));
    glowPath([Mi, Im], crossP2, '160,200,255', 3.4 * Math.sqrt(z));
    const lbA = ease.out(seg(t, T.cross[1] - 0.1, T.cross[1] + 0.3)) * (1 - ease.in(seg(t, T.s5Out - 0.3, T.s5Out)));
    shadowText('1 đoạn', A.x - 34, A.y - 14 * z, { size: 30, weight: 800, align: 'right', color: COL.cyan, alpha: lbA * 0.95 });
    drawExtension(t, A, P, 4.5, T.extS, '90,235,215', COL.cyan, COL.navy, ['1', '2', '3', '4', '4,5']);
    // điểm cực Nam (không có sao sáng) — vòng ngắm
    const pa = ease.outBack(seg(t, T.poleS, T.poleS + 0.4));
    if (pa > 0) {
      ctx.save();
      ctx.globalAlpha = clamp(pa);
      ctx.strokeStyle = COL.cyan; ctx.lineWidth = 3.2;
      ctx.beginPath(); ctx.arc(P.x, P.y, 20 * pa, 0, TAU); ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(P.x - 32 * pa, P.y); ctx.lineTo(P.x - 10 * pa, P.y);
      ctx.moveTo(P.x + 10 * pa, P.y); ctx.lineTo(P.x + 32 * pa, P.y);
      ctx.moveTo(P.x, P.y - 32 * pa); ctx.lineTo(P.x, P.y - 10 * pa);
      ctx.moveTo(P.x, P.y + 10 * pa); ctx.lineTo(P.x, P.y + 32 * pa);
      ctx.stroke();
      ctx.restore();
      shadowText('Cực Nam', P.x + 44, P.y + 11, { size: 32, weight: 800, align: 'left', color: COL.cyan, alpha: clamp(pa) });
    }
    const dropP = ease.inOut(seg(t, T.dropS[0], T.dropS[1]));
    if (dropP > 0) {
      const hy = sy(yFar(SX));
      glowPath([{ x: P.x, y: P.y + 34 }, { x: P.x, y: lerp(P.y + 34, hy - 12, dropP) }], 1, '90,235,215', 3.6, 1, [14, 12], -t * 30);
    }
  }

  // ------------------------------------------------------------------ các sao nổi bật
  function drawFeatureStars(t) {
    const z = cam.z;
    for (const [id, s] of Object.entries(STAR)) {
      const x = sx(s.x), y = sy(s.y);
      if (x < -60 || x > W + 60 || y < -60 || y > H + 60) continue;
      const base = clamp(6.4 - 1.25 * s.mag, 1.6, 7.4);
      // trạng thái thường: như sao sáng bình thường
      let r = clamp(3.4 - 0.45 * s.mag, 1.4, 3.6) * (0.8 + 0.2 * z);
      let glow = r * 6, alpha = 0.95, color = 'white', flare = 0, flareRot = 0, glowAlpha = 0.6;
      let hl = 0, pop = 0;
      if (s.grp === 'dip') {
        hl = ease.out(seg(t, DIP_POP[id], DIP_POP[id] + 0.3));
        pop = Math.sin(Math.PI * seg(t, DIP_POP[id], DIP_POP[id] + 0.5));
        if ((id === 'dubhe' || id === 'merak') && t > T.ptr) { color = 'gold'; pop += 0.6 * Math.sin(Math.PI * seg(t, T.ptr, T.ptr + 0.5)); }
      } else if (s.grp === 'crux') {
        hl = ease.out(seg(t, CRUX_POP[id], CRUX_POP[id] + 0.3));
        pop = Math.sin(Math.PI * seg(t, CRUX_POP[id], CRUX_POP[id] + 0.5));
        if (id === 'gacrux' || id === 'acrux') color = t > CRUX_POP[id] ? 'cyan' : 'white';
      } else if (s.grp === 'cen') {
        hl = 0.45 * ease.out(seg(t, T.cross[1], T.cross[1] + 0.5));
      } else if (s.grp === 'umi') {
        hl = 0.15 * ease.out(seg(t, T.polaris + 0.6, T.polaris + 1.6));
      } else if (s.grp === 'pol') {
        const pre = Math.sin(Math.PI * seg(t, T.ext[1] - 0.1, T.ext[1] + 0.6));
        const rev = ease.out(seg(t, T.polaris, T.polaris + 0.5));
        hl = Math.max(0.55 * pre, rev);
        pop = 0.9 * Math.sin(Math.PI * seg(t, T.polaris, T.polaris + 0.6));
        if (rev > 0) { color = 'gold'; flare = (70 + 10 * Math.sin(t * 2.4)) * rev * z; flareRot = t * 0.12; }
      }
      if (hl > 0) {
        const rh = base * (1 + 0.55 * pop) * (0.85 + 0.15 * z);
        r = lerp(r, rh, hl);
        glow = lerp(glow, rh * 10.5 * (1 + 0.4 * pop), hl);
        glowAlpha = lerp(0.6, 1.0, hl);
        if (s.grp === 'dip' || s.grp === 'crux') flare = Math.max(flare, hl * (15 + 5 * Math.sin(t * 2.6 + s.x * 0.05) + pop * 50) * z);
      }
      if (s.grp === 'pol' && t > T.polaris) {
        // nhịp "thở" nhẹ
        const br = 1 + 0.08 * Math.sin(t * 3.1);
        r *= br; glow *= br;
      }
      drawStar(x, y, r, { color, glow, alpha, flare, flareRot, glowAlpha, flareAlpha: 0.85 });
    }
    // vòng toả của Sao Bắc Cực + nhãn
    const P = S(STAR.polaris);
    for (const [t0, maxR] of [[T.polaris, 150], [T.polaris + 0.25, 100], [T.ext[1], 70]]) {
      const u = seg(t, t0, t0 + 0.9);
      if (u > 0 && u < 1) {
        ctx.save();
        ctx.globalAlpha = 0.8 * (1 - u);
        ctx.strokeStyle = COL.gold; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(P.x, P.y, 14 + maxR * ease.out(u) * cam.z, 0, TAU); ctx.stroke();
        ctx.restore();
      }
    }
    const la = ease.out(seg(t, T.polaris + 0.2, T.polaris + 0.6));
    if (la > 0 && cam.x < SX * 0.6) {
      const k = ease.outBack(seg(t, T.polaris + 0.2, T.polaris + 0.55));
      ctx.save();
      ctx.translate(P.x - 34 * cam.z, P.y - 22);
      ctx.scale(k, k);
      shadowText('SAO BẮC CỰC', 0, 0, { size: 38, weight: 800, ls: 2, align: 'right', color: COL.gold, alpha: la, shadow: 'rgba(0,0,10,0.9)', blur: 18 });
      ctx.restore();
    }
  }

  // ------------------------------------------------------------------ lớp: mặt đất
  function pine(x, by, h, w, color) {
    const bw = h * w;
    ctx.fillStyle = color;
    ctx.fillRect(x - h * 0.025, by - h * 0.14, h * 0.05, h * 0.16);
    ctx.beginPath();
    const tiers = 4;
    for (let i = 0; i < tiers; i++) {
      const yb = by - h * 0.1 - i * h * 0.21;
      const half = bw * (1 - i * 0.2) / 2;
      const top = yb - h * 0.36;
      ctx.moveTo(x - half, yb); ctx.lineTo(x, top); ctx.lineTo(x + half, yb);
    }
    ctx.closePath();
    ctx.fill();
  }
  function layerPoly(fn, p, color, rim) {
    ctx.beginPath();
    ctx.moveTo(-20, H + 20);
    for (let x = -20; x <= W + 20; x += 12) ctx.lineTo(x, sy(fn(wxOf(x, p)), p));
    ctx.lineTo(W + 20, H + 20);
    ctx.closePath();
    ctx.fillStyle = color; ctx.fill();
    if (rim) {
      ctx.beginPath();
      for (let x = -20; x <= W + 20; x += 12) { const y = sy(fn(wxOf(x, p)), p); x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); }
      ctx.strokeStyle = rim; ctx.lineWidth = 2; ctx.stroke();
    }
  }
  function drawGround(t) {
    const z = cam.z;
    if (sy(yFar(0) - 60) > H) return; // mặt đất ở ngoài khung
    layerPoly(yFar, 1, '#1a2250', 'rgba(140,160,255,0.16)');
    // đồi giữa + cây
    for (const tr of MID_TREES) {
      const x = sx(tr.x, P_MID);
      if (x < -120 || x > W + 120) continue;
      pine(x, sy(yMid(tr.x) + 14, P_MID), tr.h * z, tr.w, '#0f1638');
    }
    layerPoly(yMid, P_MID, '#0f1638', 'rgba(140,160,255,0.10)');
    // tiền cảnh
    for (const tr of NEAR_TREES) {
      const x = sx(tr.x, P_NEAR);
      if (x < -260 || x > W + 260) continue;
      pine(x, sy(yNear(tr.x) + 30, P_NEAR), tr.h * z, tr.w, '#070a1d');
    }
    layerPoly(yNear, P_NEAR, '#080c22', 'rgba(140,160,255,0.12)');
    // cỏ
    ctx.fillStyle = '#080c22';
    for (const g of TUFTS) {
      const x = sx(g.x, P_NEAR);
      if (x < -20 || x > W + 20) continue;
      const y = sy(yNear(g.x), P_NEAR) + 2;
      const h = g.h * z;
      ctx.beginPath();
      ctx.moveTo(x - 7 * z, y); ctx.lineTo(x - 5 * z - g.s * 4, y - h * 0.8); ctx.lineTo(x - 2 * z, y);
      ctx.moveTo(x - 3 * z, y); ctx.lineTo(x + g.s * 3, y - h); ctx.lineTo(x + 2 * z, y);
      ctx.moveTo(x + 1 * z, y); ctx.lineTo(x + 6 * z + g.s * 3, y - h * 0.7); ctx.lineTo(x + 6 * z, y);
      ctx.fill();
    }
    drawTent(t);
  }
  function drawTent(t) {
    const lx = -392;
    const x = sx(lx, P_NEAR);
    if (x < -300 || x > W + 300) return;
    const z = cam.z, y = sy(yNear(lx) + 22, P_NEAR);
    const w = 236 * z, h = 150 * z;
    const flick = 0.85 + 0.08 * Math.sin(t * 7.3) + 0.07 * Math.sin(t * 12.1 + 1);
    // quầng ấm trên mặt đất
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const rg = ctx.createRadialGradient(x, y - 30 * z, 10, x, y - 30 * z, 230 * z);
    rg.addColorStop(0, `rgba(255,150,70,${0.34 * flick})`);
    rg.addColorStop(1, 'rgba(255,120,50,0)');
    ctx.fillStyle = rg;
    ctx.fillRect(x - 232 * z, y - 262 * z, 464 * z, 464 * z);
    ctx.restore();
    // dây néo
    ctx.strokeStyle = 'rgba(150,170,255,0.25)'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(x, y - h); ctx.lineTo(x - w * 0.78, y + 4); ctx.moveTo(x, y - h); ctx.lineTo(x + w * 0.78, y + 4); ctx.stroke();
    // thân lều
    ctx.fillStyle = '#0d1435';
    ctx.beginPath(); ctx.moveTo(x - w / 2, y); ctx.lineTo(x - 8 * z, y - h); ctx.lineTo(x + 8 * z, y - h); ctx.lineTo(x + w / 2, y); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = 'rgba(150,170,255,0.3)'; ctx.lineWidth = 2; ctx.stroke();
    // cửa lều sáng
    const lg = ctx.createLinearGradient(0, y - h * 0.7, 0, y);
    lg.addColorStop(0, `rgba(255,214,140,${flick})`);
    lg.addColorStop(1, `rgba(255,140,60,${flick})`);
    ctx.fillStyle = lg;
    ctx.beginPath(); ctx.moveTo(x - 40 * z, y); ctx.lineTo(x, y - h * 0.7); ctx.lineTo(x + 40 * z, y); ctx.closePath(); ctx.fill();
  }

  // Người đứng quay lưng (2D), armT: 0 = buông tay, 1 = dang ngang
  function drawPerson(fx, fy, s, armT) {
    ctx.save();
    ctx.translate(fx, fy); ctx.scale(s, s);
    const parts = [];
    let p = new Path2D(); p.roundRect(-46, -144, 40, 144, 16); p.roundRect(6, -144, 40, 144, 16); parts.push(p);
    p = new Path2D(); p.ellipse(-27, -8, 31, 13, 0, 0, TAU); p.ellipse(27, -8, 31, 13, 0, 0, TAU); parts.push(p);
    p = new Path2D(); p.roundRect(-68, -262, 136, 148, [42, 42, 20, 20]); parts.push(p);
    p = new Path2D(); p.roundRect(-15, -292, 30, 40, 8); p.arc(0, -318, 38, 0, TAU); parts.push(p);
    p = new Path2D(); p.arc(0, -328, 39, Math.PI, 0); p.closePath(); p.roundRect(-40, -334, 80, 15, 7); p.arc(0, -374, 10, 0, TAU); parts.push(p);
    const th = lerp(0.14, Math.PI / 2, armT);
    for (const side of [-1, 1]) {
      const m = new DOMMatrix().translate(side * 56, -248).rotate(-side * th * 180 / Math.PI);
      const arm = new Path2D(); arm.roundRect(-16, -8, 32, 158, 16); arm.arc(0, 156, 17, 0, TAU);
      p = new Path2D(); p.addPath(arm, m); parts.push(p);
    }
    ctx.lineJoin = 'round';
    ctx.strokeStyle = 'rgba(150,180,255,0.36)'; ctx.lineWidth = 5;
    for (const q of parts) ctx.stroke(q);
    ctx.fillStyle = '#04060f';
    for (const q of parts) ctx.fill(q);
    // ba lô + tấm cuộn ngủ (tối, viền rất nhẹ để không thành "cái hộp")
    ctx.strokeStyle = 'rgba(150,180,255,0.13)'; ctx.lineWidth = 2;
    ctx.fillStyle = '#0a102b';
    ctx.beginPath(); ctx.roundRect(-50, -252, 100, 134, [34, 34, 18, 18]); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#0d1436';
    ctx.beginPath(); ctx.roundRect(-64, -280, 128, 32, 16); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = 'rgba(150,180,255,0.10)';
    ctx.beginPath(); ctx.moveTo(-30, -280); ctx.lineTo(-30, -248); ctx.moveTo(30, -280); ctx.lineTo(30, -248); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-42, -168); ctx.quadraticCurveTo(0, -158, 42, -168); ctx.stroke();
    ctx.restore();
  }

  function personPos() {
    const lx = wxOf(W / 2, P_NEAR);
    return { x: W / 2, y: sy(yNear(lx) + (PERSON_FEET_WY - yNear(0)), P_NEAR), s: cam.z };
  }

  // Bước 4: dang tay chỉ Đông/Tây, sau lưng là Nam
  function drawCompass(t, pp) {
    const vis = 1 - ease.in(seg(t, T.s4Out - 0.3, T.pan[0] + 0.3));
    if (t < T.ring || vis <= 0) return;
    const s = pp.s;
    const ra = ease.out(seg(t, T.ring, T.ring + 0.5)) * vis;
    ctx.save();
    ctx.globalAlpha = ra * 0.75;
    ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = 3;
    ctx.setLineDash([10, 9]);
    ctx.beginPath(); ctx.ellipse(pp.x, pp.y - 4, 190 * s * ra, 48 * s * ra, 0, 0, TAU); ctx.stroke();
    ctx.restore();
  }
  function drawDirections(t, pp) {
    const vis = 1 - ease.in(seg(t, T.s4Out - 0.3, T.pan[0] + 0.25));
    if (t < Math.min(T.dirW, T.dirE, T.dirS) || vis <= 0) return;
    const s = pp.s;
    const yA = pp.y - 248 * s;
    const hx = 232 * s;
    const pw = ease.out(seg(t, T.dirW, T.dirW + 0.4));
    const pe = ease.out(seg(t, T.dirE, T.dirE + 0.4));
    const ps = ease.out(seg(t, T.dirS, T.dirS + 0.4));
    arrow(pp.x - hx, yA, pp.x - hx - 150, yA, pw, '#fff', 8, vis);
    arrow(pp.x + hx, yA, pp.x + hx + 150, yA, pe, '#fff', 8, vis);
    arrow(pp.x, pp.y + 20, pp.x, pp.y + 112, ps, '#fff', 8, vis);
    const k = u => ease.outBack(u);
    pill(pp.x - hx - 120, yA - 70, 'TÂY', { size: 40, bg: '#F2F5FF', fg: COL.navy, alpha: clamp(pw) * vis, scale: k(seg(t, T.dirW + 0.1, T.dirW + 0.45)) });
    pill(pp.x + hx + 120, yA - 70, 'ĐÔNG', { size: 40, bg: '#F2F5FF', fg: COL.navy, alpha: clamp(pe) * vis, scale: k(seg(t, T.dirE + 0.1, T.dirE + 0.45)) });
    pill(pp.x, pp.y + 168, 'NAM', { size: 40, bg: '#F2F5FF', fg: COL.navy, alpha: clamp(ps) * vis, scale: k(seg(t, T.dirS + 0.1, T.dirS + 0.45)) });
  }

  // Nhãn hướng trên đường chân trời
  function drawHorizonMarkers(t) {
    const outroDim = 1 - 0.85 * ease.out(seg(t, T.outro, T.outro + 0.5));
    const nA = ease.out(seg(t, T.markerN, T.markerN + 0.3));
    if (nA > 0 && cam.x < SX * 0.6) {
      const x = sx(0), y = sy(yFar(0));
      let sc = ease.outBack(seg(t, T.markerN, T.markerN + 0.4));
      sc *= 1 + 0.16 * Math.sin(Math.PI * seg(t, T.dirN, T.dirN + 0.45));
      pill(x, y - 52, 'BẮC', { size: 42, bg: COL.red, fg: '#fff', alpha: nA, scale: sc, tail: true, glow: 'rgba(255,77,94,0.65)' });
    }
    const sA = ease.out(seg(t, T.markerS, T.markerS + 0.3));
    if (sA > 0) {
      const x = sx(SX), y = sy(yFar(SX));
      const sc = ease.outBack(seg(t, T.markerS, T.markerS + 0.4));
      pill(x, y - 52, 'NAM', { size: 42, bg: COL.cyan, fg: COL.navy, alpha: sA * outroDim, scale: sc, tail: true, glow: 'rgba(62,224,200,0.6)' });
    }
  }

  // ------------------------------------------------------------------ chữ
  const layoutCache = new Map();
  function layoutRich(key, segs, size, weight, maxW) {
    const ck = key + '|' + size;
    if (layoutCache.has(ck)) return layoutCache.get(ck);
    ctx.font = font(weight, size);
    ctx.letterSpacing = '0px';
    const words = [];
    for (const [txt, color] of segs) {
      for (const piece of txt.split(/(\n)/)) {
        if (piece === '\n') { words.push({ br: true }); continue; }
        for (const part of piece.split(/(\s+)/)) if (part) words.push({ t: part, c: color || COL.white, sp: /^\s+$/.test(part) });
      }
    }
    const lines = [[]]; let lw = 0;
    for (const w of words) {
      if (w.br) { lines.push([]); lw = 0; continue; }
      const ww = ctx.measureText(w.t).width;
      const cur = lines[lines.length - 1];
      if (!w.sp && lw + ww > maxW && cur.length) { lines.push([]); lw = 0; }
      if (w.sp && lines[lines.length - 1].length === 0) continue;
      lines[lines.length - 1].push({ ...w, w: ww }); lw += ww;
    }
    const out = lines.map(l => { while (l.length && l[l.length - 1].sp) l.pop(); return { words: l, width: l.reduce((a, b) => a + b.w, 0) }; });
    layoutCache.set(ck, out);
    return out;
  }
  // Vẽ dòng chữ nhiều màu, từng từ trượt lên khi xuất hiện
  function richText(key, segs, cy, o, t, tin) {
    const lines = layoutRich(key, segs, o.size, o.weight, o.maxW || 960);
    const lh = o.size * (o.lh || 1.2);
    let y = cy;
    let wi = 0;
    ctx.save();
    ctx.font = font(o.weight, o.size);
    ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
    ctx.shadowColor = 'rgba(0,0,14,0.75)'; ctx.shadowBlur = 18; ctx.shadowOffsetY = 2;
    for (const line of lines) {
      let x = W / 2 - line.width / 2;
      for (const w of line.words) {
        if (!w.sp) {
          const u = ease.out(seg(t, tin + wi * (o.stagger || 0.045), tin + wi * (o.stagger || 0.045) + 0.42));
          if (u > 0) {
            ctx.globalAlpha = u * o.alpha;
            ctx.fillStyle = w.c;
            ctx.fillText(w.t, x, y + (1 - u) * 26 + o.dy);
          }
          wi++;
        }
        x += w.w;
      }
      y += lh;
    }
    ctx.restore();
    return lines.length;
  }

  // cỡ chữ lớn nhất (từ max xuống min) để cả câu nằm trên một dòng; không vừa thì giữ max và xuống dòng
  const fitCache = new Map();
  function fitSize(segs, max, min, weight, maxW) {
    const key = segs.map(x => x[0]).join('');
    if (fitCache.has(key)) return fitCache.get(key);
    let size = max;
    for (let sz = max; sz >= min; sz -= 2) {
      ctx.font = font(weight, sz);
      ctx.letterSpacing = '0px';
      if (ctx.measureText(key).width <= maxW) { size = sz; break; }
      if (sz - 2 < min) size = max;
    }
    fitCache.set(key, size);
    return size;
  }

  const CAPTIONS = [
    { key: 's1', tin: T.s1In, tout: T.s1Out, chip: 'BƯỚC 1', chipBg: COL.gold,
      head: [['Tìm chòm '], ['Bắc Đẩu', COL.gold]], sub: [['7 ngôi sao sáng xếp hình cái gáo', COL.sub]] },
    { key: 's2', tin: T.s2In, tout: T.s2Out, chip: 'BƯỚC 2', chipBg: COL.gold,
      head: [['Nối '], ['2 sao', COL.gold], [' ở mép ngoài gáo']], sub: [['rồi kéo dài thêm khoảng 5 lần đoạn đó', COL.sub]] },
    { key: 's3', tin: T.s3In, tout: T.s3Out, chip: 'BƯỚC 3', chipBg: COL.gold,
      head: [['Đó là '], ['Sao Bắc Cực', COL.gold]], sub: [['Gần như đứng yên, luôn chỉ hướng ', COL.sub], ['Bắc', '#FF8A95']] },
    { key: 's4', tin: T.s4In, tout: T.s4Out, chip: 'BƯỚC 4', chipBg: COL.gold,
      head: [['Hướng mặt về '], ['Sao Bắc Cực', COL.gold]], sub: [['Dang hai tay để biết các hướng còn lại', COL.sub]] },
    { key: 's5', tin: T.s5In, tout: T.s5Out, chip: 'Ở NAM BÁN CẦU?', chipBg: COL.cyan,
      head: [['Tìm chòm '], ['Nam Thập Tự', COL.cyan]], sub: [['Kéo dài trục dọc khoảng 4,5 lần,\ngióng thẳng xuống là hướng ', COL.sub], ['Nam', COL.cyan]] }
  ];
  function drawCaptions(t) {
    let scrim = 0;
    for (const c of CAPTIONS) scrim = Math.max(scrim, inOutVis(t, c.tin - 0.15, c.tout + 0.1, 0.4, 0.4));
    if (scrim > 0) {
      const g = ctx.createLinearGradient(0, 0, 0, 660);
      g.addColorStop(0, `rgba(4,6,20,${0.86 * scrim})`);
      g.addColorStop(0.55, `rgba(4,6,20,${0.55 * scrim})`);
      g.addColorStop(1, 'rgba(4,6,20,0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, 660);
    }
    for (const c of CAPTIONS) {
      if (t < c.tin - 0.05 || t > c.tout + 0.05) continue;
      const out = ease.in(seg(t, c.tout - 0.32, c.tout));
      const alpha = 1 - out, dy = -16 * out;
      const ck = ease.outBack(seg(t, c.tin, c.tin + 0.38));
      pill(W / 2, 214 + dy, c.chip, { size: 32, bg: c.chipBg, fg: COL.navy, alpha: alpha * clamp(ck * 1.4), scale: 0.6 + 0.4 * ck, ls: 4 });
      const hs = fitSize(c.head, 70, 58, 800, 960);
      const n = richText(c.key + 'h', c.head, 336, { size: hs, weight: 800, alpha, dy, maxW: 960, lh: 1.16 }, t, c.tin + 0.1);
      richText(c.key + 's', c.sub, 336 + n * 81 + 8, { size: 41, weight: 600, alpha, dy, maxW: 940, lh: 1.3, stagger: 0.03 }, t, c.tin + 0.3);
    }
  }

  function drawTitle(t) {
    if (t > T.titleOut + 0.1) return;
    const out = ease.in(seg(t, T.titleOut - 0.45, T.titleOut));
    const a = 1 - out, dy = -70 * out;
    const ck = ease.outBack(seg(t, T.titleIn, T.titleIn + 0.4));
    pill(W / 2, 520 + dy, 'MẸO SINH TỒN', { size: 32, bg: COL.cyan, fg: COL.navy, alpha: a * clamp(ck * 1.4), scale: 0.6 + 0.4 * ck, ls: 5 });
    const u1 = ease.out(seg(t, T.titleIn + 0.15, T.titleIn + 0.65));
    const u2 = ease.out(seg(t, T.titleIn + 0.32, T.titleIn + 0.82));
    const u3 = ease.out(seg(t, T.titleIn + 0.6, T.titleIn + 1.1));
    ctx.save();
    ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    ctx.shadowColor = 'rgba(0,0,16,0.8)'; ctx.shadowBlur = 26; ctx.shadowOffsetY = 3;
    // "TÌM HƯỚNG" chữ vàng chuyển sắc
    ctx.font = font(800, 136);
    ctx.letterSpacing = '2px';
    const g = ctx.createLinearGradient(0, 560 + dy, 0, 690 + dy);
    g.addColorStop(0, '#FFE9A8'); g.addColorStop(1, '#FFB52E');
    ctx.fillStyle = g;
    ctx.globalAlpha = a * u1;
    const sc1 = 0.85 + 0.15 * ease.outBack(seg(t, T.titleIn + 0.15, T.titleIn + 0.6));
    ctx.save(); ctx.translate(W / 2, 690 + dy + (1 - u1) * 40); ctx.scale(sc1, sc1); ctx.fillText('TÌM HƯỚNG', 0, 0); ctx.restore();
    ctx.letterSpacing = '1px';
    ctx.font = font(800, 84);
    ctx.fillStyle = '#fff';
    ctx.globalAlpha = a * u2;
    ctx.fillText('BẰNG CÁC VÌ SAO', W / 2, 800 + dy + (1 - u2) * 34);
    ctx.letterSpacing = '0px';
    ctx.font = font(600, 46);
    ctx.fillStyle = COL.sub;
    ctx.globalAlpha = a * u3;
    ctx.fillText('Không cần la bàn!', W / 2, 886 + dy + (1 - u3) * 24);
    ctx.restore();
    ctx.letterSpacing = '0px';
    // vài ngôi sao lấp lánh trang trí
    const sp = [[214, 612, 0.0], [874, 560, 0.35], [930, 842, 0.7], [150, 860, 1.0]];
    for (const [x, y, d] of sp) {
      const u = seg(t, T.titleIn + 0.5 + d * 0.5, T.titleIn + 0.9 + d * 0.5);
      if (u <= 0) continue;
      const tw = 0.75 + 0.25 * Math.sin(t * 5 + d * 9);
      drawStar(x, y + dy, 2.6, { color: 'gold', glow: 22 * tw, flare: 30 * ease.outBack(u) * tw, flareRot: d, alpha: a * clamp(u * 2) });
    }
  }

  // ------------------------------------------------------------------ kết: thẻ ghi nhớ
  function miniDipper(x, y, sc, color) {
    const ids = DIPPER;
    const pts = {};
    const xs = ids.map(id => STAR[id].x), ys = ids.map(id => STAR[id].y);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    for (const id of ids) pts[id] = { x: x + (STAR[id].x - cx) * sc, y: y + (STAR[id].y - cy) * sc };
    ctx.save();
    ctx.strokeStyle = color; ctx.lineWidth = 3; ctx.lineJoin = 'round'; ctx.globalAlpha *= 0.85;
    ctx.beginPath(); DIP_PATH.forEach((id, i) => (i ? ctx.lineTo(pts[id].x, pts[id].y) : ctx.moveTo(pts[id].x, pts[id].y))); ctx.stroke();
    ctx.fillStyle = '#fff';
    for (const id of ids) { ctx.beginPath(); ctx.arc(pts[id].x, pts[id].y, 5, 0, TAU); ctx.fill(); }
    ctx.restore();
  }
  function miniCross(x, y, sc, color) {
    const ids = CRUX;
    const xs = ids.map(id => STAR[id].x), ys = ids.map(id => STAR[id].y);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    const P = id => ({ x: x + (STAR[id].x - cx) * sc, y: y + (STAR[id].y - cy) * sc });
    ctx.save();
    ctx.strokeStyle = color; ctx.lineWidth = 3; ctx.lineCap = 'round'; ctx.globalAlpha *= 0.85;
    ctx.beginPath();
    let a = P('gacrux'), b = P('acrux'); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
    a = P('mimosa'); b = P('imai'); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
    ctx.stroke();
    ctx.fillStyle = '#fff';
    for (const id of ids) { const p = P(id); ctx.beginPath(); ctx.arc(p.x, p.y, id === 'ginan' ? 3.5 : 5.5, 0, TAU); ctx.fill(); }
    ctx.restore();
  }
  function drawOutro(t) {
    if (t < T.outro) return;
    const u = ease.out(seg(t, T.outro, T.outro + 0.55));
    ctx.fillStyle = `rgba(3,5,16,${0.62 * u})`;
    ctx.fillRect(0, 0, W, H);
    const top = 540 + (1 - u) * 90, left = 90, cw = 900, ch = 800;
    ctx.save();
    ctx.globalAlpha = u;
    ctx.shadowColor = 'rgba(0,0,0,0.5)'; ctx.shadowBlur = 50; ctx.shadowOffsetY = 12;
    ctx.fillStyle = 'rgba(14,18,50,0.9)';
    ctx.beginPath(); ctx.roundRect(left, top, cw, ch, 40); ctx.fill();
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ctx.strokeStyle = 'rgba(255,255,255,0.14)'; ctx.lineWidth = 2; ctx.stroke();
    ctx.restore();
    pill(W / 2, top + 86, 'GHI NHỚ', { size: 32, bg: COL.gold, fg: COL.navy, ls: 5, alpha: u, scale: 0.7 + 0.3 * ease.outBack(seg(t, T.outro + 0.1, T.outro + 0.5)) });
    const rows = [
      { y: top + 182, d: 0.25, lbl: 'BẮC BÁN CẦU', lc: COL.gold, main: 'Sao Bắc Cực', rest: 'chỉ hướng ', key: 'Bắc', kc: '#FF7A87', icon: 'dip' },
      { y: top + 406, d: 0.45, lbl: 'NAM BÁN CẦU', lc: COL.cyan, main: 'Nam Thập Tự', rest: 'chỉ hướng ', key: 'Nam', kc: COL.cyan, icon: 'cross' }
    ];
    for (const r of rows) {
      const v = ease.out(seg(t, T.outro + r.d, T.outro + r.d + 0.45));
      if (v <= 0) continue;
      const off = (1 - v) * 30;
      ctx.save();
      ctx.globalAlpha = v;
      // ô biểu tượng
      ctx.fillStyle = 'rgba(255,255,255,0.06)';
      ctx.beginPath(); ctx.roundRect(left + 50 + off, r.y, 190, 172, 28); ctx.fill();
      if (r.icon === 'dip') miniDipper(left + 145 + off, r.y + 86, 0.2, COL.gold);
      else miniCross(left + 145 + off, r.y + 86, 0.55, COL.cyan);
      ctx.restore();
      const tx = left + 280 + off;
      shadowText(r.lbl, tx, r.y + 40, { size: 30, weight: 800, ls: 4, align: 'left', color: r.lc, alpha: v, blur: 0 });
      shadowText(r.main, tx, r.y + 106, { size: 58, weight: 800, align: 'left', color: '#fff', alpha: v, blur: 0 });
      ctx.save();
      ctx.font = font(600, 42);
      const rw = ctx.measureText(r.rest).width;
      ctx.restore();
      shadowText(r.rest, tx, r.y + 160, { size: 42, weight: 600, align: 'left', color: COL.sub, alpha: v, blur: 0 });
      shadowText(r.key, tx + rw, r.y + 160, { size: 42, weight: 800, align: 'left', color: r.kc, alpha: v, blur: 0 });
    }
    // gạch ngăn
    ctx.save();
    ctx.globalAlpha = ease.out(seg(t, T.outro + 0.35, T.outro + 0.8));
    ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(left + 50, top + 380); ctx.lineTo(left + cw - 50, top + 380); ctx.stroke();
    ctx.restore();
    const fv = ease.out(seg(t, T.outro + 0.75, T.outro + 1.2));
    ctx.save();
    ctx.globalAlpha = fv;
    ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(left + 50, top + 616); ctx.lineTo(left + cw - 50, top + 616); ctx.stroke();
    ctx.restore();
    shadowText('Lưu lại để dùng khi cần nhé!', W / 2, top + 712 - (1 - fv) * 16, { size: 44, weight: 800, color: COL.gold, alpha: fv, blur: 0 });
  }

  // ------------------------------------------------------------------ hậu kỳ
  // Độ dịch chuyển trên màn hình của một lớp (thị sai p) trong thời gian "màn trập" 0,35 khung
  function camShift(t, p) {
    const a = camAt(t - 0.35 / FPS);
    return { dx: -(cam.x - a.x) * cam.z * p, dy: -(cam.y - a.y) * cam.z * p };
  }
  const blurSamples = len => Math.min(16, Math.ceil(len / 2.5) + 1);
  // Nhoè chuyển động cho cả khung hình khi máy quay lia nhanh
  function motionBlur(t) {
    const { dx, dy } = camShift(t, 1);
    const len = Math.hypot(dx, dy);
    if (len < 3) return;
    const n = blurSamples(len);
    bctx.setTransform(1, 0, 0, 1, 0, 0);
    bctx.globalAlpha = 1;
    bctx.globalCompositeOperation = 'copy';
    bctx.drawImage(canvas, 0, 0);
    bctx.globalCompositeOperation = 'source-over';
    for (let i = 0; i < n; i++) {
      const f = i / (n - 1) - 0.5;
      ctx.globalAlpha = 1 / (i + 1);
      ctx.drawImage(BUF, dx * f, dy * f);
    }
    ctx.globalAlpha = 1;
  }
  // Nhân vật đứng giữa khung theo chiều ngang, chỉ nhoè theo chiều dọc khi máy quay ngước lên/xuống
  const PCAN = document.createElement('canvas');
  PCAN.width = W; PCAN.height = H;
  const pctx = PCAN.getContext('2d');
  function drawPersonLayer(t, pp, armT) {
    const { dy } = camShift(t, P_NEAR);
    if (Math.abs(dy) < 3) { drawPerson(pp.x, pp.y, pp.s, armT); return; }
    pctx.setTransform(1, 0, 0, 1, 0, 0);
    pctx.clearRect(0, 0, W, H);
    ctx = pctx; drawPerson(pp.x, pp.y, pp.s, armT); ctx = mainCtx;
    const n = blurSamples(Math.abs(dy));
    bctx.setTransform(1, 0, 0, 1, 0, 0);
    bctx.globalCompositeOperation = 'source-over';
    bctx.clearRect(0, 0, W, H);
    bctx.globalCompositeOperation = 'lighter';
    bctx.globalAlpha = 1 / n;
    for (let i = 0; i < n; i++) bctx.drawImage(PCAN, 0, dy * (i / (n - 1) - 0.5));
    bctx.globalAlpha = 1;
    bctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(BUF, 0, 0);
  }

  // ------------------------------------------------------------------ một khung hình
  function renderFrame(t) {
    t = clamp(t, 0, DURATION - 1e-4);
    cam = camAt(t);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    ctx.letterSpacing = '0px';

    drawSky();
    drawBgStars(t);
    drawTrails(t);
    drawNorth(t);
    drawSouth(t);
    drawFeatureStars(t);
    drawGround(t);
    drawHorizonMarkers(t);
    motionBlur(t);

    const pp = personPos();
    if (pp.y - 400 * pp.s < H) {
      drawCompass(t, pp);
      drawPersonLayer(t, pp, ease.inOut(seg(t, T.arms[0], T.arms[1])) * (1 - ease.inOut(seg(t, T.s4Out - 0.2, T.pan[0] + 0.5))));
      drawDirections(t, pp);
    }

    drawMeteor(t, T.meteor, 960, 210, 600, 470, 0.65);
    drawMeteor(t, T.meteor2, 330, 300, 110, 430, 0.5);
    drawTitle(t);
    drawCaptions(t);
    drawOutro(t);

    ctx.drawImage(VIGNETTE, 0, 0);
    ctx.globalAlpha = 0.035;
    ctx.drawImage(NOISE, 0, 0);
    ctx.globalAlpha = 1;
    const fade = Math.max(1 - seg(t, 0, 0.2), seg(t, T.fadeOut[0], T.fadeOut[1]));
    if (fade > 0) { ctx.fillStyle = `rgba(0,0,0,${fade})`; ctx.fillRect(0, 0, W, H); }
  }

  // ------------------------------------------------------------------ khởi động
  async function boot() {
    const sample = 'ÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ aăâđeêoôơuư 0123456789–~,!?';
    try {
      await Promise.all([500, 600, 700, 800].map(w => document.fonts.load(`${w} 40px BVP`, sample)));
      await document.fonts.ready;
    } catch (e) { console.warn('font load', e); }
    window.renderFrame = renderFrame;
    window.CUES = CUES;
    window.VIDEO = { W, H, FPS, DURATION };
    window.ready = true;

    const params = new URLSearchParams(location.search);
    if (params.has('render')) { document.body.classList.add('render'); return; }
    if (params.has('t')) { renderFrame(parseFloat(params.get('t'))); return; }
    // chế độ xem thử trong trình duyệt
    let start = performance.now(), paused = false, pauseAt = 0;
    const loop = now => {
      if (!paused) renderFrame(((now - start) / 1000) % DURATION);
      requestAnimationFrame(loop);
    };
    canvas.addEventListener('click', () => { start = performance.now(); paused = false; });
    window.addEventListener('keydown', e => {
      if (e.code !== 'Space') return;
      e.preventDefault();
      if (paused) { start = performance.now() - pauseAt * 1000; paused = false; }
      else { pauseAt = ((performance.now() - start) / 1000) % DURATION; paused = true; }
    });
    requestAnimationFrame(loop);
  }
  boot();
})();
