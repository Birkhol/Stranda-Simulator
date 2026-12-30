"""Side-by-side sheets and simple image measures: reference photo vs in-game shot from the identical calibrated camera.
usage: compare.py refsDir shotsDir label"""
import sys, json, cv2, numpy as np
from pathlib import Path
R, S, L = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]; V = json.loads((R / "views.json").read_text()); rows, M = [], {}
def ssim(a, b):
    a, b = a.astype(np.float32), b.astype(np.float32); g = lambda z: cv2.GaussianBlur(z, (0, 0), 1.5); ma, mb = g(a), g(b); va, vb, c = g(a*a)-ma*ma, g(b*b)-mb*mb, g(a*b)-ma*mb
    return float((((2*ma*mb+6.5)*(2*c+58.5)) / ((ma*ma+mb*mb+6.5)*(va+vb+58.5))).mean())
for v in V:
    r, s = cv2.imread(str(R / f"{v['name']}_ref.jpg")), cv2.imread(str(S / f"{v['name']}.png"))
    if s is None: continue
    s = cv2.resize(s, (r.shape[1], r.shape[0]), interpolation=cv2.INTER_AREA); q = lambda z, k: cv2.resize(z, None, fx=1/k, fy=1/k, interpolation=cv2.INTER_AREA); gr = lambda z: cv2.cvtColor(z, cv2.COLOR_BGR2GRAY)
    n = int(r.shape[0]*.80); lr, ls = (cv2.cvtColor(q(z[:n], 24).astype(np.float32)/255, cv2.COLOR_BGR2LAB) for z in (r, s))      # lowest fifth often shows the survey vehicle
    d = lambda z: float(np.abs(cv2.Laplacian(gr(z[:n]).astype(np.float32), cv2.CV_32F)).mean()); M[v["name"]] = dict(dE=round(float(np.linalg.norm(lr-ls, axis=-1).mean()), 1), dL=round(float((ls-lr)[..., 0].mean()), 1), ssim=round(ssim(gr(q(r[:n], 5)), gr(q(s[:n], 5))), 3), detail=round(d(s)/d(r), 2))
    o = np.hstack([r, s]); cv2.putText(o, f"{v['name']}  photo: Statens vegvesen (NLOD)", (12, 28), 0, .7, (0, 0, 0), 4); cv2.putText(o, f"{v['name']}  photo: Statens vegvesen (NLOD)", (12, 28), 0, .7, (255, 255, 255), 1); cv2.putText(o, "in game", (r.shape[1]+12, 28), 0, .7, (0, 0, 0), 4); cv2.putText(o, "in game", (r.shape[1]+12, 28), 0, .7, (255, 255, 255), 1); rows.append(cv2.resize(o, (1600, 450), interpolation=cv2.INTER_AREA))
for i in range(0, len(rows), 4): cv2.imwrite(str(S / f"compare_{i//4+1}.jpg"), np.vstack(rows[i:i+4]), [cv2.IMWRITE_JPEG_QUALITY, 88])
f = Path("validation/metrics.json"); H = json.loads(f.read_text()) if f.exists() else {}; H[L] = M; f.write_text(json.dumps(H, indent=1)); k = list(M.values()); print(L, {q: round(float(np.mean([z[q] for z in k])), 3) for q in ("dE", "dL", "ssim", "detail")})
for n_, z in M.items(): print(" ", n_, z)
