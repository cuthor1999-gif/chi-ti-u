"""2D overlay drawn on every frame: map-anchored Vietnamese labels, glowing national
border, closing title and data credits. Everything is drawn at 2x and downsampled
(anti-aliased), with soft drop shadows so text reads on any terrain."""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config
from build_assets import load_dems, terrain_at
from camera import project
from geo import ll2xy, smoothstep

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

WHITE = (255, 255, 255)
WATER = (186, 222, 255)


def _font(weight, px):
    return ImageFont.truetype(os.path.join(DATA, f"BeVietnamPro-{weight}.ttf"), max(6, int(round(px))))


def fade(t, t_in, t_out=None, d_in=0.5, d_out=0.5):
    a = smoothstep(t_in, t_in + d_in, t)
    if t_out is not None:
        a = a * (1.0 - smoothstep(t_out, t_out + d_out, t))
    return float(a)


# --------------------------------------------------------------------------- content
# (key, lon, lat, text, style, t_in, t_out, extra) — times in seconds
LABELS = [
    ("fansipan", 103.77556, 22.30361, ("FANSIPAN", "3.143 m"), "peak", 0.25, 2.55, {}),
    ("sapa", 103.8439, 22.3364, "Sa Pa", "town", 3.05, 5.0, {}),
    ("hls", 104.02, 22.03, "DÃY HOÀNG LIÊN SƠN", "range", 2.35, 5.4, {}),
    ("songhong", 104.43, 22.06, "Sông Hồng", "water", 3.9, 6.6, {}),
    ("hanoi", 105.8542, 21.0285, "Hà Nội", "capital", 6.1, None, {}),
    ("trungquoc", 104.2, 23.2, "TRUNG QUỐC", "country", 7.4, None, {}),
    ("lao", 104.3, 20.47, "LÀO", "country", 7.4, None, {}),
]
TITLE_T = 7.55
CREDIT = "Dữ liệu thật: ESA WorldCover 2020–2021 (Copernicus Sentinel-2) · Copernicus DEM GLO-30"


