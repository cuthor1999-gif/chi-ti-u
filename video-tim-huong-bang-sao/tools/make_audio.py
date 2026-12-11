#!/usr/bin/env python3
"""
Tổng hợp nhạc nền + hiệu ứng âm thanh cho video (chỉ cần numpy và ffmpeg).

    python3 tools/make_audio.py build/cues.json build/audio.wav [LUFS=-14]

Mọi âm thanh đều được tạo bằng code (không dùng mẫu âm thanh có bản quyền):
  - nền pad hợp âm theo từng phân cảnh (Rê trưởng), bass, arpeggio nhẹ, trống nhịp êm
  - chuông khi sao bừng sáng, tiếng gõ khi đếm vạch, tiếng "vút" khi máy quay lia
Thời điểm các hiệu ứng lấy từ window.CUES trong scene.js (render.cjs ghi ra cues.json).
Lời đọc (voice/vo_*.wav, xem tools/make_voice.py) được đặt theo cues["voice"]; khi đang
đọc, nhạc nền tự giảm nhỏ (sidechain ducking) để nghe rõ lời.
"""
import json
import os
import re
import subprocess
import sys
import wave

import numpy as np

SR = 48000
rng = np.random.default_rng(20261210)

NOTE_IDX = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6,
            'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}


def hz(name):
    n, o = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((12 * (o + 1) + NOTE_IDX[n] - 69) / 12)


def tline(dur):
    return np.arange(int(dur * SR)) / SR


def attack(t, a=0.004):
    return np.minimum(1.0, t / a)


class Mix:
    def __init__(self, dur):
        self.n = int(SR * dur)
        self.dry = np.zeros((2, self.n))
        self.wet = np.zeros((2, self.n))

    def add(self, sig, t0, gain=1.0, pan=0.0, send=0.3):
        if sig.ndim == 1:
            l, r = np.cos((pan + 1) * np.pi / 4) * np.sqrt(2), np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)
            sig = np.vstack([sig * l, sig * r])
        i0 = int(round(t0 * SR))
        if i0 >= self.n:
            return
        a, b = max(0, i0), min(self.n, i0 + sig.shape[1])
        if b <= a:
            return
        part = sig[:, a - i0:b - i0] * gain
        self.dry[:, a:b] += part
        self.wet[:, a:b] += part * send


# ---------------------------------------------------------------- nhạc cụ
def bell(f, dur=1.8, bright=1.0, decay=1.0):
    t = tline(dur)
    parts = [(1.0, 1.0, 1.0), (2.0, 0.42 * bright, 0.55), (3.01, 0.16 * bright, 0.38),
             (4.16, 0.2 * bright, 0.2), (5.43, 0.07 * bright, 0.12)]
    s = np.zeros_like(t)
    for ratio, amp, df in parts:
        if f * ratio > SR * 0.42:
            continue
        s += amp * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / (0.85 * df * decay))
    return s * attack(t, 0.003) / 1.9


def pluck(f, dur=0.7, tau=0.2, bright=1.0):
    t = tline(dur)
    s = (np.sin(2 * np.pi * f * t)
         + 0.28 * bright * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.07)
         + 0.1 * bright * np.sin(2 * np.pi * 3.98 * f * t) * np.exp(-t / 0.025))
    return s * np.exp(-t / tau) * attack(t, 0.002) / 1.3


def soft_kick(dur=0.45):
    t = tline(dur)
    f = 44 + 70 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t / 0.16) * attack(t, 0.002)


def svf(x, fc, q=0.8, mode='band'):
    """Bộ lọc state-variable với tần số cắt thay đổi theo thời gian (dùng cho tiếng 'vút')."""
    fcs = np.clip(fc, 30, SR / 7)
    f = (2 * np.sin(np.pi * fcs / SR)).tolist()
    xs = x.tolist()
    damp = 1.0 / q
    low = band = 0.0
    out = [0.0] * len(xs)
    for i, v in enumerate(xs):
        high = v - low - damp * band
        band += f[i] * high
        low += f[i] * band
        out[i] = band if mode == 'band' else low
    return np.array(out)


def whoosh(dur, f0, f1, peak=0.55, q=0.9):
    t = tline(dur)
    u = t / dur
    fc = f0 * (f1 / f0) ** u
    env = np.sin(np.pi * np.clip(u / peak, 0, 1) * 0.5) ** 2
    env = np.where(u < peak, env, np.cos(np.pi * 0.5 * (u - peak) / (1 - peak)) ** 2)
    n = rng.standard_normal(len(t))
    return svf(n, fc, q) * env * 0.5


