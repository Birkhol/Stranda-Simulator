"""Where a pixel of a reference photo meets the terrain. usage: pixel.py 03 u v [u v ...]   (u, v = 0..1 from the top left). Prints x, n, height, distance."""
import sys, json, numpy as np, cv2
im = cv2.imread(str(OUT/"height_core.webp")).astype(float); H = (im[..., 2]*256+im[..., 1])*.0125-20
def at(e, n): M = H.shape[0]/2-.5; r, c = M-n, e+M; i, j = int(r), int(c); v, h = r-i, c-j; return (H[i, j]*(1-h)+H[i, j+1]*h)*(1-v)+(H[i+1, j]*(1-h)+H[i+1, j+1]*h)*v
def ray(q, u, v):
    t = np.tan(np.radians(q["fov"]/2)); x, y = (2*u-1)*t*16/9, (1-2*v)*t; p, h = np.radians(q["pitch"]), np.radians(q["heading"]); f, up = np.cos(p)-y*np.sin(p), np.sin(p)+y*np.cos(p); d = np.array([np.sin(h)*f+np.cos(h)*x, np.cos(h)*f-np.sin(h)*x, up]); return np.array([q["x"], -q["z"], q["y"]]), d/np.linalg.norm(d)
def hit(q, u, v, dz=0., far=400):
    o, d = ray(q, u, v)
    for s in np.arange(1, far, .05):
        p = o+d*s
        if p[2] < at(p[0], p[1])+dz: return p, s
    return None, None
if __name__ == "__main__":
    q = next(z for z in json.load(open("validation/refs/views.json")) if z["name"].startswith(sys.argv[1])); a = [float(z) for z in sys.argv[2:]]
    for u, v in zip(a[::2], a[1::2]):
        p, s = hit(q, u, v); print(u, v, "->", None if p is None else (p.round(2).tolist(), round(s, 1)))
