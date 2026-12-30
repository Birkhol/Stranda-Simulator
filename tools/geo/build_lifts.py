"""Ski lifts at Strandafjellet -> public/world/lifts.json (game coordinates). Run with STRANDA_AREA=fjell.
Measured: stations and towers (OpenStreetMap), ground (laser), tower height (highest laser or image-matching point within 3 m of the mapped tower).
Estimated: towers no survey caught (typical height for the lift type), rope sag, and everything about the look of the parts."""
from skyline import *; import osm, json, numpy as np
assert AREA == "fjell"; las = load(filled("dom_ndh2015_core_1m.npy"), CORE_HALF); TYP = dict(chair_lift=11.5, mixed_lift=12.5); el = json.loads((ROOT / "data/raw/fjell/survey.json").read_text("utf8"))["elements"]
PY = [osm.to_local(e["lon"], e["lat"]) for e in el if e["type"] == "node" and e.get("tags", {}).get("aerialway") == "pylon"]; PY = np.array(PY, float); out = []; seen = [0, 0]
g = lambda x, n: float(sample(DTM(), np.array([x]), np.array([n]))[0])
def top(x, n):
    d = np.array([(a, b) for a in np.arange(-3, 3.1, .5) for b in np.arange(-3, 3.1, .5)]); q = g(x, n); return max(float((sample(L, x + d[:, 0], n + d[:, 1], True)).max()) - q for L in (las, DOM()))
for e in el:
    t = e.get("tags", {}); k = t.get("aerialway")
    if e["type"] != "way" or k in (None, "station", "zip_line"): continue
    P = osm.pts(e)
    if np.abs(P).max() > CORE_HALF - 60: continue
    a, b = P[0], P[-1]
    if g(*a) > g(*b): a, b = b, a      # a = lower station
    u = (b-a)/np.hypot(*(b-a)); L = float(np.hypot(*(b-a))); T = []
    for p in PY:
        s = float((p-a) @ u); o = float(abs((p-a) @ np.array([-u[1], u[0]])))
        if o > 8 or not 4 < s < L-4: continue
        c = a + u*s; h = top(*c); lim = (6, 24) if k in TYP else (3.5, 11); ok = lim[0] < h < lim[1]; typ = TYP.get(k, 7.); seen[not ok] += 1; T.append([*c, g(*c), round(h if ok else typ, 2), int(ok)])
    T.sort(key=lambda q: (q[0]-a[0])*u[0] + (q[1]-a[1])*u[1]); f = lambda p: [round(float(p[0] + AREA_C[0]), 2), round(float(p[1] + AREA_C[1]), 2)]
    cap, dur = t.get("aerialway:capacity"), t.get("aerialway:duration", ""); m = [float(x.replace(",", ".")) for x in dur.split(":")] if dur else []
    out.append(dict(name=t.get("name"), kind=k, a=[*f(a), round(g(*a), 2)], b=[*f(b), round(g(*b), 2)], cap=int(cap) if cap else None, sec=round(m[0]*60 + (m[1] if len(m) > 1 else 0)) if m else None, towers=[[*f(q), round(q[2], 2), q[3], q[4]] for q in T]))
    print(t.get("name"), k, round(L), "m, towers", len(T), "heights", [q[3] for q in T])
(PUB / "lifts.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), "utf8"); print("tower heights measured", seen[0], "typical", seen[1])
