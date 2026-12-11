#!/usr/bin/env python3
"""Tổng hợp toàn bộ âm thanh cho video "Động cơ 2 kỳ".

Nhạc nền (112 BPM) + tiếng máy / tiếng nổ + hiệu ứng UI, đồng bộ với build/timeline.json
(do render.cjs xuất từ chính hoạt hình).  Dùng: python3 audio.py timeline.json out.wav [voice.wav]
voice.wav (tuỳ chọn, do narration.py tạo): lời thuyết minh; nhạc & hiệu ứng tự hạ xuống khi có giọng.
"""
import json
import sys
import wave

import numpy as np
from scipy import ndimage, signal

SR = 44100
tl = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
VOICE = sys.argv[3] if len(sys.argv) > 3 else None
DUR = tl['duration']
N = int((DUR + 0.3) * SR)
rng = np.random.default_rng(2026)

theta = np.array(tl['theta'])
TT = np.arange(len(theta)) * 0.01
BANGS = [b['t'] for b in tl['bangs']]
CUES = tl['cues']
MK = tl.get('marks') or {}


def mark(k, default):
    """Mốc cảnh (giây video) do anim.js xuất; bản cũ không có thì dùng giờ gốc."""
    v = MK.get(k)
    return default if v is None else v


T_BREAK1, T_RISE1, T_BREAK2, T_RISE2 = mark('break1', 15.2), mark('rise1', 15.65), mark('break2', 32.4), mark('rise2', 32.45)
T_EX0, T_EX1, T_RECAP = mark('explain0', 15.0), mark('explain1', 35.0), mark('recap', 35.0)
T_PUTT_SOFT, T_OHAT_END, T_OUTRO = mark('puttSoft', 41.4), mark('ohatEnd', 41.5), mark('outro', 50.5)


def crossings(level, lo=0.0, hi=1e9):
    """Các thời điểm góc quay vượt qua k*360 + level (độ)."""
    k = np.floor((theta - level) / 360)
    res = []
    for i in np.nonzero(np.diff(k) > 0)[0]:
        target = k[i + 1] * 360 + level
        t = TT[i] + (target - theta[i]) / (theta[i + 1] - theta[i]) * 0.01
        if lo <= t <= hi:
            res.append(float(t))
    return res


# ---------------------------------------------------------------- DSP helpers
def tt(n):
    return np.arange(n) / SR


def noise(n):
    return rng.standard_normal(n)


def lp(x, fc, order=2):
    b, a = signal.butter(order, min(fc, SR * 0.45) / (SR / 2), 'low')
    return signal.lfilter(b, a, x)


def hp(x, fc, order=2):
    b, a = signal.butter(order, fc / (SR / 2), 'high')
    return signal.lfilter(b, a, x)


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi, SR * 0.45) / (SR / 2)], 'band')
    return signal.lfilter(b, a, x)


def peak(x, f0, q):
    b, a = signal.iirpeak(f0, q, fs=SR)
    return signal.lfilter(b, a, x)


def svf_bp(x, fc, q=1.0):
    """Lọc dải thông với tần số cắt thay đổi theo thời gian (Chamberlin SVF)."""
    f = 2 * np.sin(np.pi * np.clip(fc, 20, SR / 7) / SR)
    damp = 1.0 / q
    low = band = 0.0
    out = np.empty_like(x)
    for i in range(len(x)):
        high = x[i] - low - damp * band
        band += f[i] * high
        low += f[i] * band
        out[i] = band
    return out


def saw(freq, n, phase0=0.0):
    """Sóng răng cưa chống răng cưa (PolyBLEP)."""
    dt = np.broadcast_to(np.asarray(freq, float) / SR, (n,)).copy()
    ph = (phase0 + np.cumsum(dt)) % 1.0
    y = 2 * ph - 1
    m = ph < dt
    t1 = ph[m] / dt[m]
    y[m] -= t1 + t1 - t1 * t1 - 1
    m = ph > 1 - dt
    t2 = (ph[m] - 1) / dt[m]
    y[m] -= t2 * t2 + t2 + t2 + 1
    return y


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def sweep_sin(f, n):
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, (n,))) / SR)


