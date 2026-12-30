"""Places for fishing and skiing (public/world/play.json), from OpenStreetMap: named rivers and lakes, ski runs, and one timed slalom course.
Names, water and centre lines of the runs are mapped. The slalom gates are an addition for the game: they follow a mapped run, but no such course is mapped there."""
import json, math, sys, numpy as np; from PIL import Image; from pyproj import Transformer
from pathlib import Path; from shapely.geometry import LineString, Polygon; R = Path(__file__).resolve().parents[2]; T = Transformer.from_crs(4326, 25832, always_xy=True)
def loc(g): g = [q for q in g if q]; e, n = T.transform([q["lon"] for q in g], [q["lat"] for q in g]); return np.c_[np.array(e)-393500, np.array(n)-6910200]
rivers, lakes, runs, seen = [], [], [], set()
for a in ("", "_fjell", "_bygd", "_dal1", "_dal2", "_dal3"):
    for e in json.loads((R / f"data/raw{a}/osm/stranda.json").read_text("utf8"))["elements"]:
        t = e.get("tags", {}); k = (e["type"], e["id"])
        if k in seen or not e.get("geometry"): continue
        seen.add(k)
        if t.get("waterway") in ("river", "stream") and t.get("name"):
            l = LineString(loc(e["geometry"])); rivers.append(dict(name=t["name"], p=[[round(v) for v in l.interpolate(s).coords[0]] for s in np.arange(0, l.length+20, 20)]))
        elif t.get("natural") == "water" and t.get("water") not in ("river", "stream") and len(e["geometry"]) > 3:
            q = Polygon(loc(e["geometry"])).buffer(0); c = q.representative_point()
            if q.area > 400: lakes.append(dict(name=t.get("name", ""), c=[round(c.x), round(c.y)], a=round(q.area), p=[[round(x), round(y)] for x, y in np.array(q.simplify(3).exterior.coords if q.geom_type == "Polygon" else [])]))
        if a == "_fjell" and t.get("piste:type") == "downhill" and t.get("area") != "yes": runs.append((t.get("piste:difficulty", ""), LineString(loc(e["geometry"]))))
h = np.asarray(Image.open(R / "public/world/height_fjell.webp").convert("RGB")).astype(float); STEP = float(sys.argv[1]); H = (h[..., 0]*256 + h[..., 1])*STEP - 20
def z(x, n): return H[int(np.clip(2560-(n+1024), 0, 5119)), int(np.clip(x+4944+2560, 0, 5119))]
best = None
for d, l in runs:      # the straightest 420 m with a steady fall of 9 to 17 degrees
    if l.length < 430: continue
    if z(*l.coords[0]) < z(*l.coords[-1]): l = l.reverse()
    for s in np.arange(0, l.length-420, 20):
        P = np.array([l.interpolate(s+u).coords[0] for u in np.arange(0, 421, 20)]); y = np.array([z(*p) for p in P]); g = -np.diff(y)/20; bend = np.abs(np.diff(np.unwrap(np.arctan2(*np.diff(P, axis=0).T)))).sum()
        f = abs(np.degrees(np.arctan(g.mean()))-13)*.25 + g.std()*8 + bend + (g.min() < .05)*4
        if best is None or f < best[0]: best = (f, d, P, y)
f, d, P, y = best; l = LineString(P); gates = []
for i, s in enumerate(np.arange(26, 400, 24.5)):
    a, b, c = (np.array(l.interpolate(v).coords[0]) for v in (s-4, s+4, s)); t = (b-a)/np.linalg.norm(b-a); q = c + np.array([t[1], -t[0]])*(1.5 if i % 2 else -1.5); gates.append([round(q[0], 1), round(q[1], 1), round(float(t[0]), 3), round(float(t[1]), 3)])
e = lambda s: [round(float(v), 1) for v in l.interpolate(s).coords[0]]; t = P[1]-P[0]; t /= np.linalg.norm(t); u = P[-1]-P[-2]; u /= np.linalg.norm(u)
course = dict(start=e(4)+[round(float(v), 3) for v in t], end=e(416)+[round(float(v), 3) for v in u], gates=gates, drop=round(float(y[0]-y[-1])))
(R / "public/world/play.json").write_text(json.dumps(dict(rivers=rivers, lakes=lakes, runs=[dict(d=d, p=[[round(v, 1) for v in q] for q in l.coords]) for d, l in runs], course=course), ensure_ascii=False, separators=(",", ":")), "utf8")
print("rivers", len(rivers), "lakes", len(lakes), [k["name"] for k in lakes if k["name"]], "runs", len(runs), round(sum(l.length for _, l in runs)/1000, 1), "km; course", d, course["start"], course["end"], "drop", course["drop"], "fit", round(f, 2)); print("near the resort", [(k["name"], k["c"], k["a"], round(z(*k["c"]))) for k in lakes if -7500 < k["c"][0] < -2400 and -3500 < k["c"][1] < 1500])
