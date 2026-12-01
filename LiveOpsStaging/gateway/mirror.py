"""The outsiders' screen: what the person in the headset sees, on a TV. The headset page sends its head, hands and what is
open (a few kB/s); every screen draws the same cockpit from that with its own video. One way only: nothing a screen sends
goes anywhere, and nothing here reaches a robot."""
import asyncio
import json
import logging
import time

from aiohttp import WSMsgType, web

log = logging.getLogger("liveops.mirror")
MAX = 16384          # bytes of one message; a state is about 1.5 kB


class Mirror:
    def __init__(self):
        self.viewers, self.wearers, self.who, self.state, self.kind = set(), {}, None, None, None

    async def give(self, ws, text):
        # a screen that does not keep up misses poses, it never holds up the others or the headset
        tr = ws._req.transport if ws._req is not None else None
        if tr is None or tr.get_write_buffer_size() > 65536:
            return
        try: await ws.send_str(text)
        except (ConnectionError, RuntimeError): pass

    def all(self, text):
        for ws in list(self.viewers):
            asyncio.ensure_future(self.give(ws, text))

    def says(self):
        return json.dumps({"t": "who", "on": self.who is not None, "k": self.kind})

    def follow(self, ws, kind):
        self.who, self.kind, self.state = ws, kind, None
        self.all(self.says())

    async def handler(self, request):
        wearer = request.query.get("as") == "wearer"
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=MAX, compress=False)
        await ws.prepare(request)
        if wearer:
            self.wearers[ws] = None
            log.info("headset view shared from %s", request.remote)
        else:
            self.viewers.add(ws); await ws.send_str(self.says())
            if self.state: await ws.send_str(self.state)
        try:
            async for m in ws:
                if m.type != WSMsgType.TEXT or not wearer:      # a screen may say anything: it is not listened to
                    continue
                try: d = json.loads(m.data)
                except ValueError: continue
                if not isinstance(d, dict) or d.get("t") not in ("p", "s") or d.get("k") not in ("sim", "real"):
                    continue
                first = self.wearers.get(ws) is None
                self.wearers[ws] = d["k"]
                if first or self.who is None or (ws is self.who and d["k"] != self.kind): self.follow(ws, d["k"])     # the headset that went on last is the one shown
                if ws is not self.who: continue
                if d["t"] == "s": self.state = m.data
                self.all(m.data)
        finally:
            self.viewers.discard(ws)
            if self.wearers.pop(ws, 0) != 0 and ws is self.who:
                rest = [(w, k) for w, k in self.wearers.items() if k]
                self.follow(*(rest[-1] if rest else (None, None)))
        return ws


def attach(app):
    m = Mirror(); app.router.add_get("/mirror/ws", m.handler)
    log.info("outsiders' screen: /mirror.html")
    return m
