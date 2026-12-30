"""Largest step a wheel meets along each bridge, 2 m before the approach to 2 m after it, on the surface the game uses (terrain or deck, whichever is higher)."""
from config import *
import json, sys, numpy as np, cv2
sys.path.insert(0, "tools/geo"); im = cv2.imread(str(OUT/"height_core.webp"), cv2.IMREAD_UNCHANGED)
if im is None or im.shape[2] < 3: raise SystemExit("cannot read heightmap")
b, g, r = [im[..., i].astype(np.float64) for i in range(3)]; H = (r*256+g)*HSTEP-20
def at(e, n):
    c, q = np.asarray(e)+(CORE_HALF-.5), -np.asarray(n)+(CORE_HALF-.5); i, j = np.floor(q).astype(int), np.floor(c).astype(int); v, u = q-i, c-j
    return (H[i, j]*(1-u)+H[i, j+1]*u)*(1-v)+(H[i+1, j]*(1-u)+H[i+1, j+1]*u)*v
bad = 0
for q in json.load(open(OUT/"bridges.json")):
    a, d, n, L, w = np.array(q["a"][:2]), np.array(q["d"]), np.array(q["n"]), q["L"], q["w"]; u = np.arange(-2, L+2, .25); worst = []; ex = q.get('ex')
    for v in np.linspace(-.25, .25, 5)*w:
        p = a + d*u[:, None] + n*v; z = at(p[:, 0], p[:, 1]); on = (u >= 0) & (u <= L); z[on] = np.maximum(z[on], np.interp(u[on], np.linspace(0, L, len(q["z"])), q["z"])); s = np.diff(z)*(on[1:] | on[:-1]); i = int(np.abs(s).argmax()); worst.append((abs(s[i]), float(u[i])))
    m = max(worst); lim = .125 if q['hw'] in ('footway', 'path', 'cycleway') else .06; bad += m[0] > lim; e0, e1 = q["z"][0]-at(*a), q["z"][-1]-at(*(a+d*L)); print(f"{'STEP' if m[0] > lim else 'ok  '} {m[0]*100:5.1f} cm per 25 cm at u={m[1]:.1f} of {L:.0f} m | deck minus terrain at the ends {e0:+.2f} {e1:+.2f} | w {w} {q['hw']} {q['name']} {np.round(a).tolist()}")
print(bad, "bridges with a step"); sys.exit(bad > 0)
