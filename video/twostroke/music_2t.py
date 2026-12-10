"""Nhac + hieu ung am thanh cho video dong co 2 ky (20 s), tong hop hoan toan bang numpy.

Moc thoi gian lay truc tiep tu chuyen dong trong twostroke.py (goc quay theta(t)), nen tieng no, tieng xa,
tieng luoi ga... luon khop hinh. Nhac lap vong: cuoi video don vao dau video.

  blender -b --factory-startup --python music_2t.py -- music_2t.wav
  python music_2t.py music_2t.wav        (python co bpy/numpy)
"""
import math
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from twostroke import theta, flow_in, flow_tr, IGN, EO, TO, DUR  # noqa: E402

SR = 44100
n = int(SR * DUR)
t = np.arange(n) / SR
rng = np.random.default_rng(5)


def smooth(a, b, x):
    y = np.clip((x - a) / (b - a), 0, 1)
    return y * y * (3 - 2 * y)


# goc quay va toc do theo tung mau am thanh
tg = np.linspace(0.0, DUR, int(DUR * 600) + 1)
thg = np.array([theta(x) for x in tg])
TH = np.interp(t, tg, thg)
W = np.interp(t, tg, np.gradient(thg, tg))          # do/giay


def crossings(off):
    k = np.floor((thg - off) / 360.0)
    idx = np.where(np.diff(k) > 0)[0] + 1
    return [float(tg[i]) for i in idx]


def w_at(x):
    return float(np.interp(x, tg, np.gradient(thg, tg)))


IGN_T, EXO_T, TRO_T = crossings(IGN), crossings(EO), crossings(TO)


def bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = smooth(lo * 0.7, lo, f) * (1 - smooth(hi, hi * 1.4, f))
    return np.fft.irfft(X * m, len(x))


def sweep_filter(x, center_fn, q=1.2, block=2048):
    hop = block // 2
    win = np.hanning(block)
    out = np.zeros(len(x) + block)
    f = np.fft.rfftfreq(block, 1 / SR)
    xp = np.concatenate([x, np.zeros(block)])
    for s in range(0, len(x), hop):
        fc = center_fn((s + hop) / SR)
        m = np.exp(-0.5 * ((f - fc) / (fc / q)) ** 2)
        out[s:s + block] += np.fft.irfft(np.fft.rfft(xp[s:s + block] * win) * m, block) * win
    return out[:len(x)] / 1.5


def shift(x, sec):
    d = int(sec * SR)
    y = np.zeros_like(x)
    y[d:] = x[:len(x) - d]
    return y


def reverb(x, delays, g=0.72, k=18):
    out = np.zeros_like(x)
    for D in delays:
        y = x.copy()
        for i in range(1, k):
            y += (g ** i) * shift(x, D * i)
        out += y
    return out / len(delays)


def place(buf, t0, sig, amp=1.0):
    i0 = int(round(t0 * SR))
    if i0 < 0:
        sig, i0 = sig[-i0:], 0
    m = min(len(sig), n - i0)
    if m > 0:
        buf[i0:i0 + m] += amp * sig[:m]


def norm(x):
    return x / (np.abs(x).max() + 1e-12)


noise = rng.standard_normal(n)

# ---------------- hop am (Mi thu): moi o nhip 2 s tu 3.0 s; truoc do la nen Mi
NOTE = dict(E1=41.2, B1=61.74, E2=82.41, G2=98.0, A2=110.0, B2=123.47, C3=130.81, D3=146.83, Ds3=155.56,
            E3=164.81, Fs3=185.0, G3=196.0, A3=220.0, B3=246.94, C4=261.63, D4=293.66, E4=329.63)
CH = dict(Em=["E3", "G3", "B3"], C=["C3", "E3", "G3"], G=["G2", "B2", "D3"], D=["D3", "Fs3", "A3"],
          Am=["A2", "C3", "E3"], B=["B2", "Ds3", "Fs3"])
PROG = [(-1.0, "Em"), (3.0, "Em"), (5.0, "C"), (7.0, "G"), (9.0, "D"), (11.0, "Em"), (13.0, "C"), (15.0, "Am"),
        (17.0, "C"), (18.0, "D"), (19.0, "B")]


def chord_at(x):
    c = PROG[0][1]
    for t0, name in PROG:
        if x >= t0:
            c = name
    return c


