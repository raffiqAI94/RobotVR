"""adnoc.instrument_mast_m01 - "Environmental mast" (fictional).

Galvanized DN80 pole on a chamfered concrete base (grout, base plate, four gussets, four anchor bolts, copper earth
strap), a galvanized crossarm (along X) clamped to the pole with U-bolts carrying a 2D ultrasonic anemometer
(+X end, three transducer arms) and a wind vane (-X end, tail fin + counterweight nose), a strut bar with two
gas detector heads (Ex d housings, sensor heads with splash guards), a tilted solar panel on the back (-Y), a
stainless junction box with six bottom cable glands on the front (+Y), instrument cables run continuously down the
back of the pole under band straps and loop up into the JB glands, a rigid field conduit from the JB into the
concrete base, and a red beacon on the pole top.

Blender axes: +Y is the front (JB, detector windows), crossarm along X. Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
import bmesh
from mathutils import Vector, Euler

ASSET = "adnoc.instrument_mast_m01"
rlib.reset()
b = rlib.Builder(ASSET)
GALV, SS, BLK = "galvanized_steel", "brushed_steel", "black_plastic"
RP = P.OD[3] / 2            # pole radius (88.9 mm OD)
RBUN = RP + .011 + .0055    # U-bolt radius where the cable bundle runs down the pole back
UP = Vector((0, 0, 1))


def vplate(origin, radial, poly, thick, mat):
    """Vertical plate: polygon in (radial, up) coordinates, thickness centred on the plane."""
    r = Vector(radial).normalized()
    with b.frame(rlib.frame_matrix(origin, z=r.cross(UP), x=r)):
        b.prism(poly, -thick / 2, thick / 2, mat)


def pole_ubolt(z, front=True, d=.01, R=None, plate_y=None):
    """U-bolt around the pole at height z; legs point to +Y (front=True) or -Y, nuts on a plate face at plate_y."""
    R = R or RP + .006
    s = 1 if front else -1
    # arc around the opposite side of the pole
    b.torus((0, 0, z), (0, 0, 1), R, d / 2, GALV, segments=28, segments2=8, arc=math.pi,
            start=math.pi if front else 0.0, xdir=(1, 0, 0))
    for k in (-1, 1):
        b.cylinder((k * R, 0, z), (k * R, plate_y + s * .025, z), d / 2, GALV, segments=10)
        b.cylinder((k * R, plate_y, z), (k * R, plate_y + s * .002, z), d * 1.05, GALV, segments=16)        # washer
        P.hex_nut(b, (k * R, plate_y + s * .002, z), (0, s, 0), d * 1.2, GALV)
        P.hex_nut(b, (k * R, plate_y + s * (.002 + d * 1.08), z), (0, s, 0), d * 1.2, GALV, h=d * .6)     # jam nut


def cable(pts, r=.0055):
    b.tube_path(pts, r, BLK, bend_radius=.03, segments=10)


def cleat(x, yc, z, along=(1, 0, 0), up=(0, 0, 1)):
    """Saddle clip over a cable lying on a surface at z (cable centre at z + .0055), two screws."""
    a = Vector(along).normalized(); s_ = Vector(up).cross(a).normalized()
    c = Vector((x, yc, z + .0055))
    b.torus(c, a, .0068, .0012, SS, segments=12, segments2=4, arc=math.pi, start=0, xdir=s_)
    for k in (-1, 1):
        q = Vector((x, yc, z)) + s_ * k * .0095
        b.box(q + Vector((0, 0, .0006)), (.008 * abs(a.x) + .006 * abs(s_.x), .008 * abs(a.y) + .006 * abs(s_.y), .0012), SS)
        b.cylinder(q + Vector((0, 0, .0012)), q + Vector((0, 0, .0028)), .0022, SS, segments=8)


# ---------------------------------------------------------------------------------------------- base
P.pedestal(b, 0, 0, .5, .5, .2, chamfer=.025)
ZB = P.base_plate(b, 0, 0, .2, .3, .3, t=.02, mat=GALV, bolt_d=.02, inset=.04, grout=.02)
ZT = 1.87
b.cylinder((0, 0, ZB), (0, 0, ZT), RP, GALV, segments=48)
b.lathe([(RP + .01, 0), (RP + .01, .006), (RP + .008, .008), (0, .008)], GALV, segments=48, base=(0, 0, ZT))   # pole cap plate
# anchor-bolt thread caps
for i in (-1, 1):
    for j in (-1, 1):
        b.lathe([(.0115, 0), (.0115, .018), (.009, .026), (0, .029)], BLK, segments=16, base=(i * .11, j * .11, ZB + .024))
# hand hole with bolted cover near the pole base (+X side)
b.lathe([(RP - .001, 0), (RP + .006, 0), (RP + .006, .17), (RP - .001, .17), (RP - .001, 0)], GALV, segments=10,
        base=(0, 0, .45), arc=math.radians(64), start=-math.radians(32), xdir=(1, 0, 0))
b.lathe([(RP + .006, .012), (RP + .009, .012), (RP + .009, .158), (RP + .006, .158), (RP + .006, .012)], GALV, segments=10,
        base=(0, 0, .45), arc=math.radians(54), start=-math.radians(27), xdir=(1, 0, 0))
for z in (.468, .602):
    b.cylinder((RP + .008, 0, z), (RP + .015, 0, z), .0055, GALV, segments=6)
# asset ID plate on a welded tab (-X side)
b.box((-RP - .004, 0, .62), (.008, .03, .05), GALV)
P.nameplate(b, (-RP - .008, 0, .62), (-1, 0, 0), w=.12, h=.07)
for k in range(4):                                                                  # gussets on the axes
    a = k * math.pi / 2
    vplate((0, 0, ZB), (math.cos(a), math.sin(a), 0), [(RP - .002, 0), (.13, 0), (.13, .012), (RP - .002, .12)], .008, GALV)
b.torus((0, 0, ZB + .004), (0, 0, 1), RP + .002, .004, GALV, segments=32, segments2=4)  # fillet weld
# earth boss on the plate + copper strap down the concrete
b.box((-.15 - .02, 0, (.2 + ZB) / 2), (.04, .04, ZB - .2), GALV)
P.hex_nut(b, (-.17, 0, ZB), (0, 0, 1), .012, GALV)
b.box((-.21, 0, .2 + .0015), (.08, .025, .003), "copper")
b.box((-.2515, 0, .075), (.003, .025, .25), "copper")

# ---------------------------------------------------------------------------------------------- crossarm (along X)
ZA = 1.69
PY0, PY1 = RP, RP + .008                     # clamp plate (front of pole)
AY = PY1 + .03                               # crossarm centre y
b.box((0, (PY0 + PY1) / 2, ZA), (.16, .008, .15), GALV, bevel=.002)
for z in (ZA - .055, ZA + .055):
    pole_ubolt(z, front=True, plate_y=PY1)
b.box((0, AY, ZA), (1.36, .06, .06), GALV, bevel=.004)
for x in (-.68, .68):
    b.box((x + (.003 if x > 0 else -.003), AY, ZA), (.006, .056, .056), BLK, bevel=.002)       # end caps
for x in (-.05, .05):                                                                         # arm-to-plate bolts
    b.cylinder((x, AY + .03, ZA), (x, AY + .042, ZA), .012, GALV, segments=6)
# instrument stubs with bolted foot plates
for x, h in ((.6, .07), (-.6, .05)):
    b.box((x, AY, ZA + .034), (.09, .06, .008), GALV, bevel=.002)
    for dx in (-.03, .03):
        for dy in (-.02, .02):
            P.hex_nut(b, (x + dx, AY + dy, ZA + .038), (0, 0, 1), .008, GALV)
    b.cylinder((x, AY, ZA + .038), (x, AY, ZA + .038 + h), .021, GALV, segments=16)

# ---------------------------------------------------------------------------------------------- ultrasonic anemometer (+X)
AX = .6
z0 = ZA + .038 + .07
b.cylinder((AX, AY, z0), (AX, AY, z0 + .03), .026, SS, segments=20)
z1 = z0 + .03
b.lathe([(.026, 0), (.044, .01), (.047, .03), (.047, .1), (.043, .113), (.03, .12), (0, .122)], "painted_steel", segments=28, base=(AX, AY, z1))
b.cylinder((AX, AY, z1 + .05), (AX, AY, z1 + .056), .0485, BLK, segments=28)                 # seam band
for zz in (z1 + .03, z1 + .085):
    b.torus((AX, AY, zz), (0, 0, 1), .047, .0012, BLK, segments=28, segments2=4)
b.torus((AX, AY, z0 + .015), (0, 0, 1), .0265, .0018, SS, segments=20, segments2=4)            # hose clamp
b.box((AX, AY - .0285, z0 + .015), (.012, .007, .008), SS)
b.cylinder((AX - .008, AY - .031, z0 + .015), (AX + .008, AY - .031, z0 + .015), .0022, SS, segments=6)
zt = z1 + .12
for k in range(3):
    a = math.radians(90 + 120 * k)
    d = Vector((math.cos(a), math.sin(a), 0)); c = Vector((AX, AY, 0))
    p0 = c + d * .03 + Vector((0, 0, zt - .01)); p1 = c + d * .105 + Vector((0, 0, zt - .01))
    p2 = c + d * .105 + Vector((0, 0, zt + .075)); p3 = c + d * .088 + Vector((0, 0, zt + .075))
    b.tube_path([p0, p1, p2, p3], .0085, "painted_steel", bend_radius=.025, segments=10)
    hz = Vector((0, 0, zt + .075))
    b.lathe([(.009, 0), (.0135, .004), (.0135, .021), (.012, .025), (.0108, .029), (.0108, .033)], "painted_steel", segments=20,
            base=c + d * .095 + hz, axis=-d)
    b.cylinder(c + d * .062 + hz, c + d * .0605 + hz, .0098, BLK, segments=20)
    b.cylinder(c + d * .03 + Vector((0, 0, zt - .01)), c + d * .046 + Vector((0, 0, zt - .01)), .0112, "painted_steel", segments=14)
# connector + cable from the body bottom
b.cylinder((AX + .034, AY, z1 + .005), (AX + .034, AY, z1 - .02), .009, SS, segments=10)
b.cylinder((AX + .034, AY, z1 - .006), (AX + .034, AY, z1 - .016), .0108, SS, segments=16)
ANEMO_CABLE_TOP = [Vector((AX + .034, AY, z1 - .02)), Vector((AX + .034, AY, ZA + .036)), Vector((.09, AY - .01, ZA + .036)),
                   Vector((.09, .032, ZA + .036)), Vector((.09, .032, ZA - .1))]

# ---------------------------------------------------------------------------------------------- wind vane (-X)
VX = -.6
z0 = ZA + .038 + .05
b.cylinder((VX, AY, z0), (VX, AY, z0 + .025), .024, SS, segments=16)
z1 = z0 + .025
b.lathe([(.024, 0), (.032, .008), (.032, .1), (.028, .112), (.012, .118), (.008, .12)], "painted_steel", segments=24, base=(VX, AY, z1))
b.cylinder((VX, AY, z1 + .118), (VX, AY, z1 + .142), .006, SS, segments=10)
zh = z1 + .142
b.cylinder((VX, AY, zh - .006), (VX, AY, zh + .018), .016, "painted_steel", segments=16)
va = math.radians(100)
dv = Vector((math.cos(va), math.sin(va), 0)); hub = Vector((VX, AY, zh + .006))
b.cylinder(hub - dv * .17, hub + dv * .27, .005, SS, segments=8)
with b.frame(rlib.frame_matrix(hub, z=dv.cross(UP), x=dv)):                           # tail fin
    b.prism([(.12, -.012), (.27, -.012), (.27, .075), (.16, .022)], -.0015, .0015, "painted_steel")
    b.box((.19, -.002, 0), (.15, .016, .006), "painted_steel", bevel=.001)                   # root doubler on the rod
    for u in (.13, .16, .19, .22, .25):
        b.cylinder((u, .002, -.0035), (u, .002, .0035), .0018, SS, segments=8)
    b.box((.27, .031, 0), (.004, .086, .004), "painted_steel")                             # folded trailing edge
b.lathe([(0, 0), (.008, .002), (.013, .007), (.017, .016), (.018, .022), (.018, .046), (.015, .052), (.009, .057), (.004, .059), (0, .06)],
        SS, segments=24, base=hub - dv * .14, axis=-dv)
pv = dv.cross(UP)
for k in (-1, 1):
    b.cylinder(Vector((VX, AY, zh + .006)) + pv * k * .0155, Vector((VX, AY, zh + .006)) + pv * k * .02, .003, SS, segments=6)
for zz in (z1 + .03, z1 + .09):
    b.torus((VX, AY, zz), (0, 0, 1), .032, .0012, BLK, segments=24, segments2=4)
b.cylinder((VX - .034, AY, z1 + .005), (VX - .034, AY, z1 - .02), .009, SS, segments=10)
VANE_CABLE_TOP = [Vector((VX - .034, AY, z1 - .02)), Vector((VX - .034, AY, ZA + .036)), Vector((-.09, AY - .01, ZA + .036)),
                  Vector((-.09, .032, ZA + .036)), Vector((-.09, .032, ZA - .1))]

# ---------------------------------------------------------------------------------------------- gas detectors on a strut bar
ZS = 1.42
b.box((0, (PY0 + PY1) / 2, ZS), (.14, .008, .1), GALV, bevel=.002)
for z in (ZS - .033, ZS + .033):
    pole_ubolt(z, front=True, plate_y=PY1, d=.009, R=RBUN)
SY = PY1 + .0205
a_, t_, w_, l_ = .0205, .0025, .011, .007                                              # 41x41 lipped strut
b.profile_extrude([(-a_, -a_), (-w_, -a_), (-w_, -a_ + l_), (-w_ - t_, -a_ + l_), (-w_ - t_, -a_ + t_), (-a_ + t_, -a_ + t_), (-a_ + t_, a_ - t_),
                   (a_ - t_, a_ - t_), (a_ - t_, -a_ + t_), (w_ + t_, -a_ + t_), (w_ + t_, -a_ + l_), (w_, -a_ + l_), (w_, -a_), (a_, -a_),
                   (a_, a_), (-a_, a_)], (-.358, SY, ZS), (.358, SY, ZS), GALV, up=(0, 0, 1))
for x in (-.36, .36):
    b.box((x + (.002 if x > 0 else -.002), SY, ZS), (.004, .041, .041), BLK)
DET_CABLE = {}
for sx in (-1, 1):
    x = sx * .27
    zc = ZS - .0205 - .045 - .055
    b.box((x, SY, ZS - .0205 - .0225), (.05, .01, .045), GALV)                          # drop bracket
    b.box((x, SY, ZS - .0205 - .002), (.05, .041, .004), GALV)
    for dx in (-.016, .016):
        P.hex_nut(b, (x + dx, SY + .013, ZS - .0245), (0, 0, -1), .01, GALV)
    b.box((x, SY, zc + .055 + .0015), (.08, .05, .003), GALV)
    # Ex d housing (axis Y, window to the front)
    b.cylinder((x, SY - .03, zc), (x, SY + .055, zc), .055, "painted_steel_grey", segments=28)
    b.cylinder((x, SY + .055, zc), (x, SY + .075, zc), .058, "painted_steel_grey", segments=28)
    for k in range(16):
        a = 2 * math.pi * k / 16
        b.box((x + .058 * math.cos(a), SY + .065, zc + .058 * math.sin(a)), (.006, .016, .006), "painted_steel_grey", rot=Euler((0, -a, 0)))
    b.cylinder((x + .045, SY + .07, zc + .035), (x + .045, SY + .078, zc + .035), .004, SS, segments=6)       # cover locking screw
    b.cylinder((x, SY + .075, zc), (x, SY + .077, zc), .036, "glass", segments=24)
    b.box((x, SY + .074, zc + .008), (.04, .002, .018), BLK)                                 # display behind glass
    b.cylinder((x + .022, SY + .075, zc - .02), (x + .022, SY + .079, zc - .02), .004, "emissive_white", segments=8)
    # sensor head + splash guard (pointing down)
    zb = zc - .055
    b.cylinder((x, SY + .01, zb + .01), (x, SY + .01, zb - .03), .026, SS, segments=20)
    b.lathe([(.024, 0), (.046, -.016), (.047, -.07), (.042, -.07), (.041, -.022), (.022, -.008)], BLK, segments=24,
            base=(x, SY + .01, zb - .02), caps=False)
    b.cylinder((x, SY + .01, zb - .03), (x, SY + .01, zb - .034), .02, BLK, segments=16)
    b.cylinder((x, SY + .01, zb - .004), (x, SY + .01, zb - .016), .029, SS, segments=24)              # retaining ring
    for k in range(18):
        a = 2 * math.pi * k / 18
        b.box((x + .029 * math.cos(a), SY + .01 + .029 * math.sin(a), zb - .01), (.003, .003, .011), SS, rot=Euler((0, 0, a)))
    zg = zb - .02 - .066
    for off in (-.02, 0, .02):
        b.box((x + off, SY + .01, zg), (.002, .082, .002), BLK)
        b.box((x, SY + .01 + off, zg), (.082, .002, .002), BLK)
    b.cylinder((x + sx * .046, SY + .01, zb - .055), (x + sx * .064, SY + .01, zb - .055), .004, SS, segments=10)   # cal-gas port
    b.cylinder((x + sx * .064, SY + .01, zb - .055), (x + sx * .072, SY + .01, zb - .055), .0062, BLK, segments=12)
    b.cylinder((x + sx * .055, SY, zc), (x + sx * .062, SY, zc), .01, "painted_steel_grey", segments=16)            # stopping plug
    b.cylinder((x + sx * .062, SY, zc), (x + sx * .07, SY, zc), .012, SS, segments=6)
    # cable gland on the side facing the pole
    gx = x - sx * .055
    P.cable_gland(b, (gx, SY, zc), (-sx, 0, 0), r=.008)
    tg = x - sx * (.055 + .015)
    b.torus((tg, SY, zc), (1, 0, 0), .0105, .0008, SS, segments=14, segments2=4)                       # tag wire
    b.box((tg, SY, zc - .0225), (.002, .034, .02), SS, bevel=.0005)
    b.box((tg + sx * .0011, SY, zc - .0225), (.0003, .024, .004), BLK)
    DET_CABLE[sx] = [Vector((gx - sx * .036, SY, zc)), Vector((sx * .12, SY, zc)), Vector((sx * .075, .0, zc - .03))]
    P.nameplate(b, (x, SY - .0305, zc + .03), (0, -1, 0), w=.05, h=.025)

# ---------------------------------------------------------------------------------------------- solar panel (back, -Y)
n = Vector((0, -math.sin(math.radians(30)), math.cos(math.radians(30))))
pc = Vector((0, -.2, 1.54))
yl = n.cross(Vector((1, 0, 0)))
b.box((0, -(PY0 + PY1) / 2, 1.53), (.14, .008, .16), GALV, bevel=.002)
for z in (1.465, 1.595):
    pole_ubolt(z, front=False, plate_y=-PY1, d=.009)
for z in (1.50, 1.565):
    b.box((0, -PY1 - .01, z), (.3, .02, .03), GALV)                                        # cross bar
for x in (-.12, .12):
    lo = pc + Vector((x, 0, 0)) + yl * -.05 + n * -.015
    hi = pc + Vector((x, 0, 0)) + yl * .1 + n * -.015
    b.box((x, (-PY1 - .02 + lo.y) / 2, 1.50), (.03, abs(lo.y + PY1 + .02), .006), GALV)
    b.box((x, lo.y, (1.50 + lo.z) / 2), (.03, .006, abs(lo.z - 1.50) + .006), GALV)
    b.box((x, (-PY1 - .02 + hi.y) / 2, 1.565), (.03, abs(hi.y + PY1 + .02), .006), GALV)
    b.box((x, hi.y, (1.565 + hi.z) / 2), (.03, .006, abs(hi.z - 1.565) + .006), GALV)
with b.frame(rlib.frame_matrix(pc, z=n, x=(1, 0, 0))):
    FW, FH, FD = .42, .3, .03
    for sx_ in (-1, 1):
        b.box((sx_ * (FW / 2 - .01), 0, 0), (.02, FH, FD), SS, bevel=.002)                  # aluminium frame sections
    for sy_ in (-1, 1):
        b.box((0, sy_ * (FH / 2 - .01), 0), (FW - .04, .02, FD), SS, bevel=.002)
        for dx in (-.15, 0, .15):
            b.box((dx, sy_ * (FH / 2 - .0005), -.011), (.008, .002, .003), BLK)               # drain notches
    b.box((0, 0, .009), (FW - .036, FH - .036, .003), "painted_steel")                       # backsheet
    nx, ny, gap, cut = 6, 4, .003, .006
    cw = (FW - .04 - gap * (nx + 1)) / nx; ch = (FH - .04 - gap * (ny + 1)) / ny
    for i in range(nx):
        for j in range(ny):
            cx = -(FW - .04) / 2 + gap + cw / 2 + i * (cw + gap); cy = -(FH - .04) / 2 + gap + ch / 2 + j * (ch + gap)
            b.prism([(cx - cw / 2 + cut, cy - ch / 2), (cx + cw / 2 - cut, cy - ch / 2), (cx + cw / 2, cy - ch / 2 + cut), (cx + cw / 2, cy + ch / 2 - cut),
                     (cx + cw / 2 - cut, cy + ch / 2), (cx - cw / 2 + cut, cy + ch / 2), (cx - cw / 2, cy + ch / 2 - cut), (cx - cw / 2, cy - ch / 2 + cut)],
                    .0105, .0115, BLK)
            for k in (-1, 0, 1):
                b.box((cx, cy + k * ch * .3, .0118), (cw, .0014, .0006), SS)                     # bus bars
        for k in (-1, 0, 1):
            pass
    for yy in (-.05, .1):
        b.box((0, yy, -.0175), (FW - .04, .03, .005), SS)                                       # back rails
    b.box((0, .03, -.025), (.08, .05, .02), BLK, bevel=.003)                                   # panel junction box
    b.cylinder((0, .03, -.035), (0, .03, -.045), .006, BLK, segments=10)
pj = pc + yl * .03 + n * -.045
SOLAR_CABLE_TOP = [pj, pj + Vector((0, .0, -.04)), Vector((0, -.07, 1.42)), Vector((0, -RP - .0055, 1.36))]

# ---------------------------------------------------------------------------------------------- logger / battery cabinet (back, -Y)
# V-008 (re-review all-step5): from the dock the robot sees this side; the slender mast left its vision rays nothing to
# land on (the original was a 1.5 m cabinet), so the mast was no longer labelled there. A solar-powered station carries its
# battery and data-logger cabinet under the panel: stainless body on stand-off rails from a pole clamp, inside the
# original footprint.
CW_, CH_, CD_ = .62, .78, .22
cz = .89
cy0 = -RP - .03                     # cabinet back face
cy = cy0 - CD_ / 2
b.box((0, -(PY0 + PY1) / 2, cz), (.14, .008, .66), GALV, bevel=.002)                                  # pole clamp plate
for z in (cz - .27, cz + .27):
    pole_ubolt(z, front=False, plate_y=-PY1, d=.009)
    b.box((0, (-PY1 + cy0) / 2, z), (.5, abs(cy0 + PY1) + .002, .04), GALV)                          # stand-off rails
b.box((0, cy, cz), (CW_, CD_, CH_), SS, bevel=.008)                                                      # body
yd = cy - CD_ / 2
b.box((0, yd - .006, cz), (CW_ - .04, .012, CH_ - .04), SS, bevel=.004)                                 # door
for z in (cz - CH_ / 2 + .12, cz + CH_ / 2 - .12):
    P.hinge(b, (-CW_ / 2 + .02, yd - .012, z), length=.08, r=.007, axis=(0, 0, 1), mat=SS)
b.box((CW_ / 2 - .07, yd - .02, cz), (.025, .02, .12), BLK, bevel=.004)                                # handle
for k in range(6):
    b.box((0, yd - .013, cz - .25 + k * .03), (.3, .004, .012), SS)                                    # louvre slots
P.text_plate(b, (0, yd - .013, cz + .22), (0, -1, 0), .22, .07, lines=2)                               # station label
b.box((0, cy - .02, cz + CH_ / 2 + .012), (CW_ + .04, CD_ + .06, .012), SS, bevel=.003)                 # rain hood
for x in (-.15, -.05, .05):
    b.cylinder((x, cy, cz - CH_ / 2), (x, cy, cz - CH_ / 2 - .03), .012, BLK, segments=12)            # cable glands

# ---------------------------------------------------------------------------------------------- junction box (front)
JX0, JX1, JZ0, JZ1 = -.15, .15, .85, 1.15
b.box((0, (PY0 + PY1) / 2, 1.0), (.36, .008, .34), GALV, bevel=.002)                    # backplate
for z in (.9, 1.1):
    pole_ubolt(z, front=True, plate_y=PY1, R=RBUN)
for dx in (-.11, .11):                                                                       # strut stand-off rails
    b.box((dx, PY1 + .015, 1.0), (.041, .03, .34), GALV, bevel=.002)
JB0 = PY1 + .03
b.box((0, JB0 + .075, 1.0), (.3, .15, .3), SS, bevel=.008)
for (cx_, cz_, sx_, sz_) in ((0, 1.0 - .146, .304, .012), (0, 1.0 + .146, .304, .012), (-.146, 1.0, .012, .304), (.146, 1.0, .012, .304)):
    b.box((cx_, JB0 + .1515, cz_), (sx_, .003, sz_), "rubber")                                 # lid gasket
b.box((0, JB0 + .161, 1.0), (.31, .016, .31), SS, bevel=.005)
b.box((0, JB0 + .171, 1.0), (.24, .006, .24), SS, bevel=.003)                                  # embossed stiffening panel
for dx in (-.13, .13):
    for dz in (-.13, .13):
        b.lathe([(.007, 0), (.0068, .002), (.0045, .0042), (0, .005)], SS, segments=14, base=(dx, JB0 + .169, 1.0 + dz), axis=(0, 1, 0))
P.nameplate(b, (0, JB0 + .174, 1.07), (0, 1, 0), w=.12, h=.04)
b.cylinder((.12, JB0 + .12, .85), (.12, JB0 + .12, .842), .008, SS, segments=6)                 # breather / drain
b.cylinder((.12, JB0 + .12, .842), (.12, JB0 + .12, .83), .005, SS, segments=10)
b.cylinder((.15, JB0 + .04, .9), (.165, JB0 + .04, .9), .004, SS, segments=8)                    # earth stud
P.hex_nut(b, (.155, JB0 + .04, .9), (1, 0, 0), .008, SS)
# sunshade canopy over the JB on the stand-off rails
ca_ = .15
with b.frame(rlib.frame_matrix((0, (PY1 + JB0 + .23) / 2, 1.192), z=(0, math.sin(ca_), math.cos(ca_)), x=(1, 0, 0))):
    b.box((0, 0, 0), (.36, .26, .003), SS, bevel=.0008)
    for k in (-1, 1):
        b.box((k * .1785, 0, -.014), (.003, .26, .028), SS)
    b.box((0, .1285, -.012), (.36, .003, .024), SS)
for dx in (-.1325, .1325):
    b.box((dx, PY1 + .015, 1.1875), (.004, .03, .045), SS)
for dx in (-.11, .11):                                                                       # mounting lugs to the rails
    for dz in (-.16, .16):
        b.box((dx, JB0 + .004, 1.0 + dz), (.05, .008, .03), SS)
        P.hex_nut(b, (dx, JB0 + .008, 1.0 + dz), (0, 1, 0), .008, SS)
GY = JB0 + .075
GX = [-.1, -.06, -.02, .02, .06, .1]
for gx in GX:
    P.cable_gland(b, (gx, GY, JZ0), (0, 0, -1), r=.0085 if gx != .02 else .012)

# ---------------------------------------------------------------------------------------------- cables down the pole back
RC = RP + .0055
def back(theta):
    t = math.radians(theta)
    return RC * math.cos(t), RC * math.sin(t)

ZL = .74                                         # drip loop level under the JB
runs = [  # (top path, back angle, side points around the pole, gland x)
    (ANEMO_CABLE_TOP, 340, [(.068, .012)], .1),
    (DET_CABLE[1], 315, [(.064, -.012), (.064, .035)], .06),
    (SOLAR_CABLE_TOP, 270, [(-.047, -.047), (-.066, .0), (-.052, .047)], -.02),
    (DET_CABLE[-1], 225, [(-.064, -.012), (-.064, .035)], -.06),
    (VANE_CABLE_TOP, 200, [(-.068, .012)], -.1),
]
for i, (top, ang, side, gx) in enumerate(runs):
    bx, by = back(ang)
    zjoin = top[-1].z - .05
    zs = .82 - .012 * i
    pts = list(top) + [Vector((bx, by, zjoin)), Vector((bx, by, zs))]
    for k, (sx_, sy_) in enumerate(side):
        pts.append(Vector((sx_, sy_, zs - .02 * (k + 1))))
    pts += [Vector((gx, GY, ZL)), Vector((gx, GY, JZ0 - .036))]
    cable(pts)
# band straps over the cable bundle (follow the pole, bulge over the cables on the back)
for z in (1.5, 1.25, 1.02):
    ring = []
    for k in range(0, 361, 10):
        t = math.radians(k)
        R = RC + .0075 if 185 <= k <= 355 else RP + .0012
        ring.append(Vector((R * math.cos(t), R * math.sin(t), z)))
    b.tube_path(ring, .0016, SS, bend_radius=.004, segments=4)
# cable ties on the crossarm runs
for x in (.22, .38, .52):
    t = (AX + .034 - x) / (AX + .034 - .09)
    cleat(x, AY - .01 * t, ZA + .03)
for x in (-.22, -.38, -.52):
    t = (x - (VX - .034)) / (-.09 - (VX - .034))
    cleat(x, AY - .01 * t, ZA + .03)

# field conduit: JB gland -> down -> into the concrete base, one stand-off clamp
CXg = .02
b.tube_path([Vector((CXg, GY, JZ0 - .036)), Vector((CXg, GY, .36)), Vector((CXg, .205, .29)), Vector((CXg, .205, .17))], .0125, GALV,
            bend_radius=.06, segments=12)
b.box((CXg, (RP + GY - .0125) / 2, .55), (.03, GY - .0125 - RP + .004, .004), GALV)
b.torus((CXg, GY, .55), (0, 0, 1), .0145, .002, GALV, segments=12, segments2=4)

# ---------------------------------------------------------------------------------------------- beacon on the pole top
zb = ZT + .008
b.cylinder((0, 0, zb), (0, 0, zb + .03), .05, BLK, segments=24)
b.cylinder((0, 0, zb + .03), (0, 0, zb + .04), .048, "painted_steel_red", segments=24)
zl = zb + .04
b.cylinder((0, 0, zl), (0, 0, zl + .065), .02, "emissive_white", segments=16)
b.lathe([(.042, 0), (.042, .06), (.036, .08), (.02, .09), (0, .092)], "glass", segments=24, base=(0, 0, zl))
for zz in (.012, .024, .036, .048):
    b.torus((0, 0, zl + zz), (0, 0, 1), .0422, .001, "glass", segments=24, segments2=4)
for k in range(3):
    a = 2 * math.pi * k / 3
    b.cylinder((.05 * math.cos(a), .05 * math.sin(a), zb + .015), (.054 * math.cos(a), .054 * math.sin(a), zb + .015), .004, SS, segments=8)
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    b.cylinder((.047 * math.cos(a), .047 * math.sin(a), zl), (.047 * math.cos(a), .047 * math.sin(a), zl + .09), .0035, SS, segments=6)
b.torus((0, 0, zl + .09), (0, 0, 1), .047, .0035, SS, segments=20, segments2=6)
for k in range(2):
    a = k * math.pi / 2
    b.cylinder((-.047 * math.cos(a), -.047 * math.sin(a), zl + .09), (.047 * math.cos(a), .047 * math.sin(a), zl + .09), .003, SS, segments=6)
b.cylinder((0, 0, zl + .088), (0, 0, zl + .1), .014, BLK, segments=12)

# ---------------------------------------------------------------------------------------------- finish
bm = b.bm
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
o = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
bmesh.ops.translate(bm, verts=bm.verts, vec=o)
P.finish(ASSET, b, {
    "semantic": "instrument_mast", "name": "Environmental mast", "scenario": "adnoc",
    "orientation": "crossarm along X (anemometer +X, wind vane -X), JB and detector windows face +Y, solar panel faces -Y (tilt 30 deg)",
    "pivot_offset_applied_m": [round(o.x, 4), round(o.y, 4), 0],
    "notes": "Galvanized pole on concrete base with anchor bolts and gussets; ultrasonic anemometer, wind vane, two gas detectors with splash guards, solar panel with battery/data-logger cabinet under it, stainless JB with glands, strapped cables, field conduit, beacon."},
    box=(1.5, .7, 2.1), diag=(0.0, 4.0), tris=(40000, 120000),
    colliders=[("base", (o.x, o.y, .075), (.5, .5, .25)), ("pole", (o.x, o.y, 1.1), (.12, .12, 1.8))],
    views=[("hero", Vector((o.x + 2.2, o.y + 3.0, 2.4)), Vector((o.x, o.y, 1.1)), 40),
           ("robot_front", Vector((o.x - 1.2, o.y + 3.2, 1.8)), Vector((o.x, o.y, 1.2)), 35),
           ("robot_rear", Vector((o.x + 1.5, o.y - 3.0, 1.8)), Vector((o.x, o.y, 1.2)), 35),
           ("close_top", Vector((o.x + .9, o.y + 1.3, 2.3)), Vector((o.x + .2, o.y + .05, 1.82)), 35),
           ("close_jb", Vector((o.x + .5, o.y + 1.1, 1.15)), Vector((o.x, o.y + .1, 1.05)), 35),
           ("close_back", Vector((o.x - .7, o.y - 1.3, 1.6)), Vector((o.x, o.y - .1, 1.35)), 35),
           ("close_base", Vector((o.x + .8, o.y + 1.0, .75)), Vector((o.x, o.y, .25)), 35)])
