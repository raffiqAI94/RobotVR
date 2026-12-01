"""Stop-zone geometry and the drive gate of the TatweerXR bridge. Pure Python + numpy: no ROS, no network, so every rule
here is unit-tested on the workstation (RealRobot/tests/test_zone.py).

Frame: the robot's body frame. x forward (nose), y left, metres.
Zone: the footprint grown by margin_x ahead of the nose and behind the tail and by margin_y on each side (owner's
figures: 0.3 m on every side since 2026-12-01, 0.5 m front and rear before). The corners are the full rectangle, so they are covered too.
"""
import collections
import math
import time

import numpy as np

SECTORS = ("front", "front_left", "left", "rear_left", "rear", "rear_right", "right", "front_right")


class Footprint:
    def __init__(self, half_length=0.62, half_width=0.34, margin_x=0.5, margin_y=0.3):
        self.hl, self.hw, self.mx, self.my = float(half_length), float(half_width), float(margin_x), float(margin_y)

    def in_zone(self, xy):
        """True for each point inside the stop zone (and outside the body itself)."""
        xy = np.asarray(xy, dtype=np.float32).reshape(-1, 2)
        ax, ay = np.abs(xy[:, 0]), np.abs(xy[:, 1])
        return (ax <= self.hl + self.mx) & (ay <= self.hw + self.my) & ~((ax <= self.hl) & (ay <= self.hw))

    def clearance(self, xy):
        """Distance outward from the footprint boundary for each point (0 for points on or inside it)."""
        xy = np.asarray(xy, dtype=np.float32).reshape(-1, 2)
        dx = np.maximum(np.abs(xy[:, 0]) - self.hl, 0.0)
        dy = np.maximum(np.abs(xy[:, 1]) - self.hw, 0.0)
        return np.hypot(dx, dy)

    def sector(self, xy):
        """Index into SECTORS for each point: which side or corner of the footprint it lies off."""
        xy = np.asarray(xy, dtype=np.float32).reshape(-1, 2)
        x, y = xy[:, 0], xy[:, 1]
        fx = np.where(x > self.hl, 1, np.where(x < -self.hl, -1, 0))      # 1 ahead of the nose, -1 behind the tail
        fy = np.where(y > self.hw, 1, np.where(y < -self.hw, -1, 0))      # 1 left of the body, -1 right
        table = {(1, 0): 0, (1, 1): 1, (0, 1): 2, (-1, 1): 3, (-1, 0): 4, (-1, -1): 5, (0, -1): 6, (1, -1): 7}
        out = np.full(len(xy), -1, dtype=np.int8)                          # -1: inside the footprint (the sensors' blind box)
        for (a, b), i in table.items():
            out[(fx == a) & (fy == b)] = i
        return out


def zone_report(foot, sources, now, max_age=0.4, min_points=3, view_range=3.0):
    """What is around the robot, from the obstacle sources.

    sources: {name: {"xy": Nx2 array or None, "rx": time the data arrived (None = never), "covers": sector names,
                     "evidence": more sector names where its points count but which it cannot prove clear}}
    A sector is 'unknown' when none of the sources covering it is fresh: unknown is never treated as clear.
    Returns a dict ready for JSON.
    """
    sectors = {name: {"n": 0, "clearance": None, "source": None, "known": False} for name in SECTORS}
    ages = {}
    for name, src in sources.items():
        age = None if src.get("rx") is None else now - src["rx"]
        ages[name] = None if age is None else round(age, 3)
        fresh = age is not None and age <= max_age
        if not fresh:
            continue
        if not src.get("evidence_only"):          # e.g. a side ultrasonic: it can show an obstacle, it cannot prove a side clear
            for s in src["covers"]:
                sectors[s]["known"] = True
        xy = src.get("xy")
        if xy is None or len(xy) == 0:
            continue
        xy = np.asarray(xy, dtype=np.float32).reshape(-1, 2)
        clear = foot.clearance(xy)
        zone = foot.in_zone(xy)
        sec = foot.sector(xy)
        near = (clear <= view_range) & (sec >= 0)
        counts_in = tuple(src["covers"]) + tuple(src.get("evidence", ()))
        for i, sname in enumerate(SECTORS):
            if sname not in counts_in:
                continue
            pick = near & (sec == i)
            if not pick.any():
                continue
            c = clear[pick]
            inside = int(zone[pick].sum())
            # the nearest clearance that at least min_points points support (one stray point is not an obstacle)
            k = min(len(c), min_points) - 1
            nearest = float(np.partition(c, k)[k]) if len(c) >= min_points else None
            cur = sectors[sname]
            cur["n"] += inside
            if nearest is not None and (cur["clearance"] is None or nearest < cur["clearance"]):
                cur["clearance"], cur["source"] = round(nearest, 3), name
    occupied = [s for s in SECTORS if sectors[s]["known"] and sectors[s]["n"] >= min_points]
    unknown = [s for s in SECTORS if not sectors[s]["known"]]
    known_clear = [v["clearance"] for v in sectors.values() if v["clearance"] is not None]
    return {"sectors": sectors, "occupied": occupied, "unknown": unknown, "ages": ages,
            "min_clearance": min(known_clear) if known_clear else None, "margin": foot.mx, "margin_side": foot.my}


