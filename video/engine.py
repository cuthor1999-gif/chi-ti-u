"""Video doc 9:16 (1080x1920, 30fps, 25s): cau tao dong co turbofan 3 truc cua Airbus A380.
Render bang pycairo, ghep nhac bang ffmpeg.  Chay: python3 engine.py out.mp4 music.wav
"""
import cairo, math, sys, subprocess
import numpy as np
from multiprocessing import Pool

W, H, FPS, DUR = 1080, 1920, 30, 25
NF = FPS * DUR
PI2 = 2 * math.pi
R = np.random.default_rng(3)


def smooth(a, b, x):
    y = min(max((x - a) / (b - a), 0.0), 1.0)
    return y * y * (3 - 2 * y)


def lerp(a, b, x):
    return a + (b - a) * x


def mix(c1, c2, x):
    return tuple(lerp(a, b, x) for a, b in zip(c1, c2))


def prof(points):
    ys = np.array([p[0] for p in points], float)
    rs = np.array([p[1] for p in points], float)
    return lambda y: float(np.interp(y, ys, rs))


# ---------------- hinh hoc (don vi the gioi, truc dong co = x=0, khi di theo +y)
NAC_OUT = prof([(0, 392), (25, 412), (80, 424), (400, 426), (800, 392), (950, 352)])
NAC_IN = prof([(0, 372), (20, 362), (110, 366), (400, 372), (800, 342), (950, 326)])
COWL = prof([(196, 148), (215, 162), (260, 174), (450, 182), (700, 192), (900, 204), (1080, 190), (1120, 158)])
CASE = prof([(205, 146), (220, 146), (430, 124), (445, 122), (620, 110), (640, 150), (745, 150),
             (760, 126), (1080, 168), (1120, 150)])
HUB = prof([(40, 0), (55, 30), (80, 52), (110, 68), (130, 74), (205, 74), (220, 74), (430, 90), (445, 92),
            (620, 96), (640, 70), (745, 70), (760, 96), (1080, 84), (1120, 72), (1250, 0)])

SHAFTS = {  # ten: (ban kinh, y0, y1, ti le toc do, mau)
    "HP": (36, 445, 805, 2.4, (0.95, 0.75, 0.35)),
    "IP": (25, 215, 860, 1.6, (0.45, 0.9, 0.55)),
    "LP": (13, 110, 1095, 1.0, (0.45, 0.75, 1.0)),
}

COMP = [  # ten, y0, y1, rmax, mau, ty le zoom, tam y
    ("fan", 62, 205, 372, (0.30, 0.85, 1.00), 1.30, 330),
    ("ipc", 212, 438, 160, (0.35, 1.00, 0.55), 2.35, 325),
    ("hpc", 441, 626, 160, (0.85, 1.00, 0.30), 2.55, 535),
    ("comb", 628, 752, 160, (1.00, 0.55, 0.15), 2.55, 690),
    ("hpt", 754, 858, 160, (1.00, 0.25, 0.25), 2.75, 806),
    ("lpt", 860, 1084, 175, (0.95, 0.35, 0.95), 2.25, 972),
]
COMP_COL = {c[0]: c[4] for c in COMP}

# hang canh: (y, be rong, rotor?, thuoc cum, truc)
ROWS = []
for i in range(8):
    y = 222 + i * 26
    ROWS.append((y, 11, True, "ipc", "IP"))
    ROWS.append((y + 14, 8, False, "ipc", None))
for i in range(6):
    y = 450 + i * 28
    ROWS.append((y, 11, True, "hpc", "HP"))
    ROWS.append((y + 15, 9, False, "hpc", None))
ROWS.append((758, 9, False, "hpt", None))
ROWS.append((772, 14, True, "hpt", "HP"))
ROWS.append((808, 9, False, "hpt", None))
ROWS.append((822, 15, True, "hpt", "IP"))
for i in range(5):
    y = 866 + i * 43
    ROWS.append((y, 12, False, "lpt", None))
    ROWS.append((y + 17, 18, True, "lpt", "LP"))

# ---------------- hat khi
NB_BY, NB_CORE = 300, 190
by_u = R.uniform(0.05, 0.95, NB_BY)
by_s0 = R.uniform(0, 1, NB_BY)
by_side = R.choice([-1, 1], NB_BY)
by_v = R.uniform(0.85, 1.15, NB_BY)
co_u = R.uniform(0.1, 0.9, NB_CORE)
co_s0 = R.uniform(0, 1, NB_CORE)
co_side = R.choice([-1, 1], NB_CORE)
co_v = R.uniform(0.9, 1.1, NB_CORE)

