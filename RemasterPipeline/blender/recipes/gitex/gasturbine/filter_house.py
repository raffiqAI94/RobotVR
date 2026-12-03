"""gx.gasturbine.filter_house - gas turbine inlet filter house for GITEX sector gitex-05 (fictional, unbranded).

Replaces the visual of "Gas turbine environment/GT02 filter house" (Codex part GT02_filter_house, origin
(-7.049, 0, 14.093), yaw -31.277; ProcessPowerStations.cs). Built in that part's frame turned 180 deg so the asset
front (+Y) is the intake face (Codex local -z): Blender X = -x, Y = -z, Z = y (Codex local).

Inspected face (kept exactly): the front intake bank is the plane Y = 2.70 (Codex z = -2.70, where the QA markers
"Front intake bank upper left/lower right" sit), X -3.715..+3.715, Z 1.82..6.80. Every hood drip lip, cheek front,
mullion and the head canopy end in that plane; the head canopy front top edge is Z 6.80, the bottom sill front edge
Z 1.82. Nothing else crosses Y 2.70 inside that rectangle.
Fixtures that stay (separate renderers, not replaced): GT02 differential 101mm gauge (+pointer, glare) at Blender
(-2.90, 2.352..2.392, 1.42) - it now sits on a stand-off boss on an instrument board (front Y 2.324) with a 3-valve
manifold under its stem and two impulse tubes to the plenum; GT02 lodged filter debris at (-2.66, 2.58..2.90, 2.79)
- it drapes over the drip lip of hood row 2 (lip front top Z 2.94 at Y 2.70, plate Z 2.98 at Y 2.59, all below the
rag's back flap at Z 3.05-3.16); GT02 auxiliary ventilation housing/impeller at (1.70, 2.36, 1.05) - it sits on a
duct collar (Y 2.16..2.21, inner radius 0.60 > impeller tip 0.55). The enamel ID plate (Plate cell 4) is baked
into the original filter-house mesh at Codex (2.96, 1.65, -2.35): the instrument board is sized so the plate lies
on it (board front Y 2.324 = plate back) if the integrator keeps it as its own renderer.

Design (reference 05_gas_turbine_power_plant.png): ten rows of sloped weather hoods (aluminium) with side cheeks,
front mullions and drip lips in four bays, plus a head canopy; dark bird-screen filter face with cassette grid
behind; galvanized profiled-sheet casing on a concrete plinth; external steel frame (W200 columns, girts,
X-bracing) on both sides; access door, side platform (grating, yellow rails) with a caged ladder from grade and a
second caged ladder to the roof; roof handrail; silencer section and transition duct on the -X side down into the
turbine hall roof (gx.gasturbine.turbine_hall); lower plenum with fan collar, local control cabinet, instrument
board; four yellow/black bollards at the original positions. Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix, Euler

ASSET = "gx.gasturbine.filter_house"
FRAME = G.CodexFrame((-7.049, 0.0, 14.093), -31.277, 180.0)
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector

FY = 2.70                   # intake face plane (QA)
BX = 3.715                  # bank half width (QA)
BZ0, BZ1 = 1.82, 6.80       # bank bottom / top (QA)
WY = 1.85                   # filter face (wall behind the hoods, hoods project 0.85 m)
LY = 2.16                   # lower plenum front (original cladding front)
CX = 3.95                   # casing half width
CY0 = -2.52                 # casing back
ZP = .36                    # plinth top
ZR = 7.25                   # roof
HOOD_DROP, LIP = .34, .14
PITCH = .48
ZW = [7.12 - PITCH * (10 - k) for k in range(11)]      # wall attachment of hood k (k = 10: head canopy)
DIV = [-BX + i * (2 * BX / 4) for i in range(5)]

# ---------------------------------------------------------------------------------------------- plinth
b.box((0, 0, (ZP - P.EMBED) / 2), (8.4, 5.86, ZP + P.EMBED), G.CONC, bevel=.03)

# ---------------------------------------------------------------------------------------------- casing
# lower plenum (Z ZP..BZ0), front at LY
b.box((0, (CY0 + LY) / 2, (ZP + BZ0 + .06) / 2), (2 * CX - .1, LY - CY0, BZ0 + .06 - ZP), G.GREY)
for x in (-3.75, -2.48, -1.25, 0.0, 3.75):                         # flat plenum panels: cover strips at the joints
    b.box((x, LY + .01, (ZP + BZ0) / 2 - .02), (.06, .02, BZ0 - ZP - .1), G.GALV)
b.box((0, LY + .012, ZP + .06), (2 * CX - .1, .024, .08), G.GALV)
# upper box behind the hoods (filter face at WY)
b.box((0, (CY0 + WY) / 2, (BZ0 + ZR) / 2), (2 * CX - .1, WY - CY0, ZR - BZ0), G.GREY)
# side walls (profiled sheet) and back wall
for s in (-1, 1):
    x = s * CX
    for (y0, y1, z0, z1) in ((CY0, LY, ZP, BZ0), (CY0, WY, BZ0, ZR)):
        u = V((0, 1, 0)) if s > 0 else V((0, -1, 0))
        G.corrugated(b, (x, y0 if s > 0 else y1, z0), u, y1 - y0, z1 - z0, G.GALV, normal=(s, 0, 0), pitch=.25, depth=.03)
G.corrugated(b, (CX, CY0, ZP), (-1, 0, 0), 2 * CX, ZR - ZP, G.GALV, normal=(0, -1, 0), pitch=.25, depth=.03)
# roof slab, standing seams, edge trim
b.box((0, (CY0 + WY) / 2 + .02, ZR + .04), (2 * CX + .12, WY - CY0 + .16, .08), G.GALV)
for i in range(13):
    x = -CX + .3 + i * (2 * CX - .6) / 12
    b.box((x, (CY0 + WY) / 2 + .02, ZR + .1), (.03, WY - CY0 + .1, .04), G.GALV)
b.box((0, WY + .1, ZR - .05), (2 * CX + .14, .06, .2), G.GALV)

# ---------------------------------------------------------------------------------------------- hood bank
# filter face: dark bird screen + galvanized cassette grid
b.box((0, WY + .005, (BZ0 + ZW[10]) / 2), (2 * BX, .01, ZW[10] - BZ0), G.CHAR)
for k in range(11):
    zc = ZW[k] - PITCH / 2
    for i in range(4):
        x0 = DIV[i]
        for j in range(1, 3):
            x = x0 + j * (2 * BX / 4) / 3
            b.box((x, WY + .015, zc), (.015, .01, PITCH - .02), G.GREY)
    b.box((0, WY + .02, ZW[k] - PITCH + .01), (2 * BX, .02, .025), G.GALV)


def hood(zw, is_canopy=False):
    """One row: plate from the wall (WY, zw) down to the face (FY, zw - drop), drip lip, rolled hem."""
    zf = zw - HOOD_DROP
    t = .004
    # profile (x -> -Y, y -> Z) for profile_extrude along +X
    prof = [(-WY, zw), (-FY, zf), (-FY, zf - LIP), (-(FY - t), zf - LIP), (-(FY - t), zf - t * 1.2), (-WY, zw - t * 1.3)]
    b.profile_extrude(prof, V((-BX, 0, 0)), V((BX, 0, 0)), G.CLAD, up=(0, 0, 1))
    b.cylinder((-BX, FY - .009, zf - LIP), (BX, FY - .009, zf - LIP), .008, G.CLAD, segments=8)
    # stiffening ribs on the plate (2 per bay)
    for i in range(4):
        for j in (1, 2):
            x = DIV[i] + j * (2 * BX / 4) / 3
            a = V((x, WY + .03, zw + .006)); c = V((x, FY - .05, zf + .006 + .05 * HOOD_DROP / (FY - WY)))
            G.member(b, a, c, (.02, .012), G.CLAD)
    # cheeks at the bay dividers: (Y, Z) polygon extruded along X (5 mm)
    poly = [(WY, zw), (FY, zf), (FY, zf - LIP), (WY, zw - PITCH)]
    for x in DIV:
        M = Matrix(((0, 0, 1, x - .0025), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        with b.frame(M):
            b.prism([(p[0], p[1]) for p in poly], 0, .005, G.GALV)


for k in range(11):
    hood(ZW[k], is_canopy=(k == 10))

# front mullions on the dividers (front face exactly on FY), head canopy cap, bottom sill
for x in DIV:
    xc = max(-BX + .04, min(BX - .04, x))
    xc = max(-BX + .025, min(BX - .025, x))
    b.box((xc, FY - .03, (BZ0 + 6.74) / 2), (.05, .06, 6.74 - BZ0), G.GALV)
# sill: top surface from (WY, 1.86) to (FY, 1.82), front drip down to 1.76
sill = [(-WY, 1.86), (-FY, BZ0), (-FY, 1.76), (-(FY - .006), 1.76), (-(FY - .006), BZ0 - .006), (-WY, 1.85)]
b.profile_extrude(sill, V((-BX, 0, 0)), V((BX, 0, 0)), G.GALV, up=(0, 0, 1))
b.box((0, (LY + WY) / 2 + .02, BZ0 - .03), (2 * BX, LY - WY + .1, .06), G.GALV)

# ---------------------------------------------------------------------------------------------- steel frame
COLY = (2.55, 0.10, -2.42)
FXC = CX + .1
for s in (-1, 1):
    for y in COLY:
        x = s * FXC
        top = P.base_plate(b, x, y, ZP, .3, .3, t=.02, bolt_d=.02, inset=.04, grout=.02)
        G.wf(b, (x, y, top), (x, y, ZR + .12), h=.2, w=.2, up=(1, 0, 0))
    for z in (BZ0, 4.0, ZR):
        G.wf(b, (s * FXC, COLY[-1] - .1, z - .1), (s * FXC, COLY[0] + .1, z - .1), h=.2, w=.1, up=(0, 0, 1))
    # X-bracing in the front bay, both storeys (angles)
    for z0, z1 in ((ZP + .2, 3.85), (4.15, ZR - .25)):
        G.angle_brace(b, (s * (FXC + .06), COLY[1] + .1, z0), (s * (FXC + .06), COLY[0] - .1, z1), .075, .008, G.GREY, up=(s, 0, 0))
        G.angle_brace(b, (s * (FXC + .06), COLY[0] - .1, z0), (s * (FXC + .06), COLY[1] + .1, z1), .075, .008, G.GREY, up=(s, 0, 0))
        G.member(b, (s * (FXC + .07), (COLY[0] + COLY[1]) / 2, (z0 + z1) / 2 - .06), (s * (FXC + .07), (COLY[0] + COLY[1]) / 2, (z0 + z1) / 2 + .06), (.012, .1), G.GREY)
# front beam over the bank top and under the sill, tying the front columns
G.wf(b, (-FXC, COLY[0], ZR - .1), (FXC, COLY[0], ZR - .1), h=.2, w=.1)

# ---------------------------------------------------------------------------------------------- +X side: door, platform, ladders
G.door(b, (CX + .03, -1.25, ZP), (1, 0, 0), w=.9, h=2.05, leaf_mat=G.GREY, frame_mat=G.GREY)
P.warning_sign(b, (CX + .031, -.55, 1.7), (1, 0, 0), size=.25, kind="general")
P.text_plate(b, (CX + .031, -1.25, 2.75), (1, 0, 0), .6, .2, lines=2)
PZ = 4.0
PX0, PX1 = FXC + .12, FXC + 1.25
PY0, PY1 = COLY[2] + .05, COLY[1] - .05
for y in (PY0 + .05, PY1 - .05, (PY0 + PY1) / 2):
    G.wf(b, (PX0 - .1, y, PZ - .105), (PX1, y, PZ - .105), h=.15, w=.08)
    G.angle_brace(b, (FXC + .1, y, PZ - 1.1), (PX1 - .15, y, PZ - .17), .065, .007, G.GREY, up=(0, 1, 0))
G.deck(b, PX0, PY0, PX1, PY1, PZ)
G.rails(b, [(PX0, PY1, PZ), (PX1 - .03, PY1, PZ), (PX1 - .03, PY0 + .9, PZ)], end_posts=True)
G.rails(b, [(PX1 - .03, PY0 + .25, PZ), (PX1 - .03, PY0 + .03, PZ), (PX0, PY0 + .03, PZ)], end_posts=True)
G.door(b, (CX + .03, (PY0 + PY1) / 2 + .3, PZ), (1, 0, 0), w=.8, h=1.8, canopy=False, light=True)
# ladder 1: grade -> platform, climbing from outside the platform edge (gap PY0+.25..PY0+.9)
P.ladder(b, (PX1 + .2, PY0 + .575, 0.0), PZ, (-1, 0, 0), width=.45, mat=G.YEL, cage=True, cage_from=2.3, ext=1.0, standoff=.2)
# ladder 2: platform -> roof, against the wall
P.ladder(b, (CX + .25, PY0 + .45, PZ), ZR - PZ, (-1, 0, 0), width=.45, mat=G.YEL, cage=True, cage_from=2.2, ext=1.0, standoff=.2)
# roof handrail (front + both sides + back), opening at the ladder head
RZ = ZR + .08
G.rails(b, [(CX - .05, PY0 + .75, RZ), (CX - .05, WY - .05, RZ), (-CX + .05, WY - .05, RZ), (-CX + .05, CY0 + .05, RZ),
            (CX - .05, CY0 + .05, RZ), (CX - .05, PY0 + .15, RZ)], end_posts=True)

# ---------------------------------------------------------------------------------------------- lower plenum front: fan collar, cabinet, instruments
FANX, FANZ, FANR = 1.70, 1.05, .57
b.lathe([(.60, 0), (.68, 0), (.68, .05), (.60, .05), (.60, 0)], G.GALV, segments=40, base=(FANX, LY, FANZ), axis=(0, 1, 0))
b.cylinder((FANX, LY + .001, FANZ), (FANX, LY + .004, FANZ), .6, G.BLACK, segments=40)
for i in range(8):
    a = 2 * math.pi * (i + .5) / 8
    q = V((FANX + math.cos(a) * .64, LY + .05, FANZ + math.sin(a) * .64))
    P.hex_nut(b, q, (0, 1, 0), .014)
# local control cabinet (fan starter) beside the fan
CBX = 2.82
b.box((CBX, LY + .1, 1.1), (.8, .2, 1.1), G.GREY, bevel=.01)
b.box((CBX, LY + .203, 1.1), (.74, .006, 1.04), G.GREY)
for zz in (.72, 1.48):
    b.cylinder((CBX - .39, LY + .21, zz - .06), (CBX - .39, LY + .21, zz + .06), .01, "brushed_steel", segments=8)
b.box((CBX + .3, LY + .215, 1.1), (.03, .02, .12), G.BLACK)
for i, m in enumerate((G.RED, "painted_steel_green", "emissive_white")):
    b.cylinder((CBX - .15 + i * .15, LY + .206, 1.38), (CBX - .15 + i * .15, LY + .225, 1.38), .022, m, segments=12)
b.box((CBX, LY + .21, 1.0), (.3, .006, .12), "brushed_steel")
b.box((CBX, LY + .02, .56), (.12, .04, .02), G.GALV)
b.tube_path([(CBX + .25, LY + .1, .55), (CBX + .25, LY + .1, .45), (CBX + .25, LY + .35, .45), (CBX + .25, LY + .35, ZP + .02)], .016, G.GALV, bend_radius=.08, segments=10)
# instrument board for the DP gauge (gauge stays; board front Y 2.324 = the ID plate's back)
GX_, GZ = -2.90, 1.42
BDY = 2.324
for x in (-3.28, -2.56):
    P.base_plate(b, x, 2.25, ZP, .14, .14, t=.012, bolt_d=.012, inset=.025, grout=0)
    b.box((x, 2.25, (ZP + 1.85) / 2), (.05, .05, 1.85 - ZP), G.GALV)
    b.box((x, (LY + 2.25) / 2, 1.6), (.04, 2.25 - LY + .02, .04), G.GALV)
b.box((-2.92, BDY - .004, 1.42), (.8, .008, .8), G.GALV, bevel=.002)
b.cylinder((GX_, BDY, GZ), (GX_, 2.352, GZ), .034, "brushed_steel", segments=16)        # gauge stand-off boss
for dx, dz in ((-.02, .02), (.02, -.02)):
    b.cylinder((GX_ + dx, BDY, GZ + dz), (GX_ + dx, BDY + .004, GZ + dz), .005, G.GALV, segments=6)
# 3-valve manifold under the gauge stem (stem bottom Z 1.31 at Y 2.38) + impulse tubes into the plenum
b.box((GX_, 2.37, 1.255), (.09, .05, .11), "brushed_steel", bevel=.004)
b.box((GX_, (BDY + 2.345) / 2, 1.255), (.05, 2.345 - BDY + .004, .05), G.GALV)
for s in (-1, 1):
    b.cylinder((GX_ + s * .045, 2.37, 1.24), (GX_ + s * .075, 2.37, 1.24), .008, "brushed_steel", segments=8)
    b.cylinder((GX_ + s * .075, 2.37, 1.24), (GX_ + s * .085, 2.37, 1.24), .012, "brushed_steel", segments=6)
b.cylinder((GX_, 2.395, 1.255), (GX_, 2.42, 1.255), .006, "brushed_steel", segments=8)
b.cylinder((GX_, 2.42, 1.255), (GX_, 2.427, 1.255), .016, G.BLACK, segments=12)
b.tube_path([(GX_ - .085, 2.37, 1.24), (-3.36, 2.37, 1.24), (-3.36, 2.37, 1.56), (-3.36, LY, 1.56)], .005, "brushed_steel", bend_radius=.04, segments=8)
b.tube_path([(GX_ + .085, 2.37, 1.24), (-2.45, 2.37, 1.24), (-2.45, 2.37, 1.68), (-2.45, LY, 1.68)], .005, "brushed_steel", bend_radius=.04, segments=8)
for x, z in ((-3.36, 1.56), (-2.45, 1.68)):
    b.cylinder((x, LY - .01, z), (x, LY + .03, z), .014, "brushed_steel", segments=6)
# small drain pots on the plenum floor (filter house drains)
for x in (-1.0, .4):
    b.tube_path([(x, LY - .05, .6), (x, LY + .12, .6), (x, LY + .12, ZP + .1)], .021, G.PIPE, bend_radius=.06, segments=12)
    b.cylinder((x, LY + .12, ZP), (x, LY + .12, ZP + .1), .05, G.GALV, segments=12)

# ---------------------------------------------------------------------------------------------- bollards at the original positions
for i in range(4):
    x = 3.5 - i * 2.34
    P.bollard(b, x, 2.82, ZP, .70, r=.0841, bands=((.27, .08), (.42, .08)))

# ---------------------------------------------------------------------------------------------- silencer + transition duct (-X side, into the turbine hall roof)
SY0, SY1, SZ0, SZ1 = -2.2, -.2, 5.4, 6.9
SX0, SX1 = -CX, -5.45
b.box(((SX0 + SX1) / 2, (SY0 + SY1) / 2, (SZ0 + SZ1) / 2), (SX0 - SX1, SY1 - SY0, SZ1 - SZ0), G.GALV)
for x in (SX0 - .05, (SX0 + SX1) / 2, SX1 + .05):
    for (y, z, sy, sz) in ((SY0 - .03, (SZ0 + SZ1) / 2, .06, SZ1 - SZ0 + .12), (SY1 + .03, (SZ0 + SZ1) / 2, .06, SZ1 - SZ0 + .12),
                           ((SY0 + SY1) / 2, SZ0 - .03, SY1 - SY0 + .12, .06), ((SY0 + SY1) / 2, SZ1 + .03, SY1 - SY0 + .12, .06)):
        b.box((x, y, z), (.1, sy, sz), G.GREY)
for k in range(1, 4):
    z = SZ0 + k * (SZ1 - SZ0) / 4
    b.box(((SX0 + SX1) / 2, SY0 - .02, z), (SX0 - SX1 - .2, .04, .05), G.GREY)
# transition: tapered elbow down to the hall roof
TX0, TX1 = SX1, -6.35
b.box(((TX0 + TX1) / 2, (SY0 + SY1) / 2, (5.1 + SZ1) / 2), (TX0 - TX1, SY1 - SY0 - .3, SZ1 - 5.1), G.GALV)
b.box(((TX0 + TX1) / 2, (SY0 + SY1) / 2, 5.3), (TX0 - TX1 + .3, SY1 - SY0, .1), G.GREY)
# knee braces from the -X frame girt (Z 3.9) out to the silencer's outer end (cantilevered; the duct lands on the
# turbine hall roof, so no legs inside the hall)
for y in (SY0 + .15, SY1 - .15):
    G.angle_brace(b, (-FXC - .05, y, 3.95), (SX1 + .15, y, SZ0 - .04), .075, .008, G.GREY, up=(0, 1, 0))
    b.box((SX1 + .15, y, SZ0 - .02), (.2, .12, .04), G.GREY)

# ---------------------------------------------------------------------------------------------- finish
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=["Gas turbine environment/GT02 filter house"],
                                        pivot_codex_local=[-PIVOT[0], 0, -PIVOT[1]]))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-3.221, .92, .075), (-9.081, 5.356), 57.912)
land = G.world_view("robot_landing", FRAME, PIVOT, (-1.0, 1.0, 11.24), (-3.232, 2.3, 13.241), 35)
gauge_v = G.world_view("close_gauge", FRAME, PIVOT, FRAME.world(2.6, 1.6, -3.6), FRAME.world(2.9, 1.42, -2.38), 35)
debris_v = G.world_view("close_debris", FRAME, PIVOT, FRAME.world(1.2, 2.2, -5.0), FRAME.world(2.66, 2.9, -2.7), 35)
side_v = G.world_view("side_ladders", FRAME, PIVOT, FRAME.world(-12.0, 3.0, -4.0), FRAME.world(-4.5, 3.5, 0.0), 30)
P.finish(ASSET, b, {
    "semantic": "gas_turbine_inlet_filter_house", "scenario": "gitex-05", "name": "Inlet filter house GT-02 (fictional)",
    "frame": "Blender X = -x, Y = -z, Z = y of Codex part GT02_filter_house (origin (-7.049, 0, 14.093), yaw -31.277); asset placed with yaw +148.723",
    "inspected_face": {"plane_y_before_recentre": FY, "x": [-BX, BX], "z": [BZ0, BZ1],
                       "note": "front intake bank = Codex local z -2.70, x +-3.715, y 1.82..6.80 (QA markers)"},
    "placement": place,
    "notes": "Ten hood rows + head canopy, 4 bays; filter face 0.85 m behind the face plane; gauge/debris/fan stay separate."},
    box=(13.0, 9.5, 8.6), diag=(10, 18), tris=(20000, 150000),
    views=[ref, land, gauge_v, debris_v, side_v,
           ("hero", V((14, 15, 9)), V((0, 0, 3.6)), 35)])
