"""veh.aerial_rescue_r01 - "Aerial rescue appliance R-01": turntable ladder with rescue cage on a 6x2 chassis
(fictional, no maker marks, no agency name or crest; generic Latin lettering only).

Upgrade-in-place visual for catalogue object RESCUE-UNIT-01 (original mesh AerialRescueAppliance.asset, scene pos
(-15.5, 0.235, 1.4), yaw 78). The overlay objects RescueCabGlazing and RescueApplianceMarkings (same transform) are
hidden by the integrator: this mesh contains its own glazing and markings. Built in the ORIGINAL mesh's local frame:
integrator offset (0, 0, 0), yaw = the object's own yaw (78).
  Blender +X = original local +x = vehicle FRONT (cab; scene south at yaw 78), +Y = original local +z = vehicle LEFT /
  driver side (scene east-north-east at yaw 78, the robot side), +Z up, z 0 = the ground under the tyres.
HARD LIMITS: inside the original local bounds x -4.58..4.93, y -1.52..1.52, z 0..5.36 (decoded from the mesh; the CSV
  "4.95 x 5.36 x 9.93" is the rotated world AABB); diagonal must stay in the 9-30 m class (original 11.33 m).
FROZEN QUIZ FACT: "R-01" must be readable near the cab. It is on both front doors (white, 0.22 m), on the cab front
  (0.10 m) and on a white unit-identification plate on the left rear cab quarter at the mission aim point
  (local (1.33, 1.19, 2.03) -> Blender (1.33, 1.19, 2.03)); the robot lands at Blender (3.68, 7.70) and looks at it.

Layout: cab-over crew cab x 1.25..4.46 (front axle x 3.20), body x -4.52..1.12 with H-outriggers stowed behind the cab
and at the rear (striped housings, jack legs, foot pads), roller-shutter lockers, tandem rear axles x -1.90 / -3.40
(twin tyres); turntable at x -1.85 on the body deck (slewing ring, side cheeks, heel pivot, twin elevation rams,
operator console with railings); four-section truss ladder stowed horizontally over the cab on a padded rest, rescue
cage at the tip over the cab front (grating floor, rails, kick plates, monitor, control box, work lamps); deck
walkways; rear access ladder, chevrons, lamp clusters, beacons.
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import parts as P
import rlib
import _heavy as H
from _heavy import PAINT, WHITE, DARK, BLK, RUB, GLASS, SS, GALV, GRATE, EMIT, YEL, BLUE, GREY, LIGHT, RED_EQ, TAIL, ybox
from mathutils import Vector, Euler, Matrix

ASSET = "veh.aerial_rescue_r01"
rlib.reset()
H.setup()
b = rlib.Builder(ASSET)
V = Vector

ENV = ((-4.58, -1.52, 0.0), (4.93, 1.52, 5.36))           # original local bounds (Blender frame)
HY = 1.25
X1, X0C = 4.46, 1.25                                       # cab front face, cab rear wall
XB1, XB0 = 1.12, -4.52                                     # body front / rear faces
FA, RA1, RA2 = 3.20, -1.90, -3.40                          # axles
R = .55
ZA = R - .012
ZB0, ZDK = .58, 2.50                                       # body sill bottom, body deck
CY = HY - .035
BAND = [(1.27, 1.39, WHITE), (1.245, 1.27, YEL)]
LAND = V((3.68, 7.70, 0)); AIM = V((1.326, 1.189, 2.029))  # mission landing / aim in this frame

# ---------------------------------------------------------------------------------------------- wheels, chassis
for s in (-1, 1):
    H.truck_wheel(b, FA, s * 1.085, s, R=R, W=.315, kind="front")
    for ra in (RA1, RA2):
        H.truck_wheel(b, ra, s * 1.11, s, R=R, W=.28, kind="outer")
        H.truck_wheel(b, ra, s * .805, s, R=R, W=.28, kind="inner", lugs=28)
for s in (-1, 1):
    ybox(b, -4.25, 4.10, s * .38, s * .47, .66, .96, DARK)                                # chassis rails
    b.cylinder((FA, s * .70, ZA), (FA, s * .93, ZA), .09, DARK, segments=20)
    for ra in (RA1, RA2):
        b.cylinder((ra, s * .60, ZA), (ra, s * .68, ZA), .11, DARK, segments=20)
        b.cylinder((ra + .25, s * .52, ZA + .05), (ra + .25, s * .52, ZA + .2), .07, DARK, segments=16)
    for xa_, l_ in ((FA, .72),):
        for k in range(4):
            ybox(b, xa_ - l_ + k * .05, xa_ + l_ - k * .05, s * .39, s * .46, ZA + .07 + k * .018, ZA + .085 + k * .018, DARK)
    for k in range(4):                                                                     # tandem bogie springs
        ybox(b, RA2 - .2 + k * .05, RA1 + .2 - k * .05, s * .39, s * .46, ZA + .07 + k * .018, ZA + .085 + k * .018, DARK)
    ybox(b, (RA1 + RA2) / 2 - .12, (RA1 + RA2) / 2 + .12, s * .37, s * .48, ZA + .05, .72, DARK)            # bogie trunnion
for xc in (3.8, 2.3, .9, -.6, -2.65, -4.1):
    ybox(b, xc - .04, xc + .04, -.38, .38, .74, .90, DARK)
b.i_beam((FA, -.72, ZA + .02), (FA, .72, ZA + .02), .12, .08, .014, .012, DARK)
for ra in (RA1, RA2):
    b.cylinder((ra, -.62, ZA), (ra, .62, ZA), .07, DARK, segments=20)
    b.lathe([(0, -.2), (.14, -.16), (.2, 0), (.14, .16), (0, .2)], DARK, segments=24, base=(ra, 0, ZA), axis=(1, 0, 0))
b.cylinder((RA1 + .18, 0, ZA), (1.9, 0, .64), .055, GALV, segments=16)
b.cylinder((RA2 + .18, 0, ZA), (RA1 - .18, 0, ZA), .05, GALV, segments=16)
ybox(b, 2.0, 3.85, -.36, .36, .48, 1.0, DARK, bevel=.04)                                    # engine / gearbox
b.cylinder((1.15, -.62, .55), (.75, -.62, .55), .12, SS, segments=24)                       # silencer (cab-body gap, right)

# ---------------------------------------------------------------------------------------------- cab (R-01 on the doors and front)
C = H.cab(b, X0C, X1, HY, FA, R, doors=[(4.17, 3.0), (2.90, 1.62)], crew_rows=((1.72, 1),), z_roof=3.05,
          door_text=[("R-01", 3.56, 1.72, .22), ("FIRE RESCUE", 3.56, 1.465, .072)], front_text="R-01", band=BAND)
xf = C["xf"]
H.light_bar(b, 4.0, 3.05, .92, depth=.24, h=.07, feet=False)                               # low-profile bar under the cage
for s in (-1, 1):
    rx = xf(2.62) - .14
    H.mirror_arm(b, (rx, s * (HY - .01), 2.62), (rx - .03, s * (HY + .1), 2.66), (rx - .06, s * (HY + .085), 2.25), s)
    H.lamp(b, (1.45, s * .95, 3.05), (0, 0, 1), .06, .03, YEL, up=(1, 0, 0), depth=.02)
    # unit identification plate at the mission aim point (rear cab quarter), both sides
    with b.frame(P.wall_frame((1.47, s * HY, 2.03), (0, s, 0))):
        b.box((0, 0, .002), (.27, .15, .004), BLK, bevel=.001)
        b.box((0, 0, .005), (.25, .13, .003), WHITE, bevel=.001)
    H.text(b, "R-01", (1.47, s * (HY + .0065), 2.03), (0, s, 0), .085, mat=BLK, depth=.0015, bold=.035)
ybox(b, 2.2, 2.8, -.35, .35, 3.05, 3.08, GREY, bevel=.01)                                  # roof hatch

# ---------------------------------------------------------------------------------------------- body core and sides
OF, OR_ = (1.12, .72), (-4.06, -4.46)                                                       # outrigger housings (x front, x rear)
G = [(.66, -.42, ZB0 + .04), (-.48, -1.20, ZB0 + .04), (-1.30, -2.62, 1.32), (-2.68, -3.98, 1.32)]   # lockers: x front, x rear, bottom
ZL1 = 2.40
ybox(b, -1.26, XB1, -CY, CY, .62, ZDK, PAINT)                                               # front body core
ybox(b, -4.02, -1.26, -CY, CY, 1.18, ZDK, PAINT)                                            # core over the tandem
ybox(b, -4.02, -1.26, -.60, .60, .86, 1.18, DARK)
ybox(b, XB0, -4.02, -CY, CY, .62, ZDK, PAINT)                                               # rear core
PIL = [(G[0][0], OF[1]), (G[1][0], G[0][1]), (G[2][0], G[1][1]), (G[3][0], G[2][1]), (OR_[0], G[3][1]), (XB0, OR_[1])]
for s in (-1, 1):
    for xa_, xb_ in PIL:
        z0p = 1.18 if (xa_, xb_) == (G[3][0], G[2][1]) else ZB0                               # pillar between the two upper lockers
        ybox(b, xa_, xb_, s * (HY - .05), s * HY, z0p, ZDK, PAINT, bevel=.004)
    ybox(b, XB0, XB1, s * (HY - .05), s * HY, ZL1, ZDK, PAINT, bevel=.004)                # top rail
    ybox(b, XB0 + .02, XB1 - .02, s * HY, s * (HY + .002), 2.43, 2.47, WHITE)
    for xa_, xb_, z0 in G[:2]:
        ybox(b, xb_, xa_, s * (HY - .05), s * HY, ZB0, z0, PAINT)
    for xa_, xb_, z0 in G[2:]:
        ybox(b, xb_, xa_, s * (HY - .05), s * HY, 1.18, z0, PAINT)
    for xa_, xb_ in PIL:
        for bz0, bz1, bm in BAND:
            ybox(b, xa_, xb_, s * HY, s * (HY + .002), bz0, bz1, bm)
    for xa_, xb_, z0 in G[2:]:
        for bz0, bz1, bm in BAND:
            ybox(b, xb_, xa_, s * HY, s * (HY + .002), bz0, bz1, bm)
    for xa_, xb_, z0 in G:
        H.shutter(b, xb_ + .035, xa_ - .035, z0, ZL1, s * (HY - .016), s, band=BAND)
    # outrigger housings: striped panels, jack legs and foot pads (stowed)
    for xa_, xb_ in (OF, OR_):
        xc = (xa_ + xb_) / 2
        ybox(b, xb_, xa_, s * (HY - .05), s * HY, .62, ZDK, PAINT, bevel=.004)
        H.chevrons(b, (xc, s * HY, 1.0), (0, s, 0), abs(xa_ - xb_) - .04, .66, mirror=(s < 0), mats=(PAINT, WHITE))
        ybox(b, xc - .11, xc + .11, s * (HY - .26), s * (HY - .04), .40, .62, DARK, bevel=.01)          # jack leg (stowed)
        b.cylinder((xc, s * (HY - .15), .40), (xc, s * (HY - .15), .33), .05, SS, segments=16)
        b.lathe([(.17, 0), (.17, .03), (.12, .05), (.05, .055)], BLK, segments=28, base=(xc, s * (HY - .15), .28))   # foot pad
        H.lamp(b, (xc, s * HY, 1.52), (0, s, 0), .1, .04, YEL, depth=.015)
    for xm in (.2, -.84):
        H.lamp(b, (xm, s * HY, .64), (0, s, 0), .07, .035, YEL, depth=.015)
    # tandem mudguards with a flat centre section, mud flaps
    for ra in (RA1, RA2):
        H.mudguard(b, ra, ZA, R + .08, s * .63, s * (HY + .004), a0=.1 if ra == RA2 else 1.16, a1=math.pi - (1.16 if ra == RA2 else .1))
    ybox(b, RA2 + .25, RA1 - .25, s * .63, s * (HY + .004), ZA + R + .02, ZA + R + .065, BLK)
    ybox(b, RA2 - .67, RA2 - .655, s * .64, s * 1.22, .24, 1.18, RUB)
    ybox(b, -4.02, -1.26, s * .60, s * .62, .86, 1.18, BLK)

# ---------------------------------------------------------------------------------------------- body deck, walkways, ladder rest
ybox(b, XB0 + .05, XB1 - .05, -(HY - .04), -(HY - .62), ZDK, ZDK + .025, GRATE)
ybox(b, XB0 + .05, XB1 - .05, HY - .62, HY - .04, ZDK, ZDK + .025, GRATE)
for s in (-1, 1):
    ybox(b, XB0 + .03, XB1 - .03, s * (HY - .04), s * (HY - .01), ZDK, ZDK + .09, SS)
for xg in (1.04,):                                                                          # ladder rest gantry
    for s in (-1, 1):
        ybox(b, xg - .05, xg + .05, s * .52, s * .62, ZDK, 3.10, GALV)
    ybox(b, xg - .06, xg + .06, -.66, .66, 3.06, 3.16, GALV)
    for s in (-1, 1):
        ybox(b, xg - .07, xg + .07, s * .44, s * .58, 3.16, 3.20, RUB)

# ---------------------------------------------------------------------------------------------- turntable
TX = -1.85
b.lathe([(.98, 0), (.98, .10), (.94, .12)], DARK, segments=48, base=(TX, 0, ZDK))           # slewing ring housing
b.lathe([(1.02, 0), (1.02, .08), (1.0, .10), (0, .10)], PAINT, segments=48, base=(TX, 0, ZDK + .12))   # turntable plate
for k in range(24):                                                                          # ring bolts
    a = 2 * math.pi * k / 24
    b.cylinder((TX + .9 * math.cos(a), .9 * math.sin(a), ZDK + .22), (TX + .9 * math.cos(a), .9 * math.sin(a), ZDK + .235), .014, GALV, segments=6)
ZT = ZDK + .22
for s in (-1, 1):                                                                            # side cheeks with the heel pivot
    poly = [(-2.95, ZT), (-1.05, ZT), (-1.05, ZT + .16), (-2.25, ZT + .45), (-2.5, ZT + .82), (-2.95, ZT + .82)]
    H.prism_axis(b, poly, s * .58, s * .64, "y", PAINT)
    ybox(b, -2.95, -1.05, s * .57, s * .65, ZT + .12, ZT + .16, WHITE)
b.cylinder((-2.70, -.72, ZT + .68), (-2.70, .72, ZT + .68), .065, GALV, segments=20)        # heel pivot pin
for s in (-1, 1):
    b.cylinder((-2.70, s * .72, ZT + .68), (-2.70, s * .75, ZT + .68), .09, GALV, segments=20)
    # elevation rams (barrel + rod), almost horizontal when stowed
    p0, p1 = V((-1.30, s * .42, ZT + .14)), V((-.10, s * .42, 3.16))
    d = (p1 - p0).normalized()
    b.cylinder(p0, p0 + d * .80, .085, PAINT, segments=20)
    b.cylinder(p0 + d * .80, p1, .045, SS, segments=16)
    b.cylinder(p0 - V((0, .06, 0)) * s, p0 + V((0, .06, 0)) * s, .06, GALV, segments=12)
    ybox(b, -1.42, -1.18, s * .34, s * .50, ZT, ZT + .14, PAINT)
b.cylinder((-.10, -.56, 3.18), (-.10, .56, 3.18), .04, GALV, segments=14)                  # ram cross tube under the base section
# operator console on the left of the turntable, with railing
CX_, CYc = -1.25, .82
ybox(b, CX_ - .05, CX_ + .05, CYc - .05, CYc + .05, ZT, ZT + .78, GALV)
with b.frame(rlib.frame_matrix((CX_, CYc, ZT + .86), z=(math.sin(.5), 0, math.cos(.5)), x=(0, 1, 0))):
    b.box((0, 0, 0), (.42, .30, .14), DARK, bevel=.015)
    b.box((0, .04, .072), (.24, .12, .004), EMIT)
    for xx in (-.13, .13):
        b.cylinder((xx, -.08, .07), (xx, -.08, .13), .012, BLK, segments=10)
        b.lathe([(.02, 0), (.022, .02), (0, .03)], BLK, segments=12, base=(xx, -.08, .13))
    b.cylinder((0, -.1, .07), (0, -.1, .085), .02, RED_EQ, segments=14)
for pts in ([(-1.0, .62, ZT), (-1.0, 1.0, ZT), (-1.0, 1.0, ZT + 1.0), (-1.6, 1.0, ZT + 1.0), (-1.6, 1.0, ZT)],
            [(-1.0, .62, ZT + 1.0), (-1.0, 1.0, ZT + 1.0)], [(-1.0, 1.0, ZT + .5), (-1.6, 1.0, ZT + .5)]):
    b.tube_path(pts, .02, YEL, bend_radius=.06, segments=10, caps=True)

# ---------------------------------------------------------------------------------------------- ladder pack (4 nested truss sections), stowed
LZ = 3.20                                                                                   # base section bottom
SECTIONS = [(-3.20, 3.55, .55, .62, LZ), (-3.05, 3.65, .50, .56, LZ + .035), (-2.90, 3.75, .45, .50, LZ + .07), (-2.75, 3.86, .40, .44, LZ + .105)]
for k, (lx0, lx1, hw, hh, zb) in enumerate(SECTIONS):
    for s in (-1, 1):
        y = s * hw
        ybox(b, lx0, lx1, y - .025, y + .025, zb, zb + .09, LIGHT, bevel=.006)               # bottom chord
        b.cylinder((lx0, y, zb + hh), (lx1, y, zb + hh), .022, LIGHT, segments=12)           # top chord (handrail)
        n = int((lx1 - lx0) / .9)
        for i in range(n + 1):
            x = lx0 + .05 + i * (lx1 - lx0 - .1) / n
            b.cylinder((x, y, zb + .09), (x, y, zb + hh), .014, LIGHT, segments=8)          # verticals
            if i < n:
                x2 = lx0 + .05 + (i + 1) * (lx1 - lx0 - .1) / n
                b.cylinder((x, y, zb + .09) if i % 2 == 0 else (x, y, zb + hh), (x2, y, zb + hh) if i % 2 == 0 else (x2, y, zb + .09), .011, LIGHT, segments=8)
    nr = int((lx1 - lx0) / .30)
    for i in range(nr):
        x = lx0 + .15 + i * .30
        b.cylinder((x, -hw + .025, zb + .05), (x, hw - .025, zb + .05), .016, SS, segments=10)  # rungs
for s in (-1, 1):                                                                            # base section heel brackets on the pivot
    ybox(b, -2.86, -2.54, s * .55, s * .70, LZ, LZ + .28, GALV)
b.cylinder((-2.4, -.62, LZ + .3), (3.7, -.62, LZ + .3), .035, GALV, segments=12)           # water pipe to the cage monitor
for x in (-1.0, 1.0, 3.0):
    ybox(b, x - .03, x + .03, -.62, -.575, LZ + .26, LZ + .34, GALV)
b.cylinder((-2.4, .60, LZ + .25), (3.7, .60, LZ + .25), .02, BLK, segments=8)              # cable duct to the cage

# ---------------------------------------------------------------------------------------------- rescue cage at the tip (over the cab front)
KX0, KX1, KY, KZ = 3.96, 4.90, .78, 3.22
ybox(b, 3.80, KX0 + .04, -.42, .42, LZ + .10, LZ + .40, GALV)                               # levelling bracket to the fly tip
ybox(b, KX0, KX1, -KY, KY, KZ, KZ + .05, DARK, bevel=.008)                                  # floor frame
ybox(b, KX0 + .02, KX1 - .02, -KY + .02, KY - .02, KZ + .05, KZ + .065, GRATE)
for (xa_, xb_, ya_, yb_) in ((KX0, KX1, -KY, -KY + .02), (KX0, KX1, KY - .02, KY), (KX1 - .02, KX1, -KY, KY), (KX0, KX0 + .02, -KY, KY)):
    ybox(b, xa_, xb_, ya_, yb_, KZ + .05, KZ + .30, PAINT)                                   # kick plates
ybox(b, KX1, KX1 + .002, -KY + .05, KY - .05, KZ + .12, KZ + .22, WHITE)
for (x, y) in ((KX0 + .03, -KY + .03), (KX0 + .03, KY - .03), (KX1 - .03, -KY + .03), (KX1 - .03, KY - .03)):
    b.cylinder((x, y, KZ + .05), (x, y, KZ + 1.10), .025, SS, segments=12)                  # corner posts
rail = [(KX0 + .03, -KY + .03), (KX1 - .03, -KY + .03), (KX1 - .03, KY - .03), (KX0 + .03, KY - .03)]
for zr in (KZ + .62, KZ + 1.10):
    for i in range(4):
        (xa_, ya_), (xb_, yb_) = rail[i], rail[(i + 1) % 4]
        b.cylinder((xa_, ya_, zr), (xb_, yb_, zr), .022, SS, segments=12)
b.cylinder((KX1 - .12, 0, KZ + .065), (KX1 - .12, 0, KZ + .75), .04, SS, segments=16)        # monitor riser and nozzle
b.lathe([(.06, 0), (.06, .05), (.045, .07), (0, .072)], SS, segments=20, base=(KX1 - .12, 0, KZ + .75))
b.cylinder((KX1 - .12, 0, KZ + .80), (KX1 - .03, 0, KZ + .87), .03, SS, segments=14, r2=.018)
b.cylinder((KX1 - .12, 0, KZ + .82), (KX1 - .12, .1, KZ + .82), .01, BLK, segments=8)
ybox(b, KX0 + .05, KX0 + .25, KY - .3, KY - .05, KZ + .55, KZ + .95, DARK, bevel=.015)    # cage control box
b.box((KX0 + .251, KY - .175, KZ + .82), (.002, .16, .08), EMIT)
for y in (-KY + .05, KY - .05):                                                             # work lamps on the front rail
    H.lamp(b, (KX1 - .03, y * .8, KZ + 1.14), (1, 0, 0), .14, .08, GLASS, core=EMIT, depth=.03)
for y in (-.5, .5):
    b.cylinder((KX1 - .06, y, KZ + 1.10), (KX1 - .06, y, KZ + .30), .012, SS, segments=8)   # mid posts

# ---------------------------------------------------------------------------------------------- rear: access ladder, chevrons, lamps, rear lockers
for s in (-1, 1):
    H.chevrons(b, (XB0, s * .68, 1.05), (-1, 0, 0), .76, .76, mirror=(s > 0))
    H.tail_cluster(b, (XB0, s * 1.14, 1.0), (-1, 0, 0), w=.12, h=.42)
    H.beacon(b, (XB0 + .12, s * 1.06, ZDK + .025), lens=BLUE)
    H.lamp(b, (XB0, s * .95, 2.28), (-1, 0, 0), .12, .1, LIGHT, depth=.03)
ybox(b, XB0 - .002, XB0, -.27, .27, .62, 2.46, DARK)                                        # ladder recess panel
for y in (-.2, .2):
    b.cylinder((XB0 - .04, y, .62), (XB0 - .04, y, 3.1), .018, SS, segments=12)            # rear access ladder rails
    for z in (.7, 1.6, 2.45):
        b.cylinder((XB0, y, z), (XB0 - .04, y, z), .012, SS, segments=8)
    b.tube_path([(XB0 - .04, y, 3.1), (XB0 - .04, y, 3.2), (XB0 + .25, y, 3.2), (XB0 + .25, y, ZDK + .025)], .016, SS, bend_radius=.06, segments=10)
for k in range(8):
    z = .78 + k * .29
    b.cylinder((XB0 - .04, -.2, z), (XB0 - .04, .2, z), .015, SS, segments=10)
H.text(b, "R-01", (XB0 - .0005, -.64, 2.28), (-1, 0, 0), .13, mat=WHITE)
RM = Matrix(((0, -1, 0, XB0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))                   # local +X -> world +Y, local +Y -> world -X (rear face)
with b.frame(RM):
    for ya, yb in ((.36, 1.14), (-1.14, -.36)):                                             # two rear roller-shutter lockers
        H.shutter(b, ya, yb, 1.56, 2.14, .016, 1, bar_so=.02)
ybox(b, -4.575, XB0, -1.20, 1.20, .42, .58, DARK, bevel=.01)                                 # rear step / bumper
ybox(b, -4.575, XB0 + .002, -1.17, 1.17, .58, .595, GRATE)
H.chevrons(b, (-4.575, -.6, .495), (-1, 0, 0), 1.16, .12)
H.chevrons(b, (-4.575, .6, .495), (-1, 0, 0), 1.16, .12, mirror=True)

# ---------------------------------------------------------------------------------------------- finish
P.finish(ASSET, b, {
    "semantic": "fire_appliance_aerial_ladder", "name": "Aerial rescue appliance R-01 (turntable ladder with cage)", "scenario": "civildefence",
    "catalogue_id": "RESCUE-UNIT-01",
    "placement": {"upgrade_in_place": "RESCUE-UNIT-01", "offset": [0, 0, 0], "yaw_deg": 78,
                  "frame": "original AerialRescueAppliance mesh frame: Blender +X = local +x (cab / front), +Y = local +z (vehicle left), +Z = local +y",
                  "hide_overlays": ["RescueCabGlazing", "RescueApplianceMarkings"]},
    "orientation": "cab and front at +X (scene south at yaw 78, towards EngineTag); driver side +Y (the robot side: landing local (3.68, 7.70)); "
                   "turntable at x -1.85, ladder stowed forward over the cab, cage over the cab front; rear access ladder at -X",
    "frozen_facts": {"R-01": "white 0.22 m 'R-01' on both front doors (x 3.56, z 1.70), 0.10 m on the cab front (z 1.70), black-on-white "
                             "unit plate on both rear cab quarters at the aim point (x 1.39, z 2.03), and 0.14 m on the rear"},
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [list(ENV[0]), list(ENV[1])],
    "markings": "Latin geometry only: 'R-01' (frozen quiz fact) and generic 'FIRE RESCUE'; no agency name or crest",
    "sources": "procedural (original work); no third-party mesh. CC0 search: Poly Haven API (522 models, no trucks); Kenney / Quaternius vehicles are stylised",
    "notes": "Diagonal must stay in the 9-30 m class (vision bounds rule). Keep the original mesh as the nav proxy."},
    box=(9.51, 3.04, 5.36), diag=(9.0, 30.0), tris=(40000, 120000), envelope=ENV, footprint=(-4.58, -1.52, 4.93, 1.52),
    colliders=[("body", (-.1, 0, 1.6), (9.0, 2.5, 2.6)), ("ladder", (.3, 0, 3.55), (7.1, 1.15, .75))],
    views=[("hero", V((10.5, 7.5, 4.2)), V((0, 0, 1.9)), 35),
           ("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("robot_side_8m", V((0.0, 8.0, 1.5)), V((0, 0, 1.8)), 26),
           ("robot_right_8m", V((0.0, -8.0, 1.5)), V((0, 0, 1.8)), 26),
           ("cab_r01_close", V((3.0, 3.6, 1.75)), V((2.6, 1.25, 1.85)), 35),
           ("cab_front", V((8.0, -1.6, 1.8)), V((4.4, 0, 2.0)), 35),
           ("rear", V((-10.0, -3.0, 2.2)), V((-4.4, 0, 1.8)), 35),
           ("turntable", V((-4.6, 3.6, 4.8)), V((-1.8, 0, 3.0)), 35),
           ("cage", V((7.2, 2.8, 4.6)), V((4.4, 0, 3.6)), 35),
           ("close_wheels", V((-2.6, 3.6, .9)), V((-2.65, 1.2, .6)), 35)])
