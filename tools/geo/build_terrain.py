"""Terrain, land cover, road distance fields, trees and surveyed roadside objects -> public/world."""
import sys; sys.path.insert(0, __file__.rsplit("build_terrain.py", 1)[0])
import time, json, re, cv2, math, collections
from concurrent.futures import ThreadPoolExecutor
from scipy import ndimage as nd
from shapely import wkt as W
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from skyline import *
from osm import *
t0 = time.time(); say = lambda *a: print(f"[{time.time()-t0:5.1f}s]", *a, flush=True)
OUT.mkdir(parents=True, exist_ok=True); H = CORE_HALF; HMIN, HSCALE = -20.0, 0.03    # core/far heights = v*0.03125-20 for far, finer for core
def put16(a, lo, step, f):      # 16-bit heights split over R (high) and G (low) of a lossless WebP
    v = np.clip(np.rint((a - lo) / step), 0, 65535).astype(np.uint16); b = np.dstack([np.zeros(a.shape, np.uint8), (v & 255).astype(np.uint8), (v >> 8).astype(np.uint8)])
    cv2.imencode(".webp", b, [cv2.IMWRITE_WEBP_QUALITY, 101])[1].tofile(OUT / f); return (OUT / f).stat().st_size / 1e6
def img(a, f, q=101): cv2.imencode(".webp", a, [cv2.IMWRITE_WEBP_QUALITY, q])[1].tofile(OUT / f); return (OUT / f).stat().st_size / 1e6
def px(p, s=1): return np.rint((np.asarray(p, float) - [-H, H]) * [s, -s] * 16).astype(np.int32)       # 4 fractional bits
dtm = np.load(K / "dtm_core_1m.npy"); dom = np.load(K / "dom_core_1m.npy"); far = np.load(K / "dtm_far_10m.npy")
# --- fjord -----------------------------------------------------------------
lab, _ = nd.label(dtm < .22); sea = lab == (lab[H-848, H+952] if AREA == "core" else np.bincount(lab[lab > 0]).argmax() if AREA in ("bygd", "dal3") else -1); sea = nd.binary_opening(sea, iterations=1); say("sea share", sea.mean().round(3), "level", np.median(dtm[sea]).round(3))
for e in EL:      # quays and breakwaters stay solid
    if tags(e).get("man_made") in ("pier", "breakwater"):
        m = np.zeros(sea.shape, np.uint8); p = pts(e) if e["type"] == "way" else None
        if p is None: continue
        if AREA == "core" and tags(e)["man_made"] == "pier" and all(570 < x < 670 and -810 < n < -660 for x, n in np.asarray(p)[:, :2]): continue      # floating pontoons of the marina: water underneath, see build_marina.py
        if e["id"] == 1580006862: continue      # the timber dock for the express boat floats too, see src/world/pier.ts
        w = float(tags(e).get("width", 3) or 3); q = (Polygon(p) if np.allclose(p[0], p[-1]) and len(p) > 3 else LineString(p).buffer(w/2)); cv2.fillPoly(m, [px(q.exterior.coords)], 1, shift=4); m = m > 0
        lv = np.median(dom[m]) if m.any() else 0; sea &= ~m; dtm[m] = np.where(dtm[m] < .6, np.clip(min(lv, 2.2), .9, 2.2), dtm[m])
