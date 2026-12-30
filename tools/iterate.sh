#!/bin/bash
# One comparison iteration: renders all reference viewpoints (two browsers side by side) and scores them. usage: [URL=http://localhost:5181] tools/iterate.sh iter4
set -e; cd "$(dirname "$0")/.."; T=$(mktemp -d); T=$(cygpath -m "$T" 2>/dev/null || echo "$T")
.venv/Scripts/python -c "import json,sys; V=json.load(open('validation/refs/views.json')); [json.dump(V[i::2], open(f'{sys.argv[1]}/v{i}.json','w')) for i in (0,1)]" "$T"
for i in 0 1; do node tools/shot.mjs "$T/v$i.json" "validation/$1" --w 1200 --h 675 --url "${URL:-http://localhost:5180}" > "$T/o$i.txt" 2>&1 & done; wait; grep -h "fps\|TIMEOUT\|PAGE" "$T"/o?.txt | cut -c1-160
.venv/Scripts/python tools/compare.py validation/refs "validation/$1" "$1"; .venv/Scripts/python tools/patches.py validation/refs "validation/$1"
