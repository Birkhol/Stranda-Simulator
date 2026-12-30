"""Trees (canopy maxima + NIBIO SR16 species) and far land cover."""
import sys; sys.path.insert(0, __file__.rsplit("build_trees.py", 1)[0])
import numpy as np, cv2, json, collections, math
from config import *
q = np.load(DER / "trees_raw.npz"); x, n, h, sp, hard = (q[k] for k in ("x", "n", "h", "sp", "hard"))
def species(bgra):       # 0 deciduous, 1 spruce, 2 pine, -1 unmapped
    c = bgra[:, :3].astype(int); ref = np.array([[130, 220, 255], [56, 176, 82], [101, 170, 205]]); d = np.abs(c[:, None] - ref).sum(-1); return np.where(bgra[:, 3] < 128, -1, d.argmin(1))
s = species(sp); rng = np.random.default_rng(7); keep = ~(hard & (h < 6.5)) & (h < 42) & ~((s < 0) & (h < 3.2))
u = rng.random(len(x)); t = np.where(s == 1, np.where(u < .82, 1, 0), np.where(s == 2, np.where(u < .7, 2, 0), np.where((s == 0) & (u < .05), 1, 0)))
t = np.where(h < 3.4, np.where(t == 1, 1, 3), t); t = np.where((t == 0) & (rng.random(len(x)) < .45), 4, t)      # 3 shrub, 4 birch-like deciduous
R = [(np.array(r["p"]), r["w"]) for r in json.loads((OUT / "roads.json").read_text()) if r["hw"] in ("primary", "secondary", "residential", "unclassified", "service")]
def road_dist(px, pn):
    d = np.full(len(px), 1e9)
    for p, w in R:
        for (ax, ay), (bx, by) in zip(p[:-1], p[1:]): vx, vy = bx-ax, by-ay; k = np.clip(((px-ax)*vx + (pn-ay)*vy) / max(vx*vx+vy*vy, 1e-6), 0, 1); d = np.minimum(d, np.hypot(px-ax-k*vx, pn-ay-k*vy))
    return d
c = (AREA == "core") & (np.abs(x-80) < 330) & (np.abs(n-20) < 260) & np.isin(t, (0, 3, 4)) & (h > 3) & (h < 7.6); c[c] &= road_dist(x[c], n[c]) < 16; t = np.where(c, 5, t)      # pruned street lindens in the centre (seen in Vegbilder)
LOCATED = ((178.18, 70.96, 8.5, 6), (343.9, -692.8, 17.0, 6), (91.46, 15.66, 4.4, 5), (134.08, 3.87, 5.2, 5), (143.83, 3.19, 5.4, 5), (-42.21, 68.6, 6.3, 5), (46.63, 33.99, 7.2, 5),
    (97.9, 19.0, 1.9, 3), (102.8, 19.2, 2.2, 3), (31.7, 51.5, 7.5, 0), (35.6, 51.2, 5.5, 4), (39.4, 51.0, 6.5, 0), (42.5, 52.5, 5.0, 4), (33.8, 50.2, 2.4, 3), (37.4, 50.0, 2.6, 3), (41.0, 50.6, 2.2, 3))      # shrubs by the church wall; garden behind the car park
if AREA != "core": LOCATED = ()
for px, pn, ph, pt in LOCATED:      # type 6 columnar and 5 pruned lindens located in panoramas (ray from the calibrated photo to the terrain); the second one's top is outside the photo, so its height is estimated
    d = np.hypot(x-px, n-pn); i = int(d.argmin())
    if d[i] < (4 if pt == 5 else 1.2 if pt == 3 else 3): x[i], n[i], h[i], t[i], keep[i] = px, pn, ph, pt, True
    else: x, n, h, t, keep = (np.append(a, b) for a, b in zip((x, n, h, t, keep), (px, pn, ph, pt, True)))
