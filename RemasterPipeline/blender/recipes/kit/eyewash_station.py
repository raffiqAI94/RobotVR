"""kit.eyewash_station - combination emergency safety shower + eyewash: DN32 yellow-coated riser on a cast floor
flange with four anchor bolts on a concrete pad, supply entering from grade through a side tee, top arm with a
stay-open ball valve, pull rod and triangular handle, ABS shower head (~2.1 m), eyewash bowl (~1.0 m) with twin
spray heads, dust caps and a push-flag valve, waste tail to grade, green safety sign with white cross.
Arms run along +X (long axis X); the user stands under the head. Pivot: footprint centre on grade (recentred)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.eyewash_station"
rlib.reset()
b = rlib.Builder(ASSET)
Y, GALV, SS = "painted_steel_yellow", "galvanized_steel", "brushed_steel"
R32, R25 = P.OD[1.5] / 2 * .874, P.OD[1] / 2          # DN32 (42.2 OD), DN25
ZP = .08

P.pedestal(b, .17, 0, 1.05, .75, ZP, chamfer=.015)
# cast floor flange + anchor bolts
b.lathe([(.1, 0), (.1, .014), (.09, .02), (.04, .03), (.032, .07), (R32 + .002, .08)], Y, segments=28, base=(0, 0, ZP), caps=False)
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    P.anchor_bolt(b, (.075 * math.cos(a), .075 * math.sin(a), ZP + .014), .012, proj=.03, washer=False)
ZT = 2.26
b.cylinder((0, 0, ZP + .07), (0, 0, ZT), R32, Y, segments=20)
# supply from grade into a side tee
b.cylinder((0, 0, .26), (0, 0, .34), R32 + .006, Y, segments=20)
P.route(b, [(0, 0, .3), (-.3, 0, .3), (-.3, 0, ZP - .01)], r=R32, mat=Y, bend=.07, welds=False)
b.cylinder((-.3, 0, ZP), (-.3, 0, ZP + .012), .045, Y, segments=16)                 # escutcheon
# top: elbow + arm to the shower head with the stay-open valve and pull rod
XH = .62
P.route(b, [(0, 0, ZT - .05), (0, 0, ZT + .03), (XH, 0, ZT + .03), (XH, 0, ZT - .07)], r=R25, mat=Y, bend=.06, welds=False)
b.lathe([(R32 + .004, 0), (R32 + .004, .06), (0, .07)], Y, segments=20, base=(0, 0, ZT - .07))      # top cap/fitting
VX = .22
b.lathe([(R25 + .004, -.045), (.032, -.03), (.035, 0), (.032, .03), (R25 + .004, .045)], SS, segments=16, base=(VX, 0, ZT + .03), axis=(1, 0, 0), caps=False)
b.cylinder((VX, 0, ZT + .03), (VX, 0, ZT + .085), .009, SS, segments=8)
b.box((VX, .06, ZT + .09), (.02, .14, .012), Y, bevel=.003)                          # valve lever
rod_top = Vector((VX, .125, ZT + .09))
b.cylinder(rod_top + Vector((0, 0, .005)), (VX, .125, 1.72), .005, SS, segments=8)
b.tube_path([(VX, .125, 1.72), (VX - .09, .125, 1.58), (VX + .09, .125, 1.58), (VX, .125, 1.72)], .009, Y, bend_radius=.02, segments=8)
# shower head
b.cylinder((XH, 0, ZT - .07), (XH, 0, ZT - .1), .022, SS, segments=12)
b.lathe([(.022, 0), (.03, -.02), (.11, -.065), (.13, -.08), (.13, -.09), (.11, -.095), (0, -.095)], Y, segments=32, base=(XH, 0, ZT - .1))
for i in range(12):
    a = 2 * math.pi * i / 12
    b.cylinder((XH + .07 * math.cos(a), .07 * math.sin(a), ZT - .1951), (XH + .07 * math.cos(a), .07 * math.sin(a), ZT - .1965), .006, "black_plastic", segments=6)
# eyewash: supply arm, push-flag valve, bowl with twin heads and dust caps, waste tail to grade
ZE = .98
XB = .38
b.cylinder((0, 0, ZE - .14), (0, 0, ZE - .06), R32 + .006, Y, segments=20)
P.route(b, [(0, 0, ZE - .1), (XB, 0, ZE - .1), (XB, 0, ZE + .005)], r=.0107, mat=SS, bend=.04, welds=False)
b.lathe([(.012, -.035), (.025, -.02), (.027, 0), (.025, .02), (.012, .035)], SS, segments=16, base=(.17, 0, ZE - .1), axis=(1, 0, 0), caps=False)
b.cylinder((.17, 0, ZE - .1), (.17, .05, ZE - .1), .007, SS, segments=8)
b.box((.17, .055, ZE - .03), (.11, .006, .15), Y, bevel=.003)                            # push flag
b.lathe([(.035, 0), (.08, .015), (.13, .05), (.142, .07), (.138, .074), (.128, .066), (.075, .028), (.03, .018), (0, .018)], Y, segments=36, base=(XB, 0, ZE))
for dy in (-.055, .055):
    b.cylinder((XB, 0, ZE + .018), (XB, dy, ZE + .05), .006, SS, segments=8)
    b.cylinder((XB, dy, ZE + .05), (XB, dy, ZE + .085), .016, SS, segments=12)
    b.lathe([(.022, 0), (.022, .01), (.016, .02), (0, .022)], Y, segments=12, base=(XB, dy, ZE + .085))   # dust cap
P.route(b, [(XB + .07, 0, ZE + .015), (XB + .07, 0, .3), (XB + .07, 0, ZP - .01)], r=.0167, mat=Y, bend=.05, welds=False)
b.cylinder((XB + .07, 0, ZP), (XB + .07, 0, ZP + .012), .035, Y, segments=16)
b.box(((XB + .07) / 2, 0, .55), (XB + .07, .02, .012), GALV)                          # stay bracket riser -> waste tail
# green safety sign on the riser (facing +Y)
b.box((0, R32 + .012, 1.95), (.04, .02, .3), GALV)
b.box((0, R32 + .024, 1.95), (.3, .004, .3), "painted_steel_green", bevel=.002)
b.box((0, R32 + .0265, 1.95), (.06, .001, .2), "painted_steel")
b.box((0, R32 + .0265, 1.95), (.2, .001, .06), "painted_steel")

off = K.recenter(b)
P.finish(ASSET, b, {"semantic": "safety_shower_eyewash", "name": "Safety shower + eyewash", "scenario": "kit",
                    "orientation": "riser at -X, shower head and eyewash bowl towards +X; sign faces +Y",
                    "pivot_offset_applied_m": [round(off.x, 4), round(off.y, 4), 0],
                    "notes": "Combination safety shower / eyewash on floor flange with anchors, supply from grade, waste tail."},
         box=(1.15, .8, 2.45), diag=(2.5, 2.9), tris=(2500, 12000),
         colliders=[("unit", (off.x + .3, off.y, 1.15), (.8, .3, 2.3))],
         views=K.views((1.05, .75, 2.35), extra=[("close_eyewash", Vector((off.x + .9, off.y + .8, 1.45)), Vector((off.x + .38, off.y, 1.0)), 40),
                                                 ("close_head", Vector((off.x + 1.1, off.y + .9, 1.9)), Vector((off.x + .4, off.y, 2.1)), 40)]))
