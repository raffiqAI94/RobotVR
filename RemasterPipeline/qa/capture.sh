#!/bin/bash
# Fixed-view capture from the STAGING robot node (dev checkout). No gateway needed; nothing touches production.
#   capture.sh <label> [views.json]      → Captures/<label>/unity/<site>/*.png, nav.json, manifest.json
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label, e.g. baseline}"; VIEWS="${2:-$DEV/docs/uae-remaster/views.json}"
PLAYER="$DEV/Staging/player/TatweerRobotNode.x86_64"
OUT="$DEV/Captures/$LABEL/unity"
STAGE="$DEV/Staging"; mkdir -p "$STAGE/logs" "$STAGE/tmp" "$STAGE/xdg"
[ -x "$PLAYER" ] || { echo "staging player missing"; exit 1; }
[ -e "$OUT/manifest.json" ] && { echo "refusing to overwrite $OUT (choose a new label)"; exit 1; }
mkdir -p "$OUT"
LOG="$STAGE/logs/capture-$LABEL.log"
# Port 9719: nobody listens there, so the node runs without a gateway (it retries quietly).
DISPLAY="${DISPLAY:-:1}" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" timeout 900 "$PLAYER" -batchmode -force-vulkan -liveops \
  -liveopsPort 9719 -liveopsCapture "$VIEWS" -liveopsCaptureOut "$OUT" -logFile "$LOG"
code=$?
grep -E "Remaster QA|Live Ops site could not start|Exception|error" "$LOG" | grep -v "depth buffer" | head -20
echo "exit $code · $(find "$OUT" -name '*.png' | wc -l) images in $OUT"
exit $code
