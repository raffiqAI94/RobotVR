"""gx.wastewater.storage_tank - 10 m x 7 m welded steel storage tank (treated-water / sludge holding), fictional.
Pivot = tank centre on the ground; the caged ladder and manway face +Y (front). API 650-style: ring-wall foundation
(r 5.3, 0.3 m), seven 1 m shell courses (painted ivory) with weld lines, 10 deg cone roof, top wind girder angle,
caged ladder to a roof landing with guard rail, roof vent, shell manway, two flanged nozzles, level gauge board.
Background asset (budget 25k).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "gx.wastewater.storage_tank"
rlib.reset()
b = rlib.Builder(ASSET)
R, H = 5.0, 7.0
IV, GALV, YEL = "painted_steel_ivory", "galvanized_steel", "painted_steel_yellow"
b.lathe([(R + .3, -P.EMBED), (R + .3, .26), (R + .27, .3), (R - .2, .3)], "concrete", segments=64, caps=False)
b.lathe([(R, .3), (R, .3 + H)], IV, segments=72, caps=False)
for k in range(1, 7):
    W.ring_tube(b, R + .001, .3 + k, .004, IV, step=.6, seg2=4)
for k in range(12):
    a = 2 * math.pi * (k + .5) / 12
    b.box((math.cos(a) * (R + .002), math.sin(a) * (R + .002), .3 + 3.5), (.004, .004, H), IV, rot=Euler((0, 0, a)))
rise = R * math.tan(math.radians(10))
b.lathe([(R + .05, .3 + H), (R + .05, .3 + H + .02), (.4, .3 + H + rise), (0, .3 + H + rise + .02)], IV, segments=72)
W.arc_band(b, R, R + .12, .3 + H - .25, .3 + H - .24 + .01, IV, step=.6)
b.cylinder((0, 0, .3 + H + rise), (0, 0, .3 + H + rise + .5), .2, GALV, segments=16)
b.lathe([(.32, 0), (.32, .05), (.22, .2), (0, .22)], GALV, segments=16, base=(0, 0, .3 + H + rise + .5))
W.light_ladder(b, (0, R + .35, 0), .3 + H, (0, -1, 0), width=.45, mat=GALV, cage=True, cage_from=2.4, ext=1.1, standoff=.33)
zt = .3 + H
b.box((0, R - .2, zt + .02), (1.4, 1.0, .04), "steel_grating")
W.light_rail(b, [(-.7, R + .3, zt + .04), (-.7, R - .7, zt + .04 + .1), (.7, R - .7, zt + .14), (.7, R + .3, zt + .04)], height=1.1, mat=YEL, post_every=.9)
with b.frame(W.fm((0, 0, 0), z=(0, 0, 1), x=(math.cos(math.radians(60)), math.sin(math.radians(60)), 0))):
    b.cylinder((R - .05, 0, .95), (R + .25, 0, .95), .32, IV, segments=24)
    b.cylinder((R + .25, 0, .95), (R + .3, 0, .95), .42, IV, segments=24)
    for k in range(16):
        a = 2 * math.pi * k / 16
        b.cylinder((R + .3, math.cos(a) * .38, .95 + math.sin(a) * .38), (R + .32, math.cos(a) * .38, .95 + math.sin(a) * .38), .012, GALV, segments=6)
for ang, z, r in ((115, .8, .11), (130, 6.6, .06)):
    with b.frame(W.fm((0, 0, 0), z=(0, 0, 1), x=(math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))):
        b.cylinder((R - .05, 0, z), (R + .35, 0, z), r, IV, segments=16)
        W.light_joint(b, (R + .35, 0, z), (1, 0, 0), r, mat=IV, nb=8, seg=16)
        b.cylinder((R + .37, 0, z), (R + .4, 0, z), r * 1.6, IV, segments=16)
with b.frame(W.fm((0, 0, 0), z=(0, 0, 1), x=(math.cos(math.radians(75)), math.sin(math.radians(75)), 0))):
    b.box((R + .12, 0, 3.8), (.04, .3, 6.0), "painted_steel", bevel=.005)
    for k in range(12):
        b.box((R + .145, 0, 1.0 + k * .5), (.01, .18, .02), "black_plastic")
    for z in (.9, 6.7):
        b.box((R + .06, 0, z), (.12, .06, .06), GALV)
P.finish(ASSET, b, {"semantic": "storage tank 10 m x 7 m (gitex-12 background)"}, box=(11.4, 11.4, 9.5), tris=(2000, 25000))