def range_source(foot, side, rng, mount_y, min_range, max_range, rx, covers=True):
    """A side ultrasonic as an obstacle source: one synthetic point at the measured range (x of the sensor ignored:
    the cone is wide, so the reading stands for the whole side).
      - a reading at or under min_range means 'something very close': it is placed at min_range, never dropped
      - a reading at or over max_range means nothing within range: no point
      - covers=True: a fresh sensor makes its side 'known' (it is the side sensor); False: extra evidence only"""
    # Reading conventions (REP 117): +inf = no echo, nothing within range (a valid 'clear'); -inf = closer than the
    # sensor can measure; NaN = no valid reading (the side is then 'not observed').
    valid = rng is not None and not (isinstance(rng, float) and math.isnan(rng))
    xy = None
    if valid and rng < max_range:
        rng = max(rng, min_range)                         # also -inf: something very close
        y = max(abs(mount_y) + rng, foot.hw + 0.01)      # an echo that computes to inside the body outline is at the body's side
        xy = np.array([[0.0, y if side == "left" else -y]] * 3, dtype=np.float32)   # a range reading is one echo: it counts as min_points
    return {"xy": xy, "rx": rx if valid else None, "covers": (side,), "evidence_only": not covers}


class DriveGate:
    """Who may drive, and what actually goes to the robot. Nothing here publishes: tick() returns the twist to publish
    (or None for 'publish nothing'), and the bridge publishes it.

    Rules (each is a requirement of the validation):
      - one driver at a time (lease); others are refused and told who drives
      - driving starts only after a neutral stick and a deliberate enable()
      - every frame carries a strictly increasing seq and the sender's clock: late or replayed frames are dropped
      - no frame for deadman seconds                       -> zero and a latched hold
      - the driver disconnects                             -> zero and a latched hold
      - the robot is not in a drivable state, or its status is stale -> zero and a latched hold
      - any sector the motion needs is occupied or unknown -> zero and a latched hold
      - a latched hold ends only with neutral + enable() again: clearing an obstacle or restoring a link never moves the robot
    """

    def __init__(self, enabled=False, max_vx=0.30, max_wz=0.30, deadman=0.30, late=0.15, status_max_age=0.5, ttc=1.5,
                 clock=time.monotonic, commands=False, accel=0.8, accel_turn=1.2):
        self.enabled_in_config = bool(enabled)
        self.commands_in_config = bool(commands)        # posture / lights / dock commands share the single-operator lease
        self.max_vx, self.max_wz, self.deadman, self.late, self.status_max_age, self.ttc = max_vx, max_wz, deadman, late, status_max_age, ttc
        self.clock = clock
        self.driver = None                   # client id holding the lease
        self.armed = False
        self.hold = "NOT_ENABLED"            # why the gate is not passing commands
        self.last_frame = None               # (time received, vx, wz)
        self.last_seq = -1
        self.best_offset = None              # the link's base delay: smallest (receive time - sender time) of the last 3 s
        self.offsets = collections.deque()   # (receive time, offset) of the last 3 s
        self.recent = collections.deque()    # (receive time, accepted) of the last 2 s: how much of the stream arrives in time
        self.zero_until = 0.0                # zeros are published until then after a stop, then nothing
        self.accel, self.accel_turn = accel, accel_turn   # gentle start: speed rises at most this fast; it falls at once
        self.out = (0.0, 0.0)
        self.tick_at = None
        self.events = []

    # ---- lease
    def acquire(self, client):
        if not (self.enabled_in_config or self.commands_in_config):
            return False, "CONTROL_DISABLED_IN_CONFIG"
        if self.driver not in (None, client):
            return False, "BUSY:" + str(self.driver)
        self.driver = client
        return True, "OK"

    def release(self, client, reason="RELEASED"):
        if self.driver == client:
            self._stop(reason)
            self.driver = None
            self.last_frame, self.last_seq, self.best_offset = None, -1, None

    # ---- frames from the driver
    def frame(self, client, seq, sent_ms, vx, wz):
        now = self.clock()
        if client != self.driver:
            return "NOT_DRIVER"
        try:
            seq, sent, vx, wz = int(seq), float(sent_ms) / 1000.0, float(vx), float(wz)
        except (TypeError, ValueError):
            return "BAD_FRAME"
        if not (math.isfinite(vx) and math.isfinite(wz) and math.isfinite(sent)):
            return "BAD_FRAME"
        if seq <= self.last_seq:
            return "REPLAYED"
        self.last_seq = seq
        offset = now - sent
        # The reference follows the link (clock drift, route changes): the smallest offset of the last 3 s, not of all time.
        self.offsets.append((now, offset))
        while self.offsets and now - self.offsets[0][0] > 3.0:
            self.offsets.popleft()
        self.best_offset = min(o for _, o in self.offsets)
        late = offset - self.best_offset > self.late
        self.recent.append((now, not late))
        while self.recent and now - self.recent[0][0] > 2.0:
            self.recent.popleft()
        if late:
            if self.armed and self.late_share() > 0.5:
                self._stop("LINK_TOO_SLOW")              # most of the stick stream is arriving late: stop rather than act on old input
            return "LATE"
        self.last_frame = (now, max(-1.0, min(1.0, vx)), max(-1.0, min(1.0, wz)))
        return "OK"

    def late_share(self):
        return 0.0 if not self.recent else sum(1 for _, ok in self.recent if not ok) / len(self.recent)

    def neutral(self):
        now = self.clock()
        return self.last_frame is not None and now - self.last_frame[0] <= self.deadman and abs(self.last_frame[1]) < 0.02 and abs(self.last_frame[2]) < 0.02

    def stop(self, reason="OPERATOR_STOP"):
        """Any client may stop: zero now, and a latched hold."""
        self._stop(reason)

    def enable(self, client, robot_ok, zone, other_source_active=False):
        if not self.enabled_in_config:
            return False, "DRIVE_DISABLED_IN_CONFIG"
        if client != self.driver:
            return False, "NOT_DRIVER"
        if other_source_active:
            return False, "ANOTHER_TELEOP_SOURCE_IS_ACTIVE"
        if self.last_frame is None or self.clock() - self.last_frame[0] > self.deadman:
            return False, "LINK_TOO_SLOW" if self.recent else "NO_STICK_INPUT"     # no stick reading arrived in time
        if not self.neutral():
            return False, "STICK_NOT_NEUTRAL"
        if robot_ok is not True:
            return False, str(robot_ok)
        if zone["unknown"]:
            return False, "SENSORS_NOT_FRESH:" + ",".join(zone["unknown"])
        self.armed, self.hold = True, ""
        return True, "OK"

    # ---- every cycle
    def tick(self, robot_ok, zone):
        """robot_ok: True, or a reason string. zone: a zone_report(). Returns (vx, wz) to publish, or None."""
        now = self.clock()
        dt = 0.05 if self.tick_at is None else max(0.0, min(0.1, now - self.tick_at)); self.tick_at = now
        if not self.armed:
            self.out = (0.0, 0.0)
            return (0.0, 0.0) if now < self.zero_until else None
        if robot_ok is not True:
            return self._stop(str(robot_ok))
        if self.last_frame is None or now - self.last_frame[0] > self.deadman:
            return self._stop("DEADMAN")
        _, vx, wz = self.last_frame
        vx, wz = vx * self.max_vx, wz * self.max_wz
        moving = abs(vx) > 1e-3 or abs(wz) > 1e-3
        if moving:
            need = set()
            if vx > 1e-3:
                need |= {"front", "front_left", "front_right"}
            if vx < -1e-3:
                need |= {"rear", "rear_left", "rear_right"}
            if abs(wz) > 1e-3:
                need |= set(SECTORS)                       # the corners sweep sideways when the body turns
            unknown = sorted(need & set(zone["unknown"]))
            if unknown:
                return self._stop("ZONE_UNKNOWN:" + ",".join(unknown))
            blocked = sorted(need & set(zone["occupied"]))
            if blocked:
                return self._stop("ZONE_STOP:" + ",".join(blocked))
            # slow down towards the zone edge: never arrive at it faster than ttc allows
            ahead = "front" if vx > 0 else "rear"
            free = zone["sectors"][ahead]["clearance"]
            if abs(vx) > 1e-3 and free is not None:
                cap = max(0.0, (free - zone["margin"]) / self.ttc)
                vx = math.copysign(min(abs(vx), cap), vx)
        self.out = (self.ramp(self.out[0], vx, self.accel * dt), self.ramp(self.out[1], wz, self.accel_turn * dt))
        return self.out

    @staticmethod
    def ramp(current, target, step):
        """Towards the target: up by at most `step`, down at once (a change of direction first goes to zero)."""
        if target == 0 or current * target < 0 or abs(target) <= abs(current):
            return target if current * target >= 0 else 0.0
        return math.copysign(min(abs(target), abs(current) + step), target)

    def _stop(self, reason):
        if self.armed or self.hold != reason:
            self.events.append((time.time(), reason))
            self.events = self.events[-50:]
        self.armed, self.hold = False, reason
        self.zero_until = self.clock() + 0.5
        self.out = (0.0, 0.0)
        return (0.0, 0.0)

    def state(self):
        return {"enabled_in_config": self.enabled_in_config, "commands_in_config": self.commands_in_config, "driver": self.driver, "armed": self.armed, "hold": self.hold,
                "late_pct": round(100 * self.late_share()), "stick": None if self.last_frame is None else [round(self.last_frame[1], 2), round(self.last_frame[2], 2)],
                "out": [round(self.out[0], 2), round(self.out[1], 2)],
                "max_vx": self.max_vx, "max_wz": self.max_wz}


