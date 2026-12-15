"""Camera path + data levels. Distances in metres in the local AEQD frame (geo.py)."""
import math
import numpy as np
from geo import ll2xy, lerp, smootherstep, smoothstep

DURATION = 10.0          # seconds (frame rate / size are set per preset in render.py)
FOVY = 40.0              # vertical field of view (deg), 9:16 portrait

# ------------------------------------------------------------------ camera path
# Start: close on Fansipan (3,143 m), looking along the Hoàng Liên Sơn range (to the SE).
# End  : ~785 km up, whole of Northern Vietnam in a vertical frame, rivers flowing "up" to the sea.
START = dict(target_ll=(103.77556, 22.30361), target_z=3080.0, dist=12_000.0, heading=158.0, pitch=-13.0, exag=1.15)
END = dict(target_ll=(104.70, 22.00), target_z=0.0, dist=940_000.0, heading=125.0, pitch=-55.0, exag=2.2)


def _xy(ll):
    return np.array(ll2xy(*ll))


START_XY, END_XY = _xy(START["target_ll"]), _xy(END["target_ll"])


def progress(t):
    """0→1 zoom progress (log-distance), gentle start, long settle."""
    return float(smootherstep(-0.35, 9.75, t))


def camera(t):
    s = progress(t)
    logd = lerp(math.log(START["dist"]), math.log(END["dist"]), s)
    dist = math.exp(logd)
    w = (dist - START["dist"]) / (END["dist"] - START["dist"])  # target drift ∝ zoom
    txy = lerp(START_XY, END_XY, w)
    tz = lerp(START["target_z"], END["target_z"], min(1.0, w * 6.0))
    # heading eases on its own clock so the camera already orbits slowly in the first seconds
    S = lambda x: float(smoothstep(-2.0, 9.5, x))
    heading = lerp(START["heading"], END["heading"], (S(t) - S(0.0)) / (S(DURATION) - S(0.0)))
    pitch = lerp(START["pitch"], END["pitch"], float(smoothstep(0.05, 0.85, s)))
    exag = lerp(START["exag"], END["exag"], s)
    return dict(target=np.array([txy[0], txy[1], tz]), dist=dist, heading=heading, pitch=pitch, exag=exag, s=s)


# ------------------------------------------------------------------ data levels (AEQD, metres)
def _along(km, heading=140.0):
    h = math.radians(heading)
    return float(km * 1e3 * math.sin(h)), float(km * 1e3 * math.cos(h))


_end_fwd = END_XY + np.array(_along(130, END["heading"]))


def _lvl(km_along, heading, size, res, overview=None):
    cx, cy = _along(km_along, heading)
    d = dict(cx=cx, cy=cy, size=float(size), res=float(res))
    if overview:
        d["overview"] = overview
    return d


# Nested satellite-texture levels (finest first). Each is a square in the local frame;
# the shader uses the finest level that contains a point (mipmaps handle the rest).
IMG_LEVELS = {
    "L0": _lvl(11, 150, 40_960, 10, 1),
    "L1": _lvl(18, 145, 81_920, 20, 2),
    "L2": _lvl(30, 140, 163_840, 40, 4),
    "L3": _lvl(60, 135, 327_680, 80, 8),
    "L4": dict(cx=float(_end_fwd[0]), cy=float(_end_fwd[1]), size=1_310_720.0, res=160.0, overview=16),
}
# Nested height maps (Copernicus GLO-30 near Fansipan, GLO-90 wider)
DEM_LEVELS = {
    "D0": _lvl(12, 145, 100_000, 30),
    "D1": _lvl(60, 135, 420_000, 90),
    "D2": dict(cx=float(_end_fwd[0]), cy=float(_end_fwd[1]), size=1_400_000.0, res=320.0),
}
