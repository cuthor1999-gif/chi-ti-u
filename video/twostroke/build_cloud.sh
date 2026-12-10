#!/usr/bin/env bash
# Render video "dong co 2 ky" tren may Linux chi co CPU (vd. cloud): bpy trong virtualenv + nhac + ghep bang ffmpeg.
# Can: python3, ffmpeg. Lan dau tao virtualenv va cai bpy (Blender lam thu vien Python).
#   bash build_cloud.sh                        # 720x1280 -> phong len 1080x1920
#   RES=1080x1920 SPP=16 bash build_cloud.sh   # net hon, cham hon nhieu
# Chay lai se bo qua khung da co.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${WORK:-$HERE/build}"
RES="${RES:-720x1280}"
SPP="${SPP:-8}"
export VSTEP="${VSTEP:-2}"             # buoc khoi khi x2: nhanh hon ~25% o canh can, hinh nhu nhau
JOBS="${JOBS:-2}"                      # so tien trinh Blender chay song song (moi tien trinh dung NPROC/JOBS luong)
FR="$WORK/frames_${RES}_${SPP}"
mkdir -p "$FR"

if [ ! -x "$WORK/venv/bin/python" ]; then
  python3 -m venv "$WORK/venv"
  "$WORK/venv/bin/pip" install -q bpy numpy
fi
PY="$WORK/venv/bin/python"
NT=$(( $(nproc) / JOBS )); [ "$NT" -lt 1 ] && NT=1

# 1) 600 khung (chia JOBS phan chay song song de tan dung thoi gian dong bo canh / khu nhieu / ghi PNG)
pids=()
for k in $(seq 0 $((JOBS - 1))); do
  "$PY" "$HERE/twostroke.py" --out "$FR" --res "$RES" --spp "$SPP" --mb 1 --part "$k/$JOBS" --threads "$NT" \
    > "$WORK/render_$k.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
N=$(ls "$FR"/f_*.png | wc -l)
[ "$N" -ge 600 ] || { echo "moi co $N/600 khung, xem $WORK/render_*.log"; exit 1; }

# 2) nhac 20 s
"$PY" "$HERE/music_2t.py" -- "$WORK/music_2t.wav"

# 3) ghep: phong len 1080x1920, H.264 + AAC (mo duoc tren iPhone/Mac)
ffmpeg -y -loglevel error -framerate 30 -i "$FR/f_%04d.png" -i "$WORK/music_2t.wav" \
  -vf "scale=1080:1920:flags=lanczos:out_color_matrix=bt709,unsharp=5:5:0.45:5:5:0.0,format=yuv420p" \
  -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.1 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$HERE/dong_co_2_ky.mp4"
echo "xong: $HERE/dong_co_2_ky.mp4"
