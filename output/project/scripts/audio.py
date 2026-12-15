"""Âm thanh TRẬN CHI LĂNG 1427: nhạc nền sử thi (MIDI + soundfont FluidR3_GM),
hiệu ứng (gió, trống trận, giao chiến, tên bay, hò reo) tổng hợp bằng numpy, trộn với giọng VI Adam.

Chạy: python audio.py      → assets/audio/music.wav, sfx.wav, mix_final.wav
"""
import subprocess, wave, math, json
from pathlib import Path
import numpy as np
import mido
from scipy.signal import butter, sosfilt, fftconvolve

ROOT = Path(__file__).resolve().parent.parent
AUD = ROOT / "assets" / "audio"; AUD.mkdir(parents=True, exist_ok=True)
VOICE = ROOT / "assets" / "voice"
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
SR = 48000
DUR = 60.0
N = int(SR * DUR)
rng = np.random.default_rng(1427)

# Lịch giọng đọc: vo_fit.py xếp từng câu vào khung thời gian của cảnh → assets/voice/vo_timing.json
VO_TIMING = VOICE / "vo_timing.json"

# ===================================================================== NHẠC (MIDI)
BPM = 96.0
TPB = 480
SPB = 60.0 / BPM            # giây / phách
T0 = 5.0                    # nhịp 1 của phần chính

def b2s(bar, beat=0.0):      # ô nhịp (từ 1) → giây
    return T0 + ((bar - 1) * 4 + beat) * SPB

NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}
def nn(s):
    name, octv = s[:-1], int(s[-1])
    return 12 * (octv + 1) + NOTE[name]

CHORDS = {  # gốc + hợp âm (nốt)
    "Dm": ["D", "F", "A"], "Bb": ["A#", "D", "F"], "F": ["F", "A", "C"], "C": ["C", "E", "G"],
    "Gm": ["G", "A#", "D"], "A": ["A", "C#", "E"], "Am": ["A", "C", "E"], "D": ["D", "F#", "A"],
    "Asus": ["A", "D", "E"],
}
def chord_notes(ch, octv):
    root = ch[0] if ch[0] != "Asus" else "A"
    ns = CHORDS[ch]
    out = []; base = nn(ns[0] + str(octv))
    for k, n in enumerate(ns):
        v = nn(n + str(octv))
        while v < base: v += 12
        out.append(v)
    return out

class Score:
    def __init__(self):
        self.ev = {}  # ch -> list of (time_s, msg)
        self.prog = {}
    def program(self, ch, p, vol=100, pan=64, rev=60, cho=20):
        self.prog[ch] = (p, vol, pan, rev, cho)
    def note(self, ch, t, dur, pitch, vel):
        vel = int(np.clip(vel, 1, 127))
        self.ev.setdefault(ch, []).append((t, mido.Message("note_on", channel=ch, note=int(pitch), velocity=vel)))
        self.ev.setdefault(ch, []).append((t + dur, mido.Message("note_off", channel=ch, note=int(pitch), velocity=0)))
    def cc(self, ch, t, ctrl, val):
        self.ev.setdefault(ch, []).append((t, mido.Message("control_change", channel=ch, control=ctrl, value=int(np.clip(val, 0, 127)))))
    def expr_ramp(self, ch, t0, t1, v0, v1, steps=24):
        for i in range(steps + 1):
            u = i / steps; self.cc(ch, t0 + (t1 - t0) * u, 11, v0 + (v1 - v0) * u)
    def save(self, path):
        mf = mido.MidiFile(ticks_per_beat=TPB)
        tr0 = mido.MidiTrack(); mf.tracks.append(tr0)
        tr0.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
        s2t = lambda s: int(round(s / SPB * TPB))
        for ch in sorted(set(list(self.ev) + list(self.prog))):
            tr = mido.MidiTrack(); mf.tracks.append(tr)
            msgs = []
            if ch in self.prog:
                p, vol, pan, rev, cho = self.prog[ch]
                if ch != 9: msgs.append((0, mido.Message("program_change", channel=ch, program=p)))
                for c, v in ((7, vol), (10, pan), (91, rev), (93, cho), (11, 127)):
                    msgs.append((0, mido.Message("control_change", channel=ch, control=c, value=v)))
            msgs += [(s2t(t), m) for t, m in self.ev.get(ch, [])]
            msgs.sort(key=lambda x: (x[0], 0 if x[1].type == "note_off" else 1))
            last = 0
            for tk, m in msgs:
                tr.append(m.copy(time=max(0, tk - last))); last = max(last, tk)
        mf.save(path)

