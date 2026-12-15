#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
battle_938.py — TRẬN BẠCH ĐẰNG NĂM 938
Cinematic Historical 3D Reconstruction · Blender 5.x (Cycles)

Script dựng TOÀN BỘ project Blender bằng code:
  * TERRAIN     địa hình mesh (lưới không đều ~1,5 triệu đỉnh) + Displace modifier + vật liệu PBR
  * RIVER       sông chính, các nhánh sông, cửa biển, mặt nước động (shader), thủy triều,
                khối nước đục dưới mặt nước (volume), bãi cọc minh họa
  * BOATS       chiến thuyền Nam Hán (6 biến thể lâu thuyền) & thuyền chiến Việt (5 biến thể),
                cờ phần phật (Wave), mái chèo chuyển động (shape key), vệt sóng đuôi thuyền
  * ENVIRONMENT rừng sú vẹt, dừa nước, cây, tre, lau sậy (Geometry Nodes instancing),
                đảo đá vôi, sương mù volumetric, khí quyển
  * LIGHTING    bầu trời vật lý + mặt trời thay đổi theo từng cảnh
  * CAMERAS     8 camera/shot (aerial, zoom, orbit, top-down, underwater, tracking, pull-back)
  * PARTICLES   bọt nước bắn (particle system), khói volumetric
  * TEXT        chữ tiêu đề 3D (scene "TEXT_OVERLAY" riêng, render RGBA 1080x1920 để luôn sắc nét)

LƯU Ý LỊCH SỬ: Địa hình, dòng sông và cách bố trí bãi cọc chỉ là MÔ PHỎNG MINH HỌA lấy
cảm hứng từ vùng cửa sông Bạch Đằng. Đây KHÔNG phải bản đồ địa hình chính xác năm 938;
vị trí chính xác trận địa cọc năm 938 hiện chưa được khảo cổ học xác định.

Chạy (Blender 5.x, hoặc module bpy==5.3.* trong Python 3.13):
  blender -b -P battle_938.py -- [tùy chọn]        |   python3 battle_938.py [tùy chọn]
    --quality hq|fine|final|preview|draft   độ phân giải/samples (mặc định final = 540x960, 10 spp + OIDN)
    --lite                                  hình học thưa để thử nhanh
    --no-save / --save PATH                 lưu battle_938.blend (nén)
    --stills 75,240,430 --out DIR           render ảnh thử
    --render --frames 1-900 --out DIR       render PNG sequence (có thể chạy song song, use_placeholder)
    --text-pass --text-out DIR              render lớp chữ RGBA 1080x1920
  Sau đó: python3 audio.py && python3 make_video.py   → battle_938.mp4
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from bpy_extras import anim_utils
from bpy_extras.object_utils import world_to_camera_view

ROOT = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


# =============================================================================
# 0. CẤU HÌNH
# =============================================================================
FPS = 30
F_START, F_END = 1, 900
RES_X, RES_Y = 1080, 1920
SCENES = {"S1": (1, 150), "S2": (151, 330), "S3": (331, 540), "S4": (541, 780), "S5": (781, 900)}
SHOTS = [("SH1", 1, 150), ("SH2", 151, 330), ("SH3", 331, 540), ("SH4a", 541, 600),
         ("SH4b", 601, 655), ("SH4c", 656, 705), ("SH4d", 706, 780), ("SH5", 781, 900)]
SHOT_RANGE = {n: (a, b) for n, a, b in SHOTS}

# res = độ phân giải render cảnh 3D (sau đó upscale lanczos lên 1080x1920 khi ghép video);
# lớp chữ luôn render riêng ở 1080x1920 để sắc nét. "hq" = render thẳng 1080x1920 (máy mạnh/GPU).
QUALITY = {
    "hq":      dict(res=(1080, 1920), samples=32, thresh=0.03, min_samples=12, mblur=True),
    "fine":    dict(res=(720, 1280), samples=16, thresh=0.045, min_samples=6, mblur=True),
    "final":   dict(res=(540, 960), samples=10, thresh=0.06, min_samples=4, mblur=True),
    "preview": dict(res=(540, 960), samples=8, thresh=0.06, min_samples=4, mblur=False),
    "draft":   dict(res=(270, 480), samples=6, thresh=0.12, min_samples=2, mblur=False),
}


def get_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--quality", choices=list(QUALITY), default="final")
    p.add_argument("--lite", action="store_true", help="hình học thưa hơn để thử nhanh")
    p.add_argument("--no-save", action="store_true")
    p.add_argument("--save", default=os.path.join(ROOT, "battle_938.blend"))
    p.add_argument("--stills", default=None, help="danh sách frame render thử, ví dụ 1,75,150")
    p.add_argument("--render", action="store_true", help="render animation (PNG sequence)")
    p.add_argument("--frames", default=None, help="khoảng frame khi --render, ví dụ 1-900")
    p.add_argument("--out", default=os.path.join(ROOT, "render", "frames"))
    p.add_argument("--no-bake", action="store_true")
    p.add_argument("--text-pass", action="store_true", help="render lớp chữ RGBA 1080x1920 vào --text-out")
    p.add_argument("--text-out", default=os.path.join(ROOT, "render", "text"))
    return p.parse_known_args(argv)[0]


ARGS = get_args()
LITE = ARGS.lite
Q = QUALITY[ARGS.quality]
RNG = np.random.default_rng(938)


# =============================================================================
# 1. NOISE (numpy) & TIỆN ÍCH TOÁN
# =============================================================================
def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def _hash(ix, iy, seed):
    h = (ix * np.int64(73856093)) ^ (iy * np.int64(19349663)) ^ np.int64(seed * 83492791 + 1013)
    h = (h ^ (h >> 13)) * np.int64(1274126177)
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float64) / 65535.0


def vnoise(x, y, seed=0):
    xi = np.floor(x); yi = np.floor(y)
    xf = x - xi; yf = y - yi
    xi = xi.astype(np.int64); yi = yi.astype(np.int64)
    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
    a = _hash(xi, yi, seed); b = _hash(xi + 1, yi, seed)
    c = _hash(xi, yi + 1, seed); d = _hash(xi + 1, yi + 1, seed)
    return (a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v) * 2.0 - 1.0


def fbm(x, y, octaves=4, seed=0, lac=2.03, gain=0.5):
    x = np.asarray(x, float); y = np.asarray(y, float)
    s = np.zeros_like(x); amp = 1.0; norm = 0.0
    c, sn = math.cos(0.5), math.sin(0.5)
    for o in range(octaves):
        s += amp * vnoise(x, y, seed + o * 17)
        norm += amp
        x, y = (x * c - y * sn) * lac + 5.2, (x * sn + y * c) * lac + 1.3
        amp *= gain
    return s / norm


def ridged(x, y, octaves=4, seed=0):
    x = np.asarray(x, float); y = np.asarray(y, float)
    s = np.zeros_like(x); amp = 1.0; norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(vnoise(x, y, seed + o * 31))
        s += amp * n * n; norm += amp
        x, y = x * 2.1 + 3.7, y * 2.1 + 9.1
        amp *= 0.5
    return s / norm


def ease_io(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = np.clip(t, 0, 1)
    return 1 - (1 - t) ** 2.2


def ease_in(t):
    t = np.clip(t, 0, 1)
    return t ** 2.0


EASES = {"io": ease_io, "out": ease_out, "in": ease_in, "lin": lambda t: np.clip(t, 0, 1)}


def hermite_path(keys, frames):
    """keys: list of (frame, value(np.array)). Catmull-Rom tangents, tiếp tuyến 0 ở hai đầu
    (tự nhiên có ease-in/ease-out). Trả về mảng (len(frames), dim)."""
    ks = sorted(keys, key=lambda k: k[0])
    t = np.array([k[0] for k in ks], float)
    P = np.array([np.atleast_1d(np.asarray(k[1], float)) for k in ks])
    n = len(ks)
    M = np.zeros_like(P)
    for i in range(1, n - 1):
        M[i] = (P[i + 1] - P[i - 1]) / (t[i + 1] - t[i - 1])
    out = np.zeros((len(frames), P.shape[1]))
    for j, f in enumerate(frames):
        if f <= t[0]:
            out[j] = P[0]; continue
        if f >= t[-1]:
            out[j] = P[-1]; continue
        i = np.searchsorted(t, f) - 1
        h = t[i + 1] - t[i]
        s = (f - t[i]) / h
        h00 = 2 * s ** 3 - 3 * s ** 2 + 1; h10 = s ** 3 - 2 * s ** 2 + s
        h01 = -2 * s ** 3 + 3 * s ** 2; h11 = s ** 3 - s ** 2
        out[j] = h00 * P[i] + h10 * h * M[i] + h01 * P[i + 1] + h11 * h * M[i + 1]
    return out


# =============================================================================
# 2. ĐỊA LÝ MINH HỌA: SÔNG, NHÁNH SÔNG, CỬA BIỂN, THỦY TRIỀU
#    (trục +Y = thượng nguồn/bắc, -Y = biển/nam, +X = đông)
# =============================================================================
def river_cx(y):
    y = np.asarray(y, float)
    return 210.0 * np.sin((y + 600.0) / 1450.0) + 85.0 * np.sin(y / 610.0 + 1.1)


def river_dcx(y):
    y = np.asarray(y, float)
    return 210.0 / 1450.0 * np.cos((y + 600.0) / 1450.0) + 85.0 / 610.0 * np.cos(y / 610.0 + 1.1)


def river_hw(y):
    """Nửa bề rộng sông (m): ~430 m ở khu trận địa, mở rộng thành cửa biển phía nam."""
    y = np.asarray(y, float)
    hw = np.full(y.shape, 215.0)
    hw = hw - 60.0 * np.clip((y - 1800.0) / 6000.0, 0, 1)
    dn = np.clip((-1600.0 - y) / 2900.0, 0, None)
    return np.minimum(hw + 1000.0 * dn ** 1.6, 3500.0)


def coast_y(x):
    x = np.asarray(x, float)
    return -5300.0 + 380.0 * np.sin(x / 2100.0) + 220.0 * np.sin(x / 770.0 + 2.0)


def rpos(y, n):
    """Toạ độ thế giới từ toạ độ sông: y dọc sông, n ∈ [-1,1] theo nửa bề rộng (+ = bờ đông)."""
    y = float(y)
    return np.array([float(river_cx(y)) + n * float(river_hw(y)), y])


def heading_up(y):
    """Góc (rad) của trục +X thuyền khi hướng lên thượng nguồn."""
    return math.atan2(1.0, float(river_dcx(y)))


def water_level(f):
    """Mực nước (m) theo frame: triều lên ở cảnh 1–2, đỉnh triều đầu cảnh 3, triều rút mạnh."""
    f = np.asarray(f, float)
    rise = -0.9 + 0.9 * smoothstep(1, 330, f)
    ebb = -2.65 * smoothstep(395, 545, f) - 0.45 * smoothstep(545, 900, f)
    return np.where(f <= 330, rise, ebb)


def _poly(pts):
    return np.array(pts, float)


# Nhánh sông (polyline, nửa bề rộng đầu/cuối, độ sâu đáy)
CX640, CXm450 = float(river_cx(640)), float(river_cx(-450))
CX4200 = float(river_cx(4200))
EAST_CREEK = _poly([(CX640, 640), (CX640 + 300, 690), (CX640 + 620, 800), (CX640 + 1050, 760),
                    (CX640 + 1500, 930), (CX640 + 2100, 1180), (CX640 + 2900, 1250), (CX640 + 3900, 1600)])
WEST_CREEK = _poly([(CXm450, -450), (CXm450 - 300, -500), (CXm450 - 650, -430), (CXm450 - 1050, -560),
                    (CXm450 - 1550, -480), (CXm450 - 2150, -720), (CXm450 - 2950, -650), (CXm450 - 3900, -900)])
NORTH_FORK = _poly([(CX4200, 4200), (CX4200 - 350, 4700), (CX4200 - 950, 5400), (CX4200 - 1650, 6300),
                    (CX4200 - 2450, 7400), (CX4200 - 3200, 8800)])
CREEKS = [  # (polyline, hw_start, hw_end, depth)
    (EAST_CREEK, 62.0, 38.0, 5.2),
    (WEST_CREEK, 70.0, 42.0, 5.2),
    (NORTH_FORK, 150.0, 110.0, 5.5),
]


def _random_creeks():
    """Lạch triều nhỏ trong rừng ngập mặn (trang trí)."""
    rng = np.random.default_rng(7)
    out = []
    starts = [(-1, -1500), (1, -2200), (-1, 1300), (1, 2400), (-1, 2900), (1, -900), (-1, -3000), (1, 3300)]
    for side, y0 in starts:
        x = float(river_cx(y0)) + side * float(river_hw(y0)) * 0.95
        y = float(y0)
        ang = (0.0 if side > 0 else math.pi) + rng.uniform(-0.5, 0.5)
        pts = [(x, y)]
        for _ in range(9):
            ang += rng.uniform(-0.5, 0.5)
            step = rng.uniform(110, 200)
            x += math.cos(ang) * step; y += math.sin(ang) * step
            pts.append((x, y))
        out.append((_poly(pts), rng.uniform(14, 22), 6.0, 2.6))
    return out


CREEKS += _random_creeks()

ISLANDS = [  # bãi bồi / cù lao ở cửa sông (x, y, R, h)
    (float(river_cx(-3900)) + 380, -3900, 280, 1.3), (float(river_cx(-4350)) - 460, -4350, 400, 1.2),
    (float(river_cx(-3300)) - 190, -3300, 150, 0.9), (float(river_cx(-4800)) + 560, -4800, 330, 1.2),
    (float(river_cx(-5000)) - 150, -5050, 220, 1.0),
]
HILLS = [  # đồi núi đá vôi/đồi thấp (x, y, R, H)
    (-2600, 4200, 900, 85), (-3400, 2500, 700, 60), (2900, 3600, 1100, 120), (3900, 900, 650, 70),
    (-4300, -1800, 800, 55), (4700, -2600, 900, 95), (1500, 7200, 1600, 180), (-1600, 8200, 1400, 150),
    (6200, 5200, 1500, 210), (-6500, 3800, 1700, 190), (-2400, -400, 420, 38), (2600, -1300, 380, 32),
]


def polyline_dist(x, y, P):
    """Khoảng cách tới polyline và tham số dọc (0..1). Có cắt bbox để tăng tốc."""
    d = np.full(x.shape, 1e9)
    s = np.zeros(x.shape)
    seg = np.diff(P, axis=0)
    seglen = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0], np.cumsum(seglen)])
    total = cum[-1]
    for i in range(len(seg)):
        ax, ay = P[i]; bx, by = P[i + 1]
        m = 450.0
        sel = (x > min(ax, bx) - m) & (x < max(ax, bx) + m) & (y > min(ay, by) - m) & (y < max(ay, by) + m)
        if not sel.any():
            continue
        px = x[sel] - ax; py = y[sel] - ay
        t = np.clip((px * seg[i, 0] + py * seg[i, 1]) / (seglen[i] ** 2), 0, 1)
        dd = np.hypot(px - t * seg[i, 0], py - t * seg[i, 1])
        cur = d[sel]
        better = dd < cur
        cur[better] = dd[better]
        d[sel] = cur
        ss = s[sel]
        ss[better] = (cum[i] + t[better] * seglen[i]) / total
        s[sel] = ss
    return d, s


def polyline_point(P, s_m):
    """Điểm & hướng tại khoảng cách s_m (m) dọc polyline."""
    seg = np.diff(P, axis=0)
    seglen = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0], np.cumsum(seglen)])
    s_m = float(np.clip(s_m, 0, cum[-1] - 1e-6))
    i = int(np.searchsorted(cum, s_m, side="right") - 1)
    i = min(max(i, 0), len(seg) - 1)
    t = (s_m - cum[i]) / seglen[i]
    p = P[i] + t * seg[i]
    return p, math.atan2(seg[i, 1], seg[i, 0])


def polyline_length(P):
    return float(np.hypot(*np.diff(P, axis=0).T).sum())


STAKE_ZONE = (-60.0, 240.0)   # dải y của bãi cọc minh họa


def terrain_height(x, y, detail=True):
    x = np.asarray(x, float); y = np.asarray(y, float)
    n_low = fbm(x / 1300.0, y / 1300.0, 5, seed=11)
    n_mid = fbm(x / 240.0, y / 240.0, 4, seed=23)
    land = 1.7 + 1.5 * n_low + 0.5 * n_mid
    cx = river_cx(y); hw = river_hw(y); slope = river_dcx(y)
    t_main = np.abs(x - cx) / np.sqrt(1 + slope ** 2) / hw
    hills = np.zeros_like(x)
    for hx, hy, R, H in HILLS:
        r2 = ((x - hx) ** 2 + (y - hy) ** 2) / (R * R)
        sel = r2 < 9
        if sel.any():
            rid = ridged(x[sel] / 420.0, y[sel] / 420.0, 4, seed=31)
            hills[sel] += H * np.exp(-1.7 * r2[sel]) * (0.72 + 0.45 * rid)
    land = land + hills * smoothstep(1.25, 2.6, t_main)
    # sông chính
    bed = -6.3 + 0.7 * fbm(x / 500.0, y / 500.0, 3, seed=41) - 2.0 * smoothstep(-1800, -5000, y)
    # profile sông: đáy → bãi bùn bờ (0.9 m) → tiếp tục dâng ra xa để không kẹp đất liền
    river = bed + (0.9 - bed) * smoothstep(0.30, 1.18, t_main) + 2.6 * smoothstep(1.15, 2.3, t_main) \
        + 600.0 * smoothstep(2.3, 9.0, t_main)
    z = smin(land, river, 1.4)
    # nhánh sông / lạch triều
    for P, hw0, hw1, depth in CREEKS:
        d, s = polyline_dist(x, y, P)
        cw = hw0 + (hw1 - hw0) * s
        tt = d / cw
        cbed = -depth + (0.8 + depth) * smoothstep(0.22, 1.25, tt) + 300.0 * smoothstep(1.25, 2.0, tt) ** 2
        z = np.where(tt < 2.0, smin(z, cbed, 1.0), z)
    # cù lao / bãi bồi
    for ix, iy, R, H in ISLANDS:
        r = np.hypot(x - ix, y - iy) / R
        sel = r < 2.5
        if sel.any():
            isl = H + 0.5 * fbm(x[sel] / 90.0, y[sel] / 90.0, 3, seed=51) - 4.5 * r[sel] ** 2
            z[sel] = smax(z[sel], isl, 0.8)
    # biển
    coast = coast_y(x)
    sea_w = smoothstep(coast + 250, coast - 450, y)
    sea_floor = -8.0 - 0.004 * np.clip(coast - y, 0, None) + 1.5 * fbm(x / 700.0, y / 700.0, 3, seed=61)
    cap = 400.0 * (1 - sea_w) + sea_floor * sea_w
    z = smin(z, cap, 3.0)
    if detail:
        # gợn cát đáy sông vùng bãi cọc + vi địa hình bùn
        zone = smoothstep(STAKE_ZONE[0] - 160, STAKE_ZONE[0] - 60, y) * smoothstep(STAKE_ZONE[1] + 160, STAKE_ZONE[1] + 60, y)
        sel = zone > 0
        if sel.any():
            xs, ys = x[sel], y[sel]
            rip = 0.07 * np.sin((ys + 0.35 * xs) * 2 * np.pi / 1.6 + 2.0 * fbm(xs / 6.0, ys / 6.0, 2, seed=71)) \
                + 0.12 * fbm(xs / 3.0, ys / 3.0, 3, seed=72)
            z[sel] += rip * zone[sel] * smoothstep(-2.0, -3.5, z[sel])
        z += 0.10 * fbm(x / 14.0, y / 14.0, 3, seed=81)
    return z


def depth_ok(x, y, f, draft):
    return float(terrain_height(np.array([x]), np.array([y]))[0]) < float(water_level(f)) - draft - 0.25


# =============================================================================
# 3. TIỆN ÍCH BLENDER: collection, node, mesh, animation
# =============================================================================
COLL = {}


def make_collections(scene):
    for name in ["TERRAIN", "RIVER", "BOATS", "ENVIRONMENT", "LIGHTING", "CAMERAS", "PARTICLES", "TEXT"]:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        COLL[name] = c
    for name, parent in [("_VEG_ASSETS", "ENVIRONMENT"), ("_PARTICLE_ASSETS", "PARTICLES")]:
        c = bpy.data.collections.new(name)
        COLL[parent].children.link(c)
        COLL[name] = c


def layer_coll(vl, name):
    def rec(lc):
        if lc.collection.name == name:
            return lc
        for ch in lc.children:
            r = rec(ch)
            if r:
                return r
    return rec(vl.layer_collection)


def link(obj, coll):
    COLL[coll].objects.link(obj) if isinstance(coll, str) else coll.objects.link(obj)
    return obj


def new_obj(name, data, coll):
    ob = bpy.data.objects.new(name, data)
    link(ob, coll)
    return ob


