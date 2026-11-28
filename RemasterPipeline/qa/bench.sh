#!/bin/bash
# Performance benchmark on a STAGING robot node with the full stream path (staging gateway + NVENC).
#   bench.sh <label> [seconds=120] [sites=adnoc,civildefence,police] [player=player] [quality=std|low|ultra]
# Writes Captures/<label>/perf/: bench.json (per-site statistics), frames.csv (every frame), production.csv (the
# PRODUCTION stream's measured fps, read-only, with whole-GPU load and this node's GPU memory), staging.csv (staging
# stream bitrate/fps). The watchdog stops the staging node if production drops below 50 fps or stops answering.
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label}"; SECONDS_PER_SITE="${2:-120}"; SITES="${3:-adnoc,civildefence,police}"; NAME="${4:-player}"; QUALITY="${5:-std}"
case "$QUALITY" in std|low|ultra) ;; *) echo "bad quality"; exit 2 ;; esac
STAGE="$DEV/Staging"; RUN="$STAGE/run"; OUT="$DEV/Captures/$LABEL/perf"
PLAYER="$STAGE/$NAME/TatweerRobotNode.x86_64"
mkdir -p "$OUT" "$STAGE/logs" "$STAGE/tmp" "$STAGE/xdg" "$RUN"
[ -x "$PLAYER" ] || { echo "staging player missing: $PLAYER"; exit 1; }
[ -e "$OUT/bench.json" ] && { echo "refusing to overwrite $OUT/bench.json"; exit 1; }
COMMIT="$(sed -n 's/^commit //p' "$STAGE/$NAME/BUILD_INFO" 2>/dev/null || echo unknown)"
cp "$STAGE/$NAME/BUILD_INFO" "$OUT/BUILD_INFO" 2>/dev/null
"$DEV/LiveOpsStaging/scripts/staging.sh" stop >/dev/null
"$DEV/LiveOpsStaging/scripts/staging.sh" gateway >/dev/null
sleep 3
DISPLAY="${DISPLAY:-:1}" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" "$PLAYER" -batchmode -force-vulkan -liveops -liveopsPort 9710 \
  -liveopsHoldRate -liveopsBench "$SECONDS_PER_SITE" -liveopsBenchOut "$OUT/bench.json" -liveopsBenchFrames "$OUT/frames.csv" \
  -liveopsQaSites "$SITES" -liveopsQaCommit "$COMMIT" -liveopsQuality "$QUALITY" -logFile "$STAGE/logs/bench-$LABEL.log" > /dev/null 2>&1 &
PID=$!; echo $PID > "$RUN/robot.pid"
python3 "$DEV/RemasterPipeline/qa/prodwatch.py" "$OUT/production.csv" $PID &
WATCH=$!
echo "time,staging_fps,staging_kbps,site_ms" > "$OUT/staging.csv"
while kill -0 $PID 2>/dev/null; do
  curl -fs -m 2 http://127.0.0.1:8700/api/status | python3 -c "import json,sys,time; d=json.load(sys.stdin); print(time.strftime('%H:%M:%S')+','+str(d['stats'].get('fps',''))+','+str(d['stats'].get('kbps',''))+','+str(d.get('siteMs','')))" >> "$OUT/staging.csv" 2>/dev/null
  sleep 2
done
wait $PID 2>/dev/null; wait $WATCH
rm -f "$RUN/robot.pid"
"$DEV/LiveOpsStaging/scripts/staging.sh" stop >/dev/null
cp "$OUT/production.csv.status" "$OUT/status.txt"
grep -E "Remaster QA" "$STAGE/logs/bench-$LABEL.log" | head
echo "bench $(cat "$OUT/status.txt") → $OUT"
