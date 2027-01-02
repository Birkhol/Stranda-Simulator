"""Join the detailed squares (data/world/<id>) into the files the game loads (public/world).
Every point belongs to one square: the first, in the order of CENTRES in config.py, that has it at least 88 m inside its edge (the same rule as area() in src/core/geo.ts); long things (roads, painted lines, railings) are cut at the line. Nothing is moved: the other squares are only shifted back into the village's coordinates."""
from config import *; import json, shutil, cv2, numpy as np
OFF = CENTRES; SRC = {k: ROOT / "data/world" / k for k in OFF}; NO = {k: i for i, k in enumerate(OFF)}      # keep in step with src/core/geo.ts
J = {k: {f: json.loads((p / f"{f}.json").read_text("utf8")) for f in ("props", "objects", "walls", "bridges", "culverts", "lines", "roads", "buildings")} for k, p in SRC.items()}
def owner(x, n):
    """Number of the square a point belongs to. Outside all of them: the nearest one."""
    x, n = np.asarray(x, float), np.asarray(n, float); d = np.stack([CORE_HALF - np.maximum(np.abs(x - cx), np.abs(n - cn)) for cx, cn in OFF.values()]); o = d.argmax(0)
    for lim in (0., 44., 88.): i = d >= lim; o = np.where(i.any(0), i.argmax(0), o)
    return o
def mine(k, x, n): m = owner(x, n) == NO[k]; return m if m.ndim else bool(m)
CUTS = [sorted({c[j] + s*(CORE_HALF - e) for c in OFF.values() for s in (-1, 1) for e in (0, 44, 88)}) for j in (0, 1)]
# road tunnels: what the survey or the road database has along the line of a tunnel lies inside the hill, not on it, and is drawn by src/world/tunnels.ts
from shapely import LineString, Point
TUN = [(LineString([q[:2] for q in t["p"]]), t["open"]) for t in json.loads((PUB / "tunnels.json").read_text("utf8"))]
_raw = json.loads((SRC["core"].parents[1] / "raw_dal3/tunnel.json").read_text("utf8"))["obj"]
WHOLE = LineString([q[:2] for q in _raw["67_759788304"]["c"]])      # Ljøtunnelen in full: only its first part is built
def buried(x, n, w=8.5):
    if WHOLE.distance(Point(x, n)) < 14 and WHOLE.project(Point(x, n)) > 1: return True
    p = Point(x, n); return any(g.distance(p) < w and 1. < g.project(p) < g.length - (1. if o else -4000.) for g, o in TUN)
r2 = lambda v: round(float(v), 3)
def mv(k, p): return [r2(p[0] + OFF[k][0]), r2(p[1] + OFF[k][1]), *p[2:]]
def clip(k, line):
    """Pieces of a line on this square's side of the seam."""
    P = [mv(k, p) for p in line]; out, cur = [], []
    for i, p in enumerate(P):
        if i:
            a = P[i-1]
            T = sorted({t for j in (0, 1) if a[j] != p[j] for v in CUTS[j] for t in [(v - a[j]) / (p[j] - a[j])] if 0 < t < 1} | {0, 1})
            if len(T) > 2: o_ = [int(owner(*[a[j] + (p[j]-a[j])*(t0+t1)/2 for j in (0, 1)])) for t0, t1 in zip(T, T[1:])]; T = [0] + [t for t, u, v in zip(T[1:], o_, o_[1:]) if u != v] + [1]
            at = lambda t: a if t == 0 else p if t == 1 else [r2(u + (v-u)*t) for u, v in zip(a, p)]
            for t0, t1 in zip(T, T[1:]):
                m = [a[j] + (p[j]-a[j])*(t0+t1)/2 for j in (0, 1)]
                if mine(k, *m): cur = cur or [at(t0)]; cur.append(at(t1))
                elif cur: out.append(cur); cur = []
    if len(cur) > 1: out.append(cur)
    return [q for q in out if len(q) > 1]