dist = cv2.distanceTransform(sea.astype(np.uint8), cv2.DIST_L2, 5); bed = -np.minimum(14, .25 + .42*dist); hgt = np.where(sea, bed, np.maximum(dtm, .05)).astype(np.float32)
# The town quay between the ferry and the built-out square with the stone chair: a vertical wall in reality, a rocky bank in the 1 m laser grid. Outline: coastline in OpenStreetMap, checked against the 2024 surface model.
JUT = Polygon([(190.6, 13.9), (194.9, 16.), (210.6, 19.2), (212., 21.), (212.4, 25.8), (211.2, 27.7), (190.6, 27.7)])      # its surface is drawn by src/world/pier.ts, 12 cm above the ground here
QUAY = Polygon([(180, -34.1), (207.8, -34.1), (188.7, 13.2), (194.9, 16.), (210.6, 19.2), (212., 21.), (212.4, 25.8), (211.2, 27.7), (192.3, 27.6), (191.8, 40.4), (191.7, 41.6), (190., 86.), (180, 86.)]) if AREA == "core" else None
if QUAY is not None:
    J, I = np.meshgrid(np.arange(H+176, H+226), np.arange(H-90, H+36)); from shapely import contains_xy
    X, Y = J-(H-.5), (H-.5)-I; jut = contains_xy(JUT, X, Y); ins, full = contains_xy(QUAY.buffer(-.7), X, Y), contains_xy(QUAY.buffer(.1), X, Y); d_ = dtm[I, J]; lv = float(np.median(d_[ins & (d_ > 1.5)])); say("quay level", round(lv, 2))
    full &= ~(contains_xy(JUT.buffer(.3), X, Y) & ~ins & (X > 191.5))      # half-filled cells under the edge of the square would stick out of the water beside it
    out_ = ~full & (X > 187) & (Y > -33) & (Y < 86); h_ = hgt[I, J]; hgt[I, J] = np.where(ins, np.where(jut, lv-.12, np.where((d_ > 1.6) & (d_ < 2.6), d_, lv)), np.where(out_, np.minimum(h_, -2.4), h_)); s_ = sea[I, J]; sea[I, J] = np.where(out_, True, np.where(ins, False, s_))
    hgt[I, J] = np.where(contains_xy(JUT, X, Y) & ~contains_xy(JUT.buffer(-1.3), X, Y) & (X > 192), -2.4, hgt[I, J])      # the slope down to the sea bed lies inside the square, whose floor and walls src/world/pier.ts makes, and not in front of its wall
fs = far.copy(); fsea = nd.binary_opening(far < .3, iterations=1); fsea = np.isin(nd.label(fsea)[0], [k for k, n in enumerate(np.bincount(nd.label(fsea)[0].ravel())) if k and n > 400]); fs[fsea] = -14
np.save(DER / "hc_raw.npy", hgt); say("far MB", put16(fs, -20, .03125, "height_far.webp"))
# --- roads -----------------------------------------------------------------
nv = lambda t: json.loads((RAW / f"nvdb/{t}.json").read_text("utf8")); P = lambda o: {p["navn"]: p.get("verdi") for p in o["egenskaper"]}
def geom(o):
    g = W.loads(o["geometri"]["wkt"]); from shapely.ops import transform; return transform(lambda x, y, z=None: (np.asarray(x) - E0, np.asarray(y) - N0), g)
