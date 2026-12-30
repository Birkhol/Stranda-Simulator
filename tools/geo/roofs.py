"""Reconstruct roof shapes from the 2024 surface model: footprint -> parts -> robust plane fits (flat/shed/gable/hip)."""
import sys; sys.path.insert(0, __file__.rsplit("roofs.py", 1)[0])
import math
from skyline import *
from shapely.geometry.polygon import orient
from shapely.geometry import Polygon, LineString, box, Point
from shapely.affinity import rotate
from shapely.ops import split
from shapely import contains_xy
from shapely.geometry import MultiPoint, MultiPolygon
from shapely.ops import unary_union
def axis(p):
    c = np.array(p.minimum_rotated_rectangle.exterior.coords); e = np.diff(c, axis=0)[:2]; L = np.hypot(*e.T); d = e[L.argmax()] / L.max()
    # dominant edge direction (length weighted, mod 90 deg) is steadier than the bounding rectangle
    q = np.diff(np.array(p.exterior.coords), axis=0); l = np.hypot(*q.T); a = np.arctan2(q[:, 1], q[:, 0]); m = np.angle((l * np.exp(4j*a)).sum()) / 4
    k = round((math.atan2(d[1], d[0]) - m) / (math.pi/2)); return m + k*math.pi/2
def decompose(p, depth=0):
    """Cut rectilinear footprints at reflex corners into near-rectangular parts, preferring cuts that leave the fullest rectangles."""
    p = p.simplify(.15)
    if p.geom_type != "Polygon": return [p.convex_hull]
    if depth > 3 or p.area / p.minimum_rotated_rectangle.area > .93 or p.area < 25: return [p]
    c = np.array(p.exterior.coords)[:-1]; n = len(c); s = 1 if p.exterior.is_ccw else -1; best = None
    for i in range(n):
        a, b, d = c[i-1], c[i], c[(i+1) % n]; u, v = b - a, d - b
        if s * (u[0]*v[1] - u[1]*v[0]) > -1e-6 * 1 or np.hypot(*u) < .6 or np.hypot(*v) < .6: continue
        for w in (u / np.hypot(*u), -v / np.hypot(*v)):
            g = [q for q in split(p, LineString([b - w*.02, b + w*200])).geoms if q.area > 1]
            if len(g) < 2: continue
            f = sum(q.area * (q.area / q.minimum_rotated_rectangle.area) for q in g) / p.area - .02*len(g) - .25*sum(q.area < 9 for q in g)
            if best is None or f > best[0]: best = (f, g)
    if best is None or best[0] < p.area / p.minimum_rotated_rectangle.area + .03: return [p]
    return [r for q in best[1] for r in decompose(q, depth+1)]
def heights(p):
    q = p.buffer(-.55); q = p if q.is_empty or q.area < 4 else q; x0, y0, x1, y1 = q.bounds; s = .4 if p.area < 600 else .8
    X, Y = np.meshgrid(np.arange(x0, x1 + s, s), np.arange(y0, y1 + s, s)); m = contains_xy(q, X, Y); X, Y = X[m], Y[m]
    if len(X) < 5: X, Y = np.array([p.centroid.x]), np.array([p.centroid.y])
    return X, Y, np.where(np.hypot(X, Y - 50) < 505, sample(DOMC(), X, Y), sample(DOM(), X, Y))
def irls(A, z, it=8):
    w = np.ones(len(z)); 
    for _ in range(it):
        c = np.linalg.lstsq(A * w[:, None], z * w, rcond=None)[0]; r = z - A @ c; s = max(np.median(np.abs(r)) * 1.5, .06); w = np.sqrt(1 / (1 + (np.where(r > 0, 1.6*r, r) / s)**2))
    return c, r
