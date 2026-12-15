"""Render cảnh EDIT (VSE) ra MP4 H.264 + AAC.  python render_final.py [OUT.mp4]

Yêu cầu: đã render đủ 1800 khung hình vào render/world/ (render.py) và đã chạy build_edit.py.
Sau khi render, nếu có ffmpeg: giữ nguyên luồng H.264, mã hoá lại âm thanh AAC trực tiếp từ
mix_final.wav và cắt đúng 60,000 s (AAC của Blender dư ~10 ms do đệm khung AAC).
"""
import os, shutil, subprocess, sys, time
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT / "chilang_1427.blend"), load_ui=False)
sc = bpy.data.scenes["EDIT"]
bpy.context.window.scene = sc          # animation của dải VSE chỉ được tính trên cảnh đang hoạt động
if len(sys.argv) > 1:
    sc.render.filepath = sys.argv[1]
missing = [f for f in range(1, 1801) if not (ROOT / "render" / "world" / f"{f:04d}.png").exists()]
if missing:
    sys.exit(f"Thiếu {len(missing)} khung hình, ví dụ {missing[:5]}")
t = time.time()
bpy.ops.render.render(animation=True)
out = Path(bpy.path.abspath(sc.render.filepath))
print("MP4:", out, f"{time.time() - t:.0f}s")

if shutil.which("ffmpeg"):
    tmp = out.with_name(out.stem + ".tmp.mp4")
    wav = ROOT / "assets" / "audio" / "mix_final.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-i", str(wav),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
                    "-t", "60", "-movflags", "+faststart", str(tmp)], check=True)
    os.replace(tmp, out)
    print("Đã cắt đúng 60,000 s:", out)
