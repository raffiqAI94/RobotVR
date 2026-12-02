#!/usr/bin/env python3
"""Tatweer Live Ops gateway.

Runs on the robot-site workstation, next to the Unity "robot node".

  Unity robot node --(loopback TCP: control JSON + raw frames)--> gateway
  gateway --(NVENC H.264)--> WebSocket --> control room (Mac dashboard, Quest 3)

The gateway owns the encoder (ffmpeg), relays telemetry and operator commands,
and serves the control-room web app. It listens on loopback and on the
Tailscale address only, never on the office LAN.
"""
import argparse
import asyncio
import base64
import collections
import re
import json
import logging
import os
import shutil
import ssl
import struct
import subprocess
import sys
import time
import uuid
from pathlib import Path

from aiohttp import WSMsgType, web

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = Path(os.environ.get("TATWEER_LIVEOPS_DATA", Path.home() / ".local/share/TatweerXR/LiveOps"))
INTERNAL_COMMANDS = {"clients", "videoReady", "gaze"}     # sent to the robot by the gateway itself, never forwarded from a page
log = logging.getLogger("liveops")

MSG_VIDEO = 2   # 40-byte header: see docs/protocol.md, section 1
MSG_VIDEO_FOCUS = 3   # 48 bytes: the same plus the centre of the VR focus window this frame was rendered with
START = b"\x00\x00\x00\x01"


def now_ms() -> float:
    return time.time() * 1000.0


def split_avcc(data: bytes):
    """Length-prefixed NAL units of one access unit, as produced by the FLV muxer."""
    at, end = 0, len(data)
    while at + 4 <= end:
        size = int.from_bytes(data[at:at + 4], "big")
        at += 4
        if size <= 0 or at + size > end:
            break
        yield data[at:at + size]
        at += size


def parse_avc_config(record: bytes):
    """SPS and PPS from an AVCDecoderConfigurationRecord."""
    sets, at = [], 5
    for mask in (0x1F, 0xFF):
        count = record[at] & mask
        at += 1
        for _ in range(count):
            size = (record[at] << 8) | record[at + 1]
            sets.append(record[at + 2:at + 2 + size])
            at += 2 + size
    return sets


