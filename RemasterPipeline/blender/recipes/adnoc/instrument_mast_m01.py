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
    b.torus((0, 0, z), (0, 0, 1), R, d / 2, GALV, segments=20, segments2=6, arc=math.pi,
            start=math.pi if front else 0.0, xdir=(1, 0, 0))
    for k in (-1, 1):
        b.cylinder((k * R, 0, z), (k * R, plate_y + s * .018, z), d / 2, GALV, segments=8)
        P.hex_nut(b, (k * R, plate_y, z), (0, s, 0), d * 1.2, GALV)


def cable(pts, r=.0055):
    b.tube_path(pts, r, BLK, bend_radius=.03, segments=8)


# ---------------------------------------------------------------------------------------------- base
P.pedestal(b, 0, 0, .5, .5, .2, chamfer=.025)
ZB = P.base_plate(b, 0, 0, .2, .3, .3, t=.02, mat=GALV, bolt_d=.02, inset=.04, grout=.02)
ZT = 1.9
b.cylinder((0, 0, ZB), (0, 0, ZT), RP, GALV, segments=32)
b.cylinder((0, 0, ZT), (0, 0, ZT + .008), RP + .01, GALV, segments=32)            # pole cap plate
for k in range(4):                                                                  # gussets on the axes
    a = k * math.pi / 2
    vplate((0, 0, ZB), (math.cos(a), math.sin(a), 0), [(RP - .002, 0), (.13, 0), (.13, .012), (RP - .002, .12)], .008, GALV)
b.torus((0, 0, ZB + .004), (0, 0, 1), RP + .002, .004, GALV, segments=32, segments2=4)  # fillet weld
# earth boss on the plate + copper strap down the concrete
b.box((-.15 - .02, 0, ZB - .01), (.04, .04, .02), GALV)
P.hex_nut(b, (-.17, 0, ZB), (0, 0, 1), .012, GALV)
b.box((-.21, 0, .2 + .0015), (.08, .025, .003), "copper")
b.box((-.2515, 0, .075), (.003, .025, .25), "copper")

# ---------------------------------------------------------------------------------------------- crossarm (along X)
ZA = 1.72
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
zt = z1 + .12
for k in range(3):
    a = math.radians(90 + 120 * k)
    d = Vector((math.cos(a), math.sin(a), 0)); c = Vector((AX, AY, 0))
    p0 = c + d * .03 + Vector((0, 0, zt - .01)); p1 = c + d * .105 + Vector((0, 0, zt - .01))
    p2 = c + d * .105 + Vector((0, 0, zt + .075)); p3 = c + d * .088 + Vector((0, 0, zt + .075))
    b.tube_path([p0, p1, p2, p3], .0085, "painted_steel", bend_radius=.025, segments=10)
    b.cylinder(c + d * .093 + Vector((0, 0, zt + .075)), c + d * .062 + Vector((0, 0, zt + .075)), .0125, "painted_steel", segments=14)
    b.cylinder(c + d * .062 + Vector((0, 0, zt + .075)), c + d * .058 + Vector((0, 0, zt + .075)), .0105, BLK, segments=14)
# connector + cable from the body bottom
b.cylinder((AX + .034, AY, z1 + .005), (AX + .034, AY, z1 - .02), .009, SS, segments=10)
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
b.lathe([(0, 0), (.012, .006), (.018, .02), (.018, .05), (.006, .058), (0, .06)], SS, segments=16, base=hub - dv * .14, axis=-dv)
b.cylinder((VX - .034, AY, z1 + .005), (VX - .034, AY, z1 - .02), .009, SS, segments=10)
VANE_CABLE_TOP = [Vector((VX - .034, AY, z1 - .02)), Vector((VX - .034, AY, ZA + .036)), Vector((-.09, AY - .01, ZA + .036)),
                  Vector((-.09, .032, ZA + .036)), Vector((-.09, .032, ZA - .1))]

# ---------------------------------------------------------------------------------------------- gas detectors on a strut bar
ZS = 1.42
b.box((0, (PY0 + PY1) / 2, ZS), (.1, .008, .07), GALV, bevel=.002)
pole_ubolt(ZS, front=True, plate_y=PY1, d=.009)
SY = PY1 + .0205
b.box((0, SY, ZS), (.72, .041, .041), GALV, bevel=.003)                                 # 41x41 strut
for x in (-.36, .36):
    b.box((x + (.002 if x > 0 else -.002), SY, ZS), (.004, .041, .041), BLK)
