"""Shared geodesy + camera math for the Hoàng Liên Sơn → Northern Vietnam pullback.

Local frame: azimuthal-equidistant (AEQD) projection centred on the Fansipan summit.
x = east (m), y = north (m), z = up (m). Earth curvature is applied as a sphere drop
z -= (x²+y²)/(2R), so far-away terrain bends below the horizon like the real globe.
"""
import math
import numpy as np
from pyproj import Transformer

R_EARTH = 6_371_000.0
# Fansipan summit (highest DEM cell of Copernicus GLO-30 near the official peak)
ORIGIN_LAT, ORIGIN_LON = 22.30361, 103.77556
AEQD = f"+proj=aeqd +lat_0={ORIGIN_LAT} +lon_0={ORIGIN_LON} +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"

_fwd = Transformer.from_crs("EPSG:4326", AEQD, always_xy=True)
_inv = Transformer.from_crs(AEQD, "EPSG:4326", always_xy=True)


def ll2xy(lon, lat):
    return _fwd.transform(lon, lat)


def xy2ll(x, y):
    return _inv.transform(x, y)


def curvature_drop(x, y):
    return (np.asarray(x) ** 2 + np.asarray(y) ** 2) / (2.0 * R_EARTH)


# ---------------------------------------------------------------- easing helpers
def smoothstep(e0, e1, x):
    u = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def smootherstep(e0, e1, x):
    u = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


def lerp(a, b, w):
    return a + (b - a) * w


# ---------------------------------------------------------------- matrices
def perspective(fovy_rad, aspect, near, far):
    f = 1.0 / math.tan(fovy_rad / 2)
    m = np.zeros((4, 4), dtype=np.float64)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = 2 * far * near / (near - far)
    m[3, 2] = -1.0
    return m


def look_at(eye, target, up=(0, 0, 1)):
    eye = np.asarray(eye, float)
    f = np.asarray(target, float) - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def view_dir(heading_deg, pitch_deg):
    h, p = math.radians(heading_deg), math.radians(pitch_deg)
    return np.array([math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), math.sin(p)])
