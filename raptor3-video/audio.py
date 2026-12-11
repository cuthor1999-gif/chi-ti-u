#!/usr/bin/env python3
"""Sound design for the Raptor 3 video: 25 s, 48 kHz stereo, everything synthesized.

Writes out/audio.wav (mastered to about -14 LUFS, true peak about -2 dBTP) and its AAC encode
out/audio.m4a, which render.mjs muxes into the final MP4, plus out/audio_raw.wav (the unmastered
mix, for comparison).

If loi-thoai/loi-thoai.srt exists it also writes out/audio_cho-long-tieng.(wav|m4a): the same mix
with music and effects ducked wherever a narration line is spoken, ready for a voice-over.
Events are placed on the same timeline as src/scene.js.
"""
import json
import os
import re
import subprocess

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

SR = 48000
DUR = 25.0
N = int(SR * DUR)
BPM = 120
BEAT = 60 / BPM
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, 'out')
rng = np.random.default_rng(7)


# ----------------------------------------------------------------- helpers
def tax(n):
    return np.arange(n) / SR


def nz(n):
    return rng.standard_normal(n)


def _sos(kind, f, order=2):
    return signal.butter(order, f, kind, fs=SR, output='sos')


def lp(x, f, o=2): return signal.sosfilt(_sos('lowpass', f, o), x)
def hp(x, f, o=2): return signal.sosfilt(_sos('highpass', f, o), x)
def bp(x, lo, hi, o=2): return signal.sosfilt(_sos('bandpass', [lo, hi], o), x)


def norm(x):
    m = np.max(np.abs(x))
    return x / m if m > 0 else x


def rms_norm(x):
    r = np.sqrt(np.mean(x ** 2))
    return x / r if r > 0 else x


class Bus:
    def __init__(self):
        self.x = np.zeros((2, N))

    def add(self, sig, start, gain=1.0, pan=0.0):
        sig = np.atleast_2d(sig)
        if sig.shape[0] == 1:
            sig = np.vstack([sig, sig])
        i0 = int(round(start * SR))
        a, b = max(0, i0), min(N, i0 + sig.shape[1])
        if b <= a:
            return
        gl = np.cos((pan + 1) * np.pi / 4) * np.sqrt(2)
        gr = np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)
        self.x[0, a:b] += sig[0, a - i0:b - i0] * gain * gl
        self.x[1, a:b] += sig[1, a - i0:b - i0] * gain * gr


def env_seg(n, attack, release, curve=1.0):
    """attack/release in seconds, flat in between"""
    e = np.ones(n)
    na, nr = int(attack * SR), int(release * SR)
    if na > 0:
        e[:na] = np.linspace(0, 1, na) ** curve
    if nr > 0:
        e[-nr:] *= np.linspace(1, 0, nr) ** curve
    return e


def sweep_noise(n, f0, f1, q=0.35, curve=1.0, seed_sig=None):
    """noise through a Gaussian band-pass whose centre glides f0 -> f1 (STFT overlap-add)"""
    win, hop = 1024, 256
    w = np.hanning(win)
    x = seed_sig if seed_sig is not None else nz(n + win)
    x = np.concatenate([x, np.zeros(max(0, n + win - len(x)))])
    out = np.zeros(n + win)
    acc = np.zeros(n + win)
    fr = np.fft.rfftfreq(win, 1 / SR)
    for i in range(0, n, hop):
        u = min(1.0, i / max(1, n)) ** curve
        fc = f0 * (f1 / f0) ** u
        H = np.exp(-0.5 * ((fr - fc) / (fc * q)) ** 2)
        y = np.fft.irfft(np.fft.rfft(x[i:i + win] * w) * H, win) * w
        out[i:i + win] += y
        acc[i:i + win] += w * w
    return (out / np.maximum(acc, 1e-3))[:n]


