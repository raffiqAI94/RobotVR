#!/bin/bash
# Performance benchmark on the STAGING robot node with the full stream path (staging gateway + NVENC).
#   bench.sh <label> [seconds=120] [sites=adnoc,civildefence,police]
# Writes Captures/<label>/perf/bench.json (node-side frame statistics) and gpu.csv (nvidia-smi samples: whole-GPU
# utilisation, memory, the staging node's own GPU memory, and the PRODUCTION stream rate). If production's stream
# steps down to 30 fps during the run, the staging node is stopped at once and the run is marked aborted.
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label}"; SECONDS_PER_SITE="${2:-120}"; SITES="${3:-adnoc,civildefence,police}"
STAGE="$DEV/Staging"; RUN="$STAGE/run"; OUT="$DEV/Captures/$LABEL/perf"
PLAYER="$STAGE/player/TatweerRobotNode.x86_64"
mkdir -p "$OUT" "$STAGE/logs" "$STAGE/tmp" "$STAGE/xdg" "$RUN"
[ -e "$OUT/bench.json" ] && { echo "refusing to overwrite $OUT/bench.json"; exit 1; }
"$DEV/LiveOpsStaging/scripts/staging.sh" stop >/dev/null
"$DEV/LiveOpsStaging/scripts/staging.sh" gateway >/dev/null
sleep 3
DISPLAY="${DISPLAY:-:1}" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" "$PLAYER" -batchmode -force-vulkan -liveops -liveopsPort 9710 \
  -liveopsHoldRate -liveopsBench "$SECONDS_PER_SITE" -liveopsBenchOut "$OUT/bench.json" -liveopsQaSites "$SITES" \
  -logFile "$STAGE/logs/bench-$LABEL.log" > /dev/null 2>&1 &
PID=$!; echo $PID > "$RUN/robot.pid"
echo "time,gpu_util,gpu_mem_used_mib,staging_mib,production_fps,production_kbps" > "$OUT/gpu.csv"
status=finished
end=$(( $(date +%s) + 3 * (SECONDS_PER_SITE + 150) ))
while kill -0 $PID 2>/dev/null; do
  g=$(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')
  m=$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits | awk -F', ' -v p=$PID '$1==p{print $2}')
  prod=$(curl -fs -m 2 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; d=json.load(sys.stdin); print(str(d['video']['fps'])+','+str(d['stats'].get('kbps',0)))" 2>/dev/null || echo ",")
  echo "$(date +%H:%M:%S),$g,${m:-0},$prod" >> "$OUT/gpu.csv"
  if [ "${prod%%,*}" = "30" ]; then echo "production stepped down to 30 fps: stopping the staging node"; kill $PID; status=aborted_production_stepdown; break; fi
  [ "$(date +%s)" -gt "$end" ] && { echo "timeout"; kill $PID; status=timeout; break; }
  sleep 2
done
wait $PID 2>/dev/null
rm -f "$RUN/robot.pid"
echo "$status" > "$OUT/status.txt"
grep -E "Remaster QA" "$STAGE/logs/bench-$LABEL.log" | head
echo "bench $status → $OUT"
