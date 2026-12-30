"""Download open geodata for Stranda into data/raw. Existing files are kept (use --force to refetch)."""
import re, sys, json, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, __file__.rsplit("fetch.py", 1)[0])
import io
import numpy as np, tifffile, requests
from config import *
FORCE = "--force" in sys.argv
UA = {"User-Agent": "stranda-sim/0.1", "X-Client": "stranda-sim"}

def save(path, fn):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0 and not FORCE:
        return f"kept {path.name}"
    t = time.time(); data = fn()
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode())
    return f"ok   {path.relative_to(RAW)} {path.stat().st_size/1e6:.2f} MB {time.time()-t:.1f}s"

def get(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=(5, 20), **kw); r.raise_for_status(); return r
        except requests.RequestException as e:
            if i == 2 or (isinstance(e, requests.HTTPError) and e.response.status_code < 500): raise
            time.sleep(1 + i)

def tile(service, x0, y0, x1, y1, px, extra=None):
    """One small exportImage request. Large single rasters time out server-side, 1024 px tiles take < 1 s."""
    r = get(f"https://hoydedata.no/arcgis/rest/services/{service}/ImageServer/exportImage", params=dict(
        bbox=f"{x0},{y0},{x1},{y1}", bboxSR=25832, imageSR=25832, size=f"{px},{px}", format="tiff",
        pixelType="F32", interpolation="RSP_BilinearInterpolation", f="image", **(extra or {})))
    a = tifffile.imread(io.BytesIO(r.content)).astype(np.float32)
    if a.shape != (px, px): raise RuntimeError(f"unexpected tile shape {a.shape}")
    a[(a < -1000) | (a > 3000)] = np.nan
    return a

def raster(service, half, px, tpx=1024, extra=None):
    def go():
        n = px // tpx; step = 2 * half / n; out = np.empty((px, px), np.float32)
        def one(ij):
            i, j = ij; x0 = E0 - half + j * step; y1 = N0 + half - i * step
            out[i*tpx:(i+1)*tpx, j*tpx:(j+1)*tpx] = tile(service, x0, y1 - step, x0 + step, y1, tpx, extra)
        with ThreadPoolExecutor(4) as ex: list(ex.map(one, [(i, j) for i in range(n) for j in range(n)]))
        b = io.BytesIO(); np.save(b, out); return b.getvalue()
    return go

def osm():
    b = ",".join(map(str, OSM_BBOX))
    q = f"[out:json][timeout:45];(nwr({b});way[natural=coastline](62.1,6.6,62.5,7.4);way[highway~'^(primary|secondary|trunk)$'](62.1,6.7,62.4,7.2););out body geom;"
    r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, headers=UA, timeout=(6, 55)); r.raise_for_status()
    return r.content

def nvdb(tid):
    def go():
        out = []; h = CORE_HALF
        url = f"https://nvdbapiles.atlas.vegvesen.no/vegobjekter/{tid}"
        p = dict(kommune="1525,1528" if AREA != "core" else 1525, srid="utm32", inkluder="egenskaper,geometri,lokasjon", antall=1000)
        for _ in range(20):
            d = get(url, params=p).json(); out += d["objekter"]
            nx = d["metadata"].get("neste")
            if not nx or d["metadata"]["returnert"] == 0: break
            p["start"] = nx["start"]
        def near(o):   # keep objects with any vertex inside the core square
            c = re.findall(r"(\d{5,6}\.?\d*) (\d{7}\.?\d*)", o.get("geometri", {}).get("wkt", ""))
            return any(abs(float(e) - E0) < h and abs(float(n) - N0) < h for e, n in c)
        return [o for o in out if near(o)]
    return go

def vegbilder(year):
    def go():
        s, w, n, e = OSM_BBOX
        return get("https://ogckart-sn1.atlas.vegvesen.no/vegbilder_1_0/ows", params=dict(service="WFS", version="2.0.0",
            request="GetFeature", typenames=f"vegbilder_1_0:Vegbilder_{year}", outputFormat="application/json",
            srsName="urn:ogc:def:crs:EPSG::4326", bbox=f"{s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326", count=5000)).content
    return go

def addresses():
    out = []; side = 0
    while True:
        d = get("https://ws.geonorge.no/adresser/v1/punktsok", params=dict(lat=dict(core=62.3085, fjell=62.2976, bygd=62.2640).get(AREA, (OSM_BBOX[0]+OSM_BBOX[2])/2), lon=dict(core=6.945, fjell=6.8508, bygd=6.9752).get(AREA, (OSM_BBOX[1]+OSM_BBOX[3])/2), radius=3600,
              utkoordsys=25832, treffPerSide=1000, side=side)).json()
        out += d["adresser"]; side += 1
        if len(d["adresser"]) < 1000: return out

NVDB = [5,7,9,25,43,60,62,64,83,87,95,96,99,105,174,241,519,583,838,48,39]
jobs = [("osm/stranda.json", osm), ("kartverket/addresses.json", addresses),
        ("kartverket/dtm_core_1m.npy", raster("NHM_DTM_25832", CORE_HALF, 2*CORE_HALF)),
        ("kartverket/dom_core_1m.npy", raster("NHM_DOM_25832", CORE_HALF, 2*CORE_HALF)),
        ("kartverket/topobathy_core_1m.npy", raster("NHM_DTM_TOPOBATHY_25832", CORE_HALF, 2*CORE_HALF)),
        ("kartverket/dtm_far_10m.npy", raster("NHM_DTM_25832", FAR_HALF, 4096))]
jobs += [(f"nvdb/{t}.json", nvdb(t)) for t in NVDB]
jobs += [(f"vegbilder/{y}.json", vegbilder(y)) for y in ("2019","2020","2021","2022","2023","2024","2025","2026","360_2024","360_2025","360_2026")]

def run(j):
    try: return save(RAW / j[0], j[1])
    except Exception as e: return f"FAIL {j[0]}: {str(e)[:220]}"
if __name__ == "__main__":
    with ThreadPoolExecutor(8) as ex:
        for m in ex.map(run, jobs): print(m, flush=True)
