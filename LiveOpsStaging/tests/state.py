#!/usr/bin/env python3
"""Print a compact view of the robot state: mode, assets and the selected asset card."""
import asyncio, json, sys, aiohttp
async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            for c in sys.argv[1:]: await ws.send_str(c)
            if sys.argv[1:]: await asyncio.sleep(0.6)
            async for m in ws:
                if m.type == aiohttp.WSMsgType.TEXT:
                    d = json.loads(m.data)
                    if d.get("t") == "state" and (not sys.argv[1:] or d["ts"]):
                        print(d["mode"], d["phase"], "| pan %.0f tilt %.0f fov %.0f | %s" % (d["pan"], d["tilt"], d["fov"], d["status"]))
                        print("  assets:", " ; ".join("%s %s s%d o%d%s" % (a["id"], a["value"], a["s"], a["o"], "*" if a["sel"] else "") for a in d["assets"]))
                        c = d["card"]
                        if c["open"]: print("  card:", c["id"], "|", c["label"], "|", c["metric"], c["value"], c["band"], "|", c["statusText"], "| order", c["order"], c["orderText"], "| dist %.0f" % c["dist"], "| note:", c["note"], "| log:", c["log"][-2:], "| trend n", len(c.get("trend") or []))
                        return
asyncio.run(main())
