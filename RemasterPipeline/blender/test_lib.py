import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlib
from mathutils import Vector
a = rlib.args()
rlib.calibration(a.out / "calibration_1m")
rlib.reset()
b = rlib.Builder("libtest")
b.tube_path([(0, 0, .6), (2, 0, .6), (2, 1.5, .6), (2, 1.5, 2.2)], .0846, "painted_steel_grey")
b.flange((0.02, 0, .6), (1, 0, 0), .0846, "galvanized_steel", "galvanized_steel")
b.i_beam((-.5, -1, 0), (-.5, -1, 2.5), .2, .1, .007, .011, "painted_steel_yellow", up=(1, 0, 0))
b.grating(-1, -.5, 1, .5, .4, "steel_grating")
b.handrail([(-1, .5, .4), (1, .5, .4)], "painted_steel_yellow")
b.box((0, -1.5, .1), (1.2, .8, .2), "concrete", bevel=.02)
o = b.build()
lods = rlib.make_lods(o)
m = rlib.export(a.out / "libtest", "libtest", lods, {"semantic": "test"})
rlib.preview(a.out / "libtest", "libtest", lods)
print("LIBTEST", m["size"], {k: v["triangles"] for k, v in m["objects"].items()})