def compose():
    S = Score()
    STR, LOW, HORN, BRASS, CHOIR, TIMP, TAIKO, FLUTE, KOTO, TROM, PERC, PIZZ = 0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 9, 11
    S.program(STR, 48, 100, 54, 80, 30); S.program(LOW, 43, 110, 70, 50); S.program(HORN, 60, 96, 76, 70)
    S.program(BRASS, 61, 100, 64, 60); S.program(CHOIR, 52, 92, 64, 100, 40); S.program(TIMP, 47, 112, 64, 60)
    S.program(TAIKO, 116, 120, 64, 50); S.program(FLUTE, 77, 92, 44, 90); S.program(KOTO, 107, 90, 84, 70)
    S.program(TROM, 57, 96, 58, 60); S.program(PERC, 0, 110, 64, 50); S.program(PIZZ, 45, 92, 40, 60)

    # ---------- HOOK 0–5 s
    for p in (nn("D1") + 12, nn("A1") + 12):
        S.note(LOW, 0.0, 2.8, p, 70)
    S.expr_ramp(LOW, 0.0, 2.7, 60, 110)
    for p in chord_notes("Dm", 3):
        S.note(STR, 0.0, 2.8, p, 55)
    S.expr_ramp(STR, 0.0, 2.7, 50, 105)
    S.note(CHOIR, 0.4, 2.4, nn("D4"), 45); S.note(CHOIR, 0.4, 2.4, nn("A4"), 40)
    hit = 2.85
    S.note(PERC, hit, 0.5, 36, 127); S.note(PERC, hit, 1.5, 49, 120); S.note(PERC, hit, 0.6, 41, 120)
    S.note(TAIKO, hit, 1.2, nn("D2"), 127); S.note(TIMP, hit, 1.6, nn("D2"), 127)
    for p in chord_notes("Dm", 3) + [nn("D3") - 12]:
        S.note(BRASS, hit, 1.1, p, 120); S.note(TROM, hit, 1.1, p - 12, 115)
    for p in chord_notes("Dm", 4):
        S.note(STR, hit, 1.6, p, 110)
    S.note(LOW, hit, 2.1, nn("D2"), 120)
    # cuộn trống dồn vào nhịp 1
    t = 3.55
    while t < 4.98:
        u = (t - 3.55) / 1.43
        S.note(TAIKO, t, 0.1, nn("A1") if int(t * 10) % 2 else nn("D2"), 60 + 60 * u)
        t += 0.155 - 0.07 * u
    S.note(TIMP, 3.6, 1.4, nn("A1"), 50); S.expr_ramp(TIMP, 3.6, 4.95, 50, 127)

    # ---------- phần chính theo ô nhịp
    prog = {1: "Dm", 2: "Bb", 3: "F", 4: "C",
            5: "Dm", 6: "Gm", 7: "Bb", 8: "A", 9: "Asus",
            10: "Dm", 11: "Bb", 12: "Gm", 13: "A", 14: "A",
            15: "Dm", 16: "C", 17: "Bb", 18: "A",
            19: "F", 20: "C", 21: "Dm", 22: "D"}
    def dyn(bar):  # cường độ chung 0..1
        return {1: .55, 2: .58, 3: .6, 4: .65, 5: .4, 6: .4, 7: .42, 8: .5, 9: .55, 10: .55, 11: .6, 12: .68, 13: .78, 14: .9,
                15: 1, 16: 1, 17: 1, 18: .95, 19: .9, 20: .92, 21: .95, 22: 1}[bar]
    for bar in range(1, 23):
        ch = prog[bar]; d = dyn(bar); t0 = b2s(bar); bl = 4 * SPB
        root = nn(CHORDS[ch][0] + "2")
        if root > nn("F#2"): root -= 12
        # bè trầm ostinato
        if bar <= 4 or bar >= 10:
            step = SPB / 2 if bar < 10 or bar >= 19 else SPB / 4
            k = 0; t = t0
            while t < t0 + bl - 1e-6:
                pat = [0, 0, 12, 0, 7, 0, 12, 10] if bar < 19 else [0, 7, 12, 7]
                S.note(LOW, t, step * 0.9, root + pat[k % len(pat)], 70 + 45 * d + (12 if k % 4 == 0 else 0))
                t += step; k += 1
        else:
            S.note(LOW, t0, bl, root, 70); S.note(LOW, t0, bl, root + 12, 50)
        # dây: hợp âm/tremolo
        cn = chord_notes(ch, 3) + [chord_notes(ch, 4)[0]]
        if 5 <= bar <= 9:
            t = t0
            while t < t0 + bl - 1e-6:   # tremolo nhẹ
                for p in cn: S.note(STR, t, SPB / 4 * 0.95, p, 38 + 20 * d)
                t += SPB / 4
        else:
            for p in cn: S.note(STR, t0, bl * 0.98, p, 55 + 50 * d)
            if bar >= 10:   # ostinato 16 phách cao
                t = t0; k = 0
                arp = chord_notes(ch, 4)
                while t < t0 + bl - 1e-6:
                    S.note(PIZZ, t, SPB / 4 * 0.8, arp[[0, 1, 2, 1][k % 4]], 50 + 50 * d)
                    t += SPB / 4; k += 1
        # hợp xướng
        if bar >= 1:
            for p in chord_notes(ch, 4)[:2]:
                S.note(CHOIR, t0, bl * 0.99, p, 30 + 55 * d if bar not in (5, 6, 7) else 40)
        # trống taiko
        if bar <= 4:
            for bt, v in ((0, 110), (2, 85), (2.5, 70), (3, 95)):
                S.note(TAIKO, t0 + bt * SPB, 0.3, nn("D2"), v * (0.7 + 0.3 * d))
        elif bar <= 9:
            S.note(TAIKO, t0, 0.4, nn("A1"), 80)
            if bar == 9:
                for i in range(8): S.note(TAIKO, t0 + 2 * SPB + i * SPB / 4, 0.1, nn("D2"), 60 + i * 7)
        elif bar <= 14:
            for i in range(8):
                v = 70 + 50 * d + (20 if i % 4 == 0 else 0)
                S.note(TAIKO, t0 + i * SPB / 2, 0.2, nn("D2") if i % 2 == 0 else nn("A1"), v)
            if bar == 14:
                t = t0
                while t < t0 + bl:
                    u = (t - t0) / bl; S.note(TIMP, t, 0.12, nn("A1"), 60 + 67 * u); t += SPB / 6
        else:
            pat = [1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1] if bar < 19 else [1, 0, 0, 1, 1, 0, 1, 0, 1, 0, 0, 1, 1, 1, 1, 1]
            for i, on in enumerate(pat):
                if on: S.note(TAIKO, t0 + i * SPB / 4, 0.12, nn("D2") if i % 4 == 0 else nn("A1") + (i % 3), 80 + 40 * (i % 4 == 0) * d)
            S.note(PERC, t0, 0.4, 36, 120)
            S.note(PERC, t0 + 2 * SPB, 0.4, 36, 105)
        # kèn đồng
        if bar in (1, 2, 3, 4):
            mel = {1: [("D4", 0, 3), ("E4", 3, 1)], 2: [("F4", 0, 2), ("E4", 2, 1), ("D4", 3, 1)],
                   3: [("C4", 0, 3), ("A3", 3, 1)], 4: [("E4", 0, 4)]}[bar]
            for n_, b_, l_ in mel: S.note(HORN, t0 + b_ * SPB, l_ * SPB * 0.97, nn(n_), 70 + 25 * d)
        if 15 <= bar <= 18:
            mel = {15: [("D4", 0, 1.5), ("A4", 1.5, .5), ("A4", 2, 1), ("G4", 3, .5), ("F4", 3.5, .5)],
                   16: [("E4", 0, 1.5), ("C4", 1.5, .5), ("G4", 2, 2)],
                   17: [("F4", 0, 1.5), ("D4", 1.5, .5), ("A#4", 2, 1), ("A4", 3, 1)],
                   18: [("A4", 0, 2), ("C#5", 2, 1), ("E5", 3, 1)]}[bar]
            for n_, b_, l_ in mel:
                S.note(BRASS, t0 + b_ * SPB, l_ * SPB * 0.95, nn(n_), 112); S.note(TROM, t0 + b_ * SPB, l_ * SPB * 0.95, nn(n_) - 12, 100)
        if 19 <= bar <= 22:
            mel = {19: [("A4", 0, 1.5), ("C5", 1.5, .5), ("F5", 2, 2)], 20: [("E5", 0, 1.5), ("D5", 1.5, .5), ("C5", 2, 2)],
                   21: [("D5", 0, 1.5), ("A4", 1.5, .5), ("F4", 2, 1), ("A4", 3, 1)], 22: [("F#4", 0, 4)]}[bar]
            for n_, b_, l_ in mel:
                S.note(HORN, t0 + b_ * SPB, l_ * SPB * 0.97, nn(n_), 110); S.note(BRASS, t0 + b_ * SPB, l_ * SPB * 0.97, nn(n_) - 12, 100)
        # sáo trúc & đàn tranh (cảnh địa hình)
        if 5 <= bar <= 9:
            fl = {5: [("A4", 0, 2), ("C5", 2, 1), ("D5", 3, 1)], 6: [("D5", 0, 1.5), ("C5", 1.5, .5), ("A#4", 2, 2)],
                  7: [("A4", 0, 1), ("G4", 1, 1), ("F4", 2, 2)], 8: [("E4", 0, 2), ("G4", 2, 1), ("A4", 3, 1)], 9: [("A4", 0, 4)]}[bar]
            for n_, b_, l_ in fl: S.note(FLUTE, t0 + b_ * SPB, l_ * SPB * 0.97, nn(n_), 85)
            pent = [nn(x) for x in ("D4", "F4", "G4", "A4", "C5", "D5")]
            for i in range(8):
                S.note(KOTO, t0 + i * SPB / 2, SPB, pent[(i * 2 + bar) % 6], 60 + (i % 4 == 0) * 20)
    # các điểm nhấn
    S.note(TROM, b2s(14, 2), 2 * SPB, nn("A2"), 110); S.note(HORN, b2s(14, 2), 2 * SPB, nn("A3"), 105)   # tù và trước phục kích
    for tt in (b2s(15), b2s(17)):
        S.note(PERC, tt, 2.0, 49, 125); S.note(PERC, tt, 2.0, 57, 110); S.note(TIMP, tt, 1.0, nn("D2"), 127)
    S.note(PERC, 44.1, 1.0, 36, 127); S.note(TIMP, 44.1, 1.2, nn("A1"), 127)   # Liễu Thăng tử trận
    S.note(PERC, b2s(19), 2.0, 49, 120); S.note(PERC, b2s(19), 1.0, 36, 120)
    # kết: D trưởng rực rỡ
    tE = b2s(22)
    for p in chord_notes("D", 3) + chord_notes("D", 4) + [nn("D2")]:
        S.note(STR, tE, 2.4, p, 118)
    for p in chord_notes("D", 4): S.note(CHOIR, tE, 2.4, p, 110)
    for p in chord_notes("D", 3): S.note(BRASS, tE, 2.3, p, 120)
    S.note(PERC, tE, 2.4, 49, 127); S.note(PERC, tE, 1.0, 36, 127); S.note(TIMP, tE, 0.8, nn("D2"), 127); S.note(TAIKO, tE, 1.0, nn("D2"), 127)
    t = tE + 0.5
    while t < 59.6:
        S.note(TIMP, t, 0.1, nn("D2"), 70 + 40 * (59.6 - t) / 2); t += 0.08
    S.note(TAIKO, 59.55, 0.4, nn("D2"), 127)
    mid = AUD / "score.mid"; S.save(mid)
    return mid

