"""TatweerXR remaster: industrial component kit for asset recipes (on top of rlib.Builder).

Every function adds real, connected geometry to a Builder `b` in world coordinates (metres, Z up, +Y front).
Dimensions follow common industry references (pipe ODs per ASME B36.10, class 150 flanges per ASME B16.5,
valve face-to-face per ASME B16.10 / ISA-75.08) closely enough for close-up visuals. They are visual references,
not engineering data.

Conventions used here:
  * nps = nominal pipe size in inches (0.5 ... 16). OD[nps] is the outside diameter in metres.
  * joint(): a bolted flange pair centred on the gasket plane; flange A on the -axis side, flange B on +axis.
  * Valve/fitting functions return the world points where the connecting pipe must end (the hub end of the
    pipe-side weld-neck flange), so routing code can run pipes exactly to them: nothing floats, nothing gaps.
  * finish() builds the object, makes LODs and collider candidates, checks the hard size/diagonal/triangle
    limits and the floating-part report, exports FBX/.blend/manifest and renders Workbench previews.
"""
import os, sys, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(HERE)
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)
import bpy
import rlib
from rlib import Builder, frame_matrix as fm
from mathutils import Vector, Matrix, Euler

ALLOWED = ("galvanized_steel", "brushed_steel", "painted_steel", "painted_steel_yellow", "painted_steel_green",
           "painted_steel_grey", "painted_steel_blue", "painted_steel_red", "rusty_steel", "rubber", "concrete",
           "concrete_kerb", "steel_grating", "glass", "aluminium_cladding", "black_plastic", "copper", "emissive_white")

IN = .0254
OD = {.25: .0137, .5: .0213, .75: .0267, 1: .0334, 1.5: .0483, 2: .0603, 3: .0889, 4: .1143, 6: .1683, 8: .2191,
      10: .2731, 12: .3239, 14: .3556, 16: .4064}
# ASME B16.5 class 150 weld-neck: (flange OD, thickness incl. raised face, bolt circle, n bolts, bolt dia, hub dia, length through hub)
FL = {.5: (.090, .0112, .0603, 4, .0127, .030, .048), .75: (.100, .0127, .0699, 4, .0127, .038, .052),
      1: (.110, .0143, .0794, 4, .0127, .049, .056), 1.5: (.125, .0175, .0984, 4, .0127, .065, .062),
      2: (.150, .0191, .1207, 4, .0159, .078, .064), 3: (.190, .0238, .1524, 4, .0159, .108, .070),
      4: (.230, .0238, .1905, 8, .0159, .135, .076), 6: (.280, .0254, .2413, 8, .0191, .192, .089),
      8: (.345, .0286, .2985, 8, .0191, .246, .102), 10: (.405, .0302, .3620, 12, .0222, .305, .102),
      12: (.485, .0318, .4318, 12, .0222, .365, .114), 14: (.535, .0349, .4763, 12, .0254, .400, .127),
      16: (.595, .0365, .5398, 16, .0254, .457, .127)}
# gate valve class 150: face-to-face, pipe centre to handwheel, handwheel dia
GATE = {1: (.127, .26, .14), 1.5: (.165, .30, .16), 2: (.178, .36, .20), 3: (.203, .43, .23), 4: (.229, .52, .25),
        6: (.267, .68, .30), 8: (.292, .84, .36), 10: (.330, 1.00, .41), 12: (.356, 1.15, .46)}
CHECK_FF = {2: .203, 3: .241, 4: .292, 6: .356, 8: .495, 10: .622, 12: .698}
GLOBE_FF = {1: .184, 1.5: .222, 2: .254, 3: .298, 4: .352, 6: .451, 8: .543}
GASKET = .003
EMBED = .05     # foundations start this far below grade so they never show a gap on uneven ground


def V(p):
    return Vector(p)


def seg_for(r):
    d = 2 * r
    return 40 if d >= .3 else 32 if d >= .15 else 24 if d >= .08 else 16 if d >= .03 else 12


def basis(axis):
    """(a, u, v): unit axis and two perpendiculars; u is horizontal when possible."""
    a = Vector(axis).normalized()
    u = a.cross(Vector((0, 0, 1)))
    if u.length < 1e-3:
        u = Vector((0, 1, 0)).cross(a)
    u.normalize()
    return a, u, a.cross(u)


# ------------------------------------------------------------------------------------------------ pipes

def pipe(b, p0, p1, nps=None, mat="painted_steel", r=None, seg=None, caps=True):
    r = r or OD[nps] / 2
    b.cylinder(V(p0), V(p1), r, mat, segments=seg or seg_for(r), caps=caps)


def weld(b, p, axis, r, mat):
    """Butt-weld bead ring around a pipe of radius r."""
    b.torus(V(p), axis, r + .0008, max(.0025, r * .035), mat, segments=seg_for(r), segments2=4)


def route(b, pts, nps=None, mat="painted_steel", r=None, bend=None, seg=None, welds=True, caps=True):
    """Pipe along a polyline with long-radius elbows (1.5 D) and butt-weld beads at the elbow ends."""
    r = r or OD[nps] / 2
    pts = [V(p) for p in pts]
    br = bend if bend is not None else (1.5 * nps * IN if nps and nps >= 1 else 3 * r)
    b.tube_path(pts, r, mat, bend_radius=br, segments=seg or seg_for(r), caps=caps, bend_steps=12 if r > .05 else 8)
    if welds and r > .025:
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            d0, d1 = (p1 - p0).normalized(), (p2 - p1).normalized()
            ang = d0.angle(d1)
            if ang < 1e-3:
                continue
            back = min(br * math.tan(ang / 2), (p1 - p0).length * .49, (p2 - p1).length * .49)
            weld(b, p1 - d0 * back, d0, r, mat)
            weld(b, p1 + d1 * back, d1, r, mat)


def reducer(b, p0, p1, nps0, nps1, mat="painted_steel", eccentric=None):
    """Concentric (or eccentric, flat side towards `eccentric` direction) reducer between two pipe sizes."""
    p0, p1 = V(p0), V(p1)
    r0, r1 = OD[nps0] / 2, OD[nps1] / 2
    n = 10
    a = (p1 - p0)
    pts, rad = [], []
    for k in range(n + 1):
        t = k / n
        s = t * t * (3 - 2 * t)
        r = r0 + (r1 - r0) * s
        c = p0 + a * t
        if eccentric is not None:
            e = V(eccentric).normalized()
            c = c + e * (r0 - r)       # keep the flat side aligned with the larger pipe
        pts.append(c); rad.append(r)
    b.sweep(pts, rad, mat, segments=seg_for(max(r0, r1)))
    weld(b, pts[0], a.normalized(), r0, mat)
    weld(b, pts[-1], a.normalized(), r1, mat)
    return pts[0], pts[-1]


