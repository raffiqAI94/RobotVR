"""Small shared helpers for the kit.* recipes (strut channel, SHS members, conduits, standard preview views).
Built on rlib.Builder + parts; does not change either."""
import os, sys, math
KIT = os.path.dirname(os.path.abspath(__file__))
RECIPES = os.path.dirname(KIT)
for p in (RECIPES, KIT):
    if p not in sys.path:
        sys.path.insert(0, p)
import bmesh
import parts as P
import rlib
from mathutils import Vector, Euler


def strut(b, a, c, mat="galvanized_steel", w=.041, h=.041, t=.0025, open_dir=(0, 1, 0)):
    """41x41 lipped strut channel (Unistrut-type) from a to c; the slot faces `open_dir`."""
    a, c = Vector(a), Vector(c)
    d = (c - a).normalized()
    od = Vector(open_dir); od = (od - d * od.dot(d)).normalized()
    # profile in (side, up) where up = open_dir: C with lips turned in
    lip = .009
    prof = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (w / 2 - lip, h / 2), (w / 2 - lip, h / 2 - t), (w / 2 - t, h / 2 - t),
            (w / 2 - t, -h / 2 + t), (-w / 2 + t, -h / 2 + t), (-w / 2 + t, h / 2 - t), (-w / 2 + lip, h / 2 - t), (-w / 2 + lip, h / 2), (-w / 2, h / 2)]
    b.profile_extrude(prof, a, c, mat, up=tuple(od))


def shs(b, a, c, size=.1, mat="galvanized_steel", bevel=.006):
    """Square hollow section member between a and c (box with rounded-looking corners)."""
    a, c = Vector(a), Vector(c)
    d = c - a
    L = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    b.box((a + c) / 2, (size, size, L), mat, rot=q, bevel=bevel)


def flat_bar(b, a, c, w, t, mat, normal=(0, 0, 1)):
    """Flat bar from a to c, width w across `normal`-perpendicular direction, thickness t along normal."""
    a, c = Vector(a), Vector(c)
    d = (c - a).normalized(); n = Vector(normal); n = (n - d * n.dot(d)).normalized()
    s = n.cross(d)
    from mathutils import Matrix
    m = Matrix((s, d, n)).transposed()
    b.box((a + c) / 2, (w, (c - a).length, t), mat, rot=m)


def conduit(b, pts, r=.0167, mat="galvanized_steel", bend=.12, grade=True):
    """Rigid conduit along pts (last point at grade). Adds a small concrete grade collar at the end."""
    pts = [Vector(p) for p in pts]
    b.tube_path(pts, r, mat, bend_radius=bend, segments=12)
    if grade:
        e = pts[-1]
        b.lathe([(r + .06, -P.EMBED), (r + .06, .03), (r + .045, .045), (r + .004, .05), (r + .004, .03)], "concrete",
                segments=16, base=(e.x, e.y, 0), caps=False)


def pipe_clamp(b, centre, axis, r, mat="galvanized_steel", w=.025):
    """Two-piece pipe clamp ring with ears around a pipe of radius r."""
    c = Vector(centre); a = Vector(axis).normalized()
    b.cylinder(c - a * w / 2, c + a * w / 2, r + .004, mat, segments=16)
    _, u, _ = P.basis(a)
    for s in (-1, 1):
        b.box(c + u * s * (r + .015), (.02 if abs(u.x) > .5 else w if abs(a.x) > .5 else .006,
                                         .02 if abs(u.y) > .5 else w if abs(a.y) > .5 else .006,
                                         .02 if abs(u.z) > .5 else w if abs(a.z) > .5 else .006), mat)


def recenter(b):
    """Move the builder's geometry so the X/Y footprint centre is at the origin. Returns the offset."""
    xs = [v.co.x for v in b.bm.verts]; ys = [v.co.y for v in b.bm.verts]
    off = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
    bmesh.ops.translate(b.bm, verts=b.bm.verts, vec=off)
    return off


def views(size, extra=(), centre=(0, 0, None), robot_dist=None):
    """Standard kit previews: hero 3/4, robot surround (1.8 m eye height) front-left and rear-right, plus extras."""
    sx, sy, sz = size
    cz = sz / 2 if centre[2] is None else centre[2]
    c = Vector((centre[0], centre[1], cz))
    r = max(.6, Vector(size).length / 2)
    rd = robot_dist or max(2.2, r * 2.2)
    look = Vector((c.x, c.y, min(1.0, sz * .5)))
    v = [("hero", c + Vector((1.0, -1.25, .8)).normalized() * r * 2.6, c, 50),
         ("robot_front", Vector((c.x - rd * .55, c.y + rd * .85, 1.8)), look, 35),
         ("robot_rear", Vector((c.x + rd * .55, c.y - rd * .85, 1.8)), look, 35)]
    return v + list(extra)
