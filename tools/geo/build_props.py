"""Map footprints (OSM) and parked-car bays. Bay layout and occupancy are ESTIMATED: parking areas are real, individual cars are not."""
import json, math, numpy as np
from shapely.geometry import Polygon, box
from shapely import affinity
from shapely.strtree import STRtree
from config import *
import osm
B = osm.buildings(); T = STRtree([p for *_, p in B]); bays = []; areas = []
for e in osm.EL:
    t = osm.tags(e)
    if t.get("amenity") != "parking" or t.get("parking") in ("underground", "multi-storey"): continue
    for P in osm.rings(e):
        if P.area < 40 or max(abs(P.centroid.x), abs(P.centroid.y)) > CORE_HALF - 40: continue
        areas.append([[round(x, 1), round(y, 1)] for x, y in P.exterior.coords]); r = np.array(P.minimum_rotated_rectangle.exterior.coords)[:4]; d = r[1] - r[0], r[2] - r[1]; u = d[0] if np.hypot(*d[0]) > np.hypot(*d[1]) else d[1]; a = math.atan2(u[1], u[0]); Q = affinity.rotate(P, -a, origin=(0, 0), use_radians=True); x0, y0, x1, y1 = Q.bounds; y = y0 + 0.4; k = 0
        while y + 4.9 < y1 + 0.6:
            n = int((x1 - x0) // 2.5)
            for i in range(n):
                x = x0 + (i + .5) * 2.5; bx = box(x - .95, y + .2, x + .95, y + 4.7)
                if not Q.buffer(.4).contains(bx): continue
                c, s = math.cos(a), math.sin(a); X, Y = x * c - (y + 2.45) * s, x * s + (y + 2.45) * c; W = affinity.rotate(bx, a, origin=(0, 0), use_radians=True)
                if any(T.geometries[j].intersects(W) for j in T.query(W)): continue
                h = math.sin(X * 12.9898 + Y * 78.233) * 43758.5453 % 1
                if h < .42: bays.append([round(X, 2), round(Y, 2), round(a + math.pi / 2 + (math.pi if h < .13 else 0), 3)])
            y += 4.9 + (6.2 if k % 2 == 0 else 0); k += 1
fp = [[[round(x, 1), round(y, 1)] for x, y in p.simplify(.3).exterior.coords] for *_, p in B]
piers = [[[round(x, 2), round(y, 2)] for x, y in osm.pts(e)] for e in osm.EL if osm.tags(e).get("man_made") == "pier" and e["type"] == "way"]
fer = [[[round(x, 1), round(y, 1)] for x, y in osm.pts(e)] for e in osm.EL if osm.tags(e).get("route") == "ferry" and e["type"] == "way" and osm.tags(e).get("ref") == "60"]
(OUT / "props.json").write_text(json.dumps({"bays": bays, "parking": areas, "footprints": fp, "piers": piers, "ferry": fer}, separators=(",", ":"))); print(len(bays), "bays", len(areas), "areas", len(fp), "footprints", [len(p) for p in piers], fer and (fer[0][:4], fer[0][-2:]))
o = json.load(open(OUT / "objects.json")); from collections import Counter; print(Counter((l["t"], l["c"]) for l in o["lines"]), Counter(k["m"] for k in o["kerbs"]), o["kerbs"][:1]); print([(p["v"], p["p"]) for p in o["poi"] if p["v"] in ("post_box", "ferry_terminal", "recycling", "charging_station")])
