#!/bin/bash
# Several sites in one pass: rebuild from baseline + plans and bake each, commit, build one player, capture all sites.
#   multi-pipeline.sh <label> <site>=<plan1[,plan2]> [<site>=<plans> ...]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="$1"; shift
U="$DEV/RemasterPipeline/unity/unity-batch.sh"
set -o pipefail
for spec in "$@"; do
  SITE="${spec%%=*}"; PLANS="${spec#*=}"
  "$U" TatweerXR.Remaster.EditorTools.RemasterScene.Rebuild -remasterPlan "$PLANS" -remasterReport "$DEV/docs/uae-remaster/integration/reports/$SITE-rebuild.json" | grep -E "error CS|^exit|restored|Exception" || { echo "$SITE rebuild FAILED"; exit 1; }
  python3 -c "
import json,glob
for f in sorted(glob.glob('$DEV/docs/uae-remaster/integration/reports/$SITE-rebuild-*.json')):
    d=json.load(open(f)); print(f.split('/')[-1], d['when'][:19], 'errors', d['errors'][:3], 'nav', d['notes'].get('navigation'), 'intrusions', d['notes'].get('corridor intrusions'))"
  "$U" TatweerXR.Remaster.EditorTools.RemasterLighting.Bake -force-vulkan -remasterBake "$DEV/docs/uae-remaster/integration/$SITE-bake.json" | grep -E "error CS|^exit|Exception" || { echo "$SITE bake FAILED"; exit 1; }
  cat "$DEV/docs/uae-remaster/integration/reports/$SITE-bake.txt"
done
git -C "$DEV" add Assets ProjectSettings docs/uae-remaster/integration
git -C "$DEV" diff --cached --quiet || git -C "$DEV" commit -q -m "pipeline: rebuild + bake for $LABEL

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
"$DEV/RemasterPipeline/unity/build-player.sh" player | grep -E "error CS|commit|dirty|^exit 1" || exit 1
for i in $(seq 1 60); do f=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(json.load(sys.stdin)['video']['fps'])" 2>/dev/null); [ "$f" = "60" ] && break; sleep 10; done
"$DEV/RemasterPipeline/qa/capture.sh" "$LABEL" "$DEV/docs/uae-remaster/views.json" player | tail -1
