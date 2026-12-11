#!/usr/bin/env python3
"""Lời thuyết minh cho video "Động cơ 2 kỳ".

1) Tạo giọng đọc cho từng câu: mặc định bằng espeak-ng (giọng tiếng Việt, chạy offline),
   hoặc dùng file ghi âm sẵn: --files THƯ_MỤC (mỗi câu một file, tên = id câu, ví dụ k1a.m4a).
2) Xếp lịch: mỗi câu có điểm bắt đầu + hạn chót theo thời gian hoạt hình gốc.
   Câu dài hơn chỗ trống -> làm chậm hình trong đoạn đó (time-warp). Chỉ giãn trước tiếng nổ lớn
   thứ hai, nên từ đó về sau mỗi tiếng nổ của máy vẫn trùng phách nhạc. Đoạn kết được kéo dài
   cho đủ câu hỏi + lời kêu gọi, các mốc rơi đúng phách.
3) Ghi build/timing.json (render.cjs nạp vào anim.js), build/voice.wav (giọng đã xử lý,
   đặt đúng chỗ theo thời gian video) và build/narration_plan.json (bảng lịch để kiểm tra).

Dùng: python3 narration.py build/timeline_anim.json [--files DIR]
      (timeline_anim.json = timeline xuất KHÔNG có timing, tức theo thời gian hoạt hình gốc)
"""
import argparse
import json
import os
import subprocess
import tempfile
import wave

import numpy as np
from scipy import signal

SR = 44100
B = 60.0 / 112.0              # 1 phách nhạc = 1 vòng quay khi máy chạy đều 672°/s
BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build')

VOICE, PITCH = 'vi', 42       # espeak-ng: giọng miền Bắc, hơi trầm
SPEED_HOOK, SPEED_BASE, SPEED_MAX = 215, 195, 235
PAD = 0.08                    # khoảng lặng tối thiểu trước hạn chót
MIN_SLOPE = 0.45              # không làm hình chậm hơn mức này (nếu cần thì đọc nhanh hơn)

# id, bắt đầu, hạn chót, câu đọc, vùng được làm chậm hình
#   thời gian: giây theo hoạt hình gốc; ('bang1', dt) = so với tiếng nổ lớn thứ nhất (~17.7 s),
#   ('bang2', dt) = tiếng nổ lớn thứ hai (~34.0 s); 'Q' / 'CTA' = giờ tự tính ở đoạn kết.
#   vùng giãn: None = không giãn, 'all' = cả [bắt đầu, hạn chót], (a, None) = [a, hạn chót]
SEGS = [
    ('hook1', 0.02, 0.86, 'Không xu páp,', None),
    ('hook2', 0.90, 1.62, 'không trục cam,', None),
    ('hook3', 1.66, 2.98, 'vẫn nổ mỗi vòng quay!', None),
    ('title', 3.20, 5.95, 'Động cơ hai kỳ hoạt động thế nào?', None),
    ('parts1', 6.20, 8.60, 'Cấu tạo đơn giản đến bất ngờ.', 'all'),
    ('parts2', 8.65, 10.45, 'Chỉ ba chi tiết chuyển động: pít tông, thanh truyền và trục khuỷu.', 'all'),
    ('ports1', 10.55, 12.55, 'Bí mật là ba cửa trên thành xi lanh: xả, quét và nạp.', 'all'),
    ('ports2', 12.60, 15.15, 'Pít tông chạy lên xuống, tự đóng mở các cửa.', 'all'),
    ('k1a', 15.30, ('bang1', -0.12), 'Kỳ một. Hòa khí đã được nén, bu gi bật tia lửa điện.', (15.9, None)),
    ('k1b', ('bang1', 0.40), 20.55, 'Hòa khí cháy nổ, đẩy pít tông đi xuống, sinh công.', 'all'),
    ('k1c', 20.60, 23.35, 'Pít tông mở cửa xả, khí thải thoát ra ngoài.', 'all'),
    ('k1d', 23.40, 25.60, 'Cửa quét mở, hòa khí từ các te tràn lên, đẩy khí thải ra.', 'all'),
    ('k2a', 25.70, 29.15, 'Kỳ hai. Pít tông đi lên, đóng các cửa và nén hòa khí.', 'all'),
    ('k2b', 29.20, 32.15, 'Phía dưới, các te hút hòa khí mới vào qua cửa nạp.', 'all'),
    ('k2c', 32.20, ('bang2', -0.12), 'Bu gi lại đánh lửa, chu trình lặp lại!', (32.6, None)),
    ('sum1', 35.15, 38.40, 'Tóm lại: hai kỳ, một vòng quay, một lần nổ.', None),
    ('sum2', 38.50, 41.85, 'Bốn kỳ phải hai vòng mới nổ một lần, nên hai kỳ nổ nhiều gấp đôi!', None),
    ('pros', 41.95, 44.95, 'Ưu điểm: nhẹ, gọn, ít chi tiết, lại rất bốc.', None),
    ('cons', 45.05, 50.45, 'Nhược điểm: hao xăng vì hòa khí lọt ra ống xả, và nhiều khói do phải pha nhớt vào xăng.', None),
    ('outro', 50.60, None, 'Thường gặp ở xe máy đời cũ, máy cưa, máy cắt cỏ và xuồng máy.', None),
    ('ask', 'Q', None, 'Bạn từng chạy xe hai thì chưa?', None),
    ('cta', 'CTA', None, 'Lưu lại và chia sẻ nhé!', None),
]
OUTRO_Q_MIN, OUTRO_CTA_MIN = 52.7, 53.3     # giờ gốc của câu hỏi / nút "LƯU LẠI" (không sớm hơn)


