"""TatweerXR remaster: shared Blender library for deterministic asset recipes (Blender 4.5 LTS, background only).

Conventions (every recipe follows them; the Unity importer relies on them):
  * Units: metres. Blender Z up, +Y is the asset's "front". Pivot at the asset's footprint centre on the ground (z = 0)
    unless a recipe documents otherwise.
  * Material slots are named by material ids from RemasterPipeline/out/materials/manifest.json (e.g. "galvanized_steel",
    "painted_steel_yellow", "concrete"). Unity maps slot names to URP materials; Blender colours are previews only.
  * UV0 is metric (1 UV unit = 1 m) so tileable textures keep real-world scale; Unity generates lightmap UVs (UV2).
  * LODs are separate objects named <asset>_LOD0, <asset>_LOD1, <asset>_LOD2 (Unity builds the LODGroup on import).
  * Collision proxies (optional) are objects named <asset>_COL (boxes); Unity turns them into BoxColliders.
  * Everything is built from parameters and a seed derived from the asset id: re-running a recipe gives the same mesh.
"""
import bpy, bmesh, math, json, hashlib, random, sys, argparse
from contextlib import contextmanager
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion

PREVIEW = {   # Blender viewport/preview colours only (sRGB-ish), metallic, roughness
    "galvanized_steel": ((.62, .64, .64), 1.0, .45), "brushed_steel": ((.7, .7, .7), 1.0, .35),
    "painted_steel": ((.78, .79, .78), 0.0, .5), "painted_steel_yellow": ((.85, .65, .1), 0.0, .5),
    "painted_steel_green": ((.18, .36, .3), 0.0, .5), "painted_steel_red": ((.6, .09, .07), 0.0, .5),
    "painted_steel_grey": ((.45, .47, .48), 0.0, .5), "painted_steel_blue": ((.14, .25, .42), 0.0, .5),
    "rusty_steel": ((.38, .25, .18), 0.3, .75), "rubber": ((.05, .05, .05), 0.0, .85), "concrete": ((.62, .6, .56), 0.0, .82), "concrete_formed": ((.6, .58, .55), 0.0, .85), "car_paint_white": ((.88, .89, .89), 0.0, .2), "car_paint_silver": ((.66, .67, .69), 0.3, .2), "car_paint_blue": ((.15, .28, .52), 0.0, .2), "car_paint_red": ((.69, .09, .09), 0.0, .2), "car_paint_dark": ((.14, .16, .17), 0.0, .2), "decal.soot_decal.plaster_render": ((.16, .14, .13), 0.0, .9), "decal.soot_decal.concrete_formed": ((.16, .14, .13), 0.0, .9), "decal.streak_decal.plaster_render": ((.5, .46, .4), 0.0, .9), "decal.streak_decal.concrete_formed": ((.5, .46, .4), 0.0, .9),
    "concrete_kerb": ((.66, .64, .6), 0.0, .8), "asphalt": ((.18, .18, .18), 0.0, .88), "glass": ((.2, .25, .28), 0.0, .1),
    "aluminium_cladding": ((.75, .76, .77), 1.0, .4), "plaster_render": ((.86, .82, .74), 0.0, .85), "sandstone": ((.8, .72, .58), 0.0, .75),
    "steel_grating": ((.55, .56, .55), 1.0, .5), "desert_sand": ((.78, .66, .48), 0.0, .92), "gravel": ((.6, .55, .48), 0.0, .9),
    "pavers": ((.7, .6, .5), 0.0, .82), "epoxy_floor": ((.5, .52, .5), 0.0, .4), "black_plastic": ((.04, .04, .04), 0.0, .5),
    "emissive_white": ((1, 1, 1), 0.0, .5), "copper": ((.72, .45, .3), 1.0, .35), "insulation_cladding": ((.8, .81, .8), 1.0, .4),
}


# ---------------------------------------------------------------------------------------------------------- session

def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--id", default=None)
    p.add_argument("--variant", default="a")
    return p.parse_args(argv)


def reset():
    if not bpy.app.background:
        raise RuntimeError("Run recipes only in a fresh background Blender process")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"; s.unit_settings.scale_length = 1.0


def seed_for(asset_id, variant="a"):
    return int(hashlib.sha256((asset_id + ":" + variant).encode()).hexdigest()[:8], 16)


def rng(asset_id, variant="a"):
    return random.Random(seed_for(asset_id, variant))


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    col, metal, rough = PREVIEW.get(name, ((.6, .6, .6), 0.0, .6))
    m.diffuse_color = (*col, 1); m.metallic = metal; m.roughness = rough
    return m


# ---------------------------------------------------------------------------------------------------------- mesh building

