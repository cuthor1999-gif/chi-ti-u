"""Nhac nen cho video 3D (ban 2), tong hop hoan toan bang numpy, khop voi cac moc hinh anh:
0-4.5s quat tang toc | 5.0/5.35/5.7s tam che nhac len | 9.6s tach cum | 11.9-15.6s den quet qua tung cum
| ~18.1s cac cum ghep lai | 19s vo ngoai tro lai | 24-25s mo dan.  Xuat WAV stereo 44.1 kHz.
"""
import sys
import wave

import numpy as np

SR = 44100
T = 25.0
n = int(SR * T)
t = np.arange(n) / SR
rng = np.random.default_rng(21)


def smooth(a, b, x):
    y = np.clip((x - a) / (b - a), 0, 1)
    return y * y * (3 - 2 * y)


def bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = smooth(lo * 0.7, lo, f) * (1 - smooth(hi, hi * 1.4, f))
    return np.fft.irfft(X * m, len(x))


def sweep_filter(x, center_fn, q=1.2, block=2048):
    """loc thong dai co tan so trung tam thay doi theo thoi gian (STFT don gian)"""
    hop = block // 2
    win = np.hanning(block)
    out = np.zeros(len(x) + block)
    f = np.fft.rfftfreq(block, 1 / SR)
    xp = np.concatenate([x, np.zeros(block)])
    for s in range(0, len(x), hop):
        seg = xp[s:s + block] * win
        fc = center_fn((s + hop) / SR)
        bw = fc / q
        m = np.exp(-0.5 * ((f - fc) / bw) ** 2)
        out[s:s + block] += np.fft.irfft(np.fft.rfft(seg) * m, block) * win
    return out[:len(x)] / 1.5


def shift(x, sec):
    d = int(sec * SR)
    y = np.zeros_like(x)
    y[d:] = x[:-d]
    return y


def reverb(x, delays, g=0.74, k=20):
    out = np.zeros_like(x)
    for D in delays:
        y = x.copy()
        for i in range(1, k):
            y += (g ** i) * shift(x, D * i)
        out += y
    return out / len(delays)


def place(buf, t0, sig, amp=1.0):
    i0 = int(t0 * SR)
    m = min(len(sig), n - i0)
    if m > 0:
        buf[i0:i0 + m] += amp * sig[:m]


# ---------------- hop am (E minor): Em C D Em C G D Em C Em
NOTE = dict(E2=82.41, G2=98.0, A2=110.0, B2=123.47, C3=130.81, D3=146.83, E3=164.81, Fs3=185.0, G3=196.0,
            A3=220.0, B3=246.94, C4=261.63, D4=293.66, E4=329.63, G4=392.0)
CH = dict(Em=["E3", "G3", "B3"], C=["C3", "E3", "G3"], D=["D3", "Fs3", "A3"], G=["G2", "B2", "D3"])
PROG = [(0.0, "Em"), (5.0, "C"), (7.5, "D"), (9.6, "Em"), (12.2, "C"), (14.4, "G"), (16.3, "D"), (19.0, "Em"),
        (21.5, "C"), (23.0, "Em")]


def chord_at(x):
    c = PROG[0][1]
    for t0, name in PROG:
        if x >= t0:
            c = name
    return [NOTE[k] for k in CH[c]]


pad = np.zeros(n)
bass = np.zeros(n)
for i, (t0, name) in enumerate(PROG):
    t1 = PROG[i + 1][0] if i + 1 < len(PROG) else T + 1
    env = smooth(t0 - 0.35, t0 + 0.35, t) * (1 - smooth(t1 - 0.35, t1 + 0.35, t))
    if i == 0:
        env = 1 - smooth(t1 - 0.35, t1 + 0.35, t)
    sig = np.zeros(n)
    for k in CH[name]:
        f = NOTE[k]
        for det in (-0.002, 0.0, 0.0023):
            ph = rng.uniform(0, 2 * np.pi)
            for h in range(1, 8):
                sig += np.sin(2 * np.pi * f * (1 + det) * h * t + ph * h) / h ** 1.8
    pad += sig * env
    root = NOTE[CH[name][0]]
    while root > 70:
        root /= 2
    bass += (np.sin(2 * np.pi * root * t) + 0.25 * np.sin(4 * np.pi * root * t)) * env