from skyline import DOM, DTM, sample; from panotex import in_building
TH = CORE_HALF-58; g = np.arange(-TH, TH, 1.); X, Y = np.meshgrid(g, g[::-1]); chm = np.concatenate([sample(DOM(), a, b) - sample(DTM(), a, b) for a, b in zip(np.array_split(X, 16), np.array_split(Y, 16))]).astype(np.float32); CAN = np.load(DER / "canopy.npy").astype(np.float32); chm = np.where(sample((CAN, CORE_HALF, 0., 0.), X, Y) > 3, sample((CAN, CORE_HALF, 0., 0.), X, Y), chm).astype(np.float32); sdf = cv2.imread(str(OUT / "core_sdf.webp"), cv2.IMREAD_UNCHANGED)[..., :3].max(-1); k = sdf.shape[0]/(2*CORE_HALF); hd = sdf[((CORE_HALF-Y)*k).astype(int), ((X+CORE_HALF)*k).astype(int)] > 112
c8 = cv2.GaussianBlur(chm, (0, 0), .6); pk = (c8 >= cv2.dilate(c8, np.ones((3, 3), np.uint8)) - 1e-4) & (chm > .75) & (chm < 3.3) & ~hd & (cv2.dilate((in_building(X, Y) > 0).astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
i, j = np.nonzero(pk); tall = np.zeros(chm.shape, np.uint8); ti = np.round(TH-n).astype(int).clip(0, len(g)-1); tj = np.round(x+TH).astype(int).clip(0, len(g)-1); tall[ti, tj] = 1; ok = cv2.dilate(tall, np.ones((3, 3), np.uint8))[i, j] == 0; i, j = i[ok], j[ok]
R2 = np.zeros(chm.shape, np.uint8); [cv2.polylines(R2, [np.round((p*[1, -1] + TH)).astype(np.int32)], False, 1) for p, w in R]; rd = cv2.distanceTransform(1-R2, cv2.DIST_L2, 5)
u2 = rng.random(chm.shape); un = (chm > 5) & ~hd & (rd < 85) & (u2 < .045) & (cv2.dilate((in_building(X, Y) > 0).astype(np.uint8), np.ones((5, 5), np.uint8)) == 0); ui, uj = np.nonzero(un)      # understorey below closed canopy near roads: density estimated from the panoramas
if len(i) > 90000: s_ = rng.permutation(len(i))[:90000]; i, j = i[s_], j[s_]
if len(ui) > 90000: s_ = rng.permutation(len(ui))[:90000]; ui, uj = ui[s_], uj[s_]
ax = np.r_[g[j] + rng.uniform(-.4, .4, len(j)), g[uj] + rng.uniform(-.5, .5, len(uj))]; an = np.r_[g[::-1][i] + rng.uniform(-.4, .4, len(i)), g[::-1][ui] + rng.uniform(-.5, .5, len(ui))]; ah = np.r_[chm[i, j]*1.12 + .1, rng.uniform(.7, 2.6, len(ui))]; print("shrubs measured", len(i), "understorey estimated", len(ui))
x, n, h, t, keep = np.r_[x, ax], np.r_[n, an], np.r_[h, ah], np.r_[t, np.full(len(ax), 3)], np.r_[keep, np.ones(len(ax), bool)]
B = json.loads((OUT / "bridges.json").read_text())
for b in B: e = np.c_[x, n] - b["a"]; u_ = e @ b["d"]; v_ = e @ b["n"]; keep &= ~((u_ > -1.5) & (u_ < b["L"]+1.5) & (np.abs(v_) < b["w"]/2 + 1.2))
SD = cv2.imread(str(OUT / "core_sdf.webp"), cv2.IMREAD_UNCHANGED)[..., :3].max(-1).astype(np.float32); kk = SD.shape[0]/(2*CORE_HALF); hv = lambda a, b: (SD[np.clip((CORE_HALF-b)*kk, 0, SD.shape[0]-1).astype(int), np.clip((a+CORE_HALF)*kk, 0, SD.shape[1]-1).astype(int)]-128)/127*4
inn = (np.abs(x) < CORE_HALF-8) & (np.abs(n) < CORE_HALF-8)
loc = np.zeros(len(x), bool)
for px, pn, *_ in LOCATED: loc |= np.hypot(x-px, n-pn) < .02      # seen in photos: stay where they are
keep |= loc; bad = inn & ~loc & (hv(x, n) > .35); moved = 0
for i in np.nonzero(bad & keep)[0]:      # a trunk on asphalt is a crown leaning over it: move the trunk to the nearest verge, or drop it
    a_ = np.linspace(0, 2*math.pi, 24, endpoint=False); done = False
    for r_ in (1, 1.75, 2.5, 3.5):
        cx, cn = x[i]+np.cos(a_)*r_, n[i]+np.sin(a_)*r_; q_ = hv(cx, cn); j = int(q_.argmin())
        if q_[j] < -.3: x[i], n[i] = cx[j], cn[j]; done = True; moved += 1; break
    if not done: keep[i] = False
# light masts, goals, dugouts and railings at the sports grounds stand out in the surface model like small trees: nothing grows on or right beside the turf and track
import osm; from shapely.geometry import Polygon; from shapely.ops import unary_union; from shapely import contains_xy
SP = unary_union([Polygon(osm.pts(e)).buffer(0) for e in osm.EL if e.get("type") == "way" and len(osm.pts(e)) > 3 and (osm.tags(e).get("leisure") == "pitch" and osm.tags(e).get("surface") in ("artificial_turf", "asphalt") or e["id"] == 1266294458)]).buffer(3.2)
sp_ = contains_xy(SP, x, n) if not SP.is_empty else np.zeros(len(x), bool); print("false trees at sports grounds removed", int((sp_ & keep).sum())); keep &= ~sp_
print("trunks on asphalt", int(bad.sum()), "moved to the verge", moved)
if AREA == "core":
  GB = cv2.imread(str(GROUND / "base.webp"), cv2.IMREAD_UNCHANGED).astype(int); gi = json.loads((GROUND / "index.json").read_text())["base"]; gs = 4096/(2*gi["half"]); gx_, gy_ = ((x-gi["cx"]+gi["half"])*gs).astype(int), ((gi["cn"]+gi["half"]-n)*gs).astype(int); ins = (gx_ >= 0) & (gx_ < 4096) & (gy_ >= 0) & (gy_ < 4096)
  q_ = GB[gy_.clip(0, 4095), gx_.clip(0, 4095)]; paved = ins & (q_[:, 3] > 128) & (q_[:, 1] <= np.maximum(q_[:, 0], q_[:, 2])*1.02) & (t == 3) & (h < 2.6); keep &= ~paved; print("shrubs on photographed paving removed", int(paved.sum()))
# plants stand clear of the walls: those under a roof go, bushes tight against a wall move out so that their branches do not come through it
from shapely import points, STRtree, shortest_line, get_coordinates
RF = [unary_union([Polygon(r_["p"]).buffer(.02) for r_ in q["roofs"]]) for q in json.loads((DER / "buildings.json").read_text())]; TR = STRtree(RF); ki = np.nonzero(keep & (t == 3) & ~np.isin(np.arange(len(x)), np.nonzero(loc)[0]))[0]; pt_ = points(x[ki], n[ki])
(i_, b_), d_ = TR.query_nearest(pt_, max_distance=1.2, return_distance=True); need = np.minimum(.3 + .3*h[ki[i_]], 1.1); under = d_ < 1e-6; keep[ki[i_[under]]] = False; m_ = ~under & (d_ < need)
c_ = get_coordinates(shortest_line(np.array(RF, object)[b_[m_]], pt_[i_[m_]])).reshape(-1, 2, 2); v_ = (c_[:, 1]-c_[:, 0])/np.maximum(d_[m_], 1e-3)[:, None]; q2 = c_[:, 0] + v_*need[m_][:, None]; x[ki[i_[m_]]], n[ki[i_[m_]]] = q2[:, 0], q2[:, 1]
z_ = TR.query(points(q2), "within")[0]; keep[ki[i_[m_]][z_]] = False; print("bushes under roofs removed", int(under.sum()), "moved off walls", int(m_.sum()), "no room", len(z_))
a = np.column_stack([x, n, h, t]).astype("<f4")[keep]; a = a[np.lexsort((a[:, 0]//256, a[:, 1]//256))]; (OUT / "trees.bin").write_bytes(a.tobytes()); print("trees", len(a), collections.Counter(a[:, 3].astype(int).tolist()), "h p50/p95", np.percentile(a[:, 2], [50, 95]))
if AREA != "core": raise SystemExit      # the far land cover and the photographed ground belong to the village run
f = cv2.imread(str(RAW / "nibio/species_far.png"), -1); k = species(f.reshape(-1, 4)).reshape(f.shape[:2]); forest = (k >= 0).astype(np.float32); con = (k >= 1).astype(np.float32)
b = lambda z, s: cv2.GaussianBlur(z, (0, 0), s); w = b(forest, 1.0); cv2.imencode(".webp", np.dstack([w*0, b(con, 1.2)/np.maximum(b(forest, 1.2), .05), w]).clip(0, 1).__mul__(255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 90])[1].tofile(OUT / "far_land.webp")
g = cv2.imdecode(np.fromfile(GROUND / "base.webp", np.uint8), -1); m = g[..., 3] > 240; c = g[m][:, :3][:, ::-1].astype(float); green = (c[:, 1] > c[:, 2]*1.35) & (c[:, 1] > 50); grey = np.ptp(c, axis=1) < 16; print("measured lawn sRGB", np.median(c[green], 0), "asphalt sRGB", np.median(c[grey], 0), "p20/p80", np.percentile(c[grey].mean(1), [20, 80]))
