#!/usr/bin/env python3
"""TatweerXR bridge: a separate, small process on the robot's computer for the TatweerXR Real Robot Mode.

It lives in its own folder (~/tatweerxr_ws), listens on its own port and does not modify, restart or reconfigure
anything of the robot's existing software. It is one extra ROS node (/tatweerxr_bridge) that

  READS  (subscriptions, newest message only, best effort):  the topics listed under `read` in bridge.yaml
  WRITES nothing, unless enabled in bridge.yaml:
         drive.enabled     one publisher on the robot's existing remote-teleop input (/robot/control/teleop_cmd), behind the
                           drive gate in zone.py: one operator, neutral + enable, dead-man, stop zone 0.3 m front and rear /
                           0.3 m sides measured from the footprint, unknown area = stop, speed cap, latched holds
         commands.enabled  one publisher on /robot/posture/command (stand, sit, crawl, lock, unlock, lights: only the names
                           in commands.allow) and, if allowed, calls of the robot's own services: docking
                           (/dock/start|exit|stop) and teleop mode on/off (/robot/control/manual_takeover)
         It never touches e-stop, reset, autonomy, ownership, parameters or any other topic. The robot's own safety
         controller stays in front of everything it sends.

Clients (the TatweerXR workstation) connect by WebSocket:  ws://<robot tailnet address>:<port>/?token=<token>
Only addresses in `allow` are accepted, and only with the token.

Messages to clients
  text  {"t":"hello", ...}                       once: footprint, margin, cameras, what is writable
  text  {"t":"status", ...}                      5 Hz: robot safety state, source ages, zone report, obstacle points, drive gate
  text  {"t":"zone_event", ...}                  when a sector becomes occupied / clear / unknown
  bin   b"TXR1" + <BBHddI> + JPEG                camera picture: kind=1, camera index, flags (bit 1: evidence snapshot), header stamp, receive time, sequence
  bin   b"TXR1" + <BBHddI> + H.264 Annex B       camera video (clients that asked for it): kind=2, camera, flags (bit 0: key frame), stamp, receive time, frame number
  bin   b"TXR1" + <BBH> + int16 pairs            obstacle points near the robot, centimetres in the body frame: kind=3, 0, count (2 Hz)
  text  {"t":"log","entries":[...]}              the status log, when it changes
Messages from clients
  {"t":"ping","t0":...}                          -> {"t":"pong","t0":...,"robot_time":...}
  {"t":"ack","cam":i,"seq":n}                    a camera picture or video frame has arrived: paces the cameras to what the link really carries
  {"t":"video","codec":"h264"|"jpeg"}            how this client wants the cameras (default jpeg)
  {"t":"snapshot"}                               send the newest full picture of each camera once (evidence)
  {"t":"drive", "op":"acquire|enable|release|stop"}   acquire/release also serve commands; stop is open to every client
  {"t":"drive", "op":"frame","seq":n,"ms":client clock ms,"vx":-1..1,"wz":-1..1}
  {"t":"cmd", "name":"stand|sit|crawl|lock|unlock|front_light_on|...|dock|undock|dock_stop"}   lease holder only
"""
import argparse, asyncio, collections, hmac, http, json, logging, os, struct, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptz import PtzCamera  # noqa: E402
from zone import SERVICE_COMMANDS, SECTORS, CommandGate, DriveGate, Footprint, dock_phase, range_source, robot_drivable, zone_report  # noqa: E402
from video import CamEncoder, Ladder, Steady, allocate  # noqa: E402

log = logging.getLogger("tatweerxr_bridge")
VERSION = "0.2"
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
        self.vendor = None          # the vendor gateway's last answer: (result, reason_code, detail, rx time)
        self.dock, self.dock_rx = None, None    # the robot's own /dock/status (JSON) and when it arrived
        self.other_teleop = 0.0     # last time somebody else's non-zero command was seen on the teleop topic
        self.own_teleop = 0.0       # last time this bridge published there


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