def flange_body(b, face, axis, nps, mat, hub=True, seg=None):
    """One class-150 flange: gasket face at `face`, body extending along +axis. hub=False: flat back (blind / body)."""
    o, t, bc, n, bd, X, Y = FL[nps]
    R, rp, rf = o / 2, OD[nps] / 2, bc / 2 - bd
    c = min(.003, t * .12)
    prof = [(0, 0), (rf, 0), (rf, .0016), (R - c, .0016), (R, .0016 + c), (R, t - c), (R - c, t)]
    prof += [(X / 2, t), (rp, Y)] if hub else [(0, t)]
    b.lathe(prof, mat, segments=seg or (40 if o > .3 else 32 if o > .15 else 20), base=V(face), axis=axis, caps=False)


def joint(b, pos, axis, nps, mat="painted_steel", mat_b=None, bolt_mat="galvanized_steel", hub_a=True, hub_b=True,
          blind_b=False, gasket_mat="black_plastic"):
    """Bolted class-150 flange joint centred on the gasket plane `pos`. Returns (hub end A, hub end B)."""
    a, u, v = basis(axis)
    p = V(pos)
    o, t, bc, n, bd, X, Y = FL[nps]
    g = GASKET
    flange_body(b, p - a * g / 2, -a, nps, mat, hub=hub_a)
    flange_body(b, p + a * g / 2, a, nps, mat_b or mat, hub=hub_b and not blind_b)
    b.cylinder(p - a * g / 2, p + a * g / 2, bc / 2 - bd * .8, gasket_mat, segments=32 if o > .2 else 20)
    nh = bd * .95; rc = (1.6 * bd + .003) / math.sqrt(3); e = g / 2 + t
    for i in range(n):
        ang = 2 * math.pi * (i + .5) / n
        q = p + (u * math.cos(ang) + v * math.sin(ang)) * bc / 2
        b.cylinder(q - a * (e + nh + .4 * bd), q + a * (e + nh + .4 * bd), bd / 2, bolt_mat, segments=8)
        for s in (-1, 1):
            b.cylinder(q + a * s * e, q + a * s * (e + nh), rc, bolt_mat, segments=6)
    return p - a * (g / 2 + Y), p + a * (g / 2 + (t if blind_b else Y))


def flange_length(nps):
    """Gasket plane to hub end of a weld-neck flange."""
    return GASKET / 2 + FL[nps][6]


def blind_end(b, pipe_end, axis, nps, mat="painted_steel", bolt_mat="galvanized_steel"):
    """Weld-neck flange on a pipe end (hub end at pipe_end, pointing along axis) closed by a bolted blind flange."""
    a = V(axis).normalized()
    joint(b, V(pipe_end) + a * flange_length(nps), a, nps, mat, bolt_mat=bolt_mat, blind_b=True)


# ------------------------------------------------------------------------------------------------ small parts

def hex_nut(b, p, axis, d, mat="galvanized_steel", h=None):
    a = V(axis).normalized()
    h = h or d * .9
    b.cylinder(V(p), V(p) + a * h, (1.5 * d + .002) / math.sqrt(3), mat, segments=6)


def anchor_bolt(b, top, d=.024, proj=None, mat="galvanized_steel", washer=True, double=False):
    """Cast-in anchor bolt through a base plate whose top surface is at `top`: plate washer, heavy nut(s), thread."""
    p = V(top)
    proj = proj or d * 2.6
    b.cylinder(p - Vector((0, 0, .02)), p + Vector((0, 0, proj)), d / 2, mat, segments=10)
    z = p.z
    if washer:
        w = d * 1.25
        b.box((p.x, p.y, z + .003), (w * 2, w * 2, .006), mat)
        z += .006
    hex_nut(b, (p.x, p.y, z), (0, 0, 1), d, mat)
    if double:
        hex_nut(b, (p.x, p.y, z + d * .9), (0, 0, 1), d, mat, h=d * .55)


def pedestal(b, cx, cy, sx, sy, h, mat="concrete", chamfer=.025):
    """Concrete plinth/pedestal from EMBED below grade to height h, chamfered edges."""
    b.box((cx, cy, (h - EMBED) / 2), (sx, sy, h + EMBED), mat, bevel=chamfer)


def base_plate(b, cx, cy, z, sx, sy, t=.025, mat="painted_steel_grey", bolt_d=.024, inset=.05, grout=.03,
               grout_mat="concrete", bolts=4, bolt_mat="galvanized_steel"):
    """Grout pad + steel base plate (top at z + grout + t) + anchor bolts. Returns the plate top z."""
    if grout > 0:
        b.box((cx, cy, z + grout / 2), (sx + .05, sy + .05, grout), grout_mat, bevel=min(.012, grout * .4))
    z1 = z + grout
    b.box((cx, cy, z1 + t / 2), (sx, sy, t), mat, bevel=.003)
    top = z1 + t
    pts = [(-1, -1), (1, -1), (1, 1), (-1, 1)] if bolts == 4 else [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, -1), (0, 1)]
    for i, j in pts:
        anchor_bolt(b, (cx + i * (sx / 2 - inset), cy + j * (sy / 2 - inset), top), bolt_d, mat=bolt_mat)
    return top


def handwheel(b, center, axis, dia, mat="painted_steel_red", spokes=None, hub_mat=None):
    """Cast handwheel: rim, dished spokes, hub."""
    c = V(center); a, u, v = basis(axis)
    rr = max(.007, dia * .035)
    R = dia / 2 - rr
    b.torus(c, a, R, rr, mat, segments=36 if dia > .25 else 28, segments2=8)
    n = spokes or (5 if dia > .3 else 4 if dia > .15 else 3)
    hub_r = max(.022, dia * .09)
    for i in range(n):
        ang = 2 * math.pi * (i + .25) / n
        d = u * math.cos(ang) + v * math.sin(ang)
        b.cylinder(c - a * dia * .06 + d * hub_r * .8, c + d * (R - rr * .5), rr * .75, mat, segments=8)
    b.cylinder(c - a * dia * .09, c + a * .012, hub_r, hub_mat or mat, segments=16)