# ---------------------------------------------------------------- buses
music = np.zeros((2, N))
sfx = np.zeros((2, N))


def place(bus, t, x, gain=1.0, pan=0.0):
    if x.ndim == 1:
        a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
        x = np.vstack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2)
    i0 = int(round(t * SR))
    if i0 < 0:
        x = x[:, -i0:]
        i0 = 0
    n = min(x.shape[1], N - i0)
    if n > 0:
        bus[:, i0:i0 + n] += gain * x[:, :n]


def stereo_pan_sweep(x, p0, p1):
    p = np.linspace(p0, p1, len(x))
    a = (p + 1) * np.pi / 4
    return np.vstack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2)


def make_ir(dur=2.4, tau=0.55, lpf=5500, seed=1):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    e = np.exp(-tt(n) / tau) * np.minimum(1, tt(n) / 0.012)
    irs = []
    for _ in range(2):
        ir = lp(r.standard_normal(n), lpf) * e
        irs.append(ir / np.sqrt(np.sum(ir ** 2)))
    return irs


IR = make_ir()


def reverb(x, wet):
    y = np.vstack([signal.fftconvolve(x[0], IR[0])[: x.shape[1]], signal.fftconvolve(x[1], IR[1])[: x.shape[1]]])
    return x + wet * y


# ---------------------------------------------------------------- drum / synth voices
def kick():
    n = int(0.5 * SR)
    t = tt(n)
    f = 42 + 105 * np.exp(-t * 32) + 25 * np.exp(-t * 7)
    x = sweep_sin(f, n) * np.exp(-t * 6.0)
    x += 0.35 * lp(noise(n), 5000) * np.exp(-t * 260)
    return np.tanh(1.7 * x) * 0.95


def clap():
    n = int(0.4 * SR)
    t = tt(n)
    e = np.zeros(n)
    for d in (0.0, 0.009, 0.018, 0.028):
        i = int(d * SR)
        e[i:] += np.exp(-t[: n - i] * 60)
    e += 0.7 * np.exp(-t * 13)
    return (bp(noise(n), 900, 6000) * e * 0.45 + 0.2 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 26))


def hat(open_=False):
    n = int((0.42 if open_ else 0.09) * SR)
    t = tt(n)
    return hp(noise(n), 7200, 4) * np.exp(-t * (8.5 if open_ else 50)) * 0.32


def crash():
    n = int(2.4 * SR)
    t = tt(n)
    return (hp(noise(n), 4200) * np.exp(-t * 1.9) + 0.35 * bp(noise(n), 1800, 9000) * np.exp(-t * 5)) * 0.22


def bass_note(m, dur):
    n = int((dur + 0.06) * SR)
    t = tt(n)
    f = mf(m)
    x = 0.7 * saw(f, n) + 0.55 * np.sin(2 * np.pi * f * t) + 0.25 * np.sign(np.sin(2 * np.pi * f * t))
    x = lp(x, 560)
    env = np.minimum(1, t / 0.004) * np.exp(-t * 3.2) * np.clip((dur + 0.06 - t) / 0.06, 0, 1)
    return x * env * 0.5


def pad_chord(notes, dur, cutoff, att=0.35, rel=0.7):
    n = int((dur + rel) * SR)
    t = tt(n)
    x = np.zeros(n)
    for m in notes:
        for det in (-0.09, 0.0, 0.09):
            x += saw(mf(m + det), n, phase0=rng.random())
    x = lp(x, cutoff)
    env = np.minimum(1, t / att) * np.clip((dur + rel - t) / rel, 0, 1)
    return x * env * 0.05


def pluck(m, bright=1.0):
    n = int(0.45 * SR)
    t = tt(n)
    f = mf(m)
    x = saw(f, n) + 0.5 * saw(f * 1.004, n, 0.3)
    x = lp(x, 2200 + 1800 * bright)
    return x * np.minimum(1, t / 0.003) * np.exp(-t * 13) * 0.10


