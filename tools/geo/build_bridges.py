"""Bridges: line from OSM, deck height and width measured from the surface model (the terrain model has the decks removed). Writes bridges.json."""
from skyline import *; import osm, json, cv2, numpy as np
W = dict(footway=2.4, path=1.6, cycleway=2.8, service=3.6, residential=4.6, unclassified=5.0, secondary=7.0, primary=7.5); C = []
for e in osm.EL:
    t = osm.tags(e)
    if e["type"] != "way" or not t.get("bridge") or not t.get("highway"): continue
    p = osm.pts(e)
    if np.abs(p).max() < CORE_HALF-98: C.append((W.get(t["highway"], 3), t, p))
import stage; HM = stage.get("river").astype(np.float64)      # the ground the game uses, including pontoons, quays and river beds
def ground(P):
    c, q = P[:, 0]+(CORE_HALF-.5), (CORE_HALF-.5)-P[:, 1]; i, j = np.floor(q).astype(int), np.floor(c).astype(int); v, h = q-i, c-j
    return (HM[i, j]*(1-h)+HM[i, j+1]*h)*(1-v)+(HM[i+1, j]*(1-h)+HM[i+1, j+1]*h)*v
def approach(z0, slope, A, d, n, w):
    """Heights 1 m apart from the deck end outwards, easing into the ground: shortest length whose grade stays near that of the deck."""
    H = lambda e: [ground((A + d*e + n*s)[None])[0] for s in (-.25*w, 0, .25*w)]; g = lambda e: min(H(e)) - .02
    best = min(range(2, 13), key=lambda e: (max(abs((g(e)-z0)/e - slope) - .06, 0)*40 + e*.12 + max(max(H(e))-min(H(e))-.1, 0)*8)); s = np.arange(1, best+1)/best
    return list(z0 + (g(best)-z0)*s)
