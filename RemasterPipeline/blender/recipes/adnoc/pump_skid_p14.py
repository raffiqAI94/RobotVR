"""adnoc.pump_skid_p14 - "Transfer pump P-14" (fictional).

Horizontal end-suction centrifugal pump (API OH2 style, 8x6 nozzles, centreline-mounted volute casing with top
discharge) driven by a TEFC electric motor (IEC 315 frame) through a spacer coupling, on a fabricated channel
baseplate with drip rim and drain, grouted on a chamfered concrete plinth with anchor bolts.

Layout (Blender axes; +Y is the front / operator side):
  * shaft along X, pump at -X, motor at +X; suction nozzle axial towards -X; discharge nozzle vertical.
  * suction: DN250 line rises from grade at x = -2.75 (grade sleeve), elbow, gate valve, spool with pressure
    gauge, eccentric reducer (flat on top) to the DN200 pump suction flange.
  * discharge: DN150 up from the pump, elbow to the back (-Y), elbow to -X, swing check valve, spool on a pipe
    support, gate valve, elbow down into grade at x = -2.75, y = -0.75. Pressure gauge before the check valve.
  * API plan 11 seal flush tube from the discharge nozzle to the seal gland; casing drain valve.
  * baseplate drain (DN50) drops into an open tundish (drain funnel) on a riser from grade at the front.
  * motor power cable: rigid conduit rising from grade on a strut post, flexible conduit into the terminal box.
  * local control station (start/stop) on a post at the +X end.
Pivot: footprint centre on the ground (z = 0) - the recipe recentres X/Y after building.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "adnoc.pump_skid_p14"
rlib.reset()
b = rlib.Builder(ASSET)

PIPE = "painted_steel"
PUMP = "painted_steel_green"
MOTOR = "painted_steel_blue"
BASE = "painted_steel_grey"
GALV = "galvanized_steel"

ZC = .905            # shaft centreline
ZPL = .25            # plinth top
ZBB = ZPL + .035     # baseplate bottom (on grout)
ZBP = .485           # baseplate deck top
XC = -.55            # volute plane

# ---------------------------------------------------------------------------------------------- foundation
P.pedestal(b, .55, 0, 3.3, 1.5, ZPL, chamfer=.03)                       # plinth x -1.1 .. 2.2
b.box((.535, 0, ZPL + .0175), (2.95, 1.22, .035), "concrete", bevel=.012)   # grout bed

# ---------------------------------------------------------------------------------------------- baseplate
X0, X1, YB = -.88, 1.95, .475
H = ZBP - .01 - ZBB          # channel depth (deck plate 10 mm on top)
for y, a, c in ((YB, (X0, YB, 0), (X1, YB, 0)), (-YB, (X1, -YB, 0), (X0, -YB, 0))):
    b.channel((a[0], a[1], ZBB + H / 2), (c[0], c[1], ZBB + H / 2), H, .075, .0085, BASE)
for x, a, c in ((X0, (X0, -YB + .01, 0), (X0, YB - .01, 0)), (X1, (X1, YB - .01, 0), (X1, -YB + .01, 0))):
    b.channel((a[0], a[1], ZBB + H / 2), (c[0], c[1], ZBB + H / 2), H, .075, .0085, BASE)
for x in (-.55, .1, .82, 1.23):     # cross members under pedestals
    b.i_beam((x, -YB + .01, ZBB + H / 2), (x, YB - .01, ZBB + H / 2), H, .1, .006, .009, BASE)
b.box(((X0 + X1) / 2, 0, ZBP - .005), (X1 - X0, 2 * YB, .01), BASE, bevel=.002)          # deck plate
for (cx, cy, sx, sy) in (((X0 + X1) / 2, YB - .004, X1 - X0, .008), ((X0 + X1) / 2, -YB + .004, X1 - X0, .008),
                         (X0 + .004, 0, .008, 2 * YB), (X1 - .004, 0, .008, 2 * YB)):          # drip rim
    b.box((cx, cy, ZBP + .025), (sx, sy, .05), BASE, bevel=.002)
# drain sump at the front-left corner + drain pipe through the rim
b.box((X0 + .12, YB - .1, ZBP - .03), (.16, .14, .06), BASE, bevel=.004)
b.box((X0 + .12, YB - .1, ZBP + .001), (.13, .11, .003), "steel_grating")
# anchor bolt lugs (outside the side channels) with gussets
for x in (-.75, .1, .95, 1.8):
    for s in (-1, 1):
        y0 = s * (YB + .06)
        b.box((x, y0, ZBB + .012), (.14, .12, .024), BASE, bevel=.003)
        for dx in (-.055, .055):
            with b.frame(rlib.frame_matrix((x + dx, s * YB, ZBB + .024), z=(1, 0, 0))):
                b.prism([(0, 0), (.0, .1), (s * .09, 0)] if s > 0 else [(0, 0), (-.09, 0), (0, .1)], -.005, .005, BASE)
        P.anchor_bolt(b, (x, s * (YB + .07), ZBB + .024), .024, proj=.07)

# ---------------------------------------------------------------------------------------------- pump
# volute: spiral sweep with growing section, throat curving to a top centreline discharge
RB = .2
pts, rad = [], []
phi0 = .35
N = 44
for i in range(N + 1):
    ph = phi0 + (2 * math.pi - phi0) * i / N
    r = .035 + (.095 - .035) * (i / N) ** 1.1
    R = RB + r
    pts.append(Vector((XC, R * math.cos(ph), ZC + R * math.sin(ph)))); rad.append(r)
P0 = pts[-1]; P3 = Vector((XC, 0, ZC + .41))
P1 = P0 + Vector((0, 0, .17)); P2 = P3 - Vector((0, 0, .13))
for i in range(1, 13):
    t = i / 12
    p = (1 - t) ** 3 * P0 + 3 * (1 - t) ** 2 * t * P1 + 3 * (1 - t) * t * t * P2 + t ** 3 * P3
    pts.append(p); rad.append(.095 + (.092 - .095) * t)
b.sweep(pts, rad, PUMP, segments=24)
b.lathe([(0, 0), (.2, 0), (.24, .02), (.25, .05), (.25, .14), (.24, .17), (.22, .19)], PUMP, segments=40, base=(XC - .1, 0, ZC), axis=(1, 0, 0), caps=False)
# discharge neck + integral casing flange (class 150 DN150) and joint
b.cylinder((XC, 0, ZC + .40), (XC, 0, ZC + .52), .092, PUMP, segments=32)
ZD = ZC + .55
_, dis_hub = P.joint(b, (XC, 0, ZD), (0, 0, 1), 6, PUMP, mat_b=PIPE, hub_a=False)
# suction neck to the integral DN200 flange
XS = -.95
b.lathe([(.25, 0), (.2, .03), (.155, .12), (.128, .25), (.124, XC - .1 - XS - .03)], PUMP, segments=32, base=(XC - .1, 0, ZC), axis=(-1, 0, 0), caps=False)
_, suc_hub = P.joint(b, (XS, 0, ZC), (-1, 0, 0), 8, PUMP, mat_b=PIPE, hub_a=False)
# casing back cover with bolt ring
b.cylinder((XC + .09, 0, ZC), (XC + .12, 0, ZC), .255, PUMP, segments=40)
for i in range(16):
    a = 2 * math.pi * (i + .5) / 16
    q = Vector((XC + .12, .232 * math.cos(a), ZC + .232 * math.sin(a)))
    b.cylinder(q, q + Vector((.016, 0, 0)), .012, GALV, segments=6)
# casing feet (centreline) on fabricated pedestals
for s in (-1, 1):
    b.box((XC, s * .37, ZC - .035), (.15, .2, .07), PUMP, bevel=.006)
    b.box((XC, s * .29, ZC - .09), (.1, .05, .12), PUMP, bevel=.004)
    b.box((XC, s * .37, (ZBP + ZC - .07) / 2), (.2, .24, ZC - .07 - ZBP), BASE, bevel=.004)
    for dx in (-.045, .045):
        P.hex_nut(b, (XC + dx, s * .4, ZC), (0, 0, 1), .02, GALV)
        b.cylinder((XC + dx, s * .4, ZC - .02), (XC + dx, s * .4, ZC + .03), .01, GALV, segments=8)
# casing drain boss with hex plug (bottom)
b.cylinder((XC, 0, ZC - .33), (XC, 0, ZC - .385), .024, PUMP, segments=12)
b.cylinder((XC, 0, ZC - .385), (XC, 0, ZC - .4), .018, GALV, segments=6)
# seal chamber, gland, flush port
SX0 = XC + .12
b.cylinder((SX0, 0, ZC), (SX0 + .12, 0, ZC), .105, PUMP, segments=32)
b.box((SX0 + .135, 0, ZC), (.022, .2, .2), PUMP, bevel=.012)                         # gland plate
for dy, dz in ((.075, .075), (-.075, .075), (.075, -.075), (-.075, -.075)):
    b.cylinder((SX0 + .124, dy, ZC + dz), (SX0 + .17, dy, ZC + dz), .007, GALV, segments=6)
    P.hex_nut(b, (SX0 + .146, dy, ZC + dz), (1, 0, 0), .014, GALV)
b.cylinder((SX0 + .135, 0, ZC + .1), (SX0 + .135, 0, ZC + .125), .012, "brushed_steel", segments=6)      # flush port
# bearing bracket "lantern" with windows (shaft visible) and bearing housing
LB0, LB1 = SX0 + .146, .0
b.cylinder((LB0, 0, ZC), (LB0 + .02, 0, ZC), .15, PUMP, segments=32)
b.cylinder((LB1 - .03, 0, ZC), (LB1, 0, ZC), .15, PUMP, segments=32)
for i in range(4):
    a = math.pi / 4 + i * math.pi / 2
    b.box(((LB0 + LB1) / 2, .135 * math.cos(a), ZC + .135 * math.sin(a)), (LB1 - LB0, .05, .022), PUMP, rot=Euler((a, 0, 0)))
b.cylinder((SX0, 0, ZC), (.29, 0, ZC), .034, "brushed_steel", segments=16)            # shaft
b.lathe([(.15, 0), (.13, .015), (.13, .26), (.115, .28), (.06, .29), (.06, .30)], PUMP, segments=36, base=(LB1, 0, ZC), axis=(1, 0, 0), caps=False)
for x in (.05, .09, .13, .17, .21):
    b.cylinder((x, 0, ZC), (x + .008, 0, ZC), .142, PUMP, segments=36)                 # housing fins
# oil sight glass, constant level oiler, breather, drain plug
b.cylinder((.12, -.128, ZC - .06), (.12, -.145, ZC - .06), .028, PUMP, segments=16)
b.cylinder((.12, -.145, ZC - .06), (.12, -.149, ZC - .06), .021, "glass", segments=16)
b.cylinder((.06, -.12, ZC - .07), (.06, -.2, ZC - .07), .009, "brushed_steel", segments=8)
b.cylinder((.06, -.2, ZC - .085), (.06, -.2, ZC - .05), .022, "brushed_steel", segments=16)
b.lathe([(.02, 0), (.034, .02), (.036, .06), (.025, .09), (0, .1)], "glass", segments=16, base=(.06, -.2, ZC - .05))
b.cylinder((.16, 0, ZC + .14), (.16, 0, ZC + .18), .012, "brushed_steel", segments=12)
b.cylinder((.16, 0, ZC + .18), (.16, 0, ZC + .195), .02, "brushed_steel", segments=12)
b.cylinder((.16, 0, ZC - .14), (.16, 0, ZC - .16), .013, GALV, segments=6)
# bearing housing support foot
b.box((.17, 0, (ZBP + ZC - .12) / 2), (.025, .22, ZC - .12 - ZBP), PUMP)
b.box((.17, 0, ZBP + .01), (.12, .26, .02), PUMP, bevel=.003)
for dy in (-.09, .09):
    P.hex_nut(b, (.2, dy, ZBP + .02), (0, 0, 1), .018, GALV)
P.nameplate(b, (XC, .49, (ZBP + ZC - .07) / 2), (0, 1, 0), w=.14, h=.08)
# seal flush tube (API plan 11) with orifice union
b.cylinder((XC + .085, 0, ZC + .46), (XC + .11, 0, ZC + .46), .012, PUMP, segments=10)
b.tube_path([(XC + .11, 0, ZC + .46), (SX0 + .135, 0, ZC + .46), (SX0 + .135, 0, ZC + .125)], .0064, "brushed_steel", bend_radius=.04, segments=10)
b.cylinder((SX0 + .135, 0, ZC + .30), (SX0 + .135, 0, ZC + .33), .013, "brushed_steel", segments=6)

# ---------------------------------------------------------------------------------------------- coupling + guard
b.cylinder((.29, 0, ZC), (.36, 0, ZC), .085, GALV, segments=24)
b.cylinder((.36, 0, ZC), (.43, 0, ZC), .05, GALV, segments=20)
b.cylinder((.43, 0, ZC), (.5, 0, ZC), .085, GALV, segments=24)
b.cylinder((.5, 0, ZC), (.54, 0, ZC), .045, "brushed_steel", segments=16)
GX0, GX1, GR = .24, .53, .19
b.lathe([(GR, 0), (GR + .003, 0), (GR + .003, GX1 - GX0), (GR, GX1 - GX0), (GR, 0)], "painted_steel_yellow", segments=20,
        base=(GX0, 0, ZC), axis=(1, 0, 0), arc=math.pi, start=0, xdir=(0, 1, 0))
for s in (-1, 1):
    b.box(((GX0 + GX1) / 2, s * (GR + .0015), (ZBP + ZC) / 2), (GX1 - GX0, .003, ZC - ZBP), "painted_steel_yellow")
    b.box(((GX0 + GX1) / 2, s * (GR - .015), ZBP + .002), (GX1 - GX0, .04, .004), "painted_steel_yellow")
    for x in (GX0 + .04, GX1 - .04):
        P.hex_nut(b, (x, s * (GR - .02), ZBP + .004), (0, 0, 1), .012, GALV)
for x in (GX0 - .002, GX1 + .002):          # end plates with shaft openings
    b.lathe([(.06, 0), (GR + .003, 0), (GR + .003, .003), (.06, .003), (.06, 0)], "painted_steel_yellow", segments=20,
            base=(x - .0015, 0, ZC), axis=(1, 0, 0), arc=math.pi, start=0, xdir=(0, 1, 0))
    for s in (-1, 1):
        b.box((x, s * (GR + .06) / 2, (ZBP + ZC) / 2), (.003, GR - .06 + .003, ZC - ZBP), "painted_steel_yellow")
    b.box((x, 0, (ZBP + ZC - .06) / 2), (.003, .12, ZC - .06 - ZBP), "painted_steel_yellow")

# ---------------------------------------------------------------------------------------------- motor (TEFC, IEC 315)
MX0, MX1 = .62, 1.56
b.lathe([(.045, 0), (.1, 0), (.11, .02), (.16, .035), (.235, .07), (.268, .1), (.272, .12)], MOTOR, segments=40, base=(.5, 0, ZC), axis=(1, 0, 0), caps=False)
for i in range(6):     # DE bearing cap bolts
    a = 2 * math.pi * (i + .5) / 6
    b.cylinder((.505, .08 * math.cos(a), ZC + .08 * math.sin(a)), (.49, .08 * math.cos(a), ZC + .08 * math.sin(a)), .009, GALV, segments=6)
b.cylinder((MX0, 0, ZC), (MX1, 0, ZC), .272, MOTOR, segments=48, caps=False)
nf = 44
for i in range(nf):
    a = 2 * math.pi * i / nf
    deg = math.degrees(a) % 360
    if 245 < deg < 295:            # bottom: feet region
        continue
    x0, x1 = MX0 + .02, MX1 - .02
    if 75 < deg < 105:             # top: terminal box base
        continue
    rr = .272 + .022
    b.box(((x0 + x1) / 2, rr * math.cos(a), ZC + rr * math.sin(a)), (x1 - x0, .046, .007), MOTOR, rot=Euler((a, 0, 0)))
b.lathe([(.272, 0), (.275, .015), (.27, .04), (.25, .06)], MOTOR, segments=40, base=(MX1, 0, ZC), axis=(1, 0, 0), caps=False)
b.lathe([(.29, 0), (.31, .01), (.31, .25), (.295, .27), (.27, .275)], MOTOR, segments=40, base=(MX1 + .04, 0, ZC), axis=(1, 0, 0), caps=False)
FX = MX1 + .04 + .275
b.cylinder((FX - .03, 0, ZC), (FX - .02, 0, ZC), .27, "black_plastic", segments=40)    # fan behind the grille
for k in range(8):
    a = 2 * math.pi * k / 8
    b.box((FX - .045, .14 * math.cos(a), ZC + .14 * math.sin(a)), (.012, .22, .05), "black_plastic", rot=Euler((a, .5, 0)))
for R in (.07, .115, .16, .205, .25):
    b.torus((FX, 0, ZC), (1, 0, 0), R, .006, MOTOR, segments=36, segments2=6)
for k in range(8):
    a = 2 * math.pi * (k + .5) / 8
    d = Vector((0, math.cos(a), math.sin(a)))
    b.cylinder(Vector((FX, 0, ZC)) + d * .04, Vector((FX, 0, ZC)) + d * .272, .007, MOTOR, segments=6)
b.cylinder((FX - .004, 0, ZC), (FX + .008, 0, ZC), .045, MOTOR, segments=20)
# feet with hold-down bolts and jacking screws, on sole-plate pedestals
ZF = ZC - .315
for x in (.82, 1.23):
    for s in (-1, 1):
        b.box((x, s * .27, ZF + .03), (.16, .15, .06), MOTOR, bevel=.006)
        b.box((x, s * .2, ZF + .13), (.16, .04, .16), MOTOR, bevel=.004)
        b.box((x, s * .27, (ZBP + ZF) / 2), (.22, .2, ZF - ZBP), BASE, bevel=.004)       # sole plate / pedestal
        b.box((x, s * .27, ZF - .002), (.15, .14, .004), "brushed_steel")                 # shims
        for dx in (-.045, .045):
            b.cylinder((x + dx, s * .29, ZF + .06), (x + dx, s * .29, ZF + .075), .02, GALV, segments=6)
        b.box((x, s * .395, ZF + .01), (.06, .05, .08), BASE, bevel=.004)                # jacking bracket
        b.cylinder((x, s * .435, ZF + .03), (x, s * .345, ZF + .03), .008, GALV, segments=8)
        P.hex_nut(b, (x, s * .42, ZF + .03), (0, s, 0), .016, GALV)
# terminal box on top, gland plate to -Y with two glands, cover screws
TX, TZ = 1.02, ZC + .27
b.box((TX, 0, TZ + .02), (.24, .22, .06), MOTOR, bevel=.006)
b.box((TX, 0, TZ + .14), (.34, .28, .2), MOTOR, bevel=.012)
b.box((TX, 0, TZ + .25), (.36, .3, .025), MOTOR, bevel=.008)
for dx in (-.15, 0, .15):
    for dy in (-.125, .125):
        b.cylinder((TX + dx, dy, TZ + .262), (TX + dx, dy, TZ + .27), .008, GALV, segments=6)
b.box((TX, -.142, TZ + .12), (.22, .008, .12), MOTOR, bevel=.002)
for dx in (-.055, .055):
    P.cable_gland(b, (TX + dx, -.146, TZ + .12), (0, -1, 0), r=.022)
P.nameplate(b, (TX, .141, TZ + .14), (0, 1, 0), w=.18, h=.1)
for x in (.74, 1.4):
    b.box((x, 0, ZC + .285), (.07, .05, .04), MOTOR, bevel=.008)
    P.eye_bolt(b, (x, 0, ZC + .305), (0, 0, 1), .028)
b.cylinder((.56, 0, ZC + .2), (.56, 0, ZC + .26), .01, GALV, segments=6)          # grease nipples
b.cylinder((1.585, 0, ZC + .19), (1.585, 0, ZC + .25), .01, GALV, segments=6)
b.box((.95, .27, ZC - .2), (.05, .03, .04), MOTOR, bevel=.004)                     # earth boss
P.hex_nut(b, (.95, .285, ZC - .2), (0, 1, 0), .014, "copper")

# ---------------------------------------------------------------------------------------------- suction piping (DN250 -> DN200)
# Compact arrangement (fits the original P-14 footprint, which ends ~0.7 m past the pump end): eccentric reducer,
# short-radius elbow UP into a riser with the suction gate valve and gauge, tying in at 2.45 m to the common overhead
# suction header shared with P-15 (blind tie-in flange here). The casing suction joint sits on the scenario's leak point.
r10, r8 = P.OD[10] / 2, P.OD[8] / 2
ZS = ZC + r8 - r10                         # eccentric reducer, flat on top
red_s, red_l = P.reducer(b, suc_hub, Vector((suc_hub.x - .30, 0, ZC)), 8, 10, eccentric=(0, 0, 1))
SRB = .27                                  # short-radius elbow (1.0 D)
XRS = red_l.x - SRB - .02                  # riser line
ZTOP = 2.45
gv_z = 1.78
g0, g1 = P.gate_valve(b, (XRS, 0, gv_z), (0, 0, -1), 10, stem=(0, 1, 0), body_mat=BASE, pipe_mat=PIPE)
P.route(b, [g1, (XRS, 0, ZS), red_l], 10, PIPE, bend=SRB)
P.route(b, [g0, (XRS, 0, ZTOP), (XRS, -.8, ZTOP)], 10, PIPE, bend=SRB)
P.blind_end(b, Vector((XRS, -.8, ZTOP)), (0, -1, 0), 10, PIPE)
P.gauge_on_pipe(b, (XRS, 0, 1.22), r10, out=(0, 1, 0), face=(-1, 0, 0))
# riser support: galvanized post on its own pad beside the riser, clamp arm and collar at 2.1 m
P.pedestal(b, XRS, -.46, .32, .32, .12)
b.box((XRS, -.46, (.12 + 2.18) / 2), (.1, .1, 2.18 - .12), GALV, bevel=.004)
b.box((XRS, -(.46 + r10) / 2, 2.1), (.08, .46 - r10 + .02, .08), GALV, bevel=.004)
b.cylinder((XRS, 0, 2.06), (XRS, 0, 2.14), r10 + .014, GALV, segments=24)

# ---------------------------------------------------------------------------------------------- discharge piping (DN150)
# Up from the top-centreline nozzle, then along -Y (east in the scene) through the check and gate valves and down
# into a grade sleeve beside the skid (towards the fin-fan header, A-05).
r6 = P.OD[6] / 2
ZDH = 1.86
YD = -.75
c0, c1 = P.check_valve(b, (XC, YD, ZDH), (0, -1, 0), 6, body_mat=BASE, pipe_mat=PIPE)
P.route(b, [dis_hub, (XC, 0, ZDH), c0], 6, PIPE)
h0, h1 = P.gate_valve(b, (XC, -1.22, ZDH), (0, -1, 0), 6, body_mat=BASE, pipe_mat=PIPE)
P.pipe(b, c1, h0, 6, PIPE)
P.route(b, [h1, (XC, -1.66, ZDH), (XC, -1.66, -P.EMBED)], 6, PIPE)
P.grade_sleeve(b, XC, -1.66, r6)
P.gauge_on_pipe(b, (XC, -.38, ZDH), r6, out=(0, 0, 1), face=(1, 0, 0))

# ---------------------------------------------------------------------------------------------- baseplate drain -> tundish
DX, DY = X0 + .12, YB - .1
ZDR = ZBP - .035                     # drain nozzle leaves the sump horizontally through the side channel web
dv0, dv1 = P.gate_valve(b, (DX, .72, ZDR), (0, 1, 0), 2, body_mat=BASE, pipe_mat=PIPE)
P.pipe(b, (DX, DY + .06, ZDR), dv0, 2, PIPE)
P.route(b, [dv1, (DX, .98, ZDR), (DX, .98, .26)], 2, PIPE)
# open tundish (air gap below the pipe end) on a drain hub set in a small concrete pad
b.box((DX, .98, (.03 - P.EMBED) / 2), (.38, .38, .03 + P.EMBED), "concrete", bevel=.012)
b.lathe([(.06, 0), (.066, .02), (.14, .15), (.15, .165), (.14, .165), (.05, .02), (0, .02)], GALV, segments=28, base=(DX, .98, .03), caps=False)
b.cylinder((DX, .98, .03), (DX, .98, .05), .07, GALV, segments=20)

# ---------------------------------------------------------------------------------------------- motor cable: conduit from grade
CX, CY = TX - .02, -.95
b.box((CX + .09, CY, .006), (.16, .16, .012), GALV)
P.anchor_bolt(b, (CX + .14, CY + .05, .012), .012)
P.anchor_bolt(b, (CX + .14, CY - .05, .012), .012)
b.box((CX + .09, CY, .75), (.041, .041, 1.5), GALV)                                  # strut post
b.box((CX + .09, CY, 1.505), (.06, .06, .01), "black_plastic")
for z in (.5, 1.0, 1.4):
    b.box((CX + .05, CY, z), (.05, .07, .03), GALV)
P.grade_sleeve(b, CX, CY, .0302, wrap_h=.0)
b.cylinder((CX, CY, -P.EMBED), (CX, CY, 1.32), .0302, GALV, segments=16)
b.cylinder((CX, CY, 1.32), (CX, CY, 1.36), .036, GALV, segments=16)
b.tube_path([(CX, CY, 1.36), (CX, CY, 1.42), (CX, -.55, 1.42), (TX - .055, -.3, TZ + .12), (TX - .055, -.176, TZ + .12)], .026, "black_plastic", bend_radius=.12, segments=12)

# ---------------------------------------------------------------------------------------------- local control station
LX, LY = 2.45, -.75
P.pedestal(b, LX, LY, .4, .4, .1)
P.base_plate(b, LX, LY, .1, .2, .2, t=.015, mat=GALV, bolt_d=.016, inset=.035, grout=0)
b.cylinder((LX, LY, .115), (LX, LY, 1.25), .0302, GALV, segments=16)
b.box((LX, LY + .04, 1.22), (.06, .05, .2), GALV)
b.box((LX, LY + .12, 1.22), (.2, .12, .28), "brushed_steel", bevel=.01)
b.box((LX, LY + .182, 1.22), (.19, .004, .27), "brushed_steel", bevel=.002)
for dz, mat in ((.07, "painted_steel_green"), (0, "painted_steel_red")):
    b.cylinder((LX - .04, LY + .184, 1.22 + dz), (LX - .04, LY + .2, 1.22 + dz), .016, mat, segments=16)
    b.cylinder((LX - .04, LY + .184, 1.22 + dz), (LX - .04, LY + .19, 1.22 + dz), .022, "black_plastic", segments=6)
b.lathe([(0, 0), (.03, 0), (.028, .015), (0, .022)], "painted_steel_red", segments=16, base=(LX + .05, LY + .184, 1.18), axis=(0, 1, 0))
b.cylinder((LX + .05, LY + .184, 1.29), (LX + .05, LY + .195, 1.29), .012, "emissive_white", segments=12)
b.box((LX, LY + .11, 1.39), (.28, .22, .006), GALV, rot=Euler((-.15, 0, 0)))          # rain hood
b.box((LX, LY + .0, 1.32), (.04, .04, .14), GALV)
P.cable_gland(b, (LX, LY + .12, 1.08), (0, 0, -1), r=.012)
b.tube_path([(LX, LY + .12, 1.044), (LX, LY + .12, .98), (LX, LY + .035, .9)], .011, "black_plastic", bend_radius=.05, segments=8)

# ---------------------------------------------------------------------------------------------- finish
# Recentre: pivot at the footprint centre on the ground.
bm = b.bm
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
off = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
import bmesh
bmesh.ops.translate(bm, verts=bm.verts, vec=off)
o = off
P.finish(ASSET, b, {
    "semantic": "pump_skid", "name": "Transfer pump P-14", "scenario": "adnoc",
    "orientation": "shaft along X, pump at -X (suction nozzle faces -X), motor at +X, front/operator side +Y",
    "pivot_offset_applied_m": [round(o.x, 4), round(o.y, 4), 0],
    "notes": "End-suction centrifugal pump + TEFC motor on fabricated baseplate, plinth with anchor bolts; suction/discharge to grade sleeves; valves, gauges, seal flush, drain tundish, conduit, LCS."},
    box=(6.6, 3.4, 2.9), diag=(5.0, 8.9), tris=(40000, 120000),
    colliders=[("plinth", (o.x + .55, o.y, .1), (3.3, 1.5, .5)), ("pump_motor", (o.x + .6, o.y, .85), (3.0, 1.0, .9)),
               ("suction", (o.x - 2.0, o.y, .9), (1.8, .5, 1.8)), ("discharge", (o.x - 1.7, o.y - .75, 1.3), (2.6, .5, 2.6))],
    views=[("close_pump", Vector((o.x - .6, o.y + 2.4, 1.6)), Vector((o.x - .5, o.y, .95)), 35),
           ("close_motor", Vector((o.x + 2.6, o.y + 1.9, 1.7)), Vector((o.x + 1.0, o.y, .9)), 35),
           ("close_valves", Vector((o.x - 1.0, o.y - 3.2, 1.9)), Vector((o.x - 1.8, o.y - .5, 1.4)), 35),
           ("close_base", Vector((o.x - 1.6, o.y + 2.0, .7)), Vector((o.x - .5, o.y + .4, .4)), 35)] + [
        ("hero", Vector((o.x + 4.5, o.y - 6.0, 4.0)), Vector((o.x, o.y, .8)), 35),
        ("robot_front", Vector((o.x - 3.5, o.y + 4.5, 1.8)), Vector((o.x, o.y, .9)), 35),
        ("robot_rear", Vector((o.x + 3.0, o.y - 4.5, 1.8)), Vector((o.x - .5, o.y, .9)), 35)])
