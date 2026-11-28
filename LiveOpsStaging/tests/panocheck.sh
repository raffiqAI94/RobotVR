#!/bin/bash
# Per site: grab the surround in both modes, check every seam, measure the render rate in both modes, sweep the detector.
#   panocheck.sh <out folder> [site ...]
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; OUT="$1"; shift
SITES="${*:-adnoc civildefence police}"
state() { python3 "$ROOT/tests/ctl.py" --state 2>/dev/null | head -1; }
for site in $SITES; do
  "$ROOT/tests/wait_free.sh" > /dev/null
  echo "===== $site"
  python3 "$ROOT/tests/ctl.py" "{\"cmd\":\"site\",\"s\":\"$site\"}" > /dev/null
  for i in $(seq 1 40); do sleep 1; state | grep -q "\"site\": \"$site\"" && break; done; sleep 3
  python3 "$ROOT/tests/ctl.py" '{"cmd":"autoack","a":0}' '{"cmd":"mode","s":"manual"}' '{"cmd":"mission","s":"restart"}' '{"cmd":"centre"}' > /dev/null; sleep 3
  for mode in front full; do
    python3 "$ROOT/tests/ctl.py" "{\"cmd\":\"pano\",\"s\":\"$mode\"}" > /dev/null; sleep 2.5
    python3 "$ROOT/tests/ctl.py" --grab "$OUT/${site}_${mode}.png" --tiles > /dev/null
    python3 "$OUT/seams.py" "$OUT/${site}_${mode}_pano.png" "$mode" 4 | sed "s/^/  $mode seam /"
    python3 "$ROOT/tests/measure.py" std | sed "s/^std /  $mode /" | cut -c1-150
  done
  python3 "$ROOT/tests/ctl.py" '{"cmd":"pano","s":"front"}' > /dev/null
  timeout 90 python3 "$ROOT/tests/vision.py" sweep 2>&1 | grep -v '^\[' | sed 's/^/  /' | cut -c1-200
done