def robot_drivable(status, age, max_age=0.5):
    """True when the robot's own safety controller says a remote operator may drive; otherwise the reason.
    The bridge never changes the robot's mode: the operator puts the robot in manual takeover on the robot's console."""
    if status is None or age is None:
        return "NO_ROBOT_STATUS"
    if age > max_age:
        return "ROBOT_STATUS_STALE"
    if status.get("estop") or status.get("operator_estop"):
        return "ESTOP_ACTIVE"
    if not status.get("manual_takeover"):
        return "ROBOT_NOT_IN_MANUAL_TAKEOVER"
    if status.get("owner") != "TELEOP":
        return "ROBOT_OWNER_IS_" + str(status.get("owner"))
    if status.get("comm_fault") or status.get("motor_overtemp"):
        return "ROBOT_FAULT"
    if status.get("posture") not in ("WALKING", "STANDING"):
        return "ROBOT_POSTURE_" + str(status.get("posture"))
    return True


DOCK_PHASES = ("docking", "undocking", "charging", "on_dock")


def dock_phase(dock, age, max_age=3.0):
    """What the robot's own docking is doing, from its /dock/status: 'docking', 'undocking', 'charging', 'on_dock' or None.

    The owner's exception: while the robot docks, undocks or sits on its charging pile, the pile is SUPPOSED to be inside
    the stop zone. TatweerXR then stands aside: no zone stops or obstacle alarms, and no stick driving (the vendor's own
    docking drives the robot, and callers must not send velocity while it does). A missing or stale dock status is no
    exception (None): the zone works as always."""
    if not dock or age is None or age > max_age or not dock.get("connected", True):
        return None
    if dock.get("undocking"):
        return "undocking"
    if dock.get("docking") or dock.get("vendor_has_motion") or dock.get("vendor_driving"):
        return "docking"
    if dock.get("charging"):
        return "charging"
    if dock.get("can_exit"):
        return "on_dock"
    return None


