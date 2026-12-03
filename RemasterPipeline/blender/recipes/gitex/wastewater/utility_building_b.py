"""gx.wastewater.utility_building_b - MCC / electrical switch building (fictional, unbranded), single storey 10 x 7 m.

Replaces flat beige backdrop boxes of gitex-12 ("Aeration banks, service road and utility buildings", 10 x 7 x 4.4 m
boxes with a 0.15 m roof slab: coping top 4.56 m here). Front (+Y): two 1.0 x 2.2 m steel doors with canopies and
electrical warning signs, three split-unit AC condensers on wall brackets (switch rooms are air-conditioned in the
Gulf), high-level louvres, bulkhead lights. Sides: louvres, isolator boxes, downpipes, caged roof ladder (-X).
Roof: hatch with guard rail, two mushroom vents. 250 mm rendered blockwork on a concrete plinth band.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _buildings as B
import parts as P
import rlib

ASSET = "gx.wastewater.utility_building_b"
rlib.reset()
b = rlib.Builder(ASSET)
bl = B.Building(b, 10.0, 7.0, roof_z=3.86, parapet_top=4.48)
faces = {
    "front": [("door", -3.7, 1.0, 2.2), ("door", 3.7, 1.0, 2.2), ("louvre", -1.6, 3.0, 1.1, .55), ("louvre", 0, 3.0, 1.1, .55),
              ("louvre", 1.6, 3.0, 1.1, .55)],
    "back": [("window", -2.5, 2.2, 1.4, .9), ("window", 2.5, 2.2, 1.4, .9), ("louvre", 0, 2.6, 1.2, .7)],
    "right": [("louvre", -1.2, 1.1, 1.4, 1.0), ("louvre", 1.6, 2.6, 1.0, .6)],
    "left": [("window", 1.4, 2.2, 1.4, .9)],
}
bl.shell(faces)
for name, ops in faces.items():
    for o in ops:
        bl.infill(name, o)
for x in (-1.6, 0, 1.6):
    bl.ac_unit("front", x, .55)
bl.sign("front", -2.95, 1.6, .3, kind="electric"); bl.sign("front", 2.95, 1.6, .3, kind="electric")
bl.sign("front", -3.7, 2.55, .5, .14)
bl.wall_light("front", -4.6, 2.7)
bl.conduit_box("front", 4.55, 1.4)
bl.downpipe("right", 3.1); bl.downpipe("left", -3.1); bl.downpipe("back", 4.6)
bl.conduit_box("right", .4, 1.4)
bl.ladder("left", -1.6)
bl.ac_unit("back", -.2, .55)
bl.roof_vent(2.5, 1.5); bl.roof_vent(-.5, -1.8)
bl.roof_hatch(-3.8, -1.9)

views = [("robot_front", (-8, 20, 1.46), (0, 0, 2.0), 35), ("front_close", (-2, 7.5, 1.46), (-1, 0, 1.6), 40)]
P.finish(ASSET, b, {"semantic": "MCC / electrical building (gitex-12)", "variant": "a"}, box=(11.6, 9.0, 5.8), tris=(5000, 26000), views=views)
