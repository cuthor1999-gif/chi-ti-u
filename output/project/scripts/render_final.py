"""Render cảnh EDIT (VSE) ra MP4 H.264 + AAC.  python render_final.py [OUT.mp4]

Yêu cầu: đã render đủ 1800 khung hình vào render/world/ (render.py) và đã chạy build_edit.py.
"""
import sys, time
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
print("MP4:", bpy.path.abspath(sc.render.filepath), f"{time.time() - t:.0f}s")