def reverb_ir(sec=2.0, decay=0.45, seed=11):
    r = np.random.default_rng(seed)
    n = int(sec * SR)
    t = tax(n)
    ir = np.vstack([r.standard_normal(n), r.standard_normal(n)]) * np.exp(-t / decay)
    ir = np.vstack([lp(ir[0], 6000), lp(ir[1], 6000)])
    ir[:, :int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


IR = reverb_ir()


def reverb(x, wet):
    y = np.vstack([signal.fftconvolve(x[0], IR[0])[:N], signal.fftconvolve(x[1], IR[1])[:N]])
    return x + wet * y


# ------------------------------------------------------------------ sounds
def roar(dur, bright=1.0, crackle=1.0, width=1.0):
    """rocket exhaust: sub rumble + body + hiss + crackle, decorrelated L/R"""
    n = int(dur * SR)
    common = nz(n)
    chans = []
    for _ in range(2):
        w = (1 - 0.5 * width) * common + 0.5 * width * nz(n)
        low = lp(w, 150, 2) * 1.3
        body = bp(nz(n) * 0.5 + w * 0.5, 140, 1400, 2) * 1.25
        hiss = bp(nz(n), 1800, 8000, 2) * 0.3 * bright
        imp = np.zeros(n)
        k = rng.random(n) < (170 / SR)
        g = rng.standard_normal(k.sum())
        imp[k] = np.sign(g) * np.abs(g) ** 1.5
        kern = nz(240) * np.exp(-np.arange(240) / 45)
        crack = hp(signal.fftconvolve(imp, kern)[:n], 700) * 1.0 * crackle
        flutter = 1 + 0.18 * norm(lp(nz(n), 9))
        chans.append((low + body + hiss + crack) * flutter)
    x = np.vstack(chans)
    return x / np.sqrt(np.mean(x ** 2))


def impact(dur=2.2, f0=95, f1=30, grit=0.6, tail=0.55):
    n = int(dur * SR)
    t = tax(n)
    f1 = max(f1, 44)
    f = f1 + (f0 - f1) * np.exp(-t / 0.11)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tail)
    thump = np.sin(2 * np.pi * np.cumsum(130 + 120 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.09) * 0.7
    click = hp(nz(n), 2000) * np.exp(-t / 0.006) * 0.45
    dirt = bp(nz(n), 150, 3500) * np.exp(-t / 0.2) * (grit + 0.3)
    return norm(body * 0.5 + thump * 1.15 + click + dirt * 1.3)


def riser(dur, f0=250, f1=7000):
    n = int(dur * SR)
    x = sweep_noise(n, f0, f1, q=0.3, curve=1.6)
    t = tax(n)
    tone = np.sin(2 * np.pi * np.cumsum(180 * (1 + 3.5 * (t / dur) ** 2)) / SR) * 0.25
    e = (t / dur) ** 2.2
    return norm((rms_norm(x) * 0.8 + tone) * e)


def whoosh(dur=0.7, f0=350, f1=3000):
    n = int(dur * SR)
    half = n // 2
    a = sweep_noise(half, f0, f1, q=0.4)
    b = sweep_noise(n - half, f1, f0 * 0.8, q=0.4)
    x = np.concatenate([a, b])
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.6
    x = rms_norm(x) * e
    pan = np.linspace(-0.7, 0.7, n)
    return np.vstack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)]) * 1.4


def blip(f=1700, dur=0.12, f2=1.5):
    t = tax(int(dur * SR))
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * f2 * t)) * np.exp(-t / 0.028)


def tick(f=2600):
    t = tax(int(0.025 * SR))
    return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.004)


def ding(f=1320):
    t = tax(int(1.0 * SR))
    x = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t / d) for a, m, d in [(1, 1, 0.35), (0.5, 2.01, 0.2), (0.25, 3.0, 0.12)])
    return x * (1 - np.exp(-t / 0.002))


def kick():
    n = int(0.45 * SR)
    t = tax(n)
    f = 44 + 110 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.2)
    x += hp(nz(n), 3000) * np.exp(-t / 0.004) * 0.25
    return norm(x)


def hat(dec=0.035):
    n = int(0.12 * SR)
    return hp(nz(n), 7000, 4) * np.exp(-tax(n) / dec)


def clap():
    n = int(0.3 * SR)
    t = tax(n)
    x = bp(nz(n), 900, 5000) * (np.exp(-t / 0.09) + 0.6 * np.exp(-np.maximum(0, t - 0.012) / 0.01) * (t > 0.012))
    x += np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.4
    return norm(x)


