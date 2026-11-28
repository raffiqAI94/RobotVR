#!/usr/bin/env python3
"""Open the control room in Chrome and save a screenshot.  shot.py <path?query> <out.png> [wait_s] [WxH] [keys...]
   LIVEOPS_URL=http://127.0.0.1:8610/ points it at the replay server (tests/replay.py)."""
import os, sys, time
from playwright.sync_api import sync_playwright

path, out = sys.argv[1], sys.argv[2]
wait = float(sys.argv[3]) if len(sys.argv) > 3 else 5
size = sys.argv[4] if len(sys.argv) > 4 else "1512x945"
keys = sys.argv[5:]
w, h = map(int, size.split("x"))
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"])
    page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    logs = []
    page.on("console", lambda m: logs.append(m.type + ": " + m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: logs.append("pageerror: " + str(e)))
    page.goto(os.environ.get("LIVEOPS_URL", "http://127.0.0.1:8700/") + path)
    time.sleep(wait)
    for k in keys:
        if k.startswith("click:"):
            x, y = map(float, k[6:].split(",")); page.mouse.move(x, y); time.sleep(0.2); page.mouse.click(x, y)
        elif k.startswith("move:"):
            x, y = map(float, k[5:].split(",")); page.mouse.move(x, y)
        elif k.startswith("wait:"):
            time.sleep(float(k[5:])); continue
        else:
            page.keyboard.press(k)
        time.sleep(0.6)
    page.screenshot(path=out)
    info = page.evaluate("() => ({secure: isSecureContext, decoder: 'VideoDecoder' in window, xr: !!navigator.xr})")
    print(info, *logs[:12], sep="\n")
    browser.close()
