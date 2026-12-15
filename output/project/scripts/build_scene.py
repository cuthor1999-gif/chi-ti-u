"""Dựng file Blender cho TRẬN CHI LĂNG 1427.

Chạy:  python build_scene.py      (python có module bpy 5.x, numpy, pillow)
Tạo:   chilang_1427.blend (cảnh WORLD: bản đồ 2.5D + quân đội + hiệu ứng;
       cảnh EDIT: dựng phim VSE = ảnh render + chữ tiếng Việt + âm thanh)
"""
import sys, math, json
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import geo
import chilang_runtime as RTm

ROOT = HERE.parent
TEX = ROOT / "assets" / "textures"
FONTS = ROOT / "assets" / "fonts"
BLEND = ROOT / "chilang_1427.blend"

RTm._RT = RTm.Runtime(ROOT)
rt = RTm._RT
W = rt.W

# ------------------------------------------------------------------ cảnh
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "WORLD"
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.fps = 30
sc.frame_start, sc.frame_end = 1, 1800
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.film_transparent = False
try:
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
except Exception as ex:
    print("view transform:", ex)
ee = sc.eevee
ee.taa_render_samples = 3
for a in ("use_shadows", "use_raytracing", "use_gtao", "use_volumetric_shadows", "use_fast_gi"):
    if hasattr(ee, a): setattr(ee, a, False)
sc.render.filter_size = 1.6
world = bpy.data.worlds.new("World"); sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[1].default_value = 1.0
_wn = world.node_tree.nodes; _wl = world.node_tree.links
_tc = _wn.new("ShaderNodeTexCoord"); _sp = _wn.new("ShaderNodeSeparateXYZ"); _wl.new(_tc.outputs["Generated"], _sp.inputs[0])
_mr = _wn.new("ShaderNodeMapRange"); _mr.interpolation_type = "SMOOTHSTEP"; _mr.inputs[1].default_value = -0.45; _mr.inputs[2].default_value = 0.0
_wl.new(_sp.outputs[2], _mr.inputs[0])
_mx = _wn.new("ShaderNodeMix"); _mx.data_type = "RGBA"
_mx.inputs[6].default_value = (0.035, 0.025, 0.018, 1); _mx.inputs[7].default_value = (0.80, 0.70, 0.55, 1)
_wl.new(_mr.outputs[0], _mx.inputs[0]); _wl.new(_mx.outputs[2], bg.inputs[0])

def coll(name):
    c = bpy.data.collections.new(name); sc.collection.children.link(c); return c
C_TER, C_ARMY, C_FX, C_UI = coll("Terrain"), coll("Army"), coll("FX"), coll("UI")

