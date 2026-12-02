#!/bin/bash
# Stream baseline matrix on staging: quality x link. matrix.sh <out dir> [prefix]
DEV="$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)"; OUT="${1:?out dir}"; P="${2:-m}"; mkdir -p "$OUT"
B="python3 $DEV/RemasterPipeline/qa/stream/stream_bench.py"
gpu() { nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader | tr -d ' '; }
run() { local name=$1; shift; echo "$(date +%T) gpu $(gpu) $name" >> "$OUT/gpu.log"; $B "$OUT/$P-$name.json" "$@" 2>&1 | tail -1 | tee -a "$OUT/summary.txt"; echo "$(date +%T) gpu $(gpu) end" >> "$OUT/gpu.log"; }
run std-fast    --quality std --seconds 40
run std-20M-40  --quality std --seconds 40 --kbit 20000 --delay-ms 40 --settle 25
run std-8M-40   --quality std --seconds 40 --kbit 8000  --delay-ms 40 --settle 40
run vr-fast     --quality vr  --seconds 40 --kind headset --settle 12
run vr-20M-40   --quality vr  --seconds 40 --kind headset --kbit 20000 --delay-ms 40 --settle 30
run low-fast    --quality low --seconds 40
