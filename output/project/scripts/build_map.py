"""Dựng tài nguyên bản đồ: lưới địa hình 2.5D, texture bản đồ cổ, đường hành quân.

Chạy: python build_map.py   (cần numpy, scipy, scikit-image, pillow)
Đầu ra: assets/data/terrain.npz, assets/data/routes.json, assets/textures/map_*.jpg
"""
import json, math, heapq
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, label, binary_opening, binary_closing, distance_transform_edt, zoom
from skimage.graph import route_through_array
import geo
from geo import ROOT, DATA

TEX = ROOT / "assets" / "textures"; TEX.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1427)

# ---------------------------------------------------------------- biển
def sea_mask_region():
    d = geo.dem("region"); e = gaussian_filter(d.e, 1.0)
    m = e <= 0.5
    m = binary_opening(m, iterations=2)
    lab, n = label(m)
    # vùng nối với góc đông nam
    px, py = d.ll2px(20.62, 107.22)
    keep = lab[int(py), int(px)]
    sea = lab == keep
    sea = binary_closing(sea, iterations=2)
    return sea.astype(np.float32)

SEA = sea_mask_region()

def sea_at(lat, lon):
    return geo.dem("region").sample(lat, lon, arr=SEA)

# ---------------------------------------------------------------- lưới địa hình
def axis(lo, hi, c0, c1, s_core=0.035, s_max=0.55, ramp=55.0):
    xs = list(np.arange(c0, c1 + 1e-9, s_core))
    x = c0
    while x > lo:
        d = max(c0 - x, 0.0); s = s_core + (s_max - s_core) * min(d / ramp, 1) ** 1.4
        x -= s; xs.insert(0, max(x, lo))
    x = xs[-1]
    while x < hi:
        d = max(x - c1, 0.0); s = s_core + (s_max - s_core) * min(d / ramp, 1) ** 1.4
        x += s; xs.append(min(x, hi))
    return np.array(xs)

def build_terrain():
    x0, x1, y0, y1 = geo.ext_xy(geo.REGION)
    xs = axis(x0, x1, -9.0, 9.0, 0.04, 0.6, 45.0); ys = axis(y0, y1, -8.0, 10.0, 0.04, 0.6, 45.0)
    X, Y = np.meshgrid(xs, ys)
    lat, lon = geo.xy2ll(X, Y)
    e = geo.elevation(lat, lon)
    sea = sea_at(lat, lon)
    e = np.where(sea > 0.5, -25.0, np.maximum(e, 1.0))
    Z = e / 1000.0 * geo.VE
    np.savez_compressed(DATA / "terrain.npz", xs=xs, ys=ys, Z=Z.astype(np.float32))
    print("terrain grid", len(xs), "x", len(ys), "=", len(xs) * len(ys))
    return xs, ys, Z

# ---------------------------------------------------------------- dòng chảy (sông suối)
def flow_accumulation(e):
    """Priority-flood + D8. Trả về diện tích lưu vực (số ô) và hướng chảy."""
    H, W = e.shape
    filled = e.astype(np.float64).copy()
    done = np.zeros(e.shape, bool)
    pq = []
    for i in range(H):
        for j in (0, W - 1):
            heapq.heappush(pq, (filled[i, j], i, j)); done[i, j] = True
    for j in range(1, W - 1):
        for i in (0, H - 1):
            heapq.heappush(pq, (filled[i, j], i, j)); done[i, j] = True
    order = []
    rec = -np.ones((H, W, 2), np.int32)
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    while pq:
        h, i, j = heapq.heappop(pq)
        order.append((i, j))
        for di, dj in nb:
            a, b = i + di, j + dj
            if 0 <= a < H and 0 <= b < W and not done[a, b]:
                done[a, b] = True
                filled[a, b] = max(filled[a, b], h + 1e-4)
                rec[a, b] = (i, j)
                heapq.heappush(pq, (filled[a, b], a, b))
    acc = np.ones((H, W), np.float64)
    for i, j in reversed(order):
        r = rec[i, j]
        if r[0] >= 0:
            acc[r[0], r[1]] += acc[i, j]
    return acc, rec