BY_IN = prof([(-250, 190), (60, 195), (110, 120), (200, 152), (215, 162), (260, 174), (450, 182), (700, 192),
              (900, 204), (1080, 190), (1120, 160), (1600, 210)])
BY_OUT = prof([(-250, 385), (0, 368), (110, 364), (400, 370), (800, 340), (950, 324), (1600, 400)])
CO_IN = prof([(-250, 20), (60, 70), (110, 74), (205, 76), (430, 92), (445, 94), (620, 98), (640, 74), (745, 74),
              (760, 98), (1080, 86), (1120, 74), (1250, 0), (1600, 0)])
CO_OUT = prof([(-250, 175), (60, 185), (110, 150), (205, 143), (430, 122), (445, 120), (620, 108), (640, 148),
               (745, 148), (760, 124), (1080, 166), (1120, 148), (1600, 200)])
CORE_WARP = prof([(0, -250), (300, 100), (560, 230), (900, 620), (1030, 760), (1200, 1120), (1420, 1600)])
CORE_SMAX = 1420.0


def core_color(y):
    stops = [(-300, (0.45, 0.85, 1.0)), (600, (0.6, 0.95, 1.0)), (650, (1.0, 1.0, 0.8)), (720, (1.0, 0.75, 0.25)),
             (900, (1.0, 0.45, 0.15)), (1300, (0.9, 0.3, 0.2)), (1700, (0.6, 0.2, 0.2))]
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        if y <= y1:
            return mix(c0, c1, (y - y0) / (y1 - y0) if y >= y0 else 0)
    return stops[-1][1]


# ---------------- thoi gian
T_HL = [8.5 + 1.85 * i for i in range(6)]


def fan_angle(t):
    # tich phan toc do quat (vong/giay), tang toc 0-4.5s
    a, dt, tt = 0.0, 1.0 / 120, 0.0
    while tt < t:
        w = 0.12 + 0.43 * smooth(0, 4.5, tt)
        a += w * dt * PI2
        tt += dt
    return a


def camera(t):
    keys = [(0, 650, 1.12), (7.9, 650, 1.12)]
    for i, c in enumerate(COMP):
        keys.append((T_HL[i] + 0.65, c[6], c[5]))
        keys.append((T_HL[i] + 1.85, c[6], c[5]))
    keys.append((T_HL[-1] + 2.85, 650, 1.12))
    keys.append((25.0, 640, 1.2))
    for (t0, y0, s0), (t1, y1, s1) in zip(keys, keys[1:]):
        if t <= t1:
            x = smooth(t0, t1, t)
            return lerp(y0, y1, x), lerp(s0, s1, x)
    return keys[-1][1], keys[-1][2]


# ---------------- tien ich ve
def side_shape(ctx, fa, fb, y0, y1, sgn, step=5):
    ys = np.arange(y0, y1 + 0.01, step)
    ctx.move_to(sgn * fa(ys[0]), ys[0])
    for y in ys[1:]:
        ctx.line_to(sgn * fa(y), y)
    for y in ys[::-1]:
        ctx.line_to(sgn * fb(y), y)
    ctx.close_path()


def sym_shape(ctx, fr, y0, y1, step=5):
    """vung giua -fr(y) va +fr(y)"""
    ys = np.arange(y0, y1 + 0.01, step)
    ctx.move_to(fr(ys[0]), ys[0])
    for y in ys[1:]:
        ctx.line_to(fr(y), y)
    for y in ys[::-1]:
        ctx.line_to(-fr(y), y)
    ctx.close_path()


def rgb(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0], c[1], c[2], a)


def metal_grad(x0, x1, c0, c1):
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgb(0, *c0)
    g.add_color_stop_rgb(0.45, *mix(c0, (1, 1, 1), 0.25))
    g.add_color_stop_rgb(1, *c1)
    return g


def background(ctx):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.035, 0.06, 0.12)
    g.add_color_stop_rgb(1, 0.02, 0.035, 0.07)
    ctx.set_source(g)
    ctx.paint()
    ctx.set_line_width(1)
    ctx.set_source_rgba(0.3, 0.5, 0.8, 0.06)
    for x in range(0, W + 1, 54):
        ctx.move_to(x + 0.5, 0); ctx.line_to(x + 0.5, H)
    for y in range(0, H + 1, 54):
        ctx.move_to(0, y + 0.5); ctx.line_to(W, y + 0.5)
    ctx.stroke()


