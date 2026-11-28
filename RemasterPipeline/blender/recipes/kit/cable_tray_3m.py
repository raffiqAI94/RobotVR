"""kit.cable_tray_3m - 3.0 m galvanized ladder-type cable tray (600 wide, 100 mm C side rails with toes out,
C-rungs every 300 mm, splice plates at both ends for chaining) carrying four armoured cable bundles, on two
T-stands (H-section post on a base plate with anchor bolts on a concrete pad, strut cross arm with knee braces
and hold-down clips). Tray bottom 0.70 m above grade. Chain modules end to end along X.
Pivot: footprint centre on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.cable_tray_3m"
rlib.reset()
b = rlib.Builder(ASSET)
GALV = "galvanized_steel"
L, W, HR = 3.0, .6, .1
ZT = .70                       # tray bottom (top of cross arms)

# side rails: C100 x 25 x 2.5, toes outward
for s in (-1, 1):
    a, c = (-L / 2, s * W / 2, ZT + HR / 2), (L / 2, s * W / 2, ZT + HR / 2)
    if s < 0:
        a, c = c, a
    b.channel(a, c, HR, .025, .0025, GALV)
    for x in (-L / 2 + .07, L / 2 - .07):                                    # splice plates + bolts
        b.box((x, s * (W / 2 + .027), ZT + HR / 2), (.14, .003, .07), GALV, bevel=.001)
        for dx in (-.035, .035):
            for dz in (-.02, .02):
                b.cylinder((x + dx, s * (W / 2 + .0285), ZT + HR / 2 + dz), (x + dx, s * (W / 2 + .034), ZT + HR / 2 + dz), .006, GALV, segments=6)
# rungs: small C channels every 300 mm sitting on the bottom flanges
for i in range(10):
    x = -L / 2 + .15 + i * .3
    b.box((x, 0, ZT + .012), (.04, W - .005, .02), GALV, bevel=.002)
# cable bundles laid on the rungs
for y, r in ((-.21, .028), (-.13, .022), (-.06, .02), (.03, .03), (.12, .018), (.18, .018)):
    b.cylinder((-L / 2 + .004, y, ZT + .022 + r), (L / 2 - .004, y, ZT + .022 + r), r, "black_plastic", segments=12)
for x in (-.9, 0, .9):                                                         # cable ties
    b.box((x, -.065, ZT + .055), (.008, .28, .07), "black_plastic") if False else None
# T-stands
for x in (-1.0, 1.0):
    P.pedestal(b, x, 0, .4, .4, .1)
    top = P.base_plate(b, x, 0, .1, .22, .22, t=.015, mat=GALV, bolt_d=.016, inset=.035, grout=.012)
    zarm = ZT - .0205
    b.i_beam((x, 0, top), (x, 0, zarm - .0205 - .006), .1, .1, .006, .008, GALV, up=(0, 1, 0))
    b.box((x, 0, zarm - .0205 - .003), (.12, .12, .006), GALV)
    K.strut(b, (x, -W / 2 - .08, zarm), (x, W / 2 + .08, zarm), GALV, open_dir=(0, 0, 1))
    for s in (-1, 1):
        K.flat_bar(b, (x, 0, zarm - .32), (x, s * (W / 2 - .05), zarm - .025), .04, .006, GALV, normal=(1, 0, 0))
        b.box((x, s * (W / 2 + .03), ZT + .015), (.05, .03, .03), GALV, bevel=.002)        # hold-down clip
        b.cylinder((x, s * (W / 2 + .03), ZT + .03), (x, s * (W / 2 + .03), ZT + .042), .008, GALV, segments=6)

P.finish(ASSET, b, {"semantic": "cable_tray", "name": "Cable tray 3 m on stands", "scenario": "kit",
                    "orientation": "tray along X; chain modules end to end (splice plates at the ends)",
                    "notes": "Ladder tray with cables on two T-stands; tray bottom 0.70 m."},
         box=(3.05, .85, .9), diag=(3.0, 3.3), tris=(2000, 12000),
         colliders=[("tray", (0, 0, ZT + .05), (L, W + .05, .1)),
                    ("stand_a", (-1.0, 0, .35), (.4, .4, .7)), ("stand_b", (1.0, 0, .35), (.4, .4, .7))],
         views=K.views((L, .8, .85), extra=[("close_stand", Vector((1.7, -1.0, 1.25)), Vector((1.0, 0, .55)), 40)]))
