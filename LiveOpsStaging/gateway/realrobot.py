"""Real Robot relay for the Live Ops gateway: /real/ws on the gateway's own port is passed through to the TatweerXR
Real Robot station on this workstation (loopback). The gateway adds nothing and decides nothing: the station asks for
the control code before a relayed screen may take control, and the bridge on the robot gates every command.

The page itself (web/real.html, web/js/real.js, web/js/realxr.js) is served by the gateway's ordinary static route.
"""
import asyncio
import logging
import os

import aiohttp
from aiohttp import WSMsgType, web

log = logging.getLogger("liveops.real")
STATION = os.environ.get("TATWEER_REAL_STATION", "http://127.0.0.1:8720")


async def real_ws(request):
    ws = web.WebSocketResponse(heartbeat=10, max_msg_size=1 << 16, compress=False)
    await ws.prepare(request)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(STATION + "/real/ws", headers={"X-Real-Proxied": "1"}, max_msg_size=0, heartbeat=10) as up:
                async def down():
                    async for m in up:
                        if m.type == WSMsgType.TEXT:
                            await ws.send_str(m.data)
                        elif m.type == WSMsgType.BINARY:
                            await ws.send_bytes(m.data)
                task = asyncio.ensure_future(down())
                try:
                    async for m in ws:
                        if m.type == WSMsgType.TEXT:
                            await up.send_str(m.data)
                finally:
                    task.cancel()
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
