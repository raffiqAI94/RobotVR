#!/usr/bin/env python3
"""Browser captures from the STAGING control room (http://127.0.0.1:8700 by default).

  browser_shots.py <out_dir> [site:asset ...]
  default: adnoc:VALVE-V107 civildefence:HYDRANT-H3 police:VAN-C1

For each site: switch the staging robot to it, select the asset (the inspection camera frames it from the dock),
then save the wall display (overview) and the headset preview (?simxr=vr) at 1920x1080, plus one decoded atlas
frame straight from the stream. Never connects to production (refuses port 8600)."""
import asyncio, json, os, struct, subprocess, sys, time
from pathlib import Path
import aiohttp
from playwright.sync_api import sync_playwright

BASE = os.environ.get("LIVEOPS_URL", "http://127.0.0.1:8700").rstrip("/")
import re as _re
if not _re.fullmatch(r"http://127\.0\.0\.1:87\d\d", BASE):
    sys.exit("refusing: staging only (http://127.0.0.1:87xx), got " + BASE)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
pairs = [a.split(":") for a in (sys.argv[2:] or ["adnoc:VALVE-V107", "civildefence:HYDRANT-H3", "police:VAN-C1"])]


async def command(*cmds, wait_site=None, timeout=90):
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(BASE + "/ws", max_msg_size=0) as ws:
            for c in cmds:
                await ws.send_str(json.dumps(c))
            if not wait_site:
                await asyncio.sleep(.5); return True
            end = time.time() + timeout
            async for msg in ws:
                if time.time() > end: return False
                if msg.type == aiohttp.WSMsgType.TEXT:
                    d = json.loads(msg.data)
                    if d.get("t") == "site" and d.get("id") == wait_site: return True
    return False


async def grab_atlas(path, timeout=20):
    """Decode the next keyframe of the stream (the whole atlas) with ffmpeg."""
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(BASE + "/ws?view=1", max_msg_size=0) as ws:
            units, end = [], time.time() + timeout
            async for msg in ws:
                if time.time() > end: return False
                if msg.type != aiohttp.WSMsgType.BINARY: continue
                kind, flags = struct.unpack_from("<BB", msg.data)
                head = 40 if kind == 2 else 28
                if not units and not flags & 1: continue   # wait for a keyframe
                units.append(msg.data[head:])
                if len(units) >= 2: break
    h264 = path.with_suffix(".h264"); h264.write_bytes(b"".join(units))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(h264), "-frames:v", "1", str(path)], check=False)
    h264.unlink(missing_ok=True)
    return path.exists()


def shots(site):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"])
        for name, query in (("wall", "/"), ("headset", "/?simxr=vr")):
            page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(BASE + query)
            time.sleep(9)
            page.screenshot(path=str(out / f"{site}_{name}.png"))
            if errors: (out / f"{site}_{name}_errors.txt").write_text("\n".join(errors))
            page.close()
        browser.close()


for site, asset in pairs:
    ok = asyncio.run(command({"cmd": "site", "s": site}, wait_site=site))
    print(site, "ready" if ok else "NOT READY")
    time.sleep(6)
    asyncio.run(command({"cmd": "select", "s": asset}))
    time.sleep(5)
    shots(site)
    print(site, "atlas", asyncio.run(grab_atlas(out / f"{site}_decoded_atlas.png")))
print("done", sorted(p.name for p in out.glob("*.png")))