err = lambda r: float(np.mean(np.minimum(np.abs(r), .8)))
def fit(p, th):
    """Returns dict(type, planes=[[a,b,c],...]) with roof z = min over planes of a*x + b*n + c."""
    X, Y, Z = heights(p); cx, cy = p.centroid.x, p.centroid.y; x, y = X - cx, Y - cy; o = np.ones_like(x); lift = lambda a, b, c: [float(a), float(b), float(c - a*cx - b*cy)]
    if len(x) < 12: z = float(np.median(Z)); return dict(type="flat", planes=[[0, 0, z]], err=0.0)
    med = float(np.median(Z)); C = [(err(Z - med) * 1.0, "flat", [[0, 0, med]])]
    c, r = irls(np.column_stack([x, y, o]), Z); C.append((err(r) + .035, "shed", [lift(*c)])) if math.hypot(c[0], c[1]) > .03 else None
    pc = np.array(p.exterior.coords) - [cx, cy]
    for k in (0, 1):
        a = th + k*math.pi/2; u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); s, t = x*u[0] + y*u[1], x*v[0] + y*v[1]; T = pc @ v; S = pc @ u; half = np.ptp(T)/2; mid = (T.max() + T.min())/2
        if half < 1.2: continue
        best = None
        for t0 in mid + np.linspace(-.5, .5, 11) * half:
            A = np.column_stack([o, -np.maximum(t - t0, 0), -np.maximum(t0 - t, 0)]); c, r = irls(A, Z, 5); e = err(r) + .02*abs(t0 - mid)/half
            if c[1] > .06 and c[2] > .06 and c[1] < 2.2 and c[2] < 2.2 and (best is None or e < best[0]): best = (e, t0, c)
        if best is None: continue
        e, t0, c = best; sym = abs(c[1] - c[2]) < .12
        if sym: c[1] = c[2] = (c[1] + c[2]) / 2
        P1 = lift(*(-c[1]*v), c[0] + c[1]*t0); P2 = lift(*(c[2]*v), c[0] - c[2]*t0); C.append((e + .05, "gable", [P1, P2]))
        zg = c[0] - np.maximum(t - t0, 0)*c[1] - np.maximum(t0 - t, 0)*c[2]; sl = (c[1] + c[2])/2; bh = None
        for h1 in (0, .5, 1, 1.4):
            for h2 in (0, .5, 1, 1.4):
                if h1 + h2 == 0: continue
                zz = zg
                Q = []
                if h1: k1 = c[0] - sl*(s - (S.max() - half*h1)); zz = np.minimum(zz, k1); Q.append(lift(*(-sl*u), c[0] + sl*(S.max() - half*h1)))
                if h2: k2 = c[0] + sl*(s - (S.min() + half*h2)); zz = np.minimum(zz, k2); Q.append(lift(*(sl*u), c[0] - sl*(S.min() + half*h2)))
                r = Z - zz; r = r - np.median(r); ee = err(r)
                if bh is None or ee < bh[0]: bh = (ee, Q)
        if bh: C.append((bh[0] + .085, "hip", [P1, P2] + bh[1]))
    C = [c for c in C if c]; e, ty, P = min(C, key=lambda q: q[0]); return dict(type=ty, planes=P, err=round(e, 3), alt=sorted([c for c in C if c[1] in ("gable", "hip")], key=lambda q: q[0]))
def facets(p, planes):
    """Partition polygon p by which plane is lowest."""
    if len(planes) == 1: return [(p, planes[0])]
    out = []; B = 1e4
    for i, a in enumerate(planes):
        q = p
        for j, b in enumerate(planes):
            if i == j or q.is_empty: continue
            d = np.array([a[0]-b[0], a[1]-b[1]]); k = a[2] - b[2]; L = np.hypot(*d)
            if L < 1e-9:
                if k > 0: q = Polygon()
                continue
            d /= L; m = -k/L * d; t = np.array([-d[1], d[0]]); q = q.intersection(Polygon([m + t*B, m - t*B, m - t*B - d*B, m + t*B - d*B]))
        for g in (q.geoms if hasattr(q, "geoms") else [q]):
            if g.geom_type == "Polygon" and g.area > .02: out.append((g, a))
    return out
zmin = lambda planes, x, y: min(a*x + b*y + c for a, b, c in planes)
def ge(q, a, e=0.0):
    """Part of polygon q where plane a (A,B,C) + e > 0."""
    if q.is_empty: return q
    d = np.array(a[:2]); L = np.hypot(*d); k = a[2] + e
    if L < 1e-9: return q if k > 0 else Polygon()
    d = d/L; m = -k/L*d; t = np.array([-d[1], d[0]]); B = 1e4; return q.intersection(Polygon([m + t*B, m - t*B, m - t*B + d*B, m + t*B + d*B]))
def over(q, planes, a, e=0.0):
    """Part of q where the roof min(planes) + e is above plane a."""
    for p in planes: q = ge(q, [p[0]-a[0], p[1]-a[1], p[2]-a[2]], e)
    return q
polys = lambda g, m=.02: [x for x in (g.geoms if hasattr(g, "geoms") else [g]) if x.geom_type == "Polygon" and x.area > m]
def ridge(planes):
    d = np.array(planes[0][:2]) - planes[1][:2]; d /= max(np.hypot(*d), 1e-9); return np.array([-d[1], d[0]])
