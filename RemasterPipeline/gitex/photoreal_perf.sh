#!/bin/bash
# Full-stream frame-rate check on STAGING for the GITEX demo sectors: for each sector, switch site, then
# stream_bench.py (std preset: surround atlas + PTZ at 60 fps through NVENC to headless Chrome) for N seconds.
#   photoreal_perf.sh <player dir name under Staging/> <out dir> [seconds=40] [sectors]
# Production is never touched; the staging stack is stopped at the end.
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
NAME="${1:?player name}"; OUT="${2:?out dir}"; SECS="${3:-40}"; SECTORS="${4:-gitex-02 gitex-05 gitex-09 gitex-11 gitex-12}"
[ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ] && { echo "refusing: $OUT is not empty"; exit 1; }
mkdir -p "$OUT"
export STAGING_PLAYER="$NAME" STAGING_DATA="$DEV/Staging/gitex-data-review"
"$DEV/LiveOpsStaging/scripts/staging.sh" stop >/dev/null 2>&1
"$DEV/LiveOpsStaging/scripts/staging.sh" start --quality std | tail -2
for site in $SECTORS; do
  python3 - "$site" <<'EOF'
import asyncio, json, sys, time, aiohttp
async def m():
    async with aiohttp.ClientSession() as s, s.ws_connect("http://127.0.0.1:8700/ws") as ws:
        t = time.time(); await ws.send_str(json.dumps({"cmd": "site", "s": sys.argv[1]}))
        while time.time() - t < 60:
            msg = await ws.receive(timeout=60)
            if msg.type == aiohttp.WSMsgType.TEXT:
                d = json.loads(msg.data)
                if d.get("t") == "site" and d.get("id") == sys.argv[1]: print("site %s ready in %.1f s" % (sys.argv[1], time.time() - t)); return
        print("site %s NOT ready in 60 s" % sys.argv[1])
asyncio.run(m())
EOF
  python3 "$DEV/RemasterPipeline/qa/stream/stream_bench.py" "$OUT/$site.json" --quality std --seconds "$SECS" --settle 12 2>&1 | tail -1 | cut -c1-260
done
"$DEV/LiveOpsStaging/scripts/staging.sh" stop | tail -1
