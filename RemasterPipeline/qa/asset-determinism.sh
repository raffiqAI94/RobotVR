#!/bin/bash
# P2 asset_pipeline evidence: build every Blender recipe twice from clean (build_all.sh gates: library self-test,
# hard limits, material library, UV stretch), then compare geometry_sha256 per LOD between the two builds and with
# the manifests synced into Unity (Assets/.../Art/Models/<id>/<id>.manifest.json). Report: docs/uae-remaster/qa/asset-pipeline.md
#   asset-determinism.sh <label>
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label}"
A="$DEV/RemasterPipeline/out/${LABEL}_a"; B="$DEV/RemasterPipeline/out/${LABEL}_b"
"$DEV/RemasterPipeline/blender/build_all.sh" "$A" > "$DEV/RemasterPipeline/out/${LABEL}_a.log" 2>&1; ea=$?
"$DEV/RemasterPipeline/blender/build_all.sh" "$B" > "$DEV/RemasterPipeline/out/${LABEL}_b.log" 2>&1; eb=$?
python3 - "$DEV" "$A" "$B" "$ea" "$eb" "$LABEL" <<'PY'
import json, sys, pathlib, datetime
dev, a, b, ea, eb, label = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6]
models = dev / "Assets/TatweerXR/Remaster/Art/Models"
def man(p):
    return json.loads(p.read_text()) if p.is_file() else None
rows, bad = [], []
summary_problems = {r["id"]: r["problems"] for r in json.loads((a / "_build/build_summary.json").read_text())} if (a / "_build/build_summary.json").is_file() else {}
ids = sorted({p.parent.name for p in a.glob("*/manifest.json") if not p.parent.name.startswith("_")} |
             {p.name for p in models.iterdir() if p.is_dir() and not p.name.startswith("_")})   # _calibration: library self-test (_test/)
for i in ids:
    ma, mb, mu = man(a / i / "manifest.json"), man(b / i / "manifest.json"), man(models / i / (i + ".manifest.json"))
    ga = ma and ma.get("geometry_sha256"); gb = mb and mb.get("geometry_sha256"); gu = mu and mu.get("geometry_sha256")
    det = "identical" if ga and ga == gb else ("missing" if not ga or not gb else "DIFFERENT")
    uni = "not in Unity" if not gu else ("matches" if gu == ga else "DIFFERS")
    probs = list(dict.fromkeys((ma or {}).get("checks", {}).get("problems", []) + summary_problems.get(i, [])))
    tris = [((ma or {}).get("triangles") or {}).get(i + "_LOD%d" % k) for k in range(3)]
    rows.append((i, det, uni, tris, probs))
    if det != "identical" or uni == "DIFFERS" or probs: bad.append(i)
summ = json.loads((a / "_build/build_summary.json").read_text()) if (a / "_build/build_summary.json").is_file() else []
out = dev / "docs/uae-remaster/qa/asset-pipeline.md"
L = ["# P2 asset pipeline: clean double build (%s)" % label, "",
     "Generated %s by `RemasterPipeline/qa/asset-determinism.sh %s`. Builds: `%s` (exit %s), `%s` (exit %s); "
     "build logs and `_build/build_summary.json` in each. build_all.sh gates: library self-test (calibration 1 m cube), "
     "hard limits per recipe (box, diagonal, triangle range, material library, floating parts), UV stretch on LOD0 (> 1 %% fails)."
     % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), label, a.relative_to(dev), ea, b.relative_to(dev), eb), "",
     "Determinism compares `geometry_sha256` per LOD (FBX/.blend files carry timestamps). Unity column compares the build "
     "with the manifest synced next to the FBX the scenes use (geometry only: problem lists come from the current build).", "",
     "| asset | two builds | Unity copy | LOD0/1/2 triangles | problems |", "|---|---|---|---|---|"]
for i, det, uni, tris, probs in rows:
    L.append("| %s | %s | %s | %s | %s |" % (i, det, uni, " / ".join(str(t) for t in tris), "; ".join(probs) or "—"))
L += ["", "**Result: %s** (%d assets; %d with a problem%s)" % ("PASS" if not bad and ea == "0" and eb == "0" else "FAIL",
      len(rows), len(bad), (": " + ", ".join(bad)) if bad else "")]
out.write_text("\n".join(L) + "\n")
print("\n".join(L[-1:]))
PY
