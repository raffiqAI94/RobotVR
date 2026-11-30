#!/bin/bash
# Rollback rehearsal on a SIMULATED production copy (production is only read): copy the live Live Ops root (without
# logs/run), release the RC into the copy with release.sh, run the released player on the staging stack, roll back
# with rollback.sh, check the copy's player is byte-identical to production again, run it on staging.
# Report: docs/uae-remaster/qa/rollback-rehearsal.md
#   rehearse.sh <rc dir>
set -euo pipefail
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
RC="$(readlink -f "${1:?rc dir}")"; PROD=/data/Raffiq/TatweerXR_LiveOps
ts=$(date +%Y%m%d_%H%M%S); SIMROOT="$DEV/Staging/sim-$ts"; SIM="$SIMROOT/TatweerXR_LiveOps"; SNAP="$SIMROOT/snapshots"
REP="$DEV/docs/uae-remaster/qa/rollback-rehearsal.md"; S="$DEV/LiveOpsStaging/scripts/staging.sh"
LOG="$SIMROOT/rehearsal.log"; mkdir -p "$SIMROOT"; chmod 700 "$SIMROOT"
manifest() { (cd "$1" && find . -type f ! -path './logs/*' -print0 | sort -z | xargs -0 sha256sum); }
stage_check() {   # run <player dir> on the staging stack; print robot status, site and frame rate after 40 s
  local rel="${1#$DEV/Staging/}"
  local h; h=$(curl -fs -m 3 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(sum(1 for c in json.load(sys.stdin).get('clients') or [] if c.get('view')=='headset'))" 2>/dev/null || echo 0)
  [ "$h" = 0 ] || { echo "skipped staging run: a headset session is live in production"; return 0; }
  "$S" stop >/dev/null; STAGING_PLAYER="$rel" "$S" start >/dev/null; sleep 40
  curl -fs -m 3 http://127.0.0.1:8700/api/status | python3 -c "import json,sys; d=json.load(sys.stdin); print('robot', d['robot'], '| site', d.get('site'), '| fps', d['video'].get('fps'))" || echo "staging not answering"
  "$S" stop >/dev/null
}
{
echo "== simulated production copy"
rsync -a --exclude=/logs/ --exclude=/run/ --exclude=/player/logs/ "$PROD/" "$SIM/"
manifest "$PROD/player" > "$SIMROOT/production-player.files"
manifest "$SIM/player" | diff -q - "$SIMROOT/production-player.files" >/dev/null || { echo "copy differs from production"; exit 4; }; echo "copy identical to production player ($(wc -l < "$SIMROOT/production-player.files") files)"
echo "== release into the copy"
"$DEV/RemasterPipeline/release/release.sh" --target "$SIM" --rc "$RC" --snapshots "$SNAP"
if [ -f "$RC/CODESUMS" ]; then (cd "$SIM" && sha256sum --quiet -c "$RC/CODESUMS") && echo "copy carries the RC code"; fi
echo "== released player on staging"; stage_check "$SIM/player"
echo "== roll back the copy"
CODESNAP="$(ls "$SNAP"/pre-release-*-code.tar.zst 2>/dev/null | head -1 || true)"
"$DEV/RemasterPipeline/release/rollback.sh" --target "$SIM" --snapshot "$(ls "$SNAP"/pre-release-*-player.tar.zst | head -1)" ${CODESNAP:+--code-snapshot "$CODESNAP"}
manifest "$SIM/player" | diff -q - "$SIMROOT/production-player.files" >/dev/null || { echo "ROLLED-BACK COPY DIFFERS"; exit 4; }; echo "rolled-back copy identical to the production player"
diff -rq --exclude=logs "$PROD/player" "$SIM/player" || { echo "diff -r found differences"; exit 4; }; echo "diff -r against production: no differences"
if [ -f "$RC/CODESUMS" ]; then
  # a file the release added must be gone again (absent in both); every other file byte-identical to production
  while read -r _ f; do
    if [ ! -e "$PROD/$f" ] && [ ! -e "$SIM/$f" ]; then continue; fi
    cmp -s "$PROD/$f" "$SIM/$f" || { echo "CODE DIFFERS after rollback: $f"; exit 4; }
  done < "$RC/CODESUMS"
  echo "rolled-back code identical to production ($(wc -l < "$RC/CODESUMS") files)"
fi
echo "== rolled-back player on staging"; stage_check "$SIM/player"
} 2>&1 | tee "$LOG"
{
  echo "# Rollback rehearsal (simulated production copy)"
  echo
  echo "Run $(date '+%Y-%m-%d %H:%M') by \`RemasterPipeline/release/rehearse.sh\` with RC \`${RC#$DEV/}\` ($(sed -n 's/^commit //p' "$RC/BUILD_INFO" | cut -c1-7)). Production was only read (copied); the copy lives in \`${SIMROOT#$DEV/}\`, the staging stack (loopback 8700) ran each player state."
  echo
  echo '```'; cat "$LOG"; echo '```'
  echo
  echo "In production the same scripts additionally stop the service before installing or restoring and start it afterwards, waiting for \`\"robot\": true\` on 127.0.0.1:8600 (release.sh refuses production without \`--production\` and \`TATWEER_RELEASE_APPROVED=yes\`, and while clients are connected)."
} > "$REP"
echo "report $REP"
