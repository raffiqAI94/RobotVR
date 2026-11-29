#!/bin/bash
# Install a release candidate (player, and the Live Ops code files it carries in code/) into a Live Ops root, after a
# pre-release snapshot of what it replaces.
#   release.sh --target <liveops root> --rc <Staging/rc-...> --snapshots <dir> [--production]
# Simulated target (any copy): files only. Production target (/data/Raffiq/TatweerXR_LiveOps): needs --production AND
# TATWEER_RELEASE_APPROVED=yes (set only after the owner's explicit approval), no connected clients; stops the service,
# installs, starts it and waits for the robot node. Player logs (player/logs/) are never touched.
set -euo pipefail
PROD=/data/Raffiq/TatweerXR_LiveOps
TARGET=""; RC=""; SNAP=""; PRODUCTION=0
while [ $# -gt 0 ]; do
  case "$1" in --target) TARGET="$2"; shift ;; --rc) RC="$2"; shift ;; --snapshots) SNAP="$2"; shift ;; --production) PRODUCTION=1 ;;
    *) echo "unknown option $1"; exit 2 ;; esac; shift
done
[ -n "$TARGET" ] && [ -n "$RC" ] && [ -n "$SNAP" ] || { echo "usage: release.sh --target DIR --rc DIR --snapshots DIR [--production]"; exit 2; }
TARGET="$(readlink -f "$TARGET")"; RC="$(readlink -f "$RC")"
[ -x "$TARGET/player/TatweerRobotNode.x86_64" ] || { echo "refusing: $TARGET/player is not a robot node player"; exit 2; }
if [ "$TARGET" = "$PROD" ]; then
  [ "$PRODUCTION" = 1 ] && [ "${TATWEER_RELEASE_APPROVED:-}" = yes ] || { echo "refusing: production target needs --production and TATWEER_RELEASE_APPROVED=yes (owner approval)"; exit 3; }
  if status_json=$(curl -fs -m 3 http://127.0.0.1:8600/api/status); then
    online=$(printf '%s' "$status_json" | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get('clients') or []) + len(d.get('headsets') or []))" 2>/dev/null || echo unknown)
  elif pgrep -u "$USER" -f '[T]atweerXR_LiveOps/gateway/gateway.py' >/dev/null; then
    online=unknown                       # a gateway process that does not answer: do not guess
  else
    online=0; echo "production service is stopped (no gateway process): nobody connected"
  fi
  if [ "$online" != 0 ] && [ "${TATWEER_RELEASE_ALLOW_VIEWERS:-}" = yes ] && [ -n "${status_json:-}" ]; then
    # The owner allowed the switch with control rooms open: screens reconnect by themselves after the restart. Never
    # while someone is in a headset session.
    immersed=$(printf '%s' "$status_json" | python3 -c "import json,sys; print(sum(1 for c in json.load(sys.stdin).get('clients') or [] if c.get('view')=='headset'))" 2>/dev/null || echo unknown)
    [ "$immersed" = 0 ] || { echo "refusing: a headset session is live in production ($immersed)"; exit 3; }
    echo "$online control room(s) connected, none in a headset: switching anyway (TATWEER_RELEASE_ALLOW_VIEWERS=yes); they reconnect after the restart"
    online=0
  fi
  [ "$online" = 0 ] || { echo "refusing: $online clients connected to production"; exit 3; }
else
  [ "$PRODUCTION" = 0 ] || { echo "refusing: --production given for a non-production target"; exit 2; }
