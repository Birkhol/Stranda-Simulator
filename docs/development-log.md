# Development log

All dates 29 December 2026 (one long session).

1. **Research.** Checked what is open. Norge i bilder, AR5 and one laser survey ruled out for licence reasons. Vegbilder 360° (NLOD) chosen as photo source.
2. **Import.** Terrain, surface models, OSM, NVDB, addresses, SR16 and road panoramas downloaded.
3. **Calibration.** 1,330 panoramas aligned by matching the photographed skyline to the measured one; 1,116 are good enough to use (median skyline error 0.2°).
4. **Renderer.** Adaptive terrain, cascaded shadows with reversed depth, physically based sky, mirrored fjord, five quality levels.
5. **Buildings.** Roofs fitted to the surface model, facades projected from panoramas, church and quay modelled by hand from triangulated points.
6. **Gameplay.** Walking, collisions, car with suspension, tyre and gearbox model, sound, interface, developer tools.
7. **Iterations 1–2.** Trees, tones, roads, retaining walls. Fixed: jump cancelled, player stuck on ramps, wheelspin, menu reopening.
8. **Bridges and river.** The driving test stopped at Strandvegen because terrain models leave out bridge decks. 12 decks added from the surface model. River surfaces added with slope-driven flow.
9. **Iteration 3.** Street photo rebuilt with feathered masks. Found by eye: lamps lit nothing (reversed `smoothstep` limits), mountains cast no large-scale shadow, black line on the horizon.
10. **Iteration 4.** Mountain shadow map from the measured terrain, lamps and headlights without shader recompilation, horizon fixed, walls no longer pierced by terrain. Missing woods traced to leafless trees in the 2024 survey; 2015 laser and photo skylines merged in.
11. **Iterations 5–8.** Village trees corrected twice after the merge made them worse, sky contrast adjusted, five pruned lime trees located from photos, ground colour continued past the edge of the photographs.
12. **Walls.** Charging all 10,020 testable walls found two that let the player in. Cause: image matching pulls eaves down towards the ground, on 82 buildings even below it. Roof pitch is now eased where needed (473 buildings) and no wall lets the player through.
13. **Iteration 9.** Buildings rebuilt, asphalt grain added where ground colour is continued past the photographs.
14. **Bridges again.** The road trip failed in some runs only. Tracing showed a 41 cm lip where Strandvegen meets its bridge: the deck end had been forced down to a dip in the terrain model. The earlier pass had been luck. Decks now keep their measured height and have an approach that eases into the road. One footbridge had been placed on treetops and is now marked as estimated; the marina gangways now reach their pontoons. The new `bridges` test fails on the old data (118 m/s² jolt) and passes on the new.
15. **Iteration 10.** Final comparison on the production build's code, all test suites passed.
16. **Iterations 11–12.** Denser and darker trees, shrubs and garden trees placed from photos, undergrowth, rock at road cuttings, restaurant terrace, wooden poles and wires.
17. **Roofs.** Each house now gets one joined roof instead of overlapping parts. While checking it, roof halves were found 0.4 m apart at the ridge (median): the slopes were stored with three decimals and then multiplied by coordinates of several hundred metres. They now keep full precision.
18. **Wall photos.** For each wall the true wall plane is found by comparing several photos, one photo is the master and others only fill what it cannot see. Photos that do not match the modelled wall are rejected, sky and neighbours along the edges are removed.
19. **Doors.** One floor level per building. A door sits at ground level or gets a landing, steps and handrails.
20. **Flicker.** The water reflection and the lower quality levels used a 24-bit depth buffer, too coarse for this map size; all use 32-bit now. Doubled wall and trim surfaces removed, road paint and kerbs lift slightly with distance.
21. **Yellow lines.** Paint in the street photos jumped sideways between photos (95th percentile 0.6 m per metre). It is removed and redrawn as one smooth line per road, fitted to the photographed paint.
22. **Car.** Front and rear bumper, end panels, wheel arches, sills, handles, wipers and exhaust added, also on parked cars.
23. **Ferry ramp.** Walking aboard stalled for a second in a 20 cm gap between quay and ramp. A hinge plate closes it.
24. **Road paint.** Three older faults found while checking the yellow line: 84 of 426 street photo tiles (west and south) had never been shown because the coarse picture did not reach them; paint outside the photos was lit from below and looked almost black; surveyed white edge lines were drawn along the middle of the road. All fixed.
25. **Iterations 13–15.** Scored comparison after each round. See the accuracy report for why the score fell slightly.
26. **Larger map.** Detailed area widened from 4.1 × 4.1 to 5.12 × 5.12 km: 1,970 buildings (was 1,634), 702 roads, 17 bridges, 77 retaining walls.
27. **Ground in stages.** Raw, walls, river, pads. Earlier the steps overwrote each other's result, which is why water and road disagreed.
28. **Rivers.** Beds are cut below the water, streams go into culverts at roads. No water on roads, no ground through the water.
29. **Sunken buildings.** 35 on the larger map, 1 left, and that one is a real dug-in terrace.
30. **White lines** drawn as one smooth line per side, 13 zebra crossings straightened. The photo comparison then showed false lines on the main street: pale cobbled gutters had been taken for paint. Paint is one clean stripe and cobbles are a wide speckled band, so 2.5 km was thrown out again.
31. **Kirstens butikk, Mona and the ferry** modelled by hand from triangulated photo points.
32. **Walls against roofs.** 188 walls (1.1 km) had a top that did not meet the roof above, because a sliver of a neighbouring roof decided the height. Now 2 walls (6 m). 344 missing wall pieces between roof levels added.
33. **Bushes in houses.** The undergrowth step took tall roofs for tree canopy and rooted 7,766 bushes inside buildings, some poking through walls. Removed.
34. **Bridges.** Two new bridges ended in a drop because the river bed was cut below the road behind the abutment. Decks now reach across the bed.
35. **Stalling on flat floors.** The physics engine now and then reported a wall on a large flat surface, and the player stopped. Found on the ferry deck, fixed for all surfaces.
36. **Iteration 16.** Scored and inspected by eye.

