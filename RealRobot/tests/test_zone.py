#!/usr/bin/env python3
"""Unit tests of the stop-zone geometry and the drive gate (no ROS, no robot):  python3 RealRobot/tests/test_zone.py"""
import sys, unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "robot"))
from zone import SECTORS, CommandGate, DriveGate, Footprint, range_source, robot_drivable, zone_report

FOOT = Footprint(0.62, 0.34, 0.5, 0.3)          # 0.5 m front and rear, 0.3 m sides
ALL = tuple(SECTORS)
FRONT, REAR = ("front", "front_left", "front_right", "left", "right"), ("rear", "rear_left", "rear_right", "left", "right")
OK_STATUS = {"estop": False, "operator_estop": False, "manual_takeover": True, "owner": "TELEOP", "posture": "WALKING"}


def blob_at(x, y, n=6):
    """n points at exactly (x, y), spread a little along the other axis."""
    p = np.zeros((n, 2), np.float32); p[:, 0] = x; p[:, 1] = y
    if abs(x) > abs(y): p[:, 1] += np.linspace(-0.02, 0.02, n)
    else: p[:, 0] += np.linspace(-0.02, 0.02, n)
    return p


def blob(x, y, n=6):
    return np.array([[x + 0.01 * i, y] for i in range(n)], dtype=np.float32)