def vignette(ctx):
    g = cairo.RadialGradient(W / 2, H / 2, H * 0.25, W / 2, H / 2, H * 0.62)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.75)
    ctx.set_source(g)
    ctx.paint()


# ---------------- goc nhin chinh dien (mo dau)
def front_view(ctx, ang, t):
    # vanh nacelle
    g = cairo.RadialGradient(0, 0, 360, 0, 0, 430)
    g.add_color_stop_rgb(0, 0.25, 0.28, 0.34)
    g.add_color_stop_rgb(0.4, 0.78, 0.82, 0.9)
    g.add_color_stop_rgb(1, 0.32, 0.36, 0.43)
    ctx.arc(0, 0, 428, 0, PI2)
    ctx.arc_negative(0, 0, 364, PI2, 0)
    ctx.set_source(g)
    ctx.fill()
    # long trong toi
    g = cairo.RadialGradient(0, 0, 60, 0, 0, 366)
    g.add_color_stop_rgb(0, 0.12, 0.14, 0.2)
    g.add_color_stop_rgb(1, 0.03, 0.04, 0.07)
    ctx.arc(0, 0, 365, 0, PI2)
    ctx.set_source(g)
    ctx.fill()
    # vanh loi phia sau
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.4, 0.5, 0.65, 0.35)
    ctx.arc(0, 0, 160, 0, PI2)
    ctx.stroke()
    # canh quat (co mo chuyen dong)
    NB = 22
    speed = 0.12 + 0.43 * smooth(0, 4.5, t)
    ghosts = [(0, 1.0)] if speed < 0.25 else [(-0.05, 0.25), (-0.025, 0.45), (0, 1.0)]
    for off, al in ghosts:
        for i in range(NB):
            phi = ang + off * speed * 4 + PI2 * i / NB
            le, te = [], []
            for k in range(11):
                f = k / 10
                r = lerp(72, 360, f)
                beta = math.radians(lerp(30, 64, f))
                chord = lerp(62, 50, f)
                d = chord * 0.5 * math.sin(beta) / r
                sweep = 0.22 * f * f
                le.append((r * math.cos(phi + sweep - d), r * math.sin(phi + sweep - d)))
                te.append((r * math.cos(phi + sweep + d), r * math.sin(phi + sweep + d)))
            ctx.move_to(*le[0])
            for p in le[1:]:
                ctx.line_to(*p)
            for p in te[::-1]:
                ctx.line_to(*p)
            ctx.close_path()
            lit = 0.5 + 0.5 * math.cos(phi - 0.8)
            c = mix((0.25, 0.3, 0.38), (0.82, 0.86, 0.94), lit)
            rgb(ctx, c, al)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.9, 0.95, 1, 0.35 * al)
            ctx.set_line_width(1.5)
            ctx.stroke()
    # mui chop (spinner) voi vet xoan
    g = cairo.RadialGradient(-20, -20, 5, 0, 0, 78)
    g.add_color_stop_rgb(0, 0.95, 0.97, 1)
    g.add_color_stop_rgb(1, 0.35, 0.4, 0.48)
    ctx.arc(0, 0, 76, 0, PI2)
    ctx.set_source(g)
    ctx.fill()
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.1, 0.12, 0.16, 0.85)
    ctx.move_to(0, 0)
    for k in range(40):
        f = k / 39
        a = ang + f * 3.2
        ctx.line_to(f * 70 * math.cos(a), f * 70 * math.sin(a))
    ctx.stroke()


