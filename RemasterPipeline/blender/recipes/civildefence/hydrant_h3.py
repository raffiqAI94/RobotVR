"""cd.hydrant_h3 - "Water point H-3": monitored pillar fire hydrant on a concrete collar with guard bollards (fictional).

Upgrade-in-place visual for catalogue object HYDRANT-H3 (original mesh Fire_Hydrant, scene pos (8.0, 0.23, -3.0), yaw 0).
Built in the ORIGINAL mesh's local frame, so the integrator places it with offset (0, 0, 0) and yaw 0:
  Blender +X = scene east (+x), Blender +Y = scene north (+z), Blender +Z = up; pivot = original pivot (z 0 = slab).
Original local bounds (Blender axes): x -0.473..0.473, y -0.48..0.48, z 0.02..1.75 (0.945 x 0.96 x 1.73, diag 2.19).
Facts kept: body RED; hydrant axis at the pivot; the robot lands WEST of it (landing local (-2.97, -0.40)) and aims at
(-0.19, -0.02, 0.75): the west 65 mm outlet, the pressure gauge and the transmitter face that way. HydrantTag (H-3)
stands 1.1 m south and is not part of this mesh.

Contents:
  * chamfered square concrete collar (embedded 30 mm) with a raised boss and a cast-iron valve surface box (hinged lid);
  * pillar hydrant: bury flange (8 bolts), lower barrel, traffic breakaway flange pair (8 bolts), upper barrel,
    nozzle head with two 65 mm instantaneous outlets (W, E) and a 100 mm Storz pumper outlet (S), yellow caps with lugs,
    chains to cast eye lugs, bolted bonnet flange, yellow bonnet, pentagon operating nut with weather shield;
  * pressure monitoring: weldolet tapping + root valve + 100 mm gauge facing west, pressure transmitter with display
    and flexible conduit down to the collar, blank asset ID plate;
  * three DN100 guard bollards (yellow, black bands) and a hydrant marker post with an indicator plate (NE corner).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "cd.hydrant_h3"
rlib.reset()
b = rlib.Builder(ASSET)
RED, YEL, GALV, SS, BLK, GREY = "painted_steel_red", "painted_steel_yellow", "galvanized_steel", "brushed_steel", "black_plastic", "painted_steel_grey"
V = Vector

# ---------------------------------------------------------------------------------------------- concrete collar
ZC = .10                                  # collar top
CS = .455                                 # collar half size
b.box((0, 0, (ZC - .03) / 2), (2 * CS, 2 * CS, ZC + .03), "concrete", bevel=.022)
ZB = ZC + .014                            # raised boss top under the bury flange
b.lathe([(.235, ZC - .004), (.235, ZB - .006), (.229, ZB), (0, ZB)], "concrete", segments=64, caps=False)
for sx, sy, lx, ly in ((0, -1, 1, 0), (0, 1, 1, 0), (-1, 0, 0, 1), (1, 0, 0, 1)):                      # sealant joint to the slab
    b.box((sx * (CS + .006), sy * (CS + .006), -.001), (lx * (2 * CS + .012) + .012, ly * (2 * CS + .012) + .012, .004), "rubber")

# cast-iron valve surface box (isolating valve key access), NW of the hydrant, lid flush-ish with a pick slot
VX, VY = -.2, .285
b.box((VX, VY, ZC + .004), (.2, .16, .012), GREY, bevel=.003)                            # frame
b.box((VX, VY, ZC + .011), (.165, .125, .006), GREY, bevel=.002)                         # lid
for k in range(5):                                                                        # anti-slip ribs
    b.box((VX - .06 + k * .03, VY, ZC + .0145), (.012, .1, .002), GREY)
b.box((VX + .07, VY, ZC + .0145), (.008, .03, .002), BLK)                                # pick slot
for s in (-1, 1):
    b.cylinder((VX - .0825, VY + s * .04, ZC + .012), (VX - .0825, VY + s * .02, ZC + .012), .005, GREY, segments=8)   # hinge lugs

# ---------------------------------------------------------------------------------------------- hydrant body
SEG = 72
# bury flange on the boss
ZF0 = ZB
P_BF = [(0.03, 0), (.165, 0), (.165, .02), (.15, .026), (.112, .03), (.1, .05)]
b.lathe([(r, ZF0 + h) for r, h in P_BF], RED, segments=SEG, caps=False)
for i in range(8):
    a = 2 * math.pi * (i + .5) / 8
    q = V((math.cos(a) * .138, math.sin(a) * .138, ZF0 + .02))
    b.cylinder(q - V((0, 0, .015)), q + V((0, 0, .03)), .0075, GALV, segments=8)
    P.hex_nut(b, q, (0, 0, 1), .016, GALV)
    b.cylinder(q - V((0, 0, .001)), q + V((0, 0, .002)), .014, GALV, segments=12)        # washer
# lower barrel and breakaway flange pair
ZT = .30
b.lathe([(.1, ZF0 + .05), (.1, ZT - .03), (.104, ZT - .018), (.135, ZT - .016), (.135, ZT)], RED, segments=SEG, caps=False)
b.cylinder((0, 0, ZT), (0, 0, ZT + .003), .128, BLK, segments=SEG)                       # gasket
b.lathe([(.135, ZT + .003), (.135, ZT + .019), (.104, ZT + .021), (.098, ZT + .035)], RED, segments=SEG, caps=False)
for i in range(8):
    a = 2 * math.pi * (i + .5) / 8
    q = V((math.cos(a) * .118, math.sin(a) * .118, 0))
    b.cylinder(q + V((0, 0, ZT - .03)), q + V((0, 0, ZT + .036)), .0065, GALV, segments=8)
    P.hex_nut(b, q + V((0, 0, ZT + .019)), (0, 0, 1), .014, GALV)
    P.hex_nut(b, q + V((0, 0, ZT - .016)), (0, 0, -1), .014, GALV)
    # breakaway groove on each bolt (necked shank)
    b.torus(q + V((0, 0, ZT + .0015)), (0, 0, 1), .0062, .0012, GALV, segments=8, segments2=4)
# upper barrel: slight entasis, decorative ring, nozzle head bulge
ZH0, ZH1 = .56, .80
b.lathe([(.098, ZT + .035), (.097, .43), (.104, .44), (.104, .452), (.097, .462), (.099, ZH0), (.112, ZH0 + .03),
         (.122, .64), (.124, .70), (.118, .76), (.122, ZH1 - .018), (.13, ZH1 - .012), (.13, ZH1)], RED, segments=SEG, caps=False)
# casting parting line ribs (two vertical fins on the N/S axis of the upper barrel)
for s in (-1, 1):
    b.box((0, s * .099, (ZT + .04 + ZH0) / 2), (.006, .006, ZH0 - ZT - .05), RED)

# ---------------------------------------------------------------------------------------------- outlets


def outlet(direction, z, r_out, kind):
    """Cast boss + outlet nipple + coupling + yellow cap with lugs + chain. Returns the cap's chain eye position."""
    d = V(direction).normalized()
    u = d.cross(V((0, 0, 1))).normalized()
    base = V((0, 0, z))
    r_boss = r_out + .018
    b.cylinder(base + d * .085, base + d * .17, r_boss, RED, segments=40)
    b.lathe([(r_boss + .012, 0), (r_boss + .012, .008), (r_boss, .014)], RED, segments=40, base=base + d * .155, axis=d, caps=False)
    v_ = d.cross(u)
    for k in range(4):                                                                                 # outlet flange bolts
        a = 2 * math.pi * (k + .5) / 4
        q = base + d * .163 + (u * math.cos(a) + v_ * math.sin(a)) * (r_boss + .004)
        b.cylinder(q - d * .012, q + d * .014, .005, GALV, segments=8)
        P.hex_nut(b, q + d * .006, d, .011, GALV)
    p0 = .17
    b.cylinder(base + d * p0, base + d * (p0 + .045), r_out, SS, segments=48)                         # nipple
    b.lathe([(r_out - .002, 0), (r_out + .009, .002), (r_out + .009, .022), (r_out + .004, .026), (r_out - .002, .026)], SS,
            segments=40, base=base + d * (p0 + .045), axis=d, caps=False)                              # coupling ring
    pc = p0 + .071
    if kind == "storz":
        for s in (-1, 1):                                                                              # Storz lugs
            b.box(base + d * (p0 + .06) + u * s * (r_out + .016), (.03 if abs(d.x) > .5 else .02, .03 if abs(d.y) > .5 else .02, .016), SS, bevel=.003)
    else:
        for k in range(6):                                                                             # grip ribs
            a = 2 * math.pi * k / 6
            q = base + d * (p0 + .058) + (u * math.cos(a) + V((0, 0, 1)) * math.sin(a)) * (r_out + .009)
            b.cylinder(q - d * .01, q + d * .01, .004, SS, segments=6)
    # cap: rubber washer + domed yellow cap with two lugs
    b.cylinder(base + d * (pc - .001), base + d * (pc + .002), r_out + .005, "rubber", segments=40)
    b.lathe([(r_out + .008, 0), (r_out + .009, .028), (r_out * .85, .036), (r_out * .4, .04), (0, .041)], YEL, segments=40,
            base=base + d * (pc + .002), axis=d)
    for s in (-1, 1):
        q = base + d * (pc + .02) + V((0, 0, s * (r_out + .016)))
        b.box(q, (.02 if abs(d.x) < .5 else .022, .02 if abs(d.y) < .5 else .022, .03), YEL, bevel=.004)
    eye = base + d * (pc + .012) - V((0, 0, r_out + .03))
    b.torus(eye, u, .008, .0028, YEL, segments=12, segments2=6)
    b.box(eye + V((0, 0, .013)), (.014 if abs(d.x) > .5 else .006, .014 if abs(d.y) > .5 else .006, .02), YEL)
    return eye, d


