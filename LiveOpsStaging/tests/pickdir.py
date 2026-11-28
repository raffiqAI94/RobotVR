#!/usr/bin/env python3
"""Check the angle conventions end to end: point at each asset's reported bearing and see what gets selected.
   pickdir.py            test the current site
   pickdir.py --mark out.png   also select the nearest asset in view, grab the atlas and draw where its bearing falls in the pano tile"""
import asyncio, json, sys, aiohttp

async def state(ws, wait=0.0):
    if wait: await asyncio.sleep(wait)
    latest = None
    # drain what is queued, then take the next fresh state
    while True:
        try: m = await asyncio.wait_for(ws.receive(), 0.02 if latest else 2)
        except asyncio.TimeoutError:
            if latest: break
            continue
        if m.type == aiohttp.WSMsgType.TEXT:
            d = json.loads(m.data)
            if d.get("t") == "state": latest = d
    while True:
        m = await ws.receive()
        if m.type == aiohttp.WSMsgType.TEXT:
            d = json.loads(m.data)
            if d.get("t") == "state": return d

async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            st = await state(ws)
            print("site", st["site"], "heading %.1f" % st["hdg"])
            ok = seen = 0
            for a in st["assets"]:
                inside = abs(a["az"]) < 108 and -48 < a["el"] < 38
                await ws.send_str(json.dumps({"cmd": "select", "s": ""}))
                await ws.send_str(json.dumps({"cmd": "pickdir", "a": a["az"], "b": a["el"]}))
                got = (await state(ws, 0.35))["card"]
                hit = got.get("id") if got.get("open") else None
                seen += 1; ok += hit == a["id"]
                print("  %-12s az %7.1f el %6.1f d %5.1f m  %s -> selected %s %s" % (a["id"], a["az"], a["el"], a["d"], "in pano " if inside else "outside ", hit, "OK" if hit == a["id"] else "(something nearer on that line)" if hit else "nothing"))
            await ws.send_str(json.dumps({"cmd": "select", "s": ""}))
            print("  %d of %d assets selected by pointing at their bearing" % (ok, seen))
asyncio.run(main())
