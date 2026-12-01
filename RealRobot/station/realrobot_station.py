#!/usr/bin/env python3
"""TatweerXR workstation side of the Real Robot bridge: connects to the bridge on the robot and serves the Real Robot
view to browsers on this workstation (loopback only).

   realrobot_station.py --bridge ws://<robot>:8790 --token-file ~/.config/tatweerxr/bridge_token [--port 8720] [--save DIR]

 - relays the bridge's messages (status, zone events, camera frames) to the page, unchanged
 - measures the clock difference to the robot, so the page can show the true age of every frame
 - tells the page when the link to the robot is down (frames and status then age visibly)
 - with --save: writes an evidence bundle (event, status, the camera frames around it) for every zone intrusion
To the robot it sends pings and, from the ONE screen that has taken control, the operator's drive and command messages.
The bridge on the robot decides what is allowed: this relay adds no rights.
"""
import argparse, asyncio, hmac, json, logging, secrets, struct, time
from collections import deque
from pathlib import Path

from aiohttp import WSMsgType, web

log = logging.getLogger("realrobot_station")
WEB = Path(__file__).resolve().parents[2] / "LiveOpsStaging" / "web"      # the Live Ops web app: real.html and its scripts
PIN_FILE = Path("~/.config/tatweerxr/control_pin").expanduser()
KEYS_FILE = Path("~/.config/tatweerxr/device_keys").expanduser()     # devices that have given the right code once


