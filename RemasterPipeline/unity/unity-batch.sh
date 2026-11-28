#!/bin/bash
# Run one Unity batch method on the remaster dev checkout (never on production). One Unity process per checkout.
#   unity-batch.sh <Method> [extra Unity args...]
#   e.g. unity-batch.sh TatweerXR.Remaster.EditorTools.RemasterBuild.BuildStaging -liveopsOutput "$DEV/Staging/player/TatweerRobotNode.x86_64"
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
case "$DEV" in */TatweerXR_Remaster) ;; *) echo "refusing: $DEV is not the remaster dev checkout"; exit 2 ;; esac
METHOD="$1"; shift
VERSION="$(sed -n 's/^m_EditorVersion: //p' "$DEV/ProjectSettings/ProjectVersion.txt")"
UNITY="${UNITY_EDITOR:-$HOME/Unity/Hub/Editor/$VERSION/Editor/Unity}"
[ -e "$DEV/Temp/UnityLockfile" ] && pgrep -f -- "-projectPath $DEV" >/dev/null && { echo "A Unity process already has the dev checkout open."; exit 1; }
mkdir -p "$DEV/Staging/logs"
LOG="$DEV/Staging/logs/unity-$(date +%Y%m%d-%H%M%S)-${METHOD##*.}.log"
echo "Unity $VERSION · $METHOD · log $LOG"
# Lowest CPU and I/O priority: baking and shader compilation use every core, and the production robot node shares
# this machine (it stepped down to 30 fps once during a bake + build on 2026-11-28 12:45 before this was added).
DISPLAY="${DISPLAY:-:1}" nice -n 19 ionice -c 3 "$UNITY" -batchmode -projectPath "$DEV" -executeMethod "$METHOD" "$@" -quit -logFile "$LOG"
code=$?
# Transient script-build backend fault (seen 2026-11-28 14:45: "Internal build system error. Request cancelled while
# reading the binlog", then "Scripts have compiler errors" with no compiler error): retry once, never on real errors.
if [ $code -ne 0 ] && grep -q "Internal build system error" "$LOG" && ! grep -qE "error CS[0-9]+" "$LOG"; then
  echo "transient build-backend fault in $LOG; retrying once"
  mv "$LOG" "${LOG%.log}-fault.log"
  DISPLAY="${DISPLAY:-:1}" nice -n 19 ionice -c 3 "$UNITY" -batchmode -projectPath "$DEV" -executeMethod "$METHOD" "$@" -quit -logFile "$LOG"
  code=$?
fi
# Unity batch mode can exit 0 after an exception in the executed method: treat any exception or compile error as failure.
if grep -qE "^[A-Za-z.]*Exception: |error CS[0-9]+|Aborting batchmode" "$LOG"; then [ $code -eq 0 ] && code=1; fi
grep -E "error CS|Exception|Remaster:|Live Ops robot node built|Build Finished|Refusing" "$LOG" | head -40
echo "exit $code"
exit $code