class Builder:
    """Accumulates geometry for one object in a bmesh; every part gets a material slot by material id."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.slots = []

    def slot(self, mat):
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)

    # --- primitives (all faces get metric UVs) ---

    def box(self, center, size, mat, rot=None, bevel=0.0):
        """Axis box (optionally rotated by a Matrix/Euler); bevel in metres (chamfer of all edges)."""
        if rot is None:
            r4 = Matrix.Identity(4)
        elif isinstance(rot, Matrix):
            r4 = rot.to_4x4()
        else:   # Euler or Quaternion
            r4 = rot.to_matrix().to_4x4()
        m = Matrix.Translation(Vector(center)) @ r4 @ Matrix.Diagonal((*size, 1))
        if bevel > 0:
            # Bevel in a scratch bmesh and append the result: the shared bmesh stays append-only, so element order
            # equals creation order (Builder.frame relies on it) and every face of this box gets its material.
            # (fix 2026-11-28: bevelling in place left the six main faces on material slot 0)
            tmp = bmesh.new()
            geom = bmesh.ops.create_cube(tmp, size=1.0)
            bmesh.ops.transform(tmp, matrix=m, verts=geom["verts"])
            bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=2, profile=.5, affect="EDGES", clamp_overlap=True)
            faces = self._append(tmp)
            tmp.free()
        else:
            geom = bmesh.ops.create_cube(self.bm, size=1.0)
            verts = geom["verts"]
            bmesh.ops.transform(self.bm, matrix=m, verts=verts)
            faces = list({f for v in verts for f in v.link_faces})
        self._finish(faces, mat)
        return faces

    def _append(self, other):
        """Copy all verts/faces of another bmesh into this builder (appending); returns the new faces."""
        vmap = {}
        for v in other.verts:
            vmap[v] = self.bm.verts.new(v.co)
        out = []
        for f in other.faces:
            try:
                out.append(self.bm.faces.new([vmap[v] for v in f.verts]))
            except ValueError:
                pass
        return out

    def cylinder(self, a, b, radius, mat, segments=24, caps=True, r2=None):
        """Cylinder (or cone with r2) between points a and b; UV u = arc length, v = distance along the axis."""
        a, b = Vector(a), Vector(b)
        axis = b - a
        length = axis.length
        if length < 1e-6:
            return []
        q = axis.normalized().to_track_quat("Z", "Y")
        r2 = radius if r2 is None else r2
        ring_a, ring_b = [], []
        for i in range(segments + 1):   # duplicate seam vertex for clean UVs
            t = 2 * math.pi * i / segments
            d = Vector((math.cos(t), math.sin(t), 0))
            ring_a.append(self.bm.verts.new(a + q @ (d * radius)))
            ring_b.append(self.bm.verts.new(b + q @ (d * r2)))
        faces = []
        circ = 2 * math.pi * max(radius, r2)
        for i in range(segments):
            f = self.bm.faces.new((ring_a[i], ring_a[i + 1], ring_b[i + 1], ring_b[i]))
            self._uv_quad(f, [(circ * i / segments, 0), (circ * (i + 1) / segments, 0), (circ * (i + 1) / segments, length), (circ * i / segments, length)])
            faces.append(f)
        if caps:
            for ring, r, flip in ((ring_a, radius, True), (ring_b, r2, False)):
                if r <= 0:
                    continue
                vs = ring[:-1][::-1] if flip else ring[:-1]
                f = self.bm.faces.new(vs)
                for loop in f.loops:
                    p = q.inverted() @ (loop.vert.co - (a if flip else b))
                    loop[self.uv].uv = (p.x, p.y)
                faces.append(f)
        self._finish(faces, mat, uv_done=True)
        return faces

    def tube_path(self, points, radius, mat, bend_radius=None, segments=24, caps=True, bend_steps=10):
        """A pipe along a polyline with circular bends of bend_radius at every corner (default 1.5 x diameter).
        UV: u around the circumference in metres, v along the centre line in metres (continuous through bends)."""
        pts = [Vector(p) for p in points]
        br = bend_radius if bend_radius is not None else 3.0 * radius
        centre = [pts[0]]
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            d0, d1 = (p1 - p0).normalized(), (p2 - p1).normalized()
            ang = d0.angle(d1)
            if ang < 1e-3:
                centre.append(p1); continue
            back = br * math.tan(ang / 2)
            back = min(back, (p1 - p0).length * .49, (p2 - p1).length * .49)
            s, e = p1 - d0 * back, p1 + d1 * back
            # arc from s to e tangent to both segments
            n = d0.cross(d1).normalized()
            r_eff = back / math.tan(ang / 2)
            c = s + n.cross(d0).normalized() * r_eff
            v0 = s - c
            for k in range(bend_steps + 1):
                centre.append(c + Quaternion(n, ang * k / bend_steps) @ v0)
        centre.append(pts[-1])
        # parallel-transport frames
        tangents = []
        for i in range(len(centre)):
            if i == 0: t = centre[1] - centre[0]
            elif i == len(centre) - 1: t = centre[-1] - centre[-2]
            else: t = centre[i + 1] - centre[i - 1]
            tangents.append(t.normalized())
        ref = Vector((0, 0, 1)) if abs(tangents[0].z) < .9 else Vector((1, 0, 0))
        normal = tangents[0].cross(ref).normalized()
        rings, dist, prev = [], 0.0, None
        circ = 2 * math.pi * radius
        for i, (p, t) in enumerate(zip(centre, tangents)):
            if i > 0:
                axis = tangents[i - 1].cross(t)
                if axis.length > 1e-8:
                    normal = Quaternion(axis.normalized(), tangents[i - 1].angle(t)) @ normal
                dist += (p - prev).length
            binormal = t.cross(normal)
            ring = []
            for j in range(segments + 1):
                ang = 2 * math.pi * j / segments
                ring.append(self.bm.verts.new(p + (normal * math.cos(ang) + binormal * math.sin(ang)) * radius))
            rings.append((ring, dist))
            prev = p
        faces = []
        for (ra, da), (rb, db) in zip(rings, rings[1:]):
            for j in range(segments):
                f = self.bm.faces.new((ra[j], ra[j + 1], rb[j + 1], rb[j]))
                self._uv_quad(f, [(circ * j / segments, da), (circ * (j + 1) / segments, da), (circ * (j + 1) / segments, db), (circ * j / segments, db)])
                faces.append(f)
        if caps:
            for ring, flip in ((rings[0][0], True), (rings[-1][0], False)):
                vs = ring[:-1][::-1] if flip else ring[:-1]
                f = self.bm.faces.new(vs)
                self._planar_uv(f)
                faces.append(f)
        self._finish(faces, mat, uv_done=True)
        return centre

    def flange(self, center, axis, pipe_radius, mat, bolt_mat=None, bolts=None, thickness=None):
        """Weld-neck style flange pair face: disc with raised hub and a bolt circle of studs and hex nuts."""
        axis = Vector(axis).normalized(); c = Vector(center)
        od = pipe_radius * 2.0 + .12 if pipe_radius < .1 else pipe_radius * 1.9 + .1
        thickness = thickness or max(.022, pipe_radius * .28)
        self.cylinder(c - axis * thickness / 2, c + axis * thickness / 2, od / 2, mat, segments=32)
        self.cylinder(c + axis * thickness / 2, c + axis * (thickness / 2 + thickness * .9), pipe_radius * 1.18, mat, segments=24, r2=pipe_radius * 1.02)
        n = bolts or (4 if pipe_radius < .06 else 8 if pipe_radius < .16 else 12)
        bc = (od / 2 + pipe_radius * 1.1) / 2 + .01
        u = axis.cross(Vector((0, 0, 1)))
        if u.length < .01: u = axis.cross(Vector((1, 0, 0)))
        u.normalize(); v = axis.cross(u)
        br = max(.007, pipe_radius * .09)
        for i in range(n):
            a = 2 * math.pi * (i + .5) / n
            p = c + (u * math.cos(a) + v * math.sin(a)) * bc
            self.cylinder(p - axis * (thickness / 2 + br * 1.6), p + axis * (thickness / 2 + br * 1.6), br * .55, bolt_mat or mat, segments=8)
            for side in (-1, 1):
                q = p + axis * side * (thickness / 2 + br * .55)
                self.cylinder(q - axis * br * .5, q + axis * br * .5, br, bolt_mat or mat, segments=6)
        return od

    def profile_extrude(self, profile2d, a, b, mat, up=(0, 0, 1)):
        """Extrude a closed 2D profile (list of (x, y) in metres, CCW) from a to b; x maps to 'side', y to 'up'."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized(); upv = Vector(up)
        if abs(d.dot(upv)) > .99: upv = Vector((1, 0, 0))
        side = d.cross(upv).normalized(); upv = side.cross(d).normalized()
        ra = [self.bm.verts.new(a + side * x + upv * y) for x, y in profile2d]
        rb = [self.bm.verts.new(b + side * x + upv * y) for x, y in profile2d]
        faces = [self.bm.faces.new(ra[::-1]), self.bm.faces.new(rb)]
        n = len(profile2d)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((ra[i], ra[j], rb[j], rb[i])))
        self._finish(faces, mat)
        return faces

    def i_beam(self, a, b, h, w, tw, tf, mat, up=(0, 0, 1)):
        p = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, -h / 2 + tf), (tw / 2, -h / 2 + tf), (tw / 2, h / 2 - tf), (w / 2, h / 2 - tf),
             (w / 2, h / 2), (-w / 2, h / 2), (-w / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, -h / 2 + tf), (-w / 2, -h / 2 + tf)]
        return self.profile_extrude(p, a, b, mat, up)

    def angle(self, a, b, leg, t, mat, up=(0, 0, 1)):
        p = [(0, 0), (leg, 0), (leg, t), (t, t), (t, leg), (0, leg)]
        return self.profile_extrude(p, a, b, mat, up)

    def channel(self, a, b, h, w, t, mat, up=(0, 0, 1)):
        p = [(0, -h / 2), (w, -h / 2), (w, -h / 2 + t), (t, -h / 2 + t), (t, h / 2 - t), (w, h / 2 - t), (w, h / 2), (0, h / 2)]
        return self.profile_extrude(p, a, b, mat, up)

    def grating(self, x0, y0, x1, y1, z, mat, bar=.03, pitch=.032, cross=.1, depth=.03):
        """Bar grating panel (bearing bars along X with cross bars) in a frame; real geometry, no alpha."""
        nx = max(2, int((y1 - y0) / pitch))
        for i in range(nx + 1):
            y = y0 + (y1 - y0) * i / nx
            self.box(((x0 + x1) / 2, y, z - depth / 2), (x1 - x0, .005, depth), mat)
        nc = max(2, int((x1 - x0) / cross))
        for i in range(nc + 1):
            x = x0 + (x1 - x0) * i / nc
            self.box((x, (y0 + y1) / 2, z - .006), (.006, y1 - y0, .012), mat)
        for y in (y0, y1):
            self.box(((x0 + x1) / 2, y, z - depth / 2), (x1 - x0, .008, depth + .004), mat)
        for x in (x0, x1):
            self.box((x, (y0 + y1) / 2, z - depth / 2), (.008, y1 - y0, depth + .004), mat)

    def handrail(self, points, mat, height=1.1, post_every=1.5, tube=.024, knee=True, toe=True, toe_mat=None):
        pts = [Vector(p) for p in points]
        top = [p + Vector((0, 0, height)) for p in pts]
        self.tube_path(top, tube, mat, bend_radius=.15, segments=12)
        if knee:
            self.tube_path([p + Vector((0, 0, height * .5)) for p in pts], tube * .85, mat, bend_radius=.15, segments=12)
        for p0, p1 in zip(pts, pts[1:]):
            seg = p1 - p0
            n = max(1, math.ceil(seg.length / post_every))
            for k in range(n + 1):
                if k == n and p1 is not pts[-1]:
                    continue
                q = p0 + seg * (k / n)
                self.cylinder(q, q + Vector((0, 0, height)), tube, mat, segments=12)
            if toe:
                d = seg.normalized(); side = d.cross(Vector((0, 0, 1)))
                self.box((p0 + p1) / 2 + Vector((0, 0, .05)), (seg.length if abs(d.x) > .5 else .006, seg.length if abs(d.y) > .5 else .006, .1), toe_mat or mat)

    def ladder(self, base, height, mat, width=.45, rung=.3, cage=True, facing=(0, 1, 0)):
        b = Vector(base); f = Vector(facing).normalized(); s = f.cross(Vector((0, 0, 1))).normalized()
        for side in (-1, 1):
            p = b + s * side * width / 2
            self.box(p + Vector((0, 0, height / 2)), (.06 if abs(s.x) > .5 else .012, .06 if abs(s.y) > .5 else .012, height), mat)
        n = int(height / rung)
        for i in range(1, n + 1):
            z = i * rung
            self.cylinder(b + s * (-width / 2) + Vector((0, 0, z)), b + s * (width / 2) + Vector((0, 0, z)), .012, mat, segments=8)
        if cage and height > 3:
            for z in [2.2 + k * .9 for k in range(int((height - 2.2) / .9) + 1)]:
                hoop = [b + Vector((0, 0, z)) + s * width / 2 * math.cos(a) + f * (-.35 - .35 * math.sin(a)) for a in [i * math.pi / 8 for i in range(9)]]
                self.tube_path(hoop, .01, mat, segments=6, caps=False)

    # --- v2 additions (2026-11-28): local frames, lathe, torus, variable sweep, prism ---

    @contextmanager
    def frame(self, matrix):
        """Build in a local frame: every vertex created inside the `with` block is transformed by `matrix`
        (4x4, e.g. from frame_matrix()). Frames nest (inner first, then outer). UVs stay metric (rigid transforms).
        Relies on the builder's bmesh being append-only (no element deletion before build()), which all Builder
        primitives guarantee."""
        self.bm.verts.ensure_lookup_table()
        n0 = len(self.bm.verts)
        yield self
        self.bm.verts.ensure_lookup_table()
        verts = self.bm.verts[n0:]
        m = Matrix(matrix)
        if len(m) == 3:
            m = m.to_4x4()
        if verts:
            bmesh.ops.transform(self.bm, matrix=m, verts=verts)

    def lathe(self, profile, mat, segments=32, base=(0, 0, 0), axis=(0, 0, 1), caps=True, arc=None, start=0.0, xdir=None):
        """Revolve a profile [(r, h), ...] around `axis` through `base` (h measured along the axis).
        r == 0 points become a single pole vertex. caps closes open ends with r > 0 (full revolutions); a partial
        revolution (arc) of a closed profile (first point == last point) gets end faces. Angles start at `xdir`
        (default: see frame_matrix). UV: u = arc length at the largest radius, v = path length along the profile."""
        full = arc is None or arc >= 2 * math.pi - 1e-6
        arc = 2 * math.pi if arc is None else arc
        n = segments if full else segments + 1
        rmax = max(max(r for r, _ in profile), 1e-4)
        rings, vdist, prev = [], [], None
        for r, h in profile:
            if r <= 1e-7:
                rings.append([self.bm.verts.new((0, 0, h))] * n)
            else:
                rings.append([self.bm.verts.new((r * math.cos(start + arc * i / segments), r * math.sin(start + arc * i / segments), h)) for i in range(n)])
            vdist.append(0.0 if prev is None else vdist[-1] + math.hypot(r - prev[0], h - prev[1]))
            prev = (r, h)
        faces = []
        for k in range(len(rings) - 1):
            ra, rb = rings[k], rings[k + 1]
            for i in range(segments):
                j = (i + 1) % n if full else i + 1
                vs = [ra[i], ra[j], rb[j], rb[i]]
                uniq = []
                for v in vs:
                    if v not in uniq:
                        uniq.append(v)
                if len(uniq) < 3:
                    continue
                try:
                    f = self.bm.faces.new(uniq)
                except ValueError:
                    continue
                (r0, h0), (r1, h1) = profile[k], profile[k + 1]
                if abs(h1 - h0) < .35 * abs(r1 - r0):
                    # flat disc / annulus: u = arc length at r_max stretched inner rings (r/r_max < .25 failed the UV gate)
                    for loop in f.loops:
                        loop[self.uv].uv = (loop.vert.co.x, loop.vert.co.y)
                else:
                    u0, u1 = rmax * arc * i / segments, rmax * arc * (i + 1) / segments
                    uvmap = {ra[i]: (u0, vdist[k]), ra[j]: (u1, vdist[k]), rb[j]: (u1, vdist[k + 1]), rb[i]: (u0, vdist[k + 1])}
                    for loop in f.loops:
                        loop[self.uv].uv = uvmap[loop.vert]
                faces.append(f)
        if caps and full:
            for ring, (r, h), flip in ((rings[0], profile[0], True), (rings[-1], profile[-1], False)):
                if r <= 1e-7:
                    continue
                vs = ring[::-1] if flip else ring
                try:
                    f = self.bm.faces.new(vs)
                except ValueError:
                    continue
                for loop in f.loops:
                    loop[self.uv].uv = (loop.vert.co.x, loop.vert.co.y)
                faces.append(f)
        if not full and len(profile) > 3 and tuple(profile[0]) == tuple(profile[-1]):
            for i, flip in ((0, True), (n - 1, False)):
                vs = []
                for ring in rings[:-1]:
                    if ring[i] not in vs:
                        vs.append(ring[i])
                if len(vs) >= 3:
                    try:
                        f = self.bm.faces.new(vs[::-1] if flip else vs)
                    except ValueError:
                        continue
                    for loop in f.loops:
                        loop[self.uv].uv = (math.hypot(loop.vert.co.x, loop.vert.co.y), loop.vert.co.z)
                    faces.append(f)
        verts = list({v for ring in rings for v in ring})
        bmesh.ops.transform(self.bm, matrix=frame_matrix(base, z=axis, x=xdir), verts=verts)
        self._finish(faces, mat, uv_done=True)
        return faces

    def torus(self, center, axis, R, r, mat, segments=32, segments2=10, arc=None, start=0.0, xdir=None):
        """Torus (or torus arc, angles from `xdir`) of major radius R and tube radius r around `axis` through `center`."""
        full = arc is None or arc >= 2 * math.pi - 1e-6
        arc = 2 * math.pi if arc is None else arc
        n = segments + 1
        rings = []
        for i in range(n):
            t = start + arc * i / segments
            c = Vector((R * math.cos(t), R * math.sin(t), 0)); d = Vector((math.cos(t), math.sin(t), 0))
            rings.append([self.bm.verts.new(c + (d * math.cos(2 * math.pi * k / segments2) + Vector((0, 0, 1)) * math.sin(2 * math.pi * k / segments2)) * r)
                          for k in range(segments2 + 1)])
        faces = []
        circ = 2 * math.pi * r
        for i in range(segments):
            for k in range(segments2):
                f = self.bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][k + 1], rings[i][k + 1]))
                self._uv_quad(f, [(R * arc * i / segments, circ * k / segments2), (R * arc * (i + 1) / segments, circ * k / segments2),
                                  (R * arc * (i + 1) / segments, circ * (k + 1) / segments2), (R * arc * i / segments, circ * (k + 1) / segments2)])
                faces.append(f)
        if not full:
            for ring, flip in ((rings[0], True), (rings[-1], False)):
                vs = ring[:-1][::-1] if flip else ring[:-1]
                f = self.bm.faces.new(vs)
                self._planar_uv(f)
                faces.append(f)
        verts = list({v for ring in rings for v in ring})
        bmesh.ops.transform(self.bm, matrix=frame_matrix(center, z=axis, x=xdir), verts=verts)
        self._finish(faces, mat, uv_done=True)
        return faces

    def sweep(self, points, radii, mat, segments=24, caps=True):
        """Tube through dense centre points with a per-point radius (cones, reducers, volutes, horns).
        Parallel-transport frames; UV u = arc length at the mean radius, v = distance along the centre line."""
        pts = [Vector(p) for p in points]
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * len(pts)
        tangents = []
        for i in range(len(pts)):
            if i == 0: t = pts[1] - pts[0]
            elif i == len(pts) - 1: t = pts[-1] - pts[-2]
            else: t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
            tangents.append(t.normalized())
        ref = Vector((0, 0, 1)) if abs(tangents[0].z) < .9 else Vector((1, 0, 0))
        normal = tangents[0].cross(ref).normalized()
        circ = 2 * math.pi * (sum(radii) / len(radii))
        rings, dist = [], 0.0
        for i, (p, t, r) in enumerate(zip(pts, tangents, radii)):
            if i > 0:
                axis = tangents[i - 1].cross(t)
                if axis.length > 1e-8:
                    normal = Quaternion(axis.normalized(), tangents[i - 1].angle(t)) @ normal
                dist += (p - pts[i - 1]).length
            binormal = t.cross(normal)
            rings.append(([self.bm.verts.new(p + (normal * math.cos(2 * math.pi * j / segments) + binormal * math.sin(2 * math.pi * j / segments)) * r)
                           for j in range(segments + 1)], dist))
        faces = []
        for (ra, da), (rb, db) in zip(rings, rings[1:]):
            for j in range(segments):
                f = self.bm.faces.new((ra[j], ra[j + 1], rb[j + 1], rb[j]))
                self._uv_quad(f, [(circ * j / segments, da), (circ * (j + 1) / segments, da), (circ * (j + 1) / segments, db), (circ * j / segments, db)])
                faces.append(f)
        if caps:
            for ring, flip in ((rings[0][0], True), (rings[-1][0], False)):
                vs = ring[:-1][::-1] if flip else ring[:-1]
                f = self.bm.faces.new(vs)
                self._planar_uv(f)
                faces.append(f)
        self._finish(faces, mat, uv_done=True)
        return faces

    def prism(self, poly, z0, z1, mat, bevel=0.0):
        """Vertical extrusion of a closed CCW polygon [(x, y), ...] from z0 to z1 (plates, gussets, slabs)."""
        bm = bmesh.new() if bevel > 0 else self.bm
        bot = [bm.verts.new((x, y, z0)) for x, y in poly]
        top = [bm.verts.new((x, y, z1)) for x, y in poly]
        faces = [bm.faces.new(bot[::-1]), bm.faces.new(top)]
        n = len(poly)
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, profile=.5, affect="EDGES", clamp_overlap=True)
            faces = self._append(bm)
            bm.free()
        self._finish(faces, mat)
        return faces

    # --- internals ---

    def quad(self, corners, mat, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
        """One quad (counter-clockwise seen from its front) with explicit UVs: stamps, signs, model decals."""
        f = self.bm.faces.new([self.bm.verts.new(Vector(c)) for c in corners])
        self._uv_quad(f, list(uvs))
        self._finish([f], mat, uv_done=True)
        return f

    def _planar_uv(self, f):
        """Metric UVs in the face's own plane (caps of pipes/elbows facing any direction)."""
        f.normal_update()
        n = f.normal
        t = n.cross(Vector((0, 0, 1)))
        if t.length < 1e-4:
            t = Vector((1, 0, 0))
        t.normalize(); bt = n.cross(t)
        for loop in f.loops:
            co = loop.vert.co
            loop[self.uv].uv = (co.dot(t), co.dot(bt))

    def _uv_quad(self, f, uvs):
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv].uv = uv

    # Directional scans read wrong on vertical faces: brushed (broom-finish) slab concrete shows its brush lines as
    # horizontal streaks on piers and plinths (V-003 residue, all-step4). Vertical faces get the formed-concrete slot.
    VERTICAL_VARIANT = {"concrete": "concrete_formed"}

    def _finish(self, faces, mat, uv_done=False):
        idx = self.slot(mat)
        vertical = set()
        if mat in self.VERTICAL_VARIANT:
            for f in faces:
                if f.is_valid:
                    f.normal_update()
                    if abs(f.normal.z) < .5:
                        vertical.add(f)
        vidx = self.slot(self.VERTICAL_VARIANT[mat]) if vertical else idx      # slot only when used (no empty submeshes)
        for f in faces:
            if not f.is_valid:
                continue
            f.material_index = vidx if f in vertical else idx
            if not uv_done:
                # Faces made by bm.faces.new (bevelled boxes via _append, prisms) have no normal yet: without this
                # update the axis choice fell back to X and ~2/3 of those faces got streaked UVs (V-003, 2026-11-28).
                f.normal_update()
                n = f.normal
                ax = max(range(3), key=lambda k: abs(n[k]))
                for loop in f.loops:
                    co = loop.vert.co
                    loop[self.uv].uv = (co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y)

    def build(self, smooth_angle=35.0, weighted=True, collection=None):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        # Procedural solids get consistent outward normals. Faces tagged "keep_winding" (imported character meshes:
        # open, layered garments) keep theirs: on a shirt under a vest the recalculation turned whole panels inward
        # (V-056, 2026-11-28).
        keep = self.bm.faces.layers.int.get("keep_winding")
        bmesh.ops.recalc_face_normals(self.bm, faces=[f for f in self.bm.faces if not (keep and f[keep])])
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh); self.bm.free()
        for m in self.slots:
            mesh.materials.append(material(m))
        obj = bpy.data.objects.new(self.name, mesh)
        (collection or bpy.context.scene.collection).objects.link(obj)
        for p in mesh.polygons:
            p.use_smooth = True
        mesh.set_sharp_from_angle(angle=math.radians(smooth_angle))
        if weighted:
            mod = obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL"); mod.keep_sharp = True
            apply_modifiers(obj)
        return obj