out = []; S = lambda f, x, n: sample(f(), np.atleast_1d(x).astype(float), np.atleast_1d(n).astype(float))
SB = [(p[0]+p[-1])/2 for w0, t, p in C if solid_bridge(p, w0)]
for w0, t, p in sorted(C, key=lambda c: -c[0]):
    a, b = p[0], p[-1]; L = np.hypot(*(b-a)); d = (b-a)/L; n = np.array([-d[1], d[0]]); u = np.arange(-14, L+14.01, 1.); P = a + d*u[:, None]
    if any(abs(np.dot((a+b)/2 - np.array(q["a"]), q["n"])) < q["w"]/2+.8 and -2 < np.dot((a+b)/2 - np.array(q["a"]), q["d"]) < q["L"]+2 for q in out): continue      # already part of a wider deck
    o = np.arange(-.6, .61, .3); top = np.median([S(DOM, P[:, 0]+n[0]*k, P[:, 1]+n[1]*k) for k in o], 0); g = S(DTM, P[:, 0], P[:, 1]); mid = (u > 0) & (u < L)
    if any(np.hypot(*((a+b)/2-q)) < (1 if t["highway"] not in ("cycleway", "footway", "path") else 9) for q in SB): print("already in terrain:", t.get("name") or t["highway"], P[len(P)//2].round()); continue
    dug = (np.min([ground(P + n*k) for k in (-.4*w0, 0, .4*w0)], 0) < top - .8) & (u > -3) & (u < L+3); on = (top - g > .22) | dug; mid = mid | dug; c = np.nonzero(mid & on)[0]; i0, i1 = c.min(), c.max()
    while i0 > 0 and on[i0-1]: i0 -= 1
    while i1 < len(u)-1 and on[i1+1]: i1 += 1
    low = np.min([ground(P + n*k) for k in (-.4*w0, 0, .4*w0)], 0) < top - .8      # the terrain model is filled in under many bridges: carry on over the river bed as far as the mapped bridge goes
    while i1 < len(u)-1 and low[i1:i1+2].any() and u[i1] < L+2: i1 += 1
    while i0 > 0 and low[max(i0-1, 0):i0+1].any() and u[i0] > -2: i0 -= 1
    i0, i1 = max(i0-1, 0), min(i1+1, len(u)-1); u, top, g, P = (z[i0:i1+1] for z in (u, top, g, P)); k = np.polyfit(u, top, 3 if len(u) > 12 else 1); r = top-np.polyval(k, u); k = np.polyfit(u[np.abs(r) < .35], top[np.abs(r) < .35], 3 if (np.abs(r) < .35).sum() > 12 else 1); z = np.polyval(k, u)
    if z.max() > top.max()+.3 or z.min() < top.min()-.3 or L < 14: j = (u > 0) & (u < L); z = np.interp(u, [u[0], u[-1]], [np.median(top[:3]), np.median(top[-3:])])      # short or noisy: straight deck between the abutments
    G = ground(P); bank = np.interp(u, [0, L], ground(np.array([a, b]))); deep = (u > 1) & (u < L-1) & (g < bank-1); est = bool(deep.sum() > 3 and (top-g < .5)[deep].mean() > .5)      # nothing stands over the ground along most of the span
    if est: u = np.linspace(0, L, int(round(L))+1); P = a + d*u[:, None]; g = S(DTM, P[:, 0], P[:, 1]); G = ground(P); z = np.interp(u, [0, L], ground(np.array([a, b]))); print("   no deck in either survey: straight from bank to bank (estimated height)")
    gang = g.min() < .2 and t["highway"] == "footway"
    if gang: z = np.interp(u, [u[0], u[-1]], [max(z[0], G[0]) if G[0] > .3 else .56, max(z[-1], G[-1]) if G[-1] > .3 else .56])      # marina gangway: lands on its floating pontoon, whose deck is .52 above the water
    else: z = z.copy(); z[0], z[-1] = max(z[0], G[0]), max(z[-1], G[-1])
    ext = []
    for sg in (1, -1):
        E = []
        for i in range(len(u)):
            if g[i] > z[i]-1.0 or not 2 < u[i] < L-2: continue
            q = np.arange(.5, 9, .25); dz = S(DOM, P[i, 0]+sg*n[0]*q, P[i, 1]+sg*n[1]*q); bad = np.nonzero(dz < z[i]-.6)[0]; E.append(q[bad[0]] if len(bad) else 9)
        ext.append(float(np.median(E)) if E and np.median(E) < 7.5 else w0/2)
    if gang or est: ext = [min(e, .9 if est else 1.1) for e in ext]; w0 = min(w0, 1.8)      # boats and trees beside the line are not deck
    if t["highway"] in ("service", "residential"): ext = [min(e, w0/2 + 1.1) for e in ext]      # small roads: anything wider in the survey is bushes and banks
    l, r_ = (min(max(x, w0/2-.3), 8.5) for x in ext); sh = (l-r_)/2; w = l+r_; step = (u[-1]-u[0])/(len(u)-1); m0, m1 = P[0]+n*sh, P[-1]+n*sh
    k3 = min(3, len(z)-1); p0 = approach(z[0], (z[0]-z[k3])/(k3*step), m0, -d, n, w); p1 = approach(z[-1], (z[-1]-z[-1-k3])/(k3*step), m1, d, n, w); p0, p1 = (p0[:0] if gang else p0), (p1[:0] if gang else p1); LL = u[-1]-u[0]; U = np.r_[-np.arange(len(p0), 0, -1), u-u[0], LL+np.arange(1, len(p1)+1)]; Z = np.r_[p0[::-1], z, p1]
    N = int(round(U[-1]-U[0]))*2+1; uu = np.linspace(U[0], U[-1], N); Z = np.interp(uu, U, Z); Z[1:-1] = (Z[:-2]+2*Z[1:-1]+Z[2:])/4      # stations about 0.5 m apart, corners rounded
    A = m0 - d*len(p0); out.append(dict(a=A.tolist(), d=d.tolist(), n=n.tolist(), L=float(U[-1]-U[0]), w=float(w), z=[round(float(v), 3) for v in Z], ex=[len(p0), round(float(len(p0)+LL), 2)], est=est, hw=t["highway"], name=t.get("name"), c=float(-sh)))
    print(t.get("name") or t["highway"], "length", round(out[-1]["L"], 1), "width", round(w, 1), "deck", z.min().round(1), z.max().round(1), "ground", g.min().round(1))
(OUT / "bridges.json").write_text(json.dumps(out, separators=(",", ":"))); print(len(out), "bridges")