# ---------------------------------------------------------------- audio helpers
def butter(x, fc, kind, order=2):
    b, a = signal.butter(order, fc / (SR / 2), kind)
    return signal.lfilter(b, a, x)


def read_any(path):
    """Giải mã mọi định dạng (wav, mp3, m4a...) thành mono float32, 44.1 kHz."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def trim(x, pre=0.02, post=0.06):
    nz = np.nonzero(np.abs(x) > 0.02 * (np.max(np.abs(x)) + 1e-12))[0]
    if len(nz) == 0:
        return x[:0]
    return x[max(0, nz[0] - int(pre * SR)): nz[-1] + int(post * SR)]


def polish(x):
    """Lọc + nén nhẹ + chuẩn hoá mức cho một câu."""
    x = butter(x, 90, 'high')
    x = butter(x, 7800, 'low', 4)
    k = 1 - np.exp(-1 / (0.015 * SR))
    env = np.sqrt(signal.lfilter([k], [1, -(1 - k)], x * x) + 1e-12)
    thr = 10 ** (-18 / 20) * np.max(env)
    gain = np.where(env > thr, (env / thr) ** (1 / 3.0 - 1), 1.0)
    x = x * gain
    act = np.abs(x) > 0.05 * np.max(np.abs(x))
    rms = np.sqrt(np.mean(x[act] ** 2)) if act.any() else 1.0
    x = x * (10 ** (-20 / 20) / rms)
    f = int(0.006 * SR)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    return x


class Espeak:
    name = 'espeak-ng'

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix='vo_')

    def say(self, sid, text, speed):
        out = os.path.join(self.tmp, f'{sid}_{speed}.wav')
        subprocess.run(['espeak-ng', '-v', VOICE, '-s', str(speed), '-p', str(PITCH), '-w', out, text], check=True)
        return polish(trim(read_any(out)))


class Files:
    name = 'files'

    def __init__(self, d):
        self.dir = d

    def say(self, sid, text, speed):
        for ext in ('wav', 'm4a', 'mp3', 'aac', 'flac', 'ogg', 'caf', 'aiff'):
            p = os.path.join(self.dir, f'{sid}.{ext}')
            if os.path.exists(p):
                return polish(trim(read_any(p)))
        raise SystemExit(f'thiếu file ghi âm cho câu "{sid}" trong {self.dir}')


# ---------------------------------------------------------------- warp
def build_warp(regions):
    """regions: [(a0, a1, L)] — đoạn hoạt hình [a0, a1] chiếu thành L giây video (L >= a1 - a0)."""
    pts, off = [[0.0, 0.0]], 0.0
    for a0, a1, L in sorted(regions):
        if L <= (a1 - a0) + 1e-6:
            continue
        pts.append([a0 + off, a0])
        off += L - (a1 - a0)
        pts.append([a1 + off, a1])
    return pts


def wmap(pts, x, src, dst):
    i = 0
    while i < len(pts) - 1 and pts[i + 1][src] <= x:
        i += 1
    if i == len(pts) - 1:
        return pts[i][dst] + (x - pts[i][src])
    p, q = pts[i], pts[i + 1]
    return p[dst] + (q[dst] - p[dst]) * (x - p[src]) / (q[src] - p[src])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('timeline')
    ap.add_argument('--files', help='thư mục file ghi âm (tên file = id câu)')
    args = ap.parse_args()
    tl = json.load(open(args.timeline))
    bangs = [b['t'] for b in tl['bangs']]
    ref = {'bang1': min(bangs, key=lambda b: abs(b - 17.7)), 'bang2': min(bangs, key=lambda b: abs(b - 34.0))}
    eng = Files(args.files) if args.files else Espeak()

    def at(spec):
        if spec is None or isinstance(spec, str):
            return spec
        if isinstance(spec, tuple):
            return ref[spec[0]] + spec[1]
        return float(spec)

    # 1) tạo giọng + chọn tốc độ / mức giãn cho từng câu
    clips, regions = {}, []
    for sid, s0, s1, text, wr in SEGS:
        a0, a1 = at(s0), at(s1)
        speed = SPEED_HOOK if sid.startswith('hook') else SPEED_BASE
        while True:
            x = eng.say(sid, text, speed)
            d = len(x) / SR
            reg = None
            if isinstance(a0, float) and a1 is not None:
                extra = d + PAD - (a1 - a0)
                if wr is None:
                    ok = extra <= 0
                else:
                    r0, r1 = (a0, a1) if wr == 'all' else (wr[0], a1 if wr[1] is None else wr[1])
                    reg = (r0, r1, (r1 - r0) + max(0.0, extra))
                    ok = (r1 - r0) / reg[2] >= MIN_SLOPE
            else:
                ok = True
            if ok or isinstance(eng, Files) or speed >= SPEED_MAX:
                break
            speed += 10
        if reg:
            regions.append(reg)
        clips[sid] = dict(x=x, dur=d, speed=speed if isinstance(eng, Espeak) else None, a0=a0, a1=a1, text=text)

    # 2) warp (chỉ trước tiếng nổ lớn thứ hai)
    pts = build_warp(regions)
    if pts[-1][1] > ref['bang2']:
        raise SystemExit('vùng giãn vượt quá tiếng nổ thứ hai')
    v_of = lambda a: wmap(pts, a, 1, 0)
    off = pts[-1][0] - pts[-1][1]           # độ lệch video - hoạt hình sau vùng giãn cuối

    # 3) đặt câu theo thời gian video (các câu sau tiếng nổ 2 nối nhau nếu câu trước dài)
    plan, prev_end = [], 0.0
    beat = lambda a_min: ref['bang2'] + np.ceil((a_min - ref['bang2']) / B - 1e-6) * B
    outro_q = outro_cta = None
    for sid, *_ in SEGS:
        c = clips[sid]
        if c['a0'] == 'Q':
            outro_q = beat(max(OUTRO_Q_MIN, prev_end - off + 0.25))
            vs = v_of(outro_q) + 0.05
        elif c['a0'] == 'CTA':
            outro_cta = beat(max(OUTRO_CTA_MIN, prev_end - off + 0.25))
            vs = v_of(outro_cta) + 0.08
        else:
            vs = v_of(c['a0'])
            if c['a0'] > ref['bang2']:
                vs = max(vs, prev_end + 0.15)
        ve = vs + c['dur']
        late = ve - (v_of(c['a1']) - PAD) if isinstance(c['a1'], float) else 0.0
        plan.append(dict(id=sid, text=c['text'], speed=c['speed'], start=round(vs, 3), dur=round(c['dur'], 3),
                         end=round(ve, 3), late=round(max(0.0, late), 3)))
        c['vs'] = vs
        prev_end = ve
    fade0 = round(prev_end - off + 1.0, 3)
    fade1 = round(fade0 + 0.45, 3)
    timing = dict(warp=[[round(v, 4), round(a, 4)] for v, a in pts], outroQ=round(outro_q, 4),
                  outroCta=round(outro_cta, 4), finalA=round(outro_cta, 4), fade0=fade0, fade1=fade1, durA=fade1,
                  voice=eng.name)
    dur_v = v_of(fade1)

    # 4) ghép giọng thành một track theo thời gian video
    track = np.zeros(int((dur_v + 0.5) * SR))
    for sid, *_ in SEGS:
        c = clips[sid]
        i = int(round(c['vs'] * SR))
        n = min(len(c['x']), len(track) - i)
        track[i:i + n] += c['x'][:n]
    pk = np.max(np.abs(track))
    if pk > 0.99:
        track *= 0.99 / pk
    os.makedirs(BUILD, exist_ok=True)
    with wave.open(os.path.join(BUILD, 'voice.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(track, -1, 1) * 32767).astype(np.int16).tobytes())
    json.dump(timing, open(os.path.join(BUILD, 'timing.json'), 'w'), indent=1)
    json.dump(dict(timing=timing, duration=round(dur_v, 3), segments=plan), open(os.path.join(BUILD, 'narration_plan.json'), 'w'),
              ensure_ascii=False, indent=1)

    print(f'giọng: {eng.name} | video {dur_v:.2f} s (hoạt hình {fade1:.2f} s, giãn thêm {off:.2f} s trước tiếng nổ 2)')
    for r0, r1, L in sorted(regions):
        if L > r1 - r0 + 1e-6:
            print(f'  giãn hình {r0:6.2f}-{r1:6.2f} s  x{(r1 - r0) / L:.2f}')
    for p in plan:
        warn = f'  <-- trễ {p["late"]:.2f}s' if p['late'] > 0.05 else ''
        print(f'  {p["id"]:7s} {p["start"]:6.2f}-{p["end"]:6.2f}  s={p["speed"]}  {p["text"]}{warn}')
    print(f'  câu hỏi @ {outro_q:.3f}, LƯU LẠI @ {outro_cta:.3f} (hoạt hình), fade {fade0}-{fade1}')


if __name__ == '__main__':
    main()