chains = []
chains.append(outlet((-1, 0, 0), .665, .036, "inst"))           # west 65 mm (robot side)
chains.append(outlet((1, 0, 0), .665, .036, "inst"))            # east 65 mm
chains.append(outlet((0, -1, 0), .615, .052, "storz"))          # south 100 mm pumper
for eye, d in chains:
    u = d.cross(V((0, 0, 1))).normalized()
    lug = V((0, 0, .5)) + d * .101 + u * .045                    # cast eye lug on the barrel
    b.box(lug - d * .006, (.016 if abs(d.x) > .5 else .02, .016 if abs(d.y) > .5 else .02, .022), RED, bevel=.003)
    b.torus(lug + d * .008, u, .009, .003, RED, segments=12, segments2=6)
    P.chain(b, eye - V((0, 0, .008)), lug + d * .008 + V((0, 0, -.006)), sag=.035, link=.022, wire=.0024, sides=8)

# ---------------------------------------------------------------------------------------------- bonnet + operating nut
b.cylinder((0, 0, ZH1), (0, 0, ZH1 + .003), .124, BLK, segments=SEG)                     # bonnet gasket
b.lathe([(.13, ZH1 + .003), (.13, ZH1 + .018), (.12, ZH1 + .022), (.116, ZH1 + .04), (.108, ZH1 + .065), (.09, ZH1 + .09),
         (.062, ZH1 + .106), (.04, ZH1 + .112), (.03, ZH1 + .113)], YEL, segments=SEG, caps=False)
