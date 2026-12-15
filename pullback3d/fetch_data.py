"""Download the real map data used by the pullback (all public, open-licence sources).

  * Imagery : ESA WorldCover Sentinel-2 L2A yearly median composites 2020 + 2021 (RGB+NIR, 10 m),
              CC-BY 4.0 — s3://esa-worldcover-s2/rgbnir/{2020,2021}
  * Terrain : Copernicus DEM GLO-30 / GLO-90 (30 m / 90 m) — s3://copernicus-dem-30m / -90m
  * Borders : Natural Earth 10m (public domain)
  * Font    : Be Vietnam Pro (SIL OFL) from google/fonts

Every raster is cut out as a square in the local AEQD frame (see geo.py) at the
requested resolution, so the renderer can use it directly as a texture / height map.
Usage: python fetch_data.py [level names...]   (default: everything in config.LEVELS)
"""
import math
import os
import sys
import time
import concurrent.futures as cf
import numpy as np
import rasterio
import requests
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from rasterio.windows import from_bounds

import config
from geo import AEQD, xy2ll

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA, exist_ok=True)
GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
                GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", VSI_CACHE="TRUE")
if os.path.exists("/root/.ccr/ca-bundle.crt"):
    os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")


S2_YEAR = {"2021": "v200", "2020": "v100"}


def s2_url(lat, lon, year="2021"):
    ns = f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}"
    ew = f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}"
    return (f"/vsicurl/https://esa-worldcover-s2.s3.eu-central-1.amazonaws.com/rgbnir/{year}/{ns}/"
            f"ESA_WorldCover_10m_{year}_{S2_YEAR[year]}_{ns}{ew}_S2RGBNIR.tif")


def dem_url(lat, lon, res):
    code, bucket = ("10", "copernicus-dem-30m") if res == 30 else ("30", "copernicus-dem-90m")
    ns = f"N{lat:02d}_00" if lat >= 0 else f"S{-lat:02d}_00"
    ew = f"E{lon:03d}_00" if lon >= 0 else f"W{-lon:03d}_00"
    name = f"Copernicus_DSM_COG_{code}_{ns}_{ew}_DEM"
    return f"/vsicurl/https://{bucket}.s3.eu-central-1.amazonaws.com/{name}/{name}.tif"


def level_lonlat_bounds(cx, cy, size):
    h = size / 2
    xs = np.concatenate([np.linspace(cx - h, cx + h, 50), np.full(50, cx + h), np.linspace(cx + h, cx - h, 50), np.full(50, cx - h)])
    ys = np.concatenate([np.full(50, cy - h), np.linspace(cy - h, cy + h, 50), np.full(50, cy + h), np.linspace(cy + h, cy - h, 50)])
    lon, lat = xy2ll(xs, ys)
    return min(lon) - 0.02, min(lat) - 0.02, max(lon) + 0.02, max(lat) + 0.02


def read_tile_window(url, bounds, px_per_deg, bands):
    """Read the part of one 1°x1° COG inside bounds at ~px_per_deg (uses overviews)."""
    with rasterio.Env(**GDAL_ENV):
        try:
            ds = rasterio.open(url)
        except Exception:
            return None  # ocean tile → not present
        with ds:
            b = ds.bounds
            l, bt, r, t = max(bounds[0], b.left), max(bounds[1], b.bottom), min(bounds[2], b.right), min(bounds[3], b.top)
            if r <= l or t <= bt:
                return None
            win = from_bounds(l, bt, r, t, ds.transform)
            out_w = max(1, int(round((r - l) * px_per_deg)))
            out_h = max(1, int(round((t - bt) * px_per_deg)))
            for attempt in range(4):
                try:
                    arr = ds.read(bands, window=win, out_shape=(len(bands), out_h, out_w),
                                  resampling=Resampling.average, boundless=False)
                    return (l, t, arr)
                except Exception as e:  # network hiccup → retry
                    print("  retry", url[-40:], e, flush=True)
                    time.sleep(2 + attempt * 2)
            raise RuntimeError("failed " + url)


def mosaic(kind, bounds, px_per_deg, bands, dem_res=30, workers=8, year="2021"):
    lon0, lat0, lon1, lat1 = bounds
    W = int(math.ceil((lon1 - lon0) * px_per_deg))
    H = int(math.ceil((lat1 - lat0) * px_per_deg))
    dtype = np.uint16 if kind == "s2" else np.float32
    out = np.zeros((len(bands), H, W), dtype)
    jobs = []
    for lat in range(int(math.floor(lat0)), int(math.ceil(lat1))):
        for lon in range(int(math.floor(lon0)), int(math.ceil(lon1))):
            url = s2_url(lat, lon, year) if kind == "s2" else dem_url(lat, lon, dem_res)
            jobs.append(url)
    print(f"  {kind}: {len(jobs)} tiles → mosaic {W}x{H}", flush=True)
    with cf.ThreadPoolExecutor(workers) as ex:
        for res in ex.map(lambda u: read_tile_window(u, bounds, px_per_deg, bands), jobs):
            if res is None:
                continue
            l, t, arr = res
            c0 = int(round((l - lon0) * px_per_deg))
            r0 = int(round((lat1 - t) * px_per_deg))
            h, w = arr.shape[1:]
            h = min(h, H - r0); w = min(w, W - c0)
            out[:, r0:r0 + h, c0:c0 + w] = arr[:, :h, :w]
    transform = from_origin(lon0, lat1, 1.0 / px_per_deg, 1.0 / px_per_deg)
    return out, transform


