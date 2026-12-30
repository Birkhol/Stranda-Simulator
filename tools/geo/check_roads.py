"""Follows every road of the finished map (public/world, all squares) on the surface the game uses, terrain or bridge deck, and reports where it lies clearly below the surveyed ground: a road dug away, or a bridge without a deck. Beside the centre line that only counts where the lane itself dips too: where the survey shows the hillside reaching into the lane, build_terrain.py cuts the bank back on purpose. Run after merge_areas.py. --all also checks footpaths."""
import json, sys, cv2, numpy as np
W = "public/world/"; H2 = 2560; sys.path.insert(0, __file__.replace("\\", "/").rsplit("/", 1)[0]); from config import CENTRES, HSTEPS
SQ = [(f"height_{k}.webp", HSTEPS[k], *c) for k, c in CENTRES.items()]
def SIDE(x, n):
    d = np.stack([H2 - np.maximum(np.abs(x-c[0]), np.abs(n-c[1])) for c in CENTRES.values()]); o = d.argmax(0)
    for lim in (0, 44, 88): i = d >= lim; o = np.where(i.any(0), i.argmax(0), o)
    return [o == k for k in range(len(CENTRES))]
T = []
for f, k, cx, cn in SQ:
    im = cv2.imread(W+f, cv2.IMREAD_UNCHANGED); b, g, r = [im[..., i].astype(np.float32) for i in range(3)]; T.append(((r*256+g)*k-20, cx, cn))
B = json.load(open(W+"bridges.json")); R = json.load(open(W+"roads.json"))
def ground(x, n):
    z = np.full(len(x), np.nan)
    for (h, cx, cn), m in zip(T, SIDE(x, n)):
        c, q = x-cx+H2-.5, H2-.5-(n-cn); ok = m & (c > 1) & (q > 1) & (c < 2*H2-2) & (q < 2*H2-2); i, j = np.floor(q[ok]).astype(int), np.floor(c[ok]).astype(int); v, u = q[ok]-i, c[ok]-j; z[ok] = (h[i, j]*(1-u)+h[i, j+1]*u)*(1-v)+(h[i+1, j]*(1-u)+h[i+1, j+1]*u)*v
    return z
def top(x, n):
    z = ground(x, n)
    for q in B:
        e, f = x-q["a"][0], n-q["a"][1]; u = e*q["d"][0]+f*q["d"][1]; v = e*q["n"][0]+f*q["n"][1]; m = (u >= 0) & (u <= q["L"]) & (abs(v) <= q["w"]/2); z[m] = np.fmax(z[m], np.interp(u[m], np.linspace(0, q["L"], len(q["z"])), q["z"]))
    return z
D = [np.load(f"data/{r}/kartverket/dtm_core_1m.npy") for r in ["raw"] + ["raw_" + k for k in list(CENTRES)[1:]]]
def survey(x, n):
    z = np.full(len(x), np.nan)
    for d, (_, cx, cn), m in zip(D, T, SIDE(x, n)): c, q = x-cx+H2-.5, H2-.5-(n-cn); ok = m & (c > 1) & (q > 1) & (c < 2*H2-2) & (q < 2*H2-2); i, j = np.floor(q[ok]).astype(int), np.floor(c[ok]).astype(int); v, u = q[ok]-i, c[ok]-j; z[ok] = (d[i, j]*(1-u)+d[i, j+1]*u)*(1-v)+(d[i+1, j]*(1-u)+d[i+1, j+1]*u)*v
    return z
from shapely.geometry import MultiLineString, Point
WALL = MultiLineString([[q[:2] for q in w["p"]] for w in json.load(open(W+"walls.json")) if len(w["p"]) > 1])      # the ground is cut straight down at retaining walls, right at the road edge
KNOWN = [(184, 93, 25, "ferry ramp"), (-231, 678, 4, "sunken house plot right at the edge of Skaffarvegen")]; bad = []; km = 0; small = ("steps", "footway", "path", "track", "cycleway")
for r in R:
    if r["hw"] in small and "--all" not in sys.argv: continue
    p = np.array(r["p"], float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.arange(0, s[-1], .5)
    if len(t) < 3: continue
    x, n = np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1]); d = np.gradient(np.c_[x, n], axis=0); d /= np.hypot(*d.T)[:, None]+1e-9
    for k in (-.3, 0, .3):
        X, Y = x-d[:, 1]*k*r["w"], n+d[:, 0]*k*r["w"]; z, w = top(X, Y), survey(X, Y); km += np.isfinite(z).sum()*.0005/3; low = np.where(np.isfinite(z) & np.isfinite(w) & ((k == 0) | (z < top(x, n) - .35)), w-z, 0); i = int(low.argmax())
        if low[i] > .8 and not any(np.hypot(x[i]-a, n[i]-b) < c for a, b, c, _ in KNOWN) and WALL.distance(Point(x[i]-d[i, 1]*k*r["w"], n[i]+d[i, 0]*k*r["w"])) > 1.5: bad.append((float(low[i]), r["id"], r["name"], r["hw"], [round(float(x[i]), 1), round(float(n[i]), 1)]))
best = []
for q in sorted(bad, key=lambda q: -q[0]):
    if not any(np.hypot(q[4][0]-o[4][0], q[4][1]-o[4][1]) < 25 for o in best): best.append(q)
for q in best: print("HOLE %.2f m below the survey | way %s %s %s at %s" % q)
print(f"{km:.1f} km of road checked, {len(best)} holes"); sys.exit(len(best) > 0)