# ------------------------------------------------------------------ node helpers
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree; self.nt.nodes.clear(); self.x = 0
    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k.startswith("i_"):
                key = k[2:]
                idx = int(key) if key.isdigit() else key
                node.inputs[idx].default_value = v
            else:
                setattr(node, k, v)
        return node
    def l(self, a, b):
        self.nt.links.new(a, b)
    def math(self, op, a, b=None, c=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: self.l(v, m.inputs[i])
        return m.outputs[0]
    def mixc(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="RGBA")
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)): sock.default_value = v
            elif isinstance(v, tuple): sock.default_value = v
            else: self.l(v, sock)
        return m.outputs[2]
    def vmath(self, op, a, b=None):
        m = self.n("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, tuple): m.inputs[i].default_value = v
            else: self.l(v, m.inputs[i])
        return m

# ------------------------------------------------------------------ nhóm khí quyển (sương theo khoảng cách)
atm = bpy.data.node_groups.new("ATM", "ShaderNodeTree")
atm.interface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
atm.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat").default_value = 1.0
atm.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
gi = atm.nodes.new("NodeGroupInput"); go = atm.nodes.new("NodeGroupOutput")
for nm, v in (("fog_start", 20.0), ("fog_end", 120.0), ("time", 0.0), ("fog_max", 0.78)):
    vn = atm.nodes.new("ShaderNodeValue"); vn.name = nm; vn.label = nm; vn.outputs[0].default_value = v
camd = atm.nodes.new("ShaderNodeCameraData")
mr = atm.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
atm.links.new(camd.outputs["View Distance"], mr.inputs[0])
atm.links.new(atm.nodes["fog_start"].outputs[0], mr.inputs[1]); atm.links.new(atm.nodes["fog_end"].outputs[0], mr.inputs[2])
mm = atm.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"
atm.links.new(mr.outputs[0], mm.inputs[0]); atm.links.new(atm.nodes["fog_max"].outputs[0], mm.inputs[1])
mm2 = atm.nodes.new("ShaderNodeMath"); mm2.operation = "MULTIPLY"
atm.links.new(mm.outputs[0], mm2.inputs[0]); atm.links.new(gi.outputs[1], mm2.inputs[1])
mix = atm.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
atm.links.new(mm2.outputs[0], mix.inputs[0]); atm.links.new(gi.outputs[0], mix.inputs[6])
mix.inputs[7].default_value = (0.80, 0.70, 0.55, 1.0)
atm.links.new(mix.outputs[2], go.inputs[0])

def atm_node(nb, color, amount=1.0):
    g = nb.n("ShaderNodeGroup"); g.node_tree = atm
    nb.l(color, g.inputs[0]); g.inputs[1].default_value = amount
    return g.outputs[0]

def out_emit(nb, color, alpha=None):
    em = nb.n("ShaderNodeEmission", i_Strength=1.0); nb.l(color, em.inputs[0])
    o = nb.n("ShaderNodeOutputMaterial")
    if alpha is None:
        nb.l(em.outputs[0], o.inputs[0]); return
    tr = nb.n("ShaderNodeBsdfTransparent"); ms = nb.n("ShaderNodeMixShader")
    if isinstance(alpha, float): ms.inputs[0].default_value = alpha
    else: nb.l(alpha, ms.inputs[0])
    nb.l(tr.outputs[0], ms.inputs[1]); nb.l(em.outputs[0], ms.inputs[2]); nb.l(ms.outputs[0], o.inputs[0])

def new_mat(name, blended=False):
    m = bpy.data.materials.new(name)
    if blended:
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m

def load_img(name, colorspace="sRGB"):
    im = bpy.data.images.load(str(TEX / name)); im.colorspace_settings.name = colorspace
    return im

# ------------------------------------------------------------------ vật liệu địa hình
img_reg = load_img("map_region.jpg"); img_det = load_img("map_detail.jpg")
rx0, rx1, ry0, ry1 = geo.ext_xy(geo.REGION); dx0, dx1, dy0, dy1 = geo.ext_xy(geo.DETAIL)
m_ter = new_mat("Terrain"); nb = NB(m_ter)
tc = nb.n("ShaderNodeTexCoord"); sp = nb.n("ShaderNodeSeparateXYZ"); nb.l(tc.outputs["Object"], sp.inputs[0])
def uvfor(x0, x1, y0, y1):
    u = nb.math("MULTIPLY", nb.math("SUBTRACT", sp.outputs[0], x0), 1 / (x1 - x0))
    v = nb.math("MULTIPLY", nb.math("SUBTRACT", sp.outputs[1], y0), 1 / (y1 - y0))
    cv = nb.n("ShaderNodeCombineXYZ"); nb.l(u, cv.inputs[0]); nb.l(v, cv.inputs[1]); return cv.outputs[0], u, v
uvr, _, _ = uvfor(rx0, rx1, ry0, ry1); uvd, ud, vd = uvfor(dx0, dx1, dy0, dy1)
tr_ = nb.n("ShaderNodeTexImage", image=img_reg, extension="EXTEND", interpolation="Linear"); nb.l(uvr, tr_.inputs[0])
td_ = nb.n("ShaderNodeTexImage", image=img_det, extension="EXTEND", interpolation="Linear"); nb.l(uvd, td_.inputs[0])
# mặt nạ vùng chi tiết (mềm 3%)
def edge(t):
    a = nb.math("MULTIPLY", t, 1 / 0.04, clamp=True)
    b = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, t), 1 / 0.04, clamp=True)
    return nb.math("MULTIPLY", a, b)
