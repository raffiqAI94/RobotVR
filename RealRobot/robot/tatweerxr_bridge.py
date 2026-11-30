#!/usr/bin/env python3
"""TatweerXR bridge: a separate, small process on the robot's computer for the TatweerXR Real Robot Mode.

It lives in its own folder (~/tatweerxr_ws), listens on its own port and does not modify, restart or reconfigure
anything of the robot's existing software. It is one extra ROS node (/tatweerxr_bridge) that

  READS  (subscriptions, newest message only, best effort):  the topics listed under `read` in bridge.yaml
  WRITES nothing, unless `drive.enabled: true` in bridge.yaml. Then it creates ONE publisher, the robot's existing
         remote-teleop input (/robot/control/teleop_cmd), behind the drive gate in zone.py: one driver, neutral + enable,
         dead-man, 0.5 m zone measured from the footprint, unknown area = stop, low-speed cap, latched holds.
         It never changes the robot's mode, posture, e-stop or ownership.

Clients (the TatweerXR workstation) connect by WebSocket:  ws://<robot tailnet address>:<port>/?token=<token>
Only addresses in `allow` are accepted, and only with the token.

Messages to clients
  text  {"t":"hello", ...}                       once: footprint, margin, cameras, what is writable
  text  {"t":"status", ...}                      5 Hz: robot safety state, source ages, zone report, obstacle points, drive gate
  text  {"t":"zone_event", ...}                  when a sector becomes occupied / clear / unknown
  bin   b"TXR1" + <BBHddI> + JPEG                camera frames: kind=1, camera index, 0, header stamp, receive time, sequence
Messages from clients
  {"t":"ping","t0":...}                          -> {"t":"pong","t0":...,"robot_time":...}
  {"t":"drive", "op":"acquire|enable|release"}   only with drive.enabled
  {"t":"drive", "op":"frame","seq":n,"ms":client clock ms,"vx":-1..1,"wz":-1..1}
"""
import argparse, asyncio, hmac, http, json, logging, os, struct, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zone import SECTORS, DriveGate, Footprint, range_source, robot_drivable, zone_report  # noqa: E402

log = logging.getLogger("tatweerxr_bridge")
VERSION = "0.1"
MAGIC = b"TXR1"
STATUS_KEYS = ("state", "reason", "detail", "posture", "estop", "operator_estop", "safety_takeover", "manual_takeover", "autonomous_enabled",
               "comm_fault", "motor_overtemp", "owner", "teleops_owned", "walking", "stopped", "teleop_override", "override_guard", "obstacle_sensing_fresh")


class Latest:
    """Newest value of each source, written by ROS callbacks and read by the network side."""
    def __init__(self):
        self.lock = threading.Lock()
        self.status, self.status_rx = None, None
        self.clouds = {}            # name -> (xy array, rx time, header stamp)
        self.ranges = {}            # side -> (range, rx time)
        self.odom = None            # (vx, wz, rx time)
        self.frames = {}            # camera name -> (jpeg bytes, header stamp, rx time, seq)
        self.counts = {}


def cloud_xy(msg, limit=3.5):
    """x, y of a PointCloud2 with float32 x/y fields, within `limit` metres of the origin."""
    off = {f.name: f.offset for f in msg.fields}
    n = msg.width * msg.height
    if n == 0 or "x" not in off or "y" not in off:
        return np.zeros((0, 2), np.float32)
    raw = np.frombuffer(msg.data, dtype=np.uint8, count=n * msg.point_step).reshape(n, msg.point_step)
    x = raw[:, off["x"]:off["x"] + 4].copy().view(np.float32).ravel()
    y = raw[:, off["y"]:off["y"] + 4].copy().view(np.float32).ravel()
    keep = np.isfinite(x) & np.isfinite(y) & (np.abs(x) < limit) & (np.abs(y) < limit)
    return np.stack([x[keep], y[keep]], axis=1)