# ---------------- quat nhin ngang
def fan_blades(ctx, ang, tint, front):
    NB = 20
    bl = []
    for i in range(NB):
        phi = ang + PI2 * i / NB
        bl.append((math.cos(phi), phi))
    bl.sort()
    tc = COMP_COL["fan"]
    for z, phi in bl:
        if (z >= 0) != front:
            continue
        s, c = math.sin(phi), math.cos(phi)
        le, te = [], []
        for k in range(11):
            f = k / 10
            r = lerp(70, 362, f)
            beta = math.radians(lerp(22, 58, f))
            chord = lerp(120, 96, f)
            yc = 132 + 6 * math.sin(f * math.pi) - 6 * f
            dx = chord * 0.5 * math.sin(beta) * c
            dy = chord * 0.5 * math.cos(beta)
            le.append((r * s - dx, yc - dy))
            te.append((r * s + dx, yc + dy))
        ctx.move_to(*le[0])
        for p in le[1:]:
            ctx.line_to(*p)
        for p in te[::-1]:
            ctx.line_to(*p)
        ctx.close_path()
        lit = 0.25 + 0.6 * max(0, z) + 0.15 * abs(c)
        col = mix((0.12, 0.14, 0.18), (0.85, 0.88, 0.95), lit)
        col = mix(col, tc, 0.32 * tint)
        rgb(ctx, col, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.18 + 0.25 * max(0, z))
        ctx.set_line_width(1.2)
        ctx.stroke()


def spinner(ctx, ang, tint):
    sp = prof([(40, 0), (50, 22), (65, 40), (85, 56), (110, 68), (130, 74), (205, 74)])
    sym_shape(ctx, sp, 40, 205, 3)
    g = metal_grad(-75, 75, (0.3, 0.34, 0.4), (0.25, 0.28, 0.33))
    ctx.set_source(g)
    ctx.fill()
    # vet xoan quay
    ctx.save()
    sym_shape(ctx, sp, 40, 205, 3)
    ctx.clip()
    ctx.set_line_width(3)
    for k in range(3):
        th = ang + PI2 * k / 3
        pts = []
        for j in range(30):
            y = 42 + j * 3
            a = th + j * 0.08
            r = sp(y)
            if math.cos(a) > 0:
                pts.append((r * math.sin(a), y))
        if len(pts) > 1:
            ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            ctx.set_source_rgba(0.05, 0.06, 0.08, 0.7)
            ctx.stroke()
    ctx.restore()
    if tint > 0:
        sym_shape(ctx, sp, 40, 205, 3)
        rgb(ctx, COMP_COL["fan"], 0.25 * tint)
        ctx.fill()


# ---------------- loi dong co
def draw_shafts(ctx, angs, tints):
    for name in ("HP", "IP", "LP"):
        r, y0, y1, k, col = SHAFTS[name]
        tn = tints.get(name, 0)
        base = mix((0.32, 0.35, 0.4), col, 0.35 + 0.5 * tn)
        g = metal_grad(-r, r, mix(base, (0, 0, 0), 0.4), mix(base, (0, 0, 0), 0.5))
        ctx.rectangle(-r, y0, 2 * r, y1 - y0)
        ctx.set_source(g)
        ctx.fill()
        a = angs[name]
        ctx.set_line_width(2.2)
        for j in range(6):
            th = a + PI2 * j / 6
            if math.cos(th) <= 0:
                continue
            x = r * 0.92 * math.sin(th)
            ctx.set_source_rgba(*mix(col, (1, 1, 1), 0.3), 0.25 + 0.5 * math.cos(th))
            ctx.move_to(x, y0 + 2)
            ctx.line_to(x, y1 - 2)
            ctx.stroke()
        ctx.set_source_rgba(0, 0, 0, 0.5)
        ctx.set_line_width(1)
        ctx.rectangle(-r, y0, 2 * r, y1 - y0)
        ctx.stroke()


def draw_rows(ctx, angs, tints):
    for (y, w, rotor, comp, shaft) in ROWS:
        tn = tints.get(comp, 0)
        hot = comp in ("hpt", "lpt")
        r0, r1 = HUB(y + w / 2) + 0.5, CASE(y + w / 2) - 0.5
        if rotor:
            rs = SHAFTS[shaft][0]
            # dia rotor noi xuong truc
            for sgn in (1, -1):
                ctx.rectangle(min(sgn * rs, sgn * r0), y + w * 0.25, abs(r0 - rs), w * 0.5)
            dcol = mix((0.3, 0.33, 0.38), SHAFTS[shaft][4], 0.25 + 0.5 * tn)
            rgb(ctx, dcol, 0.9)
            ctx.fill()
        if rotor:
            base = (0.72, 0.6, 0.45) if hot else (0.7, 0.75, 0.82)
        else:
            base = (0.5, 0.42, 0.34) if hot else (0.45, 0.5, 0.58)
        base = mix(base, COMP_COL[comp], 0.6 * tn)
        for sgn in (1, -1):
            x0, x1 = sgn * r0, sgn * r1
            g = cairo.LinearGradient(x0, 0, x1, 0)
            g.add_color_stop_rgb(0, *mix(base, (0, 0, 0), 0.35))
            g.add_color_stop_rgb(0.5, *base)
            g.add_color_stop_rgb(1, *mix(base, (0, 0, 0), 0.3))
            ctx.rectangle(min(x0, x1), y, abs(x1 - x0), w)
            ctx.set_source(g)
            ctx.fill()
            if rotor:
                ph = angs[shaft] / PI2 * 3
                for j in range(4):
                    f = (j / 4 + ph) % 1.0
                    x = sgn * lerp(r0, r1, f)
                    a = math.sin(f * math.pi)
                    ctx.set_source_rgba(1, 1, 1, 0.45 * a)
                    ctx.set_line_width(1.6)
                    ctx.move_to(x, y + 1)
                    ctx.line_to(x - sgn * 2, y + w - 1)
                    ctx.stroke()