class Feed:
    """What goes to one browser. Answers and status always go before pictures, and only as many pictures are on their way as
    this browser's own link delivers in about a quarter of a second: the browser confirms each one ('got'). A slow link gets
    fewer or smaller pictures, never old ones, and its answers are never stuck behind them."""
    NEWEST = ("status", "clock", "log", "feed")                 # only the newest of these matters

    def __init__(self, ws):
        self.ws, self.text, self.video, self.newest = ws, deque(), deque(), {}
        self.wake, self.acks, self.out, self.need_key, self.drops = asyncio.Event(), False, deque(), {}, 0
        self.rate, self.limited, self.done, self.window_at, self.window_bytes = 0.0, 0.0, False, time.time(), 0
        self.cap, self.base, self.late = 200e3, None, 0.0           # bytes allowed on the way; the shortest delay seen; how much longer it is now
        self.came, self.peaks, self.budget, self.see = deque(), deque(maxlen=8), 1800.0, [0, 1, 2]      # arrivals; what it carried lately; kbit/s to ask for; cameras in view
        self.ceiling, self.ceiling_at, self.hold, self.pressed, self.met, self.was = None, 0.0, 25.0, False, False, 0.0      # where it last became too much, and how long not to try more
        self.asked, self.on_key = {}, None
        self.acked, self.drain, self.speed = 0.0, deque(maxlen=200), 0.0
        self.bursts, self.link = deque(maxlen=60), 0.0                # (when, bytes/s) of large pictures: how fast the link really is, in kbit/s
        self.task = asyncio.ensure_future(self.run())

    def room(self):
        return sum(o[2] for o in self.out) + sum(len(v) for v in self.video)

    def push(self, item):
        """Returns False when a picture was left out for this browser."""
        taken = True
        if isinstance(item, str):
            kind = item[7:item.find('"', 7)] if item.startswith('{"t": "') else ""
            if kind in self.NEWEST: self.newest[kind] = item
            else: self.text.append(item)
        elif item[:4] == b"TXR1" and item[4] == 2:
            cam, key = item[5], bool(item[6] & 1)
            busy = self.acks and self.room() > 0 and self.room() + len(item) > self.cap
            if busy or (self.need_key.get(cam) and not key):
                self.need_key[cam] = True; self.drops += 1; taken = False; now = time.time()
                if busy: self.limited = now
                elif self.on_key and self.room() < self.cap * 0.5 and now - self.asked.get(cam, 0) > 1.0:      # there is room again: ask for a whole picture now instead of waiting for the next one
                    self.asked[cam] = now; self.on_key(cam)
            else: self.need_key[cam] = False; self.video.append(item)
        else:
            self.newest["bin%d.%d" % (item[4], item[5]) if item[:4] == b"TXR1" else "bin"] = item          # a picture or the obstacle points: only the newest
        self.wake.set()
        return taken

    def got(self, cam, number):
        now, delay, size_all = time.time(), None, 0
        while self.out:
            c, n, size, at = self.out.popleft(); self.window_bytes += size; size_all += size; self.came.append((now, size))
            if (c, n) == (cam, number): delay = now - at; break
        if delay is not None:
            self.base = delay if self.base is None else min(delay, self.base * 1.001 + 1e-4)
            extra, gap = delay - self.base, now - self.acked
            self.late = 0.7 * self.late + 0.3 * extra
            if size_all >= 4e3: self.bursts.append((now, size_all / max(delay - 0.7 * self.base, 0.004)))        # the time it took, waiting included, most of the plain travel time taken off
            if extra > 0.06 and at <= self.acked and gap < 0.25: self.drain.append((now, size_all, gap))        # it waited behind another one: how fast the queue empties IS the link's speed (after a pause: fast; a slow link: slow)
            if self.late > 0.35: self.limited = now                    # pictures are waiting on the way
            self.acked = now
        if now - self.window_at > 1.0:
            self.rate = self.window_bytes / (now - self.window_at); self.window_at, self.window_bytes = now, 0

    def tick(self, driving=False):
        """Once a second: what this link carries. A pause is not a slow link: after a pause the waiting pictures come through
        at once, on a slow link they trickle. Asked for up slowly while everything arrives in time, hardly at all while
        somebody drives, and never more than about the next step above what has been carried or measured."""
        now = time.time()
        while self.came and now - self.came[0][0] > 1.5: self.came.popleft()
        while self.bursts and now - self.bursts[0][0] > 12.0: self.bursts.popleft()
        while self.drain and now - self.drain[0][0] > 6.0: self.drain.popleft()
        self.peaks.append(sum(b for _, b in self.came) / 1.5); top = max(self.peaks); carried = top * 8 / 1000
        fast = sorted(v for _, v in self.bursts); self.link = fast[len(fast) * 3 // 4] * 8 / 1000 if len(fast) >= 4 else 0.0
        waited = sum(n for _, n, _ in self.drain); speed = waited * 8 / 1000 / max(0.004, sum(g for *_, g in self.drain)) if len(self.drain) >= 3 and waited > 4e3 else 0.0
        stuck = bool(self.out) and now - self.out[0][3] > (self.base or 0.1) + 0.6
        if stuck: self.limited = now
        pause = speed > 1.5 * self.budget or (stuck and not speed and now - self.acked < 1.5)          # fast when it moves, or nothing moves and it is too early to tell
        if speed > 1.5 * self.budget and self.late < 0.2 and not stuck: self.pressed = False
        room_for_more = max(speed * 0.8, 0.7 * self.link)
        if self.ceiling and room_for_more > self.ceiling * 1.5 and not stuck and (speed == 0 or speed > self.ceiling * 1.5): self.ceiling, self.hold, self.pressed = None, 25.0, False        # it was not the link
        if self.ceiling and now - self.ceiling_at < 10.0: self.ceiling = max(self.ceiling, min(self.was, carried))        # measured in its first second, it carries more than that
        # Where it last became too much is remembered: the budget stays a little below, and tries more only after a while, and
        # after a longer while each time it fails. Otherwise it would climb, stumble and drop every few seconds, for ever.
        if now - self.limited < 2.0 and not pause:
            if not self.pressed or self.ceiling is None:
                if self.ceiling and self.budget > self.ceiling: self.hold = min(180.0, self.hold * 2)          # the try for more failed
                proof = 0.9 * speed if speed else max(carried, 0.6 * self.link)
                self.met, self.was = True, self.budget; self.ceiling, self.ceiling_at, self.pressed = max(200.0, min(self.budget, proof) if proof > 40 else self.budget * 0.7), now, True
            elif speed and now - self.ceiling_at > 1.5: self.ceiling = max(200.0, min(self.ceiling, 0.9 * speed))
            self.budget = max(150.0, min(self.budget, self.ceiling * 0.85) * 0.98)
        elif self.late < 0.15 and not stuck and (pause or now - self.limited > 4.0):
            self.pressed = False; trying = not self.ceiling or now - self.ceiling_at > self.hold
            rate = 1.4 if not self.met and self.budget < 0.6 * self.link else 1.12 if not self.met else 1.1 if self.budget < 0.4 * max(self.link, speed) else 1.015 if driving else 1.04 if now - self.limited < 25.0 else 1.12
            self.budget = min(max(self.budget, 1800.0, carried * 2.1, room_for_more), 12000.0 if trying else max(self.budget, self.ceiling * 0.88), self.budget * rate)
            if self.ceiling and self.budget > self.ceiling * 1.5: self.ceiling, self.hold, self.pressed = None, 25.0, False         # the link has become better
        elif now - self.limited > 2.0: self.pressed = False
        self.speed = speed
        self.cap = max(60e3, min(900e3, max(top, min(self.budget * 100, max(top * 1.6, 150e3))) * ((self.base or 0.1) + (0.9 if pause and speed else 0.5))))

    async def run(self):
        try:
            while True:
                await self.wake.wait(); self.wake.clear()
                while self.text or self.newest or self.video:
                    while self.out and time.time() - self.out[0][3] > 4.0: self.out.popleft()      # never confirmed: lost
                    if self.text: await self.ws.send_str(self.text.popleft()); continue
                    k = next((k for k in self.NEWEST if k in self.newest), None) or next(iter(self.newest), None)
                    if k is not None:
                        v = self.newest.pop(k); await (self.ws.send_str(v) if isinstance(v, str) else self.ws.send_bytes(v)); continue
                    v = self.video.popleft()
                    if self.acks: self.out.append((v[5], struct.unpack_from("<I", v, 24)[0], len(v), time.time()))
                    await self.ws.send_bytes(v)
        except Exception:
            pass
        finally:
            self.done = True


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
        self.feeds = {}                 # browser -> Feed
        self.robot_ws = None
        self.controller = None          # the one browser connection that may drive and send commands
        self.caps = {}                  # browser -> can it decode H.264 video
        self.codec = None               # what this station asked the robot for
        self.bundle_at = 0.0            # when the last evidence bundle was made
        self.snaps = []                 # evidence bundles waiting for full snapshots: [(folder, label, cameras still missing)]
        # Screens that reach this station through the Live Ops gateway (the port the headset uses has no login) need
        # the control code to take control. A browser on this workstation itself (loopback, direct) does not.
        if not PIN_FILE.exists():
            PIN_FILE.parent.mkdir(parents=True, exist_ok=True); PIN_FILE.write_text("%06d\n" % secrets.randbelow(1000000)); PIN_FILE.chmod(0o600)
        self.pin = PIN_FILE.read_text().strip()
        self.pin_fails, self.pin_locked_until = 0, 0.0
        self.device_keys = set(KEYS_FILE.read_text().split()) if KEYS_FILE.exists() else set()

    def tell(self, item):
        for ws in list(self.browsers):
            self.give(ws, item)

    def give(self, ws, item):
        f = self.feeds.get(ws)
        if f is None or f.done:
            self.browsers.discard(ws); return False
        return f.push(bytes(item) if isinstance(item, (bytes, bytearray)) else item)

    async def safe_send(self, ws, item):
        self.give(ws, item)

    def pacer(self):
        """The browser whose link the robot's video quality follows: the one in control, else the best one watching."""
        f = self.feeds.get(self.controller)
        if f and f.acks: self.paced = f; return f
        able = [x for x in self.feeds.values() if x.acks and not x.done]
        if not able: self.paced = None; return None
        # Nobody in control: stay with the same screen. Two open screens show different cameras; changing between them every
        # few seconds restarted the rear video each time (seen live 2026-12-01 16:38).
        if getattr(self, "paced", None) not in able: self.paced = max(able, key=lambda x: x.rate)
        return self.paced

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
                async with websockets.connect(url, max_size=8 << 20, ping_interval=2, ping_timeout=6, open_timeout=5, close_timeout=1) as ws:
                    self.set_link(True)
                    self.robot_ws = ws; self.codec = None
                    await self.choose_codec()
                    pinger = asyncio.ensure_future(self.ping(ws))
                    try:
                        async for m in ws:
                            if isinstance(m, (bytes, bytearray)) and m[:4] == b"TXR1" and len(m) > 28 and m[4] in (1, 2) and not (m[6] & 2):
                                # Tell the robot this picture or video frame has arrived: it paces the camera on that. Video counts
                                # as arrived when the screen it is for has confirmed it ('got'), so quality follows the whole way.
                                if m[4] == 1 or self.pacer() is None:
                                    await ws.send(json.dumps({"t": "ack", "kind": m[4], "cam": m[5], "seq": struct.unpack_from("<I", m, 24)[0]}))
                            self.on_robot(m)
                    finally:
                        pinger.cancel()
                        self.robot_ws = None
                        self.set_controller(None)        # the bridge has dropped the lease with the connection
            except Exception as e:
                log.info("bridge: %s", (type(e).__name__ + " " + str(e))[:100])
            self.set_link(False)
            await asyncio.sleep(0.3)

    async def ping(self, ws):
        while True:
            await ws.send(json.dumps({"t": "ping", "t0": time.time()}))
            await asyncio.sleep(1.0)

    def on_robot(self, m):
        if isinstance(m, (bytes, bytearray)):
            if m[:4] == b"TXR1" and len(m) > 28 and m[4] == 1:
                kind, cam, flags, stamp, rx, seq = struct.unpack_from("<BBHddI", m, 4)
                if flags & 2:                                   # a full snapshot for evidence: kept here, not shown
                    self.store_snapshot(cam, rx, bytes(m[28:]))
                    return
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
            asyncio.ensure_future(self.choose_codec())          # now known: can this bridge switch the pictures off
        elif t == "status":
            self.last_status = d
            self.finish_bundles()
        elif t == "zone_event" and self.save and d.get("to") == "occupied" and d.get("advisory") is False and time.time() - self.bundle_at > 60.0:      # only while driving, at most once a minute
            self.start_bundle(d)
        self.tell(m)

    # ---- evidence around a zone intrusion: the event, the status, and the frames just before and after it
    def start_bundle(self, event):
        self.bundle_at = time.time()
        folder = self.save / ("%s_event%03d_%s" % (time.strftime("%Y%m%d-%H%M%S"), event["id"], event["sector"]))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "event.json").write_text(json.dumps({"event": event, "status_at_event": self.last_status, "clock_robot_minus_station": self.offset}, indent=1))
        for cam, name in ((0, "front"), (1, "rear")):
            for i, (stamp, rx, jpeg) in enumerate(list(self.frames[cam])[-3:]):
                (folder / ("%s_before_%d_rx%.3f.jpg" % (name, i, rx))).write_bytes(jpeg)
        self.ask_snapshot(folder, "at")                         # full pictures from the robot (also when the display gets video)
        self.pending.append((time.time() + 1.5, folder))
        log.info("evidence bundle %s", folder.name)

    async def photo(self, ws):
        """Evidence photo asked for by the operator: full pictures of every camera, kept on this workstation."""
        if not self.save:
            self.give(ws, json.dumps({"t": "photo", "ok": False, "result": "NO_EVIDENCE_FOLDER"})); return
        folder = self.save / (time.strftime("%Y%m%d-%H%M%S") + "_photo"); folder.mkdir(parents=True, exist_ok=True)
        (folder / "status.json").write_text(json.dumps(self.last_status, indent=1))
        self.ask_snapshot(folder, "photo")
        await asyncio.sleep(3.0)
        n = len(list(folder.glob("*.jpg")))
        self.give(ws, json.dumps({"t": "photo", "ok": n > 0, "result": "%d pictures saved · %s" % (n, folder.name) if n else "NO_PICTURE_ARRIVED"}))

    def ask_snapshot(self, folder, label):
        self.snaps = [k for k in self.snaps if time.time() - k[3] < 15.0]        # one that never came does not hold up the next
        self.snaps.append([folder, label, {0, 1}, time.time()])
        asyncio.ensure_future(self.to_robot({"t": "snapshot"}))

    def store_snapshot(self, cam, rx, jpeg):
        if not self.snaps:
            return
        folder, label, missing = self.snaps[0][:3]
        if cam in missing or cam == 2:                      # the inspection camera is extra: a bundle never waits for it
            (folder / ("%s_%s_rx%.3f.jpg" % (("front", "rear", "ptz")[cam], label, rx))).write_bytes(jpeg)
            missing.discard(cam)
        if not missing:
            self.snaps.pop(0)

    async def choose_codec(self):
        """H.264 video from the robot when every screen here can decode it (much smoother on a thin link); else pictures."""
        offers = (json.loads(self.hello).get("video") if self.hello else None) or ["jpeg", "h264"]
        if not self.caps:                        # nobody is watching: no pictures at all
            want = "off" if "off" in offers else "h264"
        else:
            want = "h264" if all(self.caps.values()) else "jpeg"
        if want != self.codec and await self.to_robot({"t": "video", "codec": want}):
            self.codec = want; log.info("cameras from the robot as %s", want)
            self.tell(json.dumps({"t": "codec", "codec": want}))

    async def tell_feeds(self):
        """Once a second: how each browser's own link is doing (to the browser), and what the robot may send (to the robot)."""
        while True:
            await asyncio.sleep(1.0)
            for f in list(self.feeds.values()):
                try:
                    if f.acks: f.tick(bool(((self.last_status or {}).get("drive") or {}).get("armed")))
                except Exception: log.exception("feed tick")               # one bad second must never end the quality control for good
            f = self.pacer()
            if f: await self.to_robot({"t": "budget", "kbps": round(f.budget), "see": f.see})
            for ws, f in list(self.feeds.items()):
                if f.acks: self.give(ws, json.dumps({"t": "feed", "kBps": round(f.rate / 1000), "limited": time.time() - f.limited < 4.0, "dropped": f.drops}))

    def finish_bundles(self):
        now = time.time()
        for due, folder in [p for p in self.pending if p[0] <= now]:
            for cam, name in ((0, "front"), (1, "rear")):
                if self.frames[cam]:
                    stamp, rx, jpeg = self.frames[cam][-1]
                    (folder / ("%s_after_rx%.3f.jpg" % (name, rx))).write_bytes(jpeg)
            (folder / "status_after.json").write_text(json.dumps(self.last_status, indent=1))
            self.pending.remove((due, folder))

    # ---- control: one screen at a time
    def set_controller(self, ws):
        self.controller = ws
        for b in list(self.browsers):
            asyncio.ensure_future(self.safe_send(b, json.dumps({"t": "control", "you": b is ws, "held": ws is not None})))

    def check_pin(self, ws, given, key=None):
        """(refusal or None, new device key or None). A relayed screen needs the control code once; it then gets a device
        key it keeps, and later takes control with that key alone. Deleting ~/.config/tatweerxr/device_keys forgets them all."""
        if not getattr(ws, "proxied", False):
            return None, None
        if key and any(hmac.compare_digest(str(key).encode(), k.encode()) for k in self.device_keys):
            return None, None
        now = time.time()
        if now < self.pin_locked_until:
            return "PIN_LOCKED", None
        if not given:
            return "PIN_REQUIRED", None
        if hmac.compare_digest(str(given).strip().encode(), self.pin.encode()):
            self.pin_fails = 0
            new = secrets.token_urlsafe(24); self.device_keys.add(new)
            KEYS_FILE.write_text("\n".join(sorted(self.device_keys)) + "\n"); KEYS_FILE.chmod(0o600)
            return None, new
        self.pin_fails += 1
        if self.pin_fails >= 5:
            self.pin_fails, self.pin_locked_until = 0, now + 60
            log.warning("five wrong control codes: locked for one minute")
        return "PIN_WRONG", None

    async def to_robot(self, message):
        if self.robot_ws is not None:
            try:
                await self.robot_ws.send(json.dumps(message)); return True
            except Exception:
                pass
        return False

    async def on_browser(self, ws, d):
        t, op = d.get("t"), d.get("op")
        if t == "drive" and op == "stop":                       # every screen may stop
            await self.to_robot({"t": "drive", "op": "stop"})
        elif t == "drive" and op == "acquire":
            refuse, key = self.check_pin(ws, d.get("pin"), d.get("key"))
            log.info("take control from %s screen: %s", "a relayed" if getattr(ws, "proxied", False) else "this workstation's", refuse or "allowed")
            if key:
                self.give(ws, json.dumps({"t": "device_key", "key": key}))     # remembered: no code on this device next time
            if refuse:
                self.give(ws, json.dumps({"t": "drive", "op": "acquire", "ok": False, "result": refuse}))
            elif self.controller in (None, ws):
                if await self.to_robot({"t": "drive", "op": "acquire"}):
                    self.set_controller(ws)
            else:
                self.give(ws, json.dumps({"t": "drive", "op": "acquire", "ok": False, "result": "BUSY: another screen has control"}))
        elif ws is not self.controller:
            if t in ("drive", "cmd", "photo") and op != "frame":
                self.give(ws, json.dumps({"t": t, "op": op, "ok": False, "result": "NOT_IN_CONTROL"}))
        elif t == "drive" and op == "release":
            await self.to_robot({"t": "drive", "op": "release"}); self.set_controller(None)
        elif t == "drive" and op in ("enable", "frame"):
            await self.to_robot({k: d.get(k) for k in ("t", "op", "seq", "ms", "vx", "wz") if k in d})
        elif t == "cmd":
            await self.to_robot({"t": "cmd", "name": str(d.get("name", ""))[:32]})
        elif t == "ptz":
            await self.to_robot({k: d.get(k) for k in ("t", "op", "source", "pan", "tilt", "zoom") if k in d})
        elif t == "photo":
            await self.photo(ws)

    # ---- browsers
    async def ws_handler(self, request):
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=1 << 16)
        await ws.prepare(request)
        ws.proxied = "X-Real-Proxied" in request.headers           # came through the Live Ops gateway
        f = self.feeds[ws] = Feed(ws); self.browsers.add(ws)
        f.on_key = lambda cam: asyncio.ensure_future(self.to_robot({"t": "key", "cam": cam})) if f is self.pacer() else None
        for item in (self.hello, json.dumps(self.link), json.dumps({"t": "clock", "robot_minus_station": self.offset, "rtt_ms": None}), json.dumps({"t": "codec", "codec": self.codec}),
                     json.dumps({"t": "control", "you": False, "held": self.controller is not None})):
            if item:
                self.give(ws, item)
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        d = json.loads(msg.data)
                    except ValueError:
                        continue
                    if d.get("t") == "ping":
                        self.give(ws, json.dumps({"t": "pong", "t0": d.get("t0"), "station_time": time.time()}))
                    elif d.get("t") == "got":
                        f = self.feeds.get(ws)
                        if f and isinstance(d.get("cam"), int) and isinstance(d.get("n"), int):
                            f.got(d["cam"], d["n"])
                            if f is self.pacer(): await self.to_robot({"t": "ack", "kind": 2, "cam": d["cam"], "seq": d["n"]})
                    elif d.get("t") == "see":
                        f, cams = self.feeds.get(ws), d.get("cams")
                        if f and isinstance(cams, list) and len(cams) <= 8 and all(type(i) is int and 0 <= i < 8 for i in cams):
                            f.see = cams or [0]
                            if f is self.pacer(): await self.to_robot({"t": "budget", "kbps": round(f.budget), "see": f.see})
                    elif d.get("t") in ("drive", "cmd", "ptz", "photo"):
                        await self.on_browser(ws, d)
                    elif d.get("t") == "caps":
                        if ws in self.feeds: self.feeds[ws].acks = bool(d.get("got"))
                        self.caps[ws] = bool(d.get("h264")); await self.choose_codec()
        finally:
            self.browsers.discard(ws)
            f = self.feeds.pop(ws, None)
            if f: f.task.cancel()
            self.caps.pop(ws, None); asyncio.ensure_future(self.choose_codec())
            if ws is self.controller:                    # the controlling screen is gone: the robot must stop and hold
                await self.to_robot({"t": "drive", "op": "release"})
                self.set_controller(None)
        return ws

    async def index(self, request):
        return web.FileResponse(WEB / "real.html", headers={"Cache-Control": "no-store"})


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bridge", required=True); ap.add_argument("--token-file", required=True)
    ap.add_argument("--port", type=int, default=8720); ap.add_argument("--save")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    st = Station(args)
    app = web.Application()
    app.router.add_get("/", st.index); app.router.add_get("/real.html", st.index)
    app.router.add_get("/ws", st.ws_handler); app.router.add_get("/real/ws", st.ws_handler)
    for part in ("js", "assets"):
        app.router.add_static("/" + part + "/", WEB / part)
    app.router.add_get("/app.css", lambda r: web.FileResponse(WEB / "app.css", headers={"Cache-Control": "no-store"}))
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()      # loopback only
    log.info("Real Robot view: http://127.0.0.1:%d/", args.port)
    asyncio.ensure_future(st.tell_feeds())
    await st.robot()

if __name__ == "__main__":
    asyncio.run(main())
