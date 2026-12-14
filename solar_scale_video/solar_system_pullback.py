#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MÔ HÌNH TỶ LỆ HỆ MẶT TRỜI TRÊN MẶT ĐẤT — CÚ MÁY CONTINUOUS PULL-BACK
Video dọc 9:16 · 30 giây · Blender + Cycles (path tracing) · xuất thẳng .mp4 (H.264)

Tỷ lệ: Mặt Trời Ø 1.0 m  ->  1 AU ≈ 107.42 m.  Mọi vật thể và nhãn đều nằm trên mặt đất.
Khoảng cách đúng tỷ lệ; hành tinh được phóng to để nhìn thấy được khi máy quay lướt qua
(đường kính thật theo tỷ lệ vẫn ghi trong bảng PLANETS). Máy quay chậm lại ở mỗi hành tinh để đọc nhãn.

------------------------------------------------------------------------------
LỆNH CHẠY RENDER (terminal) — không cần mở giao diện Blender:

  macOS  : /Applications/Blender.app/Contents/MacOS/Blender -b -P solar_system_pullback.py
  Linux  : blender -b -P solar_system_pullback.py
  Windows: "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b -P solar_system_pullback.py
  Hoặc dùng module Python của Blender:
           pip install bpy  &&  python solar_system_pullback.py