mask = nb.math("MULTIPLY", edge(ud), edge(vd))
col = nb.mixc(mask, tr_.outputs[0], td_.outputs[0])
# bóng mây trôi
cn = nb.n("ShaderNodeTexNoise", i_Scale=1.0, i_Detail=3.0, i_Roughness=0.55)
cn.noise_dimensions = "3D"
ts = nb.n("ShaderNodeValue"); ts.name = "dummy"
drv_time = nb.n("ShaderNodeGroup");
cv = nb.n("ShaderNodeCombineXYZ")
nb.l(nb.math("MULTIPLY", sp.outputs[0], 0.045), cv.inputs[0]); nb.l(nb.math("MULTIPLY", sp.outputs[1], 0.045), cv.inputs[1])
nb.l(cv.outputs[0], cn.inputs[0])
cf = nb.n("ShaderNodeMapRange", i_1=0.48, i_2=0.66, i_3=1.0, i_4=0.80, interpolation_type="SMOOTHSTEP"); nb.l(cn.outputs[0], cf.inputs[0])
col2 = nb.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); col2.inputs[0].default_value = 1.0
nb.l(col, col2.inputs[6]); cvv = nb.n("ShaderNodeCombineColor"); nb.l(cf.outputs[0], cvv.inputs[0]); nb.l(cf.outputs[0], cvv.inputs[1]); nb.l(cf.outputs[0], cvv.inputs[2])
nb.l(cvv.outputs[0], col2.inputs[7])
nb.nt.nodes.remove(drv_time); nb.nt.nodes.remove(ts)
out_emit(nb, atm_node(nb, col2.outputs[2]))

# ------------------------------------------------------------------ lưới địa hình (chia khối để camera loại bỏ phần ngoài khung)
t = np.load(ROOT / "assets" / "data" / "terrain.npz")
xs, ys, Z = t["xs"], t["ys"], t["Z"]
CH = 118
def make_chunk(i0, i1, j0, j1, name):
    sx = xs[j0:j1 + 1]; sy = ys[i0:i1 + 1]
    X, Y = np.meshgrid(sx, sy); ZZ = Z[i0:i1 + 1, j0:j1 + 1]
    nx, ny = len(sx), len(sy)
    V = np.stack([X, Y, ZZ], -1).reshape(-1, 3).astype(np.float32)
    a = np.arange(nx * ny).reshape(ny, nx)
    q = np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], -1).reshape(-1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
    nq = len(q) // 4
    me.loops.add(len(q)); me.loops.foreach_set("vertex_index", q.astype(np.int32))
    me.polygons.add(nq); me.polygons.foreach_set("loop_start", (np.arange(nq) * 4).astype(np.int32))
    me.update(calc_edges=True); me.validate(verbose=False)
    me.materials.append(m_ter)
    ob = bpy.data.objects.new(name, me); C_TER.objects.link(ob)
    return ob
k = 0
for i0 in range(0, len(ys) - 1, CH):
    for j0 in range(0, len(xs) - 1, CH):
        make_chunk(i0, min(i0 + CH, len(ys) - 1), j0, min(j0 + CH, len(xs) - 1), f"Terrain_{k:03d}"); k += 1
print("terrain chunks", k)

# ------------------------------------------------------------------ mesh tiện ích
def mesh_obj(name, V, Fc, collection, mat=None, uv=None, colors=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in np.asarray(V, float)], [], [tuple(f) for f in Fc])
    if uv is not None:
        ul = me.uv_layers.new(name="UV")
        ul.data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    if colors is not None:
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", np.asarray(colors, np.float32).ravel())
    if mat: me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); collection.objects.link(ob)
    return ob

