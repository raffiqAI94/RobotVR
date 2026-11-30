"""Stop-zone geometry and the drive gate of the TatweerXR bridge. Pure Python + numpy: no ROS, no network, so every rule
here is unit-tested on the workstation (RealRobot/tests/test_zone.py).

Frame: the robot's body frame. x forward (nose), y left, metres.
Zone: everything within MARGIN outward from the footprint boundary, corners included (distance to the rectangle).
"""
import math
import time

import numpy as np

SECTORS = ("front", "front_left", "left", "rear_left", "rear", "rear_right", "right", "front_right")


class Footprint:
    def __init__(self, half_length=0.62, half_width=0.34, margin=0.5):
        self.hl, self.hw, self.margin = float(half_length), float(half_width), float(margin)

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

    sources: {name: {"xy": Nx2 array or None, "rx": time the data arrived (None = never), "covers": sector names}}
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
        sec = foot.sector(xy)
        near = (clear <= view_range) & (sec >= 0)
        for i, sname in enumerate(SECTORS):
            if sname not in src["covers"]:
                continue
            pick = near & (sec == i)
            if not pick.any():
                continue
            c = clear[pick]
            inside = int((c <= foot.margin).sum())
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
            "min_clearance": min(known_clear) if known_clear else None, "margin": foot.margin}


def range_source(foot, side, rng, mount_y, min_range, max_range, rx):
    """A side ultrasonic as an obstacle source: one synthetic point at the measured range (x of the sensor ignored:
    the cone is wide, so the reading stands for the whole side). Out-of-range readings carry no point."""
    xy = None
    if rng is not None and min_range < rng < max_range and math.isfinite(rng):
        y = mount_y + rng if side == "left" else -(abs(mount_y) + rng)
        xy = np.array([[0.0, y]] * 3, dtype=np.float32)        # counted as min_points points: a range reading is one echo
    return {"xy": xy, "rx": rx, "covers": (side,), "evidence_only": True}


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
                 clock=time.monotonic):
        self.enabled_in_config = bool(enabled)
        self.max_vx, self.max_wz, self.deadman, self.late, self.status_max_age, self.ttc = max_vx, max_wz, deadman, late, status_max_age, ttc
        self.clock = clock
        self.driver = None                   # client id holding the lease
        self.armed = False
        self.hold = "NOT_ENABLED"            # why the gate is not passing commands
        self.last_frame = None               # (time received, vx, wz)
        self.last_seq = -1
        self.best_offset = None              # smallest (receive time - sender time) seen: the link's base delay
        self.zero_until = 0.0                # zeros are published until then after a stop, then nothing
        self.events = []

    # ---- lease
    def acquire(self, client):
        if not self.enabled_in_config:
            return False, "DRIVE_DISABLED_IN_CONFIG"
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
        if self.best_offset is None or offset < self.best_offset:
            self.best_offset = offset
        if offset - self.best_offset > self.late:
            if self.armed:
                self._stop("LATE_FRAMES")
            return "LATE"
        self.last_frame = (now, max(-1.0, min(1.0, vx)), max(-1.0, min(1.0, wz)))
        return "OK"

    def neutral(self):
        now = self.clock()
        return self.last_frame is not None and now - self.last_frame[0] <= self.deadman and abs(self.last_frame[1]) < 0.02 and abs(self.last_frame[2]) < 0.02

    def enable(self, client, robot_ok, zone):
        if not self.enabled_in_config:
            return False, "DRIVE_DISABLED_IN_CONFIG"
        if client != self.driver:
            return False, "NOT_DRIVER"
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
        if not self.armed:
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
        return (vx, wz)

    def _stop(self, reason):
        if self.armed or self.hold != reason:
            self.events.append((time.time(), reason))
            self.events = self.events[-50:]
        self.armed, self.hold = False, reason
        self.zero_until = self.clock() + 0.5
        return (0.0, 0.0)

    def state(self):
        return {"enabled_in_config": self.enabled_in_config, "driver": self.driver, "armed": self.armed, "hold": self.hold,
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