def eye_bolt(b, base, normal, d=.03, mat="galvanized_steel"):
    """Lifting eye bolt: collar + ring (ring plane contains the normal)."""
    p = V(base); n = V(normal).normalized()
    b.cylinder(p - n * .01, p + n * d * .35, d * .95, mat, segments=12)
    R = d * 1.05
    _, u, _ = basis(n)
    b.torus(p + n * (d * .35 + R + d * .2), u, R, d * .28, mat, segments=20, segments2=8)


def nameplate(b, center, normal, w=.16, h=.09, mat="brushed_steel", rivet_mat="galvanized_steel", up=(0, 0, 1)):
    c = V(center); n = V(normal).normalized()
    M = fm(c, z=n, x=V(up).cross(n) if abs(V(up).dot(n)) < .9 else None)
    with b.frame(M):
        b.box((0, 0, .0015), (w, h, .003), mat, bevel=.0008)
        for i in (-1, 1):
            for j in (-1, 1):
                b.cylinder((i * (w / 2 - .01), j * (h / 2 - .01), .003), (i * (w / 2 - .01), j * (h / 2 - .01), .005), .003, rivet_mat, segments=6)
        b.box((0, h * .28, .0035), (w * .7, h * .1, .001), "black_plastic")      # stamped text bands
        for k in range(3):
            b.box((-w * .08, -h * (.05 + k * .14), .0035), (w * .6, h * .05, .001), "black_plastic")


def cable_gland(b, p, axis, r=.012, mat="brushed_steel"):
    p = V(p); a = V(axis).normalized()
    b.cylinder(p, p + a * .008, r * 1.35, mat, segments=6)
    b.cylinder(p + a * .008, p + a * .03, r * 1.1, mat, segments=12)
    b.cylinder(p + a * .03, p + a * .036, r * .9, "black_plastic", segments=12)


# ------------------------------------------------------------------------------------------------ valves & instruments

def _end_joints(b, ff, nps, body_mat, pipe_mat, bolt_mat):
    """Joints at both ends of a flanged valve body built in a local frame (flow along local X)."""
    for sgn in (-1, 1):
        joint(b, (sgn * (ff / 2 + GASKET / 2), 0, 0), (sgn, 0, 0), nps, body_mat, mat_b=pipe_mat, bolt_mat=bolt_mat, hub_a=False)


def valve_ends(pos, axis, ff, nps):
    a = V(axis).normalized()
    L = ff / 2 + GASKET + FL[nps][6]
    return V(pos) - a * L, V(pos) + a * L


def gate_valve(b, pos, axis, nps, stem=(0, 0, 1), body_mat="painted_steel_grey", pipe_mat="painted_steel",
               wheel_mat="painted_steel_red", stem_mat="brushed_steel", bolt_mat="galvanized_steel", open_frac=.85):
    """Flanged OS&Y rising-stem gate valve centred at pos; flow along `axis`; stem along `stem`.
    Returns the two pipe connection points (hub ends of the mating weld-neck flanges)."""
    ff, H, D = GATE[nps]
    o, t, bc, n, bd, X, Y = FL[nps]
    R, rp = o / 2, OD[nps] / 2
    k = .74                                  # body oval: thinner along the flow
    Rb = R * .8
    zbf = R * .98
    with b.frame(fm(pos, z=stem, x=axis)):
        _end_joints(b, ff, nps, body_mat, pipe_mat, bolt_mat)
        b.cylinder((-(ff / 2 - t * .5), 0, 0), ((ff / 2 - t * .5), 0, 0), rp * 1.07, body_mat, segments=seg_for(rp))
        with b.frame(Matrix.Diagonal((k, 1, 1, 1))):
            b.lathe([(0, -R * .97), (Rb * .5, -R * .95), (Rb * .85, -R * .82), (Rb, -R * .45), (Rb, R * .45), (Rb * .93, R * .78), (Rb * .9, zbf)],
                    body_mat, segments=28)
            tb = max(.018, t * .85)
            b.cylinder((0, 0, zbf), (0, 0, zbf + tb), Rb * 1.12, body_mat, segments=28)
            nb = 8 if nps >= 4 else 6
            sd = max(.012, bd * .75)
            for i in range(nb):
                ang = 2 * math.pi * (i + .5) / nb
                q = Vector((math.cos(ang) * Rb * .98, math.sin(ang) * Rb * .98, 0))
                b.cylinder(q + Vector((0, 0, zbf - .012)), q + Vector((0, 0, zbf + tb + sd * 1.3)), sd / 2, bolt_mat, segments=6)
        for i in range(8 if nps >= 4 else 6):     # bonnet nuts (unscaled hex so they stay regular)
            ang = 2 * math.pi * (i + .5) / (8 if nps >= 4 else 6)
            q = Vector((math.cos(ang) * Rb * .98 * k, math.sin(ang) * Rb * .98, zbf + max(.018, t * .85)))
            hex_nut(b, q, (0, 0, 1), max(.012, bd * .75), bolt_mat)
        zb = zbf + max(.018, t * .85)
        rsb = max(.028, rp * .42)
        zsb = zb + (H - zb) * .32
        b.lathe([(Rb * .95 * k, zb), (Rb * .75 * k, zb + (zsb - zb) * .35), (rsb * 1.15, zsb - .02), (rsb, zsb)], body_mat, segments=24)
        # gland flange + gland studs
        b.cylinder((0, 0, zsb), (0, 0, zsb + .014), rsb * 1.7, body_mat, segments=20)
        for s in (-1, 1):
            b.cylinder((0, s * rsb * 1.35, zsb - .01), (0, s * rsb * 1.35, zsb + .045), .006, bolt_mat, segments=6)
            hex_nut(b, (0, s * rsb * 1.35, zsb + .014), (0, 0, 1), .012, bolt_mat)
        # yoke (two legs converging to the yoke sleeve)
        zy = H - .045
        leg_w = max(.035, D * .12); leg_t = max(.016, D * .05)
        for s in (-1, 1):
            p0 = Vector((s * rsb * 1.25, 0, zsb + .014)); p1 = Vector((s * .03, 0, zy - .02))
            ang = math.atan2(p1.x - p0.x, p1.z - p0.z)
            b.box((p0 + p1) / 2, (leg_t, leg_w, (p1 - p0).length + .01), body_mat, rot=Euler((0, ang, 0)), bevel=.003)
        b.cylinder((0, 0, zy - .03), (0, 0, zy + .015), max(.03, D * .1), body_mat, segments=16)
        hex_nut(b, (0, 0, zy + .015), (0, 0, 1), max(.03, D * .1) * 1.1, bolt_mat, h=.02)
        handwheel(b, (0, 0, H), (0, 0, 1), D, wheel_mat)
        rs = max(.011, rp * .12)
        top = H + .03 + nps * IN * .9 * open_frac
        b.cylinder((0, 0, zsb), (0, 0, top), rs, stem_mat, segments=12)
        b.cylinder((0, 0, top), (0, 0, top + .006), rs * .8, stem_mat, segments=12)
    return valve_ends(pos, axis, ff, nps)


