#!/usr/bin/env python3
"""Grab comparable atlas frames on every site: at the dock, and at the staged incident.
   shots.py <out folder> <label> [site ...]      -> <folder>/<site>_<label>.png (dock) and <site>_incident_<label>.png, plus one PNG per tile"""
import json, subprocess, sys, time
here = __file__.rsplit("/", 1)[0]
folder, label = sys.argv[1], sys.argv[2]
sites = sys.argv[3:] or ["adnoc", "civildefence", "police"]
def ctl(*a): return subprocess.run(["python3", here + "/ctl.py", *a], capture_output=True, text=True).stdout
def state():
    for _ in range(20):   # the gateway may be restarting: wait for it
        out = ctl("--state").splitlines()
        if out: return json.loads(out[0])
        time.sleep(1.5)
    raise SystemExit("gateway not answering")
for site in sites:
    if state()["site"] != site:
        ctl(json.dumps({"cmd": "site", "s": site}))
        for _ in range(30):
            time.sleep(1)
            try:
                if state()["site"] == site: break
            except Exception: pass
        time.sleep(3)
    ctl(json.dumps({"cmd": "mode", "s": "manual"}), json.dumps({"cmd": "mission", "s": "restart"}), json.dumps({"cmd": "select", "s": ""}), json.dumps({"cmd": "centre"}))
    time.sleep(3.5)
    print(ctl("--grab", "%s/%s_%s.png" % (folder, site, label), "--tiles").splitlines()[0][:150])
    ctl(json.dumps({"cmd": "incident", "s": "trigger"}))
    for _ in range(40):
        time.sleep(1)
        if state()["alert"]["active"]: break
    time.sleep(5)
    print(ctl("--grab", "%s/%s_incident_%s.png" % (folder, site, label), "--tiles").splitlines()[0][:150])
    ctl(json.dumps({"cmd": "incident", "s": "clear"}), json.dumps({"cmd": "mode", "s": "manual"}), json.dumps({"cmd": "mission", "s": "restart"}))
