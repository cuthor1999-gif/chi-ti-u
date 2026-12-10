#!/usr/bin/env bash
# Dung lai video 3D (ban 2): render khung hinh bang Blender (bpy) + nhac tong hop + ghep bang ffmpeg.
# Can: python3, ffmpeg. Lan dau se tao virtualenv va cai bpy (Blender lam thu vien Python).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${WORK:-$HERE/build_v2}"
mkdir -p "$WORK/frames"

if [ ! -x "$WORK/venv/bin/python" ]; then
  python3 -m venv "$WORK/venv"
  "$WORK/venv/bin/pip" install -q bpy numpy
fi

# 1) 750 khung hinh 720x1280 (Cycles CPU, ~1-2 gio voi 4 nhan). Chay lai se bo qua khung da co.
"$WORK/venv/bin/python" "$HERE/engine3d.py" --out "$WORK/frames" --res 720x1280 --spp 8 --mb 1

# 2) nhac nen 25s
"$WORK/venv/bin/python" "$HERE/music_v2.py" "$WORK/music_v2.wav"

# 3) ghep: phong to len 1080x1920, H.264 + AAC (mo duoc tren iPhone/Mac)
ffmpeg -y -loglevel error -framerate 30 -i "$WORK/frames/f_%04d.png" -i "$WORK/music_v2.wav" \
  -vf "scale=1080:1920:flags=lanczos:out_color_matrix=bt709,unsharp=5:5:0.5:5:5:0.0,format=yuv420p" \
  -c:v libx264 -preset slow -crf 17 -profile:v high -level 4.1 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$HERE/a380_engine_3d.mp4"
echo "xong: $HERE/a380_engine_3d.mp4"