DET_CABLE = {}
for sx in (-1, 1):
    x = sx * .27
    zc = ZS - .0205 - .045 - .055
    b.box((x, SY, ZS - .0205 - .0225), (.05, .01, .045), GALV)                          # drop bracket
    b.box((x, SY, zc + .055 + .0015), (.08, .05, .003), GALV)
    # Ex d housing (axis Y, window to the front)
    b.cylinder((x, SY - .03, zc), (x, SY + .055, zc), .055, "painted_steel_grey", segments=28)
    b.cylinder((x, SY + .055, zc), (x, SY + .075, zc), .058, "painted_steel_grey", segments=28)
    for k in range(12):
        a = 2 * math.pi * k / 12
        b.box((x + .058 * math.cos(a), SY + .065, zc + .058 * math.sin(a)), (.006, .016, .006), "painted_steel_grey")
    b.cylinder((x, SY + .075, zc), (x, SY + .077, zc), .036, "glass", segments=24)
    b.box((x, SY + .074, zc + .008), (.04, .002, .018), BLK)                                 # display behind glass
    b.cylinder((x + .022, SY + .075, zc - .02), (x + .022, SY + .079, zc - .02), .004, "emissive_white", segments=8)
    # sensor head + splash guard (pointing down)
    zb = zc - .055
    b.cylinder((x, SY + .01, zb + .01), (x, SY + .01, zb - .03), .026, SS, segments=20)
    b.lathe([(.024, 0), (.046, -.016), (.047, -.07), (.042, -.07), (.041, -.022), (.022, -.008)], BLK, segments=24,
            base=(x, SY + .01, zb - .02), caps=False)
    b.cylinder((x, SY + .01, zb - .03), (x, SY + .01, zb - .034), .02, BLK, segments=16)
    # cable gland on the side facing the pole
    gx = x - sx * .055
    P.cable_gland(b, (gx, SY, zc), (-sx, 0, 0), r=.008)
    DET_CABLE[sx] = [Vector((gx - sx * .036, SY, zc)), Vector((sx * .12, SY, zc)), Vector((sx * .075, .0, zc - .03))]
    P.nameplate(b, (x, SY - .0305, zc + .03), (0, -1, 0), w=.05, h=.025)

# ---------------------------------------------------------------------------------------------- solar panel (back, -Y)
n = Vector((0, -math.sin(math.radians(30)), math.cos(math.radians(30))))
pc = Vector((0, -.2, 1.56))
yl = n.cross(Vector((1, 0, 0)))
b.box((0, -(PY0 + PY1) / 2, 1.55), (.1, .008, .13), GALV, bevel=.002)
for z in (1.5, 1.6):
    pole_ubolt(z, front=False, plate_y=-PY1, d=.009)
for z, yb_end in ((1.52, None), (1.585, None)):
    b.box((0, -PY1 - .01, z), (.3, .02, .03), GALV)                                        # cross bar
for x in (-.12, .12):
    lo = pc + Vector((x, 0, 0)) + yl * -.05 + n * -.015
    hi = pc + Vector((x, 0, 0)) + yl * .1 + n * -.015
    b.box(((-PY1 - .02 + lo.y) / 2, 0, 0) and Vector((x, (-PY1 - .02 + lo.y) / 2, 1.52)), (.03, abs(lo.y + PY1 + .02), .006), GALV)
    b.box((x, lo.y, (1.52 + lo.z) / 2), (.03, .006, abs(lo.z - 1.52) + .006), GALV)
    b.box((x, (-PY1 - .02 + hi.y) / 2, 1.585), (.03, abs(hi.y + PY1 + .02), .006), GALV)
    b.box((x, hi.y, (1.585 + hi.z) / 2), (.03, .006, abs(hi.z - 1.585) + .006), GALV)
with b.frame(rlib.frame_matrix(pc, z=n, x=(1, 0, 0))):
    b.box((0, 0, 0), (.42, .3, .03), SS, bevel=.003)                                           # aluminium frame
    b.box((0, 0, .0152), (.39, .27, .002), "glass")
    for i in range(1, 6):
        b.box((-.195 + .39 * i / 6, 0, .0164), (.002, .27, .0005), SS)
    for j in range(1, 4):
        b.box((0, -.135 + .27 * j / 4, .0164), (.39, .002, .0005), SS)
    b.box((0, -.06, -.025), (.08, .05, .02), BLK, bevel=.003)                              # panel junction box
    b.cylinder((0, -.085, -.025), (0, -.1, -.025), .006, BLK, segments=8)
pj = pc + yl * -.1 + n * -.025
SOLAR_CABLE_TOP = [pj, pj + Vector((0, .0, -.04)), Vector((0, -.07, 1.42)), Vector((0, -RP - .0055, 1.36))]

