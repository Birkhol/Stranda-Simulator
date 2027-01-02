"""Ground beside and under buildings. The 1 m terrain model blurs the step between a wall and the bank behind it, so buildings that are dug into a slope ended up with earth over their eaves.
Measured roofs stay where they are. The ground is lowered (never raised): right outside a wall it may reach at most 0.3 m below that wall's top edge, rising from there at 60 degrees until it meets the measured slope,
and under the building it stays below the floor of the roof space. The new shape of the bank is estimated; the roof and the ground beyond it are measured.
Reads stage "river", writes stage "pads", publishes height_core.webp, and refreshes the wall base heights in buildings.json."""
import sys; sys.path.insert(0, __file__.rsplit("build_pads.py", 1)[0])
import json, math, cv2, stage, places, numpy as np
from config import *
from shapely.geometry import Polygon
from shapely import contains_xy
B = json.loads((DER / "buildings.json").read_text()); Z0 = stage.get("river"); Z = Z0.copy(); C, N = CORE_HALF, 2*CORE_HALF; n_ = 0; R = 7
sdf = cv2.resize(cv2.imread(str(OUT / "core_sdf.webp"), -1)[..., :3].max(-1), (N, N), interpolation=cv2.INTER_AREA) > 128 + 6      # paved: lowered as little as possible
topz = lambda w, s: np.interp(s, [q[0] for q in w["pr"]], [q[1] for q in w["pr"]])
def sunk(H):
    out = []
    for b in B:
        lo = 9.
        for w in b["walls"]:
            if not w["outer"] or w["L"] < .4: continue
            a, c = np.array(w["a"]), np.array(w["b"]); s = np.linspace(0, w["L"], max(3, int(w["L"]/.5))); d = (c-a)/w["L"]; p = a + s[:, None]*d + np.array([d[1], -d[0]])*.35; lo = min(lo, float((topz(w, s) - stage.at(H, p[:, 0], p[:, 1])).min()))
        if lo < .02: out.append((b["id"], b["ty"], [round(v) for v in b["c"]], round(lo, 2)))
    return out
if __name__ == "__main__":
    before = sunk(Z0)
    for b in B:
        P = np.array([w["a"] for w in b["walls"]]);
        if len(P) < 3: continue
        poly = Polygon(P).buffer(0); x0, y0 = np.floor(P.min(0)) - R; x1, y1 = np.ceil(P.max(0)) + R; j0, j1, i0, i1 = int(max(x0 + C, 0)), int(min(x1 + C, N)), int(max(C - y1, 0)), int(min(C - y0, N))
        if j1 - j0 < 2 or i1 - i0 < 2: continue
        X, Y = np.meshgrid(np.arange(j0, j1) + .5 - C, C - np.arange(i0, i1) - .5); lim = np.full(X.shape, 1e9); z = Z[i0:i1, j0:j1]; low = 1e9
        for w in b["walls"]:
            a, c = np.array(w["a"]), np.array(w["b"]); L = w["L"]
            if L < .05: continue
            d = (c-a)/L; s = ((X-a[0])*d[0] + (Y-a[1])*d[1]).clip(0, L); D = np.hypot(X - a[0] - d[0]*s, Y - a[1] - d[1]*s); t = topz(w, s); low = min(low, min(q[1] for q in w["pr"]))
            if w["outer"]: lim = np.minimum(lim, t - .3 + np.maximum(0, D - 1.25)*1.7)      # 1.25 m: the height at the wall is interpolated between cells up to that far out
        ins = contains_xy(poly, X, Y); lim = np.where(ins, np.minimum(lim, low - .45), lim); m = z > lim
        if m.any(): n_ += 1; z[m] = lim[m]
    d = Z0 - Z; e = d > .01; Z = np.where(e & sdf & (d < .25), Z0, Z)
    places.level(AREA, Z); stage.put("pads", Z); stage.publish(Z); after = sunk(Z); d = Z0 - Z
    for b in B:
        for w in b["walls"]:
            a, c = np.array(w["a"]), np.array(w["b"]); L = w["L"]; q = (c-a)/L; s = np.linspace(0, L, max(2, int(math.ceil(L/.5))+1)); p = a + s[:, None]*q; o = p + np.array([q[1], -q[0]])*.35; g = stage.at(Z, o[:, 0], o[:, 1]); h = np.minimum(g, stage.at(Z, p[:, 0], p[:, 1])); w["gp"], w["g"], w["gm"] = [round(float(v), 3) for v in g], round(float(h.min()), 3), round(float(h.mean()), 3)
        b["g"] = min(w["g"] for w in b["walls"])
    (DER / "buildings.json").write_text(json.dumps(B)); print(len(B), "buildings; ground lowered beside", n_, "cells", int((d > .01).sum()), "p50/p95/max m", np.percentile(d[d > .01] if (d > .01).any() else [0], [50, 95, 100]).round(2), "| paved cells lowered", int((sdf & (d > .01)).sum())); print("sunken before", len(before), "after", len(after), after[:12])
