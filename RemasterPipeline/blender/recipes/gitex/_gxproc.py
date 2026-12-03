"""Process-plant helpers for the GITEX photoreal pass (gas turbine gitex-05, refinery gitex-02); worker `process`.
Built on rlib.Builder + parts (+ _gxlib for the Unity-only material names). Changes neither rlib.py nor parts.py.

Frames. The Codex builders (Assets/TatweerXR/Gitex/Editor/Process*.cs) place every part with a Unity origin and yaw.
`CodexFrame(origin, yaw, delta)` maps a point given in that part's Unity local frame (x right, y up, z forward) to the
Blender build frame of an asset that will be placed with yaw = yaw + delta (delta a multiple of 90; the asset's +Y
front = Unity local +Z of the asset). After the geometry is built, `recentre()` moves the footprint centre to the
origin (contract pivot) and `CodexFrame.placement()` gives the Unity world position/yaw for the placement file.
Unity yaw rotation (left-handed, about +Y): x' = x cos + z sin, z' = -x sin + z cos.
"""
import os, sys, math, json
GX = os.path.dirname(os.path.abspath(__file__))
if GX not in sys.path:
    sys.path.insert(0, GX)
import _gxlib                                   # noqa: F401  (paths + extra material names)
import bmesh
import parts as P
import rlib
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix, Euler

OD = dict(P.OD)
OD.update({18: .457, 20: .508, 24: .610, 30: .762, 36: .914})

GALV, GREY, YEL, RED, PIPE = "galvanized_steel", "painted_steel_grey", "painted_steel_yellow", "painted_steel_red", "painted_steel"
CLAD, GRATE, CONC, BLACK, IVORY, CHAR = "aluminium_cladding", "steel_grating", "concrete", "black_plastic", "painted_steel_ivory", "painted_steel_charcoal"


def V(*a):
    return Vector(a[0]) if len(a) == 1 else Vector(a)


def rot_unity(x, z, yaw_deg):
    a = math.radians(yaw_deg)
    return x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)


class CodexFrame:
    """Codex part frame (Unity origin + yaw) -> Blender build coordinates for an asset placed with yaw + delta."""

    def __init__(self, origin, yaw, delta=0.0):
        self.origin, self.yaw, self.delta = tuple(origin), float(yaw), float(delta)

    def p(self, x, y, z):
        """Codex local point (Unity x, y up, z) -> Blender Vector (X, Y, Z up)."""
        xa, za = rot_unity(x, z, -self.delta)
        return Vector((xa, za, y))

    def d(self, dx, dy, dz):
        xa, za = rot_unity(dx, dz, -self.delta)
        return Vector((xa, za, dy))

    def world(self, x, y, z):
        wx, wz = rot_unity(x, z, self.yaw)
        return (self.origin[0] + wx, self.origin[1] + y, self.origin[2] + wz)

    def placement(self, pivot_b):
        """Unity world position + yaw for the recentred asset whose pivot was at Blender (X, Y) = pivot_b."""
        ya = self.yaw + self.delta
        wx, wz = rot_unity(pivot_b[0], pivot_b[1], ya)
        pos = [round(self.origin[0] + wx, 4), round(self.origin[1], 4), round(self.origin[2] + wz, 4)]
        return {"position": pos, "yaw": round(((ya + 180) % 360) - 180, 4), "scale": 1.0}


def recentre(b, pivot=None):
    """Move the geometry so the footprint centre (or `pivot` (x, y)) is at the origin. Returns the old pivot (x, y)."""
    if pivot is None:
        xs = [v.co.x for v in b.bm.verts]; ys = [v.co.y for v in b.bm.verts]
        pivot = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    bmesh.ops.translate(b.bm, verts=list(b.bm.verts), vec=Vector((-pivot[0], -pivot[1], 0)))
    return (round(pivot[0], 4), round(pivot[1], 4))


