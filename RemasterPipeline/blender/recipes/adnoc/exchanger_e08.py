"""adnoc.exchanger_e08 - "Heat exchanger E-08" (fictional), two shell-and-tube units E-08A / E-08B in series.

Each unit (TEMA AES style, 30" shell, 7.2 m): channel with bolted flat cover and cover davit at the -X end,
bolted girth flanges, shell with girth welds, reinforced nozzles, vents/drains, nameplate, lifting lugs, dished
shell cover at the +X end; two steel saddles (web, ribs, wear plate, base plate, anchor bolts, earth strap) on
chamfered concrete piers.

Piping (Blender axes; units side by side along Y, A at -Y, B at +Y):
  * tube side: inlet drops from grade at -Y into the A channel top nozzle; A channel bottom -> crossover under
    the channels -> B channel bottom; B channel top -> outlet to grade at +Y.
  * shell side: inlet from grade at -Y into the A shell top (rear); A shell bottom (front) -> crossover -> B shell
    bottom (front); B shell top (rear) -> outlet to grade at +Y.
  * crossovers rest on a concrete sleeper; risers enter grade through sleeves; pressure gauges and bimetal
    thermometers on the inlet/outlet lines.
  * E-08B shell is insulated (aluminium jacket with bands).
Pivot: footprint centre on the ground (recentred after building).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib, bmesh
from mathutils import Vector, Euler

ASSET = "adnoc.exchanger_e08"
rlib.reset()
b = rlib.Builder(ASSET)

SHELL = "painted_steel_green"
PIPE = "painted_steel"
STEEL = "painted_steel_grey"
GALV = "galvanized_steel"
CLAD = "aluminium_cladding"

R = .381                    # 30" shell outside radius
ZC = 1.3                    # shell centreline
UY = (-.8, .8)              # unit centrelines (A, B)
XS0, XS1 = -3.55, 3.65      # shell body
FT = .08                    # girth flange thickness (each)
FR = .49                    # girth flange outer radius
XCH0 = XS0 - FT - .55       # channel barrel start (towards -X)
XSAD = (-2.55, 2.65)        # saddles
ZPIER = .45


TC = FT + .03               # flat channel cover thickness


def girth_joint(x, y, nb=28, mat=SHELL, cover=False):
    """Pair of body flanges at x (gasket plane) with studs + nuts. cover=True: the -X side is a flat bolted cover."""
    for s in (-1, 1):
        if cover and s < 0:
            prof = [(0, 0), (FR - .006, 0), (FR, .006), (FR, TC - .006), (FR - .006, TC), (R * .6, TC), (R * .55, TC + .02), (0, TC + .02)]
        else:
            prof = [(R, 0), (FR - .006, 0), (FR, .006), (FR, FT - .006), (FR - .006, FT), (R + .03, FT), (R, FT + .05)]
        b.lathe(prof, mat, segments=56, base=(x + s * .0015, y, ZC), axis=(s, 0, 0), caps=False)
    b.cylinder((x - .0015, y, ZC), (x + .0015, y, ZC), FR - .055, "black_plastic", segments=48)
    bc = FR - .032
    for i in range(nb):
        a = 2 * math.pi * (i + .5) / nb
        p = Vector((x, y + bc * math.cos(a), ZC + bc * math.sin(a)))
        ta = TC if cover else FT
        b.cylinder(p - Vector((ta + .055, 0, 0)), p + Vector((FT + .055, 0, 0)), .012, GALV, segments=8)
        for s, t in ((-1, ta), (1, FT)):
            b.cylinder(p + Vector((s * (t + .0015), 0, 0)), p + Vector((s * (t + .033), 0, 0)), .025, GALV, segments=6)


def nozzle(x, y, side, nps, length, mat=SHELL, pad=True, ins=0.0):
    """Radial nozzle on the shell/channel (side: unit vector in the YZ plane), returns flange gasket point + axis.
    The integral nozzle flange is flange A of a joint; the returned hub end is where the pipe starts."""
    d = Vector(side).normalized()
    c = Vector((x, y, ZC))
    rn = P.OD[nps] / 2
    if pad:                                   # curved reinforcing pad following the shell
        w = rn * 3.4
        arc = 2 * math.asin(min(.95, rn * 1.7 / R))
        b.lathe([(R - .002, 0), (R + .012, 0), (R + .012, w), (R - .002, w), (R - .002, 0)], mat, segments=16,
                base=(x - w / 2, y, ZC), axis=(1, 0, 0), arc=arc, start=-arc / 2, xdir=d)
    b.cylinder(c + d * (R - .02), c + d * (R + length), rn, mat, segments=P.seg_for(rn))
    if ins:
        b.cylinder(c + d * (R + ins - .01), c + d * (R + length - .12), rn + ins * .8, CLAD, segments=P.seg_for(rn))
    gp = c + d * (R + length + P.GASKET / 2)
    hub_a, hub_b = P.joint(b, gp, d, nps, mat, mat_b=PIPE)
    return hub_b


def small_valve(x, y, side, plug_mat=GALV):
    """DN25 vent/drain: boss on the shell, root valve, plug."""
    d = Vector(side).normalized()
    c = Vector((x, y, ZC))
    b.cylinder(c + d * (R - .01), c + d * (R + .04), .024, SHELL, segments=12)
    o = P.instrument_valve(b, c + d * (R + .04), d, handle=(1, 0, 0))
    b.cylinder(o, o + d * .02, .012, plug_mat, segments=6)


def saddle(x, y):
    P.pedestal(b, x, y, .62, 1.12, ZPIER, chamfer=.03)
    top = P.base_plate(b, x, y, ZPIER, .34, 1.0, t=.025, mat=STEEL, bolt_d=.024, inset=.06, grout=.025)
    R1 = R + .012
    n = 14
    arc = [(R1 * math.sin(math.radians(-60 + 120 * k / n)), ZC - R1 * math.cos(math.radians(-60 + 120 * k / n))) for k in range(n + 1)]
    with b.frame(rlib.frame_matrix((x, y, 0), z=(1, 0, 0), x=(0, 1, 0))):
        # local x = world Y offset, local y = world Z, local z = world X
        b.prism([(px, pz) for px, pz in [(-.46, top), (.46, top), (.46, top + .06), (arc[-1][0] + .02, arc[-1][1])] + arc[::-1][1:-1] + [(arc[0][0] - .02, arc[0][1]), (-.46, top + .06)]],
                -.007, .007, STEEL)
    yh, zh = arc[-1][0] + .02, arc[-1][1]
    for yy in (-.42, -.22, 0.0, .22, .42):                          # ribs, up to the web's top edge
        a_ = abs(yy)
        if a_ < yh - .02:
            zt = ZC - math.sqrt(max(R1 * R1 - yy * yy, 0))
        else:
            zt = top + .06 + (zh - top - .06) * (.46 - a_) / (.46 - yh)
        b.box((x, y + yy, (top + zt) / 2), (.3, .012, zt - top), STEEL)
    b.box((x, y, top + .006), (.3, .94, .012), STEEL)                                   # bottom flange of the web
    b.lathe([(R, 0), (R1, 0), (R1, .34), (R, .34), (R, 0)], STEEL, segments=16, base=(x - .17, y, ZC), axis=(1, 0, 0),
            arc=math.radians(130), start=-math.radians(65), xdir=(0, 0, -1))           # wear plate
    # earth boss + copper strap to ground
    b.box((x + .155, y - .4, top + .1), (.02, .05, .05), STEEL)
    b.tube_path([(x + .165, y - .4, top + .1), (x + .2, y - .4, top + .05), (x + .36, y - .4, ZPIER - .02), (x + .36, y - .4, 0)], .006, "copper", bend_radius=.03, segments=8)
    b.cylinder((x + .36, y - .4, -.05), (x + .36, y - .4, .05), .02, "copper", segments=10)


for ui, y in enumerate(UY):
    ins = .05 if ui == 1 else 0.0
    # shell + girth welds
    b.cylinder((XS0, y, ZC), (XS1, y, ZC), R, SHELL, segments=56, caps=False)
    for xw in (-1.15, 1.25):
        P.weld(b, (xw, y, ZC), (1, 0, 0), R, SHELL)
    # front girth joint, channel barrel, channel/cover joint, flat cover with davit lug
    girth_joint(XS0 - FT - .0015, y)
    b.cylinder((XCH0, y, ZC), (XS0 - 2 * FT - .003, y, ZC), R, SHELL, segments=56, caps=False)
    girth_joint(XCH0 - FT - .0015, y, cover=True)
    XCV = XCH0 - FT - .003 - TC - .02                            # cover outer face (incl. centre boss)
    b.box((XCV - .04, y, ZC + .2), (.08, .03, .12), SHELL, bevel=.004)                # cover lifting lug
    b.cylinder((XCV - .055, y - .025, ZC + .22), (XCV - .055, y + .025, ZC + .22), .012, GALV, segments=12)
    # rear joint and dished shell cover
    girth_joint(XS1 + FT + .0015, y)
    XR0 = XS1 + 2 * FT + .003
    b.cylinder((XR0, y, ZC), (XR0 + .18, y, ZC), R, SHELL, segments=56, caps=False)
    b.lathe([(R, 0), (R * .97, .06), (R * .88, .13), (R * .7, .2), (R * .45, .25), (0, .27)], SHELL, segments=56, base=(XR0 + .18, y, ZC), axis=(1, 0, 0), caps=False)
    small_valve(XR0 + .1, y, (0, 0, 1))
    # nozzles: channel top/bottom (DN200), shell top rear / bottom front (DN250)
    xc = (XCH0 + XS0 - 2 * FT) / 2
    ch_top = nozzle(xc, y, (0, 0, 1), 8, .2)
    ch_bot = nozzle(xc, y, (0, 0, -1), 8, .16)
    sh_top = nozzle(XS1 - .7, y, (0, 0, 1), 10, .15, ins=ins)
    sh_bot = nozzle(XS0 + .65, y, (0, 0, -1), 10, .16)
    small_valve(XS1 - 1.3, y, (0, 0, 1))
    small_valve(XS1 - 1.6, y, (0, 0, -1))
    sv = -1 if ui == 0 else 1
    small_valve(xc + .1, y, (0, sv * .7071, .7071))                  # channel vent
    small_valve(xc + .1, y, (0, sv * .7071, -.7071))                 # channel drain
    # lifting lugs, nameplate bracket
    for xl in (XS0 + 1.0, XS1 - 1.0):
        with b.frame(rlib.frame_matrix((xl, y, ZC + R - .005), z=(1, 0, 0), x=(0, 1, 0))):
            b.prism([(-.07, 0), (.07, 0), (.05, .1), (0, .12), (-.05, .1)], -.012, .012, SHELL)
    s = -1 if ui == 0 else 1
    yp = y + s * (R + .06 + ins)
    b.box((0, y + s * (R + ins + .02), ZC + .05), (.1, .07 + ins, .02), SHELL)
    P.nameplate(b, (0, yp, ZC + .05), (0, s, 0), w=.26, h=.16)
    b.box((0, yp - s * .004, ZC + .05), (.28, .006, .18), SHELL)
    # saddles
    for xs in XSAD:
        saddle(xs, y)
    # insulation on E-08B (jacket + bands), stops short of the girth flanges
    if ins:
        xa, xb_ = XS0 + .12, XS1 - .12
        b.cylinder((xa, y, ZC), (xb_, y, ZC), R + ins, CLAD, segments=56, caps=False)
        for xe, sg in ((xa, -1), (xb_, 1)):
            b.cylinder((xe, y, ZC), (xe + sg * .05, y, ZC), R + ins, CLAD, segments=56, r2=R + .004, caps=False)
        nb = int((xb_ - xa) / .9)
        for k in range(nb + 1):
            xk = xa + .04 + (xb_ - xa - .08) * k / nb
            if min(abs(xk - xs) for xs in XSAD) < .25:
                continue
            b.cylinder((xk - .01, y, ZC), (xk + .01, y, ZC), R + ins + .002, GALV, segments=56, caps=False)
    if ui == 0:
        A = dict(ch_top=ch_top, ch_bot=ch_bot, sh_top=sh_top, sh_bot=sh_bot, xc=xc)
    else:
        B = dict(ch_top=ch_top, ch_bot=ch_bot, sh_top=sh_top, sh_bot=sh_bot, xc=xc)
    # cover davit (outer side): post on brackets from the channel barrel, arm over the cover lug, chain
    yd = y + s * (R + .2)
    xd = XCH0 + .1
    for zb in (ZC - .15, ZC + .15):
        b.box((xd, y + s * (R + .1), zb), (.08, .22, .03), SHELL)
    b.cylinder((xd, yd, ZC - .25), (xd, yd, ZC + R + .4), .0445, GALV, segments=16)
    b.cylinder((xd, yd, ZC - .25), (xd, yd, ZC - .27), .06, GALV, segments=16)
    arm = [(xd, yd, ZC + R + .4), (xd, yd, ZC + R + .52), (XCV - .055, yd, ZC + R + .52), (XCV - .055, y, ZC + R + .52)]
    b.tube_path(arm, .03, GALV, bend_radius=.12, segments=12)
    b.cylinder((XCV - .055, y, ZC + R + .52), (XCV - .055, y, ZC + .26), .006, GALV, segments=6)

# ---------------------------------------------------------------------------------------------- interconnecting piping
r8, r10 = P.OD[8] / 2, P.OD[10] / 2
ZX = .26                                  # crossover centreline (resting on a sleeper)
for key, nps, r in (("ch_bot", 8, r8), ("sh_bot", 10, r10)):
    a_, c_ = A[key], B[key]
    x = a_.x
    P.route(b, [a_, (x, a_.y, ZX), (x, c_.y, ZX), c_], nps, PIPE)
    b.box((x, 0, (ZX - r - .012 - P.EMBED) / 2), (.45, 1.0, ZX - r - .012 + P.EMBED), "concrete", bevel=.02)    # sleeper
    b.box((x, 0, ZX - r - .006), (.3, .3, .012), GALV)
    P.u_bolt(b, (x, 0, ZX), (0, 1, 0), r, ZX - r - .012)
YDROP = 1.55
for key, nps, r, src, s, xg in (("ch_top", 8, r8, A, -1, None), ("ch_top", 8, r8, B, 1, None),
                               ("sh_top", 10, r10, A, -1, None), ("sh_top", 10, r10, B, 1, None)):
    p0 = src[key]
    zt = ZC + R + .66 if nps == 10 else ZC + R + .62
    pts = [p0, (p0.x, p0.y, zt), (p0.x, s * YDROP, zt), (p0.x, s * YDROP, -P.EMBED)]
    P.route(b, pts, nps, PIPE)
    P.grade_sleeve(b, p0.x, s * YDROP, r)
    # pressure gauge + bimetal thermometer on the riser
    d = Vector((-1 if key == "ch_top" else 1, 0, 0))
    P.gauge_on_pipe(b, (p0.x, s * YDROP, 1.75), r, out=d, face=(0, s, 0))
    tz = 1.05
    c = Vector((p0.x, s * YDROP, tz))
    b.cylinder(c + d * (r - .01), c + d * (r + .05), .02, PIPE, segments=12)
    b.cylinder(c + d * (r + .05), c + d * (r + .07), .016, GALV, segments=6)
    P.gauge(b, c + d * (r + .07) + Vector((0, 0, -.0)), d, (0, s, 0), dia=.1, stem=.06)
    # riser guide: a small strut post from a pad next to the riser
    gx = p0.x + (.38 if key == "ch_top" else -.38)
    P.pedestal(b, gx, s * YDROP, .3, .3, .08)
    b.box((gx, s * YDROP, .08 + .006), (.16, .16, .012), GALV)
    b.box((gx, s * YDROP, (.092 + 1.5) / 2), (.06, .06, 1.5 - .092), GALV, bevel=.003)
    b.box(((gx + p0.x) / 2, s * YDROP, 1.45), (abs(gx - p0.x), .05, .05), GALV)
    b.torus((p0.x, s * YDROP, 1.45), (0, 0, 1), r + .012, .008, GALV, segments=24, segments2=6)

# ---------------------------------------------------------------------------------------------- finish
xs = [v.co.x for v in b.bm.verts]; ys = [v.co.y for v in b.bm.verts]
o = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
bmesh.ops.translate(b.bm, verts=b.bm.verts, vec=o)
P.finish(ASSET, b, {
    "semantic": "heat_exchanger", "name": "Heat exchanger E-08 (A/B)", "scenario": "adnoc",
    "orientation": "shells along X, channel heads at -X, rear covers at +X; E-08A at -Y, E-08B (insulated) at +Y",
    "pivot_offset_applied_m": [round(o.x, 4), round(o.y, 4), 0],
    "notes": "Two AES-style shell-and-tube exchangers in series on saddles and concrete piers; bolted channel covers with davits; crossovers on a sleeper; risers to grade; gauges and thermometers."},
    box=(9.4, 3.8, 2.7), diag=(9.2, 10.6), tris=(40000, 120000),
    colliders=[("unit_a", (o.x + .05, o.y + UY[0], ZC * .9), (8.8, 1.1, ZC * 1.8 + .2)), ("unit_b", (o.x + .05, o.y + UY[1], ZC * .9), (8.8, 1.2, ZC * 1.8 + .2))],
    views=[("close_channel", Vector((o.x - 6.2, o.y - 2.4, 1.9)), Vector((o.x - 4.0, o.y, 1.1)), 35),
           ("close_saddle", Vector((o.x - 1.0, o.y - 3.2, 1.0)), Vector((o.x - 2.5, o.y - .8, .7)), 35),
           ("close_rear", Vector((o.x + 5.8, o.y + 2.6, 2.2)), Vector((o.x + 3.6, o.y + .2, 1.3)), 35),
           ("hero", Vector((o.x + 7.5, o.y - 8.5, 5.5)), Vector((o.x, o.y, 1.0)), 35),
           ("robot_front", Vector((o.x - 5.5, o.y + 6.0, 1.8)), Vector((o.x, o.y, 1.1)), 35),
           ("robot_rear", Vector((o.x + 5.5, o.y - 6.0, 1.8)), Vector((o.x, o.y, 1.1)), 35)])
