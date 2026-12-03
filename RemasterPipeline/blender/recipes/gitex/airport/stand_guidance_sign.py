"""gx.airport.stand_guidance_sign - stand entry guidance (docking guidance display) on a post, no text.

Galvanized column (0.27 m) on a flanged base and concrete pad, display housing 1.70 x 0.95 x 0.42 m at 5.0-5.95 m
(typical apron docking-guidance unit mounted for a pilot eye height of ~3-5 m), dark display window with an
abstract amber/white LED field (blank, no characters), sun hood, laser/IR scanner pod below, service ladder hooks,
cable conduit. Faces +Y (towards the parking aircraft). Pivot: column centre on grade.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector

V = Vector
ASSET = "gx.airport.stand_guidance_sign"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, GREY, DARK, GLASS = "galvanized_steel", "painted_steel_charcoal", "black_plastic", "glass"
b.box((0, 0, .1), (.9, .9, .3), "concrete", bevel=.02)
b.box((0, 0, .265), (.5, .5, .03), GALV, bevel=.004)
for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
    P.anchor_bolt(b, (i * .19, j * .19, .28), .024, proj=.06, double=True)
ZT = 5.0
b.cylinder((0, 0, .28), (0, 0, ZT - .05), .135, GALV, segments=24)
b.box((0, 0, ZT - .02), (.6, .3, .06), GALV)
for s in (-1, 1):
    b.box((s * .2, -.05, ZT - .25), (.012, .25, .4), GALV)
# housing
HW, HH, HD = 1.70, .95, .42
zc = ZT + .03 + HH / 2
b.box((0, -.05, zc), (HW, HD, HH), GREY, bevel=.03)
b.box((0, HD / 2 - .05 + .004, zc + .08), (HW - .2, .01, HH - .38), DARK)              # display window
b.box((0, HD / 2 - .05 + .011, zc + .08), (HW - .24, .004, HH - .42), GLASS)
for i in range(7):                                                                    # abstract LED rows (blank)
    for j in range(3):
        b.box((-.55 + i * .18, HD / 2 - .05 + .012, zc + .02 + j * .09), (.12, .003, .02), "painted_steel_yellow" if j else "emissive_white")
b.box((0, HD / 2 + .12, zc + HH / 2 - .02), (HW + .04, .36, .03), GREY)                # sun hood
for s in (-1, 1):
    b.box((s * (HW / 2), HD / 2 + .12, zc + HH / 2 - .12), (.03, .36, .2), GREY)
b.box((0, .1, ZT - .02 + .0), (.42, .28, .02), GREY)
b.box((0, .16, zc - HH / 2 - .1), (.36, .22, .2), GREY, bevel=.02)                      # scanner pod
b.box((0, .272, zc - HH / 2 - .1), (.26, .006, .12), GLASS)
b.box((-HW / 2 + .2, -.27, zc), (.25, .02, .4), GALV)                                   # access door hinge plate
K.conduit(b, [(.14, -.05, ZT - .2), (.17, -.05, ZT - 1.0), (.17, -.05, .5), (.35, -.05, .28)], r=.02, grade=False)
P.finish(ASSET, b, {"semantic": "stand_guidance", "name": "Stand entry guidance display on a post", "scenario": "gitex-09",
                    "orientation": "display faces +Y", "notes": "Blank display, no characters."},
         box=(1.9, 1.0, 6.2), diag=(6.0, 7.0), tris=(500, 25000))