def write(name, o): (PUB / f"{name}.json").write_text(json.dumps(o, separators=(",", ":"), ensure_ascii=False), "utf8")
out = {}
R = []      # main roads far outside the squares are kept once, from the nearest one
for k in J:
    for r in J[k]["roads"]:
        for q in clip(k, r["p"]): R.append({**r, "p": q})
write("roads", R)
L = []
for k in J:
    for l in J[k]["lines"]:
        if l.get("z"): L += [{**l, "z": [[mv(k, p) for p in q] for q in l["z"]]}] if mine(k, *mv(k, l["z"][0][0])[:2]) else []; continue
        P = l["l"]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(P)[:, :2], axis=0).T))] if len(P) > 1 else [0]
        for q in clip(k, P): i = min(range(len(P)), key=lambda i: abs(P[i][0] + OFF[k][0] - q[0][0]) + abs(P[i][1] + OFF[k][1] - q[0][1])); cyc = l["on"] + l["gap"]; L.append({**l, "l": q, "ph": round((l["ph"] - s[i]) % cyc, 2) if i and l["gap"] else l["ph"]})
zc = lambda l: np.mean([p for q in l["z"] for p in q], 0); ZL = sorted([l for l in L if l.get("z")], key=lambda l: -len(l["z"])); dup = [b for i, b in enumerate(ZL) if any(np.hypot(*(zc(a) - zc(b))) < 7 for a in ZL[:i])]; L = [l for l in L if not any(l is d for d in dup)]; print("zebra crossings found twice, one kept:", len(dup))
L = [l for l in L if not buried(*(l["l"][len(l["l"])//2] if "l" in l and l["l"] else l["z"][0][0])[:2])]
write("lines", L)
O = {}
for key in J["core"]["objects"]:
    O[key] = []
    for k in J:
        for o in J[k]["objects"][key]:
            if key in ("lamps", "signs", "poi"): q = mv(k, o["p"]); O[key] += [{**o, "p": q}] if mine(k, *q[:2]) else []
            elif key in ("posts", "shelters"): q = mv(k, o); O[key] += [q] if mine(k, *q[:2]) else []
            elif key == "crossings": q = [mv(k, p) for p in o]; O[key] += [q] if mine(k, *q[0][:2]) else []
            else: O[key] += [{**o, "l": q} for q in clip(k, o["l"])]
for key, v in O.items():
    at_ = (lambda o: o["p"]) if key in ("lamps", "signs", "poi") else (lambda o: o) if key in ("posts", "shelters") else (lambda o: o[0]) if key == "crossings" else (lambda o: o["l"][len(o["l"])//2]); n0 = len(v); O[key] = [o for o in v if not buried(*at_(o)[:2]) and not (key == "lamps" and "tunnel" in str(o.get("use")).lower()) and not (key in ("signs", "posts") and any(g.distance(Point(*at_(o)[:2])) < 3 for g, _ in TUN))]      # tunnel lamps and the height bar are drawn by tunnels.ts
    if len(O[key]) < n0: print("inside tunnels:", key, n0 - len(O[key]))
# guard rails and signs come from another survey than the road axis: what would stand in the lane is moved out to the road edge
from shapely import STRtree as _S
_r = [r for r in R if r["hw"] in ("primary", "secondary", "tertiary", "unclassified", "residential")]; _g = [LineString([q[:2] for q in r["p"]]) for r in _r]; _t = _S(_g); _b = [LineString([q[:2] for q in r["p"]]) for r in R if r["br"]]; _bt = _S(_b)
_gi = json.loads((PUB / "ground/index.json").read_text()); _ph = _S([Point((i+.5)*_gi["tile"], (j+.5)*_gi["tile"]) for i, j in _gi["tiles"]])
def edge(p, gap, least, most):
    """Shift that brings a point out of the carriageway."""
    P0 = Point(*p[:2]); best = np.zeros(2)
    bridge = len(_bt.query(P0, predicate="dwithin", distance=7)) > 0      # rails on a bridge stand on the deck's own edge; on main roads they may at least not stand in the lane
    if bridge: gap = 0.
    elif len(_ph.query(P0, predicate="dwithin", distance=30)): gap = -.6      # photographed street: the survey was checked there, only what really stands in the lane is moved
    for i in _t.query(P0, predicate="dwithin", distance=6):
        if bridge and _r[i]["hw"] not in ("primary", "secondary"): continue
        c = _g[i].interpolate(_g[i].project(P0)); v = np.array([P0.x-c.x, P0.y-c.y]); l = np.hypot(*v); w = min(_r[i]["w"], 7.6)/2 + gap - l      # measured widths above that include turning lanes on one side
        if l > least and 0 < w < most and w > np.hypot(*best): best = v/l*w
    return best
nm = ns = 0
for o in O["rails"]:
    l = np.array([p[:2] for p in o["l"]], float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; q = np.unique(np.r_[s, np.arange(0, s[-1], 2.)]); x = np.c_[np.interp(q, s, l[:, 0]), np.interp(q, s, l[:, 1])]; d = np.array([edge(p, .2, .7, 2.2) for p in x])
    if np.hypot(*d.T).max() < .05: continue
    m = np.hypot(*d.T); u = np.array([d[max(range(len(q)), key=lambda j: m[j] - abs(q[j]-a)*.2)] for a in q]); k = np.array([max(max(m[j] - max(abs(q[j]-a)-2, 0)*.2 for j in range(len(q))), 0) for a in q]); x += u/np.maximum(np.hypot(*u.T), 1e-6)[:, None]*k[:, None]; o["l"] = [[r2(a), r2(b)] for a, b in x]; nm += int((m > .05).sum())*2
# The survey points of a rail scatter a few decimetres to either side, which looks like a rail that has been driven into. Along a road it is one smooth line:
# its distance from the road axis is evened out over about 25 m, never closer than the edge of the lane, and jumps back and forth are taken out.
def smooth_rail(l):
    x = np.array([p[:2] for p in l], float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(x, axis=0).T))]
    if s[-1] < 5: return [l]
    q = np.linspace(0, s[-1], max(int(round(s[-1]/2)), 2)+1); x = np.c_[np.interp(q, s, x[:, 0]), np.interp(q, s, x[:, 1])]; runs, cur = [], []
    for p in x:
        P0 = Point(*p); best = None
        for i in _t.query(P0, predicate="dwithin", distance=8.5):
            g = _g[i]; a = g.project(P0); c = g.interpolate(a); d = c.distance(P0)
            if 0.05 < a < g.length - .05 and (best is None or d - (1.2 if cur and cur[-1][0] == i else 0) < best[3]): c0, c1 = g.interpolate(max(a-1, 0)), g.interpolate(min(a+1, g.length)); t = np.array([c1.x-c0.x, c1.y-c0.y]); t /= np.hypot(*t); best = (i, a, float((p[0]-c.x)*t[1] - (p[1]-c.y)*t[0]), d)
        k = (best[0], best[1], best[2]) if best else (-1, 0, 0)
        if cur and (cur[-1][0] != k[0] or (k[0] >= 0 and cur[-1][2]*k[2] < 0)): runs.append(cur); cur = []
        cur.append((*k, p))
    runs.append(cur); out = []
    for r in runs:
        P = np.array([k[3] for k in r])
        if r[0][0] < 0 or len(r) < 4: out.append(P); continue
        i = r[0][0]; g = _g[i]; a = np.array([k[1] for k in r]); v = np.array([k[2] for k in r]); sg = np.sign(np.median(v)); d = np.abs(v); n = len(d); m = np.array([np.median(d[max(j-4, 0):j+5]) for j in range(n)]); w = np.exp(-.5*(np.arange(-12, 13)/4.)**2); e = np.pad(m, 12, mode="edge"); m = np.convolve(e, w/w.sum(), "valid"); m = np.maximum(m, min(_r[i]["w"], 7.6)/2 + .15 if not len(_bt.query(Point(*P[n//2]), predicate="dwithin", distance=7)) else 0)
        o = [];
        for a_, v_ in zip(a, m): c0, c1, c = g.interpolate(max(a_-3, 0)), g.interpolate(min(a_+3, g.length)), g.interpolate(a_); t = np.array([c1.x-c0.x, c1.y-c0.y]); t /= np.hypot(*t); o.append([c.x + t[1]*sg*v_, c.y - t[0]*sg*v_])
        o = np.array(o)
        for _ in range(3): o[1:-1] = .25*o[:-2] + .5*o[1:-1] + .25*o[2:]
        out.append(o)
    j = [out[0]]      # neighbouring runs joined again where they meet
    for o in out[1:]:
        if np.hypot(*(o[0]-j[-1][-1])) < 3.2: j[-1] = np.r_[j[-1], o]
        else: j.append(o)
    return [[[r2(a), r2(b)] for a, b in o] for o in j if len(o) > 1]
nr = [o for o in O["rails"] for _ in (0,)]; O["rails"] = [{**o, "l": l} for o in nr for l in (smooth_rail(o["l"]) if not len(_bt.query(Point(*o["l"][len(o["l"])//2][:2]), predicate="dwithin", distance=4)) else [o["l"]])]
# ends of two rails that all but meet are joined with a smooth bend; a rail the survey has twice is kept once; and where a drive or side road comes out, the rail is open
def _tidy(rails):
    L = [dict(o, l=np.array([p[:2] for p in o["l"]], float)) for o in rails]; keep = []
    for o in sorted(L, key=lambda o: -len(o["l"])):
        g = LineString(o["l"]); 
        if g.length > 4 and any(q["g"].distance(g) < 2.6 and np.mean([q["g"].distance(Point(*p)) < 2.6 for p in o["l"]]) > .9 for q in keep if q["g"].distance(g) < 3): continue
        keep.append(dict(o, g=g))
    n2 = len(L) - len(keep); L = [{k: v for k, v in o.items() if k != "g"} for o in keep]; nj = 0; again = True
    while again:
        again = False; E = [(i, s, o["l"][0 if s else -1]) for i, o in enumerate(L) for s in (0, 1)]
        for a in range(len(E)):
            for b in range(a+1, len(E)):
                (i, s, p), (j, t, q) = E[a], E[b]; d = np.hypot(*(p-q))
                if i == j or not .15 < d < 4.5 or len(L[i]["l"]) < 4 or len(L[j]["l"]) < 4: continue
                A = L[i]["l"][::-1] if s else L[i]["l"]; B = L[j]["l"] if t else L[j]["l"][::-1]; k = lambda v: v/max(np.hypot(*v), 1e-6); da, db = k(A[-2]-A[-4]), k(B[3]-B[1])      # away from the very ends, which are often bent
                if da @ db < .55 or (B[1]-A[-2]) @ da < 0: continue
                P0, P1 = A[-2], B[2] if d < 3 else B[1]; r = np.hypot(*(P1-P0)); u = np.linspace(0, 1, max(int(r/.9), 3)+1)[1:-1, None]; m = (1-u)**3*P0 + 3*(1-u)**2*u*(P0+da*r*.35) + 3*(1-u)*u*u*(P1-db*r*.35) + u**3*P1
                L[i] = dict(L[i], l=np.r_[A[:-1], m, B[2 if d < 3 else 1:]]); L.pop(j); nj += 1; again = True; break
            if again: break
    minor = [r for r in R if r["hw"] in ("service", "driveway", "residential", "unclassified", "track") and not r.get("br")]
    for k in J:
        f = ROOT / ("data/derived" if k == "core" else f"data/derived_{k}") / "drives.json"
        if f.exists(): minor += [dict(p=[mv(k, p) for p in l], w=4.4) for l in json.loads(f.read_text())]
        else: print("no drives known in", k)
    mg = [LineString([q[:2] for q in r["p"]]) for r in minor]; mt = _S(mg); out = []; nc = 0
    for o in L:
        g = LineString(o["l"]); cut = []
        for i in mt.query(g, predicate="intersects"):
            X = g.intersection(mg[i])
            for c in getattr(X, "geoms", [X]):
                if c.geom_type != "Point" or min(c.distance(Point(*mg[i].coords[0])), c.distance(Point(*mg[i].coords[-1]))) > 14 or len(_bt.query(c, predicate="dwithin", distance=5)): continue
                h = lambda ln: (lambda a: np.subtract(ln.interpolate(a+.8).coords[0], ln.interpolate(max(a-.8, 0)).coords[0]))(ln.project(c)); v, w = h(g), h(mg[i]); sn = abs(v[0]*w[1]-v[1]*w[0])/max(np.hypot(*v)*np.hypot(*w), 1e-6)
                if sn > .35: cut.append(c.buffer(min((min(minor[i]["w"], 6)/2+.9)/sn, 7)))
        if cut: nc += len(cut); from shapely.ops import unary_union as _u; g = g.difference(_u(cut))
        for q in getattr(g, "geoms", [g]):
            if q.length > 2: out.append(dict(o, l=[[r2(a), r2(b)] for a, b in q.coords]))
    print("guard rails: twice", n2, "joined", nj, "opened for drives", nc); return out
O["rails"] = _tidy(O["rails"])
for o in O["signs"] + O["lamps"]:
    if mine("core", *o["p"][:2]): continue      # in the village the signs were checked against photos; some stand on traffic islands
    d = edge(o["p"], .35, .6, 2.4)
    if d.any(): o_ = o in O["signs"]; a = list(o["p"]); o["p"] = [r2(a[0]+d[0]), r2(a[1]+d[1]), *a[2:]]; ns += 1; O["posts"] = [[r2(p[0]+d[0]), r2(p[1]+d[1]), *p[2:]] if o_ and np.hypot(p[0]-a[0], p[1]-a[1]) < .3 else p for p in O["posts"]]
print("moved out of the lane: guard rail m", nm, "signs and lamps", ns)
write("objects", O)
P = {}
for key in J["core"]["props"]:
    P[key] = []
    for k in J:
        for o in J[k]["props"][key]:
            if key == "bays": q = mv(k, o); P[key] += [q] if mine(k, *q[:2]) else []
            elif key == "ferry": P[key] += [o] if k == "core" else []
            else: q = [mv(k, p) for p in o]; P[key] += [q] if mine(k, *(float(np.mean([p[j] for p in q])) for j in (0, 1))) else []
import places; P["bays"] += places.BAYS
write("props", P)
W = []
for k in J:
    for w in J[k]["walls"]: q = [mv(k, p) for p in w["p"]]; W += [{**w, "p": q}] if mine(k, *q[len(q)//2][:2]) else []
from shapely import STRtree, linestrings, points, line_locate_point, line_interpolate_point, distance, get_coordinates
_wr = [r for r in R if not r["br"] and r["hw"] not in ("footway", "path", "cycleway", "steps", "track", "service")]; _wg = np.array([linestrings(np.array(r["p"])[:, :2]) for r in _wr]); _wt = STRtree(_wg)
def outside(w):
    """A wall that carries a road stands outside its edge and its guard rail; the surveyed line is up to 1.5 m off and may lie in the lane."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    p = np.array(w["p"], float); q = points(p[:, :2]); k = _wt.nearest(q); d = distance(_wg[k], q); need = np.where(d < 7, np.array([_wr[i]["w"]/2 + .8 for i in k]) - d, 0); need = np.clip(gaussian_filter1d(maximum_filter1d(need, 7, mode="nearest"), 2.5, mode="nearest"), 0, 2.5)
    f = line_interpolate_point(_wg[k], line_locate_point(_wg[k], q)); o = p[:, :2] - get_coordinates(f); o /= np.maximum(np.hypot(*o.T), .05)[:, None]; o = np.where((np.sum(o*p[:, 4:6], 1) > .3)[:, None], o, p[:, 4:6]); p[:, :2] += o*need[:, None]; p[:, 3] = gaussian_filter1d(p[:, 3], 3, mode="nearest"); return [[round(float(v), 2) for v in q] for q in p], float(need.max())
_m = [outside(w) for w in W if w.get("r")]; _i = iter(_m); W = [{**w, "p": next(_i)[0]} if w.get("r") else w for w in W]; print("walls under a road moved out of its lane, by at most m", [round(m, 1) for _, m in _m])
write("walls", W)
write("bridges", [{**b, "a": [b["a"][0] + OFF[k][0], b["a"][1] + OFF[k][1]]} for k in J for b in J[k]["bridges"] if mine(k, b["a"][0] + OFF[k][0], b["a"][1] + OFF[k][1])])
write("culverts", [mv(k, c) for k in J for c in J[k]["culverts"] if mine(k, c[0] + OFF[k][0], c[1] + OFF[k][1])])
# --- trees and rivers ---------------------------------------------------------------------------
T = []
for k in J: t = np.fromfile(SRC[k] / "trees.bin", "<f4").reshape(-1, 4).copy(); t[:, 0] += OFF[k][0]; t[:, 1] += OFF[k][1]; T.append(t[mine(k, t[:, 0], t[:, 1])])
for l in json.loads((PUB / "lifts.json").read_text("utf8")):      # the surface model takes lift towers and stations for trees; the lines themselves are kept clear
    a, b = np.array(l["a"][:2]), np.array(l["b"][:2]); L_ = np.hypot(*(b-a)); u = (b-a)/L_; big = l["kind"] in ("chair_lift", "mixed_lift"); q = T[1][:, :2] - a; s = q @ u; o = np.abs(q @ np.array([-u[1], u[0]])); bad = (s > -4) & (s < L_+4) & (o < (6.5 if big else 3))
    if big: bad |= ((np.abs(s) < 19) | (np.abs(s - L_) < 19)) & (o < 10)
    T[1] = T[1][~bad]; print(l["name"], "trees removed from the line", int(bad.sum()))
# the survey gives the top of the crown, which leans out over the road; a trunk cannot stand on the asphalt or right against it: move it outwards (at most 2 m)
from shapely import STRtree, linestrings, points, line_locate_point, line_interpolate_point, distance, get_coordinates, Polygon
rr = [r for r in R if not r["br"] and r["hw"] not in ("footway", "path", "cycleway", "steps", "track")]; RG = np.array([linestrings(np.array(r["p"])[:, :2]) for r in rr]); RW = np.array([r["w"] for r in rr])/2; RT = STRtree(RG)
def clear(q):      # distance to the nearest road edge, and which road
    i, j = RT.query(points(q), predicate="dwithin", distance=9.); d = distance(points(q[i]), RG[j]) - RW[j]; o = np.lexsort((d, i)); i, j, d = i[o], j[o], d[o]; f = np.r_[True, i[1:] != i[:-1]] if len(i) else np.zeros(0, bool); return i[f], j[f], d[f]
def in_mouth(q):      # nothing grows in the opening of a tunnel
    bad = np.zeros(len(q), bool)
    for g, o in TUN:
        c = np.array(g.coords)
        for a, b in [(c[0], c[2])] + ([(c[-1], c[-3])] if o else []): u = (b-a)/np.hypot(*(b-a)); d = q-a; s, v = d @ u, np.abs(d @ np.array([-u[1], u[0]])); bad |= ((s > -14) & (s < 3) & (v < 12)) | ((s >= 3) & (s < 40) & (v > 5) & (v < 10.5))
    return bad
moved = gone = 0
for a_, t in enumerate(T):
    need = .5 if list(J)[a_] == "core" else .9; q = t[:, :2].astype(float); i, j, d = clear(q); k = d < need; i, j = i[k], j[k]; c = get_coordinates(line_interpolate_point(RG[j], line_locate_point(RG[j], points(q[i])))); v = q[i]-c; l_ = np.hypot(*v.T); ok = l_ > .3; new = c + v/np.maximum(l_, .3)[:, None]*(RW[j]+need)[:, None]
    i2, _, d2 = clear(new); bad = ~ok | (np.hypot(*(new-q[i]).T) > 2.2); bad[i2[d2 < need-.05]] = True; fp = STRtree([Polygon(np.array(f)[:, :2]) for f in P["footprints"] if len(f) > 3]); bad[np.unique(fp.query(points(new), predicate="dwithin", distance=.6)[0])] = True
    t[i[~bad], :2] = new[~bad]; keep = np.ones(len(t), bool); keep[i[bad]] = False; keep &= ~in_mouth(t[:, :2].astype(float)); T[a_] = t[keep]; moved += int((~bad).sum()); gone += int(bad.sum())
print("trees moved off the road edge", moved, "removed", gone)
NOT = [(-1151.5, -7.5)]      # the surface model has something standing in the junction Storgata / Hevsdalsvegen that is no tree (reported by a local)
T = [t[np.all([np.hypot(t[:, 0]-a, t[:, 1]-b) > 1.5 for a, b in NOT], 0)] for t in T]
import places; from shapely import contains_xy as _in
for q_ in places.CLEAR: T = [t[~_in(Polygon(q_), t[:, 0], t[:, 1])] for t in T]
t = np.concatenate(T); t = t[np.lexsort((t[:, 0] // 512, t[:, 1] // 512))]; t.astype("<f4").tofile(PUB / "trees.bin")
V, I, nv = [], [], 0
for k in J:
    b = (SRC[k] / "river.bin").read_bytes(); h = np.frombuffer(b, "<u4", 2); v = np.frombuffer(b, "<f4", h[0]*6, 8).reshape(-1, 6).copy(); i = np.frombuffer(b, "<u4", h[1], 8 + h[0]*24).reshape(-1, 3); v[:, 0] += OFF[k][0]; v[:, 1] += OFF[k][1]
    i = i[mine(k, v[i[:, 0], 0], v[i[:, 0], 1])]; u, inv = np.unique(i, return_inverse=True); V.append(v[u]); I.append(inv.reshape(-1).astype("<u4") + nv); nv += len(u)
i = np.concatenate(I).astype("<u4"); (PUB / "river.bin").write_bytes(np.array([nv, len(i)], "<u4").tobytes() + np.concatenate(V).astype("<f4").tobytes() + i.tobytes())
# --- buildings: whole 256 m blocks; the seam does not follow the block grid, so a building belongs to the square its block centre lies in ----------
buf = bytearray(); B = dict(chunk=256, meshes=[], colliders=[], windows=[], pages=0, info=[]); (PUB / "facades").mkdir(exist_ok=True)
def put(a):
    while len(buf) % 4: buf.append(0)
    o = len(buf); buf.extend(a.tobytes()); return o
def cut(k, p, i):
    """Triangles of whole buildings on this side: every connected piece goes by the seam side of its centre."""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    x, y = p[:, 0] + OFF[k][0], OFF[k][1] - p[:, 2]
    if mine(k, x, y).all(): return np.ones(len(i), bool)
    if not mine(k, x, y).any(): return np.zeros(len(i), bool)
    own = SIDE[k](p); return own[i[:, 0]]
def sides(k):
    """Which side a vertex belongs to, by the nearest building (its centre decides for the whole house)."""
    from scipy.spatial import cKDTree
    from shapely import STRtree, points; from shapely.geometry import Polygon
    D = json.loads((ROOT / ("data/derived" if k == "core" else f"data/derived_{k}") / "buildings.json").read_text()); C = np.array([[b["c"][0] + OFF[k][0], b["c"][1] + OFF[k][1]] for b in D]); G = STRtree([Polygon([w["a"] for w in b["walls"]]).buffer(.6) if len(b["walls"]) > 2 else points(*b["c"]).buffer(3) for b in D])
    return lambda p: mine(k, *C[G.nearest(points(p[:, 0], -p[:, 2]))].T)
SIDE = {k: sides(k) for k in J}; n = {}
for k in J:
    j = J[k]["buildings"]; b = (SRC[k] / "buildings.bin").read_bytes(); dx, dn = OFF[k]; base = B["pages"]      # the mountain square's blocks are not on the village's block grid: they keep their own, with the centre given in metres
    for m in j["meshes"] + j["colliders"]:
        p = np.frombuffer(b, "<f4", m["v"]*3, m["po"]).reshape(-1, 3).copy(); i = np.frombuffer(b, "<u4", m["i"], m["io"]).reshape(-1, 3); ok = cut(k, p, i)
        if not ok.any(): continue
        u, inv = np.unique(i[ok], return_inverse=True); p = p[u]; p[:, 0] += dx; p[:, 2] -= dn; q = dict(x=(m["cx"]+.5)*256 + dx, n=(m["cn"]+.5)*256 + dn, v=len(u), i=len(inv.reshape(-1)), po=put(p.astype("<f4")), io=put(inv.reshape(-1).astype("<u4")))
        if "kind" in m: a = lambda t, w, o: put(np.frombuffer(b, t, m["v"]*w, m[o]).reshape(-1, w)[u]); q.update(kind=m["kind"], page=m["page"] + base, no=a("i1", 3, "no"), uo=a("<f4", 2, "uo"), co=a("u1", 4, "co")); B["meshes"].append(q)
        else: B["colliders"].append(q)
    for w in j["windows"]:
        a = np.frombuffer(b, "<f4", w["n"]*11, w["o"]).reshape(-1, 11).copy(); ok = SIDE[k](np.c_[a[:, 0], a[:, 2], -a[:, 1]]); a = a[ok]; a[:, 0] += dx; a[:, 1] += dn
        if len(a): B["windows"].append(dict(x=(w["cx"]+.5)*256 + dx, n=(w["cn"]+.5)*256 + dn, k=len(a), o=put(a.astype("<f4"))))
    f = PUB / "facades" if k == "core" else SRC[k] / "facades"
    for i in range(j["pages"]):
        if k != "core": shutil.copy2(f / f"page_{i}.webp", PUB / f"facades/page_{base+i}.webp")
    B["pages"] += j["pages"]; q = [{**e, "c": mv(k, e["c"])} for e in j["info"]]; q = [e for e in q if mine(k, *e["c"][:2])]; B["info"] += q; n[k] = len(q)
(PUB / "buildings.bin").write_bytes(buf); write("buildings", B)
# --- maps -------------------------------------------------------------------------------------------
for k in J:
    shutil.copy2(SRC[k] / "height_core.webp", PUB / f"height_{k}.webp"); shutil.copy2(SRC[k] / "core_sdf.webp", PUB / f"{k}_sdf.webp")
    a = cv2.resize(cv2.imread(str(SRC[k] / "core_land.webp"), -1)[..., :3], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    if k == "fjell": a = np.dstack([a, cv2.imread(str(SRC[k] / "pistes.png"), 0)])      # ski runs, see build_pistes.py
    cv2.imencode(".webp", a, [cv2.IMWRITE_WEBP_QUALITY, 95])[1].tofile(PUB / f"{k}_land.webp")
def ploughed():
    """In the square of the ski resort only the county road is ploughed; the small roads and car parks lie under snow. Alpha of the edge map: 255 = ploughed, 100 = not."""
    from PIL import Image
    im = np.asarray(Image.open(SRC["fjell"] / "core_sdf.webp"))[..., :3]; n = im.shape[0]; k = n/(2*CORE_HALF); x0, n0 = CENTRES["fjell"]; m = np.zeros((n, n), np.uint8)
    for r in R:
        if r["hw"].startswith(("primary", "secondary")): cv2.polylines(m, [np.round([[(q[0]-x0+CORE_HALF)*k*16, (CORE_HALF-(q[1]-n0))*k*16] for q in r["p"]]).astype(np.int32)], False, 255, int(12.6*k), cv2.LINE_AA, 4)
    al = 100 + (cv2.GaussianBlur(m, (0, 0), .5*k).astype(np.float32)*155/255); Image.fromarray(np.dstack([im, np.round(al).astype(np.uint8)]), "RGBA").save(PUB / "fjell_sdf.webp", lossless=True, exact=True, method=4)
ploughed()
for f in ("height_far.webp", "far_land.webp"): shutil.copy2(SRC["core"] / f, PUB / f)
print("buildings", n, "trees", [len(t) for t in T], "roads", len(R), "lines", len(L), "walls", len(W), {k: len(v) for k, v in O.items()}, {k: len(v) for k, v in P.items()}, "river vertices", nv, "MB", round(len(buf)/1e6, 1))
# unpacked street photos (70 MB each) are only needed while the squares are built; this script always comes last
import shutil; shutil.rmtree(ROOT / "data/cache/panos", ignore_errors=True)
for f in (ROOT / "data/cache").glob("bmask_*.npy"): f.unlink()
