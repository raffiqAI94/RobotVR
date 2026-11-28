#!/bin/bash
# Package the current staging player as a release candidate: Staging/<name>/player/ (exact copy), SHA256SUMS
# (relative to player/), BUILD_INFO and RELEASE.md. Refuses a player that was not built from the committed HEAD.
#   make-rc.sh <name>          e.g. make-rc.sh rc-20261128
set -euo pipefail
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
NAME="${1:?rc name}"
case "$NAME" in *[!A-Za-z0-9_-]*) echo "bad name"; exit 2 ;; esac
SRC="$DEV/Staging/player"; RC="$DEV/Staging/$NAME"
[ -e "$RC" ] && { echo "refusing: $RC exists (an RC is never overwritten)"; exit 2; }
built=$(sed -n 's/^commit //p' "$SRC/BUILD_INFO"); dirty=$(sed -n 's/^dirty \([0-9]*\).*/\1/p' "$SRC/BUILD_INFO")
[ "$dirty" = "0" ] || { echo "refusing: player built from a dirty tree"; exit 1; }
git -C "$DEV" diff --quiet "$built" HEAD -- Assets ProjectSettings Packages || { echo "refusing: Assets/ProjectSettings/Packages changed since the player was built ($built)"; exit 1; }
git -C "$DEV" diff --quiet -- Assets ProjectSettings Packages || { echo "refusing: uncommitted changes under Assets/ProjectSettings/Packages"; exit 1; }
mkdir -p "$RC"
rsync -a --exclude=/logs/ "$SRC/" "$RC/player/"
(cd "$RC/player" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$RC/SHA256SUMS"
cp "$SRC/BUILD_INFO" "$RC/BUILD_INFO"
{
  echo "# Release candidate $NAME"
  echo
  echo "- Built from commit \`$built\` (branch remaster, clean tree): $(sed -n 's/^built //p' "$SRC/BUILD_INFO")"
  echo "- Contents: the robot-node player only (\`player/\`, $(du -sh "$RC/player" | cut -f1), $(wc -l < "$RC/SHA256SUMS") files). The gateway, web client, scripts and network setup are unchanged."
  echo "- Install (only with the owner's explicit approval): \`RemasterPipeline/release/release.sh --target /data/Raffiq/TatweerXR_LiveOps --rc $RC --snapshots <dir> --production\`."
  echo "- Rollback: \`RemasterPipeline/release/rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --snapshot <pre-release tar> --production\` (rehearsed: docs/uae-remaster/qa/rollback-rehearsal.md)."
} > "$RC/RELEASE.md"
chmod -R go-w "$RC"
echo "rc $RC: $(wc -l < "$RC/SHA256SUMS") files, commit $built"