def render_midi(mid):
    out = AUD / "music_raw.wav"
    subprocess.run(["fluidsynth", "-ni", "-g", "0.9", "-r", str(SR), "-F", str(out), SF2, str(mid)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out

# ===================================================================== tiện ích âm thanh
def read_wav(p):
    with wave.open(str(p)) as w:
        sr = w.getframerate(); ch = w.getnchannels(); n = w.getnframes()
        a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0
    a = a.reshape(-1, ch)
    if ch == 1: a = np.repeat(a, 2, 1)
    if sr != SR:
        import scipy.signal as ss
        a = ss.resample_poly(a, SR, sr, axis=0).astype(np.float32)
    return a

def write_wav(p, a):
    a = np.clip(a, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())

def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], btype="band", fs=SR, output="sos"), x, axis=0)
def lp(x, f, order=2):
    return sosfilt(butter(order, f, btype="low", fs=SR, output="sos"), x, axis=0)
def hp(x, f, order=2):
    return sosfilt(butter(order, f, btype="high", fs=SR, output="sos"), x, axis=0)

def env_curve(points, n=N):
    t = np.arange(n) / SR
    ts = [p[0] for p in points]; vs = [p[1] for p in points]
    return np.interp(t, ts, vs).astype(np.float32)

def place(buf, sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= len(buf): return
    sig = sig[: len(buf) - i]
    if sig.ndim == 1:
        l = math.cos((pan + 1) * math.pi / 4); r = math.sin((pan + 1) * math.pi / 4)
        sig = np.stack([sig * l * 1.414, sig * r * 1.414], 1)
    buf[i:i + len(sig)] += sig * gain

def reverb_ir(sec=2.2, decay=3.0):
    n = int(SR * sec); t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)).astype(np.float32) * np.exp(-decay * t)[:, None]
    ir = lp(ir, 6000); ir[0] = 1.0
    return ir / np.abs(ir).sum(0) * 12

