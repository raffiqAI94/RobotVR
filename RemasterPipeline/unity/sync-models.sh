#!/bin/bash
# Copy rebuilt Blender exports into Unity: <blender_out>/<id>/<id>.fbx + manifest.json → Assets/.../Art/Models/<id>/.
# Overwrites only the FBX and manifest bytes; existing .meta files (GUIDs, importer settings) are kept. New ids are
# created as new folders (Unity writes their .meta on the next import).
#   sync-models.sh <blender_out_dir> [id ...]
set -euo pipefail
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
case "$DEV" in */TatweerXR_Remaster) ;; *) echo "refusing: $DEV is not the remaster dev checkout"; exit 2 ;; esac
SRC="${1:?blender output dir}"; shift
DST="$DEV/Assets/TatweerXR/Remaster/Art/Models"
ids=("$@")
[ ${#ids[@]} -eq 0 ] && for d in "$SRC"/*/; do n="$(basename "$d")"; [[ "$n" == _* ]] || ids+=("$n"); done
for id in "${ids[@]}"; do
  [ -f "$SRC/$id/$id.fbx" ] || { echo "skip $id (no fbx)"; continue; }
  mkdir -p "$DST/$id"
  cp "$SRC/$id/$id.fbx" "$DST/$id/$id.fbx"
  cp "$SRC/$id/manifest.json" "$DST/$id/$id.manifest.json"
  echo "synced $id"
done
