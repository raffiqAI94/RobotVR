"""gx.desal.wall_bay - louvred side-wall module for the gitex-11 RO hall, one 5.2 m structural bay (fictional).

Frame: pivot = module centre on the floor; Blender X along the wall (5.2 m, ends on the portal frame lines), +Y = hall
interior side (front), Z up; wall plane centred on y 0 (0.15 m). East wall: place at (9.375, 0, -0.4 + 5.2 i), yaw 270
(just outside the column flanges at x 9.285, inside the sea edge x 9.5); west wall: (-5.52, 0, -0.4 + 5.2 i), yaw 90.
Like the reference hall: 0.9 m concrete upstand with coping, aluminium curtain-wall frame (mullions every 1.3 m),
clear glazing 1.0-2.65 m (library "glass", transparent, so the sea/desert stays visible), fixed aluminium rain louvres
(40 deg blades at 100 mm pitch) from 2.75 m to 5.6 m, 0.24 m fascia to the roof (5.84 m).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "gx.desal.wall_bay"
rlib.reset()
b = rlib.Builder(ASSET)
L, ALU, GLASS = 5.2, "aluminium_cladding", "glass"
b.box((0, 0, (.9 - P.EMBED) / 2), (L, .2, .9 + P.EMBED), "concrete", bevel=.01)
b.box((0, 0, .925), (L, .24, .05), "concrete_kerb", bevel=.008)
for i in range(5):
    x = -L / 2 + i * 1.3
    w = .03 if i in (0, 4) else .06
    xc = x + (w / 2 if i == 0 else -w / 2 if i == 4 else 0)
    b.box((xc, 0, (.95 + 5.84) / 2), (w, .14, 5.84 - .95), ALU, bevel=.004)
for z0, z1 in ((.95, 1.0), (2.65, 2.75), (5.6, 5.84)):
    b.box((0, 0, (z0 + z1) / 2), (L, .13 if z1 < 5 else .16, z1 - z0), ALU, bevel=.004)
for i in range(4):
    xc = -L / 2 + 1.3 * (i + .5)
    b.box((xc, 0, 1.825), (1.24, .012, 1.65), GLASS)
    for s in (-1, 1):
        b.box((xc, s * .012, 1.825), (1.22, .006, 1.63), "black_plastic") if False else None
        b.box((xc, s * .012, 1.0 + .01), (1.24, .006, .02), "black_plastic")      # glazing gaskets
        b.box((xc, s * .012, 2.65 - .01), (1.24, .006, .02), "black_plastic")
    n = int((5.6 - 2.75) / .1)
    for k in range(n):
        z = 2.75 + (k + .5) * (5.6 - 2.75) / n
        b.box((xc, 0, z), (1.24, .13, .004), ALU, rot=Euler((math.radians(40), 0, 0)))
    b.box((xc, .07, 4.175), (1.24, .006, 2.85), "black_plastic") if False else None
# drained cill flashing outside, girt line inside at the louvre base
b.box((0, -.09, 2.70), (L, .04, .02), ALU)
P.finish(ASSET, b, {"semantic": "RO hall louvred side wall, one bay (gitex-11)"}, box=(5.3, .4, 5.95), tris=(500, 12000),
         views=[("inside", (1.5, 4.0, 1.5), (0, 0, 2.8), 35), ("outside", (-1.5, -4.0, 1.5), (0, 0, 2.8), 35)])
