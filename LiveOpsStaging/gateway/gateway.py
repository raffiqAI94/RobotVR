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
from pathlib import Path

from aiohttp import WSMsgType, web

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = Path(os.environ.get("TATWEER_LIVEOPS_DATA", Path.home() / ".local/share/TatweerXR/LiveOps"))
INTERNAL_COMMANDS = {"clients", "videoReady"}     # sent to the robot by the gateway itself, never forwarded from a page
log = logging.getLogger("liveops")

MSG_VIDEO = 2   # 40-byte header: see docs/protocol.md, section 1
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

    def offer(self, item, is_video=False, key=False):
        if is_video:
            if self.need_key and not key:
                return
            if self.queue.qsize() >= 12:
                # The link is behind. Skip ahead to the next keyframe instead of
                # letting latency grow.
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
        self.frame_marks = collections.deque(maxlen=600)
        self.unmarked = 0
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

    def on_unit(self, unit, key):
        if self.frame_marks:
            number, captured, pan, tilt, fov, heading, x, z = self.frame_marks.popleft()
            lag = now_ms() - captured   # render readback + encode, measured on this machine's clock
            self.pipeline_ms = lag if self.pipeline_ms is None else self.pipeline_ms * 0.9 + lag * 0.1
        else:
            self.unmarked += 1
            number, captured, pan, tilt, fov, heading, x, z = self.seq, now_ms(), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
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
        message = struct.pack("<BBHIdffffff", MSG_VIDEO, 1 if key else 0, 0, number & 0xFFFFFFFF, captured, pan, tilt, fov, heading, x, z) + unit
        self.window_bytes += len(unit)
        self.window_frames += 1
        for c in self.clients:
            c.offer(message, True, key)

    async def ws_handler(self, request):
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20, compress=False)
        await ws.prepare(request)
        role = "viewer" if request.query.get("view") else "operator"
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
                if msg.type == WSMsgType.BINARY and self.extras:
                    self.extras.on_binary(client, msg.data)     # microphone audio for the assistant
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                if data.get("t") == "ping":
                    client.offer(json.dumps({"t": "pong", "t0": data.get("t0"), "t1": now_ms()}))
                elif data.get("t") == "hello":
                    kind = str(data.get("kind", "screen"))[:16]
                    info = {k: data.get(k) for k in ("secure", "decoder", "ar", "vr") if k in data}
                    if kind != client.kind or (info and info != client.info):
                        before = client.kind
                        client.kind, client.info = kind, info or client.info
                        self.note(client, "view=%s %s" % (kind, " ".join("%s=%s" % kv for kv in client.info.items())))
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
                    self.tell_unity(data)
        finally:
            pump.cancel()
            self.clients.discard(client)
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
                self.broadcast(json.dumps({"t": "robot", "online": False}))
                await self.stop_encoder()

    def on_unity(self, line):
        kind = None
        # Frame marks are frequent: avoid a full JSON parse for them.
        if line.startswith(b'{"t":"f"'):
            data = json.loads(line)
            if self.unmarked > 0:
                self.unmarked -= 1
            else:
                self.frame_marks.append((data["n"], data["ts"], data.get("p", 0.0), data.get("q", 0.0), data.get("v", 0.0),
                                         data.get("h", 0.0), data.get("x", 0.0), data.get("z", 0.0)))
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
            self.video_msg = None
            asyncio.ensure_future(self.start_encoder())

    def on_snapshot(self, data):
        name = "%s_%s.jpg" % (time.strftime("%Y%m%d-%H%M%S"), "".join(ch for ch in str(data.get("id", "shot")) if ch.isalnum() or ch in "-_"))
        try:
            (DATA / "snapshots" / name).write_bytes(base64.b64decode(data.get("jpg", "")))
        except Exception:
            log.exception("could not store snapshot")
            return
        note = json.dumps({"t": "snapshot", "id": data.get("id"), "ts": data.get("ts"), "caption": data.get("caption"),
                           "alert": data.get("alert"), "url": "/snapshots/" + name, "vision": data.get("vision")})
        self.snapshots.append(note)
        self.history_dirty = True
        self.broadcast(note)
        if self.extras:
            self.extras.on_robot("snapshot", json.loads(note))

    # ---------- encoder ----------
    def encoder_command(self, software):
        v, a = self.video, self.args
        fps = int(v["fps"])
        kbps = int(a.kbps or v.get("kbps") or 8000)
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
            cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-tune", "ull", "-zerolatency", "1", "-delay", "0", "-rc", "cbr",
                    "-b:v", "%dk" % kbps, "-maxrate", "%dk" % kbps, "-bufsize", "%dk" % (kbps // 2),
                    "-g", str(fps), "-bf", "0", "-profile:v", "high", "-strict_gop", "1", "-forced-idr", "1"]
        cmd += ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                "-vsync", "0", "-flush_packets", "1", "-f", "flv", "-flvflags", "no_duration_filesize", "pipe:1"]
        return cmd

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
            self.frame_marks.clear()
            self.unmarked = 0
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
                        self.on_unit((self.headers if key else b"") + b"".join(START + nal for nal in nals), key)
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
            headsets = [c for c in self.clients if c.device.startswith("Quest")]
            self.broadcast(json.dumps({"t": "stats", "kbps": self.stats["kbps"], "fps": self.stats["fps"],
                                       "relay": self.relay, "headsets": len(headsets), "host": self.args.advertise, "port": self.args.port,
                                       "immersed": sum(1 for c in headsets if c.kind == "headset"),
                                       "clients": len(self.clients), "robot": self.unity is not None,
                                       "encoder": self.encoder_name if self.encoder else None, "now": now_ms(),
                                       "siteMs": round(self.pipeline_ms) if self.pipeline_ms is not None else None}))

    # ---------- http ----------
    async def status(self, request):
        return web.json_response({"robot": self.unity is not None, "encoder": self.encoder_name if self.encoder else None,
                                  "video": self.video, "stats": self.stats, "seq": self.seq,
                                  "siteMs": round(self.pipeline_ms, 1) if self.pipeline_ms is not None else None,
                                  "clients": [{"device": c.device, "role": c.role, "view": c.kind, "skipped": c.dropped, **c.info} for c in self.clients],
                                  "tls": self.args.tls_port, "relay": self.relay,
                                  "site": json.loads(self.site).get("name") if self.site else None})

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
    app.router.add_get("/api/relay", hub.register_relay)
    app.router.add_get("/connect.sh", hub.connect_script)
    from extras import Extras
    hub.extras = Extras(hub, DATA, WEB, llm_url=args.llm_url or None, llm_model=args.llm_model or None)
    hub.extras.routes(app)
    asyncio.ensure_future(hub.extras.run())
    app.router.add_static("/snapshots/", DATA / "snapshots")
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
