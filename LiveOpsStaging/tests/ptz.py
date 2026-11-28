#!/usr/bin/env python3
"""Exercise the ptz priority rules of docs/protocol.md against the live robot and print what the camera did."""
import asyncio, json, sys, time, aiohttp
latest = {}
async def reader(ws):
    async for m in ws:
        if m.type == aiohttp.WSMsgType.TEXT:
            d = json.loads(m.data)
            if d.get("t") == "state": latest.clear(); latest.update(d)
async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8600/ws", max_msg_size=0) as ws:
            task = asyncio.ensure_future(reader(ws))
            send = lambda **k: ws.send_str(json.dumps(k))
            async def hold(seconds, **cmd):
                end = time.time() + seconds
                while time.time() < end:
                    if cmd: await send(**cmd)
                    await asyncio.sleep(0.033)
            def show(label):
                d = latest; print("%-46s phase %-8s ptzOn %-12r pan %7.1f tilt %6.1f fov %5.1f" % (label, d["phase"], d["ptzOn"], d["pan"], d["tilt"], d["fov"]))
            await send(cmd="select", s=""); await send(cmd="centre"); await hold(2.5); show("rest (rule 4)")
            await hold(1.0, cmd="aim", a=60, b=10); show("aim 60/10 held 1 s (rule 3)")
            await send(cmd="ptz", a=0, b=0, c=0.7); await hold(1.2, cmd="aim", a=60, b=10); show("zoom-in step while aiming")
            await hold(1.0, cmd="aim", a=-40, b=-5); show("aim -40/-5 held 1 s")
            await hold(4.0); show("4 s after the last aim (rule 4)")
            await send(cmd="ptz", a=25, b=5, c=0); await hold(1.0); show("ptz nudge +25/+5 (rule 3, held 6 s)")
            await hold(3.5); show("  3.5 s later (still held)")
            await hold(5.0); show("  8.5 s later (rule 4)")
            target = sys.argv[1] if len(sys.argv) > 1 else min((a for a in latest["assets"] if abs(a["az"]) < 150), key=lambda a: a["d"])["id"]
            await send(cmd="select", s=target); await hold(2.5)
            a = next(x for x in latest["assets"] if x["id"] == target)
            show("selected %s, bearing %.1f/%.1f (rule 1)" % (target, a["az"], a["el"]))
            await hold(0.8, cmd="aim", a=0, b=0); show("aim 0/0 while selected (ignored)")
            before = latest["fov"]; await send(cmd="ptz", a=30, b=10, c=0.5); await hold(1.5); show("ptz nudge + zoom-in while tracking (%.1f before)" % before)
            await hold(7.0); show("  7 s later (zoom holds)")
            await hold(1.5, cmd="drive", a=0, b=1); await send(cmd="drive", a=0, b=0); await hold(0.8)
            a = next(x for x in latest["assets"] if x["id"] == target)
            show("body turned right, bearing now %.1f" % a["az"])
            await hold(1.5, cmd="drive", a=0, b=-1); await send(cmd="drive", a=0, b=0)
            await send(cmd="select", s=""); await hold(3.0); show("deselected (rule 4)")
            task.cancel()
asyncio.run(main())
