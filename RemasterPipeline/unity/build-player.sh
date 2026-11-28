#!/bin/bash
# Build a staging robot node from the dev checkout into Staging/<name>/ and record what it was built from.
#   build-player.sh [name=player]        e.g. build-player.sh player-baseline
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
NAME="${1:-player}"
case "$NAME" in *[!A-Za-z0-9_-]*|"") echo "bad name"; exit 2 ;; esac
OUT="$DEV/Staging/$NAME"
"$DEV/RemasterPipeline/unity/unity-batch.sh" TatweerXR.Remaster.EditorTools.RemasterSetup.SetupAndBuildStaging -liveopsOutput "$OUT/TatweerRobotNode.x86_64" || exit 1
{
  echo "built $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "commit $(git -C "$DEV" rev-parse HEAD)"
  echo "dirty $(git -C "$DEV" status --porcelain -- Assets ProjectSettings Packages | wc -l) changed files under Assets/ProjectSettings/Packages"
} > "$OUT/BUILD_INFO"
cat "$OUT/BUILD_INFO"
