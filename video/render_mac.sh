#!/bin/bash
# Render video 3D dong co A380 tren macOS (GPU Metal), tao nhac va ghep MP4 — chi can cai Blender.
#   bash render_mac.sh                         # mac dinh: 1080x1920, 12 mau/diem anh
#   RES=720x1280 SPP=8 bash render_mac.sh      # nhanh hon cho may yeu
# Dung giua chung (Ctrl+C) roi chay lai: tu tiep tuc tu khung con thieu.
set -eo pipefail
cd "$(dirname "$0")"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER" ]; then
  echo "Chua thay Blender tai $BLENDER"
  echo "Tai Blender (mien phi) o https://www.blender.org/download/ , keo vao Applications, mo 1 lan roi chay lai."
  exit 1
fi
RES="${RES:-1080x1920}"
SPP="${SPP:-12}"
FRAMES="frames_$RES"
mkdir -p "$FRAMES"
echo "== 1/3 Render 750 khung ($RES, $SPP mau) vao $FRAMES — lan dau Blender can vai phut de bien dich nhan GPU"
"$BLENDER" -b --factory-startup --python engine3d.py -- --out "$FRAMES" --res "$RES" --spp "$SPP" --mb 1 \
  --device auto 2>&1 | tee render_log.txt | grep --line-buffered -E "^(frame|device|scene)|Traceback|^[A-Za-z]*Error:" || true
N=$(ls "$FRAMES"/f_*.png 2>/dev/null | wc -l | tr -d ' ')
if [ "$N" -lt 750 ]; then
  echo "Moi co $N/750 khung (xem render_log.txt). Chay lai lenh de render tiep."
  exit 1
fi
echo "== 2/3 Tao nhac"
"$BLENDER" -b --factory-startup --python music_v2.py -- music_v2.wav 2>&1 | grep -E "wrote|Traceback|^[A-Za-z]*Error:" || true
echo "== 3/3 Ghep MP4"
"$BLENDER" -b --factory-startup --python assemble_v2.py -- "$FRAMES" music_v2.wav a380_engine_3d.mp4 2>&1 \
  | grep -E "da ghep|Traceback|^[A-Za-z]*Error:" || true
if [ -f a380_engine_3d.mp4 ]; then
  echo "Xong: $(pwd)/a380_engine_3d.mp4"
  open -R a380_engine_3d.mp4 2>/dev/null || true
fi
