#!/bin/bash
# Benchmark gate evidence for one site: browser captures of the candidate (staging stack) and an interleaved
# performance comparison against the frozen baseline player (A B A B, 120 s each).
#   benchmark-evidence.sh <site> <label> [asset-for-browser]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
SITE="$1"; LABEL="$2"; ASSET="${3:-VALVE-V107}"
S="$DEV/LiveOpsStaging/scripts/staging.sh"
wait_prod() { for i in $(seq 1 60); do f=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(json.load(sys.stdin)['video']['fps'])" 2>/dev/null); [ "$f" = "60" ] && return 0; sleep 10; done; return 1; }
# Evidence only from a reproducible build: the candidate player must be built from HEAD with a clean tree.
head=$(git -C "$DEV" rev-parse HEAD); built=$(sed -n 's/^commit //p' "$DEV/Staging/player/BUILD_INFO"); dirty=$(sed -n 's/^dirty \([0-9]*\).*/\1/p' "$DEV/Staging/player/BUILD_INFO")
[ "$dirty" = "0" ] \&\& git -C "$DEV" diff --quiet "$built" HEAD -- Assets ProjectSettings Packages \&\& git -C "$DEV" diff --quiet -- Assets ProjectSettings Packages || { echo "refusing: player built from $built (dirty $dirty) differs from the current project (HEAD $head)"; exit 1; }
wait_prod || { echo "production not at 60 fps"; exit 1; }
"$S" stop >/dev/null; "$S" start >/dev/null
timeout 600 python3 "$DEV/RemasterPipeline/qa/browser_shots.py" "$DEV/Captures/$LABEL/browser" "$SITE:$ASSET" | tail -2
"$S" stop >/dev/null
for run in 1 2; do
  for who in baseline candidate; do
    wait_prod || { echo "production not at 60 fps"; exit 1; }
    player=player; [ "$who" = baseline ] && player=player-baseline
    "$DEV/RemasterPipeline/qa/bench.sh" "$LABEL/perf-$who-$run" 120 "$SITE" "$player" | tail -1
  done
done
