"""Heavy-vehicle kit (fire appliances) for the TatweerXR remaster vehicle recipes veh.fire_engine_7m and
veh.aerial_rescue_r01. Builds on rlib.Builder and recipes/parts.py; the shared files are not modified.

Frame used by both recipes (upgrade in place, the ORIGINAL mesh frame of each vehicle):
  Blender +X = original local +x = vehicle FRONT; Blender +Y = original local +z = vehicle LEFT (driver side: UAE
  vehicles are left-hand drive); +Z up; z 0 = the ground under the tyres (the original pivot height).
  Tyres are flattened 12 mm at the contact patch, so they stand on z 0 with a real footprint.

Materials: library slots only (car_paint_red / white / dark, glass, black_plastic, rubber, brushed_steel,
galvanized_steel, painted_steel*, emissive_white, steel_grating) plus the shared lamp material vehicle_taillight_red.
Lettering: Latin only ("FIRE RESCUE", the unit number "R-01"), as real geometry from Blender's bundled font, which is
deterministic for the pinned Blender 4.5.17. Arabic is never typed into Blender (signage.md rule 4); a bilingual
livery face can be added later as a sign.<TEX-ID> quad from RemasterPipeline/signs.
"""
import math
import bpy, bmesh
import rlib
import parts as P
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix, Euler

V = Vector
PAINT, WHITE, DARK = "car_paint_red", "car_paint_white", "car_paint_dark"
BLK, RUB, GLASS, SS, GALV = "black_plastic", "rubber", "glass", "brushed_steel", "galvanized_steel"
GRATE, EMIT, YEL, BLUE = "steel_grating", "emissive_white", "painted_steel_yellow", "painted_steel_blue"
GREY, LIGHT, RED_EQ, TAIL = "painted_steel_grey", "painted_steel", "painted_steel_red", "vehicle_taillight_red"


def setup():
    """Call after rlib.reset(): preview colour for the lamp material that rlib.PREVIEW does not list."""
    m = bpy.data.materials.get(TAIL) or bpy.data.materials.new(TAIL)
    m.diffuse_color = (.62, .03, .03, 1); m.metallic = 0.0; m.roughness = .15


# ------------------------------------------------------------------------------------------------ bmesh helpers

def nv(b):
    b.bm.verts.ensure_lookup_table()
    return len(b.bm.verts)


def since(b, n0):
    b.bm.verts.ensure_lookup_table()
    return b.bm.verts[n0:]


def flatten(b, n0, z=0.0):
    """Clamp every vertex created since n0 to z >= `z` (tyre contact patch)."""
    for v in since(b, n0):
        if v.co.z < z:
            v.co.z = z


def prism_axis(b, poly, a0, a1, axis, mat):
    """Closed prism: 2D polygon `poly` [(u, v), ...] extruded along a world axis ('x', 'y' or 'z') from a0 to a1.
    axis 'x': (u, v) = (y, z); 'y': (u, v) = (x, z); 'z': (u, v) = (x, y)."""
    def P3(u, v, a):
        return V((a, u, v)) if axis == "x" else V((u, a, v)) if axis == "y" else V((u, v, a))
    ra = [b.bm.verts.new(P3(u, v, a0)) for u, v in poly]
    rb = [b.bm.verts.new(P3(u, v, a1)) for u, v in poly]
    faces = [b.bm.faces.new(ra[::-1]), b.bm.faces.new(rb)]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        faces.append(b.bm.faces.new((ra[i], ra[j], rb[j], rb[i])))
    b._finish(faces, mat)
    return faces


