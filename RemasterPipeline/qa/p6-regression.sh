#!/bin/bash
# P6 functional regression on the STAGING stack (loopback 8700; production untouched, live robot commands stay off):
# a full unattended mission per site, operator stop / link hold, picking angles, ptz priority, AI vision, assistant,
# insights and report tests. Every script's output goes to Captures/<label>/p6/<name>.log; summary at the end.
#   p6-regression.sh <label> [player=player]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
LABEL="${1:?label}"; PLAYER="${2:-player}"
OUT="$DEV/Captures/$LABEL/p6"; mkdir -p "$OUT"
S="$DEV/LiveOpsStaging/scripts/staging.sh"; T="$DEV/LiveOpsStaging/tests"
headsets=$(curl -fs -m 3 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; print(sum(1 for c in json.load(sys.stdin).get('clients') or [] if c.get('view')=='headset'))" 2>/dev/null)
[ "${headsets:-0}" = "0" ] || { echo "refusing: a headset is connected to production"; exit 1; }
cp "$DEV/Staging/$PLAYER/BUILD_INFO" "$OUT/BUILD_INFO" 2>/dev/null
[ "$PLAYER" = player ] || { echo "staging.sh always runs Staging/player"; exit 2; }
"$S" stop >/dev/null; "$S" start >/dev/null || { echo "staging did not start"; exit 1; }
run() { local name="$1"; shift; local t0=$(date +%s); timeout 900 nice -n 10 python3 "$@" > "$OUT/$name.log" 2>&1; local code=$?; echo "$name exit $code ($(( $(date +%s) - t0 )) s)" | tee -a "$OUT/summary.txt"; }
site() { python3 "$T/ctl.py" "{\"cmd\":\"site\",\"s\":\"$1\"}" > /dev/null 2>&1; sleep 12; }
: > "$OUT/summary.txt"
for s in adnoc civildefence police; do
  site "$s"
  run "mission-$s" "$T/mission.py" "$s" 420 5
  site "$s"
  run "pickdir-$s" "$T/pickdir.py"
  run "ptz-$s" "$T/ptz.py"
done
site adnoc
for what in manual auto errand alert link; do run "stop-$what" "$T/stoptest.py" "$what"; done
run test_assistant "$T/test_assistant.py"
run test_insights "$T/test_insights.py"
run test_report "$T/test_report.py"
"$S" stop >/dev/null
echo "== P6 summary ($LABEL, player $(sed -n 's/^commit //p' "$OUT/BUILD_INFO" | cut -c1-7))"; cat "$OUT/summary.txt"
