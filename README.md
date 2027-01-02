# Stranda, 1:1

A first-person digital twin of the village of Stranda (Møre og Romsdal, Norway) that runs in a desktop browser. One unit is one metre. Terrain, roads, buildings, trees, lamps, signs and walls come from open Norwegian geodata; street and facade textures come from calibrated 360° road photos.

The detailed area is six squares of 5.12 × 5.12 km that overlap: the village, Strandafjellet with the ski resort to the west, the valley to the south where Bygdavegen ends, and three along Dalevegen (Fv60) to the portal of Ljøtunnelen, which also hold the end of Fursetvegen (now Fv5922, the old Fv81). The marina has 54 boats of six kinds, and all of them can be driven anywhere on the fjord. In winter there is snow above the snow line: choose a month in the settings. Measured mountains and fjord continue to 41 × 41 km.

**Play in the browser:** https://birkhol.github.io/Stranda-Simulator/ (first visit downloads a few hundred MB). Every push to `main` that changes the game publishes it again, see `.github/workflows/pages.yml`.

## Run

Needs [Node.js](https://nodejs.org) 20.19 or newer and [Git LFS](https://git-lfs.com). The large map files are stored with Git LFS; without it the game cannot load the map (`git lfs pull` fetches them afterwards).

```
git lfs install
git clone https://github.com/Birkhol/Stranda-Simulator.git
cd Stranda-Simulator
npm install
npm run dev        # http://localhost:5180
npm run build      # type check + production build in dist/
npm run preview    # serve the build on port 5181
```

Needs a desktop browser with WebGL2 and a dedicated graphics card for High and above. Low and Medium exist for weaker machines, but only an RTX 5070 Ti has been tested.

## Controls

| Key | Action |
|---|---|
| W A S D, mouse | walk and look, drive, or steer a boat (S is astern) |
| Shift / Space / C | run / jump (handbrake in the car) / crouch |
| F | take out the fishing rod: hold the left mouse button to cast, reel in with it, right button to strike and to keep the rod up |
| K | put on or take off skis where there is snow: W pushes or tucks, A and D turn, S brakes, Space jumps, E boards a lift, R restarts the slalom or goes back above the jumps. In the air W is a front flip and S a back flip; let go to land. A and D spin; ski up a small ramp to slide a rail, and turn sideways on it with A or D |
| E | get into any parked car or moored boat, get out again, climb out of the water, or ride the gondola lift |
| Free camera (switched on in F2) | W A S D and mouse, Space up, left Ctrl down, Shift faster the longer it is held |
| L | headlights, or navigation lights on a boat |
| M / H | minimap / hide the interface |
| P | save a picture |
| F2 | developer tools: teleport to latitude/longitude, heading, height, field of view; put a car or a boat in front of you |
| G | with the developer tools open: a new random car in front of you |
| Esc | settings: time, date, weather, graphics, sound, mouse |

## Layout

| Path | Content |
|---|---|
| `src/world` | terrain, buildings, vegetation, water, river, bridges, walls, quay, landmarks, street objects. Built by hand from photos: `quay.ts`, `ferry.ts`, `stadium.ts` (Mona), `kirstens.ts`, `pier.ts`, `spar.ts`, `shorehouse.ts`, all on the helper `kit.ts`; and `esso.ts`, `schools.ts`, `svemorka.ts`, `grilstad.ts`, `garden.ts`, `roalden.ts`, `tegane.ts` on the larger helper `block.ts`, gathered in `places.ts` |
| `src/env`, `src/render` | sun position, sky, weather, shadows, post-processing |
| `src/world/lifts.ts` | ski lifts, stations and moving cabins |
| `src/vehicle/carModel.ts` | the twelve car types (`SPECS`): size, weight, engine, share among parked cars; bodies are shaped in `carBody.ts` |
| `src/life` | traffic and people |
| `src/play` | fishing and skiing |
| `src/vehicle/boatModel.ts`, `boat.ts`, `src/world/marina.ts` | the six boat types (`BOATS`), how they float, plane and steer, wake and spray; pontoons and moored boats |
| `src/world/tunnels.ts` | Røyrtunnelen and the first part of Ljøtunnelen |
| `src/player`, `src/vehicle`, `src/physics`, `src/audio`, `src/ui` | gameplay |
| `src/core` | coordinates, settings, asset loading |
| `tools/geo` | Python import pipeline (raw geodata → `public/world`) |
| `tools/shot.mjs`, `compare.py`, `iterate.sh` | automated photo comparison |
| `tools/zfight.mjs` | finds flickering surfaces (z-fighting) from 72 cameras; `--control` plants a fault to prove it works, `--ground` checks paint and kerbs against the coarse far terrain; `--cx -5400 --cn -1800` scans the ski resort |
| `tools/geo/pixel.py` | looks up where a pixel in a road photo is on the map |
| `tools/test.mjs` | behaviour tests: `life` (traffic and people), `knock` (people hit by the car), `fish` (`--part 0/3`), `ski` (`--part 0/5`), `lifts`, `look` (same picture after changing quality), `walk`, `drive`, `cars` (parked cars, developer tools, all types, seam, lift; `--part 0/4` to split), `ui`, `extras`, `bridges` (every bridge, both ways), `walls` (every wall of every building, `--part 0/4` to split), `places` (stadium, no stream on a road), `boats` (every boat type, out of the marina, swimming), `roads` (all of Dalevegen and Fursetvegen by car, both ways, `--part 0/4` to split) |
| `data` | downloads and intermediate results, not needed to run the game |
| `docs` | accuracy report, development log, known inaccuracies, sources and licences |

## Coordinates

EPSG:25832 (UTM 32N) with NN2000 heights. Local origin E 393500, N 6910200: `x = E − 393500`, `y = height`, `z = −(N − 6910200)`.

## Rebuild the world

Only needed to change the map: the finished map is in `public/world`. The downloads and intermediate results take about 20 GB in `data`, which is not in the repository. Python packages: `python -m venv .venv`, then `.venv/Scripts/python -m pip install -r tools/geo/requirements.txt`.

Order of the scripts in `tools/geo`, run with `.venv/Scripts/python`: `fetch`, `fetch_detail`, `calibrate`, `roofs`, `build_terrain`, `photo_canopy`, `build_terrain` (again, now with the merged canopy), `build_walls`, `build_river`, `build_bridges`, `build_ground`, `mask_ground`, `build_base`, `extend_ground`, `build_trees`, `build_buildings`, `build_pads`, `build_colours`, `export_buildings`, `build_props`, `build_lines`, `fetch_textures`. The ground goes through four stages (raw, walls, river, pads), kept apart by `stage.py`, so a later step never changes the input of an earlier one. `build_pads` lowers the ground where it stood above the walls of a building. `build_trees` reads the finished buildings to keep bushes off the walls, so run it once more if the buildings change. Run `check_bridges.py` after `build_bridges`: it fails if a wheel would meet a step. Run `check_roads.py` after the join: it fails if a road lies below the surveyed ground. The mountain square uses the same scripts with the environment variable `STRANDA_AREA=fjell`, plus `build_lifts` and `build_pistes` (ski runs), and the valley square with `STRANDA_AREA=bygd`. `sh tools/geo/build_area.sh <area>` runs everything after `photo_canopy`. `merge_areas.py` then joins all squares from `data/world` into `public/world`; always run it last. The photo stage takes about 8 minutes, the others seconds to a minute.

`data/cache` can be deleted at any time; it is rebuilt when needed. Unpacked panoramas take about 70 MB each, so the scripts delete them again when they finish; `KEEP_PANOS=1` keeps them between steps.

The outer squares (`fjell`, `bygd`, `dal1`, `dal2`, `dal3`) are built with `sh tools/geo/build_area.sh <square>` after `STRANDA_AREA=<square>` runs of the fetch, `calibrate`, `roofs`, `build_terrain` and `photo_canopy` steps. `build_tunnels.py`, `build_marina.py` and `build_play.py 0.0195` (rivers, lakes and ski runs for fishing and skiing) write their own files. `merge_areas.py` always comes last and joins everything; `check_roads.py` then looks for holes in the roads.

## Licences

- **Map data, photos and textures** keep the licences of their sources: Kartverket (CC BY 4.0), © OpenStreetMap contributors (ODbL, share-alike for databases derived from it), Statens vegvesen NVDB and Vegbilder (NLOD), NIBIO SR16, Poly Haven (CC0). Details in [docs/data-sources.md](docs/data-sources.md). Keep the credits when you share the project.
- **Code:** no licence has been chosen yet, so all rights are reserved.
