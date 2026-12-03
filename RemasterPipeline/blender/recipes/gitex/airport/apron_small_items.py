"""Small apron items for gitex-09, one asset per build (--variant selects):
  a  gx.airport.wheel_chock_pair  - two moulded aircraft wheel chocks (0.60 x 0.22 x 0.20 m, yellow, rubber pads) joined
                                    by a rope with handles, placed fore and aft of a main-gear tyre (pivot between them).
  b  gx.airport.traffic_cone      - 0.75 m apron cone (red-orange body, two white reflective bands, black base).
  c  gx.airport.apron_bollard     - 1.10 m steel bollard, yellow with black bands, cast in (parts.bollard).
Frames: pivot = footprint centre on the ground, +Y = front. No text.
Build: blender ... --python apron_small_items.py -- --out <out> --variant a|b|c
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
from mathutils import Vector, Euler

V = Vector
var = rlib.args().variant
IDS = {"a": "gx.airport.wheel_chock_pair", "b": "gx.airport.traffic_cone", "c": "gx.airport.apron_bollard"}
ASSET = IDS[var]
rlib.reset()
b = rlib.Builder(ASSET)

if var == "a":
    GAP = 1.22                                    # main tyre 1.17 m + 5 cm play
    for s in (-1, 1):
        yc = s * (GAP / 2 + .11)
        # wedge chock: profile in (y, z) extruded along x; the sloped face towards the tyre
        prof = [(-.11, 0), (.11, 0), (.11, .06), (-.02, .2), (-.11, .2)]
        if s < 0:
            prof = [(-y, z) for y, z in prof][::-1]
        with b.frame(rlib.frame_matrix((-.3, yc, 0), z=(1, 0, 0), x=(0, 1, 0))):
            b.prism([(y, z) for y, z in prof], 0, .6, "painted_steel_yellow", bevel=.012)
        for x in (-.2, .2):                                                                  # grip pads
            b.box((x, yc, .004), (.12, .2, .008), "rubber")
        b.torus((.31, yc - s * .02, .12), (1, 0, 0), .05, .012, "black_plastic", segments=16, segments2=6)   # handle loop
    yl = GAP / 2 + .11 - .02
    b.tube_path([(.31, -yl, .07), (.36, -.3, .02), (.36, .3, .02), (.31, yl, .07)], .01, "black_plastic", bend_radius=.1, segments=8)
    meta = {"semantic": "wheel_chocks", "name": "Aircraft wheel chock pair", "orientation": "chocks fore/aft along Y; a tyre fits between (1.22 m gap)"}
    box, diag, tris = (.8, 1.8, .25), (1.2, 2.2), (300, 12000)
elif var == "b":
    prof = [(.0, .0), (.19, .0), (.19, .035), (.165, .04), (.135, .045)]
    b.lathe(prof, "rubber", segments=4, base=(0, 0, 0), caps=False)                         # square base (4 sides)
    b.lathe([(.135, .045), (.0, .045)], "rubber", segments=4, caps=False)
    b.lathe([(.14, .045), (.12, .15), (.097, .30), (.085, .38), (.062, .52), (.05, .60), (.026, .74), (0, .75)], "painted_steel_red", segments=28, caps=False)
    for z0, z1 in ((.31, .43), (.50, .58)):
        r0 = .14 - (.14 - .026) * (z0 - .045) / (.74 - .045)
        r1 = .14 - (.14 - .026) * (z1 - .045) / (.74 - .045)
        b.lathe([(r0 + .003, z0), (r1 + .003, z1)], "painted_steel", segments=28, caps=False)
    meta = {"semantic": "traffic_cone", "name": "Apron traffic cone 0.75 m", "orientation": "symmetric"}
    box, diag, tris = (.4, .4, .8), (.8, 1.0), (100, 12000)
else:
    b.lathe([(.25, -P.EMBED), (.25, 0.0), (.22, .02), (0, .02)], "concrete", segments=32)
    P.bollard(b, 0, 0, .02, 1.08, r=P.OD[6] / 2, bands=((.2, .14), (.5, .14), (.8, .14)), seg=32)
    meta = {"semantic": "bollard", "name": "Apron bollard 1.1 m (yellow/black)", "orientation": "symmetric"}
    box, diag, tris = (.55, .55, 1.2), (1.0, 1.5), (300, 12000)
meta.update({"scenario": "gitex-09", "notes": "Small apron item, variant %s." % var})
P.finish(ASSET, b, meta, box=box, diag=diag, tris=tris)