Yêu cầu: Blender 4.2 trở lên (đã kiểm tra với Blender 5.3). Không cần tải thêm tài nguyên.
------------------------------------------------------------------------------
"""

# ============================== CẤU HÌNH NHANH ==============================
FPS          = 30                                   # khung hình / giây
DURATION_SEC = 30.0                                 # độ dài video (giây)
RESOLUTION   = (1080, 1920)                         # (rộng, cao) — dọc 9:16
OUTPUT_PATH  = "solar_system_pullback_9x16.mp4"     # đường dẫn tương đối = cạnh file .py
SAMPLES      = 32                                   # mẫu Cycles / pixel (64–128: mịn hơn nhưng lâu hơn)
USE_GPU      = True                                 # tự dùng Metal / OptiX / CUDA / HIP nếu có
VIDEO_CRF    = "HIGH"                               # chất lượng H.264: MEDIUM / HIGH / PERC_LOSSLESS
PLANET_DWELL_SEC = 1.2                              # số giây máy quay lướt chậm qua mỗi hành tinh
# ============================================================================

import math
import os
import sys
import time

try:
    import bpy
    import bmesh
    from mathutils import Vector, Matrix, noise
except ImportError:  # chạy bằng python thường, không có Blender
    _here = os.path.abspath(__file__)
    print("\nScript này cần Blender. Chạy render trực tiếp từ terminal:\n")
    print(f"  macOS  : /Applications/Blender.app/Contents/MacOS/Blender -b -P \"{_here}\"")
    print(f"  Linux  : blender -b -P \"{_here}\"")
    print(f"  Hoặc   : pip install bpy && python \"{_here}\"\n")
    sys.exit(1)


# ----------------------------------------------------------------------------
# DỮ LIỆU MÔ HÌNH (đơn vị mét) — Mặt Trời Ø 1.0 m, 1 AU ≈ 107.42 m
# ----------------------------------------------------------------------------
SUN_DIAMETER = 1.0
PERSON_HEIGHT = 1.75
PLANETS = [
    # tên hiển thị       khoảng cách   Ø thật    Ø hiển thị   nhãn
    #                    (m)           (m)       (phóng to, m)
    ("SAO THỦY",          41.6,  0.0035,   0.27,  "41.6m"),
    ("SAO KIM",           77.7,  0.0087,   0.69,  "77.7m"),
    ("TRÁI ĐẤT",         107.4,  0.0092,   1.10,  "107.4m"),
    ("SAO HỎA",          163.7,  0.0049,   1.50,  "163.7m"),
    ("SAO MỘC",          559.0,  0.1004,  20.00,  "559m"),
    ("SAO THỔ",         1029.7,  0.0836,  41.00,  "1029.7m"),
    ("SAO THIÊN VƯƠNG", 2063.6,  0.0364,  95.00,  "2063.6m"),
    ("SAO HẢI VƯƠNG",   3229.4,  0.0353, 160.00,  "3229.4m"),
]
# độ nghiêng trục quay (độ) và góc xoay quanh trục đứng (độ)
PLANET_TILT = {
    "SAO THỦY": (0.0, 0.0), "SAO KIM": (177.4, 0.0), "TRÁI ĐẤT": (23.4, 30.0), "SAO HỎA": (25.2, -20.0),
    "SAO MỘC": (3.1, 0.0), "SAO THỔ": (26.7, 35.0), "SAO THIÊN VƯƠNG": (97.8, 20.0),
    "SAO HẢI VƯƠNG": (28.3, -25.0),
}
NEPTUNE_DIST = PLANETS[-1][1]

# Ánh sáng ban ngày: mặt trời thật trên bầu trời (độ cao / hướng)
SUN_ELEVATION_DEG = 34.0
SUN_ROTATION_DEG = 158.0          # nắng chiếu từ bên trái-phía sau máy quay
SITE_ALTITUDE_M = 1200.0          # lòng hồ khô trên cao nguyên
AEROSOL = 1.6                     # độ mờ khí quyển (bụi sa mạc nhẹ)
LIGHT_SCALE = 0.06                # quy đổi năng lượng vật lý -> phơi sáng máy ảnh
EXPOSURE = -0.6
HAZE_DISTANCE = 42000.0           # quãng tán xạ khí quyển (m)

# Máy quay
FOCAL_MM = 24.0                   # cảm biến 36 mm theo chiều dọc
CAM_START_D = 3.6                 # khoảng cách bắt đầu tới Mặt Trời (m)
CAM_END_D = 5000.0                # vị trí kết thúc (vượt mốc 3229.4 m để thấy toàn cảnh)


# ----------------------------------------------------------------------------
# TIỆN ÍCH
# ----------------------------------------------------------------------------
def log(msg):
    print(f"[solar] {msg}", flush=True)


def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def script_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def new_material(name):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    return mat


def principled(mat):
    nt = mat.node_tree
    for n in nt.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    n = nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = output_node(nt)
    nt.links.new(n.outputs[0], out.inputs['Surface'])
    return n


def output_node(nt):
    for n in nt.nodes:
        if n.type == 'OUTPUT_MATERIAL':
            return n
    return nt.nodes.new("ShaderNodeOutputMaterial")


def set_input(node, name, value):
    if name in node.inputs:
        try:
            node.inputs[name].default_value = value
        except Exception:
            pass


class NodeBuilder:
    """Trợ giúp nối node shader ngắn gọn."""

    def __init__(self, nt):
        self.nt = nt

    def node(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def _in(self, node, i):
        return [s for s in node.inputs if s.enabled][i]

    def _out(self, node, i=0):
        return [s for s in node.outputs if s.enabled][i]

    def feed(self, sock, val):
        if hasattr(val, "is_output") or hasattr(val, "links"):
            self.link(val, sock)
        else:
            if isinstance(val, (tuple, list)) and len(val) == 3 and sock.type == 'RGBA':
                val = (val[0], val[1], val[2], 1.0)
            sock.default_value = val

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.node("ShaderNodeMath", operation=op)
        n.use_clamp = clamp
        self.feed(n.inputs[0], a)
        self.feed(n.inputs[1], b)
        if len(n.inputs) > 2:
            self.feed(n.inputs[2], c)
        return n.outputs[0]

    def maprange(self, v, fmin, fmax, tmin=0.0, tmax=1.0, interp='LINEAR', clamp=True):
        n = self.node("ShaderNodeMapRange", interpolation_type=interp)
        n.clamp = clamp
        ins = [s for s in n.inputs if s.enabled]
        for sock, val in zip(ins, [v, fmin, fmax, tmin, tmax]):
            self.feed(sock, val)
        return self._out(n)

    def mix(self, fac, a, b, blend='MIX'):
        n = self.node("ShaderNodeMix", data_type='RGBA', blend_type=blend)
        ins = [s for s in n.inputs if s.enabled]
        self.feed(ins[0], fac)
        self.feed(ins[1], a)
        self.feed(ins[2], b)
        return self._out(n)

    def mixf(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type='FLOAT')
        ins = [s for s in n.inputs if s.enabled]
        self.feed(ins[0], fac)
        self.feed(ins[1], a)
        self.feed(ins[2], b)
        return self._out(n)

    def noise(self, vec, scale, detail=4.0, rough=0.5, dims='3D', out='Fac', distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        try:
            n.noise_dimensions = dims
        except Exception:
            pass
        if vec is not None:
            self.link(vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        if 'Distortion' in n.inputs:
            n.inputs['Distortion'].default_value = distortion
        return n.outputs[out]

    def voronoi(self, vec, scale, feature='F1', dims='3D', out='Distance', rand=1.0):
        n = self.node("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = dims
        n.feature = feature
        if vec is not None:
            self.link(vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        if 'Randomness' in n.inputs:
            n.inputs['Randomness'].default_value = rand
        return n.outputs[out]

    def rgb(self, c):
        n = self.node("ShaderNodeRGB")
        n.outputs[0].default_value = (c[0], c[1], c[2], 1.0)
        return n.outputs[0]

    def value(self, v):
        n = self.node("ShaderNodeValue")
        n.outputs[0].default_value = v
        return n.outputs[0]

    def vec_math(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.feed(n.inputs[0], a)
        if b is not None:
            self.feed(n.inputs[1], b)
        if scale is not None and 'Scale' in n.inputs:
            self.feed(n.inputs['Scale'], scale)
        return n.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def separate(self, vec):
        n = self.node("ShaderNodeSeparateXYZ")
        self.link(vec, n.inputs[0])
        return n.outputs

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.feed(n.inputs[0], x)
        self.feed(n.inputs[1], y)
        self.feed(n.inputs[2], z)
        return n.outputs[0]

    def ramp(self, fac, stops):
        n = self.node("ShaderNodeValToRGB")
        self.feed(n.inputs[0], fac)
        el = n.color_ramp.elements
        while len(el) > len(stops):
            el.remove(el[-1])
        while len(el) < len(stops):
            el.new(0.5)
        for e, (pos, col) in zip(el, stops):
            e.position = pos
            e.color = (col[0], col[1], col[2], 1.0)
        return n.outputs[0]


def sky_node(nt):
    """Bầu trời vật lý (Multiple Scattering ở Blender 5.x, Nishita ở 4.x)."""
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING'):
        try:
            sky.sky_type = t
            break
        except Exception:
            continue
    sky.sun_disc = False
    sky.sun_elevation = math.radians(SUN_ELEVATION_DEG)
    sky.sun_rotation = math.radians(SUN_ROTATION_DEG)
    sky.altitude = SITE_ALTITUDE_M
    sky.air_density = 1.0
    if hasattr(sky, "aerosol_density"):
        sky.aerosol_density = AEROSOL
    elif hasattr(sky, "dust_density"):
        sky.dust_density = AEROSOL
    sky.ozone_density = 1.0
    return sky


def sun_direction():
    el = math.radians(SUN_ELEVATION_DEG)
    rot = math.radians(SUN_ROTATION_DEG)
    return Vector((math.sin(rot) * math.cos(el), math.cos(rot) * math.cos(el), math.sin(el))).normalized()


def add_haze(nb, shader_out, strength=1.0):
    """Phối cảnh khí quyển: pha màu bầu trời ở đường chân trời theo khoảng cách nhìn."""
    camd = nb.node("ShaderNodeCameraData")
    dist = camd.outputs['View Distance']
    t = nb.math('EXPONENT', nb.math('DIVIDE', nb.math('MULTIPLY', dist, -1.0), HAZE_DISTANCE))
    haze_f = nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, t), strength, clamp=True)
    geo = nb.node("ShaderNodeNewGeometry")
    inc = nb.separate(geo.outputs['Incoming'])
    # hướng nhìn từ máy quay = -Incoming, ép về sát đường chân trời
    view = nb.combine(nb.math('MULTIPLY', inc[0], -1.0), nb.math('MULTIPLY', inc[1], -1.0), 0.012)
    sky = sky_node(nb.nt)
    nb.link(view, sky.inputs['Vector'])
    em = nb.node("ShaderNodeEmission")
    nb.link(sky.outputs[0], em.inputs['Color'])
    em.inputs['Strength'].default_value = LIGHT_SCALE
    # chỉ áp dụng cho tia camera (tránh làm sai ánh sáng phản xạ)
    lp = nb.node("ShaderNodeLightPath")
    f = nb.math('MULTIPLY', haze_f, lp.outputs['Is Camera Ray'])
    mixs = nb.node("ShaderNodeMixShader")
    nb.link(f, mixs.inputs[0])
    nb.link(shader_out, mixs.inputs[1])
    nb.link(em.outputs[0], mixs.inputs[2])
    return mixs.outputs[0]


def mesh_object(name, verts, faces, mat=None, smooth=False, collection=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def recalc_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def add_subsurf(ob, levels=2):
    m = ob.modifiers.new("Subsurf", 'SUBSURF')
    m.levels = 1
    m.render_levels = levels
    return m


def shade_smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


# ----------------------------------------------------------------------------
# DỰNG LƯỚI DẠNG "LOFT" (dùng cho người, giày, tóc…)
# ----------------------------------------------------------------------------
def superellipse_ring(center, ax, ay, rx, ry, n=24, power=2.0, phase=0.0):
    pts = []
    e = 2.0 / power
    for i in range(n):
        a = 2.0 * math.pi * i / n + phase
        c, s = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** e, c) * rx
        y = math.copysign(abs(s) ** e, s) * ry
        pts.append(center + ax * x + ay * y)
    return pts


def loft(name, rings, mat, cap_start=True, cap_end=True, subsurf=2, collection=None,
         cap_bulge=(0.0, 0.0)):
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = []
    for j in range(len(rings) - 1):
        for i in range(n):
            a = j * n + i
            b = j * n + (i + 1) % n
            c = (j + 1) * n + (i + 1) % n
            d = (j + 1) * n + i
            faces.append((a, b, c, d))
    if cap_start:
        cen = sum(rings[0], Vector()) / n
        axis = (sum(rings[0], Vector()) / n - sum(rings[1], Vector()) / n).normalized()
        verts.append(cen + axis * cap_bulge[0])
        ci = len(verts) - 1
        for i in range(n):
            faces.append((ci, (i + 1) % n, i))
    if cap_end:
        base = (len(rings) - 1) * n
        cen = sum(rings[-1], Vector()) / n
        axis = (sum(rings[-1], Vector()) / n - sum(rings[-2], Vector()) / n).normalized()
        verts.append(cen + axis * cap_bulge[1])
        ci = len(verts) - 1
        for i in range(n):
            faces.append((ci, base + i, base + (i + 1) % n))
    ob = mesh_object(name, verts, faces, mat, smooth=True, collection=collection)
    recalc_normals(ob)
    if subsurf:
        add_subsurf(ob, subsurf)
    return ob


def tube_rings(points, radii, n=20, power=2.0, fwd=Vector((1, 0, 0))):
    """Các vòng tiết diện vuông góc với đường trục (cho tay, chân)."""
    rings = []
    m = len(points)
    for i, (p, r) in enumerate(zip(points, radii)):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == m - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        a = (fwd - t * fwd.dot(t)).normalized()
        b = t.cross(a).normalized()
        rings.append(superellipse_ring(p, a, b, r[0], r[1], n, power))
    return rings


def hrings(spec, n=28, power=2.0):
    """Vòng ngang theo chiều cao: spec = [(z, rx, ry, cx, cy), ...]."""
    rings = []
    for z, rx, ry, cx, cy in spec:
        rings.append(superellipse_ring(Vector((cx, cy, z)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                                       rx, ry, n, power))
    return rings


def transform_object(ob, mat_world):
    ob.data.transform(mat_world)
    ob.data.update()


# ----------------------------------------------------------------------------
# CẢNH
# ----------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    return scene


def build_world(scene):
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = sky_node(nt)
    nt.links.new(sky.outputs[0], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = LIGHT_SCALE
    nt.links.new(bg.outputs[0], out.inputs['Surface'])

    # Mặt trời thật (đèn Sun) khớp hướng & màu với bầu trời
    sd = bpy.data.lights.new("SunLight", 'SUN')
    sd.energy = 150.0 * LIGHT_SCALE
    sd.color = (1.0, 0.86, 0.68)
    sd.angle = math.radians(0.53)
    try:
        sd.cycles.max_bounces = 8
    except Exception:
        pass
    so = bpy.data.objects.new("SunLight", sd)
    scene.collection.objects.link(so)
    d = sun_direction()
    so.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()


def playa_material(name, detail):
    """Vật liệu lòng hồ khô. detail=True: có vết nứt + gồ ghề (vùng máy quay bay thấp)."""
    mat = new_material(name)
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    geo = nb.node("ShaderNodeNewGeometry")
    P = geo.outputs['Position']
    camd = nb.node("ShaderNodeCameraData")
    vdist = camd.outputs['View Distance']
    lod_mid = nb.maprange(vdist, 250.0, 2600.0, 1.0, 0.0, 'SMOOTHSTEP')
    warp = nb.noise(P, 0.9, 1.0, 0.5, '2D', 'Color')
    warp_c = nb.vec_math('SUBTRACT', warp, (0.5, 0.5, 0.5))

    # Biến thiên màu nhiều tầng (nhìn từ cao vẫn có "vân" tự nhiên)
    n_big = nb.noise(P, 0.0011, 4.0, 0.6, '2D')
    n_mid = nb.noise(P, 0.018, 3.0, 0.6, '2D')
    tone = nb.math('ADD', nb.math('MULTIPLY', n_big, 0.6), nb.math('MULTIPLY', n_mid, 0.3))
    if detail:
        n_small = nb.noise(P, 0.6, 2.0, 0.5, '2D')
        tone = nb.math('ADD', tone, nb.math('MULTIPLY', nb.math('MULTIPLY', n_small, 0.12), lod_mid))
    else:
        tone = nb.math('ADD', tone, nb.math('MULTIPLY', lod_mid, 0.06))
    tone = nb.maprange(tone, 0.30, 0.70, 0.0, 1.0)
    base = nb.ramp(tone, [(0.0, (0.25, 0.22, 0.185)), (0.35, (0.34, 0.30, 0.25)),
                          (0.7, (0.42, 0.38, 0.32)), (1.0, (0.50, 0.46, 0.39))])
    # Vệt muối/khoáng sáng loang
    salt = nb.maprange(nb.noise(P, 0.012, 3.0, 0.62, '2D'), 0.60, 0.72, 0.0, 0.28, 'SMOOTHSTEP')
    base = nb.mix(salt, base, (0.58, 0.56, 0.52))
    # Đa giác nứt khổng lồ (giant desiccation polygons) — thấy rõ khi bay cao
    gp = nb.voronoi(nb.vec_math('ADD', P, nb.vec_math('SCALE', warp_c, scale=6.0)), 0.022,
                    'DISTANCE_TO_EDGE', '2D', 'Distance', 1.0)
    gwidth = nb.math('ADD', 0.002, nb.math('MULTIPLY', vdist, 0.000008))
    gpoly = nb.math('MULTIPLY', nb.math('LESS_THAN', gp, gwidth), 0.5)
    base = nb.mix(gpoly, base, (0.20, 0.18, 0.15))
    # Vệt bánh xe mờ (vài đường cong lớn)
    tracks_n = nb.noise(P, 0.0009, 1.0, 0.5, '2D')
    tr = nb.maprange(nb.math('ABSOLUTE', nb.math('SUBTRACT', tracks_n, 0.5)), 0.0, 0.0022, 1.0, 0.0)
    tr2_n = nb.noise(nb.vec_math('ADD', P, (5000.0, 1200.0, 0.0)), 0.0007, 1.0, 0.5, '2D')
    tr2 = nb.maprange(nb.math('ABSOLUTE', nb.math('SUBTRACT', tr2_n, 0.5)), 0.0, 0.0016, 1.0, 0.0)
    tracks = nb.math('MULTIPLY', nb.math('MAXIMUM', tr, tr2), 0.30)
    base = nb.mix(tracks, base, (0.22, 0.20, 0.17))
    if not detail:
        # Vùng cây bụi xa (ngoài lòng hồ ~10-14 km)
        sep = nb.separate(P)
        rr = nb.math('SQRT', nb.math('ADD', nb.math('MULTIPLY', sep[0], sep[0]),
                                     nb.math('MULTIPLY', sep[1], sep[1])))
        edge_n = nb.noise(P, 0.00025, 2.0, 0.5, '2D')
        rr_w = nb.math('ADD', rr, nb.math('MULTIPLY', nb.math('SUBTRACT', edge_n, 0.5), 9000.0))
        scrub = nb.maprange(rr_w, 9500.0, 14000.0, 0.0, 1.0, 'SMOOTHSTEP')
        scrub_col = nb.mix(nb.noise(P, 0.01, 2.0, 0.6, '2D'), (0.20, 0.19, 0.15), (0.30, 0.28, 0.21))
        base = nb.mix(scrub, base, scrub_col)
        # ở xa: vết nứt nhỏ hoà thành tông tối nhẹ
        base = nb.mix(0.12, base, (0.17, 0.15, 0.13))
    else:
        lod_near = nb.maprange(vdist, 25.0, 260.0, 1.0, 0.0, 'SMOOTHSTEP')
        Pw = nb.vec_math('ADD', P, nb.vec_math('SCALE', warp_c, scale=0.22))
        crack1 = nb.voronoi(Pw, 2.4, 'DISTANCE_TO_EDGE', '2D', 'Distance', 0.95)
        crack2 = nb.voronoi(Pw, 6.5, 'DISTANCE_TO_EDGE', '2D', 'Distance', 1.0)
        c1 = nb.maprange(crack1, 0.0, 0.020, 1.0, 0.0, 'SMOOTHSTEP')
        c2 = nb.maprange(crack2, 0.0, 0.035, 1.0, 0.0, 'SMOOTHSTEP')
        crack = nb.math('MAXIMUM', c1, nb.math('MULTIPLY', c2, 0.55))
        crack_near = nb.math('MULTIPLY', crack, lod_near)
        rim = nb.maprange(crack1, 0.02, 0.09, 1.0, 0.0, 'SMOOTHSTEP')
        # Vết nứt tối + mép mảng hơi sáng
        base = nb.mix(nb.math('MULTIPLY', rim, nb.math('MULTIPLY', lod_near, 0.12)), base, (0.58, 0.54, 0.47))
        base = nb.mix(crack_near, base, (0.11, 0.095, 0.08))
        base = nb.mix(nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, lod_near), 0.12), base, (0.17, 0.15, 0.13))
        # Gồ ghề bề mặt
        bump_h = nb.math('ADD', nb.math('MULTIPLY', crack_near, -1.0),
                         nb.math('MULTIPLY', nb.noise(P, 9.0, 2.0, 0.6, '2D'), nb.math('MULTIPLY', lod_near, 0.35)))
        bump = nb.node("ShaderNodeBump")
        bump.inputs['Strength'].default_value = 0.55
        bump.inputs['Distance'].default_value = 0.004
        nb.link(bump_h, bump.inputs['Height'])
        nb.link(bump.outputs[0], bsdf.inputs['Normal'])
    nb.link(base, bsdf.inputs['Base Color'])
    set_input(bsdf, 'Roughness', 0.93)
    set_input(bsdf, 'Specular IOR Level', 0.35)
    shader = add_haze(nb, bsdf.outputs[0])
    nb.link(shader, out.inputs['Surface'])
    return mat


def build_ground(scene):
    """Lòng hồ khô (playa) rộng vô tận: đất nứt nẻ, biến thiên màu nhiều tầng, sương khí quyển."""
    # Lưới không đều: ô nhỏ gần tâm (chính xác số thực), ô lớn ở xa
    def axis_coords():
        c = [0.0]
        x = 0.0
        step = 50.0
        while x < 90000.0:
            if x >= 6000.0:
                step = max(step, x * 0.35)
            x = x + step
            c.append(min(x, 90000.0))
        return sorted(set([-v for v in c] + c))
    xs = axis_coords()
    verts = []
    idx = {}
    for i, x in enumerate(xs):
        for j, y in enumerate(xs):
            idx[(i, j)] = len(verts)
            verts.append((x, y, 0.0))
    faces, mats = [], []
    for i in range(len(xs) - 1):
        for j in range(len(xs) - 1):
            faces.append((idx[(i, j)], idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]))
            cx, cy = (xs[i] + xs[i + 1]) / 2.0, (xs[j] + xs[j + 1]) / 2.0
            # vùng máy quay bay thấp (cần vết nứt chi tiết)
            mats.append(0 if (-300.0 < cx < 1300.0 and -400.0 < cy < 450.0) else 1)
    ground = mesh_object("Ground", verts, faces, playa_material("PlayaDetail", True))
    ground.data.materials.append(playa_material("PlayaFar", False))
    for poly, m in zip(ground.data.polygons, mats):
        poly.material_index = m
    return ground


def build_mountains(scene):
    """Dãy núi xa quanh lòng hồ (cách 20–70 km), mờ xanh do khí quyển."""
    n_ang, n_rad = 900, 48
    r_in, r_out = 15000.0, 65000.0
    verts, faces = [], []
    for j in range(n_rad):
        f = j / (n_rad - 1)
        r = r_in + (r_out - r_in) * (f ** 1.4)
        for i in range(n_ang):
            a = 2.0 * math.pi * i / n_ang
            x, y = r * math.cos(a), r * math.sin(a)
            p = Vector((x / 9000.0, y / 9000.0, 0.0))
            ridge = noise.ridged_multi_fractal(p, 0.9, 2.1, 6, 1.0, 2.2)
            base = noise.fractal(p * 0.35 + Vector((7.3, 1.1, 0.0)), 0.6, 2.0, 4)
            h = 1150.0 * max(ridge, 0.0) + 500.0 * base
            # chân núi thoải ở mép trong, biến thiên theo hướng
            rise = smoothstep(0.0, 0.32, f) * (0.55 + 0.45 * noise.noise(Vector((math.cos(a) * 2.3, math.sin(a) * 2.3, 3.0))) + 0.25)
            h = max(h * rise, 0.0) - 8.0
            verts.append((x, y, h))
    for j in range(n_rad - 1):
        for i in range(n_ang):
            a = j * n_ang + i
            b = j * n_ang + (i + 1) % n_ang
            faces.append((a, b, b + n_ang, a + n_ang))
    mat = new_material("Mountains")
    ob = mesh_object("Mountains", verts, faces, mat, smooth=True)
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    geo = nb.node("ShaderNodeNewGeometry")
    P = geo.outputs['Position']
    z = nb.separate(P)[2]
    slope = nb.separate(geo.outputs['Normal'])[2]
    nz = nb.noise(P, 0.0012, 4.0, 0.6, '3D')
    rock = nb.mix(nz, (0.28, 0.25, 0.22), (0.42, 0.37, 0.31))
    veg = (0.20, 0.20, 0.15)
    col = nb.mix(nb.maprange(slope, 0.75, 0.95, 0.0, 0.6), rock, veg)
    col = nb.mix(nb.maprange(z, 900.0, 1300.0, 0.0, 0.5), col, (0.55, 0.52, 0.48))
    nb.link(col, bsdf.inputs['Base Color'])
    set_input(bsdf, 'Roughness', 0.95)
    shader = add_haze(nb, bsdf.outputs[0], 0.82)
    nb.link(shader, out.inputs['Surface'])
    return ob


def dark_metal_material():
    mat = bpy.data.materials.get("DarkMetal")
    if mat is None:
        mat = new_material("DarkMetal")
        b = principled(mat)
        b.inputs['Base Color'].default_value = (0.03, 0.03, 0.035, 1.0)
        b.inputs['Metallic'].default_value = 0.8
        b.inputs['Roughness'].default_value = 0.35
    return mat


def build_sun_model(scene):
    """Mặt Trời Ø 1.0 m đặt tại mốc 0 m, phát sáng, có hạt (granulation) và tối rìa."""
    r = SUN_DIAMETER / 2.0
    stand_h = 0.035
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=r,
                                         location=(0.0, 0.0, stand_h + r))
    sun = bpy.context.active_object
    sun.name = "SunModel"
    shade_smooth(sun)
    mat = new_material("SunSurface")
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    tc = nb.node("ShaderNodeTexCoord")
    O = tc.outputs['Object']
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs['Blend'].default_value = 0.5
    facing = lw.outputs['Facing']
    gran = nb.voronoi(nb.vec_math('ADD', O, nb.vec_math('SCALE', nb.noise(O, 6.0, 2.0, 0.5, '3D', 'Color'), scale=0.08)),
                      38.0, 'F1', '3D', 'Distance')
    gran = nb.maprange(gran, 0.0, 0.55, 1.0, 0.0)
    big = nb.noise(O, 2.2, 4.0, 0.6, '3D')
    t = nb.maprange(facing, 0.0, 0.95, 0.0, 1.0)
    col = nb.ramp(t, [(0.0, (1.0, 0.93, 0.62)), (0.55, (1.0, 0.72, 0.22)),
                      (0.85, (1.0, 0.45, 0.06)), (1.0, (0.85, 0.22, 0.02))])
    bright = nb.math('ADD', nb.math('MULTIPLY', gran, 0.22), nb.math('MULTIPLY', big, 0.25))
    bright = nb.math('ADD', bright, 0.65)
    limb = nb.maprange(facing, 0.0, 1.0, 1.0, 0.35)
    strength = nb.math('MULTIPLY', nb.math('MULTIPLY', bright, limb), 4.5)
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs['Color'])
    nb.link(strength, em.inputs['Strength'])
    # Bề mặt phát sáng chỉ hiển thị với máy quay; ánh sáng chiếu ra cảnh do đèn cầu bên dưới đảm nhận
    lp = nb.node("ShaderNodeLightPath")
    dif = nb.node("ShaderNodeBsdfDiffuse")
    dif.inputs['Color'].default_value = (0.8, 0.45, 0.12, 1.0)
    ms = nb.node("ShaderNodeMixShader")
    nb.link(lp.outputs['Is Camera Ray'], ms.inputs[0])
    nb.link(dif.outputs[0], ms.inputs[1])
    nb.link(em.outputs[0], ms.inputs[2])
    nb.link(ms.outputs[0], out.inputs['Surface'])
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    sun.data.materials.append(mat)
    # Đèn cầu bán kính ≈ Mặt Trời: chiếu ánh cam ấm xuống mặt đất & người đứng cạnh
    ld = bpy.data.lights.new("SunModelGlow", 'POINT')
    ld.energy = 10.0
    ld.color = (1.0, 0.70, 0.32)
    ld.shadow_soft_size = r + 0.012
    lo = bpy.data.objects.new("SunModelGlow", ld)
    lo.location = (0.0, 0.0, stand_h + r)
    scene.collection.objects.link(lo)
    for attr in ("visible_camera", "visible_glossy", "visible_transmission"):
        if hasattr(lo, attr):
            setattr(lo, attr, False)

    # Đế đỡ kim loại thấp
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.17, depth=stand_h + 0.06,
                                        location=(0.0, 0.0, (stand_h + 0.06) / 2.0 - 0.01))
    base = bpy.context.active_object
    base.name = "SunStand"
    base.data.materials.append(dark_metal_material())
    bev = base.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.006
    bev.segments = 3
    return sun


# ---------------------------- NGƯỜI 1.75 m ----------------------------------
def build_person(scene, location, face_towards):
    """Người cao 1.75 m: áo thun, quần jean, giày thể thao; dựng hoàn toàn bằng code."""
    S = PERSON_HEIGHT / 1.75
    col = bpy.data.collections.new("Person")
    scene.collection.children.link(col)

    # Vật liệu
    skin = new_material("Skin")
    b = principled(skin)
    b.inputs['Base Color'].default_value = (0.62, 0.42, 0.31, 1.0)
    b.inputs['Roughness'].default_value = 0.48
    set_input(b, 'Subsurface Weight', 0.25)
    set_input(b, 'Subsurface Radius', (0.9, 0.35, 0.2))
    set_input(b, 'Subsurface Scale', 0.006)

    shirt = new_material("Shirt")
    b = principled(shirt)
    nb = NodeBuilder(shirt.node_tree)
    tc = nb.node("ShaderNodeTexCoord")
    fab = nb.noise(tc.outputs['Object'], 180.0, 2.0, 0.5, '3D')
    b_col = nb.mix(nb.maprange(fab, 0.3, 0.7, 0.0, 1.0), (0.32, 0.025, 0.03), (0.45, 0.05, 0.05))
    nb.link(b_col, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.85
    set_input(b, 'Sheen Weight', 0.6)
    set_input(b, 'Sheen Roughness', 0.4)
    wr = nb.noise(nb.vec_math('MULTIPLY', tc.outputs['Object'], (1.0, 1.0, 0.35)), 11.0, 3.0, 0.62, '3D')
    bmp = nb.node("ShaderNodeBump")
    bmp.inputs['Strength'].default_value = 0.45
    nb.link(wr, bmp.inputs['Height'])
    nb.link(bmp.outputs[0], b.inputs['Normal'])

    jeans = new_material("Jeans")
    b = principled(jeans)
    nb = NodeBuilder(jeans.node_tree)
    tc = nb.node("ShaderNodeTexCoord")
    tw = nb.noise(nb.vec_math('MULTIPLY', tc.outputs['Object'], (1.0, 1.0, 6.0)), 140.0, 2.0, 0.5, '3D')
    fade = nb.noise(tc.outputs['Object'], 6.0, 2.0, 0.5, '3D')
    jc = nb.mix(nb.maprange(tw, 0.35, 0.65, 0.0, 1.0), (0.05, 0.08, 0.15), (0.12, 0.17, 0.27))
    jc = nb.mix(nb.maprange(fade, 0.5, 0.75, 0.0, 0.35), jc, (0.22, 0.28, 0.38))
    nb.link(jc, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    set_input(b, 'Sheen Weight', 0.3)
    bmp = nb.node("ShaderNodeBump")
    bmp.inputs['Strength'].default_value = 0.2
    nb.link(nb.noise(tc.outputs['Object'], 7.0, 3.0, 0.6, '3D'), bmp.inputs['Height'])
    nb.link(bmp.outputs[0], b.inputs['Normal'])

    hair = new_material("Hair")
    b = principled(hair)
    nb = NodeBuilder(hair.node_tree)
    tc = nb.node("ShaderNodeTexCoord")
    strands = nb.noise(nb.vec_math('MULTIPLY', tc.outputs['Object'], (60.0, 60.0, 8.0)), 3.0, 4.0, 0.7, '3D')
    nb.link(nb.mix(strands, (0.018, 0.014, 0.012), (0.05, 0.037, 0.028)), b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.5
    set_input(b, 'Coat Weight', 0.15)
    bmp = nb.node("ShaderNodeBump")
    bmp.inputs['Strength'].default_value = 0.6
    nb.link(strands, bmp.inputs['Height'])
    nb.link(bmp.outputs[0], b.inputs['Normal'])

    shoe = new_material("Shoe")
    b = principled(shoe)
    b.inputs['Base Color'].default_value = (0.72, 0.72, 0.70, 1.0)
    b.inputs['Roughness'].default_value = 0.6
    sole = new_material("Sole")
    b = principled(sole)
    b.inputs['Base Color'].default_value = (0.10, 0.10, 0.10, 1.0)
    b.inputs['Roughness'].default_value = 0.8

    parts = []

    # Thân dưới (quần jean)
    pelvis = hrings([
        (0.770, 0.070, 0.115, -0.004, 0.0),
        (0.820, 0.100, 0.160, -0.010, 0.0),
        (0.890, 0.118, 0.176, -0.014, 0.0),
        (0.960, 0.114, 0.170, -0.010, 0.0),
        (1.020, 0.108, 0.160, -0.004, 0.0),
        (1.050, 0.098, 0.150, -0.002, 0.0),
    ], n=28, power=2.2)
    parts.append(loft("Pelvis", pelvis, jeans, collection=col, cap_bulge=(0.02, 0.0)))

    # Thân trên (áo thun)
    torso = hrings([
        (0.955, 0.124, 0.180, -0.008, 0.0),
        (1.010, 0.120, 0.172, -0.006, 0.0),
        (1.100, 0.116, 0.164, -0.004, 0.0),
        (1.200, 0.124, 0.174, 0.000, 0.0),
        (1.280, 0.128, 0.183, 0.004, 0.0),
        (1.355, 0.122, 0.192, 0.000, 0.0),
        (1.415, 0.104, 0.198, -0.008, 0.0),
        (1.455, 0.080, 0.150, -0.012, 0.0),
        (1.478, 0.062, 0.078, -0.010, 0.0),
    ], n=32, power=2.4)
    parts.append(loft("Torso", torso, shirt, collection=col, cap_start=True, cap_end=True))
    collar = hrings([(1.455, 0.074, 0.082, -0.010, 0.0), (1.470, 0.070, 0.074, -0.008, 0.0),
                     (1.482, 0.062, 0.064, -0.006, 0.0)], n=28, power=2.0)
    parts.append(loft("Collar", collar, shirt, collection=col, cap_start=False, cap_end=False))

    # Cổ
    neck = tube_rings([Vector((-0.012, 0, 1.43)), Vector((-0.004, 0, 1.50)), Vector((0.006, 0, 1.565))],
                      [(0.058, 0.056), (0.055, 0.053), (0.052, 0.050)], n=20)
    parts.append(loft("Neck", neck, skin, collection=col))

    # Đầu
    head = hrings([
        (1.505, 0.040, 0.040, 0.030, 0.0),
        (1.522, 0.068, 0.056, 0.030, 0.0),
        (1.548, 0.088, 0.066, 0.018, 0.0),
        (1.585, 0.099, 0.073, 0.008, 0.0),
        (1.625, 0.104, 0.077, 0.000, 0.0),
        (1.665, 0.104, 0.078, -0.004, 0.0),
        (1.700, 0.095, 0.074, -0.008, 0.0),
        (1.728, 0.074, 0.058, -0.010, 0.0),
        (1.745, 0.040, 0.032, -0.010, 0.0),
    ], n=28, power=2.0)
    parts.append(loft("Head", head, skin, collection=col, cap_bulge=(0.0, 0.006)))
    # Mũi
    nose = tube_rings([Vector((0.098, 0, 1.648)), Vector((0.112, 0, 1.618)), Vector((0.118, 0, 1.600))],
                      [(0.008, 0.010), (0.011, 0.013), (0.009, 0.012)], n=12)
    parts.append(loft("Nose", nose, skin, collection=col, cap_bulge=(0.0, 0.006)))
    # Tai
    for side in (1, -1):
        ear = tube_rings([Vector((-0.012, side * 0.074, 1.662)), Vector((-0.016, side * 0.080, 1.632)),
                          Vector((-0.012, side * 0.077, 1.600))],
                         [(0.022, 0.006), (0.026, 0.008), (0.018, 0.006)], n=12)
        parts.append(loft("Ear", ear, skin, collection=col, cap_bulge=(0.006, 0.006)))
    # Tóc (cắt ngắn)
    hair_spec = []
    for z, rx, ry, cx in [(1.585, 0.072, 0.064, -0.032), (1.615, 0.098, 0.079, -0.016),
                          (1.655, 0.110, 0.083, -0.006), (1.695, 0.104, 0.080, -0.006),
                          (1.728, 0.084, 0.066, -0.010), (1.752, 0.050, 0.040, -0.010)]:
        hair_spec.append((z, rx, ry, cx, 0.0))
    hr = hrings(hair_spec, n=32)
    # mép tóc phía trước nâng cao (lộ trán)
    for ring in hr[:3]:
        for p in ring:
            if p.x > 0.02:
                p.z += (p.x - 0.02) * (1.2 if ring is hr[0] else 0.9)
    parts.append(loft("Hair", hr, hair, collection=col, cap_start=False, cap_end=True, cap_bulge=(0.0, 0.008)))

    # Tay
    for side in (1, -1):
        sh = Vector((-0.012, side * 0.186, 1.402))
        el = Vector((-0.030, side * 0.226, 1.112))
        wr = Vector((0.022, side * 0.240, 0.872))
        upper = [sh + Vector((0, -side * 0.012, 0.03)), sh, sh.lerp(el, 0.35), sh.lerp(el, 0.7), el, el + (el - sh).normalized() * 0.02]
        parts.append(loft("UpperArm", tube_rings(upper, [(0.044, 0.044), (0.055, 0.052), (0.051, 0.048),
                                                          (0.046, 0.043), (0.042, 0.039), (0.040, 0.037)], n=20),
                          skin, collection=col))
        sleeve_pts = [sh + Vector((0, -side * 0.02, 0.045)), sh, sh.lerp(el, 0.3), sh.lerp(el, 0.52)]
        parts.append(loft("Sleeve", tube_rings(sleeve_pts, [(0.050, 0.050), (0.066, 0.064), (0.064, 0.062),
                                                            (0.064, 0.063)], n=24),
                          shirt, collection=col, cap_start=True, cap_end=False))
        fore = [el - (wr - el).normalized() * 0.02, el, el.lerp(wr, 0.28), el.lerp(wr, 0.7), wr]
        parts.append(loft("Forearm", tube_rings(fore, [(0.038, 0.035), (0.041, 0.038), (0.043, 0.037),
                                                       (0.034, 0.030), (0.027, 0.024)], n=20),
                          skin, collection=col))
        hand_pts = [wr + Vector((-0.002, 0, 0.012)), wr, wr + Vector((0.004, side * 0.002, -0.05)),
                    wr + Vector((0.010, side * 0.003, -0.092)), wr + Vector((0.026, side * 0.000, -0.128)),
                    wr + Vector((0.044, -side * 0.006, -0.150)), wr + Vector((0.056, -side * 0.010, -0.156))]
        parts.append(loft("Hand", tube_rings(hand_pts, [(0.025, 0.020), (0.029, 0.020), (0.042, 0.019),
                                                        (0.043, 0.017), (0.038, 0.015), (0.030, 0.012),
                                                        (0.016, 0.008)],
                                             n=16, power=2.4),
                          skin, collection=col, cap_bulge=(0.0, 0.01)))
        thumb = [wr + Vector((0.022, -side * 0.004, -0.02)), wr + Vector((0.040, -side * 0.010, -0.06)),
                 wr + Vector((0.046, -side * 0.012, -0.095))]
        parts.append(loft("Thumb", tube_rings(thumb, [(0.012, 0.011), (0.011, 0.010), (0.009, 0.008)], n=12),
                          skin, collection=col, cap_bulge=(0.0, 0.006)))

    # Chân (quần jean) + giày
    for side in (1, -1):
        hip = Vector((0.0, side * 0.092, 0.95))
        knee = Vector((0.018, side * 0.100, 0.50))
        ank = Vector((-0.012, side * 0.108, 0.10))
        pts = [hip, hip.lerp(knee, 0.35), hip.lerp(knee, 0.75), knee, knee.lerp(ank, 0.3), knee.lerp(ank, 0.7),
               ank, ank + Vector((-0.003, 0, -0.055))]
        rad = [(0.097, 0.091), (0.086, 0.082), (0.074, 0.070), (0.064, 0.062), (0.066, 0.060), (0.058, 0.054),
               (0.054, 0.051), (0.058, 0.055)]
        parts.append(loft("Leg", tube_rings(pts, rad, n=24), jeans, collection=col))
        # giày
        spec = [(-0.075, 0.032, 0.034, 0.048), (-0.055, 0.043, 0.048, 0.054), (-0.015, 0.047, 0.056, 0.058),
                (0.040, 0.050, 0.047, 0.050), (0.100, 0.053, 0.036, 0.038), (0.160, 0.050, 0.029, 0.031),
                (0.200, 0.038, 0.023, 0.026), (0.218, 0.018, 0.013, 0.022)]
        rings = []
        yaw = math.radians(9.0 if side > 0 else -6.0)
        rot = Matrix.Rotation(yaw, 3, 'Z')
        for x, ry, rz, cz in spec:
            ring = superellipse_ring(Vector((x, 0, cz)), Vector((0, 1, 0)), Vector((0, 0, 1)), ry, rz, 24, 2.6)
            ring = [Vector((p.x, p.y, max(p.z, 0.004))) for p in ring]
            rings.append([rot @ p + Vector((ank.x + 0.005, ank.y, 0.0)) for p in ring])
        sh_ob = loft("Shoe", rings, shoe, collection=col, cap_bulge=(0.01, 0.006))
        sh_ob.data.materials.append(sole)
        for poly in sh_ob.data.polygons:
            if poly.center.z < 0.022:
                poly.material_index = 1
        parts.append(sh_ob)

    # Đặt người vào cảnh: xoay để nhìn về phía Mặt Trời
    loc = Vector(location)
    fwd = (Vector(face_towards) - loc)
    fwd.z = 0.0
    yaw = math.atan2(fwd.y, fwd.x)
    M = Matrix.Translation(loc) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Scale(S, 4)
    for ob in parts:
        transform_object(ob, M)
    return parts


# ---------------------------- HÀNH TINH -------------------------------------
def planet_material(name):
    """Bề mặt hành tinh, tính trên khối cầu đơn vị (toạ độ Object)."""
    mat = new_material(f"Planet_{name}")
    nt = mat.node_tree
    b = principled(mat)
    nb = NodeBuilder(nt)
    tc = nb.node("ShaderNodeTexCoord")
    O = tc.outputs['Object']
    z = nb.separate(O)[2]
    az = nb.math('ABSOLUTE', z)
    rough = 0.85
    bump_h = None

    def spot(center, radii):
        """Vệt hình elip mềm (1 bên trong, 0 bên ngoài)."""
        q = nb.vec_math('MULTIPLY', nb.vec_math('SUBTRACT', O, center),
                        (1.0 / radii[0], 1.0 / radii[1], 1.0 / radii[2]))
        return nb.maprange(nb.vec_math('LENGTH', q), 0.7, 1.0, 1.0, 0.0, 'SMOOTHSTEP')

    def bands(scale, distortion, detail):
        """Các dải mây song song xích đạo, mép xoáy rối."""
        w = nb.node("ShaderNodeTexWave")
        w.wave_type = 'BANDS'
        w.bands_direction = 'Z'
        w.wave_profile = 'SIN'
        nb.link(O, w.inputs['Vector'])
        w.inputs['Scale'].default_value = scale
        w.inputs['Distortion'].default_value = distortion
        w.inputs['Detail'].default_value = detail
        w.inputs['Detail Scale'].default_value = 1.6
        set_input(w, 'Detail Roughness', 0.6)
        return w.outputs['Fac']

    if name == "SAO THỦY":
        n = nb.noise(O, 2.6, 8.0, 0.6)
        col = nb.mix(nb.maprange(n, 0.35, 0.65), (0.27, 0.26, 0.25), (0.52, 0.50, 0.47))
        cr = nb.voronoi(O, 5.5, 'F1', '3D', 'Distance')
        floor = nb.maprange(cr, 0.05, 0.12, 0.35, 0.0)
        rim = nb.maprange(nb.math('ABSOLUTE', nb.math('SUBTRACT', cr, 0.14)), 0.0, 0.035, 0.25, 0.0)
        col = nb.mix(floor, col, (0.16, 0.15, 0.15))
        col = nb.mix(rim, col, (0.70, 0.68, 0.64))
        bump_h = nb.math('SUBTRACT', rim, floor)
    elif name == "SAO KIM":
        sw = nb.noise(O, 1.7, 6.0, 0.55, '3D', 'Fac', 1.4)
        col = nb.ramp(sw, [(0.30, (0.78, 0.64, 0.40)), (0.55, (0.91, 0.82, 0.60)), (0.78, (0.97, 0.93, 0.80))])
        rough = 0.9
    elif name == "TRÁI ĐẤT":
        ln = nb.noise(O, 1.3, 10.0, 0.6)
        land = nb.maprange(ln, 0.53, 0.56)
        veg = nb.noise(nb.vec_math('ADD', O, (3.1, 7.7, 1.3)), 3.5, 6.0, 0.6)
        lcol = nb.mix(nb.maprange(veg, 0.42, 0.62), (0.07, 0.17, 0.05), (0.50, 0.40, 0.24))
        ocol = nb.mix(nb.maprange(ln, 0.38, 0.53), (0.008, 0.03, 0.12), (0.02, 0.09, 0.28))
        col = nb.mix(land, ocol, lcol)
        col = nb.mix(nb.maprange(az, 0.80, 0.87), col, (0.90, 0.93, 0.96))
        cl = nb.noise(nb.vec_math('ADD', O, (11.0, 2.0, 5.0)), 2.4, 8.0, 0.62, '3D', 'Fac', 0.7)
        cloud = nb.maprange(cl, 0.54, 0.68, 0.0, 0.92)
        col = nb.mix(cloud, col, (0.96, 0.97, 0.99))
        rough = nb.mixf(nb.math('MAXIMUM', land, cloud), 0.32, 0.9)
    elif name == "SAO HỎA":
        n = nb.noise(O, 2.3, 8.0, 0.6)
        col = nb.ramp(n, [(0.32, (0.33, 0.12, 0.05)), (0.50, (0.56, 0.24, 0.10)), (0.70, (0.72, 0.40, 0.20))])
        dk = nb.maprange(nb.noise(nb.vec_math('ADD', O, (4.0, 1.0, 9.0)), 1.1, 4.0, 0.5), 0.55, 0.66, 0.0, 0.55)
        col = nb.mix(dk, col, (0.22, 0.10, 0.05))
        col = nb.mix(nb.maprange(z, 0.86, 0.91), col, (0.92, 0.90, 0.88))
        rough = 0.92
    elif name == "SAO MỘC":
        col = nb.ramp(bands(1.25, 3.2, 8.0), [(0.0, (0.50, 0.32, 0.20)), (0.30, (0.70, 0.52, 0.36)),
                                              (0.62, (0.90, 0.83, 0.70)), (1.0, (0.97, 0.94, 0.86))])
        col = nb.mix(nb.maprange(az, 0.72, 0.92, 0.0, 0.6), col, (0.55, 0.50, 0.46))
        col = nb.mix(spot((0.80, 0.30, -0.40), (0.34, 0.34, 0.15)), col, (0.74, 0.34, 0.20))  # Vết Đỏ Lớn
    elif name == "SAO THỔ":
        col = nb.ramp(bands(1.0, 0.9, 4.0), [(0.0, (0.68, 0.56, 0.36)), (0.5, (0.85, 0.75, 0.54)),
                                             (1.0, (0.94, 0.88, 0.70))])
        col = nb.mix(nb.maprange(az, 0.80, 0.95, 0.0, 0.5), col, (0.52, 0.55, 0.52))
    elif name == "SAO THIÊN VƯƠNG":
        col = nb.mix(nb.maprange(bands(0.8, 0.5, 2.0), 0.2, 0.8, 0.0, 0.25), (0.56, 0.80, 0.84), (0.70, 0.88, 0.90))
    else:  # Sao Hải Vương
        col = nb.ramp(bands(0.9, 1.6, 4.0), [(0.0, (0.09, 0.19, 0.58)), (0.6, (0.13, 0.26, 0.70)),
                                             (1.0, (0.18, 0.33, 0.78))])
        col = nb.mix(spot((0.78, -0.28, -0.42), (0.26, 0.26, 0.12)), col, (0.05, 0.10, 0.34))  # vết tối lớn
        streak = nb.noise(nb.vec_math('MULTIPLY', O, (3.0, 3.0, 26.0)), 1.0, 3.0, 0.5)
        col = nb.mix(nb.maprange(streak, 0.64, 0.74, 0.0, 0.8), col, (0.85, 0.90, 0.97))
    nb.link(col, b.inputs['Base Color'])
    if isinstance(rough, float):
        b.inputs['Roughness'].default_value = rough
    else:
        nb.link(rough, b.inputs['Roughness'])
    set_input(b, 'Specular IOR Level', 0.35)
    if bump_h is not None:
        bm = nb.node("ShaderNodeBump")
        bm.inputs['Strength'].default_value = 0.4
        nb.link(bump_h, bm.inputs['Height'])
        nb.link(bm.outputs[0], b.inputs['Normal'])
    return mat


def saturn_ring_material():
    mat = new_material("SaturnRing")
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    tc = nb.node("ShaderNodeTexCoord")
    sep = nb.separate(tc.outputs['Object'])
    r = nb.math('SQRT', nb.math('ADD', nb.math('MULTIPLY', sep[0], sep[0]), nb.math('MULTIPLY', sep[1], sep[1])))
    rn = nb.maprange(r, 1.24, 2.27, 0.0, 1.0)  # bán kính chuẩn hoá theo bán kính Sao Thổ
    ringlet = nb.maprange(nb.noise(nb.combine(nb.math('MULTIPLY', rn, 40.0), 0.0, 0.0), 1.0, 2.0, 0.5),
                          0.3, 0.7, 0.72, 1.0)   # các vành nhỏ li ti
    col = nb.ramp(rn, [(0.0, (0.35, 0.30, 0.24)), (0.2, (0.55, 0.47, 0.36)), (0.45, (0.86, 0.78, 0.62)),
                       (0.68, (0.80, 0.72, 0.56)), (0.70, (0.05, 0.05, 0.05)), (0.75, (0.05, 0.05, 0.05)),
                       (0.77, (0.70, 0.62, 0.48)), (1.0, (0.60, 0.53, 0.42))])
    nb.link(nb.mix(1.0, col, ringlet, 'MULTIPLY'), bsdf.inputs['Base Color'])
    alpha = nb.ramp(rn, [(0.0, (0.25, 0.25, 0.25)), (0.25, (0.6, 0.6, 0.6)), (0.45, (1, 1, 1)),
                         (0.68, (1, 1, 1)), (0.70, (0.05, 0.05, 0.05)), (0.75, (0.05, 0.05, 0.05)),
                         (0.77, (0.85, 0.85, 0.85)), (1.0, (0.7, 0.7, 0.7))])
    nb.link(nb.math('MULTIPLY', nb.separate(alpha)[0], ringlet), bsdf.inputs['Alpha'])
    bsdf.inputs['Roughness'].default_value = 0.8
    nb.link(bsdf.outputs[0], out.inputs['Surface'])
    return mat


# ---------------------------- VẠCH SƠN / NHÃN / CỌC -------------------------
def paint_material():
    mat = new_material("ChalkPaint")
    nt = mat.node_tree
    b = principled(mat)
    nb = NodeBuilder(nt)
    geo = nb.node("ShaderNodeNewGeometry")
    n = nb.noise(geo.outputs['Position'], 3.0, 4.0, 0.6, '3D')
    c = nb.mix(nb.maprange(n, 0.35, 0.7, 0.0, 1.0), (0.70, 0.69, 0.66), (0.84, 0.84, 0.82))
    nb.link(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    return mat


def label_material():
    mat = new_material("LabelPaint")
    nt = mat.node_tree
    b = principled(mat)
    nb = NodeBuilder(nt)
    geo = nb.node("ShaderNodeNewGeometry")
    n = nb.noise(geo.outputs['Position'], 2.0, 3.0, 0.5, '3D')
    c = nb.mix(nb.maprange(n, 0.3, 0.7, 0.0, 1.0), (0.80, 0.80, 0.78), (0.90, 0.90, 0.88))
    nb.link(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.55
    set_input(b, 'Specular IOR Level', 0.4)
    return mat


def find_font():
    cands = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",      # macOS
        "/Library/Fonts/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",                          # Windows
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",  # Linux
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in cands:
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p), True
            except Exception:
                pass
    try:
        p = os.path.join(bpy.utils.system_resource('DATAFILES'), 'fonts', 'Inter.woff2')
        if os.path.exists(p):
            return bpy.data.fonts.load(p), False
    except Exception:
        pass
    return None, False


def ground_text(text, font, height, origin_xy, stretch, depth, mat, name, static_font=True):
    """Chữ 3D nằm trên mặt đất: đọc từ trái sang phải theo hướng máy quay (nhìn về phía Mặt Trời)."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = text
    if font:
        cu.font = font
    cu.size = height / 0.72          # chiều cao chữ hoa ≈ 0.72 * size
    cu.align_x = 'LEFT'
    cu.align_y = 'TOP_BASELINE'
    cu.extrude = depth / 2.0
    if static_font:
        cu.bevel_depth = min(depth * 0.18, height * 0.012)
        cu.bevel_resolution = 1
    cu.resolution_u = 3
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    # đặt nằm trên mặt đất: trục X chữ -> +Y thế giới, trục Y chữ -> -X thế giới (kéo dãn chống co phối cảnh)
    zmin = min(v.co.z for v in me.vertices) if me.vertices else 0.0
    ymax = max(v.co.y for v in me.vertices) if me.vertices else 0.0
    for v in me.vertices:
        x, y, z = v.co
        v.co = Vector((origin_xy[0] - (y - ymax) * stretch, origin_xy[1] + x, z - zmin + 0.001))
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    width = max(v.co.y for v in me.vertices) - origin_xy[1]
    length = max(v.co.x for v in me.vertices) - origin_xy[0]
    return ob, width, length


