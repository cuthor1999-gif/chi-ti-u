#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audio.py — Nhạc nền sử thi + âm thanh môi trường (procedural) cho "Trận Bạch Đằng 938",
ghép với voiceover.wav (giọng Adam) và tự động duck nhạc/SFX khi có lời đọc.

Mọi âm thanh được tổng hợp bằng numpy/scipy (không dùng sample có bản quyền):
  • Pad dây (D thứ → D trưởng ở cảnh kết), ostinato dây cảnh 4, kèn đồng trầm cảnh 5
  • Trống lớn kiểu trống trận (taiko-like), trống nhỏ dồn
  • Sáo trúc (ngũ cung) mở đầu & kết
  • Sóng, nước vỗ, gió, mái chèo, bọt nước dưới nước, gỗ kẽo kẹt / va cọc,
    tiếng hò reo xa, lửa lách tách, whoosh nhẹ ở các cú cắt nhanh

Chạy:  python3 audio.py            → audio/music.wav, audio/sfx.wav, audio/mix.wav
       python3 audio.py --no-voice → bản không lời (kiểm tra nhạc)
Thời gian các cảnh (giây): S1 0–5 · S2 5–11 · S3 11–18 · S4 18–26 (cắt 20.0/21.83/23.5) · S5 26–30
"""
import argparse
import json
import os
import subprocess

import numpy as np
import scipy.signal as ss
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SR = 48000
T = 30.0
N = int(SR * T)
t = np.arange(N) / SR
rng = np.random.default_rng(938)

# thời điểm cắt cảnh (khớp SHOTS trong battle_938.py, 30 fps)
CUT = {"S2": 5.0, "S3": 11.0, "S4a": 18.0, "S4b": 20.0, "S4c": 21.833, "S4d": 23.5, "S5": 26.0}
BPM = 120.0
BEAT = 60.0 / BPM


# ----------------------------------------------------------------------------- DSP
def _sos(kind, f, order=2):
    return ss.butter(order, f, btype=kind, fs=SR, output="sos")


def lp(x, f, order=2):
    return ss.sosfilt(_sos("lowpass", f, order), x, axis=0)


def hp(x, f, order=2):
    return ss.sosfilt(_sos("highpass", f, order), x, axis=0)


def bp(x, lo, hi, order=2):
    return ss.sosfilt(_sos("bandpass", [lo, hi], order), x, axis=0)


def white(n):
    return rng.standard_normal(n)


def pink(n):
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    y = ss.lfilter(b, a, white(n))
    return y / (np.std(y) + 1e-9)


def brown(n):
    y = hp(np.cumsum(white(n)), 18)
    return y / (np.std(y) + 1e-9)


def slow_noise(rate_hz, n=N, smooth=True):
    """Đường cong ngẫu nhiên mượt 0..1 (điều biến biên độ)."""
    k = max(4, int(n / SR * rate_hz) + 4)
    pts = rng.random(k)
    x = np.linspace(0, k - 3, n)
    i = np.floor(x).astype(int); f = x - i
    if smooth:
        f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[i + 1] * f


def env(times, values):
    return np.interp(t, times, values)


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def nm(s):
    """'D3' → số MIDI; hỗ trợ 'Bb2', 'F#4'."""
    s = s.replace("Bb", "A#").replace("Eb", "D#")
    name, octv = (s[:2], s[2:]) if len(s) > 2 and s[1] == "#" else (s[:1], s[1:])
    return NOTE[name] + 12 * (int(octv) + 1)


def stereo(mono, pan=0.0):
    a = (pan + 1) * np.pi / 4
    return np.stack([mono * np.cos(a), mono * np.sin(a)], 1) * 1.4142


def add(buf, sig, start, gain=1.0, pan=0.0):
    """Cộng tín hiệu (mono hoặc stereo) vào buffer stereo tại thời điểm start (giây)."""
    i = int(round(start * SR))
    if sig.ndim == 1:
        sig = stereo(sig, pan)
    a, b = max(i, 0), min(N, i + len(sig))
    if b <= a:
        return
    buf[a:b] += sig[a - i:b - i] * gain


def reverb_ir(t60=2.4, pre=0.018, damp=4200, width=1.0):
    L = int(t60 * SR)
    tt = np.arange(L) / SR
    n = rng.standard_normal((L, 2))
    n[:, 1] = n[:, 1] * width + n[:, 0] * (1 - width)
    ir = n * np.exp(-6.9 * tt / t60)[:, None]
    ir = lp(ir, damp) * 0.6 + lp(ir, damp * 0.35) * 0.4
    ir = np.concatenate([np.zeros((int(pre * SR), 2)), ir])
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


def reverb(x, ir, wet=0.3):
    if x.ndim == 1:
        x = stereo(x)
    y = ss.fftconvolve(x, ir, axes=0)[:len(x)]
    return x * (1 - wet) + y * wet * 0.5


def saw_osc(freq, n, phase0=None):
    """Sóng răng cưa (freq có thể là mảng để có vibrato/glide)."""
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    ph = (np.cumsum(f) / SR + (rng.random() if phase0 is None else phase0)) % 1.0
    return 2.0 * ph - 1.0


def adsr(n, a, r, sustain_until=None):
    tt = np.arange(n) / SR
    dur = n / SR
    s_end = dur - r if sustain_until is None else sustain_until
    e = np.clip(tt / max(a, 1e-4), 0, 1)
    e = e * e * (3 - 2 * e)
    rel = np.clip((s_end + r - tt) / max(r, 1e-4), 0, 1)
    return e * rel ** 1.5


# ----------------------------------------------------------------------------- NHẠC
IR_HALL = reverb_ir(3.2, 0.03, 5000)
IR_ROOM = reverb_ir(1.4, 0.012, 6500)


def pad_layer():
    """Pad dây/hợp xướng: chuỗi hợp âm D thứ, kết D trưởng."""
    chords = [
        (0.0, 5.3, ["D2", "A2", "D3", "F3", "A3"], 0.55),
        (5.0, 8.2, ["Bb1", "F2", "Bb2", "D3", "F3"], 0.62),
        (8.0, 11.3, ["C2", "G2", "C3", "E3", "G3"], 0.68),
        (11.0, 14.7, ["D2", "A2", "D3", "F3", "E4"], 0.5),
        (14.5, 16.4, ["Bb1", "F2", "Bb2", "D3", "F3"], 0.6),
        (16.25, 18.25, ["A1", "E2", "A2", "C#3", "E3", "A3"], 0.7),
        (18.0, 20.2, ["D2", "A2", "D3", "F3", "A3", "D4"], 0.85),
        (20.0, 22.2, ["Bb1", "F2", "Bb2", "D3", "F3", "Bb3"], 0.85),
        (22.0, 24.2, ["F2", "C3", "F3", "A3", "C4"], 0.85),
        (24.0, 25.2, ["C2", "G2", "C3", "E3", "G3", "C4"], 0.85),
        (25.0, 26.3, ["A1", "E2", "A2", "C#3", "E3", "A3"], 0.9),
        (26.0, 30.0, ["D2", "A2", "D3", "F#3", "A3", "D4", "F#4"], 1.0),
    ]
    out = np.zeros((N, 2))
    for k, (s, e, notes, g) in enumerate(chords):
        rel = 0.9 if k < len(chords) - 1 else 1.6
        n = int((e - s + rel) * SR)
        n = min(n, N - int(s * SR))
        att = 1.4 if k in (0, 3) else (0.35 if 6 <= k <= 10 else 0.8)
        seg = np.zeros((n, 2))
        for j, nn in enumerate(notes):
            f0 = midi(nm(nn))
            vib = 1 + 0.0018 * np.sin(2 * np.pi * (4.6 + 0.3 * j) * np.arange(n) / SR + rng.random() * 6)
            for c, cents in enumerate((-7, 0, 7)):
                osc = saw_osc(f0 * 2 ** (cents / 1200) * vib, n)
                pan = (-0.55 + 1.1 * ((j + c * 0.37) % len(notes)) / max(len(notes) - 1, 1))
                seg += stereo(osc, pan) * (0.55 if c == 1 else 0.38) / (1 + 0.12 * j)
        seg *= adsr(n, att, rel, sustain_until=e - s)[:, None] * g
        add(out, seg, s)
    # tối ở cảnh 1–3, sáng hơn ở cảnh 4–5
    dark = lp(out, 1050, 2); bright = lp(out, 2600, 2)
    mixk = env([0, 17.5, 18.2, 30], [0, 0.15, 1, 1])[:, None]
    y = dark * (1 - mixk) + bright * mixk
    return reverb(hp(y, 45), IR_HALL, 0.42) * 0.11


def ostinato():
    """Dây ostinato móc đơn (120 BPM) — dồn dập ở cảnh 4."""
    pattern = ["D3", "D3", "A2", "D3", "F3", "D3", "A2", "D3"]
    roots = [(16.0, "D"), (20.0, "Bb"), (22.0, "F"), (24.0, "C"), (25.0, "A")]
    shift = {"D": 0, "Bb": -4, "F": 3, "C": -2, "A": -5}
    out = np.zeros((N, 2))
    t0 = 16.0
    step = BEAT / 2
    i = 0
    while t0 + i * step < 26.0 - 1e-6:
        ts = t0 + i * step
        root = [r for s, r in roots if s <= ts + 1e-6][-1]
        m = nm(pattern[i % 8]) + shift[root]
        n = int(0.24 * SR)
        f = midi(m)
        osc = saw_osc(f, n) * 0.6 + saw_osc(f * 1.003, n) * 0.4 + saw_osc(f * 2, n) * 0.18
        e = np.exp(-np.arange(n) / SR / 0.075) * np.clip(np.arange(n) / (0.004 * SR), 0, 1)
        acc = 1.0 if i % 4 == 0 else 0.72
        add(out, lp(osc * e, 2400) * acc, ts, pan=(-0.3 if i % 2 else 0.3))
        i += 1
    ramp = env([16, 18, 18.05, 25.8, 26.0], [0.0, 0.45, 1.0, 1.0, 0.0])[:, None]
    return reverb(out * ramp, IR_ROOM, 0.25) * 0.075


def taiko(f_hi=140.0, f_lo=50.0, decay=0.45, length=1.6, skin=0.5):
    n = int(length * SR)
    tt = np.arange(n) / SR
    f = f_lo + (f_hi - f_lo) * np.exp(-tt / 0.035)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / decay)
    sk = bp(white(n), 120, 1400) * np.exp(-tt / 0.045) * skin
    click = hp(white(n), 2500) * np.exp(-tt / 0.004) * 0.12
    y = body + sk * 0.35 + click
    return y / np.max(np.abs(y))


def drums():
    out = np.zeros((N, 2))
    big = taiko(); mid = taiko(190, 85, 0.25, 1.0, 0.7); small = taiko(330, 170, 0.12, 0.6, 1.0)
    # cảnh 2: nhịp trống xa, chậm (đoàn thuyền tiến vào)
    for k, ts in enumerate(np.arange(6.0, 11.0, 2 * BEAT)):
        add(out, big, ts, 0.22 + 0.04 * k, pan=-0.2)
    # cảnh 3: nhịp tim (dưới nước), dồn dần
    for ts in np.arange(11.0, 16.0, 2 * BEAT):
        add(out, big, ts, 0.28, 0.0); add(out, mid, ts + 0.32, 0.12, 0.1)
    for ts in np.arange(16.0, 18.0, BEAT):
        add(out, big, ts, 0.36)
    for k, ts in enumerate(np.arange(17.0, 18.0, BEAT / 4)):
        add(out, small, ts, 0.06 + 0.03 * k, pan=(0.35 if k % 2 else -0.35))
    # cảnh 4: trống trận
    add(out, big, 18.0, 1.0); add(out, taiko(110, 40, 0.8, 2.2), 18.0, 0.8)
    for b in range(int(round((26.0 - 18.0) / (BEAT / 2)))):
        ts = 18.0 + b * BEAT / 2
        if b % 4 == 0:
            add(out, big, ts, 0.62, pan=-0.15)
        if b % 4 == 3 or b % 8 == 6:
            add(out, mid, ts, 0.38, pan=0.25)
        if b % 2 == 1:
            add(out, small, ts, 0.16, pan=(0.45 if b % 4 == 1 else -0.45))
    for cut in (CUT["S4b"], CUT["S4c"], CUT["S4d"]):
        add(out, big, cut, 0.75); add(out, mid, cut, 0.35, pan=0.3)
    for k, ts in enumerate(np.arange(25.0, 26.0, BEAT / 4)):
        add(out, small, ts, 0.12 + 0.04 * k, pan=(0.4 if k % 2 else -0.4))
    # cảnh 5: ba tiếng trống lớn rồi lặng
    for k, ts in enumerate((26.0, 26.5, 27.0, 28.5)):
        add(out, big, ts, (1.0, 0.6, 0.75, 0.5)[k]); add(out, taiko(100, 38, 0.9, 2.4), ts, 0.4)
    return reverb(out, IR_HALL, 0.3) * 0.32


def flute(phrase, gain=1.0):
    """Sáo trúc: glide, vibrato trễ, hơi thổi."""
    s0 = phrase[0][0]; e0 = phrase[-1][0] + phrase[-1][1] + 0.6
    n = int((e0 - s0) * SR)
    tt = np.arange(n) / SR + s0
    fr = np.zeros(n); amp = np.zeros(n); vdepth = np.zeros(n)
    for (s, d, note, a) in phrase:
        m = (tt >= s) & (tt < s + d)
        fr[m] = midi(nm(note))
        local = tt - s
        e = np.clip(local / 0.09, 0, 1) * np.clip((s + d + 0.18 - tt) / 0.25, 0, 1)
        amp = np.maximum(amp, np.where((tt >= s - 0.01) & (tt < s + d + 0.2), e * a, 0))
        vdepth = np.where(m, np.clip((local - 0.28) / 0.5, 0, 1), vdepth)
    fr[fr == 0] = np.max(fr)
    for i in range(1, n):   # giữ cao độ khi nghỉ
        if fr[i] == 0:
            fr[i] = fr[i - 1]
    fr = ss.lfilter([1 - np.exp(-1 / (0.045 * SR))], [1, -np.exp(-1 / (0.045 * SR))], fr, zi=[fr[0] * np.exp(-1 / (0.045 * SR))])[0]
    fr *= 1 + 0.0075 * vdepth * np.sin(2 * np.pi * 5.3 * tt)
    ph = np.cumsum(fr) / SR
    tone = np.sin(2 * np.pi * ph) + 0.22 * np.sin(4 * np.pi * ph + 0.3) + 0.07 * np.sin(6 * np.pi * ph)
    breath = bp(white(n), 1800, 7000) * 0.16 + bp(white(n), 600, 1600) * 0.05
    chiff = np.zeros(n)
    for (s, d, note, a) in phrase:
        i = int((s - s0) * SR); k = min(n - i, int(0.06 * SR))
        chiff[i:i + k] += np.exp(-np.arange(k) / SR / 0.015) * a
    y = (tone * (1 + 0.04 * lp(white(n), 8)) + breath * (1 + 0.6 * chiff[:n])) * amp + hp(white(n), 2000) * chiff * 0.08
    out = np.zeros((N, 2))
    add(out, y, s0, pan=0.12)
    return reverb(out, IR_HALL, 0.48) * gain


def brass():
    """Kèn đồng trầm (D trưởng) dâng lên ở cảnh kết."""
    out = np.zeros((N, 2))
    s, e = 25.9, 30.0
    n = int((e - s) * SR)
    sw = np.clip((np.arange(n) / SR) / 1.6, 0, 1) ** 1.6 * np.clip((e - s - np.arange(n) / SR) / 1.4, 0, 1)
    for j, nn in enumerate(["D2", "A2", "D3", "F#3", "A3"]):
        f = midi(nm(nn))
        o = saw_osc(f, n) + saw_osc(f * 1.004, n) * 0.7
        cut = 500 + 1300 * sw
        y = lp(o, 1400) * 0.6 + lp(o, 650) * 0.4
        add(out, y * sw * (0.9 if j < 2 else 0.6), s, pan=(-0.3 + 0.15 * j))
    return reverb(out, IR_HALL, 0.4) * 0.09


def risers():
    out = np.zeros((N, 2))
    for s, e, g in ((16.6, 18.0, 0.1), (24.8, 26.0, 0.1)):
        n = int((e - s) * SR)
        tt = np.arange(n) / SR
        y = hp(white(n), 2500) * (tt / (e - s)) ** 2.5
        add(out, y, s, g)
    # chũm chọe ngân tại 18.0 và 26.0
    for s, g in ((18.0, 0.13), (26.0, 0.16)):
        n = int(3.0 * SR)
        y = hp(white(n), 3500) * np.exp(-np.arange(n) / SR / 0.9)
        add(out, y, s, g)
    return reverb(out, IR_HALL, 0.35)


def build_music():
    m = pad_layer() + ostinato() + drums() + brass() + risers()
    m *= env([0, 15.5, 17.8, 18.0, 25.9, 26.0, 30], [1.6, 1.5, 1.2, 0.8, 0.8, 0.85, 0.85])[:, None]
    m += flute([(0.7, 0.9, "A4", 0.55), (1.6, 0.35, "C5", 0.6), (1.95, 1.3, "D5", 0.7),
                (3.25, 0.3, "C5", 0.55), (3.55, 0.3, "A4", 0.55), (3.85, 0.35, "G4", 0.5), (4.2, 1.1, "A4", 0.5)], 0.055)
    m += flute([(26.3, 0.45, "A4", 0.6), (26.75, 0.35, "B4", 0.6), (27.1, 0.45, "D5", 0.7), (27.55, 1.4, "E5", 0.75),
                (28.95, 0.35, "F#5", 0.7), (29.3, 0.7, "D5", 0.6)], 0.05)
    return m


# ----------------------------------------------------------------------------- SFX
def impulse_train(rate, s, e, dur, make, gain_fn=lambda tt: 1.0, pan_spread=0.7):
    out = np.zeros((N, 2))
    ts = s
    while ts < e:
        ts += rng.exponential(1.0 / rate)
        if ts >= e:
            break
        add(out, make(), ts, gain_fn(ts) * (0.4 + 0.6 * rng.random()), pan=rng.uniform(-pan_spread, pan_spread))
    return out


def splash(size=1.0):
    n = int((0.25 + 0.35 * size) * SR)
    tt = np.arange(n) / SR
    y = bp(white(n), 300 + 400 * rng.random(), 5000) * np.exp(-tt / (0.06 + 0.12 * size))
    y += lp(white(n), 300) * np.exp(-tt / 0.08) * 0.6 * size
    return y


def bubble():
    n = int(0.08 * SR)
    tt = np.arange(n) / SR
    f0 = rng.uniform(280, 900)
    f = f0 * (1 + 2.5 * tt / 0.08)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.025)


def crackle():
    n = int(0.03 * SR)
    return hp(white(n), 1500) * np.exp(-np.arange(n) / SR / 0.004)


def creak(dur=0.9, f0=70.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = f0 * (1 + 0.35 * np.sin(np.pi * tt / dur) + 0.05 * white(n).cumsum() / np.sqrt(n))
    pulses = (np.sin(2 * np.pi * np.cumsum(f) / SR) > 0.97).astype(float)
    y = bp(pulses + 0.02 * white(n), 180, 2200)
    y = ss.lfilter([1], [1, -0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -0.55], y)   # cộng hưởng thân gỗ
    return y * np.sin(np.pi * tt / dur) ** 0.5


def wood_hit():
    n = int(0.9 * SR)
    tt = np.arange(n) / SR
    thump = np.sin(2 * np.pi * np.cumsum(90 * (1 + 1.5 * np.exp(-tt / 0.02))) / SR) * np.exp(-tt / 0.12)
    crack = bp(white(n), 900, 5000) * np.exp(-tt / 0.03)
    return thump + 0.5 * crack


def crowd(s, e, distance=1.0):
    """Tiếng hò reo xa (nguyên âm 'ô… a…' tổng hợp formant) — không có âm thanh bạo lực."""
    n = int((e - s) * SR)
    tt = np.arange(n) / SR
    y = np.zeros(n)
    for v in range(14):
        f0 = rng.uniform(105, 210) * (1 + 0.04 * np.sin(2 * np.pi * rng.uniform(0.2, 0.6) * tt + rng.random() * 6))
        src = saw_osc(f0, n)
        f1, f2 = rng.choice([(620, 1050), (700, 1200), (480, 900), (750, 1300)])
        voice = bp(src, f1 * 0.8, f1 * 1.25) + 0.6 * bp(src, f2 * 0.85, f2 * 1.2)
        swell = np.clip(np.sin(np.pi * np.clip((tt - rng.uniform(0, 1.0)) / rng.uniform(1.4, 2.6), 0, 1)), 0, 1)
        rep = (swell + np.roll(swell, int(rng.uniform(1.5, 3.0) * SR))) * 0.5
        y += voice * rep
    y = lp(y, 1800 / distance) * np.clip(tt / 0.6, 0, 1) * np.clip((e - s - tt) / 0.8, 0, 1)
    out = np.zeros((N, 2))
    add(out, y / (np.std(y) + 1e-9), s)
    return reverb(out, IR_HALL, 0.6)


def whoosh(at, dur=0.55, gain=0.12):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    e = np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 2 * (tt / dur)
    y = bp(white(n), 350, 2600) * e
    out = np.zeros((N, 2))
    add(out, stereo(y, -0.4) * np.linspace(1, 0.3, n)[:, None] + stereo(y, 0.4) * np.linspace(0.3, 1, n)[:, None], at - dur, gain)
    return out


def build_sfx(t_surface):
    out = np.zeros((N, 2))
    uw = env([0, 11.0, 11.02, t_surface - 0.05, t_surface + 0.05, 30], [0, 0, 1, 1, 0, 0])   # dưới nước
    # --- sóng/nước vỗ (luôn có, đổi tính chất theo cảnh)
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / 7.3) * (0.6 + 0.4 * slow_noise(0.5))
    wash = bp(brown(N), 70, 700) * 0.5 + bp(pink(N), 250, 2600) * 0.35 * (0.3 + 0.7 * slow_noise(1.2))
    wash_st = np.stack([wash, np.roll(wash, 9000)], 1)
    lvl = env([0, 4.5, 5.0, 11.0, 18.0, 26.0, 30], [0.75, 0.75, 0.9, 0.85, 1.0, 0.9, 0.75])
    out += wash_st * (swell * lvl)[:, None] * 0.1
    # --- gió (mạnh ở góc máy trên cao)
    gust = 0.3 + 0.7 * slow_noise(0.35)
    wind = bp(pink(N), 300, 1500) * gust
    wind2 = bp(pink(N), 900, 3200) * slow_noise(0.6) * 0.5
    wl = env([0, 5, 5.2, 11, 18, 20, 20.1, 21.83, 21.9, 23.5, 23.6, 26, 30],
             [1.0, 1.0, 0.55, 0.45, 0.5, 0.75, 0.35, 0.35, 0.8, 0.8, 0.4, 0.5, 1.0])
    out += np.stack([wind + wind2, np.roll(wind, 15000) + np.roll(wind2, 7000)], 1) * (wl * 0.065)[:, None]
    # --- mái chèo & nước vỗ mạn (cảnh 2, cảnh 4b)
    for k, ts in enumerate(np.arange(5.4, 10.8, 1.25)):
        add(out, splash(0.6), ts + rng.uniform(-0.05, 0.05), 0.05, pan=-0.3)
        add(out, splash(0.5), ts + 0.62, 0.035, pan=0.35)
    for ts in np.arange(20.0, 21.8, 0.42):
        add(out, splash(0.8), ts, 0.11, pan=-0.45); add(out, splash(0.7), ts + 0.2, 0.09, pan=0.45)
    out += impulse_train(3.0, 18.0, 26.0, 0.5, lambda: splash(rng.uniform(0.4, 1.4)), lambda ts: 0.07)
    # --- dưới nước: tiếng ù trầm + bọt khí; nổi lên mặt nước
    rumble = bp(brown(N), 45, 170) * 0.6
    out += stereo(rumble) * (uw * 0.085)[:, None]
    out += impulse_train(9.0, 11.0, t_surface, 0.08, bubble, lambda ts: 0.045)
    add(out, splash(1.4), t_surface - 0.08, 0.16)
    # --- gỗ kẽo kẹt / va cọc khi triều rút
    for ts, f0, g in ((14.2, 60, 0.05), (15.3, 75, 0.07), (16.2, 55, 0.08), (16.9, 85, 0.07), (17.45, 65, 0.09)):
        add(out, creak(rng.uniform(0.7, 1.2), f0), ts, g * 2.2, pan=rng.uniform(-0.5, 0.5))
    for ts, g in ((15.9, 0.10), (17.2, 0.14), (18.0, 0.28), (21.9, 0.12), (24.4, 0.12)):
        add(out, wood_hit(), ts, g, pan=rng.uniform(-0.3, 0.3))
    # --- tiếng hò reo xa (tổng phản công) & lửa lách tách
    out += crowd(18.1, 26.4, 1.0) * 0.035
    out += crowd(26.0, 30.0, 1.6) * env([0, 26, 27, 29, 30], [0, 0, 1, 0.6, 0.2])[:, None] * 0.025
    fire = impulse_train(45.0, 18.2, 26.2, 0.03, crackle, lambda ts: 0.05 if 23.5 <= ts < 26.0 else 0.018)
    out += fire + stereo(lp(brown(N), 260)) * (env([0, 18, 18.5, 25.8, 26.2, 30], [0, 0, 1, 1, 0, 0]) * 0.035)[:, None]
    # --- whoosh nhẹ ở các cú cắt nhanh (không lạm dụng)
    for cut in (CUT["S4b"], CUT["S4c"], CUT["S4d"]):
        out += whoosh(cut, 0.5, 0.1)
    out += whoosh(CUT["S5"], 0.9, 0.08)
    return out, uw


# ----------------------------------------------------------------------------- MIX
def duck_curve(voice, depth_db, att=0.06, rel=0.45):
    hop = SR // 100
    frames = len(voice) // hop
    rms = np.sqrt(np.mean(voice[:frames * hop].reshape(frames, hop) ** 2, 1) + 1e-12)
    act = np.clip((20 * np.log10(rms + 1e-9) + 50) / 18, 0, 1)
    g = np.zeros(frames)
    a_c = np.exp(-1 / (att * 100)); r_c = np.exp(-1 / (rel * 100))
    cur = 0.0
    for i in range(frames):
        c = a_c if act[i] > cur else r_c
        cur = c * cur + (1 - c) * act[i]
        g[i] = cur
    gain_db = -depth_db * g
    gg = 10 ** (gain_db / 20)
    return np.interp(np.arange(N), np.arange(frames) * hop + hop / 2, gg)


def load_wav(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.dtype.kind == "i" or np.max(np.abs(x)) > 2:
        x /= 32768.0
    if x.ndim > 1:
        x = x.mean(1)
    assert sr == SR, f"{path}: {sr} Hz"
    if len(x) < N:
        x = np.pad(x, (0, N - len(x)))
    return x[:N]


def write(path, x):
    wavfile.write(path, SR, np.clip(x, -1, 1).astype(np.float32))


def report(m, s, v):
    """In mức RMS (dBFS) từng thành phần theo đoạn — để kiểm tra giọng luôn nổi trên nền."""
    def db(x):
        return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    segs = [(0, 5, "S1"), (5, 11, "S2"), (11, 15, "S3-uw"), (15, 18, "S3"), (18, 20, "S4a"), (20, 21.83, "S4b"),
            (21.83, 23.5, "S4c"), (23.5, 26, "S4d"), (26, 30, "S5")]
    print("đoạn    nhạc    sfx   giọng  (dB, trước chuẩn hóa)")
    for a, b, nme in segs:
        i, j = int(a * SR), int(b * SR)
        print(f"{nme:6s} {db(m[i:j]):6.1f} {db(s[i:j]):6.1f} {db(v[i:j]):6.1f}")


def surface_time():
    cue = os.path.join(ROOT, "render", "cues.json")
    if os.path.exists(cue):
        with open(cue, encoding="utf-8") as fh:
            return float(json.load(fh).get("surface_time", 14.9))
    return 14.9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "audio", "mix.wav"))
    a = ap.parse_args()
    os.makedirs(os.path.join(ROOT, "audio"), exist_ok=True)
    ts = surface_time()
    print(f"Mặt nước (cảnh 3) tại {ts:.2f}s")
    music = hp(build_music(), 32, 2)
    sfx, uw = build_sfx(ts)
    sfx = lp(hp(sfx, 55, 2), 14000, 2) * env([0, 10.8, 11.2, 25.8, 26.2, 30], [1.8, 1.8, 1.0, 1.0, 1.5, 1.5])[:, None]
    # dưới nước: lọc thấp nhạc & môi trường
    k = uw[:, None]
    music = music * (1 - k) + lp(music, 420) * k * 0.9
    write(os.path.join(ROOT, "audio", "music.wav"), music / max(1e-9, np.max(np.abs(music))) * 0.9)
    write(os.path.join(ROOT, "audio", "sfx.wav"), sfx / max(1e-9, np.max(np.abs(sfx))) * 0.9)
    voice = np.zeros(N) if a.no_voice else load_wav(os.path.join(ROOT, "voiceover.wav"))
    dm = duck_curve(voice, 7.5) if not a.no_voice else np.ones(N)
    ds = duck_curve(voice, 4.0) if not a.no_voice else np.ones(N)
    m_part = music * dm[:, None]; s_part = sfx * ds[:, None]; v_part = stereo(voice, 0.0) * 0.5
    mix = m_part + s_part + v_part
    report(m_part, s_part, v_part)
    # fade đầu/cuối (sau khi câu 5 kết thúc lúc ~29.77 s)
    mix *= env([0, 0.25, 29.78, 30.0], [0, 1, 1, 0])[:, None]
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.89
    write(a.out, mix)
    print("peak trước chuẩn hóa:", round(float(peak), 3), "→", a.out)


if __name__ == "__main__":
    main()
