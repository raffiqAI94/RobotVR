"""kit.safety_bollard - surface-mounted steel pipe bollard (DN150, 168.3 mm OD) 1.0 m high, safety yellow with two
black band markings, domed cap, gusseted base plate with four anchor bolts on a chamfered round concrete collar.
Pivot: centre of the base on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.safety_bollard"
rlib.reset()
b = rlib.Builder(ASSET)
Y = "painted_steel_yellow"
R = P.OD[6] / 2
ZC = .05                    # collar top
ZP = ZC + .02               # base plate top

b.lathe([(.26, -P.EMBED), (.26, ZC - .015), (.245, ZC), (0, ZC)], "concrete", segments=40, caps=False)
b.box((0, 0, ZC + .01), (.3, .3, .02), Y, bevel=.003)
for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
    P.anchor_bolt(b, (i * .11, j * .11, ZP), .016, proj=.045)
for k in range(4):                       # gussets on the diagonals, between the bolts
    a = math.pi / 4 + k * math.pi / 2
    with b.frame(rlib.frame_matrix((0, 0, ZP), z=(-math.sin(a), math.cos(a), 0), x=(math.cos(a), math.sin(a), 0))):
        b.prism([(R - .002, 0), (.145, 0), (.145, .012), (R - .002, .11)], -.005, .005, Y)
b.cylinder((0, 0, ZP - .002), (0, 0, .965), R, Y, segments=40, caps=False)
b.lathe([(R, 0), (R + .002, .004), (R + .002, .012), (R * .85, .028), (R * .5, .038), (0, .041)], Y, segments=40, base=(0, 0, .959))
for z0 in (.72, .84):                    # band markings
    b.cylinder((0, 0, z0), (0, 0, z0 + .075), R + .0012, "black_plastic", segments=40, caps=False)
    b.torus((0, 0, z0), (0, 0, 1), R + .0008, .0012, "black_plastic", segments=40, segments2=4)
    b.torus((0, 0, z0 + .075), (0, 0, 1), R + .0008, .0012, "black_plastic", segments=40, segments2=4)
b.torus((0, 0, ZP + .004), (0, 0, 1), R + .002, .004, Y, segments=40, segments2=4)          # fillet weld

P.finish(ASSET, b, {"semantic": "safety_bollard", "name": "Safety bollard 1.0 m", "scenario": "kit",
                    "notes": "DN150 steel bollard, yellow with black bands, base plate + 4 anchors on concrete collar."},
         box=(.55, .55, 1.05), diag=(1.0, 1.4), tris=(500, 12000),
         colliders=[("body", (0, 0, .5), (.17, .17, 1.0))],
         views=K.views((.52, .52, 1.0), extra=[("close_base", Vector((.5, -.6, .45)), Vector((0, 0, .08)), 35)]))