class Client:
    def __init__(self, ws, role, name):
        self.ws, self.role, self.name = ws, role, name
        self.queue = asyncio.Queue(maxsize=256)   # room for the history a joining control room is sent at once
        self.need_key = True
        self.dropped = 0
        self.rtt = None
        self.kind = "screen"
        self.device = "browser"
        self.info = {}
        # Frames the page has confirmed it received (pages from this build on send {"t":"ack","n":frame}). On a slow link
        # the backlog builds up downstream of this socket (an SSH tunnel and the kernel buffer seconds of video), so the
        # queue below never looks full: only the page's own confirmations show how far behind it really is.
        self.acks = False
        self.inflight = collections.deque()      # (frame number, bytes, sent at, captured at) not yet confirmed
        self.delivered = collections.deque()     # (confirmed at, bytes, seconds the link was busy with them), last 4 s
        self.ack_seen = 0.0
        self.visible = True
        self.delay_ms = None                     # capture -> received by the page, on this machine's clock
        # Delay-based link fitting (2026-12-02): this second's capture->confirmed delays, and per-second medians and minima
        # over the last minute. A median well above the minute's minimum means frames are queueing somewhere on the way.
        self.delays_now = []
        self.delay_med = collections.deque(maxlen=60)
        self.delay_min = collections.deque(maxlen=60)
        self.behind = collections.deque(maxlen=12)   # one entry per second: did this page fall behind in it
        self.dropped_at_tick = 0
        self.last_ack_at = 0.0
        self.diag = None

    def allowed_ms(self):
        return 450 + min(float(self.rtt or 0), 400)

    def lagging(self):
        return self.acks and bool(self.inflight) and (time.monotonic() - self.inflight[0][2]) * 1000 > self.allowed_ms()

    def on_ack(self, number, visible=True):
        self.acks = True
        now = time.monotonic()
        self.ack_seen, self.visible = now, visible
        # Frames arrive in the order they were sent, so confirming one confirms every frame sent before it.
        upto = next((i for i, entry in enumerate(self.inflight) if entry[0] == number), -1)
        if upto < 0:
            return
        # The link was busy with these frames from the later of: the first one being sent, the previous confirmation.
        # Bytes per busy second is what the link can carry, even while frames are being skipped and it idles at times.
        busy = max(0.001, now - max(self.inflight[0][2], self.last_ack_at))
        self.last_ack_at = now
        captured, total = None, 0
        for _ in range(upto + 1):
            _, size, _, captured = self.inflight.popleft()
            total += size
        self.delivered.append((now, total, busy))
        if captured:            # the newest frame confirmed: how old it was when the page had it
            delay = now_ms() - captured
            if 0 <= delay < 30000:
                self.delay_ms = delay if self.delay_ms is None else self.delay_ms * 0.8 + delay * 0.2
                self.delays_now.append(delay)
        while self.delivered and now - self.delivered[0][0] > 4:
            self.delivered.popleft()

    def queueing(self, limit_ms):
        """Once a second: did frames wait in a queue on the way to this page (median delay this second more than
        `limit_ms` above the lowest delay of the last minute)? A link filled to the brim adds this standing delay long
        before any frame has to be skipped."""
        d, self.delays_now = sorted(self.delays_now), []
        if len(d) < 3:
            return False
        self.delay_med.append(d[len(d) // 2]); self.delay_min.append(d[0])
        return len(self.delay_min) >= 5 and self.delay_med[-1] - min(self.delay_min) > limit_ms

    def delivered_kbps(self):
        """What reached the page over the last 4 s."""
        return sum(size for _, size, _ in self.delivered) * 8 / 1000 / 4

    def link_kbps(self):
        """What the link carries while it is busy (an estimate of its capacity)."""
        busy = sum(b for _, _, b in self.delivered)
        return sum(size for _, size, _ in self.delivered) * 8 / 1000 / busy if busy > 0.5 else self.delivered_kbps()

    def offer(self, item, is_video=False, key=False):
        if is_video:
            if self.need_key and not key:
                return
            if self.queue.qsize() >= 12 or self.lagging():
                # The link is behind. Skip ahead to the next keyframe (and skip that too while it is still behind)
                # instead of letting latency grow.
                self.need_key = True
                self.dropped += 1
                return
            if key:
                self.need_key = False
        try:
            self.queue.put_nowait(item)
        except asyncio.QueueFull:
            self.need_key = True

    async def pump(self):
        while True:
            item = await self.queue.get()
            if isinstance(item, (bytes, bytearray)):
                await self.ws.send_bytes(item)
                if item[0] in (MSG_VIDEO, MSG_VIDEO_FOCUS) and len(item) >= 16:
                    number, captured = struct.unpack_from("<Id", item, 4)
                    self.inflight.append((number, len(item), time.monotonic(), captured))
                    if len(self.inflight) > 600:
                        self.inflight.popleft()
            else:
                await self.ws.send_str(item)


class Hub:
    def __init__(self, args):
        self.args = args
        self.clients = set()
        self.unity = None
        self.unity_since = None
        self.site = None
        self.state = None
        self.report = None
        self.events = collections.deque(maxlen=120)
        self.snapshots = collections.deque(maxlen=24)
        self.video = None
        self.video_msg = None
        self.encoder = None
        self.encoder_name = None
        self.encoder_started = 0.0
        self.encoder_units = 0
        self.encoder_task = None
        self.encoder_lock = asyncio.Lock()   # one encoder start at a time
        self.encoder_wanted = 0              # the newest start request; older queued ones are skipped
        # Pairing each encoded frame with the robot's mark for it (capture time, poses, focus-window centre). The encoder
        # stamps every frame it returns with its place in its input (FLV timestamp = index / fps), and every mark gets
        # its frame's place in that same input as it arrives, so the two are matched by index, never by counting.
        # (Counting went wrong for good: ffmpeg drops the first frame it reads, so every frame carried the mark of the
        # one before it. Harmless for a fixed camera; in VR, each move of the focus window then drew one frame 25-30°
        # away from where it belonged: a visible jolt.)
        self.frame_marks = collections.deque(maxlen=600)   # (index, number, captured, pan, tilt, fov, heading, x, z, fa, fe)
        self.mark_index = 0          # index the next mark of this encoder gets
        self.marks_from = 0.0        # marks captured before this encoder was started belong to an earlier one
        self.unit_index = -1         # index of the newest frame already sent on
        self.waiting = []            # encoded frames whose mark is still on its way (index, unit, key), oldest first
        self.waiting_timer = None
        self.last_mark = None
        self.pairing = {"stale": 0, "not_returned": 0, "waited": 0, "unpaired": 0}
        self.pump_seen = self.pump_min = 0  # frame connections of the robot node now connected (see on_mark)
        self.encoder_fps = 30
        self.headers = b""
        self.codec = None
        self.seq = 0
        self.window_bytes = 0
        self.window_frames = 0
        self.stats = {"kbps": 0, "fps": 0}
        self.pipeline_ms = None
        self.client_log = collections.deque(maxlen=120)
        self.relay = None   # where a headset on the control room Wi-Fi can reach us through the Mac
        self.loop = None
        self.extras = None   # assistant, mission records, reports (gateway/extras.py)
        self.site_id = None
        self.history_dirty = False
        self.auto_quality_at = 0.0
        # Fitting the stream to a slow link: the encoder's bitrate is capped below what the slowest operator page
        # really receives, so that page gets every frame at a low delay instead of seconds of backlog.
        self.node_kbps = None                # what the robot node asked for (its quality preset)
        self.kbps_cap = None
        self.cap_link = None                 # the slow link's measured capacity when the cap was set
        self.cap_owner = None
        self.cap_changed = 0.0
        self.probe_every = 45.0
        self.auto_from = None                # the quality before an automatic step-down, restored at the next headset session
        self.vr_from = None                  # the quality to go back to when the headset session that switched to vr ends
        self.gaze_sent, self.gaze_sent_at = None, 0.0   # the focus-window centre last sent to the robot
        self.load_history()
        (DATA / "snapshots").mkdir(parents=True, exist_ok=True)

    # ---------- what a control room joining late should see, kept across gateway restarts ----------
    def load_history(self):
        try:
            saved = json.loads((DATA / "history.json").read_text())
            self.site_id, self.report = saved.get("site"), saved.get("report")
            self.events.extend(saved.get("events", []))
            self.snapshots.extend(saved.get("snapshots", []))
        except Exception:
            pass

    def save_history(self):
        self.history_dirty = False
        try:
            temporary = DATA / "history.json.tmp"
            temporary.write_text(json.dumps({"site": self.site_id, "report": self.report, "events": list(self.events), "snapshots": list(self.snapshots)}))
            temporary.replace(DATA / "history.json")
        except Exception:
            log.exception("could not keep the mission history")

    def operators(self):
        """Control rooms that can operate (audience screens do not count as someone in control)."""
        return sum(1 for c in self.clients if c.role == "operator")

    # ---------- control room side ----------
    def broadcast(self, text):
        for c in self.clients:
            c.offer(text)

    # ---------- pairing encoded frames with their marks ----------
    def on_mark(self, data):
        if "i" in data:
            # Robot nodes from 2026-11-29 say which frame connection the mark belongs to ("c", counting up) and the frame's
            # place in it ("i"): exact, whatever the timing of an encoder restart.
            pump = int(data.get("c", 0))
            if pump < self.pump_min:
                self.pairing["stale"] += 1  # a connection to an earlier encoder
                return
            self.pump_seen = max(self.pump_seen, pump)
            self.pump_min = pump            # and from now on only this connection or a newer one
            index = int(data["i"])
        else:
            if data["ts"] < self.marks_from:
                self.pairing["stale"] += 1  # taken for the encoder before this one
                return
            index, self.mark_index = self.mark_index, self.mark_index + 1
        if index <= self.unit_index:
            return                          # its frame already went on without it
        self.frame_marks.append((index, data["n"], data["ts"], data.get("p", 0.0), data.get("q", 0.0), data.get("v", 0.0),
                                 data.get("h", 0.0), data.get("x", 0.0), data.get("z", 0.0), data.get("fa"), data.get("fe")))
        if self.waiting:
            self.release_waiting()

    def mark_for(self, index):
        """The mark of encoder input `index` if it has arrived; marks of frames the encoder never returned are dropped."""
        while self.frame_marks and self.frame_marks[0][0] < index:
            self.frame_marks.popleft()
            self.pairing["not_returned"] += 1
        return self.frame_marks[0] if self.frame_marks and self.frame_marks[0][0] == index else None

    def on_encoded(self, unit, key, index):
        if not self.waiting and self.mark_for(index) is not None:
            self.send_unit(unit, key, index, self.frame_marks.popleft())
            return
        # The frame came back from the encoder before its mark arrived: hold it (and the ones behind it) briefly.
        self.waiting.append((index, unit, key))
        if self.waiting_timer is None:
            self.waiting_timer = asyncio.get_event_loop().call_later(0.08, self.release_waiting, True)

    def release_waiting(self, timed_out=False):
        if timed_out:
            self.waiting_timer = None
        while self.waiting:
            index, unit, key = self.waiting[0]
            mark = self.mark_for(index)
            if mark is not None:
                self.frame_marks.popleft()
                self.pairing["waited"] += 1
            elif not timed_out and not (self.frame_marks and self.frame_marks[0][0] > index):
                break                       # still on its way
            self.waiting.pop(0)
            self.send_unit(unit, key, index, mark)
        if not self.waiting and self.waiting_timer is not None:
            self.waiting_timer.cancel()
            self.waiting_timer = None

    def reset_pairing(self):
        self.frame_marks.clear()
        self.mark_index, self.marks_from, self.unit_index, self.last_mark = 0, now_ms(), -1, None
        self.pump_min = self.pump_seen + 1     # the new encoder is fed by a new frame connection
        self.waiting = []
        if self.waiting_timer is not None:
            self.waiting_timer.cancel()
            self.waiting_timer = None

    def send_unit(self, unit, key, index, mark):
        self.unit_index = max(self.unit_index, index)
        if mark is not None:
            _, number, captured, pan, tilt, fov, heading, x, z, fa, fe = self.last_mark = mark
            lag = now_ms() - captured   # render readback + encode, measured on this machine's clock
            self.pipeline_ms = lag if self.pipeline_ms is None else self.pipeline_ms * 0.9 + lag * 0.1
        elif self.last_mark is not None:
            # Its mark never came: the poses of the frame before are the best guess (only the capture time is new).
            self.pairing["unpaired"] += 1
            _, number, _, pan, tilt, fov, heading, x, z, fa, fe = self.last_mark
            number, captured = number + 1, now_ms()
        else:
            self.pairing["unpaired"] += 1
            number, captured, pan, tilt, fov, heading, x, z, fa, fe = self.seq, now_ms(), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None, None
        self.on_unit(unit, key, number, captured, pan, tilt, fov, heading, x, z, fa, fe)

    def on_unit(self, unit, key, number, captured, pan, tilt, fov, heading, x, z, fa, fe):
        self.seq += 1
        if key and self.codec and self.video is not None:
            codec = self.codec
            if self.video.get("codec") != codec or self.video_msg is None:
                self.video["codec"] = codec
                self.video_msg = json.dumps(dict(self.video, t="video", encoder=self.encoder_name))
                self.broadcast(self.video_msg)
                for c in self.clients:
                    c.need_key = True
        if self.video_msg is None:
            return
        # 40-byte header: type, flags, reserved, frame number, capture time, then the pose of this exact frame:
        # ptz pan, tilt and field of view, body heading and position
        if fa is not None and fe is not None:      # a frame with a VR focus window: its centre travels with it
            message = struct.pack("<BBHIdffffffff", MSG_VIDEO_FOCUS, 1 if key else 0, 0, number & 0xFFFFFFFF, captured, pan, tilt, fov, heading, x, z,
                                  float(fa), float(fe)) + unit
        else:
            message = struct.pack("<BBHIdffffff", MSG_VIDEO, 1 if key else 0, 0, number & 0xFFFFFFFF, captured, pan, tilt, fov, heading, x, z) + unit
        self.window_bytes += len(unit)
        self.window_frames += 1
        for c in self.clients:
            c.offer(message, True, key)

    async def ws_handler(self, request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20, compress=False)
        await ws.prepare(request)
        muted = bool(request.query.get("mirror"))
        role = "viewer" if request.query.get("view") or muted else "operator"
        client = Client(ws, role, request.remote)
        agent = request.headers.get("User-Agent", "")
        client.device = ("Quest headset" if ("OculusBrowser" in agent or "Quest" in agent) else "Mac" if "Macintosh" in agent
                         else "iPhone/iPad" if ("iPhone" in agent or "iPad" in agent) else "Linux" if "Linux" in agent else "browser")
        client.device += " via " + ("https" if request.secure else "http")
        self.clients.add(client)
        self.note(client, "connected (%s), %d online" % (role, len(self.clients)))
        client.offer(json.dumps({"t": "welcome", "role": role, "now": now_ms(), "robot": self.unity is not None}))
        if self.site:
            client.offer(self.site)
        if self.video_msg:
            client.offer(self.video_msg)
        for event in self.events:
            client.offer(event)
        for shot in self.snapshots:
            client.offer(shot)
        if self.report:
            client.offer(self.report)
        if self.state:
            client.offer(self.state)
        if self.extras:
            self.extras.greet(client)
        pump = asyncio.ensure_future(client.pump())
        self.tell_unity({"cmd": "clients", "a": self.operators()})
        try:
            async for msg in ws:
                if msg.type == WSMsgType.BINARY and self.extras and not muted:
                    self.extras.on_binary(client, msg.data)     # microphone audio for the assistant
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                if muted and data.get("t") not in ("ack", "ping", "hello"):      # the outsiders' screen: only what its own video needs
                    continue
                if data.get("t") == "ack":
                    try:
                        client.on_ack(int(data.get("n", -1)), data.get("v", 1) != 0)
                    except (TypeError, ValueError):
                        pass
                elif data.get("t") == "diag":
                    # what a headset measures about itself once a second (refresh, missed refreshes, delay), for /api/diag
                    client.diag = {k: data.get(k) for k in ("hz", "fps", "missed", "lag", "decode")}
                    client.diag["at"] = time.time()
                elif data.get("t") == "ping":
                    client.offer(json.dumps({"t": "pong", "t0": data.get("t0"), "t1": now_ms()}))
                elif data.get("t") == "hello":
                    kind = str(data.get("kind", "screen"))[:16]
                    info = {k: data.get(k) for k in ("secure", "decoder", "ar", "vr") if k in data}
                    if kind != client.kind or (info and info != client.info):
                        before = client.kind
                        client.kind, client.info = kind, info or client.info
                        self.note(client, "view=%s %s" % (kind, " ".join("%s=%s" % kv for kv in client.info.items())))
                        if kind == "headset" and before != "headset" and client.role == "operator":
                            self.on_headset_start(client)
                        elif before == "headset" and kind != "headset":
                            self.on_headset_end(client)
                        if self.extras:
                            self.extras.on_kind(client, before)
                    client.rtt = data.get("rtt")
                elif data.get("t") == "log":
                    self.note(client, "%s: %s" % (str(data.get("level", "info"))[:8], str(data.get("text", ""))[:400]))
                elif self.extras and self.extras.on_client(client, data):
                    pass
                elif "cmd" in data and client.role == "operator":
                    if data["cmd"] in INTERNAL_COMMANDS:
                        continue        # the gateway's own messages to the robot; a page must not imitate them
                    if data["cmd"] == "quality" and data.get("auto") and (client.kind != "headset" or time.time() - self.auto_quality_at < 60):
                        self.note(client, "automatic stream step-down not applied (%s)" % ("not in a headset session" if client.kind != "headset" else "one already within the last minute"))
                        continue
                    if data["cmd"] == "quality" and data.get("auto"):
                        self.auto_quality_at = time.time()
                        if self.auto_from is None and self.video:
                            self.auto_from = self.video.get("quality")
                    elif data["cmd"] == "quality":
                        self.auto_from = None       # the operator chose a quality: that is the one to keep
                        self.vr_from = None
                    self.tell_unity(data)
        finally:
            pump.cancel()
            self.clients.discard(client)
            if self.cap_owner is client:
                self.lift_cap("the slow viewer left")
            if client.kind == "headset":
                self.on_headset_end(client)
            if self.extras and client.kind == "headset":
                self.extras.relay_head(client, {"t": "head", "on": False})
            self.note(client, "left, %d online" % len(self.clients))
            self.tell_unity({"cmd": "clients", "a": self.operators()})
            self.tell_unity({"cmd": "drive", "a": 0, "b": 0})
        return ws

    def note(self, client, text):
        line = "%s  %s (%s)  %s" % (time.strftime("%H:%M:%S"), client.device, client.name, text)
        self.client_log.append(line)
        log.info("client · %s (%s) · %s", client.device, client.name, text)

    # ---------- robot side ----------
    def tell_unity(self, obj):
        if self.unity is None:
            return
        try:
            self.unity.write((json.dumps(obj) + "\n").encode())
        except Exception:
            pass

    async def unity_handler(self, reader, writer):
        if self.unity is not None:
            try:
                self.unity.close()
            except Exception:
                pass
        self.unity, self.unity_since = writer, time.time()
        log.info("robot node connected")
        self.broadcast(json.dumps({"t": "robot", "online": True}))
        self.tell_unity({"cmd": "clients", "a": self.operators()})
        try:
            while True:
                line = await reader.readline()
                if not line:
                    break
                try:
                    self.on_unity(line)
                except Exception:
                    log.exception("bad message from robot node")
        except (ConnectionError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError):
            pass
        finally:
            if self.unity is writer:
                self.unity = None
                self.state = None
                self.video_msg = None
                log.info("robot node disconnected")
                self.pump_seen = self.pump_min = 0   # a restarted node counts its frame connections from 1 again
                self.broadcast(json.dumps({"t": "robot", "online": False}))
                await self.stop_encoder()

    def on_unity(self, line):
        kind = None
        # Frame marks are frequent: avoid a full JSON parse for them.
        if line.startswith(b'{"t":"f"'):
            self.on_mark(json.loads(line))
            return
        data = json.loads(line)
        kind = data.get("t")
        text = line.decode().strip()
        if self.extras and kind != "snapshot":
            self.extras.on_robot(kind, data)
        if kind == "state":
            self.state = text
            self.broadcast(text)
        elif kind == "site":
            self.site = text
            if data.get("id") != self.site_id:      # a different site; the same site again is the robot reconnecting
                self.site_id = data.get("id")
                self.report = None
                self.events.clear()
                self.snapshots.clear()
                self.history_dirty = True
            self.broadcast(text)
            log.info("site online: %s", data.get("name"))
        elif kind == "event":
            self.events.append(text)
            self.history_dirty = True
            self.broadcast(text)
            log.info("event: %s", data.get("text"))
        elif kind == "report":
            self.report = text
            self.history_dirty = True
            self.broadcast(text)
        elif kind == "mission":
            self.report = None
            self.snapshots.clear()
            self.events.clear()
            self.history_dirty = True
            self.broadcast(text)
        elif kind == "snapshot":
            self.on_snapshot(data)
        elif kind == "video":
            # The robot node is the source of truth for the frame: size, rate, bitrate, pixel format and the atlas layout.
            fresh = {k: data[k] for k in ("w", "h", "fps", "kbps", "pix", "quality", "layout") if k in data}
            same = self.video is not None and all(self.video.get(k) == fresh.get(k) for k in ("w", "h", "fps", "pix")) \
                and self.encoder is not None and self.encoder.returncode is None
            if data.get("layoutOnly") and same:
                # Only the layout moved (the surround's coverage): same frame, same encoder. Tell the clients, keep streaming.
                self.video.update({k: v for k, v in fresh.items() if k in ("layout", "quality")})
                if self.video.get("codec"):
                    self.video_msg = json.dumps(dict(self.video, t="video", encoder=self.encoder_name))
                    self.broadcast(self.video_msg)
                return
            self.video = fresh
            self.node_kbps = fresh.get("kbps")
            self.video_msg = None
            asyncio.ensure_future(self.start_encoder())

    def on_snapshot(self, data):
        name = "%s_%s.jpg" % (uuid.uuid4().hex, "".join(ch for ch in str(data.get("id", "shot")) if ch.isalnum() or ch in "-_"))
        try:
            (DATA / "snapshots" / name).write_bytes(base64.b64decode(data.get("jpg", "")))
        except Exception:
            log.exception("could not store snapshot")
            return
        note = json.dumps({"t": "snapshot", "id": data.get("id"), "ts": data.get("ts"), "caption": data.get("caption"),
                           "alert": data.get("alert"), "url": "/snapshots/" + name, "vision": data.get("vision"), "sim": data.get("sim")})
        self.snapshots.append(note)
        self.history_dirty = True
        self.broadcast(note)
        if self.extras:
            self.extras.on_robot("snapshot", json.loads(note))

    # ---------- encoder ----------
    def encoder_command(self, software):
        v, a = self.video, self.args
        fps = int(v["fps"])
        kbps = self.base_kbps()
        if self.kbps_cap:
            kbps = min(kbps, self.kbps_cap)
        v["kbps"] = kbps
        # The robot node sends NV12, upright, BT.709 limited range: the GPU encoder takes it without any conversion.
        cmd = [a.ffmpeg, "-hide_banner", "-loglevel", "warning", "-nostdin",
               "-f", "rawvideo", "-pixel_format", v.get("pix") or "nv12", "-video_size", "%dx%d" % (v["w"], v["h"]),
               "-framerate", str(fps), "-probesize", "32", "-analyzeduration", "0", "-fflags", "nobuffer",
               "-i", "tcp://127.0.0.1:%d?listen=1" % a.frame_port]
        if software:
            cmd += ["-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
                    "-x264-params", "keyint=%d:min-keyint=%d:scenecut=0:slices=1" % (fps, fps),
                    "-b:v", "%dk" % kbps, "-maxrate", "%dk" % kbps, "-bufsize", "%dk" % (kbps // 2)]
        else:
            # -delay 0: hand every frame back as soon as it is encoded (the default queues about three frames)
            # VBV of --vbv-ms (default 66 ms, 2026-12-02): keyframes ~50 kB instead of ~250 kB at 18 Mbit/s, so a keyframe no
            # longer holds up a 20 Mbit/s link for 100+ ms once a second. 0 = the earlier half-second buffer.
            vbv = int(kbps * a.vbv_ms / 1000) if a.vbv_ms > 0 else kbps // 2
            cmd += ["-c:v", "h264_nvenc", "-preset", a.nvenc_preset, "-tune", "ull", "-zerolatency", "1", "-delay", "0", "-rc", "cbr",
                    "-b:v", "%dk" % kbps, "-maxrate", "%dk" % kbps, "-bufsize", "%dk" % vbv,
                    "-g", str(fps), "-bf", "0", "-profile:v", "high", "-strict_gop", "1", "-forced-idr", "1"]
        cmd += ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                "-vsync", "0", "-flush_packets", "1", "-f", "flv", "-flvflags", "no_duration_filesize", "pipe:1"]
        return cmd

    # ---------- fitting the stream to a slow link ----------
    def base_kbps(self):
        return int(self.args.kbps or self.node_kbps or (self.video or {}).get("kbps") or 8000)

    def set_cap(self, kbps, owner, why):
        self.kbps_cap, self.cap_owner, self.cap_changed = kbps, owner, time.time()
        log.info("stream bitrate capped at %d kbit/s (%s)", kbps, why)
        if owner is not None:
            self.note(owner, "info: link fit · stream capped at %.1f Mbit/s (%s)" % (kbps / 1000, why))
        self.restart_encoder()

    def lift_cap(self, why):
        if self.kbps_cap is None:
            return
        self.kbps_cap, self.cap_owner, self.cap_changed, self.probe_every, self.cap_link = None, None, time.time(), 45.0, None
        log.info("stream bitrate cap lifted (%s)", why)
        self.restart_encoder()

    def restart_encoder(self):
        if self.video is None or self.unity is None:
            return
        self.video_msg = None        # the new bitrate goes out with the new encoder's first keyframe
        asyncio.ensure_future(self.start_encoder())

    def fit_link(self):
        """Once a second. An operator page that keeps falling behind gets the stream capped below what it really
        receives; once everyone has kept up for a while the cap is raised again step by step."""
        now = time.time()
        if self.video is None or self.encoder is None:
            return
        settled = now - self.encoder_started > 10
        slow, judges = None, []
        for c in self.clients:
            if not c.acks:
                continue
            queued = c.queueing(self.args.queue_ms) if self.args.queue_ms > 0 else False
            c.behind.append(c.dropped > c.dropped_at_tick or c.lagging() or queued)
            c.dropped_at_tick = c.dropped
            # Only an operator page on screen that keeps confirming frames tells us about its link. A hidden tab or a
            # headset taken off (asleep) confirms late or not at all: it still has frames skipped, but never sets the rate.
            if c.role != "operator" or not c.visible or time.monotonic() - c.ack_seen > 2:
                c.behind.clear()
                continue
            judges.append(c)
            if not settled or sum(list(c.behind)[-10:]) < 5:
                continue
            if c.kind == "headset" and self.video.get("quality") in ("std", "ultra"):
                continue        # a headset first asks the robot for a lighter stream (net.js watchDecoder); vr keeps its window and is capped
            if slow is None or c.link_kbps() < slow.link_kbps():
                slow = c
        current = int(self.video.get("kbps") or self.base_kbps())
        if slow is not None:
            got = slow.link_kbps()
            target = max(1500, int(got * 0.8) // 250 * 250)
            if now - self.cap_changed > 12 and target < current * 0.9:
                if self.kbps_cap is not None and now - self.cap_changed < 40:
                    self.probe_every = min(self.probe_every * 2, 300.0)    # the last step up did not hold
                self.cap_link = got
                self.set_cap(target, slow, "its link carries %.1f Mbit/s, the stream needs %.1f" % (got / 1000, current / 1000))
            return
        if self.kbps_cap and settled and now - self.cap_changed > self.probe_every \
                and not any(any(c.behind) for c in judges):
            up = int(self.kbps_cap * 1.25) // 250 * 250
            ceiling = int(self.cap_link * 0.85) // 250 * 250 if self.cap_link else None
            if ceiling and up > ceiling:
                if ceiling > self.kbps_cap:
                    up = ceiling                  # as close to the measured link as stays smooth
                elif now - self.cap_changed < 180:
                    return                        # at that ceiling: look above it only every few minutes (a better network)
                else:
                    self.cap_link = None
            if up >= self.base_kbps():
                self.lift_cap("the link kept up")
            else:
                self.set_cap(up, self.cap_owner, "the link kept up, trying more")

    def on_headset_start(self, client):
        """A headset session gets the VR stream (a sharp focus window that follows the operator's head) and starts with no
        bitrate cap: an earlier slow link does not stick. The quality from before comes back when the session ends."""
        current = (self.video or {}).get("quality")
        base = next((q for q in (self.auto_from, current) if q and q != "vr"), "std")
        self.auto_from = None
        self.gaze_sent = None
        self.lift_cap("new headset session")
        if self.args.no_vr_focus:
            if current != base:
                self.note(client, "info: new headset session · stream back to %s (it was lowered automatically earlier)" % base)
                self.tell_unity({"cmd": "quality", "s": base})
            return
        self.vr_from = base
        if current != "vr":
            self.note(client, "info: headset session · VR stream with a focus window that follows the head (back to %s after)" % base)
            self.tell_unity({"cmd": "quality", "s": "vr", "a": 1})

    def on_headset_end(self, client):
        if any(c is not client and c.kind == "headset" and c.role == "operator" for c in self.clients):
            return                          # another headset is still immersed
        back, self.vr_from = self.vr_from, None
        self.gaze_sent = None
        if back and (self.video or {}).get("quality") == "vr":
            self.tell_unity({"cmd": "quality", "s": back, "a": 1})

    def gaze(self, client, yaw, pitch):
        """Where the immersed operator looks (nose-relative degrees): the robot centres the VR focus window there.
        The window (160° across, wider than the headset's view) moves only when the operator really turns: 25° across or 10°
        up or down from its centre, then in one step to a 5° grid. In between, the robot's focus cameras stand perfectly
        still, so the picture is as steady as the fixed surround. (A window that followed every head movement re-rendered
        all the time and swept its sharp/soft edge across the view: the whole picture looked as if it shook.)"""
        if not (client.role == "operator" and client.kind == "headset" and (self.video or {}).get("quality") == "vr"):
            return
        yaw, pitch, now = float(yaw), max(-14.0, min(14.0, float(pitch))), time.time()
        last = self.gaze_sent
        if last is not None and abs(((yaw - last[0]) + 540) % 360 - 180) < 25 and abs(pitch - last[1]) < 10:
            if now - self.gaze_sent_at > 1.0:      # keep it fresh: without news for 2 s the robot centres the window ahead
                self.gaze_sent_at = now
                self.tell_unity({"cmd": "gaze", "a": last[0], "b": last[1]})
            return
        self.gaze_sent, self.gaze_sent_at = (int(round(yaw / 5.0)) * 5, int(round(pitch / 5.0)) * 5), now
        self.tell_unity({"cmd": "gaze", "a": self.gaze_sent[0], "b": self.gaze_sent[1]})

    async def stop_encoder(self):
        proc, self.encoder = self.encoder, None
        if proc and proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), 3)
            except asyncio.TimeoutError:
                proc.kill()

    async def start_encoder(self, software=None):
        # Requests that pile up while one start is in progress (the robot asking again, the watchdog restarting a dead
        # encoder) collapse into one: only the newest request starts an encoder.
        self.encoder_wanted += 1
        mine = self.encoder_wanted
        async with self.encoder_lock:
            if mine != self.encoder_wanted or self.video is None:
                return
            await self.stop_encoder()
            if software is None:
                software = self.args.software
            self.headers, self.codec = b"", None
            self.reset_pairing()
            self.encoder_fps = int(self.video["fps"]) or 30
            cmd = self.encoder_command(software)
            self.encoder_name = "x264 (CPU)" if software else "NVENC (GPU)"
            log.info("encoder: %s %sx%s @ %s fps", self.encoder_name, self.video["w"], self.video["h"], self.video["fps"])
            self.encoder = proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, limit=16 << 20)
            self.encoder_started = time.time()
            self.encoder_units = 0
            asyncio.ensure_future(self.watch_encoder(proc, software))
            asyncio.ensure_future(self.read_encoder(proc))
            # The robot node retries its connection to the encoder for three seconds, so it can be told at once; the short
            # wait only catches an encoder that fails on start.
            await asyncio.sleep(0.15)
            if proc.returncode is None:
                self.tell_unity({"cmd": "videoReady", "a": self.args.frame_port})

    async def read_encoder(self, proc):
        """FLV tags from the encoder. Each tag carries exactly one finished frame with its size up front,
        so a frame is forwarded the moment it is encoded and nothing can be lost on the way."""
        reader = proc.stdout
        try:
            await reader.readexactly(13)  # file header and the first back-pointer
            while True:
                head = await reader.readexactly(11)
                size = int.from_bytes(head[1:4], "big")
                body = await reader.readexactly(size)
                await reader.readexactly(4)
                if self.encoder is not proc or (head[0] & 0x1F) != 9 or size < 6 or (body[0] & 0x0F) != 7:
                    continue
                if body[1] == 0:
                    sets = parse_avc_config(body[5:])
                    self.headers = b"".join(START + nal for nal in sets)
                    self.codec = "avc1.%02x%02x%02x" % (sets[0][1], sets[0][2], sets[0][3])
                elif body[1] == 1:
                    key = (body[0] >> 4) == 1
                    nals = [nal for nal in split_avcc(body[5:]) if (nal[0] & 0x1F) not in (7, 8, 9)]
                    if nals:
                        self.encoder_units += 1
                        # presentation time (decode time + composition offset) in ms = the frame's place in the input / fps
                        pts = (int.from_bytes(head[4:7], "big") | (head[7] << 24)) + int.from_bytes(body[2:5], "big", signed=True)
                        self.on_encoded((self.headers if key else b"") + b"".join(START + nal for nal in nals), key,
                                        int(round(pts * self.encoder_fps / 1000.0)))
        except (asyncio.IncompleteReadError, ConnectionError, IndexError):
            pass

    async def watch_encoder(self, proc, software):
        tail = collections.deque(maxlen=12)
        async for line in proc.stderr:
            text = line.decode(errors="replace").rstrip()
            tail.append(text)
            log.debug("ffmpeg: %s", text)
        code = await proc.wait()
        if self.encoder is not proc:
            return
        self.encoder = None
        log.warning("encoder exited (%s): %s", code, " | ".join(tail)[-400:])
        if self.unity is None or self.video is None:
            return
        failed_fast = time.time() - self.encoder_started < 6 and self.encoder_units == 0
        # A crashed encoder is replaced at once; one that keeps failing on start is retried less eagerly.
        await asyncio.sleep(1.0 if failed_fast else 0.2)
        # GPU encoder unavailable (for example all NVENC sessions busy): fall back to CPU.
        await self.start_encoder(software=True if (failed_fast and not software) else software)

    async def ticker(self):
        while True:
            await asyncio.sleep(1.0)
            if self.history_dirty:
                self.save_history()
            self.stats = {"kbps": round(self.window_bytes * 8 / 1000), "fps": self.window_frames}
            self.window_bytes = self.window_frames = 0
            try:
                self.fit_link()
            except Exception:
                log.exception("link fit failed")
            headsets = [c for c in self.clients if c.device.startswith("Quest")]
            self.broadcast(json.dumps({"t": "stats", "kbps": self.stats["kbps"], "fps": self.stats["fps"],
                                       "relay": self.relay, "headsets": len(headsets), "host": self.args.advertise, "port": self.args.port,
                                       "immersed": sum(1 for c in headsets if c.kind == "headset"),
                                       "clients": len(self.clients), "robot": self.unity is not None,
                                       "encoder": self.encoder_name if self.encoder else None, "now": now_ms(), "cap": self.kbps_cap,
                                       "siteMs": round(self.pipeline_ms) if self.pipeline_ms is not None else None}))

    # ---------- http ----------
    async def status(self, request):
        return web.json_response({"robot": self.unity is not None, "encoder": self.encoder_name if self.encoder else None,
                                  "video": self.video, "stats": self.stats, "seq": self.seq, "pairing": self.pairing,
                                  "siteMs": round(self.pipeline_ms, 1) if self.pipeline_ms is not None else None,
                                  "clients": [{"device": c.device, "role": c.role, "view": c.kind, "skipped": c.dropped,
                                               "delay_ms": round(c.delay_ms) if c.delay_ms is not None else None,
                                               "received_kbps": round(c.delivered_kbps()) if c.acks else None,
                                               "link_kbps": round(c.link_kbps()) if c.acks else None, **c.info} for c in self.clients],
                                  "cap_kbps": self.kbps_cap,
                                  "tls": self.args.tls_port, "relay": self.relay,
                                  "site": json.loads(self.site).get("name") if self.site else None})

    async def _probe(self, key, ttl, cmd, timeout=4):
        """Output of a small system command, cached for `ttl` seconds (diagnostics only: never on the frame path)."""
        cache = self.__dict__.setdefault("_probes", {})
        hit = cache.get(key)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        out = None
        try:
            proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            out = (await asyncio.wait_for(proc.communicate(), timeout))[0].decode(errors="replace")
        except Exception:
            out = None
        cache[key] = (time.time(), out)
        return out

    async def diag(self, request):
        """Diagnostics overlay (diag.js): what each stage of the stream measures right now. Loopback-cheap; the GPU and
        Tailscale probes are cached (2 s, 10 s) and only run while someone has the overlay open."""
        gpu = None
        smi = shutil.which("nvidia-smi")
        if smi:
            out = await self._probe("gpu", 2, [smi, "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total,encoder.stats.sessionCount,encoder.stats.averageFps,encoder.stats.averageLatency",
                                               "--format=csv,noheader,nounits"])
            try:
                u, t, mu, mt, es, ef, el = [x.strip() for x in out.splitlines()[0].split(",")]
                gpu = {"util": int(u), "temp": int(t), "vram_used_mb": int(mu), "vram_total_mb": int(mt), "nvenc_sessions": int(es), "nvenc_fps": int(ef), "nvenc_latency_us": int(el)}
            except Exception:
                gpu = None
        peers = {}
        ts = shutil.which("tailscale")
        if ts:
            out = await self._probe("tailscale", 10, [ts, "status", "--json"])
            try:
                for p in (json.loads(out).get("Peer") or {}).values():
                    path = "direct" if p.get("CurAddr") else ("relay " + p["Relay"]) if p.get("Relay") else "unknown"
                    for ip in p.get("TailscaleIPs") or []:
                        peers[ip] = {"name": p.get("HostName"), "path": path, "online": p.get("Online")}
            except Exception:
                pass
        v = self.video or {}
        clients = []
        for c in self.clients:
            ip = (c.name or "").split("%")[0]
            clients.append({"device": c.device, "role": c.role, "view": c.kind, "address_kind": "loopback" if ip.startswith("127.") or ip == "::1" else "tailnet" if ip in peers else "other",
                            "tailscale": peers.get(ip), "relay_page": bool(self.relay) and ip.startswith("127."),
                            "delay_ms": round(c.delay_ms) if c.delay_ms is not None else None,
                            "delay_floor_ms": round(min(c.delay_min)) if c.delay_min else None,
                            "skipped": c.dropped, "inflight": len(c.inflight), "queue": c.queue.qsize(),
                            "received_kbps": round(c.delivered_kbps()) if c.acks else None, "link_kbps": round(c.link_kbps()) if c.acks else None,
                            "rtt_ms": c.rtt, "headset": c.diag if c.diag and time.time() - c.diag.get("at", 0) < 5 else None})
        try:
            state = json.loads(self.state) if self.state else None
        except ValueError:
            state = None
        return web.json_response({
            "at": now_ms(), "transport": "websocket + webcodecs", "encoder": self.encoder_name if self.encoder else None,
            "encoder_settings": {"preset": None if (self.encoder_name or "").startswith("x264") else self.args.nvenc_preset, "vbv_ms": self.args.vbv_ms, "gop": v.get("fps"), "queue_ms": self.args.queue_ms},
            "video": {k: v.get(k) for k in ("w", "h", "fps", "kbps", "quality", "codec")}, "cap_kbps": self.kbps_cap,
            "sent": self.stats, "capture_to_encoded_ms": round(self.pipeline_ms, 1) if self.pipeline_ms is not None else None,
            "robot": {"connected": self.unity is not None, "render_fps": (state or {}).get("rfps"), "work_ms": (state or {}).get("workMs")},
            "pairing": self.pairing, "gpu": gpu, "clients": clients})

    async def client_history(self, request):
        return web.Response(text="\n".join(self.client_log) + "\n")

    async def register_relay(self, request):
        """Called by the Mac connect script: tells the dashboard which address the headset should open."""
        ip, port = request.query.get("ip", ""), request.query.get("port", str(self.args.tls_port))
        if not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip) or not port.isdigit():
            return web.json_response({"ok": False}, status=400)
        self.relay = {"url": "https://%s:%s" % (ip, port), "ts": now_ms(), "ok": request.query.get("ok", "1") == "1"}
        line = "%s  control room Mac registered the headset address %s%s" % (time.strftime("%H:%M:%S"), self.relay["url"], "" if self.relay["ok"] else " (relay self-test FAILED)")
        self.client_log.append(line)
        log.info(line)
        return web.json_response({"ok": True})

    async def connect_script(self, request):
        line = "%s  connect script downloaded by %s" % (time.strftime("%H:%M:%S"), request.remote)
        self.client_log.append(line)
        log.info(line)
        text = (ROOT / "scripts" / "controlroom-mac.sh").read_text()
        text = text.replace("__HOST__", self.args.advertise).replace("__PORT__", str(self.args.port))
        text = text.replace("__USER__", os.environ.get("USER", "raffiq")).replace("__TLS__", str(self.args.tls_port))
        return web.Response(text=text, content_type="text/x-shellscript")

    async def index(self, request):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})


