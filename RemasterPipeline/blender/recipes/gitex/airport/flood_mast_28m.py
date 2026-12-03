"""gx.airport.flood_mast_28m - 28 m apron flood-light mast (high mast) with a lamp head cluster.

Tapered 16-sided galvanized shaft (0.80 m at the base, 0.30 m at the top) in three slip-jointed sections on a flanged
base with gussets, anchor bolts and a round concrete pile cap; hand-hole door with earth boss; mid-height CCTV / cable
crossarm (two dome cameras, junction box) at 14.65 m; head frame at 27.4 m (3.4 x 1.1 m SHS frame with a guard
rail) carrying ten LED floodlights (eight front, two back) tilted down, cable looms, red obstruction light and an
air terminal on top. Sizes after typical apron high masts (25-35 m, ICAO Annex 14 apron floodlighting practice).

Frame: pivot = mast centre on grade, +Y = main floodlight aim, crossarm along X.
gitex-09: replaces the Codex poles (x -45/-30/-15/0, z 52), yaw 0. The crossarm (2.1 x 0.56 x 0.34 m at 14.48-14.82 m)
encloses the Codex pole head box (1.8 x 0.43 x 0.12 m at 14.65 m), which stays merged in the apron renderer.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.airport.flood_mast_28m"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, GREY, GLASS, DARK = "galvanized_steel", "painted_steel_grey", "glass", "black_plastic"
N = 16
ST = math.pi / N

# foundation
b.lathe([(.95, -P.EMBED), (.95, .32), (.9, .38), (0, .38)], "concrete", segments=48)
b.lathe([(.66, .38), (.66, .42), (0, .42)], "concrete", segments=48)              # grout
ZB = .42
b.lathe([(.62, 0), (.62, .04), (0, .04)], GALV, segments=48, base=(0, 0, ZB))      # base flange
for k in range(12):
    a = 2 * math.pi * (k + .5) / 12
    P.anchor_bolt(b, (math.cos(a) * .53, math.sin(a) * .53, ZB + .04), .036, proj=.1, double=True)
    if k % 2 == 0:
        with b.frame(rlib.frame_matrix((math.cos(a) * .4, math.sin(a) * .4, ZB + .04), z=(-math.sin(a), math.cos(a), 0), x=(math.cos(a), math.sin(a), 0))):
            b.prism([(-.02, 0), (.2, 0), (.2, .03), (-.02, .38)], -.008, .008, GALV)
# shaft in three sections (16-sided taper) with slip joints
Z0 = ZB + .04
secs = [(Z0, 10.4, .40, .33), (10.2, 19.6, .335, .275), (19.4, 27.3, .28, .15)]
for z0, z1, r0, r1 in secs:
    b.lathe([(r0, 0), (r1, z1 - z0)], GALV, segments=N, start=ST, base=(0, 0, z0), caps=False)
    b.lathe([(r0 + .012, 0), (r0 + .012, .05), (r0, .08)], GALV, segments=N, start=ST, base=(0, 0, z0), caps=False)
b.lathe([(.15, 0), (0, 0)], GALV, segments=N, start=ST, base=(0, 0, 27.3), caps=False)
# hand-hole door (+Y) and earth boss
ap = .39 * math.cos(ST)
with b.frame(rlib.frame_matrix((0, ap - .005, 1.25), z=(0, 1, 0), x=(1, 0, 0))):
    b.box((0, 0, .008), (.22, .62, .016), GALV, bevel=.005)
    for t in (-.25, .25):
        b.cylinder((0, t, .016), (0, t, .026), .012, GALV, segments=8)
    b.box((0, -.0, .02), (.05, .12, .012), DARK)
b.box((ap + .02, 0, .9), (.05, .05, .05), GALV, bevel=.005)
b.tube_path([(ap + .045, 0, .9), (ap + .1, 0, .7), (ap + .2, 0, .385)], .006, "copper", bend_radius=.05, segments=8)
# mid-height CCTV / cable crossarm (encloses the Codex head box)
ZM = 14.65
b.box((0, 0, ZM), (2.1, .56, .34), GREY, bevel=.03)
b.box((0, 0, ZM - .24), (.8, .7, .14), GREY, bevel=.02)                              # clamp collar
for s in (-1, 1):
    b.box((s * .3, 0, ZM - .42), (.06, .5, .32), GREY)                                # collar gussets
    x = s * .92
    b.cylinder((x, .1, ZM - .17), (x, .1, ZM - .3), .03, GREY, segments=12)
    b.lathe([(.0, 0), (.09, 0), (.1, .05), (.08, .12), (0, .14)], GREY, segments=20, base=(x, .1, ZM - .3), axis=(0, 0, -1))   # dome camera
    b.lathe([(.07, .1), (.05, .14), (0, .15)], DARK, segments=16, base=(x, .1, ZM - .31), axis=(0, 0, -1))
b.box((.45, -.36, ZM - .02), (.42, .16, .5), GREY, bevel=.02)                          # junction box
b.tube_path([(.45, -.36, ZM - .27), (.45, -.36, ZM - .6), (.3, -.25, ZM - .9)], .015, DARK, bend_radius=.1, segments=8)

# head frame
ZH = 27.4
b.lathe([(.16, 0), (.16, .55), (.12, .6), (0, .62)], GALV, segments=20, base=(0, 0, ZH - .25))          # top spigot
FW, FD = 3.4, 1.1
for y in (-FD / 2, FD / 2):
    K.shs(b, (-FW / 2, y, ZH), (FW / 2, y, ZH), .1, GALV)
    K.shs(b, (-FW / 2, y, ZH + .9), (FW / 2, y, ZH + .9), .06, GALV)                  # guard rail
for x in (-FW / 2, -FW / 4, 0, FW / 4, FW / 2):
    K.shs(b, (x, -FD / 2, ZH), (x, FD / 2, ZH), .08 if abs(x) < FW / 2 else .1, GALV)
for x in (-FW / 2, -.6, .6, FW / 2):
    for y in (-FD / 2, FD / 2):
        K.shs(b, (x, y, ZH + .05), (x, y, ZH + .87), .05, GALV)
b.grating(-FW / 2 + .05, -FD / 2 + .05, FW / 2 - .05, FD / 2 - .05, ZH + .06, "steel_grating", bar=.005, pitch=.06, cross=.2, depth=.025)
for s in (-1, 1):                                                                       # knee braces to the shaft
    K.shs(b, (s * .14, 0, ZH - 1.4), (s * 1.2, 0, ZH - .05), .07, GALV)
    K.shs(b, (0, s * .14, ZH - 1.0), (0, s * .5, ZH - .05), .06, GALV)
b.lathe([(.2, 0), (.2, .25), (0, .25)], GALV, segments=20, base=(0, 0, ZH - 1.5))       # brace collar


def flood(c, aim_down, face):
    """LED floodlight: finned die-cast housing, glass, U-yoke on a bracket hanging below/above the frame rail."""
    yaw = 0 if face > 0 else math.pi
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(-aim_down, 4, "X")
    with b.frame(M):
        b.box((0, 0, 0), (.56, .12, .44), GREY, bevel=.02)
        b.box((0, .065, 0), (.5, .012, .38), GLASS, bevel=.004)
        b.box((0, .06, 0), (.52, .006, .4), "brushed_steel")
        for i in range(9):
            b.box((-.24 + i * .06, -.09, 0), (.012, .07, .4), GREY)
        b.box((0, .1, .23), (.56, .1, .01), GREY)                                       # visor
    for s in (-1, 1):
        b.cylinder((c[0] + s * .27, c[1], c[2]), (c[0] + s * .315, c[1], c[2]), .035, GALV, segments=12)     # pivot knob
        b.box((c[0] + s * .3, c[1], c[2] + .14), (.015, .045, .3), GALV)                                     # yoke arm
    b.box((c[0], c[1], c[2] + .26), (.64, .05, .04), GALV)
    b.box((c[0], c[1] - .02 * face, c[2] + .17), (.04, .04, .18), GALV)


for row, zz in ((0, ZH - .45), (1, ZH - 1.05)):
    for x in (-1.25, -.42, .42, 1.25):
        c = (x + (.2 if row else 0) * (1 if x < 0 else -1), FD / 2 + .1, zz)
        b.box((c[0], (FD / 2 + c[1]) / 2, (zz + .26 + ZH) / 2), (.05, c[1] - FD / 2 + .08, ZH - zz - .26), GALV)  # hanger
        flood(c, math.radians(32 if row else 22), 1)
for x in (-.9, .9):
    c = (x, -FD / 2 - .1, ZH - .45)
    b.box((c[0], -FD / 2 - .05, (ZH - .45 + .26 + ZH) / 2), (.05, .18, .19), GALV)
    flood(c, math.radians(28), -1)
# cable looms from the frame into the spigot
for x in (-1.0, 1.0):
    b.tube_path([(x, FD / 2 - .05, ZH - .08), (x * .3, .2, ZH - .1), (0, .17, ZH - .3)], .018, DARK, bend_radius=.2, segments=8)
# obstruction light + air terminal
b.cylinder((0, 0, ZH + .37), (0, 0, ZH + .62), .03, GALV, segments=10)
b.lathe([(.0, 0), (.09, 0), (.09, .05), (.07, .14), (0, .17)], "painted_steel_red", segments=20, base=(0, 0, ZH + .62))
b.cylinder((.12, 0, ZH + .37), (.12, 0, ZH + 1.9), .012, "copper", segments=8)

views = A.look_views([
    ("hero", (9, 14, 16), (0, 0, 14), 35),
    ("robot_front", (-2.0, 3.0, 1.8), (0, 0, 1.0), 35),
    ("head", (3.5, 5.5, 29.5), (0, 0, 27.0), 40),
    ("crossarm", (2.5, 3.5, 15.5), (0, 0, 14.5), 40),
    ("far", (-12, 60, 3), (0, 0, 14), 35),
])
P.finish(ASSET, b, {"semantic": "apron_flood_mast", "name": "Apron flood-light mast 28 m", "scenario": "gitex-09",
                    "orientation": "floodlights aim +Y (8 front, 2 back), head frame and crossarm along X",
                    "notes": "16-sided tapered galvanized shaft, flanged base, head frame with 10 LED floods, mid CCTV crossarm."},
         box=(3.7, 2.2, 29.5), diag=(28.0, 30.0), tris=(4000, 60000), views=views)
