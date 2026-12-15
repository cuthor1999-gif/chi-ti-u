"""TRẬN CHI LĂNG 1427 — runtime chuyển động theo frame.

Mọi chuyển động (camera, quân đội, cờ, khói bụi, mũi tên chiến thuật, nhãn) là hàm thuần
của số frame → tua tới frame nào cũng ra đúng hình. Module này được nhúng vào file .blend
(text block, tự đăng ký handler frame_change_pre khi mở file và cho phép chạy script).
Chỉ dùng numpy + bpy/mathutils (có sẵn trong Blender).
"""
import json, math
from pathlib import Path
import numpy as np

try:
    import bpy
    from mathutils import Vector, Matrix, Quaternion
except ImportError:  # dùng ngoài Blender để kiểm thử
    bpy = None

FPS = 30
NF = 1800
SENSOR = 36.0
RES_X = 1920

# =============================================================== tiện ích
def clip01(x):
    return np.clip(x, 0.0, 1.0)

def lin(f, a, b):
    return clip01((np.asarray(f, float) - a) / np.asarray(b - a, float))

def smooth(t):
    t = clip01(t); return t * t * (3 - 2 * t)

def smoother(t):
    t = clip01(t); return t * t * t * (t * (t * 6 - 15) + 10)

def back_out(t, s=2.2):
    t = clip01(t) - 1.0
    return t * t * ((s + 1) * t + s) + 1.0

def window(f, a, b, fin=8, fout=8):
    """1 trong [a,b], tăng/giảm mượt fin/fout frame."""
    return smooth(lin(f, a, a + fin)) * (1 - smooth(lin(f, b - fout, b)))

def hash01(*a):
    x = math.sin(sum((i + 1) * 12.9898 * v for i, v in enumerate(a)) + 78.233) * 43758.5453
    return x - math.floor(x)

def rng(seed):
    return np.random.default_rng(seed)

def pchip(ts, ps, holds, t):
    """Nội suy Hermite đơn điệu (PCHIP), tiếp tuyến 0 ở đầu/cuối và ở các key 'hold'."""
    ts = np.asarray(ts, float); ps = np.asarray(ps, float); n = len(ts)
    h = np.diff(ts); d = np.diff(ps) / h
    m = np.zeros(n)
    for k in range(1, n - 1):
        if holds[k] or d[k - 1] * d[k] <= 0: continue
        w1 = 2 * h[k] + h[k - 1]; w2 = h[k] + 2 * h[k - 1]
        m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    if t <= ts[0]: return ps[0]
    if t >= ts[-1]: return ps[-1]
    k = int(np.searchsorted(ts, t) - 1)
    u = (t - ts[k]) / h[k]
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
    return h00 * ps[k] + h10 * h[k] * m[k] + h01 * ps[k + 1] + h11 * h[k] * m[k + 1]


# =============================================================== dữ liệu địa hình
class World:
    def __init__(self, root):
        root = Path(root)
        t = np.load(root / "assets" / "data" / "terrain.npz")
        self.xs = t["xs"].astype(np.float64); self.ys = t["ys"].astype(np.float64); self.Z = t["Z"].astype(np.float64)
        r = json.load(open(root / "assets" / "data" / "routes.json"))
        self.R = np.array(r["minh_route"], float)
        self.S = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self.R, axis=0).T))])
        self.places = {k: np.array(v, float) for k, v in r["places"].items()}
        self.border = [np.array(b, float) for b in r["border"]]
        self.s_of = {k: float(self.S[np.argmin(np.hypot(*(self.R - v).T))]) for k, v in self.places.items()}

    def h(self, x, y):
        x = np.asarray(x, float); y = np.asarray(y, float)
        ix = np.clip(np.searchsorted(self.xs, x) - 1, 0, len(self.xs) - 2)
        iy = np.clip(np.searchsorted(self.ys, y) - 1, 0, len(self.ys) - 2)
        tx = clip01((x - self.xs[ix]) / (self.xs[ix + 1] - self.xs[ix]))
        ty = clip01((y - self.ys[iy]) / (self.ys[iy + 1] - self.ys[iy]))
        Z = self.Z
        return (Z[iy, ix] * (1 - tx) * (1 - ty) + Z[iy, ix + 1] * tx * (1 - ty) +
                Z[iy + 1, ix] * (1 - tx) * ty + Z[iy + 1, ix + 1] * tx * ty)

    def route(self, s):
        s = np.clip(np.asarray(s, float), 0, self.S[-1])
        x = np.interp(s, self.S, self.R[:, 0]); y = np.interp(s, self.S, self.R[:, 1])
        ds = 0.15
        x1 = np.interp(s + ds, self.S, self.R[:, 0]); y1 = np.interp(s + ds, self.S, self.R[:, 1])
        x0 = np.interp(s - ds, self.S, self.R[:, 0]); y0 = np.interp(s - ds, self.S, self.R[:, 1])
        tx, ty = x1 - x0, y1 - y0; n = np.hypot(tx, ty) + 1e-9
        return x, y, tx / n, ty / n


# =============================================================== kịch bản thời gian
# Cảnh: 1 Hook 1-150 | 2 Bối cảnh 151-450 | 3 Địa hình 451-810 | 4 Thế trận 811-1200
#       5 Trận đánh 1201-1500 | 6 Kết thúc 1501-1800
def zscale(f):
    """Núi 'mọc' lên từ bản đồ phẳng trong cảnh hook."""
    return 0.08 + 0.92 * back_out(lin(f, 18, 70), 1.4)

# camera: (frame, target_x, target_y, dist_km, heading_deg, pitch_deg, lens_mm, hold)
CAM_KEYS = [
    (1,    -24.0, -12.0, 172.0,   0.0, 89.0, 35, True),
    (12,   -23.0, -11.0, 165.0,   2.0, 88.0, 35, False),
    (54,     3.6,   4.2,   9.5,  42.0, 42.0, 35, True),
    (150,    4.8,   5.5,   9.0,  40.0, 34.0, 35, False),
    (184,  -22.0, -15.0, 158.0, -28.0, 84.0, 35, True),
    (350,  -23.0, -15.0, 154.0, -27.0, 84.0, 35, False),
    (418,   10.0,  13.0,  40.0, -148.0, 50.0, 35, False),
    (455,    6.2,   7.6,  14.0, -142.0, 36.0, 33, False),
    (490,    3.8,   4.6,   6.6, -138.0, 21.0, 30, False),
    (640,   -1.6,  -1.0,   6.2, -132.0, 18.0, 30, False),
    (705,   -0.6,   0.6,   9.0, -100.0, 30.0, 32, False),
    (810,    1.8,   2.6,  12.5,  -45.0, 47.0, 35, False),
    (1000,   0.6,   1.4,  11.0,  -42.0, 49.0, 35, False),
    (1200,   1.3,   2.1,   7.6,  -40.0, 44.0, 38, False),
    (1240,   1.1,   1.9,   9.0,  -58.0, 50.0, 35, False),
    (1300,   1.3,   2.1,   7.8,  -70.0, 46.0, 36, False),
    (1348,   1.75,  2.45,  4.2,  -62.0, 37.0, 40, False),
    (1430,   1.9,   2.7,  10.0,  -45.0, 50.0, 36, False),
    (1500,   1.0,   1.5,  15.0,  -40.0, 56.0, 35, False),
    (1570,  -16.0, -15.0, 78.0,  -20.0, 64.0, 35, False),
    (1690,  -34.0, -28.0, 120.0,  -8.0, 70.0, 35, False),
    (1800,  -30.0, -27.0, 160.0,   0.0, 86.0, 35, False),
]