def apply_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def make_lods(obj, ratios=(.45, .18)):
    """<name>_LOD0 is the object itself; LOD1/LOD2 are decimated copies."""
    base = obj.name
    obj.name = base + "_LOD0"
    out = [obj]
    for k, r in enumerate(ratios, start=1):
        copy = obj.copy(); copy.data = obj.data.copy(); copy.name = base + "_LOD%d" % k
        bpy.context.scene.collection.objects.link(copy)
        mod = copy.modifiers.new("decimate", "DECIMATE"); mod.ratio = r; mod.use_collapse_triangulate = True
        apply_modifiers(copy)
        out.append(copy)
    return out


def collider_box(name, center, size):
    b = Builder(name)
    b.box(center, size, "collider")
    o = b.build(weighted=False)
    o.display_type = "WIRE"
    return o


# ---------------------------------------------------------------------------------------------------------- export

# Textures that are not square: U is measured in texel-square units (u * width/height) so a mapping that keeps the texels
# square on the surface is not counted as stretch. Prefix of the material slot name -> width/height.
UV_ASPECT = {"decal.streak_decal": 4.0}       # streak_decal: 2048 x 512


def uv_stretch(obj, limit=.25):
    """Fraction of surface area whose UV0 mapping is degenerate or strongly anisotropic: per triangle, the ratio of the
    smaller to the larger singular value of the surface->UV Jacobian is below `limit` (a metric box projection is never
    below cos 54.7 deg = .58; uniform scaling, e.g. a 0-1 mapped sign, is not penalised). V-003 check, 2026-11-28.
    Non-square textures (UV_ASPECT) are judged in texel space."""
    me = obj.data
    if not me.uv_layers:
        return 1.0
    me.calc_loop_triangles()
    uv = me.uv_layers[0].data
    slots = [s.material.name if s.material else "" for s in obj.material_slots]
    aspect_of = [next((a for pre, a in UV_ASPECT.items() if n.startswith(pre)), 1.0) for n in slots]
    total = bad = 0.0
    for t in me.loop_triangles:
        p = [me.vertices[i].co for i in t.vertices]
        q = [uv[l].uv for l in t.loops]
        e1, e2 = p[1] - p[0], p[2] - p[0]
        area = e1.cross(e2).length / 2
        if area < 1e-10:
            continue
        x = e1.normalized(); y = e1.cross(e2).cross(e1).normalized()
        a, b, c, d = e1.dot(x), e2.dot(x), e1.dot(y), e2.dot(y)        # 3D edges in the triangle plane: [[a, b], [c, d]]
        u1, u2 = q[1] - q[0], q[2] - q[0]
        k = aspect_of[t.material_index] if t.material_index < len(aspect_of) else 1.0
        if k != 1.0:
            u1, u2 = u1.copy(), u2.copy(); u1.x *= k; u2.x *= k
        det = a * d - b * c
        if abs(det) < 1e-12:
            continue
        # J = U @ inverse(P): columns of U are the UV edges
        ia, ib, ic, id_ = d / det, -b / det, -c / det, a / det
        j00, j01 = u1.x * ia + u2.x * ic, u1.x * ib + u2.x * id_
        j10, j11 = u1.y * ia + u2.y * ic, u1.y * ib + u2.y * id_
        fro = j00 * j00 + j01 * j01 + j10 * j10 + j11 * j11
        dj = abs(j00 * j11 - j01 * j10)
        disc = math.sqrt(max(fro * fro - 4 * dj * dj, 0))
        smax, smin = math.sqrt((fro + disc) / 2), math.sqrt(max((fro - disc) / 2, 0))
        total += area
        if smax < 1e-9 or smin / smax < limit:
            bad += area
    return round(bad / total, 5) if total else 0.0


