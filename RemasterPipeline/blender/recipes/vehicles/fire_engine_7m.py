"""veh.fire_engine_7m - "Fire engine 7 m": modern pump / rescue fire appliance (fictional, no maker marks, no agency
name or crest; generic Latin lettering "FIRE RESCUE" only).

Upgrade-in-place visual for the two scene objects named `Fire_Engine_7m` (original mesh Fire_Engine_7m.asset; scene
pos (-24.5, 0.235, 14.0) and (-6.5, 0.235, 24.0), both yaw 90). Built in the ORIGINAL mesh's local frame: integrator
offset (0, 0, 0), yaw = the object's own yaw (90).
  Blender +X = original local +x = vehicle FRONT (cab; scene south at yaw 90), +Y = original local +z = vehicle LEFT /
  driver side (scene east at yaw 90), +Z up, z 0 = the ground under the tyres (original pivot height).
HARD LIMITS: inside the original local bounds x -3.89..3.7385, y -1.445..1.445, z 0..3.307 (decoded from the mesh;
  the original's footprint is the robot-band footprint); diagonal stays in the 4.5-9 m class (original 8.85 m).

Layout (4x2, forward-control crew cab, wheelbase 4.8 m): front axle x 2.55 (steer tyres 315/80 R22.5 class, 1.07 m),
rear axle x -2.25 (twin tyres); cab x 0.85..3.62 with front + crew doors, glazed (windscreen, four door windows) with a
modelled interior; body x -3.80..0.72: four roller-shutter lockers per side (G1-G4, G3 over the rear wheels), the
left (+Y) front locker G1 OPEN with shelves and equipment; rear pump bay open: stainless pump panel with gauges,
controller display, deliveries, suction inlet and a high-pressure hose reel; rear step, roof-access ladder,
red/yellow rear chevrons, vertical tail-lamp clusters, beacons; roof: two-section extension ladder on a gantry,
hard suction hoses, grating walkway, edge rails; cab roof light bar; reflective white/yellow band round the vehicle.
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import parts as P
import rlib
import _heavy as H
from _heavy import PAINT, WHITE, DARK, BLK, RUB, GLASS, SS, GALV, GRATE, EMIT, YEL, BLUE, GREY, LIGHT, RED_EQ, TAIL, ybox
from mathutils import Vector, Euler

ASSET = "veh.fire_engine_7m"
rlib.reset()
H.setup()
b = rlib.Builder(ASSET)
V = Vector

ENV = ((-3.89, -1.445, 0.0), (3.7385, 1.445, 3.307))     # original local bounds (Blender frame)
HY = 1.245                                                 # body / cab half width
X1, X0C = 3.62, 0.85                                       # cab front face, cab rear wall
XB1, XB0 = 0.72, -3.80                                     # body front / rear faces
FA, RA = 2.55, -2.25                                       # axles
R = .535                                                   # tyre radius
ZB0, ZBT = .58, 2.92                                       # body sill bottom, body roof
CY = HY - .035                                             # body core half width
BAND = [(1.27, 1.39, WHITE), (1.245, 1.27, YEL)]           # reflective band

# ---------------------------------------------------------------------------------------------- wheels, chassis
for s in (-1, 1):
    H.truck_wheel(b, FA, s * 1.09, s, R=R, W=.30, kind="front")
    H.truck_wheel(b, RA, s * 1.105, s, R=R, W=.28, kind="outer")
    H.truck_wheel(b, RA, s * .80, s, R=R, W=.28, kind="inner", lugs=30)
ZA = R - .012                                              # axle height
for s in (-1, 1):
    ybox(b, -3.28, 3.30, s * .39, s * .47, .64, .92, DARK)                                # chassis rails (end in front of the pump bay)
    b.cylinder((FA, s * .70, ZA), (FA, s * .95, ZA), .085, DARK, segments=20)              # front hubs / kingpins
    b.cylinder((RA, s * .60, ZA), (RA, s * .68, ZA), .11, DARK, segments=20)               # rear hubs (drums)
    for xa_, l_ in ((FA, .70), (RA, .80)):                                                  # leaf springs + hangers
        for k in range(4):
            ybox(b, xa_ - l_ + k * .05, xa_ + l_ - k * .05, s * .40, s * .47, ZA + .07 + k * .018, ZA + .085 + k * .018, DARK)
        for xe in (xa_ - l_, xa_ + l_):
            b.cylinder((xe, s * .39, ZA + .09), (xe, s * .48, ZA + .09), .03, DARK, segments=12)
            ybox(b, xe - .03, xe + .03, s * .385, s * .475, ZA + .09, .70, DARK)
    b.cylinder((RA + .25, s * .52, ZA + .05), (RA + .25, s * .52, ZA + .2), .07, DARK, segments=16)   # brake chambers
for xc in (2.95, 1.5, .3, -1.0, -3.22):                                                    # cross members
    ybox(b, xc - .04, xc + .04, -.39, .39, .70, .86, DARK)
b.i_beam((FA, -.72, ZA + .02), (FA, .72, ZA + .02), .12, .08, .014, .012, DARK)           # front beam axle
b.cylinder((RA, -.62, ZA), (RA, .62, ZA), .07, DARK, segments=20)                         # rear axle tubes
b.lathe([(0, -.2), (.14, -.16), (.2, 0), (.14, .16), (0, .2)], DARK, segments=24, base=(RA, 0, ZA), axis=(1, 0, 0))   # differential
b.cylinder((RA + .18, 0, ZA), (1.4, 0, .62), .05, GALV, segments=16)                      # propeller shaft
ybox(b, 1.4, 2.9, -.36, .36, .45, .95, DARK, bevel=.04)                                    # engine / gearbox block
b.cylinder((.25, -.62, .52), (.95, -.62, .52), .12, SS, segments=24)                       # exhaust silencer (right)
b.cylinder((.25, -.62, .52), (.25, -.75, .40), .04, SS, segments=12)

# ---------------------------------------------------------------------------------------------- cab
C = H.cab(b, X0C, X1, HY, FA, R, doors=[(3.33, 2.13), (2.03, 1.0)], crew_rows=((1.27, 1),),
          door_text=[("FIRE RESCUE", 2.73, 1.60, .085)], band=BAND)
xf = C["xf"]
H.light_bar(b, 3.05, 3.0, .95)                                                             # cab roof light bar
for s in (-1, 1):                                                                          # roof marker lamps, air horns
    H.lamp(b, (xf(2.95) - .25, s * .9, 3.0), (0, 0, 1), .06, .03, YEL, up=(1, 0, 0), depth=.02)
    b.cylinder((1.35, s * .35, 3.06), (1.75, s * .35, 3.06), .025, SS, segments=16, r2=.05)
    ybox(b, 1.35, 1.45, s * .32, s * .38, 3.0, 3.04, SS)
ybox(b, 1.6, 2.2, -.35, .35, 3.0, 3.03, GREY, bevel=.01)                                  # roof hatch
b.cylinder((1.1, -.6, 3.0), (1.1, -.6, 3.22), .006, BLK, segments=8)                       # antenna
b.cylinder((1.1, -.6, 3.0), (1.1, -.6, 3.03), .025, BLK, segments=12)
for s in (-1, 1):                                                                          # mirrors on the A pillars
    rx = xf(2.62) - .14
    H.mirror_arm(b, (rx, s * (HY - .01), 2.62), (rx - .03, s * (HY + .1), 2.66), (rx - .06, s * (HY + .085), 2.25), s)

# ---------------------------------------------------------------------------------------------- body core
G1, G2, G3, G4 = (.67, -.53), (-.63, -1.45), (-1.55, -2.95), (-3.05, -3.75)               # locker openings (x front, x rear)
ZL0, ZL1, ZL3 = .66, 2.74, 1.32                                                            # locker bottom / top, G3 bottom
OY = .62                                                                                   # back wall of the open locker (+Y G1)
ybox(b, -.58, XB1, -CY, OY, .62, ZBT, PAINT)                                               # G1 bay core (open locker on +Y)
ybox(b, -.58, XB1, OY, CY, ZL1, ZBT, PAINT)
ybox(b, -.58, XB1, OY, CY, ZB0, ZL0, PAINT)
ybox(b, .64, XB1, OY, CY, ZL0, ZL1, PAINT)                                                 # cavity end walls
ybox(b, -.58, -.50, OY, CY, ZL0, ZL1, PAINT)
ybox(b, -1.55, -.58, -CY, CY, .62, ZBT, PAINT)                                             # G2 bay
ybox(b, -2.95, -1.55, -CY, CY, 1.18, ZBT, PAINT)                                           # G3 bay over the wheels
ybox(b, -2.95, -1.55, -.60, .60, .86, 1.18, DARK)                                          # tank sump between the wheels
ybox(b, -3.35, -2.95, -CY, CY, .62, ZBT, PAINT)                                            # G4 bay
BY0, BY1, BZ0, BZ1 = -.62, 1.0, .74, 2.78                                                  # rear pump bay opening
ybox(b, XB0, -3.35, -CY, BY0, .62, ZBT, PAINT)
ybox(b, XB0, -3.35, BY1, CY, .62, ZBT, PAINT)
ybox(b, XB0, -3.35, BY0, BY1, BZ1, ZBT, PAINT)
ybox(b, XB0, -3.35, BY0, BY1, .62, BZ0, PAINT)

# ---------------------------------------------------------------------------------------------- body sides: frame, lockers, band
PILLARS = [(G1[0], XB1), (G2[0], G1[1]), (G3[0], G2[1]), (G4[0], G3[1]), (XB0, G4[1])]
for s in (-1, 1):
    for xa_, xb_ in PILLARS:
        ybox(b, xa_, xb_, s * (HY - .05), s * HY, ZB0, ZBT, PAINT, bevel=.004)
    ybox(b, XB0, XB1, s * (HY - .05), s * HY, ZL1, ZBT, PAINT, bevel=.004)                # top rail
    ybox(b, XB0 + .02, XB1 - .02, s * HY, s * (HY + .002), 2.80, 2.86, WHITE)               # upper reflective line
    for xa_, xb_ in (G1, G2, G4):                                                           # sills under the full-height lockers
        ybox(b, xb_, xa_, s * (HY - .05), s * HY, ZB0, ZL0, PAINT)
    ybox(b, G3[1], G3[0], s * (HY - .05), s * HY, 1.18, ZL3, PAINT)                        # sill over the wheel box
    for xa_, xb_ in PILLARS + [(G3[0], G3[1])]:                                            # band on the frame / sill
        for bz0, bz1, bm in BAND:
            if xa_ == G3[0] and xb_ == G3[1]:
                ybox(b, xb_, xa_, s * HY, s * (HY + .002), bz0, bz1, bm)
            else:
                ybox(b, xa_, xb_, s * HY, s * (HY + .002), bz0, bz1, bm)
    for gi, (xa_, xb_) in enumerate((G1, G2, G3, G4)):
        z0 = ZL3 if gi == 2 else ZL0
        opened = (gi == 0 and s > 0)
        H.shutter(b, xb_ + .035, xa_ - .035, z0, ZL1, s * (HY - .016), s, opened=opened, band=BAND)
    for xm in (.05, -1.0, -3.4):                                                            # amber side marker lamps on the sill
        H.lamp(b, (xm, s * HY, .62), (0, s, 0), .07, .035, YEL, depth=.015)
    for xm in (.55, -3.62):                                                                 # blue side flashers, top corners
        H.lamp(b, (xm, s * HY, 2.83), (0, s, 0), .16, .05, BLUE, depth=.02)
    H.mudguard(b, RA, ZA, R + .08, s * .63, s * (HY + .004), a0=.1, a1=math.pi - .1)        # rear mudguards
    ybox(b, -2.965, -2.95, s * .64, s * 1.22, .22, ZL0, RUB)                               # mud flaps
    ybox(b, -2.95, -1.55, s * .60, s * .62, .86, 1.18, BLK)                                # wheel-box inner wall

# ---------------------------------------------------------------------------------------------- open locker G1 (+Y): lining, shelves, equipment
LX0, LX1 = -.50, .64
ybox(b, LX0, LX1, OY, OY + .008, ZL0, ZL1, LIGHT)                                          # back lining
for xw in (LX0, LX1 - .008):
    ybox(b, xw, xw + .008, OY, CY, ZL0, ZL1, LIGHT)                                        # side linings
ybox(b, LX0, LX1, OY, CY, ZL1 - .008, ZL1, LIGHT)                                          # ceiling
ybox(b, LX0, LX1, OY, CY - .01, ZL0, ZL0 + .02, GRATE)                                     # floor tray
for zs_ in (1.30, 2.02):                                                                   # shelves with lips
    ybox(b, LX0 + .008, LX1 - .008, OY + .008, CY - .02, zs_ - .015, zs_, SS)
    ybox(b, LX0 + .008, LX1 - .008, CY - .035, CY - .02, zs_, zs_ + .05, SS)
ybox(b, LX1 - .03, LX1 - .008, OY + .1, OY + .12, ZL0 + .1, ZL1 - .1, EMIT)               # LED strip light
ybox(b, LX0 + .008, LX0 + .03, OY + .1, OY + .12, ZL0 + .1, ZL1 - .1, EMIT)
# bottom: slide-out tray with hydraulic rescue tools (spreader, cutter, power unit, hose reel)
ybox(b, LX0 + .03, LX1 - .03, OY + .05, CY - .01, .72, .75, SS)
ybox(b, LX0 + .05, LX0 + .45, OY + .15, OY + .5, .75, 1.05, YEL, bevel=.02)               # power unit
ybox(b, LX0 + .07, LX0 + .43, OY + .13, OY + .52, .75, .78, BLK)
for yy in (OY + .17, OY + .48):
    b.tube_path([(LX0 + .06, yy, 1.05), (LX0 + .06, yy, 1.12), (LX0 + .44, yy, 1.12), (LX0 + .44, yy, 1.05)], .012, BLK, bend_radius=.03, segments=8)
b.cylinder((LX0 + .25, OY + .51, .95), (LX0 + .25, OY + .51, .99), .05, BLK, segments=16)
b.cylinder((.12, OY + .32, .84), (.5, OY + .32, .84), .055, YEL, segments=20)              # spreader body
for k in (-1, 1):
    with b.frame(rlib.frame_matrix((.5, OY + .32, .84), z=(1, 0, 0), x=(0, 0, 1))):
        b.prism([(k * .01, 0), (k * .055, 0), (k * .018, .22), (k * .006, .22)], -.012, .012, DARK)
b.torus((.02, OY + .32, .84), (1, 0, 0), .07, .012, BLK, segments=20, segments2=6)
b.cylinder((.05, OY + .32, .84), (.12, OY + .32, .84), .03, BLK, segments=12)
b.lathe([(.06, -.04), (.16, -.04), (.16, .04), (.06, .04), (.06, -.04)], RED_EQ, segments=28, base=(-.05, OY + .3, 1.0), axis=(0, 1, 0))  # hose reel (hydraulic)
# middle shelf: rolled hoses standing on edge, branch pipes, extinguisher
for k, (xh, yh, hm) in enumerate(((-.25, CY - .14, WHITE), (-.25, CY - .23, RED_EQ), (.20, CY - .14, YEL), (.20, CY - .23, WHITE))):
    c = V((xh, yh, 1.30 + .225))                                                           # rolled hoses on edge, coil faces out
    b.lathe([(.04, -.04), (.21, -.04), (.22, -.03), (.22, .03), (.21, .04), (.04, .04), (.04, -.04)], hm, segments=32, base=c, axis=(0, 1, 0))
    for rr_ in (.08, .125, .17):
        b.torus(c + V((0, .041, 0)), (0, 1, 0), rr_, .004, DARK if hm != RED_EQ else BLK, segments=28, segments2=4)
    b.cylinder(c + V((.0, 0, .2)), c + V((.0, 0, .27)), .024, SS, segments=12)             # coupling on top
for k in range(2):                                                                          # branch pipes in wall clips
    yb_ = OY + .12 + k * .14
    b.cylinder((LX1 - .05, yb_, 1.36), (LX1 - .05, yb_, 1.70), .03, SS, segments=16, r2=.018)
    b.cylinder((LX1 - .05, yb_, 1.36), (LX1 - .05, yb_, 1.42), .045, BLK, segments=16)
    b.cylinder((LX1 - .05, yb_, 1.50), (LX1 - .11, yb_, 1.50), .012, RED_EQ, segments=8)
    ybox(b, LX1 - .03, LX1 - .008, yb_ - .03, yb_ + .03, 1.56, 1.59, SS)
EX_ = V((.53, CY - .12, 1.30))                                                             # extinguisher
b.cylinder(EX_, EX_ + V((0, 0, .48)), .075, RED_EQ, segments=24)
b.lathe([(.075, 0), (.06, .04), (.02, .06), (0, .062)], RED_EQ, segments=24, base=EX_ + V((0, 0, .48)))
b.cylinder(EX_ + V((0, 0, .54)), EX_ + V((0, 0, .60)), .018, BLK, segments=12)
b.tube_path([EX_ + V((0, 0, .58)), EX_ + V((-.07, .02, .56)), EX_ + V((-.085, .02, .2))], .01, BLK, segments=8)
# top shelf: first-aid case (cross), cones, helmet bags
ybox(b, LX0 + .05, LX0 + .45, OY + .1, OY + .45, 2.02, 2.30, RED_EQ, bevel=.02)
for (sx_, sz_) in ((.16, .05), (.05, .16)):
    ybox(b, LX0 + .25 - sx_ / 2, LX0 + .25 + sx_ / 2, OY + .45, OY + .455, 2.16 - sz_ / 2, 2.16 + sz_ / 2, WHITE)
for xc_ in (.1, .32):
    b.box((xc_, OY + .3, 2.03), (.34, .34, .02), BLK)
    b.cylinder((xc_, OY + .3, 2.04), (xc_, OY + .3, 2.42), .14, RED_EQ, segments=20, r2=.025)
    b.cylinder((xc_, OY + .3, 2.20), (xc_, OY + .3, 2.26), .1, WHITE, segments=20, r2=.088)
ybox(b, .45, .62, OY + .1, OY + .5, 2.02, 2.45, DARK, bevel=.03)                           # kit bag

# ---------------------------------------------------------------------------------------------- rear: pump bay, hose reel, step, ladder, lamps, chevrons
PX = -3.35                                                                                 # pump panel plane (faces -X)
ybox(b, PX - .01, PX, BY0, BY1, BZ0, BZ1, SS)                                              # stainless panel
for yw in (BY0, BY1):                                                                      # bay side linings
    ybox(b, XB0, PX, yw - .005, yw + .005, BZ0, BZ1, LIGHT)
ybox(b, XB0, PX, BY0, BY1, BZ0, BZ0 + .02, GRATE)                                          # bay floor
ybox(b, XB0 - .002, XB0 + .1, BY0 - .03, BY1 + .03, BZ1 - .02, BZ1 + .08, SS, bevel=.005)  # shutter header (rolled up)
ybox(b, XB0 - .002, XB0 + .03, BY0, BY1, BZ1 - .1, BZ1 - .05, SS, bevel=.004)              # bottom rail of the rolled shutter
for yg in (BY0 - .015, BY1 + .015):                                                        # guide channels
    ybox(b, XB0 - .002, XB0 + .04, yg - .02, yg + .02, BZ0, BZ1, SS)
for yl in (BY0 + .04, BY1 - .04):                                                          # bay lights
    ybox(b, XB0 + .05, XB0 + .3, yl - .01, yl + .01, BZ1 - .04, BZ1 - .02, EMIT)
# hose reel (high-pressure, drum along Y) in the top of the bay
RC = V((-3.57, 0, 2.50))
for yy in (BY0 + .08, BY1 - .08):
    b.lathe([(.04, -.006), (.185, -.006), (.19, 0), (.185, .006), (.04, .006), (.04, -.006)], PAINT, segments=36, base=(RC.x, yy, RC.z), axis=(0, 1, 0))
coil = []                                                                                  # wound hose: rounded wraps
NC = 18
wl = (BY1 - BY0 - .18) / NC
for k in range(NC):
    h0 = BY0 + .09 + k * wl
    coil += [(.150, h0), (.160, h0 + wl * .18), (.165, h0 + wl * .5), (.160, h0 + wl * .82)]
coil.append((.150, BY1 - .09))
b.lathe([(.06, BY0 + .09)] + coil + [(.06, BY1 - .09)], RUB, segments=32, base=(RC.x, 0, RC.z), axis=(0, 1, 0), caps=False)
b.cylinder((RC.x, BY0 + .02, RC.z), (RC.x, BY1 - .02, RC.z), .035, SS, segments=16)        # axle
GY_ = BY1 - .13                                                                             # hose run to the reel gun, clipped at the bay side
b.tube_path([(RC.x - .12, GY_, RC.z - .11), (-3.68, GY_, 2.2), (-3.64, GY_, 1.62)], .016, RUB, bend_radius=.08, segments=10)
b.cylinder((-3.64, GY_, 1.62), (-3.64, GY_, 1.44), .03, SS, segments=16, r2=.02)           # hose-reel gun
b.cylinder((-3.64, GY_, 1.55), (-3.59, GY_, 1.55), .012, BLK, segments=8)
ybox(b, -3.66, -3.62, BY1 - .005, GY_ + .04, 1.50, 1.58, SS)                               # gun clip on the bay side wall
# controller, gauges, valves
ybox(b, PX - .05, PX, -.35, .55, 1.62, 2.22, DARK, bevel=.01)                              # controller housing
b.box((PX - .051, .25, 2.06), (.002, .26, .16), EMIT)                                      # display
for k in range(6):
    b.cylinder((PX - .05, -.25 + k * .07, 1.72), (PX - .062, -.25 + k * .07, 1.72), .018, [BLUE, YEL, LIGHT, LIGHT, RED_EQ, BLK][k], segments=12)
for k, yy in enumerate((-.22, -.02)):
    P.gauge(b, (PX - .04, yy, 1.92), (0, 0, 1), (-1, 0, 0), dia=.12, stem=.0)
P.gauge(b, (PX - .04, .7, 1.95), (0, 0, 1), (-1, 0, 0), dia=.10, stem=.0)
P.gauge(b, (PX - .04, .85, 1.95), (0, 0, 1), (-1, 0, 0), dia=.10, stem=.0)
for k, yy in enumerate((-.45, -.2, .58, .83)):                                              # deliveries with Storz couplings + caps
    zz = 1.05
    b.cylinder((PX, yy, zz), (PX - .14, yy, zz), .04, SS, segments=20)
    b.lathe([(.05, 0), (.058, .01), (.058, .045), (.05, .055)], SS, segments=24, base=(PX - .14, yy, zz), axis=(-1, 0, 0))
    b.lathe([(.05, 0), (.05, .03), (.03, .04), (0, .042)], BLK, segments=24, base=(PX - .195, yy, zz), axis=(-1, 0, 0))
    P.handwheel(b, (PX - .07, yy, zz + .2), (-1, 0, 0), .13, mat=RED_EQ)
    b.cylinder((PX, yy, zz + .2), (PX - .07, yy, zz + .2), .012, SS, segments=8)
b.cylinder((PX, .19, .95), (PX - .16, .19, .95), .07, SS, segments=24)                     # suction inlet with cap
b.lathe([(.08, 0), (.09, .015), (.09, .06), (.08, .07)], SS, segments=28, base=(PX - .16, .19, .95), axis=(-1, 0, 0))
b.lathe([(.08, 0), (.08, .04), (.05, .055), (0, .058)], BLK, segments=28, base=(PX - .23, .19, .95), axis=(-1, 0, 0))
for k in range(3):                                                                          # valve levers
    yy = -.2 + k * .25
    b.cylinder((PX, yy, 1.45), (PX - .05, yy, 1.45), .02, SS, segments=10)
    with b.frame(rlib.frame_matrix((PX - .05, yy, 1.45), z=(-1, 0, 0), x=(0, 0, 1))):
        b.box((.06, 0, .012), (.14, .025, .018), YEL, bevel=.005)
P.text_plate(b, (PX - .001, .19, 1.30), (-1, 0, 0), .5, .08, lines=1, screws=True)        # blank pump plate
# rear step / bumper with chevrons, tail clusters, chevrons on the pillars
ybox(b, -3.885, XB0, -1.20, 1.20, .42, .58, DARK, bevel=.01)
ybox(b, -3.885, XB0 + .002, -1.17, 1.17, .58, .595, GRATE)
H.chevrons(b, (-3.885, -.6, .495), (-1, 0, 0), 1.16, .12)
H.chevrons(b, (-3.885, .6, .495), (-1, 0, 0), 1.16, .12, mirror=True)
for s, yy in ((1, (BY1 + HY) / 2), (-1, -1.19)):
    H.tail_cluster(b, (XB0, yy, 1.0), (-1, 0, 0), w=.13 if s > 0 else .085, h=.42)
    H.lamp(b, (XB0, yy, 2.62), (-1, 0, 0), .12, .1, LIGHT, depth=.03)                     # rear work lamps
H.chevrons(b, (XB0, (BY1 + HY) / 2, 1.85), (-1, 0, 0), HY - BY1 - .02, 1.3, mirror=True)
H.chevrons(b, (XB0, (BY0 - HY) / 2, 1.85), (-1, 0, 0), HY + BY0 - .02, 1.3)
for yy in (-1.10, -.78):                                                                   # roof-access ladder on the right rear pillar
    b.cylinder((-3.86, yy, .62), (-3.86, yy, 3.0), .018, SS, segments=12)
    for zz in (.9, 2.2, 2.98):
        b.cylinder((XB0, yy, zz), (-3.86, yy, zz), .012, SS, segments=8)
for k in range(8):
    zz = .9 + k * .28
    b.cylinder((-3.86, -1.10, zz), (-3.86, -.78, zz), .015, SS, segments=10)
for yy in (-1.10, -.78):
    b.tube_path([(-3.86, yy, 2.98), (-3.86, yy, 3.12), (-3.62, yy, 3.12), (-3.62, yy, ZBT)], .016, SS, bend_radius=.06, segments=10)
b.box((-3.81, .19, 2.86), (.04, .1, .06), BLK)                                             # reversing camera

# ---------------------------------------------------------------------------------------------- roof: rails, walkway, extension ladder, suction hoses, beacons
for s in (-1, 1):
    ybox(b, XB0 + .03, XB1 - .03, s * (HY - .04), s * (HY - .01), ZBT, ZBT + .08, SS)
for xx in (XB0 + .03, XB1 - .06):
    ybox(b, xx, xx + .03, -(HY - .04), HY - .04, ZBT, ZBT + .08, SS)
ybox(b, -3.5, .45, -.30, .38, ZBT, ZBT + .025, GRATE)
for xg in (.30, -3.2):                                                                     # ladder gantry
    ybox(b, xg - .04, xg + .04, -1.02, -.40, ZBT, 3.02, GALV)
    for yy in (-.93, -.49):
        b.cylinder((xg - .05, yy, 3.035), (xg + .05, yy, 3.035), .015, BLK, segments=12)
for (y0_, y1_, z0_, x0_, x1_) in ((-.96, -.46, 3.05, -3.55, .55), (-.93, -.49, 3.133, -3.40, .42)):
    for yy in (y0_, y1_):
        ybox(b, x0_, x1_, yy - .013, yy + .013, z0_, z0_ + .085, LIGHT, bevel=.004)       # aluminium stiles
    nr = int((x1_ - x0_) / .28)
    for k in range(nr + 1):
        xx = x0_ + .1 + k * (x1_ - x0_ - .2) / nr
        b.cylinder((xx, y0_ + .012, z0_ + .045), (xx, y1_ - .012, z0_ + .045), .014, LIGHT, segments=10)
    for yy in (y0_, y1_):
        ybox(b, x0_ - .03, x0_, yy - .016, yy + .016, z0_, z0_ + .085, BLK)               # feet caps
for k, yy in enumerate((.62, .86)):                                                       # hard suction hoses in cradles
    b.cylinder((-3.2, yy, 3.03), (-.6, yy, 3.03), .07, RUB, segments=20)
    for xx in (-3.2, -.6):
        b.cylinder((xx, yy, 3.03), (xx + (-.08 if xx < -1 else .08), yy, 3.03), .085, SS, segments=20)
    for xx in (-2.7, -1.9, -1.1):
        b.torus((xx, yy, 3.03), (1, 0, 0), .078, .006, GALV, segments=20, segments2=4)
for xx in (-2.7, -1.9, -1.1):
    ybox(b, xx - .02, xx + .02, .52, .96, ZBT, 2.98, GALV)
for s in (-1, 1):                                                                          # rear roof beacons
    H.beacon(b, (-3.62, s * 1.08, ZBT), lens=BLUE)
    H.beacon(b, (.55, s * 1.08, ZBT), lens=BLUE, r=.06, h=.1)

# ---------------------------------------------------------------------------------------------- finish
P.finish(ASSET, b, {
    "semantic": "fire_appliance_pump_rescue", "name": "Fire engine 7 m (pump / rescue appliance)", "scenario": "civildefence",
    "catalogue_id": None, "scene_objects": ["Fire_Engine_7m (-24.5, 0.235, 14.0) yaw 90", "Fire_Engine_7m (-6.5, 0.235, 24.0) yaw 90"],
    "placement": {"upgrade_in_place": "Fire_Engine_7m (both instances)", "offset": [0, 0, 0], "yaw_deg": 90,
                  "frame": "original Fire_Engine_7m mesh frame: Blender +X = local +x (cab / front), +Y = local +z (vehicle left), +Z = local +y"},
    "orientation": "cab and front at +X (scene south at yaw 90); driver side / open locker G1 at +Y (scene east); pump bay, hose reel, "
                   "roof ladder access and chevrons at the rear (-X)",
    "original_bounds_m": [list(ENV[0]), list(ENV[1])],
    "markings": "generic Latin 'FIRE RESCUE' on both front doors (geometry); no agency name, crest, plate or unit number",
    "sources": "procedural (original work); no third-party mesh. CC0 search: Poly Haven API (522 models, no trucks); Kenney / Quaternius vehicles are stylised",
    "notes": "Keep the original mesh as the nav proxy; the heat/vehicle keyword comes from the object name, which is kept."},
    box=(7.6285, 2.89, 3.307), diag=(4.5, 9.0), tris=(40000, 120000), envelope=ENV, footprint=(-3.89, -1.445, 3.7385, 1.445),
    colliders=[("body", (-.05, 0, 1.65), (7.6, 2.48, 2.7))],
    views=[("hero", V((8.6, 6.8, 3.4)), V((0, 0, 1.4)), 35),
           ("robot_side_8m", V((0.2, 8.0, 1.5)), V((0, 0, 1.45)), 28),
           ("robot_front_left_8m", V((6.2, 5.0, 1.5)), V((.8, 0, 1.4)), 30),
           ("robot_right_8m", V((-.4, -8.0, 1.5)), V((0, 0, 1.45)), 28),
           ("rear", V((-9.5, -2.6, 1.6)), V((-3.6, 0, 1.4)), 35),
           ("close_open_locker", V((1.0, 3.3, 1.6)), V((.05, 1.0, 1.55)), 35),
           ("close_cab", V((5.6, 3.4, 1.9)), V((3.0, .9, 1.85)), 35),
           ("close_pump_bay", V((-6.0, -.2, 1.7)), V((-3.4, .19, 1.65)), 35),
           ("close_wheels", V((1.4, 3.4, .8)), V((1.2, 1.2, .6)), 35),
           ("roof", V((-1.2, -5.0, 6.8)), V((-1.2, 0, 2.9)), 40)])
