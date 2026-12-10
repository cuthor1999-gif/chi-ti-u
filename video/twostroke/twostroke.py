#!/usr/bin/env python3
"""Video 3D: mo phong dong co 2 ky (quet ngang, piston co go chan, van luoi ga) — dung bang bpy, render Cycles.

Video doc 9:16, 20 giay, 30 khung/giay. Khong chu, khong long tieng.
  0-3s    hook: can canh bugi, tia lua, qua cau lua (quay cham), lui nhanh lo toan bo dong co
  3-5s    dong co chay nhanh, camera luon quanh
  5-15s   mot vong quay cham: quet khi -> nen + nap cacte (luoi ga mo) -> danh lua -> sinh cong -> xa -> quet
  15-19s  tang toc, chay het ga (co ong xa nong do)
  19-20s  lao vao bugi, khop lai khung dau (video lap vong lien mach)

Truc xi lanh = Z, truc khuyu = Y, mat cat y = 0 (giu nua y > 0), camera nhin tu phia -Y.

  blender -b --factory-startup --python twostroke.py -- --out DIR [--res 1080x1920] [--spp 16] [--device auto]
  python twostroke.py --out DIR --stills 0.3,0.9,3,8,10 --res 360x640 --spp 16      (bpy tu pip: khung tinh xem thu)

Bien moi truong (tuy chon): EXPOSURE (0), KSEG = do dam khi (1.7), FIRE = do sang lua (3.6),
GLARE = hao quang (0.35, 0 = tat), SECTION = mau mat cat "r,g,b" (0.31,0.295,0.28), VSTEP = buoc khoi khi (1).
"""
import argparse
import math
import os
import sys
import time

import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

FPS, DUR = 30, 20.0
NF = int(round(FPS * DUR))
TAU = 2 * math.pi
D2R = math.pi / 180.0

# ---- kich thuoc (1 don vi ~ 40 mm)
RB, RC, LROD = 0.5, 0.5, 1.9            # ban kinh xi lanh, ban kinh tay quay, tay bien
HC, CROWN_T, SKIRT = 0.38, 0.09, 0.66   # chot piston -> dinh, do day dinh, chot -> mep vay
ZDECK, Z0H = 2.86, 2.866                # mat tren xi lanh, mat duoi dau quy lat
ZD, DOME_R = 2.62, 0.40                 # tam chom cau buong dot, ban kinh mep chom
RD = math.hypot(DOME_R, Z0H - ZD)
EO, TO = 92.0, 118.0                    # goc mo cua xa / cua quet (do, sau diem chet tren)
EC, TC = 360.0 - EO, 360.0 - TO
IGN, BURN = 348.0, 34.0                 # goc danh lua, do dai qua trinh chay
GAP_TOP, GAP_BOT = 3.038, 3.012         # khe danh lua bugi
SPARK_P = Vector((0.0, 0.0, 0.5 * (GAP_TOP + GAP_BOT)))
CAV_R, CAV_W, WEB_R = 0.84, 0.30, 0.78  # buong cacte, nua be rong, ban kinh ma khuyu
XA = (0.80, -0.255)                     # goc duong nap (tren vanh buong cacte)
IA = -15.0 * D2R
DIN = (math.cos(IA), math.sin(IA))      # huong duong nap (mat XZ)
NIN = (-math.sin(IA), math.cos(IA))
M_IN = Matrix(((DIN[0], 0, NIN[0], XA[0]), (0, 1, 0, 0), (DIN[1], 0, NIN[1], XA[1]), (0, 0, 0, 1)))
S = {}


def zpin(th):
    a = th * D2R
    return RC * math.cos(a) + math.sqrt(LROD ** 2 - (RC * math.sin(a)) ** 2)


def zcrown(th):
    return zpin(th) + HC


Z_EXH, Z_TR = zcrown(EO), zcrown(TO)    # mep tren cua xa / cua quet
Z_PB = zcrown(180.0) - 0.015            # mep duoi hai cua
Z_EXC = 0.5 * (Z_EXH + Z_PB)
H_BDC = Z0H + 0.05 - zcrown(180.0)


# ------------------------------------------------------------------ tien ich
def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smooth(a, b, x):
    y = clamp01((x - a) / (b - a))
    return y * y * (3 - 2 * y)


def lerp(a, b, x):
    return a + (b - a) * x


def mix3(a, b, x):
    return tuple(lerp(p, q, x) for p, q in zip(a, b))


