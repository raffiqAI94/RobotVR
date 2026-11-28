#!/usr/bin/env python3
"""Record everything the gateway tells a control room during one mission, as JSON lines (a fixture for offline tests).
   record.py <out.jsonl> [max_seconds] [command-json ...]"""
import asyncio, json, sys, time, aiohttp
out, limit = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 300
commands = [a for a in sys.argv[3:] if a.startswith("{")]
async def main():
    n = 0; last_state = 0; done_at = None
    with open(out, "w") as f:
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
                for c in commands: await ws.send_str(c); await asyncio.sleep(0.4)
                end = time.time() + limit
                while time.time() < end and (done_at is None or time.time() < done_at):
                    try: m = await asyncio.wait_for(ws.receive(), 1)
                    except asyncio.TimeoutError: continue
                    if m.type != aiohttp.WSMsgType.TEXT: continue
                    d = json.loads(m.data); t = d.get("t")
                    if t in ("stats", "pong"): continue
                    if t == "state":
                        if time.time() - last_state < 0.5: continue
                        last_state = time.time()
                    if t == "site" and isinstance(d.get("map"), dict) and "jpg" in d["map"]: d["map"]["jpg"] = d["map"]["jpg"][:64] + "..."
                    f.write(json.dumps(d) + "\n"); n += 1
                    if t == "report" and done_at is None: done_at = time.time() + 4
    print("recorded", n, "messages to", out)
asyncio.run(main())