fi
t0=$(date +%s)
echo "== verify RC"; (cd "$RC/player" && sha256sum --quiet -c ../SHA256SUMS) || { echo "RC files do not match SHA256SUMS"; exit 4; }; echo "RC files OK"
HASCODE=0; [ -f "$RC/CODESUMS" ] && HASCODE=1
if [ "$HASCODE" = 1 ]; then (cd "$RC/code" && sha256sum --quiet -c ../CODESUMS) || { echo "RC code does not match CODESUMS"; exit 4; }; echo "RC code OK ($(wc -l < "$RC/CODESUMS") files)"; fi
echo "== pre-release snapshot"
mkdir -p "$SNAP"; chmod 700 "$SNAP"
ts=$(date +%Y%m%d_%H%M%S); tarf="$SNAP/pre-release-$ts-player.tar.zst"
tar --zstd -cf "$tarf" -C "$TARGET" --exclude=player/logs player
(cd "$TARGET/player" && find . -type f ! -path './logs/*' -print0 | sort -z | xargs -0 sha256sum) > "$SNAP/pre-release-$ts-player.files"
(cd "$SNAP" && sha256sum "$(basename "$tarf")" >> SHA256SUMS); chmod 600 "$SNAP"/*
echo "snapshot $tarf ($(du -h "$tarf" | cut -f1))"
codetar=""
if [ "$HASCODE" = 1 ]; then
  # The production copies of the files the RC replaces (and which of them are new), so rollback.sh can restore them.
  codetar="$SNAP/pre-release-$ts-code.tar.zst"; present=()
  : > "$SNAP/pre-release-$ts-code.added"
  while read -r _ f; do if [ -f "$TARGET/$f" ]; then present+=("$f"); else echo "$f" >> "$SNAP/pre-release-$ts-code.added"; fi; done < "$RC/CODESUMS"
  if [ ${#present[@]} -gt 0 ]; then tar --zstd -cf "$codetar" -C "$TARGET" "${present[@]}"; (cd "$TARGET" && sha256sum "${present[@]}") > "$SNAP/pre-release-$ts-code.files"
  else tar --zstd -cf "$codetar" --files-from /dev/null; : > "$SNAP/pre-release-$ts-code.files"; fi
  (cd "$SNAP" && sha256sum "$(basename "$codetar")" >> SHA256SUMS); chmod 600 "$SNAP"/*
  echo "code snapshot $codetar (${#present[@]} files)"
fi
if [ "$TARGET" = "$PROD" ]; then echo "== stop service"; "$PROD/scripts/liveops.sh" stop; fi
t1=$(date +%s)
echo "== install"; rsync -a --delete --exclude=/logs/ "$RC/player/" "$TARGET/player/"
if (cd "$TARGET/player" && find . -type f ! -path './logs/*' -print0 | sort -z | xargs -0 sha256sum) | diff -q - "$RC/SHA256SUMS" >/dev/null; then echo "installed player identical to RC"; else echo "INSTALL MISMATCH: roll back with rollback.sh --snapshot $tarf"; exit 4; fi
if [ "$HASCODE" = 1 ]; then
  rsync -a "$RC/code/" "$TARGET/"
  if (cd "$TARGET" && sha256sum --quiet -c "$RC/CODESUMS"); then echo "installed code identical to RC"; else echo "CODE INSTALL MISMATCH: roll back with rollback.sh --snapshot $tarf --code-snapshot $codetar"; exit 4; fi
fi
t2=$(date +%s)
if [ "$TARGET" = "$PROD" ]; then
  echo "== start service"; "$PROD/scripts/liveops.sh" start
  for _ in $(seq 1 120); do curl -fs -m 2 http://127.0.0.1:8600/api/status | grep -q '"robot": true' && break; sleep 1; done
  if curl -fs -m 2 http://127.0.0.1:8600/api/status | grep -q '"robot": true'; then echo "robot node up"; else echo "ROBOT NODE NOT UP: roll back with rollback.sh --snapshot $tarf${codetar:+ --code-snapshot $codetar} --production"; exit 4; fi
fi
flag=""; [ "$TARGET" = "$PROD" ] && flag=" --production"
echo "release done: snapshot+verify $((t1-t0)) s, install $((t2-t1)) s; rollback: rollback.sh --target $TARGET --snapshot $tarf${codetar:+ --code-snapshot $codetar}$flag"
