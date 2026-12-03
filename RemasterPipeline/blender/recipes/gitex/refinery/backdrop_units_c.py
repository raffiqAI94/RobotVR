"""gx.refinery.backdrop_units_c - distant reformer / fired heater unit with a guyed flare, gitex-02 horizon (fictional).
Box fired heater (16 x 8 x 12 m) with convection section and a 45 m red/white banded stack, two 22 m reactors in a
braced structure, exchangers, a pipe-rack segment and a 65 m guyed flare stack with tip and platform. <= 25k triangles.
Front +Y faces the camera (yaw 180). Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _backdrop as K
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector as V

ASSET = "gx.refinery.backdrop_units_c"
rlib.reset()
b = rlib.Builder(ASSET)
K.pad(b, -20, -10, 30, 16)
K.heater(b, 0, 0)
K.structure(b, 12, -3, 24, 9, [7.0, 14.0, 21.0], 2, 2, decks=[7.0, 14.0, 21.0])
K.column(b, 15, 0, 2.0, 25, [10, 17, 24], seg=20, mat=G.PIPE, davit=False)
K.column(b, 21, 6, 2.0, 25, [10, 17, 24], seg=20, mat=G.PIPE, davit=False)
for x in (-14, -8):
    K.hdrum(b, x, x + 5, 12.0, 1.2, .55, mat=G.GREY)
K.rack(b, -19, 29, 14.0, w=3.0, tiers=(4.5, 6.0), pipes=4)
K.pipe_run(b, [(15, 0, 25.3), (15, 0, 26.5), (8, 0, 26.5), (8, 0, 17.0)], .3, mat=G.CLAD)
G.member(b, (8, 0, 14.4), (8, 0, 17.0), .3, G.GREY)
K.flare(b, -30, -4, 65.0, r=.7, guy_r=14.0)
PIVOT = G.recentre(b)
P.finish(ASSET, b, {"semantic": "backdrop_process_unit", "scenario": "gitex-02", "name": "Distant reformer unit and flare (fictional)",
                    "pivot_shift": PIVOT, "notes": "Backdrop silhouette for 90-170 m; place with yaw 180."},
         box=(75, 45, 66), diag=(60, 110), tris=(5000, 25000),
         views=[("camera_far", V((10, 150, 2)), V((0, 0, 20)), 45), ("hero", V((70, 80, 45)), V((0, 0, 20)), 35)])
