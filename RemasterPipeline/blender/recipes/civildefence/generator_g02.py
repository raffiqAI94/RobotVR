"""cd.generator_g02 - "Standby generator G-02": canopied diesel standby generating set on a sub-base fuel tank and a
concrete plinth (fictional, no maker marks).

Upgrade-in-place visual for catalogue object GEN-G02 (original mesh Portable_Industrial_Generator, scene pos
(15.0, 0.23, 4.0), yaw 0). Built in the ORIGINAL mesh's local frame: integrator offset (0, 0, 0), yaw 0.
  Blender +X = scene +x (east), +Y = scene +z (north), +Z up; pivot = original pivot (z 0 = yard slab).
HARD LIMITS (catalogue contract): stays inside the original bounds x -1.625..1.625, y -0.95..1.005 and 2.28 m total
height (original diagonal 4.42; the 4.5 m bounds class must not change). No exhaust stack above 2.28 m.
Facts kept: engine / radiator louvre end at the WEST (-X); the fire FX attaches at local (-1.13, 0.08, 1.11) (inside the
radiator end); the robot lands west (local (-4.00, -0.41)) and aims at the west end (-1.53, 0.08, 0.91), where the
battery access hatch and the AMBER exercise lamp are (matches GenLamp AMBER); a roof beacon repeats the amber lamp.
Sign position S-C18 (east end) carries a blank sign board + warning triangle.

Contents: chamfered concrete plinth; skid (C-channels with forklift pockets, anchor brackets + anchor bolts); double-
wall sub-base fuel tank (stiffening ribs, corner lifting lugs, lockable filler, level gauge, leak-detection port, vent
pipe with breather, drain valve); weatherproof canopy (4 hinged side doors with inlet louvres, gaskets, lockable
handles, radiator discharge louvre and battery hatch at the west end, inlet louvre at the east end, control panel
viewing window with controller and emergency stop, roof with stiffening ribs, lifting lugs, exhaust outlet with roof
boot and hinged rain cap, amber beacon); cable gland box with armoured cables into plinth ducts; earth boss, copper
strap and earth rod.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "cd.generator_g02"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
PAINT, GREY, GALV, SS, BLK, YEL, RED = ("painted_steel", "painted_steel_grey", "galvanized_steel", "brushed_steel",
                                         "black_plastic", "painted_steel_yellow", "painted_steel_red")
C = .0275                                  # footprint centre (y) of the original bounds

# ---------------------------------------------------------------------------------------------- plinth + skid
ZP = .12
b.box((0, C, (ZP - .03) / 2), (3.23, 1.94, ZP + .03), "concrete", bevel=.025)
ZS = .2                                    # skid top / tank bottom
TY = .76                                   # tank half width
for s in (-1, 1):                          # skid C-channels (3 segments, gaps for the forklift pockets)
    yw = C + s * TY
    for x0, x1 in ((-1.52, -.71), (-.49, .49), (.71, 1.52)):
        a, c_ = (V((x0, yw, (ZP + ZS) / 2)), V((x1, yw, (ZP + ZS) / 2))) if s > 0 else (V((x1, yw, (ZP + ZS) / 2)), V((x0, yw, (ZP + ZS) / 2)))
        b.channel(a, c_, ZS - ZP, .075, .007, GREY)
    for x in (-1.52, 1.52):
        b.box((x, yw - s * .0375, (ZP + ZS) / 2), (.008, .075, ZS - ZP), GREY)                    # end plates
for x in (-.6, .6):                        # forklift pockets: open rectangular tubes through the skid
    for (dy, dz, sy, sz) in ((0, .0365, 2 * TY + .01, .007), (0, -.0365, 2 * TY + .01, .007)):
        b.box((x, C + dy, (ZP + ZS) / 2 + dz), (.22, sy, sz), GREY)
    for dx in (-.1065, .1065):
        b.box((x + dx, C, (ZP + ZS) / 2), (.007, 2 * TY + .01, ZS - ZP), GREY)
for s in (-1, 1):                          # anchor brackets on the bottom flanges
    for x in (-1.38, -.25, .25, 1.38):
        y = C + s * (TY + .045)
        b.box((x, y, ZP + .006), (.12, .09, .012), GREY, bevel=.002)
        with b.frame(rlib.frame_matrix((x, C + s * TY, ZP + .012), z=(s, 0, 0), x=(0, s, 0))):
            b.prism([(0, 0), (.08, 0), (0, .07)], -.005, .005, GREY)                               # gusset
        P.anchor_bolt(b, (x, y + s * .01, ZP + .012), .016)

# ---------------------------------------------------------------------------------------------- sub-base fuel tank
ZT = .49
b.box((0, C, (ZS + ZT) / 2), (3.0, 2 * TY, ZT - ZS), GREY, bevel=.01)
for s in (-1, 1):                          # vertical stiffening ribs on the long sides
    for k in range(9):
        x = -1.32 + k * .33
        b.box((x, C + s * (TY + .006), (ZS + ZT) / 2), (.04, .012, ZT - ZS - .03), GREY, bevel=.003)
for sx in (-1, 1):                         # end stiffeners + corner lifting lugs
    b.box((sx * 1.506, C, (ZS + ZT) / 2), (.012, 2 * TY - .2, .05), GREY, bevel=.003)
    for sy in (-1, 1):
        lp = V((sx * 1.53, C + sy * (TY - .1), .41))
        with b.frame(rlib.frame_matrix(lp, z=(0, -sx, 0), x=(sx, 0, 0))):
            b.prism([(-.04, -.06), (.035, -.06), (.035, .02), (.0, .05), (-.04, .05)], -.008, .008, GREY)
        b.torus(lp + V((sx * .0, 0, 0)), (0, 1, 0), .02, .004, GREY, segments=16, segments2=4)
# fuel filler (south ledge, west), level gauge, leak detection port
FX_, FY = -1.05, C - TY + .05
b.cylinder((FX_, FY, ZT - .01), (FX_, FY, ZT + .06), .04, GALV, segments=24)
b.cylinder((FX_, FY, ZT + .06), (FX_, FY, ZT + .072), .056, GALV, segments=24)
b.lathe([(.058, 0), (.058, .022), (.05, .03), (0, .032)], BLK, segments=24, base=(FX_, FY, ZT + .072))       # lockable cap
b.box((FX_ - .06, FY, ZT + .085), (.02, .03, .02), GALV, bevel=.003)                                       # hinge block
b.box((FX_ + .065, FY, ZT + .08), (.02, .012, .03), GALV)                                                  # hasp
b.torus((FX_ + .082, FY, ZT + .07), (0, 1, 0), .012, .0025, GALV, segments=12, segments2=4)
b.box((FX_ + .082, FY, ZT + .05), (.03, .015, .025), "copper", bevel=.004)                                 # padlock
GX_ = -.8
b.cylinder((GX_, FY, ZT - .005), (GX_, FY, ZT + .03), .035, GALV, segments=24)
b.cylinder((GX_, FY, ZT + .03), (GX_, FY, ZT + .036), .042, SS, segments=32)
b.cylinder((GX_, FY, ZT + .036), (GX_, FY, ZT + .037), .036, "emissive_white", segments=32)
b.cylinder((GX_, FY, ZT + .037), (GX_, FY, ZT + .039), .037, "glass", segments=32)
with b.frame(rlib.frame_matrix((GX_, FY, ZT + .0375), z=(0, 0, 1), x=(math.cos(2.2), math.sin(2.2), 0))):
    b.box((.012, 0, 0), (.026, .003, .001), BLK)
for k in range(5):
    a = math.radians(-60 + 30 * k)
    with b.frame(rlib.frame_matrix((GX_ + .029 * math.sin(a), FY + .029 * math.cos(a), ZT + .0372), z=(0, 0, 1), x=(math.sin(a), math.cos(a), 0))):
        b.box((0, 0, 0), (.007, .0018, .0006), BLK)
for x in (.95,):
    b.cylinder((x, FY, ZT - .005), (x, FY, ZT + .03), .022, GALV, segments=6)
    b.cylinder((x, FY, ZT + .03), (x, FY, ZT + .045), .018, RED, segments=16)
# vent pipe with breather (north-west corner, up the canopy corner)
VPX, VPY = -1.44, C + TY - .045
b.tube_path([(VPX, VPY, ZT - .01), (VPX, VPY, ZT + .05), (VPX, C + .66 + .03, ZT + .1), (VPX, C + .66 + .03, 1.05)], .016, GALV, bend_radius=.04, segments=12)
b.lathe([(.016, 0), (.02, .01), (.045, .02), (.045, .028), (.03, .04), (0, .045)], GALV, segments=20, base=(VPX, C + .66 + .03, 1.05))
for z in (.7, .95):
    b.box((VPX, C + .66 + .012, z), (.04, .036, .014), GALV)
    b.torus((VPX, C + .66 + .03, z), (0, 0, 1), .018, .003, GALV, segments=12, segments2=4)
# drain valve + plug at the east end
b.cylinder((1.5, C - .45, .24), (1.56, C - .45, .24), .014, GALV, segments=6)
b.box((1.565, C - .45, .24), (.03, .03, .03), "brushed_steel", bevel=.004)
b.box((1.565, C - .45, .258), (.008, .05, .006), RED)
b.cylinder((1.58, C - .45, .24), (1.6, C - .45, .24), .012, GALV, segments=6)

# ---------------------------------------------------------------------------------------------- canopy
CX, CY = 1.48, .66                         # canopy half length / half width
Z0, Z1 = .52, 1.98
YS, YN, XW, XE = C - CY, C + CY, -CX, CX
b.box((0, C, ZT + .015), (2 * CX + .03, 2 * CY + .03, .03), GREY, bevel=.004)              # canopy base frame
b.box((0, C, (Z0 + Z1) / 2), (2 * CX, 2 * CY, Z1 - Z0), PAINT, bevel=.012)
b.box((0, C, Z1 + .015), (2 * CX + .04, 2 * CY + .04, .03), PAINT, bevel=.006)              # roof
for k in range(6):                                                                          # roof stiffening ribs
    x = -1.25 + k * .5
    b.box((x, C, Z1 + .036), (.05, 2 * CY - .06, .012), PAINT, bevel=.004)
b.box((0, C, Z1 + .036), (2 * CX - .1, .05, .012), PAINT, bevel=.004)
for s in (-1, 1):                          # drip edges
    b.box((0, C + s * (CY + .022), Z1 - .002), (2 * CX + .04, .006, .03), PAINT)
for sx in (-1, 1):
    b.box((sx * (CX + .022), C, Z1 - .002), (.006, 2 * CY + .04, .03), PAINT)
for sx in (-1, 1):                         # corner posts with screw rows
    for sy in (-1, 1):
        b.box((sx * (CX - .015), C + sy * (CY - .015), (Z0 + Z1) / 2), (.04, .04, Z1 - Z0 - .01), PAINT, bevel=.008)


def screw_row(p0, p1, n, normal, r=.0045):
    p0, p1, nv = V(p0), V(p1), V(normal).normalized()
    for k in range(n):
        q = p0.lerp(p1, k / max(1, n - 1))
        b.cylinder(q - nv * .001, q + nv * .003, r, SS, segments=8)


for sx in (-1, 1):
    for sy in (-1, 1):
        x, y = sx * (CX + .001), C + sy * (CY - .028)
        screw_row((x, y, Z0 + .08), (x, y, Z1 - .08), 9, (sx, 0, 0))
        x, y = sx * (CX - .028), C + sy * (CY + .001)
        screw_row((x, y, Z0 + .08), (x, y, Z1 - .08), 9, (0, sy, 0))
for s in (-1, 1):
    screw_row((-CX + .1, C + s * (CY + .021), Z1 + .015), (CX - .1, C + s * (CY + .021), Z1 + .015), 15, (0, s, 0))
    screw_row((s * (CX + .021), C - CY + .1, Z1 + .015), (s * (CX + .021), C + CY - .1, Z1 + .015), 7, (s, 0, 0))


def door(fr, w, h, hinge_side=-1, lv_h=.38, lv_y=None):
    """Hinged canopy door in a wall frame (local x along the wall, y up, z out of the wall); origin = door centre."""
    with b.frame(fr):
        b.box((0, 0, .002), (w + .016, h + .016, .004), BLK)                                  # gasket / shadow gap
        b.box((0, 0, .008), (w, h, .012), PAINT, bevel=.004)                                  # leaf
        for y in (h / 2 - .06, -h / 2 + .06):                                                 # pressed stiffening swages
            b.box((0, y, .0145), (w - .12, .02, .003), PAINT, bevel=.001)
        hx = hinge_side * (w / 2 + .007)
        for y in (-h / 2 + .14, 0, h / 2 - .14):
            P.hinge(b, (hx, y, .012), length=.1, r=.009, axis=(0, 1, 0), mat=SS)
            b.box((hx - hinge_side * .03, y, .0155), (.05, .085, .003), SS)                  # hinge leaf on the door
        lx = -hinge_side * (w / 2 - .07)
        b.box((lx, .06, .016), (.05, .16, .008), BLK, bevel=.003)                             # recessed handle housing
        b.box((lx, .09, .024), (.024, .08, .012), BLK, bevel=.004)                            # lever
        b.cylinder((lx, -.005, .02), (lx, -.005, .026), .009, SS, segments=16)               # lock barrel
        b.box((lx, -.005, .0265), (.002, .01, .001), BLK)
        if lv_h:
            ly = lv_y if lv_y is not None else -h / 2 + .1 + lv_h / 2
            P.louvre(b, (0, ly, .014), (0, 0, 1), w - .2, lv_h, up=(0, 1, 0), mat=PAINT, pitch=.04, depth=.03, frame=.025, blade_bevel=.0012)


for s_ in (-1, 1):                                                                          # panel seam cover strips
    y_ = C + s_ * (CY + .003)
    for x_ in (-.33, .77):
        b.box((x_, y_, (Z0 + Z1) / 2), (.05, .006, Z1 - Z0 - .02), PAINT, bevel=.002)
        screw_row((x_, y_ + s_ * .003, Z0 + .1), (x_, y_ + s_ * .003, Z1 - .1), 10, (0, s_, 0))
for s_ in (-1, 1):                                                                          # tank top-edge weld beads
    b.cylinder((-1.49, C + s_ * (TY - .004), ZT - .004), (1.49, C + s_ * (TY - .004), ZT - .004), .004, GREY, segments=8)
for sx_ in (-1, 1):
    b.cylinder((sx_ * 1.496, C - TY + .01, ZT - .004), (sx_ * 1.496, C + TY - .01, ZT - .004), .004, GREY, segments=8)
P.nameplate(b, (.77, YS - .006, 1.66), (0, -1, 0), w=.12, h=.07)
lsb = V((.4, C + TY - .05, ZT))                                                             # fuel level switch box (north ledge)
b.box(lsb + V((0, 0, .05)), (.12, .07, .1), GREY, bevel=.005)
b.box(lsb + V((0, -.036, .05)), (.1, .002, .08), GREY)
P.cable_gland(b, lsb + V((.04, 0, .1)), (0, 0, 1), r=.007)
b.tube_path([lsb + V((.04, 0, .135)), lsb + V((.04, 0, .2)), lsb + V((.04, -.022, .25)), V((lsb.x + .04, YN + .012, .7)),
             V((lsb.x + .04, YN + .012, Z1 - .15)), V((lsb.x + .04, YN - .03, Z1 - .15))], .007, BLK, bend_radius=.04, segments=8)
for z_ in (.9, 1.3, 1.7):
    b.box((lsb.x + .04, YN + .006, z_), (.025, .012, .012), BLK)
ZD = (Z0 + .08 + Z1 - .1) / 2
HD = Z1 - .1 - (Z0 + .08)
for xc in (-.88, .22):                                                                      # south doors
    door(P.wall_frame((xc, YS, ZD), (0, -1, 0)), .98, HD, hinge_side=-1)
for xc in (-.88, .22):                                                                      # north doors (local x = -X)
    door(P.wall_frame((xc, YN, ZD), (0, 1, 0)), .98, HD, hinge_side=1)

# control panel viewing window (south, east end), controller, emergency stop
with b.frame(P.wall_frame((1.1, YS, 1.42), (0, -1, 0))):
    b.box((0, 0, .002), (.47, .47, .004), BLK)
    b.box((0, 0, .008), (.44, .44, .012), PAINT, bevel=.004)
    b.box((0, .02, .0145), (.34, .3, .004), BLK, bevel=.002)                                    # window frame
    b.box((0, .02, .017), (.31, .27, .002), "glass")
    b.box((0, .02, .0025), (.3, .26, .001), GREY)                                                 # controller fascia behind glass
    b.box((0, .07, .0035), (.13, .07, .001), "emissive_white")                                   # controller LCD
    for k in range(5):
        b.cylinder((-.08 + k * .04, -.03, .003), (-.08 + k * .04, -.03, .0045), .009, BLK, segments=12)
    for k, m_ in enumerate(("emissive_white", YEL, RED)):
        b.cylinder((-.11 + k * .025, -.08, .003), (-.11 + k * .025, -.08, .0045), .006, m_, segments=10)
    for y in (-.15, .15):
        P.hinge(b, (-.227, y, .012), length=.07, r=.007, axis=(0, 1, 0), mat=SS)
    b.cylinder((.19, -.17, .014), (.19, -.17, .022), .01, SS, segments=16)
    P.text_plate(b, (0, -.19, .014), (0, 0, 1), .16, .035, up=(0, 1, 0), lines=1, screws=False)
with b.frame(P.wall_frame((1.1, YS, 1.07), (0, -1, 0))):                                     # emergency stop
    b.box((0, 0, .003), (.1, .1, .006), YEL, bevel=.002)
    b.cylinder((0, 0, .006), (0, 0, .03), .02, BLK, segments=20)
    b.cylinder((0, 0, .03), (0, 0, .034), .025, BLK, segments=20)
    b.lathe([(.032, 0), (.032, .008), (.026, .016), (0, .019)], RED, segments=28, base=(0, 0, .034))

# west end: radiator discharge louvre, battery hatch (aim point), amber exercise lamp
P.louvre(b, (XW, C, 1.46), (-1, 0, 0), 1.12, .8, mat=PAINT, pitch=.045, depth=.04, frame=.035, blade_bevel=.0012)
with b.frame(P.wall_frame((XW, C - .1, .79), (-1, 0, 0))):                                   # local x = -Y
    b.box((0, 0, .002), (.66, .38, .004), BLK)
    b.box((0, 0, .008), (.63, .35, .012), PAINT, bevel=.004)
    for k in range(6):                                                                        # vent slots
        b.box((-.18 + k * .072, .06, .0148), (.045, .11, .002), BLK, bevel=.0008)
    for x in (-.25, .25):                                                                     # quarter-turn latches
        b.cylinder((x, -.08, .014), (x, -.08, .02), .016, BLK, segments=16)
        b.box((x, -.08, .022), (.03, .008, .006), BLK, bevel=.002)
    for x in (-.2, .2):
        P.hinge(b, (x, -.182, .01), length=.12, r=.007, axis=(1, 0, 0), mat=SS)
    P.text_plate(b, (0, -.04, .014), (0, 0, 1), .14, .04, up=(0, 1, 0), lines=1)
    # battery-charger status / AMBER exercise lamp beside the hatch
    b.box((-.45, .09, .014), (.13, .22, .028), BLK, bevel=.005)
    b.cylinder((-.45, .13, .028), (-.45, .13, .036), .042, BLK, segments=32)
    b.lathe([(.036, 0), (.036, .012), (.03, .026), (.016, .033), (0, .035)], YEL, segments=32, base=(-.45, .13, .036))   # AMBER lamp
    b.cylinder((-.45, .035, .028), (-.45, .035, .034), .014, "emissive_white", segments=16)                            # charger OK
    P.text_plate(b, (-.45, .0, .028), (0, 0, 1), .1, .028, up=(0, 1, 0), lines=1, screws=False)   # lamp legend plate (blank)
# roof beacon (amber) at the south-west corner
BX, BYc = -1.28, C - .5
b.cylinder((BX, BYc, Z1 + .03), (BX, BYc, Z1 + .07), .05, BLK, segments=32)
b.lathe([(.046, 0), (.046, .1), (.04, .118), (0, .125)], YEL, segments=32, base=(BX, BYc, Z1 + .07))
b.cylinder((BX, BYc, Z1 + .075), (BX, BYc, Z1 + .15), .012, "emissive_white", segments=12)
for k in range(3):
    a = 2 * math.pi * k / 3
    b.cylinder((BX + .055 * math.cos(a), BYc + .055 * math.sin(a), Z1 + .03), (BX + .055 * math.cos(a), BYc + .055 * math.sin(a), Z1 + .042), .006, SS, segments=6)
b.cylinder((BX, BYc, Z1 + .03), (BX, BYc, Z1 + .036), .062, BLK, segments=32)

# east end: inlet louvre, sign board (S-C18) with warning triangle
P.louvre(b, (XE, C, 1.42), (1, 0, 0), 1.0, .66, mat=PAINT, pitch=.045, depth=.035, frame=.035, blade_bevel=.0012)
P.text_plate(b, (XE, C + .08, .82), (1, 0, 0), .6, .3, lines=3, border_mat=RED)
P.warning_sign(b, (XE + .004, C - .32, .82), (1, 0, 0), size=.18, kind="electric")

# roof: exhaust outlet with roof boot, flange and hinged rain cap; lifting lugs
EX, EY = -.55, C + .22
ZR = Z1 + .03
b.lathe([(.13, 0), (.13, .006), (.075, .03), (.07, .034)], SS, segments=40, base=(EX, EY, ZR), caps=False)
b.cylinder((EX, EY, ZR), (EX, EY, ZR + .16), .0635, SS, segments=40, caps=False)
b.cylinder((EX, EY, ZR + .16), (EX, EY, ZR + .157), .0625, BLK, segments=40)                       # dark bore
b.torus((EX, EY, ZR + .12), (0, 0, 1), .066, .006, SS, segments=40, segments2=6)                  # clamp band
b.box((EX, EY + .074, ZR + .12), (.03, .02, .02), SS, bevel=.003)
TILT = math.radians(12)
hp = V((EX, EY - .07, ZR + .165))                                                                  # hinge pin (south side)
b.cylinder(hp - V((.02, 0, 0)), hp + V((.02, 0, 0)), .006, SS, segments=10)
b.box(hp + V((0, .004, -.012)), (.03, .012, .03), SS)
with b.frame(rlib.frame_matrix(hp, z=(0, -math.sin(TILT), math.cos(TILT)), x=(1, 0, 0))):
    b.lathe([(.078, 0), (.078, .004), (.07, .01), (0, .012)], SS, segments=40, base=(0, .07, -.002))
    b.box((0, -.012, .0), (.03, .03, .008), SS)
    b.box((0, -.04, -.01), (.012, .05, .012), SS)                                                     # counterweight arm
    b.box((0, -.065, -.02), (.03, .02, .03), SS, bevel=.004)
for sx in (-1, 1):
    for sy in (-1, 1):
        lp = V((sx * 1.3, C + sy * .5, ZR))
        b.box(lp + V((0, 0, .004)), (.1, .06, .008), GALV)
        with b.frame(rlib.frame_matrix(lp + V((0, 0, .008)), z=(0, -1, 0), x=(1, 0, 0))):
            b.prism([(-.04, 0), (.04, 0), (.025, .05), (-.025, .05)], -.006, .006, GALV)
        b.torus(lp + V((0, 0, .04)), (0, 1, 0), .014, .0035, GALV, segments=14, segments2=4)

# ---------------------------------------------------------------------------------------------- output cables, earthing
with b.frame(P.wall_frame((1.1, YS, .76), (0, -1, 0))):                                      # cable gland box
    b.box((0, 0, .07), (.36, .24, .14), GREY, bevel=.006)
    b.box((0, 0, .1435), (.33, .21, .007), GREY, bevel=.003)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cylinder((sx * .15, sy * .09, .147), (sx * .15, sy * .09, .151), .006, SS, segments=8)
    P.text_plate(b, (0, .05, .147), (0, 0, 1), .12, .04, up=(0, 1, 0), lines=1, screws=False)
    P.warning_sign(b, (.1, -.03, .147), (0, 0, 1), size=.06, up=(0, 1, 0), kind="electric")
GY = YS - .07
for k, x in enumerate((1.0, 1.08, 1.16, 1.24)):
    gl = V((x, GY, .64))
    P.cable_gland(b, gl, (0, 0, -1), r=.013 if k < 3 else .009)
    r_ = .014 if k < 3 else .009
    p_ = gl - V((0, 0, .036))
    b.tube_path([p_, p_ - V((0, 0, .06)), V((x, GY - .1, .52)), V((x, GY - .1, ZP + .07)), V((x, GY - .1, ZP - .02))],
                r_, BLK if k < 3 else "copper", bend_radius=.06, segments=12)
b.box((1.12, GY - .1, ZP + .012), (.34, .08, .024), GALV, bevel=.003)                       # duct entry plate
for x in (1.0, 1.08, 1.16, 1.24):
    b.cylinder((x, GY - .1, ZP + .024), (x, GY - .1, ZP + .045), .022, BLK, segments=16)     # duct sleeves
for x in (.97, 1.27):
    b.cylinder((x, GY - .1, ZP + .024), (x, GY - .1, ZP + .03), .006, SS, segments=8)
# earth boss on the skid (SE), copper strap, earth rod with clamp
eb = V((1.42, C - TY - .01, .16))
b.box(eb, (.05, .02, .04), GALV, bevel=.003)
P.hex_nut(b, eb - V((0, .01, 0)), (0, -1, 0), .012, "copper")
er = V((1.5, C - TY - .13, ZP))
b.cylinder(er - V((0, 0, .03)), er + V((0, 0, .06)), .009, "copper", segments=12)
b.box(er + V((0, 0, .04)), (.03, .03, .025), "copper", bevel=.004)
b.tube_path([eb - V((0, .02, 0)), eb - V((0, .05, .02)), V((er.x - .02, er.y + .05, ZP + .02)), er + V((0, 0, .04))], .005, "copper",
            bend_radius=.03, segments=8)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-1.625, -.95, -.05), (1.625, 1.005, 2.28))
LAND = V((-4.004, -.407, 0)); AIM = V((-1.53, .082, .913))
P.finish(ASSET, b, {
    "semantic": "standby_generator", "name": "Standby generator G-02", "scenario": "civildefence", "catalogue_id": "GEN-G02",
    "placement": {"upgrade_in_place": "GEN-G02", "offset": [0, 0, 0], "yaw_deg": 0,
                  "frame": "original Portable_Industrial_Generator mesh frame: Blender +X = scene +x (east), +Y = scene +z (north)"},
    "orientation": "radiator/engine end with discharge louvre, battery hatch and AMBER exercise lamp WEST (-X, robot side); "
                   "control window, emergency stop and cable gland box SOUTH (-Y, towards GenLamp / Station 3); "
                   "sign board S-C18 and inlet louvre EAST (+X); vent pipe NW; roof beacon SW corner; exhaust on the roof",
    "fire_fx_local_m": [-1.13, .08, 1.11], "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-1.625, -.95, .0035], [1.625, 1.005, 2.28]],
    "notes": "Diagonal must stay < 4.5 m (catalogue bounds class); the recipe box limit is the original 3.25 x 1.955 x 2.28."},
    box=(3.25, 1.955, 2.28), diag=(0.0, 4.43), tris=(40000, 120000), envelope=ENV, footprint=(-1.625, -.95, 1.625, 1.005),
    colliders=[("body", (0, C, 1.0), (3.0, 1.52, 2.0))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((-3.6, -3.6, 2.6)), V((0, C, 1.0)), 35),
           ("close_west", V((-2.6, -.9, 1.2)), V((-1.48, C, 1.05)), 40),
           ("close_control", V((1.5, -1.9, 1.3)), V((1.1, YS, 1.1)), 40),
           ("close_roof", V((-1.6, -1.0, 2.9)), V((-.6, C, 2.05)), 40),
           ("close_base", V((1.9, -1.6, .7)), V((1.2, YS, .35)), 40),
           ("east_end", V((3.6, 1.2, 1.6)), V((1.48, C, 1.1)), 35)])