def whump():
    n = int(0.6 * SR)
    t = tax(n)
    x = lp(nz(n), 500) * np.exp(-t / 0.12) * 1.2 + np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.05)) * t) * np.exp(-t / 0.2)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return norm(x)


def saw_add(f, t, nharm=12, tilt=6.0, dec=None):
    x = np.zeros_like(t)
    for k in range(1, nharm + 1):
        if f * k > SR / 2.2:
            break
        a = (1 / k) * np.exp(-k / tilt)
        if dec is not None:
            a = a * np.exp(-t * (dec[0] + dec[1] * k))
        x += a * np.sin(2 * np.pi * f * k * t + k * 0.7)
    return x


NOTE = dict(Bb1=58.27, C2=65.41, D2=73.42, F2=87.31, Bb2=116.54, C3=130.81, D3=146.83, E3=164.81, F3=174.61,
            G3=196.00, A3=220.00, Bb3=233.08, C4=261.63, D4=293.66, E4=329.63, F4=349.23, G4=392.00, A4=440.00,
            Bb4=466.16, C5=523.25, D5=587.33)
CHORDS = {
    'Dm': (['D3', 'F3', 'A3', 'D4'], 'D2', ['D4', 'F4', 'A4', 'D5']),
    'Bb': (['Bb2', 'D3', 'F3', 'Bb3'], 'Bb1', ['Bb3', 'D4', 'F4', 'Bb4']),
    'F': (['C3', 'F3', 'A3', 'C4'], 'F2', ['C4', 'F4', 'A4', 'C5']),
    'C': (['C3', 'E3', 'G3', 'C4'], 'C2', ['C4', 'E4', 'G4', 'C5']),
}
# bar start (s) -> chord; bars are 2 s long at 120 BPM
PROG = [(2, 'Dm'), (4, 'Bb'), (6, 'Dm'), (8, 'Bb'), (10, 'F'), (12, 'C'), (14, 'Dm'), (16, 'Bb'),
        (18, 'F'), (20, 'C'), (22, 'Dm'), (24, 'Dm')]


def chord_at(t):
    c = PROG[0][1]
    for s, name in PROG:
        if t >= s:
            c = name
    return CHORDS[c]


# shaft speed profile (rev/s) from scene.js, used for the turbopump whine
def shaft(keys, t):
    return np.interp(t, [k[0] for k in keys], [k[1] for k in keys])


W_L = [[0, 0], [6.3, 0], [7.3, 0.6], [10.55, 0.6], [11.6, 1.9], [18.0, 1.9], [18.6, 0], [25, 0]]
W_R = [[0, 0], [6.5, 0], [7.5, 0.6], [10.8, 0.6], [11.8, 1.9], [18.0, 1.9], [18.6, 0], [25, 0]]


# -------------------------------------------------------------------- mix
sfx = Bus()      # ui, whooshes, risers, flow
rb = Bus()       # rocket roars
hb = Bus()       # impacts / thumps
mus = Bus()      # music
T = tax(N)

# --- HOOK 0–3 s: ignition, slam, riser
r = roar(3.75, bright=1.1)
e = env_seg(r.shape[1], 0.015, 0.0)
e *= np.interp(tax(r.shape[1]), [0, 1.45, 1.55, 3.25, 3.7, 3.75], [0.8, 0.8, 1.0, 1.0, 0.0, 0.0])
rb.add(r * e, 0.0, 0.9)
hb.add(impact(2.5, 110, 30, 0.8, 0.7), 0.0, 1.0)
hb.add(impact(2.0, 90, 28, 0.9, 0.5), 1.5, 0.95)
sfx.add(blip(1400, 0.15), 1.5, 0.12)
sfx.add(whoosh(0.5, 900, 3500), 2.1, 0.18)
sfx.add(riser(0.62, 300, 6000), 2.4, 0.4)
# --- 3.0 transition: hit + scan sweep
hb.add(impact(2.5, 70, 26, 0.3, 0.8), 3.0, 0.75)
scan = sweep_noise(int(0.8 * SR), 6000, 900, q=0.25)
sfx.add(rms_norm(scan) * np.sin(np.pi * np.linspace(0, 1, len(scan))), 3.0, 0.12)
for i in range(8):                     # title letters
    sfx.add(tick(2200 + 120 * i), 3.3 + i * 0.045 + 0.12, 0.1, pan=-0.4 + i * 0.1)