def tile_faces(Ft, nv, count):
    out = []
    for i in range(count):
        o = i * nv
        out += [tuple(v + o for v in f) for f in Ft]
    return out

# ------------------------------------------------------------------ quân đội
m_tok = new_mat("Token"); nb = NB(m_tok)
at = nb.n("ShaderNodeAttribute", attribute_name="Col")
geo_n = nb.n("ShaderNodeNewGeometry")
dp = nb.vmath("DOT_PRODUCT", geo_n.outputs["Normal"], (-0.45, 0.35, 0.82))
lt = nb.math("MULTIPLY_ADD", dp.outputs["Value"], 0.42, 0.66)
lt = nb.math("MAXIMUM", lt, 0.35)
cm = nb.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); cm.inputs[0].default_value = 1.0
nb.l(at.outputs["Color"], cm.inputs[6]); ccol = nb.n("ShaderNodeCombineColor")
for i in range(3): nb.l(lt, ccol.inputs[i])
nb.l(ccol.outputs[0], cm.inputs[7])
out_emit(nb, atm_node(nb, cm.outputs[2], 0.85))

tV, tF = rt.tok_V, rt.tok_F
def army_obj(name, n, base, light):
    V = np.tile(tV, (n, 1)); Fc = tile_faces(tF, len(tV), n)
    cols = []
    for i in range(n):
        for vi, v in enumerate(tV):
            if vi >= 19: cols.append((0.75, 0.72, 0.66, 1))       # giáo
            elif v[2] > 0.045: cols.append(light)
            else: cols.append(base)
    return mesh_obj(name, V, Fc, C_ARMY, m_tok, colors=cols)
nm = rt.Fo.m_rows * rt.Fo.m_cols
army_obj("Army_Minh", nm, RTm.MINH_BLUE, (0.26, 0.34, 0.52, 1))
nl = rt.Fo.d_rows * rt.Fo.d_cols + len(rt.Fo.amb)
army_obj("Army_LamSon", nl, RTm.LAM_RED, (0.98, 0.58, 0.16, 1))

# ------------------------------------------------------------------ cờ
img_flag = load_img("flag_atlas.png")
m_flag = new_mat("Flag"); nb = NB(m_flag)
uvn = nb.n("ShaderNodeUVMap", uv_map="UV")
tf = nb.n("ShaderNodeTexImage", image=img_flag, interpolation="Linear"); nb.l(uvn.outputs[0], tf.inputs[0])
geo_n = nb.n("ShaderNodeNewGeometry")
dp = nb.vmath("DOT_PRODUCT", geo_n.outputs["Normal"], (-0.45, 0.35, 0.82))
lt = nb.math("MULTIPLY_ADD", nb.math("ABSOLUTE", dp.outputs["Value"]), 0.35, 0.72)
cm = nb.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); cm.inputs[0].default_value = 1.0
nb.l(tf.outputs[0], cm.inputs[6]); ccol = nb.n("ShaderNodeCombineColor")
for i in range(3): nb.l(lt, ccol.inputs[i])
nb.l(ccol.outputs[0], cm.inputs[7])
alpha = nb.math("GREATER_THAN", tf.outputs["Alpha"], 0.5)
out_emit(nb, atm_node(nb, cm.outputs[2], 0.8), alpha)

fV, fF, fUV, fnp = rt.flag_V, rt.flag_F, rt.flag_UV, rt.flag_np
nflags = rt.Fl.n
Vall = np.tile(fV, (nflags, 1)); Fall = tile_faces(fF, len(fV), nflags)
UVall = []
for it in rt.Fl.items:
    side = it["side"]
    for face_uv in fUV:
        for (u, v) in face_uv:
            if (u, v) == (0.99, 0.01): UVall.append(((side + 0.5) / 3, 0.06))
            else: UVall.append(((side + u * 0.98 + 0.01) / 3, 0.2 + 0.8 * v))
