"""po.lighting_mast_s3 - "Roadside lighting mast" MAST-S3: twin-arm solar LED street lighting column with battery box,
CCTV camera and sensor pod (fictional, no maker marks).

Upgrade-in-place visual for catalogue object MAST-S3 (original mesh SolarMast, scene pos (-9.2, 0.25, -28.0), yaw 90).
Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw 90 (the object's own yaw).
  Blender +X = original local +x (arms), +Y = original local +z, +Z up; pivot = pole axis on the sidewalk (z 0).
  With yaw 90 in the scene: Blender +Y points to scene +x (EAST, the carriageway), Blender +X to scene -z (south).
Original bounds (Blender axes): x -1.905..1.905, y -0.63..0.63, z 0..6.9 (3.81 x 1.26 x 6.9, diag 7.98, class 4.5-9).
Facts kept: twin arms along X with luminaires at the ends, solar panel on top (battery metric), pole at the pivot;
the robot lands on the carriageway (local (-3.24, 3.98)) and aims at the pole at 2.04 m on the road side
(-0.08, 0.10, 2.04): the battery box is there, facing +Y (road). Below 1.8 m everything stays within +-0.45 m of the
pole (the original base plinth), stricter than the original footprint rectangle, because the original is slender.

Contents: concrete foundation cap, grout, base plate with gussets, four double-nutted anchor bolts with plastic covers,
earth strap; tapered galvanised pole with base collar, hand-hole door (tamper screws), blank ID plate; battery box on
band clamps (vents, lockable door, label, charge LED, conduit to the pole); CCTV bullet camera with sun shield and a
sensor pod on a bracket arm; arm bracket with two rising tapered arms; two LED luminaires (die-cast housings, finned
heat sinks, LED module with lenses under glass, tilt), solar panel on a tilted pole-top frame (cells, busbars, frame,
junction box and cable).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "po.lighting_mast_s3"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
GALV, GREY, SS, BLK, ALU, BLUE, WHITE = ("galvanized_steel", "painted_steel_grey", "brushed_steel", "black_plastic", "aluminium_cladding",
                                         "painted_steel_blue", "painted_steel")
ZF = .1                                      # foundation cap top
ZB = ZF + .02 + .03                          # base plate top (grout + plate)
R0, R1, ZTOP = .085, .052, 6.2               # pole radii and top


def pole_r(z):
    return R0 + (R1 - R0) * (z - ZB) / (ZTOP - ZB)


# ---------------------------------------------------------------------------------------------- foundation + base
b.box((0, 0, (ZF - .05) / 2), (.84, .84, ZF + .05), "concrete", bevel=.025)
b.box((0, 0, ZF + .01), (.44, .44, .02), "concrete", bevel=.006)                         # grout pad
b.box((0, 0, ZF + .02 + .015), (.4, .4, .03), GALV, bevel=.004)
for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
    P.anchor_bolt(b, (i * .15, j * .15, ZB), .024, proj=.066, double=True)
    b.lathe([(.024, 0), (.024, .05), (.02, .07), (.01, .078), (0, .08)], BLK, segments=24, base=(i * .15, j * .15, ZB + .012))   # bolt cover
for k in range(4):                                                                       # base gussets between the bolts
    a = k * math.pi / 2
    with b.frame(rlib.frame_matrix((0, 0, ZB), z=(math.sin(a), -math.cos(a), 0), x=(math.cos(a), math.sin(a), 0))):
        b.prism([(R0 - .003, 0), (.19, 0), (.19, .015), (R0 - .003, .2)], -.006, .006, GALV)
b.lathe([(R0 + .025, 0), (R0 + .025, .015), (R0 + .004, .04)], GALV, segments=48, base=(0, 0, ZB), caps=False)   # base collar
# earth strap from a boss on the pole into the foundation
eb = V((-(R0 + .012), 0, ZB + .3))
b.box(eb, (.024, .04, .04), GALV, bevel=.003)
P.hex_nut(b, eb - V((.012, 0, 0)), (-1, 0, 0), .012, "copper")
b.tube_path([eb - V((.024, 0, 0)), eb - V((.05, 0, .05)), V((-.27, .0, ZF + .04)), V((-.27, 0, ZF - .02))], .005, "copper", bend_radius=.03, segments=8)

# ---------------------------------------------------------------------------------------------- pole
b.lathe([(R0, 0), (R1, ZTOP - ZB)], GALV, segments=64, base=(0, 0, ZB), caps=False)
for z in (2.5, 4.0):                                                                     # galvanising weld seams (spiral-less tube joints)
    b.torus((0, 0, z), (0, 0, 1), pole_r(z) + .0005, .0025, GALV, segments=48, segments2=4)
b.lathe([(R1 + .006, 0), (R1 + .006, .02), (R1 * .6, .03), (0, .034)], GALV, segments=48, base=(0, 0, ZTOP))      # pole cap
# hand-hole door on the road side (+Y): curved plate with tamper-proof screws, frame
DZ0, DZ1 = .6, 1.06
rd = pole_r((DZ0 + DZ1) / 2)
b.lathe([(rd + .001, DZ0 - .015), (rd + .008, DZ0 - .015), (rd + .008, DZ1 + .015), (rd + .001, DZ1 + .015), (rd + .001, DZ0 - .015)], GALV,
        segments=12, arc=math.radians(64), start=math.radians(90 - 32), caps=True)        # door frame lip
b.lathe([(rd + .006, DZ0), (rd + .013, DZ0), (rd + .013, DZ1), (rd + .006, DZ1), (rd + .006, DZ0)], GALV, segments=12, arc=math.radians(52),
        start=math.radians(90 - 26), caps=True)                                          # door leaf
for z in (DZ0 + .05, DZ1 - .05):
    b.cylinder((0, rd + .012, z), (0, rd + .02, z), .007, SS, segments=6)                 # tamper screws
P.nameplate(b, (0, pole_r(1.5) - .002, 1.5), (0, 1, 0), w=.07, h=.1)

# ---------------------------------------------------------------------------------------------- battery box (aim point)
BZ0, BZ1 = 1.86, 2.36
by0 = pole_r(2.1)
for z in (BZ0 + .08, BZ1 - .08):                                                         # band clamps
    b.torus((0, 0, z), (0, 0, 1), pole_r(z) + .004, .005, SS, segments=40, segments2=6)
    b.box((0, by0 + .02, z), (.08, .04, .03), SS)
with b.frame(rlib.frame_matrix((0, by0 + .04, (BZ0 + BZ1) / 2), z=(0, 1, 0), x=(-1, 0, 0))):    # local z = +Y (out), y = up
    b.box((0, 0, .1), (.32, .5, .2), GREY, bevel=.012)
    b.box((0, 0, .203), (.29, .47, .006), GREY, bevel=.004)                              # door
    for y in (-.17, .17):
        P.hinge(b, (-.152, y, .2), length=.08, r=.006, axis=(0, 1, 0), mat=SS)
    b.cylinder((.12, 0, .205), (.12, 0, .215), .012, SS, segments=3)                      # triangular-key lock
    P.text_plate(b, (0, .12, .206), (0, 0, 1), .16, .06, up=(0, 1, 0), lines=2, screws=False)
    b.cylinder((-.08, -.02, .205), (-.08, -.02, .21), .008, "emissive_white", segments=12)   # charge LED
    for sx in (-1, 1):                                                                    # side vents
        for k in range(6):
            b.box((sx * .161, -.12 + k * .045, .1), (.004, .03, .12), BLK, bevel=.001)
    b.box((0, .262, .1), (.36, .03, .23), GREY, bevel=.006)                              # rain hood
    P.cable_gland(b, (0, -.25, .06), (0, -1, 0), r=.01)
gl = V((0, by0 + .1, BZ0 - .036))
b.tube_path([gl, gl - V((0, 0, .06)), V((0, pole_r(1.7) + .012, 1.72)), V((0, pole_r(1.6) - .01, 1.62))], .011, GALV, bend_radius=.05, segments=10)

# ---------------------------------------------------------------------------------------------- CCTV camera + sensor pod
CZ = 4.6
cr = pole_r(CZ)
b.torus((0, 0, CZ), (0, 0, 1), cr + .004, .006, SS, segments=40, segments2=6)
b.box((0, cr + .03, CZ), (.08, .06, .1), GREY, bevel=.006)
b.tube_path([V((0, cr + .055, CZ)), V((0, .3, CZ)), V((0, .38, CZ - .04))], .022, GREY, bend_radius=.05, segments=16)
cm = V((0, .4, CZ - .1))
b.box(cm + V((0, 0, .04)), (.06, .06, .03), GREY, bevel=.008)                            # pan/tilt joint
with b.frame(rlib.frame_matrix(cm, z=(0, math.cos(.26), -math.sin(.26)), x=(1, 0, 0))):   # local z = view direction (+Y, 15 deg down)
    P.rounded_rect_loft(b, (0, 0), [(-.12, .045, .045, .03), (.12, .045, .045, .03), (.13, .04, .04, .025)], WHITE, seg=8)    # housing (axis = z)
    b.box((0, .055, .0), (.11, .01, .3), WHITE, bevel=.004)                              # sun shield
    b.cylinder((0, 0, .13), (0, 0, .133), .03, "glass", segments=24)
    b.cylinder((0, 0, .129), (0, 0, .131), .018, BLK, segments=24)
    for k in range(6):                                                                    # IR LEDs ring
        a = 2 * math.pi * k / 6
        b.cylinder((.032 * math.cos(a), .032 * math.sin(a), .129), (.032 * math.cos(a), .032 * math.sin(a), .132), .004, BLK, segments=8)
    P.cable_gland(b, (0, 0, -.12), (0, 0, -1), r=.006)
# sensor pod (radar / PIR) under the bracket
sp = V((0, .22, CZ - .05))
b.cylinder(sp, sp - V((0, 0, .04)), .012, GREY, segments=12)
b.lathe([(.0, 0), (.045, -.005), (.05, -.03), (.04, -.06), (0, -.07)], WHITE, segments=32, base=sp - V((0, 0, .04)))
b.tube_path([cm + V((0, -.06, .02)), V((0, .3, CZ - .06)), V((0, cr + .03, CZ - .1)), V((0, cr - .01, CZ - .12))], .005, BLK, bend_radius=.03, segments=8)

# ---------------------------------------------------------------------------------------------- arms + luminaires
AZ = 5.78
ar = pole_r(AZ)
b.cylinder((0, 0, AZ - .12), (0, 0, AZ + .12), ar + .012, GALV, segments=48)              # arm bracket sleeve
for z in (AZ - .1, AZ + .1):
    b.torus((0, 0, z), (0, 0, 1), ar + .013, .004, GALV, segments=48, segments2=4)
HX0, HX1, HZ = 1.28, 1.885, 6.3
for s in (-1, 1):
    pts = [V((s * (ar + .005), 0, AZ)), V((s * .45, 0, AZ + .06)), V((s * .95, 0, HZ - .06)), V((s * (HX0 + .02), 0, HZ))]
    b.tube_path(pts, .03, GALV, bend_radius=.6, segments=28, bend_steps=24)
    b.lathe([(.042, 0), (.042, .05), (.032, .06)], GALV, segments=24, base=pts[0] + V((s * .0, 0, 0)), axis=(s, 0, 0), caps=False)   # arm root collar
    with b.frame(rlib.frame_matrix((s * (ar + .002), 0, AZ - .1), z=(0, 1, 0), x=(s, 0, 0))):
        b.prism([(0, 0), (.16, .1), (.16, .14), (0, .2)], -.004, .004, GALV)
    # luminaire: die-cast housing tilted 5 deg up at the far end, spigot entry at the inner end
    tilt = math.radians(5)
    hc = V((s * (HX0 + HX1) / 2, 0, HZ))
    M = Matrix.Translation(hc) @ Matrix.Rotation(-s * tilt, 4, "Y")
    with b.frame(M):
        L = HX1 - HX0 - .01
        b.cylinder((-s * L / 2 - s * .02, 0, 0), (-s * L / 2 + s * .07, 0, 0), .034, GALV, segments=24)     # spigot sleeve
        with b.frame(rlib.frame_matrix((0, 0, 0), z=(s, 0, 0), x=(0, 1, 0))):         # loft along X
            P.rounded_rect_loft(b, (0, 0), [(-L / 2, .1, .04, .03), (-L / 2 + .02, .12, .044, .034), (-L / 2 + .05, .13, .045, .035),
                                            (L / 2 - .08, .14, .045, .035), (L / 2 - .03, .135, .042, .033), (L / 2, .11, .035, .03)], GREY, seg=12)
        for k in range(18):                                                               # heat-sink fins on top
            x = -L / 2 + .1 + k * (L - .16) / 17
            b.box((x, 0, .05), (.005, .22, .03), GREY, bevel=.0015)
        pc_ = (-s * (L / 2 - .12), 0, .062)                                                # photocell receptacle (twist-lock)
        b.cylinder((pc_[0], 0, .045), (pc_[0], 0, .07), .042, GREY, segments=32)
        b.lathe([(.04, 0), (.04, .02), (.032, .035), (.015, .042), (0, .044)], WHITE, segments=32, base=(pc_[0], 0, .07))
        for y in (-.12, .12):                                                             # housing latch clips
            b.box((s * .05, y, -.01), (.05, .008, .03), SS, bevel=.002)
        b.box((0, 0, -.046), (L - .1, .22, .004), "glass")                                # glass under the LED module
        for i in range(12):                                                               # LED lenses (12 x 4)
            for j in range(4):
                x = -L / 2 + .09 + i * (L - .18) / 11
                y = -.075 + j * .05
                b.lathe([(.013, 0), (.012, -.003), (.009, -.006), (.005, -.0075), (0, -.008)], "emissive_white", segments=16, base=(x, y, -.04))
        b.box((0, 0, -.039), (L - .12, .2, .002), BLK)                                    # LED board

# ---------------------------------------------------------------------------------------------- solar panel (pole top)
PZ = 6.72
ptilt = math.radians(6.5)
b.cylinder((0, 0, ZTOP - .25), (0, 0, ZTOP + .38), .045, GALV, segments=32)              # pole-top spigot
b.box((0, 0, ZTOP + .4), (.16, .12, .04), GALV, bevel=.004)                               # tilt head
PM = Matrix.Translation((0, 0, PZ)) @ Matrix.Rotation(ptilt, 4, "Y")                        # panel faces +X (south) a little
with b.frame(PM):
    for y in (-.35, .35):                                                                  # support rails
        b.box((0, y, -.07), (1.5, .04, .04), GALV, bevel=.003)
    b.box((0, 0, -.1), (.12, .76, .03), GALV, bevel=.003)                                  # cross beam on the head
    PW, PD = 1.7, 1.12
    for (cx, cy, sx, sy) in ((0, PD / 2 - .02, PW, .04), (0, -PD / 2 + .02, PW, .04), (PW / 2 - .02, 0, .04, PD), (-PW / 2 + .02, 0, .04, PD)):
        b.box((cx, cy, -.018), (sx, sy, .04), ALU, bevel=.003)                             # aluminium frame
    b.box((0, 0, -.025), (PW - .06, PD - .06, .01), BLK)                                   # back sheet
    nx, ny = 12, 6
    cw, ch = (PW - .1) / nx, (PD - .1) / ny
    for i in range(nx):
        for j in range(ny):
            x = -PW / 2 + .05 + (i + .5) * cw
            y = -PD / 2 + .05 + (j + .5) * ch
            b.box((x, y, -.016), (cw - .006, ch - .006, .004), BLUE)
            for k in (-1, 1):
                b.box((x + k * cw * .25, y, -.0135), (.002, ch - .01, .0006), SS)          # busbars
    b.box((0, 0, -.012), (PW - .07, PD - .07, .003), "glass")
    b.box((-.4, 0, -.05), (.12, .08, .025), BLK, bevel=.004)                              # junction box (under)
    for x in (-.55, .55):                                                                  # module clamps on the rails
        for y in (-.35, .35):
            b.box((x, y, -.045), (.05, .05, .012), GALV, bevel=.002)
            b.cylinder((x, y, -.039), (x, y, -.03), .008, SS, segments=6)
jb = PM @ V((-.4, 0, -.065))
b.tube_path([jb, jb + V((0, 0, -.05)), V((-.05, .03, ZTOP + .3)), V((-.046, .03, ZTOP + .2))], .005, BLK, bend_radius=.04, segments=8)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-1.905, -.63, -.05), (1.905, .63, 6.9))
LAND = V((-3.24, 3.978, 0)); AIM = V((-.078, .095, 2.038))
P.finish(ASSET, b, {
    "semantic": "lighting_mast", "name": "Roadside lighting mast MAST-S3", "scenario": "police", "catalogue_id": "MAST-S3",
    "placement": {"upgrade_in_place": "MAST-S3", "offset": [0, 0, 0], "yaw_deg": 90,
                  "frame": "original SolarMast mesh frame (object yaw 90 in the scene): Blender +X = local +x (arms), +Y = local +z"},
    "orientation": "arms and luminaires along X (scene north-south); hand-hole door, ID plate, battery box, camera and sensor pod face +Y "
                   "= scene EAST (carriageway, robot side); solar panel tilted towards +X (scene south)",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-1.905, -.63, 0], [1.905, .63, 6.9]],
    "robot_band_rule": "stricter than the original rectangle: 0.3-1.8 m within +-0.45 m of the pole (original base plinth)"},
    box=(3.81, 1.26, 6.9), diag=(4.5, 8.99), tris=(40000, 120000), envelope=ENV, footprint=(-.45, -.45, .45, .45),
    colliders=[("pole", (0, 0, 3.1), (.2, .2, 6.2)), ("foundation", (0, 0, .03), (.84, .84, .16))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((5.5, 7.0, 4.5)), V((0, 0, 3.6)), 40),
           ("close_battery", V((-.7, 1.4, 2.1)), V((0, .15, 2.1)), 40),
           ("close_base", V((.8, 1.1, .7)), V((0, 0, .3)), 40),
           ("close_top", V((2.6, 2.6, 7.4)), V((0, 0, 6.4)), 40),
           ("from_below", V((1.6, 1.8, 2.0)), V((1.3, 0, 6.2)), 40)])
