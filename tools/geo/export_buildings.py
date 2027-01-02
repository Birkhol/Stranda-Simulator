"""buildings.json -> compact binary meshes grouped in 256 m chunks (public/world/buildings.bin + .json)."""
import sys; sys.path.insert(0, __file__.rsplit("export_buildings.py", 1)[0])
import json, math, zlib, collections, numpy as np, mapbox_earcut as earcut
from config import *
from shapely.geometry import Polygon, Point
from shapely.ops import split
from shapely.geometry import LineString
B = json.loads((DER / "buildings.json").read_text()); roads = json.loads((OUT / "roads.json").read_text())
RP = np.array([q for r in roads if r["hw"] not in ("path", "footway", "track") for q in r["p"]])
h01 = lambda *k: (zlib.crc32(repr(k).encode()) & 0xffffff) / 0xffffff
LANDMARKS = {460872919, 1548436137}      # modelled by hand in src/world/landmarks.ts: export collision only
BYHAND = {948818907, 326553133,      # kirstens.ts, spar.ts: these bring their own collision
          948818966, 948818336, 948817317, 335538577, 335538579, 460872910, 948820350, 948818582, 1448344742, 948819771, 461126970, 948820488, 948816964, 948818814, 948818229,      # esso.ts, schools.ts, grilstad.ts, svemorka.ts, roalden.ts, garden.ts
          948816966}      # at the end of Bygdavegen: still on the map, but pulled down by the time of the 2024 surface model
KIND = ["photo", "wall", "roof", "trim"]; CH = 256
class Mesh:
    def __init__(s): s.p, s.n, s.u, s.c, s.i, s.k = [], [], [], [], [], 0
    def poly(s, P, n, U, c):       # planar polygon (x, h, -n order handled here: input is x, north, height)
        P = np.asarray(P, float); n = np.asarray(n, float); ax = np.argsort(-np.abs(n))[1:]; ax.sort(); t = earcut.triangulate_float64(P[:, ax], np.array([len(P)], np.uint32)).reshape(-1, 3)
        if len(t) == 0: return
        a, b, d = P[t[0]]; 
        if np.dot(np.cross(b-a, d-a), n) < 0: t = t[:, ::-1]
        s.p.append(np.column_stack([P[:, 0], P[:, 2], -P[:, 1]])); s.n.append(np.tile([n[0], n[2], -n[1]], (len(P), 1))); s.u.append(np.asarray(U, float)); s.c.append(np.tile(c, (len(P), 1))); s.i.append(t + s.k); s.k += len(P)
M = collections.defaultdict(Mesh); WIN = collections.defaultdict(list); COL = collections.defaultdict(Mesh); stat = collections.Counter()
def quad(m, a, b, z0, z1, n, c, k=0):
    L = math.dist(a, b); m.poly([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], (*n, 0), [(0, z0), (L, z0), (L, z1), (0, z1)], (*c, k))
def boxz(m, c, hx, hy, ang, z0, z1, col, k=0):
    u = np.array([math.cos(ang), math.sin(ang)]); v = np.array([-u[1], u[0]]); q = [c + u*hx*a + v*hy*b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4): a, b = q[i], q[(i+1) % 4]; d = (b-a)/np.hypot(*(b-a)); quad(m, a, b, z0, z1, (d[1], -d[0]), col, k)
    m.poly([(*p, z1) for p in q], (0, 0, 1), [tuple(p) for p in q], (*col, k))
cv2_poly = lambda p: Polygon(p).buffer(0)
def rings(g):
    for q in (g.geoms if hasattr(g, "geoms") else [g]):
        if q.geom_type != "Polygon" or q.area < .004: continue
        if q.interiors: c = q.interiors[0].centroid; yield from (y for x in split(q, LineString([(c.x, c.y-1e3), (c.x+1e-3, c.y+1e3)])).geoms for y in rings(x)); continue
        yield [tuple(c) for c in list(q.exterior.coords)[:-1]]
def bar(m, a, b, r, col):
    a, b = np.array(a, float), np.array(b, float); d = (b-a)/np.linalg.norm(b-a); u = np.cross(d, [0, 0, 1]); u /= np.linalg.norm(u); v = np.cross(d, u); q = [u*x*r + v*y*r for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4): e = q[i] + q[(i+1) % 4]; m.poly([a + q[i], b + q[i], b + q[(i+1) % 4], a + q[(i+1) % 4]], e/np.linalg.norm(e), [(0, 0)]*4, (*col, 0))