def impact(big=1.0):
    n = int(1.8 * SR)
    t = tt(n)
    sub = sweep_sin(30 + 75 * np.exp(-t * 6), n) * np.exp(-t * 2.4)
    body = lp(noise(n), 320) * np.exp(-t * 9) * 1.4
    crack = hp(noise(n), 2500) * np.exp(-t * 34) * 0.55
    return np.tanh((sub * 0.95 + body + crack) * 1.4 * big) * 0.8


# ---------------------------------------------------------------- engine / SFX voices
def boom(scale=1.0, length=2.4):
    n = int(length * SR)
    t = tt(n)
    sub = sweep_sin(26 + 95 * np.exp(-t * 4.5), n) * np.exp(-t * 1.6)
    body = lp(noise(n), 480) * np.exp(-t * 5.5) * 1.7
    mid = bp(noise(n), 350, 2600) * np.exp(-t * 13) * 0.85
    crack = hp(noise(n), 3000) * np.exp(-t * 28) * 0.75
    deb = np.zeros(n)
    for _ in range(170):
        i = int(abs(rng.normal(0.12, 0.3)) * SR)
        if i < n - 240:
            deb[i:i + 240] += rng.standard_normal(240) * np.exp(-np.arange(240) / 28) * rng.random()
    deb = bp(deb, 1100, 6500) * np.exp(-t * 2.2) * 0.55
    x = sub + body + mid + crack + deb
    return np.tanh(x * 1.25 * scale) * 0.92


def engine(fvals, avals, drive=2.2):
    """Chuỗi xung nổ (động cơ 2 kỳ: mỗi vòng nổ 1 lần) qua cộng hưởng ống xả."""
    n = len(fvals)
    ph = np.cumsum(fvals) / SR
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0] + 1
    out = np.zeros(n + int(0.03 * SR))
    for i in idx:
        f, a = fvals[i], avals[i]
        if a < 1e-4:
            continue
        L = int(min(0.022, 1.3 / f) * SR)
        tau = np.arange(L) / SR
        k = (np.exp(-tau / 0.0024) - 0.55 * np.exp(-tau / 0.0006)) + 0.4 * rng.standard_normal(L) * np.exp(-tau / 0.0032)
        out[i:i + L] += a * (0.75 + 0.5 * rng.random()) * k
    y = (0.9 * peak(out, 115, 1.4) + 0.8 * peak(out, 330, 2.4) + 0.6 * peak(out, 880, 3.0)
         + 0.35 * peak(out, 2200, 3.5) + 0.25 * out)
    return np.tanh(y * drive)[:n]


def putt(gain=1.0):
    n = int(0.32 * SR)
    t = tt(n)
    th = sweep_sin(55 + 55 * np.exp(-t * 28), n) * np.exp(-t * 13)
    nz = bp(noise(n), 260, 1700) * np.exp(-t * 20)
    return (0.85 * th + 0.7 * nz) * gain


def zap(dur=0.75):
    n = int(dur * SR)
    t = tt(n)
    gate = np.zeros(n)
    for _ in range(int(dur * 300)):
        i = int(rng.integers(0, n - 80))
        gate[i:i + 60] += rng.random() * np.exp(-np.arange(60) / 9)
    crack = hp(noise(n), 2600) * gate
    buzz = bp(saw(120.0, n), 1800, 7000) * (0.35 + 0.65 * np.abs(lp(noise(n), 35)) * 3)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.5
    return (0.9 * crack + 0.22 * buzz) * env * 0.5


def whoosh(dur=0.55, f0=380, f1=3200, f2=650):
    n = int(dur * SR)
    u = tt(n) / dur
    fc = np.where(u < 0.6, f0 * (f1 / f0) ** (u / 0.6), f1 * (f2 / f1) ** ((u - 0.6) / 0.4))
    return svf_bp(noise(n), fc, q=1.3) * np.sin(np.pi * u) ** 1.5 * 0.55


