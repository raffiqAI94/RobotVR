#!/bin/bash
# Tatweer Live Ops · control room connector (macOS)
#
# Run on the control room MacBook:
#     curl -fsSL http://__HOST__:__PORT__/connect.sh | bash
# To disconnect:
#     curl -fsSL http://__HOST__:__PORT__/connect.sh | bash -s stop
#
# It opens a secure tunnel to the robot-site workstation over Tailscale, links a Quest 3 that is
# plugged into this Mac, and opens the operations dashboard. Live video and the headset view need
# a secure origin, which is why everything is opened as http://localhost.

HOST="__HOST__"; PORT="__PORT__"; TLS_PORT="__TLS__"; SITE_USER="${LIVEOPS_USER:-__USER__}"
URL="http://localhost:$PORT"
bold() { printf '\033[1m%s\033[0m\n' "$*"; }
note() { printf '  %s\n' "$*"; }

find_adb() {
  command -v adb 2>/dev/null && return
  for candidate in "$HOME/Library/Android/sdk/platform-tools/adb" /opt/homebrew/bin/adb /usr/local/bin/adb \
      "/Applications/Meta Quest Developer Hub.app/Contents/Resources/bin/adb"; do
    [ -x "$candidate" ] && { echo "$candidate"; return; }
  done
}
ADB="$(find_adb)"

if [ "${1:-}" = "stop" ]; then
  pkill -f "ssh .*$PORT:127.0.0.1:$PORT" 2>/dev/null; pkill -f "ssh .*$TLS_PORT:$HOST:$TLS_PORT" 2>/dev/null
  [ -n "$ADB" ] && "$ADB" reverse --remove "tcp:$PORT" 2>/dev/null
  note "tunnels closed"
  exit 0
fi

bold "Tatweer Remote Operations Center · connecting to the site"

# 1. Site reachable over Tailscale?
if ! nc -z -G 4 "$HOST" "$PORT" 2>/dev/null; then
  note "The site workstation ($HOST) does not answer on port $PORT."
  note "Check that Tailscale is connected on this Mac and that the site was started with: scripts/liveops.sh start"
  exit 1
fi
note "site workstation reachable over Tailscale"

# 2. Tunnels. One SSH session carries both:
#    - the dashboard for this Mac (localhost only)
#    - a relay for a headset on the same Wi-Fi as this Mac (HTTPS, all interfaces)
FORWARDS=()
curl -fs -m 2 "$URL/api/status" > /dev/null 2>&1 || FORWARDS+=(-L "127.0.0.1:$PORT:127.0.0.1:$PORT")
nc -z -G 1 127.0.0.1 "$TLS_PORT" 2>/dev/null || FORWARDS+=(-L "0.0.0.0:$TLS_PORT:$HOST:$TLS_PORT")
if [ ${#FORWARDS[@]} -gt 0 ]; then
  ssh -f -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -o StrictHostKeyChecking=accept-new \
      "${FORWARDS[@]}" "$SITE_USER@$HOST"
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -fs -m 1 "$URL/api/status" > /dev/null 2>&1 && break; sleep 0.4; done
fi
if ! curl -fs -m 2 "$URL/api/status" > /dev/null 2>&1; then
  note "The SSH tunnel could not be opened as $SITE_USER@$HOST."
  note "If your login on the workstation is different: curl -fsSL http://$HOST:$PORT/connect.sh | LIVEOPS_USER=name bash"
  exit 1
fi
note "tunnel open"
STATUS="$(curl -fs -m 2 "$URL/api/status")"
case "$STATUS" in *'"robot": true'*) note "robot node online" ;; *) note "gateway is up, robot node is not streaming yet" ;; esac
LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
if [ -n "$LAN_IP" ]; then
  # Check the headset relay end to end, then tell the dashboard which address the Quest should open.
  RELAY_OK=0; curl -ksf -m 4 "https://$LAN_IP:$TLS_PORT/api/status" > /dev/null 2>&1 && RELAY_OK=1
  curl -fs -m 3 "$URL/api/relay?ip=$LAN_IP&port=$TLS_PORT&ok=$RELAY_OK" > /dev/null 2>&1
  [ "$RELAY_OK" = 1 ] && note "headset relay ready on this Mac ($LAN_IP)" || note "headset relay did not answer on $LAN_IP:$TLS_PORT (macOS firewall? allow incoming connections for ssh)"
else
  note "this Mac has no Wi-Fi address: join the Wi-Fi the Quest is on, then run this again"
fi

# 3. Headset
HEADSET=0
if [ -n "$ADB" ]; then
  for serial in $("$ADB" devices | awk 'NR>1 && $2=="device" {print $1}'); do
    "$ADB" -s "$serial" reverse "tcp:$PORT" "tcp:$PORT" > /dev/null && HEADSET=1
    "$ADB" -s "$serial" shell am start -a android.intent.action.VIEW -d "$URL/?xr=1" -p com.oculus.browser > /dev/null 2>&1 \
      || "$ADB" -s "$serial" shell am start -a android.intent.action.VIEW -d "$URL/?xr=1" > /dev/null 2>&1
    note "headset $serial linked · the control room page is opening in its browser"
  done
  if [ "$HEADSET" = 0 ]; then
    note "no authorised headset on USB. Plug the Quest 3 in, put it on and accept 'Allow USB debugging', then run this again."
  fi
else
  note "adb not found. Install it once with: brew install android-platform-tools   (or install Meta Quest Developer Hub)"
fi

# 4. Dashboard on this Mac
open -a "Google Chrome" "$URL/" 2>/dev/null || open "$URL/"

echo
bold "Ready"
note "Dashboard (this Mac)    $URL"
echo
bold "Headset · pick one"
if [ "$HEADSET" = 1 ]; then
  note "USB cable (linked)      the page is open in the Quest browser: choose 'Enter mixed reality'"
else
  note "USB cable               plug the Quest 3 into this Mac, accept USB debugging, run this command again"
fi
if [ -n "$LAN_IP" ]; then
  note "Wi-Fi, no cable         Quest on the same Wi-Fi as this Mac. In the Quest browser open:"
  note "                            https://$LAN_IP:$TLS_PORT"
  note "                        On the warning page: Advanced, then Proceed. Then 'Enter mixed reality'."
  note "                        If macOS asks whether ssh may accept incoming connections, allow it."
fi
note "Tailscale on the Quest  open https://$HOST:$TLS_PORT in the Quest browser"