BOX = []      # stairs, also used for collision
import stage; GH = stage.get("pads"); ghat = lambda p: float(stage.at(GH, p[0], p[1])[0])
from shapely import STRtree
FOOT = [Polygon([w["a"] for w in b["walls"]]).buffer(0) if len(b["walls"]) > 2 else Point(b["c"]).buffer(3) for b in B]; FT = STRtree(FOOT); RL = [LineString(r["p"]).buffer(r["w"]/2 + .5) for r in roads if len(r["p"]) > 1]; RT = STRtree(RL)
# read off panoramas by eye: the long white house by the poplar on the south road, mapped as a garage
SEEN = {948820355: dict(ty="house", col=(224, 224, 219), plinth=(118, 84, 74), style="new", deck=1.)}
CASE = [((232, 232, 228), .46), ((40, 54, 46), .13), ((46, 48, 50), .20), ((72, 52, 40), .11), ((112, 38, 34), .04), ((96, 104, 108), .06)]; PLINTH = [((176, 176, 170), .38), ((222, 222, 216), .30), ((132, 134, 134), .20), ((92, 94, 96), .12)]
PAL = [((226, 226, 220), .60), ((208, 207, 199), .10), ((216, 198, 146), .09), ((190, 160, 95), .03), ((128, 45, 36), .06), ((92, 66, 48), .04), ((66, 66, 66), .04), ((132, 146, 152), .04)]      # shares counted roughly over the houses beside the road cameras
def true_col(c):
    """Wall colours sampled from panoramas are too dark (walls seen from the road are often in shade; white houses that can be recognised read 145-190). Brighten so that those come out white; dark walls stay dark."""
    c = np.array(c, float)*(1., .985, 1.045); l = c.mean(); t = min(max((l - 75)/65, 0), 1); return np.minimum(c*(1.12 + .40*t*t*(3 - 2*t)), 228)
def pick(r, T):
    for v, w in T:
        r -= w
        if r <= 0: return v
    return T[0][0]
def below(P, z):
    """The part of a (s, z) outline under a level line, and the part above it."""
    out = []
    for sg in (1, -1):
        q = []
        for (s0, z0), (s1, z1) in zip(P, P[1:] + P[:1]):
            a0, a1 = sg*(z - z0), sg*(z - z1)
            if a0 >= 0: q.append((s0, z0))
            if a0*a1 < 0: t = a0/(a0 - a1); q.append((s0 + (s1-s0)*t, z))
        out.append(q)
    return out
def balcony(tr, bi, w, s0, s1, dep, z, rail, slats, posts=True):
    """Deck along a wall from s0 to s1 with railing and posts down to the measured ground. False when a road or another house is in the way."""
    a, c2 = np.array(w["a"]), np.array(w["b"]); d = (c2-a)/w["L"]; n = np.array([d[1], -d[0]]); q = lambda s, o: a + d*s + n*o; area = Polygon([q(s0, .05), q(s1, .05), q(s1, dep), q(s0, dep)])
    if any(FOOT[i].intersection(area).area > .05 for i in FT.query(area)) or any(RL[i].intersects(area) for i in RT.query(area)): return False
    G = [ghat(q(s, o)) for s in np.linspace(s0, s1, 5) for o in (.3, dep)]
    if max(G) > z - .1: return False
    ang = math.atan2(d[1], d[0]); hgt = z - min(G); mid = q((s0+s1)/2, dep/2 + .01); hx, hy = (s1-s0)/2, dep/2; lo = z - .2 if hgt > .75 else min(G) - .2; boxz(tr, mid, hx, hy, ang, lo, z, (128, 122, 112) if hgt < .75 else (150, 146, 138), 0); BOX.append((mid, hx, hy, ang, min(z - .2, lo), z))
    if hgt < .5: return True
    side = [(q(s0, 0), q(s0, dep)), (q(s0, dep), q(s1, dep)), (q(s1, dep), q(s1, 0))]; rh = .95
    for e, f in side:
        L = math.dist(e, f); u = (f-e)/L; o = np.array([u[1], -u[0]]); o = o if np.dot(o, (e+f)/2 - mid) > 0 else -o; m = (e+f)/2; an = math.atan2(u[1], u[0]); BOX.append((m, L/2, .04, an, z, z + rh))
        boxz(tr, m, L/2 + .03, .045, an, z + rh - .045, z + rh, rail, 0); boxz(tr, m, L/2, .02, an, z + .1, z + .16, rail, 0); quad(tr, e + o*.03, f + o*.03, z - .22, z + .02, o, rail)
        if slats: N = max(2, int(L/.125)); [quad(tr, e + u*(L*(k+.12)/N) + o*.024, e + u*(L*(k+.88)/N) + o*.024, z + .06, z + rh - .02, o, rail) for k in range(N)]
        else: [quad(tr, e + o*.024, f + o*.024, z + h_, z + h_ + .13, o, rail) for h_ in (.12, .37, .62)]
        for k in range(max(1, round(L/1.8)) + 1): boxz(tr, e + u*L*k/max(1, round(L/1.8)), .035, .035, an, z - .05, z + rh, rail, 0)
    if posts:
        N = max(1, round((s1-s0)/2.7))
        for k in range(N+1):
            p = q(s0 + .1 + (s1-s0-.2)*k/N, dep - .12); g = ghat(p)
            if z - g > .5: boxz(tr, p, .05, .05, ang, g - .3, z - .2, rail, 0)
    stat["balcony"] += 1; return True
