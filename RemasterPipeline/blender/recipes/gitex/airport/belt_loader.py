"""gx.airport.belt_loader - self-propelled baggage conveyor belt loader, boom raised to a narrow-body hold sill.

Low chassis 6.3 x 2.0 m on four 0.62 m wheels, open operator station with roof at the rear-left, engine cover and
fuel tank, 7.6 m conveyor boom (0.76 m belt) rising at ~16 deg towards +Y with side frames, rollers, belt cleats,
fold-down handrails, two hydraulic lift cylinders and a front pivot, rubber bumper pads and a stabiliser at the
aircraft end, beacon, lamps. Colours: yellow chassis, black belt, grey boom. No branding.
Frame: pivot = footprint centre on the ground, +Y = boom end (towards the aircraft hold door).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.airport.belt_loader"
rlib.reset()
b = rlib.Builder(ASSET)
YEL, CH, GREY, DARK, RUB, STEEL, GALV = ("painted_steel_yellow", "painted_steel_charcoal", "painted_steel_grey", "black_plastic",
                                         "rubber", "brushed_steel", "galvanized_steel")
WR = .31
for y in (-2.1, 1.9):
    for x in (-.86, .86):
        P.wheel(b, (x, y, WR), (1, 0, 0), WR * 2, .22, rim_mat=GREY, lugs=20)
    b.cylinder((-.9, y, WR), (.9, y, WR), .05, CH, segments=12)
# chassis
b.box((0, -.1, .62), (1.5, 6.0, .22), YEL, bevel=.03)
for s in (-1, 1):
    b.box((s * .75, -.1, .52), (.08, 6.1, .12), CH)
    for y in (-2.1, 1.9):                                       # wheel arches
        b.box((s * .86, y, .75), (.28, .9, .04), YEL, bevel=.01)
b.box((0, 3.0, .6), (1.7, .15, .25), DARK, bevel=.02)            # front bumper
b.box((0, -3.2, .6), (1.7, .15, .25), DARK, bevel=.02)           # rear bumper
# engine cover (rear right) and fuel tank
b.box((.35, -2.45, 1.05), (.85, 1.1, .7), YEL, bevel=.06)
P.louvre(b, (.776, -2.45, 1.1), (1, 0, 0), .8, .4, mat=YEL, pitch=.04, depth=.03)
b.cylinder((.55, -1.5, .62), (.55, -1.5, .95), .08, STEEL, segments=12)
# operator station (rear left): seat, steering column, dash, roof on 4 posts
b.box((-.45, -2.35, .86), (.6, .8, .3), CH, bevel=.03)           # seat base
b.box((-.45, -2.55, 1.15), (.5, .12, .45), DARK, bevel=.04)      # backrest
b.box((-.45, -2.3, 1.03), (.5, .5, .1), DARK, bevel=.03)         # cushion
b.cylinder((-.45, -1.75, .75), (-.45, -1.95, 1.35), .03, CH, segments=10)
b.torus((-.45, -1.97, 1.38), (0, -.3, 1), .18, .016, DARK, segments=24, segments2=6)
b.box((-.45, -1.62, 1.0), (.62, .22, .5), YEL, bevel=.03)        # dash
for x, y in ((-.78, -2.85), (-.12, -2.85), (-.78, -1.55), (-.12, -1.55)):
    b.box((x, y, 1.5), (.05, .05, 1.65), CH)
b.box((-.45, -2.2, 2.35), (.85, 1.5, .06), YEL, bevel=.02)       # roof
b.lathe([(0, 0), (.06, 0), (.06, .08), (.045, .13), (0, .14)], YEL, segments=16, base=(-.2, -2.6, 2.38))   # beacon
# conveyor boom: rear end low over the chassis, front end at hold-sill height (~2.45 m)
P0 = V((0, -1.35, 1.05)); P1 = V((0, 3.85, 2.55))
ax = (P1 - P0).normalized()
Lb = (P1 - P0).length
side = V((-1, 0, 0)); up = ax.cross(side).normalized()
M = Matrix(((ax.x, side.x, up.x, P0.x), (ax.y, side.y, up.y, P0.y), (ax.z, side.z, up.z, P0.z), (0, 0, 0, 1)))
BW = .76
with b.frame(M):
    for s in (-1, 1):
        b.box((Lb / 2, s * (BW / 2 + .06), 0), (Lb, .08, .22), GREY, bevel=.01)          # side frames
        b.box((Lb / 2, s * (BW / 2 + .06), .16), (Lb, .05, .1), GREY)                     # belt guide lip
        for k in range(6):                                                               # handrail posts + rail
            x = .6 + k * (Lb - 1.2) / 5
            b.box((x, s * (BW / 2 + .1), .55), (.035, .035, .7), YEL)
        b.box((Lb / 2, s * (BW / 2 + .1), .9), (Lb - 1.1, .04, .04), YEL)
    b.box((Lb / 2, 0, .06), (Lb - .1, BW, .02), DARK)                                     # belt top run
    b.box((Lb / 2, 0, -.08), (Lb - .1, BW, .02), DARK)                                    # bottom run
    for k in range(int(Lb / .35)):
        b.box((.2 + k * .35, 0, .075), (.03, BW - .04, .012), DARK)                      # cleats
    for x in (.05, Lb - .05):
        b.cylinder((x, -BW / 2, 0), (x, BW / 2, 0), .08, STEEL, segments=16)              # end rollers
    b.box((Lb + .1, 0, -.05), (.12, BW + .3, .25), RUB, bevel=.03)                       # aircraft-end bumper
    b.box((Lb - .3, 0, -.22), (.5, BW + .2, .1), GREY)
# hydraulic lift cylinders and pivot
for s in (-1, 1):
    a0 = V((s * .5, .9, .74)); a1 = P0 + ax * 3.7 + V((s * .5, 0, -.12))
    b.cylinder(a0, a0.lerp(a1, .55), .07, YEL, segments=16)
    b.cylinder(a0.lerp(a1, .5), a1, .035, STEEL, segments=12)
    b.box((s * .5, .9, .7), (.1, .2, .1), CH)
    b.box((s * .5, P0.y, P0.z - .2), (.1, .3, .4), CH)
b.cylinder((-.6, P0.y, P0.z - .1), (.6, P0.y, P0.z - .1), .05, STEEL, segments=12)
b.box((0, 2.75, .82), (.6, .2, .22), YEL)                                                 # front stabiliser
b.cylinder((0, 2.75, .72), (0, 2.75, .08), .05, STEEL, segments=12)
b.box((0, 2.75, .06), (.3, .3, .06), RUB)
for x in (-.6, .6):                                                                      # lamps
    b.box((x, 3.05, .72), (.16, .04, .1), "emissive_white")
    b.box((x, -3.25, .72), (.16, .04, .1), "painted_steel_red")
OFF = K.recenter(b)                                    # pivot = footprint centre (contract)
P.finish(ASSET, b, {"anchors": {"boom_tip": [round(c, 3) for c in (V((0, P1.y + .16, P1.z)) + OFF)]}, "pivot_offset_from_design_origin": [round(OFF.x, 3), round(OFF.y, 3)], "semantic": "belt_loader", "name": "Baggage belt loader", "scenario": "gitex-09",
                    "orientation": "boom end +Y (aircraft), operator station rear left",
                    "notes": "Boom raised to ~2.5 m (narrow-body bulk/forward hold sill)."},
         box=(2.2, 7.4, 3.3), diag=(7.0, 9.0), tris=(4000, 60000))
