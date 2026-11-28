#!/usr/bin/env python3
"""Prints what the AI vision detector reports.
   vision.py sweep              aims the ptz camera all round the robot and lists every detection seen
   vision.py select <asset id>  selects an asset (the camera tracks it) and prints the detections
   vision.py incident           triggers the staged incident and prints the detections during the alert
   vision.py now                prints the current detections"""
import asyncio, json, sys, time, aiohttp
async def main():
    what = sys.argv[1]
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8600/ws", max_msg_size=0) as ws:
            latest = {}
            async def reader():
                async for m in ws:
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "state": latest.clear(); latest.update(d)
            task = asyncio.ensure_future(reader())
            send = lambda **k: ws.send_str(json.dumps(k))
            async def hold(sec, **cmd):
                end = time.time() + sec
                while time.time() < end:
                    if cmd: await send(**cmd)
                    await asyncio.sleep(0.05)
            def show(title):
                v = latest.get("vision") or []
                print("%s · pan %.0f tilt %.0f fov %.0f · %d detections · detector %.2f ms" % (title, latest.get("pan", 0), latest.get("tilt", 0), latest.get("fov", 0), len(v), latest.get("visionMs", 0)))
                for d in v: print("   %-8s %-22s %-38s conf %.2f box %s value %r" % (d["kind"], d["id"], d["label"][:38], d["conf"], d["box"], d["value"]))
            await hold(1.0)
            if what == "sweep":
                await send(cmd="select", s=""); await send(cmd="fov", a=50)
                seen = {}
                for az in range(-165, 180, 15):
                    await hold(0.9, cmd="aim", a=az, b=-3)
                    for d in latest.get("vision") or []:
                        k = d["id"]
                        if k not in seen or d["conf"] > seen[k][1]["conf"]: seen[k] = (az, d)
                for k, (az, d) in sorted(seen.items(), key=lambda kv: kv[1][1]["kind"]):
                    print("aim %4d° → %-8s %-20s %-36s conf %.2f box %s value %r" % (az, d["kind"], d["id"], d["label"][:36], d["conf"], d["box"], d["value"]))
                print("detector time at the last state: %.2f ms" % latest.get("visionMs", 0))
                await send(cmd="centre")
            elif what == "select":
                await send(cmd="select", s=sys.argv[2]); await hold(3.0); show("selected " + sys.argv[2])
                await send(cmd="select", s="")
            elif what == "incident":
                await send(cmd="autoack", a=0); await send(cmd="incident", s="trigger")
                for _ in range(80):
                    await hold(0.5)
                    if (latest.get("alert") or {}).get("state") == "ACTIVE": break
                await hold(6.0); show("during the alert")
            elif what == "now":
                show("now")
            print(json.dumps(latest.get("vision") or [])[:1200])
            task.cancel()
asyncio.run(main())
