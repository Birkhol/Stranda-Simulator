"""Solve yaw/pitch/roll and a small position offset per panorama by matching the measured skyline to the photo.
Output: data/derived/poses.json"""
import sys; sys.path.insert(0, __file__.rsplit("calibrate.py", 1)[0])
import json, math
from multiprocessing import Pool
from PIL import Image
from scipy.optimize import minimize
from scipy.ndimage import gaussian_filter, map_coordinates
from skyline import *
CONV = 1.82      # true north -> UTM32 grid north at Stranda, degrees
W, H = 2048, 1024
def rot(yaw, pitch, roll):
    """World(E,N,U) -> camera(right,fwd,up)."""
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Y = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    X = np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]])
    Z = np.array([[cr, 0, -sr], [0, 1, 0], [sr, 0, cr]])
    return Z @ X @ Y
def project(R, d):
    c = d @ R.T; r = np.linalg.norm(c, axis=-1)
    return (np.arctan2(c[..., 0], c[..., 1]) / (2*np.pi) + .5), (.5 - np.arcsin(np.clip(c[..., 2]/r, -1, 1)) / np.pi)
def slope(x, n, h):
    s, c = math.sin(h), math.cos(h); g = lambda a, b: float(sample(DTM(), np.array([x+a*s+b*c]), np.array([n+a*c-b*s]))[0])
    return math.atan((g(2.5, 0) - g(-2.5, 0)) / 5), math.atan((g(0, -1.2) - g(0, 1.2)) / 2.4)
def solve(p):
    f = RAW / f"panos/{p['name']}.jpg"
    if not f.exists(): return None
    im = Image.open(f); im.draft("RGB", (W, H)); a = np.asarray(im.convert("RGB").resize((W, H), Image.BOX), np.float32)
    L = a.mean(2) * .5 + a[..., 2] * .5
    S = gaussian_filter(1 / (1 + np.exp(-(L - 135) / 14)), (1.0, .7), mode=("nearest", "wrap"))
    g = float(sample(DTM(), np.array([p["x"]]), np.array([p["n"]]))[0]); h0 = g + 2.75
    e, d = skyline(p["x"], p["n"], h0); az = np.arange(1440) * 2*np.pi / 1440
    P = np.stack([np.sin(az)*d, np.cos(az)*d, np.tan(e)*d], -1)
    jump = np.abs(np.gradient(e)) > math.radians(1.2); w = np.where(jump, .15, 1.0) * np.where(e > math.radians(38), 0, 1)
    yaw0 = math.radians(p["heading"] + CONV); pt, rl = slope(p["x"], p["n"], yaw0)
    def pts(q): return project(rot(yaw0 + q[0], pt + q[1], rl + q[2]), P - np.array([q[3], q[4], q[5]]))
    dv = .55 / 180
    def cost(q):
        u, v = pts(q); x = (u % 1) * W - .5
        up = map_coordinates(S, [np.clip((v-dv)*H-.5, 0, H-1), x], order=1, mode="grid-wrap"); lo = map_coordinates(S, [np.clip((v+dv)*H-.5, 0, H-1), x], order=1, mode="grid-wrap")
        return -float((w * (up - lo)).sum() / w.sum()) + 8*(q[1]**2 + q[2]**2) + 4*q[0]**2 + .012*(q[3]**2 + q[4]**2) + .05*q[5]**2
    D = math.radians; best = None
    for y in (-2, 0, 2):
        for t in (-1.6, 0, 1.6):
            for r in (-1.6, 0, 1.6):
                q = np.array([D(y), D(t), D(r), 0, 0, 0]); c = cost(q)
                if best is None or c < best[0]: best = (c, q)
    c0 = cost(np.zeros(6))
    for sc in (1.0, .4):
        simplex = np.vstack([best[1]] + [best[1] + sc*np.eye(6)[i]*s for i, s in enumerate((D(1), D(1), D(1), .5, .5, .3))])
        m = minimize(cost, best[1], method="Nelder-Mead", options=dict(maxfev=420, initial_simplex=simplex, xatol=1e-4, fatol=1e-5))
        if m.fun < best[0]: best = (m.fun, m.x)
    q = best[1]
    def resid(q):       # observed edge = strongest sky->ground step within +-2.5 deg of the prediction
        u, v = pts(q); o = np.linspace(-2.5, 2.5, 51) / 180; x = np.repeat(((u % 1)*W - .5)[:, None], 51, 1); y = np.clip((v[:, None] + o)*H - .5, 0, H-1)
        s = map_coordinates(S, [y, x], order=1, mode="grid-wrap"); gr = s[:, :-4] - s[:, 4:]; k = gr.argmax(1); ok = (gr.max(1) > .35) & (w > .9)
        return float(np.median(np.abs(o[k[ok] + 2]) * 180)) if ok.sum() > 60 else None
    return dict(**p, ground=round(g, 3), h=round(h0 + q[5], 3), px=round(p["x"] + q[3], 3), pn=round(p["n"] + q[4], 3), yaw=yaw0 + q[0], pitch=pt + q[1], roll=rl + q[2],
        d=[round(math.degrees(v), 3) for v in q[:3]] + [round(float(v), 3) for v in q[3:]], score0=round(-c0, 4), score=round(-best[0], 4), r0=resid(np.zeros(6)), r1=resid(q))
if __name__ == "__main__":
    M = sum((json.loads((RAW / f"panos/meta_{y}.json").read_text()) for y in (2025, 2024)), [])
    DOM(); DOMC(); FAR(); DTM()      # make the cached files once, before the workers start
    with Pool(7) as pool: R = [r for r in pool.imap_unordered(solve, M, chunksize=4) if r]
    R.sort(key=lambda r: r["name"]); o = DER; o.mkdir(exist_ok=True); (o / "poses.json").write_text(json.dumps(R))
    q = np.array([r["d"] for r in R]); print(len(R), "poses"); print("median d(yaw,pitch,roll deg; E,N,U m)", np.median(q, 0).round(3)); print("spread p10/p90", np.percentile(q, [10, 90], 0).round(2).tolist())
    for y in ("2025", "2024"):
        a = [r for r in R if r["name"].startswith(y)]; f = lambda k: np.median([r[k] for r in a if r[k] is not None]).round(3)
        print(y, "skyline residual deg before/after", f("r0"), f("r1"), "score", f("score0"), f("score"))
