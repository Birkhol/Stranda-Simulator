"""Shared geographic constants for the import pipeline.

World frame: EPSG:25832 (ETRS89 / UTM 32N) + NN2000 heights.
Local frame: x = E - E0, y = height, z = -(N - N0).  One unit = one metre (UTM grid).
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
import os
# Six detailed squares are built by the same scripts, each in its own local frame: "core" (the village), "fjell" (Strandafjellet ski resort) and "bygd" (the valley south of the village, with the last part of Bygdavegen); "dal1", "dal2" and "dal3" follow Dalevegen (Fv60) southwards to its end, and dal1 also holds the end of Fursetvegen. STRANDA_AREA picks one; merge_areas.py joins them.
AREA = os.environ.get("STRANDA_AREA", "core")
PUB = ROOT / "public" / "world"                      # what the game loads
CENTRES = dict(core=(0.0, 0.0), fjell=(-4944.0, -1024.0), bygd=(1536.0, -4944.0), dal1=(-2560.0, -5968.0), dal2=(-1904.0, -10912.0), dal3=(-1600.0, -15856.0)); AREA_C = CENTRES[AREA]      # centre of the square in the game's frame (keep in step with AREAS in src/core/geo.ts)
RAW = ROOT / "data" / ("raw" if AREA == "core" else f"raw_{AREA}"); DER = ROOT / "data" / ("derived" if AREA == "core" else f"derived_{AREA}"); OUT = ROOT / "data" / "world" / AREA
GROUND = PUB / "ground" if AREA == "core" else OUT / "ground"      # photographed ground exists in the village only
FAC = PUB / "facades" if AREA == "core" else OUT / "facades"
for _p in (RAW, DER, OUT): _p.mkdir(parents=True, exist_ok=True)
HSTEPS = dict(core=.0125, fjell=.0195, bygd=.0195, dal1=.025, dal2=.025, dal3=.025); HSTEP = HSTEPS[AREA]      # metres per height unit in height_core.webp (16 bit, from -20 m): the mountains need more range
E0, N0 = 393500.0 + AREA_C[0], 6910200.0 + AREA_C[1]           # local origin; the village's is ~65 m from Stranda church
CORE_HALF = 2560                       # core tile: 5120 m square, 1 m source data (keep in step with CORE in src/core/geo.ts)
FAR_HALF = 20480                       # far terrain: 40.96 km square, 10 m source data
OSM_BBOX = dict(core=(62.2830, 6.8900, 62.3345, 6.9990), fjell=(62.2730, 6.7990, 62.3220, 6.9030), bygd=(62.2385, 6.9180, 62.2895, 7.0320), dal1=(62.2289, 6.8464, 62.2789, 6.9536), dal2=(62.1847, 6.8621, 62.2347, 6.9692), dal3=(62.1405, 6.8711, 62.1904, 6.9780))[AREA]   # south, west, north, east
