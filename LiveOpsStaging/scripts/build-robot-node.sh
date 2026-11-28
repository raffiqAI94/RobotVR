#!/bin/bash
echo "This is the remaster STAGING copy of a production script: use LiveOpsStaging/scripts/staging.sh and RemasterPipeline/unity/unity-batch.sh instead."; exit 2
# Rebuild the robot node player from the Unity project. Close the Unity Editor first: only one
# Unity process can have the project open.
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
PROJECT="${TATWEER_PROJECT:-$ROOT/../TatweerXR}"
VERSION="$(sed -n 's/^m_EditorVersion: //p' "$PROJECT/ProjectSettings/ProjectVersion.txt")"
UNITY="${UNITY_EDITOR:-$HOME/Unity/Hub/Editor/$VERSION/Editor/Unity}"
if [ -e "$PROJECT/Temp/UnityLockfile" ]; then echo "The Unity Editor has this project open. Close it and run again."; exit 1; fi
if [ ! -x "$UNITY" ]; then echo "Unity $VERSION not found at $UNITY. Set UNITY_EDITOR to the Editor binary."; exit 1; fi
mkdir -p "$ROOT/logs"
"$ROOT/scripts/liveops.sh" stop
echo "Building the robot node with Unity $VERSION (two to three minutes)…"
DISPLAY="${DISPLAY:-:1}" "$UNITY" -batchmode -projectPath "$PROJECT" -executeMethod TatweerXR.LiveOps.Editor.LiveOpsMenu.BuildRobotNode \
  -liveopsOutput "$ROOT/player/TatweerRobotNode.x86_64" -quit -logFile "$ROOT/logs/build.log"
code=$?
grep -E "error CS|Live Ops robot node built" "$ROOT/logs/build.log" | head -20
[ $code -eq 0 ] && echo "Build finished. Start with: scripts/liveops.sh start" || echo "Build failed (exit $code). See logs/build.log"
exit $code