def cam_raw(f):
    ts = [k[0] for k in CAM_KEYS]; holds = [k[7] for k in CAM_KEYS]
    tx = pchip(ts, [k[1] for k in CAM_KEYS], holds, f)
    ty = pchip(ts, [k[2] for k in CAM_KEYS], holds, f)
    ld = pchip(ts, [math.log(k[3]) for k in CAM_KEYS], holds, f)
    hd = pchip(ts, [k[4] for k in CAM_KEYS], holds, f)
    pt = pchip(ts, [k[5] for k in CAM_KEYS], holds, f)
    ln = pchip(ts, [k[6] for k in CAM_KEYS], holds, f)
    return tx, ty, math.exp(ld), hd, pt, ln

def shake_amp(f):
    a = 0.0
    a += 0.5 * window(f, 86, 102, 1, 14)          # trống sau câu hook
    a += 0.8 * window(f, 1212, 1300, 3, 60)       # phục binh xung trận
    a += 0.6 * window(f, 1328, 1356, 2, 26)       # Liễu Thăng tử trận
    a += 0.25 * window(f, 1240, 1460, 20, 40)
    return a

def cam_state(W, f):
    tx, ty, d, hd, pt, ln = cam_raw(f)
    zs = zscale(f)
    tz = float(W.h(tx, ty)) * zs
    h = math.radians(hd); p = math.radians(pt)
    F = np.array([math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), -math.sin(p)])
    pos = np.array([tx, ty, tz]) - F * d
    a = shake_amp(f)
    if a > 0:
        sx = math.sin(f * 1.7) * 0.6 + math.sin(f * 3.1 + 1.0) * 0.4
        sy = math.sin(f * 2.3 + 2.0) * 0.6 + math.sin(f * 4.1 + 0.3) * 0.4
        sz = math.sin(f * 2.9 + 4.0) * 0.5
        pos = pos + np.array([sx, sy, sz]) * a * d * 0.006
    gz = float(W.h(pos[0], pos[1])) * zs + 0.25
    if pos[2] < gz:
        pos[2] = gz
    return pos, np.array([tx, ty, tz]), d, ln, F


