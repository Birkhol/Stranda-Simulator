"""Retaining walls (NVDB type 62, NLOD): surveyed line, material and visible height. Writes walls.json and steps the 1 m terrain at each wall,
because the laser grid smears a vertical wall into a slope. Only cells within 3 m of a surveyed wall change; everything else stays as measured."""
from skyline import *; import cv2, json, re, numpy as np
import stage
H = stage.get("raw"); h0 = H.copy()
def at(x, n): return cv2.remap(h0, np.float32(np.atleast_1d(x)+(CORE_HALF-.5))[None], np.float32((CORE_HALF-.5)-np.atleast_1d(n))[None], cv2.INTER_LINEAR)[0]
from shapely import LineString, Point, STRtree
RD = [r for r in json.loads((OUT / "roads.json").read_text("utf8")) if not r["br"] and r["hw"] in ("primary", "secondary", "tertiary", "unclassified", "residential")]; RG = [LineString([q[:2] for q in r["p"]]) for r in RD]; RT = STRtree(RG)
def beside(x, n):
    """Road lines and wall lines come from two sources: where a wall would stand in the lane it is moved out to the road edge, at most 1.6 m."""
    d = np.zeros((len(x), 2))
    for k, (a, b) in enumerate(zip(x, n)):
        for i in RT.query(Point(a, b).buffer(4.5)):
            c = RG[i].interpolate(RG[i].project(Point(a, b))); v = np.array([a-c.x, b-c.y]); l = np.hypot(*v); w = min(RD[i]["w"], 7.6)/2 + .2 - l
            if l > .8 and 0 < w < 1.6 and w > np.hypot(*d[k]): d[k] = v/l*w
    if not d.any(): return x, n
    l = np.hypot(*d.T); r = np.maximum.reduce([np.roll(np.pad(l, 4), s)[4:-4] for s in range(-4, 5)]); u = d.sum(0); u = np.where(l[:, None] > 0, d/np.maximum(l, 1e-6)[:, None], u/max(np.hypot(*u), 1e-6)); e = u*cv2.blur(r.astype(np.float32)[:, None], (1, 5), borderType=cv2.BORDER_REPLICATE); return x + e[:, 0], n + e[:, 1]
def front(x, n):
    """Some walls are surveyed as an outline, out along the front and back along the rear: only the way out is the wall. The way back would be built as a second wall facing the wrong way."""
    q = np.c_[x, n]; m = len(q); t = np.gradient(q, axis=0) if m > 7 else None
    if t is None: return x, n
    t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; i, j = np.triu_indices(m, 4); ok = (np.hypot(*(q[i]-q[j]).T) < 1.1) & ((t[i]*t[j]).sum(1) < -.8); i, j = i[ok], j[ok]
    if len(np.unique(np.r_[i, j])) < .6*m: return x, n
    k = int(round(np.median(i+j)/2)); print("  outline, front kept:", np.round(q[k]).tolist(), "points", k+1, "of", m); return x[:k+1], n[:k+1]
val = lambda o, k: next((e.get("verdi") for e in o["egenskaper"] if e["navn"] == k), None); W = []
for o in json.load(open(RAW/"nvdb/62.json", encoding="utf8")):
    p = np.array([(float(a)-E0, float(b)-N0) for a, b in re.findall(r"(\d{6}\.?\d*) (\d{7}\.?\d*)", o["geometri"]["wkt"])]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    if len(p) < 2 or s[-1] < 1.5 or np.abs(p).max() > CORE_HALF-98: continue
    k = max(2, int(round(s[-1]))+1); q = np.linspace(0, s[-1], k); x, n = np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1]); x, n = front(x, n); x, n = beside(x, n); t = np.gradient(np.c_[x, n], axis=0); t = cv2.blur(t.astype(np.float32), (1, 5)); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; N = np.c_[t[:, 1], -t[:, 0]]      # right-hand normal
    a, b = (np.mean([at(x+N[:, 0]*r*sg, n+N[:, 1]*r*sg) for r in (1.6, 2.2)], 0) for sg in (1, -1)); sg = 1 if np.median(a) < np.median(b) else -1; N = N*sg; lo, hi = (a, b) if sg == 1 else (b, a)      # N points to the low side
    h = val(o, "Høyde, synlig, gjennomsnitt") or val(o, "Høyde, synlig, maksimal"); sm = lambda z: cv2.GaussianBlur(z.astype(np.float32)[:, None], (1, 15), 3.2, borderType=cv2.BORDER_REPLICATE)[:, 0]; lo, hi = sm(lo), sm(hi); top = np.clip(lo + h, lo+.2, np.maximum(hi+.15, lo+.2)) if h else np.maximum(hi, lo+.2)
    if np.median(top-lo) < .25: continue
    j0, j1, i0, i1 = int(x.min()+CORE_HALF-5), int(x.max()+CORE_HALF+5), int(CORE_HALF-5-n.max()), int(CORE_HALF+5-n.min()); J, I = np.meshgrid(np.arange(j0, j1), np.arange(i0, i1)); X, Y = J-(CORE_HALF-.5), (CORE_HALF-.5)-I; d2 = (X[..., None]-x)**2 + (Y[..., None]-n)**2; m = d2.argmin(-1); sd = (X-x[m])*N[m, 0] + (Y-n[m])*N[m, 1]; al = np.abs((X-x[m])*N[m, 1] - (Y-n[m])*N[m, 0])
    # a wall that carries a road: the ground behind it is the road itself, level with its edge
    cr = np.zeros(len(x), bool)
    for k_ in range(len(x)):
        b_ = Point(x[k_]-N[k_, 0]*2.6, n[k_]-N[k_, 1]*2.6)
        for i_ in RT.query(b_.buffer(6)):
            if RG[i_].distance(b_) < min(RD[i_]["w"], 8.5)/2 + .4: cr[k_] = True
    if cr.mean() > .5: top = np.where(cr, sm(np.max([at(x-N[:, 0]*r_, n-N[:, 1]*r_) for r_ in (1.8, 2.4, 3.)], 0)), top)
    near = al < .8; z = H[I, J]; low = near & (sd > -.75) & (sd < 3.0); up = near & (sd <= -.75) & (sd > -3.0); fade = np.clip((3.0-np.abs(sd))/1.0, 0, 1)
    H[I, J] = np.where(low, z + (np.minimum(z, lo[m]+.03)-z)*fade, np.where(up, z + (np.maximum(z, top[m]-.05)-z)*fade, z))
    T = val(o, "Type") or ""; W.append(dict(t=0 if "Natur" in T else 1 if "prefab" in T or "Betongstein" in T else 3 if "Tre" in T else 2, p=np.c_[x, n, lo, top, N].round(2).tolist(), **({"r": 1} if cr.mean() > .5 else {})))
stage.put("walls", H); (OUT / "walls.json").write_text(json.dumps(W, separators=(",", ":")))
print(len(W), "walls", round(sum(len(w["p"]) for w in W)), "m, height p50/max", np.percentile([q[3]-q[2] for w in W for q in w["p"]] or [0], [50, 100]).round(2), "cells changed", int((np.abs(H-h0) > .02).sum()), "max change", np.abs(H-h0).max().round(2))