pad = np.zeros(n)
bass_f = np.zeros(n)
for i, (t0, name) in enumerate(PROG):
    t1 = PROG[i + 1][0] if i + 1 < len(PROG) else DUR + 1
    env = smooth(t0 - 0.2, t0 + 0.2, t) * (1 - smooth(t1 - 0.2, t1 + 0.2, t))
    sig = np.zeros(n)
    for k in CH[name]:
        f = NOTE[k]
        for det in (-0.003, 0.0, 0.0031):
            ph = rng.uniform(0, 2 * np.pi)
            for h in range(1, 7):
                sig += np.sin(2 * np.pi * f * (1 + det) * h * t + ph * h) / h ** 1.9
    pad += sig * env
    root = NOTE[CH[name][0]]
    while root > 62:
        root /= 2
    bass_f += root * env
pad = norm(pad)
bass_f = np.maximum(bass_f, 30.0)

# nen tram (drone) Mi + Si: manh o hook va cuoi (lap vong)
drone = np.sin(2 * np.pi * NOTE['E1'] * t) + 0.5 * np.sin(2 * np.pi * NOTE['B1'] * t) \
    + 0.25 * np.sin(2 * np.pi * NOTE['E2'] * t + 0.3)
drone *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.35 * t) ** 2
drone_env = (1 - smooth(2.6, 3.4, t)) + 0.35 * smooth(19.0, 19.9, t)

# ---------------- nhip (120 BPM tu 3.0 s)
beat = 0.5
kick, snare, hat = np.zeros(n), np.zeros(n), np.zeros(n)
kl = np.arange(int(0.4 * SR)) / SR
ksig = np.sin(2 * np.pi * np.cumsum(42 + 110 * np.exp(-kl * 28)) / SR) * np.exp(-kl * 7.5)
sl = np.arange(int(0.3 * SR)) / SR
snz = bandpass(rng.standard_normal(len(sl) + 4096), 900, 9000)[:len(sl)]
ssig = norm(snz) * np.exp(-sl * 16) + 0.5 * np.sin(2 * np.pi * 190 * sl) * np.exp(-sl * 22)
hl = np.arange(int(0.07 * SR)) / SR
hsig = norm(bandpass(rng.standard_normal(len(hl) + 4096), 7000, 16000)[:len(hl)]) * np.exp(-hl * 60)


def section_of(x):
    if x < 3.0:
        return "hook"
    if x < 5.2:
        return "hero"
    if x < 15.2:
        return "slow"
    if x < 16.2:
        return "build"
    if x < 19.2:
        return "power"
    return "outro"


for i in range(int((DUR - 3.0) / (beat / 2)) + 1):
    x = 3.0 + i * beat / 2
    sec = section_of(x)
    on_beat = i % 2 == 0
    if sec in ("hero", "power") and on_beat:
        place(kick, x, ksig, 1.0)
    if sec == "slow" and i % 4 == 0:
        place(kick, x, ksig, 0.55)
    if sec in ("hero", "power") and i % 4 == 2:
        place(snare, x, ssig, 0.8)
    if sec == "slow" and i % 8 == 4:
        place(snare, x, ssig, 0.35)
    if sec in ("hero", "power"):
        place(hat, x, hsig, 0.6 if not on_beat else 0.3)
    if sec == "slow" and not on_beat:
        place(hat, x, hsig, 0.25)
# trong don khi tang toc
for x in np.arange(15.2, 16.2, 0.0625):
    place(snare, x, ssig, 0.2 + 0.6 * (x - 15.2))

# ---------------- bass (not moc doi theo nhip)
bph = 2 * np.pi * np.cumsum(bass_f) / SR
bass = np.sin(bph) + 0.35 * np.sin(2 * bph) + 0.12 * np.sin(3 * bph)
pos = np.mod(t - 3.0, beat / 2)
pump = np.where(t > 3.0, 0.35 + 0.65 * np.exp(-pos * 9), 0.0)
bass_env = smooth(2.95, 3.05, t) * (0.55 + 0.45 * (smooth(16.0, 16.3, t) + (1 - smooth(5.0, 5.4, t)))) \
    * (1 - 0.6 * smooth(19.2, 19.5, t))
bass *= pump * bass_env

# ---------------- arpeggio (pluck)
arp = np.zeros(n)
pattern = [0, 1, 2, 1, 2, 0, 2, 1]
x, k = 3.0, 0
while x < 19.25:
    sec = section_of(x)
    step = 0.125 if sec in ("hero", "power", "build") else 0.25
    nm = CH[chord_at(x)]
    f = NOTE[nm[pattern[k % 8]]] * (4 if sec != "slow" else 2)
    L = int(0.8 * SR)
    lt = np.arange(L) / SR
    note = (np.sin(2 * np.pi * f * lt) + 0.4 * np.sin(4 * np.pi * f * lt) * np.exp(-lt * 9)
            + 0.15 * np.sin(6 * np.pi * f * lt) * np.exp(-lt * 14)) * np.exp(-lt * 7) * smooth(0, 0.003, lt)
    place(arp, x, note, 0.8 if sec != "slow" else 0.6)
    x += step
    k += 1
