"""po.cordon_barrier_b02 - "North cordon B-02": two interlocked water-filled road barriers (red + white) with steel
barricade panels, retro-reflective chevron boards and a battery warning beacon (fictional, no markings or text).

Upgrade-in-place visual for catalogue object BARRIER-ZONE-02 (original mesh Traffic_Control_Barrier, scene pos
(-1.0, 0.10, 23.0), yaw 0). Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw 0.
  Blender +X = scene +x (east), +Y = scene +z (north), +Z up; pivot = original pivot (z 0 = road surface).
Original bounds (Blender axes): x -1.6..1.6, y -0.475..0.475, z 0..1.48 (3.2 x 0.95 x 1.48, diag 3.65, class < 4.5).
Facts kept: barrier line along X (across the street) in the original 3.2 m footprint; the robot views the SOUTH face
(-Y; landing local (2.25, -2.98)) and aims at (0.57, -0.34, 0.99): the beacon battery box and the beacon hang on the
south face there ("beacon charge"). CordonTag (B-02) stays a separate plate 1.2 m south-west.

Contents: two 1.48 m water-filled barrier units (moulded body with foot, ribs and rounded top, rubber feet, fill cap,
drain plug, forklift slots, reflective strips on both faces), interlocking knuckles with a T-handle steel pin at the
joint and free knuckles at the ends, two galvanised barricade panels standing in moulded sockets (tube frame, bars),
red/white chevron boards on both faces, solar battery warning beacon with fresnel lens, battery box and cable.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "po.cordon_barrier_b02"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
RED, WHITE, GALV, SS, BLK, YEL, RUB = ("painted_steel_red", "painted_steel", "galvanized_steel", "brushed_steel", "black_plastic",
                                       "painted_steel_yellow", "rubber")
HX = .74                                     # unit half length
UNITS = [(-.76, RED, WHITE), (.76, WHITE, RED)]
ZT = .82                                     # barrier top

# moulded section (z, half-length offset, half width, corner radius): foot band, sloped body with two ribs, round top
SECTION = [(.003, 0, .25, .08), (.045, 0, .25, .08), (.055, -.004, .246, .078), (.06, -.009, .238, .072), (.078, -.009, .238, .072),
           (.084, -.004, .245, .076), (.115, -.005, .242, .075), (.2, -.008, .222, .072), (.3, -.011, .2, .07), (.37, -.012, .185, .068),
           (.375, -.016, .177, .064), (.395, -.016, .176, .064), (.4, -.013, .181, .066), (.5, -.015, .165, .066), (.59, -.017, .149, .062),
           (.595, -.021, .142, .058), (.615, -.021, .141, .058), (.62, -.018, .146, .06), (.7, -.02, .128, .06), (.75, -.024, .118, .058),
           (.785, -.032, .104, .055), (.805, -.045, .087, .05), (.815, -.06, .07, .045), (ZT, -.08, .052, .04)]


def slope_normal(z, side):
    """Outward normal of the moulded side face at height z (side -1 = south / -Y)."""
    for (z0, _, w0, _), (z1, _, w1, _) in zip(SECTION, SECTION[1:]):
        if z0 <= z <= z1:
            t = (w0 - w1) / max(z1 - z0, 1e-6)
            n = V((0, side, t)).normalized()
            return n, w0 + (w1 - w0) * (z - z0) / max(z1 - z0, 1e-6)
    return V((0, side, 0)), .2


for (cx, body, accent) in UNITS:
    P.rounded_rect_loft(b, (cx, 0), [(z, HX + dx, w, r) for z, dx, w, r in SECTION], body, seg=14)
    for y in (-.15, .15):                                                                     # rubber feet
        b.box((cx, y, .0015), (2 * HX - .16, .06, .003), RUB)
    for s in (-1, 1):
        for x in (-.36, .36):                                                                 # forklift slots
            b.box((cx + x, s * .2505, .028), (.2, .006, .03), BLK, bevel=.001)
        for zc in (.27, .5):                                                                  # retro-reflective tape in moulded frames
            n, w = slope_normal(zc, s)
            c = V((cx, s * w, zc)) + n * .0005
            with b.frame(P.wall_frame(c, n)):
                for (fx, fy, sx_, sy_) in ((0, .052, 1.0, .012), (0, -.052, 1.0, .012), (.494, 0, .012, .116), (-.494, 0, .012, .116)):
                    b.box((fx, fy, .002), (sx_, sy_, .006), body, bevel=.002)                  # raised moulded frame
                b.box((0, 0, .0008), (.96, .08, .0016), WHITE if body == RED else RED)          # tape
                for k in range(16):                                                            # prism cell seams
                    b.box((-.45 + k * .06, 0, .0017), (.002, .078, .0004), BLK if body == WHITE else WHITE)
    # fill cap (top) and drain plug (south side, at the base)
    fc = V((cx + .42, 0, ZT))
    b.lathe([(.06, -.004), (.06, .012), (.055, .02), (0, .024)], BLK, segments=32, base=fc)
    for k in range(12):
        a = 2 * math.pi * k / 12
        b.box(fc + V((math.cos(a) * .06, math.sin(a) * .06, .006)), (.008, .008, .016), BLK, rot=Euler((0, 0, a)))
    n, w = slope_normal(.035, -1)
    dp = V((cx - .52, -w, .035))
    b.cylinder(dp + V((0, .004, 0)), dp - V((0, .014, 0)), .028, BLK, segments=20)
    b.box(dp - V((0, .016, 0)), (.034, .006, .008), BLK)
    # carry handles moulded into the top ridge (dark recesses)
    for x in (-.45, .05):
        b.box((cx + x, 0, ZT - .02), (.2, .06, .04), BLK, bevel=.01)

# ---------------------------------------------------------------------------------------------- interlocking knuckles + pin
KR = .046


def knuckle(x_end, sgn, z0, z1, mat):
    """Moulded lug sticking out of a unit end (sgn = direction out of the unit) with its web to the body."""
    c = V((x_end + sgn * .045, 0, 0))
    b.cylinder(c + V((0, 0, z0)), c + V((0, 0, z1)), KR, mat, segments=32)
    b.box((x_end + sgn * .015, 0, (z0 + z1) / 2), (.06, .07, z1 - z0), mat, bevel=.008)


# joint at x 0: unit 1 (red, +X end at -0.02) female lugs, unit 2 (white, -X end at +0.02) male lugs, interleaved
for z0 in (.12, .46):
    knuckle(-.02, 1, z0, z0 + .13, RED)
for z0 in (.29, .63):
    knuckle(.02, -1, z0, z0 + .13, WHITE)
pin = V((.025, 0, 0))
b.cylinder(pin + V((0, 0, .1)), pin + V((0, 0, .8)), .014, GALV, segments=16)
b.cylinder(pin + V((0, 0, .8)), pin + V((0, 0, .815)), .022, GALV, segments=16)
b.cylinder(pin + V((-.07, 0, .83)), pin + V((.07, 0, .83)), .011, GALV, segments=12)                  # T-handle
b.cylinder(pin + V((0, 0, .815)), pin + V((0, 0, .835)), .012, GALV, segments=12)
for s in (-1, 1):
    b.lathe([(.011, 0), (.016, .01), (.016, .03), (.013, .036)], BLK, segments=12, base=pin + V((s * .07, 0, .83)), axis=(s, 0, 0))
# free knuckles at the outer ends (as cast, for chaining further units)
for z0 in (.29, .63):
    knuckle(-.76 - HX, -1, z0, z0 + .13, RED)
for z0 in (.12, .46):
    knuckle(.76 + HX, 1, z0, z0 + .13, WHITE)

# ---------------------------------------------------------------------------------------------- barricade panels
TR = .0167
ZR0, ZR1 = .885, 1.375                       # bottom rail, top rail
for (cx, body, accent) in UNITS:
    for x in (-.55, .55):                                                                  # moulded sockets
        b.lathe([(.034, -.01), (.036, .006), (.03, .014), (TR + .002, .014), (TR + .002, -.01)], BLK, segments=24,
                base=(cx + x, 0, ZT - .004), caps=False)
    b.tube_path([(cx - .55, 0, ZT - .06), (cx - .55, 0, ZR1), (cx + .55, 0, ZR1), (cx + .55, 0, ZT - .06)], TR, GALV,
                bend_radius=.07, segments=16)
    b.cylinder((cx - .55, 0, ZR0), (cx + .55, 0, ZR0), TR * .9, GALV, segments=16)
    for k in range(10):                                                                    # infill bars
        x = cx - .45 + k * .1
        b.cylinder((x, 0, ZR0), (x, 0, ZR1 - TR * .6), .008, GALV, segments=12)
        for z in (ZR0 + .005, ZR1 - TR * .6 - .005):
            b.torus((x, 0, z), (0, 0, 1), .0082, .0018, GALV, segments=12, segments2=4)       # fillet welds
    for s in (-1, 1):                                                                       # chevron boards both faces
        P.stripe_panel(b, (cx, s * (TR * .2 + .009), 1.16), (0, s, 0), 1.0, .2, mats=(RED, WHITE), stripe=.1, angle=45, t=.003,
                       mirror=((cx > 0) != (s > 0)))
        b.box((cx, s * (.0085), 1.16), (1.02, .003, .22), GALV)                             # backing plate
        for x in (-.42, .42):
            for z in (1.07, 1.25):
                b.box((cx + x, s * .013, z), (.025, .008, .03), GALV)                        # U-clips over the bars
                P.hex_nut(b, (cx + x, s * .017, z), (0, s, 0), .008, GALV)
    for x in (-.55, .55):                                                                  # reflective collars on the legs
        b.cylinder((cx + x, 0, ZT + .02), (cx + x, 0, ZT + .06), TR + .0012, accent, segments=16)

# ---------------------------------------------------------------------------------------------- warning beacons + batteries


def beacon(LX, s):
    """Solar battery warning beacon clamped to a top rail, lens facing side s (-1 south / +1 north), battery box hung
    on the bottom rail on the same face, cable between them."""
    b.torus((LX, 0, ZR1), (1, 0, 0), TR + .004, .005, GALV, segments=16, segments2=6)              # clamp on the top rail
    b.box((LX, s * .03, ZR1 - .002), (.03, .03, .03), GALV, bevel=.003)
    lc = V((LX, s * .085, 1.405))
    P.rounded_rect_loft(b, (lc.x, lc.y), [(lc.z - .062, .075, .03, .02), (lc.z + .055, .075, .03, .02), (lc.z + .062, .07, .026, .016)], BLK, seg=6)
    b.box((LX, s * .045, 1.405), (.04, .03, .05), BLK, bevel=.005)                                 # body-to-bracket boss
    d = V((0, s, 0))
    lp = V((LX, s * .115, 1.398))
    b.lathe([(.056, 0), (.056, .006), (.05, .014), (.03, .02), (0, .022)], YEL, segments=40, base=lp, axis=d)
    for k in range(4):                                                                             # fresnel rings
        b.torus(lp + d * (.011 + .003 * (3 - k)), d, .012 + k * .011, .0012, YEL, segments=32, segments2=4)
    b.cylinder(lp - d * .002, lp + d * .004, .012, "emissive_white", segments=16)
    b.torus(lp, d, .057, .004, BLK, segments=40, segments2=6)                                       # bezel
    b.box((LX, s * .085, 1.47), (.11, .05, .004), "painted_steel_blue")                             # solar cell on the lid
    b.box((LX, s * .085, 1.4725), (.1, .04, .001), "glass")
    b.cylinder((LX + .05, s * .06, 1.338), (LX + .05, s * .06, 1.325), .006, BLK, segments=8)       # switch
    bb = V((LX, s * .06, .99))
    b.box((LX, s * .035, ZR0 + .01), (.13, .05, .02), GALV)                                         # hook plate over the rail
    for x in (-.045, .045):
        b.torus((LX + x, 0, ZR0), (1, 0, 0), TR + .003, .004, GALV, segments=14, segments2=4, arc=math.pi, start=0, xdir=(0, 0, 1))
    P.rounded_rect_loft(b, (bb.x, bb.y), [(bb.z - .1, .08, .035, .012), (bb.z + .1, .08, .035, .012), (bb.z + .108, .075, .03, .008)], BLK, seg=4)
    b.box((LX, s * .096, bb.z + .03), (.12, .003, .08), "painted_steel")                              # label field (blank)
    for k in range(3):
        b.box((LX - .02, s * .098, bb.z + .05 - k * .02), (.07, .001, .008), BLK)
    b.cylinder((LX + .045, s * .095, bb.z - .05), (LX + .045, s * .1, bb.z - .05), .007, "emissive_white", segments=12)   # charge LED
    b.box((LX - .03, s * .097, bb.z - .05), (.04, .004, .02), BLK, bevel=.002)                       # latch
    P.cable_gland(b, (LX + .05, s * .06, bb.z + .108), (0, 0, 1), r=.006)
    b.tube_path([(LX + .05, s * .06, bb.z + .14), (LX + .05, s * .06, bb.z + .2), (LX + .06, s * .04, 1.25), (LX + .06, s * .07, 1.33)], .0045, BLK,
                bend_radius=.03, segments=8)


def end_pin(px, top_eye_x):
    """Connection pin kept in a free end knuckle (T-handle across Y) with its retaining chain to the unit top."""
    pp = V((px, 0, 0))
    b.cylinder(pp + V((0, 0, .26)), pp + V((0, 0, .8)), .014, GALV, segments=16)
    b.cylinder(pp + V((0, 0, .8)), pp + V((0, 0, .815)), .022, GALV, segments=16)
    b.cylinder(pp + V((0, -.07, .83)), pp + V((0, .07, .83)), .011, GALV, segments=12)
    b.cylinder(pp + V((0, 0, .815)), pp + V((0, 0, .835)), .012, GALV, segments=12)
    for s_ in (-1, 1):
        b.lathe([(.011, 0), (.016, .01), (.016, .03), (.013, .036)], BLK, segments=12, base=pp + V((0, s_ * .07, .83)), axis=(0, s_, 0))
    e = V((top_eye_x, 0, ZT + .006))
    b.box(e, (.03, .02, .012), BLK)
    b.torus(e + V((0, 0, .014)), (1, 0, 0), .009, .0028, GALV, segments=12, segments2=6)
    P.chain(b, pp + V((0, 0, .806)), e + V((0, 0, .02)), sag=.1, link=.02, wire=.0022, sides=8)


end_pin(-.76 - HX - .045, -.76 - HX + .3)
end_pin(.76 + HX + .045, .76 + HX - .3)
beacon(.571, -1)                         # south face, at the robot's aim point
beacon(-.95, 1)                          # north face (approaching traffic from the north)
# retaining chain from the pin's T-handle to an eye on the white unit's top
eye = V((.2, 0, ZT + .006))
b.box(eye, (.03, .02, .012), BLK)
b.torus(eye + V((0, 0, .014)), (1, 0, 0), .009, .0028, GALV, segments=12, segments2=6)
P.chain(b, pin + V((.0, 0, .806)), eye + V((0, 0, .02)), sag=.12, link=.02, wire=.0022, sides=8)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-1.6, -.475, 0.0), (1.6, .475, 1.48))
LAND = V((2.249, -2.984, 0)); AIM = V((.571, -.34, .987))
P.finish(ASSET, b, {
    "semantic": "cordon_barrier", "name": "North cordon B-02 (water-filled barriers + barricade panels)", "scenario": "police",
    "catalogue_id": "BARRIER-ZONE-02",
    "placement": {"upgrade_in_place": "BARRIER-ZONE-02", "offset": [0, 0, 0], "yaw_deg": 0,
                  "frame": "original Traffic_Control_Barrier mesh frame: Blender +X = scene +x (east), +Y = scene +z (north)"},
    "orientation": "barrier line along X; red unit at -X (west), white unit at +X (east); beacon and battery box on the SOUTH face "
                   "(-Y, robot side) at x +0.57; chevron boards on both faces",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-1.6, -.475, 0], [1.6, .475, 1.48]],
    "notes": "Plain variant for the two neighbouring Traffic_Control_Barrier objects: same recipe without the beacon (not built here)."},
    box=(3.2, .95, 1.48), diag=(0.0, 4.4), tris=(40000, 120000), envelope=ENV, footprint=(-1.6, -.475, 1.6, .475),
    colliders=[("barriers", (0, 0, .41), (3.08, .5, .82))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((2.6, -3.2, 2.2)), V((0, 0, .7)), 35),
           ("close_beacon", V((1.1, -1.0, 1.35)), V((.57, -.07, 1.2)), 40),
           ("close_joint", V((.6, -.9, .8)), V((0, 0, .45)), 40),
           ("north_face", V((-2.4, 2.8, 1.6)), V((0, 0, .7)), 35)])
