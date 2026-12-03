"""gx.desal.trench_drain - 5.8 m floor trench drain section for the gitex-11 RO hall (fictional).

Frame: Blender X along the trench, pivot = section centre on the hall datum (Unity y 0; the polished floor top is 0.03).
Place at (-1.12, 0, -3.1 + 5.8 k), k = 0..9, yaw 90, over the Codex trench strip (its dark strip is hidden; its cross
bars stay under the new grating, top 0.063 < 0.064). 500 mm channel: dark liner, galvanised edge angles
(40 x 40 x 6) with floor flanges, six 30 mm bar-grating covers (top 0.070) with 4 mm joints and lifting slots.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib

ASSET = "gx.desal.trench_drain"
rlib.reset()
b = rlib.Builder(ASSET)
L = 5.8
b.box((0, 0, .0325), (L, .50, .003), "painted_steel_charcoal")
for s in (-1, 1):
    b.box((0, s * .253, .051), (L, .006, .042), "galvanized_steel")
    b.box((0, s * .278, .033), (L, .044, .006), "galvanized_steel", bevel=.001)
    b.box((0, s * .27, .068), (L, .03, .004), "galvanized_steel")
n = 6
pl = L / n
for k in range(n):
    xc = -L / 2 + pl * (k + .5)
    b.box((xc, 0, .067), (pl - .004, .496, .006), "steel_grating")
    for s in (-1, 1):
        b.box((xc + s * pl * .3, 0, .0705), (.08, .02, .001), "black_plastic")
P.finish(ASSET, b, {"semantic": "trench drain 5.8 m section (gitex-11)"}, box=(5.9, .7, .1), tris=(50, 3000), ground_z=.03)