def report(front=None, rear=None, now=100.0, front_rx=100.0, rear_rx=100.0, extra=None):
    src = {"front_lidar": {"xy": front, "rx": front_rx, "covers": FRONT}, "rear_lidar": {"xy": rear, "rx": rear_rx, "covers": REAR}}
    src.update(extra or {})
    return zone_report(FOOT, src, now)


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class Geometry(unittest.TestCase):
    def test_clearance_is_measured_from_the_boundary(self):
        c = FOOT.clearance([[0.62 + 0.5, 0], [-(0.62 + 0.3), 0], [0, 0.34 + 0.2], [0, 0], [0.62 + 0.3, 0.34 + 0.4]])
        np.testing.assert_allclose(c, [0.5, 0.3, 0.2, 0.0, 0.5], atol=1e-5)

    def test_eight_positions_inside_and_outside(self):
        """Front and rear: 0.5 m. Sides: 0.3 m. Corners: the full rectangle (0.5 m along, 0.3 m across)."""
        spots = {"front": (1, 0), "rear": (-1, 0), "left": (0, 1), "right": (0, -1),
                 "front_left": (1, 1), "front_right": (1, -1), "rear_left": (-1, 1), "rear_right": (-1, -1)}
        for name, (sx, sy) in spots.items():
            for inside in (True, False):
                ox = (0.45 if inside else 0.55) if sx else 0.0          # metres beyond the nose / tail
                oy = (0.25 if inside else 0.35) if sy else 0.0          # metres beyond the side
                if sx and sy and not inside: ox = 0.45                  # a corner point outside only sideways is still outside
                p = np.zeros((6, 2), np.float32)
                p[:, 0] = sx * (0.62 + ox) if sx else np.linspace(-0.02, 0.02, 6)
                p[:, 1] = sy * (0.34 + oy) if sy else np.linspace(-0.02, 0.02, 6)
                r = zone_report(FOOT, {"lidar": {"xy": p, "rx": 100.0, "covers": ALL}}, 100.0)
                self.assertEqual(name in r["occupied"], inside, "%s %s: %s" % (name, "inside" if inside else "outside", r["occupied"]))
                self.assertAlmostEqual(r["sectors"][name]["clearance"], float(np.hypot(ox, oy)), delta=0.02)

    def test_the_installed_zone_is_300_mm_all_round(self):
        """The margins that go to the robot (bridge.yaml): 300 mm front, rear and sides, and the stop follows them."""
        import yaml
        z = yaml.safe_load((Path(__file__).resolve().parents[1] / "robot/bridge.yaml").read_text())["zone"]
        self.assertEqual((z["margin_front_rear"], z["margin_side"]), (0.3, 0.3))
        foot = Footprint(z["half_length"], z["half_width"], z["margin_front_rear"], z["margin_side"])
        for name, sign in (("front", 1), ("rear", -1)):
            for gap, stops in ((0.28, True), (0.32, False), (0.05, True), (0.45, False)):
                r = zone_report(foot, {"lidar": {"xy": blob_at(sign * (foot.hl + gap), 0.0), "rx": 100.0, "covers": ALL}}, 100.0)
                self.assertEqual(name in r["occupied"], stops, "%s at %.2f m" % (name, gap)); self.assertEqual(r["margin"], 0.3)

    def test_side_margin_is_300_mm(self):
        self.assertIn("left", report(front=blob_at(0.0, 0.34 + 0.28))["occupied"])
        self.assertNotIn("left", report(front=blob_at(0.0, 0.34 + 0.33))["occupied"])
        self.assertIn("front", report(front=blob_at(0.62 + 0.48, 0.0))["occupied"])
        self.assertNotIn("front", report(front=blob_at(0.62 + 0.53, 0.0))["occupied"])

    def test_one_stray_point_is_not_an_obstacle(self):
        r = report(front=np.array([[0.8, 0.0]], dtype=np.float32))
        self.assertEqual(r["occupied"], [])

    def test_points_inside_the_body_box_are_ignored(self):
        r = report(front=blob(0.3, 0.1))
        self.assertEqual(r["occupied"], [])

    def test_stale_source_makes_its_sectors_unknown_not_clear(self):
        r = report(front=None, rear=None, front_rx=98.0)            # front cloud 2 s old
        self.assertEqual(set(r["unknown"]), {"front", "front_left", "front_right"})   # the sides are still covered by the rear cloud
        r = report(front_rx=None, rear_rx=None)
        self.assertEqual(set(r["unknown"]), set(SECTORS))

    def test_side_ultrasonic(self):
        us = range_source(FOOT, "left", 0.50, 0.10, 0.2, 2.0, 100.0)     # echo 0.50 m from a sensor 0.10 m off the centre line
        r = report(extra={"uss_left": us})                               # = 0.26 m from the body side: inside 0.3 m
        self.assertIn("left", r["occupied"]); self.assertAlmostEqual(r["sectors"]["left"]["clearance"], 0.26, delta=0.01)
        self.assertEqual(r["sectors"]["left"]["source"], "uss_left")
        self.assertNotIn("left", report(extra={"uss_left": range_source(FOOT, "left", 0.60, 0.10, 0.2, 2.0, 100.0)})["occupied"])   # 0.36 m: outside
        far = range_source(FOOT, "right", 1.6, -0.10, 0.2, 2.0, 100.0)
        self.assertNotIn("right", report(extra={"uss_right": far})["occupied"])
        close = range_source(FOOT, "right", 0.05, -0.10, 0.2, 2.0, 100.0)             # under the sensor's minimum: very close, not 'nothing'
        self.assertIn("right", report(extra={"uss_right": close})["occupied"])

    def test_ultrasonic_no_echo_is_clear_and_nan_is_unknown(self):
        inf = float("inf")
        r = report(extra={"uss_right": range_source(FOOT, "right", inf, 0.10, 0.2, 2.0, 100.0)}, front_rx=None, rear_rx=None)
        self.assertNotIn("right", r["unknown"]); self.assertNotIn("right", r["occupied"])
        r = report(extra={"uss_right": range_source(FOOT, "right", float("nan"), 0.10, 0.2, 2.0, 100.0)}, front_rx=None, rear_rx=None)
        self.assertIn("right", r["unknown"])
        r = report(extra={"uss_right": range_source(FOOT, "right", -inf, 0.10, 0.2, 2.0, 100.0)})
        self.assertIn("right", r["occupied"])

    def test_ultrasonic_is_the_side_sensor(self):
        """With only the ultrasonics fresh, the sides are known; front, rear and corners are not."""
        src = {"uss_left": range_source(FOOT, "left", 1.2, 0.10, 0.2, 2.0, 100.0), "uss_right": range_source(FOOT, "right", 2.0, 0.10, 0.2, 2.0, 100.0)}
        r = zone_report(FOOT, src, 100.0)
        self.assertEqual(set(r["unknown"]), set(SECTORS) - {"left", "right"}); self.assertEqual(r["occupied"], [])
        stale = {"uss_left": range_source(FOOT, "left", 1.2, 0.10, 0.2, 2.0, 98.0)}
        self.assertIn("left", zone_report(FOOT, stale, 100.0)["unknown"])