def start_ros(cfg, latest, gate):
    """The ROS side, in its own thread. Returns (node, publish function or None)."""
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy
    from std_msgs.msg import String
    from sensor_msgs.msg import CompressedImage, PointCloud2, Range
    from nav_msgs.msg import Odometry
    from geometry_msgs.msg import Twist

    rclpy.init(args=None)
    node = Node("tatweerxr_bridge")
    newest = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE, history=HistoryPolicy.KEEP_LAST)
    read = cfg["read"]

    def count(name):
        latest.counts[name] = latest.counts.get(name, 0) + 1

    def on_status(msg):
        try:
            data = json.loads(msg.data)
        except ValueError:
            return
        with latest.lock:
            latest.status, latest.status_rx = {k: data.get(k) for k in STATUS_KEYS if k in data}, time.time(); count("status")
    node.create_subscription(String, read["safety_status"], on_status, newest)

    def on_cloud(name):
        def cb(msg):
            if msg.header.frame_id not in cfg["zone"]["cloud_frames"]:
                return                         # a cloud in another frame is not used: its sectors go 'unknown'
            xy = cloud_xy(msg)
            with latest.lock:
                latest.clouds[name] = (xy, time.time(), msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9); count(name)
        return cb
    for name, topic in read["obstacle_clouds"].items():
        node.create_subscription(PointCloud2, topic, on_cloud(name), newest)

    def on_range(side):
        def cb(msg):
            with latest.lock:
                latest.ranges[side] = (float(msg.range), time.time()); count("uss_" + side)
        return cb
    for side, topic in (read.get("ultrasonics") or {}).items():
        node.create_subscription(Range, topic, on_range(side), newest)

    def on_odom(msg):
        with latest.lock:
            latest.odom = (msg.twist.twist.linear.x, msg.twist.twist.angular.z, time.time()); count("odom")
    if read.get("odometry"):
        node.create_subscription(Odometry, read["odometry"], on_odom, newest)

    def on_image(name):
        def cb(msg):
            stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            with latest.lock:
                seq = latest.frames[name][3] + 1 if name in latest.frames else 1
                latest.frames[name] = (bytes(msg.data), stamp, time.time(), seq); count(name)
        return cb
    for name, topic in read["cameras"].items():
        node.create_subscription(CompressedImage, topic, on_image(name), newest)

    publish = None
    if gate.enabled_in_config:
        pub = node.create_publisher(Twist, cfg["drive"]["topic"], QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE))

        def publish(vx, wz):
            m = Twist(); m.linear.x = float(vx); m.angular.z = float(wz); pub.publish(m)
        log.warning("DRIVE IS ENABLED IN THE CONFIGURATION: one publisher on %s (gated)", cfg["drive"]["topic"])
    else:
        log.info("read-only: this node has no publishers")
    threading.Thread(target=lambda: rclpy.spin(node), daemon=True, name="ros").start()
    return node, publish


def shrink(jpeg, width, quality):
    """Smaller JPEG for the link; the original bytes if OpenCV is missing, the frame is already small or anything fails."""
    if not width:
        return jpeg
    try:
        import cv2
        img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if img is None or img.shape[1] <= width:
            return jpeg
        img = cv2.resize(img, (width, int(round(img.shape[0] * width / img.shape[1]))), interpolation=cv2.INTER_AREA)
        ok, out = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
        return out.tobytes() if ok else jpeg
    except Exception:
        return jpeg


