"""Helpers of the `water` worker (gitex-12 wastewater, gitex-11 desalination), on top of _gxlib / rlib / parts.
Additive only; nothing here changes rlib.py or parts.py.

  * ring geometry around a vertical axis (arc_band, ring_tube, polar);
  * victaulic grooved couplings, simple strut/rod hangers;
  * context previews: after parts.finish(), ghost copies of the existing Codex geometry (grey/teal "ctx_*" slots, never
    exported) are added and extra Workbench views <id>_ctx_<name>.png are rendered, so the fit against the scene can be
    checked by eye (development aid only, not Unity evidence);
  * hang_check: floating-part check for hanging items (every island group must reach the suspension level).
"""
import os, sys, math, json
GITEX = os.path.dirname(os.path.abspath(__file__))
if GITEX not in sys.path:
    sys.path.insert(0, GITEX)
import _gxlib  # noqa: F401  (paths, extra Unity material names)
import bpy
import parts as P
import rlib
from rlib import Builder, frame_matrix as fm
from mathutils import Vector, Matrix, Euler

V = Vector
CTX_COLOURS = {"ctx_concrete": (.62, .6, .56), "ctx_water": (.12, .22, .2), "ctx_steel": (.55, .57, .58),
               "ctx_yellow": (.85, .65, .1), "ctx_blue": (.14, .25, .42), "ctx_dark": (.15, .15, .16),
               "ctx_ivory": (.92, .88, .78), "ctx_red": (.6, .09, .07), "ctx_sand": (.84, .74, .58)}
for _k, _c in CTX_COLOURS.items():
    rlib.PREVIEW.setdefault(_k, (_c, 0.0, .7))


def polar(a, r, z=0.0):
    return V((math.cos(a) * r, math.sin(a) * r, z))


def nseg(arc, r, step=.25, lo=2):
    return max(lo, int(math.ceil(abs(arc) * r / step)))


def arc_band(b, r0, r1, z0, z1, mat, a0=None, a1=None, step=.25, seg=None):
    """Curved solid ring (r0..r1, z0..z1) around the Z axis; full ring when a0 is None, else the arc a0..a1 (radians)
    with end faces."""
    prof = [(r0, z0), (r1, z0), (r1, z1), (r0, z1), (r0, z0)]
    if a0 is None:
        return b.lathe(prof, mat, segments=seg or nseg(2 * math.pi, r1, step, 12), caps=False)
    return b.lathe(prof, mat, segments=seg or nseg(a1 - a0, r1, step), arc=a1 - a0, start=a0)


def ring_tube(b, R, z, r, mat, a0=0.0, a1=2 * math.pi, step=.3, seg2=8):
    """Horizontal tube bent on a circle of radius R at height z (handrails, stiffener rings)."""
    full = abs(a1 - a0) >= 2 * math.pi - 1e-6
    b.torus((0, 0, z), (0, 0, 1), R, r, mat, segments=nseg(a1 - a0, R, step, 8), segments2=seg2,
            arc=None if full else a1 - a0, start=a0)


def victaulic(b, centre, axis, r_pipe, mat="painted_steel_blue", bolt_mat="galvanized_steel", w=None):
    """Grooved (Victaulic-type) rigid coupling on a pipe: two-segment housing with rounded keys and two bolt pads."""
    c = V(centre); a, u, v = P.basis(axis)
    w = w or max(.045, r_pipe * .55)
    t = max(.012, r_pipe * .16)
    prof = [(r_pipe + .001, -w / 2), (r_pipe + t * .7, -w / 2), (r_pipe + t, -w * .3), (r_pipe + t, w * .3),
            (r_pipe + t * .7, w / 2), (r_pipe + .001, w / 2), (r_pipe + .001, -w / 2)]
    b.lathe(prof, mat, segments=P.seg_for(r_pipe + t), base=c - a * 0, axis=a, caps=False)
    pad = max(.028, r_pipe * .35)
    for s in (-1, 1):
        q = c + u * s * (r_pipe + t * .8 + pad * .35)
        with b.frame(fm(q, z=v, x=a)):
            b.box((0, 0, 0), (w * .8, pad * .75, pad * .9), mat, bevel=.002)
        bd = max(.008, r_pipe * .09)
        b.cylinder(q - v * pad * .75, q + v * pad * .75, bd / 2, bolt_mat, segments=8)
        for k in (-1, 1):
            P.hex_nut(b, q + v * k * pad * .45, v * k, bd, bolt_mat, h=bd * .8)