def cam_view(name, frame, pivot_b, cam_world, euler, vfov, size=(1200, 900), dist=30.0):
    """Preview view from a Unity camera (world position, euler x/y in degrees, vertical fov) in the recentred asset
    frame: returns (name, location, look_at, lens_mm) for parts.finish(views=...)."""
    ex, ey = math.radians(euler[0]), math.radians(euler[1])
    fwd = (math.cos(ex) * math.sin(ey), -math.sin(ex), math.cos(ex) * math.cos(ey))     # Unity forward
    ya = frame.yaw + frame.delta

    def to_asset(w):
        dx, dz = w[0] - frame.origin[0], w[2] - frame.origin[2]
        xa, za = rot_unity(dx, dz, -ya)
        return Vector((xa - pivot_b[0], za - pivot_b[1], w[1] - frame.origin[1]))
    loc = to_asset(cam_world)
    look = to_asset([cam_world[i] + fwd[i] * dist for i in range(3)])
    aspect = size[0] / size[1]
    hfov = 2 * math.atan(math.tan(math.radians(vfov) / 2) * aspect)
    lens = 18.0 / math.tan(hfov / 2)
    return (name, loc, look, lens)


def world_view(name, frame, pivot_b, cam_world, look_world, lens=35):
    """Preview view between two Unity world points, expressed in the recentred asset frame."""
    ya = frame.yaw + frame.delta

    def to_asset(w):
        dx, dz = w[0] - frame.origin[0], w[2] - frame.origin[2]
        xa, za = rot_unity(dx, dz, -ya)
        return Vector((xa - pivot_b[0], za - pivot_b[1], w[1] - frame.origin[1]))
    return (name, to_asset(cam_world), to_asset(look_world), lens)


def write_placement_hint(out_root, asset_id, entry):
    """Placement data next to the asset outputs (the integrator's placement file is assembled from these)."""
    d = os.path.join(str(out_root), asset_id)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "placement_hint.json"), "w") as f:
        json.dump(entry, f, indent=1)


# ------------------------------------------------------------------------------------------------ steel members

def member(b, a, c, size, mat=GREY, bevel=0.0):
    """Square/rectangular solid member between a and c (size = (w, h) across the axis or a scalar)."""
    a, c = V(a), V(c)
    d = c - a
    if d.length < 1e-6:
        return
    w, h = (size, size) if not isinstance(size, (tuple, list)) else size
    q = d.normalized().to_track_quat("Z", "Y")
    b.box((a + c) / 2, (w, h, d.length), mat, rot=q, bevel=bevel)


def wf(b, a, c, h=.25, w=None, mat=GREY, up=None):
    """Wide-flange (H/I) section from a to c; `up` = direction of the web (default world Z for beams; for columns
    give the web direction)."""
    a, c = V(a), V(c)
    w = w or h * .8 if h < .3 else (w or h * .6)
    tw = max(.006, h * .03); tf = max(.008, h * .045)
    d = (c - a).normalized()
    if up is None:
        up = (0, 0, 1) if abs(d.z) < .9 else (1, 0, 0)
    b.i_beam(a, c, h, w, tw, tf, mat, up=tuple(up))


def angle_brace(b, a, c, leg=.075, t=.008, mat=GREY, up=(0, 0, 1)):
    a, c = V(a), V(c)
    d = (c - a).normalized()
    u = V(up)
    if abs(d.dot(u.normalized())) > .95:
        u = Vector((1, 0, 0)) if abs(d.x) < .9 else Vector((0, 1, 0))
    b.angle(a, c, leg, t, mat, up=tuple(u))


def base_plate_col(b, x, y, z0=0.0, ped=(.6, .6, .3), plate=(.4, .4), mat=GREY, pedestal=True):
    """Concrete pedestal (top z0 + ped h) + grout + base plate + 4 anchors; returns the plate top z."""
    if pedestal:
        P.pedestal(b, x, y, ped[0], ped[1], z0 + ped[2])
        z0 = z0 + ped[2]
    return P.base_plate(b, x, y, z0, plate[0], plate[1], t=.025, mat=mat, bolt_d=.024, inset=.05, grout=.025)


def deck(b, x0, y0, x1, y1, z, frame_mat=GALV, t=.03, edge=.1, mat=GRATE):
    """Grating deck slab (steel_grating: Unity cut-out shows the bars) top at z with an edge angle frame."""
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, z - t / 2), (x1 - x0, y1 - y0, t), mat)
    if edge:
        for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x0, y1, x1, y1)):
            b.box(((ax + bx) / 2, ay, z - edge / 2), (bx - ax, .008, edge), frame_mat)
        for (ax, ay, bx, by) in ((x0, y0, x0, y1), (x1, y0, x1, y1)):
            b.box((ax, (ay + by) / 2, z - edge / 2), (.008, by - ay, edge), frame_mat)