def roof_err(P, X, Y, Z): return err(Z - np.min([a*X + b*Y + c for a, b, c in P], 0))
def terraces(q, th, depth=0):
    """A large flat roof with several levels: cut straight across wherever that explains the measured heights much better (parts at least 4 m wide)."""
    X, Y, Z = heights(q); med = float(np.median(Z)); here = lambda e: [(q, dict(type="flat", planes=[[0, 0, med]], err=round(e, 3)))]
    if len(Z) < 60: return here(0.)
    cost = lambda z: float(np.minimum(np.abs(z - np.median(z)), 2.5).sum()); c0 = cost(Z); best = None
    if depth < 5 and c0/len(Z) > .22:
        for a in (th, th + math.pi/2):
            u = np.array([math.cos(a), math.sin(a)]); s = X*u[0] + Y*u[1]; co = np.array(q.exterior.coords) @ u
            for t in np.arange(co.min() + 4, co.max() - 4, .8 if q.area < 3000 else 1.6):
                m = s < t
                if min(m.sum(), (~m).sum()) < 25: continue
                c = cost(Z[m]) + cost(Z[~m])
                if best is None or c < best[0]: best = (c, u, t)
    if best is None or best[0] > c0*.8 or (c0 - best[0])/len(Z) < .06: return here(c0/len(Z))
    _, u, t = best; v = np.array([-u[1], u[0]]); g = [x for x in split(q, LineString([u*t - v*2e4, u*t + v*2e4])).geoms if x.geom_type == "Polygon"]
    return [r for x in g for r in terraces(x, th, depth+1)] if len(g) > 1 and min(x.area for x in g) > 12 else here(c0/len(Z))
def plan(poly, ty):
    out = plan0(poly, ty); f = lambda q, e: e["type"] == "flat" and q.area > 110 and e["err"] > .3
    return [r for q, e in out for r in (terraces(q, axis(q)) if f(q, e) else [(q, e)])]
def plan0(poly, ty):
    """Roof of a whole building: measured fits per part, but parts are tied together (same planes, same pitch, same eaves) wherever the surface model allows it, so that they meet like a built roof."""
    home = ty in ("house", "farm", "semidetached_house", "terrace", "garage", "barn", "farm_auxiliary", "yes", "boathouse", "shed", "cabin", "hut", "detached", "residential")
    def best(q):
        f = fit(q, axis(q)); X, Y, Z = heights(q)
        if f["type"] == "shed" and home and q.area > 30:      # a lean-to over a whole house is nearly always a gable whose far side the survey saw badly
            half = max(1.5, math.sqrt(q.minimum_rotated_rectangle.area)*.5); g = [h for h in f.get("alt", []) if h[1] in ("gable", "hip")]
            if g and g[0][0] - f["err"] < .16: f = dict(f, type=g[0][1], planes=g[0][2], err=g[0][0])
        return f
    whole = best(poly) if poly.area / poly.minimum_rotated_rectangle.area > .55 else None
    Q = [q for q in decompose(poly) if q.geom_type == "Polygon" and q.area >= 1.5]
    if len(Q) < 2: return [(poly, whole or best(poly))]
    Q = sorted(Q, key=lambda q: -q.area); F = [best(q) for q in Q]; e = sum(f["err"]*q.area for f, q in zip(F, Q)) / sum(q.area for q in Q)
    if whole and whole["err"] < e + .07 + .02*len(Q): return [(poly, whole)]
    done = [0]
    for i in range(1, len(Q)):
        X, Y, Z = heights(Q[i]); own = F[i]; ex = np.array(Q[i].exterior.coords); c = [(roof_err(own["planes"], X, Y, Z), own["type"], own["planes"])]
        for j in done:
            if Q[i].distance(Q[j]) > .1: continue
            M = F[j]; c.append((roof_err(M["planes"], X, Y, Z) - .16, M["type"], M["planes"]))
            if M["type"] in ("gable", "hip") and own["type"] in ("gable", "hip"):
                sl = np.hypot(*M["planes"][0][:2]); em = min(zmin(M["planes"], *p) for p in Q[j].exterior.coords); P = []
                for a, b, k in own["planes"]:      # same pitch, turning about the ridge
                    l = math.hypot(a, b); w = sl/max(l, 1e-6); r = own["planes"][0], own["planes"][1]; cx, cy = np.linalg.lstsq(np.array([[r[0][0]-r[1][0], r[0][1]-r[1][1]]]), np.array([r[1][2]-r[0][2]]), rcond=None)[0] if True else (0, 0); zr = r[0][0]*cx + r[0][1]*cy + r[0][2]; P.append([a*w, b*w, k + (a-a*w)*cx + (b-b*w)*cy])
                if abs(sl - math.hypot(*own["planes"][0][:2])) < .22:
                    c.append((roof_err(P, X, Y, Z) - .07, own["type"], P)); eo = min(zmin(P, *p) for p in ex); S = [[a, b, k + em - eo] for a, b, k in P]; c.append((roof_err(S, X, Y, Z) - .12, own["type"], S))
            if M["type"] == "flat" and own["type"] == "flat" and abs(M["planes"][0][2] - own["planes"][0][2]) < .45: c.append((-1, "flat", M["planes"]))
        b = min(c, key=lambda q: q[0]); F[i] = dict(own, type=b[1], planes=b[2]); done.append(i)
    out = []
    for q, f in zip(Q, F):      # neighbours with identical planes are one roof
        for k, (q2, f2) in enumerate(out):
            if f2["planes"] == f["planes"] and q.distance(q2) < .05:
                u = q.buffer(.03, join_style=2).union(q2.buffer(.03, join_style=2)).buffer(-.03, join_style=2)
                if u.geom_type == "Polygon": out[k] = (Polygon(u.exterior.coords), f2); break
        else: out.append((q, f))
    return out