for i, tt in enumerate([4.2, 4.45, 4.7, 4.95]):   # part labels
    sfx.add(blip(1600 + 140 * i), tt, 0.1, pan=(-0.5 if i % 2 else 0.5))
# --- camera moves
for tt in (5.95, 9.95, 13.95, 17.95):
    sfx.add(whoosh(0.8), tt, 0.2)
# --- headers / labels / badges
for tt in (6.35, 10.35, 14.35, 18.6):
    sfx.add(blip(1250, 0.16, 2.0), tt, 0.13)
for tt, pn in ((6.95, -0.5), (7.2, 0.5), (10.75, -0.5), (11.0, 0.5), (14.95, 0), (16.45, -0.5), (16.65, 0.5)):
    sfx.add(blip(1900, 0.1), tt, 0.09, pan=pn)
sfx.add(ding(1318.5), 12.25, 0.16)
hb.add(impact(1.2, 70, 35, 0.2, 0.3), 12.25, 0.3)
# --- propellant flow + turbopump whine (tracks shaft speed)
flow = bp(nz(N), 500, 2600)
flow_env = np.interp(T, [0, 6.25, 7.0, 18.0, 18.5, 25], [0, 0, 1, 1, 0, 0]) * (1 + 0.25 * norm(lp(nz(N), 3)))
sfx.add(np.vstack([rms_norm(flow) * flow_env, rms_norm(bp(nz(N), 500, 2600)) * flow_env]), 0, 0.022)
for keys, mul, pan in ((W_L, 1.0, -0.45), (W_R, 1.07, 0.45)):
    w = shaft(keys, T)
    f = 90 + 820 * w * mul
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3.01 * ph)
    amp = (w / 1.9) ** 0.8 * (1 + 0.08 * np.sin(2 * np.pi * 5.3 * T))
    sfx.add(tone * amp, 0, 0.028, pan=pan)
# --- preburner ignitions
hb.add(whump(), 10.4, 0.5, pan=-0.5)
hb.add(whump(), 10.65, 0.5, pan=0.5)
r2 = roar(7.6, bright=0.6, crackle=0.4)          # soft preburner rumble until cutoff
e2 = np.interp(tax(r2.shape[1]), [0, 0.3, 7.25, 7.6], [0, 1, 1, 0])
rb.add(r2 * e2, 10.4, 0.07)
# --- build 14–16 s and main ignition at 16 s
sfx.add(riser(2.0, 200, 8000), 14.0, 1.3)
for i in range(32):                    # snare roll speeding up
    tt = 14.0 + 2.0 * (1 - (1 - i / 32) ** 1.7)
    sfx.add(clap(), tt, 0.2 + 0.8 * (i / 32) ** 2)
r3 = roar(2.7, bright=1.2)
e3 = np.interp(tax(r3.shape[1]), [0, 0.06, 0.25, 2.0, 2.4, 2.7], [0, 1.25, 1.0, 1.0, 0.0, 0.0])
rb.add(r3 * e3, 16.0, 0.7)
hb.add(impact(2.6, 120, 28, 0.9, 0.75), 16.0, 1.0)
sfx.add(ding(880), 16.0, 0.08)
# --- line-up 18–21.5 s: pops + counter ticks
for i in range(3):
    sfx.add(blip(1500 + 200 * i, 0.12), 18.95 + i * 0.12, 0.1, pan=-0.6 + 0.6 * i)
for k, tt in enumerate(np.arange(19.1, 20.2, 0.055)):
    sfx.add(tick(2400 + 300 * (k % 3)), tt, 0.06, pan=(-0.4, 0, 0.4)[k % 3])