def riser(dur):
    n = int(dur * SR)
    t = tt(n)
    u = t / dur
    nz = svf_bp(noise(n), 280 * (5200 / 280) ** u, q=2.2) * 0.55
    tone = sweep_sin(200 * 4.2 ** u * (1 + 0.012 * np.sin(2 * np.pi * 7 * t)), n) * 0.13
    return (nz + tone) * u ** 2.3


def suck(dur=0.2):
    n = int(dur * SR)
    t = tt(n)
    return lp(noise(n), 3500) * np.exp(-(dur - t) * 16) * 0.5


def pop(pitch=1.0):
    n = int(0.12 * SR)
    t = tt(n)
    f = (360 + 560 * (1 - np.exp(-t * 55))) * pitch
    return sweep_sin(f, n) * np.exp(-t * 36) * 0.33


def tick():
    n = int(0.05 * SR)
    t = tt(n)
    return (np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 110) + 0.3 * hp(noise(n), 3000) * np.exp(-t * 300)) * 0.11


def chime(notes=(81, 88)):
    out = np.zeros(int(1.3 * SR))
    for j, m in enumerate(notes):
        n = int(1.0 * SR)
        t = tt(n)
        f = mf(m)
        x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t))
        x *= np.exp(-t * 4.5) * np.minimum(1, t / 0.004)
        i = int(j * 0.09 * SR)
        out[i:i + n] += x
    return out * 0.15


def bonk():
    out = np.zeros(int(0.75 * SR))
    for j, m in enumerate((64, 59)):
        n = int(0.4 * SR)
        t = tt(n)
        f = mf(m)
        x = lp(np.sign(np.sin(2 * np.pi * f * t)) * 0.6 + saw(f, n) * 0.4, 1700) * np.exp(-t * 8) * np.minimum(1, t / 0.004)
        i = int(j * 0.13 * SR)
        out[i:i + n] += x
    return out * 0.10


def slam(big=False):
    n = int((2.2 if big else 0.9) * SR)
    t = tt(n)
    sub = sweep_sin(36 + (95 if big else 70) * np.exp(-t * (4.5 if big else 9)), n) * np.exp(-t * (2.0 if big else 5))
    body = lp(noise(n), 1900) * np.exp(-t * 19)
    click = hp(noise(n), 4000) * np.exp(-t * 80)
    x = np.tanh((sub + 0.8 * body + 0.5 * click) * 1.5)
    if big:
        x = x + 1.6 * crash()[:n]
    return x * 0.78


# ---------------------------------------------------------------- MUSIC
B = 60.0 / 112.0
CH = [[57, 60, 64, 69], [53, 57, 60, 65], [55, 60, 64, 67], [55, 59, 62, 67]]   # Am F C G
BASS = [33, 29, 36, 31]
KICK, CLAP, HAT, OHAT, CRASH = kick(), clap(), hat(), hat(True), crash()
bang1 = mark('bang1', min(BANGS, key=lambda b: abs(b - 17.7)))
bang2 = mark('bang2', min(BANGS, key=lambda b: abs(b - 34.0)))
FINAL = mark('final', bang2 + 36 * B)   # trùng nhịp với chữ "LƯU LẠI" (bản gốc ≈ 53.27 s)
END = DUR

arp_bus = np.zeros((2, N))
pad_bus = np.zeros((2, N))
kick_times = []


