"""gx.wastewater.bridge_dressing - dressing for the rotating "Peripheral-drive scraper bridge" of clarifier CL-02 (gitex-12).

PARENTED ASSET. Frame = the bridge transform itself ("Wastewater environment/Coastal works/Bridge track zero-bearing
datum/Peripheral-drive scraper bridge"): Blender X = bridge local X (the arm, centre column -> rim, 8.382 m),
Blender Y = bridge local Z (across the walkway), Blender Z = bridge local Y (up; z 0 = deck centre = world 0.825).
Place with parent = that path, position [0, 0, 0], yaw 0: it then rotates with the bridge.

Fitted around the existing Codex bridge (kept; CoastalWaterworks.cs): deck 0.78 x 0.1 (x -0.07..8.452), handrail posts
every 0.838 m at y +-0.38 (to z 0.89), chords at z -0.39 / 0.46 / 0.89, shallow truss under the deck, drive cabinet at
the centre end (x -0.175..0.495, y -0.505..0.025), sludge scraper (blue blade) under water, end carriage box
(x 8.142..8.622, y +-0.275) and the rotating traction wheel (x 8.28..8.49, r 0.24) which is left fully clear.
The bridge turns towards local -Y (leading side) at 0.23 deg/s.

Added (typical half-bridge for a 17 m peripheral-drive clarifier):
  * 30 mm bar grating walkway panels (1 m) on the deck with 100 mm toe boards;
  * two C460 side girders (toes outwards) with web stiffeners at every post, end cross beam at the rim end, cross
    beams under the deck (avoiding the scraper drop arm);
  * X-bracing (50 x 8 flats with gussets) in every handrail panel, so the sides read as a 1.3 m deep truss;
  * centre end closing rail behind the drive cabinet; cabinet door, handle, pilot lamps, stop button, warning sign;
  * peripheral drive: helical-bevel gear motor (blue) with terminal box on the end carriage, cable down the girder;
  * cable ladder with cables along the trailing (+Y) girder;
  * surface scum skimmer on the leading (-Y) side: 4.0 m blade (r 2.44..6.23 from the centre, world 0.025..0.265,
    i.e. just dipping into the 0.06 water), stiffener angle, three hanger/brace pairs from the girder.
Clearances: lowest fixed part swept by the bridge is the feedwell rim (world 0.30, r <= 2.03) and the scum-box beach
(r >= 6.40); the skimmer stays inside r 2.44..6.23, girders bottom at world 0.415.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import _clarifier_ctx as C
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.wastewater.bridge_dressing"
rlib.reset()
b = rlib.Builder(ASSET)
R = 8.382
NODES = [i * R / 10 for i in range(11)]
GALV, GRAT, BLUE, YEL, BLK, SS, GREY = ("galvanized_steel", "steel_grating", "painted_steel_blue", "painted_steel_yellow",
                                        "black_plastic", "brushed_steel", "painted_steel_grey")

# ------------------------------------------------------------------------------------------------ walkway
x = .52
while x < 8.09:
    x1 = min(x + 1.0, 8.10)
    b.box(((x + x1) / 2, 0, .065), (x1 - x - .006, .704, .03), GRAT)
    x = x1
for s in (-1, 1):
    b.box(((.52 + 8.10) / 2, s * .356, .1), (8.10 - .52, .006, .1), GALV)

# ------------------------------------------------------------------------------------------------ side girders, stiffeners, cross beams
X0, X1 = -.12, 8.12
for s in (-1, 1):
    b.box(((X0 + X1) / 2, s * .43, -.18), (X1 - X0, .01, .46), GALV)                       # web
    for z0, z1 in ((.03, .05), (-.41, -.39)):
        b.box(((X0 + X1) / 2, s * .4775, (z0 + z1) / 2), (X1 - X0, .105, z1 - z0), GALV, bevel=.002)   # flanges, toes out
    for xn in NODES[1:]:
        if xn > X1 - .05:
            continue
        b.box((xn, s * .48, -.18), (.01, .09, .42), GALV)
    for zb in (-.30, -.06):
        for xb in (.4, 4.0, 7.7):
            P.hex_nut(b, (xb, s * .435, zb), (0, s, 0), .016)
b.box((X1 + .01, 0, -.18), (.02, 1.06, .46), GALV)                                         # end cross beam
b.box((X0 - .01, 0, -.18), (.02, 1.06, .46), GALV)
for xn in (NODES[1], NODES[3], NODES[5], NODES[7], NODES[9]):
    b.i_beam((xn, -.425, -.135), (xn, .425, -.135), .15, .075, .006, .009, GALV)

# ------------------------------------------------------------------------------------------------ X-bracing in the handrail planes
for s in (-1, 1):
    y = s * .412
    for xa, xb in zip(NODES, NODES[1:]):
        for za, zb in ((.07, .86), (.86, .07)):
            a = V((xa + .03, y, za)); c = V((xb - .03, y, zb))
            d = c - a
            ang = math.atan2(d.z, d.x)
            b.box((a + c) / 2, (d.length, .008, .05), GALV, rot=Euler((0, -ang, 0)))
    for xn in NODES:
        for zn in (.07, .86):
            b.box((xn, s * .406, zn), (.14 if 0 < xn < R - .01 else .08, .004, .12), GALV)

# ------------------------------------------------------------------------------------------------ centre end: closing rail, cabinet face
for z, r in ((.46, .024), (.89, .024)):
    b.tube_path([(0, -.38, z), (-.24, -.38, z), (-.24, .38, z), (0, .38, z)], r, GALV, bend_radius=.08, segments=10)
for yy in (-.38, .38, 0):
    b.cylinder((-.24, yy, .04), (-.24, yy, .89), .018, GALV, segments=8)
b.box((-.24, 0, .095), (.006, .76, .1), GALV)
F = .025                                                                                    # cabinet +Y face
b.box((.16, F + .002, .44), (.6, .004, .68), GREY)
b.box((.16, F + .005, .44), (.56, .003, .64), "painted_steel")
b.box((-.09, F + .012, .44), (.03, .02, .16), BLK)                                          # handle
for i, m in enumerate(("painted_steel_green", "painted_steel_red", "emissive_white")):
    b.cylinder((.25 + i * .07, F + .006, .70), (.25 + i * .07, F + .02, .70), .014, m, segments=10)
b.cylinder((.36, F + .006, .58), (.36, F + .03, .58), .03, YEL, segments=12)
b.cylinder((.36, F + .03, .58), (.36, F + .05, .58), .022, "painted_steel_red", segments=12)
P.warning_sign(b, (.16, F + .006, .30), (0, 1, 0), size=.16, kind="electric")
for xx in (.0, .32):
    P.hinge(b, (-.14 + xx * 0, F + .01, .25 + xx * 1.2), length=.08, r=.007)

# ------------------------------------------------------------------------------------------------ peripheral drive on the end carriage
gx0, gx1 = 8.15, 8.27
b.box(((gx0 + gx1) / 2, 0, .17), (gx1 - gx0, .30, .27), BLUE, bevel=.012)                  # gearbox
b.cylinder(((gx0 + gx1) / 2, -.15, .19), ((gx0 + gx1) / 2, -.20, .19), .10, BLUE, segments=24)   # motor flange
b.cylinder(((gx0 + gx1) / 2, -.20, .19), ((gx0 + gx1) / 2, -.44, .19), .095, BLUE, segments=24)  # motor body
for k in range(12):
    a = 2 * math.pi * k / 12
    b.box(((gx0 + gx1) / 2 + math.cos(a) * .097, -.32, .19 + math.sin(a) * .097), (.012, .22, .012), BLUE)   # cooling fins
b.cylinder(((gx0 + gx1) / 2, -.44, .19), ((gx0 + gx1) / 2, -.52, .19), .09, BLUE, segments=24, r2=.075)  # fan cowl
b.box(((gx0 + gx1) / 2, -.30, .31), (.1, .12, .06), BLUE, bevel=.005)                      # terminal box
P.cable_gland(b, ((gx0 + gx1) / 2 - .05, -.30, .31), (-1, 0, 0), r=.008)
for s in (-1, 1):
    for t in (-1, 1):
        P.hex_nut(b, ((gx0 + gx1) / 2 + s * .04, t * .12, .035), (0, 0, 1), .014)
b.cylinder(((gx0 + gx1) / 2, 0, .305), ((gx0 + gx1) / 2, 0, .33), .03, GREY, segments=10)  # breather
b.tube_path([((gx0 + gx1) / 2 - .06, -.30, .31), (7.9, -.30, .31), (7.9, -.30, .12), (7.9, -.44, .12), (7.9, -.44, -.08)],
            .012, BLK, bend_radius=.05, segments=8)

# ------------------------------------------------------------------------------------------------ cable ladder on the trailing girder
TY0, TY1, TZ = .52, .72, -.16
for xb in [NODES[1] + 1.676 * k for k in range(5)]:
    b.box((xb, (.435 + TY1) / 2, TZ - .02), (.04, TY1 - .435, .04), GALV)
for yy in (TY0, TY1):
    b.box(((.3 + 7.9) / 2, yy, TZ + .03), (7.6, .012, .06), GALV)
for k in range(26):
    xr = .35 + k * .3
    b.box((xr, (TY0 + TY1) / 2, TZ + .006), (.025, TY1 - TY0, .012), GALV)
for yy, r in ((.57, .014), (.61, .011), (.65, .016)):
    b.cylinder((.3, yy, TZ + .012 + r), (7.9, yy, TZ + .012 + r), r, BLK, segments=8)

# ------------------------------------------------------------------------------------------------ scum skimmer (leading side)
XA, YA, XB, YB = 2.2, -1.05, 6.2, -.62
ZT, ZBOT = -.56, -.80


def yblade(x):
    return YA + (x - XA) * (YB - YA) / (XB - XA)


ang = math.atan2(YB - YA, XB - XA)
L = math.hypot(XB - XA, YB - YA)
mid = V(((XA + XB) / 2, (YA + YB) / 2, (ZT + ZBOT) / 2))
b.box(mid, (L, .006, ZT - ZBOT), GALV, rot=Euler((0, 0, ang)))
with b.frame(W.fm(V(((XA + XB) / 2, (YA + YB) / 2, ZT)), z=(0, 0, 1), x=(math.cos(ang), math.sin(ang), 0))):
    b.angle((L / 2, -.003, -.05), (-L / 2, -.003, -.05), .05, .005, GALV, up=(0, 0, 1))
    for k in range(5):
        xs = -L / 2 + L * (k + .5) / 5
        b.box((xs, .02, -.12), (.006, .04, .24), GALV)                          # blade stiffeners (trailing face)
for xh in (2.6, 4.2, 5.8):
    yb = yblade(xh)
    top = V((xh, -.48, -.41)); bot = V((xh, yb + .02, ZT))
    d = bot - top
    q = d.normalized().to_track_quat("Z", "X")
    b.box((top + bot) / 2, (.05, .05, d.length + .02), GALV, rot=q)
    top2 = V((xh + .45, -.48, -.41))
    d2 = bot - top2
    b.box((top2 + bot) / 2, (.04, .04, d2.length + .02), GALV, rot=d2.normalized().to_track_quat("Z", "X"))
    b.box((xh, -.48, -.414), (.12, .1, .008), GALV)
    b.box((xh + .45, -.48, -.414), (.1, .1, .008), GALV)

# ------------------------------------------------------------------------------------------------ finish + context views
views = [("ref_camera", (-3.60, -8.836, .633), (-3.60, -8.836 + 10, .633 - 2.09), 16.1),
         ("side_lead", (4.2, -7.5, .4), (4.2, 0, -.1), 28),
         ("walkway", (-.8, .25, 1.2), (6.0, 0, .1), 30),
         ("rim_end", (7.0, -2.2, .7), (8.3, 0, .05), 28),
         ("centre_end", (1.4, 1.6, .9), (0, -.2, .3), 30)]
man = P.finish(ASSET, b, {"semantic": "clarifier bridge dressing (gitex-12), parented to the rotating bridge",
                          "frame": "bridge local: X arm, Y = Unity local Z, Z = Unity local Y; deck centre z 0 (world 0.825)"},
               box=(8.8, 1.9, 2.0), tris=(5000, 60000), views=views, ground_z=-.80)


def ctx(cb):
    C.tank_in_bridge(cb)
    C.bridge(cb)


W.ctx_previews(ASSET, ctx, views, size=(1400, 700), z_shift=C.DECK)