# ===================================================================== HIỆU ỨNG
def sfx():
    out = np.zeros((N, 2), np.float32)
    t = np.arange(N) / SR
    noise = rng.standard_normal((N, 2)).astype(np.float32)
    # gió nền (to ở cảnh địa hình)
    wind = bp(noise, 180, 900) * 0.6 + lp(noise, 300) * 0.4
    gust = 0.6 + 0.4 * np.sin(t[:, None] * 0.7 + np.array([0, 1.3])) * np.sin(t[:, None] * 0.23 + 0.5)
    wenv = env_curve([(0, .25), (3, .3), (5, .18), (15, .2), (16, .55), (26, .55), (27.5, .25), (40, .2), (50, .15), (60, .1)])
    out += wind * gust * wenv[:, None] * 0.22
    # vút gió khi camera lao xuống (0.2–2.2 s)
    n = int(2.2 * SR); tt = np.arange(n) / SR
    sw = rng.standard_normal(n).astype(np.float32)
    fc = 300 + 2600 * np.sin(np.pi * np.clip(tt / 2.2, 0, 1)) ** 2
    y = np.zeros(n, np.float32); blk = 2048
    for i in range(0, n, blk):
        f0 = float(fc[i]); y[i:i + blk] = bp(sw[i:i + blk], max(f0 * 0.5, 60), min(f0 * 1.6, 20000), 1)
    y *= np.sin(np.pi * np.clip(tt / 2.2, 0, 1)) ** 1.5
    place(out, np.stack([y, np.roll(y, 300)], 1), 0.15, 0.55)
    # cú nện trầm (boom) cho các điểm nhấn
    def boom(dur=2.2, f0=70, f1=32, g=1.0):
        n = int(dur * SR); tt = np.arange(n) / SR
        ph = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-tt * 4)) / SR
        s = np.sin(ph) * np.exp(-tt * 2.2)
        s += lp(rng.standard_normal(n).astype(np.float32), 900) * np.exp(-tt * 9) * 0.6
        return (s * g).astype(np.float32)
    for tb, g in ((2.85, 0.9), (40.0, 0.8), (44.1, 0.9), (57.5, 0.85)):
        place(out, boom(g=1.0), tb, g)
    # bước chân hành quân (27–40 s)
    for k in range(int(13.0 / 0.31)):
        tk = 27.3 + k * 0.31 + rng.normal(0, 0.01)
        n = int(0.12 * SR); tt = np.arange(n) / SR
        s = lp(rng.standard_normal(n).astype(np.float32), 400) * np.exp(-tt * 40)
        g = 0.10 + 0.10 * min(1, k / 30)
        place(out, s, tk, g, pan=rng.uniform(-0.3, 0.3))
    # tiếng hò hét giao chiến (40–50 s)
    crowd = bp(noise, 350, 2200) * (0.6 + 0.4 * np.abs(np.sin(t[:, None] * 3.1 + np.array([0, .7]))))
    cenv = env_curve([(0, 0), (39.9, 0), (40.4, .6), (44, .5), (45, .65), (48, .45), (50, .2), (51, .35), (54, .18), (57, .05), (60, 0)])
    out += crowd * cenv[:, None] * 0.18
    # kiếm khua (kim loại)
    for k in range(70):
        tk = rng.uniform(40.6, 49.0)
        n = int(0.35 * SR); tt = np.arange(n) / SR
        fr = rng.uniform(1800, 3600)
        s = sum(np.sin(2 * np.pi * fr * m * tt + rng.uniform(0, 6)) / (i + 1) for i, m in enumerate((1, 1.47, 2.09, 2.76)))
        s = s * np.exp(-tt * rng.uniform(14, 26)) + hp(rng.standard_normal(n).astype(np.float32), 3000) * np.exp(-tt * 60) * 0.5
        place(out, s.astype(np.float32), tk, rng.uniform(0.03, 0.07), pan=rng.uniform(-0.8, 0.8))
    # tên bay (vút) 40.2–43 s
    for k in range(26):
        tk = 40.15 + k * 0.1 + rng.uniform(0, 0.05)
        n = int(0.45 * SR); tt = np.arange(n) / SR
        s = hp(rng.standard_normal(n).astype(np.float32), 2500)
        s *= np.sin(np.pi * tt / 0.45) ** 2 * (1 - tt / 0.45)
        place(out, s, tk, 0.05, pan=rng.uniform(-0.9, 0.9))
    # cờ phất (hook 2.9–3.6 s; thế trận 28–31 s)
    for tk in list(np.linspace(2.95, 3.9, 7)) + list(np.linspace(27.9, 30.6, 9)):
        n = int(0.25 * SR); tt = np.arange(n) / SR
        s = bp(rng.standard_normal(n).astype(np.float32), 500, 3000) * np.sin(np.pi * tt / 0.25) ** 2
        place(out, s, tk, 0.07, pan=rng.uniform(-0.6, 0.6))
    # hò reo chiến thắng (50–55 s)
    cheer = bp(noise, 600, 3000) * (0.7 + 0.3 * np.sin(t[:, None] * 6.0))
    henv = env_curve([(0, 0), (50.2, 0), (51.0, .45), (53, .35), (56, .12), (58, .2), (60, 0)])
    out += cheer * henv[:, None] * 0.10
    # trang giấy / vút chuyển cảnh
    for tk in (5.0, 15.0, 27.0, 50.0):
        n = int(0.9 * SR); tt = np.arange(n) / SR
        s = bp(rng.standard_normal(n).astype(np.float32), 800, 6000) * np.sin(np.pi * tt / 0.9) ** 3
        place(out, s, tk - 0.45, 0.10)
    return out

