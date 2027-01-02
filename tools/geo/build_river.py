"""Rivers and streams above sea level. Outline: OSM water polygons and waterway lines (streams are moved sideways into the measured gully, at most 5 m).
Surface: measured laser heights along the stream, made level across the flow and never rising downstream. Bed: carved below the surface so that ground never sticks up through the water; its depth is estimated.
Water does not cross roads: at a bridge it runs on underneath, elsewhere it goes into a culvert (position from the crossing, pipe size estimated). Stream widths are estimated by class.
Output: river.bin: uint32 nv, uint32 ni, float32[nv,6] = x, north, z, flow x, flow north, depth; uint32[ni]. culverts.json: pipe mouths. Stage "river" of the ground heights."""
from skyline import *; import osm, stage, sys, math, cv2, json, struct, numpy as np; from shapely.geometry import LineString, Point, Polygon; from shapely.ops import polygonize, unary_union, linemerge; from shapely.strtree import STRtree; from scipy.spatial import cKDTree; from scipy.ndimage import gaussian_filter1d
C = CORE_HALF; LIM = C-98; N = 2*C; Z = stage.get("walls"); Z0 = Z.copy(); WID = {"Storelva": 8, "Ringstadelva": 5, "Langloelva": 2.2, "Skorbøelva": 2.4}
px = lambda p: np.round((np.c_[np.asarray(p)[:, 0]+C, C-np.asarray(p)[:, 1]]-.5)*16).astype(np.int32)
def fill(M, g, c=255):
    for q in (g.geoms if hasattr(g, "geoms") else [g]):
        if q.geom_type == "Polygon" and not q.is_empty:
            m = np.zeros_like(M); cv2.fillPoly(m, [px(q.exterior.coords)], 1, cv2.LINE_8, 4); [cv2.fillPoly(m, [px(h.coords)], 0, cv2.LINE_8, 4) for h in q.interiors]; M[m > 0] = c
# --- mapped water areas -----------------------------------------------------
A = np.zeros((N, N), np.uint8)
for e in osm.EL:
    t = osm.tags(e)
    if t.get("natural") != "water" or t.get("intermittent") == "yes": continue
    if e["type"] == "relation" and t.get("water") == "river" or e["type"] == "way":
        for q in osm.rings(e): fill(A, q)
