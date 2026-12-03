"""gx.gasturbine.hrsg - heat-recovery steam generator, exhaust stacks and HRSG structure for GITEX gitex-05 (fictional).

Replaces (with gx.gasturbine.turbine_hall) the renderer "Gas turbine environment/GT02 HRSG and package" (Codex part
GT02_HRSG_and_package, origin (-7, 0, 22), yaw 45, ProcessPowerStations.cs). Written in that part's local frame and
mapped turned 180 deg (asset front +Y = Codex -z, the side facing the reference camera): Blender X = -x, Y = -z, Z = y.

Kept from the original (QA): stack 1 axis at Codex (13.599, 17.524), crown (top of the red band) exactly at
y 17.80 ("Tall stack red crown"); stack 2 axis at (17.317, 22.193), crown at y 16.22 ("Second stack red crown").
HRSG casing on the original grid footprint (x 5.5..11.8, z 7.9..14.0, roof 11.2).
Content (reference 05_gas_turbine_power_plant.png): light-grey HRSG casing with W-section buckstays and stiffener
girders, casing doors and drains; GT exhaust duct with expansion joint from the turbine hall into the casing side;
front platforms at 3.75 and 7.5 m (grating, yellow rails) with a 45 deg stair from grade and caged ladders; roof
deck with steam drums on saddles, downcomers, safety valves with vent silencers and roof rails; insulated
risers on the +x face; blowdown tank; fuel-gas lines (yellow) on sleepers; outlet duct on a braced steel frame
into stack 1; stack 1 and stack 2 (bypass, fed by a low-level duct with a diverter damper housing): tapered
shells with stiffener rings, red/white/red aviation bands to the crown, flared top rim and obstruction lights,
two platforms each with yellow rails and caged ladders, sampling ports. Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix, Euler

ASSET = "gx.gasturbine.hrsg"
FRAME = G.CodexFrame((-7.0, 0.0, 22.0), 45.0, 180.0)
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
CASE = G.PIPE                     # light grey paint (casing panels)
STEEL = G.GREY


def C(x, y, z):
    return FRAME.p(x, y, z)


def D(x, y, z):
    return FRAME.d(x, y, z)


def cbox(cx, cy, cz, sx, sy, sz, mat, bevel=0.0):
    b.box(C(cx, cy, cz), (sx, sz, sy), mat, bevel=bevel)


def cyl(a, c, r, mat, seg=None, caps=True):
    b.cylinder(C(*a), C(*c), r, mat, segments=seg or P.seg_for(r), caps=caps)


def cwf(a, c, h=.3, w=None, mat=STEEL, up=None):
    G.wf(b, C(*a), C(*c), h=h, w=w, mat=mat, up=None if up is None else tuple(D(*up)))


def crails(pts, y, **kw):
    G.rails(b, [C(x, y, z) for x, z in pts], **kw)


def cdeck(x0, z0, x1, z1, y):
    p0, p1 = C(x0, y, z0), C(x1, y, z1)
    G.deck(b, min(p0.x, p1.x), min(p0.y, p1.y), max(p0.x, p1.x), max(p0.y, p1.y), y)


# ---------------------------------------------------------------------------------------------- HRSG casing
HX0, HX1, HZ0, HZ1, HY0, HY1 = 5.5, 11.8, 7.9, 14.0, .3, 11.2
cbox((HX0 + HX1) / 2, .15, (HZ0 + HZ1) / 2, HX1 - HX0 + 1.0, .3 + P.EMBED * 2, HZ1 - HZ0 + 1.0, G.CONC, bevel=.02)
cbox((HX0 + HX1) / 2, (HY0 + HY1) / 2, (HZ0 + HZ1) / 2, HX1 - HX0, HY1 - HY0, HZ1 - HZ0, CASE)
# panel seams (horizontal) and buckstays (vertical W-sections) on the front (-z) and +x faces, girders at deck levels
for y in [HY0 + 1.2 * k for k in range(1, 9)]:
    cbox((HX0 + HX1) / 2, y, HZ0 - .01, HX1 - HX0, .03, .02, STEEL)
    cbox(HX1 + .01, y, (HZ0 + HZ1) / 2, .02, .03, HZ1 - HZ0, STEEL)
for x in [HX0 + .3 + i * (HX1 - HX0 - .6) / 5 for i in range(6)]:
    cwf((x, HY0, HZ0 - .15), (x, HY1 + .15, HZ0 - .15), h=.25, w=.2, up=(0, 0, 1))
for z in [HZ0 + .3 + i * (HZ1 - HZ0 - .6) / 5 for i in range(6)]:
    cwf((HX1 + .15, HY0, z), (HX1 + .15, HY1 + .15, z), h=.25, w=.2, up=(1, 0, 0))
for y in (3.6, 7.35, HY1 - .1):
    cwf((HX0 - .1, y, HZ0 - .35), (HX1 + .1, y, HZ0 - .35), h=.3, w=.15)
    cwf((HX1 + .35, y, HZ0 - .1), (HX1 + .35, y, HZ1 + .1), h=.3, w=.15)
# roof: casing top plate + roof deck grating
cbox((HX0 + HX1) / 2, HY1 + .05, (HZ0 + HZ1) / 2, HX1 - HX0 + .3, .1, HZ1 - HZ0 + .3, STEEL)
cdeck(HX0 - .1, HZ0 - .1, HX1 + .1, HZ1 + .1, HY1 + .35)
for x in [HX0 + i * (HX1 - HX0) / 4 for i in range(5)]:
    cwf((x, HY1 + .2, HZ0 - .1), (x, HY1 + .2, HZ1 + .1), h=.25, w=.15)
RY = HY1 + .35
crails([(HX0 - .05, HZ0 - .05), (HX1 - 1.2, HZ0 - .05)], RY)
crails([(HX1 - .4, HZ0 - .05), (HX1 + .05, HZ0 - .05), (HX1 + .05, HZ1 + .05), (HX0 - .05, HZ1 + .05), (HX0 - .05, HZ0 - .05)], RY)
# casing access doors at the deck levels and casing drains
for y in (3.75, 7.5):
    for x in (6.6, 10.4):
        cbox(x, y + .9, HZ0 - .03, .8, 1.2, .06, STEEL, bevel=.01)
        for dy in (-.45, .45):
            cbox(x - .43, y + .9 + dy, HZ0 - .05, .06, .12, .05, G.GALV)
        cbox(x + .3, y + .9, HZ0 - .08, .05, .2, .04, G.GALV)
for x in (6.5, 8.6, 10.7):
    G.bare_route(b, [C(x, HY0 + .5, HZ0 + .1), C(x, HY0 + .5, HZ0 - .5), C(x, .05, HZ0 - .5)], 2, mat=G.PIPE)

# ---------------------------------------------------------------------------------------------- GT exhaust duct (hall -> casing -x side)
EY0, EY1 = 1.4, 4.6
cbox(5.2, (EY0 + EY1) / 2, 8.6, 1.0, EY1 - EY0 + .2, 1.4, G.GALV)                          # expansion joint frame
cbox(4.9, (EY0 + EY1) / 2, 8.6, .4, EY1 - EY0 + .4, 1.6, G.BLACK)                         # fabric bellows
cbox(4.4, (EY0 + EY1) / 2, 8.15, .8, EY1 - EY0, 1.1, CASE)                                 # duct stub from the hall end

# ---------------------------------------------------------------------------------------------- front platforms, stair, ladders
DZ0, DZ1 = 6.35, HZ0 - .05
PX0, PX1 = 7.0, HX1 + .5
for y in (3.75, 7.5):
    for x in (PX0 + .1, (PX0 + PX1) / 2, PX1 - .1):
        cwf((x, y - .12, HZ0 - .25), (x, y - .12, DZ0), h=.2, w=.1)
        G.angle_brace(b, C(x, y - 1.2, HZ0 - .25), C(x, y - .2, DZ0 + .2), .075, .008, STEEL, up=tuple(D(1, 0, 0)))
    cwf((PX0, y - .12, DZ0 + .05), (PX1, y - .12, DZ0 + .05), h=.2, w=.1)
    cdeck(PX0, DZ0, PX1, DZ1, y)
# deck rails (front edge) with openings at the stair landing (x 7.0..8.85) and ladder heads
crails([(8.85, DZ0 + .03), (PX1 - .03, DZ0 + .03), (PX1 - .03, DZ1)], 3.75)
crails([(PX0, DZ1), (PX0, DZ0 + .03), (7.25, DZ0 + .03)], 7.5)
crails([(7.95, DZ0 + .03), (PX1 - .03, DZ0 + .03), (PX1 - .03, DZ1)], 7.5)
# stair from grade (+x end) to deck 1 along -x in front of the deck; landing x 7.0..8.85 in front of deck 1
SZ = DZ0 - .55
G.stair_run(b, C(12.6, 0, SZ), D(-1, 0, 0), 3.75, 3.75, width=.9, landing_len=0.0)
cdeck(PX0, DZ0 - 1.05, 8.85, DZ0 + .02, 3.75)
for x in (PX0 + .05, 8.8):
    cwf((x, 0, DZ0 - 1.0), (x, 3.62, DZ0 - 1.0), h=.15, w=.15, up=(1, 0, 0))
    P.base_plate(b, *C(x, 0, DZ0 - 1.0)[:2], 0.0, .25, .25, t=.015, bolt_d=.016, inset=.03, grout=0)
cwf((PX0, 3.63, DZ0 - 1.0), (8.85, 3.63, DZ0 - 1.0), h=.2, w=.1)
crails([(PX0, DZ1), (PX0, DZ0 - 1.02), (8.85, DZ0 - 1.02)], 3.75)
# caged ladders: deck 1 (landing) -> deck 2 at x 7.6; deck 2 -> roof at x 11.0 (roof rail gap 10.6..11.4)
P.ladder(b, C(7.6, 3.75, DZ0 - .25), 3.75, D(0, 0, 1), width=.45, mat=G.YEL, cage=True, cage_from=2.2, ext=1.0, standoff=.2)
P.ladder(b, C(11.0, 7.5, 7.25), HY1 + .35 - 7.5, D(0, 0, 1), width=.45, mat=G.YEL, cage=True, cage_from=2.2, ext=1.0, standoff=.2)

# ---------------------------------------------------------------------------------------------- steam drums on the roof
DY = RY
for (x0, x1, z, r, nps_dc) in ((6.0, 11.2, 9.6, .8, 10), (6.6, 10.6, 12.4, .6, 8)):
    ax = D(1, 0, 0)
    cyl((x0, DY + r + .25, z), (x1, DY + r + .25, z), r, CASE, seg=40, caps=False)
    for xe, sgn in ((x0, -1), (x1, 1)):
        b.lathe([(r, 0), (r * .92, r * .22), (r * .7, r * .38), (r * .38, r * .48), (0, r * .5)], CASE, segments=40,
                base=C(xe, DY + r + .25, z), axis=tuple(D(sgn, 0, 0)), caps=False)
    for x in (x0 + .7, x1 - .7):                                 # saddles
        cbox(x, DY + .15, z, .3, .3, r * 1.6, STEEL)
        cbox(x, DY + .02, z, .5, .04, r * 1.8, STEEL)
    yc = DY + r + .25
    # manway on the end head, level bridle, safety valves with vent silencers
    cyl((x1 + r * .5, yc, z), (x1 + r * .5 + .25, yc, z), .25, CASE, seg=24)
    cyl((x1 + r * .5 + .25, yc, z), (x1 + r * .5 + .32, yc, z), .33, STEEL, seg=24)
    cyl((x0 + 1.0, yc - r * .7, z - r - .25), (x0 + 1.0, yc + r * .7, z - r - .25), .06, G.PIPE, seg=12)
    for y in (yc - r * .5, yc + r * .5):
        G.bare_route(b, [C(x0 + 1.0, y, z - r + .02), C(x0 + 1.0, y, z - r - .25)], 2)
    cbox(x0 + 1.0, yc, z - r - .36, .12, .5, .1, "glass")
    for i, x in enumerate((x0 + 1.9, x0 + 2.9)):
        G.bare_route(b, [C(x, yc + r - .02, z), C(x, yc + r + .5, z)], 4)
        cbox(x, yc + r + .65, z, .35, .3, .35, STEEL, bevel=.02)
        G.bare_route(b, [C(x, yc + r + .8, z), C(x, yc + r + 3.2, z)], 6)
        cyl((x, yc + r + 2.0, z), (x, yc + r + 3.0, z), .2, G.GALV, seg=24)
    # downcomers / risers into the casing roof
    for x in (x0 + .6, x1 - .6):
        G.bare_route(b, [C(x, yc - r + .02, z), C(x, HY1 + .05, z)], nps_dc)
# riser bundle up the +x face, across the roof on a portal and down into drum 1 (clear of the safety valves)
YB = 14.2
for i, (z, nps, xd) in enumerate(((9.3, 10, 10.6), (9.75, 8, 10.05), (10.2, 6, 9.5))):
    rj = G.OD[nps] / 2 + .06
    ytop = 11.55 + .25 + .8 + math.sqrt(max(.0, .8 ** 2 - (z - 9.6) ** 2)) - .03
    G.ins_route(b, [C(HX1 + .75, .4, z), C(HX1 + .75, YB, z), C(xd, YB, z), C(xd, ytop, z)], nps, ins=.06)
    P.grade_sleeve(b, *C(HX1 + .75, 0, z)[:2], rj)
    for y in (3.0, 6.5, 9.8):
        cbox(HX1 + .45, y, z, .6, .12, .12, STEEL)
for z in (8.5, 11.0):
    cwf((11.4, RY, z), (11.4, YB - .27, z), h=.15, w=.15, up=(1, 0, 0))
cwf((11.4, YB - .32, 8.4), (11.4, YB - .32, 11.1), h=.15, w=.12)

# ---------------------------------------------------------------------------------------------- blowdown tank + fuel gas lines
BX_, BZ_ = 13.4, 10.0
P.pedestal(b, *C(BX_, 0, BZ_)[:2], 1.4, 1.4, .3)
cyl((BX_, .3, BZ_), (BX_, 2.6, BZ_), .55, CASE, seg=32, caps=False)
b.lathe([(.55, 0), (.5, .15), (.3, .25), (0, .28)], CASE, segments=32, base=C(BX_, 2.6, BZ_))
G.bare_route(b, [C(BX_, 2.85, BZ_), C(BX_, 5.0, BZ_)], 6)
cyl((BX_, 4.2, BZ_), (BX_, 5.2, BZ_), .18, G.GALV, seg=20)
G.bare_route(b, [C(HX1 + .3, 1.2, 11.5), C(BX_, 1.2, 11.5), C(BX_, 1.2, BZ_ + .55)], 4)
for z in (4.5, 5.1):
    G.bare_route(b, [C(7.05, .55, z), C(14.0, .55, z), C(14.0, .0, z)], 6, mat=G.YEL)
    P.grade_sleeve(b, *C(14.0, 0, z)[:2], G.OD[6] / 2)
for x in (7.6, 10.0, 12.4, 13.6):
    cbox(x, .15, 4.8, .3, .3 + P.EMBED, 1.3, G.CONC)
    cbox(x, .32, 4.8, .2, .04, 1.2, STEEL)

# ---------------------------------------------------------------------------------------------- outlet duct to stack 1 on a braced frame
S1 = (13.599, 17.524, 17.80, 1.25)
S2 = (17.317, 22.193, 16.22, 1.15)
OY0, OY1 = 6.4, 9.0
cbox(11.0, (OY0 + OY1) / 2, (HZ1 + 18.6) / 2, 2.2, OY1 - OY0, 18.6 - HZ1, CASE)
cbox(11.0, (OY0 + OY1) / 2, 15.0, 2.3, OY1 - OY0 + .1, .25, STEEL)
cbox(11.0, (OY0 + OY1) / 2, 17.9, 2.3, OY1 - OY0 + .1, .25, STEEL)
cbox((12.1 + S1[0]) / 2 + .05, (OY0 + OY1) / 2, 17.5, S1[0] - 12.1, OY1 - OY0 - .2, 1.9, CASE)
for (x, z) in ((10.1, 15.4), (11.9, 15.4), (10.1, 18.3), (11.9, 18.3)):
    P.pedestal(b, *C(x, 0, z)[:2], .6, .6, .25)
    cwf((x, .25, z), (x, OY0 - .02, z), h=.3, w=.3, up=(1, 0, 0))
for x in (10.1, 11.9):
    G.angle_brace(b, C(x, .6, 15.5), C(x, OY0 - .3, 18.2), .1, .01, STEEL, up=tuple(D(1, 0, 0)))
    cwf((x, OY0 - .17, 15.2), (x, OY0 - .17, 18.5), h=.3, w=.15)

# ---------------------------------------------------------------------------------------------- stacks


def stack(cx, cz, h, r, platforms, ladder_angle, inlet_dir):
    """Steel stack: foundation, base ring with anchor chairs, tapered shell with stiffener rings, aviation bands
    (red/white/red) to the crown, flared rim, obstruction lights, platforms, caged ladders, sampling ports."""
    base = C(cx, 0, cz)
    P.pedestal(b, base.x, base.y, 2 * r + 1.4, 2 * r + 1.4, .4)
    rb, rt = r * 1.12, r
    b.lathe([(rb + .25, .4), (rb + .25, .45), (rb, .45)], STEEL, segments=48, base=base)
    for i in range(16):
        a = 2 * math.pi * i / 16
        dv = V((math.cos(a), math.sin(a), 0))
        P.anchor_bolt(b, base + dv * (rb + .14) + V((0, 0, .45)), .036, proj=.08)
        b.box(base + dv * (rb + .14) + V((0, 0, .7)), (.22, .22, .02), STEEL)
        t = dv.cross(V((0, 0, 1)))
        M = Matrix((dv, t, V((0, 0, 1)))).transposed()
        for s_ in (-1, 1):
            b.box(base + dv * (rb + .12) + t * s_ * .09 + V((0, 0, .575)), (.24, .015, .25), STEEL, rot=M)
    band = 1.2
    zb = h - 3 * band
    rz = lambda z: rb + (rt - rb) * (z / h)
    b.lathe([(rb, .45), (rz(zb), zb)], G.GALV, segments=48, base=base, caps=False)
    for k, mat in enumerate((G.RED, G.PIPE, G.RED)):
        z0 = zb + k * band
        b.lathe([(rz(z0) + .004, z0), (rz(z0 + band) + .004, z0 + band)], mat, segments=48, base=base, caps=False)
    b.lathe([(rt + .004, h), (rt + .12, h + .02), (rt + .12, h + .1), (rt - .03, h + .1), (rt - .03, h - .4)], G.RED, segments=48, base=base, caps=False)
    for z in [2.5 + 2.8 * k for k in range(int((zb - 2.5) / 2.8) + 1)]:
        b.lathe([(rz(z), z), (rz(z) + .06, z), (rz(z) + .06, z + .025), (rz(z), z + .025)], G.GALV, segments=48, base=base, caps=False)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .4
        dv = V((math.cos(a), math.sin(a), 0))
        q = base + dv * (rt + .12) + V((0, 0, h - .25))
        b.box(q, (.12, .12, .08), STEEL)
        b.cylinder(q + V((0, 0, .04)), q + V((0, 0, .2)), .05, G.RED, segments=12)
    # platform 1: full ring, reached by ladder 1 standing on grade OUTSIDE the ring (rail gap at its head);
    # platform 2: arc leaving a 34 deg opening where ladder 2 (standing on platform 1) comes up
    a1_ = ladder_angle
    a2_ = ladder_angle + math.radians(40)
    p1z, p2z = platforms
    r1 = rz(p1z)
    G.ring_platform(b, (base.x, base.y), p1z, r1 + .08, r1 + 1.05, rail=True, bracket_r=r1, brackets=10, seg=56,
                    gaps=((math.degrees(a1_), .7),))
    r2 = rz(p2z)
    G.ring_platform(b, (base.x, base.y), p2z, r2 + .08, r2 + 1.05, a0=math.degrees(a2_) + 17, a1=math.degrees(a2_) + 343,
                    rail=True, bracket_r=r2, brackets=10, seg=56)
    for a in (a1_ + 1.2, a1_ + 2.4):                                                   # sampling ports
        dv = V((math.cos(a), math.sin(a), 0))
        G.nozzle(b, base + dv * (r1 - .05) + V((0, 0, p1z + 1.0)), dv, 4, length=.25, blind=True)
    for (a, z0, z1, rad, cf) in ((a1_, 0.0, p1z, r1 + 1.25, 2.3), (a2_, p1z, p2z, r1 + .35, 1.2)):
        dv = V((math.cos(a), math.sin(a), 0))
        t = dv.cross(V((0, 0, 1)))
        P.ladder(b, base + dv * rad + V((0, 0, z0)), z1 - z0, -dv, width=.45, mat=G.YEL, cage=True, cage_from=cf, ext=1.0, standoff=.2)
        for zz in [z0 + 1.5 + 1.8 * k for k in range(int((z1 - z0 - 1.5) / 1.8) + 1)]:
            for s_ in (-1, 1):
                G.member(b, base + dv * (rz(zz) - .02) + t * s_ * .225 + V((0, 0, zz)), base + dv * rad + t * s_ * .225 + V((0, 0, zz)), .04, G.YEL)
    # inlet breeching stub (where the duct joins)
    return base


b1 = stack(S1[0], S1[1], S1[2], S1[3], (7.6, S1[2] - 4.3), math.radians(130), (-1, 0, 0))
b2 = stack(S2[0], S2[1], S2[2], S2[3], (6.8, S2[2] - 4.3), math.radians(200), (0, 0, -1))
# bypass duct: low-level duct on sleepers from the casing +x face to stack 2, diverter damper housing near the HRSG
LY0, LY1 = .6, 2.4
cbox(13.0, (LY0 + LY1) / 2, 13.2, 2.4, LY1 - LY0 + .4, 2.4, STEEL, bevel=.02)                      # damper housing
cbox(13.0, LY1 + .5, 13.2, .8, .6, .5, "painted_steel_blue", bevel=.02)                         # damper actuator
cyl((13.0, LY1 + .2, 13.2), (13.0, LY1 + .5, 13.2), .06, "brushed_steel", seg=12)
cbox(15.7, (LY0 + LY1) / 2, 13.2, 3.0, LY1 - LY0, 2.0, CASE)
cbox(S2[0], (LY0 + LY1) / 2, (13.2 + S2[1] - S2[3]) / 2 - .5, 2.0, LY1 - LY0, (S2[1] - S2[3]) - 13.2 + 1.0, CASE)
cbox(S2[0], (LY0 + LY1) / 2, S2[1] - S2[3] + .2, 2.2, LY1 - LY0 + .2, .5, STEEL)
for z in (15.0, 17.5, 20.0):
    cbox(S2[0], .3, z, 2.4, .6 + P.EMBED, .5, G.CONC)
cbox(15.7, .3, 13.2, .5, .6 + P.EMBED, 2.4, G.CONC)
for x in (14.6, 16.8):
    cbox(x, (LY0 + LY1) / 2, 13.2, .12, LY1 - LY0 + .1, 2.1, STEEL)

# ---------------------------------------------------------------------------------------------- finish
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=["Gas turbine environment/GT02 HRSG and package"],
                                        note="with gx.gasturbine.turbine_hall (package part)"))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-3.221, .92, .075), (-9.081, 5.356), 57.912)
crown = G.world_view("crowns", FRAME, PIVOT, (8.0, 14.0, 8.0), FRAME.world(15.5, 15.0, 20.0), 30)
P.finish(ASSET, b, {
    "semantic": "hrsg_and_stacks", "scenario": "gitex-05", "name": "GT-02 HRSG, outlet duct and stacks (fictional)",
    "frame": "Blender X = -x, Y = -z, Z = y of Codex part GT02_HRSG_and_package (origin (-7, 0, 22), yaw 45); asset placed with yaw -135",
    "qa": {"stack1_crown_codex_local": [13.599, 17.8, 17.524], "stack2_crown_codex_local": [17.317, 16.22, 22.193]},
    "placement": place,
    "notes": "Stacks kept at the QA crown points; replaces the HRSG/stack part of 'GT02 HRSG and package' (with gx.gasturbine.turbine_hall)."},
    box=(17.0, 21.0, 18.5), diag=(20, 34), tris=(40000, 150000),
    views=[ref, crown, ("hero", V((-26, 22, 16)), V((0, 0, 7)), 35), ("front", V((4, 30, 6)), V((0, 0, 7)), 35)])
