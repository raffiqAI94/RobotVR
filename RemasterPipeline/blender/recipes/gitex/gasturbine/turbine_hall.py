"""gx.gasturbine.turbine_hall - gas turbine / generator enclosure building for GITEX sector gitex-05 (fictional).

Skins the package enclosure that is part of "Gas turbine environment/GT02 HRSG and package" (Codex part
GT02_HRSG_and_package, origin (-7, 0, 22), yaw 45: Clad box centre (2.0, 2.7, 2.8), size 9.8 x 4.95 x 11.75).
Built in that part's frame turned +90 deg so the asset front (+Y) is the road side (Codex local +x):
Blender X = -z, Y = x, Z = y (Codex local). The integrator hides the whole "GT02 HRSG and package" renderer and
places this asset together with gx.gasturbine.hrsg (which carries the rest of that renderer).

Footprint: the original box (Codex x -2.9..6.9, z -3.075..8.675) except the last 0.98 m at the HRSG end (stops at
Codex z 7.70, 4 cm short of the HRSG casing). The filter house (gx.gasturbine.filter_house) overlaps the SW end as in
the original layout; its silencer duct lands on this roof (eaves 5.20 m).
Design (reference 05_gas_turbine_power_plant.png, beige profiled-sheet building): concrete upstand and apron kerb;
ivory trapezoidal cladding with corner and base flashings; low duo-pitch roof (5 deg) with ridge capping, eaves
gutters and downpipes; road side: double personnel door with canopy and light, equipment roller shutter, two
intake louvres, a window, wall-mounted ladder cable tray on brackets with a riser into the roof, junction boxes,
signs, wall lights; SW end: louvre and door; roof: enclosure ventilation fans with cowls, turbine ventilators,
a vent stack with rain hood, roof walkway handrail. Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix, Euler

ASSET = "gx.gasturbine.turbine_hall"
FRAME = G.CodexFrame((-7.0, 0.0, 22.0), 45.0, 90.0)
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector

X0, X1 = -7.70, 3.075            # Codex z 7.70 .. -3.075
Y0, Y1 = -2.9, 6.9               # Codex x -2.9 .. 6.9 (front = road side)
ZB, ZE = .25, 5.20               # upstand top, eaves
PITCH = math.radians(5)
YR = (Y0 + Y1) / 2
ZRIDGE = ZE + (Y1 - Y0) / 2 * math.tan(PITCH)
WALL = G.IVORY
L = X1 - X0
W = Y1 - Y0

# ---------------------------------------------------------------------------------------------- base
b.box(((X0 + X1) / 2, (Y0 + Y1) / 2, (ZB - P.EMBED) / 2), (L + .3, W + .3, ZB + P.EMBED), G.CONC, bevel=.02)
b.box(((X0 + X1) / 2, Y1 + .75, (.12 - P.EMBED) / 2), (L + .3, 1.2, .12 + P.EMBED), G.CONC, bevel=.01)       # apron strip
b.box(((X0 + X1) / 2, Y1 + 1.4, (.18 - P.EMBED) / 2), (L + .3, .15, .18 + P.EMBED), "concrete_kerb", bevel=.01)

# ---------------------------------------------------------------------------------------------- walls
# inner structure box (closed) + profiled skins on all four sides
b.box(((X0 + X1) / 2, (Y0 + Y1) / 2, (ZB + ZE) / 2), (L - .1, W - .1, ZE - ZB), G.GREY)
G.corrugated(b, (X0, Y1 - .05, ZB), (1, 0, 0), L, ZE - ZB, WALL, normal=(0, 1, 0))
G.corrugated(b, (X1, Y0 + .05, ZB), (-1, 0, 0), L, ZE - ZB, WALL, normal=(0, -1, 0))
G.corrugated(b, (X1 - .05, Y1, ZB), (0, -1, 0), W, ZE - ZB, WALL, normal=(1, 0, 0))
G.corrugated(b, (X0 + .05, Y0, ZB), (0, 1, 0), W, ZE - ZB, WALL, normal=(-1, 0, 0))
# gable triangles (flat, above the eaves) on both ends
for x in (X1 - .05, X0 + .05):
    M = Matrix(((0, 0, 1, x - .02), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    with b.frame(M):
        b.prism([(Y0, ZE), (Y1, ZE), (YR, ZRIDGE)], 0, .04, WALL)
# base flashing and corner flashings
for (c, s) in ((((X0 + X1) / 2, Y1 - .01, ZB + .06), (L + .02, .07, .12)), (((X0 + X1) / 2, Y0 + .01, ZB + .06), (L + .02, .07, .12)),
               ((X1 - .01, (Y0 + Y1) / 2, ZB + .06), (.07, W + .02, .12)), ((X0 + .01, (Y0 + Y1) / 2, ZB + .06), (.07, W + .02, .12))):
    b.box(c, s, WALL)
for (x, y, n1, n2) in ((X0, Y1, (0, 1, 0), (-1, 0, 0)), (X1, Y1, (0, 1, 0), (1, 0, 0)), (X1, Y0, (0, -1, 0), (1, 0, 0)), (X0, Y0, (0, -1, 0), (-1, 0, 0))):
    G.flashing_corner(b, (x, y, ZB), ZE - ZB, n1, n2, size=.15, mat=WALL)

# ---------------------------------------------------------------------------------------------- roof
RO = .25                                                   # eaves overhang
for s in (-1, 1):
    ye = Y1 + RO if s > 0 else Y0 - RO
    run = abs(ye - YR)
    ang = -s * PITCH
    M = Matrix.Translation(V(((X0 + X1) / 2, (YR + ye) / 2, (ZRIDGE + ZE - RO * math.tan(PITCH)) / 2 + .06))) @ Euler((ang, 0, 0)).to_matrix().to_4x4()
    with b.frame(M):
        b.box((0, 0, -.04), (L + .3, run / math.cos(PITCH), .08), G.GREY)
        G.corrugated(b, ((L + .3) / 2, -run / 2 / math.cos(PITCH), 0), (-1, 0, 0), L + .3, run / math.cos(PITCH), "galvanized_steel",
                     normal=(0, 0, 1), pitch=.25, depth=.035, v=(0, 1, 0) if s > 0 else (0, 1, 0))
b.box(((X0 + X1) / 2, YR, ZRIDGE + .1), (L + .32, .4, .05), G.GALV)                        # ridge capping
for s in (-1, 1):                                                                      # eaves gutters + downpipes
    ye = Y1 + RO + .08 if s > 0 else Y0 - RO - .08
    b.box(((X0 + X1) / 2, ye, ZE - .02), (L + .3, .16, .14), G.GALV)
    for x in ((X0 + .25, 2.5) if s > 0 else (X0 + .6, -3.5, 2.6)):     # clear of doors, louvres and the tray riser
        yd = ye - s * .02
        b.tube_path([(x, yd, ZE - .09), (x, yd, ZE - .3), (x, (Y1 + .06) if s > 0 else (Y0 - .06), ZE - .55), (x, (Y1 + .06) if s > 0 else (Y0 - .06), .35),
                     (x, (Y1 + .25) if s > 0 else (Y0 - .25), .12)], .05, G.GALV, bend_radius=.12, segments=12)
        for z in (1.2, 3.0, 4.5):
            b.box((x, (Y1 + .03) if s > 0 else (Y0 - .03), z), (.12, .06, .03), G.GALV)

# ---------------------------------------------------------------------------------------------- road side (front, +Y)
# layout along X (visible part -7.7 .. 1.9; the filter house covers the rest): roller shutter -7.2..-3.8, louvre A
# -3.7..-2.1 (Z 3.1..4.3) over a window, double door -1.97..0.03 with canopy, louvre B -0.2..1.4, junction box 1.65,
# cable tray on brackets at 4.9 m with a riser into the roof at X 1.86.
FW = Y1 - .018                                            # front sheet crest (sheet valleys at Y1 - .05)
G.roller_shutter(b, (-5.5, FW, ZB), (0, 1, 0), w=3.2, h=3.6)
for x in (-7.35, -3.65):
    P.bollard(b, x, Y1 + .5, .12, 1.1, r=.0841, bands=((.85, .08), (.98, .08)))
G.door(b, (-.97, FW, ZB), (0, 1, 0), w=1.8, h=2.4, leaves=2, leaf_mat=G.GREY, frame_mat=G.GREY)
for x in (-2.9, .6):
    P.louvre(b, (x, FW, 3.7), (0, 1, 0), 1.6, 1.2, mat=G.GREY, pitch=.06, depth=.08, frame=.05, angle=40)
    b.box((x, FW + .1, 3.7 + .66), (1.75, .2, .05), G.GREY)
# window under louvre A
b.box((-2.9, FW + .02, 1.9), (1.25, .05, 1.0), G.GREY)
b.box((-2.9, FW + .045, 1.9), (1.12, .01, .87), "glass")
b.box((-2.9, FW + .08, 1.38), (1.35, .14, .04), G.GREY)
b.box((-2.12, FW + .04, 1.4), (.12, .08, .12), G.RED, bevel=.008)                 # fire alarm call point
P.warning_sign(b, (.35, FW, 1.7), (0, 1, 0), size=.3, kind="electric")
P.text_plate(b, (-.95, FW + .001, 3.55), (0, 1, 0), 1.1, .28, lines=2, border_mat=G.RED)
# wall-mounted ladder cable tray at 4.9 m on brackets (knee braces start above the shutter coil box)
TZ = 4.9
TY = FW + .35
for x in [X0 + .45 + i * 1.5 for i in range(7)]:
    b.box((x, FW + .2, TZ - .05), (.05, .4, .05), G.GALV)
    G.angle_brace(b, (x, FW + .005, TZ - .4), (x, FW + .36, TZ - .07), .04, .005, G.GALV, up=(1, 0, 0))
    b.box((x, FW + .02, TZ - .25), (.12, .04, .4), G.GALV)
G.ladder_tray(b, (X0 + .2, TY, TZ - .02), (1.6, TY, TZ - .02), width=.45, cables=4)
G.ladder_tray(b, (1.86, TY, TZ - .22), (1.86, TY, ZRIDGE - .05), width=.45, cables=3)
b.box((1.86, TY, ZE + .1), (.6, .5, .06), G.GALV)
# junction box with conduit up to the tray, wall lights
b.box((1.65, FW + .1, 1.55), (.45, .2, .55), G.GREY, bevel=.01)
b.cylinder((1.65, FW + .1, 1.82), (1.65, FW + .1, TZ - .02), .02, G.GALV, segments=10)
b.cylinder((1.65, FW + .1, 1.28), (1.65, FW + .1, ZB + .1), .02, G.GALV, segments=10)
for x in (-1.0, -7.55):
    G.wall_light(b, (x, FW, 4.25), (0, 1, 0))

# ---------------------------------------------------------------------------------------------- SW end (X1) and back (Y0)
EW = X1 - .018
G.door(b, (EW, -1.2, ZB), (1, 0, 0), w=1.0, h=2.2, leaf_mat=G.GREY, frame_mat=G.GREY)
P.louvre(b, (EW, .8, 3.4), (1, 0, 0), 1.6, 1.2, mat=G.GREY, pitch=.06, depth=.08, frame=.05)
G.wall_light(b, (EW, -1.2, 4.5), (1, 0, 0))
BW = Y0 + .018
G.door(b, (-5.0, BW, ZB), (0, -1, 0), w=1.0, h=2.2, leaf_mat=G.GREY, frame_mat=G.GREY)
for x in (-2.0, 1.2):
    P.louvre(b, (x, BW, 3.3), (0, -1, 0), 1.6, 1.2, mat=G.GREY, pitch=.06, depth=.08, frame=.05)

# ---------------------------------------------------------------------------------------------- roof equipment


def roof_z(y):
    return ZE + (abs(Y1 - YR) - abs(y - YR)) * math.tan(PITCH) + .1


# enclosure ventilation fans (axial fan in a square cowl with a rain hood) on curbs
for x in (-6.3, -4.3):
    y = YR + 1.8
    z0 = roof_z(y) - .1
    b.box((x, y, z0 + .15), (1.5, 1.5, .4), G.GREY)
    b.box((x, y, z0 + .55), (1.3, 1.3, .5), G.GREY, bevel=.02)
    b.cylinder((x, y, z0 + .8), (x, y, z0 + 1.35), .5, G.GREY, segments=32)
    b.lathe([(.5, 0), (.55, .0), (.55, .06), (.5, .06)], G.GREY, segments=32, base=(x, y, z0 + 1.32), caps=False)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        G.member(b, (x + .4 * math.cos(a), y + .4 * math.sin(a), z0 + 1.35), (x + .4 * math.cos(a), y + .4 * math.sin(a), z0 + 1.7), .04, G.GALV)
    b.lathe([(.75, 0), (.6, .2), (0, .32)], G.GREY, segments=32, base=(x, y, z0 + 1.68), caps=False)
    b.box((x + .7, y, z0 + .55), (.12, .3, .3), "painted_steel_blue", bevel=.01)
# turbine (spinning ball) ventilators along the back slope
for x in (-6.5, -4.5, -2.5, -.5, 1.5):
    y = YR - 2.2
    z0 = roof_z(y) - .1
    b.cylinder((x, y, z0 - .02), (x, y, z0 + .25), .2, G.GALV, segments=20)
    b.lathe([(.32, 0), (.34, .08), (.34, .25), (.3, .35), (.18, .44), (0, .47)], G.GALV, segments=24, base=(x, y, z0 + .25))
    for k in range(12):
        a = 2 * math.pi * k / 12
        b.box((x + .345 * math.cos(a), y + .345 * math.sin(a), z0 + .42), (.012, .1, .3), G.GALV, rot=Euler((0, 0, a + .5)))
# GT enclosure vent stack with rain hood
VX, VY = -2.4, YR + 2.2
z0 = roof_z(VY) - .1
b.box((VX, VY, z0 + .2), (1.0, 1.0, .4), G.GREY)
b.box((VX, VY, z0 + 1.6), (.8, .8, 2.4), G.GREY, bevel=.01)
for z in (z0 + .9, z0 + 1.8, z0 + 2.7):
    b.box((VX, VY, z), (.84, .84, .06), G.GREY)
b.box((VX, VY, z0 + 3.0), (1.3, 1.3, .08), G.GREY, rot=Euler((0, math.radians(8), 0)))
for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
    G.member(b, (VX + i * .35, VY + j * .35, z0 + 2.75), (VX + i * .35, VY + j * .35, z0 + 2.97), .04, G.GALV)
# roof walkway rail along the front eave (fall protection) with a gate at the cable tray riser
G.rails(b, [(X0 + .3, Y1 - .35, roof_z(Y1 - .35)), (-1.45, Y1 - .35, roof_z(Y1 - .35))], height=1.1, toe=False)

# ---------------------------------------------------------------------------------------------- finish
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=["Gas turbine environment/GT02 HRSG and package"],
                                        note="package enclosure part; the rest of that renderer is gx.gasturbine.hrsg"))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-3.221, .92, .075), (-9.081, 5.356), 57.912)
road = G.world_view("road_side", FRAME, PIVOT, (6.0, 1.6, 12.0), (-1.0, 2.5, 21.0), 30)
P.finish(ASSET, b, {
    "semantic": "gas_turbine_enclosure_building", "scenario": "gitex-05", "name": "GT-02 turbine / generator hall (fictional)",
    "frame": "Blender X = -z, Y = x, Z = y of Codex part GT02_HRSG_and_package (origin (-7, 0, 22), yaw 45); asset placed with yaw 135",
    "placement": place,
    "notes": "Skins the package box of 'GT02 HRSG and package' (hide that renderer; gx.gasturbine.hrsg carries the HRSG/stacks)."},
    box=(12.6, 12.4, 9.0), diag=(10, 20), tris=(15000, 150000),
    views=[ref, road, ("hero", V((14, 16, 10)), V((0, 0, 2.5)), 35)])
