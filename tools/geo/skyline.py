"""Skyline of the measured surface model as seen from a point (used to calibrate panorama poses)."""
import sys; sys.path.insert(0, __file__.rsplit("skyline.py", 1)[0])
import numpy as np
from config import *
K = RAW / "kartverket"
_d = {}
def load(n, half, cx=0.0, cy=0.0):
    if n not in _d: _d[n] = (np.nan_to_num(np.load(K / n), nan=0.0), half, cx, cy)
    return _d[n]
def sample(layer, x, n, nearest=False):
    a, h, cx, cy = layer; s = a.shape[0] / (2 * h)
    c = (x - cx + h) * s - .5; r = (cy + h - n) * s - .5
    if nearest: return a[np.clip(np.rint(r).astype(int), 0, a.shape[0]-1), np.clip(np.rint(c).astype(int), 0, a.shape[1]-1)]
    c = np.clip(c, 0, a.shape[1] - 1.001); r = np.clip(r, 0, a.shape[0] - 1.001); i, j = r.astype(int), c.astype(int); f, g = r - i, c - j
    return (a[i,j]*(1-g)+a[i,j+1]*g)*(1-f)+(a[i+1,j]*(1-g)+a[i+1,j+1]*g)*f
DTM = lambda: load("dtm_core_1m.npy", CORE_HALF)
def filled(n):
    """The 2024 and 2015 survey projects end 256 m short of the western map edge (and have small holes elsewhere): there the national surface model is used. Kept in data/derived."""
    import os; f, raw, nat = DER / f"filled_{n}", K / n, K / "dom_core_1m.npy"
    if not f.exists() or f.stat().st_mtime < max(raw.stat().st_mtime, nat.stat().st_mtime):
        a = np.nan_to_num(np.load(raw), nan=0.0).astype(np.float32); b, g = np.nan_to_num(np.load(nat)).astype(np.float32), np.nan_to_num(np.load(K / "dtm_core_1m.npy")); s = a.shape[0] // b.shape[0]; up = lambda q: q.repeat(s, 0).repeat(s, 1) if s > 1 else q
        m = (np.abs(a) < 1e-6) & up((g > .3) & (np.abs(b) > 1e-6)); a[m] = up(b)[m]; t = str(f) + f".{os.getpid()}.npy"; np.save(t, a)
        try: os.replace(t, f)
        except PermissionError: os.unlink(t)      # another worker made the same file and has it open
        print("surface model", n, "gaps filled from the national model:", round(float(m.mean())*100, 1), "% of the square")
    return f
DOM = lambda: load(filled("dom_img2024_core_05m.npy"), CORE_HALF)
DOMC = (lambda: load("dom_img2024_centre_025m.npy", 512, 0, 50)) if AREA == "core" else DOM
FAR = lambda: load("dtm_far_10m.npy", FAR_HALF)
_near = np.concatenate([np.arange(3, 60, .35), np.arange(60, 300, 1.0), np.arange(300, 2000, 4.0)])
_far = np.arange(2000, 20000, 15.0)
def skyline(x, n, h, naz=1440):
    """Elevation angle (rad) and distance of the horizon for naz grid azimuths (clockwise from grid north)."""
    az = np.arange(naz) * 2 * np.pi / naz; s, c = np.sin(az)[:, None], np.cos(az)[:, None]
    X, Y = x + s * _near, n + c * _near
    z = np.where(np.hypot(X, Y - 50) < 500, sample(DOMC(), X, Y, True), sample(DOM(), X, Y, True))
    inside = (np.abs(X) < CORE_HALF - 2) & (np.abs(Y) < CORE_HALF - 2)
    z = np.where(inside, z, sample(FAR(), X, Y)); e1 = (z - h) / _near
    X, Y = x + s * _far, n + c * _far
    e2 = (sample(FAR(), X, Y) - h - _far**2 * (1 - .13) / (2 * 6371000)) / _far   # curvature + refraction
    e = np.concatenate([e1, e2], 1); k = e.argmax(1); d = np.concatenate([_near, _far])
    return np.arctan(e.max(1)), d[k]
def solid_bridge(p, w):
    """A short bridge that both height surveys show as unbroken ground at road level over the whole width w. It keeps its surveyed surface, and the water goes through an opening underneath (build_river.py), instead of getting a separate deck (build_bridges.py)."""
    a, b = np.array(p[0], float), np.array(p[-1], float); L = np.hypot(*(b-a)); d = (b-a)/max(L, 1e-6); n = np.array([-d[1], d[0]]); u = np.arange(-14, L+14.01, 1.); P = a + d*u[:, None]; m = (u > 0) & (u < L)
    if L > 16 or not m.any(): return False
    top = np.median([sample(DOM(), P[:, 0]+n[0]*k, P[:, 1]+n[1]*k) for k in np.arange(-.6, .61, .3)], 0); g = np.min([sample(DTM(), P[:, 0]+n[0]*k*w, P[:, 1]+n[1]*k*w) for k in (-.4, -.2, 0, .2, .4)], 0); print(f'   {L:.0f} m bridge at {a.round()}: survey ground below the road, median {np.median((top-g)[m]):.2f}, most {(top-g)[m].max():.2f} m'); return bool(np.median((top-g)[m]) < .4 and (top-g)[m].max() < 1.)
