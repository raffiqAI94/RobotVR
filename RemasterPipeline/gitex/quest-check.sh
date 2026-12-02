#!/usr/bin/env bash
# Connect a USB-debugging headset to the isolated staging control room using loopback.
set -euo pipefail
which adb >/dev/null || { echo "Android platform-tools are required"; exit 2; }
mapfile -t serials < <(adb devices | awk '$2 == "device" {print $1}')
if [[ ${#serials[@]} != 1 ]]; then echo "Connect and authorize one Quest via USB, then repeat."; exit 2; fi
device=(-s "${serials[0]}")
model=$(adb "${device[@]}" shell getprop ro.product.model | tr -d '\r')
[[ "$model" == *Quest* ]] || { echo "Connected device is not identified as a Quest"; exit 2; }
curl -fsS http://127.0.0.1:8700/api/status >/dev/null
adb "${device[@]}" reverse tcp:8700 tcp:8700
trap 'adb "${device[@]}" reverse --remove tcp:8700 >/dev/null' EXIT
adb "${device[@]}" shell am start -a android.intent.action.VIEW -d http://localhost:8700/ -p com.oculus.browser >/dev/null
echo "Choose Simulator Mode and Solar PV plant. Enter VR, drive and reverse, select PV-R17, then switch to Desalination. Inspect the gauge and take two photographs. Exit VR before leaving this test."
python3 - <<'PY'
import json,time,urllib.request
deadline=time.monotonic()+150
seen=False
while time.monotonic()<deadline:
    with urllib.request.urlopen("http://127.0.0.1:8700/api/status",timeout=3) as res:
        data=json.load(res)
    immersed=data.get("stats",{}).get("immersed",False)
    if immersed and not seen:
        print("Staging gateway observed headset immersion.",flush=True)
        seen=True
    if seen and not immersed:
        print("Headset session completed. Record operator observations of comfort, readability and drops.")
        break
    time.sleep(1)
else:
    raise SystemExit("No complete entry/exit observed before timeout.")
PY
