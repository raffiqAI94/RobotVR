#!/usr/bin/env python3
"""Select an asset, grab the atlas and mark where its reported bearing falls in the pano tile.  mark.py <asset id> <out prefix>"""
import json, subprocess, sys, time
from PIL import Image, ImageDraw
aid, out = sys.argv[1], sys.argv[2]
here = __file__.rsplit("/", 1)[0]
subprocess.run(["python3", here + "/ctl.py", json.dumps({"cmd": "select", "s": aid})], stdout=subprocess.DEVNULL)
time.sleep(float(sys.argv[3]) if len(sys.argv) > 3 else 2.5)
st = json.loads(subprocess.run(["python3", here + "/ctl.py", "--state"], capture_output=True, text=True).stdout.splitlines()[0])
print(subprocess.run(["python3", here + "/ctl.py", "--grab", out + ".png", "--tiles"], capture_output=True, text=True).stdout.splitlines()[0])
a = next(x for x in st["assets"] if x["id"] == aid)
pano = Image.open(out + "_pano.png"); W, H = pano.size
x, y = (a["az"] + 110) / 220 * W, (40 - a["el"]) / 90 * H
print("%s az %.1f el %.1f d %.1f -> pano pixel (%.0f, %.0f) | ptzOn %r pan %.1f tilt %.1f fov %.1f" % (aid, a["az"], a["el"], a["d"], x, y, st.get("ptzOn"), st["pan"], st["tilt"], st["fov"]))
d = ImageDraw.Draw(pano)
for r in (26, 27): d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 0, 255))
d.line((x - 44, y, x - 12, y), fill=(255, 0, 255), width=2); d.line((x + 12, y, x + 44, y), fill=(255, 0, 255), width=2)
box = (int(max(0, min(W - 640, x - 320))), int(max(0, min(H - 480, y - 240))))
crop = pano.crop((box[0], box[1], box[0] + 640, box[1] + 480))
ptz = Image.open(out + "_ptz.png").resize((640, 360))
sheet = Image.new("RGB", (1290, 480), (20, 20, 20)); sheet.paste(crop, (0, 0)); sheet.paste(ptz, (650, 60)); sheet.save(out + "_check.png")