def rails(b, pts, z=None, mat=YEL, height=1.1, post_every=1.6, toe=True, end_posts=True):
    """Yellow guard rail along deck-level points (z overrides the points' z)."""
    pts = [V((p[0], p[1], p[2] if z is None else z)) for p in pts]
    P.rail_posts(b, pts, height=height, mat=mat, post_every=post_every, toe=toe, end_posts=end_posts)


def stair_run(b, bottom, direction, rise, run, width=.9, mat_str=GALV, rail_mat=YEL, rails_on=(True, True), riser=.2,
              tread_mat=GRATE, landing_len=0.0):
    """Straight industrial stair from the ground point `bottom` (centre of width, first nosing) rising `rise` over
    the horizontal `run` along `direction` (any slope, ~35-42 deg). C-channel stringers, grating treads with yellow
    nosings, handrails both sides. Returns the top landing edge centre."""
    p = V(bottom); d = V(direction).normalized(); s = d.cross(Vector((0, 0, 1))).normalized()
    n = max(2, round(rise / riser))
    rz = rise / n; go = run / n
    top = p + d * run + Vector((0, 0, rise))
    h_, w_, t_ = .2, .075, .009
    for k in (-1, 1):
        prof = [(0, -h_ / 2), (w_, -h_ / 2), (w_, -h_ / 2 + t_), (t_, -h_ / 2 + t_), (t_, h_ / 2 - t_), (w_, h_ / 2 - t_), (w_, h_ / 2), (0, h_ / 2)]
        prof = [(-k * x, y) for x, y in prof]
        if k < 0:
            prof = prof[::-1]
        a0 = p + s * k * (width / 2 + .012)
        a1 = top + s * k * (width / 2 + .012)
        b.profile_extrude(prof, a0 + Vector((0, 0, .03)) - d * .05, a1 + Vector((0, 0, -.08)), mat_str, up=(0, 0, 1))
        b.box(a0 + Vector((0, 0, .006)), (.22 * abs(d.x) + .14 * abs(s.x), .22 * abs(d.y) + .14 * abs(s.y), .012), GALV)
        P.anchor_bolt(b, a0 - d * .05 + Vector((0, 0, .012)), .016)
    for i in range(n - 1):
        z = rz * (i + 1)
        c = p + d * (go * i + go * .5) + Vector((0, 0, z))
        with b.frame(fm(c, z=(0, 0, 1), x=d)):
            b.box((0, 0, -.015), (go + .02, width, .03), tread_mat)
            b.box((go * .5, 0, -.02), (.03, width, .04), YEL)
            for k in (-1, 1):
                b.box((0, k * (width / 2 + .004), -.035), (go * .9, .008, .07), mat_str)
    for k, on in zip((-1, 1), rails_on):
        if not on:
            continue
        q0 = p + s * k * (width / 2 + .04) + Vector((0, 0, rz))
        q1 = top + s * k * (width / 2 + .04)
        hh = 1.0
        ext = d * (.3 + landing_len)
        b.tube_path([q0 + Vector((0, 0, hh)), q1 + Vector((0, 0, hh)), q1 + Vector((0, 0, hh)) + ext], .0211, rail_mat, bend_radius=.12, segments=12)
        b.tube_path([q0 + Vector((0, 0, hh * .5)), q1 + Vector((0, 0, hh * .5)), q1 + Vector((0, 0, hh * .5)) + ext], .019, rail_mat, bend_radius=.12, segments=12)
        npost = max(2, int(run / 1.6) + 1)
        for t in [i / (npost - 1) for i in range(npost)]:
            q = q0.lerp(q1, t)
            b.cylinder(q - Vector((0, 0, .1)), q + Vector((0, 0, hh)), .0211, rail_mat, segments=10)
        if landing_len > 0:
            q = q1 + ext
            b.cylinder(q, q + Vector((0, 0, hh)), .0211, rail_mat, segments=10)
    return top