# ---------------------------------------------------------------------------------------------- junction box (front)
JX0, JX1, JZ0, JZ1 = -.15, .15, .85, 1.15
b.box((0, (PY0 + PY1) / 2, 1.0), (.36, .008, .34), GALV, bevel=.002)                    # backplate
for z in (.9, 1.1):
    pole_ubolt(z, front=True, plate_y=PY1)
b.box((0, PY1 + .075, 1.0), (.3, .15, .3), SS, bevel=.008)
b.box((0, PY1 + .158, 1.0), (.31, .016, .31), SS, bevel=.005)
for dx in (-.13, .13):
    for dz in (-.13, .13):
        b.cylinder((dx, PY1 + .166, 1.0 + dz), (dx, PY1 + .172, 1.0 + dz), .007, SS, segments=6)
P.nameplate(b, (0, PY1 + .166, 1.09), (0, 1, 0), w=.12, h=.04)
for dx in (-.165, .165):                                                                     # mounting feet
    b.box((dx, PY1 + .006, 1.0), (.03, .012, .28), SS)
GY = PY1 + .075
GX = [-.1, -.06, -.02, .02, .06, .1]
for gx in GX:
    P.cable_gland(b, (gx, GY, JZ0), (0, 0, -1), r=.0085 if gx != .02 else .012)

# ---------------------------------------------------------------------------------------------- cables down the pole back
RC = RP + .0055
def back(theta):
    t = math.radians(theta)
    return RC * math.cos(t), RC * math.sin(t)

ZL = .74                                         # drip loop level under the JB
runs = [  # (top path, back angle, side point, gland x)
    (ANEMO_CABLE_TOP, 340, (.066, .012), .1),
    (DET_CABLE[1], 315, (.06, .03), .06),
    (SOLAR_CABLE_TOP, 270, (-.05, .04), -.02),
    (DET_CABLE[-1], 225, (-.06, .03), -.06),
    (VANE_CABLE_TOP, 200, (-.066, .012), -.1),
]
for i, (top, ang, side, gx) in enumerate(runs):
    bx, by = back(ang)
    zjoin = top[-1].z - .05
    pts = list(top) + [Vector((bx, by, zjoin)), Vector((bx, by, .82 - .012 * i)), Vector((side[0], side[1], .78 - .01 * i)),
                       Vector((gx, GY, ZL)), Vector((gx, GY, JZ0 - .036))]
    cable(pts)
# band straps over the cable bundle (follow the pole, bulge over the cables on the back)
for z in (1.62, 1.33, 1.2, .95):
    ring = []
    for k in range(0, 361, 10):
        t = math.radians(k)
        R = RC + .0075 if 185 <= k <= 355 else RP + .0012
        ring.append(Vector((R * math.cos(t), R * math.sin(t), z)))
    b.tube_path(ring, .0016, SS, bend_radius=.004, segments=4)
# cable ties on the crossarm runs
for x in (.3, .45, -.3, -.45):
    b.box((x, AY, ZA + .033), (.006, .064, .006), BLK)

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
    "notes": "Galvanized pole on concrete base with anchor bolts and gussets; ultrasonic anemometer, wind vane, two gas detectors with splash guards, solar panel, stainless JB with glands, strapped cables, field conduit, beacon."},
    box=(1.5, .7, 2.1), diag=(0.0, 4.0), tris=(10000, 120000),
    colliders=[("base", (o.x, o.y, .075), (.5, .5, .25)), ("pole", (o.x, o.y, 1.1), (.12, .12, 1.8))],
    views=[("hero", Vector((o.x + 2.2, o.y + 3.0, 2.4)), Vector((o.x, o.y, 1.1)), 40),
           ("robot_front", Vector((o.x - 1.2, o.y + 3.2, 1.8)), Vector((o.x, o.y, 1.2)), 35),
           ("robot_rear", Vector((o.x + 1.5, o.y - 3.0, 1.8)), Vector((o.x, o.y, 1.2)), 35),
           ("close_top", Vector((o.x + .9, o.y + 1.3, 2.3)), Vector((o.x + .2, o.y + .05, 1.82)), 35),
           ("close_jb", Vector((o.x + .5, o.y + 1.1, 1.15)), Vector((o.x, o.y + .1, 1.05)), 35),
           ("close_back", Vector((o.x - .7, o.y - 1.3, 1.6)), Vector((o.x, o.y - .1, 1.35)), 35),
           ("close_base", Vector((o.x + .8, o.y + 1.0, .75)), Vector((o.x, o.y, .25)), 35)])
