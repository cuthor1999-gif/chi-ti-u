#!/bin/bash
# Render video 3D "dong co 2 ky" tren macOS (GPU Metal), tao nhac va ghep MP4 — chi can cai Blender (4.2 tro len).
#   bash render_mac.sh                          # mac dinh: 1080x1920, 16 mau/diem anh
#   RES=540x960 SPP=8 bash render_mac.sh        # ban xem thu nhanh (~1/6 thoi gian)
#   RES=720x1280 SPP=12 bash render_mac.sh      # cho may yeu
# Dung giua chung (Ctrl+C) roi chay lai cung lenh: tu render tiep cac khung con thieu.
set -eo pipefail
cd "$(dirname "$0")"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER" ]; then
  echo "Chua thay Blender tai $BLENDER"
  echo "Tai Blender (mien phi) o https://www.blender.org/download/ , keo vao Applications, mo 1 lan roi chay lai."
  exit 1
fi
RES="${RES:-1080x1920}"
SPP="${SPP:-16}"
NF=600
FRAMES="frames_${RES}_${SPP}"
OUT="dong_co_2_ky_${RES}.mp4"
mkdir -p "$FRAMES"
echo "== 1/3 Render $NF khung ($RES, $SPP mau) vao $FRAMES — lan dau Blender can vai phut de bien dich nhan GPU"
"$BLENDER" -b --factory-startup --python twostroke.py -- --out "$FRAMES" --res "$RES" --spp "$SPP" --mb 1 \
  --device auto 2>&1 | tee render_log.txt | grep --line-buffered -E "^(frame|device|scene)|Traceback|^[A-Za-z]*Error:" || true
N=$(ls "$FRAMES"/f_*.png 2>/dev/null | wc -l | tr -d ' ')
if [ "$N" -lt "$NF" ]; then
  echo "Moi co $N/$NF khung (xem render_log.txt). Chay lai lenh de render tiep."
  exit 1
fi
echo "== 2/3 Tao nhac"
"$BLENDER" -b --factory-startup --python music_2t.py -- music_2t.wav 2>&1 | grep -E "wrote|Traceback|^[A-Za-z]*Error:" || true
echo "== 3/3 Ghep MP4"
"$BLENDER" -b --factory-startup --python assemble.py -- "$FRAMES" music_2t.wav "$OUT" 2>&1 \
  | grep -E "da ghep|Traceback|^[A-Za-z]*Error:" || true
if [ -f "$OUT" ]; then
  echo "Xong: $(pwd)/$OUT"
  open -R "$OUT" 2>/dev/null || true
fi
