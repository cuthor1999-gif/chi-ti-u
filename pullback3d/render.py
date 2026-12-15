"""3D pullback: Fansipan / Hoàng Liên Sơn → all of Northern Vietnam (vertical 9:16).

Real data only — Sentinel-2 2021 cloud-free composite draped on Copernicus DEM — rendered
with OpenGL (headless EGL / Mesa llvmpipe) and encoded to H.264 for iPhone / TikTok / Reels.

    python render.py --preset demo                 # 540x960 @30fps  (light, fast)
    python render.py --preset full                 # 1080x1920 @60fps (final)
    python render.py --preset demo --stills 0,3,6,10   # PNG stills at those seconds
"""
import argparse
import json
import math
import os
import subprocess
import time

os.environ.setdefault("EGL_PLATFORM", "surfaceless")
import moderngl  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import config  # noqa: E402
import shaders  # noqa: E402
from camera import camera_state  # noqa: E402
from geo import R_EARTH, smoothstep  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")

PRESETS = {
    "demo": dict(w=540, h=960, fps=30, samples=4, mesh="demo", tex_div=2, crf=20, x264="medium"),
    "full": dict(w=1080, h=1920, fps=60, samples=4, mesh="full", tex_div=1, crf=16, x264="slow"),
}

LOOK = dict(
    sun=(205.0, 38.0),             # azimuth, elevation (deg) — afternoon light from the SW
    betaR=(5.8e-6, 13.5e-6, 33.1e-6), HR=8000.0, rayleigh_scale=0.55,
    betaM=1.6e-5, HM=1400.0,
    haze=(0.80, 0.865, 0.94),
    zenith_low=(0.30, 0.50, 0.84), zenith_high=(0.05, 0.10, 0.24),
    vignette=0.22,
)


class Renderer:
    def __init__(self, preset):
        self.p = PRESETS[preset]
        self.W, self.H = self.p["w"], self.p["h"]
        self.ctx = moderngl.create_standalone_context(backend="egl")
        ctx = self.ctx
        print("GL:", ctx.info["GL_RENDERER"], flush=True)
        self.terrain = ctx.program(vertex_shader=shaders.TERRAIN_VS, fragment_shader=shaders.TERRAIN_FS)
        self.sky = ctx.program(vertex_shader=shaders.SKY_VS, fragment_shader=shaders.SKY_FS)
        # mesh
        m = np.load(os.path.join(CACHE, f"mesh_{self.p['mesh']}.npz"))
        verts, tris = m["verts"], m["tris"]
        self.vbo = ctx.buffer(verts.astype("f4").tobytes())
        self.ibo = ctx.buffer(tris.astype("u4").tobytes())
        self.vao = ctx.vertex_array(self.terrain, [(self.vbo, "2f 1f 2f", "in_xy", "in_h", "in_g")],
                                    self.ibo, index_element_size=4)
        print(f"mesh: {len(verts):,} verts, {len(tris):,} tris", flush=True)
        quad = np.array([-1, -1, 3, -1, -1, 3], "f4")
        self.sky_vao = ctx.vertex_array(self.sky, [(ctx.buffer(quad.tobytes()), "2f", "in_pos")])
        # nested satellite textures
        self.levels = json.load(open(os.path.join(CACHE, "levels.json")))
        self.tex = []
        for i, name in enumerate(["L0", "L1", "L2", "L3", "L4"]):
            a = np.load(os.path.join(CACHE, f"tex_{name}.npy"))
            d = self.p["tex_div"]
            if d > 1:
                a = a.reshape(a.shape[0] // d, d, a.shape[1] // d, d, 4).mean((1, 3)).astype(np.uint8)
            t = ctx.texture((a.shape[1], a.shape[0]), 4, np.ascontiguousarray(a).tobytes())
            t.build_mipmaps()
            t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            t.anisotropy = 16.0
            t.repeat_x = t.repeat_y = False
            self.tex.append(t)
            lv = self.levels[name]
            self.terrain[f"u_t{i}"].value = i
            band = 0.06 if name != "L4" else 0.01
            self.terrain[f"u_l{i}"].value = (lv["cx"] - lv["size"] / 2, lv["cy"] + lv["size"] / 2, lv["size"], band)
        # framebuffers
        W, H, S = self.W, self.H, self.p["samples"]
        self.fbo_ms = ctx.framebuffer(color_attachments=[ctx.renderbuffer((W, H), 4, samples=S)],
                                      depth_attachment=ctx.depth_renderbuffer((W, H), samples=S))
        self.fbo = ctx.framebuffer(color_attachments=[ctx.renderbuffer((W, H), 4)])
        # constant uniforms
        az, el = map(math.radians, LOOK["sun"])
        sun = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
        self.terrain["u_sun"].value = sun
        common = dict(u_R=R_EARTH, u_betaR=tuple(b * LOOK["rayleigh_scale"] for b in LOOK["betaR"]),
                      u_HR=LOOK["HR"], u_betaM=LOOK["betaM"], u_HM=LOOK["HM"], u_hazeCol=LOOK["haze"],
                      u_res=(W, H), u_vignette=LOOK["vignette"])
        for prog in (self.terrain, self.sky):
            for k, v in common.items():
                if k in prog:
                    prog[k].value = v

    def camera_state(self, t):
        return camera_state(t, self.W, self.H)

    def render(self, t):
        cs = self.camera_state(t)
        ctx = self.ctx
        self.fbo_ms.use()
        ctx.viewport = (0, 0, self.W, self.H)
        ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)
        ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        alt = cs["eye_alt"]
        zen = np.array(LOOK["zenith_low"]) + (np.array(LOOK["zenith_high"]) - np.array(LOOK["zenith_low"])) * float(smoothstep(15e3, 120e3, alt))
        self.sky["u_inv_vp"].write(np.linalg.inv(cs["VPrel"]).T.astype("f4").tobytes())
        self.sky["u_cam"].value = tuple(cs["eye"])
        self.sky["u_cam_alt"].value = alt
        self.sky["u_zenith"].value = tuple(zen)
        self.sky_vao.render()
        ctx.enable(moderngl.DEPTH_TEST)
        for i, tex in enumerate(self.tex):
            tex.use(location=i)
        tp = self.terrain
        tp["u_vp"].write(cs["VPrel"].T.astype("f4").tobytes())
        tp["u_cam"].value = tuple(cs["eye"])
        tp["u_exag"].value = cs["exag"]
        tp["u_shade"].value = float(np.interp(t, [0, 4, 7, 10], [0.55, 0.6, 0.75, 0.8]))
        tp["u_dim"].value = float(smoothstep(5.6, 8.0, t)) * 0.72
        tp["u_sat"].value = 1.0
        tp["u_detail"].value = float(os.environ.get("DETAIL", "1.0"))
        self.vao.render()
        ctx.copy_framebuffer(self.fbo, self.fbo_ms)
        data = self.fbo.read(components=3, alignment=1)
        img = np.frombuffer(data, np.uint8).reshape(self.H, self.W, 3)[::-1]
        return img, cs


