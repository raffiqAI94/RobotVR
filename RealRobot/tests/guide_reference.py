#!/usr/bin/env python3
"""Reference numbers for test_guide.mjs: projections from the calibration in bridge.yaml (an independent implementation), and
what the robot's OWN drive gate (zone.py) allows for every combination of blocked areas.   guide_reference.py <out.json>"""
import itertools, json, math, sys
from pathlib import Path
import numpy as np, yaml
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "robot"))
from zone import SECTORS, DriveGate
cams = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text())["camera_models"]
def project(c, P):
    y, p, r = (math.radians(c[k]) for k in ("yaw", "pitch", "roll"))
    Rz = np.array([[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0], [0, 0, 1]]); Ry = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]]); Rx = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
    d = (P - np.array([c["x"], c["y"], c["z"]])) @ (Rz @ Ry @ Rx)
    if d[0] < 0.08: return None, None
    x, v = -d[1] / d[0], -d[2] / d[0]; r2 = x * x + v * v
    if math.sqrt(r2) > math.tan(math.radians(c["max_theta"])): return None, None
    q = 1 + r2 * (c["k1"] + r2 * (c["k2"] + r2 * c["k3"]))
    return c["fx"] * (x * q + 2 * c["p1"] * x * v + c["p2"] * (r2 + 2 * x * x)) + c["cx"], c["fy"] * (v * q + c["p1"] * (r2 + 2 * v * v) + 2 * c["p2"] * x * v) + c["cy"]
rng = np.random.default_rng(3); pts = {n: [[*P, *project(c, np.array(P))] for P in np.round(np.c_[rng.uniform(-6, 6, 1500), rng.uniform(-4, 4, 1500), rng.uniform(0, 2, 1500)], 3).tolist()] for n, c in cams.items()}
def allowed(occ, unk, vx, wz):
    t = [100.0]; g = DriveGate(enabled=True, clock=lambda: t[0]); zone = {"occupied": occ, "unknown": unk, "margin": 0.5, "sectors": {s: {"clearance": None} for s in SECTORS}}
    g.acquire("A"); g.frame("A", 1, t[0] * 1000, 0, 0); g.armed = True; t[0] += 0.05; g.frame("A", 2, t[0] * 1000, vx, wz); g.armed = True; out = g.tick(True, zone); return g.armed
ways = []
for n in range(0, 9):
    for occ in itertools.combinations(SECTORS, n): ways.append([list(occ), [], allowed(list(occ), [], 1, 0), allowed(list(occ), [], -1, 0), allowed(list(occ), [], 0, 1)]); ways.append([[], list(occ), allowed([], list(occ), 1, 0), allowed([], list(occ), -1, 0), allowed([], list(occ), 0, 1)])
Path(sys.argv[1]).write_text(json.dumps({"cams": cams, "points": pts, "ways": ways})); print(len(ways), "combinations")