for i in range(6):
    a = 2 * math.pi * (i + .5) / 6
    q = V((math.cos(a) * .117, math.sin(a) * .117, 0))
    b.cylinder(q + V((0, 0, ZH1 - .02)), q + V((0, 0, ZH1 + .036)), .006, GALV, segments=8)
    P.hex_nut(b, q + V((0, 0, ZH1 + .018)), (0, 0, 1), .013, GALV)
    P.hex_nut(b, q + V((0, 0, ZH1 - .012)), (0, 0, -1), .013, GALV)
ZN = ZH1 + .113
b.lathe([(.05, 0), (.05, .006), (.03, .014), (.024, .016)], YEL, segments=40, base=(0, 0, ZN - .004), caps=False)    # weather shield
b.cylinder((0, 0, ZN + .008), (0, 0, ZN + .05), .026, GALV, segments=5)                  # pentagon operating nut
b.cylinder((0, 0, ZN + .05), (0, 0, ZN + .058), .012, GALV, segments=6)                  # hold-down nut
b.cylinder((0, 0, ZN + .058), (0, 0, ZN + .064), .007, GALV, segments=12)

# ---------------------------------------------------------------------------------------------- pressure monitoring
ga = math.radians(222)
gd = V((math.cos(ga), math.sin(ga), 0))
P.gauge_on_pipe(b, (0, 0, .735), .121, out=tuple(gd), face=(-1, -.25, 0), dia=.1, handle=(0, 0, 1))
# transmitter on a lower tapping (between W and S outlets), display facing the robot side
ta = math.radians(238)
td = V((math.cos(ta), math.sin(ta), 0))
t0 = V((0, 0, .5)) + td * .093
b.cylinder(t0, t0 + td * .03, .016, GALV, r2=.012, segments=12)
tv = P.instrument_valve(b, t0 + td * .03, td, handle=(0, 0, 1))
b.cylinder(tv, tv + td * .025, .011, SS, segments=6)                                       # process connection
tc = tv + td * .055
b.cylinder(tc - td * .03, tc + td * .03, .03, SS, segments=24)                             # sensor body
tb = tc + td * .03 + V((0, 0, .045))
b.cylinder(tc + td * .022 - V((0, 0, .0)), tc + td * .022 + V((0, 0, .03)), .012, SS, segments=12)    # neck
b.cylinder(tb - td * .045, tb + td * .045, .042, "painted_steel", segments=32)            # dual-compartment housing
for s in (-1, 1):
    b.cylinder(tb + td * s * .045, tb + td * s * .052, .044, "painted_steel", segments=32)  # threaded covers
    b.cylinder(tb + td * s * .052, tb + td * s * .056, .036, "painted_steel", segments=32)
