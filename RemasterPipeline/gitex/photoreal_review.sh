#!/bin/bash
# Locked-camera review of GITEX sectors from a STAGING player, without a gateway (the node retries quietly on port
# 9719). Writes <out>/<sector>/{locked,lateral,normal-ptz,changed-ptz}.png, nav.json, player.json (frame timing).
#   photoreal_review.sh <player dir name under Staging/> <out dir> [sectors, default gitex-02,gitex-05,gitex-09,gitex-11,gitex-12]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
NAME="${1:?player name, e.g. player}"; OUT="${2:?out dir}"; SECTORS="${3:-gitex-02,gitex-05,gitex-09,gitex-11,gitex-12}"
PLAYER="$DEV/Staging/$NAME/TatweerRobotNode.x86_64"; STAGE="$DEV/Staging"
[ -x "$PLAYER" ] || { echo "staging player missing: $PLAYER"; exit 1; }
[ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ] && { echo "refusing: $OUT is not empty"; exit 1; }
mkdir -p "$OUT" "$STAGE/logs" "$STAGE/tmp" "$STAGE/xdg"
OUT="$(cd "$OUT" && pwd)"
cp "$DEV/Staging/$NAME/BUILD_INFO" "$OUT/BUILD_INFO" 2>/dev/null
DISPLAY="${DISPLAY:-:1}" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" TATWEER_LIVEOPS_DATA="$STAGE/gitex-data-review" \
  timeout 900 nice -n 10 "$PLAYER" -batchmode -force-vulkan -liveops -liveopsPort 9719 \
  -gitexReview "$OUT" -gitexSectors "$SECTORS" -logFile "$OUT/player.log"
code=$?
grep -E "GITEX review captured|GITEX QA|Exception" "$OUT/player.log" | head -20
echo "exit $code"
exit $code
