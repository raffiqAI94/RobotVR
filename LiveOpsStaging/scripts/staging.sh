#!/bin/bash
# Remaster STAGING launcher. Runs a second gateway + robot node from the dev checkout, isolated from production:
#   loopback only (no Tailscale address, no HTTPS), ports 8700 / 9710 / 9711, own data, logs, temp and Unity
#   config folders, own player build in <checkout>/Staging/player. Production (port 8600) is never touched.
#
#   staging.sh start [--quality std|ultra|low] [--robot-arg ARG]... [--tts]   start gateway + robot node
#   staging.sh stop | status | logs
#   staging.sh gateway [--tts]                                                 start the gateway only
#
# The assistant's speech engines are off by default in staging (--tts turns them on for assistant tests).

CHECKOUT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
ROOT="$CHECKOUT/LiveOpsStaging"
STAGE="$CHECKOUT/Staging"
RUN="$STAGE/run"; LOGS="$STAGE/logs"; PLAYER="$STAGE/${STAGING_PLAYER:-player}/TatweerRobotNode.x86_64"   # STAGING_PLAYER=player-baseline for A/B checks
PORT=8700; CONTROL=9710; FRAMES=9711
[ "$PORT" = 8600 ] && { echo "refusing: 8600 is production"; exit 2; }
mkdir -p "$RUN" "$LOGS" "$STAGE/data" "$STAGE/tmp" "$STAGE/xdg"
export TATWEER_LIVEOPS_DATA="${STAGING_DATA:-$STAGE/data}"
export TATWEER_REAL_STATION="${TATWEER_REAL_STATION:-http://127.0.0.1:9}"      # never the live robot's station (8720): a closed port unless a test names a mock

alive() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }

stop_one() {
  if alive "$1"; then
    kill "$(cat "$RUN/$1.pid")" 2>/dev/null
    for _ in $(seq 1 20); do alive "$1" || break; sleep 0.3; done
    alive "$1" && kill -9 "$(cat "$RUN/$1.pid")" 2>/dev/null
    echo "stopped staging $1"
  fi
  rm -f "$RUN/$1.pid"
}

start_gateway() {
  local tts="off"
  [ "$1" = "--tts" ] && tts="kokoro"
  if alive gateway; then echo "staging gateway already running"; return; fi
  TATWEER_TTS="$tts" nohup python3 "$ROOT/gateway/gateway.py" --local-only --port "$PORT" --tls-port 0 \
    --control-port "$CONTROL" --frame-port "$FRAMES" >> "$LOGS/gateway.log" 2>&1 &
  echo $! > "$RUN/gateway.pid"
  echo "staging gateway started (http://127.0.0.1:$PORT, tts $tts)"
}

start() {
  local robot_args=() tts=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --quality) robot_args+=(-liveopsQuality "$2"); shift ;;
      --robot-arg) robot_args+=("$2"); shift ;;
      --tts) tts="--tts" ;;
      *) echo "unknown option: $1"; exit 2 ;;
    esac
    shift
  done
  [ -x "$PLAYER" ] || { echo "staging player missing: $PLAYER (build it with RemasterPipeline/unity/build-staging.sh)"; exit 1; }
  local display="${DISPLAY:-:1}"
  [ -S "/tmp/.X11-unix/X${display#:}" ] || { echo "no X display $display"; exit 1; }
  start_gateway $tts
  if ! alive robot; then
    # Own TMPDIR and XDG config so the staging player never shares Unity caches/prefs with production.
    DISPLAY="$display" TMPDIR="$STAGE/tmp" XDG_CONFIG_HOME="$STAGE/xdg" nohup "$PLAYER" -batchmode -force-vulkan -liveops \
      -liveopsPort "$CONTROL" "${robot_args[@]}" -logFile "$LOGS/player.log" > /dev/null 2>&1 &
    echo $! > "$RUN/robot.pid"
    echo "staging robot node started"
  fi
  for _ in $(seq 1 60); do
    curl -fs "http://127.0.0.1:$PORT/api/status" 2>/dev/null | grep -q '"robot": true' && break
    sleep 0.5
  done
  status
}

status() {
  alive gateway && echo "staging gateway    running (pid $(cat "$RUN/gateway.pid"))" || echo "staging gateway    stopped"
  alive robot && echo "staging robot node running (pid $(cat "$RUN/robot.pid"))" || echo "staging robot node stopped"
  alive gateway && echo "site link          $(curl -fs "http://127.0.0.1:$PORT/api/status" 2>/dev/null || echo 'not answering yet')"
}

case "${1:-}" in
  start) shift; start "$@" ;;
  gateway) shift; start_gateway "$@" ;;
  stop) stop_one robot; stop_one gateway ;;
  status) status ;;
  logs) tail -n 20 -F "$LOGS/gateway.log" "$LOGS/player.log" ;;
  *) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
