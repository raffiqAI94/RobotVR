#!/usr/bin/env python3
"""Hold a drive command for a few seconds, like an operator pushing the stick.  drive.py <forward> <turn> <seconds>"""
import asyncio, json, sys, aiohttp
async def main():
    f, t, secs = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8600/ws", max_msg_size=0) as ws:
            for _ in range(int(secs / 0.066)):
                await ws.send_str(json.dumps({"cmd": "drive", "a": f, "b": t})); await asyncio.sleep(0.066)
            await ws.send_str(json.dumps({"cmd": "drive", "a": 0, "b": 0})); await asyncio.sleep(0.2)
asyncio.run(main())
