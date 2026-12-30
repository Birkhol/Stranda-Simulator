"""Second import stage: high-resolution surface models, forest species and street panoramas.
Only surveys flagged TILGANG=1 are used; 'Sunnmøre nord 10pkt 2024' (TILGANG=2, meaning undocumented) is excluded."""
import sys, io, json, math
sys.path.insert(0, __file__.rsplit("fetch_detail.py", 1)[0])
from fetch import *
LOCK = lambda oid: {"mosaicRule": json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": oid})}
IMG2024, NDH2015 = [291504, 291505, 291506], [333275, 333277]      # each survey is split in tiles: the first of each pair covers the village, the second the west
PC = dict(core=(60, 60), fjell=(-506, -806), bygd=(264, 1900)).get(AREA)      # middle of the photographed area

def centred(service, cx, cy, half, px, extra):
    def go():
        n = px // 1024; step = 2 * half / n; out = np.empty((px, px), np.float32)
        def one(ij):
            i, j = ij; x0 = E0 + cx - half + j * step; y1 = N0 + cy + half - i * step
            out[i*1024:(i+1)*1024, j*1024:(j+1)*1024] = tile(service, x0, y1 - step, x0 + step, y1, 1024, extra)
        with ThreadPoolExecutor(5) as ex: list(ex.map(one, [(i, j) for i in range(n) for j in range(n)]))
        b = io.BytesIO(); np.save(b, out); return b.getvalue()
    return go

def sr16(layer, half, px):
    def go():
        r = get("https://wms.nibio.no/cgi-bin/sr16", params=dict(service="WMS", version="1.1.1", request="GetMap", layers=layer, styles="",
            srs="EPSG:25832", bbox=f"{E0-half},{N0-half},{E0+half},{N0+half}", width=px, height=px, format="image/png", transparent="true"))
        if r.content[:4] != b"\x89PNG": raise RuntimeError(r.text[:200])
        return r.content
    return go

def panos_houses(year, near=40, most=260):
    """Along Dalevegen the houses are spread over 17 km of road: only the panoramas next to a house are fetched, evenly thinned."""
    from pyproj import Transformer; from shapely import STRtree, Polygon, Point
    T = Transformer.from_crs(4326, 25832, always_xy=True); P = lambda g: np.array(T.transform([q["lon"] for q in g], [q["lat"] for q in g])).T - [E0, N0]
    G = STRtree([Polygon(P(e["geometry"])) for e in json.loads((RAW / "osm/stranda.json").read_text("utf8"))["elements"] if e["type"] == "way" and "building" in e.get("tags", {}) and len(e["geometry"]) > 3]); L = []
    for f in json.loads((RAW / f"vegbilder/360_{year}.json").read_text("utf8"))["features"]:
        p = f["properties"]; e, n = T.transform(*f["geometry"]["coordinates"][:2]); x, y = e - E0, n - N0
        if max(abs(x), abs(y)) < CORE_HALF - 60 and len(G.query(Point(x, y), predicate="dwithin", distance=near)): L.append((p["VEGNUMMER"], p["STREKNING"], p["DELSTREKNING"], p["FELTKODE"], p["METER"], x, y, p))
    L.sort(key=lambda q: tuple(map(str, q[:4])) + (q[4],)); L = L[::max(1, -(-len(L) // most))]; jobs, meta = [], []
    for *_, x, y, p in L:
        name = f"{year}_{p['VEGNUMMER']}_{p['STREKNING']}_{p['DELSTREKNING']}_{p['KRYSSDEL'] or 0}{p['SIDEANLEGGSDEL'] or 0}_{p['METER']:08.2f}_{p['FELTKODE']}"
        meta.append(dict(name=name, x=round(x, 3), n=round(y, 3), heading=p["RETNING"], time=p["TIDSPUNKT"], road=p["VEGNUMMER"], lane=p["FELTKODE"])); jobs.append((f"panos/{name}.jpg", lambda u=p["URL"]: get(u).content))
    (RAW / "panos").mkdir(exist_ok=True); (RAW / f"panos/meta_{year}.json").write_text(json.dumps(meta)); return jobs

def panos(year, radius, half=0):
    from pyproj import Transformer
    T = Transformer.from_crs(4326, 25832, always_xy=True)
    d = json.loads((RAW / f"vegbilder/360_{year}.json").read_text("utf8"))["features"]; jobs = []; meta = []
    for f in d:
        p = f["properties"]; e, n = T.transform(*f["geometry"]["coordinates"][:2]); x, y = e - E0, n - N0
        if math.hypot(x - PC[0], y - PC[1]) > radius and not (half and abs(x + 400) < half and abs(y - 50) < half): continue
        name = f"{year}_{p['VEGNUMMER']}_{p['STREKNING']}_{p['DELSTREKNING']}_{p['KRYSSDEL'] or 0}{p['SIDEANLEGGSDEL'] or 0}_{p['METER']:08.2f}_{p['FELTKODE']}"
        meta.append(dict(name=name, x=round(x, 3), n=round(y, 3), heading=p["RETNING"], time=p["TIDSPUNKT"], road=p["VEGNUMMER"], lane=p["FELTKODE"]))
        jobs.append((f"panos/{name}.jpg", lambda u=p["URL"]: get(u).content))
    (RAW / "panos").mkdir(exist_ok=True); (RAW / f"panos/meta_{year}.json").write_text(json.dumps(meta)); return jobs

jobs = [("kartverket/dom_img2024_core_05m.npy", centred("Prosjekt_DOM", 0, 0, CORE_HALF, 4*CORE_HALF, LOCK(IMG2024))),
        ("kartverket/dom_ndh2015_core_1m.npy", centred("Prosjekt_DOM", 0, 0, CORE_HALF, 2*CORE_HALF, LOCK(NDH2015))),
        ("kartverket/dom_ndh2015_centre_05m.npy", centred("Prosjekt_DOM", 0, 50, 512, 2048, LOCK(NDH2015))),
        ("kartverket/dom_img2024_centre_025m.npy", centred("Prosjekt_DOM", 0, 50, 512, 4096, LOCK(IMG2024))),
        ("nibio/species_core.png", sr16("SRRTRESLAG", CORE_HALF, CORE_HALF//4)), ("nibio/species_far.png", sr16("SRRTRESLAG", FAR_HALF, 2048)),
        ("nibio/height_far.png", sr16("SRRHOYDEO", FAR_HALF, 2048))]
if AREA != "core": jobs = [j for j in jobs if "centre" not in j[0] and "far" not in j[0]]
if __name__ == "__main__":
    P25, P24 = (panos("2025", 420, 1400), panos("2024", 420)) if AREA == "core" else (panos("2025", 900), panos("2024", 450)) if PC else (panos_houses("2025"), panos_houses("2024", most=60)); print("panoramas", len(P25), len(P24), flush=True)
    with ThreadPoolExecutor(3) as a, ThreadPoolExecutor(10) as b:
        fa = [a.submit(run, j) for j in jobs]; r = list(b.map(run, P25 + P24))
        for f in fa: print(f.result(), flush=True)
        print("panos ok", sum(m[:2] in ("ok", "ke") for m in r), [m for m in r if m.startswith("FAIL")][:3])
