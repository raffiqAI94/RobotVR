"""gx.desal.train_manifold - concentrate (brine) manifolds at the outlet end of one RO train, gitex-11 (fictional).

Frame = the Codex rack root ("RO-0n membrane bank", world (0, 0, 2.65 + 8.1 (n-1))): Blender X = world x,
Blender Y = world z - root z, Z = height. Place at (0, 0, root z), yaw 0. Fitted to the Codex rack: vessels at
x 2.94 / 3.97, centres 0.71 / 1.11 / 1.51 / 1.91 m, outlet end at local 6.684 with ports to 6.769; next train's motor skid
(x 2.96-4.62, local 6.22-7.05, motor up to 0.69 m and local 6.87) and flanged riser (x 3.08, local 6.64) are avoided:
manifolds stand at local 6.97, start at 0.64 m. Per train: 8 DN80 stubs with long-radius elbows from the vessel ports,
two DN150 vertical manifolds (x 3.24 / 4.27, blind-flanged bottoms), a DN150 header at 2.42 m to x 4.75 and a drop
to a floor collar east of the skid; blue grooved (Victaulic-type) couplings on every stub and between rows.
Not placed on RO-01 (its outlet end is 0.7 m from the C-02 coupling / RO-02 gauge target: no look-alike couplings there).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _waterlib as W
import parts as P
import rlib

ASSET = "gx.desal.train_manifold"
rlib.reset()
b = rlib.Builder(ASSET)
SS, BLUE = "brushed_steel", "painted_steel_blue"
YM, R6, R3 = 6.97, P.OD[6] / 2, P.OD[3] / 2
ROWS = (.71, 1.11, 1.51, 1.91)
for xv in (2.94, 3.97):
    xm = xv + .30
    for z in ROWS:
        P.route(b, [(xv, 6.745, z), (xv, YM, z), (xm - R6 + .01, YM, z)], r=R3, mat=SS, bend=.12, seg=16)
        W.victaulic(b, (xv, 6.80, z), (0, 1, 0), R3)
    if xm > 4:
        b.cylinder((xm, YM, .66), (xm, YM, 2.42), R6, SS, segments=24)          # tees into the header from below
    W.light_joint(b, (xm, YM, .66), (0, 0, 1), R6, mat=SS, nb=8, seg=24)
    b.cylinder((xm, YM, .62), (xm, YM, .64), R6 * 1.55 + .04, SS, segments=24)
    for z in (.91, 1.31, 1.71, 2.11):
        W.victaulic(b, (xm, YM, z), (0, 0, 1), R6)
    for z in ROWS:
        b.cylinder((xm, YM, z), (xm - R6 - .01, YM, z), R3 * 1.25, SS, segments=16)     # branch outlet
P.route(b, [(3.24, YM, .66), (3.24, YM, 2.42), (4.75, YM, 2.42), (4.75, YM, .0)], r=R6, mat=SS, bend=.25, seg=24)
for x in (3.75,):
    W.victaulic(b, (x, YM, 2.42), (1, 0, 0), R6)
W.victaulic(b, (4.75, YM, 1.6), (0, 0, 1), R6)
W.victaulic(b, (4.75, YM, .7), (0, 0, 1), R6)
b.lathe([(R6 + .12, -.0), (R6 + .12, .06), (R6 + .09, .09), (R6 + .01, .1), (R6 + .01, .07)], "concrete", segments=24, base=(4.75, YM, 0), caps=False)
P.finish(ASSET, b, {"semantic": "RO train concentrate manifolds (gitex-11)", "frame": "Codex rack root (world x, z - root, height)"},
         box=(2.2, .6, 2.7), tris=(2000, 25000), ground_z=0.0,
         views=[("from_aisle", (1.2, 9.5, 1.5), (3.6, 6.9, 1.4), 35), ("from_back", (3.6, 9.8, 1.8), (3.6, 6.9, 1.4), 40)])


def ctx(cb):
    """Codex rack (CoastalEnvironments.RO / Machinery, read-only) in this frame, plus the next train's skid."""
    for xv in (2.94, 3.97):
        for z in ROWS:
            cb.cylinder((xv, .042, z), (xv, 6.642, z), .129, "ctx_ivory", segments=24)
            cb.cylinder((xv, 6.642, z), (xv, 6.684, z), .135, "ctx_blue", segments=24)
            cb.cylinder((xv, 6.684, z), (xv, 6.769, z), .042, "ctx_steel", segments=12)
    for x in (2.72, 4.28):
        for sz in (.99, 3.327, 5.664):
            cb.box((x, sz, 1.30), (.11, .135, 1.96), "ctx_steel")
    cb.cylinder((2.69, -.115, 2.279), (2.69, 6.56, 2.279), .105, "ctx_steel", segments=20)
    cb.box((3.791, 6.637, .118), (1.66, .83, .18), "ctx_concrete")                      # next train's motor plinth
    cb.cylinder((3.291, 6.637, .46), (4.161, 6.637, .46), .23, "ctx_blue", segments=24)
    cb.cylinder((3.081, 6.637, .33), (3.081, 6.637, .86), .12, "ctx_steel", segments=20)
    cb.cylinder((3.081, 6.637, .845), (3.081, 6.637, .875), .17, "ctx_steel", segments=20)
    cb.cylinder((3.84, 7.8, .36), (3.84, 7.8, 2.0), .123, "ctx_steel", segments=20)
    cb.box((2.8, 4.0, .015), (9, 14, .03), "ctx_concrete")


W.ctx_previews(ASSET, ctx, [("ctx_aisle", (1.0, 9.8, 1.46), (3.6, 6.8, 1.2), 30), ("ctx_top", (5.5, 9.5, 3.6), (3.6, 6.8, .8), 35)], size=(1200, 800))
