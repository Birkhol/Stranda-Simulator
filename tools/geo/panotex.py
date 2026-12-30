"""Sample calibrated street panoramas (Statens vegvesen, NLOD) at arbitrary 3D points."""
import sys; sys.path.insert(0, __file__.rsplit("panotex.py", 1)[0])
import json, math, cv2, os
from functools import lru_cache
from skyline import *
from calibrate import rot
cv2.setNumThreads(2)
POSES = [p for p in json.loads((DER / "poses.json").read_text()) if p["score"] == p["score"] and p["score"] > .2 and (p["r1"] or 1) < .6]
for p in POSES: p["R"] = rot(p["yaw"], p["pitch"], p["roll"])
XY = np.array([(p["px"], p["pn"]) for p in POSES])
ROW0, ROW1 = 700, 3300
CACHE = ROOT / "data/cache/panos"          # decoded once, memory-mapped and shared by all workers (about 70 MB a photo, so it is deleted again when the script ends; set KEEP_PANOS=1 to keep it between steps)
def decode(name):
    f = CACHE / f"{name}.npy"
    if f.exists(): return
    a = cv2.imdecode(np.fromfile(RAW / f"panos/{name}.jpg", np.uint8), cv2.IMREAD_COLOR)
    if a.shape[1] != 8192: a = cv2.resize(a, (8192, 4096), interpolation=cv2.INTER_AREA)
    a = a[ROW0:ROW1]; q = cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA).astype(np.float32); g = q.mean(-1)   # anonymised cars/people: flat grey
    var = cv2.blur(g*g, (9, 9)) - cv2.blur(g, (9, 9))**2; flat = (var < 2.2) & (np.ptp(q, axis=-1) < 16) & (g > 92) & (g < 142)
    m = cv2.morphologyEx(flat.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); m = cv2.dilate(m, np.ones((15, 15), np.uint8))
    np.save(CACHE / f"{name}.mask.npy", m); np.save(CACHE / f"{name}.tmp.npy", a); (CACHE / f"{name}.tmp.npy").rename(f)
def tidy():
    import os, shutil
    if not os.environ.get("KEEP_PANOS"): shutil.rmtree(CACHE, ignore_errors=True)
def decode_all(pool):
    import atexit; atexit.register(tidy); CACHE.mkdir(parents=True, exist_ok=True); bmask(); list(pool.imap_unordered(decode, [p["name"] for p in POSES if not (CACHE / f"{p['name']}.npy").exists()], chunksize=4))
