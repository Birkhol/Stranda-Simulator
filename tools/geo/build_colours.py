"""Measured wall and roof colours for buildings too far from the road for a photo facade: sample up to 220 m panoramas with a line-of-sight test against the surface model.
Updates data/derived/buildings.json: src 'colour' for walls and rsrc 'measured' for roofs. Buildings no panorama can see keep their estimated colour."""
from panotex import *; import time; from multiprocessing import Pool
F = DER / "buildings.json"; T = np.linspace(.03, .985, 64)[:, None]
def sees(p, x, y, z, clear):
    d = math.hypot(p["px"]-x.mean(), p["pn"]-y.mean()); t = T[:max(12, min(64, int(d/1.5)))] if d < 90 else T; X, Y, Z = x + (p["px"]-x)*t, y + (p["pn"]-y)*t, z + (p["h"]-z)*t; far = np.hypot(X-x, Y-y) > clear; return ~((sample(DOM(), X, Y, True) > Z + .1) & far).any(0)
def colour(P, N, clear, need):
    c = P.mean(0); v = XY - c[:2]; d = np.hypot(*v.T); f = (v @ N[:2] + (np.array([p["h"] for p in POSES]) - c[2])*N[2]) / np.maximum(d, 1); q = np.where((f > .1) & (d > 4) & (d < 300), np.minimum(f, .6)/np.maximum(d, 25), 0); S = []
    for i in np.argsort(-q)[:150:3]:
        if q[i] <= 0: break
        ok = sees(POSES[i], P[:, 0], P[:, 1], P[:, 2], clear)
        if ok.sum() < 6: continue
        s, k, r = look(POSES[i], P[None, :, 0], P[None, :, 1], P[None, :, 2]); s = s[0][ok & k[0]]
        if len(s) >= 6: S.append(s)
        if sum(map(len, S)) > need*3: break
    if not S or sum(map(len, S)) < need: return None
    s = np.concatenate(S); s = s[~((s[:, 1] > s[:, 2]*1.05) & (s[:, 1] > s[:, 0]*1.18))]      # drop foliage
    if len(s) < need*.6: return None
    l = s.mean(1); a, b = np.percentile(l, [40, 85]); return np.median(s[(l >= a) & (l <= b)], 0)[::-1]
def job(b):
    o = {}
    if b["src"] == "estimated":
        P = []; Ns = []
        for w in sorted((w for w in b["walls"] if w["outer"] and w["L"] > 2.5), key=lambda w: -w["L"])[:4]:
            a, e = np.array(w["a"]), np.array(w["b"]); d = (e-a)/w["L"]; n = np.array([d[1], -d[0]]); top = min(z for _, z in w["pr"]); s, z = np.meshgrid(np.linspace(.4, w["L"]-.4, 9), np.linspace(w["g"]+1.1, max(top-.4, w["g"]+1.3), 5)); q = a + d*s.reshape(-1, 1) + n*.04; c = colour(np.c_[q, z.ravel()], np.r_[n, 0], 2.4, 14)
            if c is not None: P.append(c*w["L"]); Ns.append(w["L"])
        if P: o["col"] = (np.sum(P, 0)/sum(Ns)).tolist(); o["src"] = "colour"
    C = []
    for r in b["roofs"]:
        A, B, K = r["pl"]; p = np.array(r["p"]); 
        if math.hypot(A, B) < .1 or len(p) < 3: continue
        g = np.stack(np.meshgrid(np.linspace(p[:, 0].min(), p[:, 0].max(), 14), np.linspace(p[:, 1].min(), p[:, 1].max(), 14)), -1).reshape(-1, 2); m = np.array([cv2.pointPolygonTest(p.astype(np.float32), (float(x), float(y)), True) > .35 for x, y in g]); g = g[m]
        if len(g) < 8: continue
        c = colour(np.c_[g, g @ [A, B] + K + .1], np.array([-A, -B, 1])/math.sqrt(A*A+B*B+1), 3.2, 12)
        if c is not None: C.append((c, len(g)))
    if C: o["roof"] = (sum(c*k for c, k in C)/sum(k for _, k in C)).tolist()
    return b["id"], o
SEEN = {461126971: ((112, 30, 42), (4, 112, 98, 60))}      # read off a panorama by eye: Stova at the ski centre, red boards under a dry turf roof
if __name__ == "__main__":
    t = time.time(); D = json.loads(F.read_text()); by = {b["id"]: b for b in D}; nc = nr = 0; O = sorted(D, key=lambda b: (int(b["c"][0]//90), int(b["c"][1]//90)))
    with Pool(7) as pool:
        for i, o in pool.imap_unordered(job, O, chunksize=8):
            b = by[i]
            if "col" in o: b["col"], b["src"] = [round(x, 1) for x in o["col"]], "colour"; nc += 1
            if "roof" in o:      # roofs face the open sky, so they photograph brighter than walls of the same material
                c = np.array(o["roof"]); c = 255*((c/255)**2.2*.62)**(1/2.2); b["roof"] = [b["roof"][0], *c.round(1).tolist()]; b["rsrc"] = "measured"; nr += 1
    for i, (c, r) in SEEN.items():
        if i in by: by[i]["col"], by[i]["src"], by[i]["roof"], by[i]["rsrc"] = list(c), "colour", list(r), "measured"
    F.write_text(json.dumps(D)); print("wall colours measured", nc, "roof colours measured", nr, "of", len(D), {s: sum(b["src"] == s for b in D) for s in ("photo", "colour", "estimated")}, f"{time.time()-t:.0f}s")
