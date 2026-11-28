#!/bin/bash
echo "This is the remaster STAGING copy of a production script: use LiveOpsStaging/scripts/staging.sh and RemasterPipeline/unity/unity-batch.sh instead."; exit 2
# Tatweer Live Ops · robot-site workstation launcher
#
#   liveops.sh start [options]   start the gateway and the robot node
#   liveops.sh stop              stop both
#   liveops.sh restart [options]
#   liveops.sh status            show what is running and how the control room connects
#   liveops.sh logs              follow both logs
#
# Options for start/restart:
#   --window          show the robot camera in a window on this workstation (default: headless)
#   --quality NAME    stream preset: low (2304x1296 @ 30), std (2880x1620 @ 60, default) or ultra (3840x2160 @ 60)
#   --tour            move to the next site after each completed mission
#   --fps N           upper limit for the stream frame rate: 60 (default) or 30 for a slower link
#   --attract         unattended booth loop: the robot patrols and handles its incident by itself
#                     (default: the robot waits for the operator, who drives it from the headset)
#   --kbps N          force the video bitrate
#   --software        encode on the CPU instead of NVENC

ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
RUN="$ROOT/run"; LOGS="$ROOT/logs"; PLAYER="$ROOT/player/TatweerRobotNode.x86_64"
PORT=8600
mkdir -p "$RUN" "$LOGS"

alive() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }

stop_one() {
  if alive "$1"; then
    kill "$(cat "$RUN/$1.pid")" 2>/dev/null
    for _ in 1 2 3 4 5 6 7 8 9 10; do alive "$1" || break; sleep 0.3; done
    alive "$1" && kill -9 "$(cat "$RUN/$1.pid")" 2>/dev/null
    echo "stopped $1"
  fi
  rm -f "$RUN/$1.pid"
}

start() {
  local robot_args=() gateway_args=() window=0 fps=60
  while [ $# -gt 0 ]; do
    case "$1" in
      --window) window=1 ;;
      --quality) robot_args+=(-liveopsQuality "$2"); shift ;;
      --robot-arg) robot_args+=("$2"); shift ;;   # pass one argument straight to the robot node (tuning)
      --tour) robot_args+=(-liveopsTour) ;;
      --fps) fps="$2"; shift ;;
      --attract) robot_args+=(-liveopsAttract) ;;
      --kbps) gateway_args+=(--kbps "$2"); shift ;;
      --software) gateway_args+=(--software) ;;
      *) echo "unknown option: $1"; exit 2 ;;
    esac
    shift
  done
  robot_args+=(-liveopsFps "$fps")
  if [ ! -x "$PLAYER" ]; then
    echo "The robot node player is missing: $PLAYER"
    echo "Build it from Unity: Tatweer XR > Live Ops > Build robot node player (Linux), or run scripts/build-robot-node.sh"
    exit 1
  fi
  local display="${DISPLAY:-:1}"
  if [ ! -S "/tmp/.X11-unix/X${display#:}" ]; then
    echo "No desktop session found on display $display. Log in to the workstation desktop first: the robot node needs it to start."
    exit 1
  fi
  if ! alive gateway; then
    nohup python3 "$ROOT/gateway/gateway.py" --port "$PORT" "${gateway_args[@]}" >> "$LOGS/gateway.log" 2>&1 &
    echo $! > "$RUN/gateway.pid"
    echo "gateway started"
  else echo "gateway already running"; fi
  if ! alive robot; then
    local display_args=(-batchmode)
    [ "$window" = 1 ] && display_args=(-screen-fullscreen 0 -screen-width 1280 -screen-height 720)
    # Vulkan on the NVIDIA GPU. The desktop session of this workstation renders OpenGL in software.
    DISPLAY="$display" nohup "$PLAYER" "${display_args[@]}" -force-vulkan -liveops "${robot_args[@]}" -logFile "$LOGS/player.log" > /dev/null 2>&1 &
    echo $! > "$RUN/robot.pid"
    echo "robot node started"
  else echo "robot node already running"; fi
  for _ in $(seq 1 40); do
    curl -fs "http://127.0.0.1:$PORT/api/status" 2>/dev/null | grep -q '"robot": true' && break
    sleep 0.5
  done
  status
}

status() {
  local ip; ip="$(tailscale ip -4 2>/dev/null | head -1)"
  alive gateway && echo "gateway     running (pid $(cat "$RUN/gateway.pid"))" || echo "gateway     stopped"
  alive robot && echo "robot node  running (pid $(cat "$RUN/robot.pid"))" || echo "robot node  stopped"
  if alive gateway; then
    echo "site link   $(curl -fs "http://127.0.0.1:$PORT/api/status" 2>/dev/null || echo 'gateway not answering yet')"
    echo
    echo "This workstation : http://127.0.0.1:$PORT"
    if [ -n "$ip" ]; then
      echo "Control room Mac : curl -fsSL http://$ip:$PORT/connect.sh | bash"
      echo "Headset on tailnet: https://$ip:8643  (accept the certificate once)"
    fi
  fi
}

case "${1:-}" in
  start) shift; start "$@" ;;
  stop) stop_one robot; stop_one gateway ;;
  restart) shift; stop_one robot; stop_one gateway; start "$@" ;;
  status) status ;;
  logs) tail -n 20 -F "$LOGS/gateway.log" "$LOGS/player.log" ;;
  *) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