sfx.add(ding(1567.98), 20.2, 0.15)
# --- outro 21.5–25 s
sfx.add(riser(0.5, 400, 7000), 21.5, 0.4)
r4 = roar(3.0, bright=1.3, crackle=1.3, width=1.6)
e4 = np.interp(tax(r4.shape[1]), [0, 0.05, 0.4, 2.2, 3.0], [0, 0.8, 1.15, 1.0, 0.0])
rb.add(r4 * e4, 22.0, 0.85)
for tt, g in ((22.0, 0.9), (22.13, 0.7), (22.27, 0.8)):
    hb.add(impact(2.2, 100, 27, 0.7, 0.6), tt, g)
hb.add(impact(1.6, 80, 34, 0.3, 0.35), 22.22, 0.4)
for k, tt in enumerate(np.arange(22.47, 23.15, 0.05)):
    sfx.add(tick(2600 + 250 * (k % 2)), tt, 0.05)
sfx.add(ding(1318.5), 23.45, 0.16)
sfx.add(blip(2100, 0.2, 1.5), 23.45, 0.08)

# --- MUSIC (120 BPM, D minor)
def beat_times(t0, t1, sub=1):
    return np.arange(t0, t1 - 1e-6, BEAT / sub)


# pad 3–25 s
for i, (s, name) in enumerate(PROG):
    t0 = max(3.0, s)
    t1 = PROG[i + 1][0] if i + 1 < len(PROG) else 25.0
    if t1 <= t0:
        continue
    dur = t1 - t0 + 0.7
    tt = tax(int(dur * SR))
    x = np.zeros_like(tt)
    for nm in CHORDS[name][0]:
        for det in (-0.004, 0.0, 0.004):
            x += saw_add(NOTE[nm] * (1 + det), tt, nharm=10, tilt=3.0)
    x = lp(x, 1800) * env_seg(len(tt), 0.35, 0.7)
    mus.add(np.vstack([x, np.roll(x, 300)]), t0, 0.09 if t0 < 6 else 0.05)
# kicks
kicks = list(beat_times(6.0, 14.0)) + list(beat_times(16.0, 21.5)) + [22.0, 23.0, 24.0]
for tt in kicks:
    g = 0.65 if tt < 10 else 0.75
    if tt >= 22:
        g = 0.9
    mus.add(kick(), tt, g)
# hats
for tt in beat_times(6.0, 14.0, 2):
    if (round((tt - 6.0) / (BEAT / 2))) % 2 == 1:
        mus.add(hat(), tt, 0.1, pan=0.3)
for tt in beat_times(16.0, 18.0, 4):
    mus.add(hat(0.02), tt, 0.07, pan=0.3)
for tt in beat_times(18.0, 21.5, 2):
    mus.add(hat(), tt, 0.08, pan=0.3)
# claps on 2 and 4
for t0, t1 in ((10.0, 14.0), (16.0, 21.5)):
    for tt in beat_times(t0, t1):
        if round((tt - t0) / BEAT) % 2 == 1:
            mus.add(clap(), tt, 0.22, pan=-0.1)
mus.add(clap(), 23.0, 0.3)
# bass: 8th-note pluck on the chord root
for t0, t1 in ((6.0, 14.0), (16.0, 21.5)):
    for tt in beat_times(t0, t1, 2):
        f = NOTE[chord_at(tt + 1e-3)[1]]
        nt = tax(int(0.26 * SR))
        x = saw_add(f, nt, nharm=16, tilt=8.0, dec=(5.0, 1.4)) + 0.8 * np.sin(2 * np.pi * f * nt) * np.exp(-nt * 6)
        x *= env_seg(len(nt), 0.003, 0.03)
        mus.add(x, tt, 0.16)
for tt, nm in ((22.0, 'D2'),):          # finale: long low note
    nt = tax(int(3.0 * SR))
    x = (saw_add(NOTE[nm], nt, nharm=10, tilt=4.0) + np.sin(2 * np.pi * NOTE[nm] * nt)) * np.exp(-nt / 1.4)
    mus.add(lp(x, 600) * env_seg(len(nt), 0.01, 0.4), tt, 0.25)