def check_valve(b, pos, axis, nps, up=(0, 0, 1), body_mat="painted_steel_grey", pipe_mat="painted_steel", bolt_mat="galvanized_steel"):
    """Flanged swing check valve (bolted cover on top, hinge-pin bosses, cast flow arrow). Returns connection points."""
    ff = CHECK_FF[nps]
    o, t, bc, n, bd, X, Y = FL[nps]
    R, rp = o / 2, OD[nps] / 2
    L = ff - 2 * t
    with b.frame(fm(pos, z=up, x=axis)):
        _end_joints(b, ff, nps, body_mat, pipe_mat, bolt_mat)
        b.lathe([(rp * 1.07, 0), (R * .78, L * .22), (R * .9, L * .45), (R * .86, L * .7), (R * .7, L * .88), (rp * 1.07, L)],
                body_mat, segments=seg_for(R), base=(-L / 2, 0, 0), axis=(1, 0, 0), caps=False)
        Rc = R * .62; zc = R * .88; tc = max(.02, t * .8)
        xc = -L * .05
        b.lathe([(Rc * .85, 0), (Rc * .95, zc * .7), (Rc, zc)], body_mat, segments=28, base=(xc, 0, 0), caps=False)
        b.cylinder((xc, 0, zc), (xc, 0, zc + tc), Rc * 1.2, body_mat, segments=28)
        b.lathe([(Rc * 1.05, 0), (Rc * .9, tc * .7), (Rc * .5, tc * 1.2), (0, tc * 1.3)], body_mat, segments=24, base=(xc, 0, zc + tc), caps=False)
        nb = 8 if nps >= 6 else 6
        for i in range(nb):
            ang = 2 * math.pi * (i + .5) / nb
            q = Vector((xc + math.cos(ang) * Rc * 1.08, math.sin(ang) * Rc * 1.08, zc + tc))
            b.cylinder(q - Vector((0, 0, tc + .01)), q + Vector((0, 0, bd * 1.4)), bd * .35, bolt_mat, segments=6)
            hex_nut(b, q, (0, 0, 1), bd * .7, bolt_mat)
        for s in (-1, 1):   # hinge pin bosses + plugs
            p0 = Vector((-L * .22, s * R * .7, R * .45)); p1 = Vector((-L * .22, s * (R * .9 + .02), R * .45))
            b.cylinder(p0, p1, max(.025, R * .16), body_mat, segments=16)
            b.cylinder(p1, p1 + Vector((0, s * .018, 0)), max(.02, R * .12), bolt_mat, segments=6)
        # cast flow arrow on the +Y side
        y0 = R * .78
        b.box((L * .02, y0 + .004, -R * .15), (L * .3, .008, R * .08), body_mat)
        with b.frame(fm((L * .17, y0 + .008, -R * .15), z=(0, 1, 0), x=(1, 0, 0))):
            b.prism([(0, -R * .12), (L * .12, 0), (0, R * .12)], -.008, 0, body_mat)
    return valve_ends(pos, axis, ff, nps)


