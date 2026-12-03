"""gx.wastewater.utility_building_a - aeration blower building (fictional, unbranded), single storey.

Replaces the flat "Coastal works • auxiliary building" box of gitex-12 (11.65 x 6.0 m footprint, roof-slab top 5.40 m)
with the same footprint and height (parapet coping top 5.40 m; the QA mark "Right building upper left" stays on the
coping corner). Also usable in the back row of "Aeration banks, service road and utility buildings".
Front (+Y): three 2.0 x 2.8 m blower intake louvres, a 1.0 m personnel door and a 1.7 m double equipment door, both with
steel canopies and bulkhead lights. +X side: two DN400 air discharge mains through the wall, flanged, with gear-operated
butterfly valves, dropping into grade sleeves (buried main to the aeration basins); split-unit condenser; downpipe.
-X side: caged ladder to the roof, condenser, downpipe. Back: high-level windows, door, louvre.
Roof: two exhaust fans, two mushroom vents, hatch with guard rail. Dimensions from typical municipal blower houses
(door 1.0 x 2.2 m, 250 mm blockwork, 0.7 m parapet); louvre free area sized for ~2 x 8,000 m3/h blowers.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _buildings as B
import parts as P
import rlib

ASSET = "gx.wastewater.utility_building_a"
rlib.reset()
b = rlib.Builder(ASSET)
bl = B.Building(b, 11.65, 6.0, roof_z=4.62, parapet_top=5.32)
faces = {
    "front": [("door", -4.55, 1.0, 2.2), ("louvre", -2.4, .9, 2.0, 2.8), ("louvre", 0.0, .9, 2.0, 2.8), ("louvre", 2.4, .9, 2.0, 2.8),
              ("door2", 4.45, 1.7, 2.7)],
    "back": [("window", -3.6, 2.5, 1.6, 1.0), ("window", -1.2, 2.5, 1.6, 1.0), ("door", 1.6, 1.0, 2.2), ("louvre", 4.0, 2.6, 1.4, .9)],
    "right": [("louvre", 0.0, 3.2, 1.2, .8)],
    "left": [("window", .6, 2.4, 1.4, 1.0)],
}
bl.shell(faces)
for name, ops in faces.items():
    for o in ops:
        bl.infill(name, o)
for x in (-1.4, 1.4):
    bl.pipe_out("right", x, 1.45, nps=16, out=.75)
bl.ac_unit("right", 0, 2.0)
bl.downpipe("right", -2.7)
bl.downpipe("left", 2.7)
bl.ladder("left", -1.4)
bl.ac_unit("left", 1.0, .9)
bl.downpipe("back", -5.4)
bl.wall_light("front", -1.2, 4.1); bl.wall_light("front", 1.2, 4.1)
bl.sign("front", -3.75, 1.6, .34, .26)
bl.sign("front", 5.56, 1.75, .3, kind="general")
bl.conduit_box("front", -5.3, 1.4)
bl.conduit_box("right", 2.3, 1.3)
bl.roof_fan(-2.6, .4, r=.4, h=.75)
bl.roof_fan(1.0, .4, r=.4, h=.75)
bl.roof_vent(3.8, -1.2)
bl.roof_vent(-4.4, 1.3)
bl.roof_hatch(-4.6, -1.3)

views = [("robot_front", (-9, 22, 1.46), (0, 0, 2.2), 35), ("front_close", (-3, 7.5, 1.46), (-1, 0, 1.8), 40),
         ("right_side", (11, 5, 1.8), (4, 0, 1.6), 40)]
P.finish(ASSET, b, {"semantic": "aeration blower building (gitex-12)", "variant": "a"}, box=(13.8, 8.6, 7.0), tris=(5000, 40000), views=views)
