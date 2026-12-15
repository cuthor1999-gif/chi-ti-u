"""Sinh texture phụ: atlas cờ (Lam Sơn / Minh / cờ soái), hạt khói bụi, lớp phủ điện ảnh (vignette, ánh sáng)."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter
from geo import ROOT

TEX = ROOT / "assets" / "textures"; TEX.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(3)

def flag_atlas():
    W, H = 1536, 512
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # dải màu cột cờ (gỗ) ở đáy
    d.rectangle([0, int(H * 0.82), W, H], fill=(70, 45, 25, 255))
    specs = [  # (nền, viền, biểu tượng)
        ((176, 26, 18), (232, 182, 60), (240, 196, 80)),    # Lam Sơn: đỏ son, viền vàng
        ((24, 38, 74), (200, 205, 215), (225, 228, 235)),   # Minh: xanh đen, viền bạc
        ((18, 28, 56), (220, 180, 70), (235, 235, 240)),    # cờ soái Minh
    ]
    for k, (bg, br, em) in enumerate(specs):
        x0 = k * 512; top, bot = 0, int(H * 0.8)
        fw = 512; fh = bot - top
        poly = [(x0, top), (x0 + fw * 0.86, top), (x0 + fw, top + fh * 0.5) if k == 0 else (x0 + fw, top),
                (x0 + fw * 0.86, bot) if k == 0 else (x0 + fw, bot), (x0, bot)]
        if k == 0:  # đuôi nheo
            poly = [(x0, top), (x0 + fw, top), (x0 + fw * 0.8, top + fh * 0.5), (x0 + fw, bot), (x0, bot)]
        d.polygon(poly, fill=br + (255,))
        inset = 22
        ip = [(x0 + inset, top + inset), (x0 + fw - inset * 2.6, top + inset), (x0 + fw * 0.8 - inset * 1.6, top + fh * 0.5),
              (x0 + fw - inset * 2.6, bot - inset), (x0 + inset, bot - inset)] if k == 0 else \
             [(x0 + inset, top + inset), (x0 + fw - inset, top + inset), (x0 + fw - inset, bot - inset), (x0 + inset, bot - inset)]
        d.polygon(ip, fill=bg + (255,))
        cx, cy, r = x0 + fw * 0.38, top + fh * 0.5, fh * 0.22
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=em + (255,), width=16)
        if k == 0:
            # hoạ tiết ngọn lửa/sao vàng cách điệu
            pts = []
            for i in range(10):
                a = -math.pi / 2 + i * math.pi / 5; rr = r * (0.75 if i % 2 == 0 else 0.32)
                pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
            d.polygon(pts, fill=em + (255,))
        else:
            d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=em + (255,))
        # vải: vân sợi
    arr = np.asarray(im).astype(np.float32)
    n = gaussian_filter(rng.standard_normal((H, W)), 1.5)[..., None] * 10
    arr[..., :3] = np.clip(arr[..., :3] + n, 0, 255)
    Image.fromarray(arr.astype(np.uint8)).save(TEX / "flag_atlas.png")

def puff():
    S = 256
    y, x = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    r = np.hypot(x, y)
    n = sum(gaussian_filter(rng.standard_normal((S, S)), s) * w for s, w in ((3, 0.5), (8, 1.0), (18, 1.4)))
    n = (n - n.min()) / (n.max() - n.min())
    a = np.clip(1 - r, 0, 1) ** 1.6 * (0.35 + 0.9 * n)
    a = np.clip(a / a.max(), 0, 1)
    rgba = np.zeros((S, S, 4), np.uint8); rgba[..., :3] = 255; rgba[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(rgba).save(TEX / "puff.png")

def overlays():
    W, H = 1920, 1080
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (x - W / 2) / (W / 2); ny = (y - H / 2) / (H / 2)
    r = np.sqrt(nx ** 2 * 0.85 + ny ** 2 * 1.15)
    v = 1 - 0.62 * np.clip((r - 0.55) / 0.85, 0, 1) ** 1.5
    vig = np.stack([v * 255, v * 248, v * 240], -1)
    Image.fromarray(vig.astype(np.uint8)).save(TEX / "ov_vignette.png")
    # ánh sáng điện ảnh từ góc trên trái (screen/add)
    d = np.hypot((x + 200) / W, (y + 150) / H * 0.75)
    g = np.clip(1 - d / 1.05, 0, 1) ** 2.2
    beams = np.zeros_like(g)
    ang = np.arctan2(y + 150, x + 200)
    for k, (a0, w) in enumerate([(0.42, 0.035), (0.58, 0.05), (0.72, 0.03), (0.9, 0.045)]):
        beams += np.exp(-((ang - a0) / w) ** 2) * (0.5 + 0.5 * k % 2)
    light = np.clip(g * 0.75 + beams * g * 0.35, 0, 1)
    rgb = np.stack([light * 255, light * 190, light * 110], -1)
    Image.fromarray(rgb.astype(np.uint8)).save(TEX / "ov_light.png")
    # dải nền tối mềm cho chữ lớn (hook, thẻ kết): RGBA, mờ dần lên/xuống và ra hai bên
    yy = (np.arange(H)[:, None] - H / 2) / (H * 0.25)
    xx = (np.arange(W)[None, :] - W / 2) / (W * 0.62)
    a = np.exp(-np.abs(yy) ** 3.2) * np.clip(1.15 - xx ** 6, 0, 1)
    band = np.zeros((H, W, 4)); band[..., 0] = 16; band[..., 1] = 11; band[..., 2] = 6
    band[..., 3] = np.clip(a, 0, 1) * 255
    Image.fromarray(band.astype(np.uint8), "RGBA").save(TEX / "ov_band.png")

if __name__ == "__main__":
    flag_atlas(); puff(); overlays(); print("ok")