def control_valve(b, pos, axis, nps, up=(0, 0, 1), body_mat="painted_steel_grey", act_mat="painted_steel_blue",
                  pipe_mat="painted_steel", bolt_mat="galvanized_steel", side=(0, 1, 0)):
    """Globe control valve with spring-diaphragm actuator, yoke, stem connector, travel scale, positioner with
    gauges and instrument-air tubing (positioner on the `side` direction). Returns connection points."""
    ff = GLOBE_FF[nps]
    o, t, bc, n, bd, X, Y = FL[nps]
    R, rp = o / 2, OD[nps] / 2
    Rb = max(R * .82, ff * .34)
    Ra = {1: .14, 1.5: .15, 2: .17, 3: .2, 4: .22, 6: .25, 8: .28}[nps]
    sd = V(side).normalized(); ax = V(axis).normalized()
    sgn_side = 1 if sd.dot(V(up).normalized().cross(ax)) > 0 else -1
    with b.frame(fm(pos, z=up, x=axis)):
        _end_joints(b, ff, nps, body_mat, pipe_mat, bolt_mat)
        b.cylinder((-(ff / 2 - t * .5), 0, 0), ((ff / 2 - t * .5), 0, 0), rp * 1.07, body_mat, segments=seg_for(rp))
        b.lathe([(0, -Rb * .92), (Rb * .55, -Rb * .86), (Rb * .9, -Rb * .5), (Rb, -Rb * .05), (Rb * .93, Rb * .4), (Rb * .7, Rb * .72), (Rb * .62, Rb * .8)],
                body_mat, segments=32)
        z = Rb * .8; tb = max(.022, t * .9)
        b.cylinder((0, 0, z), (0, 0, z + tb), Rb * .82, body_mat, segments=32)
        for i in range(8):
            ang = 2 * math.pi * (i + .5) / 8
            q = Vector((math.cos(ang) * Rb * .72, math.sin(ang) * Rb * .72, z + tb))
            b.cylinder(q - Vector((0, 0, tb + .01)), q + Vector((0, 0, bd * 1.4)), bd * .4, bolt_mat, segments=6)
            hex_nut(b, q, (0, 0, 1), bd * .8, bolt_mat)
        z += tb
        rbon = Rb * .42; hb = .1 + R * .25
        b.lathe([(Rb * .6, z), (rbon, z + hb * .3), (rbon, z + hb)], body_mat, segments=24, base=(0, 0, 0))
        z += hb
        b.cylinder((0, 0, z), (0, 0, z + .022), rbon * 1.35, body_mat, segments=24)      # yoke mounting flange
        z += .022
        hy = .18 + R * .5
        ry = rbon * 1.05
        for s in (-1, 1):                         # cast yoke: two pillars and a top ring
            b.cylinder((s * ry, 0, z), (s * ry * .9, 0, z + hy), .022 + R * .04, act_mat, segments=12)
        b.cylinder((0, 0, z + hy), (0, 0, z + hy + .03), ry * 1.25, act_mat, segments=24)
        b.cylinder((0, 0, z - .02), (0, 0, z + hy), .012 + R * .02, "brushed_steel", segments=12)          # stem
        b.box((0, 0, z + hy * .45), (.05 + R * .1, .04, .05), "brushed_steel", bevel=.004)               # stem connector
        b.box((0, -sgn_side * .0, z + hy * .45), (.004, .07, .004), "brushed_steel")
        b.box((ry * .9 + .03, 0, z + hy * .5), (.006, .035, hy * .45), "brushed_steel")                   # travel scale
        b.box((ry * .9 + .02, 0, z + hy * .5), (.022, .012, .012), "brushed_steel")
        z += hy + .03
        ha = Ra * .95
        b.lathe([(ry * 1.2, 0), (Ra * .55, ha * .12), (Ra * .92, ha * .3), (Ra, ha * .42), (Ra + .03, ha * .42)], act_mat, segments=40, base=(0, 0, z), caps=False)
        b.cylinder((0, 0, z + ha * .42), (0, 0, z + ha * .42 + .014), Ra + .032, act_mat, segments=40)
        b.lathe([(Ra + .03, 0), (Ra, 0), (Ra * .92, ha * .14), (Ra * .6, ha * .42), (Ra * .3, ha * .52), (0, ha * .55)],
                act_mat, segments=40, base=(0, 0, z + ha * .42 + .014), caps=False)
        nbo = 16 if Ra > .2 else 12
        for i in range(nbo):
            ang = 2 * math.pi * (i + .5) / nbo
            q = Vector((math.cos(ang) * (Ra + .017), math.sin(ang) * (Ra + .017), z + ha * .42))
            b.cylinder(q - Vector((0, 0, .012)), q + Vector((0, 0, .028)), .005, bolt_mat, segments=6)
            hex_nut(b, q + Vector((0, 0, .014)), (0, 0, 1), .009, bolt_mat, h=.008)
            hex_nut(b, q - Vector((0, 0, .008)), (0, 0, 1), .009, bolt_mat, h=.008)
        ztop = z + ha * .42 + .014 + ha * .55
        b.cylinder((0, 0, ztop - .01), (0, 0, ztop + .03), .022, "brushed_steel", segments=12)   # vent / lifting boss
        eye_bolt(b, (0, 0, ztop + .03), (0, 0, 1), .018)
        # positioner on a bracket off the yoke, with two gauges, and air tubing to the upper diaphragm case
        zp = z - hy * .55
        py = sgn_side * (ry + .12)
        b.box((0, sgn_side * (ry * .5 + .05), zp), (.1, ry + .1, .008), "galvanized_steel")
        b.box((0, py + sgn_side * .02, zp + .02), (.16, .12, .2), "painted_steel_grey", bevel=.008)
        b.box((0, py + sgn_side * .085, zp + .05), (.11, .008, .08), "black_plastic", bevel=.002)
        for gx in (-.04, .04):
            gauge(b, (gx, py + sgn_side * .091, zp - .075), (0, 0, 1), (0, sgn_side, 0), dia=.04, stem=0, case_mat="brushed_steel")
        b.tube_path([(.05, py, zp + .12), (.05, py, ztop - ha * .3), (.05, sgn_side * Ra * .55, ztop - ha * .3)], .004, "brushed_steel",
                    bend_radius=.03, segments=8)
        b.tube_path([(-.05, py, zp + .12), (-.05, py, zp + .2), (-.05, py * 1.4, zp + .2), (-.05, py * 1.4, zp - .35)], .004, "brushed_steel",
                    bend_radius=.03, segments=8)
        # filter regulator on the supply tube
        b.cylinder((-.05, py * 1.4, zp - .02), (-.05, py * 1.4, zp + .06), .025, "painted_steel_grey", segments=12)
        b.cylinder((-.05, py * 1.4, zp - .1), (-.05, py * 1.4, zp - .02), .02, "glass", segments=12)
        b.box((-.05, py * 1.4 - sgn_side * .03, zp + .02), (.02, .06, .02), "galvanized_steel")
    return valve_ends(pos, axis, ff, nps)


def instrument_valve(b, p, axis, mat="brushed_steel", handle=(1, 0, 0)):
    """Small hex-body needle/root valve along `axis` starting at p (length .075) with a T-handle bonnet.
    Returns the outlet point."""
    p = V(p); a = V(axis).normalized()
    h = V(handle); h = (h - a * h.dot(a)).normalized()
    b.cylinder(p, p + a * .012, .011, mat, segments=6)
    b.cylinder(p + a * .012, p + a * .063, .016, mat, segments=6)
    b.cylinder(p + a * .063, p + a * .075, .011, mat, segments=6)
    m = p + a * .0375
    b.cylinder(m, m + h * .055, .009, mat, segments=10)
    b.cylinder(m + h * .055, m + h * .062, .012, mat, segments=6)
    c = m + h * .066
    _, u, _ = basis(h)
    b.cylinder(c - u * .035, c + u * .035, .004, mat, segments=8)
    for s in (-1, 1):
        b.cylinder(c + u * s * .035, c + u * s * .042, .0065, "black_plastic", segments=8)
    return p + a * .075


def gauge(b, base, up, face, dia=.1, stem=.03, case_mat="brushed_steel", dial_mat="emissive_white"):
    """Bourdon pressure gauge with bottom connection. base: end of the connection; dial faces `face`."""
    base = V(base); up = V(up).normalized(); f = V(face).normalized()
    f = (f - up * f.dot(up)).normalized()
    r = dia / 2
    if stem > 0:
        b.cylinder(base, base + up * .012, .011, case_mat, segments=6)
        b.cylinder(base + up * .012, base + up * stem, .0055, case_mat, segments=8)
    c = base + up * (stem + r + .004)
    depth = max(.025, dia * .45)
    b.cylinder(c - f * depth * .5, c + f * depth * .5, r, case_mat, segments=28)
    b.torus(c + f * (depth * .5 + .001), f, r - .002, max(.003, r * .07), case_mat, segments=28, segments2=6)
    b.cylinder(c + f * depth * .5, c + f * (depth * .5 + .0012), r * .9, dial_mat, segments=28)
    b.cylinder(c - up * (r - .006), c - up * (r + .004), .009, case_mat, segments=6)
    # pointer, hub and scale ticks on the dial
    pt = (up * math.cos(.6) + up.cross(f) * math.sin(.6))
    b.cylinder(c + f * (depth * .5), c + f * (depth * .5 + .0035), r * .08, "black_plastic", segments=8)
    with b.frame(fm(c + f * (depth * .5), z=f, x=pt)):
        b.box((r * .3, 0, .003), (r * .62, max(.002, r * .04), .0015), "black_plastic")
    for k in range(9):
        ang = math.radians(-135 + 270 * k / 8)
        d = up * math.cos(ang) + up.cross(f) * math.sin(ang)
        with b.frame(fm(c + f * (depth * .5 + .0012) + d * r * .78, z=f, x=d)):
            b.box((0, 0, .0003), (r * .12, max(.0015, r * .03), .0006), "black_plastic")
    return c


