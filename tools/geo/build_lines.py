"""Yellow centre lines, white edge lines and zebra crossings, each as one clean marking per road. The street photos show where the paint is, but each photo is some cm off, so the baked paint jumps sideways.
Here the paint is measured along the road axis, a smooth line is fitted, the jumpy paint is removed from the ground photos and clean dashes are painted in.
Position and pattern: measured where photos see the road; elsewhere the line follows the road axis (estimated). White edge lines are followed on both sides in the same way; zebra crossings are redrawn as straight stripes at the measured place. Dash lengths follow the Norwegian standard (N302: 3 m + 9 m, warning line 9 m + 3 m).
Originals of changed tiles are kept in data/derived/ground_unpainted, so the script can be run again."""
from config import *; import json, math, cv2, numpy as np, time, shutil
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import gaussian_filter1d
O = GROUND; RAWT = DER / "ground_unpainted"; RAWT.mkdir(parents=True, exist_ok=True); d = json.loads((O/"index.json").read_text()); T, N = d["tile"], d["px"]; W = .10
rd = lambda f: cv2.imdecode(np.fromfile(f, np.uint8), -1)
def src(f):
    r = RAWT / f.name
    k = RAWT / (f.name + ".done")      # written after the last repaint: a newer tile means the photos were baked again
    if not r.exists() or not k.exists() or f.stat().st_mtime > k.stat().st_mtime + 2: shutil.copy2(f, r)
    return r
def yellow(im, k=1.):
    b, g, r = [im[..., i].astype(np.int32) for i in range(3)]; return (r > b*1.35 + 10*k) & (g > b*1.08) & (r > g*1.06) & (r > 80) & (im[..., 3] > 60)
