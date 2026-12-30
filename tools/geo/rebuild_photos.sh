#!/usr/bin/env bash
# Panorama stages: download -> poses -> street orthophoto -> facades -> meshes
set -eo pipefail; cd "$(dirname "$0")/../.."; PY=.venv/Scripts/python
$PY tools/geo/fetch_detail.py | tail -2; $PY tools/geo/calibrate.py; $PY tools/geo/build_ground.py; $PY tools/geo/mask_ground.py; $PY tools/geo/build_base.py; $PY tools/geo/extend_ground.py; $PY tools/geo/build_lines.py; $PY tools/geo/build_buildings.py; $PY tools/geo/build_colours.py; $PY tools/geo/export_buildings.py