def draw_combustor(ctx, t, tint, run):
    for sgn in (1, -1):
        # ong lua (liner)
        ctx.new_path()
        x0, x1 = sgn * 82, sgn * 140
        ctx.rectangle(min(x0, x1), 648, 58, 92)
        rgb(ctx, mix((0.3, 0.26, 0.24), COMP_COL["comb"], 0.4 * tint))
        ctx.set_line_width(3)
        ctx.stroke()
        # voi phun nhien lieu
        ctx.rectangle(sgn * 111 - 5, 632, 10, 20)
        rgb(ctx, (0.6, 0.6, 0.65))
        ctx.fill()
        # lo lam mat
        for j in range(5):
            ctx.arc(sgn * 82, 662 + j * 16, 2.2, 0, PI2)
            ctx.arc(sgn * 140, 662 + j * 16, 2.2, 0, PI2)
        ctx.set_source_rgba(0.9, 0.7, 0.4, 0.6)
        ctx.fill()
        # lua
        if run > 0:
            for j in range(7):
                fl = 0.5 + 0.5 * math.sin(t * (9 + j * 1.7) + j * 2.1 + sgn)
                cy = 668 + j * 10 + 3 * math.sin(t * 13 + j)
                cx = sgn * (111 + 6 * math.sin(t * 7 + j * 1.3))
                rr = (22 + 10 * fl) * (1 - j * 0.06)
                g = cairo.RadialGradient(cx, cy, 0, cx, cy, rr)
                g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.55 * run)
                g.add_color_stop_rgba(0.4, 1, 0.55, 0.1, 0.35 * run)
                g.add_color_stop_rgba(1, 1, 0.3, 0, 0)
                ctx.set_source(g)
                ctx.arc(cx, cy, rr, 0, PI2)
                ctx.fill()


def particles(ctx, t, amt):
    if amt <= 0:
        return
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    tp = t - 6.0
    # khi vong ngoai (bypass)
    L = 1850.0
    ctx.set_line_width(2.6)
    for i in range(NB_BY):
        s = ((by_s0[i] + tp * 430 * by_v[i] / L) % 1.0) * L - 250
        y1, y0 = s, s - 34
        a = smooth(-250, -150, y1) * (1 - smooth(1350, 1600, y1)) * amt
        if a <= 0:
            continue
        u, sg = by_u[i], by_side[i]
        x1 = sg * lerp(BY_IN(y1), BY_OUT(y1), u)
        x0 = sg * lerp(BY_IN(y0), BY_OUT(y0), u)
        ctx.set_source_rgba(0.55, 0.8, 1.0, 0.55 * a)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()
    # khi qua loi
    ctx.set_line_width(2.4)
    for i in range(NB_CORE):
        s = ((co_s0[i] + tp * 330 * co_v[i] / CORE_SMAX) % 1.0) * CORE_SMAX
        y1, y0 = CORE_WARP(s), CORE_WARP(s - 30)
        a = smooth(-250, -150, y1) * (1 - smooth(1350, 1600, y1)) * amt
        if a <= 0 or y0 >= y1:
            continue
        u, sg = co_u[i], co_side[i]
        x1 = sg * lerp(CO_IN(y1), CO_OUT(y1), u)
        x0 = sg * lerp(CO_IN(y0), CO_OUT(y0), u)
        c = core_color(y1)
        ctx.set_source_rgba(c[0], c[1], c[2], 0.85 * a)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()