def export(out_dir, asset_id, objects, meta):
    """FBX for Unity (Y up, -Z forward, scale applied, transforms baked) + .blend + manifest.json + preview."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o in objects)
    fbx = out_dir / (asset_id + ".fbx")
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, object_types={"MESH", "EMPTY"}, use_mesh_modifiers=True,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
                             bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False, use_custom_props=False)
    bpy.context.preferences.filepaths.save_version = 0     # no .blend1 backups next to re-exported masters
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / (asset_id + ".blend")), compress=True)
    stats = {}
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objects:
        if o.type != "MESH":
            continue
        stats[o.name] = {"triangles": triangles(o), "materials": [m.name for m in o.data.materials]}
        if not o.name.endswith("_COL"):
            stats[o.name]["uv_stretched_area"] = uv_stretch(o)
        if o.name.endswith("_LOD0") or not any(o.name.endswith(s) for s in ("_LOD1", "_LOD2", "_COL")):
            for v in o.bound_box:
                w = o.matrix_world @ Vector(v)
                lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    manifest = dict(meta)
    manifest.update({"id": asset_id, "units": "metres", "blender": bpy.app.version_string, "seed": seed_for(asset_id, meta.get("variant", "a")),
                     "files": [fbx.name, asset_id + ".blend"], "objects": stats,
                     "bounds_min": [round(x, 4) for x in lo], "bounds_max": [round(x, 4) for x in hi],
                     "size": [round(h - l, 4) for l, h in zip(lo, hi)],
                     "axes": "Blender Z up, +Y front; FBX exported Y up, -Z forward, transforms baked"})
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def preview(out_dir, asset_id, objects, size=900):
    """Quick Workbench preview (development aid only; never evidence)."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"; scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True; scene.display.shading.show_cavity = True
    scene.render.resolution_x = size; scene.render.resolution_y = int(size * .75)
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objects:
        if o.type == "MESH" and not o.name.endswith(("_LOD1", "_LOD2", "_COL")):
            for v in o.bound_box:
                w = o.matrix_world @ Vector(v); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
        if o.name.endswith(("_LOD1", "_LOD2", "_COL")):
            o.hide_render = True
    c = (lo + hi) / 2; r = (hi - lo).length / 2 + .01
    cam = bpy.data.objects.new("preview_cam", bpy.data.cameras.new("preview_cam"))
    scene.collection.objects.link(cam); scene.camera = cam
    d = Vector((1.0, -1.25, .75)).normalized()
    cam.location = c + d * r * 2.6
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    scene.render.filepath = str(Path(out_dir) / (asset_id + "_preview.png"))
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


