"""kit.junction_box_stand - stainless field junction box (500 x 400 x 200) with hinged door, quarter-turn latches,
earth boss, tag plate and bottom gland plate with four cable glands, on a galvanized two-post strut stand
(41x41 lipped channel, base plates with anchor bolts on a concrete strip footing) with a sloped sunshade.
Armoured cables drop from the glands into conduit stubs cast in the footing. Front (+Y) is the access side.
Pivot: footing centre on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.junction_box_stand"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, SS = "galvanized_steel", "brushed_steel"
ZF = .12
XP = .32
ZTOP = 1.72

P.pedestal(b, 0, 0, 1.0, .42, ZF)
def zc(y):                     # underside of the sloped sunshade sheet (plane through (0.14, ZTOP + .005), fall 1:5 to +Y)
    return ZTOP + .005 - .2 * (y - .14) - .002
for x in (-XP, XP):
    top = P.base_plate(b, x, 0, ZF, .16, .16, t=.012, mat=GALV, bolt_d=.012, inset=.03, grout=.012)
    K.strut(b, (x, 0, top), (x, 0, zc(.0205)), GALV, open_dir=(0, 1, 0))
# horizontal struts in front of the posts (box mounting) and a top tie
YH = .041
for z in (.95, 1.25, 1.6):
    K.strut(b, (-XP - .06, YH, z), (XP + .06, YH, z), GALV, open_dir=(0, 1, 0))
    for x in (-XP, XP):
        b.cylinder((x, YH + .02, z), (x, YH + .026, z), .011, GALV, segments=6)          # bolt heads
        b.box((x, YH + .0215, z), (.04, .003, .04), GALV)                                   # square washers
# junction box
Y0 = YH + .0205 + .008
W, H, D = .5, .4, .2
ZB = 1.1
for z in (.95, 1.25):                                                                     # mounting lugs
    for x in (-.2, .2):
        b.box((x, Y0 - .004, z), (.05, .008, .04), SS, bevel=.002)
b.box((0, Y0 + D / 2, ZB), (W, D, H), SS, bevel=.01)
YD = Y0 + D
b.box((0, YD + .004, ZB), (W - .01, .008, H - .01), SS, bevel=.004)                     # door
b.box((0, YD + .0005, ZB), (W - .006, .001, H - .006), "black_plastic")                  # gasket line
for z in (ZB - .12, ZB + .12):
    b.cylinder((-W / 2 - .002, YD + .002, z - .04), (-W / 2 - .002, YD + .002, z + .04), .008, SS, segments=10)
for z in (ZB - .1, ZB + .1):
    b.cylinder((W / 2 - .04, YD + .008, z), (W / 2 - .04, YD + .02, z), .012, "black_plastic", segments=12)
    b.box((W / 2 - .04, YD + .021, z), (.004, .002, .018), SS)
P.nameplate(b, (-.05, YD + .008, ZB + .13), (0, 1, 0), w=.14, h=.05)
b.box((W / 2 + .012, Y0 + D * .7, ZB - .12), (.024, .03, .03), SS, bevel=.003)              # earth boss
P.hex_nut(b, (W / 2 + .024, Y0 + D * .7, ZB - .12), (1, 0, 0), .012, "copper")
b.cylinder((-.2, Y0 + D / 2, ZB - H / 2), (-.2, Y0 + D / 2, ZB - H / 2 - .015), .008, SS, segments=8)    # breather
# gland plate + glands; cables down into conduit stubs in the footing
b.box((.05, Y0 + D / 2, ZB - H / 2 - .003), (.38, .14, .006), SS, bevel=.002)
for x in (-.1, 0, .1, .2):
    gz = ZB - H / 2 - .006
    P.cable_gland(b, (x, Y0 + D / 2, gz), (0, 0, -1), r=.012)
    b.cylinder((x, Y0 + D / 2, gz - .036), (x, Y0 + D / 2, ZF + .2), .0115, "black_plastic", segments=10)
    b.cylinder((x, Y0 + D / 2, ZF - .01), (x, Y0 + D / 2, ZF + .2), .019, GALV, segments=12)
    b.cylinder((x, Y0 + D / 2, ZF + .2), (x, Y0 + D / 2, ZF + .215), .022, "black_plastic", segments=12)
# sunshade: sloped sheet with folded edges on two cantilever brackets
for x in (-XP, XP):
    K.flat_bar(b, (x, .0205, zc(.0205) - .02), (x, .38, zc(.38) - .02), .04, .006, GALV, normal=(1, 0, 0))
    K.flat_bar(b, (x, .0205, ZTOP - .3), (x, .3, zc(.3) - .035), .03, .006, GALV, normal=(1, 0, 0))
with b.frame(rlib.frame_matrix((0, .14, ZTOP + .005), z=(0, .2, 1), x=(1, 0, 0))):
    b.box((0, 0, 0), (.8, .56, .003), GALV)
    b.box((0, .28, -.015), (.8, .003, .03), GALV)
    b.box((0, -.28, -.015), (.8, .003, .03), GALV)
    for s in (-1, 1):
        b.box((s * .4, 0, -.015), (.003, .56, .03), GALV)

P.finish(ASSET, b, {"semantic": "junction_box_stand", "name": "Junction box stand", "scenario": "kit",
                    "orientation": "access side +Y", "notes": "Stainless JB on galvanized strut stand with sunshade; cables into conduit stubs."},
         box=(1.05, .75, 1.85), diag=(2.0, 2.4), tris=(2000, 12000),
         colliders=[("footing", (0, 0, .035), (1.0, .42, .17)), ("stand", (0, .12, 1.0), (.8, .3, 1.6))],
         views=K.views((1.0, .7, 1.8), extra=[("close_box", Vector((.55, 1.1, 1.45)), Vector((0, .2, 1.05)), 40),
                                               ("close_glands", Vector((.6, .8, .45)), Vector((0, .15, .75)), 40)]))