def text_width(text, font, size_h):
    cu = bpy.data.curves.new("tmp", 'FONT')
    cu.body = text
    if font:
        cu.font = font
    cu.size = size_h / 0.72
    ob = bpy.data.objects.new("tmp", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    w = (max(v.co.x for v in me.vertices) - min(v.co.x for v in me.vertices)) if me.vertices else 1.0
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return w


def ring_strip(name, radius, width, mat, z=0.003):
    seg = max(96, min(6000, int(2.0 * math.pi * radius / max(0.04, radius * 0.0025))))
    verts, faces = [], []
    r0, r1 = radius - width / 2.0, radius + width / 2.0
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        verts.append((r0 * c, r0 * s, z))
        verts.append((r1 * c, r1 * s, z))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    return mesh_object(name, verts, faces, mat)


def radial_line(mat, x0, x1, w0, k, z=0.003):
    """Vạch thẳng từ Mặt Trời ra Sao Hải Vương (rộng dần để nhìn rõ từ xa)."""
    xs = [x0]
    x = x0
    while x < x1:
        x = min(x1, x + max(0.5, x * 0.02))
        xs.append(x)
    verts, faces = [], []
    for x in xs:
        w = w0 + k * x
        verts.append((x, -w / 2.0, z))
        verts.append((x, w / 2.0, z))
    for i in range(len(xs) - 1):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    return mesh_object("SunLine", verts, faces, mat)


def tick_marks(mat):
    """Vạch chia nhỏ dọc tuyến (mỗi 10 m tới 200 m, mỗi 100 m tới 3200 m)."""
    verts, faces = [], []
    marks = [x for x in range(10, 200, 10)] + [x for x in range(200, 3300, 100)]
    for x in marks:
        if any(abs(x - p[1]) < max(3.0, 0.02 * p[1]) for p in PLANETS):
            continue
        L = 0.35 + 0.010 * x          # độ dài vạch ngang
        W = 0.04 + 0.0018 * x         # bề rộng vạch
        base = len(verts)
        for dx, dy in ((-W / 2, -L), (W / 2, -L), (W / 2, -0.0), (-W / 2, -0.0)):
            verts.append((x + dx, dy, 0.003))
        faces.append((base, base + 1, base + 2, base + 3))
    return mesh_object("Ticks", verts, faces, mat)


def stake_material():
    mat = new_material("RangingPole")
    nt = mat.node_tree
    b = principled(mat)
    nb = NodeBuilder(nt)
    tc = nb.node("ShaderNodeTexCoord")
    z = nb.separate(tc.outputs['Generated'])[2]
    band = nb.math('MODULO', nb.math('FLOOR', nb.math('MULTIPLY', z, 10.0)), 2.0)
    c = nb.mix(band, (0.80, 0.80, 0.78), (0.65, 0.04, 0.03))
    nb.link(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.45
    return mat


def flag_material():
    mat = new_material("Flag")
    b = principled(mat)
    b.inputs['Base Color'].default_value = (0.95, 0.28, 0.02, 1.0)
    b.inputs['Roughness'].default_value = 0.7
    set_input(b, 'Sheen Weight', 0.4)
    set_input(b, 'Transmission Weight', 0.0)
    set_input(b, 'Subsurface Weight', 0.0)
    return mat


def build_stake(x, y, height, pole_mat, flag_mat, name):
    radius = max(0.011, height / 70.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=radius, depth=height, location=(x, y, height / 2.0))
    pole = bpy.context.active_object
    pole.name = f"Stake_{name}"
    shade_smooth(pole)
    pole.data.materials.append(pole_mat)
    # mũi cọc
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=radius * 1.15, radius2=0.0, depth=radius * 3.0,
                                    location=(x, y, height + radius * 1.5))
    cap = bpy.context.active_object
    cap.data.materials.append(pole_mat)
    shade_smooth(cap)
    # cờ đuôi nheo bay về phía trái (-Y), hơi gợn sóng
    fl = height * 0.38
    fh = height * 0.20
    nu, nv = 14, 6
    verts, faces = [], []
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            v = j / nv
            taper = 1.0 - 0.55 * u
            zz = height * 0.985 - fh * (1.0 - (v - 0.5) * taper - 0.5)
            yy = y - radius - u * fl
            xx = x + math.sin(u * 5.5 + 0.6) * fl * 0.06 * u
            verts.append((xx, yy, zz - fh * 0.5 + fh * (v - 0.5) * (taper - 1.0) * 0.0))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            faces.append((a, a + nv + 1, a + nv + 2, a + 1))
    mesh_object(f"Flag_{name}", verts, faces, flag_mat, smooth=True)
    return pole


def build_planet(name, d, R, stand_mat, ring_mat):
    """Hành tinh (phóng to) trên đế kim loại thấp, đúng vị trí khoảng cách trên tuyến."""
    stand_h = 0.06 * R
    lift = 0.32 * R if name == "SAO THỔ" else 0.0     # nâng Sao Thổ để vành không chạm đất
    cz = stand_h + lift + R
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.30 * R, depth=stand_h,
                                        location=(d, 0.0, stand_h / 2.0))
    st = bpy.context.active_object
    st.name = f"Stand_{name}"
    st.data.materials.append(stand_mat)
    if lift > 0.0:
        h = lift + 0.1 * R
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05 * R, depth=h,
                                            location=(d, 0.0, stand_h + h / 2.0))
        bpy.context.active_object.data.materials.append(stand_mat)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.0, location=(d, 0.0, cz))
    pl = bpy.context.active_object
    pl.name = f"Planet_{name}"
    shade_smooth(pl)
    pl.scale = (R, R, R)
    tilt, spin = PLANET_TILT.get(name, (0.0, 0.0))
    pl.rotation_euler = (math.radians(tilt), 0.0, math.radians(spin))
    pl.data.materials.append(planet_material(name))
    if name == "SAO THỔ":
        seg = 256
        verts, faces = [], []
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            for rr in (1.24, 2.27):
                verts.append((rr * math.cos(a), rr * math.sin(a), 0.0))
        for i in range(seg):
            j = (i + 1) % seg
            faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
        ring = mesh_object("SaturnRing", verts, faces, ring_mat)
        ring.scale = (R, R, R)
        ring.location = (d, 0.0, cz)
        ring.rotation_euler = pl.rotation_euler.copy()
    return pl


