"""Thêm cảnh EDIT (VSE) vào chilang_1427.blend: ghép khung hình render, lớp phủ điện ảnh,
chữ tiếng Việt (hook, tiêu đề chương, phụ đề, thẻ kết) và âm thanh; xuất MP4 H.264.

Chạy:  python build_edit.py [FRAMES_DIR]
"""
import os, sys
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
BLEND = Path(os.environ.get("CHILANG_BLEND", ROOT / "chilang_1427.blend"))
FRAMES = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "render" / "world"
FONTS = ROOT / "assets" / "fonts"; TEX = ROOT / "assets" / "textures"
AUDIO = ROOT / "assets" / "audio" / "mix_final.wav"
OUT = Path(os.environ.get("CHILANG_OUT", ROOT.parent / "TRAN_CHI_LANG_1427.mp4"))
NF = 1800

bpy.ops.wm.open_mainfile(filepath=str(BLEND), load_ui=False)
if "EDIT" in bpy.data.scenes:
    bpy.data.scenes.remove(bpy.data.scenes["EDIT"])
sc = bpy.data.scenes.new("EDIT")
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.render.fps = 30; sc.frame_start = 1; sc.frame_end = NF
try:
    sc.view_settings.view_transform = "Standard"
except Exception:
    pass
se = sc.sequence_editor_create()
F = {k: bpy.data.fonts.load(str(FONTS / v), check_existing=True) for k, v in {
    "black": "BeVietnamPro-Black.ttf", "xbold": "BeVietnamPro-ExtraBold.ttf", "semi": "BeVietnamPro-SemiBold.ttf",
    "serif": "PlayfairDisplay-Black.ttf", "serifb": "PlayfairDisplay-Bold.ttf"}.items()}

def rel(p):
    try:
        return bpy.path.relpath(str(p))
    except Exception:
        return str(p)

# ------------------------------------------------------------- khung hình chính
first = FRAMES / "0001.png"
st = se.strips.new_image("WORLD", rel(first), 1, 1, fit_method="FIT")
for f in range(2, NF + 1):
    st.elements.append(f"{f:04d}.png")
st.frame_final_duration = NF
st.color_saturation = 1.12
cb = st.modifiers.new("Grade", "COLOR_BALANCE")
try:
    cb.color_balance.lift = (0.98, 0.99, 1.03); cb.color_balance.gamma = (1.0, 0.99, 0.96); cb.color_balance.gain = (1.06, 1.0, 0.92)
except Exception as ex:
    print("color balance:", ex)
bc = st.modifiers.new("Contrast", "BRIGHT_CONTRAST"); bc.contrast = 14.0; bc.bright = -2.0

def still(name, file, ch, blend, alpha):
    s = se.strips.new_image(name, rel(TEX / file), ch, 1, fit_method="FIT")
    s.frame_final_duration = NF; s.blend_type = blend; s.blend_alpha = alpha
    return s
still("VIGNETTE", "ov_vignette.png", 2, "MULTIPLY", 1.0)
lk = still("LIGHT", "ov_light.png", 3, "SCREEN", 0.28)
for f, a in ((1, 0.22), (300, 0.32), (600, 0.24), (900, 0.30), (1200, 0.22), (1500, 0.34), (1800, 0.26)):
    lk.blend_alpha = a; lk.keyframe_insert("blend_alpha", frame=f)

def key(s, prop, pairs):
    for f, v in pairs:
        setattr(s, prop, v); s.keyframe_insert(prop, frame=f)

def color_strip(name, ch, f0, f1, rgb, blend="ALPHA_OVER", alpha=1.0, box=None):
    s = se.strips.new_effect(name, "COLOR", ch, f0, length=f1 - f0)
    s.color = rgb; s.blend_type = blend; s.blend_alpha = alpha
    if box:  # (cx, cy, w, h) theo pixel
        cx, cy, w, h = box
        s.transform.scale_x = w / 1920; s.transform.scale_y = h / 1080
        s.transform.offset_x = cx - 960; s.transform.offset_y = cy - 540
    return s

# chớp sáng ở các điểm nhấn
for i, (f, a) in enumerate(((86, 0.55), (1212, 0.35), (1328, 0.45), (1717, 0.25))):
    s = color_strip(f"FLASH{i}", 4, f, f + 9, (1.0, 0.93, 0.78), "ADD", a)
    key(s, "blend_alpha", [(f, a), (f + 8, 0.0)])