lake = np.zeros_like(A); [fill(lake, q) for e in osm.EL if e["type"] == "way" and osm.tags(e).get("natural") == "water" and osm.tags(e).get("water") not in ("river", "stream") for q in osm.rings(e)]
# --- stream lines, moved into the gully --------------------------------------
sm = cv2.GaussianBlur(Z, (0, 0), .8); hollow = sm - cv2.GaussianBlur(Z, (0, 0), 4.5); L = []      # hollow: lower than its surroundings, whatever the slope of the hillside
def snap(p, r=5., st=.5):
    """Shift each metre of the line sideways (dynamic programming): low ground wins, sharp sideways moves and large shifts cost."""
    l = LineString(p); s = np.arange(0, l.length, 1.); q = np.array([l.interpolate(v).coords[0] for v in s]); q = gaussian_filter1d(q, 2, axis=0, mode="nearest"); t = np.gradient(q, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; nn = np.c_[-t[:, 1], t[:, 0]]; o = np.arange(-r, r+.01, st)
    X = q[:, None, :] + nn[:, None, :]*o[None, :, None]; H = stage.at(hollow, X[..., 0], X[..., 1]); cost = 2.5*(H - H.min(1, keepdims=True)) + .012*o**2; mv = .45*np.abs(o[:, None]-o[None]); acc = cost[0]; back = []
    for c in cost[1:]: m = acc[None] + mv; k = m.argmin(1); back.append(k); acc = m[np.arange(len(o)), k] + c
    i = int(acc.argmin()); path = [i]
    for k in back[::-1]: i = int(k[i]); path.append(i)
    d = gaussian_filter1d(o[np.array(path[::-1])], 2.5, mode="nearest"); return q + nn*d[:, None], np.abs(d)
for e in osm.EL:
    t = osm.tags(e)
    if e["type"] != "way" or t.get("waterway") not in ("river", "stream") or t.get("tunnel"): continue
    p = osm.pts(e); inn = (np.abs(p) < C+150).all(1)
    if not inn.any(): continue
    g = LineString(p).intersection(Polygon([(-LIM, -LIM), (LIM, -LIM), (LIM, LIM), (-LIM, LIM)]))
    for q in (g.geoms if hasattr(g, "geoms") else [g]):
        if q.geom_type != "LineString" or q.length < 6: continue
        w = WID.get(t.get("name"), 4 if t["waterway"] == "river" else 1.5); c = np.array(q.coords); mid = np.array([q.interpolate(v, normalized=True).coords[0] for v in np.linspace(.05, .95, 19)]); ins = np.mean([A[int(np.clip(C-n, 0, N-1)), int(np.clip(x+C, 0, N-1))] > 0 for x, n in mid])
        if ins > .5 and t.get("name"):      # the outline of a mapped river can have gaps (Storelva above Osbrua: 1.1 km): there it is treated like a stream with a line only
            d1 = np.arange(0, q.length, 1.); u_ = np.array([q.interpolate(v).coords[0] for v in d1]); dry = np.array([A[int(np.clip(C-n, 0, N-1)), int(np.clip(x+C, 0, N-1))] == 0 and stage.at(Z, x, n)[0] > .6 for x, n in u_]); e_ = np.flatnonzero(np.diff(np.r_[0, dry.astype(int), 0]))
            runs_ = [(i0, i1) for i0, i1 in zip(e_[::2], e_[1::2]) if i1 - i0 >= 6]
            for i0, i1 in runs_:
                g_ = u_[max(i0-4, 0):i1+4]; c3, sh3 = snap(g_); f_ = np.clip(np.minimum(np.arange(len(c3)), np.arange(len(c3))[::-1])/12, 0, 1)[:, None]; r_ = np.array([LineString(g_).interpolate(v, normalized=True).coords[0] for v in np.linspace(0, 1, len(c3))]); L.append(dict(p=r_*(1-f_) + c3*f_, w=w, name=t["name"], poly=False, gap=True)); print(f"{t['name']:14s} gap in the outline closed: {i1-i0} m at {g_[0].round().tolist()}, moved sideways p95 {np.percentile(sh3, 95):.1f} m")
            if runs_:      # the mapped parts in between stay as they were, each as a line of its own
                cut_ = [0] + [v for r_ in runs_ for v in r_] + [len(u_)]; [L.append(dict(p=u_[a_:b_], w=w, name=t["name"], poly=True)) for a_, b_ in zip(cut_[::2], cut_[1::2]) if b_ - a_ > 5]; print(f"{t['name']:14s} {q.length:6.0f} m, in {len(runs_)+1} mapped parts"); continue
        c2, sh = (np.array([q.interpolate(v).coords[0] for v in np.arange(0, q.length, 1.)]), np.zeros(1)) if ins > .5 else snap(c); L.append(dict(p=c2, w=w, name=t.get("name"), poly=ins > .5)); print(f"{t.get('name') or t['waterway']:14s} {q.length:6.0f} m, width {'mapped' if ins > .5 else w}, moved sideways p50/p95 {np.percentile(sh, 50):.1f}/{np.percentile(sh, 95):.1f} m")
M = A.copy(); wl = np.zeros((N, N), np.uint8)
for l in L:
    if not l["poly"] or l["name"] is None: fill(wl, LineString(l["p"]).buffer(l["w"]/2))
    else: fill(wl, LineString(l["p"]).buffer(l["w"]/2) if A[int(C-l["p"][0][1])-1, int(l["p"][0][0]+C)-1] == 0 else Polygon())
M = np.maximum(M, wl); M[Z < .25] = 0; M = cv2.morphologyEx(M, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); lake &= M
# --- roads and houses: water passes underneath -------------------------------
R = json.loads((OUT / "roads.json").read_text())
for r in R:
    r["sb"] = bool(r["br"] and len(r["p"]) > 1 and np.abs(np.array(r["p"])).max() < LIM and solid_bridge(r["p"], r["w"]))
_sb = [np.mean([r["p"][0], r["p"][-1]], 0) for r in R if r["sb"]]
for r in R:
    if r["br"] and not r["sb"] and r["hw"] in ("cycleway", "footway", "path") and any(np.hypot(*(np.mean([r["p"][0], r["p"][-1]], 0) - q)) < 9 for q in _sb): r["sb"] = True      # path right beside such a bridge
    if r["sb"]: r["br"] = False; print("short bridge kept as surveyed ground:", r["id"], r["name"], r["hw"])
br = [LineString(r["p"]).buffer(r["w"]/2 + 3, cap_style=2).union(LineString(r["p"]).buffer(2)) for r in R if r["br"] and len(r["p"]) > 1]; BR = unary_union(br); road = [(r, LineString(r["p"]).buffer(r["w"]/2 + (.6 if r["sb"] else .9 if r["hw"] not in ("path", "footway", "steps") else .35), cap_style=2).difference(BR)) for r in R if not r["br"] and len(r["p"]) > 1 and r["hw"] not in ("path", "steps")]
block = np.zeros((N, N), np.uint8); near = M > 0; W_ = cv2.dilate(M, np.ones((9, 9), np.uint8)); hitroads = 0
for r, g in road:
    x = np.array(r["p"]); k = (np.abs(x) < C-2).all(1); x = x[k]
    if len(x): fill(block, g)
for _, _, q in osm.buildings(): fill(block, q.buffer(.6))
cut = (M > 0) & (block > 0); M[block > 0] = 0
n_, lb, st, _ = cv2.connectedComponentsWithStats((M > 0).astype(np.uint8), connectivity=8); M[np.isin(lb, np.nonzero(st[:, 4] < 7)[0])] = 0
print("water cells on roads or under houses removed:", int(cut.sum()))
# --- surface height: along-stream profile, level across, falling downstream --
P, T_, S_, F_ = [], [], [], []
for k, l in enumerate(L):
    p = l["p"]; t = np.gradient(p, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; nn = np.c_[-t[:, 1], t[:, 0]]; hw = 7 if l["poly"] else 1.; o = np.arange(-hw, hw+.01, .5); X = p[:, None] + nn[:, None]*o[None, :, None]; h = stage.at(Z, X[..., 0], X[..., 1]); ij = np.clip(np.stack([C-X[..., 1], X[..., 0]+C], -1).astype(int), 0, N-1); ok = (A[ij[..., 0], ij[..., 1]] > 0) if l["poly"] else np.ones(h.shape, bool); bl = block[ij[..., 0], ij[..., 1]] > 0; ok &= ~bl
    z = np.array([np.percentile(a[b], 30) if b.sum() > 1 else np.nan for a, b in zip(h, ok)]); g = np.isfinite(z)
    if g.sum() < 2: continue
    z = np.interp(np.arange(len(z)), np.flatnonzero(g), z[g]); f = np.minimum.accumulate(z); b = np.maximum.accumulate(z[::-1])[::-1]      # OSM draws water downstream
    if np.median(z[-5:]) > np.median(z[:5]) + .5: print("   line drawn upstream?", l["name"]); f, b = np.maximum.accumulate(z), np.minimum.accumulate(z[::-1])[::-1]
    z = np.where(f < z-.6, f, (f+b)/2); z = np.minimum(z, f+.5); z = gaussian_filter1d(z, 2.5, mode="nearest"); z = np.minimum.accumulate(z) if z[0] >= z[-1] else z
    slope = np.clip(-np.gradient(gaussian_filter1d(z, 4, mode="nearest")), 0, .6); P.append(p); S_.append(z+.04); F_.append(t*slope[:, None]); l["z"] = z+.04
P, S_, F_ = np.concatenate(P), np.concatenate(S_), np.concatenate(F_); tree = cKDTree(P)
W = cv2.dilate(M, np.ones((3, 3), np.uint8)) > 0; W &= block == 0; r, c = np.nonzero(W); xy = np.c_[c-C+.5, C-r-.5]; d, i = tree.query(xy, k=6); w = 1/(d+.35)**2; w /= w.sum(1, keepdims=True); s = (S_[i]*w).sum(1); fl = (F_[i]*w[..., None]).sum(1); far = d[:, 0] > 30
S = np.full((N, N), np.nan, np.float32); S[r, c] = s; lz = cv2.connectedComponents((lake > 0).astype(np.uint8)); FX, FN = np.zeros((N, N), np.float32), np.zeros((N, N), np.float32); FX[r, c], FN[r, c] = fl.T
for k in range(1, lz[0]): m = lz[1] == k; md = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; S[md & W] = np.percentile(Z[m], 20) + .03; FX[md] = FN[md] = 0      # ponds are level
bad = np.zeros((N, N), bool); bad[r[far], c[far]] = True; bad &= lake == 0; W &= ~bad; M[bad] = 0
m = (M > 0).astype(np.float32); ms = cv2.GaussianBlur(np.where(W, np.nan_to_num(S), 0)*W.astype(np.float32), (0, 0), 1.0)/np.maximum(cv2.GaussianBlur(W.astype(np.float32), (0, 0), 1.0), 1e-3); S = np.where(W, ms, np.nan)
# where measured ground stands well above the water, the mapped outline has taken in some bank, quay or cliff: that stays land (not under bridges, where the survey fills the gap with ground)
bm = np.zeros((N, N), np.uint8); [fill(bm, g) for g in br]; [fill(bm, LineString(r["p"]).buffer(r["w"]/2 + 4, cap_style=2)) for r in R if r["sb"]]; land = (M > 0) & (S < Z - np.where(A > 0, 1.3, 1.0)) & ~((bm > 0) & (S > Z - 5)); land = cv2.morphologyEx(land.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0; land &= bm == 0
M[land] = 0; n_, lb, st, _ = cv2.connectedComponentsWithStats((M > 0).astype(np.uint8), connectivity=8); M[np.isin(lb, np.nonzero(st[:, 4] < 12)[0])] = 0; W &= cv2.dilate(M, np.ones((3, 3), np.uint8)) > 0; print("mapped as water but measured as land:", int(land.sum()), "cells")
# --- bed and banks -----------------------------------------------------------
dist = cv2.distanceTransform((M > 0).astype(np.uint8), cv2.DIST_L2, 5); dep = np.clip(.16 + .16*dist, .2, 1.1); wet = M > 0; Z[wet] = np.minimum(Z[wet], (S-dep)[wet])
rim = W & ~wet; low = rim & (Z < S+.06); lift = np.where(low, np.minimum(S+.06 - Z, .8), 0); Z[low] += lift[low]      # the bank next to the water must hold it
K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)); ring = (cv2.dilate(wet.astype(np.uint8), K) > 0) & ~wet & ~rim & (block == 0); av = cv2.blur(Z, (3, 3)); Z[ring] = .5*Z[ring] + .5*np.minimum(av[ring], Z[ring])      # soften the cut
leak = rim & (Z < S-.02); W &= ~leak
# --- culverts: where a stream line enters or leaves a road ------------------
CV = []; rt = STRtree([g for _, g in road])
for l in L:
    if "z" not in l: continue
    p = l["p"]; ins = np.zeros(len(p), bool); sb = np.zeros(len(p), bool)
    for k in rt.query(LineString(p)):
        g = road[k][1]; hit = np.array([g.contains(Point(q)) for q in p]); ins |= hit; sb |= hit & road[k][0]["sb"]
    e = np.flatnonzero(np.diff(np.r_[0, ins.astype(int), 0])); runs = list(zip(e[::2], e[1::2]))
    for a, b in runs:
        if b-a < 2 or b-a > 60: continue
        for j, sg in ((a, 1), (b-1, -1)):
            if 1 < j < len(p)-2: t = p[min(j+2, len(p)-1)] - p[max(j-2, 0)]; t = t/np.hypot(*t)*sg; big = sb[a:b].any(); c = p[j]-t*((2.1 if stage.at(Z0, *(p[j]+t*2.))[0] - l["z"][j] > 1.7 else 1.) if big else .35); CV.append([*np.round(c, 2).tolist(), round(float(l["z"][j]), 2), *np.round(t, 3).tolist(), round(min(1.6, max(.6, l["w"]*.45)) if not l["poly"] else 2.2, 2)])
            if big and 1 < j < len(p)-2:      # opening of a short bridge: clear width from the water, height up to the surveyed road
                e = np.arange(-9, 9.1, .5); m = np.array([-t[1], t[0]]); q = p[j] - t*3. + m*e[:, None]; k = np.array([M[int(np.clip(C-y, 0, N-1)), int(np.clip(x+C, 0, N-1))] > 0 for x, y in q]); y = [i for i in range(len(e)) if k[i]]; w0, w1 = (e[y[0]], e[y[-1]]) if y else (-l["w"]/2, l["w"]/2); q = p[j] + t*2.; CV[-1] = [*np.round(c + m*np.clip((w0+w1)/2, -l["w"]/2, l["w"]/2), 2).tolist(), *CV[-1][2:5], round(float(np.clip(w1-w0+.6, 1.6, min(12, l["w"]*1.6+1))), 2), round(float(stage.at(Z0, *q)[0]), 2)]; print("   opening", CV[-1])
(OUT / "culverts.json").write_text(json.dumps(CV)); stage.put("river", Z)
# --- mesh --------------------------------------------------------------------
I = -np.ones((N, N), np.int64); r, c = np.nonzero(W); I[r, c] = np.arange(len(r)); V = np.c_[c-C+.5, C-r-.5, S[r, c], FX[r, c], FN[r, c], S[r, c]-Z[r, c]].astype("<f4")
q = (I[:-1, :-1] >= 0) & (I[:-1, 1:] >= 0) & (I[1:, :-1] >= 0) & (I[1:, 1:] >= 0); a, b_, c_, d_ = I[:-1, :-1][q], I[:-1, 1:][q], I[1:, :-1][q], I[1:, 1:][q]; T = np.c_[a, c_, b_, b_, c_, d_].astype("<u4").ravel().reshape(-1, 3)
from shapely import contains_xy; RU = unary_union([LineString(r_["p"]).buffer(max(r_["w"]/2 - .2, .5), cap_style=2) for r_ in R if not r_["br"] and len(r_["p"]) > 1 and r_["hw"] not in ("path", "steps", "footway")]).difference(BR); onr = contains_xy(RU, V[:, 0], V[:, 1]); T = T[~onr[T].any(1)]; keep_ = np.zeros(len(V), bool); keep_[T.ravel()] = True; ix_ = np.cumsum(keep_) - 1; V, T = V[keep_], ix_[T].astype("<u4").ravel(); print("stream mesh corners cut away at road edges:", int(onr.sum()))
(OUT / "river.bin").write_bytes(struct.pack("<II", len(V), len(T)) + V.tobytes() + T.tobytes())
V2 = np.c_[c-C+.5, C-r-.5, S[r, c], FX[r, c], FN[r, c], S[r, c]-Z[r, c]]; wv = V2[wet[r, c]]; print("water cells", int(wet.sum()), "ground above water inside the bed", int((wv[:, 5] <= 0).sum()), "depth p5/50/95", np.percentile(wv[:, 5], [5, 50, 95]).round(2), "| ground lowered p50/95/max", np.percentile((Z0-Z)[wet], [50, 95, 100]).round(2), "bank raised cells", int(low.sum()), "max", round(float(lift.max()), 2), "| culvert mouths", len(CV), "| on roads", int(((M > 0) & (block > 0)).sum()))

if "--dbg" in sys.argv:
    dz = np.where(wet, Z0-Z, 0); o = np.argsort(-dz.ravel())[:3000:60]; seen = []
    for k in o:
        i, j = divmod(int(k), N); q = (j-C, C-i)
        if all(math.hypot(q[0]-a, q[1]-b) > 25 for a, b, *_ in seen): seen.append((*q, round(float(dz[i, j]), 1), round(float(S[i, j]), 1), round(float(Z0[i, j]), 1), "mapped area" if A[i, j] else "line")); print(seen[-1])