def envelope(parts, poly, ov, near=None):
    """Join the part roofs. Returns (faces, cores): faces = visible roof polygons [(polygon, plane, type, part)], cores = plan region each part roof really covers."""
    n = len(parts); C = []
    for k, (q, f) in enumerate(parts):
        c = q.buffer(.012, join_style=2).intersection(poly)
        if f["type"] in ("gable", "hip"):      # run the wing's roof on into its neighbour until it meets the other roof surface
            r = ridge(f["planes"]); co = np.array(q.exterior.coords)[:-1]; strip = MultiPoint(np.concatenate([co, co + r*14, co - r*14])).convex_hull; add = []
            for l, (q2, f2) in enumerate(parts):
                if l == k or q2.distance(q) > .1 or f2["type"] == "flat": continue
                for g, a in facets(q2.intersection(strip), f2["planes"]) if polys(q2.intersection(strip)) and q2.intersection(strip).geom_type == "Polygon" else []: add += polys(over(g, f["planes"], a, -.02))
            if add: u = unary_union([c.buffer(.01)] + [x.buffer(.01) for x in add]).buffer(-.01, join_style=2); g = [x for x in polys(u) if x.intersection(q).area > .5*q.area]; c = g[0].intersection(poly) if g else c
        C.append(c if c.geom_type == "Polygon" else max(polys(c), key=lambda x: x.area))
    E = []
    for k, (q, f) in enumerate(parts):
        o = ov if f["type"] != "flat" else .14; e = q.buffer(o, join_style=2, mitre_limit=2.5).difference(poly); e = e.difference(near) if near is not None and not near.is_empty else e; inner = q.buffer(o, join_style=2, mitre_limit=2.5).intersection(poly).difference(C[k]); E.append(unary_union([e, inner]))
    faces = []
    for k, (q, f) in enumerate(parts):
        for i, a in enumerate(f["planes"]):
            def own(reg):
                for j, b in enumerate(f["planes"]):
                    if j != i: reg = ge(reg, [b[0]-a[0], b[1]-a[1], b[2]-a[2]], 1e-6 if j > i else 0)
                return reg
            core, eave = own(C[k]), own(E[k])
            for l, (q2, f2) in enumerate(parts):
                if l == k: continue
                core = core.difference(over(C[l], f2["planes"], a, .002 if l < k else -.002)); eave = eave.difference(over(C[l], f2["planes"], a, .18))
                if l < k: eave = eave.difference(over(E[l], f2["planes"], a, .15))
            u = unary_union([x.buffer(.004, join_style=2) for x in polys(core, .004) + polys(eave, .004)]).buffer(-.004, join_style=2) if polys(core, .004) or polys(eave, .004) else Polygon()
            for g in polys(u, .03):
                for h in holes(g.simplify(.004)): faces.append((h, a, f["type"], k))
    return faces, C
def holes(g):
    if not g.interiors: return [g]
    c = g.interiors[0].centroid; return [y for x in polys(split(g, LineString([(c.x, c.y-1e3), (c.x + 1e-3, c.y+1e3)]))) for y in holes(x)]
