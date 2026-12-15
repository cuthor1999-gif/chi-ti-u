"""Turn the downloaded rasters (data/) into render-ready assets (cache/).

    python build_assets.py textures          # graded satellite textures + spotlight masks
    python build_assets.py mesh demo|full    # adaptive terrain mesh (dense at Fansipan)

Textures: cache/tex_<L>.npy  uint8 (N, N, 4) = graded RGB + spotlight mask (255 = Vietnam or sea)
Mesh    : cache/mesh_<preset>.npz  verts float32 (x, y, h, dh/dx, dh/dy), tris uint32
"""
import json
import math
import os
import sys
import time

import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay

import config
from geo import AEQD, smoothstep

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, CACHE = os.path.join(HERE, "data"), os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)

# ------------------------------------------------------------------ colour grading
GRADE = dict(offset=(0.010, 0.014, 0.020), gain=3.05, gamma=1.95, sat=1.42, contrast=1.12)
COAST_SEA = np.array([0.20, 0.30, 0.29])
MID_SEA = np.array([0.075, 0.17, 0.22])
DEEP_SEA = np.array([0.03, 0.095, 0.17])


def grade(rgbn):
    """Sentinel-2 L2A reflectance (uint16, x10000) → display RGB float 0..1."""
    g = GRADE
    refl = rgbn[:3].astype(np.float32) / 10000.0
    x = np.clip(refl - np.array(g["offset"], np.float32)[:, None, None], 0, None) * g["gain"]
    x = np.clip(x, 0, 1) ** (1.0 / g["gamma"])
    lum = (x * np.array([0.2126, 0.7152, 0.0722], np.float32)[:, None, None]).sum(0, keepdims=True)
    x = lum + (x - lum) * g["sat"]
    x = (x - 0.5) * g["contrast"] + 0.5
    return np.clip(x, 0, 1)


def sea_mask(rgbn):
    """Open sea = nodata ocean + dark-NIR water connected to it."""
    valid = rgbn[0] > 0
    nir = rgbn[3].astype(np.float32) / 10000.0
    water = (~valid) | (nir < 0.075)
    water = ndimage.binary_opening(water, iterations=2)
    lab, n = ndimage.label(water)
    seeds = np.unique(lab[(~valid) & water])
    sizes = ndimage.sum(np.ones_like(lab), lab, index=seeds)
    keep = seeds[(seeds > 0) & (sizes > 2000)]
    return np.isin(lab, keep), valid


def country_mask(lv, n):
    """1 = Vietnam or sea, 0 = neighbouring countries (used for the spotlight dimming)."""
    import rasterio.features
    import shapely
    from rasterio.transform import from_origin
    from shapely.geometry import shape, box
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", AEQD, always_xy=True).transform
    gj = json.load(open(os.path.join(DATA, "ne_10m_admin_0_countries.geojson")))
    clip = box(97, 12, 116, 30)
    others = []
    for f in gj["features"]:
        if f["properties"].get("ADM0_A3") == "VNM":
            continue
        g = shape(f["geometry"])
        if not g.intersects(clip):
            continue
        others.append(shapely.transform(g.intersection(clip), lambda c: np.stack(tr(c[:, 0], c[:, 1]), -1)))
    res = lv["size"] / n
    t = from_origin(lv["cx"] - lv["size"] / 2, lv["cy"] + lv["size"] / 2, res, res)
    m = rasterio.features.rasterize([(g, 1) for g in others], out_shape=(n, n), transform=t, fill=0, dtype="uint8")
    m = ndimage.gaussian_filter(m.astype(np.float32), sigma=max(1.0, 600.0 / res))
    return 1.0 - m


CLEAN = dict(hot_ref=0.016, k=1.7, thick=0.055)