arp = norm(arp)

# ---------------- dong co: chuoi xung no theo toc do quay (chi nghe ro khi quay nhanh)
fe = np.clip(W / 360.0 * 32.0, 1.0, None)
ph = 2 * np.pi * np.cumsum(fe) / SR
eng = np.zeros(n)
for h in range(1, 18):
    eng += np.sin(h * ph + 0.3 * h * h) / h ** 1.05
eng = bandpass(eng, 60, 5000)
eng *= 0.6 + 0.4 * np.sin(ph * 0.5) ** 2
rasp = sweep_filter(noise, lambda x: 500 + 1.2 * w_at(x), q=1.4)
eng_env = smooth(150.0, 700.0, W) * (1 - 0.3 * smooth(19.4, 19.9, t))
engine = (norm(eng) + 0.5 * norm(rasp)) * eng_env


# ---------------- hieu ung
def zap(L=0.09):
    """tieng tia lua dien: nhieu cao tan + vang kim loai rat ngan"""
    lt = np.arange(int(L * SR)) / SR
    nz = norm(bandpass(rng.standard_normal(len(lt) + 4096), 3000, 16000)[:len(lt)])
    crack = nz * np.exp(-lt * 70) * (1 + 0.8 * np.sign(np.sin(2 * np.pi * 120 * lt)))
    ring = np.sin(2 * np.pi * 3100 * lt) * np.exp(-lt * 45) + 0.6 * np.sin(2 * np.pi * 5230 * lt) * np.exp(-lt * 60)
    return norm(crack + 0.5 * ring)


def boom(L=3.0, f0=30.0, fsweep=80.0, dec=1.6):
    lt = np.arange(int(L * SR)) / SR
    f = f0 + fsweep * np.exp(-lt * 6)
    b = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-lt * dec)
    nz = norm(bandpass(rng.standard_normal(len(lt) + 4096), 40, 2500)[:len(lt)]) * np.exp(-lt * 3.5)
    return b + 0.45 * nz * smooth(0, 0.01, lt)


def whoosh(t0, t1, f0, f1, up=True):
    def fc(x):
        a = np.clip((x - t0) / (t1 - t0), 0, 1)
        return f0 * (f1 / f0) ** a
    s = norm(sweep_filter(noise, fc, q=1.0))
    env = smooth(t0, t1, t) ** 2 * (1 - smooth(t1, t1 + 0.1, t)) if up else \
        smooth(t0, t0 + 0.12, t) * (1 - smooth(t0 + 0.12, t1, t))
    return s * env


sfx_L, sfx_R, sfx_C = np.zeros(n), np.zeros(n), np.zeros(n)
# hook: rit dien tang dan (bo bobin nap dien) -> tia lua -> no
whine_f = 1800 + 4200 * smooth(0.0, 0.6, t) ** 2
whine = np.sin(2 * np.pi * np.cumsum(whine_f) / SR) * smooth(0.05, 0.55, t) * (1 - smooth(0.58, 0.62, t))
sfx_C += 0.08 * whine
swirl = norm(sweep_filter(noise, lambda x: 300 + 250 * math.sin(x * 5.0) ** 2, q=0.9)) * (1 - smooth(0.5, 0.8, t))
sfx_C += 0.18 * swirl
for ti in IGN_T:
    w = w_at(ti)
    if w < 250:
        place(sfx_C, ti, zap(), 0.9 if ti < 1.0 else 0.6)
    if ti < 1.0:
        place(sfx_C, ti + 0.012, boom(3.5, 26.0, 70.0, 1.1), 1.2)          # tieng no quay cham cua hook
    elif w < 250:
        place(sfx_C, ti + 0.01, boom(2.2, 34.0, 90.0, 2.2), 0.75)
    elif w < 900:
        place(sfx_C, ti, boom(0.5, 40.0, 70.0, 9.0), 0.35)
