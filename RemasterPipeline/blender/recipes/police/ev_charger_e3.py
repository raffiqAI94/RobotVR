"""po.ev_charger_e3 - "Mobility charging point" CHARGE-E3: dual-outlet DC rapid charging pedestal on a concrete pad
with bollard guards (fictional, no maker marks; the S-P11 "EV CHARGING" board is left blank for the signage pipeline).

Upgrade-in-place visual for catalogue object CHARGE-E3 (original mesh RapidCharger, scene pos (10.04, 0.245, -22.7),
yaw -90). Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw -90 (the object's own yaw).
  Blender +X = original local +x, +Y = original local +z, +Z up; pivot = original pivot (z 0 = sidewalk top).
  With yaw -90 in the scene: Blender +Y (user face) points to scene -x (WEST, the carriageway), Blender +X to scene +z.
Original bounds (Blender axes): x -0.570..0.582, y -0.41..0.41, z 0..2.28 (1.152 x 0.82 x 2.28, diag 2.68, class < 4.5).
Facts kept: footprint; the robot lands on the carriageway west of it (local (-0.31, 3.09)) and aims at the cabinet face
(-0.02, 0.21, 1.17) "connector temperature": the user face with screen, both holstered connectors and their cables is
on +Y (the original had its screen on -Y, facing the building plots; turned to the road and the robot on purpose).

Contents: chamfered concrete pad, cabinet on a recessed plinth with radiused edges (rounded loft), top cap with LED
status ring, glass front with display, RFID reader, status LEDs, emergency stop, two holsters with CCS-type and
Type-2-type connectors and heavy charging cables with strain reliefs and cable outlets, side air louvres, rear service
door (hinges, lock, louvres, rating plate), sign board (blank), two cast-in guard bollards on the road side.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "po.ev_charger_e3"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
WHITE, GREY, GALV, SS, BLK, YEL, RED, RUB = ("painted_steel", "painted_steel_grey", "galvanized_steel", "brushed_steel",
                                             "black_plastic", "painted_steel_yellow", "painted_steel_red", "rubber")
PX = .006                                   # pad / original centre (x)
ZP = .15                                    # pad top
HXC, HYC = .3, .16                          # cabinet half size
Z0, Z1 = .25, 2.04                          # cabinet body (on the plinth), top cap above
YF = HYC                                    # front (+Y) face

# ---------------------------------------------------------------------------------------------- pad + cabinet
b.box((PX, 0, (ZP - .03) / 2), (1.142, .81, ZP + .03), "concrete", bevel=.02)
P.rounded_rect_loft(b, (0, 0), [(ZP, HXC - .02, HYC - .02, .03), (Z0, HXC - .02, HYC - .02, .03)], BLK, seg=6)     # plinth
for sx in (-1, 1):
    for sy in (-1, 1):
        b.box((sx * (HXC - .02), sy * (HYC - .02), ZP + .006), (.09, .06, .012), GALV, bevel=.002)                # base cleats
        P.anchor_bolt(b, (sx * (HXC + .005), sy * (HYC - .02), ZP + .012), .014, proj=.03)
P.rounded_rect_loft(b, (0, 0), [(Z0, HXC, HYC, .045), (Z1, HXC, HYC, .045)], WHITE, seg=16)
# top cap with LED status ring
P.rounded_rect_loft(b, (0, 0), [(Z1, HXC - .004, HYC - .004, .042), (Z1 + .02, HXC - .004, HYC - .004, .042)], "emissive_white", seg=10, caps=(False, False))
P.rounded_rect_loft(b, (0, 0), [(Z1 + .02, HXC + .012, HYC + .014, .055), (Z1 + .1, HXC + .012, HYC + .014, .055),
                                (Z1 + .115, HXC, HYC, .05), (Z1 + .125, HXC - .03, HYC - .03, .04)], BLK, seg=10)
ZTOP = Z1 + .125

# ---------------------------------------------------------------------------------------------- user face (+Y)
fy = YF
with b.frame(P.wall_frame((0, fy, 1.45), (0, 1, 0))):                     # local x = -X (wall_frame), y up, z out (+Y)
    b.box((0, 0, .004), (.52, 1.0, .008), BLK, bevel=.004)                # black glass front panel
    b.box((0, 0, .0085), (.5, .98, .001), "glass")
    b.box((.03, .14, .009), (.28, .36, .002), BLK)                        # display bezel
    b.box((.03, .14, .0102), (.25, .32, .0005), "painted_steel_blue")     # display (dark blue when idle)
    b.box((.03, .275, .0106), (.25, .03, .0003), "emissive_white")        # status bar
    for k in range(3):
        b.box((.03 - .06 + k * .06, .05, .0106), (.05, .05, .0003), "emissive_white")  # menu tiles
    b.box((.03, -.12, .0095), (.12, .12, .002), GREY, bevel=.002)          # RFID reader
    for k in range(3):
        b.torus((.03, -.12, .011), (0, 0, 1), .015 + k * .012, .0012, "emissive_white", segments=24, segments2=4, arc=math.radians(90),
                start=math.radians(45))
    for k, m_ in enumerate(("emissive_white", YEL, RED)):
        b.cylinder((.16 - k * .03, .36, .009), (.16 - k * .03, .36, .013), .007, m_, segments=12)
# sign board S-P11 (blank) above the panel, emergency stop below
P.text_plate(b, (0, fy, 1.995), (0, 1, 0), .5, .07, lines=1, mat=WHITE, ink_mat=BLK, screws=False)
with b.frame(P.wall_frame((-.17, fy, .86), (0, 1, 0))):
    b.box((0, 0, .003), (.09, .09, .006), YEL, bevel=.002)
    b.cylinder((0, 0, .006), (0, 0, .026), .018, BLK, segments=20)
    b.lathe([(.028, 0), (.028, .007), (.022, .014), (0, .017)], RED, segments=28, base=(0, 0, .026))
P.nameplate(b, (.17, fy, .5), (0, 1, 0), w=.12, h=.07)

# ---------------------------------------------------------------------------------------------- holsters, connectors, cables


def connector(hc, side, ccs=True):
    """Moulded holster on the +Y face at hc with a connector parked in it (handle up/out), the cable leaving the handle
    bottom, looping down to the pad and back up to a strain-relief outlet on the cabinet side `side` (+1 / -1 X)."""
    hc = V(hc)
    with b.frame(Matrix.Translation(hc)):
        P.rounded_rect_loft(b, (0, .035), [(-.12, .065, .035, .02), (.07, .065, .035, .02), (.09, .06, .03, .015)], BLK, seg=6)   # holster
        b.box((0, .072, -.02), (.09, .004, .12), GREY, bevel=.002)                         # holster face plate
        b.cylinder((0, .06, .07), (0, .06, .095), .042 if ccs else .036, BLK, segments=32)  # socket rim (connector head inside)
    # connector handle: ergonomic grip rising out of the holster, trigger, cable boot
    g0 = hc + V((0, .07, .06))
    with b.frame(rlib.frame_matrix(g0, z=(0, .35, 1), x=(1, 0, 0))):
        P.rounded_rect_loft(b, (0, 0), [(0, .038, .046, .02), (.05, .04, .05, .022), (.16, .034, .04, .02), (.2, .03, .035, .016),
                                        (.215, .024, .028, .012)], BLK if ccs else GREY, seg=6)
        b.box((0, -.052, .1), (.03, .012, .07), RED if ccs else BLK, bevel=.004)           # release trigger / latch
        b.cylinder((0, 0, .215), (0, 0, .27), .022, RUB, segments=20)                      # cable boot
        for k in range(4):
            b.torus((0, 0, .222 + k * .012), (0, 0, 1), .0225, .002, RUB, segments=20, segments2=4)
    gt = g0 + V((0, .35, 1)).normalized() * .27
    # heavy cable: up and over in a loop, down to the pad, back up to the outlet on the cabinet side
    r = .016 if ccs else .012
    out = V((side * HXC, .02, .95 if ccs else .8))
    x0 = hc.x
    pts = [gt, V((x0, gt.y + .02, gt.z + .06)), V((x0 + side * .1, gt.y + .035, gt.z + .07)), V((side * .36, .33, 1.3)),
           V((side * .37, .25, .75)), V((side * .38, .2, .32)), V((side * .4, .12, ZP + .055)), V((side * .42, .05, .4)),
           out + V((side * .1, 0, -.12)), out + V((side * .07, 0, 0))]
    b.tube_path(pts, r, BLK, bend_radius=.09, segments=28, bend_steps=16)
    b.lathe([(r + .004, 0), (r + .012, .02), (r + .012, .05), (.045, .06), (.045, .075)], RUB, segments=20, base=out + V((side * .07, 0, 0)),
            axis=(-side, 0, 0), caps=False)                                                 # strain-relief boot
    b.cylinder(out + V((side * .003, 0, 0)), out, .05, GREY, segments=24)                  # outlet flange
    for k in range(4):
        a = 2 * math.pi * (k + .5) / 4
        b.cylinder(out + V((side * .004, .038 * math.cos(a), .038 * math.sin(a))), out + V((side * .008, .038 * math.cos(a), .038 * math.sin(a))),
                   .004, SS, segments=6)


# cable rest hooks on both sides (cables lie in them between uses)
for side in (-1, 1):
    hb = V((side * HXC, .1, 1.24))
    b.box(hb + V((side * .004, 0, 0)), (.008, .08, .12), GREY, bevel=.002)
    for dz in (-.04, .04):
        b.cylinder(hb + V((side * .008, 0, dz)), hb + V((side * .014, 0, dz)), .006, SS, segments=8)
    b.tube_path([hb + V((side * .008, 0, 0)), V((side * .34, .2, 1.24)), V((side * .37, .31, 1.24)), V((side * .37, .36, 1.3))], .011, GREY,
                bend_radius=.04, segments=14)
    b.cylinder(V((side * .34, .2, 1.24)), V((side * .37, .31, 1.24)), .0135, RUB, segments=14)
    b.lathe([(.011, 0), (.014, .004), (.014, .02), (0, .024)], RUB, segments=14, base=V((side * .37, .36, 1.3)))
# screw rows on the side panels and round the rear door
for side in (-1, 1):
    for y in (-HYC + .03, HYC - .03):
        for k in range(12):
            z = Z0 + .1 + k * (Z1 - Z0 - .2) / 11
            b.cylinder((side * (HXC - .001), y, z), (side * (HXC + .003), y, z), .004, SS, segments=8)

connector((.17, YF, 1.14), 1, ccs=True)
connector((-.17, YF, 1.14), -1, ccs=False)

# ---------------------------------------------------------------------------------------------- sides: louvres; rear: service door
for sx in (-1, 1):
    for zc in (.55, 1.75):
        P.louvre(b, (sx * HXC, 0, zc), (sx, 0, 0), .24, .3, mat=GREY, pitch=.032, depth=.02, frame=.02, blade_bevel=.0008)
with b.frame(P.wall_frame((0, -YF, 1.12), (0, -1, 0))):                  # local x = +X
    b.box((0, 0, .002), (.5, 1.56, .004), BLK)                              # door gap
    b.box((0, 0, .007), (.48, 1.54, .01), WHITE, bevel=.004)
    for y in (-.55, 0, .55):
        P.hinge(b, (-.247, y, .008), length=.1, r=.008, axis=(0, 1, 0), mat=SS)
    b.cylinder((.2, .05, .011), (.2, .05, .02), .014, SS, segments=3)       # triangular-key lock
    b.cylinder((.2, -.05, .011), (.2, -.05, .02), .014, SS, segments=3)
    for yc in (-.6, .6):
        P.louvre(b, (0, yc, .012), (0, 0, 1), .36, .2, up=(0, 1, 0), mat=WHITE, pitch=.03, depth=.015, frame=.018, blade_bevel=.0008)
    P.nameplate(b, (0, .25, .012), (0, 0, 1), w=.14, h=.09, up=(0, 1, 0))
    P.warning_sign(b, (0, .4, .012), (0, 0, 1), size=.1, up=(0, 1, 0), kind="electric")

# ---------------------------------------------------------------------------------------------- robot docking module (pad front)
RDY = .3                                                                                  # contact face (y)
P.rounded_rect_loft(b, (0, .225), [(ZP, .16, .075, .02), (ZP + .1, .16, .075, .02), (ZP + .13, .15, .06, .015)], BLK, seg=6)
b.box((0, RDY, ZP + .065), (.2, .01, .06), BLK, bevel=.004)                                # insulating face
for x in (-.05, .05):
    b.box((x, RDY + .006, ZP + .065), (.07, .006, .035), "copper", bevel=.003)            # contact pads
for x in (-.12, .12):
    b.box((x, RDY, ZP + .065), (.025, .012, .09), RUB, bevel=.004)                          # end buffers
b.box((0, .2, ZP + .132), (.14, .06, .002), "painted_steel")                               # fiducial marker on the lid
cell = .012
for i in range(6):
    for j in range(4):
        if (i * 7 + j * 3) % 5 < 2:
            b.box((-.036 + i * cell + cell / 2, .182 + j * cell, ZP + .1335), (cell, cell, .0006), BLK)
b.tube_path([(0, .15, ZP + .06), (0, .1, ZP + .06), (0, -.0, ZP + .03), (0, -.0, ZP - .01)], .01, BLK, bend_radius=.03, segments=10)
b.cylinder((.1, .225, ZP + .131), (.1, .225, ZP + .136), .008, "emissive_white", segments=12)   # dock status LED

# ---------------------------------------------------------------------------------------------- bollards (road side)
for x in (-.47, .47):
    P.bollard(b, x, .315, ZP, .9, r=P.OD[4] / 2, bands=((.6, .06), (.72, .06)), seg=64)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-.570, -.41, -.05), (.582, .41, 2.28))
LAND = V((-.309, 3.087, 0)); AIM = V((-.015, .21, 1.169))
P.finish(ASSET, b, {
    "semantic": "ev_charger", "name": "Mobility charging point CHARGE-E3", "scenario": "police", "catalogue_id": "CHARGE-E3",
    "placement": {"upgrade_in_place": "CHARGE-E3", "offset": [0, 0, 0], "yaw_deg": -90,
                  "frame": "original RapidCharger mesh frame (object yaw -90 in the scene): Blender +X = local +x, +Y = local +z"},
    "orientation": "user face (display, holsters, connectors, cables, emergency stop) and both bollards on +Y = scene WEST (road, robot "
                   "side); service door and rating plate on -Y (scene east, plots); air louvres on both X sides",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-.570, -.41, 0], [.582, .41, 2.28]]},
    box=(1.152, .82, 2.28), diag=(0.0, 4.4), tris=(40000, 120000), envelope=ENV, footprint=(-.570, -.41, .582, .41),
    colliders=[("pad", (PX, 0, .06), (1.14, .81, .18)), ("cabinet", (0, 0, 1.2), (.62, .34, 2.0))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((1.6, 2.4, 1.9)), V((0, 0, 1.1)), 40),
           ("close_connectors", V((.25, 1.0, 1.35)), V((0, .2, 1.05)), 40),
           ("close_display", V((-.1, .9, 1.6)), V((0, .16, 1.55)), 40),
           ("rear", V((-1.2, -2.0, 1.6)), V((0, 0, 1.1)), 40),
           ("close_base", V((.9, 1.2, .6)), V((.3, .2, .3)), 40)])
