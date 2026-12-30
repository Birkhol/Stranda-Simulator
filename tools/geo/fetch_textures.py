"""CC0 PBR textures from Poly Haven -> public/tex/<name>_{d,n,r}.webp (1K/2K)."""
import sys; sys.path.insert(0, __file__.rsplit("fetch_textures.py", 1)[0])
import requests, cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
from config import *
SET = dict(lawn=("leafy_grass", "2k"), meadow=("sparse_grass", "2k"), forest=("forest_ground_04", "2k"), asphalt=("asphalt_02", "2k"), gravel=("gravel_floor_02", "2k"), rock=("cliff_side", "2k"), shore=("coast_land_rocks_01", "2k"), pave=("concrete_pavement", "2k"),
           tiles=("grey_roof_tiles_02", "1k"), slate=("roof_slates_02", "1k"), plaster=("plastered_wall_04", "1k"), wood=("wood_planks_grey", "1k"), bark=("pine_bark", "1k"), concrete=("concrete_floor_02", "1k"), stone=("plastered_stone_wall", "1k"))
O = ROOT / "public/tex"; O.mkdir(parents=True, exist_ok=True); H = {"User-Agent": "stranda-sim/0.1"}
def one(kv):
    k, (a, r) = kv; f = requests.get(f"https://api.polyhaven.com/files/{a}", headers=H, timeout=20).json(); out = []
    for key, sfx in (("Diffuse", "d"), ("nor_gl", "n"), ("arm", "r")):
        p = O / f"{k}_{sfx}.webp"
        if p.exists(): continue
        if key not in f: out.append(f"missing {key}"); continue
        im = cv2.imdecode(np.frombuffer(requests.get(f[key][r]["jpg"]["url"], headers=H, timeout=40).content, np.uint8), 1); s = 1024
        cv2.imencode(".webp", cv2.resize(im, (s, s), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 90])[1].tofile(p); out.append(sfx)
    return k, a, out
if __name__ == "__main__":
    with ThreadPoolExecutor(8) as ex: [print(m) for m in ex.map(one, SET.items())]
    T = [cv2.resize(cv2.imdecode(np.fromfile(O / f"{k}_d.webp", np.uint8), 1), (300, 300)) for k in SET]; T += [T[0]*0]*(-len(T) % 5)
    cv2.imwrite(sys.argv[1], np.vstack([np.hstack(T[i:i+5]) for i in range(0, len(T), 5)]))
