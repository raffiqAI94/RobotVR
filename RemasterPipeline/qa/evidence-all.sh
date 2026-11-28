#!/bin/bash
# Evidence for all three sites from the current (clean, HEAD) candidate player: browser captures, then interleaved
# baseline/candidate benchmarks per site (B C B C, 120 s each).   evidence-all.sh <label>
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"; LABEL="$1"
S="$DEV/LiveOpsStaging/scripts/staging.sh"
head=$(git -C "$DEV" rev-parse HEAD); built=$(sed -n 's/^commit //p' "$DEV/Staging/player/BUILD_INFO"); dirty=$(sed -n 's/^dirty \([0-9]*\).*/\1/p' "$DEV/Staging/player/BUILD_INFO")
[ "$dirty" = "0" ] && git -C "$DEV" diff --quiet "$built" HEAD -- Assets ProjectSettings Packages && git -C "$DEV" diff --quiet -- Assets ProjectSettings Packages || { echo "refusing: player built from $built (dirty $dirty) differs from the current project (HEAD $head)"; exit 1; }
wait_prod() { for i in $(seq 1 60); do f=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(json.load(sys.stdin)['video']['fps'])" 2>/dev/null); [ "$f" = "60" ] && return 0; sleep 10; done; return 1; }
wait_prod || exit 1
if [ "${SKIP_BROWSER:-0}" != 1 ]; then   # SKIP_BROWSER=1: browser set already captured for this label
  "$S" stop >/dev/null; "$S" start >/dev/null
  timeout 900 python3 "$DEV/RemasterPipeline/qa/browser_shots.py" "$DEV/Captures/$LABEL/browser" adnoc:VALVE-V107 civildefence:HYDRANT-H3 police:VAN-C1 | tail -1
  "$S" stop >/dev/null
fi
for site in adnoc civildefence police; do
  for run in 1 2; do
    for who in baseline candidate; do
      wait_prod || exit 1
      player=player; [ "$who" = baseline ] && player=player-baseline
      "$DEV/RemasterPipeline/qa/bench.sh" "$LABEL/perf-$site-$who-$run" 120 "$site" "$player" | tail -1
    done
  done
done
