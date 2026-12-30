"""Continue the photographed ground colour a few metres past the edge of what the street panoramas saw (grey paving stays paving, green stays lawn),
where the map has no surface information. Low-frequency colour only; estimated, not measured. Works on ground/base.webp, idempotent."""
from config import *; import json, cv2, numpy as np
from scipy.ndimage import distance_transform_edt
import mask_ground as M
O = GROUND; f, raw = O/"base.webp", (DER/"ground_base_raw.webp"); REACH = 9.0
d = json.loads((O/"index.json").read_text())["base"]; s = 4096/(2*d["half"])
if not raw.exists() or raw.stat().st_mtime < (O/"index.json").stat().st_mtime: raw.write_bytes(f.read_bytes())
im = cv2.imdecode(np.fromfile(raw, np.uint8), -1); a = im[..., 3] > 200; no = np.zeros(a.shape, np.uint8); [cv2.fillPoly(no, [np.round((np.array(p)*[1, -1] + [-(d["cx"]-d["half"]), d["cn"]+d["half"]])*s*16).astype(np.int32)], 255, cv2.LINE_8, 4) for p in M.P.values()]
src = cv2.erode(a.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; w = src.astype(np.float32); c = im[..., :3].astype(np.float32); k = (0, 0); m = cv2.GaussianBlur(c*w[..., None], k, .9*s)/np.maximum(cv2.GaussianBlur(w, k, .9*s), 1e-3)[..., None]
dist, (i, j) = distance_transform_edt(~src, return_indices=True); fill = m[i, j]; fill = cv2.GaussianBlur(fill, k, .5*s); dist = dist/s
new = (~a) & (dist < REACH) & (no == 0); out = im.copy(); out[..., :3] = np.where(new[..., None], fill, c).clip(0, 255).astype(np.uint8); al = np.clip((REACH-dist)/3, 0, 1)*238; out[..., 3] = np.where(new, np.maximum(im[..., 3], al), im[..., 3]).astype(np.uint8)
cv2.imencode(".webp", out, [cv2.IMWRITE_WEBP_QUALITY, 90])[1].tofile(f); print("extended", round(new.sum()/s/s), "m2; photographed", round(a.sum()/s/s), "m2; pixel", round(1/s, 3), "m")