def whitepaint(im):
    """Thin white paint: brighter than what is left when everything narrower than 0.35 m is taken away, and without colour (kerbstones are browner and duller)."""
    c = cv2.resize(im, (N//2, N//2), interpolation=cv2.INTER_AREA); l = c[..., :3].mean(-1).astype(np.float32); op = cv2.morphologyEx(l, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))); b, r = c[..., 0].astype(np.int32), c[..., 2].astype(np.int32)
    return (l - op > np.maximum(22, op*.2)) & (l > 128) & (r - b < 13) & (b - r < 15) & (c[..., 3] > 60)
def chains():
    R = [r for r in json.loads((OUT/"roads.json").read_text()) if r["hw"] in ("primary", "secondary") and r["w"] >= 5.8 and max(abs(r["p"][0][0]), abs(r["p"][0][1])) < 4000]; L = [dict(p=[tuple(q) for q in r["p"]], w=r["w"]) for r in R if len(r["p"]) > 1]; joined = True
    def ang(a, b): return math.atan2(b[1]-a[1], b[0]-a[0])
    while joined:
        joined = False; best = None
        for i in range(len(L)):
            for j in range(len(L)):
                if i == j: continue
                for P, Q in ((L[i]["p"], L[j]["p"]), (L[i]["p"], L[j]["p"][::-1]), (L[i]["p"][::-1], L[j]["p"])):
                    if math.dist(P[-1], Q[0]) > .6: continue
                    t = abs((ang(Q[0], Q[1]) - ang(P[-2], P[-1]) + math.pi) % (2*math.pi) - math.pi)
                    if t < .6 and (best is None or t < best[0]): best = (t, i, j, P + Q[1:])
        if best: _, i, j, p = best; w = max(L[i]["w"], L[j]["w"]); L = [l for k, l in enumerate(L) if k not in (i, j)] + [dict(p=p, w=w)]; joined = True
    return L
def resample(p, h=1.):
    p = np.array(p, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; n = max(2, int(s[-1]/h)+1); t = np.linspace(0, s[-1], n); q = np.stack([np.interp(t, s, p[:, k]) for k in (0, 1)], 1)
    if n > 12: e = q[[0, -1]].copy(); q = gaussian_filter1d(q, 5/h, axis=0, mode="nearest"); q[0], q[-1] = e
    return q
SM = {}; Q = 8      # small copies to look for zebra crossings
def scan(ij):
    i, j = ij; im = rd(src(O/f"g_{i}_{j}.webp")); SM[(i, j)] = cv2.resize(im, (N//Q, N//Q), interpolation=cv2.INTER_AREA); y, x = np.nonzero(cv2.morphologyEx(yellow(im).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))); return np.c_[j*T + (x+.5)*T/N, (i+1)*T - (y+.5)*T/N], im[y, x, :3], wpts(im, i, j)
GRN = {}
def verge(X):
    """True where the photographed ground (paint and rails removed) is green."""
    out = np.zeros(len(X), bool); ti, tj = np.floor(X[:, 1]/T).astype(int), np.floor(X[:, 0]/T).astype(int)
    for k in set(zip(ti.tolist(), tj.tolist())):
        g = GRN.get(k)
        if g is None: continue
        w = (ti == k[0]) & (tj == k[1]); q = len(g); out[w] = g[(((k[0]+1)*T-X[w, 1])*q/T).astype(int).clip(0, q-1), ((X[w, 0]-k[1]*T)*q/T).astype(int).clip(0, q-1)]
    return out
def wpts(im, i, j):
    c = cv2.resize(im[..., :3], (N//4, N//4), interpolation=cv2.INTER_AREA); c = cv2.blur(cv2.erode(c, np.ones((4, 4), np.uint8)).astype(np.float32), (4, 4)); GRN[(i, j)] = c[..., 1] > np.maximum(c[..., 0], c[..., 2])*1.06
    y, x = np.nonzero(whitepaint(im)); return np.c_[j*T + (x+.5)*2*T/N, (i+1)*T - (y+.5)*2*T/N]
FULL = {}
def rgba(X, Y):
    """Colours of the untouched photos at given points (nearest pixel)."""
    out = np.zeros((*X.shape, 4), np.float32); ti, tj = np.floor(Y/T).astype(int), np.floor(X/T).astype(int)
    for k in set(zip(ti.ravel().tolist(), tj.ravel().tolist())):
        f = O/f"g_{k[0]}_{k[1]}.webp"
        if k not in FULL: FULL[k] = rd(src(f)) if f.exists() else None
        if FULL[k] is None: continue
        w = (ti == k[0]) & (tj == k[1]); out[w] = FULL[k][(((k[0]+1)*T-Y[w])*N/T).astype(int).clip(0, N-1), ((X[w]-k[1]*T)*N/T).astype(int).clip(0, N-1)]
    return out
def track(cnt, step=.1):
    """Follow one line through a (station x sideways bin) count table: dynamic programming, at most a slow drift per metre. Of two lines the inner one is the road marking, the outer one a rail or kerb."""
    g = np.minimum(cv2.blur(cnt.astype(np.float32), (3, 1)), 60); k = np.arange(g.shape[1]); g *= 1 - .55*k/len(k); acc = g[0].copy(); back = []; jump = 9.*np.maximum(np.abs(k[:, None]-k[None]) - .0, 0)
    for row in g[1:]: m = acc[None] - jump; b = m.argmax(1); back.append(b); acc = m[k, b] + row
    i = int(acc.argmax()); path = [i]
    for b in back[::-1]: i = int(b[i]); path.append(i)
    return np.array(path[::-1])
if __name__ == "__main__":
    t0 = time.time()
    with ThreadPoolExecutor(12) as ex: Z = list(ex.map(scan, d["tiles"]))
    Z = Z or [(np.zeros((0, 2)), np.zeros((0, 3)), np.zeros((0, 2)))]; P = np.concatenate([z[0] for z in Z]); Y = np.concatenate([z[1] for z in Z]); from scipy.spatial import cKDTree; tree = cKDTree(P); WP = np.concatenate([z[2] for z in Z]); wtree = cKDTree(WP); WL, WZ, ZB, wjump = [], [], [], []; NW = [(resample(l["l"]), "stiplet" in l["t"]) for l in json.loads((OUT/"objects.json").read_text())["lines"] if "Kantlinje" in l["t"]]; C = chains(); L = []; jump = []; have = {tuple(t) for t in d["tiles"]}; out = []; AX = [resample(c["p"]) for c in C]; stat = dict(measured=0., estimated=0.)
    NV = [resample(l["l"]) for l in json.loads((OUT/"objects.json").read_text())["lines"] if l["c"] == "Gul"]
    def seen_at(e, nn):      # does a street photo really cover this point (a tile can be partly empty)?
        i, j = math.floor(nn/T), math.floor(e/T); u = SM.get((i, j)); return u is not None and u[min(N//Q-1, int(((i+1)*T-nn)*N/Q/T)), min(N//Q-1, int((e-j*T)*N/Q/T)), 3] > 115
    XC = [p for c in json.loads((OUT/"objects.json").read_text())["crossings"] for p in resample(c, .5)]; ZL = []
    order = sorted(range(len(C)), key=lambda k: -len(AX[k])); taken = []; ycol = np.median(Y, 0)
    for k in order:
        q = AX[k]; n = len(q); t = np.gradient(q, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; m = np.c_[-t[:, 1], t[:, 0]]; h = float(np.hypot(*(q[1]-q[0]))) if n > 1 else 1; lim = min(2.4, C[k]["w"]*.3)
        occ = np.zeros((n, 4), bool); off = np.full(n, np.nan); wt = np.zeros(n)
        for i, idx in enumerate(tree.query_ball_point(q, lim + .6)):
            if len(idx) < 12: continue
            v = P[idx] - q[i]; s, o = v @ t[i], v @ m[i]; g = (np.abs(s) <= h/2) & (np.abs(o) < lim)
            if g.sum() < 25: continue
            c = np.bincount(((o[g]+3)/.1).astype(int), minlength=60); b = np.convolve(c, [1, 1, 1], "same").argmax(); near = np.abs(o[g] - ((b+.5)*.1 - 3)) < .2; off[i] = np.median(o[g][near]); wt[i] = near.sum(); occ[i] = [((s[g][near] > -h/2 + e*h/4) & (s[g][near] <= -h/2 + (e+1)*h/4)).sum() > 14 for e in range(4)]
        good = ~np.isnan(off) & (wt > 40)
        # robust smooth offset: heavy smoothing, then drop bins that disagree
        o = np.where(good, off, 0); w = good.astype(float)*np.minimum(wt, 160)
        for it in range(5):
            sm = gaussian_filter1d(o*w, 14/h, mode="nearest") / np.maximum(gaussian_filter1d(w, 14/h, mode="nearest"), 1e-6); w = good*np.minimum(wt, 160)*np.exp(-((off - sm)/(.6 if it < 2 else .3))**2) if good.any() else w; w = np.nan_to_num(w)
        sup = gaussian_filter1d(good.astype(float), 14/h, mode="constant"); dist = np.full(n, 1e9); gi = np.flatnonzero(good)
        if len(gi): dist = np.abs(np.arange(n)[:, None] - gi[None]).min(1)*h
        sm = np.where(dist < 1e8, sm, 0); near = np.interp(np.arange(n), gi, sm[gi]) if len(gi) else np.zeros(n); fade = np.clip(1 - dist/60, 0, 1); cur = near*fade; cur = gaussian_filter1d(cur, 6/h, mode="nearest"); line = q + m*cur[:, None]
        if good.sum() > 3: jump += np.abs(np.diff(off[good])).tolist()
        photo = np.array([seen_at(a, b) for a, b in line]); cover = occ.reshape(-1); cs = np.r_[0, np.cumsum(cover)]; r_ = int(24/h*4); duty = np.array([(cs[min(len(cover), (i*4+r_))] - cs[max(0, i*4-r_)]) / (min(len(cover), i*4+r_) - max(0, i*4-r_)) for i in range(n)]); r2 = int(9/h); any_ = np.array([good[max(0, i-r2):i+r2+1].any() for i in range(n)])
        kind = np.where(photo & (dist < 40), np.where(~any_, 0, np.where(duty > .84, 3, np.where(duty > .5, 2, 1))), 1); kind = np.where(photo & (dist >= 40), 0, kind)
        if len(gi) == 0 and photo.mean() > .5: kind[:] = 0
        for l2 in NV: dd, _ = cKDTree(l2).query(line); kind[(dd < 4) & ~photo] = 0      # surveyed paint exists (NVDB): the game draws that
        ends = np.minimum(np.arange(n), np.arange(n)[::-1])*h < 16
        for k2, l2 in enumerate(AX):      # a side road's line ends before the main road's lane
            if len(l2) < 3 or k2 == k: continue
            dd, ii = cKDTree(l2).query(line); t2 = np.gradient(l2, axis=0); t2 /= np.maximum(np.hypot(*t2.T), 1e-6)[:, None]; kind[(dd < max(5.5, C[k2]["w"]/2 + 2)) & (np.abs((t*t2[ii]).sum(1)) < .82) & ends & (ii > 5) & (ii < len(l2)-6)] = 0
        for k2, l2 in taken:      # two carriageways or a duplicate mapped road: one line only
            dd, _ = cKDTree(l2).query(line); kind[dd < 2.5] = 0
        zeb = np.zeros(n, bool)      # no yellow line across a zebra crossing: mapped crossings, and wide white stripes across the road in the photos
        if len(XC): zeb |= cKDTree(XC).query(line)[0] < 3.2
        ac, al_ = np.meshgrid(np.arange(-2.6, 2.61, .2), np.arange(-.5, .51, .2)); hw = (line[:, None] + m[:, None]*ac.reshape(-1)[None, :, None] + t[:, None]*al_.reshape(-1)[None, :, None]).reshape(-1, 2); ti, tj = np.floor(hw[:, 1]/T).astype(int), np.floor(hw[:, 0]/T).astype(int); rgb = np.full((len(hw), 3), np.nan)
        for key in set(zip(ti.tolist(), tj.tolist())) & SM.keys():
            s_ = (ti == key[0]) & (tj == key[1]); u = SM[key]; px_ = u[((key[0]+1)*T - hw[s_, 1]).__mul__(N/Q/T).astype(int).clip(0, N//Q-1), ((hw[s_, 0] - key[1]*T)*N/Q/T).astype(int).clip(0, N//Q-1)]; rgb[s_] = np.where(px_[:, 3:] > 120, px_[:, :3], np.nan)
        lm = rgb.mean(1).reshape(n, -1); cr = (rgb.max(1) - rgb.min(1)).reshape(n, -1); seen = np.isfinite(lm).mean(1) > .6; road_ = np.nanmedian(np.where(seen[:, None], lm, np.nan)) if seen.any() else 100.; white = np.where(seen, ((lm > max(135, road_*1.3)) & (cr < 38)).mean(1), 0); z_ = (white > .24) & (white < .8); z_ = np.convolve(z_, np.ones(3), "same") >= 2; zeb |= np.convolve(z_, np.ones(5), "same") > 0; nz = int((np.diff(np.r_[0, zeb.astype(int)]) == 1).sum()); stat["crossings"] = stat.get("crossings", 0) + nz; ZL.extend(line[np.flatnonzero(np.diff(np.r_[0, zeb.astype(int)]) == 1)].round(0).tolist()); kind[zeb] = 0
        # --- white edge lines, one per side -------------------------------------------------
        own = np.ones(n, bool)
        for k2, l2 in taken: own &= cKDTree(l2).query(line)[0] > 4.5      # a second carriageway or a doubled road
        junction = np.zeros(n, bool)      # another main road joins: its mouth has no edge line unless the photos show one
        for k2, l2 in enumerate(AX):
            if k2 != k and len(l2) > 2: junction |= cKDTree(l2).query(line)[0] < 7
        inside = np.zeros(n, bool); inside[:2] = inside[-2:] = True      # a side road's edge lines stop where the main road begins
        for k2, l2 in taken:
            dd, ii = cKDTree(l2).query(line); t2 = np.gradient(l2, axis=0); t2 /= np.maximum(np.hypot(*t2.T), 1e-6)[:, None]; inside |= (dd < max(6.5, C[k2]["w"]/2 + 2.5)) & (np.abs((t*t2[ii]).sum(1)) < .9)
        half = C[k]["w"]/2 if C[k]["w"] < 9 else 3.4; wq = wtree.query_ball_point(line, 6.2)
        for sg, rank in ((1, 0), (-1, 0)):
            nb = 44; o0 = 1.7; cnt = np.zeros((n, nb), np.int32); keep_ = [None]*n
            for i, idx in enumerate(wq):
                if len(idx) < 8: continue
                v = WP[idx] - line[i]; a_, o_ = v @ t[i], sg*(v @ m[i]); g_ = (np.abs(a_) <= h/2) & (o_ > o0) & (o_ < o0 + nb*.1 - .01)
                if g_.any(): k_ = np.flatnonzero(g_); g_[k_[verge(WP[idx][k_] - sg*m[i]*.4)]] = False      # paint has asphalt on its inner side; a rail over grass does not
                if g_.any(): cnt[i] = np.bincount(((o_[g_]-o0)/.1).astype(int), minlength=nb)[:nb]; keep_[i] = (a_[g_], o_[g_])
            off2 = np.full(n, np.nan); occ2 = np.zeros((n, 4), bool); core_, side_ = np.zeros(n), np.zeros(n)
            if (cnt.sum(1) > 6).sum() > 12:
                pt = o0 + (track(cnt) + .5)*.1
                for i in range(n):
                    if keep_[i] is None: continue
                    a_, o_ = keep_[i]; c_ = np.convolve(np.bincount(((o_-o0)/.1).astype(int), minlength=nb), [1, 1, 1], "same")*np.exp(-((np.arange(nb)*.1+.05+o0-pt[i])/.45)**2); b_ = o0 + (c_.argmax()+.5)*.1; q_ = np.abs(o_-b_) < .16
                    if q_.sum() < 9 or abs(b_-pt[i]) > .75: continue
                    core_[i], side_[i] = (np.abs(o_-b_) < .05).sum(), ((np.abs(o_-b_) > .15) & (np.abs(o_-b_) < .45)).sum(); off2[i] = np.median(o_[q_]); q_ = np.abs(o_-pt[i]) < .55; occ2[i] = [((a_[q_] > -h/2 + e*h/4) & (a_[q_] <= -h/2 + (e+1)*h/4)).sum() >= 4 for e in range(4)]
            # paint is one clean stripe; a band of pale cobbles (the gutters along the main street) or gravel is as bright beside the middle as in it
            cob = gaussian_filter1d(side_, 8.5/h, mode="nearest") > gaussian_filter1d(core_, 8.5/h, mode="nearest"); det_ = np.isfinite(off2).astype(float); cob |= gaussian_filter1d(det_*cob, 30/h, mode="nearest") > .5*np.maximum(gaussian_filter1d(det_, 30/h, mode="nearest"), 1e-6)      # a kerbstone beside the cobbles is as smooth as paint: a mostly cobbled side has no line
            stat["cobbles"] = stat.get("cobbles", 0) + float((cob & np.isfinite(off2)).sum()*h); off2[cob] = np.nan; occ2[cob] = False
            g2 = np.isfinite(off2); oz = np.nan_to_num(off2); w2 = g2.astype(float)
            for it in range(5): s2 = gaussian_filter1d(oz*w2, 12/h, mode="nearest")/np.maximum(gaussian_filter1d(w2, 12/h, mode="nearest"), 1e-6); w2 = np.nan_to_num(g2*np.exp(-((oz-s2)/(.6 if it < 2 else .35))**2))
            gi2 = np.flatnonzero(g2); d2_ = np.abs(np.arange(n)[:, None]-gi2[None]).min(1)*h if len(gi2) else np.full(n, 1e9); edge = half - .3
            nr = np.interp(np.arange(n), gi2, s2[gi2]) if len(gi2) else np.full(n, edge); cu = edge + (nr-edge)*np.clip(1 - np.maximum(d2_-6, 0)/50, 0, 1); cu = gaussian_filter1d(cu, 5/h, mode="nearest"); wl = line + m*(sg*cu)[:, None]
            if g2.sum() > 3: wjump += np.abs(np.diff(off2[g2])).tolist()
            cs2 = np.r_[0, np.cumsum(occ2.reshape(-1))]; R9 = int(10/h*4); du = np.array([(cs2[min(4*n, i*4+R9)]-cs2[max(0, i*4-R9)])/(min(4*n, i*4+R9)-max(0, i*4-R9)) for i in range(n)]); R4 = int(3.5/h); an = np.array([g2[max(0, i-R4):i+R4+1].any() for i in range(n)])
            k3 = np.where(photo, np.where(an & (du > .14), np.where(du > .66, 3, 2), 0), 2 if C[k]["w"] < 9 else 3)
            oc_ = occ2.reshape(-1).astype(float); H8 = int(9/h)
            for i in np.flatnonzero(k3 == 2):      # dashed only where the paint comes in short pieces (short pieces, about as much gap as paint); otherwise the line is solid and worn
                if not photo[i]: continue
                a, b = max(0, i-H8)*4, min(n, i+H8)*4; w = oc_[a:b]
                e2 = np.flatnonzero(np.diff(np.r_[0, w, 0])); runs = (e2[1::2]-e2[::2])*h/4
                if len(runs) and (np.average(runs, weights=runs) > 2.6 or du[i] > .6): k3[i] = 3
            k3[~own] = 0; k3[junction & ~photo] = 0; k3[zeb | inside] = 0
            for l2, dash in NW:
                dd, _ = cKDTree(l2).query(line); f_ = (dd < 4) & ~photo & (k3 > 0); k3[f_] = 2 if dash else 3
            i = 0
            while i < n:
                if k3[i] == 0: i += 1; continue
                e = i
                while e < n and k3[e] != 0: e += 1
                a = i
                M2 = []
                for b in range(i+1, e+1):
                    if b == e or k3[b] != k3[a]: M2.append([a, b, int(k3[a])]); a = b
                M3 = []
                for p_ in M2:
                    if M3 and ((p_[1]-p_[0])*h < 14 or M3[-1][2] == p_[2]): M3[-1][1] = p_[1]
                    else: M3.append(p_)
                for a, b, kd in M3:
                    if (b-a)*h < 4: continue
                    oc = occ2[a:b].reshape(-1).astype(float); st = np.arange(len(oc))*h/4 + h/8; on, gap, ph = 1000, 0, 0.
                    if kd == 2:      # dash length: the pattern that explains the photographed dashes best
                        on, gap = 1., 1.
                        if oc.sum() > 6: sc = [(float((oc*np.where(((st-f) % (2*q_)) < q_, 1, -1)).sum()), q_, f) for q_ in (1., 1.5) for f in np.arange(0, 2*q_, .25)]; _, on, ph = max(sc); gap = on
                    es = float((~photo[a:b]).mean()); WL.append(dict(l=wl[a:min(b+1, n)].round(3).tolist(), on=on, gap=gap, ph=float(ph), est=round(es, 2), c="w")); stat["wm"] = stat.get("wm", 0) + (b-a)*h*(1-es); stat["we"] = stat.get("we", 0) + (b-a)*h*es
                i = e
            ok_ = photo & (d2_ < 5) & own & ~zeb; WZ.append((line + m*sg*.75, wl + m*sg*.95, ok_))
        # --- zebra crossings: straight stripes at the measured place ------------------------
        e_ = np.flatnonzero(np.diff(np.r_[0, zeb.astype(int), 0]))
        for a, b in zip(e_[::2], e_[1::2]):
            i = (a+b)//2; i = min(max(i, 1), n-2)
            if not photo[i] or not own[i]: continue
            c0 = line[i]; tt, mm = t[i], m[i]; ss_, oo = np.arange(-6, 6, .05), np.arange(-6.5, 6.5, .05); G = c0[None, None] + tt*ss_[None, :, None] + mm*oo[:, None, None]; q4 = rgba(G[..., 0], G[..., 1]); lu = q4[..., :3].mean(-1); see = q4[..., 3] > 90
            if see.mean() < .4: continue
            base_ = np.median(lu[see]); wh = see & (lu > max(140, base_*1.28)) & (np.ptp(q4[..., :3], axis=-1) < 40); wh = cv2.morphologyEx(wh.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 15), np.uint8))
            pr_s = wh.sum(0)*.05; col_ = np.flatnonzero(pr_s > 1.3)
            if len(col_) < 25: continue
            g_ = np.split(col_, np.flatnonzero(np.diff(col_) > 12)+1); g_ = max(g_, key=len); a0, a1 = ss_[g_[0]], ss_[g_[-1]]
            if not 1.6 < a1-a0 < 6.5: continue
            pr_o = wh[:, g_[0]:g_[-1]+1].mean(1); best = max(((float((pr_o*np.where(((oo-f) % per) < per/2, 1, -1)).sum()), per, f) for per in (.95, 1., 1.05) for f in np.arange(0, per, .05)), key=lambda z: z[0]); _, per, f = best; J = np.arange(math.floor(-6.5/per)-1, math.ceil(6.5/per)+1); st_ = [f+j*per for j in J]; hit = [pr_o[(oo > x) & (oo < x+per/2)].mean() if ((oo > x) & (oo < x+per/2)).any() else 0 for x in st_]; yes = [j for j, v in enumerate(hit) if v > .38]
            if len(yes) < 4: continue
            wid = [np.ptp(ss_[np.flatnonzero(wh[int((x+6.5+per/4)/.05)])]) for x in (st_[j] for j in yes) if wh[int(np.clip((x+6.5+per/4)/.05, 0, len(oo)-1))].any()]; L_ = float(np.clip(np.median(wid), 2, 4.5)) if wid else a1-a0; L_ = min(L_, a1-a0+.2); mid_ = (a0+a1)/2
            if any(np.hypot(*(np.array(z["c"])-c0)) < 5 for z in ZB): continue
            box = lambda x0, x1, y0, y1: [(c0 + tt*u + mm*v).round(3).tolist() for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; ZB.append(dict(c=c0.tolist(), q=[box(mid_-L_/2, mid_+L_/2, st_[j], st_[j]+per/2) for j in range(yes[0], yes[-1]+1)], z=box(a0-.55, a1+.55, st_[yes[0]]-1.5, st_[yes[-1]]+per/2+1.5)))
        i = 0
        while i < n:
            if kind[i] == 0: i += 1; continue
            e = i
            while e < n and kind[e] != 0: e += 1
            if (e-i)*h > 6:
                seg = line[i:e]; kk = kind[i:e]; kd = int(np.bincount(kk).argmax()); u = np.arange(len(kk))      # one pattern per stretch unless it really changes for more than 40 m
                parts = []; a = 0
                for b in range(1, len(kk)+1):
                    if b == len(kk) or kk[b] != kk[a]: parts.append([a, b, int(kk[a])]); a = b
                M = []
                for p in parts:
                    if M and ((p[1]-p[0])*h < 40 or M[-1][2] == p[2]): M[-1][1] = p[1]
                    else: M.append(p)
                for a, b, kd in M:
                    on, gap = {1: (3, 9), 2: (9, 3), 3: (1e6, 0)}[kd]; Lm = (b-a)*h; oc = occ[i+a:i+b].reshape(-1).astype(float); st = np.arange(len(oc))*h/4; ph = max(np.arange(0, 12, .25), key=lambda f: float((oc*(((st - f) % 12) < on)).sum())) if kd < 3 and oc.any() else 0.; est = float((~photo[i+a:i+b]).mean()); ms = Lm*(1-est); stat["measured"] += ms; stat["estimated"] += Lm - ms
                    out.append(dict(l=seg[a:min(b+1, len(seg))].round(3).tolist(), on=on if on < 1e5 else 1000, gap=gap, ph=float(ph), est=round(est, 2)))
            i = e
        taken.append((k, q))
    def dashes(r):
        l = np.array(r["l"]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; at = lambda x: np.stack([np.interp(x, s, l[:, k]) for k in (0, 1)], -1); a = r["ph"] - 12 if r["gap"] else 0
        while a < s[-1]:
            b = min(a + r["on"], s[-1]); a0 = max(a, 0)
            if b - a0 > .4: yield at(np.linspace(a0, b, max(2, int((b-a0)/.5)+1)))
            a += r["on"] + r["gap"] if r["gap"] else 1e9
    def wdash(r):
        l = np.array(r["l"]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; at = lambda x: np.stack([np.interp(x, s, l[:, k]) for k in (0, 1)], -1); a = r["ph"] - (r["on"]+r["gap"]) if r["gap"] else 0
        while a < s[-1]:
            b = min(a + r["on"], s[-1]); a0 = max(a, 0)
            if b - a0 > .3: yield at(np.linspace(a0, b, max(2, int((b-a0)/.5)+1)))
            a += r["on"] + r["gap"] if r["gap"] else 1e9
    DW = [q for r in WL for q in wdash(r)]; bw = [(*q.min(0), *q.max(0)) for q in DW]; seg_ = []
    for wi, wl, ok_ in WZ:      # the strip (lane and edge) where old line-shaped paint is taken away
        e_ = np.flatnonzero(np.diff(np.r_[0, ok_.astype(int), 0])); seg_ += [np.r_[wi[u:min(u+9, b)], wl[u:min(u+9, b)][::-1]] for a, b in zip(e_[::2], e_[1::2]) if b-a > 1 for u in range(a, b-1, 8)]
    D = [q for r in out for q in dashes(r)]; bx = [(*q.min(0), *q.max(0)) for q in D]; allq = [np.array(c) for c in AX]; road = [(c, C[k]["w"]) for k, c in enumerate(AX)]; rng = np.random.default_rng(5)
    CL = {}; rng2 = lambda f: np.random.default_rng(__import__("zlib").crc32(f.name.encode()))
    def paint(f, x0, n1, s, k):
        r = rd(src(f)); im = r.copy(); H, Wd = im.shape[:2]; px = lambda p: np.round((np.asarray(p)*[1, -1] + [-x0, n1])*s*16).astype(np.int32); x1, n0 = x0 + Wd/s, n1 - H/s; z = np.zeros((H, Wd), np.uint8)
        for c, w in road:
            if c[:, 0].max() > x0-3 and c[:, 0].min() < x1+3 and c[:, 1].max() > n0-3 and c[:, 1].min() < n1+3: cv2.polylines(z, [px(c)], False, 255, max(1, int(min(4.8, w*.6)*s)), cv2.LINE_8, 4)
        if not z.any(): return 0      # no main road here
        zo = cv2.dilate(z[::4, ::4], np.ones((int(6*s/4) | 1,)*2, np.uint8)) if k else z; zo = cv2.resize(zo, (Wd, H), interpolation=cv2.INTER_NEAREST)      # wider zone: paint round traffic islands, only on grey surroundings so grass and flowers stay
        m = ((yellow(r, .3) if k else yellow(r, .5)) & (z > 0)).astype(np.uint8)
        if k: m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        else: m = cv2.dilate(m, np.ones((3, 3), np.uint8))
        if k:
            f3 = r[..., :3].astype(np.float32)      # paint is clearly redder than dry grass
            bl = cv2.GaussianBlur(cv2.resize(f3, (Wd//4, H//4), interpolation=cv2.INTER_AREA), (0, 0), 9); grey = cv2.resize(((bl.max(-1) - bl.min(-1)) / np.maximum(bl.mean(-1), 8) < .17).astype(np.uint8), (Wd, H), interpolation=cv2.INTER_NEAREST) > 0
            m2 = (yellow(r) & (f3[..., 2] > f3[..., 0]*1.6) & (f3[..., 2] > f3[..., 1]*1.09) & grey & (zo > 0)).astype(np.uint8); m2 = cv2.morphologyEx(m2, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m |= cv2.dilate(m2, np.ones((9, 9), np.uint8))
        hitb = lambda q, e=2: q[:, 0].max() > x0-e and q[:, 0].min() < x1+e and q[:, 1].max() > n0-e and q[:, 1].min() < n1+e
        zw = np.zeros((H, Wd), np.uint8)
        for q in seg_:
            if hitb(q): cv2.fillPoly(zw, [px(q)], 255, cv2.LINE_8, 4)
        if k:
            if zw.any():
                w_ = whitepaint(r).astype(np.uint8); nc, lb, st, _ = cv2.connectedComponentsWithStats(w_, connectivity=8); ok2 = np.zeros(nc, np.uint8)
                for q in range(1, nc):      # line-shaped pieces only: give-way triangles and hump squares stay
                    if st[q, 4] < 5: ok2[q] = 1; continue
                    yy, xx = np.nonzero(lb[st[q, 1]:st[q, 1]+st[q, 3], st[q, 0]:st[q, 0]+st[q, 2]] == q); (_, (a_, b_), _) = cv2.minAreaRect(np.c_[xx, yy].astype(np.float32)); ok2[q] = max(a_, b_)+1 > 3.2*(min(a_, b_)+1) and min(a_, b_) < 9
                w_ = cv2.resize(ok2[lb], (Wd, H), interpolation=cv2.INTER_NEAREST); l_ = r[..., :3].mean(-1).astype(np.float32); w_ = cv2.dilate(w_, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))); m |= w_ & (zw > 0)
            zz = np.zeros((H, Wd), np.uint8); [cv2.fillPoly(zz, [px(np.array(z_["z"]))], 1, cv2.LINE_8, 4) for z_ in ZB if hitb(np.array(z_["z"]))]
            if zz.any():
                l_ = r[..., :3].mean(-1); b_ = np.percentile(l_[zz > 0], 35); m |= cv2.dilate(((zz > 0) & (l_ > max(120, b_*1.16)) & (np.ptp(r[..., :3].astype(np.int32), axis=-1) < 46)).astype(np.uint8), np.ones((9, 9), np.uint8))
        else:
            l_ = r[..., :3].mean(-1).astype(np.float32); m |= ((l_ - cv2.medianBlur(r[..., :3].mean(-1).astype(np.uint8), 7) > 14) & (cv2.dilate(zw, np.ones((3, 3), np.uint8)) > 0)).astype(np.uint8)
        c = r[..., :3]
        if m.any():
            c = cv2.inpaint(c, m, 5 if k else 2, cv2.INPAINT_TELEA)
            # grain: grey asphalt structure from the cleaned picture, never from yellow paint
            if k: g = c.astype(np.float32); src_ = np.roll(g.mean(-1), (37, 53), (0, 1)); grain = (src_ - cv2.GaussianBlur(src_, (0, 0), 4))[..., None]; am = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)[..., None]; c = (g + np.clip(grain, -14, 14)*am*.8).clip(0, 255).astype(np.uint8)
        if k:      # faint yellow left round the old paint: take the colour of the asphalt, keep the structure
            c = c.astype(np.float32); lu = np.maximum(c.mean(-1), 4); ex = (c[..., 2] - c[..., 0]) / lu; rz = (z > 0) & grey
            if rz.sum() > 500:
                b0 = float(np.median(ex[rz])); w_ = cv2.GaussianBlur((np.clip((cv2.GaussianBlur(ex, (0, 0), 1.5) - b0 - .07) / .08, 0, 1) * (grey & (cv2.dilate(m, np.ones((41, 41), np.uint8)) > 0))).astype(np.float32), (0, 0), 1.5); tone = np.median((c / lu[..., None])[rz], 0); c = c*(1 - w_[..., None]) + tone*lu[..., None]*w_[..., None]
            c = c.clip(0, 255).astype(np.uint8); CL[(round(n1/T)-1, round(x0/T))] = np.dstack([cv2.resize(c, (64, 64), interpolation=cv2.INTER_AREA), cv2.resize(cv2.erode(im[..., 3], np.ones((25, 25), np.uint8)), (64, 64), interpolation=cv2.INTER_AREA)])
        else:      # the coarse picture shows through where a tile is partly transparent: give its roads the cleaned colours
            c = c.copy(); ys, xs = np.nonzero(cv2.dilate(z, np.ones((9, 9), np.uint8))); Ex, Ny = x0 + (xs+.5)/s, n1 - (ys+.5)/s; ti, tj = np.floor(Ny/T).astype(int), np.floor(Ex/T).astype(int); thin = np.zeros((H, Wd), bool)
            for key in set(zip(ti.tolist(), tj.tolist())) & CL.keys():
                q_ = (ti == key[0]) & (tj == key[1]); u = CL[key][(((key[0]+1)*T - Ny[q_])*64/T).astype(int).clip(0, 63), ((Ex[q_] - key[1]*T)*64/T).astype(int).clip(0, 63)]; c[ys[q_], xs[q_]] = np.where(u[:, 3:] > 40, u[:, :3], c[ys[q_], xs[q_]]); thin[ys[q_], xs[q_]] = u[:, 3] < 235
        a = np.zeros((H, Wd), np.uint8); ss = 1
        for q, b in zip(D, bx):
            if b[2] < x0-1 or b[0] > x1+1 or b[3] < n0-1 or b[1] > n1+1: continue
            t = np.gradient(q, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; nn = np.c_[-t[:, 1], t[:, 0]]*W/2; cv2.fillPoly(a, [px(np.r_[q + nn, (q - nn)[::-1]])], 255, cv2.LINE_AA, 4)
        if a.any():
            al = a.astype(np.float32)/255; lum = cv2.GaussianBlur(c.mean(-1).astype(np.float32), (0, 0), 6 if k else 1); no = cv2.GaussianBlur(rng.random((H, Wd)).astype(np.float32), (0, 0), 1.3); no = (no - no.mean())/max(no.std(), 1e-6); worn = np.clip(.88 + .10*no, .35, 1) if k else .8; al = (al*worn*(1 if k else ~thin))[..., None]; y = np.array([52, 158, 222], np.float32)*np.clip(lum/118, .5, 1.25)[..., None]; c = (c*(1-al) + np.minimum(y, 250)*al).clip(0, 255).astype(np.uint8)
        aw = np.zeros((H, Wd), np.uint8)
        for q, b in zip(DW, bw):
            if b[2] < x0-1 or b[0] > x1+1 or b[3] < n0-1 or b[1] > n1+1: continue
            t = np.gradient(q, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; nn = np.c_[-t[:, 1], t[:, 0]]*W/2; cv2.fillPoly(aw, [px(np.r_[q + nn, (q - nn)[::-1]])], 255, cv2.LINE_AA, 4)
        for z_ in ZB:
            if hitb(np.array(z_["z"])): [cv2.fillPoly(aw, [px(np.array(q))], 255, cv2.LINE_AA, 4) for q in z_["q"]]
        if aw.any():
            al = aw.astype(np.float32)/255; lum = cv2.GaussianBlur(c.mean(-1).astype(np.float32), (0, 0), 6 if k else 1); no = cv2.GaussianBlur(rng2(f).random((H, Wd)).astype(np.float32), (0, 0), 1.3); no = (no - no.mean())/max(no.std(), 1e-6); worn = np.clip(.84 + .12*no, .3, 1) if k else .75; al = (al*worn*(1 if k else ~thin))[..., None]; y = np.array([206, 212, 212], np.float32)*np.clip(lum/118, .6, 1.16)[..., None]; c = (c*(1-al) + np.minimum(y, 245)*al).clip(0, 255).astype(np.uint8)
        im[..., :3] = c
        cv2.imencode(".webp", im, [cv2.IMWRITE_WEBP_QUALITY, 88])[1].tofile(f); (RAWT / (f.name + ".done")).touch(); return 1
    with ThreadPoolExecutor(10) as ex: n = sum(ex.map(lambda ij: paint(O/f"g_{ij[0]}_{ij[1]}.webp", ij[1]*T, (ij[0]+1)*T, N/T, 1), d["tiles"]))
    b = d["base"]
    if d["tiles"]: paint(O/"base.webp", b["cx"]-b["half"], b["cn"]+b["half"], 4096/(2*b["half"]), 0)
    ends_ = [np.array([q["l"][0], q["l"][-1]]) for q in WL]; short_ = lambda i: len(WL[i]["l"]) < 16 and WL[i]["est"] == 0 and all(j == i or np.hypot(*(ends_[i][:, None]-ends_[j][None]).reshape(-1, 2).T).min() > 25 for j in range(len(WL)))
    lone = [i for i in range(len(WL)) if short_(i)]; print("lonely short pieces dropped", [WL[i]["l"][0] for i in lone]); WL = [q for i, q in enumerate(WL) if i not in lone]
    (OUT/"lines.json").write_text(json.dumps(out + WL + [dict(z=z_["q"]) for z_ in ZB], separators=(",", ":")))
    if not d["tiles"]: print(len(C), "roads,", len(out), "yellow and", len(WL), "white stretches, all estimated from the road axis"); raise SystemExit
    j = np.array(jump); print(f"{len(C)} roads, {len(out)} stretches, {len(D)} dashes, measured {stat['measured']:.0f} m, estimated {stat['estimated']:.0f} m; paint colour {ycol}; sideways jump per metre before p50/p95 {np.percentile(j, 50):.2f}/{np.percentile(j, 95):.2f} m; tiles {n}; line broken at {stat["crossings"]} crossings; {time.time()-t0:.0f}s"); print("crossings at (E N)", ZL)
    A = [np.abs(np.diff(np.unwrap(np.arctan2(*np.diff(np.array(r["l"]), axis=0).T[::-1])))) for r in out]; print("largest bend per metre now (deg)", round(float(np.degrees(max(a.max() for a in A if len(a)))), 2))

    wj = np.array(wjump); print(f"white: {len(WL)} stretches, cobbles or road edge not taken for paint {stat.get('cobbles', 0):.0f} m, measured {stat.get('wm', 0):.0f} m, estimated {stat.get('we', 0):.0f} m, sideways jump per metre before p50/p95/p99 {np.percentile(wj, 50):.2f}/{np.percentile(wj, 95):.2f}/{np.percentile(wj, 99):.2f} m, now max {max(float(np.abs(np.diff(np.array(r['l']), 2, axis=0)).max()) for r in WL if len(r['l']) > 3):.3f}; dash lengths", __import__("collections").Counter(r["on"] for r in WL), "| zebra crossings redrawn", len(ZB), [np.round(z_["c"]).tolist() for z_ in ZB])
