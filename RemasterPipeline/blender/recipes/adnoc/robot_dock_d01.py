"""adnoc.robot_dock_d01 - "Rover charging dock" (fictional).

Low charging cradle for a ~1.2 m wheeled inspection rover that reverses into the bay along -X:
  * base frame: two galvanized RHS sills on the ground (anchor bolts) tied by flush 8 mm flat bars the rover drives
    over, connected to a concrete plinth under the charger;
  * guide rails (DN40 tube at 0.2 m on flat-bar posts) with a flared lead-in at the +X entry and rubber rub strips;
  * charging contact arm at the -X end: bracket, guide rod with visible coil spring, insulated contact head with two
    copper contact pads (top at 0.2 m), rubber end buffers, flexible cable back into the cabinet;
  * compact stainless charger cabinet on a galvanized stand: door with hinges and handle, three indicator lamps,
    display window, docking fiducial marker plate, louvred side vents, rain hood, gland plate with conduits;
  * two yellow DN80 bollards with reflective bands protecting the cabinet corners.
Robot bay: x in [BAY_X0, BAY_X1] (written to the manifest after recentring); in that range nothing is higher than
0.25 m inside the centre strip |y| < 0.45 m. Blender axes: +X = bay entry, cabinet at -X. Pivot: footprint centre.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
import bmesh
from mathutils import Vector, Euler

ASSET = "adnoc.robot_dock_d01"
rlib.reset()
b = rlib.Builder(ASSET)
rnd = rlib.rng(ASSET)
GALV, SS, BLK, YEL = "galvanized_steel", "brushed_steel", "black_plastic", "painted_steel_yellow"

# ---------------------------------------------------------------------------------------------- charger plinth + stand
PX0, PX1 = -1.04, -.72          # concrete plinth (x)
ZP = .08
P.pedestal(b, (PX0 + PX1) / 2, 0, PX1 - PX0, .66, ZP, chamfer=.015)
CX0, CX1 = -1.02, -.75          # cabinet body (x); door on the +X face
CW = .52
ZS = ZP + .08                   # stand top / cabinet bottom
for x in (CX0 + .03, CX1 - .03):
    b.channel((x, -CW / 2 - .02, ZP + .04), (x, CW / 2 + .02, ZP + .04), .08, .04, .005, GALV)
    for y in (-CW / 2 + .02, CW / 2 - .02):
        b.box((x + (.03 if x < -.9 else -.03), y, ZP + .004), (.06, .06, .008), GALV)
        P.anchor_bolt(b, (x + (.035 if x < -.9 else -.035), y, ZP + .008), .012)
# cabinet body
ZC1 = ZS + .6
b.box(((CX0 + CX1) / 2, 0, (ZS + ZC1) / 2), (CX1 - CX0, CW, ZC1 - ZS), SS, bevel=.01)
# door (+X face) with gap groove, three hinges (-Y edge), quarter-turn handle (+Y edge)
DX = CX1
b.box((DX + .006, 0, (ZS + ZC1) / 2), (.012, CW - .04, ZC1 - ZS - .04), SS, bevel=.004)
for z in (ZS + .1, (ZS + ZC1) / 2, ZC1 - .1):                                         # 3-knuckle hinges
    hy = -CW / 2 + .004
    for k, (z0, z1) in enumerate(((z - .032, z - .012), (z - .01, z + .01), (z + .012, z + .032))):
        b.cylinder((DX + .006, hy, z0), (DX + .006, hy, z1), .0075, SS, segments=12)
    for dz in (-.034, .034):
        b.cylinder((DX + .006, hy, z + dz), (DX + .006, hy, z + dz + (.004 if dz > 0 else -.004)), .005, SS, segments=10)
    b.box((DX + .0125, hy + .018, z), (.002, .03, .062), SS, bevel=.0008)                  # door leaf
    b.box((DX - .014, -CW / 2 - .001, z), (.028, .002, .062), SS, bevel=.0008)             # body leaf
    for dz in (-.02, .02):
        b.cylinder((DX + .0135, hy + .024, z + dz), (DX + .0155, hy + .024, z + dz), .003, SS, segments=8)
        b.cylinder((DX - .02, -CW / 2 - .002, z + dz), (DX - .02, -CW / 2 - .004, z + dz), .003, SS, segments=8)
GH, GW = ZC1 - ZS - .04, CW - .04
for (cy, cz, sy, sz) in ((0, ZS + .017, GW + .006, .006), (0, ZC1 - .017, GW + .006, .006),
                         (-GW / 2 - .0, (ZS + ZC1) / 2, .006, GH + .006), (GW / 2, (ZS + ZC1) / 2, .006, GH + .006)):
    b.box((DX + .0015, cy, cz), (.003, sy, sz), "rubber")                                  # door gasket
# padlock hasp below the handle
HZ = (ZS + ZC1) / 2 - .12
b.box((DX + .016, CW / 2 - .06, HZ), (.008, .03, .02), SS, bevel=.002)
b.torus((DX + .024, CW / 2 - .06, HZ - .012), (0, 1, 0), .009, .0022, SS, segments=14, segments2=6, arc=math.pi, start=math.pi, xdir=(0, 0, 1))
b.box((DX + .024, CW / 2 - .06, HZ - .032), (.014, .032, .03), "copper", bevel=.004)
b.cylinder((DX + .024, CW / 2 - .06 + .0, HZ - .04), (DX + .032, CW / 2 - .06, HZ - .04), .004, BLK, segments=8)
b.cylinder((DX + .012, CW / 2 - .06, (ZS + ZC1) / 2), (DX + .024, CW / 2 - .06, (ZS + ZC1) / 2), .02, BLK, segments=16)
b.box((DX + .03, CW / 2 - .06, (ZS + ZC1) / 2), (.012, .016, .07), BLK, bevel=.003)
b.cylinder((DX + .012, CW / 2 - .06, (ZS + ZC1) / 2 - .07), (DX + .02, CW / 2 - .06, (ZS + ZC1) / 2 - .07), .008, SS, segments=10)
# indicator lamps (power / charging / fault) + display window + nameplate
for i, y in enumerate((-.09, 0, .09)):
    z = ZC1 - .08
    b.cylinder((DX + .012, y, z), (DX + .024, y, z), .018, BLK, segments=16)
    b.lathe([(.012, 0), (.012, .004), (.008, .009), (0, .011)], "emissive_white", segments=14, base=(DX + .024, y, z), axis=(1, 0, 0))
b.box((DX + .014, 0, ZC1 - .17), (.004, .16, .08), BLK, bevel=.002)
b.box((DX + .016, 0, ZC1 - .17), (.002, .12, .055), "glass")
P.nameplate(b, (DX + .012, -.1, ZS + .1), (1, 0, 0), w=.12, h=.05)
# docking fiducial marker (6x6 module tag with black border) for the rover's rear camera
MZ, MS = ZS + .27, .18
b.box((DX + .013, .05, MZ), (.002, MS + .02, MS + .02), "painted_steel")
cell = MS / 8
pattern = [[1] * 8] + [[1] + [rnd.random() < .5 for _ in range(6)] + [1] for _ in range(6)] + [[1] * 8]
for r_ in range(8):
    for c_ in range(8):
        if pattern[r_][c_]:
            b.box((DX + .0145, .05 - MS / 2 + cell * (c_ + .5), MZ + MS / 2 - cell * (r_ + .5)), (.001, cell, cell), BLK)
# louvred vents on both sides
for s in (-1, 1):
    yv = s * CW / 2
    b.box(((CX0 + CX1) / 2, yv + s * .003, ZS + .3), (.18, .006, .22), SS, bevel=.002)
    for k in range(7):
        b.box(((CX0 + CX1) / 2, yv + s * .009, ZS + .21 + k * .03), (.16, .004, .028), SS, rot=Euler((s * .7, 0, 0)))
    xc = (CX0 + CX1) / 2
    for (fx, fz, sx_, sz_) in ((xc, ZS + .186, .19, .012), (xc, ZS + .414, .19, .012), (xc - .089, ZS + .3, .012, .24), (xc + .089, ZS + .3, .012, .24)):
        b.box((fx, yv + s * .009, fz), (sx_, .012, sz_), SS, bevel=.002)
    for fx in (xc - .089, xc + .089):
        for fz in (ZS + .186, ZS + .414):
            b.cylinder((fx, yv + s * .015, fz), (fx, yv + s * .018, fz), .004, SS, segments=10)
# rain hood sloping to the back
b.box(((CX0 + CX1) / 2 - .005, 0, ZC1 + .03), (CX1 - CX0 + .07, CW + .08, .008), SS, rot=Euler((0, -.08, 0)), bevel=.002)
for y in (-CW / 2 + .03, CW / 2 - .03):
    b.box(((CX0 + CX1) / 2, y, ZC1 + .012), (CX1 - CX0 - .04, .02, .03), SS)
th = -.08
HC = Vector(((CX0 + CX1) / 2 - .005, 0, ZC1 + .03))
HL, HWd = CX1 - CX0 + .07, CW + .08
with b.frame(rlib.frame_matrix(HC, z=(math.sin(th), 0, math.cos(th)), x=(math.cos(th), 0, -math.sin(th)))):
    for sx_ in (-1, 1):
        b.box((sx_ * (HL / 2 - .002), 0, -.014), (.004, HWd, .024), SS, bevel=.001)
    for sy_ in (-1, 1):
        b.box((0, sy_ * (HWd / 2 - .002), -.014), (HL, .004, .024), SS, bevel=.001)
    for bx_ in (-.1, .1):
        for by_ in (-CW / 2 + .03, CW / 2 - .03):
            b.lathe([(.007, 0), (.006, .002), (.003, .0035), (0, .004)], SS, segments=12, base=(bx_, by_, .004))
# finned heatsink on the back (-X) face, with bolted base plate
b.box((CX0 - .004, 0, ZS + .32), (.008, .36, .42), SS, bevel=.002)
for k in range(15):
    y = -.154 + .022 * k
    b.box((CX0 - .008 - .015, y, ZS + .32), (.03, .003, .4), SS)
for y in (-.17, .17):
    for z in (ZS + .12, ZS + .52):
        b.cylinder((CX0 - .008, y, z), (CX0 - .014, y, z), .006, SS, segments=6)
# electrical hazard sign (+Y side, above the vent)
with b.frame(rlib.frame_matrix(((CX0 + CX1) / 2, CW / 2 + .001, ZS + .5), z=(0, 1, 0), x=(1, 0, 0))):
    b.prism([(-.05, -.04), (.05, -.04), (0, .047)], 0, .002, BLK)
    b.prism([(-.04, -.033), (.04, -.033), (0, .036)], .002, .003, YEL)
    b.prism([(.004, .018), (-.008, -.002), (.002, -.002), (-.004, -.024), (.01, .004), (0, .004)], .003, .0035, BLK)
# two-tier stack light on the hood (lamps), cable entry through the hood
SLX, SLY = CX0 + .07, CW / 2 - .07
zh = ZC1 + .03 + (SLX - ((CX0 + CX1) / 2 - .005)) * math.tan(.08) + .004
b.cylinder((SLX, SLY, zh - .02), (SLX, SLY, zh + .012), .018, BLK, segments=16)
for k in range(2):
    z0 = zh + .012 + k * .016
    b.cylinder((SLX, SLY, z0), (SLX, SLY, z0 + .013), .016, "emissive_white", segments=16)
    b.cylinder((SLX, SLY, z0 + .013), (SLX, SLY, z0 + .016), .0165, BLK, segments=16)
b.cylinder((SLX, SLY, zh + .044), (SLX, SLY, zh + .048), .012, BLK, segments=12)
# gland plate under the cabinet, supply conduit into the plinth, cable to the contact arm
b.box(((CX0 + CX1) / 2, 0, ZS - .004), (.16, .3, .008), SS)
for y in (-.08, .0):
    P.cable_gland(b, ((CX0 + CX1) / 2 - .03, y, ZS - .008), (0, 0, -1), r=.009)
b.cylinder(((CX0 + CX1) / 2 - .03, -.08, ZS - .04), ((CX0 + CX1) / 2 - .03, -.08, ZP - .01), .016, GALV, segments=12)
b.cylinder(((CX0 + CX1) / 2 - .03, .0, ZS - .04), ((CX0 + CX1) / 2 - .03, .0, ZP - .01), .016, GALV, segments=12)
# earth strap + earth cable from the cabinet earth stud, asset ID plate
b.box((CX0 + .01, -CW / 2 + .03, ZP + .002), (.06, .02, .004), "copper")
b.cylinder((CX0 + .03, -CW / 2, ZS + .04), (CX0 + .03, -CW / 2 - .012, ZS + .04), .005, SS, segments=8)
P.hex_nut(b, (CX0 + .03, -CW / 2 - .006, ZS + .04), (0, -1, 0), .008, SS)
b.tube_path([(CX0 + .03, -CW / 2 - .012, ZS + .04), (CX0 + .03, -CW / 2 - .03, ZS + .02), (CX0 + .02, -CW / 2 - .02, ZP + .03),
             (CX0 + .02, -CW / 2 + .03, ZP + .006)], .0035, "copper", bend_radius=.02, segments=8)
P.nameplate(b, (-.95, CW / 2, ZS + .1), (0, 1, 0), w=.1, h=.05)

# ---------------------------------------------------------------------------------------------- contact arm (low, centre)
AZ = .145
YS = .47
BX = -.68                                                                                # anchored cross beam
b.box((BX, 0, .02), (.06, 2 * YS - .08, .04), GALV, bevel=.003)
for y in (-.25, .25):
    P.anchor_bolt(b, (BX, y, .04), .016)
b.box((BX, 0, (.04 + AZ + .03) / 2), (.05, .12, AZ + .03 - .04), SS, bevel=.004)       # bracket post
for y in (-.035, .035):
    P.hex_nut(b, (BX - .025, y, .1), (-1, 0, 0), .01, SS)
b.box((BX + .075, 0, AZ), (.1, .07, .05), SS, bevel=.004)                              # guide housing
xs0, xs1 = BX + .125, BX + .205
b.cylinder((xs0, 0, AZ), (xs1 + .01, 0, AZ), .008, SS, segments=10)                   # guide rod
spring = []
turns, nseg = 7, 7 * 12
for i in range(nseg + 1):
    t = i / nseg
    a_ = 2 * math.pi * turns * t
    spring.append(Vector((xs0 + (xs1 - xs0) * t, .02 * math.cos(a_), AZ + .02 * math.sin(a_))))
b.sweep(spring, .003, SS, segments=6)
b.cylinder((xs0 - .004, 0, AZ), (xs0, 0, AZ), .026, SS, segments=16)                 # spring seats
b.cylinder((xs1, 0, AZ), (xs1 + .004, 0, AZ), .026, SS, segments=16)
HX0 = xs1 + .004
b.box((HX0 + .02, 0, AZ), (.04, .24, .09), BLK, bevel=.006)                            # insulated contact head
for y in (-.065, .065):
    b.box((HX0 + .046, y, AZ), (.012, .075, .045), "copper", bevel=.004)
for y in (-.112, .112):
    b.box((HX0 + .045, y, AZ), (.012, .02, .06), "rubber", bevel=.004)
CONTACT_X = HX0 + .052
for dx in (-.035, .035):
    for dy in (-.022, .022):
        b.cylinder((BX + .075 + dx, dy, AZ + .025), (BX + .075 + dx, dy, AZ + .03), .005, SS, segments=6)
b.cylinder((BX + .075, .035, AZ - .01), (BX + .075, .045, AZ - .01), .004, SS, segments=8)               # grease nipple
# "docked" inductive proximity sensor (M18) on an angle bracket beside the head
b.box((BX + .1, .1, AZ - .028), (.03, .13, .004), SS)                                       # bracket arm
b.box((BX + .113, .15, AZ - .008), (.004, .05, .044), SS)                                    # bracket upright
b.cylinder((BX + .06, .15, AZ), (BX + .2, .15, AZ), .009, SS, segments=16)
for xn in (BX + .107, BX + .119):
    b.cylinder((xn, .15, AZ), (xn + .005, .15, AZ), .0135, SS, segments=6)
b.cylinder((BX + .2, .15, AZ), (BX + .203, .15, AZ), .0085, BLK, segments=16)
b.cylinder((BX + .055, .15, AZ), (BX + .06, .15, AZ), .007, "emissive_white", segments=10)
b.cylinder((BX + .04, .15, AZ), (BX + .055, .15, AZ), .0075, BLK, segments=12)
P.cable_gland(b, (HX0 + .01, 0, AZ + .045), (0, 0, 1), r=.009)
# flexible charging cable from the head into a side gland of the cabinet
GXc = CX1 - .04
P.cable_gland(b, (GXc, CW / 2, ZS + .05), (0, 1, 0), r=.009)
b.tube_path([(HX0 + .01, 0, AZ + .081), (HX0 + .01, 0, AZ + .092), (HX0 - .12, .2, AZ + .092), (GXc, .34, ZS + .05), (GXc, CW / 2 + .036, ZS + .05)],
            .009, BLK, bend_radius=.04, segments=12)
P.cable_gland(b, (GXc - .055, CW / 2, ZS + .05), (0, 1, 0), r=.007)
b.tube_path([(BX + .04, .15, AZ), (BX + .02, .18, AZ + .01), (GXc - .055, .3, ZS + .05), (GXc - .055, CW / 2 + .036, ZS + .05)],
            .0045, BLK, bend_radius=.03, segments=8)

# ---------------------------------------------------------------------------------------------- base frame + guide rails
SX0, SX1 = PX1, .98
for s in (-1, 1):
    b.box(((SX0 + SX1) / 2, s * YS, .02), (SX1 - SX0, .08, .04), GALV, bevel=.004)
    b.box((SX1 + .004, s * YS, .02), (.008, .078, .038), BLK, bevel=.002)
    for x in (-.55, .05, .6, .92):
        P.anchor_bolt(b, (x, s * (YS + .02), .04), .016)
# checker-plate deck between the sills (6 mm plate + 1.8 mm diamond lugs), drive-over entry nosing
DX0, DX1 = BX + .03, .96
DY = YS - .04
TD, LH = .006, .0018
b.box(((DX0 + DX1) / 2, 0, TD / 2), (DX1 - DX0, 2 * DY, TD), GALV)
with b.frame(rlib.frame_matrix((DX1, 0, 0), z=(0, -1, 0), x=(1, 0, 0))):
    b.prism([(0, 0), (.028, 0), (.028, .0015), (0, TD)], -DY, DY, GALV)
bolts = [(x, s_ * (DY - .02)) for x in [DX0 + .04 + (DX1 - DX0 - .08) * k / 5 for k in range(6)] for s_ in (-1, 1)]
bolts += [(x, y) for x in (DX0 + .02, DX1 - .02) for y in (-.2, 0, .2)]
for x, y in bolts:
    b.cylinder((x, y, TD), (x, y, TD + .0012), .009, GALV, segments=16)
    b.box((x, y, TD + .0013), (.006, .006, .0002), BLK)                                     # hex socket
PAINT_Y = DY - .07
STOP_X = CONTACT_X + .07
for s_ in (-1, 1):
    b.box(((DX0 + DX1) / 2 + .02, s_ * PAINT_Y, TD + .0004), (DX1 - DX0 - .12, .05, .0008), YEL)
b.box((STOP_X, 0, TD + .0004), (.05, 2 * PAINT_Y - .05, .0008), YEL)
pitch = .0286
L_, W_ = .0125, .0036
base_hex = [(-L_, 0), (-L_ * .5, W_), (L_ * .5, W_), (L_, 0), (L_ * .5, -W_), (-L_ * .5, -W_)]
top_hex = [(x * .72, y * .45) for x, y in base_hex]
bmv = b.bm
nlug = 0
for i in range(int((DX1 - DX0 - .04) / pitch) + 1):
    x = DX0 + .025 + i * pitch
    if abs(x - STOP_X) < .036 or x > DX1 - .02:
        continue
    for j in range(int((2 * DY - .04) / pitch) + 1):
        y = -DY + .02 + j * pitch
        if abs(abs(y) - PAINT_Y) < .034 or any(abs(x - bx_) < .02 and abs(y - by_) < .02 for bx_, by_ in bolts):
            continue
        a_ = math.radians(45 if (i + j) % 2 == 0 else -45)
        ca, sa = math.cos(a_), math.sin(a_)
        vb_ = [bmv.verts.new((x + u * ca - v * sa, y + u * sa + v * ca, TD)) for u, v in base_hex]
        vt_ = [bmv.verts.new((x + u * ca - v * sa, y + u * sa + v * ca, TD + LH)) for u, v in top_hex]
        fs = [bmv.faces.new(vt_)]
        for k in range(6):
            fs.append(bmv.faces.new((vb_[k], vb_[(k + 1) % 6], vt_[(k + 1) % 6], vt_[k])))
        b._finish(fs, GALV)
        nlug += 1
RZ, RR = .2, .0241
YF = .511 - RR
for s in (-1, 1):
    pts = [(-.48, s * YS, .04), (-.48, s * YS, RZ), (.72, s * YS, RZ), (.95, s * YF, RZ), (.95, s * YF, .04)]
    b.tube_path(pts, RR, YEL, bend_radius=.06, segments=20)
    b.box((-.48, s * YS, .044), (.07, .06, .008), GALV, bevel=.002)
    for x in (-.2, .25, .7):
        b.box((x, s * YS, .044), (.07, .06, .008), GALV, bevel=.002)
        b.cylinder((x, s * YS, .048), (x, s * YS, RZ - RR * .5), .0168, YEL, segments=16)
        b.torus((x, s * YS, .049), (0, 0, 1), .0172, .002, YEL, segments=16, segments2=4)
        for dx in (-.025, .025):
            b.cylinder((x + dx, s * YS, .048), (x + dx, s * YS, .0495), .008, GALV, segments=12)
            P.hex_nut(b, (x + dx, s * YS, .0495), (0, 0, 1), .008, GALV)
    b.box((.95, s * YF, .044), (.08, .06, .008), GALV)
    P.anchor_bolt(b, (.97, s * YF, .048), .012)
    # rubber rub strip on the inner face of the straight run
    b.cylinder((-.4, s * (YS - RR - .006), RZ), (.66, s * (YS - RR - .006), RZ), .012, "rubber", segments=10)
    for x in (-.3, .2, .6):
        b.box((x, s * (YS - RR - .003), RZ), (.02, .01, .03), GALV)
        b.cylinder((x, s * (YS - RR - .009), RZ), (x, s * (YS - RR - .0125), RZ), .004, GALV, segments=8)

# ---------------------------------------------------------------------------------------------- bollards (cabinet corners)
for s in (-1, 1):
    bx, by = -.9, s * .45
    b.lathe([(0, 0), (.08, 0), (.08, .009), (.077, .012), (.05, .012)], GALV, segments=32, base=(bx, by, 0))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        P.anchor_bolt(b, (bx + .062 * math.cos(a), by + .062 * math.sin(a), .012), .012)
    rb = P.OD[3] / 2
    b.cylinder((bx, by, .012), (bx, by, .78), rb, YEL, segments=32)
    b.lathe([(rb, 0), (rb, .01), (rb * .93, .022), (rb * .8, .034), (rb * .55, .045), (rb * .25, .05), (0, .051)], YEL, segments=32, base=(bx, by, .78))
    for z in (.55, .68):
        b.cylinder((bx, by, z), (bx, by, z + .05), rb + .0012, BLK, segments=32)
        for ze in (z, z + .05):
            b.torus((bx, by, ze), (0, 0, 1), rb + .0012, .0012, BLK, segments=32, segments2=4)
    b.torus((bx, by, .014), (0, 0, 1), rb + .001, .0025, YEL, segments=32, segments2=4)
    for k in range(4):                                                                      # base gussets
        a = math.pi / 4 + k * math.pi / 2
        r = Vector((math.cos(a), math.sin(a), 0))
        with b.frame(rlib.frame_matrix((bx, by, .012), z=r.cross(Vector((0, 0, 1))), x=r)):
            b.prism([(rb - .002, 0), (.07, 0), (rb - .002, .07)], -.003, .003, YEL)

# ---------------------------------------------------------------------------------------------- finish
bm = b.bm
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
o = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
bmesh.ops.translate(bm, verts=bm.verts, vec=o)
# clear-strip self check (|y| < .45, z > .25, inside the bay)
BAY_X0, BAY_X1 = CONTACT_X + o.x, SX1 + o.x
viol = [v.co.copy() for v in bm.verts if BAY_X0 - 1e-4 <= v.co.x <= BAY_X1 and abs(v.co.y - o.y) < .45 and v.co.z > .25]
if viol:
    raise RuntimeError("robot bay clear strip violated by %d verts, e.g. %s" % (len(viol), viol[:3]))
P.finish(ASSET, b, {
    "semantic": "robot_charging_dock", "name": "Rover charging dock", "scenario": "adnoc",
    "orientation": "rover reverses along -X into the bay; entry at +X, charger cabinet and contact arm at -X; front of cabinet faces +X",
    "robot_bay_x_m": [round(BAY_X0, 3), round(BAY_X1, 3)],
    "clear_strip": "inside robot_bay_x_m, |y - pivot.y| < 0.45 m is free above z = 0.25 m (checked by the recipe)",
    "contact_pads": "copper pads facing +X at x = %.3f m, z = %.3f m (centre), y = +-0.065 m" % (CONTACT_X + o.x, AZ),
    "pivot_offset_applied_m": [round(o.x, 4), round(o.y, 4), 0],
    "notes": "Anchored sills, checker-plate deck (diamond lugs <= 8 mm) with painted bay lines, flared guide rails on tube posts with rub strips, sprung contact arm with docked sensor, stainless charger cabinet (hinges, gasket, hasp, lamps, display, marker, louvres, heatsink, hood, stack light), bollards."},
    box=(2.1, 1.07, .9), diag=(0.0, 4.0), tris=(40000, 120000),
    colliders=[("cabinet", (o.x + (PX0 + PX1) / 2, o.y, .42), (PX1 - PX0, .66, .84))],
    views=[("hero", Vector((o.x + 2.6, o.y - 2.4, 1.9)), Vector((o.x - .1, o.y, .25)), 35),
           ("robot_front", Vector((o.x + 3.2, o.y + 1.6, 1.8)), Vector((o.x, o.y, .3)), 35),
           ("robot_rear", Vector((o.x - 2.6, o.y + 2.2, 1.8)), Vector((o.x, o.y, .3)), 35),
           ("close_cabinet", Vector((o.x + .5, o.y + .55, .75)), Vector((o.x - .85, o.y, .4)), 35),
           ("close_contact", Vector((o.x - .05, o.y - .45, .45)), Vector((o.x - .6, o.y, .15)), 40),
           ("close_entry", Vector((o.x + 1.7, o.y - .9, .7)), Vector((o.x + .7, o.y - .3, .15)), 35)])
