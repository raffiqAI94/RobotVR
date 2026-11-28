"""kit.wind_sock_mast - 5.6 m galvanized hinged (tilt-down) wind sock mast: SHS120 stub on a base plate with anchor
bolts on a concrete pedestal, hinge plates with hinge pin and locking bolt, DN80 upper mast, swivel bearing, wind
sock frame (mouth ring, rear ring, struts) and an extended striped sock (red / white bands, 2.4 m) drooping
slightly towards +X, red obstruction light on top. Long axis X (sock direction).
Pivot: footprint centre on grade (recentred)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.wind_sock_mast"
rlib.reset()
b = rlib.Builder(ASSET)
GALV = "galvanized_steel"
ZF = .2

P.pedestal(b, 0, 0, .6, .6, ZF)
top = P.base_plate(b, 0, 0, ZF, .32, .32, t=.02, mat=GALV, bolt_d=.02, inset=.04, grout=.025)
ZH = 1.25                                    # hinge pin height
K.shs(b, (0, 0, top), (0, 0, ZH - .12), .12, GALV, bevel=.008)
b.box((0, 0, ZH - .115), (.13, .13, .01), GALV)                       # stub cap plate
for k in range(4):                                                     # stub gussets
    a = k * math.pi / 2
    with b.frame(rlib.frame_matrix((0, 0, top), z=(math.sin(a), -math.cos(a), 0), x=(math.cos(a), math.sin(a), 0))):
        b.prism([(.06, 0), (.14, 0), (.14, .01), (.06, .12)], -.005, .005, GALV)
RM = P.OD[3] / 2
for s in (-1, 1):                                                      # hinge plates either side of the mast
    b.box((0, s * (RM + .008), ZH - .05), (.12, .012, .25), GALV, bevel=.002)
for z in (ZH, ZH - .09):                                               # hinge pin + locking bolt
    b.cylinder((0, -(RM + .025), z), (0, RM + .025, z), .009, GALV, segments=8)
    for s in (-1, 1):
        P.hex_nut(b, (0, s * (RM + .014), z), (0, s, 0), .018, GALV)
ZT = 5.6
b.cylinder((0, 0, ZH - .11), (0, 0, ZT), RM, GALV, segments=20)
# swivel bearing housing, obstruction light
b.cylinder((0, 0, ZT - .02), (0, 0, ZT + .08), .05, GALV, segments=20)
b.cylinder((0, 0, ZT + .08), (0, 0, ZT + .12), .045, "black_plastic", segments=20)
b.lathe([(.04, 0), (.042, .03), (.032, .08), (.015, .1), (0, .105)], "painted_steel_red", segments=20, base=(0, 0, ZT + .12))
b.tube_path([(0, -.05, ZT + .03), (0, -.08, ZT - .02), (0, -RM - .002, ZT - .2)], .005, "black_plastic", bend_radius=.03, segments=8)
# sock frame: mouth ring + rear ring connected to the swivel collar
ZS = ZT + .03
X0, L = .3, 2.4
R0, R1 = .23, .12
DROOP = .22
def centre(t):                               # sock centre line, t in [0, 1]
    return Vector((X0 + L * t, 0, ZS - .23 - DROOP * t * t))
def radius(t):
    return R0 + (R1 - R0) * t
c0 = centre(0)
b.torus(c0, (1, 0, 0), R0 + .006, .007, GALV, segments=32, segments2=6)
c1 = centre(.3)
b.torus(c1, (1, 0, 0), radius(.3) + .006, .006, GALV, segments=28, segments2=6)
for p in (c0 + Vector((0, 0, R0 + .006)), c0 + Vector((0, R0 + .006, 0)), c0 + Vector((0, -(R0 + .006), 0))):   # struts from the collar
    b.cylinder(Vector((.045, 0, ZS)), p, .008, GALV, segments=8)
for ang in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6):                     # longitudinal frame rods mouth -> rear ring
    d0 = Vector((0, math.cos(ang), math.sin(ang)))
    b.cylinder(c0 + d0 * (R0 + .006), c1 + d0 * (radius(.3) + .006), .005, GALV, segments=6)
# striped sock (5 bands), closed at the tail, dark interior disc in the mouth
N = 30
bands = 5
for k in range(bands):
    t0, t1 = k / bands, (k + 1) / bands
    ts = [t0 + (t1 - t0) * i / (N // bands) for i in range(N // bands + 1)]
    b.sweep([centre(t) for t in ts], [radius(t) for t in ts], "painted_steel_red" if k % 2 == 0 else "painted_steel", segments=24, caps=(k == bands - 1))
b.cylinder(c0 + Vector((.02, 0, 0)), c0 + Vector((.024, 0, 0)), R0 - .01, "black_plastic", segments=24)
b.torus(c0, (1, 0, 0), R0 + .001, .006, "painted_steel", segments=32, segments2=4)                  # hemmed mouth

off = K.recenter(b)
P.finish(ASSET, b, {"semantic": "wind_sock_mast", "name": "Wind sock mast", "scenario": "kit",
                    "orientation": "mast at -X end, sock extends towards +X",
                    "pivot_offset_applied_m": [round(off.x, 4), round(off.y, 4), 0],
                    "notes": "Hinged galvanized mast with base plate + anchors, swivel, sock frame, striped sock, obstruction light."},
         box=(3.1, .7, 6.0), diag=(6.0, 6.8), tris=(2000, 12000),
         colliders=[("mast", (off.x, off.y, 2.85), (.2, .2, 5.7)), ("foundation", (off.x, off.y, .08), (.6, .6, .26))],
         views=[("hero", Vector((off.x + 5.0, off.y - 6.5, 5.0)), Vector((off.x + 1.0, off.y, 3.2)), 45),
                ("robot_front", Vector((off.x - 1.5, off.y + 3.0, 1.8)), Vector((off.x, off.y, 1.2)), 35),
                ("robot_rear", Vector((off.x + 2.5, off.y - 3.5, 1.8)), Vector((off.x + .8, off.y, 2.5)), 35),
                ("close_base", Vector((off.x + .7, off.y - .9, 1.2)), Vector((off.x, off.y, .7)), 40),
                ("close_top", Vector((off.x + 1.6, off.y - 2.2, 6.2)), Vector((off.x + 1.0, off.y, 5.3)), 40)])