# arpeggio (16ths) for energy in steps 2 and 4
for t0, t1 in ((10.0, 14.0), (18.0, 21.5)):
    for k, tt in enumerate(beat_times(t0, t1, 4)):
        notes = chord_at(tt + 1e-3)[2]
        f = NOTE[notes[(0, 1, 2, 3, 2, 1)[k % 6]]]
        nt = tax(int(0.2 * SR))
        x = (np.sin(2 * np.pi * f * nt) + 0.3 * np.sin(4 * np.pi * f * nt)) * np.exp(-nt / 0.06)
        mus.add(x, tt, 0.045, pan=(-0.5, 0.5)[k % 2])

# --- master
def tame(x, k, win=0.025):
    """Crest-factor control: soft-clip every sample against k x the local RMS (stereo-linked).
    Quiet passages pass untouched; spiky transients (crackle, clicks) are rounded off, so the
    final limiter has little left to do and the balance between sections survives mastering."""
    L = max(1, int(win * SR))
    p = signal.fftconvolve(np.mean(x ** 2, axis=0), np.ones(L) / L, mode='same')
    th = k * np.sqrt(np.maximum(p, 0)) + 1e-9
    return th * np.tanh(x / th)


def lufs(x):
    """integrated loudness, ITU-R BS.1770-4 (K-weighting at 48 kHz, absolute + relative gate)"""
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285],
                       [1.0, -1.69065929318241, 0.73248077421585], x, axis=1)
    y = signal.lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], y, axis=1)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    c = np.cumsum(np.pad(y ** 2, ((0, 0), (1, 0))), axis=1)
    st = np.arange(0, y.shape[1] - blk + 1, hop)
    z = ((c[:, st + blk] - c[:, st]) / blk).sum(axis=0)
    ld = -0.691 + 10 * np.log10(z + 1e-20)
    g = ld > -70
    g &= ld > -0.691 + 10 * np.log10(z[g].mean()) - 10
    return -0.691 + 10 * np.log10(z[g].mean())


def limit(x, ceil_db, look=0.004, release_db_s=45.0):
    """look-ahead true-peak limiter: 4x-oversampled peak detection, gain reduction held over the
    look-ahead window, linear-in-dB release, boxcar-smoothed attack (never overshoots the ceiling)"""
    n = x.shape[1]
    up = np.abs(signal.resample_poly(x, 4, 1, axis=1)).max(axis=0)[:4 * n].reshape(n, 4).max(axis=1)
    need = np.maximum(0.0, 20 * np.log10(np.maximum(up, 1e-12)) - ceil_db)
    w = 2 * int(look * SR) + 1
    h = ndimage.maximum_filter1d(need, w, mode='nearest')
    ramp = release_db_s / SR * np.arange(n)
    gr = np.maximum.accumulate(h + ramp) - ramp
    gr = ndimage.uniform_filter1d(gr, w, mode='nearest')
    return x * 10 ** (-gr / 20), gr


def srt_cues(path):
    """[(start, end, text)] from an .srt file"""
    cues = []
    for block in re.split(r'\n\s*\n', open(path, encoding='utf-8-sig').read().replace('\r\n', '\n').strip()):
        lines = block.strip().split('\n')
        m = re.match(r'(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)', lines[1] if len(lines) > 1 else '')
        if m:
            v = [int(x) for x in m.groups()]
            cues.append((v[0] * 3600 + v[1] * 60 + v[2] + v[3] / 1000, v[4] * 3600 + v[5] * 60 + v[6] + v[7] / 1000,
                         ' '.join(lines[2:])))
    return cues


def voice_env(cues, pre=0.15, post=0.25, ramp=0.25):
    """0..1: 1 while a line is spoken (plus pre/post roll), raised-cosine ramps; gaps shorter than
    pre + post merge, so the bed does not pump up between lines"""
    m = np.zeros(N)
    for a, b, _ in cues:
        m[max(0, int((a - pre) * SR)):min(N, int((b + post) * SR))] = 1
    w = np.hanning(int(ramp * SR))
    return np.clip(signal.fftconvolve(m, w / w.sum(), mode='same'), 0, 1)


# how far each bus drops under the narration (dB); impacts drop least so the hits still land
DUCK_DB = dict(music=-10, roar=-9, sfx=-6, hits=-4)