def threaded_rod(b, top, bottom, mat="galvanized_steel", r=.005):
    b.cylinder(V(top), V(bottom), r, mat, segments=6)


def beam_clamp(b, top, mat="galvanized_steel"):
    """Small clamp block at a rod's upper end (under a beam / purlin)."""
    t = V(top)
    b.box(t - V((0, 0, .02)), (.05, .04, .04), mat, bevel=.003)


# ----------------------------------------------------------------------------------------------- checks / previews

def hang_check(obj, top_z, tol=.004):
    """Floating check for suspended assets: every linked island group must reach the suspension level top_z.
    Implemented by mirroring Z and reusing rlib.support_check."""
    mw = obj.matrix_world.copy()
    obj.matrix_world = Matrix.Diagonal((1, 1, -1, 1)) @ mw
    res = rlib.support_check(obj, tol=tol, ground_z=-top_z)
    obj.matrix_world = mw
    return res


def record(asset_id, key, value):
    """Add a field to the asset's manifest.json after finish()."""
    out = rlib.args().out / asset_id / "manifest.json"
    m = json.loads(out.read_text())
    m[key] = value
    out.write_text(json.dumps(m, indent=1))


def ctx_material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*CTX_COLOURS.get(name, (.5, .5, .5)), 1)
    m.roughness = .7
    return m


def ctx_build(fn, name="context"):
    """Build ghost context geometry: fn(b) adds parts with ctx_* material names. Returns the object."""
    b = Builder(name)
    fn(b)
    o = b.build(weighted=False)
    for i, s in enumerate(o.material_slots):
        n = s.material.name
        if not n.startswith("ctx_"):
            o.material_slots[i].material = ctx_material("ctx_steel")
        else:
            o.material_slots[i].material = ctx_material(n)
    return o


def ctx_previews(asset_id, fn, views, size=(1400, 900), lod_name=None, z_shift=0.0):
    """After finish(): add the context and render <id>_ctx_<name>.png views. views = [(name, cam, look, lens)].
    z_shift: lift asset + context (and cameras) so the real ground lies on the preview ground plane (z 0)."""
    out_dir = rlib.args().out / asset_id
    ctx = ctx_build(fn)
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if z_shift:
        for o in objs:
            o.location.z += z_shift
        views = [(n, V(c) + V((0, 0, z_shift)), V(t) + V((0, 0, z_shift)), l) for n, c, t, l in views]
    paths = []
    scene = bpy.context.scene
    for o in objs:
        if o.name.endswith(("_LOD1", "_LOD2", "_COL")):
            o.hide_render = True
    # temporarily render with the context included: preview_views frames nothing itself when views are given
    paths = rlib.preview_views(out_dir, asset_id + "_ctx", objs, views=views, size=size)
    bpy.data.objects.remove(ctx)
    print("CTX PREVIEWS", paths)
    return paths


def look(cam, target, lens=35, name="v"):
    return (name, V(cam), V(target), lens)


# ----------------------------------------------------------------------------------------------- light-weight kit
# (cheaper versions of parts.ladder / rail_posts / joint for mid and background assets)

def light_rail(b, pts, height=1.1, mat="painted_steel_yellow", r=.021, knee=True, toe=False, post_every=1.5, seg=8,
               end_posts=True, toe_mat=None):
    pts = [V(p) for p in pts]
    b.tube_path([p + V((0, 0, height)) for p in pts], r, mat, bend_radius=.1, segments=seg, bend_steps=4)
    if knee:
        b.tube_path([p + V((0, 0, height * .5)) for p in pts], r * .9, mat, bend_radius=.1, segments=seg, bend_steps=4)
    done = []
    for i, (p0, p1) in enumerate(zip(pts, pts[1:])):
        d = p1 - p0
        n = max(1, math.ceil(d.length / post_every))
        for k in range(n + 1):
            q = p0 + d * (k / n)
            if any((q - e).length < .05 for e in done):
                continue
            if not end_posts and ((i == 0 and k == 0) or (i == len(pts) - 2 and k == n)):
                continue
            b.cylinder(q, q + V((0, 0, height + r * .2)), r, mat, segments=seg)
            b.box(q + V((0, 0, .004)), (.09, .09, .008), mat)
            done.append(q)
        if toe:
            ang = math.atan2(d.y, d.x)
            b.box((p0 + p1) / 2 + V((0, 0, .05)), (d.length, .006, .1), toe_mat or mat, rot=Euler((0, 0, ang)))