def line_faces(a, b, faces, off=0.0):
    """Roof height along a->b, shifted off metres to the left: [(s0, s1, m, c)] with z = m*s + c, evaluated on the unshifted line."""
    a, b = np.array(a, float), np.array(b, float); L = np.hypot(*(b-a)); d = (b-a)/L; n = np.array([-d[1], d[0]]); ln = LineString([a + n*off, b + n*off]); out = []
    for g, p, *_ in faces:
        x = (g if g.is_valid else g.buffer(0)).intersection(ln)
        for t in (x.geoms if hasattr(x, "geoms") else [x]):
            if t.geom_type != "LineString" or t.length < .01: continue
            s = sorted(float(np.dot(np.array(c) - a, d)) for c in (t.coords[0], t.coords[-1])); m = p[0]*d[0] + p[1]*d[1]; out.append((max(s[0], 0), min(s[1], L), m, p[0]*a[0] + p[1]*a[1] + p[2]))
    return sorted(out)
def wall_top(a, b, faces):
    L = math.dist(a, b); I = line_faces(a, b, faces, .04)
    if not I: return None
    cut = sorted({x for i in I for x in i[:2]}); seg = []      # the topmost roof along every stretch, so a sliver of a neighbouring roof cannot decide the height of the whole wall
    for u0, u1 in zip(cut[:-1], cut[1:]):
        on = [(m*(u0+u1)/2 + c, m, c) for s0, s1, m, c in I if s0 < (u0+u1)/2 < s1]
        if on and u1 - u0 > .02:
            _, m, c = max(on)
            if seg and abs(seg[-1][2]-m) < 1e-9 and abs(seg[-1][3]-c) < 1e-9: seg[-1][1] = u1
            else: seg.append([u0, u1, m, c])
    if len(seg) > 1: seg = [x for x in seg if x[1]-x[0] > .16] or seg
    for i in range(1, len(seg)): t = (seg[i-1][1] + seg[i][0])/2; seg[i-1][1] = seg[i][0] = t
    pts = [q for u0, u1, m, c in seg for q in ((u0, m*u0 + c), (u1, m*u1 + c))]
    if not pts: return None
    pts[0] = (0., pts[0][1]); pts[-1] = (L, pts[-1][1]); out = [pts[0]]
    for q in pts[1:]:
        if abs(q[0]-out[-1][0]) < .03 and abs(q[1]-out[-1][1]) < .03: continue
        out.append(q)
    if out[-1][0] < L - 1e-6: out[-1] = (L, out[-1][1])
    k = 1
    while k < len(out) - 1:      # drop points on a straight line
        (x0, y0), (x1, y1), (x2, y2) = out[k-1:k+2]
        if x2 - x0 > 1e-6 and abs(y0 + (y2-y0)*(x1-x0)/(x2-x0) - y1) < .004 and x1 - x0 > 1e-4 and x2 - x1 > 1e-4: out.pop(k)
        else: k += 1
    return out
def steps(faces, C, poly):
    """Upright pieces inside the building where one roof ends above another: [(a, b, [(s, low, high)...])]."""
    out = []
    for k, c in enumerate(C):
        co = np.array(orient(c).exterior.coords); mine = [f for f in faces if f[3] == k]
        for a, b in zip(co[:-1], co[1:]):
            L = float(np.hypot(*(b-a)))
            if L < .15: continue
            I, O = line_faces(a, b, mine, .035), line_faces(a, b, [f for f in faces if f[3] != k], -.035); d = (b-a)/L; r = np.array([d[1], -d[0]]); mid = (a+b)/2 + r*.05
            for s0, s1, m, z in I:
                for t0, t1, m2, z2 in O:
                    u0, u1 = max(s0, t0), min(s1, t1)
                    if u1 - u0 < .03 or not poly.contains(Point(*(a + d*(u0+u1)/2 + r*.05))): continue
                    h0, h1 = m*u0 + z - m2*u0 - z2, m*u1 + z - m2*u1 - z2
                    if max(h0, h1) < .05: continue
                    if h0 < 0: u0 += (u1-u0)*(-h0)/(h1-h0)
                    elif h1 < 0: u1 -= (u1-u0)*(-h1)/(h0-h1)
                    out.append((a.tolist(), b.tolist(), [(u0, m2*u0 + z2 - .12, m*u0 + z), (u1, m2*u1 + z2 - .12, m*u1 + z)]))
    return out
if __name__ == "__main__":
    import time, collections; from multiprocessing import Pool; from osm import buildings
    t = time.time(); B = buildings(); n = collections.Counter(); E = []
    for i, tg, p in B[::6]:
        for q in decompose(p): f = fit(q, axis(q)); n[f["type"]] += 1; E.append(f["err"])
    print(len(B), dict(n), "fit error m p50/p90", np.percentile(E, [50, 90]).round(3), f"{time.time()-t:.0f}s for 1/6")