37. **Strandafjellet.** A second 5.12 × 5.12 km square with the same detail, 1 m terrain, 650 buildings, 399 road pieces and 8 bridges. The world is now 2,594 buildings, 956 road pieces and 25 bridges. Both squares go through the same scripts and are joined at x = −2472.
38. **Ski resort.** Seven lifts from OpenStreetMap. 46 of 50 tower heights are measured in the height survey. The gondolas on Roaldheisa move all year and can be ridden; chairs and tow bars hang only from December to April. Turf roofs, gravel service tracks and straw-coloured mountain grass added.
39. **Trees.** Slimmer, irregular crowns, finer leaves at middle distance, softer shading, smooth change between near and far versions.
40. **Side-street houses.** Rendered basement storey, wide living-room windows, balconies with railings (892), door canopies (about 880), downpipes and trim colours. Wall colours sampled from photos were too dark (white houses stored as grey) and are corrected.
41. **Start-up** 32 s → 12 s: shaders are compiled in parallel.
42. **Cars.** Seven body types instead of one, each with its own size, weight and engine: crossover, hatchback, estate, electric sedan, SUV, van, pickup. Any parked car can be driven; the car you leave stays where it is.
43. **Car spawner** in the developer tools, with type and colour. It looks for free, level ground in front of the viewer.
44. **Faults found by the tests.** The developer tools crashed on opening after the spawner was added. The handbrake had stopped working when brakes were scaled by weight. Surveyed guard rails ran across the road at two bridges in the new square. On the bend at Fursetbrua the generic bridge railing stood in the lane; surveyed bridge railings are now used where they exist. All fixed. A first version of the guard rail rule cut a real rail in view 07; the photo comparison showed it and the rule was narrowed.
45. **Iteration 17.** Scored and inspected by eye.
46. **Ringstadbrua and other short bridges.** The bridge on the main street had been cut away with the river bed. Short bridges that both height surveys show as solid ground now stay part of the terrain, and the water runs through an opening under the road.
47. **Free camera.** Space goes up, left Ctrl goes down.
48. **Winter.** Snow above a monthly snow line, groomed ski runs, ploughed roads, bare broad-leaved trees, falling snow. Rain and snow had been invisible because the drops faced away from the camera; found in a picture and fixed.
49. **The valley in the south.** A third square, so that Bygdavegen continues to its end, about 600 m south of the old edge, with Uksabrua. A test drive over the whole new stretch found trees standing at and on the asphalt; trunks are now kept off the roads everywhere.
50. **Building mask.** All squares had shared one cached mask of building outlines, so tree cover at the resort was filtered with the village's houses. Each square now has its own, and the resort was rebuilt.
51. **Disk space.** 105 GB of unpacked street photos removed (the originals remain). The scripts now delete them when they finish.
52. **Frame rate.** Static objects are joined into larger pieces, distant shadow maps take turns, the mirror picture is skipped when no water is visible, terrain and distant trees are drawn after what hides them, and distant forest is thinned. Thinning to 30 % was visible across the fjord and was changed to 65 %.
53. **Iteration 18.** Scored and inspected by eye; all test suites passed.
54. **Blurred road.** Ground photos that could not be fetched, for example because the server was restarted, were never asked for again, and the road stayed blurred. They are now retried, and all of them are kept in memory so that no connection is needed after loading. Tested by cutting the connection.
55. **Changing the graphics quality** removed the special shading of many surfaces and left the light colour wrong until the sun moved. Both fixed; the picture is now the same after changing back and forth.
56. **Dalevegen and Fursetvegen complete.** Three new squares. Dalevegen (Fv60) goes on 13 km south to Ljøtunnelen, Fursetvegen (Fv5922; OpenStreetMap gives its old number as 81) to its end. The world is now 3,160 buildings, 1,276 road pieces and 41 bridges.
57. **Tunnels.** Røyrtunnelen (440 m) can be driven through. Ljøtunnelen (3.7 km) leads out of the map, so its first 60 m are open and then closed by a barrier. Portals measured in the 2024 surface model, inside after road photos from 2025.
58. **Marina.** Pontoons had been part of the ground, as ridges of rock with bushes on them. They now float. Five pontoons, 28 finger piers and 54 boats stand where the surveys of 2024 and 2015 show them; one pontoon is missing in OpenStreetMap.
59. **Boats.** Six kinds, all drivable: buoyancy at fifteen points of the hull, a hump before planing, thrust that turns with the outboard. Tests found boats that spun round, rolled over in full turns or climbed onto each other; all three fixed.
60. **Swimming.** The player floats and can climb out onto pontoons, boats and shore.
61. **Roads driven end to end by an automatic driver.** It found a 2 m dip in Dalevegen where the laser survey had cut a stream through the road, and retaining walls and guard rails standing in the lane on Fursetvegen. A scan of all roads found twelve more dips. Dips are filled; walls, rails and signs are moved to the road edge. Two walls had been surveyed as an outline, front and back, and the back had lifted the road by up to 1.4 m.
62. **Road lines moved onto the real road.** On Fursetvegen the line in OpenStreetMap ran up to 2 m beside the road bed in the laser survey, so the asphalt lay partly on the bank. Main roads without street photos are now moved onto the surveyed bed, at most 2.5 m. On Fursetvegen the length with a poor fit fell from 686 m to 40 m.
63. **Loading.** Finding the nearest road tried every road piece and took 7 s with the larger map. It now uses a grid.

