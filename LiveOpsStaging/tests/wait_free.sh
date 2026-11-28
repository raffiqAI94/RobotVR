#!/bin/bash
# Waits until the live stack is free to disturb: no run/busy-main marker from the main session and no headset in an
# immersive session. Checks every 20 s and gives up after 6 minutes (then proceeds, as agreed).
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
# A headset counts as in use when it is in a headset session and has reported from inside it in the last 90 s
# (it logs a line about once a minute while it renders); a page left in a sleeping headset does not count.
immersed() {
  local n; n=$(curl -s -m 3 http://127.0.0.1:8600/api/status | python3 -c "import json,sys; d=json.load(sys.stdin); print(sum(1 for c in d.get('clients',[]) if c.get('view')=='headset'))" 2>/dev/null || echo 0)
  [ "${n:-0}" = 0 ] && { echo 0; return; }
  python3 - "$ROOT/logs/gateway.log" <<'P'
import sys, time, re
now = time.localtime(); recent = 0
for line in open(sys.argv[1], errors="replace").readlines()[-400:]:
    m = re.match(r"(\d\d):(\d\d):(\d\d) .*Quest headset.*(session summary|headset rendering|entering|session started)", line)
    if m:
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        if 0 <= now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec - t < 90: recent = 1
print(recent)
P
}
for i in $(seq 0 18); do
  busy=0; [ -e "$ROOT/run/busy-main" ] && busy=1
  vr=$(immersed)
  if [ "$busy" = 0 ] && [ "${vr:-0}" = 0 ]; then echo "free after $((i*20)) s"; exit 0; fi
  [ $i = 18 ] && { echo "still busy (marker $busy, headsets immersed $vr) after 6 min: proceeding"; exit 0; }
  sleep 20
done