def encode_cmd(path, W, H, fps, crf, preset):
    return ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
            "-r", str(fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", "-tag:v", "avc1", path]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="demo", choices=PRESETS)
    ap.add_argument("--stills", default="", help="comma-separated seconds → PNGs instead of video")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-overlay", action="store_true")
    args = ap.parse_args()
    r = Renderer(args.preset)
    ov = None
    if not args.no_overlay:
        import overlay
        ov = overlay.Overlay(r.W, r.H)
    outdir = os.path.join(HERE, "out")
    os.makedirs(outdir, exist_ok=True)
    if args.stills:
        for s in args.stills.split(","):
            t = float(s)
            t0 = time.time()
            img, cs = r.render(t)
            if ov:
                img = ov.draw(img, t, cs)
            path = os.path.join(outdir, f"still_{args.preset}_{t:05.2f}.png")
            Image.fromarray(img).save(path)
            print(f"t={t:5.2f}s dist={cs['dist']/1e3:7.1f}km alt={cs['eye_alt']/1e3:7.1f}km "
                  f"head={cs['heading']:.0f} pitch={cs['pitch']:.0f} → {path} ({time.time()-t0:.2f}s)", flush=True)
        return
    fps = r.p["fps"]
    n = int(round(config.DURATION * fps))
    path = args.out or os.path.join(outdir, f"pullback_hoang_lien_son_{args.preset}.mp4")
    enc = subprocess.Popen(encode_cmd(path, r.W, r.H, fps, r.p["crf"], r.p["x264"]), stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(n):
        t = i / fps
        img, cs = r.render(t)
        if ov:
            img = ov.draw(img, t, cs)
        enc.stdin.write(np.ascontiguousarray(img).tobytes())
        if i % max(1, fps // 2) == 0:
            el = time.time() - t0
            print(f"frame {i+1}/{n}  t={t:5.2f}s  {el:6.1f}s elapsed, eta {el/(i+1)*(n-i-1):6.1f}s", flush=True)
    enc.stdin.close()
    enc.wait()
    print(f"done → {path} in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