def plume(ctx, amt):
    if amt <= 0:
        return
    g = cairo.LinearGradient(0, 1100, 0, 1650)
    g.add_color_stop_rgba(0, 1, 0.5, 0.15, 0.16 * amt)
    g.add_color_stop_rgba(1, 1, 0.3, 0.1, 0)
    ctx.move_to(-150, 1120)
    ctx.curve_to(-140, 1300, -150, 1500, -170, 1650)
    ctx.line_to(170, 1650)
    ctx.curve_to(150, 1500, 140, 1300, 150, 1120)
    ctx.close_path()
    ctx.set_source(g)
    ctx.fill()
    g = cairo.LinearGradient(0, 950, 0, 1600)
    g.add_color_stop_rgba(0, 0.4, 0.7, 1, 0.12 * amt)
    g.add_color_stop_rgba(1, 0.4, 0.7, 1, 0)
    for sgn in (1, -1):
        ctx.move_to(sgn * 326, 950)
        ctx.curve_to(sgn * 345, 1150, sgn * 370, 1400, sgn * 390, 1600)
        ctx.line_to(sgn * 200, 1600)
        ctx.curve_to(sgn * 190, 1300, sgn * 180, 1150, sgn * 158, 1120)
        ctx.line_to(sgn * 204, 950)
        ctx.close_path()
    ctx.set_source(g)
    ctx.fill()


def cutaway(ctx, t, ang, tints, part_amt, s_cam):
    angs = {"LP": ang, "IP": ang * 1.6 + 0.7, "HP": ang * 2.4 + 1.3}
    # luong bypass (nen)
    sym_shape(ctx, NAC_IN, 0, 950)
    rgb(ctx, (0.055, 0.09, 0.16))
    ctx.fill()
    # luong loi
    sym_shape(ctx, CASE, 205, 1120)
    rgb(ctx, (0.04, 0.05, 0.09))
    ctx.fill()
    plume(ctx, part_amt)
    # vo loi (giua CASE va COWL)
    for sgn in (1, -1):
        side_shape(ctx, CASE, COWL, 200, 1120, sgn)
        ctx.set_source(metal_grad(sgn * 140, sgn * 205, (0.24, 0.27, 0.32), (0.32, 0.35, 0.41)))
        ctx.fill_preserve()
        ctx.set_source_rgba(0.75, 0.82, 0.92, 0.6)
        ctx.set_line_width(1.5 / s_cam)
        ctx.stroke()
    # trong tang/drum
    sym_shape(ctx, HUB, 205, 1250)
    ctx.set_source(metal_grad(-100, 100, (0.12, 0.13, 0.16), (0.1, 0.11, 0.13)))
    ctx.fill_preserve()
    ctx.set_source_rgba(0.6, 0.65, 0.75, 0.4)
    ctx.set_line_width(1.2 / s_cam)
    ctx.stroke()
    shaft_t = {"LP": max(tints.get("fan", 0), tints.get("lpt", 0)),
               "IP": max(tints.get("ipc", 0), tints.get("hpt", 0) * 0.6),
               "HP": max(tints.get("hpc", 0), tints.get("hpt", 0))}
    draw_shafts(ctx, angs, shaft_t)
    draw_rows(ctx, angs, tints)
    draw_combustor(ctx, t, tints.get("comb", 0), smooth(5.5, 7.5, t))
    particles(ctx, t, part_amt)
    fan_blades(ctx, ang, tints.get("fan", 0), False)
    spinner(ctx, ang, tints.get("fan", 0))
    fan_blades(ctx, ang, tints.get("fan", 0), True)
    # vo nacelle (mat cat)
    for sgn in (1, -1):
        side_shape(ctx, NAC_IN, NAC_OUT, 0, 950, sgn)
        ctx.set_source(metal_grad(sgn * 326, sgn * 426, (0.42, 0.47, 0.55), (0.28, 0.32, 0.38)))
        ctx.fill_preserve()
        ctx.set_source_rgba(0.85, 0.9, 1, 0.7)
        ctx.set_line_width(1.6 / s_cam)
        ctx.stroke()
        # gan cau truc mat cat
        ctx.set_source_rgba(0, 0, 0, 0.18)
        ctx.set_line_width(1 / s_cam)
        for y in range(60, 940, 40):
            ctx.move_to(sgn * NAC_IN(y), y)
            ctx.line_to(sgn * NAC_OUT(y), y)
        ctx.stroke()


