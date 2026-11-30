#!/usr/bin/env python3
"""Inspection camera rules, without any camera:  test_ptz.py"""
import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "robot"))
from ptz import PtzCamera
XML = b"<PTZAbsoluteEx><elevation>-5.0</elevation><azimuth>350.0</azimuth><absoluteZoom>2.0</absoluteZoom></PTZAbsoluteEx>"


class Reply:
    def __init__(self, code, content): self.status_code, self.content = code, content


class Session:
    def __init__(self): self.calls, self.code, self.put_code = [], 200, 200
    def request(self, method, url, data=None, **k):
        self.calls.append((method, url, data)); return Reply(self.put_code if method == "PUT" else self.code, b"\xff\xd8x" if "picture" in url else XML)
    puts = property(lambda self: [c for c in self.calls if c[0] == "PUT"])


class PtzTest(unittest.TestCase):
    def make(self, **cfg):
        self.t, self.s, self.pics, self.watching = [0.0], Session(), [], True
        return PtzCamera(dict({"use": True, "control": True, "host": "x"}, **cfg), lambda: self.watching, lambda j, s: self.pics.append(j), session=self.s, clock=lambda: self.t[0], sleep=lambda s: None)

    def ready(self, **cfg):
        p = self.make(**cfg); p.step(); p.step_pose(); return p

    def test_picture_and_pose(self):
        p = self.ready(); self.assertEqual((p.status, len(self.pics), p.pose), ("ok", 1, (-10.0, -5.0, 2.0)))

    def test_thermal_is_the_other_stream(self):
        p = self.ready(); p.set_source("thermal"); p.step(); self.assertIn("/201/", self.s.calls[-1][1]); p.set_source("x"); self.assertEqual(p.source, "thermal")

    def test_off_or_view_only_never_moves(self):
        for cfg in ({"control": False}, {"use": False}):
            p = self.make(**cfg); p.status, p.pose = "ok", (0.0, 0.0, 1.0); self.assertFalse(p.goto(10, 0, 1)); p.step_pose(); self.assertEqual(self.s.puts, [])

    def test_limits_and_newest_wins(self):
        p = self.ready(); p.goto(10, 0, 1); p.goto(500, -80, 99); p.step_pose(); self.assertEqual(len(self.s.puts), 1)
        self.assertIn("<azimuth>120.00<", self.s.puts[0][2]); self.assertIn("<elevation>-45.00<", self.s.puts[0][2]); self.assertIn("<absoluteZoom>10.00<", self.s.puts[0][2])

    def test_bad_numbers_keep_what_it_has(self):
        p = self.ready(); p.goto(float("nan"), "x", True); p.step_pose(); self.assertIn("<azimuth>350.00<", self.s.puts[0][2])

    def test_no_move_before_the_position_is_known(self):
        p = self.make(); p.step(); self.assertFalse(p.goto(10, 0, 1))

    def test_a_wish_does_not_wait_for_later(self):
        p = self.ready(); p.goto(10, 0, 1); self.watching = False; p.step_pose(); self.watching = True; p.step_pose(); self.assertEqual(self.s.puts, [])

    def test_refused_login_waits_then_stops(self):
        p = self.make(); self.s.code = 401
        for n in (1, 2, 3):
            p.step(); self.assertEqual(len(self.s.calls), n); p.step(); p.step_pose(); self.assertEqual(len(self.s.calls), n); self.t[0] += 61
        p.step(); self.assertEqual(len(self.s.calls), 3); self.assertEqual(p.status, "login_refused_stopped")

    def test_user_without_ptz_right_keeps_the_picture(self):
        p = self.ready(); self.s.put_code = 403; p.goto(10, 0, 1); p.step_pose(); self.assertFalse(p.control); self.assertEqual((p.status, p.refused), ("ok", 0)); p.step(); self.assertEqual(len(self.pics), 2)

    def test_login_file_must_be_private(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ptz.json"; p = self.make(credentials_file=str(f)); p.session = None; p.step(); self.assertEqual(p.status, "no_login")
            f.write_text('{"username":"u","password":"p"}'); os.chmod(f, 0o644); p.step(); self.assertEqual(p.status, "login_file_not_private")


if __name__ == "__main__":
    unittest.main(verbosity=1)
