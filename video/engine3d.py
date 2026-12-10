#!/usr/bin/env python3
"""Video 3D (ban 2): cau tao dong co turbofan 3 truc kieu Airbus A380.

Toan bo mo hinh duoc dung bang code (bpy = Blender lam thu vien Python), render bang Cycles.
Khong chu, khong long tieng. Truc dong co nam tren truc X, khi di theo chieu +X.

  python engine3d.py --out DIR [--frames 0:750] [--part 0/2] [--res 720x1280] [--spp 16] [--threads 2]
  python engine3d.py --out DIR --stills 2,6,12 --res 360x640 --spp 8     # khung tinh de xem thu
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

FPS, DUR = 30, 25.0
NF = int(FPS * DUR)
TAU = 2 * math.pi
CUT0, CUT1 = math.radians(95.0), math.radians(220.0)      # goc cua phan bi cat (cutaway)
CUT_MID = 0.5 * (CUT0 + CUT1)
RADIAL = (Vector((0.0, math.cos(CUT_MID), math.sin(CUT_MID))) + Vector((0.15, 0.0, 1.3))).normalized()


# ------------------------------------------------------------------ tien ich
def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def smooth(a, b, x):
    y = clamp01((x - a) / (b - a))
    return y * y * (3 - 2 * y)


def smoother(a, b, x):
    y = clamp01((x - a) / (b - a))
    return y * y * y * (y * (y * 6 - 15) + 10)


def lerp(a, b, x):
    return a + (b - a) * x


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
    return [(float(p[0]), float(p[1])) for p in out]


class Prof:
    """ban kinh r theo toa do truc x (noi suy muot qua cac diem dieu khien)"""

    def __init__(self, ctrl, n=10):
        pts = sorted(catmull(ctrl, n))
        self.x = np.array([p[0] for p in pts])
        self.r = np.array([p[1] for p in pts])

    def __call__(self, x):
        return float(np.interp(x, self.x, self.r))


def in_cut(phi, margin=0.0):
    p = (phi - (CUT0 - margin)) % TAU
    return p <= (CUT1 - CUT0) + 2 * margin


def thicken(pl, t):
    """bien duong profile thanh vo co do day t (t>0: day ra phia ngoai)"""
    P = np.asarray(pl, float)
    d = np.gradient(P, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    Q = P + n * t
    return [tuple(p) for p in P] + [tuple(q) for q in Q[::-1]]


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def empty(name, parent=None):
    e = link(bpy.data.objects.new(name, None))
    e.parent = parent
    return e


def make_obj(name, verts, faces, mats, mat_idx=None, flat=None, sharp_fn=None, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(mat_idx, dtype=np.int32))
    me.shade_smooth()
    if flat is not None and any(flat):
        a = me.attributes.get("sharp_face") or me.attributes.new("sharp_face", 'BOOLEAN', 'FACE')
        a.data.foreach_set("value", np.asarray(flat, dtype=bool))
    if sharp_fn is not None:
        ev = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get("vertices", ev)
        sh = sharp_fn(ev.reshape(-1, 2))
        if np.any(sh):
            a = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", 'BOOLEAN', 'EDGE')
            a.data.foreach_set("value", sh.astype(bool))
    me.update()
    ob = link(bpy.data.objects.new(name, me))
    ob.parent = parent
    return ob


def lathe(name, prof, mats, a0=0.0, a1=TAU, seg=128, closed=True, parent=None, seg_mat=None, cap_mat=None,
          sharp_deg=32.0):
    """xoay profile (x, r) quanh truc X tu goc a0 den a1; neu khong tron vong thi dong nap o hai mat cat"""
    P = np.asarray(prof, float)
    npf = len(P)
    full = (a1 - a0) >= TAU - 1e-6
    nseg = max(2, int(math.ceil(seg * (a1 - a0) / TAU)))
    nring = nseg if full else nseg + 1
    ang = a0 + (a1 - a0) * np.arange(nring) / nseg
    X = np.broadcast_to(P[None, :, 0], (nring, npf))
    Y = P[None, :, 1] * np.cos(ang)[:, None]
    Z = P[None, :, 1] * np.sin(ang)[:, None]
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    jr = npf if closed else npf - 1
    I, J = np.meshgrid(np.arange(nseg), np.arange(jr), indexing='ij')
    I2, J2 = (I + 1) % nring, (J + 1) % npf
    q = np.stack([I * npf + J, I * npf + J2, I2 * npf + J2, I2 * npf + J], -1).reshape(-1, 4)
    faces = q.tolist()
    if seg_mat is None:
        midx = [0] * len(faces)
    else:
        sm = np.asarray(seg_mat, dtype=np.int32)
        midx = np.broadcast_to(sm[None, :jr], (nseg, jr)).reshape(-1).tolist()
    flat = [False] * len(faces)
    if closed and not full:
        cm = cap_mat if cap_mat is not None else len(mats) - 1
        faces.append(list(range(npf))[::-1])
        faces.append([(nring - 1) * npf + j for j in range(npf)])
        midx += [cm, cm]
        flat += [True, True]
    sharp_j = np.zeros(npf, bool)
    cos_lim = math.cos(math.radians(sharp_deg))
    for j in range(npf):
        if not closed and (j == 0 or j == npf - 1):
            continue
        a = P[j] - P[j - 1]
        b = P[(j + 1) % npf] - P[j]
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if na > 1e-9 and nb > 1e-9 and np.dot(a, b) / (na * nb) < cos_lim:
            sharp_j[j] = True

    def sfn(ev):
        ja, jb = ev[:, 0] % npf, ev[:, 1] % npf
        return (ja == jb) & sharp_j[ja]

    return make_obj(name, V.tolist(), faces, mats, midx, flat, sfn, parent)


def shell(name, prof, mats, parent=None, panel=True, seg=128, seg_mat=None):
    """vo tinh: phan con lai sau khi cat + (tuy chon) tam che o vung cat, de bay ra o canh mo dau"""
    main = lathe(name, prof, mats, CUT1, CUT0 + TAU, seg, True, parent, seg_mat)
    pan = lathe(name + "_panel", prof, mats, CUT0, CUT1, seg, True, None, seg_mat) if panel else None
    return main, pan


def blade_row(name, n, xc, r0, r1, chord, beta0, beta1, tc0, tc1, cam, sign, mat, parent, skip_cut=False,
              nst=5, nc=8, phase=0.0, chord1=None, xc_fn=None, lean=0.0, cam1=None):
    """mot hang canh (rotor hoac stator): tiet dien profile NACA, xoan theo chieu cao canh"""
    k = np.linspace(0, 1, nst)
    r = r0 + (r1 - r0) * k
    c = chord + ((chord1 if chord1 is not None else chord) - chord) * k
    beta = np.radians(beta0 + (beta1 - beta0) * k)
    tc = tc0 + (tc1 - tc0) * k
    cm = cam + ((cam1 if cam1 is not None else cam) - cam) * k
    xcs = np.full(nst, float(xc)) if xc_fn is None else np.array([xc_fn(f) for f in k])
    ln = lean * k
    s = 0.5 * (1 - np.cos(np.linspace(0, np.pi, nc)))
    yt = 5 * tc[:, None] * (0.2969 * np.sqrt(s) - 0.1260 * s - 0.3516 * s ** 2 + 0.2843 * s ** 3 - 0.1036 * s ** 4)
    yc = 4 * cm[:, None] * s * (1 - s)
    u = np.concatenate([s[::-1], s[1:]])
    v = np.concatenate([(yc - yt)[:, ::-1], (yc + yt)[:, 1:]], axis=1)
    L = len(u)
    uu = (u[None, :] - 0.5) * c[:, None]
    vv = v * c[:, None]
    cb, sb = np.cos(beta)[:, None], np.sin(beta)[:, None]
    ax = xcs[:, None] + uu * cb - vv * sb
    tg = sign * (uu * sb + vv * cb) + ln[:, None]
    an = tg / r[:, None]
    phis = [phase + TAU * i / n for i in range(n)]
    if skip_cut:
        phis = [p for p in phis if not in_cut(p, 0.07)]
    B = len(phis)
    A = np.asarray(phis)[:, None, None] + an[None]
    V = np.stack([np.broadcast_to(ax[None], A.shape), r[None, :, None] * np.cos(A),
                  r[None, :, None] * np.sin(A)], -1).reshape(-1, 3)
    b = np.arange(B)[:, None, None] * (nst * L)
    kk = np.arange(nst - 1)[None, :, None] * L
    jj = np.arange(L - 1)[None, None, :]
    q = np.stack(np.broadcast_arrays(b + kk + jj, b + kk + jj + 1, b + kk + L + jj + 1, b + kk + L + jj),
                 -1).reshape(-1, 4)
    faces = q.tolist()
    flat = [False] * len(faces)
    for bi in range(B):
        o = bi * nst * L
        faces.append(list(range(o, o + L))[::-1])
        o2 = o + (nst - 1) * L
        faces.append(list(range(o2, o2 + L)))
        flat += [True, True]
    return make_obj(name, V.tolist(), faces, [mat], None, flat, None, parent)


def disk_prof(xc, r_rim, r_bore, w_rim, w_web, w_bore):
    h = r_rim - r_bore
    return [(xc - w_rim / 2, r_rim), (xc + w_rim / 2, r_rim), (xc + w_web / 2, r_rim - 0.22 * h),
            (xc + w_web / 2, r_bore + 0.3 * h), (xc + w_bore / 2, r_bore + 0.12 * h), (xc + w_bore / 2, r_bore),
            (xc - w_bore / 2, r_bore), (xc - w_bore / 2, r_bore + 0.12 * h), (xc - w_web / 2, r_bore + 0.3 * h),
            (xc - w_web / 2, r_rim - 0.22 * h)]


def cylinders(name, segs, mat, parent, nseg=10):
    bm = bmesh.new()
    for p0, p1, rad in segs:
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=nseg, radius1=rad, radius2=rad,
                                    depth=d.length)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=M, verts=res['verts'])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.shade_smooth()
    ob = link(bpy.data.objects.new(name, me))
    ob.parent = parent
    return ob


# ------------------------------------------------------------------ vat lieu
def sock(coll, name, typ=None):
    for s in coll:
        if s.name == name and (typ is None or s.type == typ) and s.enabled:
            return s
    for s in coll:
        if s.name == name and (typ is None or s.type == typ):
            return s
    raise KeyError(name)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def principled(name, col, metal=0.0, rough=0.4, coat=0.0, aniso=0.0, rough_noise=0.0):
    m, N, L = new_mat(name)
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Anisotropic"].default_value = aniso
    if rough_noise > 0:
        tc = N.new("ShaderNodeTexCoord")
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 22.0
        L.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange")
        sock(mr.inputs, "To Min").default_value = max(0.02, rough - rough_noise)
        sock(mr.inputs, "To Max").default_value = rough + rough_noise
        L.new(nz.outputs["Fac"], sock(mr.inputs, "Value"))
        L.new(sock(mr.outputs, "Result"), b.inputs["Roughness"])
    return m


def spinner_mat():
    m, N, L = new_mat("spinner")
    b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 0.55
    b.inputs["Roughness"].default_value = 0.2
    b.inputs["Coat Weight"].default_value = 0.7
    tc = N.new("ShaderNodeTexCoord")
    sp = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sp.inputs[0])

    def math_node(op, a=None, b_=None, va=None, vb=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        if a is not None:
            L.new(a, n.inputs[0])
        elif va is not None:
            n.inputs[0].default_value = va
        if b_ is not None:
            L.new(b_, n.inputs[1])
        elif vb is not None:
            n.inputs[1].default_value = vb
        return n.outputs[0]

    at = math_node('ARCTAN2', sp.outputs["Z"], sp.outputs["Y"])
    turns = math_node('MULTIPLY', at, vb=1.0 / TAU)
    xs = math_node('MULTIPLY', sp.outputs["X"], vb=2.4)
    fr = math_node('FRACT', math_node('ADD', turns, xs))
    stripe = math_node('LESS_THAN', fr, vb=0.10)
    mask = math_node('LESS_THAN', sp.outputs["X"], vb=0.60)
    fac = math_node('MULTIPLY', stripe, mask)
    mix = N.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    sock(mix.inputs, "A", 'RGBA').default_value = (0.025, 0.028, 0.033, 1)
    sock(mix.inputs, "B", 'RGBA').default_value = (0.8, 0.81, 0.83, 1)
    L.new(fac, sock(mix.inputs, "Factor", 'VALUE'))
    L.new(sock(mix.outputs, "Result", 'RGBA'), b.inputs["Base Color"])
    return m


def flame_mat():
    m, N, L = new_mat("flame")
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    em = N.new("ShaderNodeEmission")
    tc = N.new("ShaderNodeTexCoord")
    sp = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sp.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    sock(mr.inputs, "From Min").default_value = 2.39
    sock(mr.inputs, "From Max").default_value = 2.68
    L.new(sp.outputs["X"], sock(mr.inputs, "Value"))
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.25, 0.45, 1.0, 1)
    cr.elements[1].position = 1.0
    cr.elements[1].color = (0.75, 0.1, 0.01, 1)
    e = cr.elements.new(0.16)
    e.color = (1.0, 0.55, 0.15, 1)
    e = cr.elements.new(0.5)
    e.color = (1.0, 0.3, 0.03, 1)
    L.new(sock(mr.outputs, "Result"), ramp.inputs["Fac"])
    nz = N.new("ShaderNodeTexNoise")
    nz.noise_dimensions = '4D'
    nz.inputs["Scale"].default_value = 10.0
    nz.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    pw = N.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 2.2
    L.new(nz.outputs["Fac"], pw.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 40.0
    L.new(pw.outputs[0], mul.inputs[0])
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    L.new(mul.outputs[0], em.inputs["Strength"])
    L.new(em.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'
    return m, nz.inputs["W"], mul.inputs[1]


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
    pw = N.new("ShaderNodeMath")
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 1.8
    L.new(sp.outputs["X"], pw.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 6.0
    L.new(pw.outputs[0], mul.inputs[0])
    mul2 = N.new("ShaderNodeMath")
    mul2.operation = 'MULTIPLY'
    L.new(mul.outputs[0], mul2.inputs[0])
    L.new(oi.outputs["Alpha"], mul2.inputs[1])
    L.new(mul2.outputs[0], em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    L.new(em.outputs[0], add.inputs[0])
    L.new(tr.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'
    return m, mul.inputs[1]


# ------------------------------------------------------------------ hinh hoc dong co
NAC_OUT = [(0.03, 1.117), (0.1, 1.163), (0.25, 1.198), (0.5, 1.22), (1.0, 1.226), (1.6, 1.198), (2.1, 1.135),
           (2.5, 1.05), (2.72, 0.978)]
NAC_IN = [(0.03, 1.057), (0.08, 1.027), (0.18, 1.008), (0.45, 1.005), (0.62, 1.006), (0.95, 1.006), (1.25, 1.0),
          (1.7, 0.99), (2.2, 0.972), (2.72, 0.956)]
COWL = [(1.00, 0.515), (1.03, 0.545), (1.10, 0.58), (1.3, 0.615), (1.8, 0.64), (2.5, 0.64), (2.95, 0.62),
        (3.3, 0.585), (3.62, 0.535)]
CASE = Prof([(1.03, 0.497), (1.10, 0.485), (1.40, 0.455), (1.70, 0.425), (1.78, 0.405), (1.86, 0.366),
             (2.10, 0.346), (2.32, 0.336)])
HUB = Prof([(1.00, 0.313), (1.10, 0.314), (1.40, 0.33), (1.70, 0.345), (1.78, 0.325), (1.86, 0.279),
            (2.10, 0.283), (2.32, 0.288)])
TCASE = Prof([(2.70, 0.352), (2.80, 0.358), (2.84, 0.37), (2.92, 0.383), (2.96, 0.40), (3.20, 0.46),
              (3.47, 0.515)])
THUB = Prof([(2.70, 0.29), (2.80, 0.291), (2.84, 0.293), (2.92, 0.296), (2.96, 0.30), (3.20, 0.31),
             (3.47, 0.322)])
NAC_IN_F = Prof(NAC_IN)
COWL_F = Prof(COWL)

MODS = ['fan', 'ipc', 'hpc', 'comb', 'turb', 'lpt', 'exh']
OFF = dict(fan=-0.8, ipc=-0.36, hpc=0.0, comb=0.34, turb=0.68, lpt=1.02, exh=1.4)
DEL = dict(hpc=0.0, comb=0.08, ipc=0.08, turb=0.16, fan=0.24, lpt=0.24, exh=0.32)

S = {}   # tat ca doi tuong/tham so can cap nhat theo khung hinh


def build_materials():
    M = {}
    M['paint'] = principled("paint", (0.80, 0.81, 0.83), 0.0, 0.3, coat=0.4)
    M['alu'] = principled("alu", (0.45, 0.47, 0.50), 0.9, 0.36, rough_noise=0.06)
    M['cut'] = principled("cut", (0.50, 0.035, 0.012), 0.0, 0.42)
    M['ti'] = principled("titanium", (0.64, 0.66, 0.70), 0.9, 0.24, aniso=0.3)
    M['blade'] = principled("blade", (0.72, 0.73, 0.75), 1.0, 0.24)
    M['stator'] = principled("stator", (0.50, 0.52, 0.55), 1.0, 0.33)
    M['casing'] = principled("casing", (0.36, 0.38, 0.41), 1.0, 0.38, rough_noise=0.08)
    M['cowl'] = principled("cowl", (0.62, 0.64, 0.67), 0.6, 0.32, rough_noise=0.05)
    M['cowl_in'] = principled("cowl_in", (0.30, 0.32, 0.35), 0.8, 0.45)
    M['LP'] = principled("spool_LP", (0.10, 0.30, 0.85), 1.0, 0.28)
    M['IP'] = principled("spool_IP", (0.10, 0.62, 0.34), 1.0, 0.28)
    M['HP'] = principled("spool_HP", (0.90, 0.45, 0.08), 1.0, 0.28)
    M['gold'] = principled("turbine_gold", (0.86, 0.60, 0.27), 1.0, 0.27)
    M['lptb'] = principled("lpt_blade", (0.68, 0.58, 0.47), 1.0, 0.3)
    M['ngv'] = principled("ngv", (0.52, 0.40, 0.29), 1.0, 0.34)
    M['liner'] = principled("liner", (0.55, 0.42, 0.32), 0.9, 0.42, rough_noise=0.08)
    M['hot'] = principled("hot_metal", (0.33, 0.29, 0.26), 1.0, 0.36, rough_noise=0.08)
    M['inj'] = principled("injector", (0.70, 0.70, 0.72), 1.0, 0.28)
    M['spinner'] = spinner_mat()
    M['flame'], S['flame_w'], S['flame_k'] = flame_mat()
    M['streak'], S['streak_k'] = streak_mat()
    # ban sao rieng cho nhom vo ngoai (de lam mo dan khi tach rieng cac cum)
    for k in ('paint', 'alu', 'cut', 'cowl', 'cowl_in'):
        M[k + '_n'] = M[k].copy()
        M[k + '_n'].name = k + "_fade"
    S['fade_mats'] = [M[k + '_n'] for k in ('paint', 'alu', 'cut', 'cowl', 'cowl_in')]
    return M


def build_engine(M):
    root = empty("ENGINE")
    MOD = {m: empty("mod_" + m, root) for m in MODS}
    ROT = {}
    for key, mod, spool in (("fan", "fan", "LP"), ("ipc", "ipc", "IP"), ("hpc", "hpc", "HP"),
                            ("hpt", "turb", "HP"), ("ipt", "turb", "IP"), ("lpt", "lpt", "LP")):
        ROT[key] = (empty("rot_" + key, MOD[mod]), spool)
    byp = empty("bypass", root)
    panels = []

    # ---- quat (fan) + mui chop
    spin = catmull([(0.25, 0.0), (0.265, 0.05), (0.31, 0.115), (0.40, 0.185), (0.52, 0.248), (0.66, 0.302)], 6)
    spin += [(0.75, 0.309), (0.9, 0.314), (1.0, 0.315), (1.0, 0.0)]
    lathe("spinner", spin, [M['spinner']], seg=96, closed=False, parent=ROT['fan'][0])
    blade_row("fan_blades", 24, 0.8, 0.295, 0.993, 0.30, 18, 63, 0.10, 0.03, 0.07, -1, M['ti'], ROT['fan'][0],
              nst=12, nc=12, chord1=0.47, cam1=0.025, xc_fn=lambda f: 0.80 - 0.035 * math.sin(math.pi * f) + 0.025 * f)

    # ---- vo nacelle (nhom bypass)
    lip = [(0.03 + 0.03 * math.cos(a), 1.087 + 0.03 * math.sin(a)) for a in np.radians(np.linspace(90, 270, 9))]
    outer = catmull(NAC_OUT, 6)
    inner = catmull(NAC_IN, 6)
    loop = outer[::-1] + lip[1:-1] + inner
    n_paint = len(outer) - 1 + len(lip) - 1
    seg_mat = [0] * n_paint + [1] * (len(loop) - n_paint)
    nac, pan = shell("nacelle", loop, [M['paint_n'], M['alu_n'], M['cut_n']], byp, True, 160, seg_mat)
    panels.append((pan, 5.0))
    S['byp_objs'] = [nac]
    # vo loi (core cowl)
    cpl = catmull(COWL, 6)
    cprof = thicken(cpl, -0.018)
    cseg = [0] * (len(cpl) - 1) + [1] * (len(cprof) - len(cpl) + 1)
    cowl, pan = shell("core_cowl", cprof, [M['cowl_n'], M['cowl_in_n'], M['cut_n']], byp, True, 128, cseg)
    panels.append((pan, 5.35))
    S['byp_objs'].append(cowl)
    # canh dan huong sau quat (OGV)
    ogv = blade_row("ogv", 44, 1.30, COWL_F(1.30) - 0.012, NAC_IN_F(1.30) + 0.01, 0.15, 12, 18, 0.07, 0.07, 0.06,
                    1, M['alu_n'], byp, skip_cut=True, nst=4, nc=8)
    S['byp_objs'].append(ogv)

    # ---- may nen ap trung (IPC, 8 tang)
    m = MOD['ipc']
    hub_ring = thicken([(x, HUB(x)) for x in np.linspace(1.0, 1.10, 6)], -0.02)
    lathe("ipc_inlet_hub", hub_ring, [M['casing']], seg=96, parent=m)
    blade_row("ipc_igv", 36, 1.07, HUB(1.07) - 0.003, CASE(1.07) + 0.004, 0.035, 5, 12, 0.08, 0.08, 0.03, 1,
              M['stator'], m, nst=4, nc=7)
    rot_counts = [30, 34, 38, 42, 46, 50, 54, 58]
    for i in range(8):
        xr = 1.135 + i * 0.072
        xs = xr + 0.036
        ch = lerp(0.034, 0.028, i / 7)
        blade_row(f"ipc_r{i}", rot_counts[i], xr, HUB(xr) - 0.004, CASE(xr) - 0.006, ch, 35, 56, 0.06, 0.05, 0.06,
                  -1, M['blade'], ROT['ipc'][0], nst=5, nc=8)
        blade_row(f"ipc_s{i}", rot_counts[i] + 6, xs, HUB(xs) + 0.004, CASE(xs) + 0.005, ch * 0.85, 30, 36, 0.07,
                  0.07, 0.05, 1, M['stator'], m, nst=4, nc=7)
    drum = [(1.10, 0.09), (1.10, HUB(1.10) - 0.003)] + [(x, HUB(x) - 0.003) for x in np.linspace(1.10, 1.71, 25)]
    drum += [(1.71, 0.09)]
    lathe("ipc_drum", drum, [M['IP']], seg=96, parent=ROT['ipc'][0])
    cas = thicken([(x, CASE(x) + 0.004) for x in np.linspace(1.03, 1.80, 40)], 0.02)
    _, pan = shell("ipc_casing", cas, [M['casing'], M['cut']], m)
    panels.append((pan, 5.7))

    # ---- may nen ap cao (HPC, 6 tang)
    m = MOD['hpc']
    rc = [44, 50, 56, 62, 66, 70]
    for i in range(6):
        xr = 1.90 + i * 0.07
        xs = xr + 0.035
        ch = lerp(0.03, 0.024, i / 5)
        blade_row(f"hpc_r{i}", rc[i], xr, HUB(xr) - 0.004, CASE(xr) - 0.005, ch, 38, 54, 0.06, 0.05, 0.06, -1,
                  M['blade'], ROT['hpc'][0], nst=4, nc=8)
        blade_row(f"hpc_s{i}", rc[i] + 8, xs, HUB(xs) + 0.003, CASE(xs) + 0.005, ch * 0.85, 30, 36, 0.07, 0.07,
                  0.05, 1, M['stator'], m, nst=3, nc=7)
    drum = [(1.88, 0.125), (1.88, HUB(1.88) - 0.003)] + [(x, HUB(x) - 0.003) for x in np.linspace(1.88, 2.31, 18)]
    drum += [(2.31, 0.125)]
    lathe("hpc_drum", drum, [M['HP']], seg=96, parent=ROT['hpc'][0])
    cas = thicken([(x, CASE(x) + 0.004) for x in np.linspace(1.80, 2.32, 28)], 0.02)
    _, pan = shell("hpc_casing", cas, [M['casing'], M['cut']], m)
    panels.append((pan, 5.7))

    # ---- buong dot (combustor)
    m = MOD['comb']
    oc = thicken(catmull([(2.32, 0.345), (2.36, 0.40), (2.43, 0.425), (2.62, 0.425), (2.68, 0.405),
                          (2.705, 0.37)], 6), 0.016)
    _, pan = shell("comb_outer", oc, [M['casing'], M['cut']], m)
    panels.append((pan, 5.7))
    ic = thicken(catmull([(2.32, 0.283), (2.36, 0.238), (2.43, 0.218), (2.62, 0.218), (2.68, 0.252),
                          (2.705, 0.285)], 6), -0.016)
    shell("comb_inner", ic, [M['casing'], M['cut']], m, panel=False)
    ln = thicken(catmull([(2.69, 0.349), (2.6, 0.366), (2.5, 0.374), (2.42, 0.374), (2.39, 0.36), (2.378, 0.33),
                          (2.378, 0.30), (2.39, 0.275), (2.42, 0.262), (2.5, 0.264), (2.6, 0.278),
                          (2.69, 0.297)], 5), 0.006)
    shell("comb_liner", ln, [M['liner'], M['cut']], m, panel=False)
    fl = [(2.53 + 0.125 * math.cos(a), 0.318 + 0.034 * math.sin(a) * (1.1 - 0.35 * (1 + math.cos(a)) / 2))
          for a in np.linspace(0, TAU, 33)[:-1]]
    lathe("flame", fl, [M['flame']], seg=96, parent=m)
    segs = []
    for i in range(20):
        a = TAU * i / 20 + 0.08
        ca, sa = math.cos(a), math.sin(a)
        segs.append(((2.37, 0.445 * ca, 0.445 * sa), (2.37, 0.322 * ca, 0.322 * sa), 0.007))
        segs.append(((2.362, 0.318 * ca, 0.318 * sa), (2.386, 0.318 * ca, 0.318 * sa), 0.011))
    cylinders("injectors", segs, M['inj'], m)

    # ---- tuabin ap cao + ap trung (HPT, IPT)
    m = MOD['turb']
    blade_row("hpt_ngv", 36, 2.727, THUB(2.727) - 0.004, TCASE(2.727) + 0.005, 0.042, 48, 52, 0.16, 0.12, 0.10, -1,
              M['ngv'], m, nst=3, nc=8)
    blade_row("hpt_rotor", 60, 2.778, THUB(2.778) - 0.004, TCASE(2.778) - 0.005, 0.04, 22, 32, 0.18, 0.12, 0.14, 1,
              M['gold'], ROT['hpt'][0], nst=3, nc=8)
    lathe("hpt_disk", disk_prof(2.778, 0.29, 0.12, 0.045, 0.016, 0.05), [M['HP']], seg=96, parent=ROT['hpt'][0])
    blade_row("ipt_ngv", 40, 2.835, THUB(2.835) - 0.004, TCASE(2.835) + 0.005, 0.04, 48, 52, 0.15, 0.12, 0.10, -1,
              M['ngv'], m, nst=3, nc=8)
    blade_row("ipt_rotor", 56, 2.885, THUB(2.885) - 0.004, TCASE(2.885) - 0.005, 0.04, 22, 34, 0.16, 0.11, 0.14, 1,
              M['gold'], ROT['ipt'][0], nst=3, nc=8)
    lathe("ipt_disk", disk_prof(2.885, 0.295, 0.085, 0.045, 0.016, 0.05), [M['IP']], seg=96, parent=ROT['ipt'][0])
    cas = thicken([(x, TCASE(x) + 0.004) for x in np.linspace(2.70, 2.96, 16)], 0.02)
    _, pan = shell("turb_casing", cas, [M['hot'], M['cut']], m)
    panels.append((pan, 5.7))

    # ---- tuabin ap thap (LPT, 5 tang)
    m = MOD['lpt']
    for i in range(5):
        xv = 2.985 + i * 0.098
        xb = xv + 0.048
        blade_row(f"lpt_v{i}", 64 + 6 * i, xv, THUB(xv) - 0.004, TCASE(xv) + 0.005, 0.036, 45, 50, 0.13, 0.1, 0.10,
                  -1, M['ngv'], m, nst=4, nc=8)
        blade_row(f"lpt_b{i}", 72 + 6 * i, xb, THUB(xb) - 0.004, TCASE(xb) - 0.006, 0.04, 20, 34, 0.14, 0.09, 0.13,
                  1, M['lptb'], ROT['lpt'][0], nst=4, nc=8)
        lathe(f"lpt_disk{i}", disk_prof(xb, THUB(xb) - 0.002, 0.052, 0.042, 0.012, 0.04), [M['LP']], seg=96,
              parent=ROT['lpt'][0])
    cas = thicken([(x, TCASE(x) + 0.004) for x in np.linspace(2.96, 3.47, 26)], 0.02)
    _, pan = shell("lpt_casing", cas, [M['hot'], M['cut']], m)
    panels.append((pan, 5.7))

    # ---- ong xa + chop duoi
    m = MOD['exh']
    plug = [(3.44, 0.0)] + catmull([(3.44, 0.318), (3.55, 0.312), (3.70, 0.28), (3.86, 0.215), (4.0, 0.14),
                                    (4.12, 0.06), (4.17, 0.0)], 6)
    lathe("tail_plug", plug, [M['hot']], seg=96, closed=False, parent=m)
    ex = thicken(catmull([(3.47, 0.519), (3.55, 0.51), (3.64, 0.49)], 4), 0.015)
    _, pan = shell("exh_casing", ex, [M['hot'], M['cut']], m)
    panels.append((pan, 5.7))
    blade_row("exh_struts", 12, 3.53, 0.30, 0.515, 0.07, 0, 0, 0.14, 0.14, 0.0, 1, M['hot'], m, nst=3, nc=8)

    # ---- 3 truc dong tam (keo dan khi tach cum)
    shafts = {}
    for name, rin, rout, x0, x1, m0, m1, mat in (("LP", 0.036, 0.05, 0.98, 3.44, 'fan', 'lpt', M['LP']),
                                                 ("IP", 0.069, 0.083, 1.10, 2.90, 'ipc', 'turb', M['IP']),
                                                 ("HP", 0.104, 0.118, 1.88, 2.80, 'hpc', 'turb', M['HP'])):
        ob = lathe("shaft_" + name, [(0, rin), (1, rin), (1, rout), (0, rout)], [mat], seg=64, parent=root)
        shafts[name] = (ob, x0, x1, m0, m1)

    S.update(MOD=MOD, ROT=ROT, BYP=byp, panels=panels, shafts=shafts, root=root)


# ------------------------------------------------------------------ dong khi (vet sang)
BY_IN = Prof([(-2.0, 0.62), (0.0, 0.6), (0.6, 0.5), (1.0, 0.54), (1.3, 0.62), (1.8, 0.65), (2.72, 0.64),
              (3.3, 0.6), (4.5, 0.66), (6.0, 0.75)])
BY_OUT = Prof([(-2.0, 1.05), (0.0, 0.98), (0.6, 0.99), (1.3, 0.985), (1.8, 0.975), (2.72, 0.945), (4.0, 1.0),
               (6.0, 1.1)])
CO_IN = Prof([(-2.0, 0.2), (0.3, 0.25), (0.66, 0.33), (1.0, 0.325), (1.4, 0.34), (1.7, 0.355), (1.86, 0.29),
              (2.32, 0.30), (2.40, 0.27), (2.65, 0.29), (2.72, 0.30), (3.0, 0.31), (3.47, 0.33), (3.65, 0.30),
              (4.2, 0.1), (6.0, 0.15)])
CO_OUT = Prof([(-2.0, 0.45), (0.66, 0.48), (1.0, 0.49), (1.4, 0.445), (1.7, 0.415), (1.86, 0.355), (2.32, 0.33),
               (2.40, 0.36), (2.65, 0.355), (2.72, 0.345), (3.0, 0.39), (3.47, 0.505), (3.65, 0.48), (4.5, 0.5),
               (6.0, 0.6)])
CORE_S = np.array([0.0, 2.5, 3.9, 4.5, 5.3, 7.5])
CORE_X = np.array([-2.0, 1.0, 2.32, 2.7, 3.6, 6.0])
N_BY, N_CO = 130, 90


def build_streaks(M):
    rng = np.random.default_rng(11)
    me = bpy.data.meshes.new("streak")
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.0065, radius2=0.0065,
                                depth=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.5, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'),
                        verts=res['verts'])
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M['streak'])
    obs = []
    for i in range(N_BY + N_CO):
        ob = link(bpy.data.objects.new(f"streak{i}", me))
        ob.rotation_mode = 'QUATERNION'
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
        ob.visible_transmission = False
        obs.append(ob)
    th = np.where(rng.random(N_BY + N_CO) < 0.75, rng.uniform(CUT0 + 0.1, CUT1 - 0.1, N_BY + N_CO),
                  rng.uniform(0, TAU, N_BY + N_CO))
    S['streaks'] = dict(obs=obs, th=th, u=rng.uniform(0.15, 0.85, N_BY + N_CO), s0=rng.random(N_BY + N_CO),
                        v=rng.uniform(0.85, 1.15, N_BY + N_CO))


def core_x(s):
    return float(np.interp(s, CORE_S, CORE_X))


def core_color(x):
    stops = [(-2.0, (0.35, 0.7, 1.0)), (2.3, (0.5, 0.85, 1.0)), (2.45, (1.0, 0.9, 0.6)), (2.75, (1.0, 0.55, 0.15)),
             (3.6, (1.0, 0.42, 0.1)), (6.0, (0.9, 0.25, 0.05))]
    for (x0, c0), (x1, c1) in zip(stops, stops[1:]):
        if x <= x1:
            f = clamp01((x - x0) / (x1 - x0))
            return tuple(lerp(a, b, f) for a, b in zip(c0, c1))
    return stops[-1][1]


def flow_point(i, x, core):
    st = S['streaks']
    lo, hi = (CO_IN, CO_OUT) if core else (BY_IN, BY_OUT)
    r = lerp(lo(x), hi(x), st['u'][i])
    th = st['th'][i]
    return Vector((x, r * math.cos(th), r * math.sin(th)))


def update_streaks(t, amt):
    st = S['streaks']
    S['streak_k'].default_value = 7.0 * amt
    vis = amt > 0.003
    for i, ob in enumerate(st['obs']):
        core = i >= N_BY
        if not vis:
            ob.hide_render = True
            continue
        if core:
            L = CORE_S[-1]
            s = (st['s0'][i] * L + t * 1.25 * st['v'][i]) % L
            x1, x0 = core_x(s), core_x(s - 0.16)
            col = core_color(x1)
        else:
            L = 8.0
            x1 = (st['s0'][i] * L + t * 2.2 * st['v'][i]) % L - 2.0
            x0 = x1 - 0.2
            col = (0.35, 0.68, 1.0)
        a = smooth(-1.4, -0.7, x1) * (1 - smooth(4.6, 5.6, x1))
        if a <= 0.0 or x0 >= x1:
            ob.hide_render = True
            continue
        p1, p0 = flow_point(i, x1, core), flow_point(i, x0, core)
        d = p1 - p0
        ob.hide_render = False
        ob.location = p0
        ob.rotation_quaternion = Vector((1, 0, 0)).rotation_difference(d.normalized())
        ob.scale = (d.length, 1.0, 1.0)
        ob.color = (col[0], col[1], col[2], a)


# ------------------------------------------------------------------ camera, anh sang, the gioi
# (t, phuong vi, do cao, khoang cach, tam X, tam Y, tam Z, muc xoay "up" sang -X, tieu cu)
CAM_KEYS = [
    (0.0, 196, 5, 2.25, 0.78, 0, 0.02, 0.0, 30),
    (4.2, 203, 8, 3.7, 0.75, 0, 0.0, 0.0, 30),
    (6.8, 236, 20, 6.3, 1.7, 0, 0.0, 0.0, 32),
    (8.8, 256, 15, 7.0, 2.1, 0, 0.0, 0.35, 32),
    (10.4, 270, 12, 6.2, 2.47, 0, 0.0, 1.0, 32),
    (13.2, 270, 27, 6.1, 2.5, 0, 0.0, 1.0, 32),
    (16.0, 270, 42, 6.0, 2.45, 0, 0.0, 1.0, 32),
    (18.6, 290, 30, 6.6, 2.25, 0, 0.0, 0.45, 32),
    (21.2, 318, 20, 5.0, 2.9, 0, 0.0, 0.0, 32),
    (25.0, 300, 24, 6.8, 2.1, 0, 0.0, 0.3, 32),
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


def look_quat(P, T, U):
    f = (T - P).normalized()
    r = f.cross(U).normalized()
    u = r.cross(f)
    M3 = Matrix(((r.x, u.x, -f.x), (r.y, u.y, -f.y), (r.z, u.z, -f.z)))
    return M3.to_quaternion()


def cam_state(t):
    az, el, d, tx, ty, tz, upm, lens = (float(v) for v in interp_keys(t, CAM_KEYS))
    az, el = math.radians(az), math.radians(el)
    T = Vector((tx, ty, tz))
    P = T + d * Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    U = (Vector((0, 0, 1)) * (1 - upm) + Vector((-1, 0, 0)) * upm).normalized()
    return P, T, U, lens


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


def build_world_lights_camera():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputWorld")
    mix = N.new("ShaderNodeMixShader")
    lp = N.new("ShaderNodeLightPath")
    tc = N.new("ShaderNodeTexCoord")
    # nen cho tia camera: toi, sang nhe o giua (gradient theo toa do man hinh)
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Window"], sep.inputs[0])

    def mth(op, a, vb=None, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        L.new(a, n.inputs[0])
        if b is not None:
            L.new(b, n.inputs[1])
        else:
            n.inputs[1].default_value = vb
        return n.outputs[0]

    dx = mth('MULTIPLY', mth('SUBTRACT', sep.outputs["X"], 0.5), 0.5625)
    dy = mth('SUBTRACT', sep.outputs["Y"], 0.56)
    dist = mth('SQRT', mth('ADD', mth('MULTIPLY', dx, b=dx), b=mth('MULTIPLY', dy, b=dy)), 0.0)
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.032, 0.044, 0.072, 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (0.003, 0.004, 0.007, 1)
    L.new(dist, ramp.inputs["Fac"])
    bg_cam = N.new("ShaderNodeBackground")
    L.new(ramp.outputs["Color"], bg_cam.inputs["Color"])
    # moi truong cho phan xa kim loai: tran sang, day toi (kieu studio)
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
    r2.color_ramp.elements[1].color = (0.17, 0.18, 0.2, 1)
    e = r2.color_ramp.elements.new(0.5)
    e.color = (0.03, 0.034, 0.042, 1)
    L.new(sock(mr.outputs, "Result"), r2.inputs["Fac"])
    bg_env = N.new("ShaderNodeBackground")
    L.new(r2.outputs["Color"], bg_env.inputs["Color"])
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    L.new(bg_env.outputs[0], mix.inputs[1])
    L.new(bg_cam.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])

    # den
    S['key'] = area_light("key", 3.0, (1.0, 0.95, 0.88), 1000)
    rim = area_light("rim", 5.0, (0.55, 0.7, 1.0), 2600)
    rim.location = (2.2, 6.0, 3.5)
    rim.rotation_quaternion = look_quat(Vector(rim.location), Vector((2.2, 0, 0)), Vector((0, 0, 1)))
    rim2 = area_light("rim_warm", 4.0, (1.0, 0.72, 0.45), 900)
    rim2.location = (4.8, 3.5, -3.0)
    rim2.rotation_quaternion = look_quat(Vector(rim2.location), Vector((2.2, 0, 0)), Vector((0, 0, 1)))
    top = area_light("top", 8.0, (1.0, 1.0, 1.0), 900)
    top.location = (2.0, -1.0, 6.5)
    top.rotation_quaternion = look_quat(Vector(top.location), Vector((2.0, 0, 0)), Vector((1, 0, 0)))
    S['sweep'] = area_light("sweep", 3.0, (1.0, 0.97, 0.92), 0.0, size_y=0.18)

    cd = bpy.data.cameras.new("cam")
    cd.sensor_width = 36.0
    cd.sensor_fit = 'AUTO'
    cd.clip_start = 0.05
    cd.clip_end = 100.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = float(os.environ.get("FSTOP", "100"))
    cd.dof.use_dof = cd.dof.aperture_fstop < 50
    cam = link(bpy.data.objects.new("cam", cd))
    cam.rotation_mode = 'QUATERNION'
    sc.camera = cam
    S['cam'] = cam


# ------------------------------------------------------------------ hoat canh
def omega(t):
    """toc do truc LP (vong/giay)"""
    return 0.06 + 0.24 * smooth(0.0, 4.0, t) - 0.1 * smooth(9.0, 10.5, t) + 0.1 * smooth(16.5, 18.5, t)


_ANG = None


def spool_angles(t):
    global _ANG
    if _ANG is None:
        dt = 1.0 / (FPS * 8)
        ts = np.arange(0, DUR + 1.0, dt)
        w = np.array([omega(x) for x in ts]) * TAU
        _ANG = (ts, np.concatenate([[0.0], np.cumsum(w[:-1] * dt)]))
    lp = float(np.interp(t, _ANG[0], _ANG[1]))
    return {"LP": lp, "IP": 1.2 * lp + 0.4, "HP": -1.45 * lp + 1.1}


def key_rotations():
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception:
        pass
    for f in range(-2, NF + 3):
        a = spool_angles(f / FPS)
        for key, (e, spool) in S['ROT'].items():
            e.rotation_euler = (a[spool], 0.0, 0.0)
            e.keyframe_insert("rotation_euler", index=0, frame=f)


def apply_state(t):
    sc = bpy.context.scene
    offs = {}
    for m in MODS:
        a = smoother(9.6 + DEL[m], 9.6 + DEL[m] + 1.5, t)
        b = smoother(16.3 + 0.6 * DEL[m], 16.3 + 0.6 * DEL[m] + 1.6, t)
        offs[m] = OFF[m] * (a - b)
        S['MOD'][m].location = (offs[m], 0.0, 0.0)
    for name, (ob, x0, x1, m0, m1) in S['shafts'].items():
        f, r = x0 + offs[m0], x1 + offs[m1]
        ob.location = (f, 0.0, 0.0)
        ob.scale = (r - f, 1.0, 1.0)
    # vo ngoai: mo dan + no ra khi tach cum, tro lai khi rap
    fb = clamp01(1 - smoother(8.9, 9.9, t) + smoother(17.9, 19.0, t))
    sr = 1 + 0.45 * (1 - fb)
    S['BYP'].scale = (1.0, sr, sr)
    for mt in S['fade_mats']:
        mt.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = fb
    for ob in S['byp_objs']:
        ob.hide_render = fb < 0.01
    # tam che bay ra (mo canh cat)
    for ob, t0 in S['panels']:
        p = clamp01((t - t0) / 1.3)
        e = p * p
        ob.location = RADIAL * (3.6 * e)
        ob.rotation_euler = (0.35 * e, 0.0, 0.0)
        ob.hide_render = p >= 1.0
    # lua buong dot
    run = smooth(5.6, 7.0, t)
    S['flame_w'].default_value = t * 1.7
    S['flame_k'].default_value = (3.0 + 11.0 * run) * (0.85 + 0.15 * math.sin(t * 23.0) * math.sin(t * 7.3 + 1.0))
    # vet dong khi
    amt = smooth(6.6, 7.6, t) * (1 - smooth(9.0, 9.8, t)) + smooth(19.0, 20.0, t) * (1 - smooth(24.0, 24.9, t))
    update_streaks(t, amt)
    # camera
    P, T, U, lens = cam_state(t)
    cam = S['cam']
    cam.location = P
    cam.rotation_quaternion = look_quat(P, T, U)
    cam.data.lens = lens
    cam.data.dof.focus_distance = (T - P).length
    # den chinh di theo camera (lech len tren - sang trai)
    f = (T - P).normalized()
    r = f.cross(U).normalized()
    u = r.cross(f)
    d = max((T - P).length, 4.8)
    PL = T - f * d + u * (0.55 * d) - r * (0.5 * d)
    key = S['key']
    key.location = PL
    key.rotation_quaternion = look_quat(PL, T, Vector((0, 0, 1)) if abs(f.z) < 0.9 else Vector((1, 0, 0)))
    key.data.energy = 30.0 * (PL - T).length ** 2
    # den quet doc truc khi cac cum tach roi
    sw = smooth(11.4, 11.9, t) * (1 - smooth(15.8, 16.3, t))
    xs = lerp(-0.7, 6.0, clamp01((t - 11.5) / 4.6))
    cdir = Vector((0.0, P.y, P.z)).normalized()
    PS = Vector((xs, 0, 0)) + cdir * 1.5 + u * 0.3
    sweep = S['sweep']
    sweep.location = PS
    sweep.rotation_quaternion = look_quat(PS, Vector((xs, 0, 0)), Vector((1, 0, 0)))
    sweep.data.energy = 260.0 * sw
    sweep.hide_render = sw < 1e-3
    sc.render.use_motion_blur = S.get('mb', True) and t >= 4.9
    # mo dau / ket thuc
    fade = smooth(0.0, 1.0, t) * (1 - smooth(24.0, 24.95, t))
    base = lerp(-0.35, 0.3, smooth(3.0, 6.5, t))
    sc.view_settings.exposure = base + math.log2(max(fade, 1e-3))


# ------------------------------------------------------------------ render
def setup_render(args):
    sc = bpy.context.scene
    rx, ry = (int(v) for v in args.res.split("x"))
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = args.spp
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.05
    cy.adaptive_min_samples = max(4, args.spp // 3)
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_quality = 'BALANCED'
    cy.denoising_prefilter = 'FAST'
    cy.max_bounces = 4
    cy.diffuse_bounces = 1
    cy.glossy_bounces = int(os.environ.get("GLOSSY", "1"))
    cy.transmission_bounces = 0
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 15
    sc.render.use_motion_blur = args.mb
    S['mb'] = bool(args.mb)
    sc.render.motion_blur_shutter = 0.6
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
    ap.add_argument("--res", default="720x1280")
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
    build_streaks(M)
    build_world_lights_camera()
    setup_render(args)
    dev = setup_device(args.device)
    print(f"device: {dev}", flush=True)
    key_rotations()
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
