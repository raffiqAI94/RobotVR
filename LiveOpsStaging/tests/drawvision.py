#!/usr/bin/env python3
"""Grabs a frame and draws the detector's current boxes on the ptz tile (for checking alignment).  drawvision.py <out.png>"""
import json, subprocess, sys
from PIL import Image, ImageDraw
here = __file__.rsplit("/", 1)[0]; out = sys.argv[1]
st = json.loads(subprocess.run(["python3", here + "/ctl.py", "--state"], capture_output=True, text=True).stdout.splitlines()[0])
subprocess.run(["python3", here + "/ctl.py", "--grab", out, "--tiles"], capture_output=True)
im = Image.open(out.replace(".png", "_ptz.png")).convert("RGB"); w, h = im.size; d = ImageDraw.Draw(im)
colour = {"asset": (60, 220, 130), "hotspot": (255, 70, 80), "vapour": (255, 180, 40), "smoke": (255, 180, 40), "person": (40, 180, 240), "vehicle": (160, 140, 255), "gauge": (60, 220, 130)}
for v in st.get("vision") or []:
    u0, v0, u1, v1 = v["box"]; c = colour.get(v["kind"], (255, 255, 255))
    d.rectangle([u0 * w, v0 * h, u1 * w, v1 * h], outline=c, width=3)
    d.text((u0 * w + 4, max(0, v0 * h - 12)), "%s %s %.2f" % (v["kind"], v["label"][:24], v["conf"]), fill=c)
im.save(out.replace(".png", "_boxes.png")); print(len(st.get("vision") or []), "boxes drawn ->", out.replace(".png", "_boxes.png"))