def build_markers(scene):
    paint = paint_material()
    lab = label_material()
    pole_mat = stake_material()
    flag_mat = flag_material()
    font, static_font = find_font()

    # Vạch tuyến thẳng + vạch chia + quỹ đạo
    radial_line(paint, 0.62, NEPTUNE_DIST * 1.012, 0.04, 0.0012)
    tick_marks(paint)
    for name, d, dia, show, label in PLANETS:
        ring_strip(f"Orbit_{name}", d, 0.04 + 0.0012 * d, paint)

    # Hành tinh (phóng to) + cọc + nhãn
    stand_mat = dark_metal_material()
    ring_mat = saturn_ring_material()

    def label(name, dist_text, d, scale, clear):
        num_h = scale * 0.30
        name_h = scale * 0.20
        stretch = 1.55
        x0 = d + clear + 0.05
        y0 = 0.10 * scale + 0.06
        name_ob, w1, l1 = ground_text(name, font, name_h, (x0, y0), stretch, name_h * 0.16, lab,
                                      f"LabelName_{name}", static_font)
        x1 = x0 + l1 + name_h * 0.55 * stretch
        num_ob, w2, l2 = ground_text(dist_text, font, num_h, (x1, y0), stretch, num_h * 0.14, lab,
                                     f"LabelDist_{name}", static_font)
        # tâm khối nhãn (máy quay dùng để canh lúc chậm lại)
        return Vector((0.5 * (x0 + x1 + l2), y0 + 0.5 * max(w1, w2), 0.0))

    label_centers = []
    for name, d, dia, show, dist_text in PLANETS:
        scale = 2.0 * (d / 41.6) ** 1.3    # kích thước nhãn tăng theo khoảng cách để đọc được từ xa
        R = show / 2.0
        r_ext = R * (2.27 if name == "SAO THỔ" else 1.0)
        build_planet(name, d, R, stand_mat, ring_mat)
        # cọc mốc mảnh bên trái tuyến
        stake_h = 1.2 + 0.0125 * d
        build_stake(d, -(max(0.10 * scale, 1.15 * r_ext) + 0.08), stake_h, pole_mat, flag_mat, name)
        label_centers.append(label(name, dist_text, d, scale, max(0.10 * scale, 0.8 * r_ext)))

    # Nhãn mốc 0 m cạnh Mặt Trời
    s0 = 0.8
    nh, dh = s0 * 0.13, s0 * 0.30
    o1, w1, l1 = ground_text("MẶT TRỜI", font, nh, (0.72, 0.10 * s0 + 0.06), 1.55, nh * 0.16, lab, "LabelName_Sun",
                             static_font)
    ground_text("0m", font, dh, (0.72 + l1 + nh * 0.55 * 1.55, 0.10 * s0 + 0.06), 1.55, dh * 0.14, lab,
                "LabelDist_Sun", static_font)
    return label_centers