@web.middleware
async def no_cache(request, handler):
    response = await handler(request)
    if not request.path.startswith("/snapshots/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def tailscale_ip():
    exe = shutil.which("tailscale")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=5).stdout.split()
        return out[0] if out else None
    except Exception:
        return None


def self_signed(host):
    folder = DATA / "tls"
    folder.mkdir(parents=True, exist_ok=True)
    cert, key = folder / "cert.pem", folder / "key.pem"
    if not cert.exists():
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365", "-keyout", str(key),
                        "-out", str(cert), "-subj", "/CN=Tatweer Live Ops", "-addext",
                        "subjectAltName=IP:%s,IP:127.0.0.1,DNS:localhost" % host], check=True, capture_output=True)
        key.chmod(0o600)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(cert), str(key))
    return context


async def main():
    parser = argparse.ArgumentParser(description="Tatweer Live Ops gateway")
    parser.add_argument("--port", type=int, default=8600, help="control room web port")
    parser.add_argument("--tls-port", type=int, default=8643, help="HTTPS port on the Tailscale address (0 disables)")
    parser.add_argument("--control-port", type=int, default=9610)
    parser.add_argument("--frame-port", type=int, default=9611)
    parser.add_argument("--bind", default="", help="extra address to listen on; default is loopback plus Tailscale")
    parser.add_argument("--local-only", action="store_true", help="listen on loopback only (staging): no Tailscale address, no HTTPS")
    parser.add_argument("--kbps", type=int, default=0, help="override the bitrate requested by the robot node")
    parser.add_argument("--software", action="store_true", help="encode on the CPU instead of NVENC")
    parser.add_argument("--vbv-ms", type=int, default=int(os.environ.get("TATWEER_VBV_MS", "66")), help="encoder buffer in ms of bitrate (0 = half a second, before 2026-12-02)")
    parser.add_argument("--nvenc-preset", default=os.environ.get("TATWEER_NVENC_PRESET", "p1"), help="NVENC preset (p4 before 2026-12-02)")
    parser.add_argument("--queue-ms", type=int, default=int(os.environ.get("TATWEER_QUEUE_MS", "60")), help="standing delay that counts as falling behind (0 = off, before 2026-12-02)")
    parser.add_argument("--no-vr-focus", action="store_true", help="headset sessions keep the operator's stream instead of the VR focus stream")
    parser.add_argument("--guide", action="store_true",
                        help="start with the assistant's spoken guidance on (unattended booth loop). Without it the assistant "
                             "only speaks when the operator talks to it; guidance can still be switched on from the menu")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--llm-url", default="", help="optional OpenAI-compatible endpoint for free-form assistant answers")
    parser.add_argument("--llm-model", default="")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    tail = None if args.local_only else tailscale_ip()
    args.advertise = args.bind or tail or "127.0.0.1"
    hub = Hub(args)
    hub.loop = loop = asyncio.get_running_loop()

    app = web.Application(middlewares=[no_cache])
    app.router.add_get("/", hub.index)
    app.router.add_get("/ws", hub.ws_handler)
    app.router.add_get("/api/status", hub.status)
    app.router.add_get("/api/clients", hub.client_history)
    app.router.add_get("/api/diag", hub.diag)
    app.router.add_get("/api/relay", hub.register_relay)
    app.router.add_get("/connect.sh", hub.connect_script)
    from extras import Extras
    hub.extras = Extras(hub, DATA, WEB, llm_url=args.llm_url or None, llm_model=args.llm_model or None)
    hub.extras.routes(app)
    asyncio.ensure_future(hub.extras.run())
    app.router.add_static("/snapshots/", DATA / "snapshots")
    try:                                   # Real Robot view on the same port (relay to the station on this workstation)
        import realrobot
        realrobot.attach(app)
    except Exception:
        log.exception("real robot relay not available")
    try:                                   # the outsiders' screen: what the person in the headset sees (view only)
        import mirror
        mirror.attach(app)
        import companion
        companion.attach(app, hub)
    except Exception:
        log.exception("outsiders' screen not available")
    app.router.add_static("/", WEB)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    hosts = ["127.0.0.1"] + [h for h in {tail, args.bind or None} if h]
    for host in hosts:
        await web.TCPSite(runner, host, args.port).start()
    if args.tls_port and args.advertise != "127.0.0.1":
        try:
            await web.TCPSite(runner, args.advertise, args.tls_port, ssl_context=self_signed(args.advertise)).start()
        except Exception as error:
            log.warning("HTTPS listener unavailable: %s", error)
            args.tls_port = 0

    await asyncio.start_server(hub.unity_handler, "127.0.0.1", args.control_port, limit=32 << 20)
    asyncio.ensure_future(hub.ticker())

    log.info("Tatweer Live Ops gateway ready")
    log.info("  robot node link : 127.0.0.1:%d (control), :%d (frames)", args.control_port, args.frame_port)
    log.info("  this workstation: http://127.0.0.1:%d", args.port)
    if tail:
        log.info("  control room Mac: curl -fsSL http://%s:%d/connect.sh | bash", tail, args.port)
        if args.tls_port:
            log.info("  headset on the tailnet: https://%s:%d", tail, args.tls_port)
    else:
        log.info("  Tailscale address not found: only this workstation can connect")
    try:
        await asyncio.Event().wait()
    finally:
        await hub.stop_encoder()
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
