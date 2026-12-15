"""Camera state per time (shared by the GL renderer and the 2D overlay)."""
import math
import numpy as np
import config
from geo import R_EARTH, curvature_drop, look_at, perspective, view_dir


def camera_state(t, W, H):
    c = config.camera(t)
    exag = c["exag"]
    tx, ty, tz = c["target"]
    target = np.array([tx, ty, tz * exag - curvature_drop(tx, ty)])
    eye = target - c["dist"] * view_dir(c["heading"], c["pitch"])
    eye_alt = eye[2] + (eye[0] ** 2 + eye[1] ** 2) / (2 * R_EARTH)
    clearance = max(eye_alt - 3200.0 * exag, 50.0)
    near = max(clearance * 0.35, 20.0)
    far = math.sqrt(2 * R_EARTH * max(eye_alt, 1.0)) + 1.2e6
    V = look_at(eye, target)
    P = perspective(math.radians(config.FOVY), W / H, near, far)
    R = V.copy()
    R[:3, 3] = 0.0  # rotation only: the GPU gets camera-relative geometry
    return dict(c, eye=eye, eye_alt=eye_alt, target_w=target, V=V, P=P, VP=P @ V, VPrel=P @ R, W=W, H=H)


def project(cs, x, y, h):
    """World (AEQD x, y, true elevation h) → screen px (sx, sy) and visibility flag."""
    x, y, h = (np.asarray(a, np.float64) for a in (x, y, h))
    z = h * cs["exag"] - curvature_drop(x, y)
    p = np.stack([x, y, z, np.ones_like(x)], 0)
    c = cs["VP"] @ p.reshape(4, -1)
    w = c[3]
    ok = w > 1e-6
    ws = np.where(ok, w, 1.0)
    sx = (c[0] / ws * 0.5 + 0.5) * cs["W"]
    sy = (1.0 - (c[1] / ws * 0.5 + 0.5)) * cs["H"]
    return sx.reshape(x.shape), sy.reshape(x.shape), ok.reshape(x.shape)
