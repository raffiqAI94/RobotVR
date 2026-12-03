"""gx.refinery.rack_pipes - 72 m two-tier refinery pipe rack with a dense pipe bundle, GITEX sector gitex-02 (fictional).

Replaces the visual of "Oil refinery environment/P204 supported pipe rack" (Codex part P204_supported_pipe_rack,
origin RefineryPipeRack (2.78, 0, 1.555), yaw 0; ProcessFieldAndRefinery.cs). The original renderer already fills its
beams with ten lanes, so the bundle cannot be added beside them: this asset carries the structure too, on the exact
original grid. Mapping (asset front +Y = Codex -x, the road/camera side): Blender X = z, Y = -x, Z = y (Codex local).

Kept from the original: frames at z = 3 + 7j (j = 0..9), columns at x 4.1 / 8.4 on 0.92 x 1.02 x 0.74 pedestals,
lower tier beam top 4.985, upper tier beam top 6.445, column tops 7.35 (QA "Top of rack column nearest right" at
(4.1, 7.35, 10)), lines from z -3 to 69. Nothing below 4.6 m inside x 3.3..8.7, z 16.6..21.3 (forced draft cooler
under the rack); the P-204 pumps (x 1.05..3.49, z 11.7..16.5) are untouched: nothing of this asset is below
4.6 m at x < 3.9 within z 10..21 (the expansion loops sit at frames 3 and 6, z 24 and 45).
Lines (16): lower tier NPS 20 insulated (front, expansion loop to the front at frame 3), 16, 12 ins, 10, 8, 14 ins,
6, 4; upper tier NPS 18 insulated (front, loop at frame 6), 10 ins, 8, 6 ins, 6, 4, 3, 2. Insulated lines: aluminium
jacket with bands on T-shoes; bare lines on wear pads with U-bolts; guides at alternate frames. Cable tier at 7.2 m
with two ladder trays and cables. X-bracing in bays 4 and 7 (none near the cooler), knee braces, longitudinal struts.
Pivot: footprint centre on the ground.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector

ASSET = "gx.refinery.rack_pipes"
FRAME = G.CodexFrame((2.78, 0.0, 1.555), 0.0, -90.0)
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
STEEL = G.GALV
ALONG = FRAME.d(0, 0, 1)                 # pipe direction (Codex +z) in Blender


def C(x, y, z):
    return FRAME.p(x, y, z)


def D(x, y, z):
    return FRAME.d(x, y, z)


def cwf(a, c, h=.3, w=None, mat=STEEL, up=None):
    G.wf(b, C(*a), C(*c), h=h, w=w, mat=mat, up=None if up is None else tuple(D(*up)))


FZ = [3 + 7 * j for j in range(10)]
CXS = (4.1, 8.4)
ZL, ZU, ZT = 4.985, 6.445, 7.30          # tier tops (lower, upper, cable)
Z0, Z1 = -3.0, 69.0
COOLER = (3.3, 8.7, 16.6, 21.3)

# ---------------------------------------------------------------------------------------------- structure
for z in FZ:
    for x in CXS:
        q = C(x, 0, z)
        P.pedestal(b, q.x, q.y, 1.02, .92, .74)
        top = P.base_plate(b, q.x, q.y, .74, .45, .4, t=.025, bolt_d=.024, inset=.06, grout=.03)
        cwf((x, top, z), (x, 7.35, z), h=.3, w=.25, up=(1, 0, 0))
        b.box(C(x, 7.36, z), (.3, .32, .02), STEEL)
        # earth strap down the pedestal
        b.box(C(x - .463, .45, z + .25), (.03, .006, .55), "copper")
    cwf((3.85, ZL - .15, z), (8.65, ZL - .15, z), h=.3, w=.18)
    cwf((3.85, ZU - .175, z), (8.65, ZU - .175, z), h=.35, w=.2)
    cwf((3.95, ZT - .075, z), (8.55, ZT - .075, z), h=.15, w=.1)
    for x, s in ((4.1, 1), (8.4, -1)):                       # knee braces under the upper tier (frame plane)
        G.angle_brace(b, C(x + s * .14, ZU - 1.15, z), C(x + s * .95, ZU - .36, z), .08, .008, STEEL, up=tuple(D(0, 0, 1)))
for x in CXS:                                                  # longitudinal struts, knee braces, X-bracing
    for i in range(len(FZ) - 1):
        za, zb = FZ[i], FZ[i + 1]
        cwf((x, ZL - .1, za + .12), (x, ZL - .1, zb - .12), h=.2, w=.12)
        cwf((x, ZU - .1, za + .12), (x, ZU - .1, zb - .12), h=.2, w=.12)
        for zz, s in ((za, 1), (zb, -1)):
            G.angle_brace(b, C(x, ZU - 1.3, zz + s * .1), C(x, ZU - .22, zz + s * 1.1), .075, .008, STEEL, up=tuple(D(1, 0, 0)))
        if i in (4, 7):
            G.angle_brace(b, C(x, 1.0, za + .2), C(x, ZL - .25, zb - .2), .1, .01, STEEL, up=tuple(D(1, 0, 0)))
            G.angle_brace(b, C(x, 1.0, zb - .2), C(x, ZL - .25, za + .2), .1, .01, STEEL, up=tuple(D(1, 0, 0)))

# ---------------------------------------------------------------------------------------------- lines
# (name, nps, insulation, tier top, loop) ; laid out front (x 4.225) to back (x 8.275) with 0.1 / 0.12 m gaps
LOWER = [("L1", 20, .075, True), ("L2", 16, 0, False), ("L3", 12, .06, False), ("L4", 10, 0, False), ("L5", 8, 0, False),
         ("L6", 14, .065, False), ("L7", 6, 0, False), ("L8", 4, 0, False)]
UPPER = [("U1", 18, .075, True), ("U2", 10, .06, False), ("U3", 8, 0, False), ("U4", 6, .05, False), ("U5", 6, 0, False),
         ("U6", 4, 0, False), ("U7", 3, 0, False), ("U8", 2, 0, False)]
INNER0, INNER1 = 4.1 + .15, 8.4 - .15


def layout(lines, gap):
    widths = [G.OD[n] + 2 * ins for _, n, ins, _ in lines]
    total = sum(widths) + gap * (len(lines) - 1)
    x = INNER0 + (INNER1 - INNER0 - total) / 2
    out = []
    for (name, nps, ins, loop), w in zip(lines, widths):
        out.append((name, nps, ins, loop, x + w / 2))
        x += w + gap
    return out


def supports(xc, nps, ins, top, zs, guide_every=2):
    r = G.OD[nps] / 2 + ins
    for k, z in enumerate(zs):
        q = C(xc, top, z)
        if ins > 0:
            G.shoe(b, q.x, q.y, top, r, ALONG, h=.1, length=.35)
            if k % guide_every == 0:
                P.guide_angles(b, q.x, q.y, top, along=tuple(ALONG), gap=max(.11, r * 1.1) + .02)
        else:
            G.wear_pad_ubolt(b, C(xc, top + .008 + r, z), ALONG, r, top)


def run_line(xc, nps, ins, top, loop_z=None, loop_out=0.0, loop_w=3.0, near_blind=True):
    """Full-length line on a tier; optional plan expansion loop to the front (-x) centred on frame z loop_z."""
    r = G.OD[nps] / 2 + ins
    yc = top + (.1 if ins else .008) + r
    pts = [(xc, yc, Z0)]
    if loop_z is not None:
        za, zb = loop_z - loop_w / 2, loop_z + loop_w / 2
        pts += [(xc, yc, za), (xc - loop_out, yc, za), (xc - loop_out, yc, zb), (xc, yc, zb)]
    pts.append((xc, yc, Z1))
    bp = [C(*p) for p in pts]
    if ins:
        G.ins_route(b, bp, nps, ins=ins, band_every=1.2)
    else:
        G.bare_route(b, bp, nps)
    if not ins and nps in P.FL:                                     # blind flanges at the section ends
        P.blind_end(b, C(xc, yc, Z0) - ALONG * 0.0, -ALONG, nps)
        P.blind_end(b, C(xc, yc, Z1), ALONG, nps)
    zs = [z for z in FZ if loop_z is None or abs(z - loop_z) > loop_w / 2]
    supports(xc, nps, ins, top, zs)
    return yc


for tier, top, gap in ((LOWER, ZL, .1), (UPPER, ZU, .12)):
    for name, nps, ins, loop, xc in layout(tier, gap):
        if loop:
            lz = FZ[3] if tier is LOWER else FZ[6]
            out = 3.3 if tier is LOWER else 2.8
            run_line(xc, nps, ins, top, loop_z=lz, loop_out=out, loop_w=3.2 if tier is LOWER else 2.8)
            # loop support: cantilever beam from the front column at the frame, knee brace, shoe under the cross run
            xo = xc - out
            cwf((4.1 - .15, top - .15, lz), (xo - .45, top - .15, lz), h=.3 if tier is LOWER else .25, w=.15)
            G.angle_brace(b, C(4.1 - .15, top - 1.6, lz), C(xo + .3, top - .3, lz), .1, .01, STEEL, up=tuple(D(0, 0, 1)))
            q = C(xo, top, lz)
            G.shoe(b, q.x, q.y, top, G.OD[nps] / 2 + ins, ALONG, h=.1, length=.4)
        else:
            run_line(xc, nps, ins, top)

# ---------------------------------------------------------------------------------------------- cable tier
for xt in (5.1, 7.3):
    G.ladder_tray(b, C(xt, ZT, Z0), C(xt, ZT, Z1), width=.6, side_h=.1, rung_every=.45, cables=4)

# ---------------------------------------------------------------------------------------------- finish
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=["Oil refinery environment/P204 supported pipe rack"]))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-.87, .92, -2.98), (-10.66, 1.04), 37.27)
near = G.world_view("near_frames", FRAME, PIVOT, (2.5, 1.6, 8.0), (9.0, 5.5, 22.0), 30)
loop_v = G.world_view("loop", FRAME, PIVOT, (0.5, 3.0, 18.0), FRAME.world(4.0, 5.2, 24.0), 30)
P.finish(ASSET, b, {
    "semantic": "pipe_rack", "scenario": "gitex-02", "name": "P-204 pipe rack with bundle (fictional)",
    "frame": "Blender X = z, Y = -x, Z = y of Codex part P204_supported_pipe_rack (origin (2.78, 0, 1.555), yaw 0); asset placed with yaw -90",
    "qa": {"rack_column_top_codex_local": [4.1, 7.35, 10]},
    "keep_clear": {"cooler_below_4.6m_codex_xz": list(COOLER), "pumps": "nothing below 4.6 m at x < 3.9"},
    "placement": place,
    "notes": "Structure on the original grid + 16 lines (6 insulated), 2 plan expansion loops to the front, 2 cable trays."},
    box=(73.0, 9.0, 7.6), diag=(70, 75), tris=(40000, 150000),
    views=[ref, near, loop_v, ("hero", V((-30, 26, 18)), V((0, 0, 4)), 35), ("end", V((42, 6, 5)), V((30, 0, 5)), 40)])