wl = [(geom(o), float(P(o).get("Dekkebredde, median") or P(o).get("Dekkebredde") or 7)) for o in nv(838)]
DEF = dict(primary=7.6, secondary=6.6, unclassified=4.8, residential=4.8, service=3.6, track=2.8, footway=2.4, cycleway=3.0, path=1.1, steps=1.8, living_street=5, pedestrian=5, tertiary=6)
roads, A, G, F = [], [], [], []
from shapely.geometry import MultiLineString
MAIN = MultiLineString([pts(e) for e in EL if e["type"] == "way" and tags(e).get("highway") in ("primary", "secondary") and len(e["geometry"]) > 1])
# Main roads: the line in OpenStreetMap lies up to 2 m beside the road in places. The laser survey shows the road as an even strip, so the line is moved onto it, at most 2.5 m.
# Not where road photos were used: there the line was checked against the pictures. Not at bridges, tunnels and junctions, where the strip cannot be told from its surroundings.
def platform():
    from shapely.ops import linemerge
    C = [LineString(pts(e)) for e in EL if e["type"] == "way" and tags(e).get("highway") in ("primary", "secondary") and tags(e).get("tunnel") != "yes" and tags(e).get("bridge") != "yes" and tags(e).get("oneway") != "yes" and len(e["geometry"]) > 1]
    g = json.loads((PUB / "ground/index.json").read_text()); ph = STRtree([Point((i+.5)*g["tile"]-E0+393500, (j+.5)*g["tile"]-N0+6910200) for i, j in g["tiles"]]); o = np.arange(-6, 6.1, .25); cs = np.arange(-2.5, 2.6, .25); out = []
    m_ = linemerge(MultiLineString(C)); n_ = 0
    for l in (m_.geoms if m_.geom_type == "MultiLineString" else [m_]):
        if l.length < 60: continue
        u = np.arange(0, l.length, 2.); q = np.array([l.interpolate(k).coords[0][:2] for k in u]); t = np.array([l.interpolate(min(k+2, l.length)).coords[0][:2] for k in u]) - np.array([l.interpolate(max(k-2, 0)).coords[0][:2] for k in u]); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; N = np.c_[t[:, 1], -t[:, 0]]
        ok = np.abs(q).max(1) < H-10
        if not ok.any(): continue
        X, Y = q[:, :1]+N[:, :1]*o, q[:, 1:]+N[:, 1:]*o; Z = cv2.remap(hgt, np.float32(X+(H-.5)), np.float32((H-.5)-Y), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(float); E = []
        for c in cs:
            k = np.abs(o-c) <= 2.9; A = np.c_[o[k], np.ones(k.sum())]; co = np.linalg.lstsq(A, Z[:, k].T, rcond=None)[0]; E.append(np.minimum(np.abs(Z[:, k]-(A@co).T).max(1) + np.maximum(np.abs(co[0])-.06, 0)*3, 1.) + .02*abs(c))
        E = np.where(ok[None], np.array(E), 0).astype(np.float32); E = cv2.GaussianBlur(E, (25, 1), 4, borderType=cv2.BORDER_REPLICATE)
        # smoothest path through the misfit: at most 0.25 m sideways per 2 m
        best = E[:, 0].copy(); back = np.zeros(E.shape, int)
        for k in range(1, len(u)):
            b = np.stack([np.r_[np.inf, best[:-1]] + .03, best, np.r_[best[1:], np.inf] + .03]); i = b.argmin(0); back[:, k] = i-1; best = b.min(0) + E[:, k]
        i = int(best.argmin()); path = np.zeros(len(u), int)
        for k in range(len(u)-1, -1, -1): path[k] = i; i += back[i, k]
        v = cv2.GaussianBlur(cs[path].astype(np.float32)[None], (31, 1), 5, borderType=cv2.BORDER_REPLICATE)[0]; dp = np.array([Point(*k).distance(ph.geometries[ph.nearest(Point(*k))]) for k in q]); v *= np.clip((dp-30)/40, 0, 1)*np.clip(np.minimum(u, l.length-u)/25, 0, 1)
        out.append((l, u, v, N)); n_ += int((np.abs(v[ok]) > .3).sum()*2)
    say("main roads moved onto the surveyed strip by more than 0.3 m:", n_, "m"); return out
PF = platform(); PFT = STRtree([k[0] for k in PF])
def onto(p):
    """Points of a main road, about 6 m apart, on the surveyed strip."""
    l = LineString(p); s = np.unique(np.r_[[l.project(Point(*q[:2])) for q in p], np.arange(0, l.length, 6.), l.length]) if len({tuple(q[:2]) for q in p}) == len(p) else None
    if s is None: return p
    m = l.interpolate(l.length/2); i = [k for k in PFT.query(m.buffer(.5)) if PF[k][0].distance(m) < .3]
    if not i: return p
    g, u, v, N = PF[i[0]]; q = np.array([l.interpolate(k).coords[0][:2] for k in s]); d = np.array([g.project(Point(*k)) for k in q]); w = np.interp(d, u, v)
    if np.abs(w).max() < .1: return p
    return np.array(LineString(q + np.c_[np.interp(d, u, N[:, 0]), np.interp(d, u, N[:, 1])]*w[:, None]).simplify(.04).coords)
for e in EL:
    tg = tags(e); hw = tg.get("highway")
    if e["type"] != "way" or hw not in DEF or len(e["geometry"]) < 2: continue
    p = pts(e)
    if hw in ("primary", "secondary") and tg.get("bridge") != "yes" and tg.get("tunnel") != "yes": p = onto(p)
    l = LineString(p); w = DEF[hw]; src = "estimated"
    if tg.get("width"):
        try: w = float(tg["width"].replace(",", ".")); src = "osm"
        except ValueError: pass
    if hw in ("primary", "secondary", "tertiary"):
        m = l.interpolate(.5, True); d = [(g.distance(m), ww) for g, ww in wl]; 
        if d and min(d)[0] < 6: w = min(d)[1]; src = "nvdb"
    if tg.get("service") == "driveway": w = 3.0
    if tg.get("service") == "parking_aisle": w = 5.5
    sf = tg.get("surface") or ("asphalt" if hw in ("primary", "secondary", "tertiary", "residential", "unclassified", "cycleway", "living_street") or (hw == "footway" and tg.get("footway") in ("sidewalk", "crossing")) or (hw == "service" and tg.get("service") != "driveway") else "gravel")
    if AREA == "fjell" and hw == "service" and not tg.get("surface") and MAIN.distance(l) > 45: sf = "gravel"      # estimated: the ski centre's own tracks, light gravel wherever a panorama shows one
    if tg.get("tunnel") in ("yes", "building_passage"): continue
    area = Polygon(p) if tg.get("area") == "yes" and len(p) > 3 else l.buffer(w/2, cap_style=2 if len(p) == 2 else 1); hard = sf in ("asphalt", "concrete", "paving_stones", "sett", "cobblestone")
    (F if hw in ("footway", "cycleway", "steps") and hard else A if hard else G).append(area); roads.append(dict(id=e["id"], hw=hw, name=tg.get("name"), ref=tg.get("ref"), w=round(w, 2), ws=src, sf=sf, br=tg.get("bridge") == "yes", sv=tg.get("service"), fw=tg.get("footway"), lit=tg.get("lit"), ow=tg.get("oneway") == "yes", ms=tg.get("maxspeed"), p=np.round(p, 2).tolist()))
# The laser survey leaves out short bridges and wide culverts, so a road that OSM does not mark as a bridge there falls into the stream or underpass below it.
# A dip of more than 0.9 m within 32 m is no road: it is filled level with the road on both sides, with banks of 1 in 1.3.
nfill = 0
for r in roads:
    if r["br"] or r["hw"] not in ("primary", "secondary", "tertiary", "unclassified", "residential"): continue
    l = LineString(r["p"]); m = int(l.length)
    if m < 12: continue
    q = np.array([l.interpolate(k).coords[0][:2] for k in range(m+1)]); z = cv2.remap(hgt, np.float32(q[:, 0]+(H-.5))[None], np.float32((H-.5)-q[:, 1])[None], cv2.INTER_LINEAR)[0].astype(float); top = z.copy(); out_ = np.abs(q).max(1) > H-40
    for c in range(6, m-5):
        a_, b_ = max(0, c-16), min(m, c+16); i = np.arange(a_, c-3); j = np.arange(c+4, b_+1); ch = (z[i][:, None]*(j-c) + z[j][None]*(c-i)[:, None])/((j-c) + (c-i)[:, None]); near_ = np.minimum(z[i][:, None], z[j][None]) - z[c]
        if out_[c] or ch.max() - z[c] < .9 or near_.max() < .6: continue
        for k in range(a_+1, b_):      # upper envelope of the profile round the dip
            i2 = np.arange(a_, k); j2 = np.arange(k+1, b_+1); top[k] = max(top[k], ((z[i2][:, None]*(j2-k) + z[j2][None]*(k-i2)[:, None])/((j2-k) + (k-i2)[:, None])).max())
    f = top - z > .04
    if not f.any(): continue
    nfill += 1; print("  dip filled:", r["name"], r["hw"], np.round(q[int((top-z).argmax())]).tolist(), "m", round(float((top-z).max()), 1), "over", int(f.sum()), "m")
    x0, x1, y0, y1 = q[f, 0].min()-9, q[f, 0].max()+9, q[f, 1].min()-9, q[f, 1].max()+9; J, I = np.meshgrid(np.arange(int(x0+H), int(x1+H)+1), np.arange(int(H-y1), int(H-y0)+1)); X, Y = J-(H-.5), (H-.5)-I; d2 = (X[..., None]-q[f, 0])**2 + (Y[..., None]-q[f, 1])**2; n_ = d2.argmin(-1); d_ = np.sqrt(d2.min(-1)); lvl = top[f][n_] - np.maximum(d_ - r["w"]/2 - .9, 0)/1.3; hgt[I, J] = np.where(d_ < r["w"]/2 + 7, np.maximum(hgt[I, J], lvl), hgt[I, J])
if nfill: np.save(DER / "hc_raw.npy", hgt)
# The laser grid is smooth where a road is cut into a steep hillside, so the bank leans over the lane or the outer edge falls away. A road is even across its whole width:
# where the ground differs from that by more than 10 cm it is levelled to the road's own height and crossfall (both read off the middle 3 m), with a steep bank above and below.
def bed():
    rank = dict(residential=0, unclassified=1, tertiary=2, secondary=3, primary=4); no = [LineString(pts(e)).buffer(2) for e in EL if e["type"] == "way" and tags(e).get("highway") and len(e["geometry"]) > 1 and (tags(e).get("tunnel") == "yes" or tags(e).get("bridge") == "yes")]; nt = STRtree(no); tot = 0; worst = []
    smp = lambda x, y: cv2.remap(hgt, np.float32(x+(H-.5)), np.float32((H-.5)-y), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(float); sm = lambda a, s: cv2.GaussianBlur(np.float32(a)[None], (int(6*s)|1, 1), s, borderType=cv2.BORDER_REPLICATE)[0].astype(float)
    for r in sorted([r for r in roads if r["hw"] in rank and not r["br"]], key=lambda r: rank[r["hw"]]):
        l = LineString(r["p"]); m = int(l.length)
        if m < 12: continue
        u = np.linspace(0, l.length, m+1); q = np.array([l.interpolate(k).coords[0][:2] for k in u])
        if (np.abs(q).max(1) > H-12).all(): continue
        a, b = np.array([l.interpolate(max(k-2, 0)).coords[0][:2] for k in u]), np.array([l.interpolate(min(k+2, l.length)).coords[0][:2] for k in u]); t = b-a; t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; N = np.c_[t[:, 1], -t[:, 0]]; hw = min(r["w"], 8.5)/2 + .3; o = np.arange(-hw, hw+.01, .4); Z = smp(q[:, :1]+N[:, :1]*o, q[:, 1:]+N[:, 1:]*o)
        k = np.abs(o) <= 1.5; za = Z[:, k].mean(1); A = np.c_[o[k], np.ones(k.sum())]; c = np.linalg.lstsq(A, Z[:, k].T, rcond=None)[0][0]; md = nd.median_filter(za, 17, mode="nearest"); base = np.where(np.abs(za-md) < .12, za, md); base = np.where(np.abs(za-md) < .12, base, sm(base, 3)); c = sm(nd.median_filter(np.clip(c, -.06, .06), 15, mode="nearest"), 4)
        dev = np.abs(Z - (base[:, None] + c[:, None]*o)).max(1); w = np.clip((dev-.10)/.15, 0, 1); w = sm(nd.maximum_filter1d(w, 7), 2.) if (w > 0).any() else w
        if len(no): w *= np.array([np.clip((no[nt.nearest(Point(*k_))].distance(Point(*k_))-4)/8, 0, 1) for k_ in q])
        w *= (np.abs(q).max(1) < H-12)
        if w.max() < .05: continue
        tot += int((w > .3).sum()); i_ = int((dev*w).argmax()); worst.append((round(float(dev[i_]), 1), r["name"], np.round(q[i_]).tolist()))
        for s0 in range(0, m+1, 80):
            i = np.arange(s0, min(s0+81, m+1))
            if w[i].max() < .02: continue
            x0, y0 = q[i].min(0)-hw-6; x1, y1 = q[i].max(0)+hw+6; J, I = np.meshgrid(np.arange(max(int(x0+H), 0), min(int(x1+H)+1, 2*H-1)), np.arange(max(int(H-y1), 0), min(int(H-y0)+1, 2*H-1))); X, Y = J-(H-.5), (H-.5)-I
            d2 = (X[..., None]-q[i, 0])**2 + (Y[..., None]-q[i, 1])**2; n_ = i[d2.argmin(-1)]; dx, dy = X-q[n_, 0], Y-q[n_, 1]; v = dx*N[n_, 0]+dy*N[n_, 1]; al = np.abs(dx*t[n_, 0]+dy*t[n_, 1]); own = (al < 1.1) & ((n_ > i[0]) | (s0 == 0)) & (np.abs(v) < hw+4.5)
            e = np.maximum(np.abs(v)-hw, 0); p = base[n_] + c[n_]*np.clip(v, -hw, hw); h = hgt[I, J]; lo = np.where(h > .1, p - .1*np.minimum(e, .5) - np.maximum(e-.5, 0)*1.1, -99.); up = p + .1*np.minimum(e, .5) + np.maximum(e-.5, 0)*2.2; g = np.where(e > 0, np.clip(h, lo, up), p); hgt[I, J] = np.where(own, h + (g-h)*w[n_], h)
    say("road beds levelled", tot, "m; largest", sorted(worst, key=lambda k: -k[0])[:8])
bed(); np.save(DER / "hc_raw.npy", hgt)
if QUAY is not None: F.append(QUAY)
import places; A += places.local(AREA, places.ASPHALT); G += places.local(AREA, places.GRAVEL)
B = buildings(); bt = STRtree([b[2] for b in B]); gar = 0; drives = []
for e in EL:
    tg = tags(e)
    if tg.get("amenity") == "parking" and e["type"] != "node": A += rings(e)
    if tg.get("leisure") in ("pitch", "track") and tg.get("surface") in ("artificial_turf", "tartan", "asphalt") and e["type"] != "node": A += rings(e)      # no grass grows there; the surface itself is drawn by src/world/stadium.ts
    if tg.get("man_made") == "pier" and e["type"] == "way": F += [Polygon(pts(e))] if np.allclose(pts(e)[0], pts(e)[-1]) and len(pts(e)) > 3 else [LineString(pts(e)).buffer(1.5)]
rl = [LineString(r["p"]) for r in roads if r["hw"] in ("residential", "unclassified", "service", "secondary", "primary")]; rt = STRtree(rl)
for oid, tg, q in B:       # driveways are not mapped: estimated straight link garage -> nearest road
    if tg["building"] not in ("garage", "garages"): continue
    c = q.centroid; l = rl[rt.nearest(c)]; d = l.distance(c)
    if 4 < d < 32:
        s = LineString([c, l.interpolate(l.project(c))]); 
        if all(B[k][0] == oid or not B[k][2].intersects(s) for k in bt.query(s)): (A if (oid % 10) < 6 else G).append(s.buffer(min(2.6, math.sqrt(q.area)/2 - .3), cap_style=2)); gar += 1; drives.append([[round(float(v), 2) for v in p] for p in s.coords])
(DER / "drives.json").write_text(json.dumps(drives))      # merge_areas.py opens the guard rails for them
import os
if os.environ.get("DRIVES_ONLY"): raise SystemExit(0)
say("roads", len(roads), collections.Counter(r["ws"] for r in roads), "driveways est", gar)
def sdf(shapes, s=4, lim=4.0):
    """Signed distance to shape edges (metres, + inside) at 1 m, computed from a 0.25 m raster in overlapping quadrants."""
    out = np.empty((2*H, 2*H), np.float32); pol = [g for q in shapes if q is not None and not q.is_empty for g in (q.geoms if hasattr(q, "geoms") else [q]) if g.geom_type == "Polygon"]
    def quad(ij):
        i, j = ij; n = H + 32; r0, c0 = i*H - 16, j*H - 16; m = np.zeros((n*s, n*s), np.uint8); off = np.array([c0*s, r0*s]) * 16
        for g in pol:
            x0, y0, x1, y1 = g.bounds
            if x1 + H < c0 or x0 + H > c0 + n or H - y0 < r0 or H - y1 > r0 + n: continue
            cv2.fillPoly(m, [px(g.exterior.coords, s) - off], 255, shift=4, lineType=cv2.LINE_AA)
            for h in g.interiors: cv2.fillPoly(m, [px(h.coords, s) - off], 0, shift=4)
        b = (m > 127).astype(np.uint8); d = (cv2.distanceTransform(b, cv2.DIST_L2, 5) - cv2.distanceTransform(1-b, cv2.DIST_L2, 5)) / s; d = cv2.blur(np.clip(d, -lim, lim), (3, 3))
        d = cv2.resize(d, (n, n), interpolation=cv2.INTER_AREA); out[i*H:(i+1)*H, j*H:(j+1)*H] = d[16:16+H, 16:16+H]
    with ThreadPoolExecutor(2) as ex: list(ex.map(quad, [(i, j) for i in (0, 1) for j in (0, 1)]))
    return np.clip(out / lim * 127 + 128, 0, 255).astype(np.uint8)
S_ = [sdf(x) for x in (A, G, F)]; say("sdf MB", img(np.dstack([S_[2], S_[1], S_[0]]), "core_sdf.webp"))
# --- land cover ------------------------------------------------------------
bm = np.zeros((2*H, 2*H), np.uint8); [cv2.fillPoly(bm, [px(q.exterior.coords)], 1, shift=4) for _, _, q in B]
chm = np.clip(dom - np.load(K / "dtm_core_1m.npy"), 0, 45); chm[cv2.dilate(bm, np.ones((3, 3), np.uint8)) > 0] = 0; chm[cv2.dilate(sea.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = 0
CAN = DER / "canopy.npy"
if CAN.exists() and np.load(CAN, mmap_mode="r").shape == chm.shape: chm = np.load(CAN).astype(np.float32); chm[cv2.dilate(sea.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = 0      # merged canopy, see photo_canopy.py
forest = cv2.GaussianBlur((chm > 3).astype(np.float32), (0, 0), 3.5); forest = np.clip((forest - .35) / .35, 0, 1)
farm = np.zeros_like(bm); wood = np.zeros_like(bm)
for e in EL:
    tg = tags(e); k = farm if tg.get("landuse") in ("farmland", "meadow", "grass", "orchard") else wood if tg.get("natural") == "wood" or tg.get("landuse") == "forest" else None
    if k is not None and e["type"] != "node": [cv2.fillPoly(k, [px(q.exterior.coords)], 255, shift=4) for q in rings(e)]
gy, gx = np.gradient(cv2.GaussianBlur(hgt, (0, 0), 1.2)); sl = np.hypot(gx, gy); rock = np.clip((sl - .95) / .5, 0, 1); shore = np.clip(1 - np.abs(hgt - .3) / 1.1, 0, 1) * (cv2.dilate(sea.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0); rock = np.maximum(rock, shore)
u8 = lambda a: np.clip(a * 255, 0, 255).astype(np.uint8); say("land MB", img(np.dstack([u8(rock), cv2.GaussianBlur(farm, (0, 0), 1), u8(forest)]), "core_land.webp"))
sp = cv2.imread(str(RAW / "nibio/species_core.png"), -1); sf_ = cv2.imread(str(RAW / "nibio/species_far.png"), -1); c, n = np.unique(sp.reshape(-1, sp.shape[-1]), axis=0, return_counts=True); say("species colours BGRA", [(x.tolist(), int(k)) for x, k in sorted(zip(c, n), key=lambda q: -q[1])[:6]])
# --- trees from canopy maxima ----------------------------------------------
hard = np.maximum(S_[0], S_[2]) > 128 + 20; sm = cv2.GaussianBlur(chm, (0, 0), .7); T = []; taken = np.zeros_like(bm)
mx = np.where(sm > 14, cv2.dilate(sm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))), cv2.dilate(sm, np.ones((5, 5), np.uint8))); pk = (sm >= mx - 1e-6) & (sm > 2.6)
r, c = np.where(pk); hh = chm[r, c]; X, N = c + .5 - H, H - r - .5; say("tree peaks", len(r))
def cls(im, half, x, n):       # NIBIO SR16 species: spruce / pine / deciduous / none
    s = im.shape[0] / (2*half); q = im[np.clip(((half - n)*s).astype(int), 0, im.shape[0]-1), np.clip(((x + half)*s).astype(int), 0, im.shape[1]-1)].astype(int); return q
np.savez(DER / "trees_raw.npz", x=X, n=N, h=hh, sp=cls(sp, H, X, N), hard=hard[r, c]); np.save(DER / "chm.npy", chm.astype(np.float16)); json.dump(roads, open(OUT / "roads.json", "w"), separators=(",", ":"))
# --- surveyed objects ------------------------------------------------------
xy = lambda o: [round(float(v), 2) for v in (geom(o).centroid.x, geom(o).centroid.y)]; ln = lambda o: [np.round(np.array(g.coords)[:, :2], 2).tolist() for g in (lambda g: g.geoms if hasattr(g, "geoms") else [g])(geom(o))]
inc = lambda q: abs(q[0]) < H and abs(q[1]) < H; plates = collections.defaultdict(list)
for o in nv(96): q = P(o); plates[tuple(xy(o))].append(dict(no=str(q.get("Skiltnummer")), side=q.get("Ansiktsside, rettet mot"), text=q.get("Tekst"), size=q.get("Størrelse")))
obj = dict(lamps=[dict(p=xy(o), h=P(o).get("Lyspunkthøyde"), use=P(o).get("Bruksområde")) for o in nv(87) if inc(xy(o))], signs=[dict(p=list(k), pl=v) for k, v in plates.items() if inc(k)], posts=[xy(o) for o in nv(95) if inc(xy(o))],
  rails=[dict(l=l, t=P(o).get("Rekkverkstype")) for o in nv(5) for l in ln(o)], fences=[dict(l=l, t=P(o).get("Type"), h=P(o).get("Høyde, gjennomsnitt")) for o in nv(7) for l in ln(o)], kerbs=[dict(l=l, h=P(o).get("Høyde over vegdekke"), m=P(o).get("Materialtype")) for o in nv(9) for l in ln(o)],
  crossings=[np.round(np.array(geom(o).exterior.coords), 2).tolist() for o in nv(174) if geom(o).geom_type == "Polygon"], shelters=[xy(o) for o in nv(25)], lines=[dict(l=l, c=P(o).get("Farge"), t=P(o).get("Type")) for o in nv(99) for l in ln(o)],
  poi=[dict(t=k, v=tags(e)[k], n=tags(e).get("name"), p=np.round(pts(e).mean(0) if "geometry" in e else to_local(e["lon"], e["lat"]), 2).tolist()) for e in EL for k in ("amenity", "shop", "leisure", "natural", "power", "tourism", "highway", "emergency") if k in tags(e) and (e["type"] == "node")])
json.dump(obj, open(OUT / "objects.json", "w"), separators=(",", ":"), default=float); say({k: len(v) for k, v in obj.items()})