def comp_region(ctx, c, s_cam):
    _, y0, y1, rmax = c[:4]
    r = 14
    ctx.new_sub_path()
    ctx.arc(rmax - r, y0 + r, r, -math.pi / 2, 0)
    ctx.arc(rmax - r, y1 - r, r, 0, math.pi / 2)
    ctx.arc(-rmax + r, y1 - r, r, math.pi / 2, math.pi)
    ctx.arc(-rmax + r, y0 + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def highlight(ctx, c, amt, s_cam, t):
    if amt <= 0:
        return
    ctx.save()
    ctx.identity_matrix()
    ctx.rectangle(0, 0, W, H)
    ctx.restore()
    comp_region(ctx, c, s_cam)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.set_source_rgba(0.01, 0.02, 0.04, 0.6 * amt)
    ctx.fill()
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    col = c[4]
    comp_region(ctx, c, s_cam)
    rgb(ctx, col, 0.07 * amt)
    ctx.fill()
    pulse = 0.75 + 0.25 * math.sin(t * 6)
    for wdt, al in ((14, 0.06), (8, 0.12), (4, 0.3), (1.8, 0.9)):
        comp_region(ctx, c, s_cam)
        ctx.set_line_width(wdt / s_cam)
        rgb(ctx, col, al * amt * pulse)
        ctx.stroke()


# ---------------- khung hinh
def render(fi):
    t = fi / FPS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    background(ctx)
    ang = fan_angle(t)

    cut_a = smooth(5.6, 7.0, t)
    fv_a = 1 - smooth(5.9, 6.9, t)
    cy, s = camera(t)

    tints, hls = {}, []
    for i, c in enumerate(COMP):
        a = smooth(T_HL[i] + 0.2, T_HL[i] + 0.6, t) * (1 - smooth(T_HL[i] + 1.6, T_HL[i] + 1.95, t))
        fin = smooth(20.3, 21.2, t) * (1 - smooth(23.4, 24.6, t)) * 0.75
        tints[c[0]] = max(a, fin)
        hls.append(a)

    if cut_a > 0:
        ctx.push_group()
        ctx.translate(W / 2, H / 2)
        ctx.scale(s, s)
        ctx.translate(0, -cy)
        cutaway(ctx, t, ang, tints, smooth(6.2, 8.0, t), s)
        for i, c in enumerate(COMP):
            highlight(ctx, c, hls[i], s, t)
        # cuoi: vien sang tat ca cac cum
        fin = smooth(20.3, 21.2, t) * (1 - smooth(23.4, 24.6, t))
        if fin > 0:
            for c in COMP:
                comp_region(ctx, c, s)
                ctx.set_line_width(2 / s)
                rgb(ctx, c[4], 0.6 * fin)
                ctx.stroke()
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(cut_a)

    if fv_a > 0:
        tr = smooth(5.0, 6.6, t)
        sc = lerp(lerp(0.88, 1.0, smooth(0, 5, t)), 1.12, tr)
        fy = lerp(H / 2, H / 2 + 1.12 * (128 - 650), tr)
        sq = lerp(1.0, 0.04, tr)
        ctx.save()
        ctx.push_group()
        ctx.translate(W / 2, fy)
        ctx.scale(sc, sc * sq)
        front_view(ctx, ang, t)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(fv_a)
        ctx.restore()

    vignette(ctx)
    fade = smooth(0, 0.9, t) * (1 - smooth(24.0, 24.95, t))
    if fade < 1:
        ctx.set_source_rgba(0, 0, 0, 1 - fade)
        ctx.paint()
    surf.flush()
    return bytes(surf.get_data())


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "a380_engine.mp4"
    music = sys.argv[2] if len(sys.argv) > 2 else "music.wav"
    if len(sys.argv) > 3 and sys.argv[3] == "--preview":
        for sec in [float(x) for x in sys.argv[4].split(",")]:
            fi = int(sec * FPS)
            d = render(fi)
            s = cairo.ImageSurface.create_for_data(bytearray(d), cairo.FORMAT_ARGB32, W, H)
            s.write_to_png(f"{out}_{sec:05.1f}.png")
        sys.exit()
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", music, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool() as p:
        for i, fr in enumerate(p.imap(render, range(NF), chunksize=4)):
            ff.stdin.write(fr)
            if i % 75 == 0:
                print(f"frame {i}/{NF}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("done", out)