pad /= np.abs(pad).max()
pad_auto = 0.35 + 0.35 * smooth(4.5, 7.5, t) + 0.3 * smooth(18.5, 19.5, t)

beat = 0.6
pos = np.mod(t - 6.6, beat)
pulse = np.where(t > 6.6, 0.3 + 0.7 * np.exp(-pos * 6), 0.3)
bass = bass / np.abs(bass).max() * pulse * smooth(0.5, 6.6, t)

# ---------------- arpeggio (8 not, 16 not khi den quet)
arp = np.zeros(n)
pattern = [0, 1, 2, 1, 2, 0, 1, 2]
tt, k = 6.6, 0
while tt < 23.6:
    ch = chord_at(tt)
    oct_ = 2 if (k // 8) % 2 == 0 else 4
    f = ch[pattern[k % 8]] * oct_
    L = int(1.0 * SR)
    lt = np.arange(L) / SR
    note = (np.sin(2 * np.pi * f * lt) + 0.35 * np.sin(4 * np.pi * f * lt) + 0.1 * np.sin(6 * np.pi * f * lt))
    note *= np.exp(-lt * 6) * smooth(0, 0.004, lt)
    place(arp, tt, note)
    step = 0.15 if 11.5 <= tt < 16.3 else 0.3
    tt += step
    k += 1
arp /= np.abs(arp).max()
arp_auto = smooth(6.6, 8.0, t) * (0.75 + 0.25 * smooth(11.4, 11.8, t) * (1 - smooth(16.0, 16.4, t)))

# ---------------- trong nhe (kick) theo nhip 9.6-18 va 19-23.5
kick = np.zeros(n)
kl = np.arange(int(0.35 * SR)) / SR
ksig = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-kl * 30)) / SR) * np.exp(-kl * 9)
for tt in np.arange(9.6, 18.0, beat):
    place(kick, tt, ksig, 0.8)
for tt in np.arange(19.0, 23.5, beat):
    place(kick, tt, ksig, 0.8)
hat = np.zeros(n)
hn = bandpass(rng.standard_normal(n), 7000, 16000)
hn /= np.abs(hn).max()
for tt in np.arange(9.9, 18.0, beat):
    i0 = int(tt * SR)
    L = int(0.06 * SR)
    hat[i0:i0 + L] += hn[i0:i0 + L] * np.exp(-np.arange(L) / SR * 70)

# ---------------- tieng dong co: rit theo toc do quat + gio
omega = 0.06 + 0.24 * smooth(0.0, 4.0, t) - 0.1 * smooth(9.0, 10.5, t) + 0.1 * smooth(16.5, 18.5, t)
norm = (omega - 0.06) / 0.24
freq = 170 + 650 * norm
ph = 2 * np.pi * np.cumsum(freq) / SR
whine = (np.sin(ph) + 0.35 * np.sin(2.02 * ph) + 0.15 * np.sin(3.1 * ph)) * (0.25 + 0.75 * norm)
air = sweep_filter(rng.standard_normal(n), lambda x: 300 + 900 * float(np.interp(x, t[::441], norm[::441])), q=0.8)
air = air / np.abs(air).max() * (0.3 + 0.7 * norm)
engine = (0.22 * whine + 0.5 * air) * (1 - 0.5 * smooth(5.5, 7.5, t)) * (1 - smooth(23.5, 25.0, t))

# ---------------- hieu ung chuyen canh
noise = rng.standard_normal(n)