mesh_obj("Flags", Vall, Fall, C_ARMY, m_flag, uv=UVall)

# ------------------------------------------------------------------ bụi khói
img_puff = load_img("puff.png")
m_dust = new_mat("Dust", blended=True); nb = NB(m_dust)
uvn = nb.n("ShaderNodeUVMap", uv_map="UV")
tp = nb.n("ShaderNodeTexImage", image=img_puff); nb.l(uvn.outputs[0], tp.inputs[0])
at = nb.n("ShaderNodeAttribute", attribute_name="Col")
a = nb.math("MULTIPLY", tp.outputs["Alpha"], at.outputs["Alpha"])
out_emit(nb, atm_node(nb, at.outputs["Color"], 0.7), a)
nd = rt.Du.N
V = np.zeros((nd * 4, 3)); Fc = [(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3) for i in range(nd)]
uv = [(0, 0), (1, 0), (1, 1), (0, 1)] * nd
mesh_obj("Dust", V, Fc, C_FX, m_dust, uv=uv, colors=np.ones((nd * 4, 4)))

# ------------------------------------------------------------------ tên bay
m_vol = new_mat("Volley", blended=True); nb = NB(m_vol)
_rgb = nb.n("ShaderNodeRGB"); _rgb.outputs[0].default_value = (1.0, 0.92, 0.75, 1)
out_emit(nb, _rgb.outputs[0], 0.9)
nv = rt.Vo.N
mesh_obj("Volley", np.zeros((nv * 4, 3)), [(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3) for i in range(nv)], C_FX, m_vol)

# ------------------------------------------------------------------ vật liệu UI (màu & alpha theo object color)
def ui_mat(name, fog=0.0):
    m = new_mat(name, blended=True); nb = NB(m)
    oi = nb.n("ShaderNodeObjectInfo")
    c = oi.outputs["Color"]
    if fog > 0: c = atm_node(nb, c, fog)
    out_emit(nb, c, oi.outputs["Alpha"])
    return m
m_ui = ui_mat("UI"); m_ui_fog = ui_mat("UI_fog", 0.5)

