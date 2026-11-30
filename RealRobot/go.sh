#!/bin/bash
# On the owner's call: start the bridge on the robot (read-only) and the Real Robot view on this workstation.
#   go.sh start | stop | status
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"; ROBOT="robot@$(cat ~/.config/tatweerxr/robot_address)"; RUN="$HERE/run"; mkdir -p "$RUN"
case "${1:-status}" in
  start)
    ssh -n -o BatchMode=yes "$ROBOT" '~/tatweerxr_ws/start_bridge.sh' || exit 1
    if [ -f "$RUN/station.pid" ] && kill -0 "$(cat "$RUN/station.pid")" 2>/dev/null; then echo "station already running"; else
      nohup "$HERE/station/start_station.sh" < /dev/null >> "$RUN/station.log" 2>&1 & echo $! > "$RUN/station.pid"; sleep 2; fi
    echo "Real Robot view: http://127.0.0.1:8720/" ;;
  stop)
    [ -f "$RUN/station.pid" ] && kill "$(cat "$RUN/station.pid")" 2>/dev/null; rm -f "$RUN/station.pid"
    ssh -o BatchMode=yes "$ROBOT" '~/tatweerxr_ws/stop_bridge.sh' ;;
  control)
    # go.sh control on | off : switch drive and commands in the robot-side configuration (this folder's own file) and restart the bridge.
    # Only on the owner's explicit instruction. "off" is the installed default.
    case "${2:-}" in on|off) ;; *) echo "go.sh control on|off"; exit 2 ;; esac
    ssh -n -o BatchMode=yes "$ROBOT" "python3 ~/tatweerxr_ws/set_control.py $2 && ~/tatweerxr_ws/stop_bridge.sh && ~/tatweerxr_ws/start_bridge.sh" ;;
  status)
    ssh -o BatchMode=yes "$ROBOT" 'P=$(cat ~/tatweerxr_ws/run/bridge.pid 2>/dev/null); if [ -n "$P" ] && kill -0 "$P" 2>/dev/null; then echo "robot bridge: running (pid $P)"; tail -2 ~/tatweerxr_ws/logs/bridge.log; else echo "robot bridge: stopped"; fi'
    if [ -f "$RUN/station.pid" ] && kill -0 "$(cat "$RUN/station.pid")" 2>/dev/null; then echo "station: running, http://127.0.0.1:8720/"; else echo "station: stopped"; fi ;;
esac
