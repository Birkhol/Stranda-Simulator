# Visual accuracy report

## Method

Eight viewpoints were chosen along the public roads. For each, the reference is a perspective crop from a calibrated Vegbilder panorama (Statens vegvesen, NLOD). The game camera gets the same position, height, heading, pitch and field of view, and the same date and time of day with overcast weather. `tools/iterate.sh <name>` renders all views, scores them and puts them side by side in `validation/<name>/compare_1.jpg` and `compare_2.jpg`. The sheets were also inspected by eye, except the second sheet (views 05–08) of iterations 6 and 7.

**Limits of the scores.** Clouds, cars, the survey vehicle and blurred areas differ by nature, so a perfect score is impossible. Small shifts of leaves or cracks lower the similarity even when a view looks right. The numbers are useful for comparing iterations, not as a measure of photorealism.

**Not independent.** The same panoramas supply the street and facade textures, so nearby road surfaces and shop fronts match partly because they come from the same pictures. Positions, heights, trees, terrain and light are the independent part.

## Results

<!-- metrics -->
| Iteration | Colour difference ΔE | Brightness offset | Structural similarity | Fine detail (1 = photo) |
|---|---|---|---|---|
| 1 | 14.6 | +4.1 | 0.442 | 0.74 |
| 2 | 13.5 | +3.5 | 0.456 | 0.77 |
| 3 | 13.6 | +3.4 | 0.437 | 0.80 |
| 4 | 13.3 | +0.1 | 0.424 | 0.81 |
| 5 | 12.9 | +2.3 | 0.451 | 0.82 |
| 6 | 13.0 | +3.5 | 0.453 | 0.76 |
| 7 | 13.0 | +3.0 | 0.452 | 0.75 |
| 8 | 12.7 | +3.0 | 0.457 | 0.75 |
| 9 | 12.7 | +3.0 | 0.455 | 0.77 |
| 10 | 12.7 | +2.8 | 0.454 | 0.77 |
| 11 | 11.9 | +1.9 | 0.454 | 0.84 |
| 12 | 11.9 | +1.8 | 0.454 | 0.84 |
| 13 | 12.2 | +1.5 | 0.444 | 0.82 |
| 14 | 12.2 | +1.4 | 0.443 | 0.81 |
| 15 | 12.2 | +1.5 | 0.443 | 0.81 |
| 16 | 12.3 | +1.0 | 0.442 | 0.84 |
| 17 | 12.5 | +2.1 | 0.444 | 0.82 |
| 18 | 12.5 | +2.1 | 0.443 | 0.82 |

Colour difference per viewpoint:

| Viewpoint | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01_church | 17.3 | 14.9 | 15.1 | 16.5 | 14.5 | 15.8 | 14.8 | 14.0 | 14.0 | 14.1 | 13.0 | 12.9 | 12.9 | 12.9 | 12.9 | 12.8 | 13.8 | 13.8 |
| 02_main_street_west | 17.6 | 16.8 | 18.6 | 17.9 | 19.2 | 17.0 | 19.9 | 19.0 | 19.0 | 18.3 | 18.4 | 18.4 | 18.4 | 18.4 | 18.3 | 18.6 | 18.9 | 18.9 |
| 03_junction_fjord | 11.8 | 11.2 | 10.8 | 10.6 | 10.8 | 11.3 | 10.7 | 10.5 | 10.5 | 10.5 | 10.5 | 10.5 | 11.5 | 11.5 | 11.5 | 11.6 | 11.6 | 11.6 |
| 04_centre_shops | 10.8 | 11.1 | 11.0 | 13.9 | 12.2 | 10.3 | 10.5 | 9.8 | 9.8 | 9.8 | 9.8 | 9.7 | 11.0 | 11.0 | 11.0 | 10.2 | 10.2 | 10.2 |
| 05_waterfront | 16.1 | 12.2 | 11.5 | 12.2 | 11.5 | 11.5 | 11.5 | 11.5 | 11.5 | 11.5 | 11.6 | 11.6 | 11.6 | 11.6 | 11.6 | 12.0 | 12.0 | 12.0 |
| 06_retaining_wall | 15.3 | 16.2 | 17.2 | 10.4 | 10.9 | 12.6 | 12.4 | 12.4 | 12.4 | 12.4 | 10.6 | 10.5 | 10.6 | 10.6 | 10.5 | 10.9 | 10.5 | 10.5 |
| 07_upper_village | 13.0 | 11.5 | 11.3 | 11.3 | 10.8 | 11.7 | 10.9 | 10.9 | 10.9 | 11.1 | 8.8 | 8.8 | 9.0 | 9.0 | 9.1 | 9.2 | 9.4 | 9.4 |
| 08_south_road | 15.1 | 14.3 | 13.5 | 14.0 | 13.4 | 13.6 | 13.5 | 13.5 | 13.5 | 13.5 | 12.7 | 12.7 | 12.8 | 12.8 | 12.8 | 12.9 | 13.4 | 13.3 |
<!-- /metrics -->