# ruy băng mũi tên: gradient + nét đứt + viền
m_rib = new_mat("Ribbon", blended=True); nb = NB(m_rib)
oi = nb.n("ShaderNodeObjectInfo"); uvn = nb.n("ShaderNodeUVMap", uv_map="UV"); spu = nb.n("ShaderNodeSeparateXYZ"); nb.l(uvn.outputs[0], spu.inputs[0])
lv = nb.n("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="Lv")
dsh = nb.n("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="dash")
s_abs = nb.math("MULTIPLY", spu.outputs[0], lv.outputs["Factor"])
per = nb.math("DIVIDE", s_abs, nb.math("MAXIMUM", nb.math("MULTIPLY", dsh.outputs["Factor"], 1.0), 0.001))
fr = nb.math("FRACT", per)
dashmask = nb.math("LESS_THAN", fr, 0.55)
isd = nb.math("GREATER_THAN", dsh.outputs["Factor"], 0.0)
dm = nb.math("MAXIMUM", dashmask, nb.math("SUBTRACT", 1.0, isd))
grad = nb.math("ADD", 0.45, nb.math("MULTIPLY", spu.outputs[0], 0.55))
edgev = nb.math("ABSOLUTE", nb.math("SUBTRACT", spu.outputs[1], 0.5))
edgec = nb.math("GREATER_THAN", edgev, 0.36)
colr = nb.mixc(nb.math("MULTIPLY", edgec, 0.55), oi.outputs["Color"], (0.05, 0.03, 0.02, 1))
al = nb.math("MULTIPLY", nb.math("MULTIPLY", oi.outputs["Alpha"], grad), dm)
out_emit(nb, colr, al)

M = 140
for rb in rt.RB:
    V = np.zeros((2 * (M + 1) + 3, 3))
    Fc = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(M)] + [(2 * (M + 1), 2 * (M + 1) + 1, 2 * (M + 1) + 2)]
    uvs = []
    for i in range(M):
        u0, u1 = i / M, (i + 1) / M
        uvs += [(u0, 0), (u0, 1), (u1, 1), (u1, 0)]
    uvs += [(1, 0), (1, 1), (1, 0.5)]
    o = mesh_obj(rb.name, V, Fc, C_FX, m_rib, uv=uvs)
    o["M"] = M; o["Lv"] = 1.0; o["dash"] = (0.45 if rb.width < 0.5 else 3.0) if rb.dashed else 0.0
    o.color = rb.color

# vòng ghim mặt đất
ang = np.linspace(0, 2 * np.pi, 49)[:-1]
ringV = np.concatenate([np.stack([np.cos(ang), np.sin(ang), 0 * ang], 1), np.stack([np.cos(ang) * 0.72, np.sin(ang) * 0.72, 0 * ang], 1)])
ringF = [(i, (i + 1) % 48, 48 + (i + 1) % 48, 48 + i) for i in range(48)]
for key, place, rpx, f0, f1, colr in RTm.PINS:
    o = mesh_obj("PIN_" + key, ringV, ringF, C_UI, m_ui_fog); o.color = colr + (1.0,)

# ------------------------------------------------------------------ nhãn chữ
fonts = {"sans": bpy.data.fonts.load(str(FONTS / "BeVietnamPro-ExtraBold.ttf")),
         "sansm": bpy.data.fonts.load(str(FONTS / "BeVietnamPro-SemiBold.ttf")),
         "serif": bpy.data.fonts.load(str(FONTS / "PlayfairDisplay-Black.ttf"))}
STY = {  # nền, chữ, viền
    "pin":     ((0.07, 0.05, 0.04, 0.82), (0.98, 0.92, 0.78)),
    "pin_red": ((0.62, 0.10, 0.05, 0.90), (1.0, 0.95, 0.82)),
    "blue":    ((0.08, 0.13, 0.27, 0.88), (0.92, 0.94, 1.0)),
    "red":     ((0.66, 0.11, 0.05, 0.90), (1.0, 0.95, 0.82)),
    "sub":     (None, (1.0, 0.95, 0.85)),
    "ink":     (None, (0.12, 0.07, 0.04)),
    "map":     (None, (0.28, 0.16, 0.08)),
}
def rounded_rect(w, h, r, n=6):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cx + r * math.cos(a), cy + r * math.sin(a), 0))
    return pts

