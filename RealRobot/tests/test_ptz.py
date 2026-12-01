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


class LadderTest(unittest.TestCase):
    """Quality steps: down fast, up slowly, and a step the link cannot carry is not tried again and again."""
    def run_link(self, seconds, carries, start=3, lad=None, t0=0):
        from video import Ladder
        l, moves = lad or Ladder(6, start), []
        for t in range(t0, t0 + seconds):
            bad = l.level < carries
            if l.update(float(t), bad, 2.0 if bad else 0.05): moves.append((t, l.level))
        return l, moves

    def test_good_link_reaches_the_best_step_and_stays(self):
        l, m = self.run_link(120, 0); self.assertEqual(l.level, 0); self.assertLess(m[-1][0], 45); self.assertEqual(len(m), 3)

    def test_bad_link_goes_down_fast(self):
        l, m = self.run_link(20, 5); self.assertEqual(l.level, 5); self.assertLess(next(t for t, lev in m if lev == 5), 8)

    def test_a_step_that_fails_is_tried_less_and_less(self):
        l, m = self.run_link(1800, 2); tries = [t for t, lev in m if lev == 1]; gaps = [b - a for a, b in zip(tries, tries[1:])]
        self.assertTrue(len(tries) <= 6, tries); self.assertEqual(gaps, sorted(gaps)); self.assertGreaterEqual(gaps[-1], 400)

    def test_slow_but_not_dropping_does_not_go_up(self):
        from video import Ladder
        l = Ladder(6, 3); [l.update(float(t), False, 0.6) for t in range(200)]; self.assertEqual(l.level, 3)

    def test_recovers_when_the_link_gets_better(self):
        l, _ = self.run_link(300, 4); l, _ = self.run_link(900, 0, lad=l, t0=300); self.assertEqual(l.level, 0)


class ShareTest(unittest.TestCase):
    """One link shared between the cameras: the one being driven by comes first."""
    def setUp(self):
        import yaml
        self.l = list(yaml.safe_load((Path(__file__).resolve().parents[1] / "robot/bridge.yaml").read_text())["video"]["ladder"].values())
    def used(self, lev): return sum(s[n][3] for s, n in zip(self.l, lev))

    def test_never_more_than_the_link_carries(self):
        from video import allocate
        for k in list(range(200, 12000, 50)):
            for see in ([0], [0, 1], [0, 2], [0, 1, 2], [1, 2]): self.assertLessEqual(self.used(allocate(self.l, k, see)), max(k, sum(s[-1][3] for s in self.l)), (k, see))

    def test_the_driving_camera_is_never_worse_than_the_others(self):
        from video import allocate
        for k in range(200, 12000, 50):
            for see in ([0, 2], [0, 1], [0, 1, 2]):
                lev = allocate(self.l, k, see)
                for i in see[1:]: self.assertGreaterEqual(self.l[0][lev[0]][3], self.l[i][lev[i]][3], (k, see, lev))

    def test_more_link_never_means_a_worse_front_picture(self):
        from video import allocate
        for see in ([0], [0, 2], [0, 1, 2]):
            kb = [self.l[0][allocate(self.l, k, see)[0]][3] for k in range(300, 12000, 50)]
            for a, b in zip(kb, kb[1:]): self.assertGreaterEqual(b, a * 0.6)

    def test_the_field_report(self):                       # 2026-12-01: about 3 Mbit/s, inspection camera on the monitor
        from video import allocate
        lev = allocate(self.l, 2700, [0, 2]); self.assertGreaterEqual(self.l[0][lev[0]][0], 1280); self.assertEqual(lev[1], len(self.l[1]) - 1)

    def test_unknown_or_empty_views(self):
        from video import allocate
        for see in ([], [7], [2]): self.assertEqual(len(allocate(self.l, 1000, see)), 3)

    def test_steady(self):
        from video import Steady
        s = Steady(4); self.assertEqual([s.update(t / 2, 6 if t % 2 else 4, 4) for t in range(40)], [0] * 40)              # flickering: nothing
        s = Steady(4); self.assertEqual(s.update(0, 6, 6), 0); self.assertEqual(s.update(2.1, 6, 6), 1); self.assertEqual(s.level, 6)
        s = Steady(4); [s.update(t, 2, 2) for t in range(8)]; self.assertEqual(s.level, 4); s.update(8.1, 2, 2); self.assertEqual(s.level, 2)
        s = Steady(4); s.update(0, 2, 4); s.update(9, 2, 4); self.assertEqual(s.level, 4)                                    # only just enough: stays
        s = Steady(4); s.update(0, 2, 2, quick=True); self.assertEqual(s.level, 2)                                           # just come into view


if __name__ == "__main__":
    unittest.main(verbosity=1)