# ------------------------------------------------------------------------------------------------ cladding

def corrugated(b, origin, u, w, h, mat, normal=None, pitch=.2, depth=.032, crest=.04, slope=.018, v=(0, 0, 1)):
    """Trapezoidal profiled sheet: lower-left corner `origin`, running `w` along unit `u` and `h` along unit `v`
    (default up); ribs run along v and stand out along `normal` (default u x v). Open sheet (no end caps, no back):
    use it as the outer skin of a closed wall. UV u = developed width, v = height (metric)."""
    o = V(origin); u = V(u).normalized(); vv = V(v).normalized()
    n = V(normal).normalized() if normal is not None else u.cross(vv).normalized()
    prof = []
    k = 0
    while k * pitch < w - 1e-6:
        x0 = k * pitch
        valley = pitch - crest - 2 * slope
        for xx, dd in ((x0, 0), (x0 + valley / 2, 0), (x0 + valley / 2 + slope, depth), (x0 + valley / 2 + slope + crest, depth),
                       (x0 + valley / 2 + 2 * slope + crest, 0)):
            if xx <= w + 1e-6:
                prof.append((xx, dd))
        k += 1
    prof.append((w, 0))
    clean = []
    for pt in prof:
        if not clean or abs(pt[0] - clean[-1][0]) > 1e-5 or abs(pt[1] - clean[-1][1]) > 1e-5:
            clean.append(pt)
    bm = b.bm
    bot = [bm.verts.new(o + u * x + n * d) for x, d in clean]
    top = [bm.verts.new(o + u * x + n * d + vv * h) for x, d in clean]
    faces = []
    s = 0.0
    for i in range(len(clean) - 1):
        seg = math.hypot(clean[i + 1][0] - clean[i][0], clean[i + 1][1] - clean[i][1])
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        b._uv_quad(f, [(s, 0), (s + seg, 0), (s + seg, h), (s, h)])
        faces.append(f)
        s += seg
    b._finish(faces, mat, uv_done=True)
    return faces


def clad_wall(b, origin, u, w, h, mat, normal=None, backing=GREY, t=.05, **kw):
    """Closed wall slab (thickness t, inward of the sheet) skinned with a corrugated sheet."""
    o = V(origin); u = V(u).normalized(); vv = Vector((0, 0, 1))
    n = V(normal).normalized() if normal is not None else u.cross(vv).normalized()
    c = o + u * w / 2 + vv * h / 2 - n * t / 2
    M = Matrix((u, n, vv)).transposed()
    b.box(c, (w, t, h), backing, rot=M)
    corrugated(b, o, u, w, h, mat, normal=n, **kw)


def flashing_corner(b, base, h, n1, n2, size=.12, mat=IVORY):
    """Corner flashing (L angle) up a building corner: n1, n2 the outward normals of the two walls."""
    base = V(base); n1 = V(n1).normalized(); n2 = V(n2).normalized()
    for n, o in ((n1, n2), (n2, n1)):
        c = base + n * .02 + o * (size / 2 - .01) + Vector((0, 0, h / 2))
        M = Matrix((o, n, Vector((0, 0, 1)))).transposed()
        b.box(c, (size, .006, h), mat, rot=M)


def wall_frame(centre, normal):
    return P.wall_frame(centre, normal)