# lui camera + tang toc (1.5 - 3.0 s), trung vao nhip 3.0 s
sfx_C += 0.55 * whoosh(1.45, 3.0, 250, 6000)
place(sfx_C, 3.0, boom(2.0, 36.0, 90.0, 2.4), 0.8)
# xa: tieng phut khi cua xa mo luc quay cham (lech trai: ong xa ben trai khung hinh)
for ti in EXO_T:
    if w_at(ti) < 250:
        lt = np.arange(int(1.6 * SR)) / SR
        blast = norm(bandpass(rng.standard_normal(len(lt) + 4096), 120, 3000)[:len(lt)]) * np.exp(-lt * 3.0)
        blast += 0.8 * np.sin(2 * np.pi * np.cumsum(55 + 40 * np.exp(-lt * 8)) / SR) * np.exp(-lt * 4)
        place(sfx_L, ti, blast, 0.75)
        place(sfx_R, ti, blast, 0.3)
        # xung ap suat chay vong qua ong (trai -> duoi -> phai)
        trav = norm(sweep_filter(noise, lambda x: 900 - 500 * np.clip((x - ti) / 3.0, 0, 1), q=1.5))
        env = smooth(ti, ti + 0.3, t) * (1 - smooth(ti + 1.5, ti + 3.2, t))
        pan = np.clip((t - ti) / 3.0, 0, 1)
        sfx_L += 0.25 * trav * env * (1 - pan)
        sfx_R += 0.25 * trav * env * pan
# cua quet mo: tieng hut gio di len (lech phai)
for ti in TRO_T:
    if w_at(ti) < 250:
        sw = whoosh(ti, ti + 1.4, 500, 4500, up=False)
        sfx_R += 0.35 * sw
        sfx_L += 0.15 * sw
# luoi ga rung khi nap (bbrrr) + quet khi luc dau
fi = np.array([flow_in(a % 360.0) for a in thg])
ft = np.array([flow_tr(a % 360.0) for a in thg])
fi_s = np.interp(t, tg, fi) * (1 - smooth(150, 300, W))
ft_s = np.interp(t, tg, ft) * (1 - smooth(150, 300, W))
flutter = norm(bandpass(noise, 180, 1100)) * (0.5 + 0.5 * np.sin(2 * np.pi * 23 * t) ** 2)
sfx_R += 0.22 * flutter * fi_s
sfx_C += 0.16 * norm(bandpass(shift(noise, 0.37), 1500, 7000)) * ft_s
# nen: tieng rit tang dan (piston nen) truoc khi danh lua o vong cham
for ti in IGN_T:
    if 5.0 < ti < 15.0:
        a0 = ti - 1.8
        fr = 220 + 520 * smooth(a0, ti, t) ** 2
        sfx_C += 0.05 * np.sin(2 * np.pi * np.cumsum(fr) / SR) * smooth(a0, a0 + 0.6, t) * (1 - smooth(ti, ti + 0.03, t))
# tang toc va ket: whoosh lao vao bugi, cuon nguoc ve dau (lap vong)
sfx_C += 0.5 * whoosh(14.9, 16.2, 300, 5000)
sfx_C += 0.6 * whoosh(19.15, 20.0, 400, 7000)
place(sfx_C, 16.2, boom(1.6, 38.0, 90.0, 3.0), 0.7)

# ---------------- tron
music = 0.42 * pad * (0.35 + 0.35 * smooth(2.9, 3.2, t) - 0.12 * smooth(5.2, 5.6, t) * (1 - smooth(15.0, 15.4, t))) \
    + 0.16 * arp * smooth(3.0, 3.1, t) * (1 - smooth(19.2, 19.5, t))
left = music + 0.08 * shift(arp, 0.21) * smooth(3.0, 3.1, t)
right = music + 0.08 * shift(arp, 0.33) * smooth(3.0, 3.1, t)
left = left + 0.5 * reverb(left, [0.0297, 0.0371, 0.0411, 0.0437])
right = right + 0.5 * reverb(right, [0.0311, 0.0353, 0.0423, 0.0451])
fx_rev_l = reverb(sfx_L + sfx_C, [0.031, 0.043, 0.057], g=0.6, k=12)
fx_rev_r = reverb(sfx_R + sfx_C, [0.033, 0.047, 0.053], g=0.6, k=12)
common = 0.38 * drone * drone_env + 0.5 * bass + 0.55 * kick + 0.22 * snare + 0.06 * hat + 0.22 * engine
left += common + 0.55 * (sfx_L + sfx_C) + 0.25 * fx_rev_l
right += common + 0.55 * (sfx_R + sfx_C) + 0.25 * fx_rev_r
st = np.stack([left, right], 1)
st *= (smooth(0.0, 0.03, t) * (1 - smooth(DUR - 0.04, DUR, t)))[:, None]     # khong click khi lap vong
st = np.tanh(st / np.abs(st).max() * 1.5)
st = st / np.abs(st).max() * 0.89

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
out = argv[0] if argv else "music_2t.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out, "| danh lua:", ", ".join(f"{x:.2f}" for x in IGN_T[:6]), "...", flush=True)
