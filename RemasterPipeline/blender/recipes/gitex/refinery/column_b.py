"""gx.refinery.column_b - dressed second distillation column ("left tower") for GITEX gitex-02 (fictional).

Envelope over the original tower B inside "Oil refinery environment/Distillation interconnect" (Tower(plant,
-19.42, z 41.32, h 19, r 1.52)): original rings/rails reach radius 2.10 and its cone top 19.0 m. This column has a
2.15 m jacket radius and a 2:1 head (tangent 17.93, apex 19.005) with a top vent nozzle whose flange top is exactly
19.0 m (QA "Top of left tower" at (-19.42, 19, 41.32)); nothing rises above it (no davit, vapour outlet on the shell).
Platforms 4.4 / 8.6 / 12.8 / 17.87 m (rails and ladder heads end below 19.0), outside caged ladders, manways towards the camera, overhead and feed
lines to the east (towards the west grid structure). The original grid's NW corner column (x -18, z 41.6) already
cut the original tower; it still crosses this shell. Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _columns as K
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector as V

ASSET = "gx.refinery.column_b"
AX, AZ = -19.42, 41.32
FRAME = G.CodexFrame((AX, 0.0, AZ), 0.0, 180.0)
rlib.reset()
b = rlib.Builder(ASSET)
R = 2.15
K.build(b, R, 17.93, [4.4, 8.6, 12.8, 17.87], [55, 125, 55], top_z=19.0, davit=False, overhead_nps=12, feed_nps=6,
        line_end_x=R + 3.6, line_y=5.8, seg=36, line_angle=180.0, overhead_top=False)
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=[]))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-.87, .92, -2.98), (-10.66, 1.04), 37.27)
P.finish(ASSET, b, {
    "semantic": "distillation_column", "scenario": "gitex-02", "name": "Second distillation column, dressed (fictional)",
    "frame": "Blender X = -(x+19.42), Y = -(z-41.32), Z = y (Codex plant frame); placed with yaw 180",
    "envelope_over_original": {"original_r": 1.52, "original_dressing_max_r": 2.10, "jacket_r": R, "original_top": 19.0, "top": 19.0},
    "qa": {"Top of left tower": [-19.42, 19.0, 41.32]},
    "placement": place, "notes": "Envelope column; the original tower stays inside it (nothing hidden)."},
    box=(13.0, 11.0, 19.06), diag=(15, 28), tris=(20000, 60000),
    views=[ref, ("hero", V((12, 18, 12)), V((0, 0, 9)), 35)])
