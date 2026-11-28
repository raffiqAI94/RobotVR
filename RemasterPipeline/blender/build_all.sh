#!/usr/bin/env bash
# TatweerXR remaster: rebuild every Blender asset (recipes/adnoc/*.py, recipes/kit/*.py) deterministically.
#
#   RemasterPipeline/blender/build_all.sh <empty_or_new_out_dir>
#
# * Shared workstation (production robot node runs here): every Blender runs at the lowest CPU/IO priority
#   (nice -n 19, ionice -c 3), with at most 4 threads (-t 4) and strictly ONE Blender process at a time.
# * UV check: manifests record uv_stretched_area per mesh; >1% on a LOD0 is a problem (V-003).
# * Each recipe runs in its own fresh background Blender (--factory-startup, --python-exit-code 1) and writes
#   <out>/<asset_id>/{<asset_id>.fbx,.blend,manifest.json,*_preview.png,...}. A recipe fails (non-zero exit) when
#   its asset breaks a hard limit (box, diagonal, triangle range, material library, floating parts).
# * The library self-test (test_lib.py: calibration cube + libtest) goes to <out>/_test/.
# * Logs and build_summary.json go to <out>/_build/. The script exits 1 if any recipe failed.
# * The output directory must be empty or not exist (nothing is ever deleted or overwritten).
# * Determinism: manifests record geometry_sha256 per LOD; two builds of the same sources give identical
#   manifests (FBX/.blend files carry timestamps, so compare manifests, not file bytes).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
BLENDER="${BLENDER:-$ROOT/Tools/blender-4.5.17-linux-x64/blender}"
OUT="${1:?usage: build_all.sh <empty_or_new_out_dir>}"
LOWPRIO=(nice -n 19 ionice -c 3)
if [ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then
  echo "refusing: $OUT is not empty (build into a new directory)" >&2; exit 2
fi
mkdir -p "$OUT/_build"
OUT="$(cd "$OUT" && pwd)"
[ -x "$BLENDER" ] || { echo "Blender not found: $BLENDER" >&2; exit 2; }

run_recipe() {
  local r="$1" name
  name="$(basename "$(dirname "$r")")_$(basename "$r" .py)"
  if "${LOWPRIO[@]}" "$BLENDER" --background --factory-startup -t 4 --python-exit-code 1 --python "$HERE/$r" -- --out "$OUT" \
       > "$OUT/_build/$name.log" 2>&1; then
    echo "OK    $r"
  else
    echo "FAIL  $r  (log: $OUT/_build/$name.log)"; return 1
  fi
}

cd "$HERE"
echo "== library self-test"
"${LOWPRIO[@]}" "$BLENDER" --background --factory-startup -t 4 --python-exit-code 1 --python "$HERE/test_lib.py" -- --out "$OUT/_test" \
  > "$OUT/_build/test_lib.log" 2>&1 && echo "OK    test_lib.py" || { echo "FAIL  test_lib.py"; exit 1; }
echo "== recipes (sequential, low priority)"
FAILED=0
for r in recipes/adnoc/*.py recipes/civildefence/*.py recipes/police/*.py recipes/kit/[!_]*.py recipes/vehicles/[!_]*.py recipes/people/[!_]*.py; do
  run_recipe "$r" || FAILED=1
done

# Variants used by the integration plans (same recipe, another --variant): adnoc.pipe_rack_16m (rack line modules).
if "${LOWPRIO[@]}" "$BLENDER" --background --factory-startup -t 4 --python-exit-code 1 --python "$HERE/recipes/adnoc/pipe_rack_p203.py" -- \
     --out "$OUT" --variant b > "$OUT/_build/adnoc_pipe_rack_16m.log" 2>&1; then echo "OK    recipes/adnoc/pipe_rack_p203.py --variant b"
else echo "FAIL  recipes/adnoc/pipe_rack_p203.py --variant b"; FAILED=1; fi

python3 - "$OUT" "$FAILED" <<'PY'
import json, sys, pathlib
out, failed = pathlib.Path(sys.argv[1]), sys.argv[2] == "1"
rows, bad = [], []
for m in sorted(out.glob("*/manifest.json")):
    if m.parent.name.startswith("_"):
        continue
    d = json.loads(m.read_text())
    t = d.get("triangles", {})
    lod = [t.get(d["id"] + "_LOD%d" % k) for k in range(3)]
    prob = list(d.get("checks", {}).get("problems", []))
    for name, o in d.get("objects", {}).items():      # V-003: streaked/degenerate UVs on more than 1% of LOD0 surface
        if name.endswith("_LOD0") and o.get("uv_stretched_area", 0) > .01:
            prob.append("uv stretch %.1f%% on %s" % (100 * o["uv_stretched_area"], name))
    rows.append({"id": d["id"], "size_m": d["size"], "diagonal_m": d.get("diagonal_m"), "lod_triangles": lod,
                 "materials": d.get("materials"), "problems": prob, "geometry_sha256": d.get("geometry_sha256")})
    if prob:
        bad.append(d["id"])
(out / "_build" / "build_summary.json").write_text(json.dumps(rows, indent=1))
for r in rows:
    print("%-32s size %-26s diag %7.3f  tris %s%s" % (r["id"], r["size_m"], r["diagonal_m"] or 0, r["lod_triangles"],
                                                      "  PROBLEMS" if r["problems"] else ""))
print("%d assets, summary: %s" % (len(rows), out / "_build" / "build_summary.json"))
sys.exit(1 if (failed or bad) else 0)
PY
