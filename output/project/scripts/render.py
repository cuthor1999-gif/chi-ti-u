"""Render khung hình cảnh WORLD.  python render.py START END [STEP] [RES%] [OUTDIR]
Có thể chạy nhiều tiến trình cùng lúc (mỗi khung được \"giữ chỗ\" bằng file .lock); mỗi tiến trình ~3 GB RAM."""
import os, sys, time
from pathlib import Path
import bpy
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
a = [x for x in sys.argv[1:]]
start, end = int(a[0]), int(a[1])
step = int(a[2]) if len(a) > 2 else 1
res = int(a[3]) if len(a) > 3 else 100
outdir = Path(a[4]) if len(a) > 4 else ROOT / "render" / "world"
outdir.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(ROOT / "chilang_1427.blend"), load_ui=False)
import chilang_runtime as RTm
RTm._RT = None
RTm.register()
sc = bpy.data.scenes["WORLD"]
bpy.context.window_manager  # noqa
sc.render.resolution_percentage = res
t0 = time.time(); n = 0
for f in range(start, end + 1, step):
    out = outdir / f"{f:04d}.png"
    if out.exists() and out.stat().st_size > 1000:
        continue
    lock = out.with_suffix(".lock")          # cho phép nhiều tiến trình render song song
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        continue
    try:
        t = time.time()
        sc.frame_set(f)
        sc.render.filepath = str(out)
        bpy.ops.render.render(write_still=True, scene=sc.name)
        n += 1
        print(f"FRAME {f} {time.time()-t:.2f}s", flush=True)
    finally:
        lock.unlink(missing_ok=True)
print("DONE", n, "frames", f"{time.time()-t0:.1f}s")
