"""gx.refinery.backdrop_units_a - distant crude/vacuum unit silhouette for the gitex-02 horizon (fictional).
Two towers (4.4 m x 44 m, 3.2 m x 34 m) with platform rings, overhead lines, a 3-level open structure with drums,
exchangers and a fin-fan bank on top, grade exchangers and a pipe-rack segment. <= 25k triangles.
Front +Y faces the camera (yaw 180). Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _backdrop as K
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector as V

ASSET = "gx.refinery.backdrop_units_a"
rlib.reset()
b = rlib.Builder(ASSET)
K.pad(b, -24, -12, 24, 16)
K.column(b, -14, 2, 2.2, 44, [6 + 5 * k for k in range(8)], ladder_a=math.pi / 2)
K.column(b, -5, 7, 1.6, 34, [6 + 5 * k for k in range(6)], ladder_a=math.pi / 2 + .5)
K.structure(b, 2, -8, 20, 6, [6.0, 12.0, 18.0], 3, 2)
K.finfan(b, 2.5, -7.5, 19.5, 5.5, 18.04, fans_x=3, fans_y=2)
K.hdrum(b, 4, 12, 2.5, 13.8, 1.4, base=12.0)
K.hdrum(b, 13, 19, -4, 13.2, 1.0, mat=G.CLAD, base=12.0)
for y in (-6.5, -3.5, 0.5):
    K.hdrum(b, 4, 11, y, 7.0, .55, mat=G.GREY, base=6.0)
for x in (-18, -12, -6):
    K.hdrum(b, x, x + 6.5, 11.5, 1.3, .6, mat=G.GREY)
K.pipe_run(b, [(-14, 2, 44.3), (-14, 2, 46.0), (-8, 2, 46.0), (-8, 2, 24.0), (3.0, 2, 24.0), (3.0, 2, 20.9)], .45, mat=G.CLAD)
K.pipe_run(b, [(-5, 7, 34.3), (-5, 7, 35.5), (3.5, 7, 35.5), (3.5, 5.0, 35.5), (3.5, 5.0, 20.9)], .35, mat=G.CLAD)
G.member(b, (-8.0, 2, 0.0), (-8.0, 2, 23.6), .35, G.GREY)
K.rack(b, -23, 23, 14.0, w=4.0, tiers=(5.0, 6.8), pipes=5)
PIVOT = G.recentre(b)
P.finish(ASSET, b, {"semantic": "backdrop_process_unit", "scenario": "gitex-02", "name": "Distant crude unit (fictional)",
                    "pivot_shift": PIVOT, "notes": "Backdrop silhouette for 90-170 m; place with yaw 180."},
         box=(50, 32, 50), diag=(40, 80), tris=(5000, 25000),
         views=[("camera_far", V((10, 120, 2)), V((0, 0, 18)), 50), ("hero", V((60, 70, 40)), V((0, 0, 15)), 35)])