def door(b, centre_bottom, normal, w=1.0, h=2.15, leaves=1, leaf_mat=GREY, frame_mat=GREY, canopy=True, light=True):
    """Personnel door on a wall surface (centre_bottom on the wall face at floor level, normal outwards): steel frame,
    flush leaf/leaves with vision panel, lever/push handles, hinges, threshold, rain canopy and a bulkhead light."""
    with b.frame(P.wall_frame(centre_bottom, normal)):
        # local: x along the wall, y up, z out
        fw = .07
        b.box((0, h + fw / 2, .03), (w + 2 * fw, fw, .06), frame_mat, bevel=.004)
        for s in (-1, 1):
            b.box((s * (w / 2 + fw / 2), h / 2, .03), (fw, h, .06), frame_mat, bevel=.004)
        b.box((0, .01, .04), (w + .1, .02, .08), "brushed_steel")
        lw = w / leaves
        for i in range(leaves):
            cx = -w / 2 + lw * (i + .5)
            b.box((cx, h / 2 + .01, .022), (lw - .012, h - .02, .044), leaf_mat, bevel=.004)
            b.box((cx, h * .72, .046), (lw * .32, h * .22, .006), "glass")
            b.box((cx, h * .72, .045), (lw * .38, h * .27, .004), frame_mat)
            hs = 1 if (leaves == 1 or i == 0) else -1
            hx = cx + hs * (lw / 2 - .1)
            b.box((hx, 1.05, .055), (.03, .05, .02), "brushed_steel")
            b.cylinder((hx, 1.05, .06), (hx - hs * .13, 1.05, .07), .009, "brushed_steel", segments=8)
            b.box((cx, .15, .046), (lw - .06, .2, .004), "brushed_steel")       # kick plate
            hxh = cx - hs * (lw / 2 - .015)
            for zz in (.25, 1.05, 1.85):
                b.cylinder((hxh, zz - .06, .05), (hxh, zz + .06, .05), .011, "brushed_steel", segments=8)
        if canopy:
            b.box((0, h + .32, .45), (w + .6, .04, .9), frame_mat, rot=Euler((math.radians(8), 0, 0)), bevel=.006)
            for s in (-1, 1):
                # bracket plate in the (out, up) plane: prism x -> local z (out), y -> up, extrusion -> local x
                with b.frame(Matrix(((0, 0, -1, s * (w / 2 + .25)), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))):
                    b.prism([(0, h + .02), (.85, h + .3), (0, h + .3)], -.004, .004, frame_mat)
        if light:
            if canopy:
                b.box((0, h + .245, .7), (.28, .06, .12), "black_plastic", bevel=.006)
                b.box((0, h + .212, .7), (.24, .01, .09), "emissive_white")
            else:
                b.box((0, h + .55, .07), (.3, .16, .14), "black_plastic", bevel=.01)
                b.box((0, h + .55, .142), (.24, .1, .01), "emissive_white")


def roller_shutter(b, centre_bottom, normal, w=3.5, h=4.0, mat=GALV, frame_mat=GREY):
    """Roller shutter door: horizontal slats (corrugated), side guides, coil box, bottom rail, motor, bollards."""
    with b.frame(P.wall_frame(centre_bottom, normal)):
        # slats: corrugation running across (profile along local y)
        corrugated(b, (w / 2, 0, .05), (0, 1, 0), h, w, mat, normal=(0, 0, 1), pitch=.09, depth=.014, crest=.035, slope=.01, v=(-1, 0, 0))
        b.box((0, h / 2, .02), (w, h, .04), GREY)
        for s in (-1, 1):
            b.box((s * (w / 2 + .05), (h + .1) / 2, .07), (.1, h + .1, .14), frame_mat, bevel=.004)
        b.box((0, h + .3, .25), (w + .3, .55, .5), frame_mat, bevel=.01)
        b.box((w / 2 + .3, h + .25, .2), (.25, .3, .3), "painted_steel_blue", bevel=.01)
        b.box((0, .04, .1), (w, .08, .06), "black_plastic")
        b.box((w / 2 + .35, 1.3, .08), (.2, .3, .12), "painted_steel_yellow", bevel=.01)


def wall_light(b, p, normal):
    with b.frame(P.wall_frame(p, normal)):
        b.box((0, 0, .02), (.12, .2, .04), GREY)
        b.cylinder((0, 0, .02), (0, .02, .4), .015, GREY, segments=8)
        b.box((0, -.02, .46), (.35, .08, .2), GREY, bevel=.01)
        b.box((0, -.065, .46), (.3, .01, .16), "emissive_white")