def light_ladder(b, base, top_z, facing, width=.45, mat="galvanized_steel", cage=True, cage_from=2.4, ext=1.0, standoff=.2):
    """Vertical rung ladder with a hoop cage, low triangle count. base: ground point on the rung plane; facing: the
    horizontal direction towards the wall."""
    p = V(base); f = V(facing).normalized(); s = f.cross(V((0, 0, 1))).normalized()
    zt = top_z + ext
    for k in (-1, 1):
        q = p + s * k * width / 2
        with b.frame(fm(q + V((0, 0, zt / 2)), z=(0, 0, 1), x=s)):
            b.box((0, 0, 0), (.012, .065, zt), mat)
        with b.frame(fm(q + V((0, 0, zt)) + f * (standoff / 2 + .02), z=(0, 0, 1), x=s)):
            b.box((0, 0, 0), (.012, standoff + .08, .06), mat)                    # top return to the wall
        b.box(q + V((0, 0, .006)), (.12, .12, .012), mat)
        z = 1.2
        while z < top_z:
            with b.frame(fm(q + f * standoff / 2 + V((0, 0, z)), z=(0, 0, 1), x=s)):
                b.box((0, 0, 0), (.01, standoff, .05), mat)
            z += 1.8
    for i in range(1, int(top_z / .3) + 1):
        z = i * .3
        b.cylinder(p - s * width / 2 + V((0, 0, z)), p + s * width / 2 + V((0, 0, z)), .011, mat, segments=6)
    if cage and top_z > cage_from + .5:
        R = .36
        c = p - f * .36
        hoops = []
        z = cage_from
        while z < zt - .05:
            hoops.append(z); z += .9
        hoops.append(zt - .05)
        a0 = math.atan2(s.y, s.x)
        for z in hoops:
            b.torus(V((c.x, c.y, z)), (0, 0, 1), R, .008, mat, segments=12, segments2=4, arc=math.pi * 1.08, start=a0 - math.pi * 1.04)
            for k in (-1, 1):
                q0 = c + s * k * R * .999
                q1 = p + s * k * width / 2
                b.cylinder(V((q0.x, q0.y, z)), V((q1.x, q1.y, z)), .008, mat, segments=4)
        for ang in (-.75, -.4, 0, .4, .75):
            a = a0 - math.pi / 2 + ang * math.pi / 2 * 1.0
            q = c + V((math.cos(a), math.sin(a), 0)) * R
            b.box(V((q.x, q.y, (hoops[0] + hoops[-1]) / 2)), (.03, .03, hoops[-1] - hoops[0] + .02), mat)


def light_joint(b, pos, axis, r_pipe, mat="painted_steel", bolt_mat="galvanized_steel", nb=8, seg=None):
    """Bolted flange pair (two raised discs, hubs, nb bolt heads per side) at a low triangle cost."""
    c = V(pos); a, u, v = P.basis(axis)
    R = r_pipe * 1.55 + .04
    t = max(.018, r_pipe * .14)
    sg = seg or P.seg_for(R)
    b.cylinder(c - a * t, c + a * t, R, mat, segments=sg)
    b.cylinder(c - a * .002, c + a * .002, R * .985, "black_plastic", segments=sg)
    for sgn in (-1, 1):
        b.cylinder(c + a * sgn * t, c + a * sgn * (t + r_pipe * .35), r_pipe * 1.18, mat, segments=sg, r2=r_pipe * 1.02)
    bc = (R + r_pipe * 1.18) / 2
    for i in range(nb):
        ang = 2 * math.pi * (i + .5) / nb
        q = c + (u * math.cos(ang) + v * math.sin(ang)) * bc
        b.cylinder(q - a * (t + .012), q + a * (t + .012), max(.008, r_pipe * .07), bolt_mat, segments=6)