64. **Bygdavegen and Strandvegen.** At the start of both roads the ground, a retaining wall and the guard rail stood in the lane. Walls that carry a road are now moved out of the lane (at most 0.6 m) and kept below its edge, the hill is cut back to the surveyed road width, and guard rails follow the road at an even height.
65. **The quay in the centre.** The square built out into the fjord, with the black stone chair, flower boxes and tables, and the floating timber dock beside it. Plan from OpenStreetMap and the 2024 surface model, details from six road panoramas and the pictures supplied by the user.
66. **Spar Svingen** is built by hand after the supplied picture and road panoramas. The tree at the junction by Esso is gone.
67. **Lifts.** New gondolas, chairs and T-bars. The rope had been drawn too low between two towers, so carriers went through the ground. Where the sagging rope came too close to the ground, the nearest tower is raised (2 times) or a tower is added (22, most on the drag lifts); a test now checks every lift along its whole length.
68. **Snow on the small roads** at the resort. Forest outside the detailed squares had turned completely white in winter and showed as a pale square on the hillside; the crowns now stay dark.
69. **Cars.** Twelve body types instead of seven, with modelled lamps, grilles, wheels, glass and interiors.
70. **Traffic and people.** Cars keep right, hold the speed limit, slow for bends, give way at bigger roads and stop for the player. People walk in the centre, along Storgata, Hevsdalsvegen, Moevegen, Langlovegen and around Mona. A test found that a driver squeezed past somebody standing in the lane with 15 cm to spare; drivers now stop about 4 m away.
71. **Fishing.** Cast, wait, strike and tire out the fish. Ten species, by water, depth and month: salmon and trout in Storelva, small brown trout in the tarns, cod, saithe, pollack, mackerel and others in the fjord.
72. **Skiing.** Carving, tuck, plough, jumps and falls, the lifts on skis, and a timed slalom.
73. **Free camera.** Shift starts at the old speed and grows to about three times that.
74. **Memory.** Shapes that never change are dropped from main memory once the graphics card has them (about 250 MB). Old shadow maps are released when the quality is changed, and an error in the first frame after such a change is fixed.
75. **Iteration 20.** Scored and inspected by eye; all test suites passed.
76. **People, second version.** Sculpted heads with eyelids, nose, lips and ears, frayed hairlines, beards, glasses, hands with fingers, and five kinds of clothing with folds, quilting, knitting, zips, hoods and laces. Fourteen looks instead of seven, each person with their own face shape. They look at the player, at the one they walk with, or at a phone while they wait. Three levels of detail; 44 people cost about 0.1 ms per frame in the centre.
77. **Flips.** W turns forwards and S backwards in the air. A key held since before the take-off does not count, so that a tuck does not become a somersault. Landing more than about 60 degrees off means a fall.
78. **Big jumps** with tables of 10, 16 and 22 m beside Fursetheisa. The sizes were found by simulating the same physics on the measured slope; tests ride all three, rolling and in a tuck.
79. **Spins.** A and D turn about four times as fast in the air. Let go early and the body straightens up; let go after a quarter turn and it carries on round until the skis point forwards. The turn is counted (180, 360, 540).
80. **Arms on skis.** Double poling, pole plants, carving, tuck, balance in the air, drawn in for spins and flips, giving way on landing. A damped spring carries the hands from one position to the next, and the upper arms are now there too.
81. **Rails.** A box, a straight rail, a rainbow rail and a kinked rail in a line of their own beside the jumps, each with a small ramp. Tests slide every one of them, straight and sideways.
82. **People and your car.** The car no longer stops dead against somebody. Slowly it nudges them aside; from about 7 km/h they are thrown as a loose body, lie still a few seconds, get up and walk back to the street. No blood. Four in ten adults see the car coming and step aside; children always do.
83. **Visit counter.** GoatCounter in `index.html`; it does not count visits on localhost.
84. **House by the shore** on Strandvegen, by Hagenesvegen. OpenStreetMap lacks it, so it was never built. Place, outline and heights come from the 2024 surface model, the look from a street picture supplied by the player. The tree and bushes the survey had put inside it are left out.
85. **House by the shore, corrected** after the pictures in its rental listing, which were only looked at: grey render, blank north wall, porch, wire railing, open space under the terrace, deck with rope fence and steps to the rocks.
86. **Inside the house by the shore.** Outer walls with real openings, glass, open doors, stairs and two floors of rooms: hall, living room with stove and kitchen, laundry under the stairs, two bathrooms, four bedrooms, lounge and terrace. Rooms, colours and furniture follow the rental listing's pictures, which were only looked at; the art on the walls is made up. The rooms are drawn only within 90 m, ceiling lamps light the room the player is in, and rain stops indoors. A scripted walk goes through both road doors, most rooms, the stairs, the deck and the terrace.
87. **Steep stairs.** Walking up anything steeper than 39 degrees used to brake the player almost to a stop. That limit now lies near 48 degrees.
88. **One road surface.** The jumpy look came from street photos stitched together, old paint included. Paved ground is now drawn as one asphalt everywhere and all road markings are drawn as clean lines. Yellow lines mapped twice are drawn once.
89. **Storelva joined up.** The map data has no water outline for about 1.1 km above Osbrua. The stream line fills the gap, 8 m wide and laid in the measured gully.
90. **Ferry quay.** The ground in front of the ramp is levelled, the odd slab is gone, and neither cars nor walkers use the road on to the ferry.
91. **Crossings closer than 7 m** to each other are merged, which removes the double stripes at Esso. Fewer people walk on small roads.
92. **Deck stairs** of the house by the shore now reach the ground.
93. **Places rebuilt after the player's pictures:** Esso, Stranda ungdomsskule, Strandahallen, Stranda vidaregåande, the gravel pitch, Norsk Sjømat and Orkla in Svemorka, Grilstad, the garden at the end of Bygdavegen and Roaldspaviljongen. Outlines come from OpenStreetMap and heights from the 2024 surface model. `tools/geo/places.py` holds their ground surfaces, cleared trees and parked cars.
94. **Junction at Esso.** Street photos smeared over the verges, mound and traffic island are left out within about 70 m; mapped grass shows instead.
95. **Flicker in hand-built places.** Two materials in the same plane flickered, most of all inside the house by the shore and on its door frames. `kit.ts` now swells each material by a hair more (0.2 mm) than the one before it. Polygon offset was tried first and dropped: with a reversed float depth buffer it grows out of hand on large faces close to the camera. `tools/zfight.mjs --views` checks chosen viewpoints.
96. **Guard rails.** The import joins rails whose ends nearly meet (22), drops rails the survey has twice (12) and opens them where a drive or side road comes out (11).
97. **Stranda ungdomsskule.** The tower stands by itself in brick all over; the front has new windows and colour fields. The stairwell along the front and the sunken lane beside Strandahallen come from the 2024 survey. The glass link between the two, its porch and canopy, and the paved yard follow the player's pictures.
98. **Tegane 10** is built by hand (`tegane.ts`).
99. **Traffic.** A car that has waited long no longer drives through the one in front, and no car moves into another. 15 simulated minutes in three places gave one touch of 13 cm.
100. **Facade pages** of the other areas are no longer counted as the village's own, which had made the import store them twice.
