"""kit.flood_light_pole_8m - 8 m galvanized tapered octagonal lighting pole on a base plate with four anchor bolts
(levelling + top nuts, grout pad) on a chamfered round concrete foundation, hand-hole door, earth boss with copper
strap, top spigot with a crossarm carrying two LED floodlights (die-cast finned housings, glass fronts, U-yokes,
tilted 25 degrees down towards +Y, cable entries). Pivot: pole centre on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "kit.flood_light_pole_8m"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, GREY = "galvanized_steel", "painted_steel_grey"
ZF = .25
OCT = math.pi / 8                 # octagon rotated so that faces point along +-X and +-Y

b.lathe([(.36, -P.EMBED), (.36, ZF - .03), (.33, ZF), (0, ZF)], "concrete", segments=40, caps=False)
b.box((0, 0, ZF + .02), (.42, .42, .04), "concrete", bevel=.012)                       # grout pad
ZB = ZF + .04
b.box((0, 0, ZB + .015), (.4, .4, .03), GALV, bevel=.004)
for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
    P.anchor_bolt(b, (i * .15, j * .15, ZB + .03), .024, proj=.08, double=True)
ZP0 = ZB + .03
HP = 7.85
b.lathe([(.108, 0), (.06, HP - ZP0)], GALV, segments=8, start=OCT, base=(0, 0, ZP0), caps=False)
b.lathe([(.12, 0), (.12, .012), (.108, .03)], GALV, segments=8, start=OCT, base=(0, 0, ZP0), caps=False)    # base collar weld
# hand-hole door on the +Y face
ap = .108 * math.cos(OCT)
zr = .75
ry = ap - (.108 - .06) * math.cos(OCT) * (zr - ZP0) / (HP - ZP0)
with b.frame(rlib.frame_matrix((0, ry, zr), z=(0, 1, 0), x=(1, 0, 0))):
    b.box((0, 0, .004), (.075, .26, .008), GALV, bevel=.003)
    for t in (-.11, .11):
        b.cylinder((0, t, .008), (0, t, .014), .007, GALV, segments=6)
# earth boss + copper strap into the foundation
b.box((ap + .012, 0, ZP0 + .25), (.03, .04, .04), GALV, bevel=.003)
P.hex_nut(b, (ap + .027, 0, ZP0 + .25), (1, 0, 0), .012, "copper")
b.tube_path([(ap + .03, 0, ZP0 + .25), (ap + .06, 0, ZP0 + .2), (ap + .06, 0, ZF + .002)], .005, "copper", bend_radius=.03, segments=8)
# top spigot, cap and crossarm
b.cylinder((0, 0, HP - .3), (0, 0, HP + .1), .07, GALV, segments=20)
b.cylinder((0, 0, HP + .1), (0, 0, HP + .11), .075, GALV, segments=20)
ZA = HP + .02
b.box((0, 0, ZA), (1.3, .08, .08), GALV, bevel=.005)
for s in (-1, 1):
    b.box((s * .65, 0, ZA), (.006, .085, .085), GALV)                                      # end caps
    for k in (-1, 1):                                                                       # gusset/clamp plates at the spigot
        b.box((s * .1, k * .043, ZA - .06), (.12, .006, .12), GALV)
# floodlights hanging below the crossarm ends
TILT = math.radians(25)
for s in (-1, 1):
    cx = s * .5
    b.cylinder((cx, 0, ZA - .04), (cx, 0, ZA - .09), .02, GALV, segments=12)               # swivel stem
    b.box((cx, 0, ZA - .095), (.44, .03, .012), GALV)                                       # yoke top bar
    hc = Vector((cx, .02, ZA - .27))
    for k in (-1, 1):
        b.box((cx + k * .215, 0, ZA - .18), (.012, .03, .17), GALV)                         # yoke arms
        b.cylinder((cx + k * .195, 0, ZA - .26), (cx + k * .23, 0, ZA - .26), .018, GALV, segments=12)
    rot = Matrix.Rotation(-TILT, 4, "X")                                                    # face +Y, tilted down
    M = Matrix.Translation((cx, 0, ZA - .26)) @ rot
    with b.frame(M):
        b.box((0, -.0, 0), (.4, .08, .3), GREY, bevel=.012)                                  # housing
        b.box((0, .042, 0), (.37, .006, .27), "glass", bevel=.002)                         # front glass
        b.box((0, .036, 0), (.38, .004, .28), "brushed_steel")                              # reflector behind glass
        for i in range(9):                                                                  # cooling fins on the back
            b.box((-.16 + i * .04, -.065, 0), (.006, .05, .26), GREY)
        b.box((0, .045, .155), (.4, .05, .006), GREY)                                       # visor
        P.cable_gland(b, (0, -.03, -.15), (0, 0, -1), r=.008)
    # cable from the gland into the crossarm end
    g = M @ Vector((0, -.03, -.186))
    b.tube_path([g, g + Vector((0, -.06, -.04)), Vector((cx + s * .1, -.06, ZA - .2)), Vector((cx + s * .1, -.0, ZA - .04))], .007, "black_plastic", bend_radius=.04, segments=8)

P.finish(ASSET, b, {"semantic": "flood_light_pole", "name": "Flood light pole 8 m", "scenario": "kit",
                    "orientation": "floodlights aim +Y (tilted 25 deg down), crossarm along X",
                    "notes": "Galvanized octagonal pole, anchor bolts with levelling nuts, hand-hole, earth strap, 2 LED floodlights."},
         box=(1.5, .75, 8.1), diag=(7.9, 8.4), tris=(2000, 12000),
         colliders=[("pole", (0, 0, 3.95), (.25, .25, 7.9)), ("foundation", (0, 0, .1), (.72, .72, .3))],
         views=[("hero", Vector((4.5, -6.0, 5.2)), Vector((0, 0, 4.1)), 45),
                ("robot_front", Vector((-1.6, 2.6, 1.8)), Vector((0, 0, 1.2)), 35),
                ("robot_rear", Vector((1.6, -2.6, 1.8)), Vector((0, 0, 1.0)), 35),
                ("close_base", Vector((.6, 1.0, .9)), Vector((0, 0, .45)), 40),
                ("close_top", Vector((1.2, 2.2, 8.3)), Vector((0, 0, 7.7)), 40)])
