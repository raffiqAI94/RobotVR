"""gx.wastewater.utility_building_c - workshop / chemical store (fictional, unbranded), single storey 10 x 7 m.

Replaces flat beige backdrop boxes of gitex-12 (10 x 7 x 4.4 m + 0.15 m slab: coping top 4.56 m here).
Front (+Y): 3.2 x 3.2 m insulated roller shutter with coil box, guides, push-button station and two yellow guard
bollards on the apron slab; a 1.0 x 2.2 m personnel door with canopy; an aluminium window. Sides: windows, louvres,
condenser, downpipes. Roof: three turbine ventilators and a hatch with guard rail (+ caged ladder on -X).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _buildings as B
import parts as P
import rlib

ASSET = "gx.wastewater.utility_building_c"
rlib.reset()
b = rlib.Builder(ASSET)
bl = B.Building(b, 10.0, 7.0, roof_z=3.86, parapet_top=4.48)
faces = {
    "front": [("shutter", -2.0, 3.2, 3.2), ("door", 1.4, 1.0, 2.2), ("window", 3.5, 1.1, 1.6, 1.2)],
    "back": [("window", -3.0, 1.2, 1.6, 1.2), ("window", 0, 1.2, 1.6, 1.2), ("window", 3.0, 1.2, 1.6, 1.2)],
    "right": [("window", -1.4, 1.2, 1.6, 1.2), ("louvre", 1.8, 2.7, .9, .9)],
    "left": [("louvre", .8, 2.7, .9, .9), ("window", -1.6, 1.2, 1.4, 1.2)],
}
bl.shell(faces)
for name, ops in faces.items():
    for o in ops:
        bl.infill(name, o)
bl.sign("front", .45, 1.7, .3, kind="general")
bl.sign("front", 1.4, 2.62, .6, .16)
bl.wall_light("front", -4.3, 3.0)
bl.downpipe("front", -4.75)
bl.downpipe("right", 3.1); bl.downpipe("left", -3.0)
bl.ac_unit("right", 1.8, 1.0)
bl.conduit_box("front", 4.6, 1.4)
bl.ladder("left", 2.4)
for x, y in ((-3.0, .3), (0, .3), (3.0, .3)):
    bl.roof_vent(x, y, r=.2, kind="turbine")
bl.roof_hatch(3.6, -1.8)

views = [("robot_front", (-8, 20, 1.46), (0, 0, 2.0), 35), ("front_close", (-2, 7.5, 1.46), (-1, 0, 1.8), 40)]
P.finish(ASSET, b, {"semantic": "workshop / chemical store (gitex-12)", "variant": "a"}, box=(11.6, 9.0, 5.8), tris=(5000, 26000), views=views)