def rr_ring(x0, x1, hy, z, rf, rr, seg=5, yc=0.0):
    """Rounded rectangle in plan at height z: x0 (rear) .. x1 (front), yc +- hy; corner radii rf (front), rr (rear).
    Counter-clockwise seen from above, starting at the front-left corner arc."""
    rf = max(.004, min(rf, hy - 1e-3, (x1 - x0) / 2 - 1e-3)); rr = max(.004, min(rr, hy - 1e-3, (x1 - x0) / 2 - 1e-3))
    pts = []
    for cx, cy, r, a0 in ((x1 - rf, yc + hy - rf, rf, 0), (x0 + rr, yc + hy - rr, rr, 90), (x0 + rr, yc - hy + rr, rr, 180),
                          (x1 - rf, yc - hy + rf, rf, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append(V((cx + r * math.cos(a), cy + r * math.sin(a), z)))
    return pts


def loft(b, rings, mat, caps=(True, True), flip=False):
    """Quads between consecutive closed rings with equal point counts; optional end caps (closed solid).
    UV: u = arc length along each ring, v = accumulated distance per column (metric, no shear blow-up)."""
    vr = [[b.bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    ulen = []
    for r in rings:
        acc, u = 0.0, [0.0]
        for i in range(n):
            acc += (r[(i + 1) % n] - r[i]).length
            u.append(acc)
        ulen.append(u)
    vcol = [0.0] * n
    faces = []
    for k in range(len(rings) - 1):
        ra, rb = vr[k], vr[k + 1]
        nvcol = [vcol[i] + (rings[k + 1][i] - rings[k][i]).length for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            quad = (ra[i], ra[j], rb[j], rb[i]) if not flip else (ra[j], ra[i], rb[i], rb[j])
            try:
                f = b.bm.faces.new(quad)
            except ValueError:
                continue
            uvs = {ra[i]: (ulen[k][i], vcol[i]), ra[j]: (ulen[k][i + 1], vcol[j]),
                   rb[j]: (ulen[k + 1][i + 1], nvcol[j]), rb[i]: (ulen[k + 1][i], nvcol[i])}
            for loop in f.loops:
                loop[b.uv].uv = uvs[loop.vert]
            faces.append(f)
        vcol = nvcol
    b._finish(faces, mat, uv_done=True)
    capf = []
    if caps[0]:
        capf.append(b.bm.faces.new(vr[0][::-1] if not flip else vr[0]))
    if caps[1]:
        capf.append(b.bm.faces.new(vr[-1] if not flip else vr[-1][::-1]))
    b._finish(capf, mat)
    return faces + capf


def hollow(b, outer, inner, mat, inner_mat=None):
    """Closed hollow wall: outer ring stack, inner ring stack (cavity side), bands joining them at both ends."""
    vo = [[b.bm.verts.new(p) for p in r] for r in outer]
    vi = [[b.bm.verts.new(p) for p in r] for r in inner]
    n = len(outer[0])
    fo, fi, fb = [], [], []
    for k in range(len(outer) - 1):
        for i in range(n):
            j = (i + 1) % n
            fo.append(b.bm.faces.new((vo[k][i], vo[k][j], vo[k + 1][j], vo[k + 1][i])))
            fi.append(b.bm.faces.new((vi[k][j], vi[k][i], vi[k + 1][i], vi[k + 1][j])))
    for i in range(n):
        j = (i + 1) % n
        fb.append(b.bm.faces.new((vo[-1][i], vo[-1][j], vi[-1][j], vi[-1][i])))
        fb.append(b.bm.faces.new((vo[0][j], vo[0][i], vi[0][i], vi[0][j])))
    b._finish(fo + fb, mat)
    b._finish(fi, inner_mat or mat)
    return fo


def ybox(b, x0, x1, y0, y1, z0, z1, mat, bevel=0.0):
    """Axis box from corner ranges (any order)."""
    xa, xb = sorted((x0, x1)); ya, yb = sorted((y0, y1)); za, zb = sorted((z0, z1))
    return b.box(((xa + xb) / 2, (ya + yb) / 2, (za + zb) / 2), (xb - xa, yb - ya, zb - za), mat, bevel=bevel)


# ------------------------------------------------------------------------------------------------ text (Latin only)

def text(b, s, centre, normal, height, mat=WHITE, depth=.003, up=(0, 0, 1), bold=.025, align="CENTER", spacing=1.0):
    """Raised Latin lettering: glyph outlines of Blender's bundled font, cap/glyph-box height `height` (m), `depth`
    proud of the surface at `centre` (normal = out of the surface, `up` = text up). Reads left to right for a viewer
    facing the surface. Never use for Arabic (no shaping)."""
    cu = bpy.data.curves.new("txt_tmp", "FONT")
    cu.body = s; cu.size = 1.0; cu.offset = bold; cu.extrude = .5; cu.resolution_u = 3
    cu.space_character = spacing; cu.align_x = "LEFT"
    ob = bpy.data.objects.new("txt_tmp", cu); bpy.context.scene.collection.objects.link(ob)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    co = [v.co.copy() for v in me.vertices]
    polys = [list(p.vertices) for p in me.polygons]
    ev.to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    xs = [c.x for c in co]; ys = [c.y for c in co]
    k = height / (max(ys) - min(ys))
    x0 = (min(xs) + max(xs)) / 2 if align == "CENTER" else min(xs) if align == "LEFT" else max(xs)
    y0 = (min(ys) + max(ys)) / 2
    M = P.wall_frame(centre, normal, up)
    verts = [b.bm.verts.new(M @ V(((c.x - x0) * k, (c.y - y0) * k, (c.z + .5) * depth))) for c in co]
    faces = []
    for p in polys:
        try:
            faces.append(b.bm.faces.new([verts[i] for i in p]))
        except ValueError:
            pass
    b._finish(faces, mat)
    return (max(xs) - min(xs)) * k


# ------------------------------------------------------------------------------------------------ wheels

def truck_wheel(b, cx, cy, side, R=.535, W=.30, rim_r=.286, kind="front", seg=40, flat=.012, rim_mat=LIGHT, lugs=34):
    """Truck wheel on a horizontal axle along Y. side = +1 if the wheel's outer face points to +Y, -1 to -Y.
    kind 'front': steer tyre (rib tread), disc dished outward, hub cap and 10 wheel nuts, 8 hand holes;
    'outer': rear outer dual (block shoulders, deep inward dish, long nut covers); 'inner': rear inner dual
    (tyre and plain rim only). The tyre is flattened by `flat` at the contact patch (bottom at z 0)."""
    a = V((0, side, 0)); c = V((cx, cy, R - flat))
    n0 = nv(b)
    T = W * .40
    gw, gd = .011, .011
    grooves = (-.2 * W, 0.0, .2 * W)
    prof = [(rim_r * 1.04, -W * .42), (rim_r * 1.12, -W * .48), (R * .80, -W * .50), (R * .91, -W * .48), (R * .965, -W * .44),
            (R - .003, -T - .008), (R, -T)]
    for g in grooves:
        prof += [(R, g - gw / 2), (R - gd, g - gw / 2 + .002), (R - gd, g + gw / 2 - .002), (R, g + gw / 2)]
    prof += [(R, T), (R - .003, T + .008), (R * .965, W * .44), (R * .91, W * .48), (R * .80, W * .50), (rim_r * 1.12, W * .48),
             (rim_r * 1.04, W * .42)]
    b.lathe(prof, RUB, segments=seg, base=c, axis=a, caps=False)
    _, u, v = P.basis(a)
    if lugs:
        for k_ in range(lugs):
            ang = 2 * math.pi * (k_ + .5) / lugs
            d = u * math.cos(ang) + v * math.sin(ang)
            t = a.cross(d)
            for s in ((-1, 1) if kind != "inner" else (1,)):
                if kind == "front":
                    m = fm(c + d * (R - .004) + a * s * (T - .012), z=d, x=t)
                    with b.frame(m):
                        b.box((0, 0, .002), (.03, .035, .008), RUB)
                else:
                    m = fm(c + d * (R - .004) + a * s * (T - .03), z=d, x=t)
                    with b.frame(m):
                        b.box((0, 0, .004), (.055, .075, .012), RUB, rot=Euler((0, 0, s * .35)))
    # sidewall letter band (raised ring) on the outer face
    if kind != "inner":
        b.lathe([(R * .86, W * .495), (R * .86, W * .505), (R * .83, W * .505), (R * .83, W * .495)], RUB, segments=seg, base=c, axis=a, caps=False)
    flatten(b, n0)
    # rim: flange lips, barrel
    rim = [(rim_r * 1.07, -W * .43), (rim_r * 1.0, -W * .40), (rim_r * .985, -W * .30), (rim_r * .93, -W * .05), (rim_r * .93, W * .2),
           (rim_r * .985, W * .30), (rim_r * 1.0, W * .40), (rim_r * 1.07, W * .43)]
    b.lathe(rim, rim_mat, segments=seg, base=c, axis=a, caps=False)
    if kind == "inner":
        b.lathe([(rim_r * .93, -W * .02), (rim_r * .5, 0), (rim_r * .3, W * .02), (0, W * .02)], rim_mat, segments=seg, base=c, axis=a, caps=False)
        return
    dz = W * .16 if kind == "front" else -W * .08
    disc = [(rim_r * .93, dz - .03), (rim_r * .86, dz), (rim_r * .72, dz + .004), (rim_r * .68, dz + .018), (rim_r * .49, dz + .018),
            (rim_r * .49, dz + .034)]
    fs = b.lathe(disc, rim_mat, segments=seg, base=c, axis=a, caps=False)
    P.planar_uv_along(b, fs, a)
    if kind == "front":
        hub = [(rim_r * .49, dz + .034), (rim_r * .47, dz + .06), (rim_r * .38, dz + .085), (rim_r * .2, dz + .10), (0, dz + .104)]
    else:
        hub = [(rim_r * .49, dz + .034), (rim_r * .42, dz + .10), (rim_r * .36, dz + .12), (rim_r * .2, dz + .13), (0, dz + .132)]
    hs = b.lathe(hub, SS, segments=seg, base=c, axis=a, caps=False)
    P.planar_uv_along(b, hs, a)
    for k_ in range(8):                                                   # hand holes (dark, slightly proud)
        ang = 2 * math.pi * (k_ + .5) / 8
        d = u * math.cos(ang) + v * math.sin(ang)
        p = c + d * rim_r * .79 + a * (dz + .0035)
        with b.frame(fm(p, z=a, x=d)):
            b.cylinder((0, 0, 0), (0, 0, .002), .026, BLK, segments=12)
    for k_ in range(10):                                                  # wheel nuts on the 335 mm stud circle
        ang = 2 * math.pi * k_ / 10
        d = u * math.cos(ang) + v * math.sin(ang)
        p = c + d * .1675 + a * (dz + .018)
        if kind == "front":
            P.hex_nut(b, p, a, .022, GALV)
            b.cylinder(p + a * .02, p + a * .03, .008, GALV, segments=8)
        else:
            b.cylinder(p, p + a * .11, .014, SS, segments=10)          # long nut-cover sleeves through the deep dish
            b.lathe([(.014, 0), (.012, .008), (0, .011)], SS, segments=10, base=p + a * .11, axis=a)


def mudguard(b, cx, cz, r, y_in, y_out, a0=.12, a1=math.pi - .12, t=.012, mat=BLK, seg=24, lip=.035):
    """Black plastic wheel arch over a wheel at (cx, cz) (axis along Y), from y_in to y_out, with an outer lip.
    Angles from the rear (-X) over the top (+Z) to the front (+X)."""
    ys = 1 if y_out > y_in else -1
    prof = [(r, y_in), (r + t, y_in), (r + t, y_out - ys * .01), (r + lip, y_out - ys * .01), (r + lip, y_out), (r, y_out), (r, y_in)]
    # axis +Y, angle origin -X: local y = Y x (-X) = +Z, so angles run rear -> top -> front; h = world y
    b.lathe(prof, mat, segments=seg, base=(cx, 0, cz), axis=(0, 1, 0), arc=a1 - a0, start=a0, xdir=(-1, 0, 0), caps=False)


# ------------------------------------------------------------------------------------------------ small parts

def grab_handle(b, p0, p1, out, r=.016, so=.055, mat=SS):
    p0, p1, o = V(p0), V(p1), V(out).normalized()
    b.tube_path([p0, p0 + o * so, p1 + o * so, p1], r, mat, bend_radius=.035, segments=10)
    for p in (p0, p1):
        b.cylinder(p - o * .004, p + o * .008, r * 2.0, mat, segments=12)


def lamp(b, centre, normal, w, h, lens, up=(0, 0, 1), depth=.035, housing=BLK, bevel=.008, core=None):
    """Rectangular lamp: black housing and a bevelled lens; optional emissive core strip (DRL) under a glass lens."""
    with b.frame(P.wall_frame(centre, normal, up)):
        b.box((0, 0, depth / 2), (w + .02, h + .02, depth), housing, bevel=min(bevel, .006))
        if core:
            b.box((0, 0, depth + .002), (w - .02, h * .25, .004), core)
        b.box((0, 0, depth + .006), (w, h, .012), lens, bevel=min(bevel, h * .3, w * .3))


def round_lamp(b, centre, normal, r, lens, depth=.03, housing=BLK, up=(0, 0, 1)):
    with b.frame(P.wall_frame(centre, normal, up)):
        b.cylinder((0, 0, 0), (0, 0, depth), r + .012, housing, segments=24)
        b.lathe([(r, 0), (r, .006), (r * .85, .014), (0, .017)], lens, segments=24, base=(0, 0, depth))


def beacon(b, p, lens=BLUE, r=.075, h=.13):
    """LED beacon: black base, dome lens."""
    p = V(p)
    b.lathe([(r + .01, 0), (r + .01, .03), (r, .035)], BLK, segments=28, base=p)
    b.lathe([(r, 0), (r, h * .65), (r * .78, h * .9), (r * .35, h), (0, h * 1.01)], lens, segments=28, base=p + V((0, 0, .035)))


def light_bar(b, cx, cz, half, depth=.30, h=.10, mods=None, feet=True):
    """Roof light bar across Y at x = cx standing on z = cz: feet, black base, lens modules (blue / red alternating
    from the ends inwards by default), clear take-down lamps in the middle."""
    if feet:
        for s in (-1, 1):
            b.box((cx, s * (half - .15), cz + .02), (.16, .06, .04), BLK, bevel=.006)
    z0 = cz + (.04 if feet else 0)
    b.box((cx, 0, z0 + .025), (depth, 2 * half, .05), BLK, bevel=.012)
    mods = mods or [BLUE, TAIL, BLUE, LIGHT, BLUE, TAIL, BLUE]
    n = len(mods)
    w = (2 * half - .04) / n
    for i, m in enumerate(mods):
        y = -half + .02 + w * (i + .5)
        b.box((cx, y, z0 + .05 + h * .45), (depth - .02, w - .012, h * .9), m, bevel=.02)
    for s in (-1, 1):                                                     # end caps
        b.box((cx, s * (half - .004), z0 + .05 + h * .45), (depth - .01, .01, h * .95), BLK, bevel=.003)


def chevrons(b, centre, normal, w, h, up=(0, 0, 1), stripe=.1, mirror=False, mats=(RED_EQ, YEL)):
    P.stripe_panel(b, centre, normal, w, h, up=up, mats=mats, stripe=stripe, angle=45, mirror=mirror, t=.003)


def tail_cluster(b, centre, normal, w=.15, h=.44, up=(0, 0, 1)):
    """Vertical rear lamp cluster: indicator (amber), tail, brake (red), reversing (clear), in a black housing."""
    secs = [(YEL, .25), (TAIL, .25), (TAIL, .25), (LIGHT, .25)]
    with b.frame(P.wall_frame(centre, normal, up)):
        b.box((0, 0, .02), (w + .025, h + .025, .04), BLK, bevel=.006)
        y = h / 2
        for m, f in secs:
            hs = h * f
            b.box((0, y - hs / 2, .046), (w, hs - .01, .014), m, bevel=.004)
            y -= hs


def mirror_arm(b, root, tip, head_c, s, head=(.07, .19, .36), wide=(.07, .17, .16), mat=BLK):
    """Truck mirror: tube arm from `root` to `tip`, main mirror head centred at head_c (glass faces -X, rearwards),
    wide-angle head below it. s = side sign (+1 left, -1 right)."""
    root, tip, head_c = V(root), V(tip), V(head_c)
    top = head_c + V((0, 0, head[2] / 2 + .03))
    b.tube_path([root, tip, top], .016, mat, bend_radius=.05, segments=10)
    b.cylinder(root - V((0, s * .02, 0)), root + V((0, s * .02, 0)), .035, mat, segments=16)          # pillar bracket
    b.tube_path([head_c - V((0, 0, head[2] / 2 + .02)), head_c - V((0, 0, head[2] / 2 + .06)), head_c - V((0, 0, head[2] / 2 + .06 + wide[2] * .5))],
                .012, mat, segments=8)
    for c, sz in ((head_c, head), (head_c - V((0, 0, head[2] / 2 + .07 + wide[2] / 2)), wide)):
        b.box(c, sz, mat, bevel=.015)
        b.box(c - V((sz[0] / 2 + .002, 0, 0)), (.004, sz[1] - .025, sz[2] - .025), SS)               # mirror glass


def seat(b, x, y, z, facing=1, w=.48, mat=BLK, base_h=.0):
    """Vehicle seat with cushion top at z + .10, backrest and headrest (faces +X if facing = 1)."""
    f = facing
    if base_h > 0:
        b.box((x, y, z - base_h / 2), (.34, w * .7, base_h), DARK, bevel=.01)
    b.box((x, y, z + .05), (.46, w, .10), mat, bevel=.03)
    with b.frame(fm((x - f * .21, y, z + .08), z=(-f * math.sin(.16), 0, math.cos(.16)), x=(0, 1, 0))):
        b.box((0, 0, .30), (w, .11, .60), mat, bevel=.03)
        b.box((0, -.01, .66), (w * .55, .09, .16), mat, bevel=.03)                       # headrest (overlaps the backrest top)


def steering_wheel(b, c, tilt=.45, r=.22, mat=BLK):
    """Steering wheel centred at c, tilted back by `tilt` rad from vertical (driver behind it on -X), with column."""
    c = V(c)
    ax = V((math.cos(tilt), 0, math.sin(tilt)))                           # wheel axis towards the driver is -ax
    b.torus(c, ax, r, .018, mat, segments=32, segments2=8)
    _, u, v = P.basis(ax)
    for ang in (math.pi / 2, math.pi * 1.25, math.pi * 1.75):
        d = u * math.cos(ang) + v * math.sin(ang)
        b.cylinder(c + d * .04, c + d * (r - .01), .012, mat, segments=8)
    b.cylinder(c - ax * .02, c + ax * .03, .055, mat, segments=20)
    b.cylinder(c + ax * .03, c + ax * .38, .04, mat, segments=16)


# ------------------------------------------------------------------------------------------------ roller shutters

def shutter(b, x0, x1, z0, z1, y, s, mat=SS, slat=.034, t=.012, frame_mat=SS, opened=False, band=None, bar_so=.035):
    """Roller shutter in a locker opening on a vehicle side: outer slat face in the plane y, s = +1/-1 outward (+-Y).
    Side guide channels, header, slats with rounded fronts, bottom rail with full-width lift bar and lock.
    opened=True: rolled up (only the bottom rail and bar under the header). band: [(z0, z1, mat), ...] reflective
    tape strips across the slats."""
    xa, xb = min(x0, x1), max(x0, x1)
    for xc in (xa - .02, xb + .02):                                        # guide channels
        ybox(b, xc - .02, xc + .02, y - s * .03, y + s * .012, z0, z1, frame_mat)
    ybox(b, xa - .04, xb + .04, y - s * .03, y + s * .015, z1 - .02, z1 + .05, frame_mat, bevel=.004)  # header
    if opened:
        zr = z1 - .08
        ybox(b, xa, xb, y - s * .02, y + s * .004, zr - .025, zr + .025, mat)
        grab_handle(b, (xa + .08, y + s * .004, zr), (xb - .08, y + s * .004, zr), (0, s, 0), r=.012, so=.035)
        return
    zb = z0 + .055
    ybox(b, xa, xb, y - s * .03, y + s * .006, z0, zb, mat, bevel=.004)    # bottom rail
    n = max(1, int((z1 - .02 - zb) / slat))
    sl = (z1 - .02 - zb) / n
    for k in range(n):
        zk = zb + k * sl
        poly = [(y - s * t, zk + .001), (y - s * .004, zk + .002), (y, zk + .007), (y, zk + sl - .007), (y - s * .004, zk + sl - .002),
                (y - s * t, zk + sl - .001)]
        prism_axis(b, poly, xa, xb, "x", mat)
    grab_handle(b, (xa + .1, y + s * .006, zb - .025), (xb - .1, y + s * .006, zb - .025), (0, s, 0), r=.012, so=bar_so)
    b.cylinder((0.5 * (xa + xb), y + s * .006, zb - .028), (0.5 * (xa + xb), y + s * .02, zb - .028), .012, BLK, segments=12)
    for (bz0, bz1, bm) in (band or ()):
        if bz1 > zb and bz0 < z1 - .02:
            ybox(b, xa, xb, y + s * .0005, y + s * .0025, max(bz0, zb), min(bz1, z1 - .02), bm)


# ------------------------------------------------------------------------------------------------ cab

def cab(b, x0, x1, hy, axle_x, wheel_R, doors, z_bot=1.22, z_wf=1.80, z_belt=2.04, z_wt=2.78, z_roof=3.0, slant=.17, rf=.16,
        rr=.06, mat=PAINT, step_zs=(.47, .86), crew_rows=((None,),), front_text=None, door_text=None, band=None):
    """Forward-control (cab-over) crew cab between x0 (rear wall) and x1 (front face), half width hy.
    doors: [(x_front_edge, x_rear_edge), ...] from the front door rearwards. Hollow shell with glazed openings
    (windscreen, door windows), A/B/C pillars, roof, interior (floor, engine tunnel, dashboard, steering wheel at
    the left / driver side, seats), lower front (apron, headlamps, grille, bumper with step), front wheel arches,
    step wells behind the front wheels with grating treads, grab handles, door seams, handles, mirrors.
    Returns a dict of reference coordinates."""
    def xf(z):
        return x1 - slant * max(0.0, z - z_wf) / (z_wt - z_wf)
    T = .035
    arch_r = wheel_R + .09
    a_f, a_r = axle_x + arch_r, axle_x - arch_r
    # ---- lower shell (hollow), z_bot .. z_wf
    zs = (z_bot, z_bot + .035, z_wf)
    outer = [rr_ring(x0 + .012, x1 - .02, hy - .02, zs[0], rf - .02, rr), rr_ring(x0, x1, hy, zs[1], rf, rr), rr_ring(x0, x1, hy, zs[2], rf, rr)]
    inner = [rr_ring(x0 + T, x1 - T, hy - T, z, max(.03, rf - T), max(.02, rr - T)) for z in zs]
    hollow(b, outer, inner, mat, inner_mat=DARK)
    ybox(b, x0 + T, x1 - .12, -(hy - T), hy - T, z_bot - .01, z_bot + .04, BLK)                     # cab floor (clear of the corner arcs)
    ybox(b, axle_x - .45, x1 - T - .3, -.36, .36, z_bot + .04, 1.52, DARK, bevel=.04)               # engine tunnel
    # ---- side belt panels (door skins under the side windows)
    for s in (-1, 1):
        ybox(b, x0 + rr, xf(z_belt) - rf - .02, s * (hy - T), s * hy, z_wf - .01, z_belt, mat)
        ybox(b, x0 + rr, xf(z_belt) - rf - .02, s * (hy - T - .004), s * (hy - T), z_wf - .01, z_belt, DARK)
    # ---- A pillars (closed lofts of the corner section), C pillars, B pillars, rear wall
    def a_section(z, s):
        x = xf(z)
        pts = [(x, s * (hy - rf - .05))]
        for i in range(6):
            a = math.radians(90 * i / 5)
            pts.append((x - rf + rf * math.cos(a), s * (hy - rf + rf * math.sin(a))))
        pts += [(x - rf - .07, s * hy), (x - rf - .07, s * (hy - .045)), (x - .045, s * (hy - rf - .05))]
        return [V((px, py, z)) for px, py in pts]
    for s in (-1, 1):
        rings = [a_section(z_wf - .01, s), a_section(z_wt + .01, s)]
        if s < 0:
            rings = [r[::-1] for r in rings]
        loft(b, rings, mat)

    def c_section(z, s):
        pts = [(x0 + .11, s * hy)]
        for i in range(6):
            a = math.radians(90 + 90 * i / 5) if s > 0 else math.radians(270 - 90 * i / 5)
            pts.append((x0 + rr + rr * math.cos(a), s * (hy - rr) + rr * math.sin(a)))
        pts += [(x0, s * (hy - .11)), (x0 + .04, s * (hy - .11)), (x0 + .11, s * (hy - .04))]
        return [V((px, py, z)) for px, py in pts]
    for s in (-1, 1):
        rings = [c_section(z_wf - .01, s), c_section(z_wt + .01, s)]
        if s > 0:
            rings = [r[::-1] for r in rings]
        loft(b, rings, mat)
    ybox(b, x0, x0 + T, -(hy - .1), hy - .1, z_wf - .01, z_wt + .01, mat)                        # rear wall
    ybox(b, x0 + T, x0 + T + .004, -(hy - .1), hy - .1, z_wf - .01, z_wt + .01, DARK)
    wins = sorted((xb + .06, (xf(z_belt) - rf - .075) if di == 0 else xa - .06) for di, (xa, xb) in enumerate(doors))
    cur = x0 + .09                                                                                # B pillars / rear quarter panels:
    for lo, hi in wins:                                                                           # fill every gap between window openings
        if lo - cur > .002:
            for s in (-1, 1):
                ybox(b, cur - .015, lo + .015, s * (hy - .045), s * hy, z_wf - .01, z_wt + .01, mat)
        cur = max(cur, hi)
    # ---- roof
    roof = [rr_ring(x0, xf(z_wt), hy, z_wt, rf, rr), rr_ring(x0, xf(z_roof - .06), hy, z_roof - .06, rf, rr),
            rr_ring(x0 + .012, xf(z_roof - .015) - .015, hy - .015, z_roof - .015, rf - .01, rr),
            rr_ring(x0 + .05, xf(z_roof) - .06, hy - .06, z_roof, rf - .05, max(.01, rr - .03))]
    loft(b, roof, mat)
    ybox(b, x0 + T, xf(z_wt) - .10, -(hy - T), hy - T, z_wt - .025, z_wt, GREY)                  # headliner
    # ---- windscreen (glass pane in the slanted plane), rubber surround, wipers
    n = V((z_wt - z_wf, 0, slant)).normalized()
    wy = hy - rf - .05
    zc = (z_wf + z_wt) / 2
    hgt = math.hypot(z_wt - z_wf, slant)
    with b.frame(P.wall_frame((xf(zc) - .012, 0, zc), n)):
        b.box((0, 0, 0), (2 * wy + .02, hgt + .02, .006), GLASS)
        for yy in (-1, 1):
            b.box((0, yy * (hgt / 2 + .005), .006), (2 * wy + .04, .035, .012), BLK)
        for xx in (-1, 1):
            b.box((xx * (wy + .01), 0, .006), (.03, hgt + .04, .012), BLK)
        b.box((0, 0, .004), (.06, hgt, .01), BLK)                                                   # centre divider strip (mullion)
        for xx in (-.45, .35):                                                                      # wipers parked low
            with b.frame(fm((xx * wy, -hgt / 2 + .07, .012), z=(0, 0, 1), x=(math.cos(.08), math.sin(.08), 0))):
                b.box((0, 0, .004), (wy * .9, .014, .008), BLK)
                b.box((wy * .25, -.012, .002), (.05, .03, .012), BLK)
    # ---- side windows (glass prisms) with black surrounds, door seams, handles
    for di, (xa, xb) in enumerate(doors):
        for s in (-1, 1):
            ys0, ys1 = s * (hy - .03), s * (hy - .024)
            zw0, zw1 = z_belt + .01, z_wt - .02
            if di == 0:
                poly = [(xb + .06, zw0), (xf(zw0) - rf - .075, zw0), (xf(zw1) - rf - .075, zw1), (xb + .06, zw1)]
            else:
                poly = [(xb + .06, zw0), (xa - .06, zw0), (xa - .06, zw1), (xb + .06, zw1)]
            prism_axis(b, poly, ys0, ys1, "y", GLASS)
            # rubber surround
            (p0x, p0z), (p1x, _), (p2x, p2z), (p3x, _) = poly
            for (ax_, az_, bx_, bz_) in ((p0x, p0z, p1x, p0z), (p3x, p2z, p2x, p2z)):
                ybox(b, ax_ - .015, bx_ + .015, s * (hy - .035), s * (hy + .002), az_ - .015, az_ + .015, BLK)
            for (ax_, az_, bx_, bz_) in ((p0x, p0z, p3x, p2z), (p1x, p0z, p2x, p2z)):
                with b.frame(fm(V(((ax_ + bx_) / 2, s * (hy - .016), (az_ + bz_) / 2)), z=(0, s, 0), x=V((bx_ - ax_, 0, bz_ - az_)).normalized())):
                    b.box((0, 0, 0), (math.hypot(bx_ - ax_, bz_ - az_) + .03, .03, .037), BLK)
            # door outline seams (front edge, rear edge, bottom) on the outer skin
            yb = s * (hy + .0012)
            for xe in (xa, xb):
                zlo = z_bot + .03 if (di > 0 or xe < a_r) else max(z_bot + .03, 1.25)
                ybox(b, xe - .003, xe + .003, s * (hy - .002), yb, zlo, z_belt, BLK)
            ybox(b, xb, xa, s * (hy - .002), yb, z_bot + .03, z_bot + .036, BLK)
            # handle (recess + lever) near the rear edge, lock barrel
            hx = xb + .14
            ybox(b, hx - .09, hx + .09, s * (hy - .002), s * (hy + .006), z_belt - .17, z_belt - .11, BLK, bevel=.004)
            ybox(b, hx - .07, hx + .07, s * (hy + .004), s * (hy + .016), z_belt - .155, z_belt - .125, SS, bevel=.005)
            b.cylinder((hx + .12, s * hy, z_belt - .14), (hx + .12, s * (hy + .008), z_belt - .14), .011, SS, segments=12)
            # grab handle on the cab skin beside the door opening (hinge side)
            gx = xa + .05 if di == 0 else xb - .05
            grab_handle(b, (gx, s * hy, z_bot + .12), (gx, s * hy, z_belt - .22), (0, s, 0))
    # ---- front: grille, lettering field, headlamps, apron, bumper, step
    ybox(b, a_f + .015, x1 - .012, -(hy - .02), hy - .02, .86, z_bot + .02, mat, bevel=.02)            # front apron (lower cab front)
    with b.frame(P.wall_frame((x1, 0, 1.47), (1, 0, 0))):
        b.box((0, 0, .008), (1.5, .30, .016), BLK, bevel=.006)                                         # grille surround
        for k in range(5):
            b.box((0, -.11 + k * .055, .02), (1.42, .022, .012), DARK, bevel=.004)
        for xx in (-1, 1):                                                                              # blue grille flashers
            b.box((xx * .64, 0, .024), (.10, .045, .014), BLUE, bevel=.005)
    if front_text:
        text(b, front_text, (x1 + .001, 0, 1.70), (1, 0, 0), .10, mat=WHITE)
    for s in (-1, 1):
        lamp(b, (x1 - .01, s * (hy - .30), 1.035), (1, 0, 0), .34, .15, GLASS, core=EMIT)              # headlamp units
        for k, yy in enumerate((-.09, .07)):                                                            # reflectors behind the lens
            b.cylinder((x1 + .03, s * (hy - .30) + yy, 1.035), (x1 + .034, s * (hy - .30) + yy, 1.035), .045, SS, segments=20)
        lamp(b, (x1 - .01, s * (hy - .08), 1.035), (1, 0, 0), .07, .13, YEL)                            # indicator
        round_lamp(b, (x1 + .045, s * (hy - .28), .58), (1, 0, 0), .055, GLASS)                        # fog lamp in the bumper
        lamp(b, (x1 + .04, s * (hy - .48), .58), (1, 0, 0), .09, .04, BLUE)                             # low blue flasher
    ybox(b, x1 - .30, x1 + .07, -(hy - .035), hy - .035, .40, .86, DARK, bevel=.035)                 # bumper
    ybox(b, x1 + .06, x1 + .08, -(hy - .12), hy - .12, .43, .47, BLK)                                  # rubber lip
    ybox(b, x1 - .12, x1 + .05, -.34, .34, .855, .868, GRATE)                                          # windscreen access step on the bumper top
    for yy in (-.36, .36):
        ybox(b, x1 - .12, x1 + .06, yy - .02, yy + .02, .85, .875, BLK)
    b.cylinder((x1 + .07, -.62, .52), (x1 + .08, -.62, .52), .04, SS, segments=16)                     # tow pin cover
    # ---- front wheel arches, wheel-house liners, step wells behind the wheels
    for s in (-1, 1):
        mudguard(b, axle_x, wheel_R - .012, arch_r, s * (hy - .33), s * (hy + .006), a0=.0, a1=math.pi)
        ybox(b, a_r, a_f, s * (hy - .35), s * (hy - .33), .62, z_bot, BLK)                           # wheel-house liner
        if s > 0:
            ybox(b, a_r, a_f, -(hy - .33), hy - .33, z_bot - .06, z_bot - .01, BLK)                    # wheel-house roof
        # step well: from the rear wall to the arch
        xs0, xs1 = x0 + .02, a_r - .015
        ybox(b, xs0, xs0 + .03, s * (hy - .32), s * (hy - .002), .36, z_bot, mat)                       # end walls
        ybox(b, xs1 - .03, xs1, s * (hy - .32), s * (hy - .002), .36, z_bot, mat)
        ybox(b, xs0 + .03, xs1 - .03, s * (hy - .32), s * (hy - .30), .36, z_bot, BLK)                 # back (riser) wall
        for k, zt in enumerate(step_zs):
            dep = .28 if k == 0 else .22
            ybox(b, xs0 + .03, xs1 - .03, s * (hy - .30), s * (hy - .30 + dep), zt - .03, zt, GRATE)
            ybox(b, xs0 + .03, xs1 - .03, s * (hy - .30 + dep - .025), s * (hy - .30 + dep), zt - .05, zt, SS)    # nosing
        ybox(b, xs0 + .03, xs1 - .03, s * (hy - .30), s * (hy - .02), z_bot - .05, z_bot, BLK)
        # door skin below the front door over the arch / in front of the arch (cab corner)
    # ---- interior: dashboard, steering wheel (left = driver), seats
    xd = xf(z_wf) - T
    ybox(b, xd - .50, xd - .01, -(hy - .14), hy - .14, 1.45, z_wf + .06, DARK, bevel=.03)              # dashboard (inside the corner arcs)
    ybox(b, xd - .60, xd - .38, .32, .92, z_wf + .02, z_wf + .14, DARK, bevel=.03)                     # instrument hood
    b.box((xd - .62, .62, z_wf + .04), (.004, .40, .12), EMIT)                                          # instrument cluster
    steering_wheel(b, (xd - .78, .62, 2.0), tilt=.5)
    sx_front = xd - 1.25
    for yy in (.62, -.62):
        seat(b, sx_front, yy, 1.55, facing=1, base_h=.28)
    ybox(b, sx_front - .05, sx_front + .25, -.2, .2, 1.30, 1.62, DARK, bevel=.02)                      # centre console / seat
    for row_x in crew_rows:
        if row_x[0] is None:
            continue
        for yy in (-.81, -.27, .27, .81):
            seat(b, row_x[0], yy, 1.50, facing=row_x[1] if len(row_x) > 1 else 1, w=.46, base_h=.26)
    # ---- reflective band around the cab bottom
    if band:
        for (bz0, bz1, bm) in band:
            for s in (-1, 1):
                ybox(b, x0 + rr, a_r - .02, s * hy, s * (hy + .002), bz0, bz1, bm)
                ybox(b, a_f + .02, x1 - rf, s * hy, s * (hy + .002), bz0, bz1, bm)
    if door_text:
        for (txt_, xc_, zc_, h_) in door_text:
            for s in (-1, 1):
                text(b, txt_, (xc_, s * (hy + .0005), zc_), (0, s, 0), h_, mat=WHITE)
    return {"xf": xf, "a_f": a_f, "a_r": a_r, "arch_r": arch_r}