for key, text, font, px, anc, lift, f0, f1, style in RTm.LABELS:
    plate_c, txt_c = STY[style]
    e = bpy.data.objects.new("LBL_" + key, None); C_UI.objects.link(e); e.empty_display_size = 0.5
    cu = bpy.data.curves.new("TXT_" + key, "FONT"); cu.body = text; cu.font = fonts[font]
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0
    cu.space_character = 1.12 if style == "map" else 1.04
    if style == "map":
        size_km = px / 8.0; cu.size = size_km; cu.space_character = 1.25
    to = bpy.data.objects.new("TXT_" + key, cu); C_UI.objects.link(to); to.parent = e
    to.data.materials.append(m_ui); to.color = txt_c + (1.0,)
    bpy.context.view_layer.update()
    dims = to.dimensions.copy()
    if style == "sub":
        sh = bpy.data.objects.new("TXS_" + key, cu); C_UI.objects.link(sh); sh.parent = e
        sh.location = (0.04, -0.04, -0.01); sh.color = (0.02, 0.01, 0.0, 1.0)
        sh.data.materials.append(m_ui)
    if plate_c is not None:
        pw, ph = dims.x + 0.9, max(dims.y, 0.75) + 0.55
        pv = rounded_rect(pw, ph, 0.18)
        po = mesh_obj("PLT_" + key, pv, [tuple(range(len(pv)))], C_UI, m_ui); po.parent = e
        po.location = (0, 0.02, -0.02); po.color = plate_c; po["base_a"] = plate_c[3]
        # vạch nhấn dưới
        bar = mesh_obj("BAR_" + key, [(-pw / 2 + 0.18, -ph / 2, -0.01), (pw / 2 - 0.18, -ph / 2, -0.01), (pw / 2 - 0.18, -ph / 2 + 0.09, -0.01), (-pw / 2 + 0.18, -ph / 2 + 0.09, -0.01)],
                       [(0, 1, 2, 3)], C_UI, m_ui)
        bar.parent = e; bar.color = (0.90, 0.68, 0.25, 1.0) if style in ("pin", "blue") else (1.0, 0.85, 0.45, 1.0)
        st = mesh_obj("STEM_" + key, [(0, 0, 0)] * 4, [(0, 1, 2, 3)], C_UI, m_ui)
        st.color = (0.95, 0.88, 0.70, 0.9) if style != "blue" else (0.75, 0.82, 0.95, 0.9)
        st["base_a"] = 0.9