POSTURE_COMMANDS = ("stand", "sit", "crawl", "lock", "unlock", "walk_mode", "front_light_on", "front_light_off", "rear_light_on", "rear_light_off")
DOCK_COMMANDS = ("dock", "undock", "dock_stop")
SERVICE_COMMANDS = DOCK_COMMANDS + ("teleop_on", "teleop_off")      # calls of the robot's own services


class CommandGate:
    """Posture, lights and docking commands from the operator who holds the lease. Returns what to do; the bridge does it.

      - only names in the configured allow-list, only from the lease holder
      - at most one command per min_interval (a held button cannot flood the robot)
      - the robot's status must be fresh; nothing but 'sit' and 'dock_stop' while an e-stop is active is even tried
        (the robot's own safety controller applies its gates afterwards in any case)
      - a posture or dock command stops driving first: the caller latches the drive gate
    """
    STOPPING = ("sit", "dock_stop", "teleop_off")

    def __init__(self, enabled=False, allow=(), min_interval=1.0, clock=time.monotonic):
        self.enabled, self.allow, self.min_interval, self.clock = bool(enabled), tuple(allow), min_interval, clock
        self.last = -1e9
        self.log = []

    def request(self, client, lease_holder, name, status, status_age, status_max_age=0.5):
        now = self.clock()
        if not self.enabled:
            return False, "COMMANDS_DISABLED_IN_CONFIG"
        if name not in self.allow or name not in POSTURE_COMMANDS + SERVICE_COMMANDS:
            return False, "COMMAND_NOT_ALLOWED"
        if client != lease_holder:
            return False, "NOT_IN_CONTROL"
        if now - self.last < self.min_interval:
            return False, "TOO_SOON"
        if name not in self.STOPPING:
            if status is None or status_age is None or status_age > status_max_age:
                return False, "ROBOT_STATUS_STALE"
            if status.get("estop") or status.get("operator_estop"):
                return False, "ESTOP_ACTIVE"
        self.last = now
        self.log = (self.log + [(time.time(), client, name)])[-100:]
        return True, "service" if name in SERVICE_COMMANDS else "posture"
