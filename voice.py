#!/usr/bin/env python3
"""
voice.py — Voice-over cho "Trận Bạch Đằng 938" bằng giọng Adam (SaydiVoice).

Cấu hình giọng Adam có sẵn trong môi trường dự án:
  * API: https://voice.saydi.ai/api  (POST /tts, tài liệu: /llms-full.txt)
  * Giọng: vi-adam (Adam, nam trầm, F0 ~127 Hz) — mặc định của dự án
  * Khoá: đọc từ biến môi trường SAYDI_API_KEY nếu có; nếu không, cloud
    environment "chi-ti-u" của dự án đã lưu sẵn network secret cho
    voice.saydi.ai và proxy tự chèn header Authorization.
  * KHÔNG BAO GIỜ in khoá ra terminal / log. Không tạo khoá mới.

Cách dùng:
  python3 voice.py                 # tạo từng câu (cache) + ghép voiceover.wav
  python3 voice.py --force         # tạo lại mọi câu
  python3 voice.py --voice vi-adam # đổi mã giọng
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np

BASE = "https://voice.saydi.ai/api"
DEFAULT_VOICE = "vi-adam"
ROOT = Path(__file__).resolve().parent
VOICE_DIR = ROOT / "audio" / "voice"
SR = 48000           # sample rate của bản mix cuối
TOTAL_SEC = 30.0     # 900 frame @ 30 fps

# ----------------------------------------------------------------------------
# Kịch bản: (id, văn bản hiển thị, văn bản đưa vào TTS, slot bắt đầu, slot kết thúc)
# Slot = khoảng thời gian (giây) câu thoại được phép chiếm trên timeline.
# Câu 5 bắt đầu sớm ~1,8 giây (J-cut, trong lúc cảnh 4 khép lại) vì 24 âm tiết
# không thể đọc tự nhiên trong 4 giây của cảnh 5.
# ----------------------------------------------------------------------------
LINES = [
    ("01", "Năm 938, trên dòng Bạch Đằng lịch sử, Ngô Quyền chuẩn bị một trận địa quyết định vận mệnh dân tộc.",
     "Năm chín trăm ba mươi tám, trên dòng Bạch Đằng lịch sử, Ngô Quyền chuẩn bị một trận địa quyết định vận mệnh dân tộc.",
     0.25, 5.55),
    ("02", "Quân Nam Hán do Lưu Hoằng Tháo chỉ huy tiến vào cửa sông. Nhưng họ không biết rằng một thế trận đã được chuẩn bị.",
     "Quân Nam Hán do Lưu Hoằng Tháo chỉ huy tiến vào cửa sông. Nhưng họ không biết rằng, một thế trận đã được chuẩn bị.",
     5.75, 11.45),
    ("03", "Khi nước triều dâng, đoàn thuyền địch tiến sâu vào sông. Đến lúc thủy triều rút, thế trận Bạch Đằng bắt đầu phát huy tác dụng.",
     "Khi nước triều dâng, đoàn thuyền địch tiến sâu vào sông. Đến lúc thủy triều rút, thế trận Bạch Đằng bắt đầu phát huy tác dụng.",
     11.65, 18.25),
    ("04", "Đoàn thuyền Nam Hán rơi vào thế bất lợi. Quân Ngô Quyền tổng phản công, đánh tan đội quân xâm lược.",
     "Đoàn thuyền Nam Hán rơi vào thế bất lợi. Quân Ngô Quyền tổng phản công, đánh tan đội quân xâm lược.",
     18.45, 23.95),
    ("05", "Chiến thắng Bạch Đằng năm 938 đã mở ra một kỷ nguyên độc lập lâu dài cho dân tộc Việt Nam.",
     "Chiến thắng Bạch Đằng năm chín trăm ba mươi tám đã mở ra một kỷ nguyên độc lập lâu dài cho dân tộc Việt Nam.",
     24.2, 29.8),
]


# ----------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------
def _headers() -> dict:
    h = {"Content-Type": "application/json", "Accept": "audio/wav, application/json"}
    key = os.environ.get("SAYDI_API_KEY", "").strip()
    if key:
        h["Authorization"] = f"Bearer {key}"   # không bao giờ log giá trị này
    return h


def speak(text: str, voice_id: str = DEFAULT_VOICE, *, duration: float | None = None,
          speed: float | None = None, retries: int = 3) -> tuple[bytes, dict]:
    """Gọi POST /tts, trả về (wav_bytes, metadata). Lỗi JSON -> RuntimeError."""
    body = {
        "text": text,
        "sample": voice_id,
        "lang": "vi",
        "output_format": "wav",
        "num_step": 48,
        "breaks": {"sentence": 380, "comma": 170},
        "postprocess_output": True,
    }
    if duration is not None:
        body["duration"] = round(float(duration), 2)
    elif speed is not None:
        body["speed"] = float(speed)

    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(f"{BASE}/tts", data=data, headers=_headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                ctype = r.headers.get("Content-Type", "")
                payload = r.read()
                meta = {k: r.headers.get(k) for k in
                        ("X-OV-Voice", "X-OV-Chars", "X-Audio-Duration", "X-Generation-Time")}
                if "json" in ctype:
                    raise RuntimeError(f"API trả JSON (lỗi): {payload[:300]!r}")
                return payload, meta
        except urllib.error.HTTPError as e:
            msg = e.read()[:400]
            if e.code == 429 and attempt < retries:
                wait = float(e.headers.get("Retry-After", "5") or 5)
                print(f"  429 — chờ {wait:.0f}s rồi thử lại", flush=True)
                time.sleep(wait)
                continue
            if e.code >= 500 and attempt < retries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg!r}") from None
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"Lỗi mạng: {e.reason}") from None
    raise RuntimeError("Hết số lần thử")


# ----------------------------------------------------------------------------
# Audio helpers (ffmpeg cho resample, numpy cho mix)
# ----------------------------------------------------------------------------
def load_audio(path: Path, sr: int = SR) -> np.ndarray:
    """Đọc file audio bất kỳ -> mono float32 @ sr."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def write_wav(path: Path, x: np.ndarray, sr: int = SR) -> None:
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def trim_silence(x: np.ndarray, sr: int = SR, thresh_db: float = -45.0, pad: float = 0.03) -> np.ndarray:
    env = np.abs(x)
    win = int(sr * 0.01)
    env = np.convolve(env, np.ones(win) / win, mode="same")
    thr = 10 ** (thresh_db / 20) * max(env.max(), 1e-9)
    idx = np.where(env > thr)[0]
    if idx.size == 0:
        return x
    a = max(0, idx[0] - int(pad * sr)); b = min(len(x), idx[-1] + int(pad * sr))
    y = x[a:b].copy()
    f = int(0.008 * sr)
    y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    return y