@lru_cache(maxsize=80)
def image(name): return np.asarray(np.load(CACHE / f"{name}.npy", mmap_mode="r")), np.load(CACHE / f"{name}.mask.npy")
GAIN = {}
gf = DER / "gains.json"
if gf.exists(): GAIN = json.loads(gf.read_text())
def look(p, E, N, U, low=None):
    """BGR float32 sample + validity for world points (arrays of equal 2-D shape). low = where blurred cars and people can be (elsewhere flat grey is a real surface)."""
    d = np.stack([E - p["px"], N - p["pn"], U - p["h"]], -1).astype(np.float32); c = d @ p["R"].T.astype(np.float32)
    r = np.sqrt((c**2).sum(-1)); az = np.arctan2(c[..., 0], c[..., 1]); el = np.arcsin(np.clip(c[..., 2] / r, -1, 1))
    u = ((az / (2*np.pi) + .5) * 8192 - .5).astype(np.float32); v = ((.5 - el/np.pi) * 4096 - .5 - ROW0).astype(np.float32)
    im, blob = image(p["name"]); s = cv2.remap(im, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
    dg = np.degrees(el); a = np.abs(np.degrees(az))
    ok = (v > 0) & (v < ROW1 - ROW0 - 1) & (dg > -41) & ~((a < 34) & (dg < -11.5)) & (s.sum(-1) > 24) & ((cv2.remap(blob, u/2, v/2, cv2.INTER_NEAREST, borderMode=cv2.BORDER_WRAP) == 0) if low is None else ~low | (cv2.remap(blob, u/2, v/2, cv2.INTER_NEAREST, borderMode=cv2.BORDER_WRAP) == 0))   # nadir crop and own vehicle
    return s * np.array(GAIN.get(p["name"], [1, 1, 1]), np.float32), ok, r
_bm = None
def bmask():
    """Building footprint raster of the whole core, 0.25 m, shared through a memory map."""
    global _bm
    if _bm is None:
        f = CACHE.parent / f"bmask_{CORE_HALF}{'' if AREA == 'core' else '_' + AREA}.npy"
        if not f.exists():
            from osm import buildings
            m = np.zeros((8*CORE_HALF, 8*CORE_HALF), np.uint8)
            for _, _, q in buildings(): cv2.fillPoly(m, [np.rint((np.array(q.exterior.coords) - [-CORE_HALF, CORE_HALF]) * [4, -4]).astype(np.int32)], 1)
            t = f.with_suffix(f".{os.getpid()}.npy"); np.save(t, m); t.replace(f)
        _bm = np.asarray(np.load(f, mmap_mode="r"))
    return _bm
def in_building(X, Y): return cv2.remap(bmask(), ((X + CORE_HALF)*4).astype(np.float32), ((CORE_HALF - Y)*4).astype(np.float32), cv2.INTER_NEAREST)
def hidden(p, X, Y, t0=.12):
    c = 8 if min(X.shape) >= 128 else 1; x, y = X[c//2::c, c//2::c], Y[c//2::c, c//2::c]; h = np.zeros(x.shape, np.uint8)
    for t in np.linspace(t0, .95, 14): h |= in_building(x + (p["px"] - x)*t, y + (p["pn"] - y)*t)
    return (cv2.resize(h, (X.shape[1], X.shape[0]), interpolation=cv2.INTER_NEAREST) if c > 1 else h) > 0
def areal(D, W, s):
    """Disagreement averaged over an area, so whole patches - not single pixels - switch from one photo to another."""
    return np.stack([cv2.GaussianBlur(d*m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3) for d, m in zip(D.astype(np.float32), (W > 0).astype(np.float32))])
def fuse(S, W, sig=26.0, pw=4, soft=0):
    """Outlier-robust blend: weighted median luminance, then average of samples close to it. S: k,h,w,3  W: k,h,w"""
    L = S.mean(-1); L = np.where(W > 0, L, 1e6); o = np.argsort(L, 0); Ls = np.take_along_axis(L, o, 0); Ws = np.take_along_axis(W, o, 0)
    cw = np.cumsum(Ws, 0); t = cw[-1]; k = (cw < t*.5).sum(0).clip(0, len(S)-1); med = np.take_along_axis(Ls, k[None], 0)
    D = np.minimum(np.abs(L - med), 200.); D = areal(D, W, soft) if soft else D; w = (W / np.maximum(W.max(0), 1e-9))**pw * np.exp(-(D / sig)**2); q = w.sum(0)
    return (S * w[..., None]).sum(0) / np.maximum(q, 1e-9)[..., None], t, (W > 0).sum(0)
def ground_block(x0, n1, size, px, rmax=17.0, kmax=9):
    """Orthophoto block: north-up, top-left (x0,n1), size metres, px pixels."""
    s = size / px; X, Y = np.meshgrid(x0 + (np.arange(px)+.5)*s, n1 - (np.arange(px)+.5)*s); Z = sample(DTM(), X, Y)
    c = np.array([x0 + size/2, n1 - size/2]); dist = np.hypot(*(XY - c).T); near = np.argsort(dist)
    near = [i for i in near if dist[i] < rmax + size*.6][:12]; A, B = [], []
    for i in near:
        v, ok, r = look(POSES[i], X, Y, Z); w = np.where(ok & (r < rmax) & ~hidden(POSES[i], X, Y), 1 / np.maximum(r, 4.5)**2, 0) * (1 - np.clip((r - rmax*.6) / (rmax*.4), 0, 1)) * np.clip((r - 3.0) / 1.5, 0, 1)
        A.append(v); B.append(w.astype(np.float32))
    if not A: return np.zeros((px, px, 3), np.float32), np.zeros((px, px), np.float32), np.zeros((px, px), int)
    B = [b * np.clip(cv2.distanceTransform((b > 0).astype(np.uint8), cv2.DIST_L2, 5)*s/1.3, .004, 1) for b in B]      # feather masks (survey car, other vehicles, occlusion)
    A, B = np.stack(A), np.stack(B); C, t, n = fuse(A, B, pw=3)
    if len(A) > 1: align(A, B, C, s)
    D = areal(np.minimum(np.abs(A.mean(-1) - C.mean(-1)), 120.), B, 14.); wt = lambda pw, sg: (B / np.maximum(B.max(0), 1e-9))**pw * np.exp(-(D / sg)**2) + 1e-9*(B > 0); nz = lambda w: (w / np.maximum(w.sum(0), 1e-12))[..., None]
    lo = np.empty_like(A)
    for i in range(len(A)):      # each view = slow tone + fine detail; tone is averaged over views, detail comes from the closest one
        m = (B[i] > 0).astype(np.float32); q = lambda z: cv2.resize(cv2.GaussianBlur(cv2.resize(z, (px//4, px//4), interpolation=cv2.INTER_AREA), (0, 0), 11), (px, px), interpolation=cv2.INTER_LINEAR); lo[i] = q(A[i]*m[..., None]) / np.maximum(q(m), 1e-3)[..., None]
    return ((A - lo) * nz(wt(7, 16.))).sum(0).__add__((lo * nz(wt(1.0, 30.))).sum(0)).clip(0, 255) * (t > 0)[..., None], t, n
def align(A, B, C, s, G=8, lim=.24):
    """Bend every view onto the first composite: centimetre height errors shift ground detail seen at a shallow angle."""
    N = C.shape[0]; w = N // 4; gray = lambda z: z.mean(-1).astype(np.float32); hp = lambda z: (z - cv2.GaussianBlur(z, (0, 0), 9)).clip(-30, 30); ref = hp(gray(C)); win = cv2.createHanningWindow((w, w), cv2.CV_32F); c = ((np.arange(G)+.5)*N/G).astype(int); Y, X = np.mgrid[0:N, 0:N].astype(np.float32)
    for i in range(len(A)):
        if not (B[i] > 0).any(): continue
        h = hp(gray(A[i])) * (B[i] > 0); D = np.zeros((G, G, 2), np.float32); Q = np.zeros((G, G), np.float32)
        for a, y in enumerate(c):
            for b, x in enumerate(c):
                y0, x0 = min(max(y - w//2, 0), N - w), min(max(x - w//2, 0), N - w); q = B[i][y0:y0+w, x0:x0+w]
                if (q[::8, ::8] > 0).mean() < .35: continue
                (dx, dy), r = cv2.phaseCorrelate(ref[y0:y0+w, x0:x0+w], h[y0:y0+w, x0:x0+w], win)
                if r > .05 and math.hypot(dx, dy)*s < lim: D[a, b] = dx, dy; Q[a, b] = min(r, .5)
        if Q.max() == 0: continue
        k = cv2.GaussianBlur(Q, (0, 0), 1.0); F = np.dstack([cv2.GaussianBlur(D[..., j]*Q, (0, 0), 1.0) / np.maximum(k, .02) for j in (0, 1)]); F = cv2.resize(F.astype(np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
        A[i] = cv2.remap(A[i], X + F[..., 0], Y + F[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); B[i] = cv2.remap(B[i], X + F[..., 0], Y + F[..., 1], cv2.INTER_LINEAR)
