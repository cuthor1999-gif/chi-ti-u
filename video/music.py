"""Nhac nen tong hop (khong dung sample): pad + bass + arp + tieng turbine. Xuat music.wav 25s."""
import numpy as np, wave, sys

SR = 44100
T = 25.0
n = int(SR * T)
t = np.arange(n) / SR
rng = np.random.default_rng(7)


def smooth(a, b, x):
    y = np.clip((x - a) / (b - a), 0, 1)
    return y * y * (3 - 2 * y)


def bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = smooth(lo * 0.7, lo, f) * (1 - smooth(hi, hi * 1.4, f))
    return np.fft.irfft(X * m, len(x))


def shift(x, sec):
    d = int(sec * SR)
    y = np.zeros_like(x)
    y[d:] = x[:-d]
    return y


def comb_reverb(x, delays, g=0.72, k=18):
    out = np.zeros_like(x)
    for D in delays:
        y = x.copy()
        for i in range(1, k):
            y += (g ** i) * shift(x, D * i)
        out += y
    return out / len(delays)


# ---- hop am: Dm - Bb - F - C - Dm - Bb
chords = [
    [146.83, 174.61, 220.00],
    [116.54, 146.83, 174.61],
    [174.61, 220.00, 261.63],
    [130.81, 164.81, 196.00],
    [146.83, 174.61, 220.00],
    [116.54, 146.83, 174.61],
]
seg = T / len(chords)

pad = np.zeros(n)
bass = np.zeros(n)
for ci, ch in enumerate(chords):
    s0, s1 = ci * seg, (ci + 1) * seg
    env = smooth(s0 - 0.5, s0 + 0.5, t) * (1 - smooth(s1 - 0.5, s1 + 0.5, t))
    if ci == 0:
        env = (1 - smooth(s1 - 0.5, s1 + 0.5, t))
    if ci == len(chords) - 1:
        env = smooth(s0 - 0.5, s0 + 0.5, t)
    sig = np.zeros(n)
    for f in ch:
        for det in (-0.0018, 0.0, 0.0021):
            ph = rng.uniform(0, 2 * np.pi)
            for h in range(1, 7):
                sig += np.sin(2 * np.pi * f * (1 + det) * h * t + ph * h) / h ** 1.7
    pad += sig * env
    root = ch[0] / 2 if ch[0] > 140 else ch[0]
    bass += np.sin(2 * np.pi * root / 2 * 2 * t) * env * 0.9 + np.sin(2 * np.pi * root * 2 * t) * env * 0.15
pad /= np.abs(pad).max()
pad_auto = 0.45 + 0.55 * smooth(4.5, 6.5, t)

# bass bom theo nhip (100 bpm) tu 7s
beat = 0.6
pos = np.mod(t - 7.0, beat)
pulse = np.where(t > 7.0, 0.35 + 0.65 * np.exp(-pos * 5), 0.35)
bass = bass / np.abs(bass).max() * pulse * smooth(1, 6, t)

# ---- arp
arp = np.zeros(n)
step = 0.3
pattern = [0, 1, 2, 1, 0, 2, 1, 2]
k = 0
tt = 8.5
while tt < 22.4:
    ci = min(int(tt / seg), len(chords) - 1)
    f = chords[ci][pattern[k % len(pattern)]] * (2 if k % 16 < 8 else 4)
    i0 = int(tt * SR)
    L = int(1.2 * SR)
    lt = np.arange(min(L, n - i0)) / SR
    note = (np.sin(2 * np.pi * f * lt) + 0.3 * np.sin(4 * np.pi * f * lt)) * np.exp(-lt * 5) * smooth(0, 0.004, lt)
    arp[i0:i0 + len(lt)] += note
    tt += step
    k += 1
arp /= max(np.abs(arp).max(), 1e-9)

# ---- hi-hat nhe
hat = np.zeros(n)
hn = bandpass(rng.standard_normal(n), 6000, 15000)
tt = 8.5
while tt < 19.5:
    i0 = int(tt * SR)
    L = int(0.08 * SR)
    lt = np.arange(L) / SR
    hat[i0:i0 + L] += hn[i0:i0 + L] * np.exp(-lt * 60)
    tt += 0.3
hat /= max(np.abs(hat).max(), 1e-9)

# ---- tieng dong co: whine + roar
fan_speed = 0.15 + 0.85 * smooth(0, 4.5, t)
freq = 160 + 600 * fan_speed
phase = 2 * np.pi * np.cumsum(freq) / SR
whine = (np.sin(phase) + 0.4 * np.sin(2.01 * phase)) * fan_speed
roar = bandpass(rng.standard_normal(n), 150, 1800)
roar = roar / np.abs(roar).max() * (0.3 + 0.7 * fan_speed)
engine = (whine * 0.25 + roar * 0.6) * (1 - 0.45 * smooth(6, 8, t))

# ---- riser + impacts
riser = bandpass(rng.standard_normal(n), 800, 7000)
riser = riser / np.abs(riser).max()
riser_env = smooth(3.2, 5.0, t) * (1 - smooth(5.0, 5.1, t)) + smooth(18.0, 19.6, t) * (1 - smooth(19.6, 19.7, t))
riser *= riser_env


def impact(t0, amp):
    out = np.zeros(n)
    i0 = int(t0 * SR)
    L = int(2.5 * SR)
    lt = np.arange(min(L, n - i0)) / SR
    f = 35 + 60 * np.exp(-lt * 6)
    ph = 2 * np.pi * np.cumsum(f) / SR
    boom = np.sin(ph) * np.exp(-lt * 2.2)
    nz = bandpass(rng.standard_normal(len(lt) + 4096), 60, 900)[:len(lt)]
    nz = nz / np.abs(nz).max() * np.exp(-lt * 4)
    out[i0:i0 + len(lt)] = amp * (boom + 0.35 * nz)
    return out


impacts = impact(5.0, 1.0) + impact(8.5, 0.5) + impact(19.6, 1.0)

# ---- mix
dry_music = pad * pad_auto * 0.55 + arp * 0.22
left = dry_music + 0.08 * shift(arp, 0.3) + 0.04 * shift(arp, 0.9)
right = dry_music + 0.08 * shift(arp, 0.45) + 0.04 * shift(arp, 1.05)
left = left + 0.5 * comb_reverb(left, [0.0297, 0.0371, 0.0411, 0.0437])
right = right + 0.5 * comb_reverb(right, [0.0311, 0.0353, 0.0423, 0.0451])
common = bass * 0.45 + engine * 0.22 + riser * 0.18 + impacts * 0.55 + hat * 0.05
left += common
right += common
st = np.stack([left, right], 1)
st *= (smooth(0, 1.0, t) * (1 - smooth(23.3, 25.0, t)))[:, None]
st = np.tanh(st / np.abs(st).max() * 1.3) 
st = st / np.abs(st).max() * 0.89

out = sys.argv[1] if len(sys.argv) > 1 else "music.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