def clean_imagery(a20, a21, res):
    """Merge the 2020 + 2021 yearly medians and strip residual haze / cloud wisps.

    HOT (haze-optimised transform, B - 0.5 R) is low for clear land and high for haze/cloud:
    per pixel we favour the clearer year, subtract the remaining haze, and in-paint the few
    thick cloud blobs from their clear surroundings. All sizes are in metres → same look at
    every texture level.
    """
    a20 = a20.astype(np.float32) / 1e4
    a21 = a21.astype(np.float32) / 1e4
    v20, v21 = a20[0] > 0, a21[0] > 0
    hot = lambda a: a[2] - 0.5 * a[0]
    h20, h21 = hot(a20), hot(a21)
    w21 = 1.0 / (1.0 + np.exp(np.clip((h21 - h20) / 0.006, -30, 30)))
    w21 = ndimage.gaussian_filter(w21, max(0.6, 15.0 / res))
    w21 = np.where(v21 & ~v20, 1.0, np.where(v20 & ~v21, 0.0, w21))
    a = a20 * (1 - w21) + a21 * w21
    valid = v20 | v21
    hc = hot(a)
    h = ndimage.gaussian_filter(np.clip(hc - CLEAN["hot_ref"], 0, None), 1.0)
    for b, f in zip(range(3), (0.85, 0.95, 1.0)):
        a[b] = np.where(valid, np.clip(a[b] - CLEAN["k"] * f * h, 0.003, None), 0)
    thick = (hc > CLEAN["thick"]) & valid
    it = int(round(20.0 / res))
    if it > 0:
        thick = ndimage.binary_dilation(thick, iterations=it)
    if thick.any():
        alpha = ndimage.gaussian_filter(thick.astype(np.float32), max(0.7, 20.0 / res))
        clear = (~thick & valid).astype(np.float32)
        fill = np.zeros_like(a[:3])
        have = np.zeros(clear.shape, bool)
        for sig_m in (40.0, 120.0, 360.0, 1200.0):
            sig = max(0.7, sig_m / res)
            wts = ndimage.gaussian_filter(clear, sig)
            ok = (wts > 0.05) & ~have
            for b in range(3):
                fb = ndimage.gaussian_filter(a[b] * clear, sig) / np.maximum(wts, 1e-4)
                fill[b] = np.where(ok, fb, fill[b])
            have |= ok
        for b in range(3):
            a[b] = np.where(valid, a[b] * (1 - alpha) + fill[b] * alpha, 0)
    return np.where(valid[None], np.clip(a * 1e4, 1, 65535), 0).astype(np.uint16)


