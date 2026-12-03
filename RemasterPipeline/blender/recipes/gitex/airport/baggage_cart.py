"""gx.airport.baggage_cart - static covered baggage cart (static scenery; the animated Codex dollies stay as they are).

Steel deck 1.40 x 2.60 m at 0.52 m on four 0.40 m pneumatic wheels (front axle on a turntable), drawbar with ring eye
and rear tow hitch, corner posts and mid posts to a ribbed composite roof at 2.05 m, end gates, side curtains rolled
up on the -X side and hanging closed on the +X side, rubber corner bumpers, reflectors. No branding.
Frame: pivot = footprint centre on the ground, +Y = drawbar (front).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector, Euler

V = Vector
ASSET = "gx.airport.baggage_cart"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, CH, NAVY, RUB, DARK = "galvanized_steel", "painted_steel_charcoal", "painted_steel_navy", "rubber", "black_plastic"
WR = .2
DW, DL, ZD = 1.40, 2.60, .52
for y in (-.85, .85):
    for x in (-.56, .56):
        P.wheel(b, (x, y, WR), (1, 0, 0), WR * 2, .12, rim_mat=GALV, lugs=14)
    b.cylinder((-.6, y, WR), (.6, y, WR), .025, CH, segments=10)
    b.box((0, y, .31), (.3, .2, .2), CH)
b.box((0, .85, .43), (.42, .42, .04), CH)                     # turntable
for x in (-.5, .5):
    b.channel((x, -1.3, .45), (x, 1.3, .45), .1, .05, .005, CH)
b.box((0, 0, ZD - .02), (DW, DL, .04), GALV, bevel=.006)     # deck
for k in range(9):
    b.box((-.6 + k * .15, 0, ZD + .004), (.03, DL - .06, .008), GALV)      # deck ribs
for s in (-1, 1):
    b.box((s * (DW / 2 - .02), 0, ZD + .04), (.04, DL, .08), GALV)
# posts, roof frame, ribbed roof
POSTS = [(-DW / 2 + .03, -DL / 2 + .03), (DW / 2 - .03, -DL / 2 + .03), (-DW / 2 + .03, DL / 2 - .03), (DW / 2 - .03, DL / 2 - .03),
         (-DW / 2 + .03, 0), (DW / 2 - .03, 0)]
ZR = 2.0
for x, y in POSTS:
    b.box((x, y, (ZD + ZR) / 2), (.05, .05, ZR - ZD), GALV)
for s in (-1, 1):
    b.box((s * (DW / 2 - .03), 0, ZR), (.05, DL, .05), GALV)
    b.box((0, s * (DL / 2 - .03), ZR), (DW, .05, .05), GALV)
b.box((0, 0, ZR + .05), (DW + .1, DL + .1, .05), NAVY, bevel=.015)
for k in range(7):
    b.box((0, -DL / 2 + .2 + k * (DL - .4) / 6, ZR + .085), (DW + .06, .04, .03), NAVY)
# end gates (bars)
for s in (-1, 1):
    y = s * (DL / 2 - .03)
    for z in (ZD + .35, ZD + .7):
        b.cylinder((-DW / 2 + .03, y, z), (DW / 2 - .03, y, z), .018, GALV, segments=10)
# curtains: +X side hanging closed (folded panel), -X side rolled up under the roof
for k in range(10):
    y = -DL / 2 + .1 + k * (DL - .2) / 9
    b.box((DW / 2 + .015, y, (ZD + .1 + ZR - .04) / 2), (.02, (DL - .2) / 9 + .01, ZR - .14 - ZD), NAVY, rot=Euler((0, 0, math.radians(8 if k % 2 else -8))))
b.cylinder((-DW / 2 - .06, -DL / 2 + .05, ZR - .12), (-DW / 2 - .06, DL / 2 - .05, ZR - .12), .07, NAVY, segments=16)
for y in (-.8, 0, .8):
    b.torus((-DW / 2 - .06, y, ZR - .12), (0, 1, 0), .075, .008, DARK, segments=16, segments2=4)
# drawbar + ring, rear hitch, bumpers, reflectors
for s in (-1, 1):
    b.cylinder((s * .2, 1.0, .38), (0, 1.85, .32), .025, CH, segments=10)
b.torus((0, 1.93, .3), (0, 0, 1), .06, .015, CH, segments=16, segments2=6)
b.cylinder((0, 1.6, .33), (0, 1.6, 0), .015, CH, segments=8)
b.box((0, 1.6, .005), (.08, .08, .01), CH)
b.box((0, -1.27, .44), (1.06, .06, .1), CH)                  # rear cross member
b.box((0, -1.36, .42), (.2, .18, .08), CH)
b.cylinder((0, -1.4, .36), (0, -1.4, .5), .018, GALV, segments=8)
for sx in (-1, 1):
    for sy in (-1, 1):
        b.box((sx * (DW / 2 - .02), sy * (DL / 2 + .02), ZD - .02), (.1, .06, .1), RUB, bevel=.01)
        b.box((sx * (DW / 2 - .1), sy * (DL / 2 + .002), ZD - .08), (.06, .01, .03), "painted_steel_red" if sy < 0 else "painted_steel")
OFF = K.recenter(b)                                    # pivot = footprint centre (contract)
P.finish(ASSET, b, {"pivot_offset_from_design_origin": [round(OFF.x, 3), round(OFF.y, 3)], "semantic": "baggage_cart", "name": "Covered baggage cart (static)", "scenario": "gitex-09",
                    "orientation": "drawbar +Y", "notes": "Static scenery cart; not the animated Codex dollies."},
         box=(1.7, 4.0, 2.25), diag=(3.5, 5.0), tris=(2000, 60000))
