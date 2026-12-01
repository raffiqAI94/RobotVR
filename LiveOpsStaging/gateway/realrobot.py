"""Real Robot relay for the Live Ops gateway: /real/ws on the gateway's own port is passed through to the TatweerXR
Real Robot station on this workstation (loopback). The gateway adds nothing and decides nothing: the station asks for
the control code before a relayed screen may take control, and the bridge on the robot gates every command.

The page itself (web/real.html, web/js/real.js, web/js/realxr.js) is served by the gateway's ordinary static route.
"""
import asyncio
import json
import logging
import os
from collections import deque

import aiohttp
from aiohttp import WSMsgType, web

log = logging.getLogger("liveops.real")
STATION = os.environ.get("TATWEER_REAL_STATION", "http://127.0.0.1:8720")


async def real_ws(request):
    watch = bool(request.query.get("mirror"))       # the outsiders' screen
    ws = web.WebSocketResponse(heartbeat=10, max_msg_size=1 << 16, compress=False)
    await ws.prepare(request)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(STATION + "/real/ws", headers={"X-Real-Proxied": "1"}, max_msg_size=0, heartbeat=10) as up:
                queue, wake = deque(), asyncio.Event()
                async def feed():                   # a screen that is slow skips pictures up to the next whole one; nothing else waits for it
                    skip = {}
                    while True:
                        while not queue: wake.clear(); await wake.wait()
                        kind, data = queue.popleft()
                        if kind == "v":
                            cam = data[5]
                            if len(queue) > 60: skip[cam] = True
                            if skip.get(cam) and not data[6] & 1: continue
                            skip[cam] = False
                        await (ws.send_str(data) if kind == "t" else ws.send_bytes(data))
                async def down_watch():
                    async for m in up:
                        if m.type == WSMsgType.TEXT: queue.append(("t", m.data))
                        elif m.type == WSMsgType.BINARY: queue.append(("v" if m.data[:4] == b"TXR1" and len(m.data) > 28 and m.data[4] == 2 else "b", m.data))
                        while len(queue) > 400: queue.popleft()
                        wake.set()
                async def down():
                    async for m in up:
                        if m.type == WSMsgType.TEXT:
                            await ws.send_str(m.data)
                        elif m.type == WSMsgType.BINARY:
                            await ws.send_bytes(m.data)
                tasks = [asyncio.ensure_future(t()) for t in ((down_watch, feed) if watch else (down,))]
                try:
                    async for m in ws:
                        if m.type == WSMsgType.TEXT and not watch:
                            await up.send_str(m.data)
                        elif m.type == WSMsgType.TEXT:
                            try: t = json.loads(m.data)
                            except ValueError: continue
                            if not isinstance(t, dict): continue
                            # always "can play video" (one screen that cannot would switch everybody to pictures), never 'got' (its link does not count)
                            if t.get("t") == "caps": await up.send_str(json.dumps({"t": "caps", "h264": True}))
                            elif t.get("t") == "ping": await up.send_str(json.dumps({"t": "ping", "t0": t.get("t0")}))
                finally:
                    for task in tasks: task.cancel()
    except (aiohttp.ClientError, OSError, ConnectionError):
        # the station is not running: the page shows 'link lost' and tries again
        if not ws.closed:
            await ws.send_json({"t": "link", "up": False, "since": 0, "station": False})
    finally:
        if not ws.closed:
            await ws.close()
    return ws


def attach(app):
    app.router.add_get("/real/ws", real_ws)
    log.info("real robot relay: /real/ws -> %s", STATION)
