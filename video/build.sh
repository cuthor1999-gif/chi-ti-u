#!/usr/bin/env bash
# Dựng lại toàn bộ video: hình (Chromium + canvas) → tiếng (numpy/scipy) → ghép (ffmpeg).
# Cần: node + playwright (chromium), python3 + numpy + scipy, ffmpeg.
set -euo pipefail
cd "$(dirname "$0")"
node src/render.cjs
python3 src/audio.py build/timeline.json build/audio.wav
mkdir -p out
python3 src/mux.py build/video_noaudio.mp4 build/audio.wav out/dong-co-2-ky_9x16.mp4