def new_material(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m


class NT:
    """Helper dựng node tree gọn."""

    def __init__(self, tree):
        self.t = tree; self.N = tree.nodes; self.L = tree.links

    def set(self, sock, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.L.new(val, sock)
        elif val is not None:
            if isinstance(val, (tuple, list)) and len(val) == 3 and getattr(sock, "type", "") == "RGBA":
                val = tuple(val) + (1.0,)
            sock.default_value = val

    def node(self, typ, inputs=None, **attrs):
        n = self.N.new(typ)
        for k, v in attrs.items():
            setattr(n, k, v)
        if inputs:
            for k, v in inputs.items():
                self.set(n.inputs[k], v)
        return n

    def link(self, a, b):
        self.L.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if c is not None:
            self.set(n.inputs[2], c)
        return n.outputs[0]

    def mixc(self, fac, a, b, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.set(n.inputs[0], fac); self.set(n.inputs[6], a); self.set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="FLOAT")
        self.set(n.inputs[0], fac); self.set(n.inputs[2], a); self.set(n.inputs[3], b)
        return n.outputs[0]

    def maprange(self, v, a, b, c, d, clamp=True, interp="LINEAR"):
        n = self.node("ShaderNodeMapRange", interpolation_type=interp, clamp=clamp)
        self.set(n.inputs[0], v)
        for i, val in zip((1, 2, 3, 4), (a, b, c, d)):
            self.set(n.inputs[i], val)
        return n.outputs[0]

    def ramp(self, fac, stops, interp="LINEAR"):
        n = self.node("ShaderNodeValToRGB")
        n.color_ramp.interpolation = interp
        els = n.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position = stops[0][0]; els[0].color = tuple(stops[0][1]) + ((1.0,) if len(stops[0][1]) == 3 else ())
        for pos, col in stops[1:]:
            e = els.new(pos); e.color = tuple(col) + ((1.0,) if len(col) == 3 else ())
        self.set(n.inputs[0], fac)
        return n.outputs[0]

    def noise(self, vec=None, scale=5.0, detail=4.0, rough=0.5, w=None, dim="3D", distort=0.0):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dim)
        if vec is not None:
            self.set(n.inputs["Vector"], vec)
        self.set(n.inputs["Scale"], scale)
        self.set(n.inputs["Detail"], detail)
        self.set(n.inputs["Roughness"], rough)
        self.set(n.inputs["Distortion"], distort)
        if w is not None:
            self.set(n.inputs["W"], w)
        return n

    def vmath(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if scale is not None:
            self.set(n.inputs[3], scale)
        return n

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ"); self.set(n.inputs[0], v); return n

    def comb(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.set(n.inputs[0], x); self.set(n.inputs[1], y); self.set(n.inputs[2], z)
        return n.outputs[0]

    def bump(self, height, strength=0.3, dist=0.1, normal=None):
        n = self.node("ShaderNodeBump")
        self.set(n.inputs["Strength"], strength)
        self.set(n.inputs["Distance"], dist)
        self.set(n.inputs["Height"], height)
        if normal is not None:
            self.set(n.inputs["Normal"], normal)
        return n.outputs[0]

    def principled(self, base=None, rough=0.5, metal=0.0, normal=None, spec=0.5, alpha=None, sss=None,
                   emission=None, emission_strength=None, coat=None):
        n = self.node("ShaderNodeBsdfPrincipled")
        self.set(n.inputs["Base Color"], base)
        self.set(n.inputs["Roughness"], rough)
        self.set(n.inputs["Metallic"], metal)
        self.set(n.inputs["Specular IOR Level"], spec)
        if normal is not None:
            self.set(n.inputs["Normal"], normal)
        if alpha is not None:
            self.set(n.inputs["Alpha"], alpha)
        if sss is not None:
            self.set(n.inputs["Subsurface Weight"], sss)
        if emission is not None:
            self.set(n.inputs["Emission Color"], emission)
            self.set(n.inputs["Emission Strength"], emission_strength if emission_strength is not None else 1.0)
        if coat is not None:
            self.set(n.inputs["Coat Weight"], coat)
        return n.outputs[0]

    def out_material(self, surface=None, volume=None, displacement=None):
        o = self.node("ShaderNodeOutputMaterial", target="ALL")
        if surface is not None:
            self.link(surface, o.inputs["Surface"])
        if volume is not None:
            self.link(volume, o.inputs["Volume"])
        if displacement is not None:
            self.link(displacement, o.inputs["Displacement"])
        return o

    def geo(self):
        return self.node("ShaderNodeNewGeometry")

    def texco(self):
        return self.node("ShaderNodeTexCoord")

    def objinfo(self):
        return self.node("ShaderNodeObjectInfo")

    def attr(self, name, kind="OBJECT"):
        return self.node("ShaderNodeAttribute", attribute_type=kind, attribute_name=name)

    def value(self, v, name=None):
        n = self.node("ShaderNodeValue")
        n.outputs[0].default_value = v
        if name:
            n.name = name; n.label = name
        return n


# ---------- mesh builder ----------
_ICO_CACHE = {}


def ico_data(subdiv):
    if subdiv not in _ICO_CACHE:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        V = np.array([v.co[:] for v in bm.verts])
        F = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        _ICO_CACHE[subdiv] = (V, F)
    return _ICO_CACHE[subdiv]


def _basis(axis):
    a = Vector(axis).normalized()
    t = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = a.cross(t).normalized()
    v = a.cross(u).normalized()
    return a, u, v


class MB:
    def __init__(self):
        self.V = []; self.F = []; self.M = []; self.UV = []; self.S = []

    def add_verts(self, pts):
        b = len(self.V)
        self.V.extend([tuple(map(float, p)) for p in pts])
        return b

    def face(self, idx, mat, uv=None, smooth=False):
        self.F.append(tuple(idx)); self.M.append(mat); self.UV.append(uv); self.S.append(smooth)

    def grid(self, P, mat, smooth=True, flip=False, close_u=False, uv=True):
        P = np.asarray(P, float)
        nu, nv = P.shape[:2]
        b = self.add_verts(P.reshape(-1, 3))
        iu = nu if close_u else nu - 1
        for i in range(iu):
            i2 = (i + 1) % nu
            for j in range(nv - 1):
                a = b + i * nv + j; bb = b + i2 * nv + j; c = b + i2 * nv + j + 1; d = b + i * nv + j + 1
                q = (a, d, c, bb) if flip else (a, bb, c, d)
                uvs = None
                if uv:
                    u0, u1 = i / max(nu - 1, 1), (i + 1) / max(nu - 1, 1)
                    v0, v1 = j / (nv - 1), (j + 1) / (nv - 1)
                    uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)] if flip else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                self.face(q, mat, uvs, smooth)
        return b

    def box(self, center, size, mat, rot_z=0.0, M=None, smooth=False):
        sx, sy, sz = [s / 2 for s in size]
        pts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
               (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        R = Matrix.Rotation(rot_z, 4, "Z")
        T = Matrix.Translation(Vector(center)) @ R
        if M is not None:
            T = M @ T
        b = self.add_verts([T @ Vector(p) for p in pts])
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.face([b + i for i in f], mat, None, smooth)

    def cyl(self, p0, p1, r0, r1, seg, mat, cap0=True, cap1=True, smooth=True, M=None):
        p0 = Vector(p0); p1 = Vector(p1)
        a, u, v = _basis(p1 - p0)
        ring = []
        for p, r in ((p0, r0), (p1, r1)):
            for k in range(seg):
                ang = 2 * math.pi * k / seg
                q = p + (u * math.cos(ang) + v * math.sin(ang)) * r
                ring.append(M @ q if M is not None else q)
        b = self.add_verts(ring)
        for k in range(seg):
            k2 = (k + 1) % seg
            self.face((b + k, b + k2, b + seg + k2, b + seg + k), mat, None, smooth)
        if cap0 and r0 > 0:
            self.face([b + k for k in reversed(range(seg))], mat)
        if cap1 and r1 > 0:
            self.face([b + seg + k for k in range(seg)], mat)

    def ico(self, center, radius, mat, subdiv=2, scale=(1, 1, 1), jitter=0.0, rng=None, M=None, smooth=True):
        V, F = ico_data(subdiv)
        V = V.copy()
        if jitter and rng is not None:
            V *= (1 + jitter * rng.uniform(-1, 1, (len(V), 1)))
        V = V * np.array(scale) * radius + np.array(center)
        if M is not None:
            V = np.array([M @ Vector(p) for p in V])
        b = self.add_verts(V)
        for f in F:
            self.face([b + i for i in f], mat, None, smooth)

    def to_mesh(self, name, materials):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.V, [], self.F)
        me.polygons.foreach_set("material_index", self.M)
        me.polygons.foreach_set("use_smooth", self.S)
        if any(u is not None for u in self.UV):
            uvl = me.uv_layers.new(name="UVMap")
            flat = []
            for f, uv in zip(self.F, self.UV):
                flat.extend(uv if uv is not None else [(0.0, 0.0)] * len(f))
            uvl.data.foreach_set("uv", np.array(flat, np.float32).ravel())
        for m in materials:
            me.materials.append(m)
        me.validate(clean_customdata=False)
        me.update()
        return me


def grid_mesh(name, X, Y, Z):
    ny, nx = Z.shape
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    i = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    quads = np.stack([i, i + 1, i + nx + 1, i + nx], -1).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", quads.ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
    me.update()
    return me


# ---------- animation ----------
IPO = {"CONSTANT": 0, "LINEAR": 1, "BEZIER": 2}


def _channelbag(idblock):
    ad = idblock.animation_data or idblock.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{idblock.name}_Action")
    act = ad.action
    if ad.action_slot is None:
        slot = act.slots.new(id_type=idblock.id_type, name=idblock.name)
        ad.action_slot = slot
    return anim_utils.action_ensure_channelbag_for_slot(act, ad.action_slot)


def keyframes(idblock, data_path, frames, values, interp="LINEAR"):
    """Ghi keyframe hàng loạt (nhanh) — values: (n,) hoặc (n, k)."""
    cb = _channelbag(idblock)
    frames = np.asarray(frames, float)
    vals = np.asarray(values, float)
    if vals.ndim == 1:
        vals = vals[:, None]
    fcs = []
    for i in range(vals.shape[1]):
        fc = cb.fcurves.find(data_path, index=i) or cb.fcurves.new(data_path, index=i)
        kp = fc.keyframe_points
        kp.add(len(frames))
        co = np.empty(2 * len(frames), np.float32)
        co[0::2] = frames; co[1::2] = vals[:, i]
        kp.foreach_set("co", co)
        kp.foreach_set("interpolation", np.full(len(frames), IPO[interp], np.int32))
        fc.update()
        fcs.append(fc)
    return fcs


def fcurve(idblock, data_path, index=0):
    cb = _channelbag(idblock)
    return cb.fcurves.find(data_path, index=index) or cb.fcurves.new(data_path, index=index)


# =============================================================================
# 4. VẬT LIỆU (PBR, procedural)
# =============================================================================
MATS = {}
TIME_NODES = []      # các node "Time" (giây) được keyframe tuyến tính cho shader động


def time_value(n):
    v = n.value(0.0, "Time")
    TIME_NODES.append((n.t, v.name))
    return v.outputs[0]


def mat_terrain():
    m = new_material("M_Terrain"); n = NT(m.node_tree)
    g = n.geo()
    pos = g.outputs["Position"]
    z = n.sep(pos).outputs[2]
    nz = n.sep(g.outputs["Normal"]).outputs[2]
    big = n.noise(pos, scale=0.0035, detail=3, rough=0.62).outputs[0]
    mid = n.noise(pos, scale=0.03, detail=3, rough=0.55).outputs[0]
    fine = n.noise(pos, scale=0.55, detail=3, rough=0.62).outputs[0]
    patch = n.noise(pos, scale=0.012, detail=2, rough=0.5).outputs[0]
    land = n.ramp(big, [(0.30, (0.085, 0.12, 0.035)), (0.48, (0.15, 0.16, 0.06)), (0.62, (0.23, 0.2, 0.1)),
                        (0.75, (0.11, 0.13, 0.05))])
    # tán rừng (sú vẹt/rừng đầm lầy) nhìn từ trên cao: các khóm tối, có gờ nổi để bắt nắng xiên
    clump = n.noise(pos, scale=0.085, detail=2, rough=0.6).outputs[0]
    clump2 = n.noise(pos, scale=0.3, detail=1, rough=0.55).outputs[0]
    canopy = n.math("MULTIPLY", n.maprange(clump, 0.36, 0.56, 0, 1), n.maprange(patch, 0.28, 0.42, 0, 1))
    canopy = n.math("MULTIPLY", canopy, n.maprange(z, 0.25, 0.7, 0, 1))
    canopy_c = n.ramp(n.math("ADD", n.math("MULTIPLY", clump, 0.7), n.math("MULTIPLY", clump2, 0.3)),
                      [(0.35, (0.016, 0.03, 0.013)), (0.6, (0.036, 0.06, 0.024)), (0.8, (0.06, 0.085, 0.034))])
    land = n.mixc(canopy, land, canopy_c)
    land = n.mixc(n.maprange(fine, 0.35, 0.75, 0, 0.3), land, (0.05, 0.06, 0.03), "MULTIPLY")
    mud = n.ramp(fine, [(0.35, (0.045, 0.037, 0.028)), (0.65, (0.095, 0.078, 0.056))])
    silt = (0.07, 0.068, 0.055)
    mudc = n.mixc(n.maprange(z, -3.5, -1.0, 0, 1), silt, mud)
    sandf = n.math("MULTIPLY", n.maprange(mid, 0.55, 0.7, 0, 1),
                   n.math("MULTIPLY", n.maprange(n.sep(pos).outputs[1], -2600, -3400, 0, 1),
                          n.maprange(z, -1.2, -0.2, 0, 1)))
    mudc = n.mixc(sandf, mudc, (0.33, 0.29, 0.21))
    f_land = n.maprange(z, 0.35, 1.0, 0, 1)
    col = n.mixc(f_land, mudc, land)
    f_rock = n.math("MULTIPLY", n.maprange(nz, 0.82, 0.55, 0, 1), n.maprange(z, 5, 14, 0, 1))
    rockc = n.ramp(fine, [(0.3, (0.24, 0.235, 0.22)), (0.7, (0.42, 0.41, 0.38))])
    col = n.mixc(f_rock, col, rockc)
    rough = n.mixf(f_land, n.maprange(z, -0.5, 0.35, 0.22, 0.45), 0.88)
    nor = n.bump(fine, strength=0.35, dist=0.15)
    nor = n.bump(n.math("ADD", clump, n.math("MULTIPLY", clump2, 0.35)), strength=n.math("MULTIPLY", canopy, 0.7),
                 dist=2.5, normal=nor)
    bsdf = n.principled(col, rough, normal=nor, spec=0.45)
    n.out_material(bsdf)
    return m


def mat_water(hmaps):
    m = new_material("M_Water"); n = NT(m.node_tree)
    g = n.geo(); pos = g.outputs["Position"]
    t = time_value(n)
    sp = n.sep(pos)
    # sóng: nhiều tầng noise 4D theo thời gian + hướng gió
    drift = n.comb(n.math("MULTIPLY", t, 0.55), n.math("MULTIPLY", t, 0.9), n.math("MULTIPLY", t, 0.12))
    p2 = n.vmath("SUBTRACT", pos, drift).outputs[0]
    # sóng: swell dài (~80 m) + sóng gió (~12 m) + gợn nhỏ (chỉ thấy ở gần camera)
    cam = n.node("ShaderNodeCameraData")
    vd = cam.outputs["View Distance"]
    far = n.maprange(vd, 40.0, 900.0, 0.0, 1.0)            # 0 gần → 1 xa
    near = n.math("SUBTRACT", 1.0, far)
    # noise 3D trôi theo các hướng khác nhau (rẻ hơn 4D ~2 lần) — mặt sóng vẫn biến đổi theo thời gian
    p3 = n.vmath("SUBTRACT", pos, n.comb(n.math("MULTIPLY", t, -0.7), n.math("MULTIPLY", t, 0.45),
                                          n.math("MULTIPLY", t, 0.25))).outputs[0]
    p4 = n.vmath("SUBTRACT", pos, n.comb(n.math("MULTIPLY", t, 0.35), n.math("MULTIPLY", t, 1.6),
                                          n.math("MULTIPLY", t, -0.4))).outputs[0]
    sw = n.noise(p2, scale=0.012, detail=1, rough=0.5).outputs[0]
    r1 = n.noise(p3, scale=0.075, detail=2, rough=0.5).outputs[0]
    r2 = n.noise(p4, scale=0.42, detail=1, rough=0.45).outputs[0]
    wind = n.noise(p2, scale=0.0025, detail=1).outputs[0]
    h = n.math("ADD", n.math("ADD", n.math("MULTIPLY", sw, 2.2), n.math("MULTIPLY", r1, 0.75)),
               n.math("MULTIPLY", r2, n.math("MULTIPLY", near, 0.09)))
    bstr = n.math("MULTIPLY", n.maprange(wind, 0.35, 0.65, 0.55, 1.0), n.maprange(far, 0, 1, 0.16, 0.07))
    nor = n.bump(h, strength=bstr, dist=1.0)
    # độ sâu từ heightmap (để tô màu nước nông/sâu & bọt mép bờ)
    (imgG, bG), (imgL, bL) = hmaps

    def sample(img, b):
        u = n.maprange(sp.outputs[0], b[0], b[1], 0, 1, clamp=False)
        v = n.maprange(sp.outputs[1], b[2], b[3], 0, 1, clamp=False)
        tex = n.node("ShaderNodeTexImage", image=img, interpolation="Linear", extension="EXTEND")
        n.link(n.comb(u, v, 0.0), tex.inputs[0])
        return tex.outputs[0]
    hG = n.sep(sample(imgG, bG)).outputs[0]
    hL = n.sep(sample(imgL, bL)).outputs[0]
    inL = n.math("MULTIPLY",
                 n.math("MULTIPLY", n.maprange(sp.outputs[0], bL[0], bL[0] + 60, 0, 1), n.maprange(sp.outputs[0], bL[1], bL[1] - 60, 0, 1)),
                 n.math("MULTIPLY", n.maprange(sp.outputs[1], bL[2], bL[2] + 60, 0, 1), n.maprange(sp.outputs[1], bL[3], bL[3] - 60, 0, 1)))
    hterr = n.mixf(inL, hG, hL)
    wz = n.sep(n.objinfo().outputs["Location"]).outputs[2]
    depth = n.math("SUBTRACT", wz, hterr)
    col = n.ramp(n.maprange(depth, 0.0, 7.0, 0, 1), [(0.0, (0.10, 0.085, 0.055)), (0.12, (0.06, 0.06, 0.038)),
                                                    (0.45, (0.045, 0.048, 0.03)), (1.0, (0.03, 0.035, 0.024))])
    foam_n = n.noise(p3, scale=0.9, detail=2).outputs[0]
    foam = n.math("MULTIPLY", n.maprange(depth, 0.45, 0.05, 0, 1), n.maprange(foam_n, 0.45, 0.62, 0, 1))
    col = n.mixc(foam, col, (0.42, 0.40, 0.34))
    rough = n.math("ADD", n.math("ADD", n.maprange(wind, 0.3, 0.7, 0.05, 0.1), n.math("MULTIPLY", foam, 0.5)),
                   n.math("MULTIPLY", far, 0.12))
    front = n.principled(col, rough, normal=nor, spec=0.5)
    n.N["Principled BSDF"].inputs["IOR"].default_value = 1.333
    # mặt dưới (nhìn từ dưới nước lên): cửa sổ Snell giả lập + vân sáng caustic
    vor = n.node("ShaderNodeTexVoronoi", feature="SMOOTH_F1", voronoi_dimensions="3D")
    n.link(p3, vor.inputs["Vector"]); vor.inputs["Scale"].default_value = 0.8
    caust = n.maprange(vor.outputs["Distance"], 0.1, 0.6, 1.0, 0.0)
    em = n.node("ShaderNodeEmission")
    n.link(n.mixc(caust, (0.30, 0.42, 0.30), (0.75, 0.86, 0.62)), em.inputs["Color"])
    em.inputs["Strength"].default_value = 2.4
    mix = n.node("ShaderNodeMixShader")
    n.link(g.outputs["Backfacing"], mix.inputs[0]); n.link(front, mix.inputs[1]); n.link(em.outputs[0], mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def mat_volume(name, color, density, aniso=0.5, absorb=None, emission=None):
    m = new_material(name); n = NT(m.node_tree)
    v = n.node("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*color, 1)
    n.set(v.inputs["Density"], density)
    v.inputs["Anisotropy"].default_value = aniso
    if absorb is not None:
        v.inputs["Absorption Color"].default_value = (*absorb, 1)
    n.out_material(volume=v.outputs[0])
    m.cycles.volume_sampling = "MULTIPLE_IMPORTANCE"
    return m, n, v


def mat_haze():
    """Khí quyển xa: volume ĐỒNG NHẤT (mật độ keyframe theo shot). Step rate riêng rất lớn vì
    volume đồng nhất không cần bước nhỏ — giảm mạnh số tia bóng khi ray-marching."""
    m = new_material("M_Haze"); n = NT(m.node_tree)
    dens = n.value(0.00012, "HazeDensity").outputs[0]
    v = n.node("ShaderNodeVolumePrincipled")
    n.set(v.inputs["Density"], dens)
    v.inputs["Color"].default_value = (0.78, 0.82, 0.9, 1)
    v.inputs["Anisotropy"].default_value = 0.6
    n.out_material(volume=v.outputs[0])
    m.cycles.volume_sampling = "EQUIANGULAR"
    m.cycles.volume_step_rate = 40.0
    return m


def mat_mist():
    m = new_material("M_Mist"); n = NT(m.node_tree)
    pos = n.geo().outputs["Position"]
    t = time_value(n)
    sp = n.sep(pos)
    drift = n.comb(n.math("MULTIPLY", t, 2.2), n.math("MULTIPLY", t, 1.1), 0.0)
    p2 = n.vmath("SUBTRACT", pos, drift).outputs[0]
    nz = n.noise(p2, scale=0.006, detail=2, rough=0.55).outputs[0]
    nz2 = n.noise(p2, scale=0.03, detail=1).outputs[0]
    amt = n.value(1.0, "MistAmount").outputs[0]
    wl = n.value(0.0, "WaterZ").outputs[0]
    hz = n.math("MAXIMUM", n.math("SUBTRACT", sp.outputs[2], wl), 0.0)
    prof = n.math("EXPONENT", n.math("DIVIDE", hz, -11.0))
    cover = n.maprange(n.math("ADD", n.math("MULTIPLY", nz, 0.8), n.math("MULTIPLY", nz2, 0.25)), 0.42, 0.7, 0.0, 1.0)
    dens = n.math("MULTIPLY", n.math("MULTIPLY", n.math("MULTIPLY", prof, cover), amt), 0.022)
    v = n.node("ShaderNodeVolumePrincipled")
    n.set(v.inputs["Density"], dens)
    v.inputs["Color"].default_value = (0.92, 0.9, 0.86, 1)
    v.inputs["Anisotropy"].default_value = 0.45
    n.out_material(volume=v.outputs[0])
    m.cycles.volume_sampling = "MULTIPLE_IMPORTANCE"
    return m


def mat_smoke():
    m = new_material("M_Smoke"); n = NT(m.node_tree)
    tc = n.texco()
    oc = tc.outputs["Object"]
    sp = n.sep(oc)
    t = time_value(n)
    h = sp.outputs[2]                                    # 0..1 theo chiều cao cột khói
    bend = n.math("MULTIPLY", n.math("POWER", h, 1.5), 0.55)
    rx = n.math("SUBTRACT", sp.outputs[0], bend)
    r = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", rx, rx), n.math("MULTIPLY", sp.outputs[1], sp.outputs[1])))
    R = n.math("ADD", 0.07, n.math("MULTIPLY", n.math("POWER", h, 0.75), 0.33))
    radial = n.maprange(n.math("DIVIDE", r, R), 1.0, 0.25, 0.0, 1.0, interp="SMOOTHSTEP")
    wpos = n.geo().outputs["Position"]
    rise = n.comb(n.math("MULTIPLY", t, -2.5), 0.0, n.math("MULTIPLY", t, 7.0))
    q = n.vmath("SUBTRACT", wpos, rise).outputs[0]
    nz = n.noise(q, scale=0.045, detail=2, rough=0.6, distort=0.4).outputs[0]
    shape = n.maprange(nz, 0.35, 0.72, 0.0, 1.0)
    fade_top = n.maprange(h, 0.65, 1.0, 1.0, 0.0)
    amt = n.attr("smoke").outputs["Fac"]
    dens = n.math("MULTIPLY", n.math("MULTIPLY", n.math("MULTIPLY", radial, shape), fade_top), amt)
    dens = n.math("MULTIPLY", dens, 0.22)
    v = n.node("ShaderNodeVolumePrincipled")
    n.set(v.inputs["Density"], dens)
    v.inputs["Color"].default_value = (0.16, 0.15, 0.14, 1)
    v.inputs["Anisotropy"].default_value = 0.3
    fire = n.math("MULTIPLY", n.math("MULTIPLY", n.maprange(h, 0.0, 0.06, 1.0, 0.0), radial), amt)
    flick = n.noise(n.vmath("ADD", q, n.comb(0.0, 0.0, n.math("MULTIPLY", t, -9.0))).outputs[0], scale=0.3, detail=1).outputs[0]
    n.set(v.inputs["Emission Strength"], n.math("MULTIPLY", n.math("MULTIPLY", fire, flick), 60.0))
    v.inputs["Emission Color"].default_value = (1.0, 0.38, 0.08, 1)
    n.out_material(volume=v.outputs[0])
    m.cycles.volume_sampling = "MULTIPLE_IMPORTANCE"
    return m


def mat_wood(name, c_dark, c_light, plank=0.32, rough=0.6, trim=None, algae=True, axis="Z", tint_var=0.15):
    m = new_material(name); n = NT(m.node_tree)
    tc = n.texco(); oc = tc.outputs["Object"]
    sp = n.sep(oc)
    coord = {"Z": sp.outputs[2], "X": sp.outputs[0], "Y": sp.outputs[1]}[axis]
    w = n.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    n.link(n.comb(coord, 0.0, 0.0), w.inputs["Vector"])
    w.inputs["Scale"].default_value = 1.0 / plank * 0.16
    w.inputs["Distortion"].default_value = 1.5
    w.inputs["Detail"].default_value = 3
    grain = n.noise(n.vmath("MULTIPLY", oc, (0.25, 3.0, 3.0)).outputs[0], scale=6.0, detail=2, rough=0.6).outputs[0]
    f = n.math("ADD", n.math("MULTIPLY", w.outputs[1], 0.5), n.math("MULTIPLY", grain, 0.6))
    col = n.ramp(f, [(0.25, c_dark), (0.85, c_light)])
    rnd = n.objinfo().outputs["Random"]
    col = n.node("ShaderNodeHueSaturation", inputs={"Hue": n.maprange(rnd, 0, 1, 0.48, 0.52),
                                                     "Value": n.maprange(rnd, 0, 1, 1 - tint_var, 1 + tint_var),
                                                     "Color": col}).outputs[0]
    if trim is not None:
        zc = sp.outputs[2]
        band = n.math("MULTIPLY", n.maprange(zc, trim[0] - 0.02, trim[0], 0, 1), n.maprange(zc, trim[1], trim[1] + 0.02, 1, 0))
        col = n.mixc(band, col, trim[2])
    if algae:
        alg = n.maprange(sp.outputs[2], 0.05, -0.25, 0, 1)
        col = n.mixc(alg, col, (0.03, 0.04, 0.022))
    nor = n.bump(n.math("ADD", w.outputs[1], grain), strength=0.25, dist=0.02)
    n.out_material(n.principled(col, rough, normal=nor, spec=0.35))
    return m


def mat_simple(name, color, rough=0.6, metal=0.0, noise_amt=0.25, scale=8.0, sss=None, spec=0.4, var=0.12):
    m = new_material(name); n = NT(m.node_tree)
    tc = n.texco()
    nz = n.noise(tc.outputs["Object"], scale=scale, detail=2).outputs[0]
    c2 = tuple(c * (1 - noise_amt) for c in color)
    col = n.ramp(nz, [(0.3, c2), (0.7, color)])
    rnd = n.objinfo().outputs["Random"]
    col = n.node("ShaderNodeHueSaturation", inputs={"Value": n.maprange(rnd, 0, 1, 1 - var, 1 + var), "Color": col}).outputs[0]
    nor = n.bump(nz, strength=0.15, dist=0.05)
    n.out_material(n.principled(col, rough, metal=metal, normal=nor, sss=sss, spec=spec))
    return m


def mat_sail(name, c1, c2, battens=7):
    m = new_material(name); n = NT(m.node_tree)
    uv = n.node("ShaderNodeUVMap")
    sp = n.sep(uv.outputs[0])
    v = sp.outputs[1]
    stripes = n.math("FRACT", n.math("MULTIPLY", v, battens))
    batten = n.maprange(stripes, 0.0, 0.05, 1, 0)
    weave = n.noise(n.vmath("MULTIPLY", uv.outputs[0], (40, 40, 1)).outputs[0], scale=3.0, detail=1).outputs[0]
    stain = n.noise(uv.outputs[0], scale=2.5, detail=2).outputs[0]
    col = n.ramp(n.math("ADD", n.math("MULTIPLY", weave, 0.4), n.math("MULTIPLY", stain, 0.6)), [(0.3, c2), (0.75, c1)])
    rnd = n.objinfo().outputs["Random"]
    col = n.node("ShaderNodeHueSaturation", inputs={"Hue": n.maprange(rnd, 0, 1, 0.47, 0.53),
                                                     "Value": n.maprange(rnd, 0, 1, 0.85, 1.12), "Color": col}).outputs[0]
    col = n.mixc(batten, col, (0.05, 0.035, 0.025))
    bsdf = n.principled(col, 0.85, sss=0.0, spec=0.2)
    tr = n.node("ShaderNodeBsdfTranslucent"); n.link(col, tr.inputs["Color"])
    mix = n.node("ShaderNodeMixShader"); mix.inputs[0].default_value = 0.25
    n.link(bsdf, mix.inputs[1]); n.link(tr.outputs[0], mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def mat_flag():
    m = new_material("M_Flag"); n = NT(m.node_tree)
    oi = n.objinfo()
    uv = n.node("ShaderNodeUVMap")
    sp = n.sep(uv.outputs[0])
    border = n.math("MAXIMUM", n.maprange(sp.outputs[1], 0.0, 0.1, 1, 0), n.maprange(sp.outputs[1], 0.9, 1.0, 0, 1))
    base = oi.outputs["Color"]
    col = n.mixc(n.math("MULTIPLY", border, 0.85), base, (0.75, 0.55, 0.12))
    wear = n.noise(uv.outputs[0], scale=4.0, detail=2).outputs[0]
    col = n.mixc(n.maprange(wear, 0.4, 0.8, 0, 0.3), col, (0.1, 0.08, 0.06), "MULTIPLY")
    bsdf = n.principled(col, 0.7, spec=0.25)
    tr = n.node("ShaderNodeBsdfTranslucent"); n.link(col, tr.inputs["Color"])
    mix = n.node("ShaderNodeMixShader"); mix.inputs[0].default_value = 0.35
    n.link(bsdf, mix.inputs[1]); n.link(tr.outputs[0], mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def mat_leaf(name, c1, c2, rough=0.55, trans=0.25):
    m = new_material(name); n = NT(m.node_tree)
    tc = n.texco()
    nz = n.noise(tc.outputs["Object"], scale=2.2, detail=2, rough=0.6).outputs[0]
    fine = n.noise(tc.outputs["Object"], scale=18.0, detail=1).outputs[0]
    col = n.ramp(n.math("ADD", n.math("MULTIPLY", nz, 0.7), n.math("MULTIPLY", fine, 0.3)), [(0.3, c1), (0.75, c2)])
    rnd = n.objinfo().outputs["Random"]
    col = n.node("ShaderNodeHueSaturation", inputs={"Hue": n.maprange(rnd, 0, 1, 0.47, 0.54),
                                                     "Saturation": n.maprange(rnd, 0, 1, 0.85, 1.1),
                                                     "Value": n.maprange(rnd, 0, 1, 0.8, 1.15), "Color": col}).outputs[0]
    nor = n.bump(fine, strength=0.6, dist=0.05)
    bsdf = n.principled(col, rough, normal=nor, spec=0.4)
    tr = n.node("ShaderNodeBsdfTranslucent"); n.link(col, tr.inputs["Color"])
    mix = n.node("ShaderNodeMixShader"); mix.inputs[0].default_value = trans
    n.link(bsdf, mix.inputs[1]); n.link(tr.outputs[0], mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def mat_root():
    m = new_material("M_MangroveRoot"); n = NT(m.node_tree)
    tc = n.texco(); sp = n.sep(tc.outputs["Object"])
    nz = n.noise(tc.outputs["Object"], scale=9.0, detail=2).outputs[0]
    col = n.ramp(nz, [(0.3, (0.08, 0.065, 0.05)), (0.7, (0.2, 0.17, 0.13))])
    mud = n.maprange(sp.outputs[2], 0.9, 0.2, 0, 1)
    col = n.mixc(mud, col, (0.05, 0.04, 0.03))
    n.out_material(n.principled(col, n.mixf(mud, 0.8, 0.35), normal=n.bump(nz, 0.4, 0.03)))
    return m


def mat_foam():
    """Vệt sóng đuôi thuyền: alpha theo noise thế giới × mặt nạ UV × thuộc tính 'wake' của object."""
    m = new_material("M_WakeFoam"); n = NT(m.node_tree)
    pos = n.geo().outputs["Position"]
    t = time_value(n)
    uv = n.node("ShaderNodeUVMap"); sp = n.sep(uv.outputs[0])
    pf = n.vmath("SUBTRACT", pos, n.comb(n.math("MULTIPLY", t, 0.4), n.math("MULTIPLY", t, 0.6), n.math("MULTIPLY", t, 0.3))).outputs[0]
    nz = n.noise(pf, scale=0.9, detail=2, rough=0.6).outputs[0]
    nz2 = n.noise(pf, scale=0.18, detail=1).outputs[0]
    along = n.maprange(sp.outputs[0], 0.0, 1.0, 1.0, 0.0)
    across = n.maprange(n.math("ABSOLUTE", n.math("SUBTRACT", sp.outputs[1], 0.5)), 0.5, 0.15, 0.0, 1.0)
    mask = n.math("MULTIPLY", n.math("MULTIPLY", along, across), n.attr("wake").outputs["Fac"])
    a = n.math("MULTIPLY", n.maprange(n.math("ADD", nz, n.math("MULTIPLY", nz2, 0.4)), 0.55, 0.85, 0, 1), mask, clamp=True)
    bsdf = n.principled((0.62, 0.62, 0.57), 0.55, spec=0.3)
    tr = n.node("ShaderNodeBsdfTransparent")
    mix = n.node("ShaderNodeMixShader")
    n.link(a, mix.inputs[0]); n.link(tr.outputs[0], mix.inputs[1]); n.link(bsdf, mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def mat_text(name, c_top, c_bot, strength=3.2):
    m = new_material(name); n = NT(m.node_tree)
    tc = n.texco()
    gz = n.sep(tc.outputs["Generated"]).outputs[1]
    col = n.mixc(gz, c_bot, c_top)
    em = n.node("ShaderNodeEmission"); n.link(col, em.inputs["Color"]); em.inputs["Strength"].default_value = strength
    tr = n.node("ShaderNodeBsdfTransparent")
    mix = n.node("ShaderNodeMixShader")
    n.link(n.attr("fade").outputs["Fac"], mix.inputs[0]); n.link(tr.outputs[0], mix.inputs[1]); n.link(em.outputs[0], mix.inputs[2])
    n.out_material(mix.outputs[0])
    return m


def build_materials():
    W = mat_wood
    MATS.update(
        terrain=mat_terrain(),
        haze=mat_haze(), mist=mat_mist(), smoke=mat_smoke(), foam=mat_foam(),
        hull_han=W("M_HullHan", (0.022, 0.014, 0.010), (0.075, 0.045, 0.028), trim=(1.15, 1.6, (0.22, 0.03, 0.02))),
        hull_viet=W("M_HullViet", (0.05, 0.036, 0.024), (0.17, 0.12, 0.075), trim=(0.45, 0.6, (0.09, 0.06, 0.035))),
        deck=W("M_Deck", (0.11, 0.075, 0.045), (0.26, 0.19, 0.12), plank=0.25, axis="Y", algae=False),
        castle=W("M_CastleRed", (0.17, 0.025, 0.018), (0.33, 0.06, 0.035), plank=0.5, axis="Z", algae=False, rough=0.45),
        roof=mat_simple("M_Roof", (0.06, 0.07, 0.065), rough=0.55, scale=30.0, noise_amt=0.4),
        sail_han=mat_sail("M_SailHan", (0.42, 0.22, 0.10), (0.22, 0.10, 0.05), battens=7),
        sail_viet=mat_sail("M_SailViet", (0.48, 0.40, 0.26), (0.28, 0.22, 0.13), battens=9),
        mat_canopy=mat_sail("M_Canopy", (0.36, 0.29, 0.17), (0.18, 0.14, 0.08), battens=14),
        flag=mat_flag(),
        cloth_viet=mat_simple("M_ClothViet", (0.07, 0.065, 0.06), scale=20, var=0.35),
        cloth_viet2=mat_simple("M_ClothViet2", (0.16, 0.11, 0.07), scale=20, var=0.3),
        cloth_han=mat_simple("M_ClothHan", (0.2, 0.03, 0.025), scale=20, var=0.25),
        armor=mat_simple("M_Armor", (0.06, 0.055, 0.05), rough=0.4, metal=0.6, scale=40),
        straw=mat_simple("M_Straw", (0.45, 0.37, 0.22), rough=0.8, scale=30, var=0.15),
        skin=mat_simple("M_Skin", (0.33, 0.2, 0.13), rough=0.6, scale=10, sss=0.15, var=0.12),
        metal=mat_simple("M_Iron", (0.09, 0.085, 0.08), rough=0.35, metal=0.9, scale=25),
        shield=mat_simple("M_Shield", (0.3, 0.12, 0.04), rough=0.5, scale=12, var=0.3),
        rope=mat_simple("M_Rope", (0.2, 0.16, 0.1), rough=0.9, scale=30),
        stake=W("M_StakeWood", (0.055, 0.04, 0.028), (0.16, 0.12, 0.08), plank=0.05, axis="X", algae=False, rough=0.75),
        bark=mat_simple("M_Bark", (0.12, 0.1, 0.085), rough=0.85, scale=12, noise_amt=0.5),
        root=mat_root(),
        leaf_mangrove=mat_leaf("M_LeafMangrove", (0.018, 0.045, 0.014), (0.05, 0.1, 0.03), rough=0.4),
        leaf_tree=mat_leaf("M_LeafTree", (0.03, 0.07, 0.02), (0.11, 0.16, 0.04)),
        leaf_palm=mat_leaf("M_LeafNipa", (0.06, 0.1, 0.03), (0.16, 0.2, 0.06), rough=0.45, trans=0.35),
        bamboo=mat_simple("M_Bamboo", (0.2, 0.22, 0.08), rough=0.45, scale=6),
        reed=mat_leaf("M_Reed", (0.12, 0.13, 0.05), (0.3, 0.27, 0.13), rough=0.7),
        rock=mat_simple("M_Rock", (0.2, 0.19, 0.17), rough=0.8, scale=3, noise_amt=0.45),
        limestone=None,
        spray=mat_simple("M_Spray", (0.8, 0.82, 0.8), rough=0.15, scale=2, noise_amt=0.0, spec=0.6),
        title=mat_text("M_TitleGold", (1.0, 0.86, 0.55), (0.82, 0.55, 0.22), 3.4),
        ivory=mat_text("M_TextIvory", (1.0, 0.95, 0.86), (0.92, 0.86, 0.75), 2.6),
    )
    # đá vôi: xám với vệt chảy dọc + rêu xanh trên mặt phẳng
    m = new_material("M_Limestone"); n = NT(m.node_tree)
    g = n.geo(); pos = g.outputs["Position"]
    nz = n.sep(g.outputs["Normal"]).outputs[2]
    streak = n.noise(n.vmath("MULTIPLY", pos, (0.6, 0.6, 0.04)).outputs[0], scale=0.6, detail=3).outputs[0]
    fine = n.noise(pos, scale=0.4, detail=3).outputs[0]
    col = n.ramp(n.math("ADD", n.math("MULTIPLY", streak, 0.6), n.math("MULTIPLY", fine, 0.4)),
                 [(0.3, (0.16, 0.16, 0.15)), (0.55, (0.38, 0.37, 0.34)), (0.8, (0.5, 0.49, 0.45))])
    veg = n.math("MULTIPLY", n.maprange(nz, 0.35, 0.7, 0, 1), n.maprange(fine, 0.35, 0.55, 0, 1))
    col = n.mixc(veg, col, (0.04, 0.075, 0.03))
    n.out_material(n.principled(col, 0.8, normal=n.bump(n.math("ADD", streak, fine), 0.6, 0.6)))
    MATS["limestone"] = m


# =============================================================================
# 5. ĐỊA HÌNH, MẶT NƯỚC, BÃI CỌC, ĐẢO ĐÁ VÔI
# =============================================================================
PATCH = None          # (x0, x1, y0, y1) vùng đáy sông chi tiết cao
STAKES = None         # mảng (N, 3): x, y, độ cao đỉnh cọc
OBJ = {}


def axis_coords(lo, hi, zones, h_far, grow=0.045):
    def h_at(x):
        best = h_far
        for a, b, h in zones:
            d = max(a - x, 0.0, x - b)
            best = min(best, h + d * grow)
        return best
    out = [lo]
    x = lo
    while x < hi:
        x += h_at(x)
        out.append(min(x, hi))
    return np.array(out)


def patch_bounds():
    c = float(river_cx(90))
    return (c - 250.0, c + 250.0, -130.0, 310.0)


def patch_mask(X, Y, margin=30.0):
    x0, x1, y0, y1 = PATCH
    mx = smoothstep(x0, x0 + margin, X) * smoothstep(x1, x1 - margin, X)
    my = smoothstep(y0, y0 + margin, Y) * smoothstep(y1, y1 - margin, Y)
    return mx * my


def build_terrain():
    global PATCH
    PATCH = patch_bounds()
    h = 20.0 if LITE else 8.0
    hf = 320.0 if LITE else 150.0
    xs = axis_coords(-11000, 11000, [(-1700, 1900, h)], hf)
    ys = axis_coords(-17000, 13000, [(-3700, 2700, h)], hf)
    X, Y = np.meshgrid(xs, ys)
    log(f"Terrain grid {len(xs)} x {len(ys)} = {X.size:,} đỉnh")
    Z = terrain_height(X.ravel(), Y.ravel()).reshape(X.shape)
    Z -= 0.55 * patch_mask(X, Y, 18.0)      # nằm dưới patch đáy sông chi tiết
    me = grid_mesh("TerrainMesh", X, Y, Z)
    ob = new_obj("Terrain", me, "TERRAIN")
    me.materials.append(MATS["terrain"])
    vg = ob.vertex_groups.new(name="disp")
    w = smoothstep(0.9, 3.5, Z.ravel()).astype(np.float32)
    idx = np.nonzero(w > 0.001)[0]
    for val in np.unique(np.round(w[idx], 2)):
        sel = idx[np.round(w[idx], 2) == val]
        vg.add(sel.tolist(), float(val), "REPLACE")
    tex = bpy.data.textures.new("TerrainDetail", type="CLOUDS")
    tex.noise_scale = 22.0; tex.noise_depth = 4
    mod = ob.modifiers.new("Displace", "DISPLACE")
    mod.texture = tex; mod.texture_coords = "GLOBAL"; mod.direction = "Z"
    mod.strength = 1.6; mod.mid_level = 0.5; mod.vertex_group = "disp"
    OBJ["terrain"] = ob
    # patch đáy sông chi tiết (bãi cọc, cảnh dưới nước, cảnh sát mặt nước)
    hp = 4.0 if LITE else 1.5
    x0, x1, y0, y1 = PATCH
    px = np.arange(x0, x1 + 1e-6, hp); py = np.arange(y0, y1 + 1e-6, hp)
    PX, PY = np.meshgrid(px, py)
    PZ = terrain_height(PX.ravel(), PY.ravel()).reshape(PX.shape)
    PZ -= 0.7 * (1.0 - patch_mask(PX, PY, 18.0))
    pme = grid_mesh("RiverbedDetailMesh", PX, PY, PZ)
    pob = new_obj("RiverbedDetail", pme, "TERRAIN")
    pme.materials.append(MATS["terrain"])
    log(f"Riverbed patch {PX.size:,} đỉnh")


def build_heightmaps():
    imgs = []
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    for name, b, (w, hh) in [("HM_Global", (-11000, 11000, -17000, 13000), (1024, 1024)),
                             ("HM_Local", (-1700, 1900, -3700, 2700), (768, 1365) if not LITE else (256, 455))]:
        xs = b[0] + (np.arange(w) + 0.5) / w * (b[1] - b[0])
        ys = b[2] + (np.arange(hh) + 0.5) / hh * (b[3] - b[2])
        X, Y = np.meshgrid(xs, ys)
        Z = terrain_height(X.ravel(), Y.ravel(), detail=False).astype(np.float32)
        img = bpy.data.images.new(name, w, hh, float_buffer=True, alpha=False)
        img.colorspace_settings.name = "Non-Color"      # PHẢI đặt trước khi gán pixel (đổi sau sẽ xóa buffer)
        px = np.zeros((Z.size, 4), np.float32)
        px[:, 0] = Z; px[:, 1] = Z; px[:, 2] = Z; px[:, 3] = 1
        img.pixels.foreach_set(px.ravel())
        chk = np.array(img.pixels[:16])
        assert abs(chk[0] - Z[0]) < 1e-3, "heightmap không ghi được pixel"
        path = os.path.join(ROOT, "assets", name + ".exr")
        img.filepath_raw = path
        img.file_format = "OPEN_EXR"
        try:
            img.use_half_precision = True
        except Exception:
            pass
        img.save()
        img.pack()
        imgs.append((img, b))
    return imgs


def build_water():
    me = bpy.data.meshes.new("WaterMesh")
    s = 30000.0
    me.from_pydata([(-s, -s - 5000, 0), (s, -s - 5000, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    ob = new_obj("Water_TidalSurface", me, "RIVER")
    me.materials.append(MATS["water"])
    ob.visible_shadow = False
    f = np.arange(F_START, F_END + 1)
    keyframes(ob, "location", f, np.stack([np.zeros_like(f), np.zeros_like(f), water_level(f)], 1), "LINEAR")
    OBJ["water"] = ob
    # khối nước đục quanh bãi cọc (cho cảnh dưới nước), gắn theo mặt nước
    x0, x1, y0, y1 = PATCH
    mb = MB()
    mb.box(((x0 + x1) / 2, (y0 + y1) / 2, -8.04), (x1 - x0 - 10, y1 - y0 - 10, 16.0), 0)
    uw_mat, _, _ = mat_volume("M_UnderwaterMurk", (0.30, 0.38, 0.22), 0.16, aniso=0.6, absorb=(0.48, 0.55, 0.34))
    uob = new_obj("Underwater_Murk", mb.to_mesh("UnderwaterMurkMesh", [uw_mat]), "RIVER")
    uob.parent = ob
    keyframes(uob, "hide_render", [F_START, 331, 541], [1, 0, 1], "CONSTANT")
    OBJ["underwater"] = uob


def build_stakes():
    """Bãi cọc gỗ minh họa: các hàng cọc nhọn bịt sắt chắn ngang lòng sông."""
    global STAKES
    rng = np.random.default_rng(1938)
    rows = [205, 175, 145, 115, 85, 55, 25, -5, -35]
    mb = MB()
    data = []
    seg = 7
    for ry in rows:
        hw = float(river_hw(ry)); cx = float(river_cx(ry))
        xs = np.arange(cx - 0.74 * hw, cx + 0.74 * hw, 2.7)
        for x in xs:
            x = x + rng.uniform(-0.8, 0.8)
            y = ry + rng.uniform(-2.2, 2.2)
            bed = float(terrain_height(np.array([x]), np.array([y]))[0])
            tip = rng.uniform(-2.45, -1.7)
            if bed > tip - 1.2:
                continue
            r = rng.uniform(0.11, 0.17)
            tilt_ax = rng.normal(0, 0.12); tilt_ay = 0.12 + rng.normal(0, 0.08)   # nghiêng nhẹ về thượng nguồn
            L = tip - (bed - 0.8)
            d = Vector((tilt_ax, tilt_ay, 1.0)).normalized()
            base = Vector((x, y, bed - 0.8))
            top = base + d * (L - 0.55)
            tipp = base + d * L
            mb.cyl(base, top, r * 1.08, r * 0.95, seg, 0, cap0=False, cap1=False)
            mb.cyl(top, tipp, r * 0.95, 0.0, seg, 1, cap0=False, cap1=False)
            data.append((tipp.x, tipp.y, tipp.z))
    me = mb.to_mesh("StakeFieldMesh", [MATS["stake"], MATS["metal"]])
    new_obj("StakeField_Illustrative", me, "RIVER")
    STAKES = np.array(data)
    log(f"Bãi cọc minh họa: {len(STAKES)} cọc / {len(rows)} hàng")


def build_karst():
    rng = np.random.default_rng(55)
    placed = []
    tries = 0
    while len(placed) < 16 and tries < 500:
        tries += 1
        x = rng.uniform(-8000, 8000); y = rng.uniform(-9500, -5900)
        if abs(x - float(river_cx(y))) < 900:
            continue
        if any(math.hypot(x - a, y - b) < 900 for a, b, _, _ in placed):
            continue
        placed.append((x, y, rng.uniform(70, 260), rng.uniform(45, 170)))
    for i, (x, y, R, H) in enumerate(placed):
        nseg, nz = 44, 22
        P = np.zeros((nseg, nz, 3))
        for k in range(nz):
            z = -14 + (H + 14) * k / (nz - 1)
            s = max(z, 0) / H
            for j in range(nseg):
                a = 2 * math.pi * j / nseg
                rr = R * (1 - 0.35 * max(0.0, s - 0.55) / 0.45) * (1 + 0.22 * float(fbm(np.array([math.cos(a) * 1.6 + i * 7]), np.array([math.sin(a) * 1.6 + s * 2.2]), 4, seed=i)[0]))
                rr *= 1 - 0.13 * math.exp(-((z - 0.8) / 2.2) ** 2)
                P[j, k] = (x + math.cos(a) * rr, y + math.sin(a) * rr * 0.85, z)
        mb = MB()
        mb.grid(P, 0, smooth=True, close_u=True, flip=True)
        top = P[:, -1]
        c = top.mean(0) + np.array([0, 0, H * 0.08])
        b = mb.add_verts(list(top) + [c])
        for j in range(nseg):
            mb.face((b + j, b + (j + 1) % nseg, b + nseg), 0, None, True)
        new_obj(f"KarstIsland_{i:02d}", mb.to_mesh(f"KarstMesh_{i:02d}", [MATS["limestone"]]), "ENVIRONMENT")


# =============================================================================
# 6. THỰC VẬT 3D (sú vẹt, dừa nước, cây, tre, lau sậy, đá) — Geometry Nodes instancing
# =============================================================================
def _bez(p0, p1, p2, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def tube(mb, pts, r0, r1, seg, mat):
    for i in range(len(pts) - 1):
        a = r0 + (r1 - r0) * i / (len(pts) - 1); b = r0 + (r1 - r0) * (i + 1) / (len(pts) - 1)
        mb.cyl(pts[i], pts[i + 1], a, b, seg, mat, cap0=False, cap1=(i == len(pts) - 2))


def veg_mangrove(rng):
    mb = MB(); H = rng.uniform(5.5, 8.0)
    lean = rng.normal(0, 0.05, 2)
    top = np.array([lean[0] * H, lean[1] * H, H * 0.55])
    mb.cyl((0, 0, 0.9), top, 0.17, 0.09, 7, 0)
    for i in range(int(rng.integers(9, 14))):
        a = 2 * math.pi * i / 12 + rng.uniform(-0.3, 0.3)
        h0 = rng.uniform(0.6, 2.0); re = rng.uniform(1.0, 2.4)
        p0 = np.array([lean[0] * h0, lean[1] * h0, h0])
        p2 = np.array([math.cos(a) * re, math.sin(a) * re, -0.35])
        p1 = np.array([math.cos(a) * re * 0.45, math.sin(a) * re * 0.45, h0 + 0.45])
        tube(mb, _bez(p0, p1, p2, 6), 0.05, 0.035, 5, 1)
    for j in range(int(rng.integers(4, 7))):
        a = rng.uniform(0, 2 * math.pi); L = rng.uniform(1.4, 2.8)
        st = top * rng.uniform(0.75, 1.0)
        en = st + np.array([math.cos(a) * L, math.sin(a) * L, rng.uniform(0.6, 1.6)])
        mb.cyl(st, en, 0.07, 0.035, 5, 0)
        for _ in range(2):
            c = en + rng.normal(0, 0.5, 3) * np.array([1, 1, 0.4])
            mb.ico(c, rng.uniform(1.0, 1.7), 2, subdiv=2, scale=(1, 1, 0.62), jitter=0.16, rng=rng)
    mb.ico(top + np.array([0, 0, 1.4]), rng.uniform(1.4, 2.0), 2, subdiv=2, scale=(1, 1, 0.6), jitter=0.16, rng=rng)
    return mb, [MATS["bark"], MATS["root"], MATS["leaf_mangrove"]]


def veg_nipa(rng):
    mb = MB()
    nf = int(rng.integers(10, 15))
    for k in range(nf):
        a = 2 * math.pi * k / nf + rng.uniform(-0.25, 0.25)
        L = rng.uniform(4.0, 7.0); el = math.radians(rng.uniform(52, 76)); droop = rng.uniform(0.8, 2.0)
        ns = 14; P = np.zeros((ns, 3, 3))
        d = np.array([math.cos(a), math.sin(a)])
        side = np.array([-d[1], d[0]])
        for i in range(ns):
            t = i / (ns - 1)
            c = np.array([d[0] * L * math.cos(el) * t, d[1] * L * math.cos(el) * t, L * math.sin(el) * t - droop * t * t])
            w = 0.6 * math.sin(math.pi * t) ** 0.6 + 0.03
            for j, sgn in enumerate((-1, 0, 1)):
                P[i, j] = c + np.array([side[0] * w * sgn, side[1] * w * sgn, 0.12 * (1 - abs(sgn)) * math.sin(math.pi * t)])
        mb.grid(P, 0, smooth=True)
    return mb, [MATS["leaf_palm"]]


def veg_tree(rng):
    mb = MB(); H = rng.uniform(8, 13)
    top = np.array([rng.normal(0, 0.3), rng.normal(0, 0.3), H * 0.55])
    mb.cyl((0, 0, -0.3), top, 0.3, 0.16, 7, 0)
    for j in range(int(rng.integers(3, 5))):
        a = rng.uniform(0, 2 * math.pi); L = rng.uniform(2, 3.5)
        en = top + np.array([math.cos(a) * L, math.sin(a) * L, rng.uniform(1.0, 2.5)])
        mb.cyl(top, en, 0.12, 0.05, 5, 0)
        for _ in range(2):
            mb.ico(en + rng.normal(0, 0.8, 3), rng.uniform(1.8, 2.8), 1, subdiv=2, scale=(1, 1, 0.75), jitter=0.2, rng=rng)
    mb.ico(top + np.array([0, 0, 2.8]), rng.uniform(2.5, 3.5), 1, subdiv=2, scale=(1, 1, 0.7), jitter=0.2, rng=rng)
    return mb, [MATS["bark"], MATS["leaf_tree"]]


def veg_bamboo(rng):
    mb = MB()
    for k in range(int(rng.integers(16, 26))):
        r = rng.uniform(0, 0.9); a = rng.uniform(0, 2 * math.pi)
        b = np.array([math.cos(a) * r, math.sin(a) * r, -0.2])
        H = rng.uniform(8, 13); out = rng.uniform(0.5, 2.5)
        p2 = b + np.array([math.cos(a) * out * 1.6, math.sin(a) * out * 1.6, H])
        p1 = b + np.array([math.cos(a) * out * 0.3, math.sin(a) * out * 0.3, H * 0.6])
        pts = _bez(b, p1, p2, 5)
        tube(mb, pts, 0.06, 0.035, 5, 0)
        for t in (2, 3, 4):
            mb.ico(pts[t] + rng.normal(0, 0.3, 3), rng.uniform(0.7, 1.2), 1, subdiv=1, scale=(1, 1, 1.5), jitter=0.25, rng=rng)
    return mb, [MATS["bamboo"], MATS["leaf_tree"]]


def veg_reed(rng):
    mb = MB()
    for k in range(int(rng.integers(14, 24))):
        a = rng.uniform(0, 2 * math.pi); L = rng.uniform(1.0, 2.0); lean = rng.uniform(0.1, 0.5)
        d = np.array([math.cos(a), math.sin(a)])
        w = 0.035
        base = np.array([d[0] * 0.15, d[1] * 0.15, -0.1])
        mid = base + np.array([d[0] * lean * L * 0.3, d[1] * lean * L * 0.3, L * 0.55])
        tip = base + np.array([d[0] * lean * L, d[1] * lean * L, L])
        s = np.array([-d[1], d[0], 0]) * w
        b0 = mb.add_verts([base - s, base + s, mid + s * 0.7, mid - s * 0.7, tip])
        mb.face((b0, b0 + 1, b0 + 2, b0 + 3), 0); mb.face((b0 + 3, b0 + 2, b0 + 4), 0)
    return mb, [MATS["reed"]]


def veg_rock(rng):
    mb = MB()
    mb.ico((0, 0, 0), 1.0, 0, subdiv=2, scale=(1, rng.uniform(0.6, 0.9), rng.uniform(0.4, 0.65)), jitter=0.22, rng=rng)
    return mb, [MATS["rock"]]


def make_asset_collection(name, builder, n, seed):
    c = bpy.data.collections.new(name)
    COLL["_VEG_ASSETS"].children.link(c)
    rng = np.random.default_rng(seed)
    for i in range(n):
        mb, mats = builder(rng)
        ob = bpy.data.objects.new(f"{name}_{i}", mb.to_mesh(f"{name}_{i}_Mesh", mats))
        c.objects.link(ob)
    return c


def scatter_gn_group():
    ng = bpy.data.node_groups.new("GN_ScatterInstances", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Collection", in_out="INPUT", socket_type="NodeSocketCollection")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = NT(ng)
    gin = n.node("NodeGroupInput"); gout = n.node("NodeGroupOutput")
    ci = n.node("GeometryNodeCollectionInfo", transform_space="ORIGINAL")
    n.link(gin.outputs[1], ci.inputs["Collection"])
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    rot = n.node("GeometryNodeInputNamedAttribute", data_type="FLOAT"); rot.inputs["Name"].default_value = "rotz"
    sca = n.node("GeometryNodeInputNamedAttribute", data_type="FLOAT"); sca.inputs["Name"].default_value = "scale"
    var = n.node("GeometryNodeInputNamedAttribute", data_type="INT"); var.inputs["Name"].default_value = "variant"
    iop = n.node("GeometryNodeInstanceOnPoints")
    n.link(gin.outputs[0], iop.inputs["Points"])
    n.link(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    n.link(var.outputs["Attribute"], iop.inputs["Instance Index"])
    n.link(n.comb(0.0, 0.0, rot.outputs["Attribute"]), iop.inputs["Rotation"])
    n.link(sca.outputs["Attribute"], iop.inputs["Scale"])
    n.link(iop.outputs[0], gout.inputs[0])
    return ng


def scatter_object(name, coll_name, asset_coll, P, rotz, scale, variant):
    me = bpy.data.meshes.new(name + "_Points")
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", P.astype(np.float32).ravel())
    for an, typ, arr in (("rotz", "FLOAT", rotz), ("scale", "FLOAT", scale), ("variant", "INT", variant)):
        a = me.attributes.new(an, typ, "POINT")
        a.data.foreach_set("value", arr.astype(np.int32 if typ == "INT" else np.float32))
    me.update()
    ob = new_obj(name, me, coll_name)
    mod = ob.modifiers.new("Scatter", "NODES")
    if "gn_scatter" not in OBJ:
        OBJ["gn_scatter"] = scatter_gn_group()
    mod.node_group = OBJ["gn_scatter"]
    set_modifier_input(mod, "Collection", asset_coll)
    return ob


def set_modifier_input(mod, name, value):
    """Gán giá trị input của modifier Geometry Nodes (API Blender 5.x, fallback 4.x)."""
    ident = mod.node_group.interface.items_tree[name].identifier
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        getattr(props.inputs, ident).value = value
    else:
        mod[ident] = value


def sample_points(n_cand, bounds, density_fn, rng, max_n=None):
    x = rng.uniform(bounds[0], bounds[1], n_cand); y = rng.uniform(bounds[2], bounds[3], n_cand)
    z = terrain_height(x, y)
    p = density_fn(x, y, z)
    keep = rng.random(n_cand) < p
    x, y, z = x[keep], y[keep], z[keep]
    if max_n is not None and len(x) > max_n:
        sel = rng.choice(len(x), max_n, replace=False)
        x, y, z = x[sel], y[sel], z[sel]
    return np.stack([x, y, z], 1)


def build_vegetation():
    rng = np.random.default_rng(2024)
    k = 0.25 if LITE else 1.0
    A = {
        "mangrove": make_asset_collection("VEG_Mangrove", veg_mangrove, 5, 1),
        "nipa": make_asset_collection("VEG_NipaPalm", veg_nipa, 3, 2),
        "tree": make_asset_collection("VEG_Tree", veg_tree, 4, 3),
        "bamboo": make_asset_collection("VEG_Bamboo", veg_bamboo, 2, 4),
        "reed": make_asset_collection("VEG_Reed", veg_reed, 3, 5),
        "rock": make_asset_collection("VEG_Rock", veg_rock, 4, 6),
    }
    dense = (-1700, 1900, -3700, 2700)
    outer = (-9000, 9000, -5800, 10500)

    def not_dense(x, y):
        return ~((x > dense[0]) & (x < dense[1]) & (y > dense[2]) & (y < dense[3]))

    def mang(x, y, z):
        return smoothstep(-1.15, -0.55, z) * smoothstep(1.6, 0.85, z) * (0.55 + 0.45 * fbm(x / 70, y / 70, 3, seed=91)) \
            * smoothstep(coast_y(x) - 100, coast_y(x) + 200, y)

    def nipa(x, y, z):
        return smoothstep(-0.6, -0.2, z) * smoothstep(1.4, 0.7, z) * np.clip(fbm(x / 120, y / 120, 3, seed=92) * 2 + 0.2, 0, 1)

    def tree(x, y, z):
        return smoothstep(1.3, 2.2, z) * smoothstep(110, 50, z) * np.clip(fbm(x / 260, y / 260, 4, seed=93) * 2.2 + 0.25, 0, 1)

    def bamboo(x, y, z):
        return smoothstep(1.6, 2.4, z) * smoothstep(12, 6, z) * np.clip(fbm(x / 180, y / 180, 3, seed=94) * 3 - 0.6, 0, 1)

    def reed(x, y, z):
        return smoothstep(0.2, 0.6, z) * smoothstep(2.4, 1.4, z) * np.clip(fbm(x / 40, y / 40, 3, seed=95) * 2 + 0.4, 0, 1)

    sets = [
        ("Veg_Mangroves_Dense", "mangrove", 5, dense, int(900000 * k), mang, (0.75, 1.3), 72000),
        ("Veg_Mangroves_Outer", "mangrove", 5, outer, int(1200000 * k), lambda x, y, z: mang(x, y, z) * 0.35 * not_dense(x, y), (1.0, 1.6), 30000),
        ("Veg_NipaPalms", "nipa", 3, dense, int(500000 * k), lambda x, y, z: nipa(x, y, z) * 0.6, (0.8, 1.25), 18000),
        ("Veg_Trees_Dense", "tree", 4, dense, int(500000 * k), lambda x, y, z: tree(x, y, z) * 0.22, (0.75, 1.25), 26000),
        ("Veg_Trees_Outer", "tree", 4, outer, int(1500000 * k), lambda x, y, z: tree(x, y, z) * 0.06 * not_dense(x, y), (1.0, 1.6), 30000),
        ("Veg_Bamboo", "bamboo", 2, dense, int(300000 * k), lambda x, y, z: bamboo(x, y, z) * 0.25, (0.8, 1.2), 5000),
        ("Veg_Reeds", "reed", 3, (-1400, 1700, -2800, 1800), int(700000 * k), lambda x, y, z: reed(x, y, z) * 0.35, (0.7, 1.4), 26000),
    ]
    total = 0
    for name, key, nv, bounds, ncand, fn, (s0, s1), mx in sets:
        P = sample_points(ncand, bounds, fn, rng, int(mx * k))
        P[:, 2] -= 0.3
        n = len(P)
        total += n
        scatter_object(name, "ENVIRONMENT", A[key], P, rng.uniform(0, 2 * math.pi, n), rng.uniform(s0, s1, n),
                       rng.integers(0, nv, n))
        log(f"  {name}: {n:,}")
    # đá & mảnh gỗ trên đáy sông khu bãi cọc
    x0, x1, y0, y1 = PATCH
    P = sample_points(int(60000 * k), PATCH, lambda x, y, z: smoothstep(-2.5, -3.5, z) * 0.04, rng, 1600)
    P[:, 2] += 0.02
    scatter_object("Riverbed_Rocks", "TERRAIN", A["rock"], P, rng.uniform(0, 6.3, len(P)), rng.uniform(0.15, 0.6, len(P)),
                   rng.integers(0, 4, len(P)))
    log(f"Thực vật: {total:,} instance")


# =============================================================================
# 7. CHIẾN THUYỀN 3D
#    Hệ toạ độ thuyền: +X mũi, +Y mạn trái, +Z lên, gốc ở mặt nước giữa thân.
# =============================================================================
def hull_profile(L, B, draft, fb, bow_rise, stern_rise, style, nu=30, nv=9):
    us = np.linspace(0, 1, nu)
    x = (us - 0.5) * L
    e = np.abs(2 * us - 1)
    if style == "junk":
        hb = B / 2 * (0.40 + 0.60 * np.clip(1 - e ** 2.4, 0, 1) ** 0.55)
        hb = hb * np.where(us > 0.5, 1 - 0.28 * np.clip((us - 0.5) * 2, 0, 1) ** 2.5, 1)
        keel = -draft + draft * 0.75 * np.clip((e - 0.55) / 0.45, 0, 1) ** 1.6
        nexp = 3.2
    else:
        hb = B / 2 * np.clip(1 - e ** 2.0, 0, 1) ** 0.6 + 0.015
        keel = -draft + draft * 0.9 * e ** 3.5
        nexp = 2.2
    sheer = fb + bow_rise * np.clip((us - 0.55) / 0.45, 0, 1) ** 2.2 + stern_rise * np.clip((0.45 - us) / 0.45, 0, 1) ** 2.2
    th = np.linspace(0, 1, nv) * np.pi / 2
    sy = np.sin(th) ** (2 / nexp); sz = 1 - np.cos(th) ** (2 / nexp)
    P = np.zeros((nu, nv, 3))
    P[:, :, 0] = x[:, None]
    P[:, :, 1] = hb[:, None] * sy[None, :]
    P[:, :, 2] = keel[:, None] + (sheer - keel)[:, None] * sz[None, :]
    return P, x, hb, sheer


def add_hull(mb, P, sheer, hull_mat, deck_mat, bulwark=0.0, transom=True):
    nu, nv = P.shape[:2]
    S = P.copy(); S[:, :, 1] *= -1
    mb.grid(P, hull_mat, smooth=True, uv=False)
    mb.grid(S, hull_mat, smooth=True, uv=False, flip=True)
    top_p = P[:, -1]; top_s = S[:, -1]
    deck_lower = 0.35 if bulwark > 0 else 0.0
    dp = top_p.copy(); ds = top_s.copy()
    dp[:, 1] *= 0.96; ds[:, 1] *= 0.96; dp[:, 2] -= deck_lower; ds[:, 2] -= deck_lower
    b = mb.add_verts(list(dp) + list(ds))
    for i in range(nu - 1):
        mb.face((b + i, b + i + 1, b + nu + i + 1, b + nu + i), deck_mat)
    if bulwark > 0:
        for T in (top_p, top_s):
            W = np.stack([T, T + np.array([0, 0, bulwark])], 1)
            mb.grid(W, hull_mat, smooth=False, uv=False)
    if transom:
        for i in (0, nu - 1):
            ring = list(P[i]) + list(S[i][::-1][1:-1])
            bb = mb.add_verts(ring)
            idx = list(range(bb, bb + len(ring)))
            mb.face(idx if i == nu - 1 else idx[::-1], hull_mat)


def sheer_at(x, xs, sheer):
    return float(np.interp(x, xs, sheer))


def hb_at(x, xs, hb):
    return float(np.interp(x, xs, hb))


def add_roof(mb, c, lx, ly, h, over, mat, up=0.35):
    cx, cy, cz = c
    ex, ey = lx / 2 + over, ly / 2 + over
    e = [(cx - ex, cy - ey, cz + up), (cx + ex, cy - ey, cz + up), (cx + ex, cy + ey, cz + up), (cx - ex, cy + ey, cz + up)]
    m = [(cx - ex * 0.5, cy - ey, cz), (cx + ex * 0.5, cy - ey, cz), (cx + ex * 0.5, cy + ey, cz), (cx - ex * 0.5, cy + ey, cz)]
    r = [(cx - lx * 0.32, cy, cz + h), (cx + lx * 0.32, cy, cz + h)]
    b = mb.add_verts(e + m + r)
    E0, E1, E2, E3, M0, M1, M2, M3, R0, R1 = range(b, b + 10)
    for f in [(E0, M0, M1, E1), (M0, R0, R1, M1), (E2, M2, M3, E3), (M2, R1, R0, M3), (E1, M1, R1), (E1, R1, M2, E2),
              (E3, M3, R0), (E3, R0, M0, E0), (E3, E2, E1, E0)]:
        mb.face(f, mat)
    mb.cyl((r[0][0] - 0.3, cy, cz + h), (r[1][0] + 0.3, cy, cz + h), 0.12, 0.12, 6, mat)


def add_pavilion(mb, x0, x1, half_w, z0, height, roof_h, mi, rail=True):
    cx = (x0 + x1) / 2; lx = x1 - x0
    mb.box((cx, 0, z0 + height / 2), (lx * 0.92, half_w * 2 * 0.9, height), mi["castle"])
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((cx + sx * lx / 2, sy * half_w, z0 + height / 2), (0.22, 0.22, height), mi["castle"])
    if rail:
        for sy in (-1, 1):
            mb.box((cx, sy * half_w, z0 + 0.5), (lx, 0.08, 0.08), mi["deck"])
    add_roof(mb, (cx, 0, z0 + height), lx, half_w * 2, roof_h, 0.55, mi["roof"])


def add_junk_sail(mb, mx, mz0, mz1, width, ang, mat, camber=0.08):
    nu, nv = 8, 10
    P = np.zeros((nu, nv, 3))
    d = np.array([-math.cos(ang), -math.sin(ang)])
    nrm = np.array([-d[1], d[0]])
    for j in range(nv):
        t = j / (nv - 1)
        z = mz0 + (mz1 - mz0) * t
        w = width * (0.82 + 0.18 * (1 - t))
        for i in range(nu):
            s = i / (nu - 1)
            a = -0.18 * w + s * w
            c = camber * w * math.sin(math.pi * s) * (0.6 + 0.4 * math.sin(math.pi * t))
            p = np.array([mx, 0.0]) + d * a + nrm * c
            P[i, j] = (p[0], p[1], z + 0.22 * w * s * t)
    mb.grid(P, mat, smooth=True)


def figure(mb, pos, ang, style, mi, rng, seated=False, spear=False, scale=1.0):
    h = 1.62 * scale * rng.uniform(0.94, 1.05)
    M = Matrix.Translation(Vector(pos)) @ Matrix.Rotation(ang, 4, "Z")
    cloth = mi["cloth_han"] if style == "han" else (mi["cloth_viet"] if rng.random() < 0.6 else mi["cloth_viet2"])
    if seated:
        mb.cyl((0, 0, 0), (0.0, 0, 0.42 * h), 0.2, 0.18, 6, cloth, M=M)
        z0 = 0.42 * h - 0.62 * h * 0.5
    else:
        mb.cyl((0, 0, 0), (0, 0, 0.62 * h), 0.19, 0.16, 6, cloth, M=M)
        z0 = 0.0
    mb.cyl((0, 0, z0 + 0.6 * h), (0, 0, z0 + 0.82 * h), 0.16, 0.2, 6, mi["armor"] if style == "han" else cloth, M=M)
    for sy in (-1, 1):
        mb.cyl((0.0, sy * 0.21, z0 + 0.8 * h), (0.18, sy * 0.24, z0 + 0.55 * h), 0.05, 0.045, 5, cloth, M=M)
    mb.ico((0, 0, z0 + 0.9 * h), 0.11, mi["skin"], subdiv=1, M=M)
    if style == "han":
        mb.ico((0, 0, z0 + 0.94 * h), 0.13, mi["armor"], subdiv=1, scale=(1, 1, 0.8), M=M)
        mb.cyl((0, 0, z0 + 1.0 * h), (0, 0, z0 + 1.1 * h), 0.015, 0.0, 4, mi["metal"], M=M)
    else:
        mb.cyl((0, 0, z0 + 0.93 * h), (0, 0, z0 + 1.04 * h), 0.31, 0.0, 9, mi["straw"], cap0=True, M=M)
    if spear:
        mb.cyl((0.25, 0.05, z0 + 0.1), (0.32, 0.05, z0 + h + 1.3), 0.018, 0.016, 4, mi["deck"], M=M)
        mb.cyl((0.32, 0.05, z0 + h + 1.3), (0.33, 0.05, z0 + h + 1.65), 0.035, 0.0, 4, mi["metal"], M=M)


HAN_MATS = ["hull_han", "deck", "castle", "roof", "sail_han", "cloth_han", "armor", "skin", "metal", "shield", "rope",
            "cloth_viet", "cloth_viet2", "straw"]
VIET_MATS = ["hull_viet", "deck", "sail_viet", "mat_canopy", "cloth_viet", "cloth_viet2", "skin", "straw", "metal",
             "armor", "rope", "cloth_han", "castle", "roof", "shield"]


def mat_index(names):
    d = {n: i for i, n in enumerate(names)}
    d["hull"] = d["hull_han"] if "hull_han" in d else d["hull_viet"]
    return d


def build_han_variant(idx, p, damaged=False):
    rng = np.random.default_rng(100 + idx)
    mi = mat_index(HAN_MATS)
    mb = MB()
    L, B = p["L"], p["B"]
    P, xs, hb, sheer = hull_profile(L, B, 1.5, 1.8, 1.3, 3.2, "junk")
    add_hull(mb, P, sheer, mi["hull"], mi["deck"], bulwark=0.75)
    # lầu đuôi (lâu thuyền) nhiều tầng
    x0, x1 = -L / 2 + 0.6, -L / 2 + 0.3 * L
    zb = sheer_at(x0 + 2, xs, sheer) - 0.35
    hw = hb_at((x0 + x1) / 2, xs, hb) * 0.85
    add_pavilion(mb, x0, x1, hw, zb, 2.4, 1.2, mi)
    if p["tiers"] >= 2:
        add_pavilion(mb, x0 + 0.8, x1 - 1.4, hw * 0.7, zb + 2.4 + 0.5, 2.0, 1.0, mi)
    if p.get("fore"):
        fx0, fx1 = L * 0.12, L * 0.3
        add_pavilion(mb, fx0, fx1, hb_at(fx1, xs, hb) * 0.75, sheer_at(fx0, xs, sheer) - 0.35, 1.9, 0.9, mi)
    # bánh lái lớn
    mb.box((-L / 2 - 0.4, 0, -0.3), (1.2, 0.25, 2.8), mi["hull"])
    # khiên dọc mạn
    for x in np.arange(-L * 0.18, L * 0.32, 1.25):
        for sy in (-1, 1):
            y = sy * (hb_at(x, xs, hb) + 0.05)
            z = sheer_at(x, xs, sheer) + 0.38
            mb.cyl((x, y, z), (x, y + sy * 0.06, z), 0.36, 0.36, 10, mi["shield"])
    # cột buồm & buồm có nẹp
    masts = []
    mast_specs = [(L * 0.04, L * 0.78, 0.0)]
    if p["masts"] >= 2:
        mast_specs.append((L * 0.33, L * 0.5, 0.12))
    if p["masts"] >= 3:
        mast_specs.append((-L * 0.22, L * 0.45, -0.05))
    for mx, mh, rake in mast_specs:
        z0 = sheer_at(mx, xs, sheer) - 0.35
        top = (mx + rake * mh, 0, z0 + mh)
        mb.cyl((mx, 0, z0), top, 0.22, 0.12, 8, mi["deck"])
        masts.append(top)
        if damaged and mx == mast_specs[0][0]:
            continue
        sw = mh * (0.62 if mx == mast_specs[0][0] else 0.55)
        add_junk_sail(mb, mx + rake * mh * 0.5, z0 + mh * 0.22, z0 + mh * 0.95, sw, p["sail_ang"] + rng.uniform(-0.1, 0.1), mi["sail_han"])
    if damaged:
        # cột buồm chính gãy đổ nghiêng, buồm rách rủ xuống
        mx = mast_specs[0][0]; z0 = sheer_at(mx, xs, sheer) - 0.35
        mb.cyl((mx, 0, z0 + 3.0), (mx - 5.0, 2.5, z0 + 3.0 + L * 0.55), 0.17, 0.11, 8, mi["deck"])
        P2 = np.zeros((6, 6, 3))
        for i in range(6):
            for j in range(6):
                P2[i, j] = (mx - 1.0 - i * 1.1, 1.0 + j * 0.45 + 0.6 * math.sin(i), z0 + 1.6 + j * 1.4 - 0.4 * i)
        mb.grid(P2, mi["sail_han"])
    # thủy thủ / binh lính
    n = p["crew"]
    for k in range(n):
        x = rng.uniform(-L * 0.15, L * 0.4); y = rng.uniform(-1, 1) * hb_at(x, xs, hb) * 0.7
        figure(mb, (x, y, sheer_at(x, xs, sheer) - 0.35), rng.uniform(0, 6.28), "han", mi, rng, spear=rng.random() < 0.5)
    for k in range(5):
        x = rng.uniform(x0 + 0.5, x1 - 0.5)
        figure(mb, (x, rng.uniform(-1, 1) * hw * 0.5, zb + 2.4 + 0.5 * (p["tiers"] >= 2) * 0 + 0.02), rng.uniform(0, 6.28), "han", mi, rng)
    meta = dict(L=L, B=B, draft=1.5, flag=(masts[0][0], 0.0, masts[0][2] + 0.1), stern=(-L / 2, 0, sheer[0]),
                hb=float(hb.max()))
    me = mb.to_mesh(f"HanShip_V{idx}{'_damaged' if damaged else ''}", [MATS[m] for m in HAN_MATS])
    return me, meta


def oar_bank(xs_r, xs, hb, sheer, side, theta, phi=math.radians(26)):
    mb = MB()
    for x in xs_r:
        piv = np.array([x, side * (hb_at(x, xs, hb) + 0.03), sheer_at(x, xs, sheer) + 0.05])
        d = np.array([math.sin(theta) * math.cos(phi), side * math.cos(theta) * math.cos(phi), -math.sin(phi)])
        a = piv - 0.75 * d; b = piv + 2.6 * d
        mb.cyl(a, b, 0.03, 0.025, 5, 0)
        c = piv + 2.85 * d
        side_v = np.cross(d, [0, 0, 1]); side_v /= np.linalg.norm(side_v)
        up = np.cross(side_v, d)
        R = Matrix((tuple(d), tuple(side_v), tuple(up))).transposed().to_4x4()
        mb.box((0, 0, 0), (0.62, 0.035, 0.2), 0, M=Matrix.Translation(Vector(c)) @ R)
    return mb


def build_viet_variant(idx, p):
    rng = np.random.default_rng(200 + idx)
    mi = mat_index(VIET_MATS)
    mb = MB()
    L, B = p["L"], p["B"]
    P, xs, hb, sheer = hull_profile(L, B, 0.45, 0.65, 1.1, 0.8, "canoe")
    add_hull(mb, P, sheer, mi["hull"], mi["deck"], bulwark=0.0, transom=False)
    # cột mũi & mái chèo lái
    mb.cyl((L / 2 - 0.2, 0, sheer[-1] - 0.2), (L / 2 + 0.25, 0, sheer[-1] + 0.6), 0.09, 0.05, 6, mi["deck"])
    mb.cyl((-L / 2 + 0.8, 0.3, sheer[0] + 0.6), (-L / 2 - 2.2, 0.4, -0.6), 0.045, 0.04, 5, mi["deck"])
    if p.get("canopy"):
        cx0, cx1 = -L * 0.1, L * 0.12
        R = hb_at(0, xs, hb) * 0.95
        Pc = np.zeros((6, 9, 3))
        for i in range(6):
            x = cx0 + (cx1 - cx0) * i / 5
            for j in range(9):
                a = math.pi * j / 8
                Pc[i, j] = (x, R * math.cos(a), sheer_at(x, xs, sheer) + 0.3 + R * 0.85 * math.sin(a))
        mb.grid(Pc, mi["mat_canopy"])
    if p.get("sail"):
        mx = L * 0.16
        z0 = sheer_at(mx, xs, sheer)
        mb.cyl((mx, 0, z0 - 0.2), (mx, 0, z0 + L * 0.42), 0.07, 0.05, 6, mi["deck"])
        add_junk_sail(mb, mx, z0 + 1.0, z0 + L * 0.4, L * 0.26, p.get("sail_ang", 0.75), mi["sail_viet"], camber=0.06)
    # người chèo (ngồi) & lính đứng
    nr = p["rowers"]
    xs_r = np.linspace(-L * 0.3, L * 0.3, nr)
    for x in xs_r:
        for sy in (-1, 1):
            figure(mb, (x, sy * hb_at(x, xs, hb) * 0.45, sheer_at(x, xs, sheer) - 0.25), math.pi, "viet", mi, rng, seated=True)
    for k in range(p["standing"]):
        x = rng.uniform(L * 0.3, L * 0.42) if k < 2 else rng.uniform(-L * 0.45, -L * 0.35)
        figure(mb, (x, rng.uniform(-0.3, 0.3), sheer_at(x, xs, sheer) - 0.2), rng.uniform(-0.6, 0.6), "viet", mi, rng,
               spear=k < 2)
    if p.get("drum"):
        mb.cyl((L * 0.05, 0, sheer_at(0, xs, sheer)), (L * 0.05, 0, sheer_at(0, xs, sheer) + 0.7), 0.45, 0.45, 12, mi["castle"])
    me = mb.to_mesh(f"VietBoat_V{idx}", [MATS[m] for m in VIET_MATS])
    oars = {}
    for side, nm in ((1, "P"), (-1, "S")):
        b0 = oar_bank(xs_r, xs, hb, sheer, side, math.radians(-24))
        b1 = oar_bank(xs_r, xs, hb, sheer, side, math.radians(26))
        ome = b0.to_mesh(f"Oars{nm}_V{idx}", [MATS["deck"]])
        oars[nm] = (ome, np.array(b1.V, np.float32))
    meta = dict(L=L, B=B, draft=0.45, flag=(-L / 2 + 0.6, 0, sheer[0] + 2.8), stern=(-L / 2, 0, sheer[0]),
                hb=float(hb.max()), pivot_z=float(sheer.mean()))
    return me, meta, oars


def flag_mesh(name, w, h):
    nu, nv = 12, 7
    P = np.zeros((nu, nv, 3))
    for i in range(nu):
        for j in range(nv):
            P[i, j] = (-w * i / (nu - 1), 0, -h * j / (nv - 1))
    mb = MB()
    mb.grid(P, 0)
    me = mb.to_mesh(name, [MATS["flag"]])
    return me


def wake_mesh(name, L, hb):
    mb = MB()
    nu, nv = 14, 6
    P = np.zeros((nu, nv, 3))
    for i in range(nu):
        t = i / (nu - 1)
        x = -L / 2 + 0.5 - t * L * 3.2
        w = hb * 0.9 + t * L * 0.75
        for j in range(nv):
            P[i, j] = (x, -w + 2 * w * j / (nv - 1), 0.05)
    mb.grid(P, 0)
    for side in (1, -1):
        Q = np.zeros((nu, 3, 3))
        for i in range(nu):
            t = i / (nu - 1)
            x = L / 2 - t * L * 0.9
            for j in range(3):
                Q[i, j] = (x, side * (hb * (0.25 + 0.75 * min(1, t * 3)) + j * 0.9 * (0.4 + t)), 0.05)
        mb.grid(Q, 0)
    return mb.to_mesh(name, [MATS["foam"]])


HAN_VARIANTS = [
    dict(L=32, B=8.2, masts=3, tiers=2, sail_ang=0.75, fore=True, crew=26),
    dict(L=27, B=7.0, masts=2, tiers=2, sail_ang=0.6, fore=False, crew=20),
    dict(L=24, B=6.4, masts=2, tiers=1, sail_ang=0.9, fore=False, crew=16),
    dict(L=30, B=7.6, masts=3, tiers=1, sail_ang=0.55, fore=True, crew=22),
    dict(L=26, B=6.8, masts=1, tiers=2, sail_ang=0.8, fore=False, crew=18),
    dict(L=34, B=8.6, masts=3, tiers=2, sail_ang=0.7, fore=True, crew=30),
]
VIET_VARIANTS = [
    dict(L=13, B=2.3, rowers=6, standing=3, canopy=False, sail=False),
    dict(L=15, B=2.5, rowers=7, standing=4, canopy=True, sail=False),
    dict(L=12, B=2.1, rowers=5, standing=2, canopy=False, sail=True, sail_ang=0.85),
    dict(L=16.5, B=2.7, rowers=8, standing=4, canopy=False, sail=True, sail_ang=0.7),
    dict(L=14, B=2.4, rowers=6, standing=3, canopy=True, sail=True, sail_ang=0.95),
    dict(L=19, B=3.1, rowers=9, standing=5, canopy=True, sail=True, sail_ang=0.75, drum=True),   # thuyền chỉ huy
]


# =============================================================================
# 8. HẠM ĐỘI & BIÊN ĐẠO CHUYỂN ĐỘNG (theo từng shot; cắt cảnh cho phép nhảy thời gian)
# =============================================================================
FRAMES = np.arange(F_START, F_END + 1)
SHOT_LAST = [b for _, _, b in SHOTS]


class Boat:
    def __init__(self, name, kind, group, variant, meta):
        self.name, self.kind, self.group, self.variant, self.meta = name, kind, group, variant, meta
        self.spec = {}
        self.L = meta["L"]; self.B = meta["B"]; self.draft = meta["draft"]
        self.stuck_tip = None
        self.retreat = False
        self.track = None   # (n_frames, 6): x, y, z, heel, pitch, heading
        self.wake = None

    def set(self, shot, p0, p1=None, h0=None, h1=None, ease="io", f_end=None):
        self.spec[shot] = (np.asarray(p0, float), np.asarray(p1 if p1 is not None else p0, float), h0, h1, ease, f_end)


def shot_of(f):
    for n, a, b in SHOTS:
        if a <= f <= b:
            return n, a, b
    return SHOTS[-1]


def poisson(n, sampler, min_d, rng, existing=(), tries=20000, check=None):
    pts = []
    ex = [(np.asarray(p[:2]), r) for p, r in existing]
    for _ in range(tries):
        if len(pts) >= n:
            break
        p = sampler(rng)
        if any(np.hypot(*(p - q)) < min_d for q in pts):
            continue
        if any(np.hypot(*(p - q)) < r for q, r in ex):
            continue
        if check is not None and not check(p):
            continue
        pts.append(p)
    if len(pts) < n:
        log(f"  ! poisson chỉ đặt được {len(pts)}/{n}")
    return pts


def ang_lerp(a, b, u):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * u


BOATS = []


def build_fleets():
    rng = np.random.default_rng(9380)
    han_meshes = [build_han_variant(i, p) for i, p in enumerate(HAN_VARIANTS)]
    han_damaged = {i: build_han_variant(i, HAN_VARIANTS[i], damaged=True) for i in (0, 1, 3)}
    viet = [build_viet_variant(i, p) for i, p in enumerate(VIET_VARIANTS)]
    flag_han = flag_mesh("FlagHan", 3.4, 2.1)
    flag_viet = flag_mesh("FlagViet", 2.2, 1.4)
    flag_cmd = flag_mesh("FlagCommand", 3.4, 2.2)
    wakes = {}

    # ---------------- vị trí cuối (trận địa) ----------------
    def field_sampler(r):
        return rpos(r.uniform(-20, 185), r.uniform(-0.55, 0.55))

    def trail_sampler(r):
        return rpos(r.uniform(-700, -100), r.uniform(-0.45, 0.45))
    F = poisson(14, field_sampler, 42, rng)
    T = poisson(22, trail_sampler, 46, rng)
    han_final = [(p, "field") for p in F] + [(p, "trail") for p in T]
    han_final.sort(key=lambda q: -q[0][1])
    damaged_ids = set()
    for k, (p, role) in enumerate(han_final):
        v = int(rng.integers(0, len(HAN_VARIANTS)))
        me, meta = han_meshes[v]
        b = Boat(f"HanShip_{k:02d}", "han", role, v, meta)
        b.final = p
        b.drift = rng.uniform(-0.45, 0.45)
        b.turn = (1 if rng.random() < 0.5 else -1) * rng.uniform(2.6, 3.1)
        b.heel_dir = 1 if rng.random() < 0.5 else -1
        b.heel_max = math.radians(rng.uniform(7, 15))
        b.mesh = me
        b.damaged_mesh = han_damaged[v][0] if (v in han_damaged and role == "field" and len(damaged_ids) < 4) else None
        if b.damaged_mesh is not None:
            damaged_ids.add(k)
        BOATS.append(b)
    hans = [b for b in BOATS if b.kind == "han"]
    # độ cao đỉnh cọc dưới mỗi thuyền trong trận địa
    for b in hans:
        hdg = heading_up(b.final[1])
        if b.group == "field":
            d = STAKES[:, :2] - b.final
            along = d[:, 0] * math.cos(hdg) + d[:, 1] * math.sin(hdg)
            across = -d[:, 0] * math.sin(hdg) + d[:, 1] * math.cos(hdg)
            sel = (np.abs(along) < b.L * 0.45) & (np.abs(across) < b.B * 0.35)
            b.stuck_tip = float(STAKES[sel, 2].max()) if sel.any() else None
        b.bed = float(terrain_height(np.array([b.final[0]]), np.array([b.final[1]]))[0])
    # ---------------- đội hình hàng dọc tiến vào cửa sông (cảnh 2) ----------------
    for k, b in enumerate(hans):
        rank, lane = divmod(k, 3)
        y = -2620 - rank * 82 + rng.uniform(-10, 10)
        n = (lane - 1) * 0.21 + rng.uniform(-0.03, 0.03)
        b.col0 = rpos(y, n); b.col1 = rpos(y + 45, n)
    trail = [b for b in hans if b.group == "trail"]
    for i, b in enumerate(trail):
        b.retreat = i % 4 != 3
    for b in hans:
        up = heading_up(b.final[1])
        b.set("SH1", b.col0 + np.array([0, -5200]), h0=heading_up(-7800), h1=heading_up(-7800))
        b.set("SH2", b.col0, b.col1, heading_up(b.col0[1]), heading_up(b.col1[1]), "lin")
        if b.group == "field":
            b.set("SH3", rpos(b.final[1] - 215, (b.final[0] - float(river_cx(b.final[1]))) / float(river_hw(b.final[1]))),
                  b.final, up, up + b.drift * 0.35, "out", f_end=458)
        else:
            b.set("SH3", rpos(b.final[1] - 235, (b.final[0] - float(river_cx(b.final[1]))) / float(river_hw(b.final[1]))),
                  b.final, up, up, "out", f_end=482)
    # ---------------- quân Việt ----------------
    vrng = np.random.default_rng(1009)
    groups = [("lure", 8), ("main", 6), ("east", 20), ("west", 18)]
    k = 0
    for g, n in groups:
        for i in range(n):
            if g == "main" and i == 0:
                v = 5
            else:
                v = int(vrng.integers(0, 5))
            me, meta, oars = viet[v]
            b = Boat(f"VietBoat_{g}_{i:02d}", "viet", g, v, meta)
            b.mesh = me; b.oars_src = oars; b.idx = i
            BOATS.append(b)
            k += 1
    viets = [b for b in BOATS if b.kind == "viet"]
    G = {g: [b for b in viets if b.group == g] for g, _ in groups}
    han_pos_end = [(b.final, b.L * 0.5 + 9) for b in hans]

    def place(boats, shot, sampler, min_d, f_check, focus, move, ease="out", excl=(), head_to_focus=True):
        pts = poisson(len(boats), sampler, min_d, vrng, existing=list(excl),
                      check=lambda p: depth_ok(p[0], p[1], f_check, 0.5))
        for b, p in zip(boats, pts):
            fp = focus(p) if callable(focus) else np.asarray(focus)
            d = fp - p; d = d / (np.linalg.norm(d) + 1e-9)
            p1 = p + d * move
            h = math.atan2(d[1], d[0])
            b.set(shot, p, p1, h, h, ease)
        return pts

    # Lure: dụ địch
    for i, b in enumerate(G["lure"]):
        r, c = divmod(i, 2); n = (-0.12 if c == 0 else 0.12)
        down = heading_up(420) + math.pi
        b.set("SH1", rpos(420 + r * 46, n), rpos(417 + r * 46, n), down, down)
        b.set("SH2", rpos(-1700 + r * 42, n * 0.8), rpos(-1655 + r * 42, n * 0.8), heading_up(-1700), heading_up(-1650), "lin")
        b.set("SH3", rpos(395 + r * 42, n), rpos(428 + r * 42, n), heading_up(400), heading_up(430), "lin")
        b.set("SH4a", rpos(440 + r * 40, n), rpos(436 + r * 40, n), heading_up(440), heading_up(440) + math.pi * (1 if c else -1), "io")
    for i, b in enumerate(G["main"]):
        r, c = divmod(i, 2); n = (-0.15 if c == 0 else 0.15) if i else 0.0
        down = heading_up(760) + math.pi
        p = rpos(760 + r * 60, n)
        for s in ("SH1", "SH2", "SH3"):
            b.set(s, p, p + np.array([0, -2.0]), down, down)
        b.set("SH4a", p, rpos(735 + r * 60, n), down, down, "in")
    for gname, creek in (("east", EAST_CREEK), ("west", WEST_CREEK)):
        for i, b in enumerate(G[gname]):
            s = 285 + i * 24
            (px, py), tang = polyline_point(creek, s)
            off = (11 if i % 2 else -11)
            pp = np.array([px - math.sin(tang) * off, py + math.cos(tang) * off])
            out = tang + math.pi
            for sh in ("SH1", "SH2", "SH3"):
                b.set(sh, pp, pp, out, out)
            (qx, qy), t2 = polyline_point(creek, s - 45)
            q = np.array([qx - math.sin(t2) * off, qy + math.cos(t2) * off])
            (rx_, ry_), t3 = polyline_point(creek, s - 72)
            r_ = np.array([rx_ - math.sin(t3) * off, ry_ + math.cos(t3) * off])
            b.set("SH4a", q, r_, t2 + math.pi, t3 + math.pi, "lin")
    center = rpos(80, 0.0)
    trail_cent = np.mean([b.final for b in trail], 0)
    # SH4b: xông ra tấn công
    north = G["lure"] + G["main"] + G["east"]
    place(G["lure"], "SH4b", lambda r: rpos(r.uniform(330, 420), r.uniform(-0.35, 0.35)), 24, 610, center, 30, "lin")
    ex_n = [(b.spec["SH4b"][0], 24) for b in G["lure"]]
    place(G["main"], "SH4b", lambda r: rpos(r.uniform(470, 560), r.uniform(-0.3, 0.3)), 26, 610, center, 30, "lin", excl=ex_n)
    ex_n += [(b.spec["SH4b"][0], 24) for b in G["main"]]
    place(G["east"], "SH4b", lambda r: rpos(r.uniform(300, 640), r.uniform(0.0, 0.62)), 22, 610, center, 30, "lin", excl=ex_n)
    place(G["west"], "SH4b", lambda r: rpos(r.uniform(-640, -200), r.uniform(-0.55, 0.5)), 22, 610,
          lambda p: min([h.final for h in trail], key=lambda q: np.hypot(*(q - p))), 25, "lin", excl=han_pos_end)
    # SH4c/SH4d: bao vây & áp sát
    for shot, ylo, mv, mind in (("SH4c", (232, 360), 14, 21), ("SH4d", (228, 320), 12, 19)):
        exn = []
        for grp in (G["main"], G["lure"], G["east"]):
            pts = place(grp, shot, lambda r: rpos(r.uniform(*ylo), r.uniform(-0.62, 0.62)), mind, 700, center, mv, "lin", excl=exn)
            exn += [(p, mind) for p in pts]
        place(G["west"], shot, lambda r: rpos(r.uniform(-680, -110), r.uniform(-0.55, 0.55)), mind, 700,
              lambda p: min([h.final for h in trail], key=lambda q: np.hypot(*(q - p))), mv, "lin", excl=han_pos_end)
    # SH5: giữ vị trí phía bắc, cánh tây truy kích xuống hạ lưu
    for b in north:
        p0, p1, h0, h1, _, _ = b.spec["SH4d"]
        b.set("SH5", p1, p1 + (p1 - p0) * 0.4, h1, h1, "out")
    for b in G["west"]:
        p0, p1, h0, h1, _, _ = b.spec["SH4d"]
        y1 = p1[1] - 170
        dn = heading_up(p1[1]) + math.pi
        b.set("SH5", p1, rpos(y1, np.clip((p1[0] - float(river_cx(p1[1]))) / float(river_hw(p1[1])), -0.5, 0.5)), h1, dn, "io")
    log(f"Hạm đội: {len(hans)} thuyền Nam Hán, {len(viets)} thuyền Việt")
    return flag_han, flag_viet, flag_cmd, han_damaged


def han_override(b, f):
    """Tư thế thuyền Nam Hán ở cảnh 4–5 (hàm theo thời gian toàn cục)."""
    up = heading_up(b.final[1])
    if b.group == "field":
        return b.final, up + b.drift * (0.35 + 0.65 * float(smoothstep(458, 900, f)))
    sh = shot_of(f)[0]
    if sh == "SH5" and b.retreat:
        a, z = SHOT_RANGE["SH5"]
        u = float(ease_in((f - a) / (z - a)))
        p0 = b.final + np.array([0, -15.0])
        n = (b.final[0] - float(river_cx(b.final[1]))) / float(river_hw(b.final[1]))
        p1 = rpos(b.final[1] - 15 - 250, n * 0.8)
        return p0 + (p1 - p0) * u, up + b.turn
    k = float(smoothstep(545, 780, f))
    return b.final + np.array([0, -15.0 * k]), up + b.turn * k


def _smooth_rows(a, sigma):
    """Lọc Gauss theo trục thời gian (axis=1), biên 'nearest'."""
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    pad = np.concatenate([np.repeat(a[:, :1], r, 1), a, np.repeat(a[:, -1:], r, 1)], 1)
    out = np.empty_like(a)
    for i in range(a.shape[0]):
        for c in range(a.shape[2]):
            out[i, :, c] = np.convolve(pad[i, :, c], k, mode="valid")
    return out


def _resolve(mobile, fixed, iters, k_fixed, k_self, margin_fixed, margin_self, keep_in_river=True):
    """Đẩy các thuyền `mobile` khỏi vùng an toàn quanh `fixed` và quanh nhau.
    Lực đẩy được làm mượt theo thời gian trong từng shot (không giật hình)."""
    if not mobile:
        return 0.0
    MR = np.array([b.L / 2 for b in mobile])
    orig = np.stack([b.track[:, :2] for b in mobile]).copy()
    o_n = (orig[..., 0] - river_cx(orig[..., 1])) / river_hw(orig[..., 1])
    eye = np.eye(len(mobile), dtype=bool)[:, :, None]
    if fixed:
        FP = np.stack([b.track[:, :2] for b in fixed]); FR = np.array([b.L / 2 for b in fixed])
    for it in range(iters):
        VP = np.stack([b.track[:, :2] for b in mobile])
        push = np.zeros_like(VP)
        if fixed:
            d = VP[:, None] - FP[None]
            dist = np.linalg.norm(d, axis=-1)
            pen = np.clip((FR[None, :, None] + MR[:, None, None]) * k_fixed + margin_fixed - dist, 0, None)
            push += (d / (dist[..., None] + 1e-6) * pen[..., None]).sum(1)
        d = VP[:, None] - VP[None]
        dist = np.linalg.norm(d, axis=-1)
        pen = np.where(eye, 0.0, np.clip((MR[:, None, None] + MR[None, :, None]) * k_self + margin_self - dist, 0, None))
        push += 0.5 * (d / (dist[..., None] + 1e-6) * pen[..., None]).sum(1)
        if not push.any():
            break
        sm = np.zeros_like(push)
        for _, a, z in SHOTS:
            idx = (FRAMES >= a) & (FRAMES <= z)
            sm[:, idx] = _smooth_rows(push[:, idx], 5.0) * 1.6
        new = VP + sm
        if keep_in_river:   # không đẩy thuyền đang ở giữa sông lên bãi bùn
            n = (new[..., 0] - river_cx(new[..., 1])) / river_hw(new[..., 1])
            lim = (np.abs(o_n) <= 0.85) & (np.abs(n) > 0.85)
            new[..., 0] = np.where(lim, river_cx(new[..., 1]) + np.sign(n) * 0.85 * river_hw(new[..., 1]), new[..., 0])
        for bt, P in zip(mobile, new):
            bt.track[:, :2] = P
    moved = np.linalg.norm(np.stack([b.track[:, :2] for b in mobile]) - orig, axis=-1)
    return float(moved.max())


def resolve_collisions():
    hans = [b for b in BOATS if b.kind == "han"]
    viets = [b for b in BOATS if b.kind == "viet"]
    field = [b for b in hans if b.group == "field"]
    trail = [b for b in hans if b.group == "trail"]
    m1 = _resolve(trail, field, 10, 0.9, 0.9, 4.0, 4.0)
    m2 = _resolve(viets, hans, 10, 1.0, 0.8, 5.0, 2.5)
    log(f"Giải va chạm: Nam Hán dịch tối đa {m1:.1f} m, thuyền Việt dịch tối đa {m2:.1f} m")


def compute_tracks():
    for b in BOATS:
        tr = np.zeros((len(FRAMES), 6))
        for j, f in enumerate(FRAMES):
            sh, a, z = shot_of(f)
            if b.kind == "han" and sh in ("SH4a", "SH4b", "SH4c", "SH4d", "SH5"):
                p, h = han_override(b, f)
            else:
                spec = b.spec.get(sh)
                if spec is None:   # giữ tư thế của shot gần nhất trước đó
                    prev = [s for s, _, _ in SHOTS if s in b.spec and SHOT_RANGE[s][1] < f]
                    spec = b.spec[prev[-1]] if prev else b.spec[min(b.spec, key=lambda s: SHOT_RANGE[s][0])]
                    p0, p1, h0, h1, ease, fe = spec
                    p, h = p1, (h1 if h1 is not None else h0)
                else:
                    p0, p1, h0, h1, ease, fe = spec
                    end = fe if fe else z
                    u = float(EASES[ease]((f - a) / max(end - a, 1)))
                    p = p0 + (p1 - p0) * u
                    if h0 is None:
                        d = p1 - p0
                        h = math.atan2(d[1], d[0])
                    else:
                        h = ang_lerp(h0, h1 if h1 is not None else h0, u)
            tr[j, 0:2] = p; tr[j, 5] = h
        b.track = tr
    resolve_collisions()
    for b in BOATS:
        tr = b.track
        wl = water_level(FRAMES)
        z = wl.copy()
        heel = np.zeros_like(wl); pitch = np.zeros_like(wl)
        if b.kind == "han":
            if b.group == "field" and b.stuck_tip is not None:
                ground = b.stuck_tip + b.draft - 0.3
                lift = np.clip(ground - wl, 0, None)
                z = wl + lift * 0.55
                k = np.clip(lift / 1.6, 0, 1)
                heel = b.heel_dir * b.heel_max * k
                pitch = math.radians(3.0) * k * (1 if b.heel_dir > 0 else -1)
                b.lift = lift
            else:
                ground = b.bed + b.draft - 0.45
                lift = np.clip(ground - wl, 0, None) * (FRAMES > 470)
                z = wl + lift * 0.8
                heel = b.heel_dir * math.radians(4) * np.clip(lift / 1.0, 0, 1)
                b.lift = lift
        tr[:, 2] = z; tr[:, 3] = heel; tr[:, 4] = pitch
        tr[:, 5] = np.unwrap(tr[:, 5])
        # tốc độ -> vệt sóng (bỏ qua bước nhảy tại điểm cắt cảnh)
        sp = np.zeros(len(FRAMES))
        d = np.hypot(np.diff(tr[:, 0]), np.diff(tr[:, 1])) * FPS
        sp[1:] = d
        for last in SHOT_LAST[:-1]:
            j = last - F_START + 1
            if j < len(sp):
                sp[j] = sp[j + 1] if j + 1 < len(sp) else 0
        sp = np.convolve(sp, np.ones(7) / 7, mode="same")
        stuck = getattr(b, "lift", np.zeros(len(FRAMES)))
        b.wake = np.clip(sp / (4.5 if b.kind == "viet" else 4.0), 0, 1) * (np.asarray(stuck) < 0.05)
        b.track = tr


def instantiate_boats(flag_han, flag_viet, flag_cmd, han_damaged):
    rng = np.random.default_rng(77)
    wake_cache = {}
    const = set(SHOT_LAST[:-1])
    han_cols = [(0.32, 0.03, 0.02, 1), (0.04, 0.035, 0.03, 1), (0.55, 0.38, 0.04, 1), (0.25, 0.08, 0.03, 1)]
    viet_cols = [(0.6, 0.05, 0.03, 1), (0.72, 0.5, 0.06, 1), (0.5, 0.04, 0.03, 1)]
    for b in BOATS:
        ob = new_obj(b.name, b.mesh, "BOATS")
        ob.rotation_mode = "XYZ"
        tr = b.track
        keyframes(ob, "location", FRAMES, tr[:, 0:3])
        keyframes(ob, "rotation_euler", FRAMES, tr[:, [3, 4, 5]])
        _set_const(ob, const)
        # nhấp nhô theo sóng (F-curve noise)
        cb = _channelbag(ob)
        for path, idx, st, sc in (("location", 2, 0.07 if b.kind == "han" else 0.1, 38), ("rotation_euler", 0, 0.012, 30),
                                  ("rotation_euler", 1, 0.008, 44)):
            fc = cb.fcurves.find(path, index=idx)
            m = fc.modifiers.new("NOISE")
            m.scale = sc; m.strength = st * 2; m.phase = float(rng.uniform(0, 100)); m.offset = float(rng.uniform(0, 100))
        b.obj = ob
        # thân thuyền hư hại (thay ở cảnh 4–5)
        if b.kind == "han" and b.damaged_mesh is not None:
            dob = new_obj(b.name + "_Damaged", b.damaged_mesh, "BOATS")
            dob.parent = ob
            keyframes(ob, "hide_render", [F_START, 541], [0, 1], "CONSTANT")
            keyframes(dob, "hide_render", [F_START, 541], [1, 0], "CONSTANT")
            ob.visible_camera = True
        # cờ
        fm = flag_cmd if (b.kind == "viet" and b.variant == 5) else (flag_han if b.kind == "han" else flag_viet)
        fl = new_obj(b.name + "_Flag", fm, "BOATS")
        fl.parent = b.obj
        fl.location = b.meta["flag"]
        fl.rotation_euler = (math.radians(90), 0, float(rng.uniform(-0.35, 0.35)))
        fl.color = han_cols[int(rng.integers(0, len(han_cols)))] if b.kind == "han" else viet_cols[int(rng.integers(0, len(viet_cols)))]
        if b.kind == "han" and b.damaged_mesh is not None:
            keyframes(fl, "hide_render", [F_START, 541], [0, 1], "CONSTANT")   # cột cờ gãy theo cột buồm
        vg = fl.vertex_groups.new(name="wave")
        for v in fm.vertices:
            vg.add([v.index], float(min(1.0, abs(v.co.x) / 1.2)), "REPLACE")
        w = fl.modifiers.new("Wave", "WAVE")
        w.use_x = True; w.use_y = False; w.use_normal = False; w.use_cyclic = True
        w.height = 0.22; w.width = 1.1; w.narrowness = 1.2; w.speed = 0.09
        w.time_offset = float(rng.uniform(-60, 0)); w.vertex_group = "wave"
        # vệt sóng
        key = (b.kind, b.variant)
        if key not in wake_cache:
            wake_cache[key] = wake_mesh(f"Wake_{b.kind}_{b.variant}", b.L, b.meta["hb"])
        wk = new_obj(b.name + "_Wake", wake_cache[key], "BOATS")
        wk.parent = b.obj
        wk["wake"] = 0.0
        keyframes(wk, '["wake"]', FRAMES[::2], b.wake[::2])
        wk.visible_shadow = False
        # mái chèo (shape key + xoay nhúng nước, lặp chu kỳ)
        if b.kind == "viet":
            per = 40
            ph = int(rng.integers(0, per))
            for nm, side in (("P", 1), ("S", -1)):
                src, key_co = b.oars_src[nm]
                me = src.copy(); me.name = f"{b.name}_Oars{nm}"
                origin = np.array([0, side * b.meta["hb"] * 0.95, b.meta["pivot_z"]], np.float32)
                co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
                me.vertices.foreach_set("co", (co.reshape(-1, 3) - origin).ravel())
                oo = new_obj(f"{b.name}_Oars{nm}", me, "BOATS")
                oo.parent = b.obj; oo.location = origin.tolist()
                oo.shape_key_add(name="Basis")
                sk = oo.shape_key_add(name="Fwd")
                sk.data.foreach_set("co", (key_co - origin).ravel())
                ts = np.arange(0, per + 1, 5) + ph
                ph_t = 2 * np.pi * (ts - ph) / per
                keyframes(me.shape_keys, 'key_blocks["Fwd"].value', ts, 0.5 - 0.5 * np.cos(ph_t), "BEZIER")
                dip = side * math.radians(11) * (0.5 + 0.5 * np.sin(ph_t))
                keyframes(oo, "rotation_euler", ts, np.stack([dip, np.zeros_like(dip), np.zeros_like(dip)], 1), "BEZIER")
                for idb, path in ((me.shape_keys, 'key_blocks["Fwd"].value'), (oo, "rotation_euler")):
                    for fc in _channelbag(idb).fcurves:
                        fc.modifiers.new("CYCLES")


def _set_const(idblock, const_frames):
    """Key cuối mỗi shot = CONSTANT để motion blur không kéo vệt qua điểm cắt cảnh."""
    cb = _channelbag(idblock)
    for fc in cb.fcurves:
        for kp in fc.keyframe_points:
            if int(round(kp.co[0])) in const_frames:
                kp.interpolation = "CONSTANT"


# =============================================================================
# 9. HỆ THỐNG CAMERA (8 shot, nội suy Hermite có ease-in/out, look-at + DOF)
# =============================================================================
CAMS = {}
CAM_TRACKS = {}
CAM_LENS = {}
CAM_SUBJECT = {}     # shot -> thuyền phải luôn nằm trong khung (kiểm tra ở QA)


def bpos(b, f):
    return b.track[int(f) - F_START, :3].copy()


def bhead(b, f):
    return float(b.track[int(f) - F_START, 5])


def fwd(h):
    return np.array([math.cos(h), math.sin(h), 0.0])


def right(h):
    return np.array([math.sin(h), -math.cos(h), 0.0])


def W(f):
    return float(water_level(f))


def P3(xy, z):
    return np.array([float(xy[0]), float(xy[1]), float(z)])


def C(y, n=0.0, z=0.0):
    return P3(rpos(y, n), z)


def make_camera(name, shot, keys, topdown=False, fstop=8.0, focus=None):
    """keys: list (frame, pos, target, lens[, roll_deg])."""
    a, z = SHOT_RANGE[shot]
    fr = np.arange(a, z + 1)
    pos = hermite_path([(k[0], k[1]) for k in keys], fr)
    tgt = hermite_path([(k[0], k[2]) for k in keys], fr)
    lens = hermite_path([(k[0], [k[3]]) for k in keys], fr)[:, 0]
    roll = hermite_path([(k[0], [k[4] if len(k) > 4 else 0.0]) for k in keys], fr)[:, 0]
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "AUTO"; cd.sensor_width = 36.0
    cd.clip_start = 0.08; cd.clip_end = 45000.0
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.aperture_blades = 7
    ob = new_obj(name, cd, "CAMERAS")
    ob.rotation_mode = "XYZ"
    rots = []
    prev = None
    for i in range(len(fr)):
        if topdown:
            e = Euler((0.0, 0.0, math.radians(roll[i])), "XYZ")
        else:
            d = Vector(tgt[i] - pos[i])
            q = d.to_track_quat("-Z", "Y")
            q = q @ Matrix.Rotation(math.radians(roll[i]), 4, "Z").to_quaternion()
            e = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
        prev = e
        rots.append(tuple(e))
    keyframes(ob, "location", fr, pos)
    keyframes(ob, "rotation_euler", fr, np.array(rots))
    keyframes(cd, "lens", fr, lens)
    if focus is None:
        fd = np.linalg.norm(tgt - pos, axis=1)
    else:
        fd = np.array([focus(int(f), pos[i]) for i, f in enumerate(fr)])
    keyframes(cd, "dof.focus_distance", fr, fd)
    CAMS[shot] = ob
    CAM_TRACKS[shot] = (fr, pos, tgt)
    CAM_LENS[shot] = lens
    return ob


def build_cameras():
    G = {}
    for b in BOATS:
        G.setdefault(b.group, []).append(b)
    hans = [b for b in BOATS if b.kind == "han"]
    field = G["field"]
    # ---------- SH1: aerial establishing + fast zoom xuống dòng sông lúc bình minh ----------
    lure_c = np.mean([bpos(b, 150) for b in G["lure"]], 0)
    make_camera("CAM_S1_AerialEstablishing", "SH1", [
        (1, C(-2650, -1.9, 1500), C(-250, 0, 0), 24.0),
        (70, C(-1450, -1.4, 620), C(250, 0, 0), 26.0),
        (122, C(-60, -0.55, 165), P3(lure_c, 0), 31.0),
        (150, C(250, -0.25, 62), P3(lure_c, 1.5), 36.0),
    ], fstop=11.0)
    # ---------- SH2: toàn cảnh đoàn thuyền Nam Hán vào cửa sông, lia ngang rồi hạ sát mặt nước ----------
    lane_east = [b for b in hans if b.col1[0] > float(river_cx(b.col1[1])) + 30]
    lead = max(lane_east, key=lambda b: b.col1[1])
    lp = bpos(lead, 330); lh = bhead(lead, 330)
    end_pos = lp + right(lh) * 24 - fwd(lh) * 34 + np.array([0, 0, 4.2])
    make_camera("CAM_S2_FleetPanZoom", "SH2", [
        (151, C(-3350, 1.8, 560), C(-3050, 0, 0), 28.0),
        (245, C(-3000, 0.95, 160), C(-2760, 0, 0), 30.0),
        (300, P3(lp + right(lh) * 60 - fwd(lh) * 110, 22), P3(lp + fwd(lh) * 120, 6), 31.0),
        (330, end_pos, P3(lp + fwd(lh) * 260, 7), 32.0),
    ], fstop=5.6, focus=lambda f, p: float(np.linalg.norm(bpos(lead, f) - p)))
    # ---------- SH3: dưới mặt nước giữa bãi cọc -> trồi lên mặt sông lúc triều rút ----------
    cand = [b for b in field if 120 <= b.final[1] <= 190]
    hero = min(cand, key=lambda b: abs(b.final[0] - float(river_cx(b.final[1])))) if cand else field[0]
    hx = float(hero.final[0]); yc = 100.0
    bed = float(terrain_height(np.array([hx - 15]), np.array([yc]))[0])
    zc = max(bed + 2.2, -3.6)
    make_camera("CAM_S3_UnderwaterRise", "SH3", [
        (331, P3((hx - 24, yc), zc), P3((hx - 6, yc + 16), zc + 1.6), 20.0),
        (395, P3((hx - 15, yc), zc + 0.2), P3((hx + 2, yc + 15), zc + 2.4), 20.0),
        (432, P3((hx - 10, yc - 1), W(432) - 2.2), P3((hx - 2, yc + 20), W(432) - 0.4), 21.0),
        (458, P3((hx - 8, yc - 4), W(458) + 0.9), P3((hx, yc + 40), W(458) - 0.3), 24.0),
        (500, P3((hx - 14, yc - 26), W(500) + 3.6), P3((hx, hero.final[1]), W(500) + 0.2), 28.0),
        (540, P3((hx - 22, yc - 48), W(540) + 6.5), P3((hx, hero.final[1]), W(540) + 1.0), 32.0),
    ], fstop=3.2, focus=lambda f, p: (7.0 if f < 440 else float(np.linalg.norm(bpos(hero, f) - p))))
    # ---------- SH4a: orbit toàn cảnh chiến trường ----------
    ctr = C(80, 0.0, 0.0)
    keys = []
    for i, f in enumerate((541, 570, 600)):
        az = math.radians(150 - 13 * i)
        keys.append((f, ctr + np.array([math.sin(az) * 540, math.cos(az) * 540, 235 - 8 * i]), ctr + np.array([0, -40, 0]), 30.0))
    make_camera("CAM_S4a_Orbit", "SH4a", keys, fstop=11.0)
    # ---------- SH4b: low-angle tracking sát mặt nước theo thuyền Việt xông lên ----------
    eg = G["east"]

    def clearance(b, f):
        p = bpos(b, f)
        return min(np.hypot(*(bpos(o, f)[:2] - p[:2])) for o in BOATS if o is not b)
    hero_b = max(eg, key=lambda b: min(clearance(b, 601), clearance(b, 655)))
    keys = []
    # camera bám phía sau-bên phải, nhìn dọc hướng lao lên: thuyền chính nằm ở 1/3 trái khung,
    # đoàn thuyền địch phía trước; offset nhỏ dần -> cảm giác đẩy vào (push-in)
    for f in range(601, 656, 9):
        t = (f - 601) / 54.0
        off_r = 5.0 - 0.9 * t; off_f = -16.0 + 3.5 * t; hgt = 1.65 - 0.2 * t
        p = bpos(hero_b, f); h = bhead(hero_b, f)
        keys.append((f, p + right(h) * off_r + fwd(h) * off_f + np.array([0, 0, hgt]),
                     p + fwd(h) * 48 - right(h) * 4.5 + np.array([0, 0, 2.2]), 27.0, -2.0))
    if keys[-1][0] != 655:
        f = 655; p = bpos(hero_b, f); h = bhead(hero_b, f)
        keys.append((f, p + right(h) * 4.6 + fwd(h) * -11.5 + np.array([0, 0, 1.45]),
                     p + fwd(h) * 48 - right(h) * 2.0 + np.array([0, 0, 2.2]), 27.0, -2.0))
    make_camera("CAM_S4b_LowTracking", "SH4b", keys, fstop=4.0,
                focus=lambda f, p: float(np.linalg.norm(bpos(hero_b, f) - p)))
    CAM_SUBJECT["SH4b"] = hero_b
    # ---------- SH4c: top-down vuông góc ----------
    tc = C(85, 0.05, 0.0)
    make_camera("CAM_S4c_TopDown", "SH4c", [
        (656, tc + np.array([0, 0, 270]), tc, 24.0, -float(math.degrees(math.atan(float(river_dcx(85)))))),
        (705, tc + np.array([6, 10, 222]), tc, 24.0, -float(math.degrees(math.atan(float(river_dcx(85))))) + 11),
    ], topdown=True, fstop=16.0)
    # ---------- SH4d: góc thấp cận cảnh lâu thuyền mắc cọc, thuyền Việt áp sát ----------
    north = [b for b in field if b.final[1] > 120]
    hh = max(north or field, key=lambda b: b.heel_max)
    hp = bpos(hh, 740)
    best = None
    for az_deg in range(0, 360, 10):
        az = math.radians(az_deg)
        cam0 = hp + np.array([math.sin(az) * 46, math.cos(az) * 46, 0])
        cam1 = hp + np.array([math.sin(az + 0.3) * 40, math.cos(az + 0.3) * 40, 0])
        if not all(depth_ok(c[0], c[1], 740, -0.5) for c in (cam0, cam1)):
            continue
        sun_back = math.cos(az - math.radians(245 + 180))
        cl = min(min(np.hypot(*(bpos(o, f)[:2] - c[:2])) for o in BOATS if o is not hh) for c, f in ((cam0, 706), (cam1, 780)))
        sc_ = cl + 6 * sun_back
        if cl > 9 and (best is None or sc_ > best[0]):
            best = (sc_, az)
    az = best[1] if best else math.radians(60)
    make_camera("CAM_S4d_LowHero", "SH4d", [
        (706, hp + np.array([math.sin(az) * 46, math.cos(az) * 46, W(706) + 1.6 - hp[2]]), hp + np.array([0, 0, 3.0]), 30.0, 1.5),
        (780, hp + np.array([math.sin(az + 0.3) * 40, math.cos(az + 0.3) * 40, W(780) + 1.3 - hp[2]]), hp + np.array([0, 0, 3.5]), 33.0, -1.0),
    ], fstop=2.8, focus=lambda f, p: float(np.linalg.norm(bpos(hh, f) - p)))
    # ---------- SH5: pull-back lộ toàn bộ bản đồ, nắng chiều trên dòng sông ----------
    c5 = C(60, 0.0, 0.0)
    make_camera("CAM_S5_PullBack", "SH5", [
        (781, c5 + np.array([60, -150, 38]), c5 + np.array([-10, 40, 0]), 26.0),
        (835, c5 + np.array([240, -820, 470]), c5 + np.array([-150, 250, 0]), 25.0),
        (900, c5 + np.array([620, -2250, 1650]), c5 + np.array([-520, 950, 0]), 24.0),
    ], fstop=16.0)
    CAM_SUBJECT["SH4d"] = hh
    OBJ["hero_ship"] = hero; OBJ["hh"] = hh
    return CAMS


# =============================================================================
# 10. ÁNH SÁNG, BẦU TRỜI, KHÍ QUYỂN, SƯƠNG, KHÓI
# =============================================================================
# (shot, phương vị mặt trời theo la bàn, độ cao, màu nắng, cường độ, trời, sương, khí quyển, phơi sáng)
LIGHT_PLAN = [
    ("SH1", 96, 5.5, (1.0, 0.60, 0.36), 2.6, 0.30, 0.70, 0.00013, 0.25),
    ("SH2", 104, 12.0, (1.0, 0.77, 0.56), 3.3, 0.30, 0.45, 0.00011, 0.05),
    ("SH3", 128, 33.0, (1.0, 0.90, 0.80), 3.8, 0.28, 0.20, 0.00008, 0.0),
    ("SH4a", 246, 24.0, (1.0, 0.82, 0.64), 3.5, 0.28, 0.40, 0.00011, 0.0),
    ("SH4b", 246, 24.0, (1.0, 0.82, 0.64), 3.5, 0.28, 0.40, 0.00011, 0.0),
    ("SH4c", 246, 24.0, (1.0, 0.82, 0.64), 3.5, 0.28, 0.40, 0.00011, 0.0),
    ("SH4d", 246, 24.0, (1.0, 0.82, 0.64), 3.5, 0.28, 0.40, 0.00011, 0.0),
    ("SH5", 292, 8.5, (1.0, 0.64, 0.36), 3.0, 0.32, 0.25, 0.00010, 0.15),
]


def sun_dir(az_deg, el_deg):
    az, el = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))


def build_lighting(sc):
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.angle = math.radians(1.1)
    sun = new_obj("Sun", ld, "LIGHTING")
    sun.rotation_mode = "XYZ"
    w = bpy.data.worlds.new("World_PhysicalSky")
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    w.node_tree.nodes.clear()
    n = NT(w.node_tree)
    sky = n.node("ShaderNodeTexSky", sky_type="MULTIPLE_SCATTERING")
    sky.name = "Sky"
    sky.sun_disc = False
    sky.air_density = 1.0
    sky.aerosol_density = 1.6
    sky.ozone_density = 1.0
    bg = n.node("ShaderNodeBackground"); bg.name = "BG"
    n.link(sky.outputs[0], bg.inputs[0])
    o = n.node("ShaderNodeOutputWorld"); n.link(bg.outputs[0], o.inputs[0])
    fr = [SHOT_RANGE[s][0] for s, *_ in LIGHT_PLAN]
    rots, cols, ens, sels, saz, sstr, exps, aer = [], [], [], [], [], [], [], []
    for s, az, el, col, en, skys, mist, haze, ex in LIGHT_PLAN:
        d = -sun_dir(az, el)
        rots.append(tuple(d.to_track_quat("-Z", "Y").to_euler()))
        cols.append(col); ens.append(en); sels.append(math.radians(el)); saz.append(math.radians(az))
        sstr.append(skys); exps.append(ex); aer.append(2.6 if s == "SH1" else (1.9 if s == "SH5" else 1.4))
    keyframes(sun, "rotation_euler", fr, np.array(rots), "CONSTANT")
    keyframes(ld, "color", fr, np.array(cols), "CONSTANT")
    keyframes(ld, "energy", fr, np.array(ens), "CONSTANT")
    keyframes(w.node_tree, 'nodes["Sky"].sun_elevation', fr, np.array(sels), "CONSTANT")
    keyframes(w.node_tree, 'nodes["Sky"].sun_rotation', fr, np.array(saz), "CONSTANT")
    keyframes(w.node_tree, 'nodes["Sky"].aerosol_density', fr, np.array(aer), "CONSTANT")
    keyframes(w.node_tree, 'nodes["BG"].inputs[1].default_value', fr, np.array(sstr), "CONSTANT")
    keyframes(sc, "view_settings.exposure", fr, np.array(exps), "CONSTANT")
    OBJ["sun"] = sun
    return fr


def build_atmosphere(fr):
    # khí quyển xa (aerial perspective) — volume đồng nhất, rất loãng
    mb = MB(); mb.box((0, -3000, 1100), (34000, 36000, 2240), 0)
    hz = new_obj("Atmosphere_Haze", mb.to_mesh("HazeBox", [MATS["haze"]]), "ENVIRONMENT")
    hz.visible_shadow = False
    # tắt haze khi vô hình (dưới nước SH3, top-down SH4c tầm nhìn ngắn) để tiết kiệm thời gian render
    keyframes(hz, "hide_render", [F_START, 331, 541, 656, 706], [0, 1, 0, 1, 0], "CONSTANT")
    keyframes(MATS["haze"].node_tree, 'nodes["HazeDensity"].outputs[0].default_value', fr,
              np.array([p[7] for p in LIGHT_PLAN]), "CONSTANT")
    # sương mù sát mặt sông (bình minh dày, tan dần; khói chiến trận ở cảnh 4)
    mb = MB(); mb.box((0, -1600, 28), (8000, 11000, 64), 0)
    mi = new_obj("MorningMist_Volume", mb.to_mesh("MistBox", [MATS["mist"]]), "ENVIRONMENT")
    mi.visible_shadow = False
    keyframes(mi, "hide_render", [F_START, 656, 706], [0, 1, 0], "CONSTANT")
    nt_m = MATS["mist"].node_tree
    keyframes(nt_m, 'nodes["MistAmount"].outputs[0].default_value', fr, np.array([p[6] for p in LIGHT_PLAN]), "CONSTANT")
    keyframes(nt_m, 'nodes["WaterZ"].outputs[0].default_value', FRAMES, water_level(FRAMES))


def build_smoke():
    """Cột khói volumetric bốc lên từ các lâu thuyền mắc cọc (không có hình ảnh thương tích)."""
    field = [b for b in BOATS if b.group == "field"]
    ctr = rpos(80, 0)
    picks = sorted(field, key=lambda b: np.hypot(*(b.final - ctr)))[:4]
    picks += [b for b in BOATS if b.group == "trail"][:1]
    mb = MB()
    bend = 0.55
    pts = [(-1, -1, 0), (1 + bend, -1, 0), (1 + bend, 1, 0), (-1, 1, 0), (-1, -1, 1), (1 + bend, -1, 1), (1 + bend, 1, 1), (-1, 1, 1)]
    b0 = mb.add_verts(pts)
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        mb.face([b0 + i for i in f], 0)
    me = mb.to_mesh("SmokePlumeBox", [MATS["smoke"]])
    wind = math.radians(200)   # khói trôi về hướng nam-tây nam
    for i, b in enumerate(picks):
        ob = new_obj(f"SmokePlume_{i}", me, "PARTICLES")
        p = bpos(b, 700)
        ob.location = (p[0], p[1], p[2] + 2.0)
        ob.scale = (42 + 8 * i % 3, 42, 150 + 25 * (i % 2))
        ob.rotation_euler = (0, 0, math.pi / 2 - wind)
        ob["smoke"] = 0.0
        keyframes(ob, '["smoke"]', [F_START, 540, 545, 600], [0, 0, 0.55, 1.0], "BEZIER")
        keyframes(ob, "hide_render", [F_START, 541], [1, 0], "CONSTANT")
        ob.visible_shadow = True


def build_particles(sc):
    """Particle system: bọt nước bắn ở mũi thuyền Việt (cảnh 4–5) & bọt khi lâu thuyền va cọc."""
    drop_me = MB(); drop_me.ico((0, 0, 0), 1.0, 0, subdiv=1)
    drop = bpy.data.objects.new("SprayDrop", drop_me.to_mesh("SprayDropMesh", [MATS["spray"]]))
    COLL["_PARTICLE_ASSETS"].objects.link(drop)

    def pset(name, count, f0, f1, life, vel, rnd, size):
        ps = bpy.data.particles.new(name)
        ps.type = "EMITTER"; ps.count = count; ps.frame_start = f0; ps.frame_end = f1
        ps.lifetime = life; ps.lifetime_random = 0.45
        ps.emit_from = "FACE"; ps.use_emit_random = True
        ps.normal_factor = vel; ps.factor_random = rnd
        ps.object_factor = 0.35
        ps.physics_type = "NEWTON"; ps.mass = 0.05
        ps.render_type = "OBJECT"; ps.instance_object = drop
        ps.particle_size = size; ps.size_random = 0.7
        ps.use_rotations = True; ps.rotation_factor_random = 1.0
        ps.effector_weights.gravity = 1.0
        return ps
    ps_viet = pset("PS_BowSpray", 900, 541, 900, 16, 2.4, 1.4, 0.06)
    ps_han = pset("PS_StakeImpact", 320, 432, 505, 22, 3.2, 1.8, 0.09)
    em_me = MB()
    for sy in (1, -1):
        b = em_me.add_verts([(0, sy * 0.3, 0.05), (1.2, sy * 0.3, 0.05), (1.2, sy * 0.9, 0.35), (0, sy * 0.9, 0.35)])
        em_me.face((b, b + 1, b + 2, b + 3) if sy > 0 else (b + 3, b + 2, b + 1, b), 0)
    em_mesh = em_me.to_mesh("SprayEmitterMesh", [MATS["spray"]])
    n = 0
    for b in BOATS:
        if b.kind == "viet":
            ps = ps_viet; x = b.L / 2 - 2.5
        elif b.group == "field" and b.stuck_tip is not None:
            ps = ps_han; x = b.L / 2 - 4
        else:
            continue
        e = new_obj(f"{b.name}_SprayEmitter", em_mesh, "PARTICLES")
        e.parent = b.obj; e.location = (x, 0, 0)
        if b.kind == "han":
            e.scale = (3, 3, 2)
        e.show_instancer_for_render = False
        e.show_instancer_for_viewport = False
        mod = e.modifiers.new("Spray", "PARTICLE_SYSTEM")
        mod.particle_system.settings = ps
        mod.particle_system.seed = n
        n += 1
    log(f"Particle emitters: {n}")


# =============================================================================
# 11. CHỮ TRÊN MÀN HÌNH (scene overlay riêng, không bị DOF/sương ảnh hưởng)
# =============================================================================
TEXT_INFO = []


def font_path(name):
    p = os.path.join(ROOT, "assets", "fonts", name)
    return p if os.path.exists(p) else os.path.join("/usr/share/fonts/truetype/noto", name)


def build_text_scene(main):
    ts = bpy.data.scenes.new("TEXT_OVERLAY")
    ts.render.engine = "CYCLES"
    ts.cycles.device = "CPU"
    ts.cycles.samples = 12
    ts.cycles.use_denoising = False
    ts.cycles.use_adaptive_sampling = False
    ts.render.film_transparent = True
    ts.render.resolution_x, ts.render.resolution_y = RES_X, RES_Y
    ts.render.resolution_percentage = 100
    ts.frame_start, ts.frame_end = F_START, F_END
    ts.render.fps = FPS
    ts.view_settings.view_transform = "Standard"
    ts.collection.children.link(COLL["TEXT"])
    cd = bpy.data.cameras.new("CAM_TextOverlay")
    cd.type = "ORTHO"; cd.ortho_scale = 16.0; cd.sensor_fit = "AUTO"
    cam = new_obj("CAM_TextOverlay", cd, "TEXT")
    cam.location = (0, 0, 10)
    ts.camera = cam
    fonts = {k: bpy.data.fonts.load(font_path(v)) for k, v in
             (("title", "NotoSerifDisplay-Bold.ttf"), ("body", "NotoSerif-Regular.ttf"), ("bodyb", "NotoSerif-Bold.ttf"))}

    def sec(s):
        return 1 + s * FPS

    FIT = []

    def text(name, body, font, y, width, mat, t_in, t_out, size=1.0, spacing=1.0, max_size=None, drift=0.12):
        cu = bpy.data.curves.new(name, "FONT")
        cu.body = body; cu.font = fonts[font]
        cu.align_x = "CENTER"; cu.align_y = "CENTER"
        cu.size = size; cu.space_character = spacing
        ob = new_obj(name, cu, "TEXT")
        ob.data.materials.append(MATS[mat])
        ts.view_layers[0].update()
        dims = ob.dimensions
        if dims.x > 0:
            s = width / dims.x
            if max_size:
                s = min(s, max_size / size)
            cu.size = size * s
        FIT.append((ob, width, max_size))
        ob["fade"] = 0.0
        a0, a1 = t_in; b0, b1 = t_out
        keyframes(ob, '["fade"]', [sec(a0), sec(a1), sec(b0), sec(b1)], [0, 1, 1, 0], "BEZIER")
        keyframes(ob, "location", [sec(a0), sec(b1)], [(0, y - drift, 0), (0, y + drift, 0)], "LINEAR")
        TEXT_INFO.append((ob, t_in, t_out))
        return ob

    def rule(name, y, width, t_in, t_out):
        mb = MB(); mb.box((0, 0, 0), (width, 0.028, 0.01), 0)
        ob = new_obj(name, mb.to_mesh(name + "Mesh", [MATS["title"]]), "TEXT")
        ob.location = (0, y, 0)
        ob["fade"] = 0.0
        keyframes(ob, '["fade"]', [sec(t_in[0]), sec(t_in[1]), sec(t_out[0]), sec(t_out[1])], [0, 1, 1, 0], "BEZIER")
        keyframes(ob, "scale", [sec(t_in[0]), sec(t_in[1] + 0.6)], [(0.2, 1, 1), (1, 1, 1)], "BEZIER")
    # Cảnh 1
    text("TXT_S1_Title", "BẠCH ĐẰNG", "title", 3.3, 6.9, "title", (0.9, 1.8), (4.15, 4.85), spacing=1.12)
    rule("TXT_S1_Rule", 2.35, 2.6, (1.3, 2.0), (4.15, 4.85))
    text("TXT_S1_Year", "–  NĂM 938  –", "bodyb", 1.75, 3.9, "ivory", (1.3, 2.1), (4.15, 4.85), spacing=1.25)
    text("TXT_S1_Note", "Mô phỏng minh họa 3D", "body", 1.05, 2.9, "ivory", (1.8, 2.5), (4.0, 4.7))
    # Cảnh 3: lưu ý lịch sử
    text("TXT_S3_Disclaimer1", "MÔ PHỎNG MINH HỌA", "bodyb", -3.55, 3.6, "ivory", (12.0, 12.6), (16.9, 17.6), spacing=1.2)
    text("TXT_S3_Disclaimer2", "Vị trí chính xác của bãi cọc năm 938", "body", -4.15, 6.3, "ivory", (12.2, 12.8), (16.9, 17.6))
    text("TXT_S3_Disclaimer3", "chưa được khảo cổ học xác định", "body", -4.7, 5.4, "ivory", (12.2, 12.8), (16.9, 17.6))
    # Cảnh 5: tiêu đề kết
    text("TXT_S5_Title1", "CHIẾN THẮNG", "title", 4.05, 5.9, "title", (26.5, 27.3), (29.6, 30.2), spacing=1.1)
    text("TXT_S5_Title2", "BẠCH ĐẰNG 938", "title", 2.75, 7.4, "title", (26.75, 27.55), (29.6, 30.2), spacing=1.08)
    rule("TXT_S5_Rule", 1.85, 3.0, (27.2, 27.9), (29.6, 30.2))
    text("TXT_S5_Sub1", "NGÔ QUYỀN", "bodyb", 1.2, 3.5, "ivory", (27.5, 28.2), (29.6, 30.2), spacing=1.25)
    text("TXT_S5_Sub2", "MỞ RA KỶ NGUYÊN ĐỘC LẬP", "body", 0.5, 6.6, "ivory", (27.7, 28.4), (29.6, 30.2), spacing=1.12)
    # fit lại bề rộng sau khi depsgraph đã đánh giá hết các khối chữ
    for _ in range(3):
        ts.view_layers[0].update()
        bpy.context.evaluated_depsgraph_get().update()
        for ob, width, max_size in FIT:
            dx = ob.dimensions.x
            if dx <= 1e-4:
                continue
            new_size = ob.data.size * width / dx
            if max_size:
                new_size = min(new_size, max_size)
            ob.data.size = new_size
    return ts


# =============================================================================
# 12. COMPOSITOR (bloom, grading điện ảnh, lens, vignette, chữ + bóng đổ)
# =============================================================================
def build_compositor(sc, ts):
    ng = bpy.data.node_groups.new("Compositing_BachDang938", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    n = NT(ng)
    rl = n.node("CompositorNodeRLayers"); rl.scene = sc
    gl = n.node("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Bloom"; gl.inputs["Quality"].default_value = "Medium"
    gl.inputs["Threshold"].default_value = 1.1; gl.inputs["Strength"].default_value = 0.22; gl.inputs["Size"].default_value = 0.55
    n.link(rl.outputs["Image"], gl.inputs["Image"])
    cb = n.node("CompositorNodeColorBalance")
    cb.inputs["Type"].default_value = "Lift/Gamma/Gain"
    cb.inputs[4].default_value = (0.97, 1.0, 1.035, 1)     # bóng tối hơi lạnh (teal)
    cb.inputs[6].default_value = (1.0, 0.995, 0.975, 1)
    cb.inputs[8].default_value = (1.04, 1.0, 0.94, 1)      # vùng sáng ấm
    n.link(gl.outputs["Image"], cb.inputs["Image"])
    hs = n.node("CompositorNodeHueSat"); hs.inputs["Saturation"].default_value = 0.9
    n.link(cb.outputs[0], hs.inputs["Image"])
    lens = n.node("CompositorNodeLensdist")
    lens.inputs["Distortion"].default_value = -0.008; lens.inputs["Dispersion"].default_value = 0.006
    n.link(hs.outputs[0], lens.inputs["Image"])
    em = n.node("CompositorNodeEllipseMask")
    em.inputs["Operation"].default_value = "Add"
    em.inputs["Mask"].default_value = 0.0; em.inputs["Value"].default_value = 1.0
    em.inputs["Position"].default_value = (0.5, 0.5); em.inputs["Size"].default_value = (0.95, 0.85)
    bl = n.node("CompositorNodeBlur"); bl.inputs["Type"].default_value = "Fast Gaussian"
    bl.inputs["Size"].default_value = (260, 260)
    n.link(em.outputs[0], bl.inputs["Image"])
    vig = n.math("ADD", n.math("MULTIPLY", bl.outputs[0], 0.4), 0.6)
    mult = n.mixc(1.0, lens.outputs[0], vig, "MULTIPLY")
    go = n.node("NodeGroupOutput")
    n.link(mult, go.inputs[0])
    # lớp chữ (scene riêng, 1080x1920 RGBA): chữ + bóng đổ mềm
    ng2 = bpy.data.node_groups.new("Compositing_TextOverlay", "CompositorNodeTree")
    ng2.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    ts.compositing_node_group = ng2
    ts.render.use_compositing = True
    m = NT(ng2)
    rt = m.node("CompositorNodeRLayers"); rt.scene = ts
    sb = m.node("CompositorNodeBlur"); sb.inputs["Type"].default_value = "Fast Gaussian"
    sb.inputs["Size"].default_value = (22, 22)
    m.link(rt.outputs["Alpha"], sb.inputs["Image"])
    sh = m.node("CompositorNodeSetAlpha"); sh.inputs["Type"].default_value = "Replace Alpha"
    sh.inputs["Image"].default_value = (0.0, 0.0, 0.0, 1.0)
    m.link(m.math("MULTIPLY", sb.outputs[0], 0.6), sh.inputs["Alpha"])
    ao = m.node("CompositorNodeAlphaOver")
    m.link(sh.outputs[0], ao.inputs["Background"]); m.link(rt.outputs["Image"], ao.inputs["Foreground"])
    go2 = m.node("NodeGroupOutput")
    m.link(ao.outputs[0], go2.inputs[0])
    ts.render.image_settings.file_format = "PNG"
    ts.render.image_settings.color_mode = "RGBA"
    ts.render.image_settings.color_depth = "8"


# =============================================================================
# 13. RENDER SETTINGS, MARKERS, THỜI GIAN SHADER
# =============================================================================
def setup_render(sc):
    r = sc.render
    r.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = Q["samples"]; c.use_adaptive_sampling = True
    c.adaptive_threshold = Q["thresh"]; c.adaptive_min_samples = Q["min_samples"]
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"; c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        c.denoising_prefilter = "ACCURATE"; c.denoising_quality = "HIGH"
    except Exception as e:
        log("denoise cfg:", e)
    c.use_animated_seed = True
    c.max_bounces = 6; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 2
    c.volume_bounces = 0; c.transparent_max_bounces = 8
    c.max_bounces = 4; c.glossy_bounces = 1
    c.volume_biased = True; c.volume_step_rate = 2.0
    c.caustics_reflective = False; c.caustics_refractive = False; c.blur_glossy = 1.0
    c.sample_clamp_indirect = 6.0
    c.volume_max_steps = 160
    r.use_persistent_data = True
    r.resolution_x, r.resolution_y = Q["res"]
    r.resolution_percentage = 100
    r.fps = FPS
    sc.frame_start, sc.frame_end = F_START, F_END
    r.use_motion_blur = Q["mblur"]
    r.motion_blur_shutter = 0.42
    r.motion_blur_position = "START"
    r.use_compositing = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    # markers chuyển camera
    for name, a, b in SHOTS:
        m = sc.timeline_markers.new(name, frame=a)
        m.camera = CAMS[name]
    sc.camera = CAMS["SH1"]


def key_time_nodes():
    for tree, nm in TIME_NODES:
        fcs = keyframes(tree, f'nodes["{nm}"].outputs[0].default_value', [F_START, F_END], [0.0, (F_END - F_START) / FPS], "LINEAR")
        for fc in fcs:
            fc.extrapolation = "LINEAR"


# =============================================================================
# 14. KIỂM SOÁT CHẤT LƯỢNG TỰ ĐỘNG
# =============================================================================
def run_qa():
    rep = {"camera": {}, "boats": {}, "text": []}
    under_ok = ("SH3", 331, 457)
    for shot, (fr, pos, tgt) in CAM_TRACKS.items():
        th = terrain_height(pos[:, 0], pos[:, 1])
        wl = water_level(fr)
        clear_t = pos[:, 2] - th
        above_w = pos[:, 2] - wl
        issues = []
        for i, f in enumerate(fr):
            planned_under = shot == under_ok[0] and f <= under_ok[2]
            if clear_t[i] < 1.0:
                issues.append(f"f{f}: camera cách địa hình {clear_t[i]:.2f} m")
            if not planned_under and 0 > above_w[i]:
                issues.append(f"f{f}: camera dưới mặt nước ngoài kế hoạch ({above_w[i]:.2f} m)")
            if not planned_under and 0 <= above_w[i] < 0.6:
                issues.append(f"f{f}: camera quá sát mặt nước ({above_w[i]:.2f} m)")
            if planned_under:
                d = np.min(np.hypot(STAKES[:, 0] - pos[i, 0], STAKES[:, 1] - pos[i, 1]))
                if d < 1.5:
                    issues.append(f"f{f}: camera gần cọc {d:.2f} m")
        mind = 1e9; who = None
        for b in BOATS:
            for i in range(0, len(fr), 2):
                f = fr[i]
                bp = bpos(b, f); h = bhead(b, f)
                rel = pos[i] - bp
                along = rel[0] * math.cos(h) + rel[1] * math.sin(h)
                across = -rel[0] * math.sin(h) + rel[1] * math.cos(h)
                dx = max(abs(along) - b.L / 2, 0); dy = max(abs(across) - b.B / 2, 0)
                dz = max(rel[2] - (2.5 if b.kind == "viet" else 14.0), 0) if rel[2] > 0 else max(-rel[2] - b.draft, 0)
                dd = math.sqrt(dx * dx + dy * dy + dz * dz)
                if dd < mind:
                    mind, who = dd, (b.name, int(f))
        if mind < 3.0:
            issues.append(f"camera quá gần {who}: {mind:.2f} m")
        subj = CAM_SUBJECT.get(shot)
        if subj is not None:            # bố cục: thuyền chính phải nằm trong khung dọc 9:16
            xs = []
            for i, f in enumerate(fr):
                fw = tgt[i] - pos[i]; fw = fw / np.linalg.norm(fw)
                rt = np.cross(fw, [0.0, 0.0, 1.0]); rt /= np.linalg.norm(rt)
                up = np.cross(rt, fw)
                rel = bpos(subj, int(f)) - pos[i]
                zc = float(rel @ fw)
                x = float(rel @ rt) / max(zc, 1e-3) * CAM_LENS[shot][i] / (36.0 * 9 / 16 / 2)
                y = float(rel @ up) / max(zc, 1e-3) * CAM_LENS[shot][i] / (36.0 / 2)
                xs.append(x)
                if zc <= 0 or abs(x) > 0.8 or abs(y) > 0.85:
                    issues.append(f"f{f}: {subj.name} lệch khung (x={x:.2f}, y={y:.2f})")
            rep.setdefault("framing", {})[shot] = {"range": [round(min(xs), 2), round(max(xs), 2)],
                                                  "x_every_6": [round(v, 2) for v in xs[::6]]}
        rep["camera"][shot] = {"min_terrain_clearance": round(float(clear_t.min()), 2),
                               "min_boat_clearance": round(float(mind), 2), "issues": issues[:12], "n_issues": len(issues)}
    # mốc âm thanh: lúc camera cảnh 3 nhô lên khỏi mặt nước
    fr, pos, _ = CAM_TRACKS["SH3"]
    above = pos[:, 2] - water_level(fr) > 0
    f_surf = int(fr[np.argmax(above)]) if above.any() else int(fr[-1])
    rep["cues"] = {"surface_frame": f_surf, "surface_time": round((f_surf - 1) / FPS, 3),
                   "shots": {n: [round((a - 1) / FPS, 3), round(b / FPS, 3)] for n, a, b in SHOTS}}
    os.makedirs(os.path.join(ROOT, "render"), exist_ok=True)
    with open(os.path.join(ROOT, "render", "cues.json"), "w", encoding="utf-8") as fh:
        json.dump(rep["cues"], fh, ensure_ascii=False, indent=1)
    # va chạm giữa các thuyền
    over = []
    for j in range(0, len(FRAMES), 6):
        f = FRAMES[j]
        P = np.array([b.track[j, :2] for b in BOATS]); H = np.array([b.track[j, 5] for b in BOATS])
        for a in range(len(BOATS)):
            for c in range(a + 1, len(BOATS)):
                ba, bc = BOATS[a], BOATS[c]
                d = np.hypot(*(P[a] - P[c]))
                if d > (ba.L + bc.L) / 2:
                    continue
                # kiểm tra chính xác bằng các điểm mẫu dọc trục thuyền
                sa = [P[a] + fwd(H[a])[:2] * t for t in np.linspace(-ba.L / 2 + ba.B / 2, ba.L / 2 - ba.B / 2, 5)]
                sc_ = [P[c] + fwd(H[c])[:2] * t for t in np.linspace(-bc.L / 2 + bc.B / 2, bc.L / 2 - bc.B / 2, 5)]
                dm = min(np.hypot(*(p - q)) for p in sa for q in sc_)
                if dm < (ba.B + bc.B) / 2 * 0.9:
                    over.append((int(f), ba.name, bc.name, round(float(dm), 2)))
    rep["boats"]["overlaps"] = over[:400]
    rep["boats"]["n_overlaps"] = len(over)
    # chữ trong vùng an toàn khung 9:16 (khung ortho rộng 9, cao 16)
    for ob, tin, tout in TEXT_INFO:
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        xs = [v.x for v in bb]; ys = [v.y for v in bb]
        ok = min(xs) > -4.5 * 0.9 and max(xs) < 4.5 * 0.9 and min(ys) > -8 * 0.8 and max(ys) < 8 * 0.9
        rep["text"].append({"name": ob.name, "x": [round(min(xs), 2), round(max(xs), 2)], "y": [round(min(ys), 2), round(max(ys), 2)],
                            "safe": bool(ok)})
    os.makedirs(os.path.join(ROOT, "render"), exist_ok=True)
    with open(os.path.join(ROOT, "render", "qa_report.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=1)
    for shot, r in rep["camera"].items():
        log(f"QA {shot}: địa hình≥{r['min_terrain_clearance']} m, thuyền≥{r['min_boat_clearance']} m, lỗi={r['n_issues']}"
            + (f" {r['issues'][:3]}" if r["n_issues"] else ""))
    log(f"QA thuyền chồng lấn: {len(over)}" + (f" ví dụ {over[:4]}" if over else ""))
    bad = [t for t in rep["text"] if not t["safe"]]
    log(f"QA chữ: {len(rep['text'])} khối, ngoài vùng an toàn: {[t['name'] for t in bad]}")
    return rep


# =============================================================================
# 15. MAIN
# =============================================================================
# Cấu hình render riêng theo shot (mặc định lấy từ setup_render)
SHOT_RENDER = {
    "SH3": dict(volume_biased=False),      # nước đục đồng nhất: lấy mẫu giải tích nhanh hơn ray-marching
}


def apply_shot_settings(sc, name):
    c = sc.cycles
    base = OBJ.setdefault("render_base", {k: getattr(c, k) for k in ("volume_biased", "samples", "adaptive_threshold")})
    for k, v in base.items():
        setattr(c, k, v)
    for k, v in SHOT_RENDER.get(name, {}).items():
        setattr(c, k, v)


def render_text_pass(ts, out_dir):
    """Lớp chữ: render các frame có chữ; frame không có chữ dùng ảnh trong suốt (hard link)."""
    import shutil
    os.makedirs(out_dir, exist_ok=True)
    a, b = (ARGS.frames or f"{F_START}-{F_END}").split("-")
    active = set()
    for ob, (a0, a1), (b0, b1) in TEXT_INFO:
        active.update(range(int(1 + a0 * FPS) - 1, int(1 + b1 * FPS) + 2))
    blank = os.path.join(out_dir, "_blank.png")
    t0 = time.time()
    checked = False
    # render phải chạy trong ngữ cảnh của scene chữ: chỉ truyền scene=... cho operator
    # thì Blender vẫn đánh giá depsgraph của scene chính và cho ra ảnh trống
    with bpy.context.temp_override(scene=ts):
        for f in range(int(a), int(b) + 1):
            dst = os.path.join(out_dir, f"text_{f:04d}.png")
            if os.path.exists(dst):
                continue
            if f in active or not os.path.exists(blank):
                ts.frame_set(f)
                ts.render.filepath = dst if f in active else blank
                bpy.ops.render.render(write_still=True, scene=ts.name)
                if f in active:
                    if not checked and any(ob.get("fade", 0) > 0.99 for ob, _, _ in TEXT_INFO):
                        im = bpy.data.images.load(dst, check_existing=False)
                        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                        im.pixels.foreach_get(px)
                        bpy.data.images.remove(im)
                        if px[3::4].max() < 0.5:
                            raise RuntimeError(f"Lớp chữ frame {f} trống (alpha = 0) — kiểm tra scene TEXT_OVERLAY")
                        checked = True
                        log(f"  kiểm tra lớp chữ frame {f}: alpha max {px[3::4].max():.2f}")
                    continue
            try:
                os.link(blank, dst)
            except OSError:
                shutil.copy(blank, dst)
    log(f"Lớp chữ: {len(active)} frame có chữ, {time.time() - t0:.0f}s")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "BachDang938"
    make_collections(sc)
    log("Vật liệu…"); build_materials()
    log("Địa hình…"); build_terrain()
    hm = build_heightmaps(); MATS["water"] = mat_water(hm)
    log("Mặt nước & thủy triều…"); build_water()
    build_stakes(); build_karst()
    log("Thực vật…"); build_vegetation()
    log("Hạm đội…")
    flags = build_fleets(); compute_tracks(); instantiate_boats(*flags)
    log("Ánh sáng & khí quyển…")
    fr = build_lighting(sc); build_atmosphere(fr); build_smoke(); build_particles(sc)
    log("Camera…"); build_cameras()
    ts = build_text_scene(sc); build_compositor(sc, ts)
    OBJ["text_scene"] = ts
    setup_render(sc); key_time_nodes()
    vl = sc.view_layers[0]
    for nm in ("TEXT", "_VEG_ASSETS", "_PARTICLE_ASSETS"):
        lc = layer_coll(vl, nm)
        if lc:
            lc.exclude = True
    run_qa()
    if not ARGS.no_bake:
        log("Bake particles…")
        try:
            with bpy.context.temp_override(scene=sc):
                bpy.ops.ptcache.bake_all(bake=True)
        except Exception as e:
            log("  bake lỗi:", e)
    sc.frame_set(1)
    if not ARGS.no_save:
        bpy.ops.wm.save_as_mainfile(filepath=ARGS.save, compress=True)
        log("Đã lưu", ARGS.save)
    if ARGS.stills:
        os.makedirs(ARGS.out, exist_ok=True)
        for f in [int(x) for x in ARGS.stills.split(",") if x.strip()]:
            sc.frame_set(f)
            sc.camera = CAMS[shot_of(f)[0]]
            apply_shot_settings(sc, shot_of(f)[0])
            sc.render.filepath = os.path.join(ARGS.out, f"still_{f:04d}.png")
            t = time.time()
            bpy.ops.render.render(write_still=True)
            log(f"still {f} ({shot_of(f)[0]}) {time.time() - t:.1f}s")
    if ARGS.text_pass:
        render_text_pass(OBJ["text_scene"], ARGS.text_out)
    if ARGS.render:
        a, b = (ARGS.frames or f"{F_START}-{F_END}").split("-")
        a, b = int(a), int(b)
        os.makedirs(ARGS.out, exist_ok=True)
        sc.render.filepath = os.path.join(ARGS.out, "frame_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        for name, s0, s1 in SHOTS:          # render theo từng shot để áp cấu hình riêng
            lo, hi = max(a, s0), min(b, s1)
            if lo > hi:
                continue
            apply_shot_settings(sc, name)
            sc.frame_start, sc.frame_end = lo, hi
            t = time.time()
            bpy.ops.render.render(animation=True)
            log(f"render {name} f{lo}-{hi}: {time.time() - t:.0f}s")
    log("Xong.")


if __name__ == "__main__":
    main()