# ----------------------------------------------------------------------------
# MÁY QUAY — PULL-BACK LIÊN TỤC THEO THANG LOGARIT, CHẬM LẠI Ở MỖI HÀNH TINH
# ----------------------------------------------------------------------------
def view_tangents():
    """tan(nửa góc nhìn) theo (ngang, dọc); cảm biến 36 mm khớp cạnh dài của khung hình."""
    w, h = RESOLUTION
    t = 18.0 / FOCAL_MM
    return (t * w / h, t) if h >= w else (t, t * h / w)


def smootherstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


class CameraPath:
    """Vị trí máy quay theo khoảng cách D tới Mặt Trời (thang log) và nhịp thời gian:
    lướt nhanh giữa các hành tinh, chậm lại khi nhãn của mỗi hành tinh nằm ở phần dưới khung hình,
    cuối cùng chậm dần rồi dừng trên toàn cảnh."""

    LABEL_Y = -0.38        # vị trí nhãn lúc chậm lại (-1 = đáy khung, 0 = giữa khung)
    READ_SPEED = 0.085     # tốc độ trôi của nhãn khi chậm lại (nửa chiều cao khung / giây)
    OPEN_SEC = 1.2         # mở đầu: lùi rất chậm cạnh người & Mặt Trời
    END_SEC = 2.4          # kết thúc: chậm dần rồi dừng
    RAMP = 0.35            # tỷ lệ thời gian tăng / giảm tốc của mỗi chặng

    def __init__(self, duration, label_points):
        self.tan_h, self.tan_v = view_tangents()
        self.T = float(duration)
        self.stops = []
        self._build(list(label_points))

    # ---- tư thế máy quay khi cách Mặt Trời D mét ----
    def pose(self, D):
        H = 1.45 + 0.00979 * D ** 1.447
        lnD = math.log(D)
        s_open = smoothstep(math.log(CAM_START_D), math.log(30.0), lnD)
        # lệch ngang: bắt đầu giữa người & Mặt Trời, sau đó dạt nhẹ sang phải tuyến
        y = lerp(-0.42, 0.0, s_open) + 0.035 * D * smoothstep(math.log(6.0), math.log(80.0), lnD)
        cam = Vector((D, y, H))
        sun_c = Vector((0.0, 0.0, 0.535))
        # mục tiêu ngắm ban đầu: giữa người và Mặt Trời
        tgt_y = lerp(-0.45, 0.0, s_open)
        # góc của Mặt Trời so với tâm khung hình (độ)
        theta = lerp(0.0, 17.0, smoothstep(math.log(CAM_START_D), math.log(70.0), lnD))
        theta = lerp(theta, 10.5, smoothstep(math.log(900.0), math.log(CAM_END_D), lnD))
        horiz = Vector((0.0 - D, tgt_y - y, 0.0))
        hd = horiz.length
        dep = math.atan2(H - sun_c.z, hd)
        pitch = dep + math.radians(theta)
        dvec = Vector((horiz.x / hd * math.cos(pitch), horiz.y / hd * math.cos(pitch), -math.sin(pitch)))
        focus = math.sqrt(hd * hd + (H - sun_c.z) ** 2)       # lấy nét vào Mặt Trời
        return cam, dvec, focus

    def screen_y(self, lam, P):
        """Toạ độ dọc trên khung hình (-1..1) của điểm P khi máy quay ở D = e^lam."""
        cam, d, _ = self.pose(math.exp(lam))
        up = Vector((0.0, 0.0, 1.0))
        u = (up - d * up.dot(d)).normalized()
        rel = P - cam
        depth = rel.dot(d)
        if depth <= 1e-6:
            return -10.0
        return rel.dot(u) / (depth * self.tan_v)

    def _stop_at(self, P, lam_max):
        """lam tại đó nhãn P vừa lên tới LABEL_Y (None nếu chưa tới trước lam_max)."""
        lam = math.log(max(P.x, CAM_START_D) + 0.3)
        prev = None
        while lam < lam_max:
            if self.screen_y(lam, P) >= self.LABEL_Y:
                if prev is None:
                    return lam
                lo, hi = prev, lam
                for _ in range(40):
                    mid = 0.5 * (lo + hi)
                    if self.screen_y(mid, P) >= self.LABEL_Y:
                        hi = mid
                    else:
                        lo = mid
                return 0.5 * (lo + hi)
            prev = lam
            lam += 0.004
        return None

    def _slow_speed(self, lam, P):
        """Tốc độ (đơn vị ln D / giây) để nhãn P trôi trên màn hình đúng READ_SPEED."""
        e = 0.002
        dy = (self.screen_y(lam + e, P) - self.screen_y(lam - e, P)) / (2.0 * e)
        return min(max(self.READ_SPEED / max(abs(dy), 1e-6), 0.008), 0.3)

    def _build(self, label_points):
        lam0, lamE = math.log(CAM_START_D), math.log(CAM_END_D)
        for P in label_points:
            lam = self._stop_at(P, lamE - 0.08)
            if lam is not None and lam > lam0 + 0.3:
                self.stops.append((lam, self._slow_speed(lam, P)))
        self.stops.sort()
        v0 = 0.05
        vE = self._slow_speed(lamE, label_points[-1]) if label_points else 0.1
        t_open, t_end, t_stop = self.OPEN_SEC, self.END_SEC, PLANET_DWELL_SEC
        fixed = t_open + t_end + len(self.stops) * t_stop
        if fixed > 0.55 * self.T:           # video quá ngắn: rút gọn các đoạn chậm
            k = 0.55 * self.T / fixed
            t_open, t_end, t_stop = t_open * k, t_end * k, t_stop * k
            fixed = 0.55 * self.T
        # các đoạn chậm: (lam đầu, lam cuối, tốc độ, thời lượng, kiểu)
        holds = [(lam0, lam0 + v0 * t_open, v0, t_open, 'const')]
        for lam, v in self.stops:
            holds.append((lam - 0.5 * v * t_stop, lam + 0.5 * v * t_stop, v, t_stop, 'const'))
        holds.append((lamE - 0.5 * vE * t_end, lamE, vE, t_end, 'stop'))
        # các chặng lướt nhanh nối giữa hai đoạn chậm; thời lượng ~ (quãng đường log)^0.8
        dists = [max(holds[i + 1][0] - holds[i][1], 1e-3) for i in range(len(holds) - 1)]
        w = [dd ** 0.8 for dd in dists]
        t_legs = [(self.T - fixed) * wi / sum(w) for wi in w]
        segs = []
        for i, h in enumerate(holds):
            if h[4] == 'const':
                segs.append((h[3], (lambda x, v=h[2]: v)))
            else:
                segs.append((h[3], (lambda x, v=h[2]: v * (1.0 - smootherstep(x)))))
            if i < len(dists):
                va, vb, T, dd = h[2], holds[i + 1][2], t_legs[i], dists[i]
                r = self.RAMP
                A = max((dd / T - 0.5 * (va + vb)) / (1.0 - r), 0.0)

                def leg(x, va=va, vb=vb, A=A, r=r):
                    p = smootherstep(x / r) if x < r else (smootherstep((1.0 - x) / r) if x > 1.0 - r else 1.0)
                    return va + (vb - va) * smootherstep(x) + A * p
                segs.append((T, leg))
        # tích phân vận tốc -> lam(t)
        ts, lams = [0.0], [lam0]
        t, lam = 0.0, lam0
        for T, vf in segs:
            m = max(4, int(T * 600))
            dt = T / m
            for j in range(m):
                lam += 0.5 * (vf(j / m) + vf((j + 1) / m)) * dt
                t += dt
                ts.append(t)
                lams.append(lam)
        k = (lamE - lam0) / (lams[-1] - lam0)
        self.ts = ts
        self.lams = [lam0 + (x - lam0) * k for x in lams]

    def lam_at(self, t):
        ts = self.ts
        if t <= 0.0:
            return self.lams[0]
        if t >= ts[-1]:
            return self.lams[-1]
        lo, hi = 0, len(ts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ts[mid] <= t:
                lo = mid
            else:
                hi = mid
        f = (t - ts[lo]) / (ts[hi] - ts[lo])
        return self.lams[lo] * (1.0 - f) + self.lams[hi] * f

    def state(self, t):
        """(vị trí, hướng nhìn, khoảng lấy nét) tại giây thứ t."""
        return self.pose(math.exp(self.lam_at(t)))


def build_camera(scene, label_points):
    cd = bpy.data.cameras.new("Camera")
    cd.lens = FOCAL_MM
    cd.sensor_fit = 'AUTO'
    cd.sensor_width = 36.0
    cd.clip_start = 0.05
    cd.clip_end = 300000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("Camera", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = 'XYZ'

    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception:
        pass
    path = CameraPath(DURATION_SEC, label_points)
    n_frames = scene.frame_end - scene.frame_start + 1
    prev = None
    for k in range(n_frames):
        f = scene.frame_start + k
        pos, dvec, focus = path.state(path.T * k / max(1, n_frames - 1))
        q = dvec.to_track_quat('-Z', 'Y')
        e = q.to_euler('XYZ', prev) if prev is not None else q.to_euler('XYZ')
        prev = e
        cam.location = pos
        cam.rotation_euler = e
        cd.dof.focus_distance = focus
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    build_sun_glow(scene, path, n_frames)
    return cam


def build_sun_glow(scene, path, n_frames):
    """Quầng lóa của Mặt Trời khi máy quay ở xa (như hiện tượng bloom của ống kính):
    giữ Mặt Trời 1 m luôn là một chấm sáng nhìn thấy được ở cuối tuyến dài 3.2 km."""
    seg = 64
    verts = [(0.0, 0.0, 0.0)] + [(math.cos(2 * math.pi * i / seg), math.sin(2 * math.pi * i / seg), 0.0)
                                 for i in range(seg)]
    faces = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    mat = new_material("SunGlow")
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    tc = nb.node("ShaderNodeTexCoord")
    sep = nb.separate(tc.outputs['Object'])
    r2 = nb.math('ADD', nb.math('MULTIPLY', sep[0], sep[0]), nb.math('MULTIPLY', sep[1], sep[1]))
    core = nb.math('EXPONENT', nb.math('MULTIPLY', r2, -1.0 / (0.075 ** 2)))
    halo = nb.math('EXPONENT', nb.math('MULTIPLY', r2, -1.0 / (0.33 ** 2)))
    prof = nb.math('ADD', nb.math('MULTIPLY', core, 28.0), nb.math('MULTIPLY', halo, 0.9))
    oi = nb.node("ShaderNodeObjectInfo")
    fade = nb.separate(oi.outputs['Color'])[0]
    lp = nb.node("ShaderNodeLightPath")
    strength = nb.math('MULTIPLY', nb.math('MULTIPLY', prof, fade), lp.outputs['Is Camera Ray'])
    em = nb.node("ShaderNodeEmission")
    em.inputs['Color'].default_value = (1.0, 0.80, 0.48, 1.0)
    nb.link(strength, em.inputs['Strength'])
    tr = nb.node("ShaderNodeBsdfTransparent")
    add = nb.node("ShaderNodeAddShader")
    nb.link(tr.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], out.inputs['Surface'])
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    ob = mesh_object("SunGlow", verts, faces, mat)
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission",
                 "visible_volume_scatter"):
        if hasattr(ob, attr):
            setattr(ob, attr, False)
    ob.rotation_mode = 'QUATERNION'
    sun_c = Vector((0.0, 0.0, 0.535))
    near = 6.0
    ang = math.tan(math.radians(1.3))
    for k in range(n_frames):
        f = scene.frame_start + k
        pos, _, _ = path.state(path.T * k / max(1, n_frames - 1))
        to_sun = sun_c - pos
        dist = to_sun.length
        ob.location = pos + to_sun.normalized() * near
        s = near * ang
        ob.scale = (s, s, s)
        ob.rotation_quaternion = (-to_sun).to_track_quat('Z', 'Y')
        fd = smoothstep(14.0, 120.0, dist)
        ob.color = (fd, fd, fd, 1.0)
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("scale", frame=f)
        ob.keyframe_insert("rotation_quaternion", frame=f)
        ob.keyframe_insert("color", frame=f)
    return ob


