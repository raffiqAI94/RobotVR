#!/usr/bin/env python3
"""Measure what the robot node holds for each stream preset.  measure.py [preset ...]  (default: std ultra low std)"""
import asyncio, json, subprocess, sys, time, urllib.request, aiohttp
presets = [a for a in sys.argv[1:] if not a.startswith("-")] or ["std", "ultra", "low", "std"]
def status(): return json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status"))
def gpu():
    out = subprocess.run(["nvidia-smi", "--query-compute-apps=used_memory,name", "--format=csv,noheader"], capture_output=True, text=True).stdout
    mem = {("player" if "TatweerRobotNode" in l else "ffmpeg" if "ffmpeg" in l else None): l.split(",")[0].strip() for l in out.splitlines()}
    util = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    return mem.get("player"), mem.get("ffmpeg"), util
async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            for preset in presets:
                await ws.send_str(json.dumps({"cmd": "quality", "s": preset}))
                end = time.time() + 12
                while time.time() < end: await ws.receive()
                rf, fps, kbps, site, utils = [], [], [], [], []
                end = time.time() + 20
                while time.time() < end:
                    m = await ws.receive()
                    if m.type != aiohttp.WSMsgType.TEXT: continue
                    d = json.loads(m.data)
                    if d.get("t") == "state": rf.append(d["rfps"])
                    elif d.get("t") == "stats":
                        fps.append(d["fps"]); kbps.append(d["kbps"]); utils.append(gpu()[2])
                        if d.get("siteMs") is not None: site.append(d["siteMs"])
                v = status()["video"]; player, ff, util = gpu()
                print("%-5s %dx%d target %d fps | render fps min %.0f mean %.1f max %.0f | delivered fps min %d mean %.1f | %.1f Mbps | siteMs %.0f | player GPU %s, encoder GPU %s | GPU util during run %s | codec %s" % (
                    v.get("quality"), v["w"], v["h"], v["fps"], min(rf), sum(rf) / len(rf), max(rf), min(fps), sum(fps) / len(fps), sum(kbps) / len(kbps) / 1000,
                    sum(site) / max(1, len(site)), player, ff, "/".join(sorted(set(utils))), v.get("codec")))
asyncio.run(main())
