#!/usr/bin/env python3
"""Tạo giọng đọc tiếng Việt cho video bằng Piper, giọng vi_VN-vais1000-medium.

Cần: Python 3.9+, ffmpeg, và  pip install piper-tts numpy
Tải 2 file giọng đọc (vi_VN-vais1000-medium.onnx và .onnx.json) từ
https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium rồi chạy:

    python3 voice/make_voice.py --model đường/dẫn/vi_VN-vais1000-medium.onnx

Kết quả:
    voice/narration.mp3  lời đọc từng câu phụ đề (theo voice/script.json)
    voice/numbers.mp3    mã nhị phân, các số và cụm từ để ghép câu theo lọ độc được chọn
    js/voice-data.js     vị trí, độ dài từng đoạn trong 2 file trên
"""
import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

try:
    from piper_tts import PiperVoice, SynthesisConfig
except ImportError:  # piper-tts cũ
    from piper import PiperVoice, SynthesisConfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VALUES = [128, 64, 32, 16, 8, 4, 2, 1]
DIGITS = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']


def words(n):
    """Đọc số 0–999 thành chữ, cách đọc miền Bắc."""
    if n < 10:
        return DIGITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        head = 'mười' if t == 1 else DIGITS[t] + ' mươi'
        if u == 0:
            return head
        tail = {1: 'mốt' if t > 1 else 'một', 4: 'tư' if t > 1 else 'bốn', 5: 'lăm'}.get(u, DIGITS[u])
        return head + ' ' + tail
    h, r = divmod(n, 100)
    head = DIGITS[h] + ' trăm'
    if r == 0:
        return head
    return head + (' linh ' + DIGITS[r] if r < 10 else ' ' + words(r))


def db(x):
    return 20 * np.log10(max(x, 1e-9))


def frames_rms(a, sr, win=0.01):
    n = max(1, int(sr * win))
    m = len(a) // n
    return np.sqrt(np.mean(a[: m * n].reshape(m, n) ** 2, axis=1) + 1e-12), n


def trim(a, sr, lead=0.04, tail=0.07, floor_db=-42):
    """Cắt khoảng lặng hai đầu, chừa lại một chút cho tự nhiên."""
    r, n = frames_rms(a, sr)
    on = np.where(20 * np.log10(r) > db(np.max(np.abs(a))) + floor_db)[0]
    if not len(on):
        return a[:0]
    s = max(0, on[0] * n - int(lead * sr))
    e = min(len(a), (on[-1] + 1) * n + int(tail * sr))
    return a[s:e]


def synth(voice, cfg, text, sr, pause):
    """Đọc một đoạn; các câu nối với nhau bằng khoảng lặng cố định."""
    parts = [trim(c.audio_float_array.astype(np.float32), sr, 0.0, 0.0) for c in voice.synthesize(text, syn_config=cfg)]
    parts = [p for p in parts if len(p)]
    gap = np.zeros(int(pause * sr), np.float32)
    out = []
    for i, p in enumerate(parts):
        if i:
            out.append(gap)
        out.append(p)
    a = np.concatenate(out)
    return np.concatenate([np.zeros(int(0.04 * sr), np.float32), a, np.zeros(int(0.07 * sr), np.float32)])


def level(a, sr, target_db, peak_db):
    """Đưa các đoạn về cùng độ to (RMS phần có tiếng), không để đỉnh vượt peak_db."""
    r, _ = frames_rms(a, sr, 0.02)
    act = r[20 * np.log10(r) > db(np.max(r)) - 30]
    rms = float(np.sqrt(np.mean(act ** 2)))
    g = min(10 ** ((target_db - db(rms)) / 20), 10 ** (peak_db / 20) / max(np.max(np.abs(a)), 1e-9))
    a = a * g
    f = int(0.006 * sr)
    a[:f] *= np.linspace(0, 1, f)
    a[-f:] *= np.linspace(1, 0, f)
    return a


