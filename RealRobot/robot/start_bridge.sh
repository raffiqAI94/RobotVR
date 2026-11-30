#!/bin/bash
# Starts the TatweerXR bridge in the background (log: logs/bridge.log). Nothing starts it automatically:
# no systemd unit, no autostart. It only uses the robot's ROS environment script read-only.
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
mkdir -p "$HERE/logs" "$HERE/run"
if [ -f "$HERE/run/bridge.pid" ] && kill -0 "$(cat "$HERE/run/bridge.pid")" 2>/dev/null; then echo "already running (pid $(cat "$HERE/run/bridge.pid"))"; exit 0; fi
ENV_SCRIPT="${TATWEERXR_ROS_ENV:-$HOME/gps_ws/src/d1max_master_bringup/scripts/b2_env.sh}"
[ -f "$ENV_SCRIPT" ] || { echo "ROS environment script not found: $ENV_SCRIPT"; exit 1; }
# shellcheck disable=SC1090
source "$ENV_SCRIPT" >/dev/null 2>&1
python3 "$HERE/tatweerxr_bridge.py" --config "$HERE/bridge.yaml" --selftest || { echo "selftest failed: not started"; exit 1; }
nohup nice -n 5 python3 "$HERE/tatweerxr_bridge.py" --config "$HERE/bridge.yaml" < /dev/null >> "$HERE/logs/bridge.log" 2>&1 &
echo $! > "$HERE/run/bridge.pid"
sleep 3
if kill -0 "$(cat "$HERE/run/bridge.pid")" 2>/dev/null; then echo "bridge started (pid $(cat "$HERE/run/bridge.pid"))"; tail -3 "$HERE/logs/bridge.log"; else echo "bridge did not stay up:"; tail -15 "$HERE/logs/bridge.log"; exit 1; fi
