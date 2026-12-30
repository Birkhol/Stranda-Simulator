"""Remove flat ghosts of upright things (fence, benches, terrace adverts) from the street orthophoto where the object is modelled in 3D. Alpha 0 falls back to the mapped ground surface."""
from config import *; import json, math, cv2, numpy as np
P = {"churchyard": [[77.7,22.2],[81,21.25],[85,19.85],[90,17.65],[95,15.35],[100,13.15],[105,11.4],[108,10.8],[111,10.9],[113.3,11.9],[115.5,13.6],[117,16],[118.3,18.8],[118,27],[100,27],[92,24],[84,31],[80,30],[80.5,25.5],[77.6,25]], "bench1": [[80.8,20.9],[84.3,19.7],[84,18.9],[82,18.9],[80.6,19.7]], "terrace": [[132.2,10.7],[144.2,10.7],[144.2,5.4],[132.2,5.4]], "bench2": [[87,18.7],[89.7,17.6],[89.6,16.7],[86.8,17.5]],
     # two islands of photographed ground on the bend of Bygdavegen, 30 and 150 m from the rest: blurred, off in colour, and green reached over the asphalt
     "bygd1": [[-400,-160],[-300,-160],[-300,-265],[-400,-265]], "bygd2": [[-200,-280],[-135,-280],[-135,-345],[-200,-345]]}
O = GROUND; d = json.loads((O/"index.json").read_text()); T, N = d["tile"], d["px"]
for i_, q in enumerate(json.loads((OUT/"bridges.json").read_text())): f = lambda u, v: [q["a"][0]+q["d"][0]*u+q["n"][0]*v, q["a"][1]+q["d"][1]*u+q["n"][1]*v]; k_ = q["w"]/2+4; P[f"b{i_}"] = [f(q["ex"][0], -k_), f(q["ex"][1], -k_), f(q["ex"][1], k_), f(q["ex"][0], k_)]      # photos there were projected onto the river bed
def cut(f, x0, n1, s, polys):
    im = cv2.imdecode(np.fromfile(f, np.uint8), -1); m = np.zeros(im.shape[:2], np.uint8); [cv2.fillPoly(m, [np.round((np.array(p)*[1, -1] + [-x0, n1])*s*16).astype(np.int32)], 255, cv2.LINE_AA, 4) for p in polys]
    if m.any(): im[..., 3] = (im[..., 3]*(1-m/255.)).astype(np.uint8); cv2.imencode(".webp", im, [cv2.IMWRITE_WEBP_QUALITY, 88])[1].tofile(f); return 1
    return 0
if __name__ == "__main__":
    c = sum(cut(O/f"g_{i}_{j}.webp", j*T, (i+1)*T, N/T, P.values()) for i, j in d["tiles"] if any(min(q[0] for q in p) < (j+1)*T and max(q[0] for q in p) > j*T and min(q[1] for q in p) < (i+1)*T and max(q[1] for q in p) > i*T for p in P.values()))
    b = d["base"]; cut(O/"base.webp", b["cx"]-b["half"], b["cn"]+b["half"], 4096/(2*b["half"]), P.values()); print("masked", c, "tiles")

    # tiles with nothing left on them are no longer listed or shipped
    k = []
    for i, j in d["tiles"]:
        f = O/f"g_{i}_{j}.webp"
        if cv2.imdecode(np.fromfile(f, np.uint8), -1)[..., 3].max() < 8: f.unlink()
        else: k.append([i, j])
    print("empty tiles removed", len(d["tiles"])-len(k)); d["tiles"] = k; (O/"index.json").write_text(json.dumps(d, separators=(",", ":")))