def write_wav(path, a, sr):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype('<i2').tobytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--model', required=True, help='file vi_VN-vais1000-medium.onnx')
    ap.add_argument('--length-scale', type=float, default=1.0, help='nhỏ hơn 1 thì đọc nhanh hơn')
    ap.add_argument('--dump', help='thư mục lưu thêm từng đoạn dạng WAV để nghe thử')
    o = ap.parse_args()

    voice = PiperVoice.load(o.model)
    sr = voice.config.sample_rate
    cfg = SynthesisConfig(length_scale=o.length_scale, normalize_audio=False)
    lines = json.loads((HERE / 'script.json').read_text('utf-8'))
    groups = {
        'a': ('voice/narration.mp3', list(lines.items())),
        # các mảnh để ghép câu cho lọ độc bất kỳ (xem cảnh 'doc-ket-qua' trong js/scenes2.js).
        # Từ một âm tiết đọc riêng một mình (như "bốn", "cộng") nghe không rõ, nên luôn ghép thành cụm.
        'b': ('voice/numbers.mp3', [(f'n/{n}', words(n)) for n in range(11, 256)]
              + [(f'c/{v}', 'cộng ' + words(v)) for v in VALUES]
              + [(f'cb/{v}', 'cộng ' + words(v) + ' bằng') for v in VALUES]
              + [(f'nb/{v}', words(v) + ' bằng') for v in VALUES if v >= 16]
              + [(f'b/{n}', 'bằng ' + words(n)) for n in range(1, 11)]
              + [(f'so/{n}', 'lọ số ' + words(n)) for n in range(11)]
              # mã nhị phân đọc thành 2 nhóm 4 chữ số, đọc chậm hơn một chút
              + [(f'q/{q:04b}', ', '.join(words(int(c)) for c in f'{q:04b}')) for q in range(16)]),
    }
    dump = Path(o.dump) if o.dump else None
    if dump:
        dump.mkdir(parents=True, exist_ok=True)

    clips, files = {}, {}
    pad = np.zeros(int(0.25 * sr), np.float32)
    for g, (rel, items) in groups.items():
        files[g] = rel
        buf, pos = [pad], len(pad)
        for key, text in items:
            # đọc chậm hơn với mã nhị phân và các cụm rất ngắn (2 âm tiết) cho rõ
            slow = 1.25 if key.startswith('q/') else 1.15 if len(text.split()) <= 2 else 1.0
            c = cfg if slow == 1.0 else SynthesisConfig(length_scale=o.length_scale * slow, normalize_audio=False)
            a = level(synth(voice, c, text, sr, 0.3), sr, -18.0, -1.5)
            clips[key] = [g, round(pos / sr, 4), round(len(a) / sr, 4)]
            buf += [a, pad]
            pos += len(a) + len(pad)
            if dump:
                write_wav(dump / (key.replace('/', '_').replace('@', '-') + '.wav'), a, sr)
            print(f'{key:22s} {len(a) / sr:6.2f}s  {text}', flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / 'a.wav'
            write_wav(wav, np.concatenate(buf), sr)
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(wav), '-ac', '1', '-ar', str(sr),
                            '-c:a', 'libmp3lame', '-q:a', '4', str(ROOT / rel)], check=True)

    js = ('/* Tạo tự động bởi voice/make_voice.py từ voice/script.json. Đừng sửa tay.\n'
          '   Mỗi đoạn: [file, bắt đầu (giây), độ dài (giây)]. Giọng đọc: Piper vi_VN-vais1000-medium. */\n'
          'window.V.VOICE = {\n  files: ' + json.dumps(files) + ',\n  clips: {\n' +
          ',\n'.join(f'    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v)}' for k, v in clips.items()) +
          '\n  }\n};\n')
    (ROOT / 'js' / 'voice-data.js').write_text(js, 'utf-8')
    print('Xong:', ', '.join(files.values()), 'và js/voice-data.js', file=sys.stderr)


if __name__ == '__main__':
    main()
