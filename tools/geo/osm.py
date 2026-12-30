"""OSM extract in local metres (x east, n north)."""
import sys; sys.path.insert(0, __file__.rsplit("osm.py", 1)[0])
import json, numpy as np
from config import *
from pyproj import Transformer
from shapely.geometry import Polygon, LineString
from shapely.validation import make_valid
_T = Transformer.from_crs(4326, 25832, always_xy=True)
def to_local(lon, lat):
    e, n = _T.transform(np.asarray(lon, float), np.asarray(lat, float)); return e - E0, n - N0
EL = json.loads((RAW / "osm/stranda.json").read_text("utf8"))["elements"]
def pts(e):
    g = [q for q in e["geometry"] if q]; x, n = to_local([q["lon"] for q in g], [q["lat"] for q in g]); return np.column_stack([x, n])
def tags(e): return e.get("tags", {})
def rings(e):
    """Closed outer rings of a way or multipolygon relation as shapely polygons (holes subtracted)."""
    if e["type"] == "way":
        p = pts(e); return [Polygon(p)] if len(p) >= 4 and np.allclose(p[0], p[-1]) else []
    if e["type"] != "relation": return []
    from shapely.ops import polygonize, unary_union
    L = {"outer": [], "inner": []}
    for m in e.get("members", []):
        if m["type"] == "way" and m.get("geometry"): L.setdefault(m["role"] or "outer", []).append(LineString(pts(m)) if len(m["geometry"]) > 1 else None)
    o = unary_union(list(polygonize(unary_union([l for l in L["outer"] if l])))) if L["outer"] else None
    if o is None or o.is_empty: return []
    if L["inner"]: o = o.difference(unary_union(list(polygonize(unary_union([l for l in L["inner"] if l])))))
    return list(o.geoms) if o.geom_type == "MultiPolygon" else [o]
def buildings():
    out = []
    for e in EL:
        if "building" not in tags(e) or tags(e)["building"] == "no": continue
        for p in rings(e):
            if not p.is_valid: p = make_valid(p)
            for q in (p.geoms if hasattr(p, "geoms") else [p]):
                if q.geom_type == "Polygon" and q.area > 3 and max(abs(q.centroid.x), abs(q.centroid.y)) < CORE_HALF - 30: out.append((e["id"], tags(e), q))
    return out
