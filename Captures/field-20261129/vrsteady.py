#!/usr/bin/env python3
"""Is the VR focus window steady while the head trembles, and does it still follow a real turn? Staging only.
A headset preview 'trembles' (random +-2° at 20 Hz) for 6 s, then turns 30° and trembles again; a viewer records the
window centre carried by every frame."""
import asyncio, json, random, struct, subprocess, sys, threading, time, urllib.request
from pathlib import Path
DEV = Path("/data/Raffiq/TatweerXR_Remaster"); S, CTL = DEV / "LiveOpsStaging/scripts/staging.sh", DEV / "LiveOpsStaging/tests/ctl.py"
status = lambda: json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status", timeout=4))
ctl = lambda *c: subprocess.run([sys.executable, str(CTL)] + [json.dumps(x) for x in c], capture_output=True, timeout=30)
subprocess.run([str(S), "stop"], capture_output=True); subprocess.run([str(S), "start"], capture_output=True)
ctl({"cmd": "site", "s": "adnoc"}); time.sleep(20)
rows, stop = [], [False]
def viewer():
    import aiohttp
    async def run():
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect("http://127.0.0.1:8700/ws?view=1", max_msg_size=0) as ws:
                async for m in ws:
                    if stop[0]: break
                    if m.type == aiohttp.WSMsgType.BINARY and m.data[0] == 3:
                        rows.append((time.time(),) + struct.unpack_from("<ff", m.data, 40))
    asyncio.run(run())
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    vr = b.new_page(viewport={"width": 1200, "height": 800})
    vr.goto("http://127.0.0.1:8700/?simxr=vr&welcome=0", wait_until="domcontentloaded"); time.sleep(6)
    vr.evaluate("async () => { const m = await import('/js/net.js'); m.hello('headset'); }")
    for _ in range(30):
        time.sleep(1)
        if status()["video"].get("quality") == "vr": break
    time.sleep(5)
    th = threading.Thread(target=viewer, daemon=True); th.start(); time.sleep(1)
    marks = {}
    for phase, base in (("still", 0.0), ("turned", 30.0)):
        marks[phase] = time.time()
        for _ in range(120):                      # 6 s at 20 Hz
            vr.evaluate("([a, e]) => window.liveopsTurn(a, e)", [base + random.uniform(-2, 2), -3 + random.uniform(-2, 2)]); time.sleep(0.05)
    stop[0] = True; time.sleep(0.5)
    b.close()
subprocess.run([str(S), "stop"], capture_output=True)
for phase in ("still", "turned"):
    t0 = marks[phase]; part = [r for r in rows if t0 + 1.5 <= r[0] <= t0 + 6]
    centres = sorted(set((round(a, 2), round(e, 2)) for _, a, e in part))
    print("%-7s frames %3d · distinct window centres %d: %s" % (phase, len(part), len(centres), centres[:6]))
