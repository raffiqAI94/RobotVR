"""adnoc.pipe_rack_p203 - "Transfer gallery P-203" (fictional).

A 16 m two-tier steel pipe rack section.

Structure (Blender axes, X = rack length, Y = width):
  * three portal frames at x = -6, 0, +6 (6 m bays); W250 columns (web in the frame plane) on chamfered concrete
    pedestals with grout, base plates, stiffeners, 4 double-nutted anchor bolts and an earth strap each.
  * lower tier beams (top 4.60 m) with bolted end plates and haunches that stop at 4.22 m: the space between the
    columns stays clear from ground to 4.2 m (no low bracing, columns only at the frame lines).
  * upper tier beams (top 5.60 m) with 45 degree knee braces (from 5.0 m); longitudinal struts at both tiers along
    the column lines with knee braces above 4.4 m; plan bracing under the upper tier in the -X bay.
Pipes (8): lower tier DN300 insulated (aluminium jacket) on T-shoes, DN250, DN200 insulated on shoes, DN200,
DN150; upper tier DN150 insulated on shoes, DN100, DN80. Bare lines sit on wear pads with U-bolts; insulated
shoes are guided at the middle frame. Lines run the full section and end in weld-neck + blind flanges (tie-in
points to the next section). Ladder-type cable tray with cables on the upper tier (+Y side).
Access: caged ladder outside the -X frame (in a reserved side band y < -1.6) to a small landing at 4.95 m
beside the upper tier, with handrails. Ladder stiles / landing rails stop at 6.0 m because of the 6.1 m box limit.
Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Euler

# Variant a: rack P-203 itself (with the access ladder). Variant b: the identical 16 m module for the rest of the rack
# line (no ladder). Both run their lines and cable tray exactly to x = +-8.0 so adjacent modules join without a gap.
VARIANT = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else "a"
ASSET = "adnoc.pipe_rack_p203" if VARIANT == "a" else "adnoc.pipe_rack_16m"
rlib.reset()
b = rlib.Builder(ASSET)

STEEL = "painted_steel_grey"
GALV = "galvanized_steel"
PIPE = "painted_steel"
CLAD = "aluminium_cladding"

FX = (-7.5, 0.0, 7.5)          # frame lines: on the original TransferGallery columns (navigation keeps those)
CY = 1.875                      # column centre |y|: on the original column pedestals (|y| 1.38..2.38)
CD, CW = .25, .25               # column depth (along Y) and flange width (along X)
ZPED = .3                       # pedestal top
ZL, ZU = 4.6, 5.6               # tier beam tops
BH = .25                        # beam depth
XEND = 8.0                      # lines and tray run to the module ends: continuous with the next module


def bolt_heads(center, normal, offsets, d=.02, mat=GALV, nut_side=True):
    """Bolt heads (and nuts on the far side at `nut_side` distance) for a plate connection."""
    n = Vector(normal).normalized()
    _, u, v = P.basis(n)
    for a, c in offsets:
        p = Vector(center) + u * a + v * c
        b.cylinder(p, p + n * d * .65, d * .95, mat, segments=6)
        b.cylinder(p, p + n * d * 1.1, d / 2, mat, segments=8)


# ---------------------------------------------------------------------------------------------- columns
for x in FX:
    for s in (-1, 1):
        y = s * CY
        P.pedestal(b, x, y, .6, .6, ZPED, chamfer=.03)
        top = P.base_plate(b, x, y, ZPED, .42, .42, t=.03, mat=STEEL, bolt_d=.03, inset=.055, grout=.03)
        for i in (-1, 1):
            for j in (-1, 1):
                P.hex_nut(b, (x + i * (.21 - .055), y + j * (.21 - .055), top + .006 + .027), (0, 0, 1), .03, GALV, h=.016)
        b.i_beam((x, y, top), (x, y, ZU), CD, CW, .009, .014, STEEL, up=(0, 1, 0))
        b.box((x, y, ZU + .008), (.3, .3, .016), STEEL, bevel=.003)                       # cap plate
        for dx, dy, sx, sy in ((.0, CD / 2 + .045, .012, .09), (.0, -CD / 2 - .045, .012, .09)):   # base stiffeners
            with b.frame(rlib.frame_matrix((x + dx, y + dy, top), z=(1, 0, 0))):
                b.prism([(-.045, 0), (.045, 0), (.045, .04), (-.045, .16)] if dy > 0 else [(-.045, 0), (.045, 0), (.045, .16), (-.045, .04)], -.006, .006, STEEL)
        # earth boss + copper strap down the pedestal into a ground clamp
        b.box((x + CW / 2 + .015, y, .55), (.03, .05, .05), STEEL)
        b.tube_path([(x + CW / 2 + .03, y, .55), (x + CW / 2 + .06, y, .5), (x + .36, y, .33), (x + .36, y, -.0)], .006, "copper", bend_radius=.04, segments=8)
        b.cylinder((x + .36, y, -.05), (x + .36, y, .05), .02, "copper", segments=10)

# ---------------------------------------------------------------------------------------------- cross beams
YIN = CY - CD / 2               # column inner flange face
for x in FX:
    for zt in (ZL, ZU):
        zc = zt - BH / 2
        b.i_beam((x, -YIN + .015, zc), (x, YIN - .015, zc), BH, .15, .007, .011, STEEL)
        for s in (-1, 1):
            b.box((x, s * (YIN - .0075), zc), (.17, .015, BH + .06), STEEL, bevel=.002)     # end plate
            bolt_heads((x, s * (YIN - .015), zc), (0, -s, 0), [(a, c) for a in (-.05, .05) for c in (-.1, 0, .1)], d=.02)
    # lower tier haunches (bottom at 4.22) - keep 4.2 m clear
    for s in (-1, 1):
        y0 = s * (YIN - .015)
        with b.frame(rlib.frame_matrix((x, y0, ZL - BH), z=(1, 0, 0), x=(0, -s, 0))):
            b.prism([(0, 0), (.6, 0), (0, s * (ZL - BH - 4.22))], -.0045, .0045, STEEL)
        ln = math.hypot(.6, ZL - BH - 4.22)
        ang = math.atan2(ZL - BH - 4.22, .6)
        b.box((x, y0 - s * .3, (ZL - BH + 4.22) / 2), (.15, ln, .011), STEEL, rot=Euler((s * ang, 0, 0)))
    # upper tier knee braces (angles) from 5.0 m to the beam soffit
    for s in (-1, 1):
        p0 = Vector((x - .0, s * YIN, 5.0)); p1 = Vector((x, s * (YIN - .38), ZU - BH))
        b.angle(p0 + Vector((-.04, 0, 0)), p1 + Vector((-.04, 0, 0)), .08, .008, STEEL, up=(1, 0, 0))
        for p in (p0, p1):
            b.box(p + Vector((-.0, -s * .04 if p is p0 else 0, -.0)), (.012, .14 if p is p0 else .16, .14 if p is p0 else .06), STEEL)

# ---------------------------------------------------------------------------------------------- longitudinal struts + braces
for s in (-1, 1):
    y = s * CY
    for zt, h in ((ZL, .2), (ZU, .2)):
        for x0, x1 in ((FX[0], FX[1]), (FX[1], FX[2])):
            b.i_beam((x0 + .015, y, zt - h / 2), (x1 - .015, y, zt - h / 2), h, .1, .006, .009, STEEL)
            for xe, sg in ((x0, 1), (x1, -1)):
                b.box((xe + sg * .1, y, zt - h / 2), (.2, .01, h - .03), STEEL)            # fin plate on the column web
                bolt_heads((xe + sg * .14, y + .005, zt - h / 2), (0, 1, 0), [(a, c) for a in (-.03, .03) for c in (-.05, .05)], d=.016)
    for x in FX:
        for sg in (-1, 1):
            if (x == FX[0] and sg < 0) or (x == FX[2] and sg > 0):
                continue
            p0 = Vector((x + sg * CW / 2, y, 4.95)); p1 = Vector((x + sg * .6, y, ZU - .2))
            b.angle(p0, p1, .07, .007, STEEL, up=(0, 1, 0))
            # lower tier: gusset plate under the strut end (stays above the 4.2 m clearance)
            with b.frame(rlib.frame_matrix((x + sg * CW / 2, y, ZL - .2), z=(0, 1, 0), x=(sg, 0, 0))):
                b.prism([(0, 0), (.45, 0), (0, sg * (ZL - .2 - 4.24))], -.005, .005, STEEL)
# plan bracing under the upper tier in the -X bay
for s in (-1, 1):
    a = Vector((FX[0] + .2, -s * (YIN - .1), ZU - BH - .02)); c = Vector((FX[1] - .2, s * (YIN - .1), ZU - BH - .02))
    b.angle(a, c, .08, .008, STEEL, up=(0, 0, 1))
    for p in (a, c):
        b.box(p + Vector((0, 0, .02)), (.3, .3, .01), STEEL)

# ---------------------------------------------------------------------------------------------- pipes
LINES = [  # (y, tier_top, nps, insulation thickness, shoe height, coating of bare lines)
    (-1.2, ZL, 12, .05, .15, PIPE), (-.55, ZL, 10, 0, 0, "painted_steel_grey"), (.08, ZL, 8, .05, .15, PIPE),
    (.66, ZL, 8, 0, 0, "painted_steel_green"), (1.18, ZL, 6, 0, 0, "painted_steel_yellow"),
    (-1.05, ZU, 6, .04, .1, PIPE), (-.5, ZU, 4, 0, 0, "painted_steel_grey"), (-.05, ZU, 3, 0, 0, PIPE)]
for y, zt, nps, ins, sh, coat in LINES:
    r = P.OD[nps] / 2
    zc = zt + (sh if ins else .01) + r
    P.pipe(b, (-XEND, y, zc), (XEND, y, zc), nps, coat, seg=40 if r > .1 else 32, caps=False)
    if ins:
        R = r + ins
        xa = XEND
        b.cylinder((-xa, y, zc), (xa, y, zc), R, CLAD, segments=40, caps=False)
        n = int(2 * xa / .9)
        for k in range(n + 1):                                      # jacket bands
            xk = -xa + .05 + (2 * xa - .1) * k / n
            b.cylinder((xk - .01, y, zc), (xk + .01, y, zc), R + .002, GALV, segments=40, caps=False)
        for x in FX:
            P.pipe_shoe(b, x, y, zt, r, along=(1, 0, 0), h=sh, length=.32)
            if x == FX[1]:
                P.guide_angles(b, x, y, zt, along=(1, 0, 0), gap=max(.1, r * 1.1))
    else:
        for x in FX:
            b.box((x, y, zt + .005), (.18, max(.08, r * 1.2), .01), GALV)             # wear pad
            P.u_bolt(b, (x, y, zc), (1, 0, 0), r, zt)

# ---------------------------------------------------------------------------------------------- cable tray (upper tier, +Y)
TY0, TY1 = .85, 1.45
TZ = ZU + .06
for x in FX:
    for y in (TY0 - .03, TY1 + .03):
        b.box((x, y, ZU + .03), (.08, .05, .06), GALV)
        b.box((x, y, ZU + .006), (.14, .08, .012), GALV)
for y, sg in ((TY0, 1), (TY1, -1)):
    a = Vector((-XEND, y, TZ + .05)); c = Vector((XEND, y, TZ + .05))
    if sg < 0:
        a, c = c, a
    b.channel(a, c, .1, .04, .003, GALV)
nr = int(2 * XEND / .3)
for k in range(nr + 1):
    x = -XEND + .02 + (2 * XEND - .04) * k / nr
    b.box((x, (TY0 + TY1) / 2, TZ + .01), (.035, TY1 - TY0, .02), GALV)
for x in (-XEND, XEND):
    b.box((x, (TY0 + TY1) / 2, TZ + .05), (.006, TY1 - TY0, .1), GALV)                  # end splice plates
for k, (yy, rr) in enumerate(((.92, .022), (.98, .028), (1.05, .018), (1.11, .025), (1.18, .03), (1.26, .02), (1.33, .024))):
    b.cylinder((-XEND + .01, yy, TZ + .02 + rr), (XEND - .01, yy, TZ + .02 + rr), rr, "black_plastic", segments=10)

# ---------------------------------------------------------------------------------------------- ladder + landing (-X end)
if VARIANT == "a":
    LX0 = FX[0] - CW / 2            # column outer face
    LZ = 4.95
    LY0, LY1 = -2.3, -1.65
    PXA = LX0 - .4                  # landing outer edge (cantilevered from the end column: no ground posts, so nothing
                                    # stands outside the original column pedestals at robot height)
    for y in (LY0 + .03, LY1 - .03):                                   # landing frame angles + cantilever beams
        b.box(((PXA - .05 + LX0) / 2, y, LZ - .04), (LX0 - PXA + .05, .06, .08), GALV)
    for x in (PXA - .02, LX0 - .03):
        b.box((x, (LY0 + LY1) / 2, LZ - .04), (.06, LY1 - LY0, .08), GALV)
    b.box((LX0 + .05, -CY, LZ - .06), (.1, .2, .02), GALV)                                     # bracket to the column
    b.grating(PXA - .05, LY0, LX0, LY1, LZ, "steel_grating", pitch=.03)
    RH = 1.05
    P.rail_posts(b, [(PXA - .02, LY0 + .03, LZ), (LX0 - .02, LY0 + .03, LZ)], height=RH)
    P.rail_posts(b, [(PXA - .02, LY1 - .03, LZ), (LX0 - .02, LY1 - .03, LZ), (LX0 - .02, -1.95, LZ)], height=RH)
    # knee braces from the end column to the landing's outer edge (all above 3.6 m)
    for y in (-2.2, -1.75):
        b.angle(Vector((LX0 - .01, y, 3.6)), Vector((PXA + .05, y, LZ - .1)), .06, .006, GALV, up=(0, 1, 0))
    # ladder foot on the column pedestal line (x within the original pedestal, which ends at x = -8.13)
    P.ladder(b, (LX0 - .3, -1.975, 0), LZ, (1, 0, 0), width=.45, ext=1.0, standoff=.2, cage=False)
    # fall-arrest rail on the ladder centre line instead of a cage (a cage would project past the original end column)
    b.box((LX0 - .3 + .02, -1.975, (0.3 + LZ + .9) / 2), (.03, .05, LZ + .6), GALV)


# ---------------------------------------------------------------------------------------------- finish
P.finish(ASSET, b, {
    "semantic": "pipe_rack", "name": "Transfer gallery P-203" if VARIANT == "a" else "Pipe rack module 16 m", "scenario": "adnoc", "variant": VARIANT,
    "orientation": "rack length along X, frames at x=-7.5/0/+7.5, columns at y=+-1.875 (on the original columns); ladder on the -X end column, landing cantilevered at 4.95 m",
    "clearance": "between the columns (|y| < 1.75) nothing below z = 4.22 m (haunch soffit); lower-tier beam soffit 4.35 m",
    "notes": "Two-tier portal-frame rack, 8 lines (3 insulated), shoes/guides/U-bolts, cable tray, caged ladder to a 4.95 m landing. Lines end in blind flanges at x=+-7.98 (section tie-ins)."},
    box=(16.1, 4.75, 6.1), diag=(9.5, 18.0), tris=(20000, 120000),
    colliders=[("col_%d%s" % (i, "ab"[k]), (x, s * CY, 2.9), (.3, .3, 5.8)) for i, x in enumerate(FX) for k, s in enumerate((-1, 1))] +
              [("pipes", (0, 0, 5.2), (16.0, 3.9, 1.5))] + ([("ladder", (FX[0] - CW / 2 - .7, -1.975, 3.0), (.8, .8, 6.0))] if VARIANT == "a" else []),
    views=[("close_base", Vector((1.6, -3.6, 1.6)), Vector((0, -CY, .6)), 35),
           ("under", Vector((-4.5, 0.0, 1.8)), Vector((3.0, 0, 4.6)), 30),
           ("close_shoes", Vector((-1.6, -3.5, 4.2)), Vector((0, -.6, 4.8)), 35),
           ("close_ladder", Vector((-9.5, -4.0, 3.5)), Vector((-6.6, -1.9, 3.8)), 35),
           ("hero", Vector((11.0, -14.0, 9.0)), Vector((0, 0, 2.8)), 35),
           ("robot_front", Vector((-9.0, 9.0, 1.8)), Vector((0, 0, 3.0)), 35),
           ("robot_rear", Vector((9.0, -9.0, 1.8)), Vector((0, 0, 3.0)), 35)])
