#!/bin/bash
# Restore the player saved by release.sh (pre-release snapshot) into a Live Ops root and verify it file by file.
#   rollback.sh --target <liveops root> --snapshot <pre-release-...-player.tar.zst> [--production]
# Production target needs --production (the owner's release approval covers its rollback); stops the service,
# restores, starts it and waits for the robot node. Player logs (player/logs/) are never touched.
set -euo pipefail
PROD=/data/Raffiq/TatweerXR_LiveOps
TARGET=""; TAR=""; PRODUCTION=0
while [ $# -gt 0 ]; do
  case "$1" in --target) TARGET="$2"; shift ;; --snapshot) TAR="$2"; shift ;; --production) PRODUCTION=1 ;;
    *) echo "unknown option $1"; exit 2 ;; esac; shift
done
[ -n "$TARGET" ] && [ -f "$TAR" ] || { echo "usage: rollback.sh --target DIR --snapshot FILE [--production]"; exit 2; }
TARGET="$(readlink -f "$TARGET")"; TAR="$(readlink -f "$TAR")"; SNAP="$(dirname "$TAR")"; FILES="${TAR%.tar.zst}.files"
if [ "$TARGET" = "$PROD" ]; then [ "$PRODUCTION" = 1 ] || { echo "refusing: production target needs --production"; exit 3; }
else [ "$PRODUCTION" = 0 ] || { echo "refusing: --production given for a non-production target"; exit 2; }; fi
t0=$(date +%s)
echo "== verify snapshot"; (cd "$SNAP" && grep -F "  $(basename "$TAR")" SHA256SUMS | sha256sum --quiet -c -) || { echo "snapshot checksum mismatch"; exit 4; }; echo "snapshot OK"
if [ "$TARGET" = "$PROD" ]; then echo "== stop service"; "$PROD/scripts/liveops.sh" stop; fi
echo "== restore"
R=$(mktemp -d); chmod 700 "$R"
tar --zstd -xf "$TAR" -C "$R"
rsync -a --delete --exclude=/logs/ "$R/player/" "$TARGET/player/"
rm -rf -- "$R"
if (cd "$TARGET/player" && find . -type f ! -path './logs/*' -print0 | sort -z | xargs -0 sha256sum) | diff -q - "$FILES" >/dev/null; then echo "restored player identical to the pre-release snapshot"; else echo "RESTORE MISMATCH"; exit 4; fi
t1=$(date +%s)
if [ "$TARGET" = "$PROD" ]; then
  echo "== start service"; "$PROD/scripts/liveops.sh" start
  for _ in $(seq 1 120); do curl -fs -m 2 http://127.0.0.1:8600/api/status | grep -q '"robot": true' && break; sleep 1; done
  if curl -fs -m 2 http://127.0.0.1:8600/api/status | grep -q '"robot": true'; then echo "robot node up"; else echo "ROBOT NODE NOT UP after rollback"; exit 4; fi
fi
echo "rollback done in $((t1-t0)) s"