class Bridge:
    def __init__(self, cfg, token):
        self.cfg, self.token = cfg, token
        z = cfg["zone"]
        self.foot = Footprint(z["half_length"], z["half_width"], z["margin"])
        d = cfg["drive"]
        self.gate = DriveGate(enabled=d["enabled"], max_vx=d["max_vx"], max_wz=d["max_wz"], deadman=d["deadman_s"], late=d["late_s"], status_max_age=d["status_max_age_s"])
        self.latest = Latest()
        self.clients = {}           # websocket -> {"id", "queue", "sent": {camera: seq}}
        self.zone = None
        self.was = {}               # sector -> "clear" | "occupied" | "unknown"
        self.events = []
        self.event_id = 0
        self.publish = None

    # ---------------- zone
    def sources(self):
        z = self.cfg["zone"]
        with self.latest.lock:
            clouds, ranges = dict(self.latest.clouds), dict(self.latest.ranges)
        src = {}
        for name, covers in z["cloud_covers"].items():
            xy, rx, _ = clouds.get(name, (None, None, None))
            src[name] = {"xy": xy, "rx": rx, "covers": tuple(covers)}
        u = z.get("ultrasonics") or {}
        if u.get("use"):
            for side in ("left", "right"):
                rng, rx = ranges.get(side, (None, None))
                src["uss_" + side] = range_source(self.foot, side, rng, u["mount_y"], u["min_range"], u["max_range"], rx)
        return src

    def update_zone(self):
        now = time.time()
        z = self.cfg["zone"]
        self.zone = zone_report(self.foot, self.sources(), now, max_age=z["max_age_s"], min_points=z["min_points"])
        for s in SECTORS:
            state = "unknown" if s in self.zone["unknown"] else "occupied" if s in self.zone["occupied"] else "clear"
            if self.was.get(s) not in (None, state):
                self.event_id += 1
                sec = self.zone["sectors"][s]
                with self.latest.lock:
                    st = dict(self.latest.status or {})
                ev = {"t": "zone_event", "id": self.event_id, "time": now, "sector": s, "from": self.was[s], "to": state,
                      "clearance_m": sec["clearance"], "sensor": sec["source"], "points_in_zone": sec["n"],
                      "robot_state": st.get("state"), "robot_stopped": st.get("stopped"), "advisory": not self.gate.armed}
                self.events = (self.events + [ev])[-50:]
                self.broadcast(json.dumps(ev))
            self.was[s] = state

    def robot_ok(self):
        with self.latest.lock:
            st, rx = self.latest.status, self.latest.status_rx
        return robot_drivable(st, None if rx is None else time.time() - rx, self.gate.status_max_age)

    # ---------------- network
    def broadcast(self, text):
        for c in self.clients.values():
            self.offer(c, text)

    @staticmethod
    def offer(client, item):
        q = client["queue"]
        if q.full():                     # a slow client loses old messages, never delays the others
            try: q.get_nowait()
            except asyncio.QueueEmpty: pass
        q.put_nowait(item)

    def process_request(self, connection, request):
        peer = connection.remote_address[0] if connection.remote_address else ""
        if peer.startswith("::ffff:"):
            peer = peer[7:]
        query = parse_qs(urlparse(request.path).query)
        given = (query.get("token") or [request.headers.get("X-Bridge-Token", "")])[0]
        if peer not in self.cfg["allow"]:
            log.warning("refused %s: address not allowed", peer)
            return connection.respond(http.HTTPStatus.FORBIDDEN, "address not allowed\n")
        if not hmac.compare_digest(given.encode(), self.token.encode()):
            log.warning("refused %s: wrong token", peer)
            return connection.respond(http.HTTPStatus.UNAUTHORIZED, "token required\n")
        return None

    async def handler(self, ws):
        peer = ws.remote_address[0] if ws.remote_address else "?"
        client = {"id": "%s#%d" % (peer, id(ws) % 10000), "queue": asyncio.Queue(maxsize=40), "sent": {}}
        self.clients[ws] = client
        log.info("client %s connected (%d online)", client["id"], len(self.clients))
        z = self.cfg["zone"]
        self.offer(client, json.dumps({"t": "hello", "bridge": "tatweerxr_bridge", "version": VERSION, "robot_time": time.time(), "you": client["id"],
                                       "footprint": {"half_length": self.foot.hl, "half_width": self.foot.hw}, "margin": self.foot.margin, "sectors": list(SECTORS),
                                       "cameras": list(self.cfg["read"]["cameras"].keys()), "ultrasonics": z.get("ultrasonics"),
                                       "write": {"drive": self.gate.enabled_in_config, "topic": self.cfg["drive"]["topic"] if self.gate.enabled_in_config else None},
                                       "limits": {"max_vx": self.gate.max_vx, "max_wz": self.gate.max_wz, "deadman_s": self.gate.deadman},
                                       "events": self.events[-10:]}))

        async def writer():
            while True:
                await ws.send(await client["queue"].get())
        task = asyncio.ensure_future(writer())
        try:
            async for raw in ws:
                if isinstance(raw, bytes) or len(raw) > 2000:
                    continue
                try:
                    m = json.loads(raw)
                except ValueError:
                    continue
                if m.get("t") == "ping":
                    self.offer(client, json.dumps({"t": "pong", "t0": m.get("t0"), "robot_time": time.time()}))
                elif m.get("t") == "drive":
                    self.on_drive(client, m)
        except Exception as e:                # a broken connection is an ordinary event
            log.info("client %s: %s", client["id"], type(e).__name__)
        finally:
            task.cancel()
            self.clients.pop(ws, None)
            self.gate.release(client["id"], "LINK_LOST")
            log.info("client %s left (%d online)", client["id"], len(self.clients))

    def on_drive(self, client, m):
        op, who = m.get("op"), client["id"]
        if op == "frame":
            result = self.gate.frame(who, m.get("seq"), m.get("ms"), m.get("vx", 0), m.get("wz", 0))
            if result != "OK":
                self.offer(client, json.dumps({"t": "drive", "op": "frame", "result": result}))
            return
        if op == "acquire":
            ok, why = self.gate.acquire(who)
        elif op == "enable":
            ok, why = self.gate.enable(who, self.robot_ok(), self.zone or {"unknown": list(SECTORS)})
        elif op == "release":
            self.gate.release(who, "RELEASED"); ok, why = True, "OK"
        else:
            ok, why = False, "UNKNOWN_OP"
        log.info("drive %s by %s -> %s", op, who, why)
        self.offer(client, json.dumps({"t": "drive", "op": op, "ok": ok, "result": why}))

    # ---------------- periodic work
    async def control_loop(self):
        """20 Hz: zone report and, only with drive enabled, the gated command."""
        while True:
            await asyncio.sleep(0.05)
            try:
                self.update_zone()
                out = self.gate.tick(self.robot_ok(), self.zone)
                if out is not None and self.publish is not None:
                    self.publish(*out)
            except Exception:
                log.exception("control loop")
                self.gate._stop("BRIDGE_ERROR")

    async def status_loop(self):
        period = 1.0 / self.cfg["status_hz"]
        while True:
            await asyncio.sleep(period)
            if not self.clients or self.zone is None:
                continue
            now = time.time()
            with self.latest.lock:
                st, st_rx, odom = self.latest.status, self.latest.status_rx, self.latest.odom
                ranges = {k: {"range": round(v[0], 3), "age": round(now - v[1], 3)} for k, v in self.latest.ranges.items()}
                cams = {k: {"stamp": v[1], "age": round(now - v[2], 3), "seq": v[3]} for k, v in self.latest.frames.items()}
                clouds = [v[0] for v in self.latest.clouds.values() if now - v[1] <= self.cfg["zone"]["max_age_s"]]
            pts = np.concatenate(clouds) if clouds else np.zeros((0, 2), np.float32)
            if len(pts) > self.cfg["max_points"]:
                pts = pts[np.linspace(0, len(pts) - 1, self.cfg["max_points"]).astype(int)]
            ok = self.robot_ok()
            self.broadcast(json.dumps({"t": "status", "now": now,
                                       "robot": dict(st or {}, age=None if st_rx is None else round(now - st_rx, 3)),
                                       "drivable": ok if ok is True else False, "not_drivable_reason": None if ok is True else ok,
                                       "odom": None if odom is None else {"vx": round(odom[0], 3), "wz": round(odom[1], 3), "age": round(now - odom[2], 3)},
                                       "ultrasonics": ranges, "cameras": cams, "zone": self.zone, "drive": self.gate.state(),
                                       "points_cm": np.round(pts * 100).astype(int).ravel().tolist()}))

    async def camera_loop(self, name, index):
        cam = self.cfg["cameras"]
        period, loop = 1.0 / cam["max_fps"], asyncio.get_event_loop()
        while True:
            await asyncio.sleep(period)
            if not self.clients:
                continue
            with self.latest.lock:
                frame = self.latest.frames.get(name)
            if frame is None:
                continue
            jpeg, stamp, rx, seq = frame
            want = [c for c in self.clients.values() if c["sent"].get(name) != seq]
            if not want:
                continue
            small = await loop.run_in_executor(None, shrink, jpeg, cam["width"], cam["quality"])
            packet = MAGIC + struct.pack("<BBHddI", 1, index, 0, stamp, rx, seq & 0xFFFFFFFF) + small
            for c in want:
                c["sent"][name] = seq
                self.offer(c, packet)

    async def run(self, host, port):
        from websockets.asyncio.server import serve
        _, self.publish = start_ros(self.cfg, self.latest, self.gate)
        tasks = [self.control_loop(), self.status_loop()] + [self.camera_loop(n, i) for i, n in enumerate(self.cfg["read"]["cameras"])]
        async with serve(self.handler, host, port, process_request=self.process_request, max_size=4096, ping_interval=5, ping_timeout=5):
            log.info("listening on %s:%d · allowed %d address(es) · drive %s", host, port, len(self.cfg["allow"]), "ENABLED" if self.gate.enabled_in_config else "disabled (read-only)")
            await asyncio.gather(*tasks)


