#!/usr/bin/env python3
"""
Lời đọc tiếng Việt (giọng nam miền Bắc) cho video — tạo bằng VieNeu-TTS v3 Turbo
(Apache-2.0, chạy CPU qua ONNX Runtime) và kiểm tra bằng Whisper.

Cần môi trường riêng (không bắt buộc để render video, vì voice/ đã có sẵn kết quả):
    python3 -m venv .venv-tts && .venv-tts/bin/pip install vieneu==3.7.1 faster-whisper

Bước 1 — đọc mỗi câu nhiều lần rồi chấm điểm bằng nhận dạng giọng nói (Whisper):
    .venv-tts/bin/python tools/make_voice.py synth --takes 8
    -> build/voice_takes/*.wav, build/voice_takes/scores.jsonl, build/voice_takes/best.json
       (bản được chọn: ít lỗi nhận dạng nhất, độ tin cậy cao nhất, gọn nhất)

Bước 2 — xử lý bản tốt nhất: cắt khoảng lặng, tăng nhịp nhẹ, chuẩn hoá âm lượng,
lấy mốc thời gian của các từ khoá để hình ảnh khớp với lời đọc:
    .venv-tts/bin/python tools/make_voice.py build --tempo 1.07
    -> voice/vo_<câu>.wav và voice/voice.js (scene.js dựng dòng thời gian từ file này)
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TAKES_DIR = os.path.join(ROOT, 'build', 'voice_takes')
VOICE_DIR = os.path.join(ROOT, 'voice')
VOICE_NAME = 'Anh Khôi'          # giọng có sẵn của VieNeu-TTS: nam · miền Bắc · kể chuyện
SR = 48000
LUFS_LINE = -20.0
HOTWORDS = 'Bắc Đẩu, chòm, Sao Bắc Cực, Nam Thập Tự, Nam bán cầu, gióng, la bàn, các ngôi sao'

# Kịch bản lời đọc. Mốc (anchor): tên -> (từ, lần xuất hiện thứ mấy, 'start'|'end')
LINES = [
    {'id': 'title', 'text': 'Không có la bàn? Hãy tìm hướng bằng các ngôi sao!', 'anchors': {}},
    {'id': 's1', 'text': 'Bước một: tìm chòm Bắc Đẩu, bảy ngôi sao sáng xếp thành hình cái gáo.',
     'anchors': {'dip0': ('tìm', 1, 'start'), 'gao': ('gáo', 1, 'start')}},
    {'id': 's2', 'text': 'Bước hai: nối hai sao ở mép ngoài gáo, rồi kéo dài thêm khoảng năm lần.',
     'anchors': {'ptr': ('nối', 1, 'start'), 'ext0': ('kéo', 1, 'start'), 'ext1': ('lần', 1, 'end')}},
    {'id': 's3a', 'text': 'Bước ba: đó là Sao Bắc Cực, gần như đứng yên, luôn chỉ hướng Bắc.',
     'anchors': {'polaris': ('sao', 1, 'start'), 'dropN': ('luôn', 1, 'start'), 'markerN': ('bắc', 2, 'start')}},
    {'id': 's3b', 'text': 'Ở Việt Nam, nó chỉ cao một, hai nắm tay.', 'anchors': {}},
    {'id': 's4', 'text': 'Bước bốn: hướng mặt về Sao Bắc Cực. Tay phải là Đông, tay trái là Tây, sau lưng là Nam.',
     'anchors': {'dirN': ('sao', 1, 'start'), 'arms': ('tay', 1, 'start'), 'dirE': ('đông', 1, 'start'),
                 'dirW': ('tây', 1, 'start'), 'dirS': ('nam', 1, 'start')}},
    {'id': 's5', 'text': 'Ở Nam bán cầu, tìm chòm Nam Thập Tự. Kéo dài trục dọc bốn lần rưỡi, gióng xuống là hướng Nam.',
     'anchors': {'cross': ('nam', 2, 'start'), 'extS0': ('kéo', 1, 'start'), 'extS1': ('rưỡi', 1, 'end'),
                 'dropS': ('gióng', 1, 'start'), 'markerS': ('nam', 3, 'start')}},
    {'id': 'outro', 'text': 'Lưu lại để dùng khi cần nhé!', 'anchors': {}},
]

# ------------------------------------------------------------------ so khớp văn bản
DIG = {'0': 'không', '1': 'một', '2': 'hai', '3': 'ba', '4': 'bốn',
       '5': 'năm', '6': 'sáu', '7': 'bảy', '8': 'tám', '9': 'chín'}


def norm(s, lenient=True):
    """Tách từ, đổi chữ số thành chữ; lenient: gộp các phụ âm đầu giọng Bắc đọc như nhau."""
    s = unicodedata.normalize('NFC', s.lower())
    s = re.sub(r'(\d)[.,](\d)', r'\1 \2', s)
    s = re.sub(r'\d', lambda m: ' ' + DIG[m.group(0)] + ' ', s)
    toks = re.sub(r'[^\w\s]', ' ', s).split()
    if lenient:
        toks = [re.sub(r'^r', 'd', re.sub(r'^gi', 'd', re.sub(r'^s', 'x', re.sub(r'^tr', 'ch', t)))) for t in toks]
    return toks


def edit_align(r, h):
    """Khoảng cách Levenshtein và ánh xạ vị trí r -> h (khớp/thay thế)."""
    n, m = len(r), len(h)
    D = np.zeros((n + 1, m + 1), dtype=int)
    D[:, 0] = np.arange(n + 1)
    D[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = min(D[i - 1, j] + 1, D[i, j - 1] + 1, D[i - 1, j - 1] + (r[i - 1] != h[j - 1]))
    amap, i, j = {}, n, m
    while i > 0 and j > 0:
        if D[i, j] == D[i - 1, j - 1] + (r[i - 1] != h[j - 1]):
            amap[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif D[i, j] == D[i - 1, j] + 1:
            i -= 1
        else:
            j -= 1
    return int(D[n, m]), amap


def word_times(text, words):
    """Thời điểm (bắt đầu, kết thúc) của từng từ trong kịch bản, theo kết quả Whisper."""
    R = norm(text)
    H, HT = [], []
    for w in words:
        toks = norm(w['w'])
        for k, tk in enumerate(toks):
            d = (w['e'] - w['s']) / len(toks)
            H.append(tk)
            HT.append((w['s'] + k * d, w['s'] + (k + 1) * d))
    _, amap = edit_align(R, H)
    times = [HT[amap[i]] if i in amap else None for i in range(len(R))]
    known = [i for i, t in enumerate(times) if t]
    for i, t in enumerate(times):           # nội suy từ bị Whisper bỏ sót
        if t is None and known:
            a = max([k for k in known if k < i], default=None)
            b = min([k for k in known if k > i], default=None)
            if a is not None and b is not None:
                u = (i - a) / (b - a)
                s = times[a][1] + u * (times[b][0] - times[a][1])
                times[i] = (s, s + 0.15)
            else:
                times[i] = times[a if a is not None else b]
    return R, times


def anchors_for(line, words):
    R, times = word_times(line['text'], words)
    out = {}
    for name, (word, occ, edge) in line['anchors'].items():
        target = norm(word)[0]
        idx = [i for i, t in enumerate(R) if t == target]
        if len(idx) < occ:
            raise SystemExit(f'không tìm thấy "{word}" lần {occ} trong câu {line["id"]}')
        s, e = times[idx[occ - 1]]
        out[name] = round(float(s if edge == 'start' else e), 3)
    return out


# ------------------------------------------------------------------ âm thanh
def read_wav(path):
    import soundfile as sf
    y, sr = sf.read(path, dtype='float32')
    if y.ndim > 1:
        y = y.mean(axis=1)
    return y, sr


def speech_bounds(y, sr, db=-38.0):
    hop, win = int(0.005 * sr), int(0.02 * sr)
    n = max(1, (len(y) - win) // hop)
    fr = np.array([np.sqrt(np.mean(y[i * hop:i * hop + win] ** 2)) for i in range(n)])
    idx = np.where(fr > fr.max() * 10 ** (db / 20))[0]
    return idx[0] * hop / sr, (idx[-1] * hop + win) / sr


def pauses_in(y, sr, t0, t1, db=-35.0, minlen=0.18):
    hop = int(0.01 * sr)
    fr = np.array([np.sqrt(np.mean(y[i:i + 2 * hop] ** 2)) for i in range(0, len(y) - 2 * hop, hop)])
    act = fr > fr.max() * 10 ** (db / 20)
    out, run = [], 0
    for i in range(int(t0 / 0.01), min(int(t1 / 0.01), len(act))):
        if not act[i]:
            run += 1
        else:
            if run * 0.01 >= minlen:
                out.append(round(run * 0.01, 2))
            run = 0
    return out


def measure_lufs(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


class Asr:
    def __init__(self):
        from faster_whisper import WhisperModel
        self.m = WhisperModel('large-v3-turbo', device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)

    def words(self, y, sr, hot=None):
        import librosa
        y16 = librosa.resample(y, orig_sr=sr, target_sr=16000).astype(np.float32)
        segs, _ = self.m.transcribe(y16, language='vi', beam_size=5, word_timestamps=True,
                                    condition_on_previous_text=False, hotwords=hot)
        return [{'w': w.word.strip(), 's': round(w.start, 3), 'e': round(w.end, 3), 'p': round(w.probability, 3)}
                for s in segs for w in s.words]


def score(line, y, sr, asr):
    """Điểm càng thấp càng tốt: lỗi nhận dạng (có/không gợi ý từ khoá), độ tin cậy, độ dài, chỗ ngắt dài."""
    R = norm(line['text'])
    res = {}
    for tag, hot in (('plain', None), ('hot', HOTWORDS)):
        ws = asr.words(y, sr, hot)
        hyp = norm(' '.join(w['w'] for w in ws))
        res[tag] = {'hyp': ' '.join(w['w'] for w in ws), 'ser': edit_align(R, hyp)[0] / len(R),
                    'p': float(np.mean([w['p'] for w in ws])) if ws else 0.0}
    t0, t1 = speech_bounds(y, sr)
    ps = pauses_in(y, sr, t0, t1)
    s = (res['plain']['ser'] + res['hot']['ser'] - 0.25 * (res['plain']['p'] + res['hot']['p'])
         + 0.04 * (t1 - t0) + 0.3 * sum(max(0.0, p - 0.3) for p in ps))
    return {'score': round(s, 4), 'net': round(t1 - t0, 3), 'pauses': ps, **{k: v for k, v in res.items()}}


# ------------------------------------------------------------------ các bước
def cmd_synth(args):
    import soundfile as sf
    from vieneu import Vieneu
    os.makedirs(TAKES_DIR, exist_ok=True)
    scores_path = os.path.join(TAKES_DIR, 'scores.jsonl')
    done = {}
    if os.path.exists(scores_path):
        for ln in open(scores_path, encoding='utf-8'):
            e = json.loads(ln)
            done[e['file']] = e
    tts, asr = Vieneu(), Asr()
    only = set(args.only.split(',')) if args.only else None
    with open(scores_path, 'a', encoding='utf-8') as fo:
        for line in LINES:
            if only and line['id'] not in only:
                continue
            for k in range(args.takes):
                fn = os.path.join(TAKES_DIR, f'{line["id"]}_{k}.wav')
                rel = os.path.relpath(fn, ROOT)
                if rel in done:
                    continue
                wav = tts.infer(line['text'], voice=VOICE_NAME)
                sf.write(fn, wav, tts.sample_rate)
                e = {'id': line['id'], 'take': k, 'file': rel, **score(line, wav.astype(np.float32), tts.sample_rate, asr)}
                fo.write(json.dumps(e, ensure_ascii=False) + '\n')
                fo.flush()
                done[rel] = e
                print(f'{line["id"]:6s} #{k}  score {e["score"]:+.3f}  {e["net"]:.2f}s  | {e["hot"]["hyp"]}', flush=True)
    best = {}
    for e in done.values():
        if e['id'] not in best or e['score'] < best[e['id']]['score']:
            best[e['id']] = e
    json.dump({k: v['file'] for k, v in best.items()}, open(os.path.join(TAKES_DIR, 'best.json'), 'w'), indent=1)
    print('chọn:', {k: v['take'] for k, v in best.items()})


def cmd_build(args):
    import soundfile as sf
    best = json.load(open(args.best or os.path.join(TAKES_DIR, 'best.json')))
    os.makedirs(VOICE_DIR, exist_ok=True)
    asr = Asr()
    out = {'voice': f'{VOICE_NAME} (VieNeu-TTS v3 Turbo)', 'tempo': args.tempo, 'lines': {}}
    for line in LINES:
        src = best[line['id']]
        src = src if os.path.isabs(src) else os.path.join(ROOT, src)
        y, sr = read_wav(src)
        t0, t1 = speech_bounds(y, sr)
        a, b = max(0.0, t0 - 0.05), min(len(y) / sr, t1 + 0.12)
        dur = (b - a) / args.tempo
        tmp = os.path.join(VOICE_DIR, f'_tmp_{line["id"]}.wav')
        af = (f'atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS,atempo={args.tempo},'
              f'highpass=f=70,afade=t=in:d=0.012,afade=t=out:st={max(0.0, dur - 0.07):.4f}:d=0.07')
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', src, '-af', af,
                        '-ar', str(SR), '-ac', '1', '-c:a', 'pcm_f32le', tmp], check=True)
        gain = 10 ** ((LUFS_LINE - measure_lufs(tmp)) / 20)
        z, _ = read_wav(tmp)
        os.remove(tmp)
        z = z * gain
        fn = os.path.join(VOICE_DIR, f'vo_{line["id"]}.wav')
        sf.write(fn, np.clip(z, -1, 1), SR, subtype='PCM_16')
        words = asr.words(z, SR, HOTWORDS)
        anchors = anchors_for(line, words)
        hyp = ' '.join(w['w'] for w in words)
        out['lines'][line['id']] = {'file': os.path.relpath(fn, ROOT), 'dur': round(len(z) / SR, 3),
                                    'text': line['text'], 'a': anchors}
        print(f'{line["id"]:6s} {len(z) / SR:5.2f}s  {anchors}\n        nghe được: {hyp}', flush=True)
    with open(os.path.join(VOICE_DIR, 'voice.js'), 'w', encoding='utf-8') as f:
        f.write('// Tạo bởi tools/make_voice.py — lời đọc và mốc thời gian (giây, tính từ đầu mỗi câu)\n')
        f.write('window.VOICE = ' + json.dumps(out, ensure_ascii=False, indent=1) + ';\n')
    print('->', os.path.join(VOICE_DIR, 'voice.js'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p1 = sp.add_parser('synth')
    p1.add_argument('--takes', type=int, default=8)
    p1.add_argument('--only', help='chỉ đọc lại các câu này, ví dụ: title,s4')
    p2 = sp.add_parser('build')
    p2.add_argument('--tempo', type=float, default=1.07)
    p2.add_argument('--best', help='file JSON {câu: đường dẫn bản đọc} (mặc định build/voice_takes/best.json)')
    args = ap.parse_args()
    {'synth': cmd_synth, 'build': cmd_build}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