def text(name, txt, f0, f1, x, y, size, font, color, ch, anchor=("CENTER", "CENTER"), outline=0.0, shadow=True,
         fin=7, fout=7, alpha=1.0, wrap=0.0):
    s = se.strips.new_effect(name, "TEXT", ch, f0, length=f1 - f0)
    s.text = txt; s.font = F[font]; s.font_size = size; s.color = color + (1.0,)
    s.location = (x, y); s.anchor_x, s.anchor_y = anchor; s.alignment_x = anchor[0] if anchor[0] != "CENTER" else "CENTER"
    s.blend_type = "ALPHA_OVER"
    s.use_shadow = shadow
    if shadow:
        s.shadow_color = (0.0, 0.0, 0.0, 0.75); s.shadow_offset = 0.05; s.shadow_blur = 0.35
    if outline > 0:
        s.use_outline = True; s.outline_color = (0.06, 0.03, 0.01, 0.9); s.outline_width = outline
    if wrap: s.wrap_width = wrap
    key(s, "blend_alpha", [(f0, 0.0), (f0 + fin, alpha), (f1 - fout, alpha), (f1, 0.0)])
    return s

# ------------------------------------------------------------- HOOK (0–5 s)
def band_strip(name, ch, f0, f1, dy=0.0):
    s = se.strips.new_image(name, rel(TEX / "ov_band.png"), ch, f0, fit_method="FIT")
    s.frame_final_duration = f1 - f0; s.blend_type = "ALPHA_OVER"; s.transform.offset_y = dy
    return s
band = band_strip("HOOK_BAND", 5, 84, 151)
key(band, "blend_alpha", [(84, 0.0), (88, 0.92), (144, 0.92), (151, 0.0)])
h1 = text("HOOK_1", "LAM SƠN BÁ ĐẠO", 86, 151, 0.5, 0.575, 150, "black", (1.0, 0.96, 0.88), 6, outline=0.12, fin=2, fout=6)
key(h1, "font_size", [(86, 330), (89, 138), (92, 158), (95, 150), (150, 162)])
h2 = text("HOOK_2", "ĐẾN MỨC NÀO?", 90, 151, 0.5, 0.405, 128, "black", (1.0, 0.76, 0.22), 7, outline=0.12, fin=2, fout=6)
key(h2, "font_size", [(90, 300), (93, 118), (96, 136), (99, 128), (150, 138)])
for s_, y0 in ((h1, 0.575), (h2, 0.405)):
    pairs = []
    for f in range(86, 104):
        amp = 0.006 * max(0, 1 - (f - 86) / 18)
        pairs.append((f, (0.5 + amp * ((f * 7919) % 13 - 6) / 6, y0 + amp * ((f * 104729) % 11 - 5) / 5)))
    pairs.append((104, (0.5, y0)))
    key(s_, "location", pairs)
gl = color_strip("HOOK_LINE", 8, 92, 151, (1.0, 0.76, 0.22), "ALPHA_OVER", 1.0, box=(960, 540 - 15, 560, 3))
key(gl, "blend_alpha", [(92, 0), (96, 1), (144, 1), (151, 0)])

# ------------------------------------------------------------- TIÊU ĐỀ CHƯƠNG
CHAPTERS = [("BỐI CẢNH", "NĂM 1427", 165, 300), ("ĐỊA HÌNH", "ẢI CHI LĂNG", 462, 600), ("THẾ TRẬN", "MAI PHỤC LAM SƠN", 822, 965),
            ("TRẬN ĐÁNH", "QUÂN MINH TAN VỠ", 1214, 1350), ("KẾT CỤC", "MỞ ĐƯỜNG XƯƠNG GIANG", 1508, 1650)]
for i, (kick, title, f0, f1) in enumerate(CHAPTERS):
    k = text(f"CH{i}_K", kick, f0, f1, 0.058, 0.905, 34, "xbold", (0.98, 0.76, 0.30), 9, anchor=("LEFT", "CENTER"), outline=0.06, fin=8, fout=10)
    t = text(f"CH{i}_T", title, f0 + 3, f1, 0.056, 0.835, 84 if len(title) < 14 else 70, "serif", (1.0, 0.96, 0.88), 10,
             anchor=("LEFT", "CENTER"), outline=0.08, fin=8, fout=10)
    key(k, "location", [(f0, (0.040, 0.905)), (f0 + 10, (0.058, 0.905))])
    key(t, "location", [(f0 + 3, (0.036, 0.835)), (f0 + 14, (0.056, 0.835))])
    ln = color_strip(f"CH{i}_L", 11, f0 + 4, f1, (0.98, 0.76, 0.30), "ALPHA_OVER", 1.0, box=(112 + 110, 1080 * 0.872, 220, 4))
    key(ln, "blend_alpha", [(f0 + 4, 0), (f0 + 12, 1), (f1 - 10, 1), (f1, 0)])
    key(ln.transform, "scale_x", [(f0 + 4, 0.0), (f0 + 16, 220 / 1920)])

