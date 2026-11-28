#!/usr/bin/env python3
"""Look development: set values of the running site's look and grab the result.
   tune.py <out.png> name=value name=r,g,b ...     (see SiteLook.cs for the names)"""
import json, subprocess, sys, time
here = __file__.rsplit("/", 1)[0]
out = sys.argv[1]
cmds = []
for item in sys.argv[2:]:
    name, value = item.split("=")
    v = [float(x) for x in value.split(",")] + [0, 0]
    cmds.append(json.dumps({"cmd": "tune", "s": name, "a": v[0], "b": v[1], "c": v[2]}))
if cmds: subprocess.run(["python3", here + "/ctl.py", *cmds])
time.sleep(1.6)
print(subprocess.run(["python3", here + "/ctl.py", "--grab", out, "--tiles"], capture_output=True, text=True).stdout.splitlines()[0][:110])
from PIL import Image
im = Image.open(out); w, h = im.size
im.resize((1600, int(1600 * h / w))).save(out.replace(".png", "_s.png"))