def river_segments(name, step, min_area_km2, min_elev):
    """Trích mạng sông từ DEM thành các polyline đã làm mượt: list of [(lat, lon, area_km2), ...]."""
    d = geo.dem(name)
    e = gaussian_filter(d.e, 1.0)[::step, ::step]
    acc, rec = flow_accumulation(e)
    cell = 40075.0 * math.cos(math.radians(21.5)) / (256 * 2 ** d.z) * step
    area = acc * cell * cell
    n = 2 ** d.z
    R = (area >= min_area_km2) & (e > min_elev)
    H, W = e.shape
    up = np.zeros((H, W), np.int32)
    ii, jj = np.nonzero(R)
    for i, j in zip(ii, jj):
        r = rec[i, j]
        if r[0] >= 0 and R[r[0], r[1]]:
            up[r[0], r[1]] += 1
    visited = np.zeros((H, W), bool)
    chains = []
    for i, j in zip(ii, jj):
        if up[i, j] != 0: continue
        path = [(i, j)]; visited[i, j] = True
        r = rec[i, j]
        while r[0] >= 0 and R[r[0], r[1]]:
            path.append((int(r[0]), int(r[1])))
            if visited[r[0], r[1]]: break
            visited[r[0], r[1]] = True
            r = rec[r[0], r[1]]
        if len(path) >= 3:
            chains.append(path)
    out = []
    for path in chains:
        p = np.array(path, np.float64)
        if len(p) > 4:
            for c in range(2):
                sm = gaussian_filter(p[:, c], 1.6, mode="nearest"); sm[0] = p[0, c]; sm[-1] = p[-1, c]; p[:, c] = sm
        x = d.tx0 + (p[:, 1] * step + 0.5) / 256.0; y = d.ty0 + (p[:, 0] * step + 0.5) / 256.0
        lon = x / n * 360 - 180; lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y / n))))
        ar = [float(area[a, b]) for a, b in path]
        out.append(list(zip(lat.tolist(), lon.tolist(), ar)))
    return out

# ---------------------------------------------------------------- nhiễu dùng chung (vết ố giấy)
NOISE_EXT = geo.REGION
_nz = gaussian_filter(rng.standard_normal((700, 700)), 6) * 6 + gaussian_filter(rng.standard_normal((700, 700)), 2) * 1.5
def stain(lat, lon):
    py = (NOISE_EXT["lat1"] - lat) / (NOISE_EXT["lat1"] - NOISE_EXT["lat0"]) * 699
    px = (lon - NOISE_EXT["lon0"]) / (NOISE_EXT["lon1"] - NOISE_EXT["lon0"]) * 699
    from scipy.ndimage import map_coordinates
    return map_coordinates(_nz, [py.ravel(), px.ravel()], order=1, mode="nearest").reshape(lat.shape)

