"""Coarse street photo (base.webp) from the masked fine tiles, placed so that every tile lies inside it. Run after mask_ground, before extend_ground."""
from config import *; import json, cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
O = GROUND; RAWT = DER / "ground_unpainted"; d = json.loads((O/"index.json").read_text()); T = d["tile"]; t = np.array(d["tiles"]); lo, hi = t.min(0)*T, (t.max(0)+1)*T; SZ = 4096
c = (lo+hi)/2; half = float(np.ceil((hi-lo).max()/2 + 14)); cn, cx = float(round(c[0])), float(round(c[1])); s = SZ/(2*half); acc = np.zeros((SZ, SZ, 4), np.uint8)
def one(ij):
    n = f"g_{ij[0]}_{ij[1]}.webp"; f = RAWT/n if (RAWT/(n + ".done")).exists() else O/n; im = cv2.imdecode(np.fromfile(f, np.uint8), -1); a = im[..., 3:].astype(np.float32)/255; k = cv2.resize(np.dstack([im[..., :3]*a, a]), (128, 128), interpolation=cv2.INTER_AREA)
    x0, x1 = (ij[1]*T - cx + half)*s, ((ij[1]+1)*T - cx + half)*s; y0, y1 = (cn + half - (ij[0]+1)*T)*s, (cn + half - ij[0]*T)*s; X = np.arange(int(np.ceil(x0-.5)), int(np.ceil(x1-.5))); Y = np.arange(int(np.ceil(y0-.5)), int(np.ceil(y1-.5)))
    k = cv2.GaussianBlur(k, (0, 0), 128/(x1-x0)*.4); v = cv2.remap(k, np.tile(((X+.5-x0)/(x1-x0)*128-.5).astype(np.float32), (len(Y), 1)), np.tile(((Y+.5-y0)/(y1-y0)*128-.5).astype(np.float32)[:, None], (1, len(X))), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    # partly seen ground still counts as seen, or lawn would be assumed there
    acc[Y[0]:Y[-1]+1, X[0]:X[-1]+1] = np.dstack([v[..., :3]/np.maximum(v[..., 3:], 1e-3), np.minimum(v[..., 3:]*1.7, 1)*255]).clip(0, 255).astype(np.uint8)
with ThreadPoolExecutor(10) as ex: list(ex.map(one, d["tiles"]))
cv2.imencode(".webp", acc, [cv2.IMWRITE_WEBP_QUALITY, 90])[1].tofile(O/"base.webp"); d["base"] = dict(cx=cx, cn=cn, half=half); (O/"index.json").write_text(json.dumps(d)); print("coarse picture", d["base"], f"{1/s:.2f} m per pixel, covered {(acc[..., 3] > 200).sum()/s/s:.0f} m2")