def catmull(pts, n=8):
    P = [np.asarray(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.array(out)


def path_xz(ctrl, n=400):
    """duong cong muot qua cac diem (x, z), lay mau deu theo chieu dai"""
    C = catmull(ctrl, 24)
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    s = np.linspace(0.0, d[-1], n)
    P = np.stack([np.interp(s, d, C[:, 0]), np.interp(s, d, C[:, 1])], 1)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    return P, T, s / d[-1], float(d[-1])


def sock(coll, name, typ=None):
    for s in coll:
        if s.name == name and (typ is None or s.type == typ) and s.enabled:
            return s
    for s in coll:
        if s.name == name and (typ is None or s.type == typ):
            return s
    raise KeyError(name)


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ luoi
def recalc(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def auto_sharp(me, deg=32.0):
    me.shade_smooth()
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(deg)
    sh = np.array([(len(e.link_faces) != 2) or (e.calc_face_angle(0.0) > lim) for e in bm.edges], bool)
    bm.free()
    a = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", 'BOOLEAN', 'EDGE')
    a.data.foreach_set("value", sh)
    me.update()


def mk(name, verts, faces, mats, fmat=None, sharp=32.0, parent=None, fix=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts, float).tolist(), [], faces)
    for m in mats:
        me.materials.append(m)
    if fmat is not None:
        me.polygons.foreach_set("material_index", np.asarray(fmat, np.int32))
    me.update()
    if fix:
        recalc(me)
    if sharp is not None:
        auto_sharp(me, sharp)
    ob = link(bpy.data.objects.new(name, me))
    ob.parent = parent
    return ob


def _rv(axis, r, h, a):
    c, s = r * math.cos(a), r * math.sin(a)
    if axis == 'Z':
        return (c, s, h)
    if axis == 'Y':
        return (c, h, s)
    return (h, c, s)


def revolve_data(prof, axis='Z', a0=0.0, a1=TAU, seg=96, seg_mat=None, cap_mat=0, off=0):
    """xoay bien dang (r, h) quanh truc; r = 0 la diem cuc. Neu khong tron vong: them 2 mat cat (cap_mat)"""
    P = [(float(r), float(h)) for r, h in prof]
    n = len(P)
    full = (a1 - a0) >= TAU - 1e-9
    nseg = max(3, int(math.ceil(seg * (a1 - a0) / TAU)))
    nring = nseg if full else nseg + 1
    ang = [a0 + (a1 - a0) * i / nseg for i in range(nring)]
    V, ids = [], []
    for r, h in P:
        if r < 1e-9:
            ids.append([off + len(V)] * nring)
            V.append(_rv(axis, 0.0, h, 0.0))
        else:
            b = off + len(V)
            V.extend(_rv(axis, r, h, a) for a in ang)
            ids.append(list(range(b, b + nring)))
    F, FM = [], []
    for j in range(n):
        k = (j + 1) % n
        if P[j][0] < 1e-9 and P[k][0] < 1e-9:
            continue
        m = 0 if seg_mat is None else seg_mat[j]
        for i in range(nseg):
            i2 = (i + 1) % nring
            f = []
            for v in (ids[j][i], ids[k][i], ids[k][i2], ids[j][i2]):
                if v not in f:
                    f.append(v)
            F.append(f)
            FM.append(m)
    if not full:
        F.append([ids[j][0] for j in range(n)][::-1])
        F.append([ids[j][nring - 1] for j in range(n)])
        FM += [cap_mat, cap_mat]
    return V, F, FM


def revolve(name, prof, mats, axis='Z', a0=0.0, a1=TAU, seg=96, seg_mat=None, cap_mat=None, sharp=32.0,
            parent=None, M=None):
    V, F, FM = revolve_data(prof, axis, a0, a1, seg, seg_mat, len(mats) - 1 if cap_mat is None else cap_mat)
    if M is not None:
        V = [tuple(M @ Vector(v)) for v in V]
    return mk(name, V, F, mats, FM, sharp, parent)


def box(name, x0, x1, y0, y1, z0, z1, mat, M=None):
    V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    if M is not None:
        V = [tuple(M @ Vector(v)) for v in V]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mk(name, V, F, [mat], None, None)


def cyl(name, axis, r, h0, h1, mat, seg=48, c=(0.0, 0.0), M=None):
    if axis == 'Z':
        T = Matrix.Translation((c[0], c[1], 0))
    elif axis == 'Y':
        T = Matrix.Translation((c[0], 0, c[1]))
    else:
        T = Matrix.Translation((0, c[0], c[1]))
    if M is not None:
        T = M @ T
    return revolve(name, [(0, h0), (r, h0), (r, h1), (0, h1)], [mat], axis, seg=seg, sharp=None, M=T)


def prism_xz(name, poly, y0, y1, mat, M=None):
    n = len(poly)
    V = [(x, y0, z) for x, z in poly] + [(x, y1, z) for x, z in poly]
    if M is not None:
        V = [tuple(M @ Vector(v)) for v in V]
    F = [list(range(n))[::-1], list(range(n, 2 * n))]
    F += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    return mk(name, V, F, [mat], None, None)


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)


SOLVER = 'MANIFOLD' if 'MANIFOLD' in [e.identifier for e in
                                      bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items] else 'EXACT'


def boolean(target, cutters, op):
    for c in (cutters if isinstance(cutters, (list, tuple)) else [cutters]):
        md = target.modifiers.new("B", 'BOOLEAN')
        md.operation = op
        md.object = c
        md.solver = SOLVER
        try:
            md.material_mode = 'TRANSFER'
        except Exception:
            pass
        apply_mods(target)
        me = c.data
        bpy.data.objects.remove(c)
        bpy.data.meshes.remove(me)
    return target


def mat_index(me, mat):
    i = me.materials.find(mat.name)
    if i < 0:
        me.materials.append(mat)
        i = len(me.materials) - 1
    return i


def finish(ob, sec_mat, sharp=32.0):
    """sau khi cat: mat nam tren y = 0 huong -Y la mat cat; lam muot + canh sac"""
    me = ob.data
    n = len(me.polygons)
    c = np.empty(n * 3)
    nm = np.empty(n * 3)
    me.polygons.foreach_get("center", c)
    me.polygons.foreach_get("normal", nm)
    c, nm = c.reshape(-1, 3), nm.reshape(-1, 3)
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    si = mat_index(me, sec_mat)
    mi[(nm[:, 1] < -0.999) & (np.abs(c[:, 1]) < 1e-4)] = si
    me.polygons.foreach_set("material_index", mi)
    auto_sharp(me, sharp)
    return ob


def section(ob, sec_mat, sharp=32.0):
    boolean(ob, box("cut", -9, 9, -9, 0, -9, 9, sec_mat), 'DIFFERENCE')
    return finish(ob, sec_mat, sharp)


# ------------------------------------------------------------------ vat lieu
def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m, m.node_tree.nodes, m.node_tree.links


def mnode(N, L, op, a=None, b=None, va=None, vb=None, c=None, vc=None):
    n = N.new("ShaderNodeMath")
    n.operation = op
    for k, (s, v) in enumerate(((a, va), (b, vb), (c, vc))):
        if k >= len(n.inputs):
            break
        if s is not None:
            L.new(s, n.inputs[k])
        elif v is not None:
            n.inputs[k].default_value = v
    return n.outputs[0]


def pbr(name, col, metal=0.0, rough=0.4, coat=0.0, coat_rough=0.08, aniso=0.0, tangent=None, noise=0.0,
        nscale=40.0, bump=0.0, bscale=90.0):
    m, N, L = new_mat(name)
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    b.inputs["Anisotropic"].default_value = aniso
    if tangent:
        tg = N.new("ShaderNodeTangent")
        tg.direction_type = 'RADIAL'
        tg.axis = tangent
        L.new(tg.outputs["Tangent"], b.inputs["Tangent"])
    if noise > 0 or bump > 0:
        tc = N.new("ShaderNodeTexCoord")
    if noise > 0:
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = nscale
        nz.inputs["Detail"].default_value = 4.0
        L.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange")
        sock(mr.inputs, "From Min").default_value = 0.3
        sock(mr.inputs, "From Max").default_value = 0.7
        sock(mr.inputs, "To Min").default_value = max(0.03, rough - noise)
        sock(mr.inputs, "To Max").default_value = rough + noise
        L.new(nz.outputs["Fac"], sock(mr.inputs, "Value"))
        L.new(sock(mr.outputs, "Result"), b.inputs["Roughness"])
    if bump > 0:
        nb = N.new("ShaderNodeTexNoise")
        nb.inputs["Scale"].default_value = bscale
        nb.inputs["Detail"].default_value = 6.0
        L.new(tc.outputs["Object"], nb.inputs["Vector"])
        bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.004
        L.new(nb.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def pipe_mat():
    """ong xa: mau nhiet tren thep (tim-xanh gan co xa -> vang -> thep), co the phat sang do khi nong"""
    m, N, L = new_mat("pipe_heat")
    b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.2
    b.inputs["Coat Weight"].default_value = 0.3
    uv = N.new("ShaderNodeUVMap")
    sp = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs["UV"], sp.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    stops = [(0.0, (0.28, 0.22, 0.50)), (0.05, (0.17, 0.30, 0.66)), (0.12, (0.50, 0.28, 0.48)),
             (0.20, (0.82, 0.56, 0.26)), (0.30, (0.74, 0.64, 0.50)), (0.42, (0.78, 0.78, 0.80)),
             (1.0, (0.80, 0.80, 0.82))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = cr.elements.new(p)
        e.color = (*c, 1)
    L.new(sp.outputs["X"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    sock(mr.inputs, "From Min").default_value = 0.04
    sock(mr.inputs, "From Max").default_value = 0.40
    sock(mr.inputs, "To Min").default_value = 1.0
    sock(mr.inputs, "To Max").default_value = 0.0
    L.new(sp.outputs["X"], sock(mr.inputs, "Value"))
    glow = mnode(N, L, 'MULTIPLY', sock(mr.outputs, "Result"), vb=0.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.20, 0.035, 1)
    L.new(glow, b.inputs["Emission Strength"])
    return m, glow.node.inputs[1]


def pipe_in_mat():
    """mat trong ong xa: thep sam; khi chay het ga thi do ruc (manh o co xa, nhat dan ve cuoi)"""
    m, N, L = new_mat("pipe_inner")
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.035, 0.03, 0.028, 1)
    b.inputs["Metallic"].default_value = 0.4
    b.inputs["Roughness"].default_value = 0.65
    uv = N.new("ShaderNodeUVMap")
    sp = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs["UV"], sp.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    sock(mr.inputs, "From Min").default_value = 0.0
    sock(mr.inputs, "From Max").default_value = 1.0
    sock(mr.inputs, "To Min").default_value = 1.0
    sock(mr.inputs, "To Max").default_value = 0.0
    L.new(sp.outputs["X"], sock(mr.inputs, "Value"))
    fall = mnode(N, L, 'POWER', sock(mr.outputs, "Result"), vb=3.0)
    glow = mnode(N, L, 'MULTIPLY', fall, vb=0.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.13, 0.02, 1)
    L.new(glow, b.inputs["Emission Strength"])
    return m, glow.node.inputs[1]


def gas_seg_mat():
    """khi trong ong/duong dan: mau = Object Color, cuong do = Object Alpha (dat theo tung khung)"""
    m, N, L = new_mat("gas_seg")
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    oi = N.new("ShaderNodeObjectInfo")
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise")
    nz.noise_dimensions = '4D'
    nz.inputs["Scale"].default_value = 5.5
    nz.inputs["Detail"].default_value = 3.0
    nz.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    wm = N.new("ShaderNodeMapRange")
    wm.interpolation_type = 'SMOOTHSTEP'
    L.new(nz.outputs["Fac"], sock(wm.inputs, "Value"))
    sock(wm.inputs, "From Min").default_value = 0.32
    sock(wm.inputs, "From Max").default_value = 0.72
    f = mnode(N, L, 'MULTIPLY_ADD', sock(wm.outputs, "Result"), vb=1.7, vc=0.10)
    k = mnode(N, L, 'MULTIPLY', mnode(N, L, 'MULTIPLY', f, oi.outputs["Alpha"]), vb=1.0)
    em = N.new("ShaderNodeEmission")
    L.new(oi.outputs["Color"], em.inputs["Color"])
    L.new(k, em.inputs["Strength"])
    lp = N.new("ShaderNodeLightPath")
    msk = mnode(N, L, 'MINIMUM', mnode(N, L, 'ADD', lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"]), vb=1.0)
    mx = N.new("ShaderNodeMixShader")
    L.new(msk, mx.inputs[0])
    L.new(em.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Volume"])
    return m, nz.inputs["W"], k.node.inputs[1]


def cyl_gas_mat():
    """khi trong xi lanh: hoa khi moi (xanh) / khi chay (lua) / khi da chay; mat lua lan tu bugi, mat quet tu cua quet"""
    m, N, L = new_mat("gas_cyl")
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    P = {}

    def val(name, v):
        n = N.new("ShaderNodeValue")
        n.outputs[0].default_value = v
        P[name] = n.outputs[0]
        return n.outputs[0]

    def rgb(name, c):
        n = N.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*c, 1)
        P[name] = n.outputs[0]
        return n.outputs[0]

    zmid, front, R = val("zmid", 2.3), val("front", 9.0), val("R", -1.0)
    k_fresh, k_burnt, k_fire, k_front = val("k_fresh", 0.5), val("k_burnt", 0.4), val("k_fire", 0), val("k_front", 0)
    c_fresh, c_burnt, c_fire = rgb("c_fresh", (0.1, 0.5, 1)), rgb("c_burnt", (0.6, 0.15, 0.05)), rgb("c_fire", (1, .5, .1))
    tc = N.new("ShaderNodeTexCoord")
    pos = tc.outputs["Object"]
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, sep.inputs[0])

    def noise(scale, detail):
        n = N.new("ShaderNodeTexNoise")
        n.noise_dimensions = '4D'
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.58
        L.new(pos, n.inputs["Vector"])
        S.setdefault('W_socks', []).append(n.inputs["W"])
        return n.outputs["Fac"]

    n1, n2, n3, n4 = noise(2.6, 2.0), noise(4.5, 2.5), noise(7.0, 4.0), noise(17.0, 2.0)
    # toa do vong quet: goc quanh tam (0, zmid), tang tu cua quet (+X, duoi) -> len -> qua dinh -> xuong cua xa
    psi = mnode(N, L, 'ARCTAN2', mnode(N, L, 'SUBTRACT', sep.outputs["Z"], zmid), sep.outputs["X"])
    wrapv = mnode(N, L, 'LESS_THAN', psi, vb=-1.35)
    psi_u = mnode(N, L, 'MULTIPLY_ADD', wrapv, vb=TAU, c=psi)
    v = mnode(N, L, 'MULTIPLY_ADD', mnode(N, L, 'SUBTRACT', n1, vb=0.5), vb=1.6, c=psi_u)
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    L.new(v, sock(mr.inputs, "Value"))
    L.new(mnode(N, L, 'SUBTRACT', front, vb=0.45), sock(mr.inputs, "From Min"))
    L.new(mnode(N, L, 'ADD', front, vb=0.45), sock(mr.inputs, "From Max"))
    sock(mr.inputs, "To Min").default_value = 1.0
    sock(mr.inputs, "To Max").default_value = 0.0
    f_fresh = sock(mr.outputs, "Result")
    # qua cau lua
    vd = N.new("ShaderNodeVectorMath")
    vd.operation = 'DISTANCE'
    L.new(pos, vd.inputs[0])
    vd.inputs[1].default_value = tuple(SPARK_P)
    dd0 = mnode(N, L, 'MULTIPLY_ADD', mnode(N, L, 'SUBTRACT', n2, vb=0.5), vb=0.22, c=sock(vd.outputs, "Value"))
    dd = mnode(N, L, 'MULTIPLY_ADD', mnode(N, L, 'SUBTRACT', n4, vb=0.5), vb=0.08, c=dd0)
    mf = N.new("ShaderNodeMapRange")
    mf.interpolation_type = 'SMOOTHSTEP'
    L.new(dd, sock(mf.inputs, "Value"))
    L.new(mnode(N, L, 'SUBTRACT', R, vb=0.05), sock(mf.inputs, "From Min"))
    L.new(mnode(N, L, 'ADD', R, vb=0.05), sock(mf.inputs, "From Max"))
    sock(mf.inputs, "To Min").default_value = 1.0
    sock(mf.inputs, "To Max").default_value = 0.0
    fire = sock(mf.outputs, "Result")
    tt = mnode(N, L, 'DIVIDE', mnode(N, L, 'SUBTRACT', dd, R), vb=0.03)
    shell = mnode(N, L, 'EXPONENT', mnode(N, L, 'MULTIPLY', mnode(N, L, 'MULTIPLY', tt, tt), vb=-1.0))
    nm = N.new("ShaderNodeMapRange")
    nm.interpolation_type = 'SMOOTHSTEP'
    L.new(n3, sock(nm.inputs, "Value"))
    sock(nm.inputs, "From Min").default_value = 0.30
    sock(nm.inputs, "From Max").default_value = 0.74
    nf = mnode(N, L, 'MULTIPLY_ADD', sock(nm.outputs, "Result"), vb=1.8, vc=0.18)
    # mau khi = tron(khi da chay, hoa khi moi)
    cm = N.new("ShaderNodeMix")
    cm.data_type = 'RGBA'
    L.new(f_fresh, sock(cm.inputs, "Factor", 'VALUE'))
    L.new(c_burnt, sock(cm.inputs, "A", 'RGBA'))
    L.new(c_fresh, sock(cm.inputs, "B", 'RGBA'))
    km = N.new("ShaderNodeMix")
    km.data_type = 'FLOAT'
    L.new(f_fresh, sock(km.inputs, "Factor", 'VALUE'))
    L.new(k_burnt, sock(km.inputs, "A", 'VALUE'))
    L.new(k_fresh, sock(km.inputs, "B", 'VALUE'))
    e1 = N.new("ShaderNodeEmission")
    L.new(sock(cm.outputs, "Result", 'RGBA'), e1.inputs["Color"])
    L.new(mnode(N, L, 'MULTIPLY', sock(km.outputs, "Result", 'VALUE'), nf), e1.inputs["Strength"])
    e2 = N.new("ShaderNodeEmission")
    L.new(c_fire, e2.inputs["Color"])
    nf15 = mnode(N, L, 'MULTIPLY_ADD', mnode(N, L, 'POWER', nf, vb=1.5), vb=0.8, vc=0.1)
    L.new(mnode(N, L, 'MULTIPLY', k_fire, nf15), e2.inputs["Strength"])
    e3 = N.new("ShaderNodeEmission")
    e3.inputs["Color"].default_value = (1.0, 0.66, 0.26, 1)
    L.new(mnode(N, L, 'MULTIPLY', mnode(N, L, 'MULTIPLY', k_front, shell), mnode(N, L, 'MULTIPLY_ADD', nf, vb=1.2, vc=0.1)),
          e3.inputs["Strength"])
    mx = N.new("ShaderNodeMixShader")
    L.new(fire, mx.inputs[0])
    L.new(e1.outputs[0], mx.inputs[1])
    L.new(e2.outputs[0], mx.inputs[2])
    add = N.new("ShaderNodeAddShader")
    L.new(mx.outputs[0], add.inputs[0])
    L.new(e3.outputs[0], add.inputs[1])
    lp = N.new("ShaderNodeLightPath")
    msk = mnode(N, L, 'MINIMUM', mnode(N, L, 'ADD', lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"]), vb=1.0)
    mo = N.new("ShaderNodeMixShader")
    L.new(msk, mo.inputs[0])
    L.new(add.outputs[0], mo.inputs[2])
    L.new(mo.outputs[0], out.inputs["Volume"])
    return m, P


def streak_mat():
    m, N, L = new_mat("streak")
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    oi = N.new("ShaderNodeObjectInfo")
    em = N.new("ShaderNodeEmission")
    L.new(oi.outputs["Color"], em.inputs["Color"])
    tc = N.new("ShaderNodeTexCoord")
    sp = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sp.inputs[0])
    g = mnode(N, L, 'POWER', sp.outputs["X"], vb=1.6)
    k = mnode(N, L, 'MULTIPLY', mnode(N, L, 'MULTIPLY', g, oi.outputs["Alpha"]), vb=8.0)
    L.new(k, em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    L.new(em.outputs[0], add.inputs[0])
    L.new(tr.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'
    return m, k.node.inputs[1]


def spark_mat():
    m, N, L = new_mat("spark")
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.62, 0.74, 1.0, 1)
    em.inputs["Strength"].default_value = 0.0
    L.new(em.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'
    return m, em.inputs["Strength"]


def build_materials():
    M = {}
    M['paint'] = pbr("paint_black", (0.016, 0.017, 0.019), 0.0, 0.42, coat=0.55, coat_rough=0.22, noise=0.08,
                     nscale=90)
    M['fin'] = pbr("fin_machined", (0.93, 0.93, 0.95), 1.0, 0.16, aniso=0.6, tangent='Z')
    M['bore'] = pbr("bore_chrome", (0.88, 0.89, 0.90), 1.0, 0.11, aniso=0.3, tangent='Z')
    M["cast"] = pbr("cast_inner", (0.50, 0.50, 0.52), 0.9, 0.52, bump=0.12, bscale=60)
    M['case'] = pbr("case_alu", (0.64, 0.65, 0.67), 1.0, 0.34, noise=0.08, bump=0.06, bscale=140)
    M['deck'] = pbr("machined", (0.86, 0.86, 0.88), 1.0, 0.2)
    sec = [float(v) for v in os.environ.get("SECTION", "0.31,0.295,0.28").split(",")]
    M['section'] = pbr("section", tuple(sec), 0.0, 0.36, coat=0.25, noise=0.06, nscale=160)
    M['section_mv'] = pbr("section_moving", tuple(min(1.0, c * 1.18) for c in sec), 0.0, 0.3, coat=0.4)
    M['chamber'] = pbr("chamber", (0.32, 0.30, 0.28), 0.85, 0.36, bump=0.1)
    M['piston'] = pbr("piston_alu", (0.83, 0.83, 0.84), 1.0, 0.26, aniso=0.4, tangent='Z')
    M['crown'] = pbr("piston_crown", (0.11, 0.10, 0.09), 0.5, 0.45, noise=0.1)
    M['ring'] = pbr("ring", (0.22, 0.22, 0.24), 1.0, 0.3)
    M['steel'] = pbr("steel_polished", (0.90, 0.90, 0.91), 1.0, 0.1)
    M['steel_satin'] = pbr("steel_satin", (0.66, 0.66, 0.68), 1.0, 0.32, noise=0.08)
    M['crank'] = pbr("crank_turned", (0.60, 0.61, 0.63), 1.0, 0.30, aniso=0.55, tangent='Y')
    M['pipe'], S['pipe_glow'] = pipe_mat()
    M['pipe_in'], S['pipe_in_glow'] = pipe_in_mat()
    M['carb'] = pbr("carb_alu", (0.78, 0.79, 0.80), 1.0, 0.24)
    M['rubber'] = pbr("rubber", (0.02, 0.02, 0.022), 0.0, 0.6)
    M['ceramic'] = pbr("ceramic", (0.93, 0.92, 0.89), 0.0, 0.16, coat=0.6)
    M['nickel'] = pbr("nickel", (0.72, 0.72, 0.70), 1.0, 0.22)
    M['copper'] = pbr("copper", (0.95, 0.58, 0.38), 1.0, 0.25)
    M['petal'] = pbr("reed_petal", (0.015, 0.015, 0.018), 0.0, 0.22, coat=1.0, coat_rough=0.05)
    M['fuel'] = pbr("fuel", (0.85, 0.42, 0.05), 0.0, 0.05, coat=0.8)
    M['gas'], S['seg_W'], S['seg_K'] = gas_seg_mat()
    M['gas_cyl'], S['cylP'] = cyl_gas_mat()
    M['streak'], S['streak_K'] = streak_mat()
    M['spark'], S['spark_k'] = spark_mat()
    return M


# ------------------------------------------------------------------ chi tiet dong co
def fin_pts(zc, tr, tt, rc, rt, nr=4):
    h = tt / 2
    pts = [(rc, zc - tr / 2), (rt - h, zc - h)]
    for k in range(1, nr):
        a = -math.pi / 2 + math.pi * k / nr
        pts.append((rt - h + h * math.cos(a), zc + h * math.sin(a)))
    return pts + [(rt - h, zc + h), (rc, zc + tr / 2)]


FIN_SM = lambda P, F: [P, F, F, F, F, P, P]      # noqa: E731  vat lieu tung doan cua mot canh tan nhiet


def build_cylinder(M):
    P, F, B, D = 0, 1, 2, 3
    pts = [(RB, 0.90), (0.86, 0.90), (0.86, 0.98), (0.66, 0.98)]
    sm = [P, D, P, P]
    nf = 13
    for i in range(nf):
        pts += fin_pts(1.08 + 0.135 * i, 0.062, 0.036, 0.66, 0.93 + 0.07 * i / (nf - 1))
        sm += FIN_SM(P, F)
    pts += [(0.66, 2.78), (0.80, 2.78), (0.80, ZDECK), (RB, ZDECK)]
    sm += [P, D, D, B]
    ob = revolve("cylinder", pts, [M['paint'], M['fin'], M['bore'], M['deck']], 'Z', seg=128, seg_mat=sm,
                 sharp=None)
    boolean(ob, [box("bulge", 0.44, 0.86, -0.40, 0.40, 0.90, 2.07, M['paint']),
                 box("exboss", -1.08, -0.45, -0.40, 0.40, Z_EXC - 0.32, Z_EXC + 0.32, M['paint']),
                 box("exflange", -1.14, -1.06, -0.44, 0.44, Z_EXC - 0.36, Z_EXC + 0.36, M['deck'])], 'UNION')
    boolean(ob, [box("exw", -0.70, -0.30, -0.30, 0.30, Z_PB, Z_EXH, M['cast']),
                 cyl("exd", 'X', 0.20, -1.30, -0.62, M['cast'], 40, (0.0, Z_EXC)),
                 box("trc", 0.575, 0.745, -0.30, 0.30, 0.80, Z_TR, M['cast']),
                 box("trw", 0.30, 0.60, -0.30, 0.30, Z_PB, Z_TR, M['cast'])], 'DIFFERENCE')
    return section(ob, M['section'])


def build_head(M):
    P, F, C, D = 0, 1, 2, 3
    pts = [(0.125, 3.46), (0.24, 3.46), (0.24, 3.30), (0.60, 3.30)]
    sm = [D, P, P, P]
    for zc, rt in ((3.23, 0.88), (3.115, 0.93), (3.00, 0.97)):
        pts += fin_pts(zc, 0.062, 0.036, 0.60, rt)[::-1]
        sm += FIN_SM(P, F)
    pts += [(0.60, 2.92), (0.80, 2.92), (0.80, Z0H), (DOME_R, Z0H)]
    sm += [P, D, C, C]
    for k in range(1, 13):
        r = DOME_R + (0.125 - DOME_R) * k / 12
        pts.append((r, ZD + math.sqrt(RD ** 2 - r ** 2)))
        sm.append(C)
    ob = revolve("head", pts, [M['paint'], M['fin'], M['chamber'], M['deck']], 'Z', seg=128, seg_mat=sm, sharp=None)
    tr = box("trench", 0.06, 0.40, -0.6, 0.6, 2.80, 2.96, M['chamber'])
    boolean(tr, cyl("trc", 'Z', 0.497, 2.79, 2.97, M['chamber'], 96), 'INTERSECT')
    boolean(ob, tr, 'DIFFERENCE')
    section(ob, M['section'])
    gk = revolve("gasket", [(RB, ZDECK), (0.80, ZDECK), (0.80, Z0H), (RB, Z0H)], [M['copper'], M['section']], 'Z',
                 0.0, math.pi, 128)
    return ob, gk


DEF_PROF = [(-0.17, 0.0), (-0.12, 0.008), (-0.06, 0.025), (0.0, 0.05), (0.06, 0.08), (0.12, 0.11), (0.18, 0.13),
            (0.24, 0.14), (0.305, 0.14), (0.326, 0.137), (0.335, 0.125)]
DEF_X = np.array([p[0] for p in DEF_PROF] + [0.3351])
DEF_H = np.array([p[1] for p in DEF_PROF] + [0.0])


def build_piston(M):
    A, C, I = 0, 1, 2
    pts = [(0.0, HC), (0.47, HC), (0.497, HC - 0.025),
           (0.497, HC - 0.055), (0.458, HC - 0.055), (0.458, HC - 0.083), (0.497, HC - 0.083),
           (0.497, HC - 0.135), (0.458, HC - 0.135), (0.458, HC - 0.163), (0.497, HC - 0.163),
           (0.497, -SKIRT), (0.452, -SKIRT), (0.452, HC - 0.30), (0.40, HC - CROWN_T - 0.02),
           (0.30, HC - CROWN_T), (0.0, HC - CROWN_T)]
    sm = [C, A, A, A, A, A, A, A, A, A, A, A, I, I, I, I, I]
    ob = revolve("piston", pts, [M['piston'], M['crown'], M['cast']], 'Z', seg=96, seg_mat=sm, sharp=None)
    poly = [(-0.17, HC - 0.02), (0.335, HC - 0.02)] + [(x, HC + h) for x, h in DEF_PROF[::-1]]
    dfl = prism_xz("deflector", poly, -0.6, 0.6, M['crown'])
    boolean(dfl, cyl("dc", 'Z', 0.47, HC - 0.05, HC + 0.2, M['crown'], 96), 'INTERSECT')
    boolean(ob, [dfl, cyl("boss1", 'Y', 0.115, 0.13, 0.47, M['cast'], 40),
                 cyl("boss2", 'Y', 0.115, -0.47, -0.13, M['cast'], 40)], 'UNION')
    boolean(ob, cyl("pinhole", 'Y', 0.075, -0.6, 0.6, M['piston'], 40), 'DIFFERENCE')
    section(ob, M['section_mv'])
    for k, z0 in enumerate((HC - 0.0545, HC - 0.1345)):
        revolve(f"ring{k}", [(0.4595, z0), (0.4985, z0), (0.4985, z0 - 0.028), (0.4595, z0 - 0.028)],
                [M['ring'], M['section_mv']], 'Z', 0.0, math.pi, 96, parent=ob)
    revolve("wristpin", [(0.045, 0.0), (0.075, 0.0), (0.075, 0.44), (0.045, 0.44)], [M['steel'], M['section_mv']],
            'Y', seg=48, seg_mat=[1, 0, 0, 0], parent=ob)
    return ob


def build_conrod(M):
    y0, y1 = 0.004, 0.079
    ob = prism_xz("conrod", [(-0.10, 0.15), (0.10, 0.15), (0.068, LROD - 0.10), (-0.068, LROD - 0.10)], y0, y1,
                  M['steel'])
    boolean(ob, [cyl("be", 'Y', 0.25, y0, y1, M['steel'], 64), cyl("se", 'Y', 0.13, y0, y1, M['steel'], 48,
                                                                  (0.0, LROD))], 'UNION')
    boolean(ob, [cyl("bb", 'Y', 0.17, -0.1, 0.2, M['steel'], 64),
                 cyl("sb", 'Y', 0.075, -0.1, 0.2, M['steel'], 48, (0.0, LROD)),
                 prism_xz("pocket", [(-0.062, 0.33), (0.062, 0.33), (0.036, LROD - 0.24), (-0.036, LROD - 0.24)],
                          -0.1, y0 + 0.022, M['steel_satin'])], 'DIFFERENCE')
    auto_sharp(ob.data)
    # bac dan kim o dau to
    V, Fc, FM = [], [], []
    for i in range(14):
        a = TAU * i / 14
        d = revolve_data([(0, 0.006), (0.018, 0.006), (0.018, 0.072), (0, 0.072)], 'Y', seg=12, off=len(V))
        cx, cz = 0.15 * math.cos(a), 0.15 * math.sin(a)
        V += [(x + cx, y, z + cz) for x, y, z in d[0]]
        Fc += d[1]
        FM += d[2]
    needles = mk("needles", V, Fc, [M['steel']], FM)
    return ob, needles


def build_crank(M):
    pts = [(0.0, 0.10), (0.765, 0.10), (0.78, 0.115), (0.78, 0.245), (0.765, 0.26), (0.22, 0.26), (0.22, 0.30),
           (0.15, 0.30), (0.15, 0.95), (0.0, 0.95)]
    ob = revolve("crank", pts, [M['crank'], M['steel']], 'Y', seg=128, seg_mat=[0, 0, 0, 0, 1, 1, 1, 1, 1, 1],
                 sharp=None)
    holes = []
    for sgn in (-1, 1):
        a = sgn * 50 * D2R
        holes.append(cyl(f"bal{sgn}", 'Y', 0.11, 0.0, 0.15, M['steel_satin'], 48,
                         (0.47 * math.sin(a), 0.47 * math.cos(a))))
    boolean(ob, holes, 'DIFFERENCE')
    auto_sharp(ob.data)
    revolve("crankpin", [(0.045, 0.0), (0.13, 0.0), (0.13, 0.115), (0.045, 0.115)], [M['steel'], M['section_mv']],
            'Y', seg=48, seg_mat=[1, 0, 0, 0], parent=ob, M=Matrix.Translation((0, 0, RC)))
    return ob


def build_crankcase(M):
    ob = revolve("crankcase", [(0.0, -0.46), (0.93, -0.46), (0.98, -0.41), (0.98, 0.41), (0.93, 0.46), (0.0, 0.46)],
                 [M['case']], 'Y', seg=128, sharp=None)
    parts = [revolve("pad", [(0.0, 0.45), (0.86, 0.45), (0.86, 0.894), (0.0, 0.894)], [M['case']], 'Z', seg=128,
                     sharp=None),
             cyl("bosses", 'Y', 0.30, -0.62, 0.62, M['case'], 64),
             revolve("intube", [(0, -0.15), (0.29, -0.15), (0.29, 0.22), (0.36, 0.22), (0.36, 0.26), (0, 0.26)],
                     [M['case']], 'X', seg=64, sharp=None, M=M_IN)]
    boolean(ob, parts, 'UNION')
    boolean(ob, box("trim", -3, 3, -3, 3, 0.894, 3, M['deck']), 'DIFFERENCE')
    boolean(ob, [cyl("cav", 'Y', CAV_R, -CAV_W, CAV_W, M['cast'], 128),
                 cyl("well", 'Z', RB, 0.30, 1.2, M['cast'], 96),
                 cyl("shaft", 'Y', 0.16, -1.0, 1.0, M['cast'], 48),
                 cyl("inbore", 'X', 0.225, -0.6, 0.30, M['cast'], 64, M=M_IN),
                 box("trl", 0.575, 0.745, -0.30, 0.30, 0.40, 1.0, M['cast'])], 'DIFFERENCE')
    return section(ob, M['section'])


def build_reed(M):
    """hop van luoi ga (dang mai nha, dinh huong vao cacte) + 2 la van"""
    ap, ba, hv = 0.04, 0.26, 0.20
    e = Vector((ba - ap, 0, hv)).normalized()
    t = 0.022
    parts = []
    for sg in (1, -1):
        nout = Vector((-e.z, 0, e.x)) if sg > 0 else Vector((-e.z, 0, -e.x))
        a0, b0 = Vector((ap, 0, 0)), Vector((ba, 0, sg * hv))
        q = [a0, b0, b0 - nout * t, a0 - nout * t]
        parts.append(prism_xz(f"seat{sg}", [(p.x, p.z) for p in q], -0.21, 0.21, M['rubber']))
    cage = parts[0]
    boolean(cage, parts[1:] + [prism_xz("side", [(ap, 0), (ba, hv), (ba, -hv)], 0.185, 0.21, M['rubber']),
                               box("rflange", ba, ba + 0.04, -0.36, 0.36, -0.36, 0.36, M['deck'])], 'UNION')
    win = []
    for sg in (1, -1):
        nout = Vector((-e.z, 0, e.x)) if sg > 0 else Vector((-e.z, 0, -e.x))
        p0 = Vector((ap, 0, 0)).lerp(Vector((ba, 0, sg * hv)), 0.16)
        p1 = Vector((ap, 0, 0)).lerp(Vector((ba, 0, sg * hv)), 0.86)
        q = [p0 + nout * 0.05, p1 + nout * 0.05, p1 - nout * 0.06, p0 - nout * 0.06]
        win.append(prism_xz(f"win{sg}", [(p.x, p.z) for p in q], -0.17, 0.17, M['rubber']))
    win.append(box("throat", ba - 0.01, ba + 0.06, -0.185, 0.185, -0.195, 0.195, M['rubber']))
    boolean(cage, win, 'DIFFERENCE')
    cage.data.transform(M_IN)
    section(cage, M['section'])
    petals = []
    for sg in (1, -1):
        b0 = Vector((ba, 0, sg * hv))
        d = (Vector((ap, 0, 0)) - b0).normalized()
        nout = Vector((-d.z, 0, d.x)) * (-1 if sg > 0 else 1)
        L = 0.29
        q = [Vector((0, 0, 0)), d * L, d * L + nout * 0.008, nout * 0.008]
        pe = prism_xz(f"petal{sg}", [(p.x, p.z) for p in q], 0.0, 0.19, M['petal'])
        hinge = M_IN @ b0
        R3 = M_IN.to_3x3()
        pe.data.transform(R3.to_4x4())
        pe.location = hinge
        pe.rotation_mode = 'XYZ'
        petals.append((pe, sg))
        finish(pe, M['section'])
    return cage, petals


def build_carb(M):
    half = dict(a0=-math.pi / 2, a1=math.pi / 2)
    revolve("boot", [(0.21, 0.30), (0.27, 0.30), (0.27, 0.33), (0.29, 0.35), (0.27, 0.37), (0.29, 0.39),
                     (0.27, 0.41), (0.27, 0.42), (0.21, 0.42)], [M['rubber'], M['section']], 'X', seg=64, M=M_IN,
            **half)
    revolve("carb", [(0.20, 0.42), (0.24, 0.42), (0.24, 0.46), (0.22, 0.46), (0.22, 0.78), (0.24, 0.78),
                     (0.24, 0.82), (0.18, 0.82), (0.16, 0.74), (0.128, 0.62), (0.16, 0.52), (0.198, 0.44)],
            [M['carb'], M['section']], 'X', seg=64, M=M_IN, **half)
    revolve("bell", [(0.18, 0.82), (0.21, 0.88), (0.25, 0.93), (0.29, 0.955), (0.315, 0.96), (0.325, 0.945),
                     (0.30, 0.93), (0.26, 0.90), (0.235, 0.85), (0.22, 0.82)], [M['carb'], M['section']], 'X',
            seg=64, M=M_IN, **half)
    ct = Vector((XA[0] + 0.62 * DIN[0], 0, XA[1] + 0.62 * DIN[1]))
    T = Matrix.Translation(ct)
    revolve("tower", [(0.105, 0.18), (0.15, 0.18), (0.15, 0.40), (0.165, 0.40), (0.165, 0.47), (0.0, 0.47),
                      (0.0, 0.44), (0.105, 0.44)], [M['carb'], M['section']], 'Z', 0.0, math.pi, 64, M=T)
    slide = revolve("slide", [(0.0, 0.135), (0.098, 0.135), (0.098, 0.40), (0.0, 0.40)],
                    [M['steel_satin'], M['section_mv']], 'Z', 0.0, math.pi, 48, M=T)
    revolve("bowl", [(0.0, -0.42), (0.16, -0.42), (0.16, -0.17), (0.14, -0.17), (0.14, -0.40), (0.0, -0.40)],
            [M['carb'], M['section']], 'Z', 0.0, math.pi, 64, M=T)
    revolve("fuel", [(0.0, -0.40), (0.139, -0.40), (0.139, -0.28), (0.0, -0.28)], [M['fuel'], M['fuel']], 'Z',
            0.0, math.pi, 48, M=T)
    revolve("jet", [(0.0, -0.34), (0.014, -0.34), (0.014, -0.12), (0.0, -0.12)], [M['deck'], M['section']], 'Z',
            0.0, math.pi, 16, M=T)
    return slide


def build_plug(M):
    th = []
    z = 3.085
    while z < 3.44:
        th += [(0.125, z), (0.125, z + 0.008), (0.117, z + 0.016), (0.117, z + 0.022)]
        z += 0.03
    shell = [(0.075, 3.073), (0.12, 3.073)] + th + [(0.125, 3.46), (0.125, 3.47), (0.08, 3.47)]
    revolve("plug_shell", shell, [M['nickel']], 'Z', seg=64)
    revolve("plug_gasket", [(0.125, 3.46), (0.175, 3.46), (0.175, 3.482), (0.125, 3.482)], [M['copper']], 'Z', seg=64)
    revolve("plug_hex", [(0.08, 3.482), (0.205, 3.482), (0.205, 3.62), (0.19, 3.635), (0.08, 3.635)], [M['nickel']],
            'Z', a0=math.pi / 6, a1=math.pi / 6 + TAU, seg=6, sharp=25.0)
    revolve("plug_crimp", [(0.08, 3.635), (0.16, 3.635), (0.14, 3.68), (0.10, 3.70), (0.08, 3.70)], [M['nickel']],
            'Z', seg=64)
    ins = [(0.0, 3.058), (0.032, 3.058), (0.05, 3.10), (0.07, 3.20), (0.075, 3.48), (0.09, 3.70), (0.095, 3.715)]
    z = 3.73
    while z < 3.97:
        ins += [(0.095, z), (0.102, z + 0.012), (0.102, z + 0.025), (0.095, z + 0.037)]
        z += 0.05
    ins += [(0.092, 4.0), (0.07, 4.035), (0.04, 4.05), (0.0, 4.05)]
    revolve("plug_insulator", ins, [M['ceramic']], 'Z', seg=64, sharp=40.0)
    revolve("plug_center", [(0.0, GAP_TOP), (0.02, GAP_TOP), (0.02, 3.065), (0.0, 3.065)], [M['nickel']], 'Z', seg=32)
    revolve("plug_term", [(0.0, 4.04), (0.035, 4.04), (0.035, 4.10), (0.055, 4.10), (0.06, 4.115), (0.06, 4.17),
                          (0.05, 4.18), (0.0, 4.18)], [M['nickel']], 'Z', seg=48)
    box("ground_v", 0.086, 0.112, -0.016, 0.016, GAP_BOT - 0.022, 3.08, M['nickel'])
    box("ground_h", -0.022, 0.112, -0.016, 0.016, GAP_BOT - 0.022, GAP_BOT, M['nickel'])


PIPE_CTRL = [(-1.14, Z_EXC), (-1.30, Z_EXC - 0.01), (-1.47, Z_EXC - 0.12), (-1.58, 1.62), (-1.63, 1.25),
             (-1.64, 0.75), (-1.61, 0.2), (-1.52, -0.35), (-1.36, -0.85), (-1.08, -1.28), (-0.68, -1.58),
             (-0.15, -1.75), (0.40, -1.76), (0.88, -1.66), (1.22, -1.54), (1.62, -1.40)]
PIPE_RS = ([0.0, 0.10, 0.16, 0.50, 0.66, 0.80, 0.84, 1.0], [0.175, 0.18, 0.19, 0.36, 0.37, 0.11, 0.08, 0.075])


def pipe_r(s):
    return np.interp(s, *PIPE_RS)


def build_pipe(M):
    """ong xa buong gian no: ong nua (y >= 0) quet doc duong cong, thanh day 0.025"""
    P, T, s, Ltot = path_xz(PIPE_CTRL, 260)
    S['pipe'] = (P, T, s, Ltot)
    nphi, wt = 24, 0.025
    n = len(P)
    phi = np.linspace(0.0, math.pi, nphi + 1)
    V, U = [], []
    for i in range(n):
        c = np.array([P[i, 0], 0.0, P[i, 1]])
        Nn = np.array([-T[i, 1], 0.0, T[i, 0]])
        r = pipe_r(s[i])
        for rr in (r, r + wt):
            for p in phi:
                V.append(c + rr * (math.cos(p) * Nn + np.array([0, math.sin(p), 0])))
                U.append((s[i], p / math.pi))
    m = nphi + 1

    def vid(i, w, k):
        return (i * 2 + w) * m + k

    F, FM, FU = [], [], []
    for i in range(n - 1):
        for k in range(nphi):
            F.append([vid(i, 1, k), vid(i + 1, 1, k), vid(i + 1, 1, k + 1), vid(i, 1, k + 1)])
            FM.append(0)
            F.append([vid(i, 0, k), vid(i, 0, k + 1), vid(i + 1, 0, k + 1), vid(i + 1, 0, k)])
            FM.append(1)
        for k in (0, nphi):
            F.append([vid(i, 0, k), vid(i + 1, 0, k), vid(i + 1, 1, k), vid(i, 1, k)])
            FM.append(2)
    for i in (0, n - 1):
        for k in range(nphi):
            F.append([vid(i, 0, k), vid(i, 0, k + 1), vid(i, 1, k + 1), vid(i, 1, k)])
            FM.append(1)
    ob = mk("pipe", V, F, [M['pipe'], M['pipe_in'], M['section']], FM, 40.0)
    me = ob.data
    uvl = me.uv_layers.new(name="UVMap")
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", lv)
    UV = np.asarray(U, float)
    uvl.data.foreach_set("uv", UV[lv].ravel())
    # mat bich dau ong
    revolve("pipe_flange", [(0.19, -1.20), (0.30, -1.20), (0.30, -1.145), (0.19, -1.145)], [M['deck'], M['section']],
            'X', -math.pi / 2, math.pi / 2, 64, M=Matrix.Translation((0, 0, Z_EXC)))
    return ob


def build_engine(M):
    S['cylinder'] = build_cylinder(M)
    S['head'], _ = build_head(M)
    S['crankcase'] = build_crankcase(M)
    S['piston'] = build_piston(M)
    S['rod'], S['needles'] = build_conrod(M)
    S['crank'] = build_crank(M)
    S['reed'], S['petals'] = build_reed(M)
    S['slide'] = build_carb(M)
    build_plug(M)
    build_pipe(M)
    for k in ('piston', 'rod', 'needles', 'crank'):
        S[k].rotation_mode = 'XYZ'


# ------------------------------------------------------------------ khoi khi (volume) va hat
def slab_grid(R, na, nb, y0=0.003):
    a = np.linspace(-1.0, 1.0, na)
    b = np.linspace(0.0, 1.0, nb)
    A, B = np.meshgrid(a, b, indexing='ij')
    return R * A * np.sqrt(1.0 - 0.5 * B * B), y0 + R * B * np.sqrt(1.0 - 0.5 * A * A)


def slab_obj(name, X, Y, top, bot, mat):
    na, nb = X.shape
    nv = na * nb

    def t(i, j):
        return i * nb + j

    F = []
    for i in range(na - 1):
        for j in range(nb - 1):
            F.append([t(i, j), t(i + 1, j), t(i + 1, j + 1), t(i, j + 1)])
            F.append([nv + t(i, j), nv + t(i, j + 1), nv + t(i + 1, j + 1), nv + t(i + 1, j)])
    loop = ([(i, 0) for i in range(na)] + [(na - 1, j) for j in range(1, nb)]
            + [(i, nb - 1) for i in range(na - 2, -1, -1)] + [(0, j) for j in range(nb - 2, 0, -1)])
    for k in range(len(loop)):
        p, q = loop[k], loop[(k + 1) % len(loop)]
        F.append([t(*p), t(*q), nv + t(*q), nv + t(*p)])
    V = np.concatenate([np.stack([X.ravel(), Y.ravel(), top.ravel()], 1),
                        np.stack([X.ravel(), Y.ravel(), bot.ravel()], 1)])
    ob = mk(name, V, F, [mat], None, None)
    return ob


def slab_update(ob, X, Y, top, bot):
    bot = np.minimum(bot, top - 0.002)
    V = np.concatenate([np.stack([X.ravel(), Y.ravel(), top.ravel()], 1),
                        np.stack([X.ravel(), Y.ravel(), bot.ravel()], 1)])
    ob.data.vertices.foreach_set("co", V.ravel())
    ob.data.update()


def head_under(X, Y):
    rho = np.hypot(X, Y)
    z = np.full_like(X, Z0H)
    z = np.where(rho < DOME_R, np.maximum(z, ZD + np.sqrt(np.clip(RD ** 2 - rho ** 2, 0, None))), z)
    return np.where((X > 0.06) & (X < 0.40), np.maximum(z, 2.96), z)


def crown_top(X, Y, zc):
    h = np.interp(X, DEF_X, DEF_H, left=0.0, right=0.0)
    return zc + np.where(np.hypot(X, Y) < 0.47, h, 0.0)


def half_tube_data(C, Nv, R, nphi=16, y0=0.003, off=0):
    """khoi nua ong kin: tam C (n,3), phap tuyen trong mat XZ Nv (n,3), ban kinh R (n,)"""
    n = len(C)
    phi = np.linspace(0.0, math.pi, nphi + 1)
    V = []
    for i in range(n):
        for p in phi:
            V.append(C[i] + R[i] * (math.cos(p) * Nv[i]) + np.array([0, y0 + R[i] * math.sin(p), 0]))
    m = nphi + 1
    F = []
    for i in range(n - 1):
        for k in range(m):
            k2 = (k + 1) % m
            F.append([off + i * m + k, off + (i + 1) * m + k, off + (i + 1) * m + k2, off + i * m + k2])
    F.append([off + k for k in range(m)][::-1])
    F.append([off + (n - 1) * m + k for k in range(m)])
    return V, F


def build_gas(M):
    G = {}
    X, Y = slab_grid(0.492, 44, 22)
    G['grid'] = (X, Y)
    zc = zcrown(0.0)
    G['cyl'] = slab_obj("gas_cyl", X, Y, head_under(X, Y) - 0.004, crown_top(X, Y, zc) + 0.004, M['gas_cyl'])
    bot2 = np.sqrt(np.clip(0.832 ** 2 - X ** 2, 0, None))
    G['bot2'] = bot2
    G['cc2'] = slab_obj("gas_cc2", X, Y, np.full_like(X, zc - CROWN_T - 0.004), bot2, M['gas'])
    circ = [(0.832 * math.cos(a), 0.832 * math.sin(a)) for a in np.linspace(0, TAU, 97)[:-1]]
    G['cc1'] = prism_xz("gas_cc1", circ, 0.003, 0.296, M['gas'])
    # duong quet
    tr = [box("gas_trw", 0.503, 0.574, 0.003, 0.297, Z_PB + 0.003, Z_TR - 0.003, M['gas'])]
    zs = np.linspace(0.62, Z_TR - 0.003, 7)
    for k in range(6):
        tr.append(box(f"gas_tr{k}", 0.578, 0.742, 0.003, 0.297, zs[k], zs[k + 1], M['gas']))
    G['tr'] = tr[1:] + tr[:1]   # tu duoi len: [kenh0..kenh5, cua]
    G['tr_z'] = [0.5 * (zs[k] + zs[k + 1]) for k in range(6)] + [0.5 * (Z_PB + Z_TR)]
    # duong xa: cua, ong dan trong xi lanh, ong buong gian no
    ex = [box("gas_exw", -0.698, -0.503, 0.003, 0.297, Z_PB + 0.003, Z_EXH - 0.003, M['gas'])]
    V, F = half_tube_data(np.array([[-0.698, 0, Z_EXC], [-1.14, 0, Z_EXC]]), np.array([[0, 0, 1.0], [0, 0, 1.0]]),
                          np.array([0.195, 0.195]))
    ex.append(mk("gas_exd", V, F, [M['gas']], None, None))
    P, T, s, Ltot = S['pipe']
    NSEG = 30
    edges = np.linspace(0.0, 1.0, NSEG + 1)
    ex_s = [-0.05, 0.0]
    for k in range(NSEG):
        ss = np.linspace(edges[k], edges[k + 1], 10)      # bien chung chinh xac giua cac doan: khong ho, khong chong
        tx, tz = np.interp(ss, s, T[:, 0]), np.interp(ss, s, T[:, 1])
        tl = np.hypot(tx, tz)
        tx, tz = tx / tl, tz / tl
        C = np.stack([np.interp(ss, s, P[:, 0]), np.zeros(len(ss)), np.interp(ss, s, P[:, 1])], 1)
        Nv = np.stack([-tz, np.zeros(len(ss)), tx], 1)
        V, F = half_tube_data(C, Nv, pipe_r(ss) - 0.007)
        ex.append(mk(f"gas_ex{k}", V, F, [M['gas']], None, None))
        ex_s.append(0.5 * (edges[k] + edges[k + 1]))
    G['ex'], G['ex_s'] = ex, ex_s
    # duong nap (doan nua ong doc truc nap)
    rin = ([0.0, 0.30, 0.31, 0.42, 0.44, 0.52, 0.62, 0.72, 0.82, 0.88, 0.93, 0.95],
           [0.222, 0.222, 0.205, 0.205, 0.198, 0.16, 0.128, 0.16, 0.18, 0.21, 0.25, 0.27])
    inn, in_s = [], []
    se = np.linspace(0.0, 0.95, 9)
    for k in range(8):
        ss = np.linspace(se[k], se[k + 1], 6)
        C = np.array([[XA[0] + q * DIN[0], 0, XA[1] + q * DIN[1]] for q in ss])
        Nv = np.array([[NIN[0], 0, NIN[1]]] * len(ss))
        V, F = half_tube_data(C, Nv, np.interp(ss, *rin) - 0.006)
        inn.append(mk(f"gas_in{k}", V, F, [M['gas']], None, None))
        in_s.append(0.5 * (se[k] + se[k + 1]))
    G['in'], G['in_s'] = inn, in_s
    for ob in [G['cyl'], G['cc2'], G['cc1']] + G['tr'] + G['ex'] + G['in']:
        ob.visible_diffuse = False
        ob.visible_shadow = False
        ob.visible_transmission = False
        ob.color = (0, 0, 0, 0)
    S['gas'] = G


def spindle_mesh(M):
    prof = [(0.0, 0.0), (0.006, 0.12), (0.010, 0.55), (0.007, 0.9), (0.0, 1.0)]
    V, F, FM = revolve_data(prof, 'X', seg=6)
    me = bpy.data.meshes.new("spindle")
    me.from_pydata(V, [], F)
    me.materials.append(M['streak'])
    me.update()
    return me


# duong di cua hat (x, z)
P_IN = [(XA[0] + q * DIN[0], XA[1] + q * DIN[1]) for q in (1.30, 1.10, 0.95, 0.80, 0.62, 0.45, 0.30, 0.14)] + \
       [(0.70, -0.38), (0.45, -0.60), (0.0, -0.70), (-0.48, -0.52), (-0.68, -0.05), (-0.52, 0.45),
        (-0.10, 0.70), (0.38, 0.66), (0.62, 0.56)]
P_TR = [(0.40, 0.40), (0.66, 0.56), (0.66, 0.95), (0.66, 1.40), (0.665, 1.78), (0.62, 1.89), (0.52, 1.92),
        (0.42, 1.95), (0.40, 2.12), (0.37, 2.42), (0.29, 2.70), (0.08, 2.86), (-0.16, 2.80), (-0.34, 2.55),
        (-0.41, 2.25), (-0.46, 2.02), (-0.60, 1.98), (-0.76, 1.98)]


def exhaust_path():
    P, T, s, L = S['pipe']
    sub = [tuple(P[i]) for i in range(0, len(P), 12)] + [tuple(P[-1])]
    return [(-0.05, 2.45), (-0.30, 2.15), (-0.52, 1.99), (-0.80, Z_EXC), (-1.0, Z_EXC)] + sub[1:] + \
        [(1.86, -1.30), (2.10, -1.20)]


class Path:
    def __init__(self, ctrl, n=500):
        P, T, s, L = path_xz(ctrl, n)
        self.P, self.T, self.s, self.L = P, T, s, L

    def at(self, u):
        u = np.clip(u, 0.0, 1.0)
        x = np.interp(u, self.s, self.P[:, 0])
        z = np.interp(u, self.s, self.P[:, 1])
        tx = np.interp(u, self.s, self.T[:, 0])
        tz = np.interp(u, self.s, self.T[:, 1])
        return x, z, tx, tz


def build_particles(M):
    rng = np.random.default_rng(7)
    me = spindle_mesh(M)
    groups = {}
    spec = dict(intake=(P_IN, 46), transfer=(P_TR, 46), exhaust=(exhaust_path(), 70), ember=(None, 36))
    for g, (ctrl, n) in spec.items():
        obs = []
        for i in range(n):
            ob = link(bpy.data.objects.new(f"p_{g}{i}", me))
            ob.rotation_mode = 'QUATERNION'
            ob.visible_shadow = False
            ob.visible_diffuse = False
            ob.visible_transmission = False
            ob.hide_render = True
            obs.append(ob)
        groups[g] = dict(obs=obs, path=Path(ctrl) if ctrl else None, ph=rng.random(n), u=rng.uniform(-1, 1, n),
                         v=rng.uniform(0.0, 1.0, n), sp=rng.uniform(0.85, 1.15, n),
                         dirs=rng.normal(size=(n, 3)), rr=rng.uniform(0.25, 1.0, n))
    S['parts'] = groups


def build_spark(M):
    rng = np.random.default_rng(3)
    obs = []
    for k in range(4):
        n = 7
        pts = [np.array([0.0, 0.0, GAP_TOP - 0.002])]
        for i in range(1, n):
            f = i / n
            pts.append(np.array([rng.uniform(-0.007, 0.007), rng.uniform(-0.007, 0.004), lerp(GAP_TOP, GAP_BOT, f)]))
        pts.append(np.array([0.0, 0.0, GAP_BOT + 0.002]))
        V, F = [], []
        for a, b in zip(pts, pts[1:]):
            d = b - a
            L = float(np.linalg.norm(d))
            q = Vector((1, 0, 0)).rotation_difference(Vector(d / L)).to_matrix()
            dv, df, _ = revolve_data([(0, 0), (0.0022, 0.1 * L), (0.0022, 0.9 * L), (0, L)], 'X', seg=6, off=len(V))
            V += [tuple(Vector(a) + q @ Vector(v)) for v in dv]
            F += df
        ob = mk(f"spark{k}", V, F, [M['spark']], None, None)
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.hide_render = True
        obs.append(ob)
    S['sparks'] = obs


# ------------------------------------------------------------------ the gioi, den, camera
def area_light(name, size, color, energy, size_y=None):
    ld = bpy.data.lights.new(name, 'AREA')
    if size_y is None:
        ld.shape = 'SQUARE'
        ld.size = size
    else:
        ld.shape = 'RECTANGLE'
        ld.size = size
        ld.size_y = size_y
    ld.color = color
    ld.energy = energy
    ob = link(bpy.data.objects.new(name, ld))
    ob.rotation_mode = 'QUATERNION'
    ob.visible_camera = False
    return ob


def point_light(name, radius, color):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.shadow_soft_size = radius
    ld.color = color
    ld.energy = 0.0
    ob = link(bpy.data.objects.new(name, ld))
    ob.visible_camera = False
    return ob


def look_quat(P, T, U):
    f = (T - P).normalized()
    r = f.cross(U).normalized()
    u = r.cross(f)
    M3 = Matrix(((r.x, u.x, -f.x), (r.y, u.y, -f.y), (r.z, u.z, -f.z)))
    return M3.to_quaternion()


def build_world_lights_camera():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("W")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    N, L = w.node_tree.nodes, w.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputWorld")
    mix = N.new("ShaderNodeMixShader")
    lp = N.new("ShaderNodeLightPath")
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Window"], sep.inputs[0])
    dx = mnode(N, L, 'MULTIPLY', mnode(N, L, 'SUBTRACT', sep.outputs["X"], vb=0.5), vb=0.5625)
    dy = mnode(N, L, 'SUBTRACT', sep.outputs["Y"], vb=0.55)
    dist = mnode(N, L, 'SQRT', mnode(N, L, 'ADD', mnode(N, L, 'MULTIPLY', dx, dx), mnode(N, L, 'MULTIPLY', dy, dy)))
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.030, 0.040, 0.066, 1)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.003, 0.004, 0.007, 1)
    L.new(dist, ramp.inputs["Fac"])
    bg_cam = N.new("ShaderNodeBackground")
    L.new(ramp.outputs["Color"], bg_cam.inputs["Color"])
    sg = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sg.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    sock(mr.inputs, "From Min").default_value = -1.0
    sock(mr.inputs, "From Max").default_value = 1.0
    L.new(sg.outputs["Z"], sock(mr.inputs, "Value"))
    r2 = N.new("ShaderNodeValToRGB")
    r2.color_ramp.elements[0].position = 0.0
    r2.color_ramp.elements[0].color = (0.004, 0.004, 0.005, 1)
    r2.color_ramp.elements[1].position = 1.0
    r2.color_ramp.elements[1].color = (0.22, 0.23, 0.25, 1)
    e = r2.color_ramp.elements.new(0.5)
    e.color = (0.03, 0.034, 0.042, 1)
    L.new(sock(mr.outputs, "Result"), r2.inputs["Fac"])
    bg_env = N.new("ShaderNodeBackground")
    L.new(r2.outputs["Color"], bg_env.inputs["Color"])
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    L.new(bg_env.outputs[0], mix.inputs[1])
    L.new(bg_cam.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])

    S['key'] = area_light("key", 3.0, (1.0, 0.95, 0.88), 1000)
    S['spec'] = area_light("spec_fill", 6.0, (0.9, 0.95, 1.0), 100, size_y=3.0)
    S['spec'].visible_diffuse = False
    for name, size, col, en, loc, tgt in (("rim_cool", 5.0, (0.55, 0.70, 1.0), 2600, (4.0, 5.5, 4.0), (0, 0, 1.0)),
                                          ("rim_warm", 4.0, (1.0, 0.70, 0.45), 1500, (-4.5, 4.0, -1.5), (0, 0, 0.3)),
                                          ("top", 7.0, (1.0, 1.0, 1.0), 700, (0.5, 1.5, 8.0), (0, 0, 1.0))):
        lo = area_light(name, size, col, en)
        S.setdefault('rims', []).append((lo, en))
        lo.location = loc
        lo.rotation_quaternion = look_quat(Vector(loc), Vector(tgt), Vector((0, 0, 1)) if name != "top"
                                           else Vector((1, 0, 0)))
    S['l_comb'] = point_light("l_comb", 0.05, (1.0, 0.5, 0.15))
    S['l_spark'] = point_light("l_spark", 0.004, (0.62, 0.74, 1.0))
    S['l_spark'].location = (0.0, 0.004, SPARK_P.z)
    S['l_exh'] = point_light("l_exh", 0.08, (1.0, 0.38, 0.08))
    S['l_cc'] = point_light("l_cc", 0.04, (0.25, 0.65, 1.0))
    S['l_cc'].location = (0.42, 0.05, -0.40)
    S['l_tr'] = point_light("l_tr", 0.04, (0.25, 0.65, 1.0))
    S['l_tr'].location = (0.66, 0.15, 1.35)
    S['l_in'] = point_light("l_in", 0.05, (0.4, 0.75, 1.0))
    S['l_in'].location = (XA[0] + 0.5 * DIN[0], 0.10, XA[1] + 0.5 * DIN[1])

    cd = bpy.data.cameras.new("cam")
    cd.sensor_width = 36.0
    cd.sensor_fit = 'AUTO'
    cd.clip_start = 0.01
    cd.clip_end = 100.0
    cam = link(bpy.data.objects.new("cam", cd))
    cam.rotation_mode = 'QUATERNION'
    sc.camera = cam
    S['cam'] = cam


# ------------------------------------------------------------------ chuyen dong
# (t, goc quay tich luy do, toc do do/giay)
TH_KEYS = [(0.0, -30.0, 30.0), (0.6, -12.0, 28.0), (1.5, 10.0, 26.0), (2.2, 150.0, 420.0), (3.0, 600.0, 720.0),
           (5.2, 1260.0, 36.0), (15.2, 1620.0, 36.0), (16.2, 2280.0, 1260.0), (19.2, 6060.0, 1260.0),
           (20.0, 6450.0, 30.0)]


def theta(t):
    k = TH_KEYS
    if t <= k[0][0]:
        return k[0][1] + k[0][2] * (t - k[0][0])
    if t >= k[-1][0]:
        return k[-1][1] + k[-1][2] * (t - k[-1][0])
    for (t0, a0, w0), (t1, a1, w1) in zip(k, k[1:]):
        if t <= t1:
            h = t1 - t0
            s = (t - t0) / h
            return ((2 * s ** 3 - 3 * s ** 2 + 1) * a0 + (s ** 3 - 2 * s ** 2 + s) * w0 * h
                    + (-2 * s ** 3 + 3 * s ** 2) * a1 + (s ** 3 - s ** 2) * w1 * h)


def omega(t):
    return (theta(t + 0.002) - theta(t - 0.002)) / 0.004


def win(th, a, b):
    """vi tri 0..1 trong cua so goc [a, b) (do, co the vat qua 360); None neu ngoai"""
    u = (th - a) % 360.0
    L = (b - a) % 360.0 or 360.0
    return u / L if u < L else None


def flow_in(th):
    u = win(th, 240.0, 30.0)
    return 0.0 if u is None else math.sin(math.pi * u) ** 0.8


def flow_tr(th):
    u = win(th, TO, TC)
    return 0.0 if u is None else math.sin(math.pi * u ** 0.8) ** 0.7


def flow_ex(th):
    u = (th - EO) % 360.0
    if u > 2 * (180.0 - EO):
        return 0.0
    return min(1.0, smooth(0.0, 3.0, u) * (math.exp(-((u - 12.0) / 9.0) ** 2)
                                           + 0.35 * math.sin(math.pi * u / (2 * (180.0 - EO)))))


FRESH, FRESH_HOT = (0.10, 0.55, 1.0), (0.45, 0.82, 1.0)
FIRE_HOT, FIRE, BURNT, SMOKE = (1.0, 0.60, 0.20), (1.0, 0.36, 0.05), (0.70, 0.15, 0.04), (0.42, 0.12, 0.09)
AGE_END = (TO - IGN) % 360.0       # tuoi ngon lua (do) khi cua quet mo


def fire_color(a):
    if a < 14:
        return FIRE_HOT
    if a < 45:
        return mix3(FIRE_HOT, FIRE, smooth(14, 45, a))
    if a < 104:
        return mix3(FIRE, BURNT, smooth(45, 104, a))
    return mix3(BURNT, SMOKE, smooth(104, AGE_END, a))


FIRE_MAX = float(os.environ.get("FIRE", "3.6"))


def fire_k(a):
    k = FIRE_MAX * smooth(0.0, 5.0, a) * (1 - 0.72 * smooth(BURN, 104.0, a))
    return k * (1 - 0.8 * smooth(100.0, AGE_END, a))


def cyl_state(th):
    th %= 360.0
    comp = (H_BDC / max(0.12, Z0H + 0.05 - zcrown(th))) ** 0.5
    st = dict(front=9.0, R=-1.0, k_front=0.0, k_fire=0.0, c_fire=FIRE,
              c_fresh=mix3(FRESH, FRESH_HOT, clamp01((comp - 1.0) / 2.2)), k_fresh=0.36 * comp ** 0.7,
              c_burnt=fire_color(AGE_END), k_burnt=2.2 * fire_k(AGE_END))
    a = (th - IGN) % 360.0
    if a < AGE_END:
        st['R'] = 0.03 + 1.08 * min(1.0, a / BURN) ** 0.8 + 0.04 * max(0.0, a - BURN)
        st['k_front'] = 16.0 * (1 - smooth(0.7 * BURN, 1.25 * BURN, a)) * smooth(0.0, 2.0, a)
        st['c_fire'], st['k_fire'] = fire_color(a), fire_k(a)
    else:
        u = th - TO
        st['front'] = -1.3 + 4.9 * smooth(0.0, 110.0, u) + 5.0 * smooth(150.0, 215.0, u)
        st['k_burnt'] = 2.2 * fire_k(AGE_END) * (1 - 0.6 * smooth(TO, 240.0, th))
    return st


def spark_amt(t):
    a1, a0 = theta(t), theta(t - 1.0 / FPS)
    ig = IGN + 360.0 * math.floor((a1 - IGN) / 360.0)
    if a0 < ig <= a1:
        return 1.0
    amt = 1.0 - smooth(0.6, 1.6, a1 - ig)
    w = max(omega(t), 1.0)
    if w < 120.0:       # quay cham: tia lua keo dai ~0.2 s, chap chon
        dt = (a1 - ig) / w
        fl = 0.6 + 0.4 * math.sin(97.0 * t) * math.sin(61.0 * t + 1.0)
        amt = max(amt, (1.0 - smooth(0.05, 0.22, dt)) * fl)
    return amt


def kin(TH):
    a = TH * D2R
    px, pz = RC * math.sin(a), RC * math.cos(a)
    zp = pz + math.sqrt(LROD ** 2 - px ** 2)
    return a, zp, px, pz, -math.asin(px / LROD)


# camera: (t, phuong vi, do cao, khoang cach, tam x, y, z, tieu cu)
CAM_KEYS = [
    (0.0, -88.0, -6.0, 0.40, 0.0, 0.0, 3.00, 35.0),
    (0.6, -90.0, -5.0, 0.34, 0.0, 0.0, 3.00, 35.0),
    (0.8, -91.0, -4.0, 0.52, 0.0, 0.0, 2.97, 35.0),
    (1.1, -92.0, -2.0, 0.92, 0.0, 0.0, 2.90, 35.0),
    (1.5, -94.0, 0.0, 1.40, 0.0, 0.0, 2.76, 35.0),
    (2.2, -102.0, 4.0, 2.50, 0.0, 0.0, 2.25, 36.0),
    (3.0, -128.0, 14.0, 6.6, -0.05, 0.0, 1.05, 40.0),
    (4.2, -66.0, 9.0, 6.3, 0.0, 0.0, 1.0, 40.0),
    (5.2, -90.0, 3.0, 5.2, 0.12, 0.0, 1.45, 40.0),
    (6.8, -88.0, 1.0, 4.4, 0.22, 0.0, 1.05, 40.0),
    (8.2, -84.0, -3.0, 3.5, 0.62, 0.0, 0.0, 40.0),
    (9.4, -90.0, 2.0, 2.3, 0.05, 0.0, 2.62, 40.0),
    (10.4, -92.0, 3.0, 2.1, 0.0, 0.0, 2.62, 40.0),
    (11.8, -97.0, 5.0, 3.3, -0.25, 0.0, 2.05, 40.0),
    (13.0, -102.0, 6.0, 3.7, -0.95, 0.0, 1.30, 40.0),
    (14.3, -96.0, 7.0, 6.4, -0.20, 0.0, 0.55, 40.0),
    (15.2, -90.0, 8.0, 6.9, 0.0, 0.0, 0.85, 40.0),
    (16.2, -132.0, -5.0, 6.6, 0.0, 0.0, 0.90, 36.0),
    (17.8, -60.0, 12.0, 6.2, 0.0, 0.0, 1.0, 36.0),
    (19.2, -82.0, 6.0, 4.6, 0.0, 0.0, 1.70, 36.0),
    (20.0, -88.0, -6.0, 0.40, 0.0, 0.0, 3.00, 35.0),
]


def interp_keys(t, keys):
    ts = np.array([k[0] for k in keys], float)
    vals = np.array([k[1:] for k in keys], float)
    if t <= ts[0]:
        return vals[0]
    if t >= ts[-1]:
        return vals[-1]
    i = int(np.searchsorted(ts, t) - 1)

    def slope(j):
        if j == 0 or j == len(ts) - 1:
            return np.zeros(vals.shape[1])
        d0 = (vals[j] - vals[j - 1]) / (ts[j] - ts[j - 1])
        d1 = (vals[j + 1] - vals[j]) / (ts[j + 1] - ts[j])
        m = (d0 * (ts[j + 1] - ts[j]) + d1 * (ts[j] - ts[j - 1])) / (ts[j + 1] - ts[j - 1])
        lim = 3 * np.minimum(np.abs(d0), np.abs(d1))
        m = np.clip(m, -lim, lim)
        return np.where(d0 * d1 <= 0, 0.0, m)

    h = ts[i + 1] - ts[i]
    s = (t - ts[i]) / h
    m0, m1 = slope(i) * h, slope(i + 1) * h
    h00, h10 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
    h01, h11 = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
    return h00 * vals[i] + h10 * m0 + h01 * vals[i + 1] + h11 * m1


CAM_LOG = [(k[0], k[1], k[2], math.log(k[3])) + tuple(k[4:]) for k in CAM_KEYS]


def cam_state(t):
    az, el, ld, tx, ty, tz, lens = (float(v) for v in interp_keys(t, CAM_LOG))
    d = math.exp(ld)
    az, el = az * D2R, el * D2R
    T = Vector((tx, ty, tz))
    P = T + d * Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sh = 0.012 * smooth(0.58, 0.66, t) * (1 - smooth(0.7, 1.6, t)) + 0.0025 * smooth(16.0, 16.6, t) * (
        1 - smooth(18.9, 19.3, t))
    if sh > 0:
        P += d * sh * Vector((math.sin(37 * t) * math.sin(11 * t + 1), 0.5 * math.sin(29 * t + 2),
                              math.sin(43 * t + 3) * math.sin(7 * t)))
    return P, T, Vector((0, 0, 1)), lens, d


def fstop(t):
    return lerp(2.4, 40.0, smooth(1.5, 2.2, t)) if t < 10 else lerp(40.0, 2.4, smooth(19.55, 20.0, t))


def key_all():
    """dat khoa hinh tung khung cho cac chi tiet chuyen dong + camera (de Cycles lam nhoe chuyen dong)"""
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception:
        pass
    cam = S['cam']
    q_prev = None
    for f in range(-2, NF + 3):
        t = f / FPS
        TH = theta(t)
        a, zp, px, pz, psi = kin(TH)
        S['crank'].rotation_euler = (0.0, a, 0.0)
        S['crank'].keyframe_insert("rotation_euler", index=1, frame=f)
        S['piston'].location = (0.0, 0.0, zp)
        S['piston'].keyframe_insert("location", index=2, frame=f)
        S['rod'].location = (px, 0.0, pz)
        S['rod'].rotation_euler = (0.0, psi, 0.0)
        S['rod'].keyframe_insert("location", frame=f)
        S['rod'].keyframe_insert("rotation_euler", index=1, frame=f)
        S['needles'].location = (px, 0.0, pz)
        S['needles'].rotation_euler = (0.0, 0.5 * a, 0.0)
        S['needles'].keyframe_insert("location", frame=f)
        S['needles'].keyframe_insert("rotation_euler", index=1, frame=f)
        op = 17.0 * D2R * flow_in(TH % 360.0)
        for pe, sg in S['petals']:
            pe.rotation_euler = (0.0, sg * op, 0.0)
            pe.keyframe_insert("rotation_euler", index=1, frame=f)
        P, T, U, lens, d = cam_state(t)
        q = look_quat(P, T, U)
        if q_prev is not None and q.dot(q_prev) < 0:
            q = -q
        q_prev = q
        cam.location = P
        cam.rotation_quaternion = q
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)


def heat_amt(t):
    return smooth(16.0, 18.6, t) * (1 - smooth(19.3, 19.9, t))


def ex_pulse(s, th, heat=0.0):
    """cuong do khi xa tai vi tri s (0 cua xa -> 1 cuoi ong)"""
    a = (th - EO) % 360.0
    sp = a / 165.0
    k = 0.025 + heat * 0.14 * (1.0 - 0.8 * clamp01(s))
    if a < 2 * (180.0 - EO):
        k += 2.4 * flow_ex(th) * math.exp(-max(s, 0.0) / 0.10)
    if sp < 1.3:
        amp = (1.7 - 1.1 * clamp01(s)) * (1 - smooth(1.0, 1.3, sp))
        k += amp * math.exp(-((s - sp) / 0.075) ** 2)
        if s < sp:
            k += 0.45 * amp * math.exp(-(sp - s) / 0.2)
    return k


def ex_color(s, th):
    a = (th - EO) % 360.0
    hot = clamp01(1.0 - s * 1.3) * (1 - smooth(60, 200, a))
    return mix3(mix3(SMOKE, BURNT, clamp01(1.2 - s)), FIRE, hot)


def update_gas(t, TH):
    G = S['gas']
    th = TH % 360.0
    _, zp, _, _, _ = kin(TH)
    zc = zp + HC
    X, Y = G['grid']
    slab_update(G['cyl'], X, Y, head_under(X, Y) - 0.004, crown_top(X, Y, zc) + 0.004)
    slab_update(G['cc2'], X, Y, np.full_like(X, zc - CROWN_T - 0.004), G['bot2'])
    st = cyl_state(th)
    P = S['cylP']
    P['zmid'].default_value = 0.5 * (zc + Z0H) + 0.05
    hf = hook_fx(t)
    for k in ('front', 'R', 'k_front', 'k_fire', 'k_fresh', 'k_burnt'):
        P[k].default_value = float(st[k]) * (hf if k[0] == 'k' else 1.0)
    for k in ('c_fresh', 'c_fire', 'c_burnt'):
        P[k].default_value = (*st[k], 1.0)
    w = t - DUR * smooth(19.4, 20.0, t)
    for s_ in S['W_socks'] + [S['seg_W']]:
        s_.default_value = w * 0.55
    # cacte
    fi, ft = flow_in(th), flow_tr(th)
    press = math.sin(math.pi * th / 180.0) if th < 180.0 else 0.0
    kcc = 0.16 + 0.22 * fi + 0.12 * press - 0.08 * ft
    G['cc1'].color = (*FRESH, kcc)
    G['cc2'].color = (*FRESH, 0.65 * kcc)
    for k, ob in enumerate(G['tr']):
        z = G['tr_z'][k]
        wave = 0.5 + 0.5 * math.sin(TAU * (z * 1.8 - TH / 360.0 * 6.0))
        ob.color = (*FRESH, 0.22 + ft * (0.9 + 0.5 * wave))
    for k, ob in enumerate(G['in']):
        s_ = G['in_s'][k]
        wave = 0.5 + 0.5 * math.sin(TAU * (-s_ * 2.2 - TH / 360.0 * 5.0))
        col = mix3(FRESH, (0.75, 0.86, 1.0), smooth(0.55, 0.75, s_))
        ob.color = (*col, 0.16 + fi * (0.75 + 0.5 * wave))
    for k, ob in enumerate(G['ex']):
        s_ = G['ex_s'][k]
        if k == 0:
            kk = 0.02 + 2.6 * flow_ex(th) + (0.9 * st['k_fire'] / FIRE_MAX if win(th, EO, EC) is not None else 0.0)
        else:
            kk = ex_pulse(s_, th, heat_amt(t))
        ob.color = (*ex_color(max(s_, 0.0), th), kk)
    return st


def update_particles(t, TH):
    th = TH % 360.0
    w = max(omega(t), 1.0)
    groups = S['parts']
    _, zp, _, _, _ = kin(TH)
    zc = zp + HC
    for g, d in groups.items():
        obs = d['obs']
        if g == 'ember':
            a = (th - IGN) % 360.0
            vis = a < 46.0
            for i, ob in enumerate(obs):
                if not vis:
                    ob.hide_render = True
                    continue
                age = a / 46.0
                dv = Vector(d['dirs'][i])
                dv.y = abs(dv.y) * 0.8 + 0.1
                dv.z -= 0.35
                dv.normalize()
                rr = d['rr'][i] * (0.06 + 0.55 * (1 - (1 - age) ** 2.2))
                p = SPARK_P + dv * rr
                p.y = min(max(p.y, 0.012), 0.46)
                rho = math.hypot(p.x, p.y)
                if rho > 0.47:
                    p.x *= 0.47 / rho
                    p.y *= 0.47 / rho
                xa, ya = np.array([p.x]), np.array([p.y])
                p.z = min(max(p.z, float(crown_top(xa, ya, zc)[0]) + 0.02), float(head_under(xa, ya)[0]) - 0.012)
                vel = dv * d['rr'][i] * 0.55 * 2.2 * (1 - age) ** 1.2 / 46.0 * w / FPS
                L = min(max(vel.length * 1.4, 0.012), 0.12)
                ob.hide_render = False
                ob.location = p - dv * L
                ob.rotation_quaternion = Vector((1, 0, 0)).rotation_difference(dv)
                ob.scale = (L, 0.4, 0.4)
                al = (1 - age) ** 2.2 * smooth(0.0, 1.5, a)
                ob.color = (1.0, lerp(0.55, 0.24, age), lerp(0.16, 0.03, age), 1.1 * al)
            continue
        if g == 'intake':
            amp, c, col0 = flow_in(th), 1.5, FRESH
        elif g == 'transfer':
            amp, c, col0 = flow_tr(th), 2.0, FRESH
        else:
            u = (th - EO) % 360.0
            amp, c = (smooth(0.0, 4.0, u) * (1 - smooth(150.0, 240.0, u)) if u < 240.0 else 0.0), 3.0
            col0 = None
        path = d['path']
        if amp < 0.01:
            for ob in obs:
                ob.hide_render = True
            continue
        speed_u = c / 360.0 * w / FPS        # phan duong / khung
        for i, ob in enumerate(obs):
            u1 = (d['ph'][i] + c * TH / 360.0 * d['sp'][i]) % 1.0
            du = min(max(speed_u * d['sp'][i] * 1.3, 0.004), 0.03)
            u0 = u1 - du
            if u0 < 0:
                ob.hide_render = True
                continue
            x1, z1, tx, tz = path.at(u1)
            x0, z0, _, _ = path.at(u0)
            if g == 'exhaust':
                sl = clamp01((u1 - 0.12) / 0.83)
                rr = float(pipe_r(sl)) if 0.12 < u1 < 0.95 else 0.06
                off_n, off_y = d['u'][i] * 0.55 * rr, 0.03 + d['v'][i] * 0.55 * rr
                col = mix3(FIRE, mix3(BURNT, SMOKE, smooth(0.5, 0.95, u1)), smooth(0.05, 0.5, u1))
                fade = smooth(0.0, 0.04, u1) * (1 - smooth(0.93, 1.0, u1))
            else:
                off_n, off_y = d['u'][i] * 0.045, 0.03 + d['v'][i] * (0.06 if g == 'intake' else 0.2)
                col = col0
                if g == 'intake':
                    col = mix3(FRESH, (0.8, 0.9, 1.0), 1 - smooth(0.12, 0.22, u1))
                fade = smooth(0.0, 0.05, u1) * (1 - smooth(0.9, 1.0, u1))
            nx, nz = -tz, tx
            p1 = Vector((x1 + nx * off_n, off_y, z1 + nz * off_n))
            p0 = Vector((x0 + nx * off_n, off_y, z0 + nz * off_n))
            if g == 'transfer' and p1.z > 1.9 and abs(p1.x) < 0.48:
                p1.z = max(p1.z, zc + 0.16)
                p0.z = max(p0.z, zc + 0.16)
            dvec = p1 - p0
            if dvec.length < 1e-5:
                ob.hide_render = True
                continue
            ob.hide_render = False
            ob.location = p0
            ob.rotation_quaternion = Vector((1, 0, 0)).rotation_difference(dvec.normalized())
            ob.scale = (dvec.length, 1.0, 1.0)
            ob.color = (*col, amp * fade * (0.9 if g == 'exhaust' else 0.7))


def hook_fx(t):
    """khi/lua trong buong dot diu bot khi camera dang soi sat (macro) — tranh chay trang khung hinh"""
    return lerp(0.45, 1.0, smooth(1.4, 2.4, t) * (1 - smooth(19.4, 19.95, t)))


def hook_dim(t):
    """den studio diu xuong trong hook (chi con tia lua/lua chieu sang), sang dan khi camera lui ra"""
    return lerp(0.16, 1.0, smooth(1.3, 2.6, t) * (1 - smooth(19.35, 19.95, t)))


def apply_state(t):
    sc = bpy.context.scene
    TH = theta(t)
    th = TH % 360.0
    st = update_gas(t, TH)
    update_particles(t, TH)
    _, zp, _, _, _ = kin(TH)
    zc = zp + HC
    # tia lua
    sa = spark_amt(t)
    S['spark_k'].default_value = 30.0 * sa
    pick = int(t * 97) % len(S['sparks'])
    for k, ob in enumerate(S['sparks']):
        ob.hide_render = not (sa > 0.01 and k == pick)
    corona = 0.5 * smooth(0.15, 0.58, t) * (1 - smooth(0.58, 0.62, t)) * (0.7 + 0.3 * math.sin(83.0 * t))
    S['l_spark'].data.energy = 2.5 * sa + corona
    # den buong dot
    S['l_comb'].location = (0.0, 0.24, 0.5 * (zc + Z0H) + 0.05)
    S['l_comb'].data.energy = (1.2 * st['k_fire'] + 0.14 * st['k_front']) * hook_fx(t)
    S['l_comb'].data.color = st['c_fire']
    # den khi xa: theo dinh xung trong ong
    a = (th - EO) % 360.0
    sp = a / 165.0
    P, T_, s_, _ = S['pipe']
    if sp < 1.0:
        i = int(np.clip(np.searchsorted(s_, sp), 0, len(s_) - 1))
        S['l_exh'].location = (P[i, 0], 0.18, P[i, 1])
        S['l_exh'].data.energy = 30.0 * (1.2 - sp) * (1 - smooth(0.85, 1.0, sp))
    else:
        S['l_exh'].data.energy = 0.0
    S['l_cc'].data.energy = 2.5 + 6.0 * flow_in(th)
    S['l_tr'].data.energy = 1.0 + 9.0 * flow_tr(th)
    S['l_in'].data.energy = 1.0 + 6.0 * flow_in(th)
    # ong xa nong do khi chay het ga
    heat = heat_amt(t)
    S['pipe_glow'].default_value = 7.0 * heat
    S['pipe_in_glow'].default_value = 0.35 * heat
    S['slide'].location = (0.0, 0.0, 0.12 * smooth(15.2, 16.2, t) * (1 - smooth(19.2, 19.8, t)))
    # camera
    cam = S['cam']
    P3, T3, U3, lens, d = cam_state(t)
    cam.data.lens = lens
    fs = fstop(t)
    cam.data.dof.use_dof = fs < 30.0
    cam.data.dof.aperture_fstop = fs
    cam.data.dof.focus_distance = (T3 - P3).length
    f = (T3 - P3).normalized()
    r = f.cross(U3).normalized()
    u = r.cross(f)
    dk = max(d, 3.5)
    PL = T3 - f * dk + u * (0.55 * dk) - r * (0.5 * dk)
    S['key'].location = PL
    S['key'].rotation_quaternion = look_quat(PL, T3, Vector((0, 0, 1)))
    hd = hook_dim(t)
    S['key'].data.energy = 7.0 * (PL - T3).length ** 2 * hd
    for lo, en in S['rims']:
        lo.data.energy = en * lerp(0.3, 1.0, hd)
    PS = P3 - f * 1.2 + u * 1.5 + r * 0.7
    S['spec'].location = PS
    S['spec'].rotation_quaternion = look_quat(PS, T3, Vector((0, 0, 1)))
    S['spec'].data.energy = 0.9 * (PS - T3).length ** 2 * lerp(0.4, 1.0, hd)
    w = omega(t)
    sc.render.use_motion_blur = S.get('mb', True) and (w > 150.0 or 1.5 < t < 3.1 or 19.2 < t < 19.85)
    sc.view_settings.exposure = (S.get('exp0', 0.0) + lerp(-0.25, 0.0, smooth(1.4, 2.6, t) * (1 - smooth(19.4, 19.95, t)))
                                 - 0.7 * smooth(0.62, 0.8, t) * (1 - smooth(1.5, 2.3, t)))


# ------------------------------------------------------------------ render
def setup_render(args):
    sc = bpy.context.scene
    rx, ry = (int(v) for v in args.res.split("x"))
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = args.spp
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.adaptive_min_samples = max(4, args.spp // 4)
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    for k, v in (("denoising_quality", 'HIGH'), ("denoising_prefilter", 'ACCURATE')):
        try:
            setattr(cy, k, v)
        except Exception:
            pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 3
    cy.transmission_bounces = 2
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 10
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 0.5
    cy.volume_step_rate = float(os.environ.get("VSTEP", "1.0"))
    cy.volume_max_steps = 256
    try:
        cy.volume_biased = True     # Blender 5.x: tich phan khoi khi kieu cu (nhanh hon ~100 lan voi khi phat sang)
    except Exception:
        pass
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 15
    sc.render.use_motion_blur = args.mb
    S['mb'] = bool(args.mb)
    sc.render.motion_blur_shutter = 0.5
    if args.threads:
        sc.render.threads_mode = 'FIXED'
        sc.render.threads = args.threads
    sc.view_settings.view_transform = 'AgX'
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            pass
    sc.frame_start, sc.frame_end = 0, NF - 1
    setup_glare(float(os.environ.get("GLARE", "0.35")))


def setup_glare(strength):
    """hao quang (bloom) cho tia lua, lua, khi phat sang — Blender 5.x (node group) hoac 4.x (scene.node_tree)"""
    if strength <= 0:
        return
    sc = bpy.context.scene
    try:
        ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        gl.inputs["Type"].default_value = 'Bloom'
        gl.inputs["Quality"].default_value = 'High'
        gl.inputs["Threshold"].default_value = 1.0
        gl.inputs["Strength"].default_value = strength
        gl.inputs["Size"].default_value = 0.5
        out = ng.nodes.new("NodeGroupOutput")
        ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
        return
    except Exception:
        pass
    try:
        sc.use_nodes = True
        nt = sc.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        gl = nt.nodes.new("CompositorNodeGlare")
        try:
            gl.glare_type = 'BLOOM'
        except Exception:
            gl.glare_type = 'FOG_GLOW'
        gl.quality = 'HIGH'
        gl.threshold = 1.0
        try:
            gl.mix = strength - 1.0
        except Exception:
            pass
        comp = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs[0], comp.inputs["Image"])
    except Exception as e:
        print("glare: bo qua (" + str(e) + ")", flush=True)


def setup_device(kind):
    """Cycles tren GPU neu co: Metal (Mac Apple Silicon), OptiX/CUDA (NVIDIA), HIP (AMD), oneAPI (Intel)."""
    sc = bpy.context.scene
    cy = sc.cycles
    cy.device = 'CPU'
    if kind == 'cpu':
        return 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
    except Exception:
        return 'CPU'
    order = ['METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'] if kind == 'auto' else [kind.upper()]
    for dt in order:
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
        except Exception:
            continue
        gpus = [d for d in prefs.devices if d.type == dt]
        if not gpus:
            continue
        for d in prefs.devices:
            d.use = d.type == dt
        cy.device = 'GPU'
        try:
            cy.denoising_use_gpu = True
        except Exception:
            pass
        return dt + ": " + ", ".join(d.name for d in gpus)
    return 'CPU'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", default=f"0:{NF}")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--spp", type=int, default=16)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--stills", default="")
    ap.add_argument("--mb", type=int, default=1)
    ap.add_argument("--skip-existing", type=int, default=1)
    ap.add_argument("--device", default="auto", help="auto | cpu | metal | optix | cuda | hip | oneapi")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = build_materials()
    build_engine(M)
    build_gas(M)
    build_particles(M)
    build_spark(M)
    build_world_lights_camera()
    setup_render(args)
    dev = setup_device(args.device)
    print(f"device: {dev}", flush=True)
    S['exp0'] = float(os.environ.get("EXPOSURE", "0.0"))
    S['seg_K'].default_value = float(os.environ.get("KSEG", "1.7"))
    key_all()
    print(f"scene built in {time.time() - t0:.1f}s", flush=True)
    sc = bpy.context.scene
    if args.stills:
        jobs = [(round(float(s) * FPS), os.path.join(args.out, f"still_{float(s):05.2f}.png"))
                for s in args.stills.split(",")]
    else:
        a, b = (int(v) for v in args.frames.split(":"))
        k, n = (int(v) for v in args.part.split("/"))
        jobs = [(f, os.path.join(args.out, f"f_{f:04d}.png")) for f in range(a, b) if f % n == k]
    todo = [(f, p) for f, p in jobs if args.stills or not (args.skip_existing and os.path.exists(p))]
    done, t_start = 0, time.time()
    for f, path in todo:
        t1 = time.time()
        sc.frame_set(f)
        apply_state(f / FPS)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
        eta = (time.time() - t_start) / done * (len(todo) - done)
        print(f"frame {f} {time.time() - t1:.1f}s  [{done}/{len(todo)}, con lai ~{int(eta // 60)} phut]", flush=True)


if __name__ == "__main__":
    main()
