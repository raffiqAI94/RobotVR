"""kit.drain_grate_1m - 1.0 m trench drain module: precast channel unit (200 mm clear width, invert 250 mm below
grade), galvanized L30 seating angles, removable bar grating (30x5 bearing bars at 30 mm pitch, across the channel)
with lock bolts, concrete haunch strips flush with grade, closed end walls. Top flush with grade (z = 0.003).
Pivot: footprint centre on grade; the body is below grade (that is the point of a drain)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.drain_grate_1m"
rlib.reset()
b = rlib.Builder(ASSET)
GALV = "galvanized_steel"
L, CW = 1.0, .2            # length, clear width
T = .003                   # finished top level
ZB = -.3

# concrete haunch strips either side (the visible grade surround) and end strips
for s in (-1, 1):
    b.box((0, s * .2, (T + ZB) / 2), (L, .1, T - ZB), "concrete", bevel=.006)
# channel unit (polymer concrete): walls, invert slab with a slight fall, end walls
for s in (-1, 1):
    b.box((0, s * (CW / 2 + .025), (ZB - .0) / 2 - .0015), (L, .05, -ZB - .003), "concrete_kerb")
b.box((0, 0, ZB + .025), (L, CW, .05), "concrete_kerb")
for x in (-L / 2 + .015, L / 2 - .015):
    b.box((x, 0, (ZB + .05 - .035) / 2), (.03, CW, -(ZB + .05) - .035), "concrete_kerb")
# galvanized seating angles L30x30x3 on the inner wall tops
for s in (-1, 1):
    b.box((0, s * (CW / 2 + .015), T - .0015), (L, .03, .003), GALV)
    b.box((0, s * (CW / 2 + .0015), T - .015), (L, .003, .03), GALV)
    for x in (-.35, .35):                                       # anchor lugs
        b.box((x, s * (CW / 2 + .04), T - .02), (.03, .02, .03), GALV)
# grating: bearing bars across the channel (along Y), lowered 3 mm into the seat so its top is flush
with b.frame(rlib.frame_matrix((0, 0, 0), z=(0, 0, 1), x=(0, 1, 0))):
    b.grating(-CW / 2 + .004, -L / 2 + .004, CW / 2 - .004, L / 2 - .004, T, GALV, bar=.005, pitch=.03, cross=.1, depth=.025)
# lock bolts (two per side)
for x in (-.3, .3):
    for s in (-1, 1):
        b.cylinder((x, s * (CW / 2 - .01), T - .01), (x, s * (CW / 2 - .01), T + .001), .007, GALV, segments=6)

P.finish(ASSET, b, {"semantic": "drain_grate", "name": "Trench drain 1 m", "scenario": "kit",
                    "orientation": "channel along X; chain modules end to end along X",
                    "notes": "Top flush with grade at z=0.003; channel body is below grade (z down to -0.30)."},
         box=(1.01, .52, .31), diag=(1.0, 1.25), tris=(500, 12000), ground_z=0.0,
         colliders=[("top", (0, 0, -.01), (L, .5, .026))],
         views=[("hero", Vector((1.1, -1.2, 1.1)), Vector((0, 0, -.05)), 40),
                ("robot_front", Vector((-.9, 1.6, 1.8)), Vector((0, 0, 0)), 35),
                ("robot_rear", Vector((.9, -1.6, 1.8)), Vector((0, 0, 0)), 35),
                ("close", Vector((.45, -.35, .35)), Vector((.2, 0, -.05)), 40)])