def canopy(tr, w, s, z, col, white, gable):
    """Small roof over the front door: lean-to on brackets, or a gable."""
    a, c2 = np.array(w["a"]), np.array(w["b"]); d = (c2-a)/w["L"]; n = np.array([d[1], -d[0]]); P = lambda t, o, h: (*(a + d*(s+t) + n*o), z + h); hw, dp = 1.0, 1.15
    def slab(q, c, th=.09):
        q = [np.array(k) for k in q]; nn = np.cross(q[1]-q[0], q[2]-q[0]); nn = nn/np.linalg.norm(nn); nn = nn if nn[2] > 0 else -nn; tr.poly(q, nn, [(0, 0)]*4, (*c, 0)); r = [k - (0, 0, th) for k in q]; tr.poly(r, -nn, [(0, 0)]*4, (*white, 0))
        for i in range(4): e = q[(i+1) % 4] - q[i]; m = np.cross(e, (0, 0, 1)); L = np.linalg.norm(m); m = m/L if L > 1e-6 else None; m is not None and tr.poly([r[i], r[(i+1) % 4], q[(i+1) % 4], q[i]], m if np.dot(m, (q[0]+q[2])/2 - (q[i]+q[(i+1) % 4])/2) < 0 else -m, [(0, 0)]*4, (*white, 0))
    if gable:
        for g in (-1, 1): slab([P(0, .02, .52), P(0, dp, .52), P(g*hw*1.1, dp, -.02), P(g*hw*1.1, .02, -.02)], col)
        tr.poly([P(-hw, dp - .12, -.03), P(hw, dp - .12, -.03), P(0, dp - .12, .46)], (*n, 0), [(0, 0)]*3, (*white, 0))
    else: slab([P(-hw, .02, .30), P(hw, .02, .30), P(hw, dp, -.02), P(-hw, dp, -.02)], col)
    for g in (-1, 1): bar(tr, P(g*(hw-.12), .03, -.75), P(g*(hw-.12), dp - .18, -.10), .035, white); bar(tr, P(g*(hw-.12), .03, -.10), P(g*(hw-.12), dp - .15, -.10), .035, white)
    stat["canopy"] += 1