def ramp(e, stops):
    xs = [s[0] for s in stops]; out = np.zeros(e.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(e, xs, [s[1][c] for s in stops])
    return out

# ---------------------------------------------------------------- vẽ texture
def paint(ext, W, H, name, contour_I, segs, river_scale, forest=False, burnt=False, compass=False):
    """Vẽ texture bản đồ cổ theo từng dải (tiết kiệm bộ nhớ)."""
    from scipy.ndimage import map_coordinates
    lats = np.linspace(ext["lat1"], ext["lat0"], H, dtype=np.float64)
    lons = np.linspace(ext["lon0"], ext["lon1"], W, dtype=np.float64)
    px_m = (ext["lon1"] - ext["lon0"]) * geo.KX * 1000 / W
    # khoảng cách tới bờ biển (tính ở độ phân giải 1/4)
    q = 4
    LA, LO = np.meshgrid(lats[::q], lons[::q], indexing="ij")
    seaq = sea_at(LA, LO) > 0.5
    distq = (distance_transform_edt(seaq) * px_m * q / 1000.0).astype(np.float32)
    n2 = gaussian_filter(rng.standard_normal((H // 8 + 2, W // 8 + 2)), 3).astype(np.float32)
    # sông: vẽ siêu mẫu
    S = 2
    big = Image.new("L", (W * S, H * S), 0); dr = ImageDraw.Draw(big)
    def toimg(la, lo):
        return ((lo - ext["lon0"]) / (ext["lon1"] - ext["lon0"]) * W * S,
                (ext["lat1"] - la) / (ext["lat1"] - ext["lat0"]) * H * S)
    for chain in segs:
        pts = [toimg(la, lo) for la, lo, _ in chain]
        for k in range(len(chain) - 1):
            wpx = max(1.0, river_scale * (max(chain[k][2], 1) / 100.0) ** 0.35 * S)
            dr.line([pts[k], pts[k + 1]], fill=255, width=int(round(wpx)))
            if wpx > 3:
                r_ = wpx / 2; dr.ellipse([pts[k + 1][0] - r_, pts[k + 1][1] - r_, pts[k + 1][0] + r_, pts[k + 1][1] + r_], fill=255)
    rivers = np.asarray(big.resize((W, H), Image.LANCZOS)); del big, dr
    out = np.zeros((H, W, 3), np.uint8)
    P, B = 24, 768
    def shade(slope, aspect, az, alt):
        az = math.radians(az); alt = math.radians(alt)
        return np.cos(alt) * np.sin(slope) * np.cos(aspect - az) + np.sin(alt) * np.cos(slope)
    for r0 in range(0, H, B):
        a0, a1 = max(0, r0 - P), min(H, r0 + B + P)
        LA, LO = np.meshgrid(lats[a0:a1], lons, indexing="ij")
        e = geo.elevation(LA, LO).astype(np.float32)
        sea = sea_at(LA, LO).astype(np.float32)
        st = stain(LA, LO).astype(np.float32)
        es = gaussian_filter(e, 0.8)
        gy, gx = np.gradient(es, px_m)
        slope = np.arctan(np.hypot(gx, gy) * 1.6); aspect = np.arctan2(-gx, gy)
        hs = np.clip(0.65 * shade(slope, aspect, 315, 40) + 0.35 * shade(slope, aspect, 250, 55), 0, 1).astype(np.float32)
        land = 1.0 - np.clip(sea, 0, 1)
        col = ramp(e, [(-10, (214, 200, 152)), (15, (208, 201, 150)), (80, (214, 200, 148)), (250, (216, 192, 140)),
                       (500, (203, 170, 118)), (900, (184, 143, 98)), (1500, (152, 112, 78)), (2500, (130, 95, 70))])
        col = col * (0.50 + 0.62 * hs[..., None])
        grain = rng.standard_normal(e.shape).astype(np.float32)
        col *= (1.0 + 0.035 * st[..., None] + 0.025 * grain[..., None])
        gm = np.hypot(*np.gradient(es)) + 1e-3
        for I, a, w in [(contour_I, 0.22, 0.9), (contour_I * 5, 0.38, 1.3)]:
            f = np.abs(((es / I) + 0.5) % 1.0 - 0.5) * I / gm
            al = np.clip(1.0 - f / w, 0, 1) * a * land * (es > 5)
            col = col * (1 - al[..., None]) + np.array([110, 78, 48], np.float32) * al[..., None]
        if forest:
            dots = gaussian_filter(rng.random(e.shape).astype(np.float32), 1.2)
            dm = (dots > np.percentile(dots, 93)) & (e > 280) & (slope > 0.25)
            dm = gaussian_filter(dm.astype(np.float32), 0.7)
            col = col * (1 - 0.35 * dm[..., None]) + np.array([70, 80, 40], np.float32) * 0.35 * dm[..., None]
        rows = np.arange(a0, a1)[:, None] / q; cols = np.arange(W)[None, :] / q
        RR, CC = np.broadcast_arrays(rows, cols)
        dist = map_coordinates(distq, [RR.ravel(), CC.ravel()], order=1, mode="nearest").reshape(e.shape)
        seacol = np.array([96, 128, 128], np.float32) * (1.0 + 0.04 * st[..., None])
        ripple = (np.abs((dist / 1.3) % 1.0 - 0.5) < 0.07) & (dist < 9) & (dist > 0.4)
        rp = gaussian_filter(ripple.astype(np.float32), 0.8) * np.clip(1 - dist / 9, 0, 1)
        seacol = seacol * (1 - 0.35 * rp[..., None]) + np.array([50, 74, 80], np.float32) * 0.35 * rp[..., None]
        sm = np.clip(sea, 0, 1)[..., None]
        col = col * (1 - sm) + seacol * sm
        coast = gaussian_filter((sea > 0.5).astype(np.float32), 1.0)
        cl = np.clip(1 - np.abs(coast - 0.5) * 4, 0, 1) * 0.85
        col = col * (1 - cl[..., None]) + np.array([45, 55, 55], np.float32) * cl[..., None]
        rv = rivers[a0:a1].astype(np.float32)[..., None] / 255.0 * 0.95
        col = col * (1 - rv) + np.array([48, 88, 112], np.float32) * rv
        if burnt:
            yy = np.arange(a0, a1)[:, None].astype(np.float32); xx = np.arange(W)[None, :].astype(np.float32)
            de = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy)) / W
            nn = map_coordinates(n2, [(RR * q / 8).ravel(), (CC * q / 8).ravel()], order=1, mode="nearest").reshape(e.shape) * 0.012
            t = np.clip((de + nn) / 0.03, 0, 1)
            dark = (1 - t)[..., None]
            col = col * (1 - 0.85 * dark) + np.array([40, 22, 10], np.float32) * 0.85 * dark
        out[r0:min(H, r0 + B)] = np.clip(col[r0 - a0:r0 - a0 + B], 0, 255).astype(np.uint8)
        print("  strip", name, r0, flush=True)
    img = Image.fromarray(out)
    if compass:
        draw_compass(img, toimg_fn=lambda la, lo: ((lo - ext["lon0"]) / (ext["lon1"] - ext["lon0"]) * W,
                                                 (ext["lat1"] - la) / (ext["lat1"] - ext["lat0"]) * H))
    img.save(TEX / f"map_{name}.jpg", quality=93)
    print("texture", name, W, H)

def draw_compass(img, toimg_fn):
    S = 4
    cx, cy = toimg_fn(20.80, 107.02); R = img.width * 0.045
    pad = int(R * 1.4)
    sub = img.crop((int(cx - pad), int(cy - pad), int(cx + pad), int(cy + pad))).resize((pad * 2 * S, pad * 2 * S))
    d = ImageDraw.Draw(sub); c = pad * S; r = R * S
    ink = (45, 32, 22); red = (150, 40, 28); pale = (226, 210, 170)
    d.ellipse([c - r * 1.05, c - r * 1.05, c + r * 1.05, c + r * 1.05], outline=ink, width=int(3 * S))
    d.ellipse([c - r * 0.95, c - r * 0.95, c + r * 0.95, c + r * 0.95], outline=ink, width=int(1.5 * S))
    for k in range(16):
        a = k * math.pi / 8
        d.line([(c + math.cos(a) * r * 0.95, c + math.sin(a) * r * 0.95), (c + math.cos(a) * r * 1.05, c + math.sin(a) * r * 1.05)], fill=ink, width=int(1.5 * S))
    for k in range(8):
        a = k * math.pi / 4 - math.pi / 2
        L = r * (0.9 if k % 2 == 0 else 0.55); wdt = r * 0.12
        tip = (c + math.cos(a) * L, c + math.sin(a) * L)
        left = (c + math.cos(a - math.pi / 2) * wdt, c + math.sin(a - math.pi / 2) * wdt)
        right = (c + math.cos(a + math.pi / 2) * wdt, c + math.sin(a + math.pi / 2) * wdt)
        d.polygon([tip, left, (c, c)], fill=red if k == 0 else ink)
        d.polygon([tip, right, (c, c)], fill=pale)
        d.line([tip, left, (c, c), right, tip], fill=ink, width=int(1.2 * S))
    d.ellipse([c - r * 0.06, c - r * 0.06, c + r * 0.06, c + r * 0.06], fill=ink)
    sub = sub.resize((pad * 2, pad * 2), Image.LANCZOS)
    img.paste(sub, (int(cx - pad), int(cy - pad)))

def ne_lines(fn, filt=None):
    d = json.load(open(DATA / fn)); out = []
    for f in d["features"]:
        if filt and not filt(f["properties"]): continue
        g = f["geometry"]; cs = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        for line in cs:
            pts = [(la, lo) for lo, la in line]
            if any(geo.REGION["lon0"] - .3 < lo < geo.REGION["lon1"] + .3 and geo.REGION["lat0"] - .3 < la < geo.REGION["lat1"] + .3 for la, lo in pts):
                out.append(pts)
    return out

# ---------------------------------------------------------------- đường hành quân
def route_detail():
    d = geo.dem("detail")
    f = 3
    e = gaussian_filter(d.e, 3)[::f, ::f]
    gy, gx = np.gradient(e)
    cost = 1 + (np.maximum(e - 120, 0) / 35.0) ** 2 + np.hypot(gx, gy) * 0.6
    wps = [geo.PLACES["nam_quan"], (21.90, 106.74), geo.PLACES["lang_son"], geo.PLACES["dong_mo"],
           geo.PLACES["chi_lang"], (21.52, 106.42), (21.43, 106.30)]
    pts = []
    for a, b in zip(wps[:-1], wps[1:]):
        pa = d.ll2px(*a); pb = d.ll2px(*b)
        p, _ = route_through_array(cost, (int(pa[1] / f), int(pa[0] / f)), (int(pb[1] / f), int(pb[0] / f)), fully_connected=True, geometric=True)
        pts += p if not pts else p[1:]
    pts = np.array(pts, np.float64) * f
    n = 2 ** d.z
    xg = d.tx0 + (pts[:, 1] + .5) / 256.0; yg = d.ty0 + (pts[:, 0] + .5) / 256.0
    lon = xg / n * 360 - 180; lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * yg / n))))
    return list(zip(lat, lon))

