"""Perspective reference photos cropped from calibrated panoramas (Statens vegvesen, NLOD), plus the identical in-game camera for each.
usage: refs.py refs.json outDir   entries: {name, at:[x,n] viewpoint, look:[x,n] or heading, pitch, fov, w, h, year}"""
import sys; sys.path.insert(0, __file__.rsplit("refs.py", 1)[0])
from panotex import *
def crop(p, hd, pt, fov, w, h):
    f = (h/2) / math.tan(math.radians(fov)/2); u, v = np.meshgrid(np.arange(w)+.5-w/2, h/2-np.arange(h)-.5); a, b = math.radians(hd), math.radians(pt)
    fw = np.array([math.sin(a)*math.cos(b), math.cos(a)*math.cos(b), math.sin(b)]); rt = np.array([math.cos(a), -math.sin(a), 0]); up = np.cross(rt, fw); d = (fw*f + rt*u[..., None] + up*v[..., None]); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    c = d @ p["R"].T; az = np.arctan2(c[..., 0], c[..., 1]); el = np.arcsin(np.clip(c[..., 2], -1, 1)); im = cv2.imdecode(np.fromfile(RAW / f"panos/{p['name']}.jpg", np.uint8), 1); H, W = im.shape[:2]
    return cv2.remap(im, ((az/(2*np.pi)+.5)*W-.5).astype(np.float32), ((.5-el/np.pi)*H-.5).astype(np.float32), cv2.INTER_AREA if W/360*fov > h*1.5 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
if __name__ == "__main__":
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); V = []
    for q in json.loads(Path(sys.argv[1]).read_text()):
        c = [p for p in POSES if str(p["name"]).startswith(str(q.get("year", "")))]; p = min(c, key=lambda p: math.hypot(p["px"]-q["at"][0], p["pn"]-q["at"][1])); hd = q["heading"] if "heading" in q else math.degrees(math.atan2(q["look"][0]-p["px"], q["look"][1]-p["pn"])) % 360
        w, h, fov, pt = q.get("w", 1200), q.get("h", 675), q.get("fov", 60), q.get("pitch", 0); cv2.imwrite(str(out / f"{q['name']}_ref.jpg"), crop(p, hd, pt, fov, w, h), [cv2.IMWRITE_JPEG_QUALITY, 90])
        V.append(dict(name=q["name"], x=p["px"], z=-p["pn"], y=p["h"], heading=round(hd, 3), pitch=pt, fov=fov, pano=p["name"], time=p["time"], set=dict(weather="overcast", hour=round(int(p["time"][11:13]) + int(p["time"][14:16])/60, 2), month=int(p["time"][5:7]), day=int(p["time"][8:10])))); print(q["name"], p["name"], p["time"], round(math.hypot(p["px"]-q["at"][0], p["pn"]-q["at"][1]), 1), "m from request, heading", round(hd))
    (out / "views.json").write_text(json.dumps(V, indent=1))
