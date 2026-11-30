#!/bin/bash
# Copies the bridge into its own folder on the robot (~/tatweerxr_ws) and prepares the token. It starts NOTHING and
# touches nothing outside that folder. Run from the TatweerXR workstation:   install_on_robot.sh robot@<robot address>
set -euo pipefail
TARGET="${1:?robot login, e.g. robot@<address>}"
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ME="$(tailscale ip -4 | head -1)"; [ -n "$ME" ] || { echo "this workstation has no Tailscale address"; exit 1; }
STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
cp "$HERE"/robot/{tatweerxr_bridge.py,zone.py,video.py,ptz.py,bridge.yaml,start_bridge.sh,stop_bridge.sh,set_control.py,README.md} "$STAGE/"
python3 - "$STAGE/bridge.yaml" "$ME" <<'PY'
import sys, re
p, me = sys.argv[1], sys.argv[2]; s = open(p).read()
assert "allow: []" in s; open(p, "w").write(s.replace("allow: []", 'allow: ["%s"]' % me, 1))
PY
python3 - "$STAGE/bridge.yaml" <<'PY' || { echo "refusing: drive and commands must be off in the installed configuration (switch them on afterwards with go.sh control on)"; exit 1; }
import sys, yaml
c = yaml.safe_load(open(sys.argv[1])); sys.exit(0 if c["drive"]["enabled"] is False and c["commands"]["enabled"] is False else 1)
PY
ssh -o BatchMode=yes "$TARGET" 'mkdir -p ~/tatweerxr_ws && chmod 700 ~/tatweerxr_ws'
rsync -a --chmod=F644,D755 -e "ssh -o BatchMode=yes" "$STAGE/" "$TARGET:tatweerxr_ws/"
ssh -o BatchMode=yes "$TARGET" 'cd ~/tatweerxr_ws && chmod +x start_bridge.sh stop_bridge.sh && umask 077 && mkdir -p secrets logs run && { [ -s secrets/token ] || python3 -c "import secrets; print(secrets.token_urlsafe(32))" > secrets/token; } && ls -la'
mkdir -p ~/.config/tatweerxr && chmod 700 ~/.config/tatweerxr
scp -q -o BatchMode=yes "$TARGET:tatweerxr_ws/secrets/token" ~/.config/tatweerxr/bridge_token && chmod 600 ~/.config/tatweerxr/bridge_token
echo "${TARGET#*@}" > ~/.config/tatweerxr/robot_address; chmod 600 ~/.config/tatweerxr/robot_address
echo "installed (not started). Token copied to ~/.config/tatweerxr/bridge_token (not shown)."
