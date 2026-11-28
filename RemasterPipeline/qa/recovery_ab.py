#!/usr/bin/env python3
"""After a fall-back to 30 fps (the node's own rule when it cannot hold 60 on the shared GPU), does the stream return to
60? The node returns once its smoothed frame work stays under 13 ms for 20 s. This forces the fall-back with the node's
test hook ({"cmd":"tune","s":"throttle"}) on the STAGING stack (loopback 8700) and times the way back, per site, for
each player given (original first, then the candidate).
   recovery_ab.py <out.json> <player> [<player> ...]      e.g. recovery_ab.py Captures/x/recovery.json player-baseline player"""
import json, os, subprocess, sys, time, urllib.request
DEV = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
S = os.path.join(DEV, "LiveOpsStaging/scripts/staging.sh"); CTL = os.path.join(DEV, "LiveOpsStaging/tests/ctl.py")
def status(port):
    try: return json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/status" % port, timeout=3))
    except Exception: return None
def ctl(cmd): subprocess.run([sys.executable, CTL, json.dumps(cmd)], capture_output=True, timeout=20)
def work_ms():
    try:
        out = subprocess.run([sys.executable, CTL, "--state"], capture_output=True, text=True, timeout=20).stdout
        i = out.find("{"); return json.loads(out[i:]).get("workMs") if i >= 0 else None
    except Exception: return None
def prod_ok():
    d = status(8600)
    return d is not None and d["video"].get("fps") == 60 and not any(c.get("view") == "headset" for c in d.get("clients") or [])
out, players = sys.argv[1], sys.argv[2:]
res = []
for player in players:
    for _ in range(60):
        if prod_ok(): break
        time.sleep(10)
    else: sys.exit("production not at 60 fps or a headset is connected: not running")
    subprocess.run([S, "stop"], capture_output=True)
    subprocess.run([S, "start"], capture_output=True, env=dict(os.environ, STAGING_PLAYER=player))
    commit = open(os.path.join(DEV, "Staging", player, "BUILD_INFO")).read().split("commit ")[1][:7]
    for site in ("adnoc", "civildefence", "police"):
        ctl({"cmd": "site", "s": site}); time.sleep(30)
        before = status(8700) or {}
        w0 = work_ms()
        ctl({"cmd": "tune", "s": "throttle"}); t0 = time.time()
        back, samples = None, []
        while time.time() - t0 < 120:
            time.sleep(2)
            d = status(8700) or {}
            rate = (d.get("video") or {}).get("fps")
            if int(time.time() - t0) % 10 < 2: samples.append(work_ms())
            if rate == 60 and time.time() - t0 > 5: back = round(time.time() - t0, 1); break
        p = status(8600) or {}
        row = {"player": player, "commit": commit, "site": site, "fps_before": (before.get("stats") or {}).get("fps"),
               "work_ms_before": w0, "work_ms_while_30": [s for s in samples if s is not None],
               "back_to_60_s": back, "production_fps_after": (p.get("stats") or {}).get("fps")}
        res.append(row); print(json.dumps(row), flush=True)
    subprocess.run([S, "stop"], capture_output=True)
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
json.dump(res, open(out, "w"), indent=1)