def whoosh(t0, t1, f0, f1, up=True):
    def fc(x):
        a = np.clip((x - t0) / (t1 - t0), 0, 1)
        return f0 * (f1 / f0) ** a
    s = sweep_filter(noise, fc, q=1.0)
    s /= np.abs(s).max()
    if up:
        env = smooth(t0, t1, t) ** 2 * (1 - smooth(t1, t1 + 0.12, t))
    else:
        env = smooth(t0, t0 + 0.15, t) * (1 - smooth(t0 + 0.15, t1, t))
    return s * env


fx = whoosh(3.4, 5.0, 300, 5000) * 0.6
fx += whoosh(8.4, 9.6, 400, 6000) * 0.55          # truoc khi tach cum
fx += whoosh(9.6, 11.2, 4000, 300, up=False) * 0.5  # cac cum troi ra
fx += whoosh(16.3, 18.1, 300, 4000) * 0.5          # ghep lai
fx += whoosh(17.6, 19.0, 500, 7000) * 0.45


def impact(amp):
    L = int(2.8 * SR)
    lt = np.arange(L) / SR
    f = 34 + 70 * np.exp(-lt * 7)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-lt * 2.0)
    nz = bandpass(rng.standard_normal(L + 4096), 60, 1200)[:L]
    nz = nz / np.abs(nz).max() * np.exp(-lt * 5)
    return amp * (boom + 0.3 * nz)


def clank(base):
    L = int(1.2 * SR)
    lt = np.arange(L) / SR
    s = np.zeros(L)
    for mult, dec, a in ((1.0, 7, 1.0), (2.41, 10, 0.6), (3.97, 14, 0.4), (5.62, 18, 0.25)):
        s += a * np.sin(2 * np.pi * base * mult * lt) * np.exp(-lt * dec)
    nz = bandpass(rng.standard_normal(L + 4096), 2000, 9000)[:L]
    s += 0.6 * nz / np.abs(nz).max() * np.exp(-lt * 40)
    return s / np.abs(s).max()


def bell(f):
    L = int(2.2 * SR)
    lt = np.arange(L) / SR
    s = (np.sin(2 * np.pi * f * lt) + 0.45 * np.sin(2 * np.pi * f * 2.76 * lt) * np.exp(-lt * 2)
         + 0.2 * np.sin(2 * np.pi * f * 5.4 * lt) * np.exp(-lt * 4))
    return s * np.exp(-lt * 2.2) * smooth(0, 0.003, lt)


hits = np.zeros(n)
place(hits, 5.0, impact(0.55))
place(hits, 9.6, impact(1.0))
place(hits, 18.1, impact(0.7))
place(hits, 19.0, impact(1.0))
clanks = np.zeros(n)
for t0, b in ((5.0, 420), (5.35, 470), (5.7, 530)):
    place(clanks, t0, clank(b))
bells = np.zeros(n)
for t0, f in zip((11.86, 12.70, 13.39, 13.94, 14.39, 14.89, 15.55),
                 (659.25, 783.99, 880.0, 987.77, 1174.66, 1318.51, 1567.98)):
    place(bells, t0, bell(f))

# ---------------- tron
music = pad * pad_auto * 0.5 + arp * arp_auto * 0.2 + bells * 0.16
left = music + 0.09 * shift(arp * arp_auto, 0.3) + 0.05 * shift(bells, 0.45)
right = music + 0.09 * shift(arp * arp_auto, 0.45) + 0.05 * shift(bells, 0.3)
left = left + 0.55 * reverb(left, [0.0297, 0.0371, 0.0411, 0.0437])
right = right + 0.55 * reverb(right, [0.0311, 0.0353, 0.0423, 0.0451])
common = (bass * 0.42 + engine * 0.26 + fx * 0.22 + hits * 0.5 + kick * 0.3 + hat * 0.04
          + clanks * 0.08 + 0.25 * reverb(clanks * 0.08, [0.031, 0.043]))
left += common
right += common
st = np.stack([left, right], 1)
st *= (smooth(0, 0.8, t) * (1 - smooth(23.6, 25.0, t)))[:, None]
st = np.tanh(st / np.abs(st).max() * 1.4)
st = st / np.abs(st).max() * 0.89

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
out = argv[0] if argv else "music_v2.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
