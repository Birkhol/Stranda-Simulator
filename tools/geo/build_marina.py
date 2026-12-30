"""The marina in Stranda -> public/world/marina.json (game coordinates: x east, n north).
MEASURED: pontoons, finger piers, gangways and every boat's place, length and height are read off Kartverket's surface model from aerial photos of 2024 (0.5 m); at the outer half of pontoons 2, 3 and 4, where the 2024 model is noisy, off the laser survey of 2015.
ESTIMATED: what kind of boat each one is (from length and height), its colours, and which way it points."""
import json, math, sys; sys.path.insert(0, __file__.replace("\\", "/").rsplit("/", 1)[0]); from config import PUB
PIERS = [dict(l=[[587, -689], [616, -682.6], [643, -676.4]], w=2.4), dict(l=[[584, -718], [637.5, -711]], w=2.2), dict(l=[[589, -746.8], [644, -734]], w=2.2), dict(l=[[599, -772], [647.5, -760.7]], w=2.6), dict(l=[[618, -788.3], [639, -798.3]], w=2.2), dict(l=[[650.8, -699], [654.8, -715], [657, -723], [664.7, -751]], w=1.6)]
GANG = [[[655.8, -699.6], [651.2, -700.3]], [[660.6, -714.6], [655.3, -716.2]], [[665, -730.2], [659.4, -731.0]], [[667.6, -739.9], [662, -740.6]], [[625.4, -798.6], [627.4, -793.4]]]
FING = {1: [("n", 595, 4.6), ("n", 598, 4.8), ("n", 600.4, 4.6), ("n", 603, 4.8), ("s", 593, 4.6), ("s", 606.6, 4.8), ("s", 617, 4.6)], 2: [("n", 590.5, 4.2), ("n", 596.4, 4.5), ("n", 603.6, 4.5), ("n", 611.2, 5), ("s", 599.3, 5), ("s", 602.6, 4.6), ("s", 611, 5), ("s", 626.5, 5)], 3: [("n", 599.3, 6), ("n", 611.8, 5.5), ("s", 613.2, 5.2), ("s", 615.8, 4.5), ("s", 618.5, 5.2), ("s", 623.8, 4.8), ("s", 627.2, 3.8), ("s", 630.4, 4.2), ("s", 633, 4.2)], 4: [("n", 622.6, 5), ("n", 626.8, 4.6), ("n", 632, 4.4), ("n", 637, 4.4)]}
# pontoon, side, x at the pontoon, length and height above the water in the survey
B = [(0, "s", 588, 7.6, 2.3), (0, "s", 591.6, 6.5, 1.7), (0, "s", 595.2, 6.5, 1.9), (0, "s", 598.6, 5.8, 1.6), (0, "s", 602.2, 6.3, 2.2), (0, "s", 606, 5.9, 2.4), (0, "s", 610, 5.6, 1.9), (0, "s", 613.7, 5.8, 2.3), (0, "s", 617.4, 8.2, 2.3), (0, "s", 621.2, 6.1, 2.3), (0, "s", 625.3, 6.4, 2.4), (0, "s", 629.2, 5.8, 2.4), (0, "s", 633.2, 8.0, 2.6), (0, "s", 637, 8.2, 2.2), (0, "s", 640.9, 9.2, 2.9),
     (1, "n", 588, 4.8, 1.5), (1, "n", 591.4, 5.0, 2.1), (1, "n", 607.8, 4.4, 1.3), (1, "n", 611, 5.2, 1.5), (1, "n", 614.2, 6.1, 2.2), (1, "n", 619.9, 4.4, 1.2), (1, "n", 624.6, 4.5, 1.1), (1, "n", 628.2, 5.2, 1.3), (1, "n", 633.1, 5.2, 1.4),
     (1, "s", 589.2, 6.0, 1.9), (1, "s", 595.8, 4.5, 1.3), (1, "s", 599.2, 6.4, 1.8), (1, "s", 602.8, 6.4, 1.9), (1, "s", 609.3, 7.4, 2.2), (1, "s", 613, 7.0, 1.8), (1, "s", 620.6, 5.8, 1.4), (1, "s", 625.3, 5.8, 1.7), (1, "s", 630.4, 5.2, 1.3), (1, "s", 635.6, 4.6, 1.1),
     (2, "n", 594.4, 4.2, 1.0), (2, "n", 601, 4.6, 1.4), (2, "n", 607.2, 5.2, 1.2), (2, "n", 620, 6.1, 1.5), (2, "n", 628.4, 7.0, 1.9), (2, "n", 635, 6.4, 2.1), (2, "s", 593.8, 5.8, 1.2), (2, "s", 606.4, 5.8, 1.6), (2, "s", 613.4, 5.4, .9), (2, "s", 617.2, 7.8, 2.1), (2, "s", 621.1, 8.4, 2.0), (2, "s", 634.6, 8.2, 1.2), (2, "s", 642.2, 7.0, 1.9),
     (3, "s", 617.1, 4.4, 1.0), (3, "s", 622.4, 4.4, 1.0), (3, "s", 628.8, 4.5, 1.1), (4, "n", 634.4, 5.0, 1.5)]