def start_ros(cfg, latest, gate, commands, loop, report):
    """The ROS side, in its own thread. Returns (publish drive or None, send command or None)."""
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy
    from std_msgs.msg import String
    from sensor_msgs.msg import CompressedImage, PointCloud2, Range
    from nav_msgs.msg import Odometry
    from geometry_msgs.msg import Twist
    from std_srvs.srv import SetBool, Trigger

    try:                                  # leave SIGINT / SIGTERM to this process, so stop_bridge.sh ends it at once
        from rclpy.signals import SignalHandlerOptions
        rclpy.init(args=None, signal_handler_options=SignalHandlerOptions.NO)
    except ImportError:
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

    split = cfg["zone"].get("split_merged_cloud")

    def on_cloud(name):
        def cb(msg):
            if msg.header.frame_id not in cfg["zone"]["cloud_frames"]:
                return                         # a cloud in another frame is not used: its sectors go 'unknown'
            xy, now, stamp = cloud_xy(msg, limit=12.0), time.time(), msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            near = xy[(np.abs(xy[:, 0]) < 3.5) & (np.abs(xy[:, 1]) < 3.5)]
            with latest.lock:
                if not split:
                    latest.clouds[name] = (near, now, stamp); count(name)
                    return
                # One merged cloud from two LiDARs: each half is 'fresh' only while that half of the cloud has points at all,
                # so a LiDAR that has dropped out of the merge shows as 'not observed', not as a clear area.
                for part, half in ((split["front"], xy[:, 0] > split["min_x"]), (split["rear"], xy[:, 0] < -split["min_x"])):
                    if half.any():
                        latest.clouds[part] = (near[near[:, 0] > 0] if part == split["front"] else near[near[:, 0] <= 0], now, stamp); count(part)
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

    if read.get("vendor_result"):
        try:                                   # the vendor message package: present on the robot, not on a test machine
            from robot_gateway_interfaces.msg import CommandResult

            def on_vendor(msg):
                with latest.lock:
                    latest.vendor = (int(msg.result), str(msg.reason_code)[:60], str(msg.detail)[:80], time.time()); count("vendor")
            node.create_subscription(CommandResult, read["vendor_result"], on_vendor, newest)
        except ImportError:
            log.info("vendor result topic not readable here (no robot_gateway_interfaces)")

    DOCK_KEYS = ("connected", "arc_state", "docking", "charging", "undocking", "vendor_has_motion", "vendor_driving", "failure",
                 "battery_percent", "can_start", "start_block_reason", "can_exit", "exit_block_reason", "last_command", "last_error")

    def on_dock(msg):
        try:
            data = json.loads(msg.data)
        except ValueError:
            return
        with latest.lock:
            latest.dock, latest.dock_rx = {k: data.get(k) for k in DOCK_KEYS if k in data}, time.time(); count("dock")
    if read.get("dock_status"):
        node.create_subscription(String, read["dock_status"], on_dock, newest)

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
            m = Twist(); m.linear.x = float(vx); m.angular.z = float(wz)
            latest.own_teleop = time.time(); pub.publish(m)

        def on_teleop(msg):            # is anybody else (the robot's own console) driving on the same input?
            if abs(msg.linear.x) + abs(msg.linear.y) + abs(msg.angular.z) > 0.01 and time.time() - latest.own_teleop > 0.3:
                latest.other_teleop = time.time()
        node.create_subscription(Twist, cfg["drive"]["topic"], on_teleop, QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT))
        log.warning("DRIVE IS ENABLED IN THE CONFIGURATION: one publisher on %s (gated)", cfg["drive"]["topic"])
    send = None
    if commands.enabled:
        c = cfg["commands"]
        posture = node.create_publisher(String, c["posture_topic"], 10)
        docks = {name: (node.create_client(SetBool if "data" in spec else Trigger, spec["service"]), spec)
                 for name, spec in c["services"].items() if name in commands.allow and name in SERVICE_COMMANDS}

        def send(name, kind):
            """Publishes a posture command, or calls one of the robot's services and reports its answer when it comes."""
            if kind == "posture":
                posture.publish(String(data=name)); return "SENT"
            client, spec = docks.get(name, (None, None))
            if client is None or not client.service_is_ready():
                return "ROBOT_SERVICE_NOT_AVAILABLE"
            request = SetBool.Request(data=bool(spec["data"])) if "data" in spec else Trigger.Request()
            future = client.call_async(request)
            future.add_done_callback(lambda f: loop.call_soon_threadsafe(
                report, name, bool(f.result().success) if f.exception() is None else False,
                (f.result().message if f.exception() is None else str(f.exception()))[:200]))
            return "CALLED"
        log.warning("COMMANDS ARE ENABLED IN THE CONFIGURATION: %s on %s%s", ", ".join(n for n in commands.allow if n not in SERVICE_COMMANDS), c["posture_topic"],
                    " · robot services: " + ", ".join(docks) if docks else "")
    if publish is None and send is None:
        log.info("read-only: this node has no publishers")
    threading.Thread(target=lambda: rclpy.spin(node), daemon=True, name="ros").start()
    return publish, send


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
        self.foot = Footprint(z["half_length"], z["half_width"], z["margin_front_rear"], z["margin_side"])
        d, c = cfg["drive"], cfg["commands"]
        self.gate = DriveGate(enabled=d["enabled"], max_vx=d["max_vx"], max_wz=d["max_wz"], deadman=d["deadman_s"], late=d["late_s"], status_max_age=d["status_max_age_s"],
                              commands=c["enabled"])
        self.commands = CommandGate(c["enabled"], c["allow"], c["min_interval_s"])
        self.send_command = None
        self.last_command = None
        self.busy, self.slow = 0.0, False      # camera frames waiting behind a slow link
        self.ptz = PtzCamera(cfg.get("ptz") or {}, lambda: any(c["codec"] != "off" for c in self.clients.values()), self.ptz_picture)
        self.cams = list(cfg["read"]["cameras"]) + (["ptz"] if self.ptz.use else [])
        v = cfg.get("video") or {}
        self.ladder = v.get("ladder") or {}
        self.quality = {i: Ladder(len(self.steps(i)), int(v.get("start_level", 1))) for i in range(len(self.cams))}
        self.steady = {i: Steady(self.quality[i].level) for i in range(len(self.cams))}
        self.seen_was, self.quick_until, self.key_at = None, 0.0, {}
        self.window = int(v.get("window_frames", 8))
        self.enc = {}                           # camera index -> CamEncoder, while some client wants video
        self.drops = {i: collections.deque() for i in range(len(self.cams))}
        self.fed_seq = {}
        self.log_sent, self.snap_at = None, 0.0
        self.fed_at = {}
        self.journal = []                       # recent operator-facing events: the status log on every display
        self.gate_was = None
        self.vendor_was = None
        self.sent_at = 0.0
        self.latest = Latest()
        self.clients = {}           # websocket -> {"id", "queue", "sent": {camera: seq}}
        self.zone = None
        self.was = {}               # sector -> "clear" | "occupied" | "unknown"
        self.clear_since = {}       # sector -> since when it has looked clear, before that is reported
        self.dock_was = None        # the dock phase last reported (zone paused while set)
        self.events = []
        self.event_id = 0
        self.publish = None

    def note(self, kind, text):
        """One line of the status log (also in the bridge's own log file)."""
        self.journal = (self.journal + [{"time": time.time(), "kind": kind, "text": text}])[-30:]
        log.info("%s: %s", kind, text)

    # ---------------- zone
    def sources(self):
        z = self.cfg["zone"]
        with self.latest.lock:
            clouds, ranges = dict(self.latest.clouds), dict(self.latest.ranges)
        src = {}
        for name, covers in z["cloud_covers"].items():
            xy, rx, _ = clouds.get(name, (None, None, None))
            src[name] = {"xy": xy, "rx": rx, "covers": tuple(covers), "evidence": tuple((z.get("cloud_evidence") or {}).get(name, ()))}
        u = z.get("ultrasonics") or {}
        if u.get("use"):
            for side in ("left", "right"):
                rng, rx = ranges.get(side, (None, None))
                src["uss_" + side] = range_source(self.foot, side, rng, u["mount_y"], u["min_range"], u["max_range"], rx, covers=bool(u.get("side_sensor", True)))
        return src

    def update_zone(self):
        now = time.time()
        z = self.cfg["zone"]
        self.zone = zone_report(self.foot, self.sources(), now, max_age=z["max_age_s"], min_points=z["min_points"])
        phase = self.dock_phase()
        self.zone["paused"] = phase                 # the owner's dock exception: the pile belongs in the zone now
        if phase != self.dock_was:
            if phase:
                self.note("dock", {"docking": "robot docking itself · stop zone paused", "undocking": "robot undocking itself · stop zone paused",
                                   "charging": "on the charging pile · stop zone paused", "on_dock": "standing on the dock · stop zone paused"}[phase])
            elif self.dock_was:
                with self.latest.lock:
                    err = (self.latest.dock or {}).get("last_error") or ""
                self.note("dock", "off the dock · stop zone active again" + (" · last dock result " + err.replace("_", " ").lower() if err else ""))
            self.dock_was = phase
        if phase:
            self.was = {}                           # no zone alarms while paused; afterwards each sector reports afresh
            return
        for s in SECTORS:
            state = "unknown" if s in self.zone["unknown"] else "occupied" if s in self.zone["occupied"] else "clear"
            if state == "clear" and self.was.get(s) not in (None, "clear"):
                if now - self.clear_since.setdefault(s, now) < 1.0:
                    continue
            else:
                self.clear_since.pop(s, None)
            if self.was.get(s) not in (None, state):
                self.clear_since.pop(s, None); self.event_id += 1
                sec = self.zone["sectors"][s]
                with self.latest.lock:
                    st = dict(self.latest.status or {})
                ev = {"t": "zone_event", "id": self.event_id, "time": now, "sector": s, "from": self.was[s], "to": state,
                      "clearance_m": sec["clearance"], "sensor": sec["source"], "points_in_zone": sec["n"],
                      "robot_state": st.get("state"), "robot_stopped": st.get("stopped"), "advisory": not self.gate.armed}
                self.events = (self.events + [ev])[-50:]
                self.broadcast(json.dumps(ev))
                if state != "clear" or self.was[s] == "occupied":
                    self.note("zone", "%s %s%s" % (s.replace("_", " "), {"occupied": "obstacle in the zone", "unknown": "not observed", "clear": "clear again"}[state],
                                                   " %.2f m" % sec["clearance"] if sec["clearance"] is not None and state == "occupied" else ""))
            self.was[s] = state

    def dock_phase(self):
        with self.latest.lock:
            dock, rx = self.latest.dock, self.latest.dock_rx
        return dock_phase(dock, None if rx is None else time.time() - rx)

    def robot_ok(self):
        with self.latest.lock:
            st, rx = self.latest.status, self.latest.status_rx
        phase = self.dock_phase()
        if phase:                                   # the robot's own docking drives (or the robot is on the pile): no stick
            return "DOCK_" + phase.upper()
        return robot_drivable(st, None if rx is None else time.time() - rx, self.gate.status_max_age)

    # ---------------- network
    def broadcast(self, text):
        for c in self.clients.values():
            self.offer(c, text)

    @staticmethod
    def offer(client, item):
        """Text (status, events, replies) is queued, oldest dropped first. A camera frame only replaces the unsent frame
        of the same camera: on a slow link the operator gets fewer, current pictures, never a backlog of old ones."""
        if isinstance(item, (bytes, bytearray)):
            client["frames"][item[5]] = item
        else:
            q = client["queue"]
            if q.full():
                try: q.get_nowait()
                except asyncio.QueueEmpty: pass
            q.put_nowait(item)
        client["wake"].set()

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
        client = {"id": "%s#%d" % (peer, id(ws) % 10000), "queue": asyncio.Queue(maxsize=20), "frames": {}, "wake": asyncio.Event(), "sent": {},
                  "flight": {}, "trip": None,      # camera index -> (seq, time sent) of the picture not yet acknowledged; smoothed picture trip time
                  "codec": "jpeg", "video": collections.deque(), "v": {}}   # video frames waiting (in order), per camera: key-frame need and frames in flight
        try:                                        # a small send buffer: what is not on its way yet stays here, where it can be replaced
            import socket
            sock = ws.transport.get_extra_info("socket")
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 32768); sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass
        self.clients[ws] = client
        log.info("client %s connected (%d online)", client["id"], len(self.clients))
        z = self.cfg["zone"]
        self.offer(client, json.dumps({"t": "hello", "bridge": "tatweerxr_bridge", "version": VERSION, "robot_time": time.time(), "you": client["id"],
                                       "footprint": {"half_length": self.foot.hl, "half_width": self.foot.hw}, "margin": self.foot.mx, "margin_side": self.foot.my, "sectors": list(SECTORS),
                                       "cameras": self.cams, "ultrasonics": z.get("ultrasonics"),
                                       "write": {"drive": self.gate.enabled_in_config, "topic": self.cfg["drive"]["topic"] if self.gate.enabled_in_config else None,
                                                 "commands": list(self.commands.allow) if self.commands.enabled else []},
                                       "limits": {"max_vx": self.gate.max_vx, "max_wz": self.gate.max_wz, "deadman_s": self.gate.deadman},
                                       "video": ["jpeg", "h264", "off"], "camera_models": self.cfg.get("camera_models"),
                                       "events": self.events[-10:]}))

        async def writer():
            turn = 0
            while True:
                await client["wake"].wait(); client["wake"].clear()
                while True:
                    while not client["queue"].empty():              # status and replies always go before pictures
                        await ws.send(client["queue"].get_nowait())
                    if client["video"]:                             # video frames: every one, in order (they depend on each other)
                        await ws.send(client["video"].popleft()); continue
                    if not client["frames"]:
                        break
                    cams = sorted(client["frames"]); turn += 1
                    cam = cams[turn % len(cams)]; packet = client["frames"].pop(cam)
                    client["flight"][cam] = (struct.unpack_from("<I", packet, 24)[0], time.time())
                    await ws.send(packet)                             # one picture, cameras in turn
        task = asyncio.ensure_future(writer())
        try:
            async for raw in ws:
                if isinstance(raw, bytes) or len(raw) > 2000:
                    continue
                try:
                    m = json.loads(raw)
                except ValueError:
                    continue
                if m.get("t") == "video":
                    client["codec"] = m.get("codec") if m.get("codec") in ("h264", "off") else "jpeg"; client["v"] = {}; client["video"].clear(); client["frames"].clear()
                    log.info("client %s: cameras as %s", client["id"], client["codec"])
                elif m.get("t") == "budget":
                    k, see = m.get("kbps"), m.get("see")          # what the link to the screen carries, and which cameras it shows
                    if isinstance(k, (int, float)) and not isinstance(k, bool) and 0 < k < 1e6 and isinstance(see, list) and len(see) <= 8 and all(type(i) is int for i in see):
                        client["budget"] = (float(k), tuple(see), time.time())
                        if tuple(see) != self.seen_was: self.seen_was, self.quick_until = tuple(see), time.time() + 1.5; self.manage_video()
                elif m.get("t") == "key":                             # this screen needs a whole picture to go on from: start the camera's video afresh
                    i = m.get("cam"); now = time.time()
                    if type(i) is int and i in self.enc and now - self.key_at.get(i, 0) > 0.8:
                        self.key_at[i] = now; self.retire(self.enc.pop(i)); self.manage_video()
                elif m.get("t") == "snapshot":
                    self.snapshot(client)
                elif m.get("t") == "ack" and m.get("kind") == 2:
                    st = client["v"].get(m.get("cam"))
                    if st:
                        while st["flight"] and st["flight"][0][0] <= (m.get("seq") or -1):
                            k, t0 = st["flight"].popleft()
                            if k == m.get("seq"):
                                trip = time.time() - t0; client["trip"] = trip if client["trip"] is None else 0.8 * client["trip"] + 0.2 * trip
                elif m.get("t") == "ack":
                    cam, sent = m.get("cam"), client["flight"].get(m.get("cam"))
                    if sent and sent[0] == m.get("seq"):
                        trip = time.time() - sent[1]
                        client["trip"] = trip if client["trip"] is None else 0.7 * client["trip"] + 0.3 * trip
                        del client["flight"][cam]
                elif m.get("t") == "ping":
                    self.offer(client, json.dumps({"t": "pong", "t0": m.get("t0"), "robot_time": time.time()}))
                elif m.get("t") == "drive":
                    self.on_drive(client, m)
                elif m.get("t") == "ptz":
                    self.on_ptz(client, m)
                elif m.get("t") == "cmd":
                    self.on_command(client, str(m.get("name", ""))[:32])
        except Exception as e:                # a broken connection is an ordinary event
            log.info("client %s: %s", client["id"], type(e).__name__)
        finally:
            task.cancel()
            self.clients.pop(ws, None)
            self.gate.release(client["id"], "LINK_LOST")
            log.info("client %s left (%d online)", client["id"], len(self.clients))
            self.manage_video()

    def on_drive(self, client, m):
        op, who = m.get("op"), client["id"]
        if op == "frame":
            result = self.gate.frame(who, m.get("seq"), m.get("ms"), m.get("vx", 0), m.get("wz", 0))
            if result != "OK":
                self.offer(client, json.dumps({"t": "drive", "op": "frame", "result": result}))
            return
        if op == "acquire":
            ok, why = self.gate.acquire(who)
        elif op == "stop":
            self.gate.stop("OPERATOR_STOP"); ok, why = True, "OK"
        elif op == "enable":
            ok, why = self.gate.enable(who, self.robot_ok(), self.zone or {"unknown": list(SECTORS)},
                                       other_source_active=time.time() - self.latest.other_teleop < 1.0)
        elif op == "release":
            self.gate.release(who, "RELEASED"); ok, why = True, "OK"
        else:
            ok, why = False, "UNKNOWN_OP"
        self.note("drive", "%s: %s" % (op, "ok" if ok else why.replace("_", " ").lower()))
        self.offer(client, json.dumps({"t": "drive", "op": op, "ok": ok, "result": why}))

    # ---------------- camera video
    def snapshot(self, client):
        """The newest picture of each camera, once, scaled down (evidence; not for display). At most one set every 10 s:
        three pictures at once are a burst the robot's Wi-Fi feels."""
        if time.time() - self.snap_at < 10.0:
            return
        self.snap_at = time.time()
        with self.latest.lock:
            frames = dict(self.latest.frames)
        for index, name in sorted(enumerate(self.cams), key=lambda p: p[0] < 2):      # the inspection camera first: a bundle closes with front and rear
            if name in frames:
                jpeg, stamp, rx, seq = frames[name]
                self.offer_text(client, MAGIC + struct.pack("<BBHddI", 1, index, 2, stamp, rx, seq & 0xFFFFFFFF) + shrink(jpeg, 1280, 65))

    @staticmethod
    def offer_text(client, item):
        """Queued like text (not replaceable), for one-off binary messages."""
        q = client["queue"]
        if not q.full():
            q.put_nowait(item); client["wake"].set()

    def video_unit(self, index, key, data, stamp, rx, number, codec):
        """From an encoder thread: hand the frame to the event loop."""
        self.loop.call_soon_threadsafe(self.deliver_video, index, key, data, stamp, rx, number, codec)

    def deliver_video(self, index, key, data, stamp, rx, number, codec):
        packet = MAGIC + struct.pack("<BBHddI", 2, index, 1 if key else 0, stamp, rx, number & 0xFFFFFFFF) + data
        now = time.time()
        for c in self.clients.values():
            if c["codec"] != "h264":
                continue
            st = c["v"].setdefault(index, {"need_key": True, "flight": collections.deque(), "codec": None})
            while st["flight"] and now - st["flight"][0][1] > 3.0:     # unacknowledged for 3 s: lost
                st["flight"].clear(); st["need_key"] = True
            if st["need_key"] and not key:
                continue
            if len(st["flight"]) >= self.window:                          # the link is behind: skip to the next key frame
                st["need_key"] = True; self.drops[index].append(now); continue
            st["need_key"] = False; st["flight"].append((number, now))
            c["video"].append(packet); c["wake"].set()

    def steps(self, index):
        return self.ladder.get(self.cams[index]) or [[640, 360, 10, 150]]

    def retire(self, enc):
        """Stops an encoder without holding up the control loop (waiting for ffmpeg to end can take a moment)."""
        asyncio.get_event_loop().run_in_executor(None, enc.stop)

    def manage_video(self):
        """Encoders run while some client wants video. Quality follows the link (Ladder, video.py)."""
        wanted = any(c["codec"] == "h264" for c in self.clients.values())
        now = time.time()
        given = [c["budget"] for c in self.clients.values() if c["codec"] == "h264" and c.get("budget") and now - c["budget"][2] < 5.0]
        shared = None
        if given:                                   # the screen's own link is known: one decision for all cameras together
            kbps, see, _ = max(given, key=lambda b: b[2]); kbps *= 0.7 if sum(now - t < 6.0 for d in self.drops.values() for t in d) >= 6 else 1.0      # one pause is the screen's link, already counted there; many are this one
            ladders = [self.steps(i) for i in range(len(self.cams))]; shared = (allocate(ladders, kbps, see), allocate(ladders, kbps * 0.8, see))
        for index in range(len(self.cams)):
            enc = self.enc.get(index)
            if not wanted:
                if enc:
                    self.retire(enc); del self.enc[index]
                continue
            d = self.drops[index]
            while d and now - d[0] > 6.0:
                d.popleft()
            trips = [c["trip"] for c in self.clients.values() if c["codec"] == "h264" and c["trip"] is not None]
            if shared:
                change = self.steady[index].update(now, shared[0][index], shared[1][index], quick=now < self.quick_until); self.quality[index].level = self.steady[index].level
            else:
                change = self.quality[index].update(now, bool(d), max(trips) if trips else None); self.steady[index].level = self.quality[index].level
            w, h, fps, kbps = self.steps(index)[self.quality[index].level]
            if change:
                d.clear()
                self.note("video", "%s camera %s: %dx%d, %d fps" % (self.cams[index], "lower" if change > 0 else "higher", w, h, fps))
            if enc is None or change or enc.proc is None or enc.proc.poll() is not None:
                if enc:
                    self.retire(enc)
                enc = self.enc[index] = CamEncoder(index, w, h, fps, kbps, self.video_unit); enc.start()
                for c in self.clients.values():
                    if index in c["v"]:
                        c["v"][index]["need_key"] = True; c["v"][index]["flight"].clear()

    def on_command(self, client, name):
        with self.latest.lock:
            st, rx = self.latest.status, self.latest.status_rx
        ok, kind = self.commands.request(client["id"], self.gate.driver, name, st, None if rx is None else time.time() - rx)
        result = kind
        if ok:
            if self.gate.armed:
                self.gate.stop("COMMAND:" + name)                 # a posture or dock command always stops driving first
            result = self.send_command(name, kind) if self.send_command else "NO_COMMAND_PATH"
            ok = result in ("SENT", "CALLED")
        self.note("command", "%s: %s" % (name.replace("_", " "), result.replace("_", " ").lower()))
        self.last_command = {"name": name, "ok": ok, "result": result, "time": time.time(), "by": client["id"]}
        self.broadcast(json.dumps(dict(self.last_command, t="cmd")))

    # ---------------- inspection camera (PTZ)
    def ptz_picture(self, jpeg, stamp):
        with self.latest.lock:
            old = self.latest.frames.get("ptz")
            self.latest.frames["ptz"] = (jpeg, stamp, time.time(), old[3] + 1 if old else 1)

    def on_ptz(self, client, m):
        """Only the operator who holds the control lease; moving needs ptz.control in the configuration as well."""
        if client["id"] != self.gate.driver:
            return
        if m.get("op") == "source":
            self.ptz.set_source(str(m.get("source")))
        elif m.get("op") == "goto":
            self.ptz.goto(m.get("pan"), m.get("tilt"), m.get("zoom"))

    def command_answer(self, name, success, message):
        """The robot's answer to a dock service call."""
        self.note("robot", "%s: %s %s" % (name.replace("_", " "), "done" if success else "refused", message or ""))
        self.last_command = {"name": name, "ok": success, "result": "ROBOT: " + (message or ("ok" if success else "refused")), "time": time.time(), "by": "robot"}
        self.broadcast(json.dumps(dict(self.last_command, t="cmd")))

    # ---------------- periodic work
    async def video_loop(self):
        while True:
            await asyncio.sleep(1.0)
            try:
                self.manage_video()
            except Exception:
                log.exception("video")

    async def control_loop(self):
        """20 Hz: zone report and, only with drive enabled, the gated command."""
        while True:
            await asyncio.sleep(0.05)
            try:
                self.update_zone()
                out = self.gate.tick(self.robot_ok(), self.zone)
                if out is not None and self.publish is not None:
                    self.publish(*out)
                now = time.time()
                state = "armed" if self.gate.armed else self.gate.hold
                if state != self.gate_was:
                    if self.gate_was is not None:
                        self.note("drive", "enabled" if state == "armed" else "held: " + state.replace("_", " ").lower())
                    self.gate_was = state
                if self.gate.armed and out and now - self.sent_at > 2.0:          # while driving: what goes to the robot, every 2 s
                    self.sent_at = now
                    log.info("driving: sent %.2f m/s, %.2f rad/s · stick %s · late %d %%", out[0], out[1], self.gate.state()["stick"], self.gate.state()["late_pct"])
                v = self.latest.vendor
                if v and (v[0], v[1]) != self.vendor_was:
                    self.vendor_was = (v[0], v[1])
                    self.note("robot", "gateway: %s%s" % (v[1].replace("_", " ").lower() or ("ok" if v[0] == 0 else "result %d" % v[0]), (" · " + v[2]) if v[2] else ""))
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
                # JSON has no infinity: "no_echo" = nothing within range, "too_close" = under the sensor's minimum
                ranges = {k: {"range": round(v[0], 3) if np.isfinite(v[0]) else None, "age": round(now - v[1], 3),
                              "reading": "ok" if np.isfinite(v[0]) else "no_echo" if v[0] > 0 else "too_close" if v[0] < 0 else "invalid"}
                          for k, v in self.latest.ranges.items()}
                cams = {k: {"stamp": v[1], "age": round(now - v[2], 3), "seq": v[3]} for k, v in self.latest.frames.items()}
                clouds = [v[0] for v in self.latest.clouds.values() if now - v[1] <= self.cfg["zone"]["max_age_s"]]
            ok = self.robot_ok()
            self.broadcast(json.dumps({"t": "status", "now": now,
                                       "robot": dict(st or {}, age=None if st_rx is None else round(now - st_rx, 3)),
                                       "drivable": ok if ok is True else False, "not_drivable_reason": None if ok is True else ok,
                                       "odom": None if odom is None else {"vx": round(odom[0], 3), "wz": round(odom[1], 3), "age": round(now - odom[2], 3)},
                                       "ultrasonics": ranges, "cameras": cams, "zone": self.zone, "drive": self.gate.state(), "last_command": self.last_command,
                                       "other_teleop_active": now - self.latest.other_teleop < 1.0, "slow_link": self.slow,
                                       "ptz": self.ptz.state(),
                                       "dock": None if not self.latest.dock else dict(self.latest.dock, phase=self.dock_phase(), age=round(now - self.latest.dock_rx, 2)),
                                       "vendor": None if not self.latest.vendor else {"result": self.latest.vendor[0], "reason": self.latest.vendor[1], "age": round(now - self.latest.vendor[3], 2)},
                                       "frame_trip_s": max([c["trip"] for c in self.clients.values() if c["trip"] is not None] or [None], key=lambda v: v or 0),
                                       }))
            # obstacle points twice a second, as a small binary message; the status log only when it has changed
            self.status_n = getattr(self, "status_n", 0) + 1
            if self.status_n % max(1, round(self.cfg["status_hz"] / 2)) == 0:
                pts = np.concatenate(clouds) if clouds else np.zeros((0, 2), np.float32)
                pts = pts[(np.abs(pts[:, 0]) < 2.6) & (np.abs(pts[:, 1]) < 2.6)]
                if len(pts) > self.cfg["max_points"]:
                    pts = pts[np.linspace(0, len(pts) - 1, self.cfg["max_points"]).astype(int)]
                cm = np.clip(np.round(pts * 100), -32000, 32000).astype("<i2")
                packet = MAGIC + struct.pack("<BBH", 3, 0, len(cm)) + cm.tobytes()
                for c in self.clients.values():
                    if c["codec"] != "off":
                        self.offer_text(c, packet)
            last = self.journal[-1]["time"] if self.journal else None
            if last != self.log_sent:
                self.log_sent = last; self.broadcast(json.dumps({"t": "log", "entries": self.journal[-12:]}))

    async def camera_loop(self, name, index):
        cam = self.cfg["cameras"]
        period, loop, jpeg_at = 1.0 / 60, asyncio.get_event_loop(), 0.0      # look often: a coarse step loses pictures and adds delay
        while True:
            await asyncio.sleep(period)
            if not self.clients:
                continue
            with self.latest.lock:
                frame = self.latest.frames.get(name)
            if frame is None:
                continue
            jpeg, stamp, rx, seq = frame
            now = time.time()
            for c in self.clients.values():                               # an acknowledgement that never came frees the camera after 4 s
                if index in c["flight"] and now - c["flight"][index][1] > 4.0:
                    del c["flight"][index]; c["trip"] = max(c["trip"] or 0, 4.0)
            enc = self.enc.get(index)
            if enc and self.fed_seq.get(index) != seq and now - self.fed_at.get(index, 0) >= 1.0 / enc.fps - 0.01:
                self.fed_seq[index] = seq; self.fed_at[index] = now
                loop.run_in_executor(None, enc.feed, jpeg, stamp, rx)
            fresh = [c for c in self.clients.values() if c["codec"] == "jpeg" and c["sent"].get(name) != seq]
            want = [c for c in fresh if index not in c["frames"] and index not in c["flight"]]     # the previous picture has arrived
            if not want or now - jpeg_at < 1.0 / cam["max_fps"]:
                continue
            jpeg_at = now
            # picture size follows how long a picture takes to arrive: a slow link gets small pictures often, not big ones late
            trip = max((c["trip"] or 0.0) for c in want)
            step = 2 if trip > 0.9 else 1 if trip > 0.35 else 0
            self.slow = step > 0
            width, quality = ((cam["width"], cam["quality"]), (cam["slow_width"], cam["slow_quality"]), (cam["tiny_width"], cam["tiny_quality"]))[step]
            small = await loop.run_in_executor(None, shrink, jpeg, width, quality)
            packet = MAGIC + struct.pack("<BBHddI", 1, index, 0, stamp, rx, seq & 0xFFFFFFFF) + small
            for c in want:
                c["sent"][name] = seq
                self.offer(c, packet)

    async def run(self, host, port):
        from websockets.asyncio.server import serve
        self.publish, self.send_command = start_ros(self.cfg, self.latest, self.gate, self.commands, asyncio.get_event_loop(), self.command_answer)
        self.loop = asyncio.get_event_loop()
        self.ptz.start()
        tasks = [self.control_loop(), self.status_loop(), self.video_loop()] + [self.camera_loop(n, i) for i, n in enumerate(self.cams)]
        async with serve(self.handler, host, port, process_request=self.process_request, max_size=4096, ping_interval=2, ping_timeout=6):
            log.info("listening on %s:%d · allowed %d address(es) · drive %s · commands %s", host, port, len(self.cfg["allow"]),
                     "ENABLED (max %.2f m/s)" % self.gate.max_vx if self.gate.enabled_in_config else "off", "ENABLED" if self.commands.enabled else "off")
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
        writes = ([cfg["drive"]["topic"] + " (gated drive, max %.2f m/s)" % cfg["drive"]["max_vx"]] if cfg["drive"]["enabled"] else []) + \
                 ([cfg["commands"]["posture_topic"] + " (" + ", ".join(n for n in cfg["commands"]["allow"] if n not in SERVICE_COMMANDS) + ")"] if cfg["commands"]["enabled"] else []) + \
                 (["robot services: " + ", ".join(n for n in cfg["commands"]["allow"] if n in SERVICE_COMMANDS)] if cfg["commands"]["enabled"] and any(n in SERVICE_COMMANDS for n in cfg["commands"]["allow"]) else [])
        print("  writes: %s" % ("; ".join(writes) if writes else "nothing (drive and commands are off)"))
        print("  stop zone: %.2f m front and rear, %.2f m sides, from a %.2f x %.2f m footprint" % (cfg["zone"]["margin_front_rear"], cfg["zone"]["margin_side"], 2 * cfg["zone"]["half_length"], 2 * cfg["zone"]["half_width"]))
        print("  camera resize: %s" % resize)
        raise SystemExit(0 if free and cfg["allow"] else 1)
    import signal
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))      # nothing to save: stop means stop (a held drive gate ends with the process)
    signal.signal(signal.SIGINT, lambda *_: os._exit(0))
    asyncio.run(Bridge(cfg, token).run(host, args.port or cfg["port"]))


if __name__ == "__main__":
    main()