# =============================================================== mô hình mẫu (token, cờ)
def token_template(h=0.075, r=0.024):
    """Quân cờ chiến binh: thân lục giác + vai + đầu + mũi giáo."""
    V = []; Fc = []
    ring = lambda z, rad: [(rad * math.cos(a), rad * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
    V += ring(0.0, r); V += ring(0.55 * h, r * 0.85); V += ring(0.68 * h, r * 0.55)
    V += [(0, 0, 0.9 * h)]
    for i in range(6):
        j = (i + 1) % 6
        Fc.append((i, j, 6 + j, 6 + i)); Fc.append((6 + i, 6 + j, 12 + j, 12 + i)); Fc.append((12 + i, 12 + j, 18))
    Fc.append(tuple(range(5, -1, -1)))
    # giáo (tam giác mảnh)
    b = len(V); V += [(r * 0.9, 0, 0.3 * h), (r * 0.9 + 0.003, 0, 0.3 * h), (r * 0.95, 0, 1.35 * h)]
    Fc.append((b, b + 1, b + 2))
    return np.array(V, float), Fc

def flag_template(nu=7, nv=4):
    """Cột cờ (hộp mảnh) + lá cờ lưới nu x nv. Trả về V, F, UV(loop), số đỉnh cột."""
    V = []; Fc = []; UV = []
    w = 0.006
    for z in (0.0, 1.0):
        V += [(-w, -w, z), (w, -w, z), (w, w, z), (-w, w, z)]
    for i in range(4):
        j = (i + 1) % 4
        Fc.append((i, j, 4 + j, 4 + i)); UV.append([(0.99, 0.01)] * 4)
    npole = len(V)
    for v in range(nv):
        for u in range(nu):
            V.append((u / (nu - 1), 0.0, 1.0 - 0.62 * v / (nv - 1)))
    for v in range(nv - 1):
        for u in range(nu - 1):
            a = npole + v * nu + u
            Fc.append((a, a + 1, a + 1 + nu, a + nu))
            UV.append([(u / (nu - 1), 1 - v / (nv - 1)), ((u + 1) / (nu - 1), 1 - v / (nv - 1)),
                       ((u + 1) / (nu - 1), 1 - (v + 1) / (nv - 1)), (u / (nu - 1), 1 - (v + 1) / (nv - 1))])
    return np.array(V, float), Fc, UV, npole


# =============================================================== lực lượng
LAM_RED = (0.78, 0.09, 0.04, 1.0)
LAM_RED2 = (0.95, 0.30, 0.12, 1.0)
MINH_BLUE = (0.07, 0.12, 0.26, 1.0)
MINH_BLUE2 = (0.20, 0.30, 0.50, 1.0)
SP = 0.085     # khoảng cách hàng
SPC = 0.07     # khoảng cách cột

class Forces:
    """Tính vị trí mọi token theo frame."""
    def __init__(self, W):
        self.W = W
        g = rng(1427)
        s = W.s_of
        self.s_dongmo = s["dong_mo"]; self.s_mayen = s["ma_yen"]
        # --- Quân Minh: cột hành quân
        self.m_rows, self.m_cols = 80, 5
        n = self.m_rows * self.m_cols
        self.m_row = np.repeat(np.arange(self.m_rows), self.m_cols).astype(float)
        self.m_col = np.tile(np.arange(self.m_cols), self.m_rows) - (self.m_cols - 1) / 2
        self.m_jit = g.normal(0, 0.008, (n, 2))
        self.m_phase = g.random(n) * 6.28
        self.m_rand = g.random(n)
        self.m_scat = g.normal(0, 1, (n, 2))
        self.commander_row = 12
        # --- Nghi binh Lam Sơn
        self.d_rows, self.d_cols = 10, 4
        nd = self.d_rows * self.d_cols
        self.d_row = np.repeat(np.arange(self.d_rows), self.d_cols).astype(float)
        self.d_col = np.tile(np.arange(self.d_cols), self.d_rows) - 1.5
        self.d_jit = g.normal(0, 0.01, (nd, 2)); self.d_phase = g.random(nd) * 6.28
        # --- Phục binh hai bên sườn núi
        self.amb = []  # (x, y) vị trí ẩn nấp
        self.amb_side = []; self.amb_s = []; self.amb_cluster = []
        cl = 0
        for side in (+1, -1):    # +1: phía tây bắc (núi đá vôi), -1: phía đông nam
            for k, sc in enumerate(np.linspace(self.s_mayen - 3.2, self.s_mayen + 0.6, 6)):
                x, y, tx, ty = W.route(sc)
                nx, ny = -ty * side, tx * side
                h0 = float(W.h(x, y))
                d = 0.25
                while d < 2.5 and float(W.h(x + nx * d, y + ny * d)) - h0 < 0.30:
                    d += 0.05
                cx, cy = x + nx * d, y + ny * d
                for i in range(30):
                    a = g.random() * 6.28; rr = 0.04 + 0.14 * math.sqrt(g.random())
                    self.amb.append((cx + math.cos(a) * rr + tx * g.normal(0, 0.12), cy + math.sin(a) * rr + ty * g.normal(0, 0.12)))
                    self.amb_side.append(side); self.amb_s.append(sc + g.normal(0, 0.1)); self.amb_cluster.append(cl)
                cl += 1
        self.amb = np.array(self.amb); self.amb_side = np.array(self.amb_side); self.amb_s = np.array(self.amb_s)
        self.amb_cluster = np.array(self.amb_cluster)
        self.amb_delay = g.random(len(self.amb)) * 14 + (self.amb_cluster % 6) * 3
        self.amb_phase = g.random(len(self.amb)) * 6.28
        self.amb_jit = g.normal(0, 1, (len(self.amb), 2))
        self.cluster_centers = np.array([self.amb[self.amb_cluster == c].mean(0) for c in range(cl)])

    # ---- đầu cột quân Minh theo thời gian
    def minh_head(self, f):
        sd, sm = self.s_dongmo, self.s_mayen
        return float(pchip([1, 150, 451, 810, 1200, 1225], [sd - 1.9, sd - 1.0, sd - 0.9, sd + 1.2, sm - 0.25, sm - 0.1],
                           [False, False, True, False, False, False], min(max(f, 1), 1225)))

    def minh(self, f):
        """Trả về x,y,z(offset),yaw,scale,tilt cho từng token quân Minh."""
        W = self.W
        head = self.minh_head(f)
        row = self.m_row.copy()
        # nén đội hình khi bị chặn (sau 1225)
        comp = smooth(lin(f, 1225, 1300))
        row_eff = row * (1 - 0.35 * comp)
        s = head - row_eff * SP
        # rút chạy của hậu quân sau khi chủ tướng tử trận
        retreat = smoother(lin(f, 1350, 1500)) * 2.6
        rear = row > 32
        s = s - retreat * rear * (0.7 + 0.6 * self.m_rand)
        x, y, tx, ty = W.route(s)
        nx, ny = -ty, tx
        off = self.m_col * SPC
        disorder = 0.02 + 0.10 * comp + 0.12 * smooth(lin(f, 1350, 1405)) * rear
        x = x + nx * off + self.m_jit[:, 0] * (1 + disorder * 30)
        y = y + ny * off + self.m_jit[:, 1] * (1 + disorder * 30)
        yaw = np.arctan2(ty, tx) - np.pi / 2
        yaw = np.where(rear & (retreat > 0.05), yaw + np.pi, yaw)
        scale = np.ones_like(x); tilt = np.zeros_like(x)
        # tiên phong bị đánh tan
        van = row < 34
        t0 = 1222 + self.m_rand * 55 + row * 0.9
        tr = clip01((f - t0) / 45.0) * van
        dirx = self.m_scat[:, 0] * 0.6 - tx * 0.5; diry = self.m_scat[:, 1] * 0.6 - ty * 0.5
        x = x + dirx * 0.22 * smooth(tr); y = y + diry * 0.22 * smooth(tr)
        dead = van & (self.m_rand < 0.8)
        fall = clip01((f - t0 - 18) / 10.0) * dead
        tilt = fall * 1.45
        scale = np.where(dead, 1 - smooth(clip01((f - t0 - 40) / 30.0)), scale)
        # xuất hiện ở cảnh hook
        appear = smooth(lin(f, 54 + self.m_row * 0.35, 64 + self.m_row * 0.35))
        scale = scale * appear
        # ẩn khi camera ở tầm vùng (cảnh 2, 6)
        vis = 1 - window(f, 165, 440, 10, 10)
        vis = vis * (1 - smooth(lin(f, 1505, 1525)))
        scale = scale * vis
        bob = np.abs(np.sin(f * 0.45 + self.m_phase)) * 0.006 * (1 - comp)
        return x, y, bob, yaw, scale, tilt

    def commander(self, f):
        """Vị trí đỉnh cờ soái của Liễu Thăng."""
        head = self.minh_head(f)
        comp = smooth(lin(f, 1225, 1300))
        s = head - self.commander_row * SP * (1 - 0.35 * comp)
        x, y, tx, ty = self.W.route(s)
        return x, y, tx, ty

    def decoy(self, f):
        W = self.W
        head = self.minh_head(f)
        lead = 1.1 - 0.5 * smooth(lin(f, 1150, 1205))
        s0 = head + lead
        # quay lại phản công
        turn = smooth(lin(f, 1205, 1225))
        charge = smoother(lin(f, 1215, 1265)) * 0.55
        s = s0 - self.d_row * SP * (1 - 2 * turn) - charge
        x, y, tx, ty = W.route(s)
        nx, ny = -ty, tx
        x = x + nx * self.d_col * SPC + self.d_jit[:, 0]; y = y + ny * self.d_col * SPC + self.d_jit[:, 1]
        yaw = np.arctan2(ty, tx) - np.pi / 2 + np.pi * turn
        sc = window(f, 860, 1500, 15, 30) * np.ones_like(x)
        bob = np.abs(np.sin(f * 0.6 + self.d_phase)) * 0.007
        return x, y, bob, yaw, sc, np.zeros_like(x)

    def ambush(self, f):
        """Phục binh: ẩn trên sườn núi, xung trận lúc 1212."""
        W = self.W
        n = len(self.amb)
        x = self.amb[:, 0].copy(); y = self.amb[:, 1].copy()
        t = smoother(clip01((f - 1212 - self.amb_delay) / 42.0))
        head = self.minh_head(f)
        # mục tiêu: điểm trên cột quân Minh cùng vị trí dọc
        st = np.clip(self.amb_s, head - 48 * SP, head)
        rx, ry, tx, ty = W.route(st)
        nx, ny = -ty * self.amb_side, tx * self.amb_side
        gx = rx + nx * 0.14 + self.amb_jit[:, 0] * 0.03
        gy = ry + ny * 0.14 + self.amb_jit[:, 1] * 0.03
        x = x * (1 - t) + gx * t; y = y * (1 - t) + gy * t
        # giao chiến: rung lắc
        melee = clip01((f - 1250 - self.amb_delay) / 10.0)
        x = x + np.sin(f * 0.9 + self.amb_phase) * 0.012 * melee
        y = y + np.cos(f * 1.1 + self.amb_phase) * 0.012 * melee
        # truy kích hậu quân Minh
        chase = smoother(lin(f, 1370, 1500)) * 1.6
        cx, cy, ctx, cty = W.route(st - chase)
        x = np.where(t > 0.99, x + (cx - rx) * (chase > 0), x)
        y = np.where(t > 0.99, y + (cy - ry) * (chase > 0), y)
        dx = gx - self.amb[:, 0]; dy = gy - self.amb[:, 1]
        yaw = np.arctan2(dy, dx) - np.pi / 2
        reveal = smooth(clip01((f - 895 - self.amb_cluster * 4) / 16.0))
        hook = window(f, 96, 152, 10, 4)   # thấp thoáng ở cảnh hook
        sc = np.maximum(reveal, hook) * (1 - smooth(lin(f, 1505, 1525)))
        crouch = 0.75 + 0.25 * t
        bob = np.abs(np.sin(f * 0.7 + self.amb_phase)) * 0.008 * t
        return x, y, bob, yaw, sc * crouch, np.zeros(n)


# =============================================================== cờ
class Flags:
    """Danh sách cờ: mỗi cờ có neo, chiều cao, tỉ lệ, phe, lịch xuất hiện."""
    def __init__(self, W, forces):
        self.W = W; self.F = forces
        self.items = []
        g = rng(7)
        # cờ Lam Sơn trên các điểm cao quanh thung lũng (hook + phục binh)
        for c, (cx, cy) in enumerate(forces.cluster_centers):
            for k in range(2):
                ox, oy = g.normal(0, 0.09, 2)
                self.items.append(dict(kind="hill", side=0, x=cx + ox, y=cy + oy, h=0.30, cl=c, k=k))
        # cờ trên đỉnh núi cao 2 bên (thế trận)
        for i in range(10):
            side = 1 if i % 2 == 0 else -1
            sc = forces.s_mayen - 4.0 + i * 0.55
            x, y, tx, ty = W.route(sc)
            nx, ny = -ty * side, tx * side
            best = None
            for d in np.linspace(0.6, 2.2, 17):
                hh = float(W.h(x + nx * d, y + ny * d))
                if best is None or hh > best[0]: best = (hh, x + nx * d, y + ny * d)
            self.items.append(dict(kind="peak", side=0, x=best[1], y=best[2], h=0.40, i=i))
        # cờ trong cột quân Minh (mỗi 12 hàng)
        for r in range(3, forces.m_rows, 9):
            self.items.append(dict(kind="minh", side=1, row=r, h=0.19))
        self.items.append(dict(kind="commander", side=2, h=0.34))
        # cờ nghi binh
        for r in (1, 6):
            self.items.append(dict(kind="decoy", side=0, row=r, h=0.19))
        # cờ vây Đông Quan (tầm vùng, kích thước theo màn hình)
        for i in range(14):
            self.items.append(dict(kind="siege", side=0, i=i, h=1.0))
        # cờ chiến thắng Xương Giang
        for i in range(7):
            self.items.append(dict(kind="xg", side=0, i=i, h=1.0))
        self.n = len(self.items)
        self.phase = g.random(self.n) * 6.28
        self.face = np.array([it["kind"] in ("siege", "xg") for it in self.items])

    def state(self, f, cam):
        """Trả về mảng (n, 7): x, y, zbase, height, scale, tilt, wave_amp."""
        W = self.W; Fo = self.F; zs = zscale(f)
        out = np.zeros((self.n, 7)); out[:, 6] = 1.0
        mx = None
        for i, it in enumerate(self.items):
            k = it["kind"]; sc = 0.0; tilt = 0.0; x = y = 0.0; hgt = it["h"]
            if k == "hill":
                x, y = it["x"], it["y"]
                pop1 = back_out(lin(f, 86 + it["cl"] * 3 + it["k"] * 4, 100 + it["cl"] * 3 + it["k"] * 4))
                v1 = pop1 * (1 - smooth(lin(f, 150, 160)))
                pop2 = back_out(lin(f, 890 + it["cl"] * 5 + it["k"] * 3, 910 + it["cl"] * 5 + it["k"] * 3))
                v2 = pop2 * (1 - smooth(lin(f, 1505, 1520)))
                sc = max(v1, v2)
            elif k == "peak":
                x, y = it["x"], it["y"]
                pop1 = back_out(lin(f, 90 + it["i"] * 3, 106 + it["i"] * 3)) * (1 - smooth(lin(f, 150, 160)))
                pop2 = back_out(lin(f, 838 + it["i"] * 4, 858 + it["i"] * 4)) * (1 - smooth(lin(f, 1505, 1520)))
                sc = max(pop1, pop2)
            elif k in ("minh", "commander", "decoy"):
                if mx is None:
                    mx = Fo.minh(f); dx_ = Fo.decoy(f)
                if k == "minh":
                    j = it["row"] * Fo.m_cols + 2
                    x, y = mx[0][j], mx[1][j]; sc = mx[4][j]; tilt = mx[5][j]
                elif k == "commander":
                    x, y, tx, ty = Fo.commander(f)
                    j = Fo.commander_row * Fo.m_cols + 2
                    sc = mx[4][j] if f < 1300 else (1 - smooth(lin(f, 1400, 1430)))
                    sc = max(sc, 0) * (1 - window(f, 165, 440, 10, 10))
                    tilt = smooth(lin(f, 1328, 1346)) * 1.35
                else:
                    j = it["row"] * Fo.d_cols + 1
                    x, y = dx_[0][j], dx_[1][j]; sc = dx_[4][j]
            elif k == "siege":
                p = W.places["dong_quan"]; s_ = screen_scale(cam, p[0], p[1], 0.0, 0.9)
                a = it["i"] / 14 * 2 * math.pi
                R = 6.5 * s_ / 0.9 * 0.9
                x, y = p[0] + math.cos(a) * R * 1.0, p[1] + math.sin(a) * R * 0.85
                hgt = s_ * 3.2
                v = back_out(lin(f, 298 + it["i"] * 2, 310 + it["i"] * 2)) * (1 - smooth(lin(f, 440, 450)))
                v = max(v, window(f, 1600, 1800, 12, 1))
                sc = v
            elif k == "xg":
                p = W.places["xuong_giang"]; s_ = screen_scale(cam, p[0], p[1], 0.0, 0.9)
                a = it["i"] / 7 * 2 * math.pi + 0.3
                R = 3.2 * s_
                x, y = p[0] + math.cos(a) * R, p[1] + math.sin(a) * R * 0.85
                hgt = s_ * 3.4
                sc = back_out(lin(f, 1600 + it["i"] * 3, 1614 + it["i"] * 3)) * (1 - smooth(lin(f, 1795, 1800)) * 0)
            z = float(W.h(x, y)) * zs
            out[i] = (x, y, z, hgt, sc, tilt, 1.0)
        return out

def screen_scale(cam, x, y, z, k):
    """Hệ số để vật có kích thước 'k' (đơn vị tương đối) giữ cỡ cố định trên màn hình."""
    pos, tgt, d, lens, F = cam
    dist = float(np.linalg.norm(np.array([x, y, z]) - pos))
    return k * dist * SENSOR / (lens * RES_X) * 30.0


# =============================================================== khói bụi
class Dust:
    """Hạt bụi/khói dạng billboard; mỗi slot là hàm thuần của frame."""
    N = 700

    def __init__(self, W, forces):
        self.W = W; self.F = forces
        g = rng(99)
        self.r = g.random((self.N, 8))
        # sự kiện bùng khói trận đánh: (frame, x, y, số hạt, cỡ)
        ev = []
        for k in range(60):
            fr = 1214 + g.random() * 120
            ev.append((fr, None, None, k))
        self.events = ev
        self.burst_rand = g.random((60, 4))

    def state(self, f, cam):
        """Trả về (N, 6): x, y, z, size, alpha, rot; và màu (N, 3)."""
        W = self.W; Fo = self.F; zs = zscale(f)
        out = np.zeros((self.N, 6)); col = np.ones((self.N, 3)) * np.array([0.78, 0.68, 0.52])
        r = self.r
        # 0..299: bụi hành quân sau cột quân Minh
        mx = Fo.minh(f)
        idx = np.arange(0, 300)
        life = 75.0
        birth = np.floor((f - r[idx, 0] * life) / life) * life + r[idx, 0] * life
        age = (f - birth) / life
        row = (r[idx, 1] * (Fo.m_rows - 1)).astype(int); j = row * Fo.m_cols + (r[idx, 2] * Fo.m_cols).astype(int)
        # vị trí sinh: vị trí token lúc sinh ~ vị trí hiện tại (đơn giản hoá) + trôi gió
        x = mx[0][j] + (age * 0.10) + r[idx, 3] * 0.05; y = mx[1][j] + age * 0.06
        z = W.h(x, y) * zs + 0.01 + age * 0.05
        vis = mx[4][j] * (Fo.minh_head(f) - Fo.minh_head(f - 1) > 0.0005 or f > 1225)
        a = np.sin(np.pi * clip01(age)) * 0.22 * vis
        a = a * (1 - window(f, 165, 440, 5, 5))
        sz = 0.10 + age * 0.22 + r[idx, 4] * 0.05
        out[idx] = np.stack([x, y, z, sz, a, r[idx, 5] * 6.28], 1)
        # 300..399: bụi nghi binh
        dxx = Fo.decoy(f)
        idx = np.arange(300, 400); life = 60.0
        birth = np.floor((f - r[idx, 0] * life) / life) * life + r[idx, 0] * life
        age = (f - birth) / life
        j = (r[idx, 1] * len(dxx[0])).astype(int) % len(dxx[0])
        x = dxx[0][j] + age * 0.08; y = dxx[1][j] + age * 0.05
        z = W.h(x, y) * zs + 0.01 + age * 0.05
        a = np.sin(np.pi * clip01(age)) * 0.2 * dxx[4][j]
        sz = 0.08 + age * 0.18
        out[idx] = np.stack([x, y, z, sz, a, r[idx, 5] * 6.28], 1)
        # 400..699: khói bụi trận đánh (bùng nổ tại điểm giao chiến)
        idx = np.arange(400, 700)
        ev = (idx - 400) % 60
        fr = np.array([self.events[e][0] for e in ev])
        br = self.burst_rand[ev]
        age = (f - fr - r[idx, 0] * 20) / (70 + 40 * r[idx, 1])
        head = Fo.minh_head(min(f, 1225))
        sc = head - br[:, 0] * 38 * SP
        rx, ry, tx, ty = W.route(sc)
        side = np.where(br[:, 1] > 0.5, 1, -1)
        bx = rx - ty * side * 0.08 * br[:, 2]; by = ry + tx * side * 0.08 * br[:, 2]
        ang = r[idx, 2] * 6.28
        spread = 0.05 + 0.25 * np.sqrt(clip01(age))
        x = bx + np.cos(ang) * spread * r[idx, 3]; y = by + np.sin(ang) * spread * r[idx, 3]
        z = W.h(x, y) * zs + 0.01 + clip01(age) * (0.10 + 0.2 * r[idx, 4])
        alive = (age > 0) & (age < 1)
        a = np.where(alive, np.sin(np.pi * clip01(age)) ** 0.7 * (0.35 + 0.25 * r[idx, 5]), 0.0)
        a = a * (1 - smooth(lin(f, 1490, 1510)))
        sz = 0.12 + clip01(age) * (0.35 + 0.25 * r[idx, 6])
        out[idx] = np.stack([x, y, z, sz, a, r[idx, 7] * 6.28], 1)
        dark = r[idx, 4] > 0.6
        col[idx[dark]] = np.array([0.42, 0.37, 0.32])
        return out, col


# =============================================================== tên bay
class Volleys:
    N = 420

    def __init__(self, W, forces):
        self.W = W; self.F = forces
        g = rng(5)
        self.r = g.random((self.N, 6))
        self.src = (g.random(self.N) * len(forces.amb)).astype(int)
        self.wave = (np.arange(self.N) % 3)

    def state(self, f, cam):
        """(N, 7): x, y, z, vx, vy, vz, alpha"""
        W = self.W; Fo = self.F; zs = zscale(f)
        f0 = 1206 + self.wave * 14 + self.r[:, 0] * 8
        T = 22.0
        u = (f - f0) / T
        alive = (u > 0) & (u < 1)
        p0 = Fo.amb[self.src]
        z0 = W.h(p0[:, 0], p0[:, 1]) * zs + 0.04
        head = Fo.minh_head(min(f, 1225))
        st = head - self.r[:, 1] * 40 * SP
        rx, ry, tx, ty = W.route(st)
        rx = rx + (self.r[:, 2] - 0.5) * 0.18; ry = ry + (self.r[:, 3] - 0.5) * 0.18
        z1 = W.h(rx, ry) * zs + 0.01
        uc = clip01(u)
        x = p0[:, 0] + (rx - p0[:, 0]) * uc; y = p0[:, 1] + (ry - p0[:, 1]) * uc
        arc = 0.35 + 0.2 * self.r[:, 4]
        z = z0 + (z1 - z0) * uc + 4 * arc * uc * (1 - uc)
        vx = (rx - p0[:, 0]); vy = (ry - p0[:, 1]); vz = (z1 - z0) + 4 * arc * (1 - 2 * uc)
        a = alive * (1 - smooth(lin(u, 0.85, 1.0))) * 0.95
        return np.stack([x, y, z, vx, vy, vz, a], 1)


# =============================================================== mũi tên chiến thuật (ruy băng)
class Ribbon:
    def __init__(self, name, pts, width, color, f0, f1, fade_out=None, dashed=False, zoff=0.06, head=2.2, screen=False):
        self.name = name; self.pts = np.asarray(pts, float); self.width = width; self.color = color
        self.f0, self.f1 = f0, f1; self.fade_out = fade_out; self.dashed = dashed; self.zoff = zoff
        self.head = head; self.screen = screen
        seg = np.hypot(*np.diff(self.pts, axis=0).T)
        self.S = np.concatenate([[0.0], np.cumsum(seg)]); self.L = self.S[-1]

    def at(self, s):
        x = np.interp(s, self.S, self.pts[:, 0]); y = np.interp(s, self.S, self.pts[:, 1])
        return x, y

def bezier(p0, p1, p2, n=60):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.asarray, (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2

def make_ribbons(W, Fo):
    R = []
    P = W.places
    # Cảnh 2: viện binh nhà Minh từ Nam Quan tiến xuống (tầm vùng)
    i_cl = np.searchsorted(W.S, W.s_of["chi_lang"] - 1.0)
    R.append(Ribbon("arrow_minh_in", W.R[:i_cl:4], 2.6, (0.12, 0.24, 0.52, 0.95), 222, 330, fade_out=(440, 452), zoff=0.4, head=3.4, screen=True))
    i_xg = len(W.R) - 1
    R.append(Ribbon("arrow_minh_plan", W.R[i_cl:i_xg:6], 1.5, (0.12, 0.24, 0.52, 0.8), 330, 405, fade_out=(440, 452), dashed=True, zoff=0.4, head=2.8, screen=True))
    # Cảnh 4: nghi binh nhử địch lùi sâu vào ải
    sA = Fo.s_mayen - 1.0; sB = Fo.s_mayen + 1.6
    ss = np.linspace(sA, sB, 40); x, y, tx, ty = W.route(ss)
    R.append(Ribbon("arrow_decoy", np.stack([x, y], 1), 0.16, (0.80, 0.10, 0.04, 0.97), 872, 935, fade_out=(1190, 1210), dashed=True, zoff=0.05, head=0.22))
    # Cảnh 5: gọng kìm phục binh 2 bên
    for k, c in enumerate(Fo.cluster_centers):
        side = 1 if k < 6 else -1
        sc = Fo.s_mayen - 3.2 + (k % 6) * (3.8 / 5)
        rx, ry, tx, ty = W.route(min(sc, Fo.s_mayen - 0.2))
        tgt = np.array([rx - ty * side * 0.12, ry + tx * side * 0.12])
        mid = (c + tgt) / 2 + np.array([tx, ty]) * 0.25
        R.append(Ribbon(f"arrow_amb{k}", bezier(c, mid, tgt, 30), 0.13, (0.80, 0.10, 0.04, 0.97), 1208 + (k % 6) * 3, 1236 + (k % 6) * 3,
                        fade_out=(1300, 1330), zoff=0.05, head=0.2))
    # Cảnh 6: thắng lợi lan tới Xương Giang (tầm vùng)
    i0 = np.searchsorted(W.S, W.s_of["chi_lang"]); i1 = np.searchsorted(W.S, W.s_of["xuong_giang"])
    R.append(Ribbon("arrow_to_xg", W.R[i0:i1:4], 2.4, (0.80, 0.12, 0.05, 0.97), 1530, 1600, fade_out=None, zoff=0.4, head=3.4, screen=True))
    # quân Minh rút khỏi Đông Quan về nước
    dq = P["dong_quan"]; nq = P["nam_quan"]
    pts = bezier(dq + np.array([3, 4]), np.array([-40.0, 10.0]), nq + np.array([-6, 3]), 80)
    R.append(Ribbon("arrow_minh_out", pts, 1.8, (0.12, 0.24, 0.52, 0.85), 1665, 1745, fade_out=None, dashed=True, zoff=0.5, head=3.0, screen=True))
    return R


# =============================================================== nhãn chữ (billboard)
# (key, text, font, px_height, anchor(place or (x,y)), lift_px, f_in, f_out, style)
LABELS = [
    ("dai_viet", "ĐẠI VIỆT", "serif", 64, (-40.0, -22.0), 0, 1, 70, "map"),
    ("dai_minh", "ĐẠI MINH", "serif", 46, (30.0, 64.0), 0, 1, 70, "map"),
    ("dai_viet2", "ĐẠI VIỆT", "serif", 58, (-40.0, -22.0), 0, 175, 450, "map"),
    ("dai_minh2", "ĐẠI MINH", "serif", 40, (17.0, 57.0), 0, 175, 450, "map"),
    ("dai_viet3", "ĐẠI VIỆT", "serif", 64, (-64.0, -12.0), 0, 1690, 1801, "map"),
    ("dai_minh3", "ĐẠI MINH", "serif", 46, (30.0, 64.0), 0, 1690, 1801, "map"),
    ("lbl_minh_hook", "QUÂN MINH", "sans", 30, "minh_head", 70, 92, 150, "blue"),
    ("dong_quan", "ĐÔNG QUAN", "sans", 34, "dong_quan", 95, 290, 448, "pin"),
    ("dong_quan_sub", "quân Minh bị vây hãm", "sansm", 24, "dong_quan", 56, 300, 448, "sub"),
    ("nam_quan", "ẢI NAM QUAN", "sans", 28, "nam_quan", 80, 205, 448, "pin"),
    ("lbl_lieu", "VIỆN BINH LIỄU THĂNG · 10 VẠN QUÂN", "sans", 26, "arrow_head", 70, 250, 345, "blue"),
    ("chi_lang_r", "ẢI CHI LĂNG", "sans", 30, "chi_lang", 80, 345, 448, "pin"),
    ("chi_lang", "ẢI CHI LĂNG", "sans", 46, "chi_lang", 150, 482, 805, "pin"),
    ("ma_yen", "NÚI MÃ YÊN", "sans", 26, "ma_yen", 80, 590, 805, "pin"),
    ("hem", "LỐI ĐI HẸP", "sans", 30, (-1.25, -0.9), 60, 563, 705, "pin"),
    ("lbl_minh_s3", "QUÂN MINH", "sans", 28, "minh_head", 70, 700, 1000, "blue"),
    ("decoy", "NGHI BINH NHỬ ĐỊCH", "sans", 26, "decoy", 70, 880, 1100, "red"),
    ("amb_w", "PHỤC BINH LAM SƠN", "sans", 28, "amb_w", 70, 905, 1215, "red"),
    ("amb_e", "PHỤC BINH LAM SƠN", "sans", 28, "amb_e", 70, 915, 1215, "red"),
    ("lieu_thang", "LIỄU THĂNG TỬ TRẬN", "sans", 34, "commander", 110, 1334, 1478, "red"),
    ("ma_yen2", "núi Mã Yên", "sansm", 24, "commander", 70, 1340, 1478, "sub"),
    ("chi_lang6", "CHI LĂNG", "sans", 30, "chi_lang", 80, 1515, 1801, "pin_red"),
    ("xuong_giang", "XƯƠNG GIANG", "sans", 34, "xuong_giang", 95, 1596, 1801, "pin_red"),
    ("dong_quan6", "ĐÔNG QUAN", "sans", 28, "dong_quan", 85, 1640, 1801, "pin"),
]

PINS = [  # vòng xung quanh điểm trên mặt đất (key, place, px_radius, f_in, f_out, color)
    ("pin_dq", "dong_quan", 26, 290, 448, (0.85, 0.20, 0.08)),
    ("pin_nq", "nam_quan", 18, 205, 448, (0.15, 0.25, 0.48)),
    ("pin_cl_r", "chi_lang", 18, 330, 448, (0.85, 0.20, 0.08)),
    ("pin_cl", "chi_lang", 26, 482, 805, (0.85, 0.20, 0.08)),
    ("pin_my", "ma_yen", 18, 590, 805, (0.85, 0.20, 0.08)),
    ("pin_lt", "commander", 30, 1332, 1478, (0.95, 0.25, 0.08)),
    ("pin_cl6", "chi_lang", 20, 1515, 1801, (0.85, 0.20, 0.08)),
    ("pin_xg", "xuong_giang", 30, 1596, 1801, (0.95, 0.25, 0.08)),
    ("pin_dq6", "dong_quan", 20, 1640, 1801, (0.85, 0.20, 0.08)),
]


# =============================================================== điều phối cập nhật trong Blender
class Runtime:
    def __init__(self, root):
        self.root = Path(root)
        self.W = World(self.root)
        self.Fo = Forces(self.W)
        self.Fl = Flags(self.W, self.Fo)
        self.Du = Dust(self.W, self.Fo)
        self.Vo = Volleys(self.W, self.Fo)
        self.RB = make_ribbons(self.W, self.Fo)
        self.tok_V, self.tok_F = token_template()
        self.flag_V, self.flag_F, self.flag_UV, self.flag_np = flag_template()
        self._ribbon_head_xy = None
        self.wind_ang = 0.6

    # ------------------------------------------------ hình học
    def tokens_verts(self, x, y, bob, yaw, sc, tilt, zs):
        W = self.W
        V = self.tok_V
        n = len(x)
        z = W.h(x, y) * zs + bob
        c, s = np.cos(yaw), np.sin(yaw)
        # nghiêng (ngã xuống) quanh trục x cục bộ
        ct, st = np.cos(tilt), np.sin(tilt)
        vx = V[None, :, 0]; vy = V[None, :, 1] * ct[:, None] - V[None, :, 2] * st[:, None]
        vz = V[None, :, 1] * st[:, None] + V[None, :, 2] * ct[:, None]
        vx = vx * sc[:, None]; vy = vy * sc[:, None]; vz = vz * sc[:, None]
        X = x[:, None] + vx * c[:, None] - vy * s[:, None]
        Y = y[:, None] + vx * s[:, None] + vy * c[:, None]
        Z = z[:, None] + vz
        return np.stack([X, Y, Z], -1).reshape(-1, 3)

    def flags_verts(self, st, f, basis=None):
        V = self.flag_V; npole = self.flag_np
        n = len(st)
        x, y, z, hgt, sc, tilt, amp = st.T
        H = hgt * sc
        loc = np.zeros((n, len(V), 3))
        pw = np.maximum(H * 0.035, 1e-6)
        loc[:, :npole, 0] = V[None, :npole, 0] / 0.006 * pw[:, None]
        loc[:, :npole, 1] = V[None, :npole, 1] / 0.006 * pw[:, None]
        loc[:, :npole, 2] = V[None, :npole, 2] * H[:, None]
        u = V[npole:, 0]; vz = V[npole:, 2]
        L = 0.62 * H[:, None]
        ph = self.Fl.phase[:, None]
        wave = np.sin(u[None, :] * 5.5 - f * 0.35 + ph) * 0.12 * u[None, :] * amp[:, None]
        droop = -0.06 * u[None, :] ** 2
        loc[:, npole:, 0] = u[None, :] * L * np.cos(wave * 0.8)
        loc[:, npole:, 1] = wave * L
        loc[:, npole:, 2] = (vz[None, :] + droop) * H[:, None]
        # nghiêng đổ (cờ soái)
        ct, stt = np.cos(tilt)[:, None], np.sin(tilt)[:, None]
        lx = loc[..., 0] * ct + loc[..., 2] * stt; lz = -loc[..., 0] * stt + loc[..., 2] * ct; ly = loc[..., 1]
        ang = self.wind_ang; ca, sa = math.cos(ang), math.sin(ang)
        X = lx * ca - ly * sa; Y = lx * sa + ly * ca; Z = lz
        if basis is not None:
            right, up, fwd = basis
            face = self.Fl.face[:, None]
            Xf = lx * right[0] + ly * (-fwd[0]) + lz * up[0]
            Yf = lx * right[1] + ly * (-fwd[1]) + lz * up[1]
            Zf = lx * right[2] + ly * (-fwd[2]) + lz * up[2]
            X = np.where(face, Xf, X); Y = np.where(face, Yf, Y); Z = np.where(face, Zf, Z)
        return np.stack([x[:, None] + X, y[:, None] + Y, z[:, None] + Z], -1).reshape(-1, 3)

    def billboard_quads(self, P, size, rot, cam_right, cam_up):
        n = len(P)
        c, s = np.cos(rot), np.sin(rot)
        corners = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
        out = np.zeros((n, 4, 3))
        for k, (a, b) in enumerate(corners):
            ra = a * c - b * s; rb = a * s + b * c
            out[:, k, :] = P + (ra[:, None] * cam_right[None, :] + rb[:, None] * cam_up[None, :]) * size[:, None]
        return out.reshape(-1, 3)

    def streak_quads(self, st, cam_pos):
        P = st[:, :3]; v = st[:, 3:6]
        vn = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
        view = P - cam_pos[None, :]; view /= np.linalg.norm(view, axis=1, keepdims=True) + 1e-9
        side = np.cross(vn, view); side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9
        L = 0.09; Wd = 0.006
        a = (st[:, 6] > 0.01)[:, None]
        P0 = P - vn * L; P1 = P
        q = np.stack([P0 - side * Wd, P1 - side * Wd, P1 + side * Wd, P0 + side * Wd], 1)
        q = np.where(a[:, :, None], q, P[:, None, :])
        return q.reshape(-1, 3)

    def ribbon_verts(self, rb, f, cam, M):
        """Ruy băng: M+1 mặt cắt + đầu mũi tên 3 đỉnh. Trả về verts (2(M+1)+3, 3), uv s-values."""
        W = self.W; zs = zscale(f)
        g = smoother(lin(f, rb.f0, rb.f1))
        Lv = max(g * rb.L, 1e-4)
        w = rb.width; hl = rb.head
        if rb.screen:
            k_ = float(np.clip(cam[2] / 150.0, 0.22, 1.4)); w *= k_; hl *= k_
        sbody = max(Lv - hl * 0.8, 1e-4)
        ss = np.linspace(0, sbody, M + 1)
        x, y = rb.at(ss)
        dx = np.gradient(x); dy = np.gradient(y); nn = np.hypot(dx, dy) + 1e-9
        tx, ty = dx / nn, dy / nn
        taper = 0.45 + 0.55 * smooth(clip01(ss / max(rb.L * 0.25, 1e-3)))
        hw = w * 0.5 * taper * (g > 0)
        z = W.h(x, y) * zs + rb.zoff
        L = np.stack([x - ty * hw, y + tx * hw, z], 1); Rr = np.stack([x + ty * hw, y - tx * hw, z], 1)
        V = np.empty((2 * (M + 1) + 3, 3)); V[0:2 * (M + 1):2] = L; V[1:2 * (M + 1):2] = Rr
        # đầu mũi tên
        hx, hy = rb.at(min(Lv, rb.L)); bx, by = x[-1], y[-1]
        dxh, dyh = hx - bx, hy - by; nh = math.hypot(dxh, dyh) + 1e-9
        txh, tyh = dxh / nh, dyh / nh
        hwid = w * 1.05 * (g > 0)
        zb = float(W.h(bx, by)) * zs + rb.zoff; zh = float(W.h(hx, hy)) * zs + rb.zoff
        V[-3] = (bx - tyh * hwid, by + txh * hwid, zb); V[-2] = (bx + tyh * hwid, by - txh * hwid, zb); V[-1] = (hx, hy, zh)
        self._ribbon_head = (hx, hy)
        return V, ss, Lv

# ---------------------------------------------------------------------- bpy
_RT = None

def project_root():
    if bpy is not None and bpy.data.filepath:
        return Path(bpy.path.abspath("//"))
    return Path(__file__).resolve().parent.parent

def get_rt():
    global _RT
    if _RT is None:
        _RT = Runtime(project_root())
    return _RT

def _set_mesh(obj, V):
    me = obj.data
    me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    me.update()

def _set_obj_alpha(obj, a, rgb=None):
    c = list(obj.color)
    if rgb is not None:
        c[0], c[1], c[2] = rgb
    a = float(a) * float(obj.get("base_a", 1.0))
    c[3] = a
    obj.color = c
    obj.hide_render = bool(a <= 0.003)
    obj.hide_viewport = bool(a <= 0.003)

def update(scene, f=None):
    """Cập nhật toàn bộ đối tượng động cho frame hiện tại."""
    rt = get_rt()
    if f is None:
        f = scene.frame_current
    W = rt.W; Fo = rt.Fo
    cam = cam_state(W, f)
    pos, tgt, d, lens, Fv = cam
    zs = zscale(f)
    q = Vector(Fv).to_track_quat("-Z", "Y")
    right = np.array(q @ Vector((1, 0, 0))); up = np.array(q @ Vector((0, 1, 0)))
    ob = bpy.data.objects
    # tham số khí quyển
    ng = bpy.data.node_groups.get("ATM")
    if ng:
        ng.nodes["fog_start"].outputs[0].default_value = d * 1.25
        ng.nodes["fog_end"].outputs[0].default_value = d * 6.0 + 15.0
        ng.nodes["time"].outputs[0].default_value = f / FPS
    # quân đội
    mx = Fo.minh(f)
    _set_mesh(ob["Army_Minh"], rt.tokens_verts(*mx, zs))
    dx_ = Fo.decoy(f); am = Fo.ambush(f)
    xs = np.concatenate([dx_[0], am[0]]); ys = np.concatenate([dx_[1], am[1]])
    bo = np.concatenate([dx_[2], am[2]]); ya = np.concatenate([dx_[3], am[3]])
    sc = np.concatenate([dx_[4], am[4]]); ti = np.concatenate([dx_[5], am[5]])
    _set_mesh(ob["Army_LamSon"], rt.tokens_verts(xs, ys, bo, ya, sc, ti, zs))
    # cờ
    fst = rt.Fl.state(f, cam)
    rt.wind_ang = math.atan2(right[1], right[0]) + 0.45
    _set_mesh(ob["Flags"], rt.flags_verts(fst, f, (right, up, np.asarray(Fv))))
    # bụi
    dst, dcol = rt.Du.state(f, cam)
    P = dst[:, :3]; size = dst[:, 3]; alpha = dst[:, 4]
    size = np.where(alpha > 0.003, size, 0.0)
    _set_mesh(ob["Dust"], rt.billboard_quads(P, size, dst[:, 5], right, up))
    ca = ob["Dust"].data.color_attributes["Col"]
    cc = np.concatenate([np.repeat(dcol, 4, 0), np.repeat(alpha, 4)[:, None]], 1)
    ca.data.foreach_set("color", cc.astype(np.float32).ravel())
    # tên bay
    vst = rt.Vo.state(f, cam)
    _set_mesh(ob["Volley"], rt.streak_quads(vst, pos))
    # ruy băng
    for rb in rt.RB:
        o = ob.get(rb.name)
        if o is None: continue
        a = rb.color[3] * smooth(lin(f, rb.f0 - 1, rb.f0 + 3))
        if rb.fade_out:
            a *= 1 - smooth(lin(f, rb.fade_out[0], rb.fade_out[1]))
        if a > 0.003:
            V, ss, Lv = rt.ribbon_verts(rb, f, cam, o["M"])
            _set_mesh(o, V)
            o["Lv"] = float(Lv)
            if rb.name == "arrow_minh_in":
                rt._ribbon_head_xy = rt._ribbon_head
        _set_obj_alpha(o, a)
    # nhãn
    anchors = label_anchors(rt, f, cam)
    for key, text, font, px, anc, lift, f0, f1, style in LABELS:
        e = ob.get("LBL_" + key)
        if e is None: continue
        a = window(f, f0, f1, 9, 9)
        if a <= 0.003:
            for c in e.children: _set_obj_alpha(c, 0)
            st_ = ob.get("STEM_" + key)
            if st_ is not None: _set_obj_alpha(st_, 0)
            continue
        ax, ay = anchors[key]
        if style == "map":
            z = float(W.h(ax, ay)) * zs + 0.6
            e.location = (ax, ay, z)
            e.rotation_euler = (0, 0, math.radians(27.5) if key.endswith("2") else 0.0)
            k = 1.0
            e.scale = (k, k, k)
            for c in e.children: _set_obj_alpha(c, a * 0.55)
            continue
        z0 = float(W.h(ax, ay)) * zs
        dist = float(np.linalg.norm(np.array([ax, ay, z0]) - pos))
        kpx = dist * SENSOR / (lens * RES_X)          # km trên mỗi pixel
        pop = back_out(lin(f, f0, f0 + 12), 2.0)
        lifted = np.array([ax, ay, z0]) + up * (lift * kpx)
        PULL = 0.35
        lp = pos + (lifted - pos) * PULL
        kpx2 = kpx * PULL
        s = px * kpx2 * pop
        e.location = Vector(lp)
        e.rotation_mode = "QUATERNION"; e.rotation_quaternion = q
        e.scale = (s, s, s)
        for c in e.children: _set_obj_alpha(c, a)
        stem = ob.get("STEM_" + key)
        if stem is not None:
            top = np.array(e.location) - up * px * kpx2 * 0.55; base = np.array([ax, ay, z0])
            wb = right * kpx * 1.5; wt = right * kpx2 * 1.5
            _set_mesh(stem, np.array([base - wb, base + wb, top + wt, top - wt]))
            _set_obj_alpha(stem, a * 0.9)
    # vòng ghim
    for key, place, rpx, f0, f1, colr in PINS:
        o = ob.get("PIN_" + key)
        if o is None: continue
        a = window(f, f0, f1, 9, 9)
        if a <= 0.003:
            _set_obj_alpha(o, 0); continue
        if place == "commander":
            ax, ay = anchors["commander"]
        else:
            ax, ay = W.places[place]
        z0 = float(W.h(ax, ay)) * zs
        dist = float(np.linalg.norm(np.array([ax, ay, z0]) - pos))
        kpx = dist * SENSOR / (lens * RES_X)
        pulse = 1.0 + 0.25 * math.sin(f * 0.25)
        s = rpx * kpx * pulse * back_out(lin(f, f0, f0 + 12))
        o.location = (ax, ay, z0 + kpx * 2)
        o.scale = (s, s, s)
        _set_obj_alpha(o, a * (0.9 - 0.2 * math.sin(f * 0.25)))
    # thành Đông Quan & Xương Giang (biểu tượng tầm vùng)
    for key, place, f0, f1 in (("Citadel_DQ", "dong_quan", 288, 448), ("Citadel_DQ6", "dong_quan", 1640, 1801), ("Citadel_XG", "xuong_giang", 1592, 1801)):
        o = ob.get(key)
        if o is None: continue
        a = window(f, f0, f1, 9, 9)
        p = W.places[place]
        z0 = float(W.h(p[0], p[1])) * zs
        s = screen_scale(cam, p[0], p[1], z0, 1.0) * back_out(lin(f, f0, f0 + 14))
        o.location = (p[0], p[1], z0); o.scale = (s, s, s)
        o.hide_render = bool(a <= 0.003); o.hide_viewport = o.hide_render
    # sương & mây
    for fo_name, base in (("Fog_Valley3", 0.45),):
        fo = ob.get(fo_name)
        if fo:
            a = base * fog_sched(f)
            a *= smooth(lin(f, 30, 60))
            _set_obj_alpha(fo, a)
    fo = ob.get("Fog_Valley")
    if fo:
        a = 0.40 * fog_sched(f)
        _set_obj_alpha(fo, a)
    fo = ob.get("Fog_Valley2")
    if fo:
        a = 0.32 * fog_sched(f)
        _set_obj_alpha(fo, a)
    cl = ob.get("Clouds")
    if cl:
        a = 0.75 * (1 - smooth(lin(f, 30, 44)))
        _set_obj_alpha(cl, a)
    # địa hình nhô lên
    for o in bpy.data.collections["Terrain"].objects:
        o.scale = (1, 1, zs)


def fog_sched(f):
    """Mật độ sương thung lũng theo cảnh: nhẹ ở hook, dày ở cảnh địa hình, mỏng khi giao chiến."""
    return float(pchip([1, 40, 70, 150, 165, 440, 470, 700, 820, 900, 1200, 1480, 1500, 1530],
                       [0.0, 0.0, 0.35, 0.35, 0.0, 0.0, 0.75, 0.75, 0.5, 0.35, 0.25, 0.25, 0.1, 0.0],
                       [True] * 14, f))


def label_anchors(rt, f, cam):
    W = rt.W; Fo = rt.Fo
    A = {}
    mx = None
    for key, text, font, px, anc, lift, f0, f1, style in LABELS:
        if isinstance(anc, tuple):
            A[key] = anc
        elif anc in W.places:
            A[key] = tuple(W.places[anc])
        elif anc == "minh_head":
            x, y, tx, ty = W.route(Fo.minh_head(f) - 8 * SP); A[key] = (float(x), float(y))
        elif anc == "decoy":
            d = Fo.decoy(f); A[key] = (float(d[0].mean()), float(d[1].mean()))
        elif anc == "amb_w":
            A[key] = tuple(Fo.cluster_centers[:6].mean(0))
        elif anc == "amb_e":
            A[key] = tuple(Fo.cluster_centers[6:].mean(0))
        elif anc == "commander":
            x, y, tx, ty = Fo.commander(min(f, 1372)); A[key] = (float(x), float(y))
        elif anc == "arrow_head":
            rb = rt.RB[0]
            g = smoother(lin(f, rb.f0, rb.f1)); x, y = rb.at(g * rb.L); A[key] = (float(x), float(y))
        else:
            A[key] = (0.0, 0.0)
    A["commander"] = A.get("lieu_thang", (0, 0))
    return A


def frame_handler(scene, depsgraph=None):
    try:
        update(scene)
    except Exception as ex:  # không làm hỏng giao diện nếu thiếu dữ liệu
        print("chilang_runtime update error:", ex)


def register():
    if bpy is None: return
    hs = bpy.app.handlers.frame_change_pre
    for h in list(hs):
        if getattr(h, "__name__", "") == "frame_handler":
            hs.remove(h)
    hs.append(frame_handler)


if bpy is not None:
    register()
