#!/bin/bash
# Full site pipeline on the dev checkout, at low priority: [materials] -> rebuild from baseline + plans -> bake -> player -> capture
#   site-pipeline.sh <site> <label> <plan1.json[,plan2.json...]> [--materials]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
SITE="$1"; LABEL="$2"; PLANS="$3"; MAT="$4"
U="$DEV/RemasterPipeline/unity/unity-batch.sh"
set -o pipefail
if [ "$MAT" = "--materials" ]; then "$U" TatweerXR.Remaster.EditorTools.RemasterMaterials.BuildAll | grep -E "error CS|exit" || exit 1; fi
"$U" TatweerXR.Remaster.EditorTools.RemasterScene.Rebuild -remasterPlan "$PLANS" -remasterReport "$DEV/docs/uae-remaster/integration/reports/$SITE-rebuild.json" | grep -E "error CS|exit|restored" || exit 1
python3 -c "
import json,glob
for f in sorted(glob.glob('$DEV/docs/uae-remaster/integration/reports/$SITE-rebuild-*.json')):
    d=json.load(open(f)); print(f.split('/')[-1], 'errors', d['errors'][:3], 'nav', d['notes'].get('navigation'), 'intrusions', d['notes'].get('corridor intrusions'))"
"$U" TatweerXR.Remaster.EditorTools.RemasterLighting.Bake -force-vulkan -remasterBake "$DEV/docs/uae-remaster/integration/$SITE-bake.json" | grep -E "error CS|exit|Exception" ; cat "$DEV/docs/uae-remaster/integration/reports/$SITE-bake.txt"
# Build only from a committed tree: code and the generated scene, meshes and lighting are committed first.
git -C "$DEV" add Assets ProjectSettings docs/uae-remaster/integration
git -C "$DEV" diff --cached --quiet || git -C "$DEV" commit -q -m "pipeline: $SITE rebuild + bake for $LABEL

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
"$DEV/RemasterPipeline/unity/build-player.sh" player | grep -E "error CS|commit|dirty|exit 1" || exit 1
for i in $(seq 1 60); do f=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(json.load(sys.stdin)['video']['fps'])" 2>/dev/null); [ "$f" = "60" ] && break; sleep 10; done
"$DEV/RemasterPipeline/qa/capture.sh" "$LABEL" "$DEV/docs/uae-remaster/views.json" player | tail -1
