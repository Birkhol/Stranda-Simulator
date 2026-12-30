"""Ground heights pass through fixed steps: raw (measured) -> walls -> river -> pads. Each step reads the one before it and never its own output, so any step can be run again; the steps after it must then be run too.
The last step writes public/world/height_core.webp, which is what the game uses."""
import sys; sys.path.insert(0, __file__.rsplit("stage.py", 1)[0])
import cv2, numpy as np
from config import *
D = DER
def get(name): return np.load(D / f"hc_{name}.npy")
def put(name, h): np.save(D / f"hc_{name}.npy", h.astype(np.float32))
def publish(h):
    v = np.clip(np.rint((h+20)/HSTEP), 0, 65535).astype(np.uint16); b = np.dstack([np.zeros(h.shape, np.uint8), (v & 255).astype(np.uint8), (v >> 8).astype(np.uint8)])
    cv2.imencode(".webp", b, [cv2.IMWRITE_WEBP_QUALITY, 101])[1].tofile(OUT / "height_core.webp")
def at(h, x, n):
    """Bilinear height at local east/north."""
    x, n = np.float32(np.atleast_1d(x)), np.float32(np.atleast_1d(n)); s = x.shape; x, n = x.reshape(-1), n.reshape(-1); k = 30000
    return np.concatenate([cv2.remap(h, (x[i:i+k]+CORE_HALF-.5)[None], (CORE_HALF-.5-n[i:i+k])[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0] for i in range(0, max(len(x), 1), k)]).reshape(s)
