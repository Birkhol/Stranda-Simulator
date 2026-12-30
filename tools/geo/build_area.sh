#!/bin/sh
# Every build step of the mountain square (fjell) or the valley square (bygd) or a Dalevegen square (dal1, dal2, dal3), in order, after fetch.py and fetch_detail.py. Then run merge_areas.py.
export KEEP_PANOS=1 STRANDA_AREA=${1:-fjell} PYTHONIOENCODING=utf8 PYTHONWARNINGS=ignore; P=.venv/Scripts/python
W=data/world/$STRANDA_AREA; mkdir -p $W/ground; [ -f $W/ground/index.json ] || echo '{"tile":25.6,"px":1024,"tiles":[],"base":{"cx":0,"cn":0,"half":1}}' > $W/ground/index.json      # no photographed ground up here
for s in ${2:-build_terrain build_walls build_river build_bridges build_buildings build_pads build_colours export_buildings build_props build_trees build_lines}; do echo "== $s"; $P tools/geo/$s.py || exit 1; done
[ "$STRANDA_AREA" = fjell ] && $P tools/geo/build_pistes.py
[ -n "$LANES" ] || rm -rf data/cache/panos      # unpacked photos, 70 MB each; LANES=1 keeps them while another square is built at the same time
