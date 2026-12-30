"""Road tunnels on Dalevegen (Fv60) -> public/world/tunnels.json (game coordinates: x east, n north).
MEASURED: centre line with heights (NVDB object 67, tunnelløp); portal rim and arch read off Kartverket's 2024 surface model as cross-sections every 2 m: half width 8.4 m at the road, crown 8.0 m (Røyr) and 7.3 m (Ljøen) above it, the rim leaning back from 11 m in front of the crown.
ESTIMATED: wall thickness, lamps, marking and the inside, after Vegbilder panoramas of August 2025.
Ljøtunnelen (3.7 km) leaves Dalevegen behind: only its first 120 m are built, closed by a barrier."""
from config import *; import json, numpy as np, requests
F = ROOT / "data/raw_dal3/tunnel.json"
if not F.exists():
    import re; r = requests.get("https://nvdbapiles.atlas.vegvesen.no/vegobjekter/67", params=dict(kommune="1525,1528", srid="utm32", inkluder="egenskaper,geometri,lokasjon", antall=1000), headers={"User-Agent": "stranda-sim", "X-Client": "stranda-sim"}, timeout=40).json(); o_ = {}
    for o in r["objekter"]: c = np.array([[float(v) for v in m.split()[:3]] for m in re.findall(r"\d{5,6}\.?\d* \d{7}\.?\d* -?\d+\.?\d*", o["geometri"]["wkt"])]); c[:, :2] -= [E0, N0]; o_[f"67_{o['id']}"] = dict(p={q["navn"]: q.get("verdi") for q in o["egenskaper"] if not isinstance(q.get("verdi"), (list, dict))}, c=c.tolist())
    F.write_text(json.dumps(dict(obj=o_)))
D = json.loads(F.read_text())["obj"]; out = []
for key, name, crown, keep in (("67_657384386", "Røyrtunnelen", 8.0, None), ("67_759788304", "Ljøtunnelen", 7.3, 120.)):
    c = np.array(D[key]["c"]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))]; L = keep or float(s[-1]); q = np.arange(0, L + .01, 5.); q = np.unique(np.r_[q, L]); P = np.c_[[np.interp(q, s, c[:, k]) for k in range(3)]].T
    z = P[:, 2]; k = np.ones(5)/5; z[2:-2] = np.convolve(z, k, "valid") if len(z) > 6 else z[2:-2]      # the road database's heights step by a decimetre
    out.append(dict(name=name, L=round(L, 2), a=8.4, b=crown, t=.45, rim=[-11., -.5 if keep is None else -2.], open=keep is None, p=np.round(P, 3).tolist()))
(PUB / "tunnels.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), "utf8"); print([(t["name"], t["L"], len(t["p"])) for t in out])
