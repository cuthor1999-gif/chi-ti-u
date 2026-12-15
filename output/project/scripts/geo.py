"""Hệ toạ độ chung cho dự án Trận Chi Lăng 1427.

1 đơn vị Blender = 1 km. Gốc toạ độ đặt tại ải Chi Lăng (21.60°N, 106.53°E).
Trục X hướng Đông, trục Y hướng Bắc, Z = độ cao (km) x hệ số phóng đại VE.
"""
import math, pathlib
import numpy as np
from scipy.ndimage import map_coordinates

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "assets" / "data"

LAT0, LON0 = 21.60, 106.53
KX = 111.32 * math.cos(math.radians(LAT0))   # km / độ kinh
KY = 110.67                                  # km / độ vĩ
VE = 3.0                                     # phóng đại địa hình (2.5D)

# Khung bản đồ vùng (Đông Quan -> Nam Quan -> vịnh Bắc Bộ)
REGION = dict(lat0=20.60, lat1=22.30, lon0=105.40, lon1=107.20)
# Khung chi tiết vùng Chi Lăng - Lạng Sơn
DETAIL = dict(lat0=21.40, lat1=22.05, lon0=106.25, lon1=106.85)

PLACES = {  # (lat, lon)
    "dong_quan":   (21.035, 105.850),
    "xuong_giang": (21.290, 106.205),
    "chi_lang":    (21.600, 106.528),
    "ma_yen":      (21.620, 106.545),
    "dong_mo":     (21.655, 106.585),
    "lang_son":    (21.853, 106.761),
    "nam_quan":    (21.985, 106.710),
}


def ll2xy(lat, lon):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def xy2ll(x, y):
    return LAT0 + np.asarray(y) / KY, LON0 + np.asarray(x) / KX


def ext_xy(ext):
    x0, y0 = ll2xy(ext["lat0"], ext["lon0"])
    x1, y1 = ll2xy(ext["lat1"], ext["lon1"])
    return float(x0), float(x1), float(y0), float(y1)


class DEM:
    """Ô lưới độ cao Web-Mercator (terrarium) với nội suy song tuyến."""
    def __init__(self, name):
        d = np.load(DATA / f"dem_{name}.npz")
        self.e = d["elev"].astype(np.float32)
        self.z = int(d["z"]); self.tx0 = int(d["tx0"]); self.ty0 = int(d["ty0"])

    def ll2px(self, lat, lon):
        n = 2 ** self.z
        x = (np.asarray(lon) + 180.0) / 360.0 * n
        y = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0 * n
        return (x - self.tx0) * 256.0 - 0.5, (y - self.ty0) * 256.0 - 0.5

    def sample(self, lat, lon, arr=None, order=1):
        px, py = self.ll2px(lat, lon)
        a = self.e if arr is None else arr
        return map_coordinates(a, [np.ravel(py), np.ravel(px)], order=order, mode="nearest").reshape(np.shape(lat))


_dems = {}
def dem(name):
    if name not in _dems:
        _dems[name] = DEM(name)
    return _dems[name]


def detail_weight(lat, lon, feather_deg=0.025):
    """1 bên trong khung chi tiết, giảm mượt về 0 ở mép (để ghép 2 nguồn DEM)."""
    d = np.minimum.reduce([np.asarray(lat) - DETAIL["lat0"], DETAIL["lat1"] - np.asarray(lat),
                           np.asarray(lon) - DETAIL["lon0"], DETAIL["lon1"] - np.asarray(lon)])
    t = np.clip(d / feather_deg, 0, 1)
    return t * t * (3 - 2 * t)


def elevation(lat, lon):
    """Độ cao (m) kết hợp DEM vùng (z10) và DEM chi tiết (z13)."""
    lat = np.asarray(lat, dtype=np.float64); lon = np.asarray(lon, dtype=np.float64)
    er = dem("region").sample(lat, lon)
    w = detail_weight(lat, lon)
    out = er.copy()
    m = w > 0
    if np.any(m):
        ed = dem("detail").sample(lat[m], lon[m])
        out[m] = er[m] * (1 - w[m]) + ed * w[m]
    return out


def height_km(x, y):
    lat, lon = xy2ll(x, y)
    return elevation(lat, lon) / 1000.0 * VE