def warp_to_level(src, src_transform, cx, cy, size, res, resampling, nodata):
    n = int(round(size / res))
    dst = np.zeros((src.shape[0], n, n), np.float32)
    dst_transform = from_origin(cx - size / 2, cy + size / 2, res, res)
    for i in range(src.shape[0]):
        reproject(src[i].astype(np.float32), dst[i], src_transform=src_transform, src_crs="EPSG:4326",
                  dst_transform=dst_transform, dst_crs=AEQD, resampling=resampling,
                  src_nodata=nodata, dst_nodata=nodata, num_threads=4)
    return dst


def fetch_imagery(name, lv, year="2021"):
    path = os.path.join(DATA, f"img_{name}_{year}.npy")
    if os.path.exists(path):
        print("skip", path); return
    cx, cy, size, res = lv["cx"], lv["cy"], lv["size"], lv["res"]
    ov = lv["overview"]  # 1,2,4,8,16 → px/deg = 12000/ov
    bounds = level_lonlat_bounds(cx, cy, size)
    t = time.time()
    print(f"[img {name} {year}] {res} m, {size/1e3:.0f} km, overview {ov}, bounds {np.round(bounds, 2)}", flush=True)
    src, tr = mosaic("s2", bounds, 12000 / ov, [1, 2, 3, 4], year=year)
    dst = warp_to_level(src, tr, cx, cy, size, res, Resampling.bilinear if ov * 9.3 < res * 1.3 else Resampling.cubic, 0)
    np.save(path, np.clip(dst, 0, 65535).astype(np.uint16))
    print(f"[img {name} {year}] done {dst.shape} in {time.time()-t:.0f}s", flush=True)


def fetch_dem(name, lv):
    path = os.path.join(DATA, f"dem_{name}.npy")
    if os.path.exists(path):
        print("skip", path); return
    cx, cy, size, res = lv["cx"], lv["cy"], lv["size"], lv["res"]
    bounds = level_lonlat_bounds(cx, cy, size)
    t = time.time()
    src_res = 30 if res < 80 else 90
    px_per_deg = 3600 if src_res == 30 else 1200
    if res >= 200:
        px_per_deg = 600  # GLO-90 overview 2
    print(f"[dem {name}] {res} m, {size/1e3:.0f} km from GLO-{src_res}, bounds {np.round(bounds, 2)}", flush=True)
    src, tr = mosaic("dem", bounds, px_per_deg, [1], dem_res=src_res)
    dst = warp_to_level(src, tr, cx, cy, size, res, Resampling.bilinear, -32767)
    dst = np.where(dst < -1000, 0, dst)[0]
    np.save(path, dst.astype(np.float32))
    print(f"[dem {name}] done {dst.shape} range {dst.min():.0f}..{dst.max():.0f} in {time.time()-t:.0f}s", flush=True)


def fetch_url(url, name):
    path = os.path.join(DATA, name)
    if os.path.exists(path):
        return
    r = requests.get(url, timeout=120, verify=os.environ.get("CURL_CA_BUNDLE", True))
    r.raise_for_status()
    open(path, "wb").write(r.content)
    print("got", name, len(r.content) // 1024, "KB")


def fetch_vectors_and_fonts():
    ne = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
    for f in ["ne_10m_admin_0_countries.geojson", "ne_10m_admin_0_boundary_lines_land.geojson"]:
        fetch_url(ne + f, f)
    gf = "https://raw.githubusercontent.com/google/fonts/main/ofl/bevietnampro/"
    for w in ["Regular", "Medium", "SemiBold", "Bold", "ExtraBold"]:
        fetch_url(gf + f"BeVietnamPro-{w}.ttf", f"BeVietnamPro-{w}.ttf")


if __name__ == "__main__":
    want = set(sys.argv[1:])
    if not want or "vec" in want:
        fetch_vectors_and_fonts()
    for name, lv in config.IMG_LEVELS.items():
        if not want or name in want:
            for year in ("2021", "2020"):   # two yearly medians → merged to remove cloud residue
                fetch_imagery(name, lv, year)
    for name, lv in config.DEM_LEVELS.items():
        if not want or name in want:
            fetch_dem(name, lv)