def section(g0, t0, t1, drums=True, clap_on=True, bass=True, arp=True, arp16=True, ohat=False, pad_cut=1800,
            pad=True, drum_from=None, clap_from=None, bright=1.0):
    k0 = int(np.ceil((t0 - g0) / B - 1e-6))
    k1 = int(np.ceil((t1 - g0) / B - 1e-6))
    for k in range(k0, k1):
        tb = g0 + k * B
        bar, beat = divmod(k, 4)
        ci = bar % 4
        if beat == 0 and pad:
            dur = min(4 * B, t1 - tb)
            place(pad_bus, tb, pad_chord(CH[ci], dur, pad_cut), pan=0)
        df = drum_from if drum_from is not None else t0
        if drums and tb >= df - 1e-6:
            place(music, tb, KICK, 0.9)
            kick_times.append(tb)
            place(music, tb + B / 2, OHAT if ohat else HAT, 0.8, pan=0.25)
            if beat % 2 == 1 and clap_on and tb >= (clap_from or t0) - 1e-6:
                place(music, tb, CLAP, 0.7, pan=-0.05)
            if not ohat:
                place(music, tb + B / 4, HAT, 0.25, pan=-0.2)
                place(music, tb + 3 * B / 4, HAT, 0.3, pan=-0.2)
        if bass and tb >= df - 1e-6:
            root = BASS[ci]
            for e in range(2):
                m = root + (12 if (e == 1 and beat in (1, 3)) else 0)
                place(music, tb + e * B / 2, bass_note(m, B / 2 * 0.92), 0.85)
        if arp:
            steps = 4 if arp16 else 2
            notes = [n + 12 for n in CH[ci]]
            order = [0, 1, 2, 3, 2, 1, 3, 2]
            for s in range(steps):
                ts = tb + s * B / steps
                if ts >= t1:
                    break
                idx = order[(beat * steps + s) % len(order)]
                place(arp_bus, ts, pluck(notes[idx], bright), 0.9, pan=0.35 if s % 2 else -0.35)


section(3.0, 3.0, T_BREAK1, drum_from=3.0 + 4 * B, clap_from=3.0 + 12 * B, arp16=False, pad_cut=1500)
section(3.0, T_BREAK1, bang1, drums=False, bass=False, arp=False, pad_cut=550)
section(bang1, bang1, T_BREAK2, ohat=False, pad_cut=2000)
section(bang1, T_BREAK2, bang2, drums=False, bass=False, arp=False, pad_cut=550, pad=False)
section(bang2, bang2, T_RECAP, pad_cut=2000)
section(bang2, T_RECAP, T_OHAT_END, ohat=True, pad_cut=2600, bright=1.4)
section(bang2, T_OHAT_END, FINAL, pad_cut=2000)
# pad riêng cho đoạn break 2 (giữ hợp âm cuối)
place(pad_bus, T_BREAK2, pad_chord(CH[3], bang2 - T_BREAK2, 600, att=0.2))
# hợp âm kết + đuôi
place(pad_bus, FINAL, pad_chord([45, 57, 60, 64, 71], END - FINAL + 0.2, 2600, att=0.01, rel=1.6), 1.6)
place(music, FINAL, KICK, 1.0)
place(music, FINAL, CRASH, 1.4)
for tc in (3.0, bang1, bang2, T_OUTRO):
    place(music, tc, CRASH, 1.0)

# lọc mở dần cho pad đoạn intro (3s → 6s)
fade_in = np.clip((tt(N) - 3.0) / 1.6, 0, 1) ** 2
pad_bus *= fade_in
arp_bus *= np.clip((tt(N) - 3.6) / 2.5, 0, 1)
# delay cho arp (3/16 nốt)
D = int(0.75 * B * SR)
a = np.zeros(D + 1)
a[0], a[D] = 1.0, -0.38
arp_bus = arp_bus + 0.45 * signal.lfilter([0] * D + [1.0], a, arp_bus, axis=1)
music += arp_bus * 0.9 + pad_bus * 1.0

# sidechain (pad/arp/bass "thở" theo kick)
sc = np.ones(N)
for kt in kick_times:
    i = int(kt * SR)
    n = int(0.32 * SR)
    seg = 1 - 0.45 * np.exp(-tt(n) / 0.09)
    j = min(N, i + n)
    sc[i:j] = np.minimum(sc[i:j], seg[: j - i])
music *= sc
music = reverb(music, 0.18)

