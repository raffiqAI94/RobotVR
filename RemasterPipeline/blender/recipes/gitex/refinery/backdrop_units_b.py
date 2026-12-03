"""gx.refinery.backdrop_units_b - distant storage area silhouette for the gitex-02 horizon (fictional).
Two 14 m LPG spheres on legs, a 30 m x 14 m floating-roof tank with spiral stair and wind girder, two bullet
vessels, a 28 m column with platforms and a pipe-rack segment. <= 25k triangles.
Front +Y faces the camera (yaw 180). Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _backdrop as K
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector as V

ASSET = "gx.refinery.backdrop_units_b"
rlib.reset()
b = rlib.Builder(ASSET)
K.pad(b, -36, -22, 40, 18)
K.sphere(b, -24, 2, 7.0)
K.sphere(b, -6, 2, 7.0)
K.tank(b, 22, -4, 15.0, 14.0)
K.hdrum(b, -30, -12, -10.0, 2.6, 1.8)
K.hdrum(b, -30, -12, -14.5, 2.6, 1.8)
K.column(b, 4, 12, 1.5, 28, [5 + 5 * k for k in range(5)], ladder_a=math.pi / 2)
K.rack(b, -35, 38, 16.5, w=3.0, tiers=(4.5,), pipes=5)
PIVOT = G.recentre(b)
P.finish(ASSET, b, {"semantic": "backdrop_process_unit", "scenario": "gitex-02", "name": "Distant storage area (fictional)",
                    "pivot_shift": PIVOT, "notes": "Backdrop silhouette for 90-170 m; place with yaw 180."},
         box=(80, 45, 32), diag=(50, 100), tris=(5000, 25000),
         views=[("camera_far", V((10, 140, 2)), V((0, 0, 10)), 50), ("hero", V((70, 80, 40)), V((0, 0, 8)), 35)])
