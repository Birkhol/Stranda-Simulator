"""Buildings: measured footprints + measured roof heights -> meshes, with facades baked from calibrated street panoramas.
Provenance per building: geometry is always measured; facade is 'photo' (sampled), 'colour' (photo colour, estimated windows) or 'estimated'."""
import sys; sys.path.insert(0, __file__.rsplit("build_buildings.py", 1)[0])
import time, struct, zlib, collections
from multiprocessing import Pool
from panotex import *
from roofs import *
from osm import buildings
from shapely.ops import unary_union
import mapbox_earcut as earcut
RES, PAGE, PAD = 0.03, 4096, 4
def h01(*k): return (zlib.crc32(repr(k).encode()) & 0xffffff) / 0xffffff
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def profile(a, b, planes):
    """Wall-top breakpoints [(s,z)] along edge a->b under a min-of-planes roof."""
    L = math.dist(a, b); f = [((p[0]*(b[0]-a[0]) + p[1]*(b[1]-a[1])), p[0]*a[0] + p[1]*a[1] + p[2]) for p in planes]; T = {0., 1.}
    for i in range(len(f)):
        for j in range(i):
            if abs(f[i][0]-f[j][0]) > 1e-9:
                t = (f[j][1]-f[i][1]) / (f[i][0]-f[j][0]); 
                if .002 < t < .998: T.add(t)
    return [(t*L, min(m*t + c for m, c in f)) for t in sorted(T)]
