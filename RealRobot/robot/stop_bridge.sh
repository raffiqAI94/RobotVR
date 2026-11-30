#!/bin/bash
# Stops the TatweerXR bridge (only the process this folder started).
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
PID="$(cat "$HERE/run/bridge.pid" 2>/dev/null)"
if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null && grep -q tatweerxr_bridge "/proc/$PID/cmdline" 2>/dev/null; then
  kill -INT "$PID"; for _ in 1 2 3 4 5 6; do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
  kill -0 "$PID" 2>/dev/null && kill -TERM "$PID"
  echo "bridge stopped"
else echo "bridge is not running"; fi
rm -f "$HERE/run/bridge.pid"
