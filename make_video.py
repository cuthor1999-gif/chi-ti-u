#!/usr/bin/env python3
"""SaydiVoice narration and optional video assembly (GitHub Actions)."""
import argparse
import os
import re
import subprocess
import time
from pathlib import Path

import requests

ENDPOINT = "https://voice.saydi.ai/api/v1/audio/speech"


def speak(text: str, voice_id: str = "vi-adam") -> bytes:
    key = os.getenv("SAYDI_API_KEY")
    if not key:
        raise RuntimeError("Missing SAYDI_API_KEY GitHub Actions secret")
    if not text.strip():
        raise ValueError("Narration text is empty")
    if len(text) > 4096:
        raise ValueError("Narration exceeds 4096 characters; split into shorter requests")
    headers = {"Authorization": f"Bearer {key}"}
    payload = {"model": "tts-1", "voice": voice_id, "input": text}
    for attempt in range(2):
        response = requests.post(ENDPOINT, headers=headers, json=payload, timeout=180)
        if response.status_code == 429 and attempt == 0:
            delay = response.headers.get("Retry-After", "5")
            try:
                seconds = min(60, max(1, float(delay)))
            except ValueError:
                seconds = 5
            time.sleep(seconds)
            continue
        if not response.ok:
            try:
                detail = response.json()
                msg = detail.get("error", {}).get("message") if isinstance(detail.get("error"), dict) else detail.get("detail", detail)
            except ValueError:
                msg = f"HTTP {response.status_code}"
            raise RuntimeError(f"SaydiVoice request failed ({response.status_code}): {msg}")
        ctype = response.headers.get("Content-Type", "").lower()
        if "audio/" not in ctype:
            raise RuntimeError(f"Expected audio response; got {ctype}")
        actual_voice = response.headers.get("X-OV-Voice", "")
        if actual_voice and actual_voice != voice_id:
            raise RuntimeError(f"Voice mismatch: requested {voice_id}, got {actual_voice}")
        print(f"SaydiVoice: voice={actual_voice or voice_id}; charged_chars={response.headers.get('X-OV-Chars', 'unknown')}")
        return response.content
    raise RuntimeError("Rate limit after retry")


def ffprobe_duration(path: Path) -> float:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], check=True, capture_output=True, text=True)
    return float(result.stdout.strip())


def make_srt(text: str, duration: float, path: Path):
    parts = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", text.strip()) if p.strip()]
    if not parts:
        parts = [text.strip()]
    weights = [max(1, len(p)) for p in parts]
    total = sum(weights)

    def stamp(t):
        ms = int(round(t * 1000))
        h, rem = divmod(ms, 3600000)
        m, rem = divmod(rem, 60000)
        s, ms = divmod(rem, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"

    cursor = 0.0
    blocks = []
    for i, (part, weight) in enumerate(zip(parts, weights), 1):
        end = duration if i == len(parts) else cursor + duration * weight / total
        blocks.append(f"{i}\n{stamp(cursor)} --> {stamp(end)}\n{part}\n")
        cursor = end
    path.write_text("\n".join(blocks), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", required=True)
    parser.add_argument("--voice", default="vi-adam")
    parser.add_argument("--video", default="assets/video.mp4")
    parser.add_argument("--music", default="assets/music.mp3")
    parser.add_argument("--subtitles", action="store_true")
    args = parser.parse_args()

    out = Path("output")
    out.mkdir(exist_ok=True)
    audio = out / "narration.mp3"
    audio.write_bytes(speak(args.text, args.voice))
    duration = ffprobe_duration(audio)
    srt = out / "subtitles.srt"
    make_srt(args.text, duration, srt)

    video = Path(args.video)
    music = Path(args.music)
    # Without source footage, use a plain placeholder background. This is not a rendered science video.
    cmd = ["ffmpeg", "-y"]
    if video.is_file():
        cmd += ["-stream_loop", "-1", "-i", str(video)]
    else:
        cmd += ["-f", "lavfi", "-i", "color=c=0x111827:s=1920x1080:r=30"]
    cmd += ["-i", str(audio)]
    if music.is_file():
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    if args.subtitles:
        cmd += ["-vf", f"subtitles={srt.as_posix()}:force_style='FontSize=20,Alignment=2,MarginV=45,Outline=2'"]
    if music.is_file():
        cmd += ["-filter_complex", "[1:a]volume=1.0[voice];[2:a]volume=0.10[bg];[voice][bg]amix=inputs=2:duration=first:dropout_transition=0[a]", "-map", "0:v:0", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v:0", "-map", "1:a:0"]
    cmd += ["-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / "final.mp4")]
    subprocess.run(cmd, check=True)
    print("Files ready in output/: narration.mp3, subtitles.srt, final.mp4")


if __name__ == "__main__":
    main()