# ---------------------------------------------------------------------------------------------------------- v2 helpers

def frame_matrix(origin=(0, 0, 0), z=(0, 0, 1), x=None):
    """4x4 matrix whose local Z maps to `z` and local X to `x` (made orthogonal; default: any perpendicular,
    preferring world X, then world Y), translated to `origin`. Used by Builder.frame/lathe/torus."""
    zv = Vector(z).normalized()
    if x is None:
        xv = Vector((1, 0, 0)) if abs(zv.x) < .9 else Vector((0, 1, 0))
    else:
        xv = Vector(x)
    xv = (xv - zv * xv.dot(zv))
    if xv.length < 1e-8:
        xv = Vector((0, 1, 0)) if abs(zv.y) < .9 else Vector((1, 0, 0))
        xv = xv - zv * xv.dot(zv)
    xv.normalize()
    yv = zv.cross(xv)
    m = Matrix((xv, yv, zv)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def bounds(objects):
    """World-space (min, max) of LOD0 / plain mesh objects (LOD1/LOD2/_COL ignored)."""
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objects:
        if o.type == "MESH" and not o.name.endswith(("_LOD1", "_LOD2", "_COL")):
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    return lo, hi


def support_check(obj, tol=.004, ground=.01, ground_z=None):
    """Floating-part check. Splits the mesh into connected islands, links islands whose bounding boxes touch
    (within tol) and reports every linked group that never reaches the ground (island z_min <= ground_z + ground;
    ground_z defaults to the mesh's lowest point).
    Bounding boxes are lenient for diagonal parts, so this finds gross errors only; previews are still needed."""
    me = obj.data
    nv = len(me.vertices)
    parent = list(range(nv))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[a] = b
    boxes = {}
    mw = obj.matrix_world
    for i, v in enumerate(me.vertices):
        r = find(i); w = mw @ v.co
        bx = boxes.get(r)
        if bx is None:
            boxes[r] = [w.x, w.y, w.z, w.x, w.y, w.z]
        else:
            bx[0] = min(bx[0], w.x); bx[1] = min(bx[1], w.y); bx[2] = min(bx[2], w.z)
            bx[3] = max(bx[3], w.x); bx[4] = max(bx[4], w.y); bx[5] = max(bx[5], w.z)
    isl = list(boxes.values())
    zmin = min(b[2] for b in isl) if ground_z is None else ground_z
    n = len(isl)
    gp = list(range(n))

    def gfind(a):
        while gp[a] != a:
            gp[a] = gp[gp[a]]; a = gp[a]
        return a
    order = sorted(range(n), key=lambda k: isl[k][0])
    for ii, a in enumerate(order):
        ba = isl[a]
        for b in order[ii + 1:]:
            bb = isl[b]
            if bb[0] > ba[3] + tol:
                break
            if bb[1] <= ba[4] + tol and ba[1] <= bb[4] + tol and bb[2] <= ba[5] + tol and ba[2] <= bb[5] + tol:
                ra, rb = gfind(a), gfind(b)
                if ra != rb:
                    gp[ra] = rb
    grounded = {gfind(k) for k in range(n) if isl[k][2] <= zmin + ground}
    groups = {}
    for k in range(n):
        r = gfind(k)
        if r not in grounded:
            g = groups.setdefault(r, [1e9, 1e9, 1e9, -1e9, -1e9, -1e9, 0])
            for c in range(3):
                g[c] = min(g[c], isl[k][c]); g[c + 3] = max(g[c + 3], isl[k][c + 3])
            g[6] += 1
    floating = [{"min": [round(x, 3) for x in g[:3]], "max": [round(x, 3) for x in g[3:6]], "islands": g[6]} for g in groups.values()]
    return {"islands": n, "floating_groups": floating}


def preview_views(out_dir, asset_id, objects, views=None, size=(1200, 900)):
    """Several Workbench previews (development aid only; never evidence). views: list of
    (name, camera_location, look_at, lens_mm). Default: hero 3/4 view, robot surround view (1.8 m eye height)
    from front-left and rear-right, and a top view. Writes <asset_id>_<name>.png; returns the paths."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"; scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True; scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.film_transparent = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("preview_world")
    scene.world.color = (.58, .64, .7)
    hidden = []
    for o in objects:
        if o.name.endswith(("_LOD1", "_LOD2", "_COL")) and not o.hide_render:
            o.hide_render = True; hidden.append(o)
    lo, hi = bounds(objects)
    c = (lo + hi) / 2; r = (hi - lo).length / 2 + .01
    if views is None:
        views = [("hero", c + Vector((1.0, -1.25, .75)).normalized() * r * 2.3, c, 50),
                 ("robot_front", Vector((c.x - r * .9, lo.y - r * 1.1, 1.8)), Vector((c.x, c.y, min(1.2, hi.z * .5))), 35),
                 ("robot_rear", Vector((c.x + r * .9, hi.y + r * 1.1, 1.8)), Vector((c.x, c.y, min(1.2, hi.z * .5))), 35),
                 ("top", Vector((c.x, c.y - r * .35, hi.z + r * 2.4)), c, 50)]
    cam = bpy.data.objects.new("preview_cam", bpy.data.cameras.new("preview_cam"))
    scene.collection.objects.link(cam); scene.camera = cam
    cam.data.clip_start = .02; cam.data.clip_end = 500
    gm = bpy.data.meshes.new("preview_ground"); e = max(r * 4, 20)
    gm.from_pydata([(c.x - e, c.y - e, -.002), (c.x + e, c.y - e, -.002), (c.x + e, c.y + e, -.002), (c.x - e, c.y + e, -.002)], [], [(0, 1, 2, 3)])
    gmat = bpy.data.materials.new("preview_ground"); gmat.diffuse_color = (.5, .47, .42, 1); gmat.roughness = .9
    gm.materials.append(gmat)
    ground = bpy.data.objects.new("preview_ground", gm); scene.collection.objects.link(ground)
    metal = {m.name: m.metallic for m in bpy.data.materials}
    for m in bpy.data.materials:        # Workbench renders metals near-black in studio light; preview only
        m.metallic = min(m.metallic, .25)
    paths = []
    for name, loc, look, lens in views:
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        p = Path(out_dir) / ("%s_%s.png" % (asset_id, name))
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(str(p))
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(ground); bpy.data.meshes.remove(gm); bpy.data.materials.remove(gmat)
    for m in bpy.data.materials:
        if m.name in metal:
            m.metallic = metal[m.name]
    for o in hidden:
        o.hide_render = False
    return paths


def calibration(out_dir):
    """1 m calibration cube with axis markers: +X red bar, +Y (front) green bar, +Z blue bar (each 0.5 m)."""
    reset()
    b = Builder("calibration_1m")
    b.box((0, 0, .5), (1, 1, 1), "concrete")
    b.box((.75, 0, .5), (.5, .05, .05), "painted_steel_red")
    b.box((0, .75, .5), (.05, .5, .05), "painted_steel_green")
    b.box((0, 0, 1.25), (.05, .05, .5), "painted_steel_blue")
    o = b.build(weighted=False)
    return export(out_dir, "calibration_1m", [o], {"semantic": "calibration", "notes": "1 m cube; +X red, +Y green (front), +Z blue"})
