"""Tải dữ liệu: DEM (AWS Terrain Tiles, terrarium), sông (Natural Earth), biên giới, font tiếng Việt."""
import math, pathlib, io, requests, numpy as np
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "assets" / "data"; FONTS = ROOT / "assets" / "fonts"
DATA.mkdir(parents=True, exist_ok=True); FONTS.mkdir(parents=True, exist_ok=True)

def deg2tile(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y

def mosaic(lat0, lat1, lon0, lon1, z, name):
    x0, y1 = deg2tile(lat0, lon0, z); x1, y0 = deg2tile(lat1, lon1, z)
    tx0, tx1, ty0, ty1 = int(x0), int(x1), int(y0), int(y1)
    W = (tx1 - tx0 + 1) * 256; H = (ty1 - ty0 + 1) * 256
    big = np.zeros((H, W), np.float32)
    s = requests.Session()
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{tx}/{ty}.png"
            im = np.asarray(Image.open(io.BytesIO(s.get(url, timeout=60).content)).convert("RGB")).astype(np.float32)
            e = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768
            big[(ty-ty0)*256:(ty-ty0+1)*256, (tx-tx0)*256:(tx-tx0+1)*256] = e
    np.savez_compressed(DATA / f"dem_{name}.npz", elev=big, z=z, tx0=tx0, ty0=ty0)
    print(name, big.shape, big.min(), big.max())

mosaic(20.55, 22.35, 105.35, 107.25, 10, "region")   # vùng Bắc Bộ: Đông Quan → Nam Quan
mosaic(21.40, 22.05, 106.25, 106.85, 13, "detail")   # vùng Chi Lăng – Lạng Sơn chi tiết

ne = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
for f in ["ne_10m_rivers_lake_centerlines.geojson", "ne_10m_admin_0_boundary_lines_land.geojson", "ne_10m_coastline.geojson"]:
    p = DATA / f
    if not p.exists(): p.write_bytes(requests.get(ne + f, timeout=120).content)
gf = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
for f in ["bevietnampro/BeVietnamPro-Black.ttf", "bevietnampro/BeVietnamPro-ExtraBold.ttf", "bevietnampro/BeVietnamPro-SemiBold.ttf",
          "bevietnampro/BeVietnamPro-Medium.ttf", "bevietnampro/OFL.txt",
          "playfairdisplay/PlayfairDisplay[wght].ttf", "playfairdisplay/OFL.txt"]:
    p = FONTS / f.split("/")[-1].replace("OFL.txt", f.split("/")[0] + "_OFL.txt")
    if not p.exists(): p.write_bytes(requests.get(gf + f, timeout=120).content)
print("ok")