# ------------------------------------------------------------- PHỤ ĐỀ (khớp giọng đọc)
SUBS = [
    (0.45, 2.75, "Ngày xưa, quân Lam Sơn bá đạo như thế nào?"),
    (5.55, 7.25, "Năm 1427,"),
    (7.35, 9.55, "quân Minh tiến vào Đại Việt,"),
    (9.55, 12.10, "nhằm giải cứu lực lượng đang bị vây hãm tại Đông Quan."),
    (15.55, 17.55, "Nhưng trước mắt chúng là ải Chi Lăng,"),
    (17.60, 20.60, "vùng núi hiểm trở, với những thung lũng và lối đi hẹp."),
    (27.65, 29.70, "Nghĩa quân Lam Sơn tận dụng địa hình,"),
    (29.75, 33.00, "tổ chức thế trận mai phục, và chờ đợi thời cơ phản công."),
    (40.55, 42.00, "Quân Minh lọt vào thế trận,"),
    (42.00, 43.80, "đội quân tiên phong bị đánh tan."),
    (43.85, 45.45, "Tướng Liễu Thăng tử trận,"),
    (45.45, 47.40, "khiến quân Minh rơi vào thế bất lợi."),
    (50.55, 53.80, "Chiến thắng Chi Lăng mở đường cho thắng lợi tại Xương Giang,"),
    (53.85, 57.00, "góp phần quyết định kết thúc cuộc chiến tranh giải phóng dân tộc."),
]
for i, (t0, t1, txt) in enumerate(SUBS):
    f0 = int(round(t0 * 30)) + 1; f1 = int(round(t1 * 30)) + 1
    s = text(f"SUB{i:02d}", txt, f0, f1, 0.5, 0.085, 46, "semi", (1.0, 1.0, 1.0), 12 + (i % 2), outline=0.18, fin=3, fout=3)

# ------------------------------------------------------------- THẺ KẾT
eb = band_strip("END_BAND", 14, 1712, NF + 1, dy=45)
key(eb, "blend_alpha", [(1712, 0.0), (1726, 0.95)])
text("END_K", "CHIẾN THẮNG", 1714, NF + 1, 0.5, 0.665, 44, "xbold", (0.98, 0.76, 0.30), 15, outline=0.08, fin=10, fout=1)
e2 = text("END_T", "CHI LĂNG – XƯƠNG GIANG", 1717, NF + 1, 0.5, 0.545, 112, "serif", (1.0, 0.96, 0.88), 16, outline=0.1, fin=10, fout=1)
key(e2, "font_size", [(1717, 128), (1730, 112), (1800, 116)])
text("END_Y", "1427", 1724, NF + 1, 0.5, 0.415, 76, "black", (0.98, 0.76, 0.30), 17, outline=0.1, fin=10, fout=1)
el = color_strip("END_LINE", 18, 1720, NF + 1, (0.98, 0.76, 0.30), "ALPHA_OVER", 1.0, box=(960, 1080 * 0.478, 600, 4))
key(el.transform, "scale_x", [(1720, 0.0), (1736, 600 / 1920)])
fo = color_strip("FADE_OUT", 19, 1784, NF + 1, (0.0, 0.0, 0.0), "ALPHA_OVER", 0.0)
key(fo, "blend_alpha", [(1784, 0.0), (1800, 0.55)])
fi = color_strip("FADE_IN", 19, 1, 6, (0.0, 0.0, 0.0), "ALPHA_OVER", 1.0)
key(fi, "blend_alpha", [(1, 1.0), (5, 0.0)])

# ------------------------------------------------------------- âm thanh
snd = se.strips.new_sound("MIX", rel(AUDIO), 20, 1)

# ------------------------------------------------------------- xuất phim
if bpy.context.window is not None:   # cảnh EDIT là cảnh hoạt động khi render phim
    bpy.context.window.scene = sc
r = sc.render
r.image_settings.media_type = "VIDEO"
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"; r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "HIGH"; r.ffmpeg.ffmpeg_preset = "GOOD"
r.ffmpeg.gopsize = 30
r.ffmpeg.audio_codec = "AAC"; r.ffmpeg.audio_bitrate = 256; r.ffmpeg.audio_mixrate = 48000; r.ffmpeg.audio_channels = "STEREO"
r.use_sequencer = True; r.use_compositing = False
r.filepath = rel(OUT)
bpy.context.window_manager  # noqa
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True, relative_remap=True)
print("EDIT scene saved; output ->", OUT)