b.cylinder(tb + td * .056, tb + td * .058, .03, "glass", segments=32)                     # display window
b.cylinder(tb + td * .0555, tb + td * .0565, .027, "emissive_white", segments=24)         # LCD
ug = td.cross(V((0, 0, 1))).normalized()
P.cable_gland(b, tb - V((0, 0, .04)) + ug * .0, (0, 0, -1), r=.009)
cg = tb - V((0, 0, .076))
b.tube_path([cg, cg - V((0, 0, .08)), V((cg.x * .8, cg.y * .8, ZT + .06)) + td * .02, V((cg.x * .78, cg.y * .78, ZC + .05)),
             V((cg.x * .78, cg.y * .78, ZC - .01))], .0095, BLK, bend_radius=.05, segments=10)   # flexible conduit
b.lathe([(.02, 0), (.02, .012), (.013, .02)], GALV, segments=12, base=V((cg.x * .78, cg.y * .78, ZC)), caps=False)  # conduit entry
# blank asset ID plate on the barrel, facing west
P.nameplate(b, (-.0985, .0, .395), (-1, 0, 0), w=.07, h=.05)

# ---------------------------------------------------------------------------------------------- guard bollards + marker
BR = P.OD[4] / 2
BP = .36
for i, j in ((-1, -1), (1, -1), (-1, 1)):
    P.bollard(b, i * BP, j * BP, ZC, .8, r=BR, bands=((.53, .07), (.66, .07)), seg=64)
# marker post (NE corner): DN80 post, red/white bands, square indicator plate facing south-west (H symbol)
MX, MY = BP, BP
MR = P.OD[3] / 2
b.cylinder((MX, MY, ZC - .06), (MX, MY, 1.66), MR, "painted_steel", segments=40, caps=False)
b.lathe([(MR + .03, ZC - .004), (MR + .012, ZC + .006), (MR + .001, ZC + .012)], "concrete", segments=32, base=(MX, MY, 0), caps=False)
for z0 in (.55, .85, 1.15):
    b.cylinder((MX, MY, z0), (MX, MY, z0 + .15), MR + .0012, RED, segments=32, caps=False)