## Assessment by eye, iterations 14, 16, 17 and 18

Iteration 18 (snow, larger map, faster drawing): both sheets inspected. The August village looks the same as in iteration 17 and the scores are practically unchanged. No reference viewpoint lies in the valley square or in snow, so **the end of Bygdavegen and the winter look have not been scored against photos**; they were only inspected in game pictures.

Iteration 17 (new trees, houses and cars): both sheets inspected. The house in view 08 now has its white walls, balcony and red-brown basement as in the photo. The tree behind the church is still too thin, the large tree in view 02 still too dark. The scores are almost unchanged: colour difference 12.5 against 12.3, detail 0.82 against 0.84. Views 05 and 08 are 7–8 units too bright. No reference viewpoint lies in the ski resort, so **Strandafjellet has not been scored against photos**; it was only inspected by eye in the game.

Both sheets of iterations 13, 14 and 16 were inspected. Iteration 16 first showed white lines on the main street that the photos do not have, and a missing bush by the church. Both were fixed before the scored run. Two faults seen in iteration 14 (grass on the road in view 07, a grass strip turned to asphalt in view 04) were fixed and checked in new pictures; iteration 15 is the scored run of the final files.

| Viewpoint | Matches | Differs |
|---|---|---|
| 01 church | shape, spire, slate, windows, fence, bench, pruned lime tree, shrubs by the wall | tree behind the church too thin and light, shrubs too small |
| 02 main street west | road, kerb with cobbles, building, lamp, row of limes | large tree too dark with too much of the building hidden, garden behind the car park; road darker |
| 03 junction and fjord | building, terrace, flower pots, crossing, road shape, fjord and mountains | curved corner window is flat, corner entrance blurred, sign turned differently |
| 04 centre shops | shop fronts, Kirstens with its curved gable, road, yellow line, cobbled gutters | goods in the shop window simplified, house behind it simplified, tower wall partly blurred |
| 05 ferry quay | shed, ramp, lane marks, kiosk, tower, mountain outline | the photo has the ferry blurred out, so it is checked against other panoramas; barrier up instead of down, less clutter, paving slightly pale |
| 06 retaining wall | road curve, path, wall, trees above it | wall too regular and clean, no plants hanging over it |
| 07 upper village | junction, bus shelter, guardrail, valley, wooded slope | rock in the slope hidden by shrubs, shop front to the right generic |
| 08 south road | road, columnar tree, guardrail, mountain, poles and wires | extra shrubs in front of the house, trees behind it too sparse |

**Scores after iteration 12 are slightly worse** (12.2 against 11.9, similarity 0.443 against 0.454). The loss is in views 03 and 04. Before, photos were projected onto walls even where they did not fit, which scores well from the very spot the photo was taken but looked smeared and misaligned from everywhere else. Straight walls and closed roofs were preferred over the score.

## Verdict

Geometry is the strongest part: roads, buildings, shoreline and mountain outlines line up with the photos in all eight views. The street surface and the photographed shop fronts come close to a photo. **The pictures as a whole can still be told apart from photographs.** Vegetation gives it away first, then buildings on side streets without photo coverage, then the lack of everyday clutter. See [known-inaccuracies.md](known-inaccuracies.md).

## Behaviour tests

`node tools/test.mjs <suite>` runs the real game in a headless browser. Results of the last run, 30 December 2026:

| Suite | Checks | Result |
|---|---|---|
| walk | speed, sprint, jump, crouch, walls, fence, stairs, ferry ramp, upper car deck and end gate, car as obstacle | passed |
| drive | 30 s trip on real roads, braking 7.3 m/s², reverse, handbrake, grip, obstacles, lights | passed |
| cars | 12 parked cars entered, seven types driven and braked, car spawner, drive over both seams between the squares, gondola ride to the top | passed |
| bridges | every bridge except Fursetbrua, which lies in a bend and has its own test: road bridges by car at 30–50 km/h, footbridges on foot, both ways | passed |
| walls | every wall of all 3,160 buildings that has free space in front | passed |
| boats | all 54 boats float and can be boarded; the six types driven, turned, stopped and reversed; out of a berth to the open fjord; breakwater, swimming, climbing out | passed |
| roads | Dalevegen and Fursetvegen by car at up to 72 km/h, end to end, both ways, 43.8 km | passed |
| ui | menu, settings, five quality levels at 960 × 540 | passed; 60 fps up to High, 48 on Ultra and 28 on Photorealistic with two other tests running at the same time |
| places | pitch is level, railing holds, no stream lies on a road (21,845 points) | passed |
| extras | free camera with Space and Ctrl, snowfall in January and rain in August, teleport, picture, minimap, fullscreen, sound levels | passed |
| flicker (`tools/zfight.mjs`) | 72 cameras; a planted fault is found in 14 of 17 views | 0 views with flicker. This time 32 cameras each in the village, the marina and the far south of Dalevegen |

Frame rate at 1920 × 1080 on an RTX 5070 Ti (production build, limited to 60 by the browser, automatic resolution scaling on; one run). Low and Medium were only measured at 960 × 540:

| Quality | Main street | Woods | Ski resort | Resolution scale |
|---|---|---|---|---|
| High (default) | 58 | 60 | 60 | 1.00 |
| Ultra | 60 | 60 | 60 | 1.00 |
| Photorealistic | 44, single hitch of 0.14 s | 60 | 60 | 0.84–0.88 |

Time to draw one frame on High at 1920 × 1080 without a frame limit, same computer, before and after the changes in log entry 52:

| Place | Before | After | Draw commands |
|---|---|---|---|
| Main street | 12.4 ms | 8.5 ms | 3,010 → 783 (1,691 when the mirror picture is drawn) |
| Woods | 8.4 ms | 4.6 ms | 2,483 → 1,568 |
| Ski resort | 4.4 ms | 2.7 ms | 879 → 374 |
| Bygdavegen, old map edge | 2.7 ms | 3.6 ms | 154 → 265; there is now a landscape where the map used to stop |

Sound was measured, not judged by ear.

## Dalevegen, Fursetvegen and the marina (30 December 2026)

- **Road line against the laser survey.** The survey shows a road as an even strip. Over the length where the strip fits the drawn road poorly (more than 0.25 m from a flat cross-section): Fursetvegen 686 m before, 40 m now, of 4.2 km. Dalevegen 464 m before, 360 m now, of 17.7 km.
- **Holes.** 173.8 km of road on the whole map checked every metre, 0 holes.
- **Marina.** Pontoons and boats were read from the 2024 surface model and the 2015 laser survey. There is no street photo of the marina among the references, so its look has **not** been compared with a photo. Boat types and colours are estimates.
- **Tunnels.** Portals and lining were modelled after road photos from 2025, looked at by eye. They are not part of the scored comparison.
- **The eight reference views** were rendered again (iteration 19) and inspected. Scores are unchanged: colour difference 12.5, similarity 0.444. The inspection found a guard rail in view 07 that had been moved onto the footpath by a new rule; the rule was corrected.
- **Speed with the larger map**, High at 1920 × 1080 without a frame limit: 5.2–5.9 ms per frame at five places (main street 5.2, woods 5.9, ski resort 5.5, Bygdavegen 5.5). Against log entry 52 the main street is faster and the open places are 1–3 ms slower. Loading takes about 15 s (12 s before), graphics memory about 4.5 GB (3.6 GB before).

## Quay, roads, lifts and Spar Svingen (30 December 2026)

- **Compared by eye** with the pictures supplied by the user: gondola, start of Bygdavegen, start of Strandvegen, the quay with the stone chair, Spar Svingen, the junction by Esso. These pictures were only looked at; nothing from them is used in the game.
- **Lifts.** Smallest distance from rope to ground, checked along every lift: 5.5 m on Roaldheisa, where cabins reach 5.25 m down, 5.2 m on Fursetheisa, where chairs reach 3.55 m, and 3.1–3.5 m on the drag lifts.
- **Holes.** 173.8 km of road checked, 0 holes.
- **The eight reference views** were rendered again (iteration 20) and inspected. Scores are unchanged: colour difference 12.5, similarity 0.443.
- **Flicker.** 72 cameras, none with fighting surfaces.
- **Speed.** Measured while another game was running on the same computer, so only the comparison counts: main street 8.5 ms per frame for the published version, 10.9 ms for this one. About 1.5 ms of the difference is traffic and people, which can be turned down in the settings.