def gauge_on_pipe(b, centre, pipe_r, out=(0, 0, 1), face=(0, 1, 0), dia=.1, handle=None):
    """Pressure gauge assembly on a pipe: weldolet boss, nipple, root valve, gauge. centre: point on the pipe axis."""
    c = V(centre); d = V(out).normalized()
    p0 = c + d * (pipe_r - .004)
    b.cylinder(p0, p0 + d * .03, .018, "galvanized_steel", r2=.014, segments=12)
    p1 = p0 + d * .03
    b.cylinder(p1, p1 + d * .03, .0105, "galvanized_steel", segments=10)
    hv = V(handle) if handle else V(face)
    p2 = instrument_valve(b, p1 + d * .03, d, handle=hv)
    if abs(d.z) > .7:
        return gauge(b, p2, d, face, dia=dia, stem=.035)
    # horizontal tapping: elbow up, then the gauge
    p3 = p2 + d * .03
    b.cylinder(p2, p3, .0075, "brushed_steel", segments=8)
    b.cylinder(p3 - d * .012, p3 + d * .012, .011, "brushed_steel", segments=6)
    return gauge(b, p3 + Vector((0, 0, .008)), (0, 0, 1), face, dia=dia, stem=.03)


# ------------------------------------------------------------------------------------------------ supports & civil

def grade_sleeve(b, x, y, pipe_r, wrap_h=.3, mat="concrete", wrap_mat="black_plastic"):
    """Where a pipe enters the ground: chamfered concrete collar + factory wrapping tape above grade."""
    R = pipe_r + .09
    b.lathe([(R + .04, -EMBED), (R + .04, .05), (R + .01, .085), (pipe_r + .015, .095), (pipe_r + .015, .06)], mat, segments=seg_for(R), base=(x, y, 0), caps=False)
    b.cylinder((x, y, .06), (x, y, wrap_h), pipe_r + .003, wrap_mat, segments=seg_for(pipe_r))
    b.torus((x, y, wrap_h), (0, 0, 1), pipe_r + .002, .0025, wrap_mat, segments=seg_for(pipe_r), segments2=4)


def pipe_shoe(b, x, y, z_beam, pipe_r, along=(1, 0, 0), h=.1, length=.3, mat="galvanized_steel", clad_r=None):
    """Welded T-shoe under a pipe (bottom of pipe at z_beam + h), sits on the beam top z_beam."""
    a = V(along).normalized(); s = a.cross(Vector((0, 0, 1))).normalized()
    zc = z_beam + h + pipe_r
    top_r = pipe_r
    # curved pad welded to the pipe (120 deg)
    b.lathe([(top_r, 0), (top_r + .008, 0), (top_r + .008, length), (top_r, length), (top_r, 0)], mat, segments=12,
            base=V((x, y, zc)) - a * length / 2, axis=a, arc=math.radians(110), start=-math.radians(55), xdir=(0, 0, -1))
    web_h = h - .012 + pipe_r * (1 - math.cos(math.radians(30)))
    c = V((x, y, z_beam + .012 + web_h / 2))
    b.box(c, (length * abs(a.x) + .012 * abs(s.x), length * abs(a.y) + .012 * abs(s.y), web_h), mat)
    wb = max(.1, pipe_r * 1.1)
    b.box(V((x, y, z_beam + .006)), (length * abs(a.x) + wb * abs(s.x), length * abs(a.y) + wb * abs(s.y), .012), mat, bevel=.002)
    return zc


def u_bolt(b, centre, axis, pipe_r, z_base, mat="galvanized_steel", d=None):
    """U-bolt over a pipe (axis horizontal) down to a support surface at z_base, with nuts."""
    c = V(centre); a = V(axis).normalized(); s = a.cross(Vector((0, 0, 1))).normalized()
    d = d or max(.008, min(.02, pipe_r * .12))
    R = pipe_r + d * .6
    b.torus(c, a, R, d / 2, mat, segments=20, segments2=6, arc=math.pi, start=-math.pi / 2, xdir=(0, 0, 1))
    for k in (-1, 1):
        p = c + s * R * k
        b.cylinder(p, Vector((p.x, p.y, z_base - .025)), d / 2, mat, segments=8)
        hex_nut(b, (p.x, p.y, z_base), (0, 0, 1), d * 1.1, mat)


def guide_angles(b, x, y, z_beam, along=(1, 0, 0), gap=.11, mat="galvanized_steel"):
    """Pair of angle guides either side of a shoe base."""
    a = V(along).normalized(); s = a.cross(Vector((0, 0, 1))).normalized()
    for k in (-1, 1):
        p = V((x, y, z_beam)) + s * k * (gap / 2 + .03)
        b.box(p + Vector((0, 0, .004)), (.15 * abs(a.x) + .06 * abs(s.x), .15 * abs(a.y) + .06 * abs(s.y), .008), mat)
        b.box(p - s * k * .026 + Vector((0, 0, .03)), (.15 * abs(a.x) + .008 * abs(s.x), .15 * abs(a.y) + .008 * abs(s.y), .06), mat)


def stanchion(b, x, y, z_pipe, pipe_r, along=(1, 0, 0), post_mat="galvanized_steel", pad=(.5, .5, .15), clad_r=None, base_z=None):
    """Pipe support: concrete pad, base plate with anchor bolts, H-section post, cap plate, saddle + U-bolt.
    base_z: stand on an existing concrete surface at that height (no pad of its own)."""
    a = V(along).normalized()
    rr = clad_r or pipe_r
    if base_z is None:
        pedestal(b, x, y, pad[0], pad[1], pad[2])
        base_z = pad[2]
    top = base_plate(b, x, y, base_z, .3, .3, t=.02, mat=post_mat, bolt_d=.016, inset=.04, grout=.02)
    zcap = z_pipe - rr - .012
    s = a.cross(Vector((0, 0, 1))).normalized()
    b.i_beam((x, y, top), (x, y, zcap - .012), .15, .15, .007, .01, post_mat, up=tuple(s))
    b.box((x, y, zcap - .006), (.22, .22, .012), post_mat, bevel=.002)
    b.box((x, y, zcap + .006), (.2 * abs(a.x) + .14 * abs(s.x), .2 * abs(a.y) + .14 * abs(s.y), .012), "rubber")   # slide pad
    u_bolt(b, (x, y, z_pipe), a, rr, zcap - .012 + .0, post_mat)


