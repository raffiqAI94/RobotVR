"""gx.desal.hall_dressing - overhead dressing for one 5.2 m structural bay of the gitex-11 RO membrane hall (fictional).

Frame: Blender X = world x, Blender Y = world z - bay start (bays start at the portal frames z = -3 + 5.2 i),
Z = height. Place at (0, 0, -3 + 5.2 i), yaw 0, i = 0..9. Hanging asset: everything hangs from the roof sheeting
underside (5.76 m, Codex "Roof sheeting") on M10 threaded rods; checked with a hang check instead of a ground check.
Per bay:
  * four LED high-bay lamps (bell reflector 480 mm, driver box, lens at 4.62 m): two over the main aisle at x -0.8
    (where the Codex flat lamp discs and cones were) and two over the east aisle at x 6.9, at 0 and 2.6 m in the bay;
  * 450 mm ladder cable tray at x 5.2 (bottom 4.30 m) on two strut trapezes, with three cable bundles;
  * two trapeze hangers and three cable bundles for the existing Codex cable ladder at x 1.05-1.42 (4.72-4.84 m).
Clear of: main and secondary roof beams (rods only), red sprinkler main (x -0.95), RO racks (top 3.15 m).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "gx.desal.hall_dressing"
rlib.reset()
b = rlib.Builder(ASSET)
TOP = 5.76
GALV, ALU, GREY, BLK = "galvanized_steel", "aluminium_cladding", "painted_steel_grey", "black_plastic"


def lamp(x, y):
    W.threaded_rod(b, (x, y, TOP), (x, y, 5.10), r=.006)
    b.box((x, y, TOP - .02), (.08, .06, .04), GALV)
    b.box((x, y, 5.04), (.26, .18, .12), GREY, bevel=.01)                          # driver box
    for k in range(5):
        b.box((x - .1 + k * .05, y, 5.105), (.012, .16, .01), GREY)
    b.cylinder((x, y, 4.98), (x, y, 4.94), .07, GREY, segments=16)
    b.lathe([(.07, 0), (.12, -.04), (.2, -.16), (.24, -.30), (.245, -.32)], ALU, segments=32, base=(x, y, 4.94), caps=False)
    b.lathe([(.235, -.31), (.06, -.05)], "painted_steel", segments=32, base=(x, y, 4.94), caps=False)   # white inner reflector
    b.cylinder((x, y, 4.625), (x, y, 4.635), .22, "emissive_white", segments=32)
    b.torus((x, y, 4.62), (0, 0, 1), .245, .008, ALU, segments=32, segments2=4)
    b.tube_path([(x + .12, y, 5.06), (x + .2, y, 5.06), (x + .2, y, TOP)], .007, BLK, bend_radius=.05, segments=6)   # supply cable


for x in (-.8, 6.9):
    for y in (0.0, 2.6):
        lamp(x, y)

# cable tray x 5.2 (ladder type 450 x 100), trapezes at 1.3 and 3.9
TX, TW, TZ = 5.2, .45, 4.30
for s in (-1, 1):
    b.box((TX + s * TW / 2, 2.6, TZ + .05), (.012, 5.2, .1), GALV)
    b.box((TX + s * (TW / 2 - .01), 2.6, TZ + .003), (.03, 5.2, .006), GALV)
for k in range(17):
    b.box((TX, .2 + k * .3, TZ + .012), (TW, .03, .012), GALV)
for xo, r in ((-.12, .022), (0.0, .018), (.1, .026)):
    b.cylinder((TX + xo, 0, TZ + .018 + r), (TX + xo, 5.2, TZ + .018 + r), r, BLK, segments=10, caps=False)


def trapeze(x0, x1, y, z):
    b.box(((x0 + x1) / 2, y, z - .021), (x1 - x0, .041, .041), GALV)               # strut channel
    for xr in (x0 + .03, x1 - .03):
        W.threaded_rod(b, (xr, y, TOP), (xr, y, z - .05))
        P.hex_nut(b, (xr, y, z - .05), (0, 0, 1), .012)
        b.box((xr, y, TOP - .02), (.05, .04, .04), GALV)


for y in (1.3, 3.9):
    trapeze(TX - TW / 2 - .06, TX + TW / 2 + .06, y, TZ)
    trapeze(.97, 1.50, y, 4.72)
# cables on the existing Codex cable ladder (rungs at 4.735 +- 0.015)
for xo, r in ((1.14, .02), (1.21, .016), (1.29, .024), (1.35, .014)):
    b.cylinder((xo, 0, 4.75 + r), (xo, 5.2, 4.75 + r), r, BLK, segments=8, caps=False)

man = P.finish(ASSET, b, {"semantic": "RO hall overhead dressing per 5.2 m bay (gitex-11)", "frame": "world x / bay-local z / height; hangs from 5.76"},
               box=(8.4, 5.6, 1.6), tris=(2000, 25000), allow_floating=True, ground_z=4.0,
               views=[("from_floor", (2.5, -4.0, 1.5), (3.0, 2.6, 4.9), 30), ("lamp", (-1.6, -1.0, 4.5), (-.8, 0, 4.9), 35)])
import bpy
h = W.hang_check(bpy.data.objects[ASSET + "_LOD0"], TOP)
# cables laid on the existing Codex cable ladder (rungs top 4.75, x 1.05-1.42) rest on that ladder, not on this mesh
on_ladder = [g for g in h["floating_groups"] if 1.05 <= g["min"][0] and g["max"][0] <= 1.42 and -4.80 <= g["min"][2] and g["max"][2] <= -4.745]
rest = [g for g in h["floating_groups"] if g not in on_ladder]
W.record(ASSET, "hang_check", {"top_m": TOP, "islands": h["islands"], "resting_on_codex_cable_ladder": len(on_ladder), "unsupported_groups": rest})
h["floating_groups"] = rest
if h["floating_groups"]:
    raise RuntimeError("parts not hung from %.2f: %s" % (TOP, h["floating_groups"][:5]))