# ===================================================================== TRỘN
def main():
    mid = compose()
    raw = render_midi(mid)
    music = read_wav(raw)[:N]
    if len(music) < N: music = np.pad(music, ((0, N - len(music)), (0, 0)))
    # phòng vang nhẹ cho nhạc
    ir = reverb_ir(2.4, 2.6)
    wet = np.stack([fftconvolve(music[:, c], ir[:, c])[:N] for c in range(2)], 1)
    music = music * 0.8 + wet * 0.35
    music /= np.abs(music).max() + 1e-9
    write_wav(AUD / "music.wav", music * 0.9)
    fx = sfx()
    write_wav(AUD / "sfx.wav", fx / (np.abs(fx).max() + 1e-9) * 0.9)
    # giọng
    voice = np.zeros((N, 2), np.float32)
    vmask = np.zeros(N, np.float32)
    for c in json.loads(VO_TIMING.read_text())["clips"]:
        v = read_wav(VOICE / c["file"])
        v = v[int(c["trim0"] * SR): int((c["trim0"] + c["dur"]) * SR)]
        v = hp(v, 75)
        fade = min(len(v) // 4, int(0.015 * SR))          # vào/ra 15 ms, tránh tiếng tách
        v[:fade] *= np.linspace(0, 1, fade)[:, None]; v[-fade:] *= np.linspace(1, 0, fade)[:, None]
        # cân mức theo độ to khi đang nói (không theo đỉnh) để các câu đều nhau
        fr = v[: len(v) // 480 * 480].mean(1).reshape(-1, 480)
        r = np.sqrt((fr ** 2).mean(1)); act = r[r > r.max() * 0.1]
        g = min(0.16 / (np.sqrt((act ** 2).mean()) + 1e-9), 0.95 / (np.abs(v).max() + 1e-9))
        place(voice, v * g, c["start"], 1.0)
        i0 = int(c["start"] * SR); i1 = min(N, i0 + len(v)); vmask[i0:i1] = 1.0
    # né tiếng theo mức thực tế: khi có giọng, giữ nhạc thấp hơn giọng ~11 dB, hiệu ứng ~14 dB
    k = int(0.3 * SR)
    sm = np.clip(np.convolve(vmask, np.ones(k) / k, mode="same") * 1.5, 0, 1)
    def duck(x, target_db, gain):
        e = np.sqrt(np.convolve((x ** 2).mean(1) * gain ** 2, np.ones(int(0.4 * SR)) / int(0.4 * SR), mode="same")) + 1e-6
        g = np.minimum(1.0, 10 ** (target_db / 20) / e)
        g = np.convolve(g, np.ones(int(0.2 * SR)) / int(0.2 * SR), mode="same")
        return (1 - sm) + sm * g
    vlev = 0.95
    mix = music * 0.8 * duck(music, -27.5, 0.8)[:, None] + fx * 0.85 * duck(fx, -30.5, 0.85)[:, None] + voice * vlev
    # fade cuối
    fade = np.ones(N, np.float32); nf = int(0.6 * SR); fade[-nf:] = np.linspace(1, 0, nf)
    mix *= fade[:, None]
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.95
    write_wav(AUD / "mix_pre.wav", mix)
    # chuẩn hoá loudness -14 LUFS (YouTube/TikTok), true peak -1 dB
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(AUD / "mix_pre.wav"),
                    "-af", "loudnorm=I=-14:TP=-1.0:LRA=11", "-ar", str(SR), "-ac", "2", str(AUD / "mix_final.wav")], check=True)
    print("audio ok")

if __name__ == "__main__":
    main()