# ------------------------------------------------------------------------------------------------ access

def ladder(b, base, top_z, facing, width=.45, mat="painted_steel_yellow", cage=True, cage_from=2.3, ext=1.0, standoff=.2):
    """Vertical rung ladder. base: ground point on the ladder centre line (rung plane). facing: horizontal direction
    the climber faces (towards the structure). The cage projects behind the climber. Stiles extend `ext` above top_z
    and return (goose neck) towards the structure."""
    p = V(base); f = V(facing).normalized(); s = f.cross(Vector((0, 0, 1))).normalized()
    zt = top_z + ext
    for k in (-1, 1):
        q = p + s * k * width / 2
        b.box(q + Vector((0, 0, zt / 2)), (.065 * abs(f.x) + .012 * abs(s.x), .065 * abs(f.y) + .012 * abs(s.y), zt), mat, bevel=.002)
        b.box(q + Vector((0, 0, .006)), (.12, .12, .012), "galvanized_steel")       # foot plate
        anchor_bolt(b, q + f * .04 + Vector((0, 0, .012)), .012)
        if ext > .3:
            b.tube_path([q + Vector((0, 0, zt - .01)), q + Vector((0, 0, zt + .1)) + f * .25, q + f * (standoff + .05) + Vector((0, 0, top_z + .4))],
                        .018, mat, bend_radius=.08, segments=10)
    n = int(top_z / .3)
    for i in range(1, n + 1):
        z = i * .3
        if z > top_z + .01:
            break
        b.cylinder(p - s * width / 2 + Vector((0, 0, z)), p + s * width / 2 + Vector((0, 0, z)), .011, mat, segments=8)
    # wall brackets every ~1.8 m
    z = 1.2
    while z < top_z:
        for k in (-1, 1):
            q = p + s * k * width / 2
            b.box(q + f * standoff / 2 + Vector((0, 0, z)), (abs(f.x) * standoff + .01 * abs(s.x), abs(f.y) * standoff + .01 * abs(s.y), .06), mat)
        z += 1.8
    if cage and top_z > cage_from + .5:
        hoops = []
        z = cage_from
        while z <= zt - .05:
            hoops.append(z); z += .9
        if hoops[-1] < zt - .1:
            hoops.append(zt - .05)
        Rh = .36
        pts2 = [(width / 2, 0), (Rh, -.14), (Rh, -.36)] + [(Rh * math.cos(t), -.36 - Rh * math.sin(t)) for t in [math.pi * k / 8 for k in range(1, 8)]] + [(-Rh, -.36), (-Rh, -.14), (-width / 2, 0)]
        for z in hoops:
            b.tube_path([p + s * u + f * v + Vector((0, 0, z)) for u, v in pts2], .007, mat, bend_radius=.05, segments=6, caps=True)
        for u, v in [(Rh, -.25), (Rh * math.cos(math.pi / 4), -.36 - Rh * math.sin(math.pi / 4)), (0, -.36 - Rh),
                     (-Rh * math.cos(math.pi / 4), -.36 - Rh * math.sin(math.pi / 4)), (-Rh, -.25)]:
            q = p + s * u + f * v
            b.cylinder(q + Vector((0, 0, hoops[0] - .01)), q + Vector((0, 0, hoops[-1] + .01)), .008, mat, segments=6)


def rail_posts(b, pts, height=1.1, mat="painted_steel_yellow", r=.0211, toe_mat=None, post_every=1.6, knee=True, toe=True,
               end_posts=True):
    """Guard rail (top rail, knee rail, posts, 100 mm toe board) along a polyline at deck level."""
    pts = [V(p) for p in pts]
    b.tube_path([p + Vector((0, 0, height)) for p in pts], r, mat, bend_radius=.12, segments=12)
    if knee:
        b.tube_path([p + Vector((0, 0, height * .5)) for p in pts], r * .9, mat, bend_radius=.12, segments=12)
    done = []
    for i, (p0, p1) in enumerate(zip(pts, pts[1:])):
        seg = p1 - p0
        n = max(1, math.ceil(seg.length / post_every))
        for k in range(n + 1):
            q = p0 + seg * (k / n)
            if any((q - d).length < .05 for d in done):
                continue
            if not end_posts and ((i == 0 and k == 0) or (i == len(pts) - 2 and k == n)):
                continue
            b.cylinder(q, q + Vector((0, 0, height + r * .2)), r, mat, segments=12)
            b.box(q + Vector((0, 0, .004)), (.1, .1, .008), mat)
            done.append(q)
        if toe:
            d = seg.normalized(); sd = d.cross(Vector((0, 0, 1)))
            ang = math.atan2(d.y, d.x)
            b.box((p0 + p1) / 2 + Vector((0, 0, .05)), (seg.length, .006, .1), toe_mat or mat, rot=Euler((0, 0, ang)))


def stair(b, bottom, top_z, direction, width=.8, mat="painted_steel_yellow", stringer_mat="galvanized_steel",
          tread_mat="steel_grating", rails=(True, True), rail_mat="painted_steel_yellow"):
    """45 degree stair from grade (`bottom` = ground point at the first nosing, centre of width) rising along
    `direction` to a landing at top_z. 200 mm risers. Returns the horizontal top point (landing edge centre)."""
    p = V(bottom); d = V(direction).normalized(); s = d.cross(Vector((0, 0, 1))).normalized()
    n = max(2, round(top_z / .2))
    rise = top_z / n
    going = rise
    run = going * (n - 1) + going
    top = p + d * run + Vector((0, 0, top_z))
    h_, w_, t_ = .18, .07, .008
    for k in (-1, 1):   # channel stringers (C180), toes inward, plumb-ish ends trimmed below the landing
        prof = [(0, -h_ / 2), (w_, -h_ / 2), (w_, -h_ / 2 + t_), (t_, -h_ / 2 + t_), (t_, h_ / 2 - t_), (w_, h_ / 2 - t_), (w_, h_ / 2), (0, h_ / 2)]
        prof = [(-k * x, y) for x, y in prof]
        if k < 0:
            prof = prof[::-1]
        a0 = p + s * k * (width / 2 + .012) + d * .04
        a1 = top + s * k * (width / 2 + .012) - d * .12
        b.profile_extrude(prof, a0 + Vector((0, 0, .02)), a1 + Vector((0, 0, -.06)), stringer_mat, up=(0, 0, 1))
        b.box(a0 + Vector((0, 0, .006)) + d * .02, (.2 * abs(d.x) + .12 * abs(s.x), .2 * abs(d.y) + .12 * abs(s.y), .012), "galvanized_steel")
        anchor_bolt(b, a0 - d * .03 + Vector((0, 0, .012)), .016)
    for i in range(n - 1):
        z = rise * (i + 1)
        c = p + d * (going * i + going * .5) + Vector((0, 0, z))
        with b.frame(fm(c, z=(0, 0, 1), x=d)):
            b.grating(-going * .5, -width / 2, going * .5 + .02, width / 2, 0, tread_mat, bar=.005, pitch=.03, cross=.1, depth=.03)
            b.box((going * .5 + .01, 0, -.015), (.035, width, .03), "painted_steel_yellow")    # nosing
            for k in (-1, 1):
                b.box((0, k * (width / 2 + .004), -.03), (going, .008, .06), stringer_mat)
    for k, on in zip((-1, 1), rails):
        if not on:
            continue
        q0 = p + s * k * (width / 2 + .03) + Vector((0, 0, rise))
        q1 = top + s * k * (width / 2 + .03)
        h = .95
        b.tube_path([q0 + Vector((0, 0, h)), q1 + Vector((0, 0, h)), q1 + Vector((0, 0, h)) + d * .3], .021, rail_mat, bend_radius=.1, segments=12)
        b.tube_path([q0 + Vector((0, 0, h * .5)), q1 + Vector((0, 0, h * .5))], .019, rail_mat, bend_radius=.1, segments=12)
        for t in (0.0, .5, 1.0):
            q = q0.lerp(q1, t)
            b.cylinder(q - Vector((0, 0, .06)), q + Vector((0, 0, h)), .021, rail_mat, segments=12)
    return top


