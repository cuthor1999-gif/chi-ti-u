#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MÔ HÌNH TỶ LỆ HỆ MẶT TRỜI TRÊN MẶT ĐẤT — CÚ MÁY CONTINUOUS PULL-BACK
Video dọc 9:16 · 30 giây · Blender + Cycles (path tracing) · xuất thẳng .mp4 (H.264)

Tỷ lệ: Mặt Trời Ø 1.0 m  ->  1 AU ≈ 107.42 m.
Cả khoảng cách lẫn kích thước hành tinh đều đúng tỷ lệ thật so với Mặt Trời 1 m
(Trái Đất Ø 9.2 mm, Sao Mộc Ø 10 cm…). Mặt Trời và các hành tinh lơ lửng cách mặt đất ~1 m
(cùng một mặt phẳng quỹ đạo); quỹ đạo từng hành tinh vẽ bằng một vòng tròn mảnh qua tâm hành tinh.
Vạch tuyến, vạch chia, cọc mốc và nhãn khoảng cách nằm trên mặt đất.
Máy quay lùi xa dần khỏi Mặt Trời; tới mỗi hành tinh, máy quay hạ xuống ngay sau hành tinh
(nhìn ngược về Mặt Trời), chậm lại để đọc nhãn, rồi vừa lùi vừa nâng lên để bay tới hành tinh kế tiếp;
cuối cùng lùi ra sau Sao Hải Vương và nâng lên để thấy toàn bộ các vòng quỹ đạo.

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
PLANET_DWELL_SEC = 1.2                              # số giây máy quay chậm lại ở mỗi hành tinh
PLANET_HEIGHT = 1.0                                 # hành tinh (và tâm Mặt Trời) lơ lửng cách mặt đất (m)
ORBIT_LINE_PX = 3.0                                 # độ dày nét quỹ đạo trên khung cao 1920 px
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
# Mặt phẳng quỹ đạo: tâm Mặt Trời & tâm các hành tinh cùng độ cao này (Mặt Trời không chạm đất)
PLANE_Z = max(PLANET_HEIGHT, 0.5 * SUN_DIAMETER + 0.02)
PLANETS = [
    # tên hiển thị       khoảng cách (m)  Ø thật theo tỷ lệ (m)  nhãn
    ("SAO THỦY",          41.6,  0.0035,  "41.6m"),
    ("SAO KIM",           77.7,  0.0087,  "77.7m"),
    ("TRÁI ĐẤT",         107.4,  0.0092,  "107.4m"),
    ("SAO HỎA",          163.7,  0.0049,  "163.7m"),
    ("SAO MỘC",          559.0,  0.1004,  "559m"),
    ("SAO THỔ",         1029.7,  0.0836,  "1029.7m"),
    ("SAO THIÊN VƯƠNG", 2063.6,  0.0364,  "2063.6m"),
    ("SAO HẢI VƯƠNG",   3229.4,  0.0353,  "3229.4m"),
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
CAM_END_X = 3750.0                # điểm kết: lùi ra sau Sao Hải Vương…
CAM_END_Y = 195.0                 # …lệch ngang nhẹ…
CAM_END_H = 400.0                 # …và nâng vừa phải để thấy toàn cảnh (m)
CLOSEUP_PX = 16.0                 # cỡ hành tinh lúc máy quay đến gần ≈ 16·√(Ø mm) px trên khung cao 1920 px
CLOSE_LABEL_PX = (50.0, 94.0, 46.0)   # cỡ chữ nhãn nhỏ dưới hành tinh (px): tên / khoảng cách / Ø thật
STOP_DEPRESSION_DEG = 25.0        # góc máy quay nhìn xuống hành tinh lúc chậm lại
STOP_LATERAL = 0.08               # lệch ngang nhẹ khỏi tuyến lúc chậm lại (tỷ lệ khoảng lùi)

# Vạch sơn trên đất (rộng dần theo khoảng cách để nhìn thấy từ xa) & nhãn lớn
LINE_W0, LINE_K = 0.05, 0.00035   # bề rộng vạch tuyến = LINE_W0 + LINE_K * khoảng cách (m)
LABEL_EXP = 1.08                  # cỡ nhãn lớn ∝ khoảng cách^LABEL_EXP

# Đường quỹ đạo (dải sáng mảnh trong mặt phẳng quỹ đạo)
ORBIT_COLOR = (0.88, 0.94, 1.0)
ORBIT_GLOW = 2.0                  # độ sáng nét quỹ đạo
ORBIT_EDGE_FADE = 0.2             # nhìn gần như song song mặt phẳng quỹ đạo -> nét mờ dần (như nét vẽ trên mặt kính)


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
        c1 = nb.maprange(crack1, 0.0, 0.016, 1.0, 0.0, 'SMOOTHSTEP')
        c2 = nb.maprange(crack2, 0.0, 0.028, 1.0, 0.0, 'SMOOTHSTEP')
        crack = nb.math('MAXIMUM', c1, nb.math('MULTIPLY', c2, 0.55))
        crack_near = nb.math('MULTIPLY', crack, lod_near)
        rim = nb.maprange(crack1, 0.02, 0.09, 1.0, 0.0, 'SMOOTHSTEP')
        # Vết nứt tối + mép mảng hơi sáng
        base = nb.mix(nb.math('MULTIPLY', rim, nb.math('MULTIPLY', lod_near, 0.12)), base, (0.58, 0.54, 0.47))
        base = nb.mix(crack_near, base, (0.15, 0.13, 0.11))
        base = nb.mix(nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, lod_near), 0.12), base, (0.17, 0.15, 0.13))
        # Vi chi tiết khi máy quay sà sát đất (cạnh hành tinh cỡ milimét): hạt đất mịn
        lod_micro = nb.maprange(vdist, 0.4, 3.0, 1.0, 0.0, 'SMOOTHSTEP')
        m1 = nb.noise(P, 85.0, 3.0, 0.6, '2D')
        m2 = nb.noise(P, 330.0, 2.0, 0.55, '2D')
        grain = nb.math('ADD', nb.math('MULTIPLY', nb.math('SUBTRACT', m1, 0.5), 0.34),
                        nb.math('MULTIPLY', nb.math('SUBTRACT', m2, 0.5), 0.26))
        gf = nb.math('ADD', 1.0, nb.math('MULTIPLY', grain, lod_micro))
        base = nb.mix(1.0, base, nb.combine(gf, gf, gf), 'MULTIPLY')
        # Gồ ghề bề mặt
        micro_h = nb.math('ADD', nb.math('MULTIPLY', m1, 0.12), nb.math('MULTIPLY', m2, 0.16))
        micro_h = nb.math('MULTIPLY', micro_h, lod_micro)
        bump_h = nb.math('ADD', nb.math('MULTIPLY', crack_near, -1.0),
                         nb.math('MULTIPLY', nb.noise(P, 9.0, 2.0, 0.6, '2D'), nb.math('MULTIPLY', lod_near, 0.35)))
        bump_h = nb.math('ADD', bump_h, micro_h)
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
            # vùng máy quay bay thấp (cần vết nứt & vi chi tiết)
            near = (-300.0 < cx < 1300.0 and -400.0 < cy < 450.0) or (1300.0 <= cx < 3400.0 and abs(cy) < 80.0)
            mats.append(0 if near else 1)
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