# ----------------------------------------------------------------------------
# HẬU KỲ (lóa sáng quanh Mặt Trời) & RENDER
# ----------------------------------------------------------------------------
def _setup_glare(gl):
    """Bloom nhẹ quanh vùng rất sáng (Mặt Trời). Hỗ trợ cả kiểu socket (5.x) lẫn thuộc tính (4.x)."""
    for attr, val in (("glare_type", 'BLOOM'), ("quality", 'HIGH'), ("threshold", 2.0),
                      ("size", 8), ("mix", -0.4)):
        if hasattr(gl, attr):
            try:
                setattr(gl, attr, val)
            except Exception:
                pass
    for sock, val in (("Type", 'Bloom'), ("Quality", 'High'), ("Threshold", 2.0),
                      ("Strength", 0.6), ("Size", 0.55)):
        if sock in gl.inputs:
            try:
                gl.inputs[sock].default_value = val
            except Exception:
                pass


def build_compositor(scene):
    # hậu kỳ chạy trên CPU: ổn định cả trên máy không có màn hình / không có GPU
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = 'CPU'
    try:
        if hasattr(scene, "compositing_node_group"):          # Blender 5.x
            tree = bpy.data.node_groups.new("Compositing", "CompositorNodeTree")
            rl = tree.nodes.new("CompositorNodeRLayers")
            gl = tree.nodes.new("CompositorNodeGlare")
            _setup_glare(gl)
            out = tree.nodes.new("NodeGroupOutput")
            tree.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
            tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
            tree.links.new(gl.outputs['Image'], out.inputs[0])
            scene.compositing_node_group = tree
        else:                                                   # Blender 4.x
            scene.use_nodes = True
            tree = scene.node_tree
            for n in list(tree.nodes):
                tree.nodes.remove(n)
            rl = tree.nodes.new("CompositorNodeRLayers")
            gl = tree.nodes.new("CompositorNodeGlare")
            _setup_glare(gl)
            comp = tree.nodes.new("CompositorNodeComposite")
            tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
            tree.links.new(gl.outputs['Image'], comp.inputs['Image'])
    except Exception as ex:
        # không dựng được hậu kỳ -> render thẳng, không lóa
        log(f"Bỏ qua hậu kỳ lóa sáng ({ex})")
        try:
            if hasattr(scene, "compositing_node_group"):
                scene.compositing_node_group = None
            else:
                scene.use_nodes = False
        except Exception:
            pass