# ---------------------------------------------------------------- ENGINE + SFX
# hook: 3 tiếng nổ + mỗi lần "brap" ngắn, rồi rồ ga
for i, tb in enumerate(BANGS[:3]):
    place(sfx, tb - 0.005, boom(0.85, 1.4) * np.exp(-tt(int(1.4 * SR)) * 1.2), 0.85)
    n = int(0.42 * SR)
    u = tt(n) / 0.42
    place(sfx, tb + 0.03, engine(28 + 30 * u, (1 - u) ** 1.5 * 0.9), 0.55)
t_a, t_b, t_c = BANGS[2], 2.95, 4.5
n = int((t_c - t_a) * SR)
tr = t_a + tt(n)
f = np.where(tr < t_b, 16 * (150 / 16) ** ((tr - t_a) / (t_b - t_a)), 150 * (20 / 150) ** np.clip((tr - t_b) / (t_c - t_b), 0, 1))
amp = np.where(tr < t_b, 0.55 + 0.45 * ((tr - t_a) / (t_b - t_a)), np.clip(1 - (tr - t_b) / 1.25, 0, 1) ** 1.6)
rev = engine(f, amp, drive=2.6)
place(sfx, t_a, rev, 0.62)

# chữ đập (hook) + whoosh
for c in CUES:
    t, ty = c['t'], c['type']
    if ty == 'slam':
        place(sfx, max(0.0, t), slam(), 0.75)
        if t > 0.2:
            place(sfx, t - 0.2, suck(0.2), 0.6)
    elif ty == 'bigslam':
        place(sfx, t - 0.22, suck(0.22), 0.8)
        place(sfx, t, slam(True), 0.95)
    elif ty == 'titlehit':
        place(sfx, t, impact(1.15), 0.9)
    elif ty == 'whoosh':
        place(sfx, t - 0.12, stereo_pan_sweep(whoosh(), -0.6, 0.6), 0.55)
    elif ty == 'tick':
        place(sfx, t, tick(), 0.9)
    elif ty == 'pop':
        place(sfx, t, pop(0.9 + 0.25 * rng.random()), 0.8, pan=rng.uniform(-0.3, 0.3))
    elif ty == 'good':
        place(sfx, t, chime(), 1.0)
    elif ty == 'bad':
        place(sfx, t, bonk(), 1.0)

# tia lửa bugi + nổ lớn (đoạn giải thích)
for ts in crossings(337.5, T_EX0, T_EX1):
    place(sfx, ts, zap(0.8), 0.9)
for tr_, dur in ((T_RISE1, bang1 - T_RISE1), (T_RISE2, bang2 - T_RISE2)):
    place(sfx, tr_, riser(dur), 0.55)
for tb in (bang1, bang2):
    place(sfx, tb - 0.01, boom(1.15), 1.0)

# dòng khí: xả, quét, nạp (chỉ trong đoạn giải thích)
for te in crossings(96, T_EX0, T_EX1):
    n = int(1.4 * SR)
    t = tt(n)
    place(sfx, te, lp(noise(n), 1600) * np.exp(-t * 2.6) * np.minimum(1, t / 0.02) * 0.32, 1.0, pan=0.4)
for te in crossings(119, T_EX0, T_EX1):
    place(sfx, te, stereo_pan_sweep(whoosh(1.6, 600, 2600, 900), -0.4, 0.3), 0.45)
for te in crossings(291, T_EX0, T_EX1):
    n = int(2.3 * SR)
    u = tt(n) / 2.3
    place(sfx, te, svf_bp(noise(n), 900 + 1400 * np.sin(np.pi * u), q=1.6) * np.sin(np.pi * u) ** 1.2 * 0.35, 1.0, pan=0.35)

# tiếng máy đều đặn (tóm tắt → hết): mỗi lần nổ một tiếng "pụt", trùng nhịp nhạc
for tb in BANGS:
    if T_RECAP < tb < END - 0.2:
        g = 0.42 if tb < T_PUTT_SOFT else 0.24
        place(sfx, tb - 0.004, putt(g), 1.0, pan=0.1)