def ladder_tray(b, a, c, width=.6, side_h=.1, mat=GALV, rung_every=.3, cables=3, up=(0, 0, 1)):
    """Ladder-type cable tray from a to c (horizontal or vertical) with cables laid in it."""
    a, c = V(a), V(c)
    d = (c - a); L = d.length; d = d.normalized()
    up = V(up)
    if abs(d.dot(up)) > .9:
        up = Vector((1, 0, 0)) if abs(d.x) < .9 else Vector((0, 1, 0))
    s = d.cross(up).normalized(); upv = s.cross(d).normalized()
    for k in (-1, 1):
        o = s * k * width / 2
        M = Matrix((s, d, upv)).transposed()
        b.box((a + c) / 2 + o + upv * side_h / 2, (.004, L, side_h), mat, rot=M)
        b.box((a + c) / 2 + o + upv * .006 - s * k * .012, (.024, L, .004), mat, rot=M)
    n = max(1, int(L / rung_every))
    M = Matrix((s, d, upv)).transposed()
    for i in range(n + 1):
        q = a + d * (L * i / n)
        b.box(q + upv * .012, (width, .03, .02), mat, rot=M)
    for k in range(cables):
        off = (k - (cables - 1) / 2) * (width * .8 / max(1, cables))
        r = .025 + .008 * (k % 2)
        b.cylinder(a + s * off + upv * (.024 + r), c + s * off + upv * (.024 + r), r, BLACK, segments=8, caps=False)


# ------------------------------------------------------------------------------------------------ piping

def ins_route(b, pts, nps, ins=.075, mat=CLAD, band_every=1.0, bend=None, caps=True, band_mat=None):
    """Insulated line along a polyline: aluminium jacket (radius OD/2 + ins) with jacket bands on straight runs.
    Returns the jacket radius."""
    rj = OD[nps] / 2 + ins
    pts = [V(p) for p in pts]
    br = bend if bend is not None else max(1.5 * nps * P.IN, 2.2 * rj)
    b.tube_path(pts, rj, mat, bend_radius=br, segments=P.seg_for(rj), caps=caps, bend_steps=10)
    if band_every:
        for p0, p1 in zip(pts, pts[1:]):
            dvec = p1 - p0; L = dvec.length
            if L < 1e-6:
                continue
            dn = dvec / L
            n = int((L - 2 * br) / band_every)
            for i in range(1, n + 1):
                q = p0 + dn * (br + i * band_every - band_every / 2)
                if (q - p0).length > L - br:
                    break
                b.cylinder(q - dn * .015, q + dn * .015, rj + .004, band_mat or mat, segments=P.seg_for(rj), caps=False)
    return rj


def bare_route(b, pts, nps, mat=PIPE, bend=None, welds=True, caps=True):
    r = OD[nps] / 2
    br = bend if bend is not None else max(1.5 * nps * P.IN, 3 * r)
    if nps in P.OD:
        P.route(b, pts, nps, mat=mat, bend=br, welds=welds, caps=caps)
    else:
        P.route(b, pts, r=r, mat=mat, bend=br, welds=welds, caps=caps)
    return r


def pipe_cap(b, end, axis, r, mat=PIPE):
    """Elliptical weld cap on a pipe end pointing along axis."""
    a = V(axis).normalized()
    b.lathe([(r, 0), (r * .97, r * .18), (r * .85, r * .32), (r * .6, r * .44), (0, r * .5)], mat, segments=P.seg_for(r), base=V(end), axis=a, caps=False)


def shoe(b, x, y, z_top, r_out, along, h=.1, length=.35, mat=GALV):
    """T-shoe under a (jacketed) pipe sitting on a beam top at z_top. Returns the pipe centre z."""
    return P.pipe_shoe(b, x, y, z_top, r_out, along=along, h=h, length=length, mat=mat)


def wear_pad_ubolt(b, centre, along, r, z_top, mat=GALV):
    """Bare pipe resting on a beam (wear pad + U-bolt); centre = pipe centre point."""
    c = V(centre); a = V(along).normalized(); s = a.cross(Vector((0, 0, 1))).normalized()
    b.box(V((c.x, c.y, z_top + .004)), (.25 * abs(a.x) + r * 1.2 * abs(s.x), .25 * abs(a.y) + r * 1.2 * abs(s.y), .008), mat)
    P.u_bolt(b, c, a, r, z_top, mat)


# ------------------------------------------------------------------------------------------------ vessels, rings

