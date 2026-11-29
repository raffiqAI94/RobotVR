#!/usr/bin/env python3
"""The same headset view, first from the std stream (what the headset got until now), then from the vr stream with the
focus window. Staging only. Also samples the robot's frame work and the stream rate on the vr stream.
   vrcompare.py <out dir>"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
from PIL import Image

DEV = Path("/data/Raffiq/TatweerXR_Remaster")
S, CTL = DEV / "LiveOpsStaging/scripts/staging.sh", DEV / "LiveOpsStaging/tests/ctl.py"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
status = lambda: json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status", timeout=4))
ctl = lambda *c: subprocess.run([sys.executable, str(CTL)] + [json.dumps(x) for x in c], capture_output=True, timeout=30)


def state():
    o = subprocess.run([sys.executable, str(CTL), "--state"], capture_output=True, text=True, timeout=30).stdout
    i = o.find("{"); return json.loads(o[i:]) if i >= 0 else {}


subprocess.run([str(S), "stop"], capture_output=True); subprocess.run([str(S), "start"], capture_output=True)
ctl({"cmd": "site", "s": "adnoc"}); time.sleep(22)
ctl({"cmd": "autoack", "a": 0}, {"cmd": "mode", "s": "manual"}, {"cmd": "mission", "s": "restart"}, {"cmd": "pano", "s": "front"}); time.sleep(5)
notes = {}
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    vr = b.new_page(viewport={"width": 1600, "height": 1000})
    # fov 55 on a 1600 px page = 29 px per degree on screen: finer than either stream, so the stream's own detail shows
    vr.goto("http://127.0.0.1:8700/?simxr=vr&welcome=0&fov=55", wait_until="domcontentloaded"); time.sleep(10)
    turn = lambda a, e: vr.evaluate("([a, e]) => window.liveopsTurn(a, e)", [a, e])
    hide = "() => { const d = window.liveopsDeck; for (const n in d.slots) d.slots[n].open = false; d.dirty.status = true; }"
    vr.evaluate(hide)
    views = [("ahead", 0, -4), ("left", -35, -6), ("right", 30, -4)]
    notes["std"] = {k: status()["video"].get(k) for k in ("w", "h", "fps", "quality", "kbps")}
    for name, a, e in views:
        turn(a, e); time.sleep(2.5); vr.screenshot(path=str(out / ("std_%s.png" % name)))
    vr.evaluate("async () => { const m = await import('/js/net.js'); m.hello('headset'); }")
    for _ in range(30):
        time.sleep(1)
        v = status()["video"]
        if v.get("quality") == "vr" and (v.get("layout") or {}).get("focus"):
            break
    time.sleep(8)
    vr.evaluate(hide)
    notes["vr"] = {k: status()["video"].get(k) for k in ("w", "h", "fps", "quality", "kbps")}
    for name, a, e in views:
        turn(a, e); time.sleep(3); vr.screenshot(path=str(out / ("vr_%s.png" % name)))
    rows = []
    for _ in range(8):
        time.sleep(2.5); rows.append(((status().get("stats") or {}).get("fps"), round(state().get("workMs") or 0, 1)))
    notes["vr_rate_and_work_ms"] = rows
    b.close()
subprocess.run([str(S), "stop"], capture_output=True)
# side by side: full view and a 100 % crop from the middle
for name, _, _ in views:
    a, c = Image.open(out / ("std_%s.png" % name)), Image.open(out / ("vr_%s.png" % name))
    w, h = a.size
    box = (w // 2 - 330, h // 2 - 230, w // 2 + 330, h // 2 + 150)
    sheet = Image.new("RGB", (1320 + 30, 380 + 30), (20, 24, 30))
    sheet.paste(a.crop(box), (10, 20)); sheet.paste(c.crop(box), (680, 20))
    sheet.save(out / ("crop_%s.png" % name))
(out / "notes.json").write_text(json.dumps(notes, indent=1))
print(json.dumps(notes, indent=1))
