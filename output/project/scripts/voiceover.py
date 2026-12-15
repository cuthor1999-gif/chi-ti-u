"""Tạo giọng thuyết minh VI Adam (SaydiVoice) cho từng cảnh.
Khoá đọc từ biến môi trường SAYDI_API_KEY (trong môi trường cloud này proxy tự chèn khoá)."""
import os, sys, time, json, pathlib, requests

BASE = "https://voice.saydi.ai/api"
VOICE = "vi-adam"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "voice"

from narration import SECTIONS, clips

CLIPS = OUT / "clips"
SPEEDS = OUT / "speeds.json"      # tốc độ đọc theo đoạn, do vo_fit.py đề xuất (mặc định 1.1)

def speak(text, voice=VOICE, speed=1.0, tries=5):
    key = os.environ.get("SAYDI_API_KEY", "sv_live_injected_by_proxy")
    for attempt in range(tries):
        r = requests.post(f"{BASE}/v1/audio/speech",
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": "tts-1-hd", "voice": voice, "input": text,
                                "response_format": "wav", "speed": speed},
                          timeout=300)
        if r.status_code == 429 or r.status_code >= 500:
            wait = int(r.headers.get("Retry-After", "5"))
            time.sleep(max(1, wait) * (2 ** attempt)); continue
        if r.headers.get("content-type", "").startswith("application/json"):
            raise RuntimeError(f"HTTP {r.status_code}: {r.text}")
        r.raise_for_status()
        return r.content, dict(r.headers)
    raise RuntimeError("rate limited after retries")

if __name__ == "__main__":
    # python voiceover.py [ID ...]   (ID = mã đoạn "03_diahinh" hoặc mã câu "03b"; bỏ trống = tất cả)
    CLIPS.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    speeds = json.loads(SPEEDS.read_text()) if SPEEDS.exists() else {}
    for sec, c in clips():
        if only and sec["id"] not in only and c["id"] not in only: continue
        sp = float(speeds.get(sec["id"], 1.1))
        audio, h = speak(c["say"], speed=sp)
        (CLIPS / f"{c['id']}.wav").write_bytes(audio)
        print(c["id"], f"speed={sp:.3f}", h.get("X-OV-Voice") or h.get("x-ov-voice"), len(audio), flush=True)