# ------------------------------------------------------------------------------------------------ finishing

def geometry_hash(obj):
    """Hash of vertex positions (0.01 mm), polygons, material slots and UVs: equal hashes = identical mesh."""
    import hashlib, numpy as np
    me = obj.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float64); me.vertices.foreach_get("co", co)
    pv = np.empty(len(me.loops), dtype=np.int64); me.loops.foreach_get("vertex_index", pv)
    mi = np.empty(len(me.polygons), dtype=np.int64); me.polygons.foreach_get("material_index", mi)
    h = hashlib.sha256(np.round(co * 1e5).astype(np.int64).tobytes())
    h.update(pv.tobytes()); h.update(mi.tobytes())
    if me.uv_layers:
        uv = np.empty(len(me.loops) * 2, dtype=np.float64); me.uv_layers[0].data.foreach_get("uv", uv)
        h.update(np.round(uv * 1e4).astype(np.int64).tobytes())
    return h.hexdigest()[:16]


def finish(asset_id, b, meta, box=None, diag=None, tris=None, colliders=(), views=None, allow_floating=False, ground_z=0.0):
    """Build, LOD, check and export one asset into <--out>/<asset_id>/. Raises (exit code 1) on a hard-limit
    failure AFTER writing outputs so the failure can be inspected."""
    args = rlib.args()
    out_dir = args.out / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = b.build()
    bad = [m.name for m in obj.data.materials if m.name not in ALLOWED]
    sup = rlib.support_check(obj, ground_z=ground_z)
    lods = rlib.make_lods(obj)
    cols = [rlib.collider_box("%s_%s_COL" % (asset_id, name), c, s) for name, c, s in colliders]
    lo, hi = rlib.bounds([lods[0]])
    size = [round(h - l, 4) for l, h in zip(lo, hi)]
    dg = round(math.sqrt(sum(x * x for x in size)), 3)
    t0 = rlib.triangles(lods[0])
    problems = []
    if bad:
        problems.append("materials not in library: %s" % bad)
    if box and any(s > m + 1e-6 for s, m in zip(size, box)):
        problems.append("size %s exceeds box %s" % (size, box))
        me = lods[0].data
        zs = sorted(((v.co.z, tuple(round(c, 3) for c in v.co)) for v in me.vertices), reverse=True)[:5]
        print("TOPMOST VERTS", zs)
        print("X/Y EXTREMES", min(me.vertices, key=lambda v: v.co.x).co[:], max(me.vertices, key=lambda v: v.co.x).co[:],
              min(me.vertices, key=lambda v: v.co.y).co[:], max(me.vertices, key=lambda v: v.co.y).co[:])
    if diag and not (diag[0] <= dg <= diag[1]):
        problems.append("diagonal %.3f outside %s" % (dg, diag))
    if tris and not (tris[0] <= t0 <= tris[1]):
        problems.append("LOD0 triangles %d outside %s" % (t0, tris))
    if sup["floating_groups"] and not allow_floating:
        problems.append("floating groups: %s" % sup["floating_groups"][:6])
    m = dict(meta)
    m["geometry_sha256"] = {o.name: geometry_hash(o) for o in lods}
    m.update({"dimensions_m": {"x": size[0], "y": size[1], "z": size[2]}, "diagonal_m": dg,
              "limits": {"box_max_m": box, "diagonal_range_m": diag, "lod0_triangles_range": tris},
              "triangles": {o.name: rlib.triangles(o) for o in lods},
              "materials": [mm.name for mm in lods[0].data.materials],
              "colliders": [c.name for c in cols],
              "checks": {"problems": problems, "islands": sup["islands"], "floating_groups": sup["floating_groups"]},
              "recipe": os.path.relpath(os.path.abspath(sys.argv[sys.argv.index("--python") + 1]) if "--python" in sys.argv else "", BLENDER_DIR)})
    man = rlib.export(out_dir, asset_id, lods + cols, m)
    rlib.preview(out_dir, asset_id, lods + cols)
    # always add two fitted overview views (whole asset in frame, front-left and back-right, 50 mm lens)
    c = (lo + hi) / 2
    rad = (hi - lo).length / 2
    dist = rad / math.sin(math.atan(13.5 / 50)) * 1.08
    fit = [("overview_front", c + Vector((-.55, 1.0, .5)).normalized() * dist, c, 50),
           ("overview_back", c + Vector((.55, -1.0, .5)).normalized() * dist, c, 50)]
    paths = rlib.preview_views(out_dir, asset_id, lods + cols, views=list(views or []) + fit if views else None)
    if not views:
        paths += rlib.preview_views(out_dir, asset_id, lods + cols, views=fit)
    print("ASSET %s size=%s diag=%.3f tris=%s problems=%s" % (asset_id, size, dg, [rlib.triangles(o) for o in lods], problems))
    print("PREVIEWS", paths)
    if problems:
        raise RuntimeError("%s failed checks: %s" % (asset_id, problems))
    return man