# ------------------------------------------------------------------ thành trì (biểu tượng tầm vùng)
def citadel(name, roof):
    parts = []
    def box(cx, cy, cz, sx, sy, sz, col):
        v0 = len(parts)
        for dz in (0, sz):
            for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                parts.append(((cx + dx * sx / 2, cy + dy * sy / 2, cz + dz), col))
        return [(v0 + a, v0 + b, v0 + c, v0 + d) for a, b, c, d in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
    F = []
    wall = (0.74, 0.66, 0.52, 1); dark = (0.40, 0.34, 0.27, 1)
    L = 2.0; th = 0.16; hgt = 0.35
    F += box(0, L / 2, 0, L, th, hgt, wall); F += box(0, -L / 2, 0, L, th, hgt, wall)
    F += box(L / 2, 0, 0, th, L, hgt, wall); F += box(-L / 2, 0, 0, th, L, hgt, wall)
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            F += box(sx_ * L / 2, sy_ * L / 2, 0, 0.34, 0.34, 0.55, dark)
            F += box(sx_ * L / 2, sy_ * L / 2, 0.55, 0.42, 0.42, 0.12, roof)
    F += box(0, 0, 0, 0.7, 0.5, 0.45, wall); F += box(0, 0, 0.45, 0.85, 0.65, 0.18, roof)
    F += box(0, -L / 2, 0.35, 0.5, 0.22, 0.22, roof)
    V = [p for p, c in parts]; C = [c for p, c in parts]
    o = mesh_obj(name, V, F, C_UI, m_tok, colors=C)
    return o
citadel("Citadel_DQ", (0.12, 0.18, 0.36, 1)); citadel("Citadel_DQ6", (0.12, 0.18, 0.36, 1)); citadel("Citadel_XG", (0.70, 0.14, 0.07, 1))

# ------------------------------------------------------------------ sương thung lũng & mây
def fog_mat(name, scale, speed, color, thr, zfac=1.0):
    m = new_mat(name, blended=True); nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord"); spx = nb.n("ShaderNodeSeparateXYZ"); nb.l(tc.outputs["Object"], spx.inputs[0])
    tv = nb.n("ShaderNodeValue"); tv.name = "t"
    drv = tv.outputs[0].driver_add("default_value"); drv.driver.expression = "frame/30"
    cx = nb.math("ADD", spx.outputs[0], nb.math("MULTIPLY", tv.outputs[0], speed))
    cv = nb.n("ShaderNodeCombineXYZ"); nb.l(cx, cv.inputs[0]); nb.l(spx.outputs[1], cv.inputs[1]); nb.l(nb.math("MULTIPLY", tv.outputs[0], speed * 0.6), cv.inputs[2])
    nz = nb.n("ShaderNodeTexNoise", i_Scale=scale, i_Detail=4.0, i_Roughness=0.6); nz.noise_dimensions = "3D"; nb.l(cv.outputs[0], nz.inputs[0])
    mr = nb.n("ShaderNodeMapRange", i_1=thr[0], i_2=thr[1], interpolation_type="SMOOTHSTEP"); nb.l(nz.outputs[0], mr.inputs[0])
    # mờ dần ở mép
    rr = nb.vmath("LENGTH", tc.outputs["Generated"])
    gen = nb.n("ShaderNodeSeparateXYZ"); nb.l(tc.outputs["Generated"], gen.inputs[0])
    ex = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", gen.outputs[0], 0.5)), 2.0))
    ey = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", gen.outputs[1], 0.5)), 2.0))
    edgef = nb.math("POWER", nb.math("MULTIPLY", ex, ey, clamp=True), 0.6)
    oi = nb.n("ShaderNodeObjectInfo")
    al = nb.math("MULTIPLY", nb.math("MULTIPLY", mr.outputs[0], edgef), oi.outputs["Alpha"])
    rgb = nb.n("ShaderNodeRGB"); rgb.outputs[0].default_value = color
    out_emit(nb, atm_node(nb, rgb.outputs[0], 0.5), al)
    return m

def plane(name, cx, cy, z, sx, sy, mat, coll_):
    o = mesh_obj(name, [(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0)], [(0, 1, 2, 3)], coll_, mat)
    o.location = (cx, cy, z); return o
plane("Fog_Valley3", 2.0, 3.0, 0.32, 36, 36, fog_mat("FogMat3", 0.40, 0.05, (0.92, 0.87, 0.79, 1), (0.38, 0.72)), C_FX)
plane("Fog_Valley", 2.0, 3.0, 0.44, 34, 34, fog_mat("FogMat1", 0.32, 0.06, (0.93, 0.88, 0.80, 1), (0.42, 0.75)), C_FX)
plane("Fog_Valley2", 2.0, 3.0, 0.60, 30, 30, fog_mat("FogMat2", 0.22, -0.04, (0.95, 0.90, 0.82, 1), (0.48, 0.80)), C_FX)
plane("Clouds", -24.0, -13.0, 26.0, 175, 175, fog_mat("CloudMat", 0.03, 0.6, (1.0, 0.97, 0.92, 1), (0.45, 0.75)), C_FX)

# ------------------------------------------------------------------ camera (keyframe từng frame)
camd = bpy.data.cameras.new("Cam"); camd.sensor_width = 36.0; camd.sensor_fit = "HORIZONTAL"
cam = bpy.data.objects.new("Camera", camd); sc.collection.objects.link(cam); sc.camera = cam
cam.rotation_mode = "QUATERNION"
for f in range(1, 1801):
    pos, tgt, d, lens, Fv = RTm.cam_state(W, f)
    cam.location = Vector(pos); cam.rotation_quaternion = Vector(Fv).to_track_quat("-Z", "Y")
    camd.lens = lens; camd.clip_start = max(0.01, d * 0.02); camd.clip_end = d * 12 + 300
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f)
    camd.keyframe_insert("lens", frame=f); camd.keyframe_insert("clip_start", frame=f); camd.keyframe_insert("clip_end", frame=f)

# ------------------------------------------------------------------ nhúng runtime vào .blend
txt = bpy.data.texts.new("chilang_runtime.py")
txt.from_string((HERE / "chilang_runtime.py").read_text(encoding="utf-8"))
txt.use_module = True

sc.frame_set(1)
RTm.register()
RTm.update(sc, 1)
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True, relative_remap=True)
print("saved", BLEND)
