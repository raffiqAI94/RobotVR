#!/usr/bin/env python3
"""Which screen the video quality follows (no network):  python3 RealRobot/tests/test_pacer.py"""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace as N
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "station"))
from realrobot_station import Station


class Pacer(unittest.TestCase):
    def setUp(self):
        self.f = lambda r: N(acks=True, done=False, rate=r)
        self.st = N(controller=None, feeds={}); self.pacer = lambda: Station.pacer(self.st)

    def test_two_watchers_do_not_alternate(self):
        a, b = self.f(100), self.f(90); self.st.feeds = {"a": a, "b": b}; self.assertIs(self.pacer(), a)
        for k in range(20): b.rate, a.rate = (200, 50) if k % 2 else (50, 200); self.assertIs(self.pacer(), a)

    def test_the_one_in_control_always_decides(self):
        a, b = self.f(100), self.f(1); self.st.feeds = {"a": a, "b": b}; self.pacer(); self.st.controller = "b"; self.assertIs(self.pacer(), b)
        self.st.controller = None; self.assertIs(self.pacer(), b)

    def test_a_screen_that_left_is_replaced(self):
        a, b = self.f(100), self.f(1); self.st.feeds = {"a": a, "b": b}; self.pacer(); del self.st.feeds["a"]; self.assertIs(self.pacer(), b)
        b.done = True; self.assertIsNone(self.pacer())


if __name__ == "__main__":
    unittest.main()
