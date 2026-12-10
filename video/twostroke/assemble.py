"""Ghep khung hinh PNG + nhac WAV thanh MP4 (H.264 + AAC, 30 fps) bang chinh Blender — khong can ffmpeg.

  blender -b --factory-startup --python assemble.py -- <thu_muc_khung> <nhac.wav> <ra.mp4>
"""
import glob
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
frames_dir, wav, out = (os.path.abspath(a) for a in argv[:3])
files = sorted(glob.glob(os.path.join(frames_dir, "f_*.png")))
if not files:
    sys.exit("khong thay khung hinh f_*.png trong " + frames_dir)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
# kich thuoc video = kich thuoc khung da render (dat truoc khi them anh de 'FIT' dung ty le)
w, h = bpy.data.images.load(files[0]).size[:]
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = int(w), int(h), 100
se = sc.sequence_editor_create()
strips = se.strips if hasattr(se, "strips") else se.sequences
try:
    img = strips.new_image(name="frames", filepath=files[0], channel=1, frame_start=1, fit_method='FIT')
except TypeError:
    img = strips.new_image(name="frames", filepath=files[0], channel=1, frame_start=1)
for f in files[1:]:
    img.elements.append(os.path.basename(f))
strips.new_sound(name="music", filepath=wav, channel=2, frame_start=1)

sc.frame_start, sc.frame_end = 1, len(files)
sc.render.fps, sc.render.fps_base = 30, 1.0
sc.view_settings.view_transform = 'Standard'   # khung PNG da qua AgX, khong ap them lan nua
sc.view_settings.look = 'None'
r = sc.render
if hasattr(r.image_settings, "media_type"):      # Blender 5.x
    r.image_settings.media_type = 'VIDEO'
r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format = 'MPEG4'
r.ffmpeg.codec = 'H264'
r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
r.ffmpeg.ffmpeg_preset = 'GOOD'
r.ffmpeg.gopsize = 30
r.ffmpeg.audio_codec = 'AAC'
r.ffmpeg.audio_bitrate = 192
r.ffmpeg.audio_channels = 'STEREO'
r.ffmpeg.audio_mixrate = 44100
r.use_file_extension = False
r.filepath = out
bpy.ops.render.render(animation=True)
print("da ghep xong:", out, f"({len(files)} khung, {w}x{h})", flush=True)