def smooth_resample(xy, step=0.05, sigma_km=0.35):
    xy = np.asarray(xy, np.float64)
    seg = np.hypot(*np.diff(xy, axis=0).T); s = np.concatenate([[0], np.cumsum(seg)])
    t = np.arange(0, s[-1], step)
    r = np.stack([np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])], 1)
    k = sigma_km / step
    r2 = np.stack([gaussian_filter(r[:, 0], k, mode="nearest"), gaussian_filter(r[:, 1], k, mode="nearest")], 1)
    r2[0] = r[0]; r2[-1] = r[-1]
    return r2

def build_routes():
    det = route_detail()
    tail = [(21.43, 106.30), (21.36, 106.25), geo.PLACES["xuong_giang"], (21.20, 106.08), (21.10, 105.95), geo.PLACES["dong_quan"]]
    ll = det + tail[1:]
    xy = np.array([geo.ll2xy(la, lo) for la, lo in ll])
    main = smooth_resample(xy, 0.05, 0.4)
    out = {"minh_route": main.tolist(), "places": {k: list(map(float, geo.ll2xy(*v))) for k, v in geo.PLACES.items()}}
    border = ne_lines("ne_10m_admin_0_boundary_lines_land.geojson")
    out["border"] = [np.array([geo.ll2xy(la, lo) for la, lo in line]).tolist() for line in border]
    json.dump(out, open(DATA / "routes.json", "w"))
    print("route pts", len(main), "len km", float(np.hypot(*np.diff(main, axis=0).T).sum()))
    return out

