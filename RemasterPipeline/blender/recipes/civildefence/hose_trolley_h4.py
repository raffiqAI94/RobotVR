"""cd.hose_trolley_h4 - "Hose service trolley" HOSE-H4: two-wheel twin hose-reel trolley with branch pipes and
layflat hose rolls (fictional, no maker marks).

Upgrade-in-place visual for catalogue object HOSE-H4 (original mesh HoseTrolley, scene pos (-19.8, 0.23, 8.0),
yaw -13). Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw -13 (the object's own yaw).
  Blender +X = original local +x (handle end), +Y = original local +z, +Z up; pivot = original pivot (z 0 = apron).
Original bounds (Blender axes): x -0.73..0.73, y -0.532..0.532, z 0..1.22 (1.46 x 1.064 x 1.22, diag 2.18 local).
Facts kept: wheels at the -X end, handle at +X, reels on a shaft across Y (as the original reel); the robot views the
-Y side (landing local (1.05, -2.64)) and aims at the -Y reel flange (0.13, -0.38, 0.75) ("reel travel").

Contents: tubular red frame (side frames, handle with rubber grip, stand legs with rubber feet, cross bars, mesh
tray), axle with two pneumatic wheels and mudguards, two independent galvanised reels on a common shaft (pillow-block
bearings, pressed flanges with rolled rims and ribs, drum, wound rubber hose, winding cranks, reel lock plunger),
hose ends with instantaneous couplings to two branch pipes in tray clips, two rolled layflat hoses, ID plate.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "cd.hose_trolley_h4"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
RED, GALV, SS, BLK, RUB, WHITE = "painted_steel_red", "galvanized_steel", "brushed_steel", "black_plastic", "rubber", "painted_steel"
TR = .0167                                 # frame tube radius (33.7 mm)
YF = .37                                   # side frame plane
A = (-.38, .2)                             # axle (x, z)
B = (-.10, .72)                            # reel shaft (x, z)
H1, H2 = (.55, .99), (.655, 1.055)         # handle
LEG0, FOOT = (.25, .858), (.45, .03)
WR = .2                                    # wheel radius

# ---------------------------------------------------------------------------------------------- frame
for s in (-1, 1):
    y = s * YF
    P.route(b, [(A[0], y, A[1]), (B[0], y, B[1]), (H1[0], y, H1[1]), (H2[0], y, H2[1])], r=TR, mat=RED, bend=.08, welds=False)
    P.route(b, [(LEG0[0], y, LEG0[1]), (FOOT[0], y, FOOT[1] + .02)], r=TR, mat=RED, welds=False)
    P.route(b, [(A[0] + .01, y, A[1]), (.41, y, .225)], r=TR, mat=RED, welds=False)                # lower rail
    b.lathe([(.032, 0), (.032, .02), (.022, .032), (TR, .036)], RUB, segments=24, base=(FOOT[0], y, 0))   # rubber foot
    b.cylinder((FOOT[0], y, .03), (FOOT[0], y, .06), TR * 1.05, RED, segments=16)
    # axle bracket plate + reel bearing plate
    b.box((A[0], y + s * .0, A[1]), (.09, .008, .07), RED, bevel=.002)
    b.box((B[0], y, B[1] - .02), (.11, .008, .11), RED, bevel=.002)
for (x, z) in ((A[0], A[1] + .03), (-.02, .222), (.38, .225), (FOOT[0] - .01, .09)):            # cross bars
    b.cylinder((x, -YF, z), (x, YF, z), TR * .9, RED, segments=16)
b.cylinder((H2[0], -YF - .004, H2[1]), (H2[0], YF + .004, H2[1]), TR, RED, segments=16)             # handle bar
for s in (-1, 1):
    b.lathe([(TR, 0), (.023, .006), (.023, .2), (TR, .206)], RUB, segments=20, base=(H2[0], s * .1, H2[1]), axis=(0, s, 0), caps=False)
    for k in range(10):
        b.torus((H2[0], s * (.12 + k * .016), H2[1]), (0, 1, 0), .023, .0025, RUB, segments=20, segments2=4)
# mesh tray on the cross bars
b.box((.03, 0, .222 + TR * .9 + .008), (.68, .7, .016), "steel_grating")
for s in (-1, 1):
    b.box((.03, s * .352, .222 + TR * .9 + .022), (.68, .006, .04), RED)
for x in (-.31, .37):
    b.box((x, 0, .222 + TR * .9 + .022), (.006, .7, .04), RED)

# ---------------------------------------------------------------------------------------------- axle, wheels, mudguards
b.cylinder((A[0], -YF, A[1]), (A[0], YF, A[1]), .02, RED, segments=16)                              # axle beam
b.cylinder((A[0], -.44, WR), (A[0], .44, WR), .012, GALV, segments=12)
for s in (-1, 1):
    P.wheel(b, (A[0], s * .47, WR), (0, 1, 0), 2 * WR, .08, rim_mat=GALV, seg=48, lugs=28)
    P.hex_nut(b, (A[0], s * .508, WR), (0, s, 0), .018, GALV)
    b.cylinder((A[0], s * .52, WR - .012), (A[0], s * .52, WR + .012), .0018, GALV, segments=6)      # split pin
    for k in (-1, 1):
        b.box((A[0], s * .4, WR), (.03, .07, .02), GALV)                                            # collar/spacer
    # mudguard over the wheel (galvanised arc) with stay to the frame
    b.lathe([(WR + .03, -.055), (WR + .036, -.055), (WR + .036, .055), (WR + .03, .055), (WR + .03, -.055)], GALV, segments=24,
            base=(A[0], s * .47, WR), axis=(0, 1, 0), arc=math.radians(130), start=math.radians(205), xdir=(1, 0, 0))
    # mudguard stay: round rod from the rear upright to the underside of the guard, flattened ends
    zs = WR + .215
    xs = A[0] + (zs - A[1]) / (B[1] - A[1]) * (B[0] - A[0])                                 # point on the rear upright
    b.tube_path([(xs, s * (YF + TR * .8), zs), (xs - .02, s * .43, zs + .005), (A[0] + .05, s * .455, WR + .224)], .006, GALV,
                bend_radius=.02, segments=8)
    b.box((A[0] + .05, s * .47, WR + .226), (.03, .05, .004), GALV)

# ---------------------------------------------------------------------------------------------- reels
b.cylinder((B[0], -.41, B[1]), (B[0], .41, B[1]), .02, SS, segments=20)                            # reel shaft
for s in (-1, 1):                                                                                   # pillow-block bearings
    c = V((B[0], s * (YF + .025), B[1] - .03))
    b.box(c, (.12, .04, .03), GALV, bevel=.004)
    b.cylinder((B[0], s * (YF + .005), B[1]), (B[0], s * (YF + .045), B[1]), .036, GALV, segments=24)
    for dx in (-.045, .045):
        P.hex_nut(b, (B[0] + dx, s * (YF + .025), B[1] - .045), (0, 0, -1), .012, GALV)
        b.cylinder((B[0] + dx, s * (YF + .025), B[1] - .07), (B[0] + dx, s * (YF + .025), B[1] - .01), .0055, GALV, segments=8)
    b.cylinder((B[0], s * (YF + .045), B[1]), (B[0], s * (YF + .06), B[1]), .016, GALV, segments=6)   # grease nipple boss
RF, RD, RH = .37, .13, .306                 # flange radius, drum radius, outer hose layer radius
HW = .016                                   # hose radius
for s in (-1, 1):
    yi, yo = s * .03, s * .33
    for yf, outer in ((yi, False), (yo, True)):
        d = V((0, s if outer else -s, 0))
        base = V((B[0], yf, B[1]))
        fl = b.lathe([(.05, 0), (RF - .01, 0), (RF, .002), (RF, .006), (.05, .006)], GALV, segments=72, base=base - d * .003, axis=d, caps=False)
        P.planar_uv_along(b, fl, d)                                                          # isotropic disc UVs (V-003)
        b.torus(base, d, RF, .006, GALV, segments=72, segments2=6)                                   # rolled rim
        b.lathe([(.05, .006), (.07, .014), (.07, .02), (.05, .02)], GALV, segments=32, base=base - d * .003, axis=d, caps=False)   # hub boss
        if outer:
            for k in range(6):                                                                       # pressed radial ribs
                a = 2 * math.pi * k / 6 + .3
                u = V((math.cos(a), 0, math.sin(a)))
                c = base + d * .006 + u * (RF * .55)
                with b.frame(rlib.frame_matrix(c, z=d, x=u)):
                    b.box((0, 0, .002), (RF * .62, .022, .006), GALV, bevel=.0025)
                hole = base + d * .004 + V((math.cos(a + math.pi / 6), 0, math.sin(a + math.pi / 6))) * (RF * .6)
                b.cylinder(hole, hole + d * .003, .035, BLK, segments=20)                                # lightening holes (dark)
    b.cylinder((B[0], yi, B[1]), (B[0], yo, B[1]), RD, GALV, segments=48)                            # drum
    b.cylinder((B[0], yi + s * .007, B[1]), (B[0], yo - s * .007, B[1]), RH - HW * .7, RUB, segments=48)   # inner hose layers
    n = 9
    for k in range(n):                                                                               # outer layer turns
        y = yi + s * (.007 + HW + k * (.3 - .014 - 2 * HW) / (n - 1))
        b.torus((B[0], y, B[1]), (0, 1, 0), RH, HW, RUB, segments=56, segments2=8)
    # winding crank on the outer shaft end
    ce = V((B[0], s * .43, B[1]))
    b.cylinder(V((B[0], s * .41, B[1])), ce + V((0, s * .012, 0)), .025, RED, segments=20)
    arm = V((math.cos(.9), 0, -math.sin(.9))) * .15
    with b.frame(rlib.frame_matrix(ce + V((0, s * .006, 0)) + arm / 2, z=(0, s, 0), x=arm.normalized())):
        b.box((0, 0, 0), (.16, .03, .012), RED, bevel=.004)
    kp = ce + arm + V((0, s * .012, 0))
    b.cylinder(kp, kp + V((0, s * .02, 0)), .008, SS, segments=10)
    b.lathe([(.016, 0), (.019, .02), (.017, .06), (.012, .072), (0, .074)], BLK, segments=20, base=kp + V((0, s * .012, 0)), axis=(0, s, 0))
# reel lock plunger on the -Y side frame (robot side)
lp = V((B[0] + .2, -YF - .012, B[1] + .1))
b.box(lp + V((0, .012, 0)), (.05, .008, .05), RED)
b.cylinder(lp, lp + V((0, .012, 0)), .014, SS, segments=16)
b.cylinder(lp - V((0, .03, 0)), lp, .018, SS, segments=16)
b.lathe([(.018, 0), (.022, .012), (.02, .03), (0, .034)], RED, segments=20, base=lp - V((0, .03, 0)), axis=(0, -1, 0))
b.cylinder(lp + V((0, .012, 0)), lp + V((0, .045, 0)), .006, SS, segments=10)

# ---------------------------------------------------------------------------------------------- hose ends, branch pipes
for s in (-1, 1):
    yh = s * .2
    x0 = B[0] + RH + HW
    b.tube_path([(x0, yh, B[1] + .02), (x0, yh, B[1] - .2), (x0 + .02, yh, .36), (x0 + .07, yh, .29), (.3, yh, .282)], HW, RUB,
                bend_radius=.06, segments=16)
    # instantaneous coupling pair
    b.lathe([(HW, 0), (.022, .006), (.022, .03), (.03, .034), (.03, .05), (.028, .056), (.024, .056)], SS, segments=24, base=(.3, yh, .282),
            axis=(1, 0, 0), caps=False)
    for k in range(6):
        a = 2 * math.pi * k / 6
        b.cylinder((.335, yh + .03 * math.cos(a), .282 + .03 * math.sin(a)), (.35, yh + .03 * math.cos(a), .282 + .03 * math.sin(a)), .004, SS, segments=6)
    # branch pipe: inlet, body with grip, shut-off lever, nozzle
    b.lathe([(.026, 0), (.026, .02), (.022, .03), (.02, .2), (.017, .3), (.013, .34), (.016, .345), (.016, .35), (.009, .352)], SS, segments=28,
            base=(.356, yh, .282), axis=(1, 0, 0), caps=False)
    b.lathe([(.022, 0), (.026, .01), (.026, .11), (.022, .12)], BLK, segments=24, base=(.42, yh, .282), axis=(1, 0, 0), caps=False)
    for k in range(6):
        b.torus((.432 + k * .016, yh, .282), (1, 0, 0), .026, .0022, BLK, segments=24, segments2=4)
    b.box((.56, yh, .315), (.1, .014, .012), BLK, rot=Euler((0, -.25, 0)), bevel=.003)            # lever
    b.cylinder((.53, yh - .016, .29), (.53, yh + .016, .29), .007, SS, segments=10)
    # tray clips holding the branch
    for x in (.45, .62):
        b.lathe([(.024, -.006), (.03, -.006), (.03, .006), (.024, .006), (.024, -.006)], SS, segments=16, base=(x, yh, .282), axis=(1, 0, 0),
                arc=math.radians(220), start=math.radians(70), xdir=(0, 0, 1))
        b.box((x, yh, .248), (.02, .05, .01), SS)
        for k in (-1, 1):
            b.box((x, yh + k * .026, .262), (.012, .004, .03), SS)
# layflat hose rolls (two, lying flat at the rear of the tray)
ZT = .222 + TR * .9 + .016
for s in (-1, 1):
    c = V((-.14, s * .175, ZT))
    prof = [(.05, 0), (.17, 0), (.175, .004), (.175, .061), (.17, .065), (.05, .065), (.045, .06), (.045, .005)]
    b.lathe(prof, WHITE, segments=56, base=c, caps=False)
    for k in range(5):                                                                     # visible flat-hose layers on top
        b.torus(c + V((0, 0, .065)), (0, 0, 1), .07 + k * .022, .0018, WHITE, segments=56, segments2=4)
# strap retaining the rolls
for s in (-1, 1):
    b.box((-.14, s * .175, ZT + .068), (.03, .36, .004), BLK)
# ID plate on the -Y side frame
lz = .5
lx = LEG0[0] + (LEG0[1] - lz) / (LEG0[1] - FOOT[1] - .02) * (FOOT[0] - LEG0[0])
b.box((lx, -YF - TR - .002, lz), (.11, .006, .06), RED, bevel=.002)                               # plate tab welded to the leg
P.nameplate(b, (lx, -YF - TR - .005, lz), (0, -1, 0), w=.1, h=.05)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-.73, -.532, -.005), (.73, .532, 1.22))     # tread lugs touch 2 mm into the ground (contact patch)
LAND = V((1.05, -2.644, 0)); AIM = V((.128, -.38, .753))
P.finish(ASSET, b, {
    "semantic": "hose_reel_trolley", "name": "Hose service trolley HOSE-H4", "scenario": "civildefence", "catalogue_id": "HOSE-H4",
    "placement": {"upgrade_in_place": "HOSE-H4", "offset": [0, 0, 0], "yaw_deg": -13,
                  "frame": "original HoseTrolley mesh frame (object yaw -13 in the scene): Blender +X = local +x (handle), +Y = local +z"},
    "orientation": "wheels at -X, handle and branch pipes at +X; reel shaft along Y; the -Y side (reel flange, lock plunger, ID plate) "
                   "faces the robot landing",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-.73, -.532, 0], [.73, .532, 1.22]]},
    box=(1.46, 1.064, 1.22), diag=(0.0, 4.4), tris=(40000, 120000), envelope=ENV, footprint=(-.73, -.532, .73, .532),
    colliders=[("body", (0, 0, .6), (1.4, 1.0, 1.2))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((1.8, -1.9, 1.6)), V((0, 0, .6)), 40),
           ("close_reel", V((.4, -1.2, .95)), V((-.1, -.33, .72)), 40),
           ("close_wheel", V((-.9, -1.0, .5)), V((-.38, -.47, .22)), 40),
           ("close_tray", V((.95, -.75, .9)), V((.25, 0, .3)), 40),
           ("back", V((-1.6, 1.5, 1.4)), V((0, 0, .6)), 40)])
