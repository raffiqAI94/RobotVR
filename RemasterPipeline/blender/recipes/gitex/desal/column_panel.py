"""gx.desal.column_panel - column-mounted local control / junction panel with conduit (fictional, unbranded).

Pivot = on the floor (Unity y 0) at the column face below the panel; the panel faces +Y (front), mounted on two
41 mm strut rails standing off the face; 600 x 800 x 250 mm painted enclosure at 1.1-1.9 m with door, three-point
handle, pilot lamps, selector, stop button, blank label; galvanised conduits down to the floor and up to 3.2 m.
gitex-11: on the inner flange faces of the hall columns (east x 9.015, yaw 270; west x -5.155, yaw 90).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import _kitlib as K
import parts as P
import rlib

ASSET = "gx.desal.column_panel"
rlib.reset()
b = rlib.Builder(ASSET)
for x in (-.2, .2):
    K.strut(b, (x, .021, .03), (x, .021, 3.2), open_dir=(0, 1, 0))
    b.box((x, .021, .036), (.08, .08, .012), "galvanized_steel")
for z in (1.25, 1.75):
    b.box((0, .048, z), (.5, .014, .05), "galvanized_steel")
b.box((0, .18, 1.5), (.6, .25, .8), "painted_steel_grey", bevel=.01)
b.box((0, .307, 1.5), (.56, .004, .76), "painted_steel_grey")
b.box((.24, .315, 1.5), (.03, .02, .16), "black_plastic")
for i, m in enumerate(("painted_steel_green", "painted_steel_red", "emissive_white")):
    b.cylinder((-.15 + i * .08, .309, 1.75), (-.15 + i * .08, .325, 1.75), .014, m, segments=10)
b.cylinder((.05, .309, 1.62), (.05, .34, 1.62), .03, "painted_steel_yellow", segments=12)
b.cylinder((.05, .34, 1.62), (.05, .36, 1.62), .022, "painted_steel_red", segments=12)
b.box((-.1, .315, 1.6), (.05, .03, .05), "black_plastic")
P.text_plate(b, (0, .309, 1.35), (0, 1, 0), .3, .08, mat="painted_steel", ink_mat="black_plastic", lines=1)
P.warning_sign(b, (.0, .309, 1.43), (0, 1, 0), size=.1, kind="electric")
for x in (-.15, .0, .15):
    b.cylinder((x, .14, 1.1), (x, .14, .03), .016, "galvanized_steel", segments=8)
    b.box((x, .14, .9), (.03, .12, .025), "galvanized_steel")
b.cylinder((.1, .14, 1.9), (.1, .14, 3.2), .016, "galvanized_steel", segments=8)
P.finish(ASSET, b, {"semantic": "column-mounted control panel (gitex-11)"}, box=(.7, .45, 3.3), tris=(500, 8000), ground_z=.03)
