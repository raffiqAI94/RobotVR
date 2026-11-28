#!/usr/bin/env python3
"""Checks the operator stop and the link hold against the live robot.
   stoptest.py manual | auto | errand | alert | link"""
import asyncio, json, math, sys, time, aiohttp

URL = "http://127.0.0.1:8600/ws"
latest = {}; log = []; events = []

async def main(what):
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(URL, max_msg_size=0) as ws:
            async def reader():
                async for m in ws:
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "state":
                            latest.clear(); latest.update(d); log.append((time.time(), d["x"], d["z"], d["hdg"], d["spd"], d["pan"], d["tilt"]))
                        elif d.get("t") == "event": events.append((time.time(), d["level"], d["text"]))
            task = asyncio.ensure_future(reader())
            send = lambda **k: ws.send_str(json.dumps(k))
            async def wait(sec, **drive):
                end = time.time() + sec
                while time.time() < end:
                    if drive: await send(cmd="drive", a=drive.get("a", 0), b=drive.get("b", 0))
                    await asyncio.sleep(0.066)
            def show(label):
                d = latest; a = d.get("alert") or {}
                print("%-34s %-8s %-7s cp %d done %d | spd %.2f | hold %-8r paused %-5s | pan %6.1f | %s%s" % (
                    label, d["phase"], d["mode"], d["cp"], d["done"], d["spd"], d.get("hold"), d["paused"], d["pan"], d["status"][:70],
                    " | alert %s eta %s" % (a.get("state"), a.get("eta")) if a.get("active") else ""))
            def rest_time(t0, window=3.0):
                pts = [p for p in log if p[0] >= t0 - 0.05]
                for i in range(1, len(pts)):
                    if math.hypot(pts[i][1] - pts[i - 1][1], pts[i][2] - pts[i - 1][2]) < 0.01 and abs((pts[i][3] - pts[i - 1][3] + 540) % 360 - 180) < .2:
                        return pts[i - 1][0] - t0, math.hypot(pts[i][1] - pts[0][1], pts[i][2] - pts[0][2])
                return None, None
            def moved(t0, t1):
                pts = [p for p in log if t0 <= p[0] <= t1]
                return math.hypot(pts[-1][1] - pts[0][1], pts[-1][2] - pts[0][2]) if len(pts) > 1 else 0
            async def stop(drive=None):
                t0 = time.time()
                await send(cmd="mission", s="pause"); await send(cmd="drive", a=0, b=0)
                if drive: await wait(2.5, **drive)
                else: await wait(2.5)
                r, d = rest_time(t0)
                print("  STOP: at rest after %s, %.2f m after the command" % ("%.2f s" % r if r is not None else "?", d or 0))
                return t0

            await send(cmd="select", s=""); await send(cmd="centre")
            if what == "manual":
                await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await wait(3)
                await wait(2.5, a=1); show("driving forward (full stick)")
                t0 = await stop(drive={"a": 1, "b": 0.5}); show("stopped, stick still pushed")
                print("  moved while stopped with the stick pushed: %.3f m" % moved(t0 + 0.6, time.time()))
                pan = latest["pan"]; await send(cmd="aim", a=60, b=5); await send(cmd="ptz", a=20, b=0, c=.5); await wait(1.5)
                print("  camera while stopped: pan %.1f -> %.1f" % (pan, latest["pan"]))
                await send(cmd="mission", s="resume"); await wait(2.0, a=1); show("resumed, stick pushed 2 s")
                await wait(1.5)
            elif what == "auto":
                await send(cmd="mode", s="auto"); await send(cmd="mission", s="restart")
                for _ in range(80):
                    await wait(0.25)
                    if latest.get("spd", 0) > 1.0 and latest.get("phase") == "TRANSIT": break
                show("patrolling"); cp = latest["cp"]
                t0 = await stop(); show("stopped")
                await wait(4); print("  moved during 4 s stopped: %.3f m" % moved(t0 + 0.6, time.time())); show("still stopped after 4 s")
                await send(cmd="mission", s="resume"); t1 = time.time(); await wait(4)
                show("4 s after resume"); print("  moved after resume: %.2f m, same checkpoint: %s" % (moved(t1, time.time()), latest["cp"] == cp))
            elif what == "errand":
                await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await wait(3)
                far = max(latest["assets"], key=lambda a: a["d"] if a["d"] < 60 else 0)
                await send(cmd="select", s=far["id"]); await wait(0.5); await send(cmd="goto"); await wait(5)
                show("errand to %s" % far["id"])
                t0 = await stop(); show("stopped during errand")
                await wait(3); print("  moved during 3 s stopped: %.3f m" % moved(t0 + 0.6, time.time()))
                await send(cmd="mission", s="resume"); t1 = time.time(); await wait(4)
                show("4 s after resume"); print("  moved after resume: %.2f m" % moved(t1, time.time()))
                await send(cmd="select", s="")
            elif what == "alert":
                await send(cmd="autoack", a=0); await send(cmd="incident", s="trigger")
                for _ in range(120):
                    await wait(0.5)
                    if (latest.get("alert") or {}).get("state") == "ACTIVE": break
                show("alert raised")
                await send(cmd="ack"); await wait(0.5); await send(cmd="dispatch"); await wait(1); show("dispatched")
                await stop(); show("stopped during the response")
                for i in range(12):
                    await wait(2.5); show("  stopped +%.0f s" % (2.5 * (i + 1) + 2.5))
                    if (latest.get("alert") or {}).get("state") == "RESOLVED" and i > 1: break
                await wait(3); show("resolved, still stopped")
                await send(cmd="mission", s="resume"); await wait(6); show("6 s after resume")
            elif what == "link":
                await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await wait(3)
                await wait(2.0, a=1); show("manual, driving")
                t0 = time.time(); await send(cmd="clients", a=0); await wait(2.5, a=1)
                r, d = rest_time(t0); print("  HOLD: at rest after %s, %.2f m" % ("%.2f s" % r if r is not None else "?", d or 0)); show("no control room (stick still pushed)")
                await send(cmd="clients", a=1); await wait(2.0, a=1); show("control room back, stick pushed 2 s")
                await send(cmd="mode", s="auto"); await wait(3); show("auto patrol")
                t0 = time.time(); await send(cmd="clients", a=0); await wait(4); show("auto, no control room 4 s")
                print("  moved during those 4 s: %.2f m" % moved(t0, time.time()))
                await send(cmd="clients", a=1); await send(cmd="mode", s="manual"); await wait(1)
            for e in events: print("  EVENT %s %s" % (e[1], e[2][:110]))
            task.cancel()

asyncio.run(main(sys.argv[1]))
