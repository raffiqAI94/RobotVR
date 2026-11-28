"""kit.fire_extinguisher_stand - red fire point: SHS50 frame (two posts on base plates with anchor bolts on a
concrete pad), back panel, footrest shelf with retaining straps, sloped canopy with fascia, sign panel, and two
9 kg extinguishers (domed red cylinders, valve heads with carrying handle and squeeze lever, safety pin and tag
ring, pressure gauge with emissive dial, hose to a horn nozzle clipped on the body, instruction label).
Front (+Y) is the access side. Pivot: pad centre on grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.fire_extinguisher_stand"
rlib.reset()
b = rlib.Builder(ASSET)
RED, GALV = "painted_steel_red", "galvanized_steel"
ZP = .1
XP, YP = .45, -.16
ZTOP = 1.78

P.pedestal(b, 0, 0, 1.15, .65, ZP)
def zc(y):                     # underside of the sloped canopy sheet
    return ZTOP + .02 - .2 * (y - .02) - .002
for x in (-XP, XP):
    top = P.base_plate(b, x, YP, ZP, .15, .15, t=.012, mat=RED, bolt_d=.012, inset=.028, grout=0)
    K.shs(b, (x, YP, top), (x, YP, zc(YP + .025)), .05, RED, bevel=.004)
# back panel, shelf, top rail
b.box((0, YP - .028, .95), (2 * XP + .05, .004, 1.3), RED, bevel=.0015)
for z in (.32, 1.58):
    b.box((0, YP, z), (2 * XP - .05, .04, .04), RED, bevel=.003)
ZS = .3
b.box((0, YP + .13, ZS), (2 * XP - .05, .26, .006), RED, bevel=.002)                    # footrest shelf
b.box((0, YP + .26, ZS + .02), (2 * XP - .05, .004, .04), RED)                           # shelf lip
for x in (-XP + .03, XP - .03):
    K.flat_bar(b, (x, YP + .02, ZS - .15), (x, YP + .25, ZS - .004), .03, .006, RED, normal=(1, 0, 0))   # shelf brackets
# canopy (sloped 1:5 to the front) with fascia
with b.frame(rlib.frame_matrix((0, .02, ZTOP + .02), z=(0, .2, 1), x=(1, 0, 0))):
    b.box((0, 0, 0), (1.15, .52, .004), GALV)
    b.box((0, .26, -.03), (1.15, .004, .06), RED)
    for s in (-1, 1):
        b.box((s * .575, 0, -.02), (.004, .52, .04), RED)
for x in (-XP, XP):
    K.flat_bar(b, (x, YP + .025, ZTOP - .2), (x, .2, zc(.2) - .018), .035, .006, RED, normal=(1, 0, 0))
# sign panel on the back panel
b.box((0, YP - .024, 1.42), (.42, .004, .2), "painted_steel", bevel=.002)
b.box((0, YP - .0215, 1.42), (.4, .001, .18), RED)
b.box((-.1, YP - .0205, 1.42), (.05, .001, .12), "painted_steel")
b.box((.07, YP - .0205, 1.43), (.18, .001, .02), "painted_steel")
b.box((.07, YP - .0205, 1.39), (.14, .001, .02), "painted_steel")

def extinguisher(x):
    y = YP + .11
    z0 = ZS + .003
    R, H = .085, .5
    b.lathe([(0, 0), (R * .8, 0), (R, .02), (R, H - .06), (R * .8, H - .02), (R * .45, H), (.025, H + .01)], RED, segments=32, base=(x, y, z0))
    b.cylinder((x, y, z0 + .17), (x, y, z0 + .36), R + .0008, "painted_steel", segments=32, caps=False)   # label band
    zv = z0 + H + .01
    b.cylinder((x, y, zv), (x, y, zv + .035), .028, "brushed_steel", segments=16)                         # collar
    b.box((x, y, zv + .055), (.05, .04, .04), "brushed_steel", bevel=.006)                                 # valve body
    b.box((x - .03, y, zv + .095), (.13, .022, .008), "black_plastic", bevel=.002)                        # carrying handle
    with b.frame(rlib.frame_matrix((x, y, zv + .075), z=(0, 1, 0), x=(-1, .0, .3))):
        b.box((.06, 0, 0), (.12, .008, .022), "black_plastic", bevel=.002)                              # squeeze lever
    b.cylinder((x - .01, y - .025, zv + .085), (x - .01, y + .025, zv + .085), .003, "brushed_steel", segments=6)   # safety pin
    b.torus((x - .01, y + .04, zv + .085), (0, 0, 1), .013, .0018, "painted_steel_yellow", segments=12, segments2=4)
    P.gauge(b, (x + .02, y + .02, zv + .04), (1, .6, 0), (0, 1, 0), dia=.036, stem=.012, case_mat="brushed_steel")
    # hose from the valve outlet down to the horn nozzle clipped on the body side
    out = Vector((x + .025, y, zv + .05))
    b.tube_path([out, out + Vector((.04, 0, 0)), Vector((x + R + .02, y + .01, zv - .05)), Vector((x + R + .015, y + .02, z0 + .2))],
                .009, "black_plastic", bend_radius=.04, segments=8)
    b.cylinder((x + R + .015, y + .02, z0 + .2), (x + R + .015, y + .02, z0 + .13), .009, "black_plastic", segments=10, r2=.02)
    b.box((x + R + .004, y + .02, z0 + .3), (.012, .02, .03), "black_plastic")                          # hose clip
    # retaining strap to the back panel
    b.torus((x, y, z0 + .4), (0, 0, 1), R + .003, .003, "black_plastic", segments=24, segments2=4, arc=math.pi, start=0, xdir=(1, 0, 0))
    for s in (-1, 1):
        b.box((x + s * (R + .003), (y + YP - .026) / 2, z0 + .4), (.01, y - YP + .026, .02), "black_plastic")
extinguisher(-.22)
extinguisher(.22)

P.finish(ASSET, b, {"semantic": "fire_extinguisher_stand", "name": "Fire extinguisher stand", "scenario": "kit",
                    "orientation": "access side +Y", "notes": "Red SHS stand with canopy, two 9 kg extinguishers with valves, gauges, hoses."},
         box=(1.2, .7, 1.95), diag=(2.1, 2.4), tris=(3000, 12000),
         colliders=[("stand", (0, 0, .95), (1.15, .6, 1.85))],
         views=K.views((1.15, .65, 1.9), extra=[("close_valve", Vector((.15, .75, 1.15)), Vector((-.2, -.05, .85)), 40)]))
