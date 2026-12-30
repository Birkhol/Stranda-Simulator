"""Prepared ski runs and cross-country tracks at the resort, as distance from the edge of the run (data/world/fjell/pistes.png, 2 m cells; merge_areas.py puts it in the alpha channel of fjell_land.webp).
Centre lines: OpenStreetMap. Widths are ESTIMATED (30 m for downhill runs, 5 m for tracks), because the map has none. Ungroomed back-country routes are left out.
Value 128 = edge, 8 steps per metre, lower = inside; 255 = nowhere near a run; never 0, because webp drops the colour of fully transparent cells."""
import os; os.environ["STRANDA_AREA"] = "fjell"
import sys; sys.path.insert(0, __file__.rsplit("build_pistes.py", 1)[0])
import cv2, numpy as np
from config import *
import osm
N = 2*CORE_HALF//2; D = np.full((N, N), 99., np.float32); km = [0., 0.]
for e in osm.EL:
    t = osm.tags(e); k = t.get("piste:type")
    if e["type"] != "way" or k not in ("downhill", "connection", "nordic") or t.get("piste:grooming") == "backcountry": continue
    p = osm.pts(e); m = np.full((N, N), 255, np.uint8); cv2.polylines(m, [np.rint(np.column_stack([p[:, 0]+CORE_HALF, CORE_HALF-p[:, 1]])/2*16).astype(np.int32)], False, 0, 1, shift=4)
    if m.min(): continue
    km[k == "nordic"] += np.hypot(*np.diff(p, axis=0).T).sum()/1000; D = np.minimum(D, cv2.distanceTransform(m, cv2.DIST_L2, 5)*2 - (2.5 if k == "nordic" else 15.))
cv2.imwrite(str(ROOT / "data/world/fjell/pistes.png"), np.clip(np.rint(128 + D*8), 1, 255).astype(np.uint8)); print("km of runs, tracks", np.round(km, 1), "groomed ha", round(float((D < 0).sum()*4/1e4), 1))
