"""cd.scba_rack_r2 - "Breathing apparatus rack" SCBA-R2: free-standing wall-type readiness rack in appliance bay 3
with 8 self-contained breathing apparatus sets, 8 masks, 8 helmets and 16 spare cylinders (fictional, no maker marks).

Upgrade-in-place visual for catalogue object SCBA-R2 (original mesh ReadinessRack, scene pos (-2.45, 0.42, 22.33),
yaw 0; the bay floor is at y 0.42). Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw 0.
  Blender +X = scene +x (east), +Y = scene +z (north), +Z up; pivot = original pivot (z 0 = bay floor).
Original bounds (Blender axes): x -2.375..2.375, y -0.615..0.605, z 0..2.695 (4.75 x 1.22 x 2.695, diag 5.59, class 4.5-9).
Facts kept: rack stays in bay 3; it FACES SOUTH (-Y), towards the bay door and the robot landing (local (-0.10, -5.83));
the aim point (0.01, 0.42, 1.33) is on the back board behind the sets; sets hang on the board as in the original
(original back panel at y 0.42..0.54).

Contents: red steel frame (5 SHS posts on channel outrigger feet with anchor plates/bolts, top beam, intermediate
rails), grey back board with stiffeners and strut mounting rails, 8 SCBA sets (contoured backplate on a hook bracket,
6.8 l composite cylinder valve-down with valve, handwheel and cylinder strap, pressure reducer, padded shoulder straps
with reflective strips, waist belt with buckle, pressure gauge and demand valve on their hoses), full-face masks on
hooks, helmet shelf with 8 fire helmets (visor, neck curtain, reflective band), readiness header board, label holders,
lower cradle rack with 16 spare cylinders (valves with protective caps) and a restraint bar.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

ASSET = "cd.scba_rack_r2"
rlib.reset()
b = rlib.Builder(ASSET)
V = Vector
RED, GREY, GALV, SS, BLK, YEL, WHITE = ("painted_steel_red", "painted_steel_grey", "galvanized_steel", "brushed_steel",
                                         "black_plastic", "painted_steel_yellow", "painted_steel")
POSTS = (-2.29, -1.145, 0.0, 1.145, 2.29)
YP = .37                       # post centre line (y)
YB = .33                       # front face of the back board
ZTOP = 2.68


def strap(pts, w, t, mat, hint=(0, -1, 0)):
    """Flat strap (webbing / padded strap) along a polyline: one oriented box per segment, width across `hint` x dir."""
    pts = [V(p) for p in pts]
    hv = V(hint).normalized()
    for p0, p1 in zip(pts, pts[1:]):
        d = p1 - p0
        L = d.length
        if L < 1e-5:
            continue
        d.normalize()
        s = d.cross(hv)
        if s.length < 1e-5:
            s = d.cross(V((1, 0, 0)))
        s.normalize()
        n = s.cross(d).normalized()
        b.box((p0 + p1) / 2, (w, L + t * .8, t), mat, rot=Matrix((s, d, n)).transposed())


# ---------------------------------------------------------------------------------------------- frame
for x in POSTS:
    # outrigger foot: C100 channel on its back, along y, with end anchor plates
    b.box((x, 0, .006), (.12, 1.17, .012), RED, bevel=.002)
    for s in (-1, 1):
        b.box((x + s * .057, 0, .05), (.008, 1.17, .1), RED, bevel=.002)
    b.box((x, 0, .094), (.122, 1.15, .012), RED, bevel=.002)
    for y in (-.52, .52):
        b.box((x, y, .1), (.13, .1, .012), RED, bevel=.002)
        for dx in (-.035, .035):
            P.anchor_bolt(b, (x + dx, y, .106), .012, proj=.03)
    # post (SHS 60) with base plate and diagonal strut to the front of the foot
    b.box((x, YP, .1 + .008), (.14, .14, .016), RED, bevel=.003)
    b.box((x, YP, (ZTOP - .1 + .116) / 2), (.06, .06, ZTOP - .1 - .116), RED, bevel=.006)
    a, c_ = V((x, -.5, .1)), V((x, YP - .03, 1.05))
    d = c_ - a
    b.box((a + c_) / 2, (.05, .05, d.length), RED, rot=d.normalized().to_track_quat("Z", "Y"), bevel=.004)
    b.box((x, -.5, .112), (.07, .07, .016), RED, bevel=.002)
b.box((0, YP, ZTOP - .05), (4.72, .08, .1), RED, bevel=.008)                                   # top beam
b.box((0, YP, 1.94), (4.66, .06, .06), RED, bevel=.005)                                         # shelf rail
b.box((0, YP, .72), (4.66, .06, .06), RED, bevel=.005)                                          # lower rail
# back board (four panels between posts, folded edges, vertical stiffeners) + strut mounting rails
for i in range(4):
    x0, x1 = POSTS[i] + .03, POSTS[i + 1] - .03
    xc, w = (x0 + x1) / 2, x1 - x0
    b.box((xc, YB + .01, 1.4), (w, .02, 1.94), GREY, bevel=.004)
    for k in (-1, 1):
        b.box((xc + k * w / 6, YB + .024, 1.4), (.04, .008, 1.9), GREY, bevel=.002)
    for z in (1.0, 1.34, 1.72):
        b.box((xc, YB - .018, z), (w - .02, .041, .041), GALV)
        b.box((xc, YB - .04, z), (w - .02, .004, .012), GALV)                                    # strut slot lips
for x in POSTS:
    for z in (.75, 1.9, 2.55):
        P.hex_nut(b, (x, YP - .03, z), (0, -1, 0), .012, GALV)

# ---------------------------------------------------------------------------------------------- SCBA sets
SETS = [c + o for c in (-1.725, -.575, .575, 1.725) for o in (-.27, .27)]
ZBP = .80                      # backplate bottom


def scba_set(xs, k):
    yb1 = YB - .042            # backplate back (on the hook bracket)
    yb0 = yb1 - .035
    # hook bracket on the strut rail
    b.box((xs, YB - .055, 1.34), (.08, .03, .05), GALV, bevel=.003)
    b.box((xs, yb1 + .004, 1.34), (.06, .012, .09), GALV)
    # contoured backplate
    with b.frame(Matrix.Translation((xs, (yb0 + yb1) / 2, ZBP + .3))):
        b.box((0, 0, 0), (.3, .035, .6), BLK, bevel=.014)
        for sx in (-1, 1):
            b.box((sx * .12, -.02, 0), (.04, .012, .5), BLK, bevel=.004)
        b.box((0, -.02, .26), (.22, .012, .05), BLK, bevel=.004)
    cy = yb0 - .088
    zc0, zc1 = ZBP + .12, ZBP + .56
    # composite cylinder, valve down
    b.lathe([(.0, zc1 + .055), (.04, zc1 + .05), (.07, zc1 + .03), (.083, zc1), (.085, zc1 - .02), (.085, zc0 + .02), (.08, zc0 - .005),
             (.06, zc0 - .03), (.03, zc0 - .045), (.022, zc0 - .047)], BLK, segments=40, base=(xs, cy, 0), caps=False)
    b.cylinder((xs, cy, zc1 - .11), (xs, cy, zc1 - .02), .0862, YEL, segments=40, caps=False)     # shoulder band
    b.cylinder((xs, cy, zc0 + .14), (xs, cy, zc0 + .26), .0862, WHITE, segments=40, caps=False)   # label band
    b.box((xs - .03, cy - .087, zc0 + .2), (.06, .002, .03), BLK)
    # cylinder strap + buckle
    b.cylinder((xs, cy, zc0 + .32), (xs, cy, zc0 + .36), .088, BLK, segments=40, caps=False)
    b.box((xs, cy - .09, zc0 + .34), (.04, .008, .05), SS, bevel=.002)
    # valve, handwheel, reducer
    zv = zc0 - .047
    b.cylinder((xs, cy, zv), (xs, cy, zv - .035), .018, SS, segments=16)
    b.box((xs, cy, zv - .05), (.05, .04, .035), SS, bevel=.004)
    b.cylinder((xs - .025, cy, zv - .05), (xs - .05, cy, zv - .05), .012, SS, segments=12)
    b.cylinder((xs + .025, cy, zv - .05), (xs + .045, cy, zv - .05), .012, SS, segments=12)
    b.cylinder((xs + .045, cy, zv - .05), (xs + .062, cy, zv - .05), .028, BLK, segments=20)     # rubber handwheel
    for j in range(8):
        a = 2 * math.pi * j / 8
        b.cylinder((xs + .05, cy + .03 * math.cos(a), zv - .05 + .03 * math.sin(a)), (xs + .058, cy + .03 * math.cos(a), zv - .05 + .03 * math.sin(a)),
                   .004, BLK, segments=6)
    red_ = V((xs - .075, cy + .02, zv - .045))
    b.box(red_, (.05, .045, .06), SS, bevel=.006)                                                  # pressure reducer
    b.cylinder(red_ + V((.025, -.0, 0)), V((xs - .05, cy, zv - .05)), .008, SS, segments=10)
    # padded shoulder straps hanging down the front, reflective strips, buckles
    top = ZBP + .58
    for sx in (-1, 1):
        x0 = xs + sx * .075
        pts = [V((x0, yb0 + .005, top - .02)), V((x0 + sx * .01, yb0 - .06, top + .01)), V((x0 + sx * .02, cy - .1, top - .08)),
               V((x0 + sx * .03, cy - .11, top - .28)), V((x0 + sx * .04, cy - .1, top - .5)), V((x0 + sx * .05, cy - .07, top - .66))]
        strap(pts, .065, .02, BLK)
        strap([p + V((0, -.011, 0)) for p in pts[2:5]], .018, .003, YEL)
        lo = pts[-1]
        b.box(lo + V((0, 0, -.025)), (.05, .012, .03), SS, bevel=.003)                              # strap buckle
        strap([lo + V((0, 0, -.04)), lo + V((0, .02, -.15)), lo + V((sx * -.01, .04, -.22))], .03, .004, BLK)
    # waist belt halves hanging from the backplate bottom
    for sx in (-1, 1):
        p0 = V((xs + sx * .15, yb0 + .01, ZBP + .06))
        strap([p0, p0 + V((sx * .06, -.04, -.05)), p0 + V((sx * .07, -.08, -.22)), p0 + V((sx * .06, -.09, -.32))], .05, .008, BLK)
    b.box((xs + .22, yb0 - .085, ZBP - .27), (.06, .02, .045), BLK, bevel=.004)                     # belt buckle
    b.box((xs + .22, yb0 - .096, ZBP - .27), (.035, .004, .02), SS)
    # gauge hose up the right strap to the contents gauge, MP hose up the left strap to the demand valve
    rx = xs + .095
    b.tube_path([red_ + V((0, -.02, .03)), V((rx, cy - .06, zv + .05)), V((rx + .01, cy - .12, top - .45)), V((rx + .02, cy - .13, top - .33))],
                .006, BLK, bend_radius=.03, segments=8)
    P.gauge(b, V((rx + .02, cy - .13, top - .33)), (0, 0, 1), (0, -1, 0), dia=.055, stem=.012, case_mat=BLK)
    lx = xs - .095
    b.tube_path([red_ + V((-.02, -.02, 0)), V((lx, cy - .06, zv + .02)), V((lx - .01, cy - .12, top - .45)), V((lx - .02, cy - .13, top - .36))],
                .007, BLK, bend_radius=.03, segments=8)
    dv = V((lx - .02, cy - .145, top - .33))
    b.box(dv, (.05, .045, .06), BLK, bevel=.012)                                                    # demand valve
    b.cylinder(dv + V((0, -.022, 0)), dv + V((0, -.03, 0)), .018, RED, segments=16)                # bypass button
    b.cylinder(dv + V((0, 0, .03)), dv + V((0, 0, .045)), .02, SS, segments=16)                    # connector
    # full-face mask on a hook above the set
    hz = 1.78
    b.box((xs, YB - .02, hz + .1), (.03, .04, .03), GALV, bevel=.003)
    b.tube_path([V((xs, YB - .03, hz + .1)), V((xs, YB - .08, hz + .1)), V((xs, YB - .08, hz + .14))], .005, GALV, bend_radius=.02, segments=8)
    mc = V((xs, YB - .14, hz))
    with b.frame(rlib.frame_matrix(mc, z=(0, -1, -.15), x=(1, 0, 0))):
        with b.frame(Matrix.Diagonal((.78, 1.0, 1.0, 1.0))):
            b.torus((0, 0, 0), (0, 0, 1), .1, .019, BLK, segments=32, segments2=8)                    # face seal frame
            b.lathe([(.098, -.002), (.08, .016), (.05, .028), (0, .034)], "glass", segments=32)        # visor
            b.lathe([(.11, -.005), (.1, -.05), (.07, -.07), (0, -.075)], BLK, segments=32, caps=False)  # mask body
        b.cylinder((0, -.098, .02), (0, -.11, .06), .032, BLK, segments=20)                         # DV port
        b.cylinder((0, -.11, .06), (0, -.115, .07), .026, SS, segments=20)
        b.cylinder((0, -.075, .03), (0, -.075, .045), .016, BLK, segments=16)                       # speech diaphragm
        for sx in (-1, 1):
            b.tube_path([V((sx * .075, .02, -.02)), V((sx * .09, .02, -.06)), V((0, .13, -.06))], .006, BLK, bend_radius=.03, segments=6)
    P.text_plate(b, (xs, YB + .0, .66), (0, -1, 0), .13, .04, lines=1, screws=False)               # set label


for k, xs in enumerate(SETS):
    scba_set(xs, k)

# ---------------------------------------------------------------------------------------------- helmet shelf + helmets
ZS = 1.97
b.box((0, YB - .22, ZS - .01), (4.62, .44, .02), GREY, bevel=.004)
b.box((0, YB - .44, ZS + .01), (4.62, .02, .06), GREY, bevel=.004)                              # front lip
for x in POSTS:
    with b.frame(rlib.frame_matrix((x, YB - .02, ZS - .02), z=(1, 0, 0), x=(0, -1, 0))):
        b.prism([(0, 0), (.4, 0), (0, .32)], -.004, .004, RED)                                    # shelf bracket (below the shelf)
for k, xs in enumerate(SETS):
    hc = V((xs, YB - .2, ZS))
    with b.frame(Matrix.Translation(hc) @ Matrix.Diagonal((.86, 1.1, 1.0, 1.0))):
        b.lathe([(.16, .0), (.155, .012), (.14, .03), (.142, .07), (.13, .12), (.1, .16), (.06, .185), (0, .195)], WHITE, segments=40)
        b.torus((0, 0, .065), (0, 0, 1), .1435, .005, YEL, segments=40, segments2=4)                # reflective band
        b.lathe([(.15, .055), (.156, .055), (.143, .132), (.137, .132), (.15, .055)], "glass", segments=16, arc=math.radians(96),
                start=math.radians(-138))                                                          # retracted visor (front, -Y)
        for a_ in (-138, -42):
            ca, sa = math.cos(math.radians(a_)), math.sin(math.radians(a_))
            b.cylinder((ca * .14, sa * .14, .095), (ca * .162, sa * .162, .095), .012, BLK, segments=12)   # visor pivots
        b.lathe([(.152, .0), (.158, .0), (.18, -.05), (.174, -.05), (.152, .0)], BLK, segments=16, arc=math.radians(150),
                start=math.radians(15))                                                            # neck curtain (back)
    b.box((xs, hc.y, ZS + .19), (.02, .2, .03), WHITE, bevel=.008)                                 # comb
    P.text_plate(b, (xs, YB - .45, ZS + .01), (0, -1, 0), .12, .035, lines=1, screws=False)        # shelf label

# ---------------------------------------------------------------------------------------------- header board
b.box((0, YP - .05, 2.45), (4.66, .02, .26), WHITE, bevel=.004)
b.box((0, YP - .062, 2.555), (4.66, .004, .04), RED)
# V-018: real ID plates (ID only, no Arabic; RemasterPipeline/signs S-C30): set numbers on the header plates and the
# rack ID on the top beam. Faces are sign materials on UV 0..1 quads, 1.5 mm proud of their plates.
for i in range(8):
    x = -2.04 + i * .583
    P.text_plate(b, (x, YP - .061, 2.43), (0, -1, 0), .42, .14, lines=0, mat=WHITE, screws=False)
    yq = YP - .061 - .002 - .0015
    b.quad([(x - .06, yq, 2.43 - .04), (x + .06, yq, 2.43 - .04), (x + .06, yq, 2.43 + .04), (x - .06, yq, 2.43 + .04)], "sign.S-C30_SET%d" % (i + 1))
yq = YP - .04 - .0015
b.quad([(-.25, yq, ZTOP - .05 - .06), (.25, yq, ZTOP - .05 - .06), (.25, yq, ZTOP - .05 + .06), (-.25, yq, ZTOP - .05 + .06)], "sign.S-C30_SCBA-R2")

# ---------------------------------------------------------------------------------------------- spare cylinder rack
ZR = .115
for y in (-.3, .12):
    b.box((0, y, ZR), (4.66, .05, .03), RED, bevel=.003)                                            # cradle rails
for i in range(4):
    xc = (POSTS[i] + POSTS[i + 1]) / 2
    for j in range(4):
        x = xc - .39 + j * .26
        for y in (-.3, .12):
            with b.frame(rlib.frame_matrix((x, y, ZR + .015), z=(0, -1, 0), x=(1, 0, 0))):
                b.prism([(-.1, 0), (.1, 0), (.1, .045), (.07, .03), (.04, .02), (0, .017), (-.04, .02), (-.07, .03), (-.1, .045)],
                        -.012, .012, RED)                                                           # saddle
        cz = ZR + .015 + .017 + .085
        b.lathe([(0, -.3), (.04, -.295), (.07, -.278), (.083, -.25), (.085, -.23), (.085, .26), (.08, .29), (.06, .32), (.03, .335), (.022, .337)],
                BLK if (i + j) % 3 else GREY, segments=36, base=(x, .02, cz), axis=(0, -1, 0), caps=False)
        b.cylinder((x, -.25, cz), (x, -.18, cz), .0862, YEL, segments=36, caps=False)
        b.cylinder((x, -.317, cz), (x, -.36, cz), .018, SS, segments=16)                            # valve
        b.box((x, -.37, cz), (.045, .03, .04), SS, bevel=.004)
        b.lathe([(.034, 0), (.034, .05), (.028, .06), (0, .062)], BLK, segments=20, base=(x, -.37, cz), axis=(0, -1, 0))  # cap
b.cylinder((-2.33, -.44, .45), (2.33, -.44, .45), .012, GALV, segments=12)                        # restraint bar
for x in POSTS:
    b.box((x, -.44, .28), (.03, .03, .36), RED, bevel=.003)

# ---------------------------------------------------------------------------------------------- finish
ENV = ((-2.375, -.615, 0.0), (2.375, .605, 2.695))
LAND = V((-.101, -5.83, 0)); AIM = V((.007, .42, 1.334))
P.finish(ASSET, b, {
    "semantic": "scba_rack", "name": "Breathing apparatus rack SCBA-R2", "scenario": "civildefence", "catalogue_id": "SCBA-R2",
    "placement": {"upgrade_in_place": "SCBA-R2", "offset": [0, 0, 0], "yaw_deg": 0,
                  "frame": "original ReadinessRack mesh frame: Blender +X = scene +x (east), +Y = scene +z (north)"},
    "orientation": "rack faces SOUTH (-Y): sets, masks, helmets, labels and spare-cylinder valves face the bay door and the robot; "
                   "back board and posts at +Y",
    "aim_local_m": list(AIM), "landing_local_m": [LAND.x, LAND.y],
    "original_bounds_m": [[-2.375, -.615, 0], [2.375, .605, 2.695]]},
    box=(4.75, 1.22, 2.695), diag=(4.5, 8.99), tris=(40000, 120000), envelope=ENV, footprint=(-2.375, -.615, 2.375, .605),
    colliders=[("rack", (0, 0, 1.34), (4.72, 1.2, 2.68))],
    views=[("robot_view", V((LAND.x, LAND.y, 1.25)), AIM, 35),
           ("hero", V((-3.2, -3.4, 2.2)), V((0, 0, 1.2)), 35),
           ("close_sets", V((-.2, -1.5, 1.4)), V((-.6, .1, 1.1)), 40),
           ("close_mask_helmet", V((.9, -.9, 2.0)), V((.575, .1, 1.85)), 40),
           ("close_spares", V((1.4, -1.3, .7)), V((1.2, -.1, .3)), 40),
           ("side", V((3.4, -1.2, 1.6)), V((1.6, 0, 1.2)), 35)])