if __name__ == "__main__":
    import sys
    if "--routes-only" in sys.argv:
        build_routes(); sys.exit()
    if "--tex-only" not in sys.argv:
        build_routes()
        build_terrain()
    hong = ne_lines("ne_10m_rivers_lake_centerlines.geojson", lambda p: p.get("name") == "Hong")
    hong_segs = [[(la, lo, 2e5) for la, lo in line] for line in hong]
    import pickle, sys
    cache = DATA / "rivers_cache2.pkl"
    if cache.exists():
        rs_region, rs_detail = pickle.load(open(cache, "rb"))
    else:
        rs_region = river_segments("region", 1, 80.0, 12.0)
        rs_detail = river_segments("detail", 4, 12.0, 30.0)
        pickle.dump((rs_region, rs_detail), open(cache, "wb"))
    print("river segs", len(rs_region), len(rs_detail))
    def hfor(ext, W):
        return int(round(W * (ext["lat1"] - ext["lat0"]) * geo.KY / ((ext["lon1"] - ext["lon0"]) * geo.KX)))
    paint(geo.DETAIL, 7168, hfor(geo.DETAIL, 7168), "detail", 25.0, rs_detail + hong_segs, 2.4, forest=True)
    paint(geo.REGION, 8192, hfor(geo.REGION, 8192), "region", 100.0, rs_region + hong_segs, 1.5, burnt=True, compass=True)