ALONG = [(648.0, -703.2, 9.6, 3.0), (651.6, -714.6, 7.6, 2.8), (658.9, -744.2, 10.4, 2.4)]      # lying alongside the pontoon at the breakwater
def kind(L, h): return 4 if L > 9 else 5 if L > 7.9 and h < 2.05 else 3 if L > 6.9 and h > 1.8 else 5 if L > 6.9 else 3 if L > 6.3 and h > 2.35 else 2 if L > 5.5 and h > 1.65 else 1 if L > 4.7 else 0
LEN = [4.3, 5.6, 6.2, 7.4, 9.8, 8.2]; out, fing = [], []
def at(k, x):
    l = PIERS[k]["l"]
    for a, b in zip(l, l[1:]):
        if x <= b[0] or b is l[-1]: t = (x-a[0])/(b[0]-a[0]); d = math.hypot(b[0]-a[0], b[1]-a[1]); return a[1]+(b[1]-a[1])*t, ((b[0]-a[0])/d, (b[1]-a[1])/d)
for i, (k, s, x, L, h) in enumerate(B):
    n, d = at(k, x); o = (-d[1], d[0]) if s == "n" else (d[1], -d[0]); ty = kind(L, h); r = math.sin(i*12.9898+4.1)*43758.5453; r -= math.floor(r); m = PIERS[k]["w"]/2 + .55 + LEN[ty]/2; bow = 1 if r < .72 else -1      # most lie with the bow to the pontoon
    out.append(dict(x=round(x+o[0]*m, 2), n=round(n+o[1]*m, 2), h=round(math.degrees(math.atan2(-o[0]*bow, -o[1]*bow)) % 360, 1), k=ty, L=L, s=h))
for x, n, L, h in ALONG: out.append(dict(x=x, n=n, h=round(math.degrees(math.atan2(-.25, .97)) % 360, 1), k=kind(L, h), L=L, s=h))
for k, l in FING.items():
    for s, x, L in l: n, d = at(k, x); o = (-d[1], d[0]) if s == "n" else (d[1], -d[0]); w = PIERS[k]["w"]/2; fing.append([[round(x+o[0]*w, 2), round(n+o[1]*w, 2)], [round(x+o[0]*(w+L), 2), round(n+o[1]*(w+L), 2)]])
json.dump(dict(piers=PIERS, gangways=GANG, fingers=fing, boats=out), open(PUB / "marina.json", "w"), separators=(",", ":")); print(len(out), "boats", [sum(b["k"] == k for b in out) for k in range(6)], len(fing), "finger piers")
# boats must not overlap each other or a finger pier
from shapely.geometry import LineString; from shapely.affinity import rotate, translate; from shapely.geometry import box; W = [1.75, 2.15, 2.4, 2.65, 3.4, 2.8]
G = [translate(rotate(box(-W[b["k"]]/2, -LEN[b["k"]]/2, W[b["k"]]/2, LEN[b["k"]]/2), -b["h"], origin=(0, 0)), b["x"], b["n"]) for b in out]; F = [LineString(f).buffer(.3) for f in fing]
for i, g in enumerate(G):
    for j in range(i): 
        if g.intersects(G[j]): print("boats overlap", i, j, round(g.intersection(G[j]).area, 2))
    for j, f in enumerate(F):
        if g.intersects(f): print("boat", i, out[i]["k"], (out[i]["x"], out[i]["n"]), "over finger", fing[j][0], round(g.intersection(f).area, 2))
    for p in PIERS:
        if g.intersects(LineString(p["l"]).buffer(p["w"]/2)): print("boat", i, "on pontoon")
