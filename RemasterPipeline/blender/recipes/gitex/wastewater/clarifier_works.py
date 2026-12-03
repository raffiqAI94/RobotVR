"""gx.wastewater.clarifier_works - fixed works of secondary clarifier CL-02 (gitex-12), fictional and unbranded.

Frame: pivot = clarifier centre on the ground = Unity world (10.035, 0, 16.7); Blender X = Unity X, Blender Y = Unity Z
(place with yaw 0). Everything is fitted to the existing Codex clarifier (CoastalWaterworks.cs, kept): wall r 8.212-8.542
(coping 0.567), water 0.06, apron to r 10.782, handrail ring r 9.037 (posts every 14.4 deg, set in 143 mm around
165.68 deg), centre stack r <= 0.9 to 0.389, rotating bridge (lowest member, its bottom chord, at 0.411 within r 8.45).
Rule kept: inside r 8.6 nothing fixed rises above 0.40 m except at r < 0.25 (bridge sweep); nothing touches the staff
gauge, plate, foam, QA marks or the travel surface (x <= 0.98).

Built (dimensions from typical 17 m peripheral-drive secondary clarifiers, WEF MOP 8 / Metcalf & Eddy practice):
  * effluent launder: 160 mm concrete inner launder wall (r 7.56-7.72) with a 6 mm stainless V-notch weir plate
    (90 deg notches, 250 mm pitch, crest 0.15, notch bottoms 0.05 so the 0.06 water just overflows), sloped
    aluminium launder covers (algae/sun covers, 1.2 m panels) up to the wall face;
  * scum baffle (r 7.14, 0.22 above to 0.30 below water) on brackets, scum box with beach plate at 50 deg;
  * centre: concrete column drum r 1.15, anchor nuts, turntable guard cage r 0.8 (top 0.38), energy-dissipating
    feedwell r 1.95 (top 0.30) with stiffeners, rim angle and six radial supports;
  * grated walkway ring between the wall and the existing handrail (FRP/steel grating panels with edge angles),
    interrupted at the outlet pipe;
  * formwork joints and tie-hole plugs on the wall faces;
  * effluent outlet at 93.6 deg: DN400 through-wall pipe with puddle flange and flanged joint, concrete outlet chamber
    (1.4 x 1.7 x 0.75 m) with grating covers, penstock headstock with handwheel, yellow guard rails matching the ring
    (rails 0.5/1.0 m, posts 44 mm) and a 4-riser stair, DN500 outlet to a buried main, DN150 drain with gate valve;
  * lifebuoy station (135 deg) and bridge-drive local control station (115 deg) outside the handrail.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import _clarifier_ctx as C
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.wastewater.clarifier_works"
rlib.reset()
b = rlib.Builder(ASSET)
R_IN, R_OUT, RIM, WATER = 8.212, 8.542, .567, .06
A_OUT, A_SCUM = math.radians(93.6), math.radians(50.0)
CON, GALV, SS, ALU, GREY, YEL, BLK, BLUE, RED = ("concrete", "galvanized_steel", "brushed_steel", "aluminium_cladding",
                                                  "painted_steel_grey", "painted_steel_yellow", "black_plastic", "painted_steel_blue", "painted_steel_red")


def radial(a, origin_r=0.0, z=0.0):
    """Frame: local x = radial outwards at angle a, local y = tangential (counter-clockwise), z up."""
    return W.fm((math.cos(a) * origin_r, math.sin(a) * origin_r, z), z=(0, 0, 1), x=(math.cos(a), math.sin(a), 0))


def in_gap(a, centre, half):
    d = (a - centre + math.pi) % (2 * math.pi) - math.pi
    return abs(d) < half


# ------------------------------------------------------------------------------------------------ launder and weir
W.arc_band(b, 7.56, 7.72, -.30, .10, CON, step=.3)
RW = 7.549
pitch = .25
n_notch = int(2 * math.pi * RW / pitch)
dA = 2 * math.pi / n_notch
prof = [(0.0, .15), (.1, .15), (.5, .05), (.9, .15)]          # (fraction of pitch, crest height): 90 deg V-notch
ring_pts = []
for k in range(n_notch):
    for f, z in prof:
        ring_pts.append((k * dA + f * dA, z))
bm = b.bm
inner, outer = [], []
for a, z in ring_pts:
    ca, sa = math.cos(a), math.sin(a)
    inner.append((bm.verts.new((ca * (RW - .003), sa * (RW - .003), -.03)), bm.verts.new((ca * (RW - .003), sa * (RW - .003), z))))
    outer.append((bm.verts.new((ca * (RW + .003), sa * (RW + .003), -.03)), bm.verts.new((ca * (RW + .003), sa * (RW + .003), z))))
faces = []
N = len(ring_pts)
for i in range(N):
    j = (i + 1) % N
    faces.append(bm.faces.new((inner[i][0], inner[j][0], inner[j][1], inner[i][1])))
    faces.append(bm.faces.new((outer[j][0], outer[i][0], outer[i][1], outer[j][1])))
    faces.append(bm.faces.new((inner[i][1], inner[j][1], outer[j][1], outer[i][1])))
b._finish(faces, SS)
# weir clamp bolts (every 3rd crest) and launder wall drip lip
for k in range(0, n_notch, 3):
    a = k * dA + .05 * dA
    p = W.polar(a, RW - .003, .10)
    b.cylinder(p, p - V((math.cos(a), math.sin(a), 0)) * .01, .009, SS, segments=6)

# sloped launder covers (aluminium), 1.2 m panels with 6 mm gaps, stiffening ribs
n_cov = int(2 * math.pi * 7.95 / 1.2)
gap = .006 / 7.95
for k in range(n_cov):
    a0 = k * 2 * math.pi / n_cov + gap / 2
    a1 = (k + 1) * 2 * math.pi / n_cov - gap / 2
    b.lathe([(7.70, .155), (8.205, .305), (8.205, .313), (7.70, .163), (7.70, .155)], ALU, segments=4, arc=a1 - a0, start=a0)
    b.lathe([(7.692, .118), (7.70, .118), (7.70, .163), (7.692, .163), (7.692, .118)], ALU, segments=4, arc=a1 - a0, start=a0)
    for f in (.3, .7):
        a = a0 + (a1 - a0) * f
        with b.frame(radial(a)):
            ang = math.atan2(.15, .505)
            b.box((7.95, 0, .243), (.52, .012, .025), ALU, rot=Euler((0, -ang, 0)))
# launder cover rests: small brackets on the wall face every 3rd panel
for k in range(0, n_cov, 3):
    a = (k + .5) * 2 * math.pi / n_cov
    with b.frame(radial(a)):
        b.box((8.19, 0, .29), (.04, .06, .03), GALV)

# ------------------------------------------------------------------------------------------------ scum baffle and scum box
SB_HALF = .85 / 7.14 + .01
n_bf = 120
for k in range(n_bf):
    a0, a1 = k * 2 * math.pi / n_bf, (k + 1) * 2 * math.pi / n_bf
    m = (a0 + a1) / 2
    if in_gap(m, A_SCUM, SB_HALF):
        continue
    W.arc_band(b, 7.140, 7.148, -.30, .22, GREY, a0, a1, seg=1)
    if k % 5 == 0:                                      # bracket to the launder wall top
        with b.frame(radial(m)):
            b.box((7.38, 0, .215), (.48, .04, .02), GALV)
            b.box((7.61, 0, .155), (.02, .04, .13), GALV)
            b.box((7.62, 0, .10), (.08, .06, .006), GALV)
            b.box((7.155, 0, .18), (.016, .04, .08), GALV)
with b.frame(radial(A_SCUM)):
    for x0, x1 in ((6.70, 6.708), (7.47, 7.478)):
        b.box(((x0 + x1) / 2, 0, -.055), (x1 - x0, 1.7, .39), GREY)
    for s in (-1, 1):
        b.box((7.089, s * .846, -.055), (.778, .008, .39), GREY)
        b.box((7.15, s * .86, .2), (.02, .03, .08), GALV)
    for x in (6.704, 7.474):
        b.box((x, 0, .145), (.04, 1.7, .012), GALV)                 # lip angles
    b.box((7.089, 0, .072), (.76, 1.68, .006), "painted_steel_charcoal")   # wet trough floor at the overflow
    ang = math.atan2(.16, .30)
    b.box((6.55, 0, .05), (.34, 1.5, .008), GREY, rot=Euler((0, -ang, 0)))      # beach plate
    for s in (-1, 1):
        b.box((7.52, s * .6, .12), (.1, .04, .04), GALV)                 # ties to the launder wall
        b.box((6.55, s * .74, .05), (.34, .012, .1), GREY, rot=Euler((0, -ang, 0)))
    b.cylinder((7.30, 0, .02), (7.30, 0, .16), .02, SS, segments=8)       # drain valve extension spindle
    b.torus((7.30, 0, .17), (0, 0, 1), .06, .006, RED, segments=12, segments2=4)

# ------------------------------------------------------------------------------------------------ centre column and feedwell
b.lathe([(.905, .205), (1.13, .205), (1.15, .185), (1.15, -.30)], CON, segments=48, caps=False)
for k in range(12):
    a = (k + .5) * 2 * math.pi / 12
    p = W.polar(a, 1.02, .205)
    b.cylinder(p, p + V((0, 0, .02)), .016, GALV, segments=6)
    b.cylinder(p, p + V((0, 0, .05)), .009, GALV, segments=6)
for k in range(20):
    a = k * 2 * math.pi / 20
    with b.frame(radial(a)):
        b.box((.80, 0, .29), (.006, .04, .17), GALV)
W.ring_tube(b, .80, .375, .012, GALV, seg2=6)
W.ring_tube(b, .80, .215, .012, GALV, seg2=6)
W.arc_band(b, 1.95, 1.958, -.08, .30, GREY, step=.2)
W.arc_band(b, 1.958, 2.03, .292, .30, GREY, step=.2)
W.arc_band(b, 1.958, 1.966, .22, .30, GREY, step=.2)
for k in range(24):
    a = k * 2 * math.pi / 24
    with b.frame(radial(a)):
        b.box((1.983, 0, .105), (.05, .006, .37), GREY)
for k in range(6):
    a = (k + .5) * 2 * math.pi / 6
    with b.frame(radial(a)):
        b.channel((1.10, 0, .215), (1.952, 0, .215), .1, .05, .006, GALV, up=(0, 1, 0))
        b.box((1.12, 0, .20), (.06, .14, .01), GALV)

# ------------------------------------------------------------------------------------------------ walkway grating ring
GAP_OUT = 6.0 / 180 * math.pi
n_w = 44
for k in range(n_w):
    a0 = k * 2 * math.pi / n_w + .0004
    a1 = (k + 1) * 2 * math.pi / n_w - .0004
    if in_gap((a0 + a1) / 2, A_OUT, GAP_OUT):
        continue
    ro = min(C.guard_radius(a0 + (a1 - a0) * f) for f in (0, .25, .5, .75, 1)) - .078
    W.arc_band(b, 8.565, ro, -.005, .033, "steel_grating", a0, a1, seg=4)
    W.arc_band(b, 8.552, 8.565, -.005, .04, GALV, a0, a1, seg=4)
    W.arc_band(b, ro, ro + .012, -.005, .04, GALV, a0, a1, seg=4)

# ------------------------------------------------------------------------------------------------ wall finish: formwork joints, tie holes
for k in range(24):
    a = k * 2 * math.pi / 24
    with b.frame(radial(a)):
        b.box((R_OUT + .0012, 0, .23), (.003, .012, .64), BLK)
        b.box((R_IN - .0012, 0, .43), (.003, .012, .26), BLK)
    for f in (.25, .5, .75):
        aa = a + f * 2 * math.pi / 24
        c, s = math.cos(aa), math.sin(aa)
        for z in (.12, .44):
            p = V((c * R_OUT, s * R_OUT, z))
            b.cylinder(p - V((c, s, 0)) * .002, p + V((c, s, 0)) * .003, .016, "concrete_kerb", segments=6)
        p = V((c * R_IN, s * R_IN, .46))
        b.cylinder(p + V((c, s, 0)) * .002, p - V((c, s, 0)) * .003, .016, "concrete_kerb", segments=6)

# ------------------------------------------------------------------------------------------------ outlet: pipe, chamber, penstock
with b.frame(radial(A_OUT)):
    r4 = P.OD[16] / 2 * .5 + .0                       # DN400 (OD 406 mm)
    r4 = .2032
    b.cylinder((8.45, 0, .23), (9.96, 0, .23), r4, "painted_steel", segments=32)
    b.cylinder((8.55, 0, .23), (8.57, 0, .23), r4 + .12, "painted_steel", segments=32)       # puddle flange at the wall
    W.light_joint(b, (9.32, 0, .23), (1, 0, 0), r4, mat="painted_steel", nb=12, seg=32)
    b.box((9.32, 0, .015), (.3, .5, .03), CON, bevel=.008)                                    # pipe support pad
    b.box((9.32, 0, .03 + .0), (.12, .3, .02), GALV)
    # chamber walls, cover frame and covers
    x0, x1, hy, zt = 9.95, 11.35, .85, .72
    for xa, xb in ((x0, x0 + .2), (x1 - .2, x1)):
        b.box(((xa + xb) / 2, 0, (zt - P.EMBED) / 2), (xb - xa, 2 * hy, zt + P.EMBED), CON, bevel=.012)
    for s in (-1, 1):
        b.box(((x0 + x1) / 2, s * (hy - .1), (zt - P.EMBED) / 2), (x1 - x0 - .4 + .004, .2, zt + P.EMBED), CON, bevel=.012)
    b.box(((x0 + x1) / 2, 0, zt + .015), (x1 - x0 + .01, 2 * hy + .01, .03), GALV)        # (closed under the covers)
    for yc in (-.45, .2):
        b.box((10.75, yc, zt + .045), (1.12, .58, .03), "steel_grating")
    b.box((10.75, .62, zt + .045), (1.12, .24, .03), GALV)
    b.box((10.16, 0, zt + .045), (.38, 1.62, .03), GALV)                                  # chequer plate under the headstock
    for xx in (10.36, 11.32):
        b.box((xx, 0, zt + .05), (.03, 1.66, .04), GALV)
    # penstock headstock
    b.box((10.16, 0, zt + .4), (.22, .22, .7), BLUE, bevel=.01)
    b.box((10.16, 0, zt + .82), (.34, .3, .16), BLUE, bevel=.012)
    b.cylinder((10.16, 0, zt + .9), (10.16, 0, zt + 1.55), .035, "glass", segments=12)
    b.cylinder((10.16, 0, zt + .9), (10.16, 0, zt + 1.4), .016, SS, segments=8)
    P.handwheel(b, (10.16 + .26, 0, zt + .82), (1, 0, 0), .42, mat=YEL)
    b.cylinder((10.16 + .17, 0, zt + .82), (10.16 + .26, 0, zt + .82), .025, BLUE, segments=10)
    for s in (-1, 1):
        for t in (-1, 1):
            P.hex_nut(b, (10.16 + s * .085, t * .085, zt + .06), (0, 0, 1), .016)
    P.text_plate(b, (10.27, 0, zt + .4), (1, 0, 0), .16, .1, up=(0, 0, 1), mat="painted_steel", ink_mat=BLK, lines=2)
    # guard rails on the chamber top (match the ring: 0.5 / 1.0 m rails) and stair on the east (-y) side
    W.light_rail(b, [(9.99, -.70, zt + .06), (9.99, .81, zt + .06), (11.31, .81, zt + .06), (11.31, -.81, zt + .06), (11.12, -.81, zt + .06)],
                 height=1.0, mat=YEL, r=.021, toe=True, post_every=1.0, seg=10)
    P.stair(b, (10.65, -hy - .75, 0), zt + .06, (0, 1, 0), width=.8, rail_mat=YEL)
    # DN500 outlet to the buried main
    r5 = .254
    P.route(b, [(11.30, 0, .42), (12.35, 0, .42), (12.35, 0, -.45)], r=r5, mat="painted_steel", bend=.5, seg=32)
    W.light_joint(b, (11.62, 0, .42), (1, 0, 0), r5, mat="painted_steel", nb=16, seg=32)
    b.lathe([(r5 + .13, -P.EMBED), (r5 + .13, .05), (r5 + .1, .085), (r5 + .015, .095), (r5 + .015, .06)], CON, segments=32, base=(12.35, 0, 0), caps=False)
    # DN150 drain with gate valve on the west (+y) side
    e0, e1 = P.gate_valve(b, (10.55, 1.32, .32), (0, 1, 0), 6)
    P.pipe(b, (10.55, hy - .05, .32), e0, 6)
    P.route(b, [e1, (10.55, 2.05, .32), (10.55, 2.05, -.4)], nps=6, mat="painted_steel")
    P.grade_sleeve(b, 10.55, 2.05, P.OD[6] / 2)
    b.box((10.55, 1.32, .03), (.3, .3, .06), CON, bevel=.01)
    b.box((10.55, 1.32, .09), (.1, .1, .06), GALV)
    b.box((10.55, 1.32, .175), (.04, .04, .14), GALV)

# ------------------------------------------------------------------------------------------------ lifebuoy station, LCS
with b.frame(radial(math.radians(135))):
    x = 9.55
    b.box((x, 0, .01), (.22, .22, .02), GALV)
    for s in (-1, 1):
        for t in (-1, 1):
            P.hex_nut(b, (x + s * .08, t * .08, .02), (0, 0, 1), .012)
    b.cylinder((x, 0, .02), (x, 0, 1.75), .03, GALV, segments=12)
    b.cylinder((x, 0, 1.75), (x, 0, 1.76), .036, GALV, segments=12)
    b.box((x - .05, 0, 1.25), (.06, .5, .04), GALV)                     # holder arms
    for s in (-1, 1):
        b.box((x - .08, s * .23, 1.32), (.03, .03, .16), GALV)
    with b.frame(W.fm((x - .14, 0, 1.12), z=(-1, 0, 0), x=(0, 1, 0))):
        b.torus((0, 0, 0), (0, 0, 1), .29, .055, RED, segments=24, segments2=8)
        for k in range(4):
            b.torus((0, 0, 0), (0, 0, 1), .29, .0565, "painted_steel_ivory", segments=3, segments2=8, arc=.32, start=k * math.pi / 2 + math.pi / 4 - .16)
        b.torus((0, 0, 0), (0, 0, 1), .29, .062, "rubber", segments=24, segments2=4, arc=.08, start=0)
    P.text_plate(b, (x - .032, 0, 1.6), (-1, 0, 0), .3, .2, up=(0, 0, 1), mat="painted_steel", ink_mat=BLK, border_mat="painted_steel_green", lines=2)
with b.frame(radial(math.radians(115))):
    x = 9.5
    b.box((x, 0, .1 - P.EMBED / 2), (.35, .35, .2 + P.EMBED), CON, bevel=.01)
    b.box((x, 0, .21), (.2, .2, .02), GALV)
    b.cylinder((x, 0, .22), (x, 0, 1.45), .03, GALV, segments=12)
    b.box((x - .06, 0, 1.25), (.12, .26, .34), GREY, bevel=.01)
    b.box((x - .125, 0, 1.25), (.01, .2, .28), GREY)
    for z, m in ((1.33, "painted_steel_green"), (1.25, RED), (1.17, YEL)):
        b.cylinder((x - .13, 0, z), (x - .155, 0, z), .018, m, segments=10)
    b.cylinder((x - .06, 0, 1.08), (x - .06, 0, .3), .012, GALV, segments=8)
    b.box((x - .06, 0, .29), (.03, .03, .02), GALV)

# ------------------------------------------------------------------------------------------------ finish + context views
views = [("ref_camera", (-9.525, .566, 1.458), (-9.525 + 9.468, .566 + 3.217, 1.458 - 2.09), 16.1),
         ("target_side", (-9.535, -8.7, 1.458), (-1.575, -8.12, .35), 24),
         ("outlet", (-6.5, 9.5, 1.6), (-.6, 10.7, .6), 30),
         ("launder_far", (3.5, -5.0, 1.2), (7.0, 3.5, .15), 30),
         ("centre", (-3.0, -2.5, 1.2), (0, 0, .25), 35)]
man = P.finish(ASSET, b, {"semantic": "clarifier CL-02 fixed works (gitex-12)", "frame": "clarifier centre, Unity (10.035, 0, 16.7), yaw 0"},
               box=(19.0, 23.0, 2.9), tris=(10000, 60000), views=views, allow_floating=True)
# Formwork joints and tie-hole plugs sit on the existing Codex wall faces (not part of this mesh): those, and only
# those, may be reported as floating. Anything else floating fails the recipe.
bad = []
for g in man["checks"]["floating_groups"]:
    lo, hi = g["min"], g["max"]
    rs = [math.hypot(x, y) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
    if not (min(abs(r - R_OUT) for r in rs) < .012 or min(abs(r - R_IN) for r in rs) < .012) or hi[2] - lo[2] > .7:
        bad.append(g)
W.record(ASSET, "wall_mounted_details", {"floating_groups_on_existing_wall": len(man["checks"]["floating_groups"]) - len(bad), "other_floating": bad})
if bad:
    raise RuntimeError("floating parts away from the existing wall faces: %s" % bad[:5])


def ctx(cb):
    C.tank(cb)
    C.bridge_in_tank(cb)


W.ctx_previews(ASSET, ctx, views, size=(1400, 700))
