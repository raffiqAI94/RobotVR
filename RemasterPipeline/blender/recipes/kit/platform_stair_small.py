"""kit.platform_stair_small - 2.0 (X) x 1.5 (Y) m access platform, grating deck at 1.2 m (30x5 bearing bars at
30 mm pitch) on a C150 perimeter frame with a mid joist, four SHS100 legs on base plates with anchor bolts on
concrete pedestals, flat-bar X bracing on the long sides and diagonal bracing on the short side, a 45 degree stair
(200 mm risers, grating treads with yellow nosings) rising along +X to the -X edge, handrails 1.1 m with knee rail
and 100 mm toe boards on all open platform edges, stair handrails both sides.
Pivot: footprint centre on grade (recentred: the stair makes the footprint asymmetric)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.platform_stair_small"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, Y = "galvanized_steel", "painted_steel_yellow"
X0, X1, Y0, Y1, ZD = -1.0, 1.0, -.75, .75, 1.2
ZFR = ZD - .03                 # frame top (grating sits on it)
HC = .15

# perimeter frame C150x75 (toes inward) + mid joist
def chan(a, c):
    b.channel(a, c, HC, .075, .007, GALV)
b.channel((X0, Y1, ZFR - HC / 2), (X1, Y1, ZFR - HC / 2), HC, .075, .007, GALV)      # toes -Y (inward)
b.channel((X1, Y0, ZFR - HC / 2), (X0, Y0, ZFR - HC / 2), HC, .075, .007, GALV)      # toes +Y
b.channel((X0, Y0 + .007, ZFR - HC / 2), (X0, Y1 - .007, ZFR - HC / 2), HC, .075, .007, GALV)   # toes +X
b.channel((X1, Y1 - .007, ZFR - HC / 2), (X1, Y0 + .007, ZFR - HC / 2), HC, .075, .007, GALV)   # toes -X
b.i_beam((0, Y0 + .007, ZFR - HC / 2), (0, Y1 - .007, ZFR - HC / 2), HC, .075, .006, .008, GALV)
b.grating(X0 + .004, Y0 + .004, X1 - .004, Y1 - .004, ZD, "steel_grating", pitch=.03)
# legs, base plates, pedestals
LX, LY = .95, .7
for x in (-LX, LX):
    for y in (-LY, LY):
        P.pedestal(b, x, y, .35, .35, .15)
        top = P.base_plate(b, x, y, .15, .2, .2, t=.015, mat=GALV, bolt_d=.016, inset=.03, grout=.02)
        b.box((x, y, (top + ZFR - HC) / 2), (.1, .1, ZFR - HC - top + .002), GALV, bevel=.006)
        b.box((x, y, ZFR - HC - .005), (.14, .14, .01), GALV)
# bracing (flat bar 60x8) with gusset plates
ZL, ZH = .45, ZFR - HC - .08
for y in (-LY, LY):
    yo = y + (.054 if y > 0 else -.054)
    K.flat_bar(b, (-LX + .05, yo, ZL), (LX - .05, yo, ZH), .06, .008, GALV, normal=(0, 1, 0))
    K.flat_bar(b, (-LX + .05, yo, ZH), (LX - .05, yo, ZL), .06, .008, GALV, normal=(0, 1, 0))
    for x in (-LX, LX):
        for z in (ZL, ZH):
            b.box((x + (.04 if x < 0 else -.04), yo, z), (.1, .008, .1), GALV)
K.flat_bar(b, (LX + .054, -LY + .05, ZL), (LX + .054, LY - .05, ZH), .06, .008, GALV, normal=(1, 0, 0))
for y, z in ((-LY, ZL), (LY, ZH)):
    b.box((LX + .054, y + (.04 if y < 0 else -.04), z), (.008, .1, .1), GALV)
# stair along +X to the -X platform edge, against the +Y side
YS = Y1 - .03 - .4 - .03
ZR = ZD
top = P.stair(b, (X0 + .03 - 1.2, YS, 0), ZR, (1, 0, 0), width=.8, rails=(False, False))
b.box((X0 - .05, YS, ZFR - .09), (.1, .9, .15), GALV, bevel=.004)       # landing trimmer connecting stringers to the frame
# stair handrails (posts on the stringers, rails die into the platform end posts)
h = .95
for yk in (YS - .43, YS + .43):
    q0 = Vector((X0 + .03 - 1.2, yk, .2)); q1 = Vector((X0 + .03, yk, ZD))
    for t in (0.0, .5):
        q = q0.lerp(q1, t)
        b.cylinder(q - Vector((0, 0, .06)), q + Vector((0, 0, h)), .0211, Y, segments=12)
    b.tube_path([q0 + Vector((0, 0, h)), q1 + Vector((0, 0, h))], .0211, Y, segments=12)
    b.tube_path([q0 + Vector((0, 0, h * .5)), q1 + Vector((0, 0, h * .5))], .019, Y, segments=12)
    b.lathe([(.0211, 0), (.0211, .01), (0, .02)], Y, segments=12, base=q0 + Vector((0, 0, h)))
# platform guard rails with toe boards (open edges), end posts at the stair heads
P.rail_posts(b, [(X0 + .03, YS - .43, ZD), (X0 + .03, Y0 + .03, ZD), (X1 - .03, Y0 + .03, ZD), (X1 - .03, Y1 - .03, ZD), (X0 + .03, Y1 - .03, ZD)],
             mat=Y, post_every=1.0)

off = K.recenter(b)
P.finish(ASSET, b, {"semantic": "access_platform", "name": "Platform with stair (small)", "scenario": "kit",
                    "orientation": "platform 2.0 x 1.5 at +X, stair rises along +X at the -X end on the +Y side",
                    "pivot_offset_applied_m": [round(off.x, 4), round(off.y, 4), 0],
                    "notes": "Deck 1.2 m, 45 deg stair with 200 mm risers, 1.1 m handrails + toe boards."},
         box=(3.4, 1.8, 2.4), diag=(3.8, 4.6), tris=(5000, 12000),
         colliders=[("platform", (off.x, off.y, ZD - .1), (2.0, 1.5, .2)), ("stair", (off.x - 1.6, off.y + YS, .6), (1.25, .9, 1.2))],
         views=K.views((3.2, 1.6, 2.3), centre=(0, 0, None), extra=[
             ("close_stair", Vector((off.x - 2.9, off.y + 1.6, 1.7)), Vector((off.x - 1.3, off.y + .3, .9)), 35),
             ("close_leg", Vector((off.x + 1.9, off.y - 1.6, .9)), Vector((off.x + .95, off.y - .7, .45)), 35)]))
