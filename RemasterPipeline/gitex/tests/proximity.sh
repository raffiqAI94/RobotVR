#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
version=$(sed -n 's/^m_EditorVersion: //p' ProjectSettings/ProjectVersion.txt)
data="${UNITY_DATA:-$HOME/Unity/Hub/Editor/$version/Editor/Data}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
rsp=$(find Library/Bee/artifacts -name Assembly-CSharp-Editor.rsp -print -quit)
test -f "$rsp"
rg '^(-r:|-reference:|-nostdlib)' "$rsp" | rg -v 'Assembly-CSharp(\.ref)?\.dll' > "$tmp/refs.rsp"
"$data/NetCoreRuntime/dotnet" "$data/DotNetSdkRoslyn/csc.dll" -nologo -target:exe "-out:$tmp/proximity.exe" "@$tmp/refs.rsp" \
    Assets/TatweerXR/Gitex/Runtime/{GitexProximity,CoastalMotion,GitexClock}.cs RemasterPipeline/gitex/tests/ProcessRangeChecks.cs
MONO_PATH="$data/Managed/UnityEngine:$data/Managed" "$data/MonoBleedingEdge/bin/mono" "$tmp/proximity.exe"