def ring_platform(b, c, z, r_in, r_out, a0=0.0, a1=360.0, rail=True, rail_mat=YEL, bracket_r=None, brackets=8,
                  seg=64, t=.03, rail_inner=False, gaps=()):
    """Circular (or arc) grating platform around a vertical vessel axis c=(x, y): deck top at z, from r_in to r_out,
    angles a0..a1 in degrees (0 = +X, CCW). Toe ring, yellow top/knee rails with posts, knee brackets down to
    `bracket_r` (vessel shell radius). gaps: [(angle_deg, width_m)] openings in the rail (ladder heads)."""
    cx, cy = c[0], c[1]
    full = (a1 - a0) >= 359.9
    arc = None if full else math.radians(a1 - a0)
    st = math.radians(a0)
    nseg = max(8, int(seg * (a1 - a0) / 360))
    prof = [(r_in, -t), (r_out, -t), (r_out, 0), (r_in, 0), (r_in, -t)]
    b.lathe(prof, GRATE, segments=nseg, base=(cx, cy, z), arc=arc, start=st)
    b.lathe([(r_out, -.03), (r_out + .006, -.03), (r_out + .006, .1), (r_out, .1), (r_out, -.03)], rail_mat, segments=nseg,
            base=(cx, cy, z), arc=arc, start=st)
    b.lathe([(r_out - .08, -.13), (r_out, -.13), (r_out, -t), (r_out - .08, -t), (r_out - .08, -.13)], GALV, segments=nseg,
            base=(cx, cy, z), arc=arc, start=st)
    if rail:
        rr = r_out - .03
        span = (a1 - a0)
        segs = []
        if gaps:
            cuts = sorted([(g[0] - math.degrees(g[1] / 2 / rr), g[0] + math.degrees(g[1] / 2 / rr)) for g in gaps])
            cur = a0
            for g0, g1 in cuts:
                if g0 > cur:
                    segs.append((cur, g0))
                cur = max(cur, g1)
            end = a0 + span
            if cur < end:
                segs.append((cur, end))
            if full and segs and len(segs) >= 2 and abs(segs[0][0] - a0) < 1e-6 and abs(segs[-1][1] - (a0 + 360)) < 1e-6:
                segs = [(segs[-1][0] - 360, segs[0][1])] + segs[1:-1]
        else:
            segs = [(a0, a0 + span)]
        for s0, s1 in segs:
            arcr = math.radians(s1 - s0)
            ful = (s1 - s0) >= 359.9
            for hz, rt in ((1.1, .024), (.55, .021)):
                b.torus((cx, cy, z + hz), (0, 0, 1), rr, rt, rail_mat, segments=max(6, int(seg * (s1 - s0) / 360)), segments2=8,
                        arc=None if ful else arcr, start=math.radians(s0))
            npost = max(2, int(rr * arcr / 1.5) + 1)
            for i in range(npost + (0 if ful else 1)):
                ang = math.radians(s0) + arcr * i / npost
                px, py = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
                b.cylinder((px, py, z - .01), (px, py, z + 1.1), .024, rail_mat, segments=10)
    if bracket_r is not None:
        nb = brackets if full else max(2, int(brackets * (a1 - a0) / 360) + 1)
        for i in range(nb):
            ang = math.radians(a0) + (math.radians(a1 - a0) * (i + (.5 if full else 0)) / (nb if full else max(1, nb - 1)))
            dirv = Vector((math.cos(ang), math.sin(ang), 0))
            with b.frame(fm((cx, cy, z - t), z=Vector((0, 0, 1)).cross(dirv), x=dirv)):
                L = r_out - bracket_r
                b.prism([(bracket_r, 0), (r_out - .05, 0), (r_out - .05, -.12), (bracket_r, -L * .9)], -.006, .006, GREY)


def caged_ladder(b, base, rise, facing, mat=YEL, cage=True, ext=1.0):
    """parts.ladder with the contract's defaults (base = rung-plane centre at the lower deck, rise in metres)."""
    P.ladder(b, base, rise, facing, width=.45, mat=mat, cage=cage, cage_from=2.3, ext=ext, standoff=.2)


def ellip_head(b, base, r, up=1, mat=CLAD, seg=48):
    """2:1 semi-elliptical head on a vertical vessel (base = tangent line centre; up=+1 top head, -1 bottom)."""
    prof = []
    for i in range(9):
        t = math.pi / 2 * i / 8
        prof.append((r * math.cos(t), up * r * .5 * math.sin(t)))
    prof[-1] = (0, up * r * .5)
    b.lathe(prof, mat, segments=seg, base=V(base), caps=False)


