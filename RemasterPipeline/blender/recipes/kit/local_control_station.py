"""kit.local_control_station - stainless steel local control station (start / stop push buttons with guards,
mushroom emergency stop on a yellow legend disc, run lamp, legend plates) on a galvanized DN50 post with a
U-bolted back plate and rain hood; armoured cable from the bottom gland to a rigid conduit clamped to the post and
into grade; post on a base plate with 4 anchor bolts on a concrete footing. Front (+Y) is the operator side.
Overall height 1.5 m. Pivot: footing centre on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "kit.local_control_station"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, SS = "galvanized_steel", "brushed_steel"
RP = P.OD[2] / 2
ZF = .15

P.pedestal(b, 0, 0, .4, .4, ZF)
top = P.base_plate(b, 0, 0, ZF, .22, .22, t=.016, mat=GALV, bolt_d=.016, inset=.035, grout=.015)
b.cylinder((0, 0, top), (0, 0, 1.45), RP, GALV, segments=20, caps=False)
b.lathe([(RP, 0), (RP + .004, .004), (RP + .004, .02), (RP * .6, .035), (0, .04)], GALV, segments=20, base=(0, 0, 1.45))
b.torus((0, 0, top + .004), (0, 0, 1), RP + .001, .004, GALV, segments=20, segments2=4)
# back plate with two U-bolts around the post
YB = RP + .003
b.box((0, YB + .003, 1.2), (.24, .006, .44), GALV, bevel=.002)
for z in (1.06, 1.34):
    b.torus((0, 0, z), (0, 0, 1), RP + .006, .005, GALV, segments=16, segments2=6, arc=math.pi, start=math.pi, xdir=(1, 0, 0))
    for s in (-1, 1):
        b.cylinder((s * (RP + .006), 0, z), (s * (RP + .006), YB + .02, z), .005, GALV, segments=8)
        P.hex_nut(b, (s * (RP + .006), YB + .006, z), (0, 1, 0), .01, GALV)
# enclosure
YE0, D = YB + .006, .13
YE1 = YE0 + D
ZE = 1.2
b.box((0, YE0 + D / 2, ZE), (.2, D, .3), SS, bevel=.008)
b.box((0, YE1 + .003, ZE), (.205, .006, .305), SS, bevel=.003)                       # lid
for x, z in ((-.09, ZE + .14), (.09, ZE + .14), (-.09, ZE - .14), (.09, ZE - .14)):
    b.cylinder((x, YE1 + .006, z), (x, YE1 + .01, z), .006, SS, segments=8)
for z in (ZE - .1, ZE + .1):                                                           # hinges
    b.cylinder((-.106, YE1 - .005, z - .03), (-.106, YE1 - .005, z + .03), .006, SS, segments=10)
YF = YE1 + .006
def button(x, z, mat, guard=True):
    b.cylinder((x, YF, z), (x, YF + .008, z), .021, "black_plastic", segments=16)
    b.cylinder((x, YF + .008, z), (x, YF + .016, z), .014, mat, segments=16)
    if guard:
        b.torus((x, YF + .012, z), (0, 1, 0), .02, .004, "black_plastic", segments=16, segments2=6, arc=math.pi, start=0, xdir=(0, 0, 1))
    b.box((x, YF + .001, z - .036), (.05, .002, .014), "black_plastic")
button(-.05, ZE + .075, "painted_steel_green")
button(-.05, ZE - .015, "painted_steel_red")
b.cylinder((.045, YF, ZE - .04), (.045, YF + .002, ZE - .04), .045, "painted_steel_yellow", segments=28)      # E-stop disc
b.cylinder((.045, YF + .002, ZE - .04), (.045, YF + .014, ZE - .04), .018, "black_plastic", segments=16)
b.lathe([(0, 0), (.032, 0), (.034, .01), (.03, .02), (0, .025)], "painted_steel_red", segments=24, base=(.045, YF + .014, ZE - .04), axis=(0, 1, 0))
b.cylinder((.045, YF, ZE + .085), (.045, YF + .01, ZE + .085), .019, "black_plastic", segments=16)              # run lamp
b.lathe([(.013, 0), (.013, .006), (.008, .011), (0, .012)], "emissive_white", segments=16, base=(.045, YF + .01, ZE + .085), axis=(0, 1, 0))
b.box((0, YF + .001, ZE + .128), (.12, .002, .022), "black_plastic")                   # tag plate
# rain hood fixed to the back plate
with b.frame(rlib.frame_matrix((0, YB + .006, ZE + .2), z=(0, .2, 1), x=(1, 0, 0))):
    b.box((0, .12, .0), (.26, .25, .004), SS, bevel=.0015)
for s in (-1, 1):
    with b.frame(rlib.frame_matrix((s * .129, 0, 0), z=(1, 0, 0), x=(0, 1, 0))):
        b.prism([(YB + .006, ZE + .2), (YB + .006 + .245, ZE + .151), (YB + .006 + .245, ZE + .12), (YB + .006, ZE + .14)], -.002, .002, SS)
# cable: gland at the bottom, armoured cable loop to a rigid conduit clamped to the post, conduit into grade
P.cable_gland(b, (0, YE0 + D / 2, ZE - .15), (0, 0, -1), r=.011)
XC = -(RP + .025)
b.tube_path([(0, YE0 + D / 2, ZE - .186), (0, YE0 + D / 2, ZE - .26), (XC, .02, ZE - .36), (XC, 0, ZE - .44)], .0105, "black_plastic", bend_radius=.06, segments=10)
b.cylinder((XC, 0, ZE - .46), (XC, 0, ZE - .435), .02, GALV, segments=12)                # conduit bush
K.conduit(b, [(XC, 0, ZE - .46), (XC, 0, .32), (-.34, 0, .32), (-.34, 0, -P.EMBED)], r=.0167, bend=.08)
for z in (.55, .85):                                                                     # conduit clamps to the post
    b.cylinder((XC, 0, z - .012), (XC, 0, z + .012), .0195, GALV, segments=12)
    b.box(((XC - .02 + 0) / 2 - .002, 0, z), (-XC - RP + .02 + .004, .03, .024), GALV)

P.finish(ASSET, b, {"semantic": "local_control_station", "name": "Local control station", "scenario": "kit",
                    "orientation": "operator side +Y", "notes": "Stainless push-button station on galvanized post, conduit to grade."},
         box=(.85, .5, 1.55), diag=(1.4, 1.9), tris=(1500, 12000),
         colliders=[("post", (0, 0, .75), (.12, .12, 1.5)), ("box", (0, .12, 1.2), (.26, .2, .4))],
         views=K.views((.7, .45, 1.5), extra=[("close_front", Vector((.25, .75, 1.35)), Vector((0, .15, 1.18)), 40),
                                               ("close_base", Vector((-.6, .7, .7)), Vector((-.15, 0, .3)), 35)]))
