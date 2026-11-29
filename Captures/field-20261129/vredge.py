#!/usr/bin/env python3
"""How the whole headset field looks on the vr stream: Quest-like 110° preview, panels hidden; then a sudden 60° head turn
photographed 0.15 s and 1.5 s after (before / after the focus window catches up).   vredge.py <out dir>"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
DEV = Path("/data/Raffiq/TatweerXR_Remaster"); S, CTL = DEV / "LiveOpsStaging/scripts/staging.sh", DEV / "LiveOpsStaging/tests/ctl.py"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
status = lambda: json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status", timeout=4))
ctl = lambda *c: subprocess.run([sys.executable, str(CTL)] + [json.dumps(x) for x in c], capture_output=True, timeout=30)
subprocess.run([str(S), "stop"], capture_output=True); subprocess.run([str(S), "start"], capture_output=True)
ctl({"cmd": "site", "s": "adnoc"}); time.sleep(22)
ctl({"cmd": "autoack", "a": 0}, {"cmd": "mode", "s": "manual"}, {"cmd": "mission", "s": "restart"}, {"cmd": "pano", "s": "front"}); time.sleep(5)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    vr = b.new_page(viewport={"width": 1600, "height": 1000})
    vr.goto("http://127.0.0.1:8700/?simxr=vr&welcome=0&fov=110", wait_until="domcontentloaded"); time.sleep(8)
    vr.evaluate("async () => { const m = await import('/js/net.js'); m.hello('headset'); }")
    for _ in range(30):
        time.sleep(1)
        if status()["video"].get("quality") == "vr": break
    time.sleep(8)
    vr.evaluate("() => { const d = window.liveopsDeck; for (const n in d.slots) d.slots[n].open = false; }")
    turn = lambda a, e: vr.evaluate("([a, e]) => window.liveopsTurn(a, e)", [a, e])
    turn(0, 0); time.sleep(3); vr.screenshot(path=str(out / "field_ahead.png"))
    turn(-60, 0); time.sleep(0.15); vr.screenshot(path=str(out / "turn60_after_150ms.png"))
    time.sleep(1.35); vr.screenshot(path=str(out / "turn60_after_1500ms.png"))
    b.close()
subprocess.run([str(S), "stop"], capture_output=True)
print("ok")
