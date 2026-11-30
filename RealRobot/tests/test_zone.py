#!/usr/bin/env python3
"""Unit tests of the stop-zone geometry and the drive gate (no ROS, no robot):  python3 RealRobot/tests/test_zone.py"""
import sys, unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "robot"))
from zone import SECTORS, DriveGate, Footprint, range_source, robot_drivable, zone_report

FOOT = Footprint(0.62, 0.34, 0.5)
ALL = tuple(SECTORS)
FRONT, REAR = ("front", "front_left", "front_right", "left", "right"), ("rear", "rear_left", "rear_right", "left", "right")
OK_STATUS = {"estop": False, "operator_estop": False, "manual_takeover": True, "owner": "TELEOP", "posture": "WALKING"}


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
        d_in, d_out = 0.45, 0.55          # just inside and just outside the 0.5 m boundary
        k = 1 / np.sqrt(2)
        spots = {"front": (1, 0), "rear": (-1, 0), "left": (0, 1), "right": (0, -1),
                 "front_left": (1, 1), "front_right": (1, -1), "rear_left": (-1, 1), "rear_right": (-1, -1)}
        for name, (sx, sy) in spots.items():
            for d, expect in ((d_in, True), (d_out, False)):
                step = d * (k if sx and sy else 1.0)
                p = blob(sx * (0.62 + step) if sx else 0.0, sy * (0.34 + step) if sy else 0.0)
                if sx and not sy: p[:, 0] = sx * (0.62 + d); p[:, 1] = np.linspace(-0.02, 0.02, len(p))
                if sy and not sx: p[:, 1] = sy * (0.34 + d); p[:, 0] = np.linspace(-0.02, 0.02, len(p))
                if sx and sy: p[:, 0] = sx * (0.62 + step); p[:, 1] = sy * (0.34 + step)
                r = zone_report(FOOT, {"lidar": {"xy": p, "rx": 100.0, "covers": ALL}}, 100.0)
                self.assertEqual(name in r["occupied"], expect, "%s at %.2f m: %s" % (name, d, r["occupied"]))
                self.assertAlmostEqual(r["sectors"][name]["clearance"], d, delta=0.02)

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
        r = report(extra={"uss_left": us})
        self.assertIn("left", r["occupied"]); self.assertAlmostEqual(r["sectors"]["left"]["clearance"], 0.26, delta=0.01)
        self.assertEqual(r["sectors"]["left"]["source"], "uss_left")
        far = range_source(FOOT, "right", 1.6, -0.10, 0.2, 2.0, 100.0)
        self.assertNotIn("right", report(extra={"uss_right": far})["occupied"])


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
        self.assertEqual(g.acquire("A"), (False, "DRIVE_DISABLED_IN_CONFIG"))
        self.assertIsNone(g.tick(True, report()))

    def test_normal_drive_is_capped(self):
        g = self.gate(); self.arm(g); self.send(g, 1.0, 0.0)
        self.assertEqual(g.tick(True, report()), (0.30, 0.0))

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
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(g.tick(True, report(rear=behind))[0], 0.30)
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
        vx, _ = g.tick(True, report(front=blob(0.62 + 0.63, 0.0)))
        self.assertAlmostEqual(vx, 0.10, delta=0.01)

    def test_late_and_replayed_frames(self):
        g = self.gate(); self.arm(g); self.send(g, 1, 0)
        self.assertEqual(self.send(g, 1, 0, late=0.4), "LATE"); self.assertEqual(g.hold, "LATE_FRAMES")
        self.assertEqual(g.frame("A", 1, self.clock.t * 1000, 1, 0), "REPLAYED")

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


if __name__ == "__main__":
    unittest.main(verbosity=1)
