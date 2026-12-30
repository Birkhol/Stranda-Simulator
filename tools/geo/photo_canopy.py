"""Tree canopy from three sources: 2024 photogrammetry (misses leafless deciduous trees), 2015 laser, and the skyline of the 2024/2025 street panoramas.
The photos veto 2015 trees that no longer reach the photographed skyline, and add trees where the photographed skyline is higher than every survey from
several directions (space carving: height = lowest skyline ray above the cell). Writes data/derived/canopy.npy (1 m, metres) and canopy_src.npy (1 survey, 2 laser only, 3 photo)."""
import sys; sys.path.insert(0, __file__.rsplit("photo_canopy.py", 1)[0])
import json, math, cv2, numpy as np
from multiprocessing import Pool
from skyline import *
from calibrate import project, rot; from panotex import bmask
NA, EL = 720, np.radians(np.arange(-4, 76, .4)); H = CORE_HALF; D = DER
AZ = np.arange(NA)*2*np.pi/NA
def photo_sky(p):
    """Lowest elevation (rad) per azimuth with open sky above it; nan where the sky never opens."""
    a = cv2.imdecode(np.fromfile(RAW / f"panos/{p['name']}.jpg", np.uint8), cv2.IMREAD_REDUCED_COLOR_4).astype(np.float32); L = cv2.GaussianBlur(a.mean(2)*.5 + a[..., 0]*.5, (0, 0), 1.0); h, w = L.shape
    A, E = np.meshgrid(AZ, EL); d = np.stack([np.sin(A)*np.cos(E), np.cos(A)*np.cos(E), np.sin(E)], -1); u, v = project(p["R"], d); g = cv2.remap(L, ((u % 1)*w-.5).astype(np.float32), (v*h-.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    sd = cv2.GaussianBlur(np.abs(L-cv2.GaussianBlur(L, (0, 0), 3)), (0, 0), 2.5); f_ = lambda q: cv2.remap(q, ((u % 1)*w-.5).astype(np.float32), (v*h-.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); cloud = (g > 80) & (f_(a[..., 0].copy()) >= f_(a[..., 2].copy())-2) & (f_(sd) < 3.2)      # smooth and grey-blue: dark cloud, not trees
    dark = (g < 135) & ~cloud; run = dark & np.roll(dark, 1, 0) & np.roll(dark, 2, 0); run[:2] = False      # 1.2 degrees of solid non-sky: ignores wires and thin poles
    i = np.where(run.any(0), NA*0 + len(EL)-1-run[::-1].argmax(0), 0); return np.where(i >= len(EL)-6, np.nan, EL[i])
def model_sky(p, top):
    t = np.concatenate([np.arange(3, 60, .5), np.arange(60, 300, 1.5), np.arange(300, 2000, 6.)]); s, c = np.sin(AZ)[:, None], np.cos(AZ)[:, None]; X, Y = p["px"]+s*t, p["pn"]+c*t; j, i = np.clip((X+H).astype(int), 0, 2*H-1), np.clip((H-Y).astype(int), 0, 2*H-1)
    e1 = np.arctan(((top[i, j]-p["h"])/t).max(1)); f = np.arange(2000, 20000, 25.); X, Y = p["px"]+s*f, p["pn"]+c*f; return np.maximum(e1, np.arctan(((sample(FAR(), X, Y)-p["h"]-f**2*.87/12742000)/f).max(1)))
_g = {}
def init(): 
    g = np.load(K/"dtm_core_1m.npy"); _g.update(g=g, t=np.load(D/"_top.npy"), b=np.load(D/"_bare.npy"))
def one(p):
    p["R"] = rot(p["yaw"], p["pitch"], p["roll"]); e = photo_sky(p); return e, model_sky(p, _g["t"]), model_sky(p, _g["b"])
def carve(P, es, em, g, thr=math.radians(1.5), R=60):
    """Votes per cell from every panorama within R metres: is the photographed skyline in this direction higher than the model explains, and how high could the cell be?"""
    lo1 = np.full(g.shape, 99., np.float32); lo2 = lo1.copy(); nx = np.zeros(g.shape, np.uint16); na = nx.copy(); vx = np.zeros(g.shape, np.float32); vy = vx.copy(); q = np.arange(-R, R+1); J, I = np.meshgrid(q, q)
    for p, e, m in zip(P, es, em):
        c, r = int(p["px"]+H), int(H-p["pn"])
        if not (R < c < 2*H-R-1 and R < r < 2*H-R-1): continue
        s = np.s_[r-R:r+R+1, c-R:c+R+1]; dx, dy = J+c+.5-H-p["px"], H-(I+r)-.5-p["pn"]; d = np.hypot(dx, dy); a = np.round(np.arctan2(dx, dy)/(2*np.pi)*NA).astype(int) % NA; ok = (d > 4) & (d < R) & np.isfinite(e[a]); b = p["h"]+d*np.tan(np.nan_to_num(e[a]))-g[s]; ex = ok & (e[a]-m[a] > thr)
        b = np.where(ok, b, 99.); w = b < lo1[s]; lo2[s] = np.where(w, lo1[s], np.minimum(lo2[s], b)); lo1[s] = np.where(w, b, lo1[s]); na[s] += ok; nx[s] += ex; vx[s] += np.where(ex, dx/np.maximum(d, 1), 0); vy[s] += np.where(ex, dy/np.maximum(d, 1), 0)
    spread = np.hypot(vx, vy)/np.maximum(nx, 1); return np.where((nx >= 3) & (nx > .6*na) & (spread < .92), lo2, 0), lo2, na
if __name__ == "__main__":
    P = [p for p in json.loads((D/"poses.json").read_text()) if p["score"] == p["score"] and p["score"] > .2 and (p["r1"] or 1) < .6]
    g = np.load(K/"dtm_core_1m.npy"); new = cv2.resize(np.load(filled("dom_img2024_core_05m.npy")), (2*H, 2*H), interpolation=cv2.INTER_AREA); las = np.load(filled("dom_ndh2015_core_1m.npy"))
    bm = cv2.resize(np.asarray(bmask()), (2*H, 2*H), interpolation=cv2.INTER_AREA) > 0; near = cv2.dilate(bm.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    sdf = cv2.imread(str(OUT/"core_sdf.webp"), -1)[..., :3].max(-1); hard = cv2.resize(sdf, (2*H, 2*H)) > 128+20; ok = (g > 1.) & ~near
    A = np.where(ok, np.clip(new-g, 0, 45), 0).astype(np.float32); B = np.where(ok, np.clip(las-g, 0, 45), 0).astype(np.float32); B = np.where(cv2.morphologyEx(B, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 1.5, B, 0)
    s_ = np.s_[H-280:H+240, H-250:H+410]; C_ = np.clip(np.load(K/"dom_core_1m.npy")-g, 0, 45); 
    if AREA == 'core': A[s_] = B[s_] = np.where(ok, C_, 0)[s_]      # village centre: Kartverket's combined surface model fits the photographed street trees best (compared in validation/iter3-5)
    bld = np.where(near, np.maximum(new, las), 0); np.save(D/"_top.npy", np.maximum(np.maximum(g+np.maximum(A, B), bld), g).astype(np.float32)); np.save(D/"_bare.npy", np.maximum(g, bld).astype(np.float32))
    with Pool(8, init) as pool: r = pool.map(one, P, chunksize=6)
    es, mt, mb = (np.array([q[i] for q in r]) for i in range(3)); fin = np.isfinite(es); print(len(P), "panoramas; photo minus surveyed skyline, degrees p10/50/90", np.degrees(np.percentile((es-mt)[fin], [10, 50, 90])).round(2))
    both = np.maximum(A, B)      # reliability on known trees: pretend no tree was surveyed, carve, compare with the surveys
    t, _, _ = carve(P, es, mb, g); t = np.where(ok & ~hard, t, 0); hit = t > 3.5; kn = cv2.dilate(both, np.ones((5, 5), np.uint8)); print("check on known trees: cells found", int(hit.sum()), "with a surveyed canopy within 2 m: %.2f" % (kn[hit] > 3).mean(), "height ratio p25/50/75", np.percentile((t[hit]/np.maximum(kn[hit], .1))[kn[hit] > 3], [25, 50, 75]).round(2))
    ad, low, na = carve(P, es, mt, g); gone = (B > 3) & (A < 1.5) & (na >= 3) & (B > low+1.5); print("2015-only canopy m2", int(((B > 3) & (A < 1.5)).sum()), "of which checked by photos", int(((B > 3) & (A < 1.5) & (na >= 3)).sum()), "gone", int(gone.sum()))
    B[gone] = np.minimum(B, np.maximum(low, 0))[gone]; C = np.maximum(A, B); add = np.where(ok & ~hard & (C < 3) & (ad > 3.5) & (ad < 28), ad, 0).astype(np.float32); add[cv2.morphologyEx((add > 0).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) == 0] = 0
    src = np.where(add > 0, 3, np.where((B > A+1.5) & (B > 3), 2, 1)).astype(np.uint8); C = np.maximum(C, add); C = np.where(hard & (A < 3), 0, C); np.save(D/"canopy.npy", C.astype(np.float16)); np.save(D/"canopy_src.npy", src); (D/"_top.npy").unlink(); (D/"_bare.npy").unlink()
    print("canopy > 3 m, hectares: 2024", round((A > 3).sum()/1e4, 1), "+2015 laser", round(((C > 3) & (src == 2)).sum()/1e4, 1), "+photo", round((add > 0).sum()/1e4, 2))