def nozzle(b, p, axis, nps, length=.3, mat=PIPE, blind=True, ins=None, rf_pad=None):
    """Flanged nozzle from a shell point p outward along axis: neck, reinforcing pad, weld-neck flange (+ blind)."""
    p = V(p); a = V(axis).normalized()
    r = OD[nps] / 2
    if rf_pad:
        b.cylinder(p - a * .03, p + a * .012, r * 1.8, mat, segments=P.seg_for(r * 1.8))
    end = p + a * length
    b.cylinder(p - a * .05, end, r, mat, segments=P.seg_for(r))
    if nps in P.FL:
        if blind:
            P.blind_end(b, end, a, nps, mat=mat)
        else:
            P.joint(b, end + a * P.flange_length(nps), a, nps, mat)
    else:
        b.cylinder(end, end + a * .12, r * 1.35, mat, segments=P.seg_for(r))
        b.cylinder(end + a * .12, end + a * .2, r * 1.35, mat, segments=P.seg_for(r))
    return end


def manway(b, p, axis, r=.33, mat=CLAD, cover_mat=GREY, hinge=True):
    """Shell manway (24 in): neck, body flange, bolted cover with handle and hinge davit."""
    p = V(p); a, u, v = P.basis(axis)
    b.cylinder(p - a * .05, p + a * .25, r, mat, segments=40)
    b.cylinder(p + a * .25, p + a * .32, r + .09, cover_mat, segments=40)
    b.cylinder(p + a * .322, p + a * .39, r + .09, cover_mat, segments=40)
    for i in range(20):
        ang = 2 * math.pi * (i + .5) / 20
        q = p + (u * math.cos(ang) + v * math.sin(ang)) * (r + .06) + a * .25
        b.cylinder(q - a * .02, q + a * .16, .011, GALV, segments=6)
    b.cylinder(p + a * .39 - v * .1, p + a * .47 - v * .1, .012, "brushed_steel", segments=8)
    b.cylinder(p + a * .39 + v * .1, p + a * .47 + v * .1, .012, "brushed_steel", segments=8)
    b.cylinder(p + a * .47 - v * .11, p + a * .47 + v * .11, .012, "brushed_steel", segments=8)
    if hinge:
        hp = p + a * .36 + u * (r + .13)
        b.cylinder(hp - v * .25, hp + v * .25, .025, cover_mat, segments=10)
        b.cylinder(hp - u * .13 - v * .15, hp - v * .15, .012, cover_mat, segments=8)
        b.cylinder(hp - u * .13 + v * .15, hp + v * .15, .012, cover_mat, segments=8)


def stack_bands(b, c, z0, z1, r, mat, seg=48):
    b.cylinder((c[0], c[1], z0), (c[0], c[1], z1), r, mat, segments=seg, caps=False)


def hoop_barrier(b, x, y, z0, w=1.2, h=1.0, r=.0381, along=(1, 0, 0), mat=YEL, band_mat=BLACK):
    """Hoop (U-shaped) traffic barrier, 76 mm tube, middle rail, two black reflective bands, base plates on concrete."""
    a = V(along).normalized()
    p = V((x, y, z0))
    rb = .25
    pts = [p - a * w / 2, p - a * w / 2 + Vector((0, 0, h)), p + a * w / 2 + Vector((0, 0, h)), p + a * w / 2]
    b.tube_path([q + Vector((0, 0, -.0)) for q in pts], r, mat, bend_radius=rb, segments=16, caps=True)
    b.cylinder(p - a * (w / 2) + Vector((0, 0, h * .5)), p + a * (w / 2) + Vector((0, 0, h * .5)), r * .8, mat, segments=12)
    for s in (-1, 1):
        q = p + a * s * w / 2
        b.box(q + Vector((0, 0, .006)), (.18, .18, .012), mat, bevel=.002)
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            P.anchor_bolt(b, q + Vector((i * .06, j * .06, .012)), .012, proj=.03)
        for zb in (h * .66, h * .8):
            b.cylinder(q + Vector((0, 0, zb)), q + Vector((0, 0, zb + .06)), r + .0012, band_mat, segments=16, caps=False)