# ---------------------------------------------------------------- ducking + mix
duck = np.ones(N)
for tb in [bang1, bang2] + [c['t'] for c in CUES if c['type'] in ('titlehit', 'final')]:
    i = int(tb * SR)
    n = int(1.2 * SR)
    seg = 1 - 0.5 * np.exp(-tt(n) / 0.35)
    j = min(N, i + n)
    duck[i:j] = np.minimum(duck[i:j], seg[: j - i])
music *= duck
# fade out cuối
fo = np.clip((END - tt(N)) / 1.6, 0, 1) ** 1.5
music *= fo
sfx *= np.clip((END + 0.2 - tt(N)) / 0.6, 0, 1)

bed_m, bed_s = music * 0.62, reverb(sfx, 0.12) * 0.9
mix = bed_m + bed_s

# ---------------------------------------------------------------- lời thuyết minh
if VOICE:
    with wave.open(VOICE) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        v = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
    voice = np.zeros(N)
    voice[:min(N, len(v))] = v[:N]
    # phát hiện chỗ có giọng (200 khung/giây), lấp khoảng nghỉ ngắn giữa các từ, bắt đầu hạ nhạc sớm 60 ms
    hop = SR // 200
    nb = N // hop
    e = np.sqrt(np.mean(voice[:nb * hop].reshape(nb, hop) ** 2, axis=1))
    act = e > np.max(e) * 10 ** (-38 / 20)
    act = ndimage.binary_closing(act, structure=np.ones(70))
    act = np.roll(act, -12)
    act[-12:] = False

    def duck_curve(depth_db, att=0.06, rel=0.45):
        tgt = np.where(act, 10 ** (-depth_db / 20), 1.0)
        out, g = np.empty(nb), 1.0
        ka, kr = 1 - np.exp(-1 / (att * 200)), 1 - np.exp(-1 / (rel * 200))
        for i in range(nb):
            g += (tgt[i] - g) * (ka if tgt[i] < g else kr)
            out[i] = g
        return np.interp(np.arange(N), (np.arange(nb) + 0.5) * hop, out)

    dm, ds = duck_curve(9.0), duck_curve(4.5)
    vroom = make_ir(0.9, 0.11, 6500, seed=7)
    vst = np.vstack([voice, voice])
    vst = vst + 0.07 * np.vstack([signal.fftconvolve(voice, vroom[0])[:N], signal.fftconvolve(voice, vroom[1])[:N]])
    bed = bed_m * dm + bed_s * ds
    on = np.repeat(act, hop)[:N]
    on = np.concatenate([on, np.zeros(N - len(on), bool)])
    rms = lambda x: np.sqrt(np.mean(x[:, on] ** 2)) + 1e-9
    gv = rms(bed) * 10 ** (10 / 20) / rms(vst)      # giọng cao hơn nền nhạc (đã hạ) ~10 dB
    mix = bed + vst * gv
    print(f"voice: {on.mean() * 100:.0f}% thời lượng, gain {20 * np.log10(gv):+.1f} dB, nhạc -9 dB / hiệu ứng -4.5 dB khi có giọng")

mix = hp(mix, 25, 2)
pk = np.max(np.abs(mix))
mix = np.tanh(mix / pk * 1.35) / np.tanh(1.35) * 0.97

print(f"bang1={bang1:.3f} bang2={bang2:.3f} final={FINAL:.3f} end={END:.3f} peak_before={pk:.3f}")
for name, a0, a1 in (('hook', 0, 3), ('title', 3, 6), ('explain', 6, T_RECAP), ('recap', T_RECAP, T_OHAT_END),
                     ('pros', T_OHAT_END, T_OUTRO), ('outro', T_OUTRO, END)):
    seg = mix[:, int(a0 * SR):int(a1 * SR)]
    print(f"  {name:8s} rms={20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9):6.1f} dBFS  peak={20 * np.log10(np.max(np.abs(seg)) + 1e-9):5.1f}")

pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
with wave.open(OUT, 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.T.copy().tobytes())
print('wrote', OUT)