def build_textures(names=None):
    for name, lv in config.IMG_LEVELS.items():
        if names and name not in names:
            continue
        t0 = time.time()
        a21 = np.load(os.path.join(DATA, f"img_{name}_2021.npy"))
        n = a21.shape[1]
        res = lv["size"] / n
        p20 = os.path.join(DATA, f"img_{name}_2020.npy")
        rgbn = clean_imagery(np.load(p20), a21, res) if os.path.exists(p20) else a21
        del a21
        rgb = grade(rgbn)
        sea, valid = sea_mask(rgbn)
        if sea.any():
            # distance from the main coastlines (ignore islets/specks so they don't leave halos)
            land = ~sea
            lab, nlab = ndimage.label(land)
            sizes = ndimage.sum(land, lab, np.arange(1, nlab + 1))
            big = np.isin(lab, 1 + np.flatnonzero(sizes * res * res >= 15e6))
            dist = ndimage.distance_transform_edt(~big) * res
            t1 = smoothstep(1500, 30000, dist)[None]
            t2 = smoothstep(25000, 140000, dist)[None]
            synth = COAST_SEA[:, None, None] * (1 - t1) + MID_SEA[:, None, None] * t1
            synth = synth * (1 - t2) + DEEP_SEA[:, None, None] * t2
            rng = np.random.default_rng(1)
            noise = ndimage.gaussian_filter(rng.standard_normal((n // 8, n // 8)).astype(np.float32), 5)
            synth = synth * (1 + 0.6 * np.repeat(np.repeat(noise, 8, 0), 8, 1)[None])
            w_real = (valid & sea).astype(np.float32) * (1 - smoothstep(600, 3500, dist))
            w_real = ndimage.gaussian_filter(w_real, sigma=1.2)
            w_real = np.where(sea, w_real, 1.0)[None]
            rgb = np.where(valid[None], rgb, synth)
            rgb = rgb * w_real + synth * (1 - w_real)
        cm = country_mask(lv, n)
        out = np.empty((n, n, 4), np.uint8)
        dither = np.random.default_rng(2).uniform(-0.5, 0.5, (n, n)).astype(np.float32)
        for c in range(3):
            out[..., c] = np.clip(rgb[c] * 255 + dither, 0, 255).astype(np.uint8)
        out[..., 3] = np.clip(cm * 255 + 0.5, 0, 255).astype(np.uint8)
        np.save(os.path.join(CACHE, f"tex_{name}.npy"), out)
        from PIL import Image
        Image.fromarray(out[::max(1, n // 1024), ::max(1, n // 1024), :3]).save(os.path.join(CACHE, f"tex_{name}_preview.jpg"), quality=85)
        print(f"[tex {name}] {n}x{n} in {time.time()-t0:.0f}s", flush=True)
    json.dump(config.IMG_LEVELS, open(os.path.join(CACHE, "levels.json"), "w"), indent=1)


# ------------------------------------------------------------------ terrain sampling
class DemLevel:
    def __init__(self, name, lv):
        self.name, self.lv = name, lv
        h = np.load(os.path.join(DATA, f"dem_{name}.npy")).astype(np.float32)
        self.res = lv["size"] / h.shape[0]
        self.x0, self.y1 = lv["cx"] - lv["size"] / 2, lv["cy"] + lv["size"] / 2
        self.mips = [h]
        while min(self.mips[-1].shape) > 64:
            a = self.mips[-1]
            a = a[: a.shape[0] // 2 * 2, : a.shape[1] // 2 * 2]
            self.mips.append(a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3)))

    def contains(self, x, y, margin):
        h = self.lv["size"] / 2 - margin
        return (np.abs(x - self.lv["cx"]) < h) & (np.abs(y - self.lv["cy"]) < h)

    def _bilinear(self, m, x, y):
        a = self.mips[m]
        r = self.res * 2 ** m
        fx = (x - self.x0) / r - 0.5
        fy = (self.y1 - y) / r - 0.5
        ix = np.clip(np.floor(fx).astype(np.int64), 0, a.shape[1] - 2)
        iy = np.clip(np.floor(fy).astype(np.int64), 0, a.shape[0] - 2)
        tx = np.clip(fx - ix, 0, 1)
        ty = np.clip(fy - iy, 0, 1)
        return (a[iy, ix] * (1 - tx) * (1 - ty) + a[iy, ix + 1] * tx * (1 - ty)
                + a[iy + 1, ix] * (1 - tx) * ty + a[iy + 1, ix + 1] * tx * ty)

    def sample(self, x, y, footprint):
        """Height + gradient, prefiltered to roughly the given footprint (m)."""
        lod = np.clip(np.log2(np.maximum(footprint, 1e-3) / self.res), 0, len(self.mips) - 1.001)
        m0 = np.floor(lod).astype(int)
        f = lod - m0
        h = np.zeros_like(x)
        gx = np.zeros_like(x)
        gy = np.zeros_like(x)
        for m in np.unique(m0):
            sel = m0 == m
            for mm, w in ((m, 1 - f[sel]), (m + 1, f[sel])):
                xs, ys = x[sel], y[sel]
                d = self.res * 2 ** mm
                h[sel] += w * self._bilinear(mm, xs, ys)
                gx[sel] += w * (self._bilinear(mm, xs + d, ys) - self._bilinear(mm, xs - d, ys)) / (2 * d)
                gy[sel] += w * (self._bilinear(mm, xs, ys + d) - self._bilinear(mm, xs, ys - d)) / (2 * d)
        return h, gx, gy


def load_dems():
    return [DemLevel(n, lv) for n, lv in config.DEM_LEVELS.items() if os.path.exists(os.path.join(DATA, f"dem_{n}.npy"))]


def terrain_at(dems, x, y, footprint):
    """Height + gradient from the finest DEM holding each point; weights cascade to the
    next coarser level across a blend band at each level's border (no seams)."""
    x = np.asarray(x, np.float64)
    y = np.asarray(y, np.float64)
    fp = np.broadcast_to(np.asarray(footprint, np.float64), x.shape)
    h, gx, gy = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
    remaining = np.ones_like(x)
    dems = sorted(dems, key=lambda d: d.res)
    for i, d in enumerate(dems):
        last = i == len(dems) - 1
        sel = remaining > 1e-6
        if not last:
            sel &= d.contains(x, y, 0)
        idx = np.flatnonzero(sel)
        if idx.size == 0:
            continue
        hh, ggx, ggy = d.sample(x[idx], y[idx], fp[idx])
        if last:
            w = remaining[idx]
        else:
            edge = d.lv["size"] / 2 - np.maximum(np.abs(x[idx] - d.lv["cx"]), np.abs(y[idx] - d.lv["cy"]))
            w = np.clip(edge / (0.08 * d.lv["size"]), 0, 1) * remaining[idx]
        h[idx] += w * hh
        gx[idx] += w * ggx
        gy[idx] += w * ggy
        remaining[idx] -= w
    return h, gx, gy


# ------------------------------------------------------------------ adaptive mesh
MESH_PRESETS = {
    "demo": dict(h0=60.0, k=0.012),
    "full": dict(h0=30.0, k=0.0062),
}


def build_mesh(preset):
    p = MESH_PRESETS[preset]
    h0, k = p["h0"], p["k"]
    L = config.IMG_LEVELS["L4"]
    ext = (L["cx"] - L["size"] / 2, L["cx"] + L["size"] / 2, L["cy"] - L["size"] / 2, L["cy"] + L["size"] / 2)
    rmax = max(math.hypot(ext[a], ext[b]) for a in (0, 1) for b in (2, 3))
    t0 = time.time()
    pts, sp = [], []
    s, j = h0, 0
    while True:
        rin = 0.0 if j == 0 else s / k
        rout = 2 * s / k
        if rin > rmax:
            break
        x0, x1 = max(ext[0], -rout), min(ext[1], rout)
        y0, y1 = max(ext[2], -rout), min(ext[3], rout)
        if x0 < x1 and y0 < y1:
            xs = np.arange(math.floor(x0 / s) * s, x1 + s * 0.5, s)
            ys = np.arange(math.floor(y0 / s) * s, y1 + s * 0.5, s)
            X, Y = np.meshgrid(xs, ys)
            R = np.hypot(X, Y)
            m = (R >= rin) & (R < rout) & (X >= ext[0]) & (X <= ext[1]) & (Y >= ext[2]) & (Y <= ext[3])
            pts.append(np.stack([X[m], Y[m]], -1))
            sp.append(np.full(m.sum(), s))
        s *= 2
        j += 1
    # rectangular hull: points along the domain border
    for (xa, ya, xb, yb) in [(ext[0], ext[2], ext[1], ext[2]), (ext[1], ext[2], ext[1], ext[3]),
                             (ext[1], ext[3], ext[0], ext[3]), (ext[0], ext[3], ext[0], ext[2])]:
        n = int(math.hypot(xb - xa, yb - ya) / 4000)
        tt = np.linspace(0, 1, n, endpoint=False)
        pts.append(np.stack([xa + (xb - xa) * tt, ya + (yb - ya) * tt], -1))
        sp.append(np.full(n, 4000.0))
    P = np.concatenate(pts)
    S = np.concatenate(sp)
    P, uniq = np.unique(np.round(P, 3), axis=0, return_index=True)
    S = S[uniq]
    print(f"[mesh {preset}] {len(P):,} points ({time.time()-t0:.1f}s), triangulating…", flush=True)
    tri = Delaunay(P, qhull_options="Qbb Qc Qz Q12").simplices.astype(np.uint32)
    print(f"[mesh {preset}] {len(tri):,} triangles ({time.time()-t0:.1f}s), sampling terrain…", flush=True)
    dems = load_dems()
    h, gx, gy = terrain_at(dems, P[:, 0], P[:, 1], S / 1.5)
    # sea surface flat at 0 (Copernicus DEM has small noise / negative values offshore)
    sea = load_sea_lookup()
    if sea is not None:
        on_sea = sea(P[:, 0], P[:, 1])
        h = np.where(on_sea, 0.0, np.maximum(h, 0.0))
        gx = np.where(on_sea, 0.0, gx)
        gy = np.where(on_sea, 0.0, gy)
    verts = np.stack([P[:, 0], P[:, 1], h, gx, gy], -1).astype(np.float32)
    np.savez(os.path.join(CACHE, f"mesh_{preset}.npz"), verts=verts, tris=tri)
    print(f"[mesh {preset}] done: {len(verts):,} verts, {len(tri):,} tris, h {h.min():.0f}..{h.max():.0f} m "
          f"({time.time()-t0:.1f}s)", flush=True)


def load_sea_lookup():
    path = os.path.join(DATA, "img_L4_2021.npy")
    if not os.path.exists(path):
        return None
    sea, _ = sea_mask(np.load(path))
    sea = ndimage.binary_erosion(sea, iterations=2)  # keep coastline vertices on land heights
    L = config.IMG_LEVELS["L4"]
    n = sea.shape[0]
    res = L["size"] / n

    def lookup(x, y):
        c = np.clip(((x - (L["cx"] - L["size"] / 2)) / res).astype(int), 0, n - 1)
        r = np.clip((((L["cy"] + L["size"] / 2) - y) / res).astype(int), 0, n - 1)
        return sea[r, c]
    return lookup


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "textures":
        build_textures(sys.argv[2:] or None)
    elif what == "mesh":
        build_mesh(sys.argv[2])
