#!/usr/bin/env bash
# TatweerXR remaster: rebuild the people kit (texture sets + the three upgrade-in-place characters).
#
#   RemasterPipeline/blender/recipes/people/build_people.sh <out_dir>      (e.g. RemasterPipeline/out/blender)
#
# 1. tools/make_textures.py (python3 -I) writes the skin_/eye_/fabric_ sets to RemasterPipeline/out/materials/<id>/.
# 2. technician_adnoc.py, rescue_specialist.py, traffic_officer.py, each in a fresh background Blender 4.5, strictly one
#    after the other at the lowest CPU/IO priority with 4 threads; before each Blender the script waits until no other
#    background Blender runs on the machine (shared workstation, production robot node).
# Outputs <out_dir>/people.<name>/ (FBX, .blend, manifest.json, flat and textured Workbench previews). A recipe exits 1
# when a hard check fails (envelope / robot-band footprint / triangles / materials / floating parts).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../../.." && pwd)"
BLENDER="${BLENDER:-$ROOT/Tools/blender-4.5.17-linux-x64/blender}"
OUT="${1:?usage: build_people.sh <out_dir>}"
mkdir -p "$OUT"
cd "$ROOT"
nice -n 19 ionice -c 3 python3 -I "$HERE/tools/make_textures.py"
FAILED=0
for r in technician_adnoc rescue_specialist traffic_officer; do
  while pgrep -f '^[^ ]*/blender --background' >/dev/null; do sleep 5; done
  if nice -n 19 ionice -c 3 "$BLENDER" --background --factory-startup -t 4 --python-exit-code 1 \
       --python "$HERE/$r.py" -- --out "$OUT" > "$OUT/_people_$r.log" 2>&1; then
    echo "OK    $r  $(grep -m1 '^ASSET' "$OUT/_people_$r.log" | cut -c1-160)"
  else
    echo "FAIL  $r  (log: $OUT/_people_$r.log)"; FAILED=1
  fi
done
exit $FAILED