def build_sun_model(scene):
    """Mặt Trời Ø 1.0 m lơ lửng ngay trên mốc 0 m (tâm ở độ cao mặt phẳng quỹ đạo),
    phát sáng, có hạt (granulation) và tối rìa."""
    r = SUN_DIAMETER / 2.0
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=r,
                                         location=(0.0, 0.0, PLANE_Z))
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
    ld.energy = 18.0                  # Mặt Trời lơ lửng cao hơn -> bù độ rọi ấm xuống đất
    ld.color = (1.0, 0.70, 0.32)
    ld.shadow_soft_size = r + 0.012
    lo = bpy.data.objects.new("SunModelGlow", ld)
    lo.location = (0.0, 0.0, PLANE_Z)
    scene.collection.objects.link(lo)
    for attr in ("visible_camera", "visible_glossy", "visible_transmission"):
        if hasattr(lo, attr):
            setattr(lo, attr, False)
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
    """Vạch phấn/vôi kẻ trên đất: hơi loang lổ, lộ nền đất khi nhìn gần."""
    mat = new_material("ChalkPaint")
    nt = mat.node_tree
    b = principled(mat)
    nb = NodeBuilder(nt)
    geo = nb.node("ShaderNodeNewGeometry")
    P = geo.outputs['Position']
    n = nb.noise(P, 3.0, 4.0, 0.6, '3D')
    c = nb.mix(nb.maprange(n, 0.35, 0.7, 0.0, 1.0), (0.56, 0.55, 0.52), (0.70, 0.69, 0.66))
    patchy = nb.maprange(nb.noise(P, 40.0, 3.0, 0.6, '2D'), 0.55, 0.78, 0.0, 0.5)
    c = nb.mix(patchy, c, (0.40, 0.36, 0.31))
    nb.link(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.92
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


def line_width(x):
    return LINE_W0 + LINE_K * x


def radial_line(mat, x0, x1, gaps=(), z=0.003):
    """Vạch thẳng từ Mặt Trời ra Sao Hải Vương (rộng dần để nhìn rõ từ xa),
    chừa trống dưới mỗi hành tinh (chỗ đặt nhãn nhỏ đọc khi máy quay đến gần)."""
    xs = [x0]
    x = x0
    while x < x1:
        x = min(x1, x + max(0.5, x * 0.02))
        xs.append(x)
    cuts = [(c - g, c + g) for c, g in gaps]
    for lo, hi in cuts:
        xs += [lo, hi]
    xs = sorted(set(v for v in xs if x0 <= v <= x1))
    verts, faces = [], []
    for x in xs:
        w = line_width(x)
        verts.append((x, -w / 2.0, z))
        verts.append((x, w / 2.0, z))
    for i in range(len(xs) - 1):
        xm = 0.5 * (xs[i] + xs[i + 1])
        if any(lo < xm < hi for lo, hi in cuts):
            continue
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    ob = mesh_object("SunLine", verts, faces, mat)
    # bỏ các đỉnh lẻ trong khoảng trống
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def tick_marks(mat):
    """Vạch chia nhỏ bên trái tuyến (mỗi 10 m tới 200 m, mỗi 100 m tới 3200 m)."""
    verts, faces = [], []
    marks = [x for x in range(10, 200, 10)] + [x for x in range(200, 3300, 100)]
    for x in marks:
        if any(abs(x - p[1]) < max(5.0, 0.03 * p[1]) for p in PLANETS):
            continue
        L = 0.30 + 0.006 * x          # độ dài vạch ngang
        W = 0.03 + 0.0006 * x         # bề rộng vạch
        y1 = -0.5 * line_width(x)
        base = len(verts)
        for dx, dy in ((-W / 2, y1 - L), (W / 2, y1 - L), (W / 2, y1), (-W / 2, y1)):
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
    # cờ đuôi nheo bay ra xa tuyến (+Y), hơi gợn sóng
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
            yy = y + radius + u * fl
            xx = x + math.sin(u * 5.5 + 0.6) * fl * 0.06 * u
            verts.append((xx, yy, zz - fh * 0.5 + fh * (v - 0.5) * (taper - 1.0) * 0.0))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            faces.append((a, a + nv + 1, a + nv + 2, a + 1))
    mesh_object(f"Flag_{name}", verts, faces, flag_mat, smooth=True)
    return pole


def build_planet(name, d, R, ring_mat):
    """Hành tinh đúng kích thước tỷ lệ (bán kính R) lơ lửng trong mặt phẳng quỹ đạo, ngay trên tuyến.
    Trả về (đối tượng, độ cao tâm)."""
    cz = PLANE_Z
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
    return pl, cz


def closeup_distance(dia):
    """Khoảng cách máy quay–hành tinh lúc chậm lại: hành tinh cao ≈ CLOSEUP_PX·√(Ø mm) px trên khung 1920 px
    (hành tinh to vẫn trông to hơn hành tinh nhỏ; kích thước thật không đổi)."""
    _, tan_v = view_tangents()
    frac = CLOSEUP_PX * math.sqrt(dia * 1000.0) / 1920.0
    return dia / (2.0 * tan_v * frac)


def fmt_dia(dia):
    return f"Ø {dia * 1000.0:.1f} mm"


def build_markers(scene):
    """Vạch tuyến, hành tinh lơ lửng đúng tỷ lệ, cọc mốc, nhãn lớn (nhìn từ xa) và nhãn nhỏ trên đất ngay dưới
    hành tinh (đọc khi máy quay đến gần). Trả về thông tin từng hành tinh cho máy quay."""
    paint = paint_material()
    lab = label_material()
    pole_mat = stake_material()
    flag_mat = flag_material()
    ring_mat = saturn_ring_material()
    font, static_font = find_font()

    stops = []
    for name, d, dia, dist_text in PLANETS:
        R = dia / 2.0
        stops.append(dict(name=name, d=d, dia=dia, R=R, r_ext=R * (2.27 if name == "SAO THỔ" else 1.0),
                          L=closeup_distance(dia), text=dist_text, zc=PLANE_Z))

    def big_label(name, dist_text, d, scale, clear):
        """Nhãn lớn nằm sau hành tinh, lệch phải tuyến — đọc được khi máy quay lùi xa / bay cao."""
        num_h = scale * 0.30
        name_h = scale * 0.20
        stretch = 1.55
        x0 = d + clear + 0.05
        y0 = 0.10 * scale + 0.06
        _, _, l1 = ground_text(name, font, name_h, (x0, y0), stretch, name_h * 0.16, lab, f"LabelName_{name}",
                               static_font)
        x1 = x0 + l1 + name_h * 0.55 * stretch
        ground_text(dist_text, font, num_h, (x1, y0), stretch, num_h * 0.14, lab, f"LabelDist_{name}",
                    static_font)

    def closeup_label(s):
        """Nhãn nhỏ nằm trên đất, hiện ngay dưới hành tinh trong khung hình lúc máy quay chậm lại:
        tên / khoảng cách / đường kính thật. Cỡ chữ tính từ góc nhìn lúc đó để đọc rõ trên khung.
        Trả về khoảng từ hành tinh tới mép xa của nhãn (phía Mặt Trời)."""
        pose = cam_pose(stop_key(s))
        cam = pose[0]
        _, tan_v = view_tangents()
        px = 1.0 / 960.0                                    # 1 px của khung cao 1920 (đơn vị nửa khung)
        psx, psy, pz = project(pose, Vector((s['d'], 0.0, s['zc'])))
        sy = psy - s['r_ext'] / (pz * tan_v) - 30.0 * px    # mép trên nhãn: ngay dưới hành tinh
        lines = ((s['name'], CLOSE_LABEL_PX[0]), (s['text'], CLOSE_LABEL_PX[1]),
                 (fmt_dia(s['dia']), CLOSE_LABEL_PX[2]))
        x_far = None
        for i, (txt, cap) in enumerate(lines):
            p0 = ground_point(pose, psx, sy)
            p1 = ground_point(pose, psx, sy - cap * px)
            dep = math.asin(min(cam.z / (p0 - cam).length, 1.0))
            stretch = min(max(1.0 / math.sin(dep), 1.0), 2.2)   # kéo dãn chống co phối cảnh
            hgt = (p1.x - p0.x) / stretch
            ob, wd, ln = ground_text(txt, font, hgt, (p0.x, p0.y), stretch, hgt * 0.15, lab,
                                     f"Close{i}_{s['name']}", static_font)
            ob.location.y = -0.5 * wd
            if x_far is None:
                x_far = p0.x
            sy = project(pose, Vector((p0.x + ln, p0.y, 0.0)))[1] - 0.42 * cap * px
        return s['d'] - x_far

    for s in stops:
        name, d = s['name'], s['d']
        scale = 2.0 * (d / 41.6) ** LABEL_EXP    # nhãn lớn dần theo khoảng cách để đọc được từ xa
        build_planet(name, d, s['R'], ring_mat)
        # cọc mốc mảnh bên phải tuyến, cách ≥ 2 m để máy quay không lướt sát cọc khi lùi ra (bóng nắng đổ ra xa)
        stake_h = 1.2 + 0.0125 * d
        build_stake(d, max(0.06 * scale, 2.0), stake_h, pole_mat, flag_mat, name)
        big_label(name, s['text'], d, scale, max(0.10 * scale, 0.8 * s['r_ext']))
        reach = closeup_label(s)
        s['gap'] = max(reach + 0.5, 10.0 * line_width(d), 2.0)

    # Vạch tuyến thẳng + vạch chia (chừa trống dưới mỗi hành tinh cho nhãn nhỏ)
    radial_line(paint, 0.62, NEPTUNE_DIST * 1.012, [(s['d'], s['gap']) for s in stops])
    tick_marks(paint)

    # Nhãn mốc 0 m cạnh Mặt Trời
    s0 = 0.8
    nh, dh, oh = s0 * 0.13, s0 * 0.30, s0 * 0.12
    y0 = 0.10 * s0 + 0.06
    x = 0.72
    _, _, ln = ground_text("MẶT TRỜI", font, nh, (x, y0), 1.55, nh * 0.16, lab, "LabelName_Sun", static_font)
    x += ln + nh * 0.55 * 1.55
    _, _, ln = ground_text("0m", font, dh, (x, y0), 1.55, dh * 0.14, lab, "LabelDist_Sun", static_font)
    x += ln + dh * 0.45 * 1.55
    ground_text("Ø 1.0 m", font, oh, (x, y0), 1.55, oh * 0.15, lab, "LabelDia_Sun", static_font)
    return stops


# ----------------------------------------------------------------------------
# MÁY QUAY — LÙI XA DẦN, SÀ SÁT TỪNG HÀNH TINH (ĐÚNG TỶ LỆ THẬT) RỒI LÙI TIẾP
# ----------------------------------------------------------------------------
def view_tangents():
    """tan(nửa góc nhìn) theo (ngang, dọc); cảm biến 36 mm khớp cạnh dài của khung hình."""
    w, h = RESOLUTION
    t = 18.0 / FOCAL_MM
    return (t * w / h, t) if h >= w else (t, t * h / w)


def smootherstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


def cam_pose(p):
    """(vị trí, hướng nhìn, góc chúc) từ (x, lệch ngang y, độ cao h, góc th, điểm ngắm ty):
    máy quay nhìn ngược về Mặt Trời; tâm Mặt Trời nằm trên tâm khung một góc th."""
    x, y, h, th, ty = p
    cam = Vector((x, y, h))
    horiz = Vector((-x, ty - y, 0.0))
    hd = horiz.length
    pitch = math.atan2(h - PLANE_Z, hd) + math.radians(th)
    dvec = Vector((horiz.x / hd * math.cos(pitch), horiz.y / hd * math.cos(pitch), -math.sin(pitch)))
    return cam, dvec, pitch


def cam_axes(dvec):
    """(phải, lên) của khung hình."""
    up = Vector((0.0, 0.0, 1.0))
    u = (up - dvec * up.dot(dvec)).normalized()
    return dvec.cross(u), u


def project(pose, P):
    """(x, y, độ sâu) của điểm P trên khung (-1..1)."""
    tan_h, tan_v = view_tangents()
    cam, d, _ = pose
    r, u = cam_axes(d)
    rel = P - cam
    z = rel.dot(d)
    if z <= 1e-6:
        return (0.0, -10.0, z)
    return (rel.dot(r) / (z * tan_h), rel.dot(u) / (z * tan_v), z)


def ground_point(pose, sx, sy):
    """Điểm trên mặt đất nhìn thấy tại vị trí (sx, sy) của khung."""
    tan_h, tan_v = view_tangents()
    cam, d, _ = pose
    r, u = cam_axes(d)
    ray = d + r * (sx * tan_h) + u * (sy * tan_v)
    if ray.z >= -1e-9:
        return None
    return cam + ray * (-cam.z / ray.z)


def stop_key(s):
    """Tư thế máy quay lúc chậm lại ở hành tinh s: ngay sau hành tinh (phía xa Mặt Trời), nhìn xuống
    hành tinh một góc STOP_DEPRESSION_DEG từ khoảng cách L; Mặt Trời ở 0.30 nửa khung phía trên tâm."""
    _, tan_v = view_tangents()
    dep = math.radians(STOP_DEPRESSION_DEG)
    dx = s['L'] * math.cos(dep)
    th = math.degrees(math.atan(CameraPath.SUN_Y * tan_v))
    return (s['d'] + dx, STOP_LATERAL * dx, s['zc'] + s['L'] * math.sin(dep), th, 0.0)


class CameraPath:
    """Đường bay máy quay, luôn nhìn ngược về Mặt Trời và luôn lùi ra xa (x tăng dần):
    - mở đầu cạnh người & Mặt Trời, lùi chậm;
    - tới mỗi hành tinh (lơ lửng ~1 m): hạ xuống ngay phía sau, hơi cao hơn hành tinh, chậm lại để đọc
      nhãn nhỏ trên đất, rồi vừa lùi vừa nâng thoải (các vòng quỹ đạo mở dần ra), bay cung tới hành tinh kế;
    - cuối cùng lùi ra sau Sao Hải Vương và nâng vừa phải để thấy toàn cảnh mô hình.
    Nhịp thời gian tính theo "độ trôi thị giác": quãng di chuyển chia cho độ cao máy quay, nên máy quay
    tự chậm lại khi thấp và đi nhanh khi ở cao."""

    SUN_Y = 0.30            # Mặt Trời ở 0.30 nửa khung phía trên tâm (khi bay & khi dừng)
    SUN_Y_END = 0.42        # vị trí Mặt Trời ở khung kết
    CLIMB = math.tan(math.radians(20.0))   # rời hành tinh: lùi gần như dọc theo hướng nhìn (hành tinh nhỏ dần tại chỗ)
    DIVE = math.tan(math.radians(35.0))    # tới hành tinh kế: sà xuống dốc hơn
    SOFT = 2.0              # bo tròn đỉnh cung bay
    K_FLOW = 2.5            # di chuyển ngang ít gây "trôi hình" hơn di chuyển đứng
    READ_SPEED = 0.06       # tốc độ trôi của hành tinh trên khung lúc chậm lại (nửa khung / giây)
    W_PLANET = 4.0          # hành tinh di chuyển trên khung cũng tính vào độ trôi (vào khung êm hơn)
    OPEN_SEC = 1.0          # mở đầu: lùi rất chậm cạnh người & Mặt Trời
    OPEN_SPEED = 0.07
    END_SEC = 1.6           # kết thúc: chậm dần rồi dừng
    END_SPEED = 0.30
    RAMP_ACC = 0.40         # tỷ lệ thời gian tăng tốc / giảm tốc của mỗi chặng
    RAMP_DEC = 0.42
    LEG_POW = 0.6
    FIRST_LEG_W = 1.4       # chặng rời Mặt Trời & chặng mở toàn cảnh cuối được thêm thời gian
    LAST_LEG_W = 2.4
    SUN_C = Vector((0.0, 0.0, PLANE_Z))

    def __init__(self, duration, stops):
        self.tan_h, self.tan_v = view_tangents()
        self.T = float(duration)
        self.stops = list(stops)
        self._make_keys()
        self._sample_path()
        self._build_timing()

    # ---- các điểm khoá: (x, lệch ngang y, độ cao h, góc Mặt Trời th, điểm ngắm ty) ----
    def _make_keys(self):
        th_end = math.degrees(math.atan(self.SUN_Y_END * self.tan_v))
        K = [dict(x=CAM_START_D, y=-0.42, h=1.5, th=0.0, ty=-0.45, e0=2.0)]
        for s in self.stops:
            x, y, h, th, ty = stop_key(s)
            K.append(dict(x=x, y=y, h=h, th=th, ty=ty, e0=s['L'], d0=0.6 * s['L']))
        K.append(dict(x=CAM_END_X, y=CAM_END_Y, h=CAM_END_H, th=th_end, ty=0.0, end=True))
        self.keys = K
        self.res = []
        for j in range(len(K) - 1):     # sai số đầu mút của phép bo tròn -> bù tuyến tính
            self.res.append((K[j]['h'] - self._h_raw(j, K[j]['x']), K[j + 1]['h'] - self._h_raw(j, K[j + 1]['x'])))

    def _h_raw(self, j, x):
        a, b = self.keys[j], self.keys[j + 1]
        eps, dlt = max(x - a['x'], 0.0), max(b['x'] - x, 0.0)
        climb = a['h'] + self.CLIMB * (math.hypot(eps, a['e0']) - a['e0'])
        if b.get('end'):
            span = b['x'] - a['x']
            u = min(eps / span, 1.0)
            extra = b['h'] - (a['h'] + self.CLIMB * (math.hypot(span, a['e0']) - a['e0']))
            return climb + extra * u * u * (3.0 - 2.0 * u)
        dive = b['h'] + self.DIVE * (math.hypot(dlt, b['d0']) - b['d0'])
        q = self.SOFT
        return (climb ** -q + dive ** -q) ** (-1.0 / q)

    def _point(self, j, x):
        a, b = self.keys[j], self.keys[j + 1]
        x = min(max(x, a['x']), b['x'])
        lin = (x - a['x']) / (b['x'] - a['x'])
        s = smootherstep(math.log(x / a['x']) / math.log(b['x'] / a['x']))
        ra, rb = self.res[j]
        h = self._h_raw(j, x) + ra * (1.0 - lin) + rb * lin
        return (x, lerp(a['y'], b['y'], s), h, lerp(a['th'], b['th'], s), lerp(a['ty'], b['ty'], s))

    # ---- quãng "trôi thị giác" S dọc đường bay ----
    def _sample_path(self):
        self.tab, self.S_keys = [], [0.0]
        S, prev, prev_scr = 0.0, None, {}
        for j in range(len(self.keys) - 1):
            xa, xb = self.keys[j]['x'], self.keys[j + 1]['x']
            span = xb - xa
            near = {i: Vector((self.stops[i]['d'], 0.0, self.stops[i]['zc']))
                    for i in (j - 1, j) if 0 <= i < len(self.stops)}
            e = [span * 10.0 ** (-7.0 + 7.0 * i / 1600) for i in range(1601)]
            xs = sorted(set([xa, xb] + [xa + v for v in e if v < span] + [xb - v for v in e if v < span]))
            for x in xs:
                p = self._point(j, x)
                pose = self._pose(p)
                scr = {i: self.screen(pose, P) for i, P in near.items()}
                if prev is not None:
                    dxy = math.hypot(p[0] - prev[0], p[1] - prev[1])
                    hm = max(0.5 * (p[2] + prev[2]), 0.01)
                    dS = math.hypot(dxy / self.K_FLOW, p[2] - prev[2]) / hm
                    # hành tinh gần đó đang trong khung: tính cả quãng nó trôi trên khung
                    for i, b in scr.items():
                        a = prev_scr.get(i)
                        if a is None or a[2] <= 0.0 or b[2] <= 0.0:
                            continue
                        if min(abs(a[1]), abs(b[1])) <= 1.05 and min(abs(a[0]), abs(b[0])) <= 1.05:
                            dm = math.hypot((b[0] - a[0]) * self.tan_h / self.tan_v, b[1] - a[1])
                            dS = max(dS, self.W_PLANET * dm)
                    S += dS
                self.tab.append((S, j, x))
                prev, prev_scr = p, scr
            self.S_keys.append(S)

    def _at_S(self, S):
        tab = self.tab
        if S <= tab[0][0]:
            return self._point(tab[0][1], tab[0][2])
        if S >= tab[-1][0]:
            return self._point(tab[-1][1], tab[-1][2])
        lo, hi = 0, len(tab) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if tab[mid][0] <= S:
                lo = mid
            else:
                hi = mid
        S0, j0, x0 = tab[lo]
        S1, j1, x1 = tab[hi]
        if j0 != j1:
            return self._point(j0, x0)
        f = (S - S0) / (S1 - S0) if S1 > S0 else 0.0
        return self._point(j0, x0 + (x1 - x0) * f)

    # ---- hình học ----
    def _pose(self, p):
        return cam_pose(p)

    def screen(self, pose, P):
        return project(pose, P)

    def _dwell_speed(self, Sj, s):
        P = Vector((s['d'], 0.0, s['zc']))
        e = 1e-3
        y1 = self.screen(self._pose(self._at_S(Sj - e)), P)[1]
        y2 = self.screen(self._pose(self._at_S(Sj + e)), P)[1]
        dy = abs(y2 - y1) / (2.0 * e)
        return min(max(self.READ_SPEED / max(dy, 1e-6), 0.005), 2.0)

    # ---- nhịp thời gian: các đoạn chậm (mở đầu, mỗi hành tinh, kết) nối bằng các chặng bay ----
    def _build_timing(self):
        Sk = self.S_keys
        t_open, t_end, t_stop = self.OPEN_SEC, self.END_SEC, PLANET_DWELL_SEC
        fixed = t_open + t_end + len(self.stops) * t_stop
        if fixed > 0.55 * self.T:           # video quá ngắn: rút gọn các đoạn chậm
            k = 0.55 * self.T / fixed
            t_open, t_end, t_stop = t_open * k, t_end * k, t_stop * k
            fixed = 0.55 * self.T
        holds = [(Sk[0], Sk[0] + self.OPEN_SPEED * t_open, self.OPEN_SPEED, t_open, 'const')]
        self.dwell = []
        for i, s in enumerate(self.stops):
            v = self._dwell_speed(Sk[i + 1], s)
            self.dwell.append(v)
            holds.append((Sk[i + 1] - 0.5 * v * t_stop, Sk[i + 1] + 0.5 * v * t_stop, v, t_stop, 'const'))
        vE = self.END_SPEED
        holds.append((Sk[-1] - 0.5 * vE * t_end, Sk[-1], vE, t_end, 'stop'))
        dists = [max(holds[i + 1][0] - holds[i][1], 1e-3) for i in range(len(holds) - 1)]
        w = [dd ** self.LEG_POW for dd in dists]
        w[0] *= self.FIRST_LEG_W
        w[-1] *= self.LAST_LEG_W
        self.leg_times = [(self.T - fixed) * wi / sum(w) for wi in w]
        segs = []
        for i, hd in enumerate(holds):
            if hd[4] == 'const':
                segs.append((hd[3], (lambda u, v=hd[2]: v)))
            else:
                segs.append((hd[3], (lambda u, v=hd[2]: v * (1.0 - smootherstep(u)))))
            if i < len(dists):
                va, vb, T, dd = hd[2], holds[i + 1][2], self.leg_times[i], dists[i]
                ra, rd = self.RAMP_ACC, self.RAMP_DEC
                A = max((dd / T - 0.5 * (va + vb)) / (1.0 - 0.5 * (ra + rd)), 0.0)

                def leg(u, va=va, vb=vb, A=A, ra=ra, rd=rd):
                    if u < ra:
                        p = smootherstep(u / ra)
                    elif u > 1.0 - rd:
                        p = smootherstep((1.0 - u) / rd)
                    else:
                        p = 1.0
                    return va + (vb - va) * smootherstep(u) + A * p
                segs.append((T, leg))
        ts, Ss = [0.0], [Sk[0]]
        t, S = 0.0, Sk[0]
        for T, vf in segs:
            m = max(4, int(T * 600))
            dt = T / m
            for j in range(m):
                S += 0.5 * (vf(j / m) + vf((j + 1) / m)) * dt
                t += dt
                ts.append(t)
                Ss.append(S)
        k = (Sk[-1] - Sk[0]) / (Ss[-1] - Sk[0])
        self.ts = ts
        self.Ss = [Sk[0] + (x - Sk[0]) * k for x in Ss]

    def S_at(self, t):
        ts = self.ts
        if t <= 0.0:
            return self.Ss[0]
        if t >= ts[-1]:
            return self.Ss[-1]
        lo, hi = 0, len(ts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ts[mid] <= t:
                lo = mid
            else:
                hi = mid
        f = (t - ts[lo]) / (ts[hi] - ts[lo])
        return self.Ss[lo] * (1.0 - f) + self.Ss[hi] * f

    def state(self, t):
        """(vị trí, hướng nhìn, góc chúc) tại giây thứ t."""
        return self._pose(self._at_S(self.S_at(t)))

    def focus(self, t):
        """(khoảng lấy nét, khoảng gần nhất cần rõ): nét vào hành tinh / Mặt Trời đang thấy rõ trong khung,
        nếu không thì vào mặt đất giữa khung."""
        pose = self.state(t)
        cam, _, pitch = pose
        best = None
        cands = [(Vector((s['d'], 0.0, s['zc'])), s['R']) for s in self.stops]
        if cam.x < 25.0:
            cands.append((self.SUN_C, 0.5))
        for P, R in cands:
            sx, sy, z = self.screen(pose, P)
            if z <= 0.0 or abs(sx) > 1.05 or abs(sy) > 1.05:
                continue
            if 2.0 * R / (2.0 * z * self.tan_v) * 1920.0 < 8.0:
                continue
            dist = (P - cam).length
            if best is None or dist < best:
                best = dist
        bottom = cam.z / math.sin(min(max(pitch + math.atan(self.tan_v), 0.05), 1.5))
        if best is None:
            best = cam.z / math.sin(max(pitch, math.radians(3.0)))
        best = min(max(best, 0.05), 5000.0)
        return best, min(0.5 * best, bottom)


def build_camera(scene, stops):
    cd = bpy.data.cameras.new("Camera")
    cd.lens = FOCAL_MM
    cd.sensor_fit = 'AUTO'
    cd.sensor_width = 36.0
    cd.clip_start = 0.01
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
    path = CameraPath(DURATION_SEC, stops)
    n_frames = scene.frame_end - scene.frame_start + 1
    times = [path.T * k / max(1, n_frames - 1) for k in range(n_frames)]
    # lấy nét: làm mượt theo thang log để chuyển nét êm (như người kéo nét)
    raw = [path.focus(t) for t in times]
    rad = max(1, int(round(0.15 * FPS)))

    def smooth(vals):
        out = []
        for k in range(len(vals)):
            acc, wsum = 0.0, 0.0
            for j in range(max(0, k - 2 * rad), min(len(vals), k + 2 * rad + 1)):
                wgt = math.exp(-0.5 * ((j - k) / rad) ** 2)
                acc += wgt * math.log(vals[j])
                wsum += wgt
            out.append(math.exp(acc / wsum))
        return out
    focus = smooth([r[0] for r in raw])
    near = smooth([r[1] for r in raw])
    fl = FOCAL_MM / 1000.0
    coc = 0.08e-3                         # vòng nhoè cho phép trên cảm biến 36 mm (m)
    prev = None
    for k, t in enumerate(times):
        f = scene.frame_start + k
        pos, dvec, _ = path.state(t)
        q = dvec.to_track_quat('-Z', 'Y')
        e = q.to_euler('XYZ', prev) if prev is not None else q.to_euler('XYZ')
        prev = e
        cam.location = pos
        cam.rotation_euler = e
        s, dn = focus[k], min(near[k], 0.95 * focus[k])
        # khẩu độ đủ nhỏ để rõ từ khoảng gần nhất cần thấy tới vô cực (đặc trưng chụp cận cảnh)
        fstop = fl * fl * (s - dn) / (coc * dn * max(s - fl, 1e-4))
        cd.dof.focus_distance = s
        cd.dof.aperture_fstop = min(max(fstop, 2.8), 64.0)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
        cd.dof.keyframe_insert("aperture_fstop", frame=f)
    build_sun_glow(scene, path, n_frames)
    return cam, path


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
    sun_c = Vector((0.0, 0.0, PLANE_Z))
    ang = math.tan(math.radians(1.3))
    for k in range(n_frames):
        f = scene.frame_start + k
        pos, _, _ = path.state(path.T * k / max(1, n_frames - 1))
        to_sun = sun_c - pos
        dist = to_sun.length
        near = min(max(2.5 * pos.z, 0.12), 6.0)     # đủ gần để không bị mặt đất che khi máy quay sát đất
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
# ĐƯỜNG QUỸ ĐẠO — vòng tròn mảnh trong mặt phẳng quỹ đạo, đi qua tâm từng hành tinh
# ----------------------------------------------------------------------------
def orbit_material():
    mat = new_material("OrbitLine")
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NodeBuilder(nt)
    out = nb.node("ShaderNodeOutputMaterial")
    em = nb.node("ShaderNodeEmission")
    em.inputs['Color'].default_value = (*ORBIT_COLOR, 1.0)
    em.inputs['Strength'].default_value = ORBIT_GLOW
    # độ đậm theo góc nhìn (do Geometry Nodes tính): nhìn sát mép mặt phẳng quỹ đạo thì nét trong suốt dần
    attr = nb.node("ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name="orbit_fade")
    tr = nb.node("ShaderNodeBsdfTransparent")
    mix = nb.node("ShaderNodeMixShader")
    nb.link(attr.outputs[2], mix.inputs[0])
    nb.link(tr.outputs[0], mix.inputs[1])
    nb.link(add_haze(nb, em.outputs[0], 0.82), mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs['Surface'])
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    return mat


def orbit_ribbon_nodes(cam):
    """Geometry Nodes: mỗi cặp đỉnh của vòng tròn được đẩy ra hai bên theo phương bán kính thành một dải
    phẳng. Bề rộng dải tỷ lệ với khoảng cách tới máy quay (bù cả góc nhìn nghiêng) nên nét quỹ đạo luôn dày
    ≈ ORBIT_LINE_PX px trên khung — nhìn sát hành tinh hay từ trên cao đều mảnh và rõ như nhau;
    khi nhìn gần như song song mặt phẳng quỹ đạo, nét mờ dần (thuộc tính orbit_fade cho vật liệu)
    thay vì mảnh dưới 1 px (tránh lấm tấm chấm sáng ở đường chân trời)."""
    _, tan_v = view_tangents()
    k_half = 0.5 * ORBIT_LINE_PX * tan_v / 960.0
    s_lo = 0.03                     # dưới mức này nét trong suốt hẳn
    ng = bpy.data.node_groups.new("OrbitRibbon", 'GeometryNodeTree')
    ng.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nb = NodeBuilder(ng)
    gin = nb.node("NodeGroupInput")
    gout = nb.node("NodeGroupOutput")
    pos = nb.node("GeometryNodeInputPosition").outputs['Position']
    oi = nb.node("GeometryNodeObjectInfo")
    oi.inputs['Object'].default_value = cam
    side = nb.node("GeometryNodeInputNamedAttribute", data_type='FLOAT')
    side.inputs['Name'].default_value = "side"
    rel = nb.vec_math('SUBTRACT', pos, oi.outputs['Location'])
    dist = nb.vec_math('LENGTH', rel)
    view = nb.vec_math('NORMALIZE', rel)
    radial = nb.vec_math('NORMALIZE', nb.vec_math('MULTIPLY', pos, (1.0, 1.0, 0.0)))
    c = nb.vec_math('DOT_PRODUCT', radial, view)
    s = nb.math('SQRT', nb.math('MAXIMUM', nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', c, c)), 0.0))
    half = nb.math('DIVIDE', nb.math('MULTIPLY', dist, k_half), nb.math('MAXIMUM', s, s_lo))
    off = nb.vec_math('SCALE', radial, scale=nb.math('MULTIPLY', half, side.outputs['Attribute']))
    fade = nb.maprange(s, s_lo, ORBIT_EDGE_FADE, 0.0, 1.0, interp='SMOOTHSTEP')
    sp = nb.node("GeometryNodeSetPosition")
    nb.link(gin.outputs[0], sp.inputs['Geometry'])
    nb.link(off, sp.inputs['Offset'])
    st = nb.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT', domain='POINT')
    st.inputs['Name'].default_value = "orbit_fade"
    nb.link(sp.outputs[0], st.inputs['Geometry'])
    nb.link(fade, st.inputs['Value'])
    nb.link(st.outputs[0], gout.inputs[0])
    return ng


def build_orbits(scene, cam, stops):
    verts, faces, side = [], [], []
    for s in stops:
        r = s['d']
        n = max(4096, int(2.0 * math.pi * r / 0.5))     # đủ mịn khi máy quay ở sát hành tinh
        base = len(verts)
        for i in range(n):
            a = 2.0 * math.pi * i / n                    # đỉnh i = 0 đúng tại tâm hành tinh
            c, sn = math.cos(a), math.sin(a)
            for sd in (-1.0, 1.0):
                rr = r + sd * 1e-6
                verts.append((rr * c, rr * sn, PLANE_Z))
                side.append(sd)
        for i in range(n):
            j = (i + 1) % n
            faces.append((base + 2 * i, base + 2 * j, base + 2 * j + 1, base + 2 * i + 1))
    me = bpy.data.meshes.new("Orbits")
    me.from_pydata(verts, [], faces)
    at = me.attributes.new("side", 'FLOAT', 'POINT')
    at.data.foreach_set("value", side)
    ob = bpy.data.objects.new("Orbits", me)
    scene.collection.objects.link(ob)
    me.materials.append(orbit_material())
    mod = ob.modifiers.new("OrbitRibbon", 'NODES')
    mod.node_group = orbit_ribbon_nodes(cam)
    # chỉ máy quay nhìn thấy: không đổ bóng, không chiếu sáng cảnh
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission",
                 "visible_volume_scatter"):
        if hasattr(ob, attr):
            setattr(ob, attr, False)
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
    log("Dựng hành tinh (đúng tỷ lệ), cọc mốc, nhãn khoảng cách…")
    stops = build_markers(scene)
    log("Dựng đường bay máy quay…")
    cam, _ = build_camera(scene, stops)
    log("Dựng đường quỹ đạo…")
    build_orbits(scene, cam, stops)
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
