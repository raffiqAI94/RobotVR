#!/bin/bash
# P5: measure the low and ultra stream presets (rendering profile + stream size) on the candidate player, two rounds,
# all sites, 120 s each; std comes from evidence-all.sh's interleaved candidate runs.   p5-profiles.sh <label>
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"; LABEL="${1:?label}"
wait_prod() { for i in $(seq 1 60); do f=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(json.load(sys.stdin)['video']['fps'])" 2>/dev/null); [ "$f" = "60" ] && return 0; sleep 10; done; return 1; }
for run in 1 2; do
  for q in low ultra; do
    wait_prod || exit 1
    "$DEV/RemasterPipeline/qa/bench.sh" "$LABEL/perf-$q-$run" 120 adnoc,civildefence,police player "$q" | tail -1
  done
done