class Overlay:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.sc = W / 1080.0
        self.ss = 2  # supersampling factor for the crisp layer
        dems = load_dems()
        self.anchors = {}
        for key, lon, lat, *_ in LABELS:
            x, y = ll2xy(lon, lat)
            h = terrain_at(dems, np.array([x]), np.array([y]), 30.0)[0][0]
            if key == "fansipan":
                h = 3110.0
            self.anchors[key] = (x, y, h)
        self.border = self._load_border(dems)
        s = self.sc * self.ss
        self.f = dict(
            peak=_font("ExtraBold", 66 * s), peak_sub=_font("SemiBold", 40 * s),
            town=_font("SemiBold", 38 * s), capital=_font("Bold", 42 * s),
            range=_font("Bold", 38 * s), water=_font("Medium", 37 * s), country=_font("SemiBold", 34 * s),
            title=_font("ExtraBold", 118 * s), title_sub=_font("Bold", 50 * s), credit=_font("Medium", 19 * s),
        )

    # ---------------------------------------------------------------- data
    def _load_border(self, dems):
        gj = json.load(open(os.path.join(DATA, "ne_10m_admin_0_boundary_lines_land.geojson")))
        lines = []
        for f in gj["features"]:
            p = f["properties"]
            pair = {p.get("ADM0_A3_L"), p.get("ADM0_A3_R")}
            if "VNM" not in pair or not pair & {"CHN", "LAO"}:
                continue
            geom = f["geometry"]
            parts = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
            for part in parts:
                ll = np.array(part)
                if ll[:, 1].max() < 19.0:
                    continue
                x, y = ll2xy(ll[:, 0], ll[:, 1])
                x, y = np.asarray(x), np.asarray(y)
                # densify to ~1.5 km so the line drapes over the relief
                seg = np.hypot(np.diff(x), np.diff(y))
                n = np.maximum(1, np.ceil(seg / 1500).astype(int))
                xs = np.concatenate([np.linspace(x[i], x[i + 1], n[i], endpoint=False) for i in range(len(seg))] + [x[-1:]])
                ys = np.concatenate([np.linspace(y[i], y[i + 1], n[i], endpoint=False) for i in range(len(seg))] + [y[-1:]])
                h = terrain_at(dems, xs, ys, 1500.0)[0] + 150.0
                lines.append((xs, ys, h))
        return lines

    def _extent(self, style, text):
        """Approximate label box around its anchor (left, right, top) in output px."""
        sc, ss = self.sc, self.ss
        if style == "peak":
            w = self.f["peak"].getlength(text[0]) / ss + 7 * sc * len(text[0])
            return w / 2, w / 2, 250 * sc
        if style in ("town", "capital"):
            return 14 * sc, 18 * sc + self.f[style].getlength(text) / ss, 26 * sc
        f = self.f[style]
        em = {"range": 0.16, "water": 0.06, "country": 0.32}[style]
        w = (f.getlength(text) + f.size * em * (len(text) - 1)) / ss
        return w / 2, w / 2, 40 * sc

    # ---------------------------------------------------------------- drawing helpers
    def _tracked(self, draw, x, y, text, font, fill, tracking=0.0, anchor="ms"):
        """Text with letter spacing (tracking in px at draw scale), x = centre."""
        if tracking == 0:
            draw.text((x, y), text, font=font, fill=fill, anchor=anchor)
            return
        widths = [font.getlength(ch) for ch in text]
        total = sum(widths) + tracking * (len(text) - 1)
        cx = x - total / 2
        for ch, w in zip(text, widths):
            draw.text((cx, y), ch, font=font, fill=fill, anchor="ls")
            cx += w + tracking

    def draw(self, frame, t, cs):
        W, H, ss, sc = self.W, self.H, self.ss, self.sc
        big = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
        shadow = Image.new("L", (W // 2, H // 2), 0)
        glow = Image.new("L", (W // 2, H // 2), 0)
        d = ImageDraw.Draw(big)
        ds = ImageDraw.Draw(shadow)
        dg = ImageDraw.Draw(glow)

        # ---- national border (fades in as the view widens)
        ab = fade(t, 4.9, d_in=1.6)
        if ab > 0.01:
            for xs, ys, hs in self.border:
                sx, sy, ok = project(cs, xs, ys, hs)
                inside = ok & (sx > -W) & (sx < 2 * W) & (sy > -H) & (sy < 2 * H)
                # split into visible runs
                idx = np.flatnonzero(inside)
                if idx.size < 2:
                    continue
                breaks = np.flatnonzero(np.diff(idx) > 1)
                for run in np.split(idx, breaks + 1):
                    if run.size < 2:
                        continue
                    pts = list(zip(sx[run] * ss, sy[run] * ss))
                    d.line(pts, fill=(255, 246, 222, int(235 * ab)), width=max(2, int(round(2.4 * sc * ss))), joint="curve")
                    pg = list(zip(sx[run] / 2, sy[run] / 2))
                    dg.line(pg, fill=int(255 * ab), width=max(2, int(round(5 * sc))), joint="curve")

        # ---- map labels
        for key, lon, lat, text, style, t_in, t_out, extra in LABELS:
            a = fade(t, t_in, t_out, 0.55, 0.6)
            if a <= 0.01:
                continue
            x, y, h = self.anchors[key]
            sx, sy, ok = project(cs, np.array([x]), np.array([y]), np.array([h]))
            if not ok[0]:
                continue
            ax, ay = float(sx[0]), float(sy[0])
            if not (-0.2 * W < ax < 1.2 * W and -0.2 * H < ay < 1.2 * H):
                continue
            left, right, top = self._extent(style, text)
            room = min(ax - left, W - (ax + right), ay - top, H - ay - 20 * sc)
            a *= float(smoothstep(0.0, 28 * sc, room))
            if a <= 0.01:
                continue
            getattr(self, "_" + style)(d, ds, ax, ay, text, a, t - t_in, extra)

        # ---- closing title
        at = fade(t, TITLE_T, d_in=0.8)
        if at > 0.01:
            rise = (1 - smoothstep(TITLE_T, TITLE_T + 1.0, t)) * 26 * sc
            cx = W / 2
            y1 = 300 * sc + rise
            self._tracked(d, cx * ss, y1 * ss, "MIỀN BẮC", self.f["title"], (255, 255, 255, int(255 * at)), 4 * sc * ss)
            self._tracked(ds, cx / 2, y1 / 2, "MIỀN BẮC", _font("ExtraBold", 118 * sc / 2), int(200 * at), 2 * sc)
            y2 = y1 + 78 * sc
            self._tracked(d, cx * ss, y2 * ss, "VIỆT NAM", self.f["title_sub"], (255, 236, 170, int(255 * at)), 22 * sc * ss)
            self._tracked(ds, cx / 2, y2 / 2, "VIỆT NAM", _font("Bold", 50 * sc / 2), int(200 * at), 11 * sc / 2)
            # thin rule between
            ry = (y1 + 26 * sc) * ss
            half = 120 * sc * ss * smoothstep(TITLE_T + 0.2, TITLE_T + 1.1, t)
            d.line([(cx * ss - half, ry), (cx * ss + half, ry)], fill=(255, 236, 170, int(200 * at)), width=max(1, int(2 * sc * ss)))

        # ---- credits (CC-BY attribution)
        ac = fade(t, 6.6, d_in=0.8) * 0.8
        if ac > 0.01:
            d.text((W / 2 * ss, (H - 52 * sc) * ss), CREDIT, font=self.f["credit"], fill=(255, 255, 255, int(255 * ac)), anchor="ms")
            ds.text((W / 4, (H - 52 * sc) / 2), CREDIT, font=_font("Medium", 19 * sc / 2), fill=int(160 * ac), anchor="ms")

        # ---- composite: shadow → glow → crisp layer
        img = Image.fromarray(frame).convert("RGBA")
        sh = shadow.filter(ImageFilter.GaussianBlur(3.0 * sc)).resize((W, H), Image.BILINEAR)
        img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, sh.point(lambda v: int(v * 0.62)))
        if ab > 0.01:
            gl = glow.filter(ImageFilter.GaussianBlur(4.0 * sc)).resize((W, H), Image.BILINEAR)
            img = Image.composite(Image.new("RGBA", (W, H), (255, 214, 120, 255)), img, gl.point(lambda v: int(min(255, v * 0.9))))
        layer = big.resize((W, H), Image.LANCZOS)
        img.alpha_composite(layer)
        return np.asarray(img.convert("RGB"))

    # ---------------------------------------------------------------- label styles
    def _dot(self, d, ds, ax, ay, a, r, ring=True):
        ss, sc = self.ss, self.sc
        R = r * sc * ss
        if ring:
            d.ellipse([ax * ss - R - 2.5 * sc * ss, ay * ss - R - 2.5 * sc * ss, ax * ss + R + 2.5 * sc * ss, ay * ss + R + 2.5 * sc * ss],
                      fill=(20, 30, 40, int(140 * a)))
        d.ellipse([ax * ss - R, ay * ss - R, ax * ss + R, ay * ss + R], fill=(255, 255, 255, int(255 * a)))
        ds.ellipse([ax / 2 - r * sc, ay / 2 - r * sc, ax / 2 + r * sc, ay / 2 + r * sc], fill=int(200 * a))

    def _peak(self, d, ds, ax, ay, text, a, dt, extra):
        ss, sc = self.ss, self.sc
        grow = smoothstep(0.0, 0.7, dt)
        L = 150 * sc * grow
        rise = (1 - smoothstep(0.0, 0.8, dt)) * 14 * sc
        self._dot(d, ds, ax, ay, a, 7)
        if L > 1:
            d.line([(ax * ss, (ay - 10 * sc) * ss), (ax * ss, (ay - 10 * sc - L) * ss)], fill=(255, 255, 255, int(230 * a)), width=max(1, int(2.2 * sc * ss)))
            ds.line([(ax / 2, (ay - 10 * sc) / 2), (ax / 2, (ay - 10 * sc - L) / 2)], fill=int(170 * a), width=2)
        ta = a * smoothstep(0.15, 0.7, dt)
        y_sub = ay - 10 * sc - L - 16 * sc + rise
        y_name = y_sub - 52 * sc
        self._tracked(d, ax * ss, y_name * ss, text[0], self.f["peak"], (255, 255, 255, int(255 * ta)), 7 * sc * ss)
        self._tracked(ds, ax / 2, y_name / 2, text[0], _font("ExtraBold", 66 * sc / 2), int(220 * ta), 3.5 * sc)
        self._tracked(d, ax * ss, y_sub * ss, text[1], self.f["peak_sub"], (255, 236, 170, int(255 * ta)), 2 * sc * ss)
        self._tracked(ds, ax / 2, y_sub / 2, text[1], _font("SemiBold", 40 * sc / 2), int(220 * ta), 1 * sc)

    def _town(self, d, ds, ax, ay, text, a, dt, extra, font_key="town", r=5.5):
        ss, sc = self.ss, self.sc
        self._dot(d, ds, ax, ay, a, r)
        f = self.f[font_key]
        tx = ax + 16 * sc
        d.text((tx * ss, ay * ss), text, font=f, fill=(255, 255, 255, int(255 * a)), anchor="lm")
        ds.text((tx / 2, ay / 2), text, font=_font("SemiBold", f.size / ss / 2), fill=int(220 * a), anchor="lm")

    def _capital(self, d, ds, ax, ay, text, a, dt, extra):
        ss, sc = self.ss, self.sc
        R = 11 * sc * ss
        d.ellipse([ax * ss - R, ay * ss - R, ax * ss + R, ay * ss + R], outline=(255, 236, 170, int(255 * a)), width=max(1, int(2.4 * sc * ss)))
        self._town(d, ds, ax, ay, text, a, dt, extra, "capital", 5.0)

    def _centered(self, d, ds, ax, ay, text, a, font_key, color, tracking_em, weight):
        ss, sc = self.ss, self.sc
        f = self.f[font_key]
        tr = f.size * tracking_em
        self._tracked(d, ax * ss, ay * ss, text, f, color + (int(255 * a),), tr)
        self._tracked(ds, ax / 2, ay / 2, text, _font(weight, f.size / ss / 2), int(210 * a), tr / ss / 2)

    def _range(self, d, ds, ax, ay, text, a, dt, extra):
        self._centered(d, ds, ax, ay, text, a, "range", WHITE, 0.16, "Bold")

    def _water(self, d, ds, ax, ay, text, a, dt, extra):
        self._centered(d, ds, ax, ay, text, a, "water", WATER, 0.06, "Medium")

    def _country(self, d, ds, ax, ay, text, a, dt, extra):
        self._centered(d, ds, ax, ay, text, a * 0.82, "country", (235, 235, 235), 0.32, "SemiBold")
