"""Exposure-balance the panoramas and bake the street-level orthophoto (2.5 cm) into tiles."""
import sys; sys.path.insert(0, __file__.rsplit("build_ground.py", 1)[0])
import time
from multiprocessing import Pool
import panotex; from panotex import *
TILE, PX = 25.6, 1024
BX, BY, BH = -400, 50, 1024; BS = 4096 / (2*BH)
def gsamp(i):
    """Mean colour of 0.5 m ground patches seen from pose i, on a shared 1 m lattice."""
    p = POSES[i]; x0, n0 = round(p["px"]), round(p["pn"]); X, Y = np.meshgrid(np.arange(x0-13, x0+14.), np.arange(n0-13, n0+14.)); Z = sample(DTM(), X, Y); acc = 0; good = True
    for a in (-.2, 0, .2):
        for b in (-.2, 0, .2): v, ok, r = look(p, X+a, Y+b, Z); acc = acc + v; good = good & ok & (r > 4) & (r < 13)
    good &= ~hidden(p, X, Y) & (in_building(X, Y) == 0)
    return i, [(int(x), int(y), *c) for x, y, c in zip(X[good], Y[good], (acc/9)[good])]
def tile_job(ij):
    i, j = ij; f = GROUND / f"g_{i}_{j}.webp"
    c, w, k = ground_block(j*TILE, (i+1)*TILE, TILE, PX); X, Y = np.meshgrid(j*TILE + (np.arange(PX)+.5)*TILE/PX, (i+1)*TILE - (np.arange(PX)+.5)*TILE/PX)
    a = np.clip((w - .004) / .012, 0, 1) * (cv2.dilate(in_building(X, Y), np.ones((9, 9), np.uint8)) == 0); a = cv2.GaussianBlur(cv2.erode(a.astype(np.float32), np.ones((9, 9))), (0, 0), 6)
    if a.max() < .1: return None
    bgra = np.dstack([c, a*255]).clip(0, 255).astype(np.uint8); cv2.imencode(".webp", bgra, [cv2.IMWRITE_WEBP_QUALITY, 86])[1].tofile(f)
    return i, j, cv2.resize(bgra, (52, 52), interpolation=cv2.INTER_AREA)
def init(g): panotex.GAIN.clear(); panotex.GAIN.update(g)
if __name__ == "__main__":
    t = time.time(); GROUND.mkdir(parents=True, exist_ok=True); panotex.GAIN.clear()
    for f in GROUND.glob('g_*.webp'): f.unlink()
    bmask()      # built once here, workers only read it
    with Pool(7) as pool: decode_all(pool); print(f"decoded {time.time()-t:.0f}s", flush=True)
    with Pool(7, init, ({},)) as pool: G = dict(pool.imap_unordered(gsamp, range(len(POSES)), chunksize=6))
    cell = {}
    for i, L in G.items():
        for x, y, *c in L: cell.setdefault((x, y), []).append((i, c))
    from scipy.sparse import coo_matrix; from scipy.sparse.linalg import spsolve
    n = len(POSES); I, J, V = [], [], []
    for q in cell.values():
        for a in range(len(q)):
            for b in range(a+1, min(len(q), a+5)): I.append(q[a][0]); J.append(q[b][0]); V.append(np.log(np.maximum(q[b][1], 4)) - np.log(np.maximum(q[a][1], 4)))
    I, J, V = map(np.array, (I, J, V)); wt = np.ones(len(I)); g = np.zeros((n, 3))
    for _ in range(6):      # robust pairwise log-gain solve, anchored to mean 0
        A = coo_matrix((np.r_[wt, wt, -wt, -wt], (np.r_[I, J, I, J], np.r_[I, J, J, I])), (n, n)).tocsr() + coo_matrix((np.full(n, 2.), (range(n), range(n))), (n, n)).tocsr()
        rhs = np.stack([np.bincount(I, wt*V[:, k], n) - np.bincount(J, wt*V[:, k], n) for k in range(3)], 1); g = spsolve(A.tocsc(), rhs); g -= g.mean(0)
        e = np.abs(g[I] - g[J] - V).mean(1); wt = 1 / (1 + (e/.12)**2)
    gains = {p["name"]: np.exp(g[k]).round(4).tolist() for k, p in enumerate(POSES)}; panotex.gf.write_text(json.dumps(gains))
    print("gain range", np.exp(g).min().round(2), np.exp(g).max().round(2), "mismatch before/after", np.median(np.abs(V)).round(3), np.median(e).round(3), f"{time.time()-t:.0f}s", flush=True)
    want = sorted({(math.floor((p[1]+b)/TILE), math.floor((p[0]+a)/TILE)) for p in XY for a in (-15, 0, 15) for b in (-15, 0, 15)})
    base = np.zeros((4096, 4096, 4), np.uint8); idx = []; done = 0
    with Pool(7, init, (gains,)) as pool:
        for r in pool.imap_unordered(tile_job, want, chunksize=3):
            done += 1
            if done % 20 == 0: print(f"{done}/{len(want)} {time.time()-t:.0f}s", flush=True)
            if r is None: continue
            i, j, s = r; idx.append([i, j]); x = round((j*TILE - BX + BH)*BS); y = round((BY + BH - (i+1)*TILE)*BS)
            if 0 <= x < 4040 and 0 <= y < 4040: base[y:y+52, x:x+52] = np.where(s[..., 3:] > base[y:y+52, x:x+52, 3:], s, base[y:y+52, x:x+52])
    cv2.imencode(".webp", base, [cv2.IMWRITE_WEBP_QUALITY, 88])[1].tofile(GROUND / "base.webp")
    (GROUND / "index.json").write_text(json.dumps(dict(tile=TILE, px=PX, tiles=sorted(idx), base=dict(cx=BX, cn=BY, half=BH)))); print(len(idx), "tiles", f"{time.time()-t:.0f}s")
