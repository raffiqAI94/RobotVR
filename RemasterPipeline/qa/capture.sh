#!/bin/bash
# Fixed-view capture from a STAGING robot node (dev checkout). No gateway needed; production is only watched (read-only).
#   capture.sh <label> [views.json] [player=player]   → Captures/<label>/unity/<site>/*.png, nav.json, manifest.json
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label, e.g. baseline}"; VIEWS="${2:-$DEV/docs/uae-remaster/views.json}"; NAME="${3:-player}"
PLAYER="$DEV/Staging/$NAME/TatweerRobotNode.x86_64"
OUT="$DEV/Captures/$LABEL/unity"
STAGE="$DEV/Staging"; mkdir -p "$STAGE/logs" "$STAGE/tmp" "$STAGE/xdg"
[ -x "$PLAYER" ] || { echo "staging player missing: $PLAYER"; exit 1; }
[ -e "$OUT/manifest.json" ] && { echo "refusing to overwrite $OUT (choose a new label)"; exit 1; }
mkdir -p "$OUT"
COMMIT="$(sed -n 's/^commit //p' "$DEV/Staging/$NAME/BUILD_INFO" 2>/dev/null || echo unknown)"
cp "$DEV/Staging/$NAME/BUILD_INFO" "$OUT/BUILD_INFO" 2>/dev/null
LOG="$STAGE/logs/capture-$LABEL.log"
# Port 9719: nobody listens there, so the node runs without a gateway (it retries quietly).
DISPLAY="${DISPLAY:-:1}" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" timeout 900 nice -n 10 "$PLAYER" -batchmode -force-vulkan -liveops \
  -liveopsPort 9719 -liveopsCapture "$VIEWS" -liveopsCaptureOut "$OUT" -liveopsQaCommit "$COMMIT" -logFile "$LOG" &
PID=$!
python3 "$DEV/RemasterPipeline/qa/prodwatch.py" "$OUT/production.csv" $PID &
WATCH=$!
wait $PID; code=$?
wait $WATCH
grep -E "Remaster QA|Live Ops site could not start|Exception" "$LOG" | head -20
echo "exit $code · watchdog $(cat "$OUT/production.csv.status") · $(find "$OUT" -name '*.png' | wc -l) images in $OUT"
exit $code