def voice_chain(x: np.ndarray, sr: int = SR) -> np.ndarray:
    """EQ nhẹ + nén + chuẩn hoá cho giọng thuyết minh (ffmpeg filters)."""
    tmp_in = VOICE_DIR / "_tmp_in.wav"; tmp_out = VOICE_DIR / "_tmp_out.wav"
    write_wav(tmp_in, x, sr)
    af = ("highpass=f=70,equalizer=f=180:t=q:w=1.0:g=2.5,equalizer=f=3200:t=q:w=1.2:g=2,"
          "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3,"
          "alimiter=limit=0.89")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_in), "-af", af, str(tmp_out)], check=True)
    y = load_audio(tmp_out, sr)
    tmp_in.unlink(missing_ok=True); tmp_out.unlink(missing_ok=True)
    return y


# ----------------------------------------------------------------------------
def build(voice_id: str, force: bool = False) -> Path:
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    timeline = np.zeros(int(TOTAL_SEC * SR), dtype=np.float32)
    report = []
    for lid, shown, tts_text, t0, t1 in LINES:
        slot = t1 - t0
        raw = VOICE_DIR / f"line_{lid}_{voice_id}.wav"
        if force or not raw.exists():
            print(f"[{lid}] TTS ({voice_id}) …", flush=True)
            audio, meta = speak(tts_text, voice_id)
            raw.write_bytes(audio)
            print(f"     voice={meta.get('X-OV-Voice')} chars={meta.get('X-OV-Chars')} "
                  f"dur={meta.get('X-Audio-Duration')}", flush=True)
        x = trim_silence(load_audio(raw))
        dur = len(x) / SR
        if dur > slot:
            # Câu dài hơn slot: server sinh lại với `duration` cố định (giữ cao độ tự nhiên).
            # `duration` của server gồm cả khoảng lặng đầu/cuối -> hiệu chỉnh tối đa 2 vòng
            # để phần lời thực tế lấp đầy slot (đọc thong thả nhất có thể).
            want = slot - 0.08
            target = slot - 0.06
            for it in range(3):
                fit = raw.with_name(f"{raw.stem}_fit{target:.2f}.wav")
                if force or not fit.exists():
                    print(f"[{lid}] lời {dur:.2f}s / slot {slot:.2f}s — sinh lại với duration={target:.2f}s",
                          flush=True)
                    audio, meta = speak(tts_text, voice_id, duration=target)
                    fit.write_bytes(audio)
                x = trim_silence(load_audio(fit))
                dur = len(x) / SR
                if abs(dur - want) < 0.15 or it == 2:
                    break
                target = round(min(target * want / dur, target + 1.2), 2)
            if dur > slot:  # an toàn cuối cùng: atempo nhẹ (không đổi cao độ)
                tempo = dur / (slot - 0.02)
                tmp = VOICE_DIR / "_tempo.wav"; write_wav(tmp, x)
                out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp), "-af", f"atempo={tempo:.4f}",
                                      "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                     check=True, capture_output=True).stdout
                tmp.unlink(missing_ok=True)
                x = np.frombuffer(out, dtype=np.float32).copy(); dur = len(x) / SR
        x = voice_chain(x)
        # Căn: bắt đầu tại t0 (nếu còn dư thì lùi nhẹ để câu nằm giữa slot)
        start = t0 + max(0.0, (slot - dur) * 0.25)
        a = int(start * SR)
        timeline[a:a + len(x)] += x[: len(timeline) - a]
        report.append({"line": lid, "text": shown, "start": round(start, 3), "end": round(start + dur, 3),
                       "slot": [t0, t1]})
        print(f"[{lid}] {start:6.2f}s → {start + dur:6.2f}s  (slot {t0:.2f}–{t1:.2f})", flush=True)

    peak = np.abs(timeline).max()
    if peak > 0:
        timeline *= 0.89 / peak
    out = ROOT / "voiceover.wav"
    write_wav(out, timeline)
    (ROOT / "audio" / "voice_timing.json").write_text(
        json.dumps({"voice": voice_id, "lines": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=> {out}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--test", metavar="TEXT", help="chỉ tổng hợp một câu thử vào audio/voice/test_<voice>.wav")
    a = ap.parse_args()
    if a.test:
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        wav, meta = speak(a.test, a.voice)
        p = VOICE_DIR / f"test_{a.voice}.wav"; p.write_bytes(wav)
        print(p, meta)
        sys.exit(0)
    build(a.voice, a.force)
