#!/bin/bash
# Long-run stream test on STAGING: 12 x 10 min (2 h). Each block switches to the next site, then measures the stream
# for 9 minutes with stream_bench.py; every minute the robot node's and gateway's memory (RSS, VRAM) are logged.
#   soak.sh <out dir> [blocks=12]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)"; OUT="${1:?out dir}"; BLOCKS="${2:-12}"; mkdir -p "$OUT"
SITES=(adnoc gitex-01 civildefence gitex-02 police gitex-03 gitex-04 gitex-05 gitex-06 gitex-07 gitex-08 gitex-09 gitex-10 gitex-11 gitex-12)
mem() {
  local r=$(cat "$DEV/Staging/run/robot.pid" 2>/dev/null) g=$(cat "$DEV/Staging/run/gateway.pid" 2>/dev/null)
  local vr=$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits | awk -F', ' -v p="$r" '$1==p{print $2}')
  echo "$(date +%T),$(ps -o rss= -p "$r" 2>/dev/null | tr -d ' '),${vr},$(ps -o rss= -p "$g" 2>/dev/null | tr -d ' '),$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits)"
}
echo "time,robot_rss_kb,robot_vram_mb,gateway_rss_kb,gpu_util" > "$OUT/memory.csv"
( while true; do mem >> "$OUT/memory.csv"; sleep 60; done ) & MEMLOG=$!
trap 'kill $MEMLOG 2>/dev/null' EXIT
for ((i=0; i<BLOCKS; i++)); do
  site=${SITES[$((i % ${#SITES[@]}))]}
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
  python3 "$DEV/RemasterPipeline/qa/stream/stream_bench.py" "$OUT/block$(printf %02d $i)-$site.json" --quality std --seconds 520 --settle 15 2>&1 | tail -1 | cut -c1-330
done 2>&1 | tee "$OUT/summary.txt"