for bi, b in enumerate(B):
    if b["id"] in BYHAND: continue
    seen = SEEN.get(b["id"], {}); b["ty"], b["col"] = seen.get("ty", b["ty"]), seen.get("col", b["col"])
    key = (math.floor(b["c"][0]/CH), math.floor(b["c"][1]/CH)); ty = b["ty"]; col = np.array(b["col"]); rk = b["roof"][0]; rc = b["roof"][1:]; oid = b["id"]
    small = ty in ("garage", "garages", "shed", "boathouse", "service", "toilets") or b["area"] < 38; barn = ty in ("barn", "farm_auxiliary"); ind = ty in ("industrial", "warehouse"); wt = 3 if ind else 2 if (b["big"] or ty in ("apartments", "office", "commercial", "retail", "civic", "school")) else 1 if (barn or (h01(oid, "v") < .28 and b["id"] not in SEEN)) else 0  # 0 horizontal boards, 1 vertical boards, 2 render/panel, 3 metal sheet
    tr = M[(*key, "trim")]; white = (232, 232, 228) if col.mean() < 200 or h01(oid, "t") < .7 else (188, 190, 190); frame = white if wt < 2 and h01(oid, "f") < .8 else (58, 60, 62)
    if ty in ("house", "semidetached_house", "terrace", "farm", "yes") and not b.get("cab") and not seen and b["id"] != 461126971: b["col"] = pick(h01(b["id"], "c2"), PAL) if b["src"] == "estimated" else true_col(b["col"])
    col = np.array(b["col"], float); white = (232, 232, 228) if col.mean() < 200 or h01(oid, "t") < .7 else (188, 190, 190)
    outer = [w for w in b["walls"] if w["outer"]]; cab = bool(b.get("cab")); home = ty in ("house", "semidetached_house", "terrace", "farm", "cabin", "yes") and wt < 2 and not small and not barn; pitch = max((max(z for _, z in w["pr"]) - min(w["pr"][0][1], w["pr"][-1][1]) for w in outer), default=0)
    old = home and seen.get("style") != "new" and (cab or (pitch > 2.3 and h01(oid, "old") < .62)); case = white
    if home: case = pick(h01(oid, "case"), CASE) if not cab else pick(h01(oid, "case"), [((120, 42, 36), .35), ((222, 220, 212), .25), ((38, 40, 42), .25), ((52, 74, 58), .15)]); case = case if abs(np.mean(case) - col.mean()) > 34 or np.mean(case) > 190 else (white if col.mean() < 190 else (46, 48, 50)); frame = case
    cnr = (tuple(col*.82) if cab else case if home and h01(oid, "cn") < .3 else white); mx = max((w["L"] for w in outer), default=0); road = RP[np.hypot(*(RP - b["c"]).T).argmin()] if len(RP) else np.zeros(2)
    face = lambda w: np.dot(road - (np.array(w["a"])+w["b"])/2, [(w["b"][1]-w["a"][1])/w["L"], -(w["b"][0]-w["a"][0])/w["L"]]) / (np.hypot(*(road - (np.array(w["a"])+w["b"])/2)) + 1)
    dw = max((w for w in outer if w["L"] > 2.2), key=lambda w: face(w) + (.35*w["L"]/mx if not small else -.35*w["L"]/mx), default=None)
    # one floor level for the whole building, so plinth, windows and doors line up round every corner
    GP = np.concatenate([w["gp"] for w in outer]) if outer else np.array([b["g"]]); gmin, gtop = float(GP.min()), min((min(z for _, z in w["pr"]) for w in outer), default=b["g"] + 2.4)
    F = float(np.percentile(GP, 65)) + (.12 if small or barn or ind or b["big"] else .32); F = min(F, gtop - (1.95 if small or barn or ind or b["big"] else 2.3)) if gtop - 2.3 > gmin - .3 else min(F, gtop - 1.95); base = F if F - gmin < 1.5 or small else max(F - 2.55, gmin + .15); lift = 0
    gnd = lambda w, s: float(np.interp(s, np.linspace(0, w["L"], len(w["gp"])), w["gp"])); topz = lambda w, s: float(np.interp(s, [q[0] for q in w["pr"]], [q[1] for q in w["pr"]]))
    # where can the entrance be? near the road, on a wall with room for it, with the ground at floor level or at most a short stair below it
    def spots():
        for wi, w in enumerate(b["walls"]):
            if not w["outer"] or w.get("uv") or w["L"] < 1.9 or oid in LANDMARKS: continue
            for t in np.linspace(.8, w["L"] - .8, max(1, int(w["L"]/.5))):
                g = gnd(w, t); lo = min(gnd(w, t-.7), gnd(w, t+.7), g); hi = max(gnd(w, t-.7), gnd(w, t+.7), g)
                for lev in ({F, base} if not small else {hi + .05}):
                    if lev < hi - .02: lev2 = hi + .05      # the ground is above this floor here: only if it is a small difference
                    else: lev2 = lev
                    if lev2 - lev > .35 or lev2 - lo > 1.5 or topz(w, t) - lev2 < 2.2: continue
                    yield face(w) + (.35*w["L"]/mx) - .28*max(0, lev2 - lo - .2) - .02*abs(t - w["L"]/2) - .5*(lev2 - lev) , wi, float(t), lev2, lo
    has_photo = any(w.get("uv") for w in outer); door = max(spots(), default=None) if not (has_photo or small or barn) else None
    if door is None and not (has_photo or small or barn) and outer:      # steep site: the entrance goes where ground and wall allow it, at ground level
        c = [(face(w), wi, float(t), max(gnd(w, t-.6), gnd(w, t+.6)) + .06, min(gnd(w, t-.6), gnd(w, t+.6))) for wi, w in enumerate(b["walls"]) if w["outer"] and w["L"] > 1.9 and oid not in LANDMARKS for t in np.linspace(.8, w["L"] - .8, max(1, int(w["L"]/.5))) if topz(w, t) - max(gnd(w, t-.6), gnd(w, t+.6)) > 2.25]; door = max(c, default=None)
    # the living room looks out where the land falls away: the wall with the most ground below its floor
    vw = max((w for wi, w in enumerate(b["walls"]) if w["outer"] and w["L"] > 5 and not w.get("uv") and not (door and door[1] == wi and door[3] > F - 1.6)), key=lambda w: (F - gnd(w, w["L"]/2)) + .25*w["L"]/max(mx, 1) + .3*h01(oid, "vw", round(w["L"], 1)) + (9*(face(w) > .5)*w["L"]/mx if seen else 0), default=None) if home and h01(oid, "vv") < .86 or seen else None
    for wi, w in enumerate(b["walls"]):
        a, c2 = np.array(w["a"]), np.array(w["b"]); L = w["L"]; d = (c2-a)/L; n = np.array([d[1], -d[0]]); top = w["pr"]; pt = [(*(a+d*s), z) for s, z in top]; z0 = w["g"] - .5
        P = [(*a, z0), (*c2, z0)] + pt[::-1]; COL[key].poly(P, (*n, 0), np.zeros((len(P), 2)), (0, 0, 0, 0))
        if oid in LANDMARKS: continue
        S = [0, L] + [s for s, _ in top][::-1]
        if w.get("uv"):
            pg, u0, v0, uw, vh = w["uv"]; zz0, zz1 = w["z"]
            M[(*key, "photo", pg)].poly(P, (*n, 0), [(u0 + s/L*uw, v0 + (zz1 - p[2])/(zz1-zz0)*vh) for s, p in zip(S, P)], (255, 255, 255, 0)); stat["photo"] += 1; continue
        if home and not cab and F - base > 1.5 and min(p[2] for p in pt) > F + .3:
            pc = seen.get("plinth") or (tuple(col) if h01(oid, "pw") < .3 else pick(h01(oid, "pl"), PLINTH))
            for part, c_, k_ in zip(below([(s, p[2]) for s, p in zip(S, P)], F - .04), (pc, col), (2, wt)):
                if len(part) > 2: M[(*key, "wall")].poly([(*(a + d*s), z) for s, z in part], (*n, 0), [(s, z - base) for s, z in part], (*c_, k_))
            if w["outer"]: quad(tr, a + n*.03, c2 + n*.03, F - .11, F - .01, n, cnr); tr.poly([(*a, F - .01), (*c2, F - .01), (*(c2 + n*.03), F - .01), (*(a + n*.03), F - .01)], (0, 0, 1), [(0, 0)]*4, (*cnr, 0))
        else: M[(*key, "wall")].poly(P, (*n, 0), [(s, p[2] - base) for s, p in zip(S, P)], (*col, wt))
        stat["wall"] += 1
        if not w["outer"]: continue
        if wt < 2 and L > 1:
            for q, sg, s_ in ((a, 1, 0), (c2, -1, L)): e = q + n*.022; f = e + d*.13*sg; zt = min(topz(w, s_), topz(w, s_ + .13*sg)) - .03; zl = max(base, gnd(w, s_) - .3); quad(tr, *((e, f) if sg > 0 else (f, e)), max(zl, F) if home and F - base > 1.5 else zl, zt, n, cnr) if zt - zl > .3 else None
        at = lambda s, z, ww, wh, k, cc=frame: WIN[key].append([*(a + d*s), z, math.atan2(n[1], n[0]), ww, wh, k, *cc, h01(oid, wi, s, z)]); used = []
        clear = lambda s, ww, zl, zh: all(abs(s - q) > (ww + v)/2 + .28 or zl > y1 + .15 or zh < y0 - .15 for q, v, y0, y1 in used) and s - ww/2 > .32 and s + ww/2 < L - .32 and min(topz(w, s - ww/2 - .1), topz(w, s + ww/2 + .1), topz(w, s)) > zh + .22 and max(gnd(w, s - ww/2), gnd(w, s + ww/2)) < zl - .3
        def put(s, zc, ww, wh, k=0, cc=frame):
            if clear(s, ww, zc - wh/2, zc + wh/2): at(s, zc, ww, wh, k, cc); used.append((s, ww, zc - wh/2, zc + wh/2)); stat["window"] += 1
        if small or barn:
            if w is dw and ty in ("garage", "garages") or (barn and w is dw):
                k = max(1, int(L // 3.1)) if ty == "garages" else 2 if L > 5.6 else 1; gw = min(2.6 if not barn else 3.2, L/k - .5)
                for j in range(k):
                    s = L*(j+.5)/k; g0 = max(gnd(w, s - gw/2), gnd(w, s + gw/2), gnd(w, s)); gh = min(2.15 if not barn else 3.0, min(topz(w, s - gw/2), topz(w, s + gw/2)) - g0 - .25)
                    if gw > 1.6 and gh > 1.7: at(s, g0 + .03 + gh/2, gw, gh, 2, (224, 224, 220) if h01(oid, "gd") < .7 else tuple(col*.6)); used.append((s, gw, g0, g0 + gh))
            elif L > 4 and h01(oid, wi) < .4: put(L/2, max(F + 1.5, gnd(w, L/2) + 1.4), .9, .8)
            continue
        if door and door[1] == wi:
            _, _, s, sill, lo = door; at(s, sill + 1.07, 1.0, 2.1, 1, frame if h01(oid, "dc") < .5 else ((96, 40, 34), (44, 62, 74), (74, 52, 38))[int(h01(oid, "dd")*2.99)]); used.append((s, 1.3, sill - 1, sill + 2.25)); stat["door"] += 1; ang = math.atan2(d[1], d[0]); gst = (138, 137, 133); hgt = sill - lo; k = max(1, int(math.ceil((hgt - .04) / .18))); stat["steps"] += hgt > .2
            if home and w is not vw and topz(w, s) - sill > 2.95 and h01(oid, 'cp') < .8: canopy(tr, w, s, sill + 2.42, (74, 76, 78) if not cab else (70, 62, 50), white if not cab else tuple(col*.8), h01(oid, 'cg') < .35)
            pl = 1.15 if hgt > .2 else .55; boxz(tr, a + d*s + n*(pl/2 + .005), .85, pl/2, ang, lo - .35, sill - .02, gst, 3); BOX.append((a + d*s + n*(pl/2), .85, pl/2, ang, lo - .35, sill - .02))
            if hgt > .2:      # concrete steps straight out from the landing, handrails when it is more than three
                for q in range(1, k):
                    c0 = a + d*s + n*(pl + .28*(q - .5)); zt = sill - .02 - (hgt - .02)*q/k; boxz(tr, c0, .85, .14, ang, lo - .5, zt, gst, 3); BOX.append((c0, .85, .14, ang, lo - .5, zt))
                if k > 3:
                    for sd in (-.8, .8):
                        o = a + d*(s + sd); e0, e1 = o + n*.1, o + n*pl; e2 = o + n*(pl + .28*(k-1)); zz2 = sill - (hgt - .02)*(k-1)/k
                        for e, z in ((e0, sill), (e1, sill), (e2, zz2)): boxz(tr, e, .02, .02, ang, z - .05, z + .92, (70, 72, 74), 0)
                        bar(tr, (*e0, sill + .92), (*e1, sill + .92), .022, (70, 72, 74)); bar(tr, (*e1, sill + .92), (*e2, zz2 + .92), .022, (70, 72, 74))
        if home and L > 3 and abs(w["pr"][0][1] - w["pr"][-1][1]) < .3 and len(w["pr"]) < 4:      # downpipes from the eave gutter
            for s in ([.24] if L < 9 else [.24, L - .24]):
                g_ = gnd(w, s); zt = topz(w, s) - .2; boxz(tr, a + d*s + n*.075, .035, .035, math.atan2(d[1], d[0]), g_ - .05, zt, (70, 72, 74) if np.mean(case) < 150 else (214, 214, 210), 0) if zt - g_ > 1.2 else None
        if L < 1.7: continue
        view = home and w is vw
        if view:
            zt = lambda s: topz(w, s) - F; dp = (1.6 + h01(oid, "bd")*.7) if not cab else 2.4; full = seen.get("deck") or (h01(oid, "bw")*.55 + .4); bw = min(L - .5, max(3.4, full*L)); s0 = .25 if h01(oid, "bs") < .5 else L - .25 - bw; sd = s0 + bw*(.5 if L < 8 else .42)
            if zt(sd) > 2.35:
                drop = F - gnd(w, sd); ok_ = -.05 < drop < 6 and balcony(tr, bi, w, s0, s0 + bw, dp, F - .05, tuple(col*.85) if cab else white if h01(oid, "bc") < .8 else case, h01(oid, "sl") < .72 and not cab)
                if ok_: at(sd, F + 1.06, .92, 2.08, 0); used.append((sd, .95, F, F + 2.1))
                bigw = min(2.5, L*.3); order = [sd + (.46 + bigw/2 + .32), sd - (.46 + bigw/2 + .32), sd + .8 + bigw*1.6, sd - .8 - bigw*1.6] if ok_ else [L*.3, L*.72]
                for s in order:
                    if .32 + bigw/2 < s < L - .32 - bigw/2: put(s, F + 1.42, bigw, 1.36, 3 if old else 0)
        fh = 2.6 if not b["big"] else 3.2; sp = 3.0 if wt != 3 else 6.0; nw = max(1, int((L - .5) // sp)); ww = min(1.25 if wt < 2 else 1.6, L - .9); hi = max(z for _, z in top); lev = base; fl = 0; wh = 1.25 if wt < 3 else .9; eave = min(topz(w, 0), topz(w, L))
        if home:      # windows of one house share sizes; bathrooms and stairs get a small one
            nw = max(1, int((L - .4)/(2.5 if old else 3.1))); w1, h1 = ((.95 + .2*h01(oid, "ww"), 1.3) if not cab else (.95, .95)) if old else (1.15 + .5*h01(oid, "ww"), 1.15 + .15*h01(oid, "wh")); sm = min(L - .9, .62)
            while lev + 2. < hi and fl < 5:
                cellar = lev < F - 1.5
                for j in range(nw):
                    r = h01(oid, wi, fl, j); s = L*(j+.5)/nw; room = topz(w, s) - lev
                    if r < (.42 if cellar else .10) or room < 1.95: continue
                    if cellar: put(s, lev + 2.02 - .36, min(1.05, L - .9), .72); continue
                    if r > .88: put(s, lev + 1.75, sm, .7); continue
                    h_ = min(h1, room - 1.1); put(s, lev + min(2.1, room - .3) - h_/2, min(w1, L - .8), h_, 3 if old else 0)
                lev += fh; fl += 1
        while lev + 2.1 < hi and fl < 8:
            nxt = lev + fh
            for j in range(nw):
                r = h01(oid, wi, fl, j); s = L*(j+.5)/nw
                if wt < 2 and r < .16: continue
                room = topz(w, s) - lev
                if room < 2.0: continue
                h_ = min(wh, room - 1.15); big = wt < 2 and r > .8 and L > 6 and room > 2.4; put(s, lev + min(2.12, room - .25) - h_/2, min(2.1, L/nw - .7) if big else ww*(.75 if r < .3 else 1), h_)
            lev = nxt; fl += 1
        apex = max(top, key=lambda q: q[1])
        if apex[1] - eave > 1.7 and wt < 3 and L > 4 and nw % 2 == 0: put(apex[0], apex[1] - min(1.35, (apex[1]-eave)*.6), .8, .9, 3 if old else 0)      # gable window under the ridge
    if oid in LANDMARKS:
        for r in b["roofs"]: COL[key].poly([(*p, r["pl"][0]*p[0] + r["pl"][1]*p[1] + r["pl"][2] + .06) for p in r["p"]], np.array([-r["pl"][0], -r["pl"][1], 1.]) / math.hypot(r["pl"][0], r["pl"][1], 1), np.zeros((len(r["p"]), 2)), (0, 0, 0, 0))
        continue
    for t in b.get("steps", []):      # wall pieces between roofs of different height
        a, c2 = np.array(t["a"]), np.array(t["b"]); d = (c2-a)/np.hypot(*(c2-a)); (s0, l0, h0), (s1, l1, h1) = t["q"]; P = [(*(a+d*s0), l0), (*(a+d*s1), l1), (*(a+d*s1), h1), (*(a+d*s0), h0)]
        if h0 - l0 < .02: P.pop(0) if h0 <= l0 else None
        if len(P) > 2: M[(*key, "wall")].poly(P, (d[1], -d[0], 0), [(np.dot(np.array(p[:2])-a, d), max(p[2] - base, .01)) for p in P], (*col, wt)); stat["step wall"] += 1
    rm = M[(*key, "roof")]; th = .2 if b["area"] > 45 else .13; RP_ = [cv2_poly(r["p"]) for r in b["roofs"]]; own = Polygon(np.array([w["a"] for w in b["walls"]])).buffer(0) if len(b["walls"]) > 2 else Polygon()
    for ri, r in enumerate(b["roofs"]):
        A, Bb, C = r["pl"]; z = lambda p: A*p[0] + Bb*p[1] + C + .06; n = np.array([-A, -Bb, 1.]); n /= np.linalg.norm(n); g = np.array([A, Bb]); gl = np.hypot(*g); up = g/gl if gl > .02 else np.array([0, 1.]); al = np.array([up[1], -up[0]]); P3 = [(*p, z(p)) for p in r["p"]]; k = rk if gl > .06 else 3; cc = rc if gl > .06 or rk == 3 else (86, 87, 88); flat = r["t"] == "flat"; t2 = .34 if flat else th
        rm.poly(P3, n, [(np.dot(p, al), np.dot(p, up)*math.hypot(1, gl)) for p in r["p"]], (*cc, k)); COL[key].poly(P3, n, np.zeros((len(P3), 2)), (0, 0, 0, 0))
        for g_ in rings(RP_[ri].difference(own.buffer(-.03, join_style=2))): tr.poly([(x, y, z((x, y)) - t2) for x, y in g_], -n, g_, (*(np.array(white)*.92), 0))      # soffit only under the overhang
        for p, q in zip(r["p"], r["p"][1:] + r["p"][:1]):
            p, q = np.array(p), np.array(q); L = math.dist(p, q)
            if L < .04: continue
            d = (q-p)/L; n2 = np.array([d[1], -d[0]]); N = max(1, int(math.ceil(L/.2))); free = []
            for m in range(N):      # is there open air outside this bit of the edge?
                u = p + d*L*(m+.5)/N; o = Point(*(u + n2*.03)); zu = z(u); hit = [z2 for R2, r2 in zip(RP_, b["roofs"]) if r2 is not r and R2.contains(o) for z2 in [r2["pl"][0]*u[0] + r2["pl"][1]*u[1] + r2["pl"][2] + .06] if z2 > zu - .03]; free.append(not hit)
            m = 0
            while m < N:
                if not free[m]: m += 1; continue
                e = m
                while e < N and free[e]: e += 1
                a_, b_ = p + d*L*m/N, p + d*L*e/N; m = e; l = math.dist(a_, b_); o = n2*.004
                tr.poly([(*a_, z(a_) - t2), (*b_, z(b_) - t2), (*b_, z(b_) + .02), (*a_, z(a_) + .02)], (*n2, 0), [(0, 0), (l, 0), (l, .2), (0, .2)], (*(white if wt < 2 else (90, 92, 94)), 0)); i_ = -n2*(.05 if not flat else .16); lip = .02 if not flat else .0
                tr.poly([(*a_, z(a_) + .02), (*b_, z(b_) + .02), (*(b_ + i_), z(b_ + i_) + .02), (*(a_ + i_), z(a_ + i_) + .02)], (0, 0, 1), [(0, 0)]*4, (*(white if wt < 2 else (90, 92, 94)), 0))      # edge capping
                if gl > .06 and abs(z(a_) - z(b_)) < .12*l and l > 2 and not small and np.dot(n2, g) < 0:        # eave gutter
                    for (h0, o0), (h1, o1) in (((-.05, .012), (-.13, .03)), ((-.13, .03), (-.14, .09)), ((-.14, .09), (-.05, .115))): u0, u1 = a_ + n2*o0, b_ + n2*o0; v0, v1 = a_ + n2*o1, b_ + n2*o1; tr.poly([(*u0, z(a_) + h0), (*u1, z(b_) + h0), (*v1, z(b_) + h1), (*v0, z(a_) + h1)], np.array([*(n2*(h0-h1)), -(o1-o0)])/math.hypot(h0-h1, o1-o0) if abs(h0-h1) > .02 else (0, 0, -1), [(0, 0)]*4, (70, 72, 74, 1))
    if ty in ("house", "farm", "semidetached_house", "terrace") and h01(oid, "ch") < .75 and b["roofs"] and not b["low"]:
        big = max(b["roofs"], key=lambda r: len(r["p"]) and abs(sum(p[0]*q[1]-q[0]*p[1] for p, q in zip(r["p"], r["p"][1:]+r["p"][:1])))); A, Bb, C = big["pl"]; z = [A*p[0]+Bb*p[1]+C for p in big["p"]]; i = np.argsort(z)[-2:]; q = (np.array(big["p"][i[0]])*.62 + np.array(big["p"][i[1]])*.38); q = q*.93 + np.mean(big["p"], 0)*.07; zc = A*q[0]+Bb*q[1]+C; boxz(tr, q, .32, .32, math.atan2(Bb, A) if A or Bb else 0, zc - .5, max(z) + .75, (96, 92, 88) if h01(oid, "cc") < .6 else (124, 66, 52), 2); boxz(tr, q, .37, .37, math.atan2(Bb, A) if A or Bb else 0, max(z) + .75, max(z) + .82, (60, 60, 62), 2)
for c, hx, hy, ang, z0, z1 in BOX:
    m = COL[(math.floor(c[0]/CH), math.floor(c[1]/CH))]; u = np.array([math.cos(ang), math.sin(ang)]); v = np.array([-u[1], u[0]]); q = [c + u*hx*x + v*hy*y for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; m.poly([(*p, z1) for p in q], (0, 0, 1), [(0, 0)]*4, (0, 0, 0, 0))
    for i in range(4): p, e = q[i], q[(i+1) % 4]; d = (e-p)/np.hypot(*(e-p)); m.poly([(*p, z0), (*e, z0), (*e, z1), (*p, z1)], (d[1], -d[0], 0), [(0, 0)]*4, (0, 0, 0, 0))
buf = bytearray(); idx = []
def put(a): 
    while len(buf) % 4: buf.append(0)
    o = len(buf); buf.extend(a.tobytes()); return o
def dump(m): p = np.concatenate(m.p).astype("<f4"); return dict(v=len(p), i=int(sum(len(t) for t in m.i)*3), po=put(p), no=put((np.concatenate(m.n)*127).round().astype("i1")), uo=put(np.concatenate(m.u).astype("<f4")), co=put(np.clip(np.concatenate(m.c), 0, 255).astype("u1")), io=put(np.concatenate(m.i).astype("<u4")))
for k, m in sorted(M.items(), key=lambda q: str(q[0])):
    if m.k: idx.append(dict(cx=k[0], cn=k[1], kind=k[2], page=k[3] if len(k) > 3 else 0, **dump(m)))
cols = [dict(cx=k[0], cn=k[1], v=int(m.k), i=int(sum(len(t) for t in m.i)*3), po=put(np.concatenate(m.p).astype("<f4")), io=put(np.concatenate(m.i).astype("<u4"))) for k, m in COL.items()]
wins = [dict(cx=k[0], cn=k[1], n=len(v), o=put(np.array(v, "<f4"))) for k, v in WIN.items()]
(OUT / "buildings.bin").write_bytes(buf); (OUT / "buildings.json").write_text(json.dumps(dict(chunk=CH, meshes=idx, colliders=cols, windows=wins, pages=1+max(m.get("page", 0) for m in idx), info=[dict(id=b["id"], t=b["ty"], n=b["name"], c=b["c"], s=b["src"], a=round(b["area"])) for b in B]), separators=(",", ":")))
print(f"{len(buf)/1e6:.1f} MB", dict(stat), "tris", sum(q["i"] for q in idx)//3, "windows", sum(q["n"] for q in wins))
