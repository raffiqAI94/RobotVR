"""gx.wastewater.aeration_basin - dressing for one Codex aeration basin of gitex-12 ("Aeration banks, service road and
utility buildings": plinth 13.6 x 19 x 0.59 m, water 12.9 x 18.3 at 0.62, yellow rails on the long sides; all kept).
Frame: pivot = basin centre on the ground; Blender X = backdrop local x, Blender Y = backdrop local z (away from the
reference camera); place with the backdrop yaw 71.234.
Adds: precast coping on the long sides and the far end (0.36 m wide, top 0.70: 80 mm freeboard; the near 1 m of the
long sides is left bare so nothing reaches into clarifier CL-02 next to basin 3), a DN300 air header on 5 steel
supports on concrete pads outside the +X wall (top 1.21 m), rising from a grade sleeve (buried main from the blower
building) and closed by a blind flange; six DN150 inverted-U diffuser drop legs over the rail into the water, each with
a lever butterfly valve and a grooved coupling. Background asset (budget 25k).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "gx.wastewater.aeration_basin"
rlib.reset()
b = rlib.Builder(ASSET)
KERB, GALV, PIPE = "concrete_kerb", "galvanized_steel", "painted_steel_blue"
for s in (-1, 1):
    b.box((s * 6.65, (-8.5 + 9.53) / 2, .645), (.36, 9.53 + 8.5, .12), KERB, bevel=.01)
b.box((0, 9.35, .645), (13.66, .36, .12), KERB, bevel=.01)
HX, HZ, HR = 7.25, 1.05, P.OD[12] / 2
b.cylinder((HX, -8.2, HZ), (HX, 8.9, HZ), HR, PIPE, segments=24)
P.route(b, [(HX, -8.0, HZ), (HX, -8.9, HZ), (HX, -8.9, -.4)], nps=12, mat=PIPE, seg=24)
b.lathe([(HR + .13, -P.EMBED), (HR + .13, .05), (HR + .1, .085), (HR + .015, .095), (HR + .015, .06)], "concrete", segments=24, base=(HX, -8.9, 0), caps=False)
W.light_joint(b, (HX, -7.4, HZ), (0, 1, 0), HR, mat=PIPE, nb=12, seg=24)
W.light_joint(b, (HX, 8.9, HZ), (0, 1, 0), HR, mat=PIPE, nb=12, seg=24)
b.cylinder((HX, 8.92, HZ), (HX, 8.96, HZ), HR * 1.55 + .04, PIPE, segments=24)
for y in (-6, -3, 0, 3, 6):
    P.pedestal(b, HX, y, .4, .4, .15)
    b.box((HX, y, .16), (.22, .22, .02), GALV)
    b.box((HX, y, (.17 + HZ - HR - .02) / 2), (.1, .1, HZ - HR - .02 - .17), GALV)
    b.box((HX, y, HZ - HR - .015), (.36, .2, .02), GALV)
    b.torus((HX, y, HZ), (0, 1, 0), HR + .008, .006, GALV, segments=16, segments2=4, arc=math.pi, start=0, xdir=(1, 0, 0))
r6 = P.OD[6] / 2
for y in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5):
    P.route(b, [(HX, y, HZ + HR - .02), (HX, y, 1.95), (6.2, y, 1.95), (6.2, y, .3)], nps=6, mat=PIPE, seg=16, bend=.25)
    b.cylinder((HX, y, 1.38), (HX, y, 1.44), r6 + .055, "painted_steel_grey", segments=20)
    b.box((HX + .14, y, 1.41), (.14, .05, .05), "painted_steel_grey")
    b.box((HX + .3, y, 1.45), (.28, .025, .02), "painted_steel_red", rot=Euler((0, .2, 0)))
    W.victaulic(b, (6.2, y, 1.25), (0, 0, 1), r6)
P.finish(ASSET, b, {"semantic": "aeration basin edge, air header and drop legs (gitex-12 background)"}, box=(15.5, 19.6, 2.6), tris=(2000, 25000))