def big_only(m, c, area=1.6):
    """Foliage hides large, rough-edged, busy patches; a dark window is small or smooth."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4); y = c.mean(-1).astype(np.float32); hf = cv2.blur(np.abs(y - cv2.GaussianBlur(y, (0, 0), 2)), (9, 9)); o = np.zeros_like(m, np.uint8)
    for k in range(1, n):
        if st[k, 4]*RES*RES < area: continue
        x0, y0, w, h = st[k, :4]; b = lab[y0:y0+h, x0:x0+w] == k; boxy = st[k, 4]/(w*h)
        if boxy > .8 and hf[y0:y0+h, x0:x0+w][b].mean() < 4: continue
        o[y0:y0+h, x0:x0+w][b] = 1
    return o
def ncc(a, b, m):
    if m.sum() < 60: return -1.
    a, b = a[m] - a[m].mean(), b[m] - b[m].mean(); return float((a*b).sum() / max(math.sqrt(float((a*a).sum() * (b*b).sum())), 1e-6))
def detail(g, m, s):
    q = m.astype(np.float32); a = cv2.GaussianBlur(g*q, (0, 0), s) / np.maximum(cv2.GaussianBlur(q, (0, 0), s), 1e-3); return ((g - a)*q).clip(-45, 45).astype(np.float32)
def corners(i, vis, a, d, nrm, L, z0, z1, off):
    """Where the building really starts and ends along the wall, read from the strongest full-height colour edge near each mapped corner in photo i."""
    R, M = .06, 1.2; s = np.arange(-M, L+M, R); z = np.arange(z1-.3, z0 + (z1-z0)*.22, -R); Sx, Z = np.meshgrid(s, z); c, ok, _ = look(POSES[i], a[0]+d[0]*Sx+nrm[0]*off, a[1]+d[1]*Sx+nrm[1]*off, Z); inset = float(np.clip(-off, 0, .6)); e = [inset, L - inset]
    if len(z) < 12 or len(s) < 30: return e
    k = 6; cs = np.cumsum(np.pad(c, ((0, 0), (1, 0), (0, 0))), 1); mean = (cs[:, k:] - cs[:, :-k])/k; D = np.abs(mean[:, k:] - mean[:, :-k]).mean(-1); D = np.where(ok[:, k:len(s)-k+1], D, np.nan)      # colour left of x against right of x
    with np.errstate(all="ignore"): import warnings; warnings.simplefilter("ignore"); q = np.nanpercentile(D, 35, 0)
    x = s[k:len(s)-k+1]; q = np.nan_to_num(q); mid = np.median(q[(x > 1.2) & (x < L-1.2)]) if L > 3.4 else 4
    for j, t in enumerate(e):
        m = np.abs(x - (0 if j == 0 else L)) < 1.15; w = q*m*np.exp(-((x-t)/.9)**2); b = int(np.argmax(w))
        if q[b] > max(11, 2.2*mid): e[j] = float(x[b])
    return e if .8*L < e[1]-e[0] < 1.12*L or L < 4 and e[1]-e[0] > .65*L else [inset, L - inset]
def bake(a, d, nrm, L, z0, z1, own):
    """Rectified facade image (top row = z1). The wall plane is found by comparing photographs (the mapped outline can be off by some dm); one photo is the master, others only fill what it cannot see.
    Returns None unless the result really looks like a building wall."""
    w, h = max(8, round(L/RES)), max(8, round((z1-z0)/RES)); mid = np.array([a[0]+d[0]*L/2, a[1]+d[1]*L/2]); v = XY - mid; dist = np.hypot(*v.T); cos = (v @ nrm) / np.maximum(dist, .1)
    q = np.where((cos > .2) & (dist < 45) & (dist > 2.5), cos**1.0 / np.maximum(dist, 6), 0); idx = [i for i in np.argsort(-q)[:9] if q[i] > 0]
    if not idx: return None, "far"
    s = (np.arange(w)+.5)/w*L; zz = z1 - (np.arange(h)+.5)/h*(z1-z0); Sx, Z = np.meshgrid(s, zz); X, Y = a[0]+d[0]*Sx, a[1]+d[1]*Sx
    wc, hc = max(4, w//8), max(4, h//8); sc = (np.arange(wc)+.5)/wc*L; zc = (z1 - (np.arange(hc)+.5)/hc*(z1-z0))[:, None]     # occlusion varies slowly: solve it on a 24 cm grid
    ox, oy = a[0]+d[0]*sc + nrm[0]*.7, a[1]+d[1]*sc + nrm[1]*.7; T = np.concatenate([[0, .02, .05], np.linspace(.09, .9, 16)])[:, None]; central = abs(mid[0]) < 500 and abs(mid[1]-50) < 500; V = []
    for i in idx:
        p = POSES[i]; px, py = ox + (p["px"]-ox)*T, oy + (p["pn"]-oy)*T
        top = sample(DOMC() if central else DOM(), px, py, True)[:, None, :]; bld = (in_building(px, py) > 0)[:, None, :]; blk = (zc[None] + (p["h"]-zc[None])*T[..., None]) < top - .35
        V.append(cv2.resize(np.where((blk & bld).any(0), 0, np.where((blk & ~bld).any(0), .12, 1)).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR))
    score = [float(np.where(V[k] > .5, 1, np.where(V[k] > .06, .3, 0)).mean()) * q[i] for k, i in enumerate(idx)]; o = np.argsort(score)[::-1]; idx = [idx[k] for k in o if score[k] > 0][:7]; V = [V[k] for k in o if score[k] > 0][:7]
    if not idx: return None, "hidden"
    # plane sweep at 9 cm: the offset at which the views agree best
    f = 3; Xs, Ys, Zs = X[f//2::f, f//2::f], Y[f//2::f, f//2::f], Z[f//2::f, f//2::f]; off = 0.; best = -1.
    def small(i, vis, o): c, ok, _ = look(POSES[i], Xs + nrm[0]*o, Ys + nrm[1]*o, Zs); m = ok & (vis[f//2::f, f//2::f] > .06); return detail(c.mean(-1), m, 8), m
    if len(idx) > 1 and min(Xs.shape) > 12:
        res = []
        for o in np.arange(-.9, .91, .1):
            K = [small(i, vis, o) for i, vis in zip(idx[:4], V[:4])]; r = [ncc(K[x][0], K[y][0], K[x][1] & K[y][1]) for x in range(len(K)) for y in range(x) if (K[x][1] & K[y][1]).mean() > .15]
            if r: res.append((float(np.mean(sorted(r)[-3:])) - .03*abs(o), o))
        if res: best, off = max(res); off = off if best > .22 else 0.
    e0, e1 = corners(idx[0], V[0], a, d, nrm, L, z0, z1, off); X, Y = a[0]+d[0]*(e0 + Sx/L*(e1-e0)), a[1]+d[1]*(e0 + Sx/L*(e1-e0)); A, B = [], []
    for i, vis in zip(idx, V):
        p = POSES[i]; c, ok, r = look(p, X + nrm[0]*off, Y + nrm[1]*off, Z, Z < z0 + 2.9); cs = np.clip(((p["px"]-X)*nrm[0] + (p["pn"]-Y)*nrm[1]) / r, 0, 1)
        leaf = (c[..., 1] > c[..., 2]*1.04) & (c[..., 1] > c[..., 0]*1.16) & (c.mean(-1) < 125); leaf = cv2.morphologyEx(leaf.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); leaf = big_only(cv2.morphologyEx(leaf, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), c); leaf = cv2.dilate(leaf, np.ones((7, 7), np.uint8))
        A.append(c); B.append((np.where(ok & (leaf == 0), np.where(vis > .5, 1, np.where(vis > .06, .3, 0)) * cs / np.maximum(r, 5), 0)).astype(np.float32))
    g = [detail(c.mean(-1), b > 0, 22) for c, b in zip(A, B)]; k0 = int(np.argmax([b.sum() for b in B])); area = [float((b > 0).mean()) for b in B]
    if area[k0] < .3: return None, "hidden"
    img = A[k0].copy(); have = B[k0] > 0; S_ = [(A[k0], B[k0] > 0)]; lab = np.full((h, w), k0); hw = cv2.createHanningWindow((w//2, h//2), cv2.CV_32F) if min(w, h) > 24 else None; half = lambda z: cv2.resize(z, (w//2, h//2), interpolation=cv2.INTER_AREA)
    for k in sorted((k for k in range(len(A)) if k != k0), key=lambda k: -float(B[k].sum())):
        if hw is None or len(S_) > 4: break
        m = have & (B[k] > 0); c, b = A[k], B[k]
        if m.mean() > .06:
            (dx, dy), _ = cv2.phaseCorrelate(half(detail(img.mean(-1), have, 22)*m), half(g[k]*m), hw)
            if math.hypot(dx, dy)*2*RES < .5:
                M = np.float32([[1, 0, dx*2], [0, 1, dy*2]]); c2 = cv2.warpAffine(c, M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE); b2 = cv2.warpAffine(b, M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP); m2 = have & (b2 > 0); gi = detail(img.mean(-1), have, 22)
                if ncc(gi, detail(c2.mean(-1), b2 > 0, 22), m2) > ncc(gi, g[k], m): c, b, m = c2, b2, m2
            if ncc(detail(img.mean(-1), have, 22), detail(c.mean(-1), b > 0, 22), m) < .3: continue      # does not line up: better no photo than a doubled window
            c = c * np.clip(np.median(img[m], 0) / np.maximum(np.median(c[m], 0), 6), .6, 1.7)
        elif have.mean() > .5: continue
        S_.append((c, b > 0))
        new = (b > 0) & ~have
        if new.mean() < .01: continue
        al = np.clip(cv2.distanceTransform((~have).astype(np.uint8), cv2.DIST_L2, 5) / 5, 0, 1)*new; seam = cv2.GaussianBlur(new.astype(np.float32), (0, 0), 3)*((b > 0) & have); wgt = np.maximum(al, seam)[..., None]; wgt = np.where((new & ~have)[..., None], 1, wgt); img = img*(1-wgt) + c*wgt; have |= new; lab[new] = k
    if len(S_) > 2:      # lamp posts, cars and people stand in a different place in every photo: take the photo closest to the median there
        C = np.stack([c for c, _ in S_]); K = np.stack([m for _, m in S_]); l = np.where(K, C.mean(-1), np.nan); med = np.nan_to_num(np.nanmedian(l, 0)); n = K.sum(0); dv = cv2.GaussianBlur(np.abs(img.mean(-1) - med).astype(np.float32), (0, 0), 3); bad = cv2.dilate(((dv > 24) & (n > 2) & have).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0; bad &= n > 2
        if bad.any(): t = np.argmin(np.stack([cv2.GaussianBlur(np.where(k_, np.abs(np.nan_to_num(l_) - med), 200).astype(np.float32), (0, 0), 7) + 1e4*~k_ for k_, l_ in zip(K, l)]), 0); rep = np.take_along_axis(C, t[None, ..., None], 0)[0]; al = cv2.GaussianBlur(bad.astype(np.float32), (0, 0), 2)[..., None]; img = img*(1-al) + rep*al
    blu = (img[..., 0] > img[..., 2]*1.2) & (img.mean(-1) > 140); blu[h//2:] = False; nb_, lb_ = cv2.connectedComponents(blu.astype(np.uint8)); blu &= np.isin(lb_, np.unique(np.r_[lb_[0], lb_[:, 0], lb_[:, -1]])); sky0 = float((blu & have)[:max(4, h//3)].mean()); have &= cv2.dilate(blu.astype(np.uint8), np.ones((9, 9), np.uint8)) == 0
    # does it look like a wall?
    hsv = img; blue = (hsv[..., 0] > hsv[..., 2]*1.12) & (hsv.mean(-1) > 135); sky = sky0; y = cv2.GaussianBlur(img.mean(-1).astype(np.float32), (0, 0), 1.6); gx, gy = cv2.Sobel(y, cv2.CV_32F, 1, 0), cv2.Sobel(y, cv2.CV_32F, 0, 1); mg = np.hypot(gx, gy)*cv2.erode(have.astype(np.uint8), np.ones((7, 7), np.uint8)); mg = np.where(mg > 6, np.minimum(mg, 120), 0); an = np.abs((np.degrees(np.arctan2(gy, gx)) + 45) % 90 - 45); rect = float(mg[an < 12].sum() / max(mg.sum(), 1)); busy = float((mg > 0).mean())
    lum = img.mean(-1); gr = (img[..., 1] > img[..., 2]*1.04) & (img[..., 1] > img[..., 0]*1.14) & (lum < 120); gr = cv2.morphologyEx(gr.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); gr = big_only(cv2.morphologyEx(gr, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)), img) > 0; gf = float((gr & have).mean())
    p = POSES[idx[k0]]; dd = np.array([p["px"], p["pn"]]) - mid; tex = float(np.hypot(*dd)**2 / max(dd @ nrm, .1))      # metres per radian across the wall
    st = dict(cov=round(float(have.mean()), 3), rect=round(rect, 3), busy=round(busy, 3), sky=round(sky, 3), leaf=round(gf, 3), tex=round(tex, 1), off=round(float(off), 2), ncc=round(float(best), 2), e=[round(e0, 2), round(L-e1, 2)])
    return (img, have & ~cv2.dilate(gr.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool), st), None
def wall_ok(st): return st["cov"] > .78 and st["rect"] > .5 and st["sky"] < .22 and st["leaf"] < .07 and st["tex"] < 66 and .015 < st["busy"] < .82 and not -.5 < st["ncc"] < .35
def tidy(img, good, pr, L, z0, z1):
    """Sky, eaves and roof along the top edge, and the neighbour or background along the corners, do not belong to the wall: large areas there that differ from the wall colour are dropped (and then filled)."""
    h, w = good.shape; top = np.interp((np.arange(w)+.5)/w*L, [s for s, _ in pr], [z for _, z in pr]); r0 = ((z1 - top)/(z1-z0)*h).clip(0, h-1); yy = np.arange(h)[:, None]; inside = yy >= r0[None]; low = min(z for _, z in pr); body = good & inside & (yy > (z1 - low + .7)/(z1-z0)*h)
    good = good & inside
    if body.sum() < 400: return good, 0., 0.
    l = img.mean(-1); x = img[body]; lx = x.mean(1); wall = np.median(x[lx >= np.percentile(lx, 45)], 0); wl = wall.mean(); b = cv2.GaussianBlur(img.astype(np.float32), (0, 0), 3); bl = b.mean(-1); ch = np.abs(b/np.maximum(bl, 8)[..., None] - wall/max(wl, 8)).max(-1); dark = bl < wl*.72; odds = ((bl > wl*1.17 + 4) | (ch > .10)) & ~dark, dark
    near_top = yy < (z1 - low + .45)/(z1-z0)*h; e = int(.45/RES); side = np.zeros((h, w), bool); side[:, :e] = side[:, -e:] = True; out = np.zeros((h, w), bool)
    for zone, seed in ((near_top & inside, yy < r0[None] + 3), (side & inside, np.isin(np.arange(w), [0, 1, w-2, w-1])[None].repeat(h, 0))):
        for odd in odds: n, lb = cv2.connectedComponents((odd & zone).astype(np.uint8)); ids = np.unique(lb[seed & (lb > 0)]); out |= np.isin(lb, ids) & (lb > 0)
    yb = min(h-1, int((z1 - low + .45)/(z1-z0)*h) - 3); cut = float(out[max(yb, 0), e:-e].mean()) if w > 2*e + 4 and yb > 0 and top.max() - low > 1.2 else 0.; good = good & (cv2.dilate(out.astype(np.uint8), np.ones((5, 5), np.uint8)) == 0)
    return good, cut, float(good.sum() / max(inside.sum(), 1))      # cut: share of the width where the photo shows something else right down to below the modelled eave, so photo and house do not match
def fill(img, good):
    """Hidden parts get the wall colour seen elsewhere at the same height: plain, but never a smear."""
    h, w = good.shape; med = np.full((h, 3), np.nan)
    for y in range(h):
        g = good[max(0, y-3):y+4]
        if g.sum() > .15*w*7: x = img[max(0, y-3):y+4][g]; l = x.mean(1); med[y] = np.median(x[l >= np.percentile(l, 40)], 0)
    ok = ~np.isnan(med[:, 0])
    if not ok.any(): return pushpull(img, good)
    row = np.stack([np.interp(np.arange(h), np.flatnonzero(ok), med[ok, k]) for k in range(3)], 1); row = cv2.GaussianBlur(row.astype(np.float32).reshape(h, 1, 3), (1, 15), 4).reshape(h, 3)
    x = img[good]; l = x.mean(1); wall = np.median(x[l >= np.percentile(l, 45)], 0); row *= np.maximum(1, .62*wall.mean()/np.maximum(row.mean(1), 1))[:, None]      # a row that was seen only through dark windows is no wall colour
    near = (good & (np.abs(img.mean(-1)/np.maximum(row.mean(1), 1)[:, None] - 1) < .22)).astype(np.float32); s1 = 1.2/RES; q4 = lambda z: cv2.resize(z, (max(2, w//4), max(2, h//4)), interpolation=cv2.INTER_AREA); nb = cv2.GaussianBlur(q4(near), (0, 0), s1/4); rel = cv2.GaussianBlur(q4(near*img.mean(-1).astype(np.float32)/np.maximum(row.mean(1), 1)[:, None].astype(np.float32)), (0, 0), s1/4); gain = cv2.resize((rel + .02)/(nb + .02), (w, h), interpolation=cv2.INTER_LINEAR)      # follow the light on the wall around the hole
    al = np.clip(cv2.distanceTransform(cv2.erode(good.astype(np.uint8), np.ones((3, 3), np.uint8)), cv2.DIST_L2, 5) / 9, 0, 1)[..., None]; base = row.reshape(h, 1, 3)*gain[..., None]; return img*al + base*(1-al)
def pushpull(img, good):
    """Fill unseen texels from their surroundings."""
    a, m = [img * good[..., None]], [good.astype(np.float32)]
    while min(a[-1].shape[:2]) > 2: a.append(cv2.resize(a[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)); m.append(cv2.resize(m[-1], (a[-1].shape[1], a[-1].shape[0]), interpolation=cv2.INTER_AREA))
    c = a[-1] / np.maximum(m[-1], 1e-4)[..., None]
    for k in range(len(a)-2, -1, -1):
        up = cv2.resize(c, (a[k].shape[1], a[k].shape[0]), interpolation=cv2.INTER_LINEAR); w = np.clip(m[k], 0, 1)[..., None]; c = np.where(w > 1e-4, a[k]/np.maximum(m[k], 1e-4)[..., None], 0)*w + up*(1-w)
    return c
def sharp(c): return c + (c - cv2.GaussianBlur(c.astype(np.float32), (0, 0), 1.3))*.55
PAL = [((226,226,220), .50), ((205,204,196), .08), ((214,190,120), .09), ((190,160,95), .04), ((128,45,36), .09), ((92,66,48), .07), ((62,60,58), .06), ((120,132,136), .05), ((98,112,92), .02)]
# mountain cabins, colours read off the panoramas along Fv60 at Strandafjellet: dark stained timber, many turf roofs
CAB = [((74,54,40), .34), ((52,42,36), .26), ((104,74,50), .18), ((66,64,62), .10), ((124,46,36), .08), ((150,118,82), .04)]
def pick(r, pal):
    for c, w in pal:
        r -= w
        if r <= 0: return c
    return pal[0][0]
TREE = None
def neighbours(k, poly):
    global TREE
    from shapely import STRtree
    if TREE is None: TREE = STRtree([b[2] for b in BL])
    g = [BL[i][2].simplify(.12).buffer(.02, join_style=2) for i in TREE.query(poly.buffer(1.0)) if i != k]; return unary_union(g) if g else Polygon()
def job(k):
    oid, tg, poly = BL[k]; ty = tg.get("building", "yes"); poly = poly if poly.exterior.is_ccw else Polygon(list(poly.exterior.coords)[::-1]); poly = Polygon(poly.simplify(.12).exterior.coords); poly = poly if poly.exterior.is_ccw else Polygon(list(poly.exterior.coords)[::-1])
    cen = poly.centroid; near = np.hypot(*(XY - [cen.x, cen.y]).T).min() < 60; parts = plan(poly, ty); parts = [(q, dict(f, planes=[list(p) for p in f["planes"]])) for q, f in parts]; nb = neighbours(k, poly)
    if not parts: return None
    walls, roofs, imgs, why = [], [], [], collections.Counter(); ring = np.array(poly.exterior.coords); g = sample(DTM(), ring[:, 0], ring[:, 1]); gmin = float(g.min()); cols = []
    for pi, (q, f) in enumerate(parts):
        zc = [zmin(f["planes"], x, y) for x, y in q.exterior.coords]
        if max(math.hypot(P_[0], P_[1]) for P_ in f["planes"]) > 1.35:      # steeper than 53 degrees: a bad fit (trees over the roof), use the median measured height
            x0, y0, x1, y1 = q.bounds; gx, gy = np.meshgrid(np.linspace(x0, x1, 12), np.linspace(y0, y1, 12)); m_ = in_building(gx, gy) > 0; zz_ = sample(DOM(), gx, gy); f["planes"] = [[0, 0, float(np.clip(np.median(zz_[m_]) if m_.any() else gmin+3, gmin+2.4, gmin+3.2+math.sqrt(q.area)*.5))]]; f["type"] = "flat"; f["steep"] = True; zc = [f["planes"][0][2]]*len(zc)
        if max(zc) - gmin < 1.9: # collapsed or changed since the survey: keep a plausible low volume, flagged
            f["planes"] = [[0, 0, gmin + 2.4]]; f["type"] = "flat"; f["low"] = True
        if f["type"] != "flat":      # eaves must clear the ground: keep the measured ridge, ease the pitch (image matching drags eaves down towards the ground)
            x0, y0, x1, y1 = q.bounds; pts_ = [(x, y) for x in np.linspace(x0, x1, 14) for y in np.linspace(y0, y1, 14) if q.contains(Point(x, y))]; ex = np.array(q.exterior.coords); ex = np.concatenate([ex, (ex[:-1]+ex[1:])/2]); ze = np.array([zmin(f["planes"], *e) for e in ex]); top = max([zmin(f["planes"], *e) for e in pts_] + [float(ze.max())])
            need = np.maximum(sample(DTM(), ex[:, 0], ex[:, 1]) + (2.0 if poly.area < 60 else 2.25), gmin + 2.1); need = np.minimum(need, top - .15); v = ze < need - .02
            if v.any(): s_ = float(np.clip(((top-need[v])/np.maximum(top-ze[v], 1e-3)).min(), .12, 1)); f["planes"] = [[A*s_, B*s_, top - s_*(top-C)] for A, B, C in f["planes"]]; f["eased"] = True
    faces, cores = envelope(parts, poly, .28 if poly.area < 45 else .42, nb); roofs = [dict(p=[list(map(float, c)) for c in list((x if x.exterior.is_ccw else Polygon(list(x.exterior.coords)[::-1])).exterior.coords)[:-1]], pl=pl, t=t, k=kk) for x, pl, t, kk in faces]
    for a, b in zip(ring[:-1], ring[1:]):
        L = float(np.hypot(*(b-a)))
        if L < .05: continue
        d = (b-a)/L; nn = np.array([d[1], -d[0]]); m = (a+b)/2; pr = wall_top(a, b, faces)
        if pr is None: continue
        ns = max(2, int(math.ceil(L/.5))+1); ss = np.linspace(0, L, ns); gp = sample(DTM(), a[0]+d[0]*ss + nn[0]*.35, a[1]+d[1]*ss + nn[1]*.35); gs = np.minimum(gp, sample(DTM(), a[0]+d[0]*ss, a[1]+d[1]*ss)); free = float(np.mean([not nb.contains(Point(*(a + d*L*u + nn*.35))) for u in (.1, .3, .5, .7, .9)])) if not nb.is_empty else 1.
        w = dict(a=a.tolist(), b=b.tolist(), L=L, g=float(gs.min()), gm=float(gs.mean()), gp=gp.tolist(), pr=pr, outer=free > .5, flat=all(f["type"] == "flat" for _, f in parts), photo=None)
        if near and free > .7 and L > 2.4 and max(z for _, z in pr) - w["g"] > 1.5:
            z0, z1 = w["g"] - .15, max(z for _, z in pr) + .05; R, no = bake(a, d, nn, L, z0, z1, k)
            if R is None: why[no] += 1
            else:
                img, good, st = R; w["st"] = st; good2, cut, cov2 = tidy(img, good, pr, L, z0, z1); st.update(cut=round(cut, 2), cov2=round(cov2, 2)); ok = wall_ok(st) and cut < .3 and cov2 > .74; why["photo" if ok else "rejected"] += 1
                if good.sum() > 200 and st["leaf"] < .3 and st["sky"] < .2: x = img[good]; l = x.mean(1); cols.append((good.sum() * (4 if ok else 1), np.median(x[l >= np.percentile(l, 45)], 0)[::-1]))
                if ok: imgs.append(cv2.imencode(".png", sharp(fill(img, good2)).clip(0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()); w["photo"] = len(imgs)-1; w["z"] = (z0, z1); w["cov"] = st["cov"]
        walls.append(w)
    step = [dict(a=a, b=b, q=q) for a, b, q in steps(faces, cores, poly)]
    cab = AREA == "fjell" and ty in ("cabin", "yes", "house", "hut", "detached", "bungalow", "residential") and poly.area < 420
    if cols: n = sum(c[0] for c in cols); col = sum(c[0]*c[1] for c in cols)/n; src = "photo" if any(w["photo"] is not None for w in walls) else "colour"
    else:
        r = h01(oid, "c"); src = "estimated"
        col = pick(r, [((130,46,37), .6), ((200,198,190), .25), ((95,80,66), .15)]) if ty in ("barn", "farm_auxiliary", "boathouse") else pick(r, [((205,205,200), .5), ((120,124,126), .3), ((70,72,74), .2)]) if ty in ("industrial", "warehouse") else pick(r, CAB if cab else PAL)
    big = poly.area > 420 or ty in ("industrial", "warehouse", "retail", "commercial", "school"); rr = h01(oid, "r")
    rk = 3 if all(p[1]["type"] == "flat" for p in parts) else (4 if rr < .58 else 1 if rr < .74 else 0) if cab else 2 if ty in ("barn", "farm_auxiliary", "industrial", "warehouse") or (ty in ("garage", "garages", "shed") and rr < .35) else 1 if rr > .84 else 0
    rc = {0: pick(h01(oid, "q"), [((62,62,64), .48), ((84,82,80), .22), ((112,66,50), .18), ((78,54,44), .12)]), 1: (98,102,104), 2: pick(h01(oid, "q"), [((118,122,124), .5), ((96,52,42), .25), ((70,74,76), .25)]), 3: (92,92,92), 4: (92,98,52)}[rk]
    return dict(id=oid, ty=ty, name=tg.get("name"), lv=tg.get("building:levels"), src=src, col=[float(x) for x in col], roof=[rk, *rc], big=bool(big), area=poly.area, walls=walls, steps=step, roofs=roofs, why=dict(why), g=gmin, c=[cen.x, cen.y], err=max(p[1]["err"] for p in parts), low=any(p[1].get("low") for p in parts), eased=any(p[1].get("eased") for p in parts)), imgs
BL = buildings()
if __name__ == "__main__":
    t = time.time(); order = sorted(range(len(BL)), key=lambda k: (int(BL[k][2].centroid.x // 45), int(BL[k][2].centroid.y // 45)))
    R = []; W_ = collections.Counter(); cnt = collections.Counter(); sh = dict(x=0, y=0, h=0, page=0); page = [np.zeros((PAGE, PAGE, 3), np.uint8)]; I = []
    with Pool(7) as pool:
        decode_all(pool)      # already done by build_ground.py in the village
        for r in pool.imap(job, order, chunksize=5):
            if r is None: continue
            b, im = r; W_.update(b.pop("why")); R.append(b); cnt[b["src"]] += 1; I += [(b, w, im[w["photo"]]) for w in b["walls"] if w["photo"] is not None]
    print(dict(cnt), dict(W_), "photo walls", len(I), f"{time.time()-t:.0f}s", flush=True)
    dec = lambda x: cv2.imdecode(np.frombuffer(x, np.uint8), 1); blocks = collections.defaultdict(list)
    for q in I: blocks[(int(q[0]["c"][0] // 180), int(q[0]["c"][1] // 180))].append(q)
    for key in sorted(blocks):      # shelf packing, spatially coherent pages
        for b, w, x in sorted(blocks[key], key=lambda q: -(q[1]["z"][1] - q[1]["z"][0])):
            a = dec(x); hh, ww = a.shape[:2]; k = min(1, (PAGE-2*PAD-2)/ww, (PAGE-2*PAD-2)/hh)
            if k < 1: a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); hh, ww = a.shape[:2]
            a = cv2.copyMakeBorder(a, PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE); H2, W2 = a.shape[:2]
            if sh["x"] + W2 > PAGE: sh.update(x=0, y=sh["y"] + sh["h"], h=0)
            if sh["y"] + H2 > PAGE: page.append(np.zeros((PAGE, PAGE, 3), np.uint8)); sh.update(x=0, y=0, h=0, page=sh["page"]+1)
            page[-1][sh["y"]:sh["y"]+H2, sh["x"]:sh["x"]+W2] = a; w["uv"] = [sh["page"], (sh["x"]+PAD)/PAGE, (sh["y"]+PAD)/PAGE, ww/PAGE, hh/PAGE]; sh["x"] += W2; sh["h"] = max(sh["h"], H2)
    o = FAC; o.mkdir(parents=True, exist_ok=True)
    for f in o.glob("page_*.webp"): f.unlink()
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex: list(ex.map(lambda kv: cv2.imencode(".webp", kv[1], [cv2.IMWRITE_WEBP_QUALITY, 88])[1].tofile(o / f"page_{kv[0]}.webp"), enumerate(page)))
    for b in R:
        for w in b["walls"]: w.pop("photo", None)
    rd = lambda v: round(v, 3) if isinstance(v, float) else [rd(x) for x in v] if isinstance(v, (list, tuple)) else {k: [round(float(c), 8) for c in x] if k == "pl" else rd(x) for k, x in v.items()} if isinstance(v, dict) else v      # roof planes keep their precision: slope x coordinate, so 3 decimals would tear roofs apart far from the origin
    (DER / "buildings.json").write_text(json.dumps(rd(R))); print(len(R), "buildings", len(page), "pages", f"{time.time()-t:.0f}s")