def sweep_tone(dur, f0, f1):
    t = tline(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    f = f * (1 + 0.012 * np.sin(2 * np.pi * 7 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.sin(np.pi * np.minimum(1, t / dur)) ** 1.5
    return (np.sin(ph) + 0.15 * np.sin(2 * ph)) * env


def pop(dur=0.09):
    t = tline(dur)
    f = 260 + 340 * np.exp(-t / 0.018)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03) * attack(t, 0.001)


def pad_voice(f, dur, detune_cents=5.0):
    """Một nốt pad: hai bộ dao động lệch nhẹ (trái/phải) cho cảm giác rộng."""
    t = tline(dur)
    out = np.zeros((2, len(t)))
    for ch, sgn in ((0, -1), (1, 1)):
        ff = f * 2 ** (sgn * detune_cents / 1200)
        lfo = 1 + 0.003 * np.sin(2 * np.pi * (0.13 + 0.05 * ch) * t + rng.uniform(0, 6.28))
        ph = 2 * np.pi * ff * np.cumsum(lfo) / SR + rng.uniform(0, 6.28)
        s = np.sin(ph) + 0.32 * np.sin(2 * ph + 0.3) + 0.12 * np.sin(3 * ph + 1.1) + 0.05 * np.sin(4 * ph)
        trem = 0.85 + 0.15 * np.sin(2 * np.pi * (0.21 + 0.07 * ch) * t + rng.uniform(0, 6.28))
        out[ch] = s * trem
    return out


def fade_env(n, fin, fout):
    e = np.ones(n)
    a, b = int(fin * SR), int(fout * SR)
    if a > 0:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b > 0:
        e[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return e


def fft_filter(x, lo=None, hi=None):
    n = x.shape[-1]
    F = np.fft.rfft(x, axis=-1)
    f = np.fft.rfftfreq(n, 1 / SR)
    H = np.ones_like(f)
    if hi:
        H *= 1 / np.sqrt(1 + (f / hi) ** 4)
    if lo:
        H *= (f / lo) ** 2 / np.sqrt(1 + (f / lo) ** 4)
    return np.fft.irfft(F * H, n=n, axis=-1)


def make_ir(rt60=2.4, length=3.0, predelay=0.02):
    n = int(length * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((2, n)) * np.exp(-6.91 * t / rt60) * np.minimum(1, t / 0.01)
    ir = fft_filter(ir, lo=150, hi=5200)
    ir = np.concatenate([np.zeros((2, int(predelay * SR))), ir], axis=1)
    return ir / np.sqrt(np.sum(ir ** 2, axis=1, keepdims=True))


def convolve(x, ir):
    n = x.shape[1] + ir.shape[1] - 1
    nfft = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=1) * np.fft.rfft(ir, nfft, axis=1), nfft, axis=1)
    return y[:, :x.shape[1]]


def soft_limit(x, ceil=0.87, knee=0.62):
    th = knee * ceil
    a = np.abs(x)
    y = x.copy()
    m = a > th
    y[m] = np.sign(x[m]) * (th + (ceil - th) * np.tanh((a[m] - th) / (ceil - th)))
    return y


def write_wav(path, st):
    data = (np.clip(st.T, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def measure_lufs(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


# ---------------------------------------------------------------- dựng bản nhạc
def build(cues):
    dur = float(cues['duration'])
    mus, fx = Mix(dur), Mix(dur)   # nhạc nền / hiệu ứng (giảm nhỏ khác nhau khi có lời đọc)
    sec = cues['sections']

    # Hợp âm theo phân cảnh
    chords = [
        (0.0, sec['s2'], ['D3', 'A3', 'C#4', 'E4', 'F#4'], 'D2',
         ['D4', 'A4', 'C#5', 'E5', 'F#5', 'E5', 'C#5', 'A4']),
        (sec['s2'], sec['s3'], ['B2', 'F#3', 'A3', 'C#4', 'D4'], 'B2',
         ['B3', 'F#4', 'A4', 'C#5', 'D5', 'C#5', 'A4', 'F#4']),
        (sec['s3'], sec['s4'], ['G2', 'D3', 'F#3', 'B3', 'C#4'], 'G2',
         ['G3', 'D4', 'F#4', 'B4', 'C#5', 'B4', 'F#4', 'D4']),
        (sec['s4'], sec['s5'], ['A2', 'E3', 'B3', 'C#4', 'E4'], 'A2',
         ['A3', 'E4', 'B4', 'C#5', 'E5', 'C#5', 'B4', 'E4']),
        (sec['s5'], sec['outro'], ['E3', 'B3', 'D4', 'F#4', 'G4'], 'E2',
         ['E4', 'B4', 'D5', 'F#5', 'G5', 'F#5', 'D5', 'B4']),
        (sec['outro'], dur, ['D3', 'A3', 'C#4', 'E4', 'F#4', 'A4'], 'D2', None),
    ]
    for i, (a, b, notes, bass, _) in enumerate(chords):
        start = max(0.0, a - (0.0 if i == 0 else 0.45))
        end = min(dur, b + (0.0 if i == len(chords) - 1 else 0.7))
        n = int((end - start) * SR)
        env = fade_env(n, 1.6 if i == 0 else 0.9, 0.5 if i == len(chords) - 1 else 1.1)
        for nm in notes:
            v = pad_voice(hz(nm), end - start) * env
            mus.add(v, start, gain=0.05, send=0.25)
        tb = tline(end - start)
        bs = (np.sin(2 * np.pi * hz(bass) * tb) + 0.25 * np.sin(4 * np.pi * hz(bass) * tb)) * env
        mus.add(bs, start, gain=0.06, send=0.05)

    # Arpeggio 8 nốt/nhịp (96 BPM) từ Bước 1 tới hết phần phương Nam
    step = 60 / 96 / 2
    t = sec['s1']
    k = 0
    while t < sec['outro'] - 0.05:
        pattern = next(c[4] for c in chords if c[0] <= t + 1e-6 < c[1])
        f = hz(pattern[k % 8])
        vel = 0.75 + 0.25 * ((k % 4) == 0) + rng.uniform(-0.06, 0.06)
        ramp = min(1.0, (t - sec['s1']) / 2.5)
        mus.add(pluck(f, 0.8, 0.26, bright=0.6), t, gain=0.05 * vel * (0.35 + 0.65 * ramp),
                pan=0.3 if k % 2 else -0.3, send=0.45)
        t += step
        k += 1

    # Trống nhịp êm (phách 1 và 3)
    t = sec['s1']
    while t < sec['outro'] - 0.1:
        mus.add(soft_kick(), t, gain=0.12, send=0.05)
        t += 2 * 60 / 96

    # ------------------------------------------------ hiệu ứng
    pent_n = ['D5', 'E5', 'F#5', 'A5', 'B5', 'D6', 'E6']
    for i, tt in enumerate(cues['starPop']):
        fx.add(bell(hz(pent_n[i % 7]), 1.6), tt, gain=0.17, pan=-0.4 + 0.8 * i / 6, send=0.5)

    for tt in cues['pointer']:
        fx.add(bell(hz('A5'), 1.2), tt, gain=0.15, pan=-0.2, send=0.45)
        fx.add(bell(hz('D6'), 1.4), tt + 0.13, gain=0.15, pan=0.2, send=0.45)

    for i, tt in enumerate(cues['tick']):
        f = hz(['A4', 'B4', 'D5', 'E5', 'F#5'][i % 5])
        fx.add(pluck(f, 0.5, 0.12, bright=1.0), tt - 0.01, gain=0.2, send=0.3)
        fx.add(bell(2 * f, 0.6, bright=0.5, decay=0.4), tt - 0.01, gain=0.05, send=0.3)

    def sparkle(t0, notes, gain=0.1):
        for j, nm in enumerate(notes):
            fx.add(bell(hz(nm), 1.4, bright=0.7, decay=0.8), t0 + 0.035 * j, gain=gain,
                    pan=-0.5 + j / max(1, len(notes) - 1), send=0.6)
        sh = whoosh(0.9, 9000, 5000, peak=0.15, q=1.2)
        fx.add(sh, t0, gain=0.05, send=0.5)

    for tt in cues['arrive']:
        sparkle(tt, ['D6', 'F#6', 'A6', 'D7'])

    for tt in cues['reveal']:
        swell = whoosh(0.6, 1500, 7000, peak=0.92, q=1.0)
        fx.add(swell, tt - 0.55, gain=0.12, send=0.3)
        for j, nm in enumerate(['D5', 'A5', 'D6', 'E6']):
            fx.add(bell(hz(nm), 3.0, bright=0.8, decay=2.2), tt + 0.02 * j, gain=0.12, pan=-0.3 + 0.2 * j, send=0.7)
        tb = tline(1.2)
        boom = np.sin(2 * np.pi * 55 * tb) * np.exp(-tb / 0.35) * attack(tb, 0.01)
        fx.add(boom, tt, gain=0.15, send=0.1)

    for tt in cues['drop']:
        fx.add(sweep_tone(0.55, 1150, 430), tt, gain=0.05, send=0.4)

    for i, tt in enumerate(cues['marker']):
        fx.add(pop(), tt, gain=0.22, send=0.15)
        fx.add(bell(hz('A5' if i == 0 else 'B5'), 1.3), tt + 0.02, gain=0.14, send=0.5)

    for i, tt in enumerate(cues['dirs']):
        nm = ['D5', 'F#5', 'A5', 'D6'][i]
        fx.add(bell(hz(nm), 1.2, bright=0.7), tt, gain=0.13, pan=[0, -0.6, 0.6, 0][i], send=0.45)
        fx.add(whoosh(0.35, 1200, 3500, peak=0.4, q=1.4), tt - 0.12, gain=0.07, pan=[0, -0.5, 0.5, 0][i], send=0.2)

    pent_s = ['E5', 'G5', 'A5', 'B5', 'D6']
    for i, tt in enumerate(cues['crossPop']):
        fx.add(bell(hz(pent_s[i % 5]), 1.5), tt, gain=0.16, pan=-0.3 + 0.6 * i / 4, send=0.5)

    for i, tt in enumerate(cues['tickS']):
        f = hz(['B4', 'D5', 'E5', 'G5', 'A5'][i % 5])
        fx.add(pluck(f, 0.5, 0.12, bright=1.0), tt - 0.01, gain=0.19, send=0.3)
        fx.add(bell(2 * f, 0.6, bright=0.5, decay=0.4), tt - 0.01, gain=0.05, send=0.3)

    for tt in cues['arriveS']:
        sparkle(tt, ['E6', 'G6', 'B6', 'E7'])

    for tt in cues['meteor']:
        fx.add(whoosh(0.75, 9500, 2600, peak=0.3, q=1.6), tt, gain=0.09, pan=0.3, send=0.4)
        fx.add(bell(hz('E7'), 0.9, bright=0.4, decay=0.5), tt + 0.45, gain=0.05, pan=-0.3, send=0.6)

    # tiếng "vút": mở đầu, ngước lên trời, xoay người sang phương Nam
    w = cues['whoosh']
    fx.add(whoosh(1.6, 300, 2400, peak=0.85, q=0.8), w[0], gain=0.05, send=0.4)
    tilt = whoosh(1.3, 350, 3200, peak=0.6, q=0.9)
    fx.add(tilt, w[1], gain=0.13, send=0.3)
    pan_w = whoosh(1.25, 300, 4200, peak=0.5, q=0.9)
    pan_curve = np.linspace(-0.8, 0.8, len(pan_w))
    st = np.vstack([pan_w * np.cos((pan_curve + 1) * np.pi / 4), pan_w * np.sin((pan_curve + 1) * np.pi / 4)]) * np.sqrt(2)
    fx.add(st, w[2], gain=0.16, send=0.3)

    for tt in cues['softWhoosh']:
        fx.add(whoosh(0.45, 1800, 5200, peak=0.35, q=1.3), tt - 0.05, gain=0.035, send=0.3)

    for tt in cues['outro']:
        for j, nm in enumerate(['D6', 'F#6', 'A6', 'D7']):
            fx.add(bell(hz(nm), 2.6, bright=0.7, decay=1.8), tt + 0.06 * j, gain=0.1, pan=-0.45 + 0.3 * j, send=0.7)

    # ------------------------------------------------ hoàn thiện từng bus
    ir = make_ir()

    def render(m):
        return fft_filter(m.dry + 0.42 * convolve(m.wet, ir), lo=40)
    return render(mus), render(fx)


# ---------------------------------------------------------------- lời đọc
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BED_BELOW_VOICE = 7.0     # nhạc + hiệu ứng nhỏ hơn giọng đọc bao nhiêu LU (khi chưa giảm)
DUCK_MUSIC = 7.0          # khi đang đọc: nhạc nền giảm thêm (dB)
DUCK_FX = 3.0             # hiệu ứng chỉ giảm nhẹ để vẫn nghe rõ nhịp "bừng sáng"


def read_wav_mono(path):
    with wave.open(path, 'rb') as w:
        assert w.getsampwidth() == 2 and w.getframerate() == SR, f'{path}: cần WAV 16-bit {SR} Hz'
        x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float64) / 32768
        return x.reshape(-1, w.getnchannels()).mean(axis=1)


def voice_track(cues, n):
    v = np.zeros(n)
    for item in cues.get('voice', []):
        y = read_wav_mono(os.path.join(ROOT, item['file']))
        i0 = int(round(item['t'] * SR))
        b = min(n, i0 + len(y))
        if b > i0:
            v[i0:b] += y[:b - i0]
    return v


def duck_gain(v, depth_db, attack=0.05, release=0.32, look=0.08, hold=0.25, thr_db=-42):
    """Độ lợi giảm nhỏ theo giọng đọc: dò chỗ có lời (khung 10 ms), lấp khoảng nghỉ ngắn
    giữa các từ, mở trước một chút (look-ahead) rồi làm mượt attack/release."""
    hop = int(0.01 * SR)
    nfr = -(-len(v) // hop)
    fr = np.sqrt(np.mean(np.pad(v, (0, nfr * hop - len(v))).reshape(nfr, hop) ** 2, axis=1))
    act = fr > fr.max() * 10 ** (thr_db / 20)
    k = int(hold / 0.01)
    dil = np.convolve(act, np.ones(2 * k + 1), 'same') > 0          # nở ra...
    act = np.convolve(~dil, np.ones(2 * k + 1), 'same') == 0          # ...rồi co lại = lấp khe < 2*hold
    sh = int(look / 0.01)
    act = np.concatenate([act[sh:], np.zeros(sh, bool)]).astype(float)
    env, e = np.zeros(nfr), 0.0
    up, dn = 1 - np.exp(-0.01 / attack), 1 - np.exp(-0.01 / release)
    for i, x in enumerate(act):
        e += (x - e) * (up if x > e else dn)
        env[i] = e
    env = np.interp(np.arange(len(v)) / hop, np.arange(nfr), env)
    return 10 ** (-depth_db * env / 20)


def lufs_of(st, tmp):
    peak = np.max(np.abs(st))
    if peak <= 0:
        return None
    sc = 0.5 / peak
    write_wav(tmp, st * sc)
    m = measure_lufs(tmp)
    os.remove(tmp)
    return None if m is None else m - 20 * np.log10(sc)


def main():
    cues = json.load(open(sys.argv[1]))
    out_path = sys.argv[2]
    target = float(sys.argv[3]) if len(sys.argv) > 3 else -14.0
    tmp = out_path + '.tmp.wav'
    music, sfx = build(cues)
    n = music.shape[1]
    v = voice_track(cues, n)
    if np.any(v):
        vst = np.vstack([v, v])
        # chút "phòng" ngắn cho giọng hoà vào nhạc, phần lớn vẫn giữ khô cho rõ lời
        vst = vst + 0.07 * convolve(vst, make_ir(rt60=0.45, length=0.6, predelay=0.012))
        v_l, bed_l = lufs_of(vst, tmp), lufs_of(music + sfx, tmp)
        g_bed = 10 ** ((v_l - BED_BELOW_VOICE - bed_l) / 20)
        st = (music * duck_gain(v, DUCK_MUSIC) + sfx * duck_gain(v, DUCK_FX)) * g_bed + vst
        print(f'giọng đọc {v_l:.1f} LUFS, nền {bed_l + 20 * np.log10(g_bed):.1f} LUFS (trước khi giảm nhỏ)')
    else:
        st = music + sfx
    st *= fade_env(n, 0.03, 0.9)
    lufs = lufs_of(st, tmp)
    gain = 10 ** ((target - lufs) / 20) if lufs is not None else 1.0
    st = soft_limit(st * gain)
    write_wav(out_path, st)
    final = measure_lufs(out_path)
    print(f'audio: {out_path}  loudness {final:.1f} LUFS, peak {20 * np.log10(np.max(np.abs(st))):.1f} dBFS')


if __name__ == '__main__':
    main()
