#!/usr/bin/env python3
"""TatweerXR workstation side of the Real Robot bridge: connects to the bridge on the robot and serves the Real Robot
view to browsers on this workstation (loopback only).

   realrobot_station.py --bridge ws://<robot>:8790 --token-file ~/.config/tatweerxr/bridge_token [--port 8720] [--save DIR]

 - relays the bridge's messages (status, zone events, camera frames) to the page, unchanged
 - measures the clock difference to the robot, so the page can show the true age of every frame
 - tells the page when the link to the robot is down (frames and status then age visibly)
 - with --save: writes an evidence bundle (event, status, the camera frames around it) for every zone intrusion
It sends nothing to the robot except pings (and, in a later version, the operator's drive messages when the bridge allows them).
"""
import argparse, asyncio, json, logging, struct, time
from collections import deque
from pathlib import Path

from aiohttp import WSMsgType, web

log = logging.getLogger("realrobot_station")
WEB = Path(__file__).resolve().parent / "web"


class Station:
    def __init__(self, args):
        self.args = args
        self.token = Path(args.token_file).expanduser().read_text().strip()
        self.browsers = set()
        self.hello = None
        self.last_status = None
        self.offset = None              # robot clock minus station clock
        self.best_rtt = None
        self.link = {"t": "link", "up": False, "since": time.time()}
        self.frames = {0: deque(maxlen=14), 1: deque(maxlen=14)}     # camera index -> recent (stamp, rx, jpeg)
        self.save = Path(args.save) if args.save else None
        self.pending = []               # evidence bundles waiting for their 'after' frames

    def tell(self, item):
        for ws in list(self.browsers):
            asyncio.ensure_future(self.safe_send(ws, item))

    async def safe_send(self, ws, item):
        try:
            await (ws.send_bytes(item) if isinstance(item, (bytes, bytearray)) else ws.send_str(item))
        except Exception:
            self.browsers.discard(ws)

    def set_link(self, up):
        if self.link["up"] != up:
            self.link = {"t": "link", "up": up, "since": time.time()}
            log.info("link to the robot %s", "up" if up else "DOWN")
            self.tell(json.dumps(self.link))

    async def robot(self):
        import websockets
        url = "%s/?token=%s" % (self.args.bridge.rstrip("/"), self.token)
        while True:
            try:
                async with websockets.connect(url, max_size=8 << 20, ping_interval=5, ping_timeout=5, open_timeout=5) as ws:
                    self.set_link(True)
                    pinger = asyncio.ensure_future(self.ping(ws))
                    try:
                        async for m in ws:
                            self.on_robot(m)
                    finally:
                        pinger.cancel()
            except Exception as e:
                log.info("bridge: %s", (type(e).__name__ + " " + str(e))[:100])
            self.set_link(False)
            await asyncio.sleep(1.0)

    async def ping(self, ws):
        while True:
            await ws.send(json.dumps({"t": "ping", "t0": time.time()}))
            await asyncio.sleep(1.0)

    def on_robot(self, m):
        if isinstance(m, (bytes, bytearray)):
            if m[:4] == b"TXR1" and len(m) > 28:
                kind, cam, _, stamp, rx, seq = struct.unpack_from("<BBHddI", m, 4)
                if cam in self.frames:
                    self.frames[cam].append((stamp, rx, bytes(m[28:])))
            self.tell(m)
            return
        d = json.loads(m)
        t = d.get("t")
        if t == "pong":
            now = time.time(); rtt = now - d["t0"]
            if self.best_rtt is None or rtt <= self.best_rtt * 1.2:
                self.best_rtt = rtt if self.best_rtt is None else min(self.best_rtt, rtt)
                self.offset = d["robot_time"] - (d["t0"] + rtt / 2)
            self.tell(json.dumps({"t": "clock", "robot_minus_station": self.offset, "rtt_ms": round(rtt * 1000, 1)}))
            return
        if t == "hello":
            self.hello = m
        elif t == "status":
            self.last_status = d
            self.finish_bundles()
        elif t == "zone_event" and self.save and d.get("to") == "occupied":
            self.start_bundle(d)
        self.tell(m)

    # ---- evidence around a zone intrusion: the event, the status, and the frames just before and after it
    def start_bundle(self, event):
        folder = self.save / ("%s_event%03d_%s" % (time.strftime("%Y%m%d-%H%M%S"), event["id"], event["sector"]))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "event.json").write_text(json.dumps({"event": event, "status_at_event": self.last_status, "clock_robot_minus_station": self.offset}, indent=1))
        for cam, name in ((0, "front"), (1, "rear")):
            for i, (stamp, rx, jpeg) in enumerate(list(self.frames[cam])[-3:]):
                (folder / ("%s_before_%d_rx%.3f.jpg" % (name, i, rx))).write_bytes(jpeg)
        self.pending.append((time.time() + 1.5, folder))
        log.info("evidence bundle %s", folder.name)

    def finish_bundles(self):
        now = time.time()
        for due, folder in [p for p in self.pending if p[0] <= now]:
            for cam, name in ((0, "front"), (1, "rear")):
                if self.frames[cam]:
                    stamp, rx, jpeg = self.frames[cam][-1]
                    (folder / ("%s_after_rx%.3f.jpg" % (name, rx))).write_bytes(jpeg)
            (folder / "status_after.json").write_text(json.dumps(self.last_status, indent=1))
            self.pending.remove((due, folder))

    # ---- browsers
    async def ws_handler(self, request):
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=1 << 16)
        await ws.prepare(request)
        self.browsers.add(ws)
        for item in (self.hello, json.dumps(self.link), json.dumps({"t": "clock", "robot_minus_station": self.offset, "rtt_ms": None})):
            if item:
                await ws.send_str(item)
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        d = json.loads(msg.data)
                    except ValueError:
                        continue
                    if d.get("t") == "ping":
                        await ws.send_str(json.dumps({"t": "pong", "t0": d.get("t0"), "station_time": time.time()}))
        finally:
            self.browsers.discard(ws)
        return ws

    async def index(self, request):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bridge", required=True); ap.add_argument("--token-file", required=True)
    ap.add_argument("--port", type=int, default=8720); ap.add_argument("--save")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    st = Station(args)
    app = web.Application()
    app.router.add_get("/", st.index); app.router.add_get("/ws", st.ws_handler)
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()      # loopback only
    log.info("Real Robot view: http://127.0.0.1:%d/", args.port)
    await st.robot()

if __name__ == "__main__":
    asyncio.run(main())
