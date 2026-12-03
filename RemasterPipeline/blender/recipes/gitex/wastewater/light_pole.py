"""gx.wastewater.light_pole - 8 m galvanised street/area lighting column with a single 1.3 m bracket and a flat LED
luminaire (fictional, unbranded). Pivot = pole centre on the ground; the bracket and lamp point along +Y (front).
Concrete pad 0.6 x 0.6 (top 0.15), 300 mm base plate with four M20 anchors and nuts, tapered octagonal shaft
(170 -> 76 mm), hand-hole door at 0.6 m, LED head 0.62 x 0.28 m tilted 5 deg, emissive lens (EN 40 style column).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "gx.wastewater.light_pole"
rlib.reset()
b = rlib.Builder(ASSET)
GALV = "galvanized_steel"
P.pedestal(b, 0, 0, .6, .6, .15)
b.box((0, 0, .16), (.3, .3, .02), GALV, bevel=.003)
for i in (-1, 1):
    for j in (-1, 1):
        P.anchor_bolt(b, (i * .11, j * .11, .17), .02, washer=False)
b.cylinder((0, 0, .17), (0, 0, 8.0), .085, GALV, segments=8, r2=.038)
b.cylinder((0, 0, .17), (0, 0, .4), .095, GALV, segments=8, r2=.085)
b.box((0, -.08, .65), (.07, .025, .3), GALV, bevel=.004)                      # hand-hole door
b.cylinder((0, 0, 8.0), (0, 0, 8.03), .045, GALV, segments=8)
b.tube_path([(0, 0, 7.6), (0, .25, 7.85), (0, 1.3, 7.98)], .03, GALV, bend_radius=.3, segments=8)
with b.frame(W.fm((0, 1.45, 7.96), z=(0, math.sin(math.radians(5)), math.cos(math.radians(5))), x=(1, 0, 0))):
    b.box((0, 0, 0), (.28, .62, .08), "painted_steel_grey", bevel=.012)
    for k in range(6):
        b.box((0, -.25 + k * .1, .05), (.24, .012, .03), "painted_steel_grey")    # heat-sink fins
    b.box((0, 0, -.042), (.22, .5, .006), "emissive_white")
P.finish(ASSET, b, {"semantic": "area lighting column 8 m (gitex-12)"}, box=(.7, 2.1, 8.3), tris=(500, 5000))
