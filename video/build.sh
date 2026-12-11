#!/usr/bin/env bash
# Dựng lại video: hình (Chromium + canvas) → tiếng (numpy/scipy) → ghép (ffmpeg).
#   ./build.sh             -> bản có lời thuyết minh: out/dong-co-2-ky_9x16_thuyet-minh.mp4
#   ./build.sh --no-voice  -> bản gốc chỉ có nhạc:   out/dong-co-2-ky_9x16.mp4
# Giọng tự thu: VOICE_DIR=thư_mục ./build.sh  (mỗi câu một file, tên = id câu trong src/narration.py)
# Cần: node + playwright (chromium), python3 + numpy + scipy, ffmpeg, espeak-ng (giọng đọc offline).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out build
if [[ "${1:-}" == "--no-voice" ]]; then
  node src/render.cjs
  python3 src/audio.py build/timeline.json build/audio.wav
  python3 src/mux.py build/video_noaudio.mp4 build/audio.wav out/dong-co-2-ky_9x16.mp4
  exit 0
fi
node src/render.cjs --timeline-only --timeline build/timeline_anim.json
python3 src/narration.py build/timeline_anim.json ${VOICE_DIR:+--files "$VOICE_DIR"}
node src/render.cjs --timing build/timing.json --timeline build/timeline_vo.json --video build/video_vo_noaudio.mp4
python3 src/audio.py build/timeline_vo.json build/audio_vo.wav build/voice.wav
python3 src/mux.py build/video_vo_noaudio.mp4 build/audio_vo.wav out/dong-co-2-ky_9x16_thuyet-minh.mp4