b.lathe([(MR + .003, 0), (MR + .003, .006), (MR * .7, .012), (0, .014)], "painted_steel", segments=40, base=(MX, MY, 1.656))   # cap
nd = V((-1, -1, 0)).normalized()
pc = V((MX, MY, 1.555)) + nd * (MR + .012)
for z in (1.49, 1.62):                                                                      # band clamps
    b.torus((MX, MY, z), (0, 0, 1), MR + .003, .003, GALV, segments=24, segments2=4)
with b.frame(P.wall_frame(pc, nd)):
    b.box((0, 0, -.009), (.08, .06, .018), GALV)                                            # bracket
    b.box((0, 0, .002), (.2, .2, .004), RED, bevel=.0015)
    b.box((0, 0, .0045), (.176, .176, .001), "painted_steel")
    for x in (-.045, .045):
        b.box((x, 0, .0055), (.022, .12, .001), BLK)                                        # 'H' symbol
    b.box((0, 0, .0055), (.068, .02, .001), BLK)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cylinder((sx * .085, sy * .085, .004), (sx * .085, sy * .085, .007), .004, GALV, segments=8)

# telemetry cabinet ("cabinet reference") clamped to the marker post, door facing south-west
TZ = 1.1
with b.frame(P.wall_frame(V((MX, MY, TZ)) + nd * (MR - .002), nd)):
    b.box((0, 0, .006), (.16, .34, .012), GALV, bevel=.002)                                   # mounting plate
    for y in (-.1, .1):                                                                       # U-bolts round the post
        b.torus((0, y, -MR + .002), (0, 1, 0), MR + .006, .004, GALV, segments=20, segments2=6, arc=math.pi, start=math.pi, xdir=(1, 0, 0))
        for x in (-1, 1):
            b.cylinder((x * (MR + .006), y, -MR + .002), (x * (MR + .006), y, .02), .004, GALV, segments=8)
            P.hex_nut(b, (x * (MR + .006), y, .012), (0, 0, 1), .008, GALV)
    W_, H_, D_ = .22, .3, .12
    z0 = .012
    b.box((0, 0, z0 + D_ / 2), (W_, H_, D_), SS, bevel=.006)                                 # body
    b.box((0, 0, z0 + D_ + .006), (W_ - .02, H_ - .02, .012), SS, bevel=.004)               # door
    for (cx, cy, sx_, sy_) in ((0, H_ / 2 - .008, W_ - .006, .004), (0, -H_ / 2 + .008, W_ - .006, .004),
                               (W_ / 2 - .008, 0, .004, H_ - .006), (-W_ / 2 + .008, 0, .004, H_ - .006)):
        b.box((cx, cy, z0 + D_ + .0015), (sx_, sy_, .003), "rubber")                          # door gasket
    for y in (-.09, .09):
        P.hinge(b, (-W_ / 2 + .004, y, z0 + D_ + .004), length=.05, r=.005, axis=(0, 1, 0), mat=SS)
    b.box((.02, .07, z0 + D_ + .0125), (.12, .07, .002), BLK, bevel=.001)                     # window frame
    b.box((.02, .07, z0 + D_ + .0138), (.1, .052, .001), "glass")
    for x in (-.01, .02, .05):
        b.cylinder((x, .045, z0 + D_ + .013), (x, .045, z0 + D_ + .016), .004, "emissive_white", segments=10)   # status LEDs
    b.cylinder((.08, -.06, z0 + D_ + .012), (.08, -.06, z0 + D_ + .022), .012, BLK, segments=16)   # quarter-turn lock
    b.box((.08, -.06, z0 + D_ + .026), (.008, .026, .008), BLK, bevel=.002)
    P.text_plate(b, (-.01, -.06, z0 + D_ + .012), (0, 0, 1), .11, .05, up=(0, 1, 0), lines=2)   # cabinet reference label
    b.box((0, H_ / 2 + .006, z0 + D_ / 2 + .01), (W_ + .02, .006, D_ + .04), SS, rot=Euler((-.12, 0, 0)), bevel=.002)   # rain hood
    b.cylinder((.07, H_ / 2 + .008, z0 + .03), (.07, H_ / 2 + .02, z0 + .03), .012, BLK, segments=12)   # antenna base
    b.cylinder((.07, H_ / 2 + .02, z0 + .03), (.07, H_ / 2 + .17, z0 + .03), .0055, BLK, segments=10)
    b.lathe([(.0055, 0), (.004, .006), (0, .008)], BLK, segments=10, base=(.07, H_ / 2 + .17, z0 + .03), axis=(0, 1, 0))
    P.cable_gland(b, (-.05, -H_ / 2, z0 + .05), (0, -1, 0), r=.01)
    P.cable_gland(b, (.03, -H_ / 2, z0 + .05), (0, -1, 0), r=.008)
