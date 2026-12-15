"""Tạo giọng thuyết minh VI Adam (SaydiVoice) cho từng cảnh.
Khoá đọc từ biến môi trường SAYDI_API_KEY (trong môi trường cloud này proxy tự chèn khoá)."""
import os, sys, time, json, pathlib, requests

BASE = "https://voice.saydi.ai/api"
VOICE = "vi-adam"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "voice"

LINES = {
    "01_hook":    "Ngày xưa, quân Lam Sơn bá đạo như thế nào?",
    "02_boicanh": "Năm một nghìn bốn trăm hai mươi bảy, quân Minh tiến vào Đại Việt, nhằm giải cứu lực lượng đang bị vây hãm tại Đông Quan.",
    "03_diahinh": "Nhưng trước mắt chúng là ải Chi Lăng, vùng núi hiểm trở, với những thung lũng và lối đi hẹp.",
    "04_thetran": "Nghĩa quân Lam Sơn tận dụng địa hình, tổ chức thế trận mai phục, và chờ đợi thời cơ phản công.",
    "05_trandanh":"Quân Minh lọt vào thế trận, đội quân tiên phong bị đánh tan. Tướng Liễu Thăng tử trận, khiến quân Minh rơi vào thế bất lợi.",
    "06_ketthuc": "Chiến thắng Chi Lăng mở đường cho thắng lợi tại Xương Giang, góp phần quyết định kết thúc cuộc chiến tranh giải phóng dân tộc.",
}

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
    OUT.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    speeds = json.loads(os.environ.get("SPEEDS", "{}"))
    for name, text in LINES.items():
        if only and name not in only: continue
        audio, h = speak(text, speed=speeds.get(name, 1.0))
        (OUT / f"{name}.wav").write_bytes(audio)
        print(name, h.get("X-OV-Voice") or h.get("x-ov-voice"), h.get("X-OV-Chars") or h.get("x-ov-chars"), len(audio))