def build_mix(vo=None):
    """pre-master stereo mix; vo = narration envelope from voice_env() to duck under, or None"""
    v = np.zeros(N) if vo is None else vo
    g = lambda db: 10 ** (db * v / 20)
    music = reverb(tame(mus.x, 2.8) * g(DUCK_DB['music']), 0.22) * 3.1
    fx = reverb(sfx.x * g(DUCK_DB['sfx']) + tame(rb.x, 1.9) * g(DUCK_DB['roar']) + tame(hb.x, 2.2) * g(DUCK_DB['hits']), 0.18)
    duck = np.interp(T, [0, 15.9, 16.0, 17.8, 18.2, 21.9, 22.0, 24.0, 25], [1, 1, 0.65, 0.65, 1, 1, 0.75, 0.85, 0.85])
    x = fx + music * duck
    x = np.vstack([hp(x[0], 38, 3), hp(x[1], 38, 3)])
    x = tame(x, 2.5, 0.05)                               # soft clipper ahead of the limiter
    # band-limit to 16 kHz before the true-peak limiter: otherwise the AAC encoder's own low-pass
    # rebuilds the clipped peaks and the encoded file overshoots by 2-4 dB
    x = signal.sosfiltfilt(signal.butter(8, 16000, 'low', fs=SR, output='sos'), x, axis=1)
    return x * np.interp(T, [0, 24.55, 25.0], [1, 1, 0])  # matches the visual fade-out


mix = build_mix()

os.makedirs(OUT_DIR, exist_ok=True)
wavfile.write(os.path.join(OUT_DIR, 'audio_raw.wav'), SR, (mix / np.max(np.abs(mix)) * 0.95 * 32767).T.astype(np.int16))

# master for TikTok / Reels / Shorts: gain to -14 LUFS into the limiter (ceiling -2.4 dBTP, leaving
# headroom for the AAC encoder); iterate because limiting lowers the loudness a little
TARGET, CEIL = -14.0, -2.4
gain = TARGET - lufs(mix)
for _ in range(5):
    y, gr = limit(mix * 10 ** (gain / 20), CEIL)
    li = lufs(y)
    if abs(li - TARGET) < 0.05:
        break
    gain += TARGET - li
final = os.path.join(OUT_DIR, 'audio.wav')
wavfile.write(final, SR, np.clip(y.T * 32767, -32767, 32767).astype(np.int16))


def measure(path):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'loudnorm=print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    return json.loads(p.stderr[p.stderr.rindex('{'):p.stderr.rindex('}') + 1])


def to_aac(wav):
    """AAC for the MP4. ffmpeg's native encoder re-synthesizes dense noise (perceptual noise
    substitution, TNS) with far higher peaks than the source, so both are off; 256 kb/s keeps the
    peaks within ~0.5 dB of the WAV."""
    m4a = wav[:-4] + '.m4a'
    subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', wav, '-c:a', 'aac', '-b:a', '256k',
                    '-aac_pns', '0', '-aac_tns', '0', m4a], check=True)
    return m4a


m4a = to_aac(final)
m, a = measure(final), measure(m4a)
print(f"wrote {final}: {m['input_i']} LUFS (own meter {li:.2f}), true peak {m['input_tp']} dBTP, "
      f"LRA {m['input_lra']}, gain {gain:+.1f} dB, max limiting {gr.max():.1f} dB")
print(f"wrote {m4a}: {a['input_i']} LUFS, true peak {a['input_tp']} dBTP after AAC encoding")

# bed for a voice-over: same master gain, so everything between the lines sounds exactly as above
SRT = os.path.join(ROOT, 'loi-thoai', 'loi-thoai.srt')
if os.path.exists(SRT):
    cues = srt_cues(SRT)
    vo = voice_env(cues)
    yv, grv = limit(build_mix(vo) * 10 ** (gain / 20), CEIL)
    bed = os.path.join(OUT_DIR, 'audio_cho-long-tieng.wav')
    wavfile.write(bed, SR, np.clip(yv.T * 32767, -32767, 32767).astype(np.int16))
    bm4a = to_aac(bed)
    b = measure(bm4a)
    print(f"wrote {bm4a}: {len(cues)} lines, ducked {np.mean(vo > 0.5) * 100:.0f}% of the time, "
          f"{b['input_i']} LUFS, true peak {b['input_tp']} dBTP")
