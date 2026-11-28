#!/usr/bin/env python3
"""Starts an autonomous mission and prints progress and navigation state every few seconds.  watchnav.py [seconds] [site]"""
import asyncio, json, sys, time, aiohttp
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 60
async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            await ws.send_str(json.dumps({"cmd": "mode", "s": "auto"})); await ws.send_str(json.dumps({"cmd": "mission", "s": "restart"}))
            end = time.time() + secs; last = 0
            while time.time() < end:
                try: m = await asyncio.wait_for(ws.receive(), 1)
                except asyncio.TimeoutError: continue
                if m.type != aiohttp.WSMsgType.TEXT: continue
                d = json.loads(m.data)
                if d.get("t") == "state" and time.time() - last > 2.5:
                    last = time.time(); print("%5.0f %-8s cp %d done %d spd %.2f yaw %5.1f | %s" % (secs - (end - time.time()), d["phase"], d["cp"], d["done"], d["spd"], d.get("yawRate", 0), d.get("nav")), flush=True)
asyncio.run(main())