# conduit from the cabinet gland down the post into the collar, with saddle clips
cab = V((MX, MY, TZ)) + nd * (MR - .002 + .062)
p_top = V((cab.x, cab.y, TZ - .15 - .036))
tside = V((1, -1, 0)).normalized()
gp = p_top - tside * .05
b.tube_path([gp, gp - V((0, 0, .1)), V((MX, MY, .8)) + nd * (MR + .012), V((MX, MY, ZC + .03)) + nd * (MR + .012),
             V((MX, MY, ZC - .01)) + nd * (MR + .012)], .01, GALV, bend_radius=.06, segments=12)
for z in (.45, .7):
    b.torus(V((MX, MY, z)) + nd * (MR + .012), (0, 0, 1), .0115, .0025, GALV, segments=12, segments2=4)
    b.box(V((MX, MY, z)) + nd * (MR + .004), (.03, .03, .014), GALV)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-.4727, -.48, -.05), (.4727, .48, 1.75))
LAND = V((-2.974, -.395, 0)); AIM = V((-.188, -.016, .75))
P.finish(ASSET, b, {
    "semantic": "fire_hydrant", "name": "Water point H-3 (pillar hydrant)", "scenario": "civildefence", "catalogue_id": "HYDRANT-H3",
    "placement": {"upgrade_in_place": "HYDRANT-H3", "offset": [0, 0, 0], "yaw_deg": 0,
                  "frame": "original Fire_Hydrant mesh frame: Blender +X = scene +x (east), +Y = scene +z (north), pivot = original pivot"},
    "orientation": "west (-X) faces the robot landing: 65 mm outlet, gauge, transmitter and ID plate; 65 mm outlet east (+X); "
                   "100 mm Storz pumper south (-Y, towards HydrantTag); marker post NE with plate facing south-west",
    "original_bounds_m": [[-.4727, -.48, .02], [.4727, .48, 1.75]],
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "notes": "Concrete collar (30 mm embed), bury flange, breakaway flange pair, two 65 mm instantaneous + one 100 mm Storz outlet, "
             "yellow caps with chains, bonnet with pentagon nut, gauge + transmitter, 3 guard bollards + marker post."},
    box=(.9454, .96, 1.73), diag=(0.0, 4.4), tris=(40000, 120000), envelope=ENV, footprint=(-.4727, -.48, .4727, .48),
    colliders=[("collar", (0, 0, .035), (.91, .91, .13)), ("body", (0, 0, .55), (.3, .3, .9))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((-1.5, -1.6, 1.5)), V((0, 0, .6)), 40),
           ("close_head", V((-.85, -.35, .95)), V((-.1, -.05, .7)), 40),
           ("close_pumper", V((.25, -.95, .7)), V((0, -.15, .6)), 40),
           ("close_base", V((-.6, -.75, .45)), V((0, 0, .2)), 40),
           ("marker", V((-.3, -.6, 1.6)), V((.36, .36, 1.5)), 40)])