def enable_gpu(scene):
    if not USE_GPU:
        return "CPU"
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
    except Exception:
        return "CPU"
    for dev_type in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = dev_type
        except Exception:
            continue
        try:
            prefs.refresh_devices()
        except Exception:
            try:
                prefs.get_devices()
            except Exception:
                pass
        gpus = [d for d in prefs.devices if d.type == dev_type]
        if gpus:
            for d in prefs.devices:
                d.use = (d.type == dev_type)
            scene.cycles.device = 'GPU'
            return f"GPU ({dev_type}: {', '.join(d.name for d in gpus)})"
    return "CPU"


def configure_render(scene):
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = RESOLUTION
    r.resolution_percentage = 100
    r.fps = FPS
    r.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = int(round(DURATION_SEC * FPS))
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.2
    r.use_persistent_data = True
    r.film_transparent = False
    try:
        r.pixel_filter_type = 'BLACKMAN_HARRIS'
    except Exception:
        pass
    r.filter_size = 1.5

    cy = scene.cycles
    cy.samples = SAMPLES
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.adaptive_min_samples = 0
    cy.use_denoising = True
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        cy.denoising_prefilter = 'ACCURATE'
    except Exception:
        pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 1
    cy.glossy_bounces = 1
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 8
    cy.volume_bounces = 0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.sample_clamp_indirect = 8.0
    cy.use_animated_seed = True
    try:
        cy.use_light_tree = True
    except Exception:
        pass

    vs = scene.view_settings
    try:
        vs.view_transform = 'AgX'
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        try:
            vs.view_transform = 'Filmic'
            vs.look = 'Medium High Contrast'
        except Exception:
            pass
    vs.exposure = EXPOSURE
    vs.gamma = 1.0