def listen_address(value):
    """`tailscale` = this machine's Tailscale IPv4 address (never 0.0.0.0)."""
    if value != "tailscale":
        return value
    out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=5).stdout.split()
    if not out:
        raise SystemExit("no Tailscale address: refusing to listen on all interfaces")
    return out[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(Path(__file__).resolve().parent / "bridge.yaml"))
    ap.add_argument("--listen", help="override the listen address (tests)")
    ap.add_argument("--port", type=int)
    ap.add_argument("--selftest", action="store_true", help="check configuration, token, libraries and the port, then exit (no ROS, no network service)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    cfg = yaml.safe_load(open(args.config))
    token_file = Path(os.path.expanduser(cfg["token_file"]))
    token = token_file.read_text().strip() if token_file.exists() else ""
    if len(token) < 24:
        raise SystemExit("no token in %s (at least 24 characters): refusing to start" % token_file)
    host = args.listen or listen_address(cfg["listen"])
    if host in ("0.0.0.0", "::", ""):
        raise SystemExit("refusing to listen on all interfaces")
    if args.selftest:
        import socket
        import websockets
        port = args.port or cfg["port"]
        probe = socket.socket(); probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port)); free = True
        except OSError:
            free = False
        probe.close()
        y, x = np.mgrid[0:1080, 0:1920]
        test = np.stack([(x % 256), (y % 256), ((x + y) % 256)], axis=2).astype(np.uint8)
        try:
            import cv2
            ok, enc = cv2.imencode(".jpg", test)
            small = shrink(enc.tobytes(), cfg["cameras"]["width"], cfg["cameras"]["quality"])
            got = cv2.imdecode(np.frombuffer(small, np.uint8), cv2.IMREAD_COLOR).shape
            resize = "ok %dx%d, %d -> %d bytes" % (got[1], got[0], len(enc), len(small))
        except Exception as e:
            resize = "not available (%s): frames are sent as received" % type(e).__name__
        topics = [cfg["read"]["safety_status"], cfg["read"].get("odometry")] + list(cfg["read"]["cameras"].values()) + list(cfg["read"]["obstacle_clouds"].values()) + list((cfg["read"].get("ultrasonics") or {}).values())
        print("selftest · websockets %s · numpy %s" % (websockets.__version__, np.__version__))
        print("  listen %s:%d (%s)" % (host, port, "free" if free else "IN USE"))
        print("  allowed clients: %d · token: %d characters" % (len(cfg["allow"]), len(token)))
        print("  reads %d topics: %s" % (len([t for t in topics if t]), ", ".join(t for t in topics if t)))
        print("  writes: %s" % (cfg["drive"]["topic"] + " (GATED, ENABLED)" if cfg["drive"]["enabled"] else "nothing (drive.enabled is false)"))
        print("  camera resize: %s" % resize)
        raise SystemExit(0 if free and cfg["allow"] else 1)
    asyncio.run(Bridge(cfg, token).run(host, args.port or cfg["port"]))


if __name__ == "__main__":
    main()