class Gate(unittest.TestCase):
    def gate(self, **k):
        self.clock = Clock(); return DriveGate(enabled=True, clock=self.clock, **k)

    def arm(self, g, who="A"):
        self.assertTrue(g.acquire(who)[0]); self.seq = 0; self.send(g, 0, 0, who)
        ok, why = g.enable(who, True, report()); self.assertTrue(ok, why)

    def send(self, g, vx, wz, who="A", late=0.0):
        self.seq += 1
        return g.frame(who, self.seq, (self.clock.t - 0.02 - late) * 1000.0, vx, wz)

    def test_disabled_in_config_never_passes_anything(self):
        g = DriveGate(enabled=False)
        self.assertEqual(g.acquire("A"), (False, "CONTROL_DISABLED_IN_CONFIG"))
        self.assertIsNone(g.tick(True, report()))

    def settle(self, g, z=None, n=30):
        out = None
        for _ in range(n): self.clock.t += 0.05; self.send(g, *self.stick); out = g.tick(True, z or report())
        return out

    def test_normal_drive_is_capped(self):
        g = self.gate(); self.arm(g); self.stick = (1.0, 0.0)
        self.assertEqual(self.settle(g), (0.30, 0.0))
        g = self.gate(max_vx=0.5, max_wz=0.5); self.arm(g); self.stick = (1.0, -1.0)
        self.assertEqual(self.settle(g), (0.5, -0.5))                    # the owner's cap: 0.5 m/s
        self.stick = (-1.0, 0.0); self.assertEqual(self.settle(g), (-0.5, 0.0))

    def test_full_stick_towards_an_obstacle_at_the_300_mm_edge(self):
        """The real gate, full stick at the 0.5 m/s cap, forward and backward: slower towards the edge, stopped inside it."""
        foot = Footprint(0.62, 0.34, 0.3, 0.3)
        for sign in (1, -1):
            for gap, speed in ((1.20, 0.5), (0.75, 0.30), (0.45, 0.10), (0.31, 0.007), (0.29, None), (0.10, None)):
                z = zone_report(foot, {"lidar": {"xy": blob_at(sign * (0.62 + gap), 0.0), "rx": 1.0, "covers": ALL}}, 1.0)
                g = self.gate(max_vx=0.5, max_wz=0.5); self.arm(g); self.stick = (float(sign), 0.0); out = self.settle(g, z)
                if speed is None: self.assertFalse(g.armed); self.assertEqual(out[0] if out else 0.0, 0.0); self.assertTrue(g.hold.startswith("ZONE_STOP:"), g.hold)
                else: self.assertAlmostEqual(out[0] * sign, speed, delta=0.01)

    def test_gentle_start_and_instant_stop(self):
        g = self.gate(max_vx=0.5); self.arm(g); self.stick = (1.0, 0.0)
        speeds = [self.settle(g, n=1)[0] for _ in range(14)]
        self.assertTrue(all(b >= a for a, b in zip(speeds, speeds[1:])) and abs(speeds[0] - 0.04) < 0.005, speeds[:4])   # 0.8 m/s² x 0.05 s
        self.assertEqual(speeds[-1], 0.5)
        self.stick = (0.0, 0.0); self.assertEqual(self.settle(g, n=1)[0], 0.0)          # releasing the stick: zero at once
        self.stick = (1.0, 0.0); self.settle(g, n=10); self.stick = (-1.0, 0.0)
        self.assertEqual(self.settle(g, n=1)[0], 0.0)                                       # reversing: through zero first

    def test_side_obstacle_blocks_turning_but_not_straight_driving(self):
        beside = blob_at(0.0, 0.34 + 0.2)
        g = self.gate(); self.arm(g); self.stick = (1, 0)
        self.assertEqual(self.settle(g, report(front=beside))[0], 0.30)
        self.send(g, 0, 1); self.assertEqual(g.tick(True, report(front=beside)), (0.0, 0.0)); self.assertEqual(g.hold, "ZONE_STOP:left")

    def test_operator_stop_and_other_source(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0); g.tick(True, report()); g.stop()
        self.assertEqual(g.hold, "OPERATOR_STOP"); self.assertEqual(g.tick(True, report()), (0.0, 0.0))
        self.send(g, 0, 0)
        self.assertEqual(g.enable("A", True, report(), other_source_active=True), (False, "ANOTHER_TELEOP_SOURCE_IS_ACTIVE"))

    def test_second_operator_is_refused(self):
        g = self.gate(); self.arm(g)
        self.assertEqual(g.acquire("B"), (False, "BUSY:A")); self.seq = 0
        self.assertEqual(g.frame("B", 99, self.clock.t * 1000, 1, 0), "NOT_DRIVER")

    def test_enable_needs_neutral(self):
        g = self.gate(); g.acquire("A"); self.seq = 0; self.send(g, 0.5, 0)
        self.assertEqual(g.enable("A", True, report()), (False, "STICK_NOT_NEUTRAL"))

    def test_deadman_latches_and_does_not_resume(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0); g.tick(True, report())
        self.clock.t += 0.35
        self.assertEqual(g.tick(True, report()), (0.0, 0.0)); self.assertEqual(g.hold, "DEADMAN")
        self.send(g, 1, 0)                                           # the stick is still pushed when the link comes back
        self.assertEqual(g.tick(True, report()), (0.0, 0.0))         # zeros for a moment, never the command
        self.clock.t += 0.6; self.send(g, 1, 0)
        self.assertIsNone(g.tick(True, report()))
        self.assertEqual(g.enable("A", True, report()), (False, "STICK_NOT_NEUTRAL"))

    def test_obstacle_in_front_stops_and_clearing_it_does_not_resume(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(g.tick(True, report(front=blob(0.62 + 0.4, 0.0))), (0.0, 0.0)); self.assertEqual(g.hold, "ZONE_STOP:front")
        self.send(g, 1, 0); self.clock.t += 0.1
        self.assertEqual(g.tick(True, report()), (0.0, 0.0)); self.assertFalse(g.armed)

    def test_rear_obstacle_does_not_block_forward_but_blocks_reverse_and_turning(self):
        behind = blob(-(0.62 + 0.3), 0.0)
        g = self.gate(); self.arm(g); self.stick = (1, 0)
        self.assertEqual(self.settle(g, report(rear=behind))[0], 0.30)
        self.send(g, -1, 0); self.assertEqual(g.tick(True, report(rear=behind)), (0.0, 0.0)); self.assertEqual(g.hold, "ZONE_STOP:rear")
        g = self.gate(); self.arm(g); self.send(g, 0, 1)
        self.assertEqual(g.tick(True, report(rear=behind)), (0.0, 0.0))

    def test_corner_obstacle_blocks_turning(self):
        g = self.gate(); self.arm(g); self.send(g, 0, 1)
        self.assertEqual(g.tick(True, report(front=blob(0.62 + 0.2, 0.34 + 0.2))), (0.0, 0.0)); self.assertIn("front_left", g.hold)

    def test_unknown_area_is_a_stop(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(g.tick(True, report(front_rx=98.0)), (0.0, 0.0)); self.assertTrue(g.hold.startswith("ZONE_UNKNOWN"))

    def test_slows_towards_the_zone_edge(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        # third-nearest point 0.65 m from the nose = 0.15 m outside the zone: (0.65 - 0.5) / 1.5 = 0.10 m/s
        self.stick = (1, 0); vx, _ = self.settle(g, report(front=blob(0.62 + 0.63, 0.0)))
        self.assertAlmostEqual(vx, 0.10, delta=0.01)

    def test_late_and_replayed_frames(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(self.send(g, 1, 0, late=0.4), "LATE"); self.assertTrue(g.armed)          # one late frame: dropped, still driving
        for _ in range(4): self.send(g, 1, 0, late=0.4)
        self.assertEqual(g.hold, "LINK_TOO_SLOW"); self.assertFalse(g.armed)                     # most of the stream late: stop
        self.assertEqual(g.frame("A", 1, self.clock.t * 1000, 1, 0), "REPLAYED")

    def test_slow_link_is_named_as_such(self):
        g = self.gate(); g.acquire("A"); self.seq = 0
        for _ in range(3): self.send(g, 0, 0); self.clock.t += 0.05
        for _ in range(8): self.send(g, 0, 0, late=0.6); self.clock.t += 0.05
        self.assertEqual(g.enable("A", True, report()), (False, "LINK_TOO_SLOW"))
        g2 = self.gate(); g2.acquire("A")
        self.assertEqual(g2.enable("A", True, report()), (False, "NO_STICK_INPUT"))

    def test_reference_follows_the_link(self):
        """A link whose delay rises for good is not 'late' for ever: after 3 s the new delay is the reference."""
        g = self.gate(); self.arm(g)
        for _ in range(70): self.clock.t += 0.05; self.send(g, 0, 0, late=0.5)
        self.assertEqual(self.send(g, 0, 0, late=0.5), "OK")

    def test_robot_state_gates(self):
        self.assertTrue(robot_drivable(OK_STATUS, 0.1))
        self.assertEqual(robot_drivable(OK_STATUS, 0.9), "ROBOT_STATUS_STALE")
        self.assertEqual(robot_drivable(dict(OK_STATUS, estop=True), 0.1), "ESTOP_ACTIVE")
        self.assertEqual(robot_drivable(dict(OK_STATUS, manual_takeover=False), 0.1), "ROBOT_NOT_IN_MANUAL_TAKEOVER")
        self.assertEqual(robot_drivable(dict(OK_STATUS, owner="AUTONOMOUS"), 0.1), "ROBOT_OWNER_IS_AUTONOMOUS")
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(g.tick("ESTOP_ACTIVE", report()), (0.0, 0.0)); self.assertEqual(g.hold, "ESTOP_ACTIVE")

    def test_driver_leaving_latches(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0); g.release("A", "LINK_LOST")
        self.assertEqual(g.hold, "LINK_LOST"); self.assertIsNone(g.driver)
        self.assertEqual(g.tick(True, report()), (0.0, 0.0))


class Commands(unittest.TestCase):
    def setUp(self):
        self.clock = Clock(); self.c = CommandGate(True, ("stand", "sit", "crawl", "lock", "unlock", "front_light_on", "dock", "undock", "dock_stop"), clock=self.clock)

    def test_allowed_command_from_the_lease_holder(self):
        self.assertEqual(self.c.request("A", "A", "stand", OK_STATUS, 0.1), (True, "posture"))
        self.clock.t += 2; self.assertEqual(self.c.request("A", "A", "dock", OK_STATUS, 0.1), (True, "service"))

    def test_refusals(self):
        self.assertEqual(self.c.request("B", "A", "stand", OK_STATUS, 0.1), (False, "NOT_IN_CONTROL"))
        self.assertEqual(self.c.request("A", "A", "walk_mode", OK_STATUS, 0.1), (False, "COMMAND_NOT_ALLOWED"))     # not in this allow-list
        self.assertEqual(self.c.request("A", "A", "reboot", OK_STATUS, 0.1), (False, "COMMAND_NOT_ALLOWED"))
        self.assertEqual(self.c.request("A", "A", "stand", OK_STATUS, 3.0), (False, "ROBOT_STATUS_STALE"))
        self.assertEqual(self.c.request("A", "A", "stand", dict(OK_STATUS, estop=True), 0.1), (False, "ESTOP_ACTIVE"))
        self.assertEqual(CommandGate(False, ("stand",)).request("A", "A", "stand", OK_STATUS, 0.1), (False, "COMMANDS_DISABLED_IN_CONFIG"))

    def test_rate_limit_and_stopping_commands(self):
        self.assertTrue(self.c.request("A", "A", "stand", OK_STATUS, 0.1)[0])
        self.assertEqual(self.c.request("A", "A", "crawl", OK_STATUS, 0.1), (False, "TOO_SOON"))
        self.clock.t += 1.1
        self.assertEqual(self.c.request("A", "A", "sit", None, None), (True, "posture"))          # sitting down is never held back by a stale status


class DockPhaseTest(unittest.TestCase):
    """The owner's exception: docking, undocking and standing or charging on the pile pause the stop zone and the stick."""
    BASE = {"connected": True, "docking": False, "undocking": False, "charging": False, "vendor_has_motion": False, "can_exit": False}

    def test_phases(self):
        from zone import dock_phase
        self.assertIsNone(dock_phase(self.BASE, 0.5))
        self.assertEqual(dock_phase(dict(self.BASE, docking=True), 0.5), "docking")
        self.assertEqual(dock_phase(dict(self.BASE, vendor_has_motion=True), 0.5), "docking")    # the vendor drives = docking
        self.assertEqual(dock_phase(dict(self.BASE, undocking=True, vendor_has_motion=True), 0.5), "undocking")
        self.assertEqual(dock_phase(dict(self.BASE, charging=True), 0.5), "charging")
        self.assertEqual(dock_phase(dict(self.BASE, can_exit=True), 0.5), "on_dock")

    def test_no_exception_without_fresh_status(self):
        from zone import dock_phase
        self.assertIsNone(dock_phase(None, None))
        self.assertIsNone(dock_phase(dict(self.BASE, docking=True), 3.5))                         # stale: the zone works as always
        self.assertIsNone(dock_phase(dict(self.BASE, docking=True, connected=False), 0.5))
        self.assertIsNone(dock_phase(dict(self.BASE, failure=True, last_error="DOCK_FAILURE_SAFE"), 0.5))   # a failed dock is over


if __name__ == "__main__":
    unittest.main(verbosity=1)
