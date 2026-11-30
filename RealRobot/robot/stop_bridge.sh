#!/bin/bash
# Stops the TatweerXR bridge: the process this folder started, and any other copy of this folder's bridge.
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
PIDS="$(cat "$HERE/run/bridge.pid" 2>/dev/null) $(pgrep -u "$(id -u)" -f "python3 $HERE/[t]atweerxr_bridge.py")"
N=0
for PID in $PIDS; do
  if kill -0 "$PID" 2>/dev/null && grep -q "$HERE/tatweerxr_bridge.py" "/proc/$PID/cmdline" 2>/dev/null; then
    kill -TERM "$PID"; for _ in 1 2 3 4 5 6; do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
    kill -0 "$PID" 2>/dev/null && kill -KILL "$PID"; N=$((N + 1))
  fi
done
[ "$N" -gt 0 ] && echo "bridge stopped" || echo "bridge is not running"
rm -f "$HERE/run/bridge.pid"