def configure_output(scene, path):
    r = scene.render
    ims = r.image_settings
    if hasattr(ims, "media_type"):
        try:
            ims.media_type = 'VIDEO'
        except Exception:
            pass
    ims.file_format = 'FFMPEG'
    ff = r.ffmpeg
    ff.format = 'MPEG4'
    ff.codec = 'H264'
    try:
        ff.constant_rate_factor = VIDEO_CRF
    except Exception:
        ff.constant_rate_factor = 'HIGH'
    ff.ffmpeg_preset = 'GOOD'
    ff.gopsize = FPS
    ff.max_b_frames = 2
    ff.use_max_b_frames = True
    ff.audio_codec = 'NONE'
    r.use_file_extension = False
    r.filepath = path


def build_scene():
    t0 = time.time()
    scene = reset_scene()
    configure_render(scene)
    build_world(scene)
    log("Dựng mặt đất, núi xa…")
    build_ground(scene)
    build_mountains(scene)
    log("Dựng Mặt Trời Ø1 m, người 1.75 m…")
    build_sun_model(scene)
    build_person(scene, location=(0.05, -1.0, 0.0), face_towards=(-1.2, 0.05, 0.0))
    log("Dựng hành tinh, cọc mốc, nhãn khoảng cách, quỹ đạo…")
    label_points = build_markers(scene)
    log("Dựng đường máy quay pull-back…")
    build_camera(scene, label_points)
    build_compositor(scene)
    log(f"Dựng cảnh xong sau {time.time() - t0:.1f} s")
    return scene


def resolve_output():
    p = OUTPUT_PATH
    if not os.path.isabs(p):
        p = os.path.join(script_dir(), p)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    return p


def main():
    out_path = resolve_output()
    me = os.path.abspath(__file__) if "__file__" in globals() else "solar_system_pullback.py"
    print("\n" + "=" * 78)
    print(" MÔ HÌNH TỶ LỆ HỆ MẶT TRỜI — PULL-BACK 9:16")
    print(f" {RESOLUTION[0]}x{RESOLUTION[1]} · {FPS} fps · {DURATION_SEC:.0f} s · {SAMPLES} samples")
    print(f" Xuất ra: {out_path}")
    print(" Lệnh chạy lại:")
    print(f"   blender -b -P \"{me}\"")
    print("=" * 78 + "\n", flush=True)
    scene = build_scene()
    device = enable_gpu(scene)
    log(f"Thiết bị render: {device}")
    configure_output(scene, out_path)
    t0 = time.time()
    total = scene.frame_end - scene.frame_start + 1

    def _progress(sc, *_):
        done = sc.frame_current - sc.frame_start + 1
        per = (time.time() - t0) / max(done, 1)
        log(f"Khung {done}/{total} · {per:.1f} s/khung · còn khoảng {per * (total - done) / 60.0:.0f} phút")
    bpy.app.handlers.render_post.append(_progress)
    bpy.ops.render.render(animation=True)
    log(f"Hoàn tất sau {(time.time() - t0) / 60.0:.1f} phút -> {out_path}")


if __name__ == "__main__":
    main()
