"""cd.training_tower_t2 - "Training tower" TOWER-T2: five-storey reinforced-concrete fire drill tower with an external
steel stair, walkway balconies, rescue ledges, steel shutters, dry riser with breeching inlet, training beacon
(fictional; the S-C07 "DRILL TOWER" sign board is left blank for the signage pipeline).

Upgrade-in-place visual for catalogue object TOWER-T2 (original mesh TrainingTower, scene pos (30.0, 0.23, 26.0), yaw 0,
mesh collider kept on the original). Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw 0.
  Blender +X = scene +x (east), +Y = scene +z (north), +Z up; pivot = original pivot (NOT the footprint centre: the
  original mesh spans x -4.6..5.85).
Original bounds (Blender axes): x -4.6..5.85, y -3.93..3.90, z 0..18.06 (10.45 x 7.83 x 18.06, diag 22.29, class 9-30).
Facts kept: tower core x -4.2..4.2, y -3.5..3.5 with the external stair on the EAST (x 4.2..5.85) as in the original;
window columns, floor levels (0.7 + 3.5 n) and rescue ledges on the SOUTH face as in the original; the robot lands
south-west (local (-7.04, -9.49)) and aims at the ground-floor west window of the south face (-2.34, -3.67, 1.94);
the training-beacon supply box sits beside that window (beacon on the SW corner column under the parapet top);
sign board S-C07 on the south face (blank, 2.4 x 0.6).

Height budget: nothing above 18.0 m (parapet coping); roof access is a caged ladder from the top walkway (no
roof-level railing, which would exceed the original height).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "cd.training_tower_t2"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
CON, REN, KERB, GREY, GALV, SS, BLK, YEL, RED, GRAT = ("concrete", "plaster_render", "concrete_kerb", "painted_steel_grey",
                                                       "galvanized_steel", "brushed_steel", "black_plastic", "painted_steel_yellow",
                                                       "painted_steel_red", "steel_grating")
XW, XE, YS, YN = -4.2, 4.2, -3.5, 3.5          # outer wall faces
T = .25                                        # wall thickness
LV = [.7, 4.2, 7.7, 11.2, 14.7]                # floor levels (ground floor on the podium)
ZR, ZP, ZC = 17.45, 17.95, 18.0                # roof slab top, parapet top, coping top
SOUTH_COLS = [(-3.15, -1.75), (1.05, 2.45)]    # south window columns (original positions)


def wall(axis, n0, n1, u0, u1, z0, z1, openings, mat):
    """Solid wall slab with rectangular openings (ua, ub, za, zb), built from boxes (piers/spandrels)."""
    us = sorted({u0, u1} | {min(max(o[0], u0), u1) for o in openings} | {min(max(o[1], u0), u1) for o in openings})
    for a, c in zip(us, us[1:]):
        if c - a < 1e-4:
            continue
        m = (a + c) / 2
        holes = sorted([(o[2], o[3]) for o in openings if o[0] < m < o[1]])
        z = z0
        spans = []
        for za, zb in holes:
            if za > z:
                spans.append((z, min(za, z1)))
            z = max(z, zb)
        if z < z1:
            spans.append((z, z1))
        for za, zb in spans:
            if zb - za < 1e-4:
                continue
            if axis == "x":
                b.box((m, (n0 + n1) / 2, (za + zb) / 2), (c - a, n1 - n0, zb - za), mat)
            else:
                b.box(((n0 + n1) / 2, m, (za + zb) / 2), (n1 - n0, c - a, zb - za), mat)


def opening_frame(axis, n0, n1, ua, ub, za, zb, mat=GREY, w=.05, t=.008):
    """Steel angle frame lining an opening (jambs, head, sill)."""
    d = n1 - n0 + .01
    nc = (n0 + n1) / 2
    for u in (ua + t / 2, ub - t / 2):
        c = (u, nc, (za + zb) / 2) if axis == "x" else (nc, u, (za + zb) / 2)
        s = (t, d, zb - za) if axis == "x" else (d, t, zb - za)
        b.box(c, s, mat)
    for z in (za + t / 2, zb - t / 2):
        c = ((ua + ub) / 2, nc, z) if axis == "x" else (nc, (ua + ub) / 2, z)
        s = (ub - ua, d, t) if axis == "x" else (d, ub - ua, t)
        b.box(c, s, mat)
    # outer lip of the angle
    no = n0 if (n0 < 0) else n1
    sgn = -1 if n0 < 0 else 1
    for u in (ua - w / 2 + .004, ub + w / 2 - .004):
        c = (u, no + sgn * .004, (za + zb) / 2) if axis == "x" else (no + sgn * .004, u, (za + zb) / 2)
        s = (w, .008, zb - za + 2 * w - .008) if axis == "x" else (.008, w, zb - za + 2 * w - .008)
        b.box(c, s, mat)
    for z in (za - w / 2 + .004, zb + w / 2 - .004):
        c = ((ua + ub) / 2, no + sgn * .004, z) if axis == "x" else (no + sgn * .004, (ua + ub) / 2, z)
        s = (ub - ua + 2 * w - .008, .008, w) if axis == "x" else (.008, ub - ua + 2 * w - .008, w)
        b.box(c, s, mat)


# ---------------------------------------------------------------------------------------------- podium + structure
b.box((0, 0, (.7 - .03) / 2), (8.7, 7.3, .73), CON, bevel=.03)
for z in (.25, .5):                                                                       # board-formed lift lines
    for s in (-1, 1):
        b.box((0, s * 3.651, z), (8.6, .004, .012), CON)
        b.box((s * 4.351, 0, z), (.004, 7.2, .012), CON)
south_open = [(ua, ub, L + .17, L + 2.13) for L in LV for (ua, ub) in SOUTH_COLS]
west_open = [(-.6, .6, L + .9, L + 2.1) for L in LV]
north_open = [(-.3, .3, L + 1.5, L + 2.1) for L in LV]
east_open = [(0.0, .9, L, L + 2.1) for L in LV]
wall("x", YS, YS + T, XW, XE, .7, ZP, south_open, REN)
wall("x", YN - T, YN, XW, XE, .7, ZP, north_open, REN)
wall("y", XW, XW + T, YS, YN, .7, ZP, west_open, REN)
wall("y", XE - T, XE, YS, YN, .7, ZP, east_open, REN)
for (ua, ub, za, zb) in south_open:
    opening_frame("x", YS, YS + T, ua, ub, za, zb)
for (ua, ub, za, zb) in west_open:
    opening_frame("y", XW, XW + T, ua, ub, za, zb)
for (ua, ub, za, zb) in east_open:
    opening_frame("y", XE - T, XE, ua, ub, za, zb)
# corner columns (exposed RC frame), floor-edge bands, roof band, coping
for sx in (-1, 1):
    for sy in (-1, 1):
        b.box((sx * 4.05, sy * 3.35, (.7 + ZP) / 2), (.4, .4, ZP - .7), CON, bevel=.012)
for L in LV[1:] + [ZR - .02]:
    z0, z1 = L - .22, L + .13
    for sy in (-1, 1):
        b.box((0, sy * 3.395, (z0 + z1) / 2), (7.7, .29, z1 - z0), CON, bevel=.008)
    b.box((-3.995, 0, (z0 + z1) / 2), (.29, 6.3, z1 - z0), CON, bevel=.008)
    for (y0, y1) in ((-3.15, -.05), (.95, 3.15)):
        b.box((3.995, (y0 + y1) / 2, (z0 + z1) / 2), (.29, y1 - y0, z1 - z0), CON, bevel=.008)
for sy in (-1, 1):
    b.box((0, sy * 3.4, ZC - .025), (8.56, .36, .05), KERB, bevel=.008)
for sx in (-1, 1):
    b.box((sx * 4.1, 0, ZC - .025), (.36, 6.44, .05), KERB, bevel=.008)
# floor slabs, roof slab, interior cross walls with door openings
for L in LV[1:]:
    b.box((0, 0, L - .1), (7.9, 6.5, .2), CON)
b.box((0, 0, ZR - .125), (7.9, 6.5, .25), CON)
for L in LV:
    top = (ZR - .25) if L == LV[-1] else (L + 3.3)
    wall("x", .45, .65, XW + T, XE - T, L, top, [(-.5, .5, L, L + 2.1)], CON)
# rescue ledges under the south windows (steel edge angle) + rope anchor plates
for L in LV:
    for (ua, ub) in SOUTH_COLS:
        b.box(((ua + ub) / 2, -3.69, L + .085), (ub - ua + .36, .38, .13), CON, bevel=.01)
        b.angle(((ua + ub) / 2 + (ub - ua + .36) / 2, -3.885, L + .02), ((ua + ub) / 2 - (ub - ua + .36) / 2, -3.885, L + .02), .05, .006, GALV,
                up=(0, 0, 1))                                                                      # edge angle, leg turned inwards
        if L > 1:
            ap = V((ub + .25, YS - .0, L + 1.0))
            b.box(ap + V((0, -.006, 0)), (.1, .012, .16), GALV, bevel=.002)
            for dz in (-.05, .05):
                P.hex_nut(b, ap + V((0, -.012, dz)), (0, -1, 0), .012, GALV)
            b.torus(ap + V((0, -.035, 0)), (1, 0, 0), .03, .007, GALV, segments=16, segments2=6)
            b.box(ap + V((0, -.02, 0)), (.03, .02, .04), GALV)

# ---------------------------------------------------------------------------------------------- steel shutters
SH_W, SH_H = .7, 1.96


def shutter(ua, ub, L, side, state):
    """Steel window shutter leaf on the south face. side -1 = hinged at ua, +1 = at ub. state 'open' = folded flat
    against the wall beside the opening, 'closed' = in the opening (inset)."""
    hz0 = L + .17
    hx = ua if side < 0 else ub
    if state == "open":
        x0, x1 = (hx - SH_W, hx) if side < 0 else (hx, hx + SH_W)
        y = YS - .028
        b.box(((x0 + x1) / 2, y, hz0 + SH_H / 2), (SH_W - .01, .016, SH_H - .01), GREY, bevel=.003)
        for z in (hz0 + .5, hz0 + 1.45):
            b.box(((x0 + x1) / 2, y - .012, z), (SH_W - .08, .01, .05), GREY)
        b.box((x0 + .08 if side > 0 else x1 - .08, y - .014, hz0 + SH_H / 2), (.03, .012, .3), GALV)       # drop-bolt keep
    else:
        x0, x1 = (ua, ua + (ub - ua) / 2) if side < 0 else (ua + (ub - ua) / 2, ub)
        y = YS + .06
        b.box(((x0 + x1) / 2, y, hz0 + SH_H / 2), (x1 - x0 - .012, .016, SH_H - .012), GREY, bevel=.003)
        for z in (hz0 + .5, hz0 + 1.45):
            b.box(((x0 + x1) / 2, y - .013, z), (x1 - x0 - .08, .01, .05), GREY)
    for z in (hz0 + .2, hz0 + SH_H / 2, hz0 + SH_H - .2):
        P.hinge(b, (hx, YS - .02, z), length=.12, r=.012, axis=(0, 0, 1), mat=GALV)
        b.box((hx - side * .03, YS - .008, z), (.07, .016, .1), GALV)


for (i, L) in enumerate(LV):
    for ci, (ua, ub) in enumerate(SOUTH_COLS):
        state = {1: ("open", "closed"), 2: ("open", "open"), 4: ("closed", "open")}.get(i)
        if not state:
            continue
        for side in (-1, 1):
            shutter(ua, ub, L, side, state[ci])

# ---------------------------------------------------------------------------------------------- north vents, roof
for (ua, ub, za, zb) in north_open:
    P.louvre(b, ((ua + ub) / 2, YN, (za + zb) / 2), (0, 1, 0), ub - ua + .1, zb - za + .1, mat=GREY, pitch=.05, depth=.04, frame=.04)
for (ua, ub, za, zb) in west_open:
    b.box((XW - .04, (ua + ub) / 2, za - .03), (.12, ub - ua + .1, .06), CON, bevel=.01)                         # west sills
# parapet: inside anchor eyes, scupper + downpipe (north-east)
for (x, y, n) in ((-2.5, YS + T, (0, 1, 0)), (2.5, YS + T, (0, 1, 0)), (-2.5, YN - T, (0, -1, 0)), (2.5, YN - T, (0, -1, 0))):
    P.eye_bolt(b, (x, y, ZR + .3), n, .024)
b.box((3.4, YN - .05, ZR + .06), (.25, .4, .12), GALV)                                              # scupper
b.box((3.4, YN + .1, ZR - .05), (.22, .14, .2), GALV, bevel=.01)                                     # rainwater head
DPX = 3.4
b.cylinder((DPX, YN + .1, ZR - .15), (DPX, YN + .1, .95), .05, GALV, segments=20)
P.route(b, [(DPX, YN + .1, .95), (DPX, YN + .1, .82), (DPX, YN + .25, .76)], r=.05, mat=GALV, welds=False)
for z in [1.5 + 2.2 * k for k in range(8)]:
    b.torus((DPX, YN + .1, z), (0, 0, 1), .052, .006, GALV, segments=20, segments2=4)
    b.box((DPX, YN + .03, z), (.03, .06, .02), GALV)

# roof hatch (internal stair) and roof drain gratings
b.box((-2.4, 1.6, ZR + .15), (1.0, 1.0, .3), CON, bevel=.02)                                         # upstand
b.box((-2.4, 1.6, ZR + .32), (1.04, 1.04, .04), GREY, bevel=.006)                                    # lid
for k in (-1, 1):
    b.box((-2.4 + k * .3, 1.6, ZR + .345), (.04, .96, .01), GREY)
P.hinge(b, (-2.4, 2.13, ZR + .32), length=.6, r=.012, axis=(1, 0, 0), mat=GALV, knuckles=5)
b.box((-2.4, 1.07, ZR + .3), (.12, .03, .03), GALV)                                                   # hasp
for (x, y) in ((3.2, 2.6), (-3.2, -2.6)):
    b.box((x, y, ZR + .005), (.3, .3, .01), GALV)
    for k in range(6):
        b.box((x - .125 + k * .05, y, ZR + .012), (.012, .26, .006), BLK)
# lightning protection: conductor tape round the coping, down the north-west corner to a test clamp
for sy in (-1, 1):
    b.box((0, sy * 3.4, ZC + .0015), (8.3, .025, .003), GALV)
for sx in (-1, 1):
    b.box((sx * 4.1, 0, ZC + .0015), (.025, 6.8, .003), GALV)
for k in range(9):
    for sy in (-1, 1):
        b.box((-4.0 + k * 1.0, sy * 3.4, ZC + .004), (.04, .04, .006), BLK)
b.box((-4.2515, 3.35, (1.7 + ZC) / 2), (.003, .025, ZC - 1.7), GALV)
b.box((-4.2515, 3.35, .7 + .5), (.003, .025, .9), GALV)
b.box((-4.265, 3.35, 1.6), (.03, .06, .1), GALV, bevel=.004)                                        # test clamp
for z in [2.5 + 1.5 * k for k in range(11)]:
    b.box((-4.256, 3.35, z), (.012, .045, .03), BLK)

# ---------------------------------------------------------------------------------------------- sign board S-C07 (blank)
P.text_plate(b, (-.35, YS - .02, 12.5), (0, -1, 0), 2.4, .6, lines=2, border_mat=RED, t=.006)
for x in (-1.4, .7):
    b.box((x, YS - .01, 12.5), (.05, .02, .5), GALV)

# ---------------------------------------------------------------------------------------------- training beacon + supply box
with b.frame(P.wall_frame((-3.55, YS, 1.62), (0, -1, 0))):
    b.box((0, 0, .075), (.32, .42, .15), SS, bevel=.008)
    b.box((0, 0, .153), (.29, .39, .006), SS, bevel=.003)
    for y in (-.13, .13):
        P.hinge(b, (-.15, y, .15), length=.07, r=.006, axis=(0, 1, 0), mat=SS)
    b.box((.02, .08, .157), (.16, .09, .002), BLK)
    b.box((.02, .08, .158), (.14, .07, .001), "glass")
    for k, m_ in enumerate((YEL, "emissive_white", RED)):
        b.cylinder((-.06 + k * .04, -.03, .156), (-.06 + k * .04, -.03, .162), .009, m_, segments=12)
    b.cylinder((.11, -.1, .156), (.11, -.1, .166), .012, BLK, segments=16)
    P.text_plate(b, (0, -.13, .156), (0, 0, 1), .16, .05, up=(0, 1, 0), lines=2, screws=False)
    P.warning_sign(b, (-.06, .15, .156), (0, 0, 1), size=.07, up=(0, 1, 0), kind="electric")
    P.cable_gland(b, (.07, .21, .07), (0, 1, 0), r=.01)
CX_, CY_ = -3.97, YS - .07
b.tube_path([(-3.48, YS - .07, 1.83 + .036), (-3.48, YS - .07, 1.95), (CX_ + .02, CY_, 2.05), (CX_, CY_, 2.2), (CX_, CY_, 17.5)], .012, GALV,
            bend_radius=.1, segments=10)
for z in [2.8 + 1.6 * k for k in range(10)]:
    b.torus((CX_, CY_, z), (0, 0, 1), .014, .003, GALV, segments=12, segments2=4)
    b.box((CX_, CY_ + .022, z), (.04, .03, .015), GALV)
bc = V((-4.05, YS - .05 - .15, 17.62))                                                               # beacon on a bracket
b.box((bc.x, YS - .1, bc.z - .06), (.16, .1, .012), GALV)
for x in (-.06, .06):
    b.box((bc.x + x, YS - .1, bc.z - .1), (.012, .1, .08), GALV)
b.box((bc.x, bc.y, bc.z - .045), (.18, .18, .012), GALV)
b.cylinder((bc.x, bc.y, bc.z - .04), (bc.x, bc.y, bc.z + .01), .075, BLK, segments=32)
b.lathe([(.068, 0), (.068, .16), (.06, .185), (0, .195)], YEL, segments=32, base=(bc.x, bc.y, bc.z + .01))
b.cylinder((bc.x, bc.y, bc.z + .02), (bc.x, bc.y, bc.z + .12), .02, "emissive_white", segments=12)
b.tube_path([(CX_, CY_, 17.5), (CX_, CY_, 17.56), (bc.x, bc.y + .03, bc.z - .04)], .008, BLK, bend_radius=.03, segments=8)

# ---------------------------------------------------------------------------------------------- dry riser (west face)
RX, RY = -4.33, -2.7
RR = P.OD[4] / 2
b.box((RX, RY, .7 + .01), (.2, .2, .02), GALV)                                                        # base support on the podium
b.cylinder((RX, RY, .72), (RX, RY, .8), RR * 1.25, RED, segments=24)
b.cylinder((RX, RY, .8), (RX, RY, LV[-1] + 1.0), RR, RED, segments=32)
b.lathe([(RR, 0), (RR * 1.1, .02), (RR * .5, .06), (0, .065)], RED, segments=24, base=(RX, RY, LV[-1] + 1.0))   # top cap / air valve
b.cylinder((RX, RY, LV[-1] + 1.065), (RX, RY, LV[-1] + 1.1), .012, SS, segments=10)
# breeching inlet: header across the riser, two 65 mm inlets facing west with caps and chains, drain valve
ZI = 1.05
b.cylinder((RX, RY - .2, ZI), (RX, RY + .2, ZI), RR * .85, RED, segments=24)
for dy in (-.13, .13):
    p0 = V((RX, RY + dy, ZI))
    b.cylinder(p0, p0 + V((-.09, 0, 0)), .04, RED, segments=24)
    b.cylinder(p0 + V((-.09, 0, 0)), p0 + V((-.12, 0, 0)), .052, RED, segments=24)                     # non-return body
    b.cylinder(p0 + V((-.12, 0, 0)), p0 + V((-.15, 0, 0)), .038, SS, segments=24)
    b.lathe([(.045, 0), (.046, .022), (.04, .03), (0, .032)], YEL, segments=24, base=p0 + V((-.15, 0, 0)), axis=(-1, 0, 0))
    P.chain(b, p0 + V((-.165, 0, -.05)), V((RX - .02, RY + dy * 1.4, ZI - .12)), sag=.03, link=.02, wire=.0022)
    b.torus(p0 + V((-.16, 0, -.048)), (0, 1, 0), .007, .002, YEL, segments=10, segments2=4)
for dz in (-.05, .05):
    b.box((XW - .03, RY, ZI + dz * 4), (.06, .1, .04), GALV)
b.cylinder((RX, RY, .86), (RX - .1, RY, .86), .015, SS, segments=10)                                   # drain valve
b.box((RX - .1, RY, .86), (.04, .04, .04), SS, bevel=.004)
b.box((RX - .1, RY + .03, .88), (.012, .07, .008), RED)
P.text_plate(b, (XW - .0, RY + .45, 1.2), (-1, 0, 0), .4, .25, lines=2, border_mat=RED)              # inlet sign (blank)
# riser brackets + landing valves (65 mm) at each upper floor
for z in (2.6, 6.1, 9.6, 13.1):
    b.torus((RX, RY, z), (0, 0, 1), RR + .004, .006, GALV, segments=24, segments2=4)
    b.box(((RX + XW) / 2, RY, z), (abs(XW - RX) - .03, .05, .04), GALV)
    b.box((XW - .006, RY, z), (.012, .12, .12), GALV)
for L in LV[1:]:
    zl = L + .9
    p0 = V((RX, RY + RR - .01, zl))
    b.cylinder(p0, p0 + V((0, .07, 0)), .036, RED, segments=24)                                         # branch (tee)
    b.cylinder(p0 + V((0, .06, 0)), p0 + V((0, .075, 0)), .05, RED, segments=24)                        # flange
    vc = p0 + V((0, .13, 0))
    b.lathe([(.0, -.06), (.04, -.055), (.058, -.02), (.058, .02), (.04, .055), (0, .06)], RED, segments=24, base=vc)   # valve body
    b.cylinder(vc + V((0, 0, .055)), vc + V((0, 0, .14)), .022, RED, segments=16)                       # bonnet
    P.handwheel(b, vc + V((0, 0, .15)), (0, 0, 1), .15)
    d = V((-.6, 0, -.8)).normalized()                                                                   # outlet: down and out
    o = vc + d * .04
    b.cylinder(o, o + d * .07, .034, RED, segments=24)
    b.cylinder(o + d * .07, o + d * .1, .042, SS, segments=24)
    b.lathe([(.045, 0), (.046, .02), (.04, .028), (0, .03)], YEL, segments=24, base=o + d * .1, axis=d)

# ---------------------------------------------------------------------------------------------- external stair (east)
XI0, XI1 = XE + .05, 4.88                      # walkway lane (against the wall)
XO0, XO1 = 4.90, 5.62                          # flight lane
XC = 5.70                                      # outer column line
YL0, YL1 = 3.3, 3.85                           # end landings |y|
CY_LIST = (-3.70, 0.0, 3.70)
TOPC = LV[-1] + 1.1
for y in CY_LIST:                                                                                     # columns on pad footings
    b.box((XC, y, .03), (.3, .3, .12), CON, bevel=.02)
    b.box((XC, y, .1), (.24, .24, .02), GALV)
    for i_ in (-1, 1):
        for j_ in (-1, 1):
            P.anchor_bolt(b, (XC + i_ * .085, y + j_ * .085, .11), .018)
    b.box((XC, y, (.11 + TOPC) / 2), (.14, .14, TOPC - .11), GALV, bevel=.008)
    b.box((XC, y, TOPC + .005), (.16, .16, .01), GALV)


def level(L, south, north, bridge=None):
    """Walkway (inner lane) at level L + end landings in the flight lane, edge channels, transverse beams."""
    zt = L
    b.box(((XI0 + XI1) / 2, 0, zt - .02), (XI1 - XI0, 2 * YL1, .04), GRAT)
    b.channel((XI1, -YL1, zt - .1), (XI1, YL1, zt - .1), .15, .065, .007, GALV, up=(0, 0, 1))
    b.angle((XI0, YL1, zt - .045), (XI0, -YL1, zt - .045), .06, .006, GALV, up=(0, 0, 1))
    spans = []
    if south:
        spans.append((-YL1, -YL0))
    if north:
        spans.append((YL0, YL1))
    if bridge:
        spans.append(bridge)
    for (y0, y1) in spans:
        b.box(((XO0 + XO1) / 2 - .01, (y0 + y1) / 2, zt - .02), (XO1 - XO0 + .02, y1 - y0, .04), GRAT)
        b.channel((XO1, y0, zt - .1), (XO1, y1, zt - .1), .15, .065, .007, GALV, up=(0, 0, 1))
    for y in CY_LIST:
        b.i_beam((XE, y, zt - .115), (XC - .07, y, zt - .115), .15, .1, .007, .01, GALV)
        b.box((XE + .006, y, zt - .115), (.012, .16, .22), GALV)                                       # wall plate
        for dz in (-.06, .06):
            for dy in (-.05, .05):
                P.hex_nut(b, (XE + .012, y + dy, zt - .115 + dz), (1, 0, 0), .016, GALV)
    # guard rails: walkway edge between the landings, landing outer/end edges
    rails = [[(XI1 - .02, -YL0, zt), (XI1 - .02, YL0, zt)]]
    for (y0, y1) in spans:
        if (y0, y1) == bridge:
            continue
        ye = y0 if y0 < 0 else y1
        rails.append([(XI0 + .03, ye - (.0 if y0 < 0 else .0), zt), (XO1 - .02, ye, zt), (XO1 - .02, y1 if y0 < 0 else y0, zt)])
    for pts in rails:
        P.rail_posts(b, [(x, y + (.025 if y < -3.8 else -.025 if y > 3.8 else 0), z) for x, y, z in pts], height=1.05, mat=YEL,
                     r=.0211, post_every=1.6, toe_mat=YEL)


def flight(L0, L1):
    """Straight steel flight in the flight lane rising +Y from the south landing (y -YL0) to the north one (y +YL0)."""
    rise = L1 - L0
    n = max(2, round(rise / .175))
    rz = rise / n
    g = 2 * YL0 / (n - 1)
    w = XO1 - XO0
    for x, sgn in ((XO0 + .004, 1), (XO1 - .004, -1)):
        a = V((x, -YL0, L0 + rz / 2 - .07)); c = V((x, YL0, L1 - rz / 2 - .07))                    # stringer follows the nosing line
        if sgn > 0:                                                                                  # toes turned inwards
            b.channel(a, c, .2, .075, .008, GALV, up=(0, 0, 1))
        else:
            b.channel(c, a, .2, .075, .008, GALV, up=(0, 0, 1))
    for k in range(1, n):
        z = L0 + k * rz
        y = -YL0 + (k - .5) * g
        b.box(((XO0 + XO1) / 2, y, z - .015), (w - .02, g + .02, .03), GRAT)
        b.box(((XO0 + XO1) / 2, y + g / 2, z - .015), (w - .02, .035, .03), YEL)                        # nosing
        for x in (XO0 + .012, XO1 - .012):
            b.box((x, y, z - .05), (.008, g * .9, .06), GALV)                                            # tread end plates
    for x in (XO0 + .03, XO1 - .03):
        P.rail_posts(b, [(x, -YL0 + .15, L0 + rz), (x, YL0 - .15, L1 - rz * .5)], height=.95, mat=YEL, r=.0211, post_every=2.2,
                     toe=False)


for i, L in enumerate(LV):
    level(L, south=i < len(LV) - 1, north=i > 0, bridge=(1.3, 1.8) if i == 0 else None)
for L0, L1 in zip(LV, LV[1:]):
    flight(L0, L1)
# grade steps to the ground-floor walkway (flight lane, descending north from the bridge landing)
for k in range(4):
    z = .7 - (k + 1) * .175 + .175
    y = 1.8 + (k + .5) * .25
    b.box(((XO0 + XO1) / 2, y, z - .015), (XO1 - XO0 - .02, .27, .03), GRAT)
    b.box(((XO0 + XO1) / 2, y - .125, z - .015), (XO1 - XO0 - .02, .035, .03), YEL)
for x in (XO0 + .004, XO1 - .004):
    b.box((x, 2.3, .4), (.012, 1.1, .2), GALV, rot=Euler((-.6, 0, 0)))
    b.box((x, 2.85, .04), (.1, .12, .02), GALV)
    P.anchor_bolt(b, (x, 2.85, .05), .016)
P.rail_posts(b, [(XO1 - .03, 1.85, .7), (XO1 - .03, 2.75, .15)], height=.95, mat=YEL, r=.0211, toe=False)
# east doors (steel, closed) at every level
for L in LV:
    b.box((XE - .12, .45, L + 1.05), (.04, .88, 2.08), GREY, bevel=.004)
    b.box((XE - .1, .45, L + .15), (.008, .8, .25), SS)                                                   # kick plate
    b.box((XE - .095, .8, L + 1.05), (.03, .03, .12), BLK, bevel=.006)                                    # handle
    for z in (L + .25, L + 1.05, L + 1.85):
        P.hinge(b, (XE - .09, .03, z), length=.12, r=.01, axis=(0, 0, 1), mat=GALV)
# roof access ladder from the top walkway over the parapet
P.ladder(b, (XE + .2, -2.0, LV[-1]), ZC - LV[-1] - .02, (-1, 0, 0), width=.45, mat=YEL, cage=True, cage_from=2.25, ext=0.0, standoff=.18)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-4.6, -3.93, -.05), (5.85, 3.90, 18.06))
LAND = V((-7.04, -9.49, 0)); AIM = V((-2.335, -3.673, 1.935))
P.finish(ASSET, b, {
    "semantic": "drill_tower", "name": "Training tower TOWER-T2", "scenario": "civildefence", "catalogue_id": "TOWER-T2",
    "placement": {"upgrade_in_place": "TOWER-T2", "offset": [0, 0, 0], "yaw_deg": 0,
                  "frame": "original TrainingTower mesh frame: Blender +X = scene +x (east), +Y = scene +z (north); pivot is the original pivot (core centre), not the footprint centre"},
    "orientation": "south face (-Y): two window columns with rescue ledges and shutters, blank DRILL TOWER sign board, beacon supply box; "
                   "west face (-X): dry riser with breeching inlet and landing valves; east (+X): external stair and walkway balconies; "
                   "north (+Y): louvred vents and downpipe",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-4.6, -3.93, 0], [5.85, 3.90, 18.06]],
    "notes": "Soot staining is left to Unity decals (dirt_decal) on the south openings; no glazing (open training windows)."},
    box=(10.45, 7.83, 18.06), diag=(9.0, 29.9), tris=(40000, 150000), envelope=ENV, footprint=(-4.6, -3.93, 5.85, 3.90),
    colliders=[("core", (0, 0, 9.0), (8.5, 7.1, 18.0)), ("stair", (5.03, 0, 7.9), (1.6, 7.7, 15.8))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((-21, -27, 15)), V((.6, 0, 8.5)), 35),
           ("close_ground", V((-4.6, -6.8, 1.8)), V((-2.4, -3.5, 1.6)), 35),
           ("close_riser", V((-6.8, -4.4, 1.6)), V((-4.3, -2.7, 1.2)), 35),
           ("stair", V((11, -8, 6)), V((5.0, 0, 5.5)), 35),
           ("roof", V((-6, -8, 22)), V((0, 0, 17.5)), 35),
           ("upper_south", V((-1.5, -9, 12.5)), V((-.3, -3.5, 12.0)), 35)])
