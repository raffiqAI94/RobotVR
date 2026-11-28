"""TatweerXR remaster: people kit (static posed characters for upgrade-in-place of the ShowcaseV8 people).

Sources (CC0 1.0, see docs/uae-remaster/licences.md; treated as untrusted DATA, never executed):
  * RemasterPipeline/people/src/makehuman_core_a8bc2d5/files/   MakeHuman hm08 base mesh, macro targets, default skeleton
    and weights, eyes (github.com/makehumancommunity/makehuman @ a8bc2d5).
  * RemasterPipeline/people/src/makehuman_system_assets/extracted/   MakeHuman system asset pack (garments, boots, skins).
Meshes (.obj) are read only with Blender's built-in OBJ importer. Targets (.target text), proxy fitting (.mhclo text),
skeleton (.mhskel JSON) and weights (.mhw JSON) are parsed here as plain numbers.

Pipeline per character (all deterministic, no randomness):
  morph (macro targets) -> fit garments/boots/eyes (mhclo: 3 reference vertices + scaled offset) -> skeleton from joint
  helper vertices -> skin weights (garments inherit the body weights of their reference vertices) -> pose with Blender's
  armature modifier (the armature is NOT exported) -> bake -> remove helpers and body faces hidden by garments ->
  normalise height and footprint in the ORIGINAL mesh frame (+X = local x, +Y = local z, faces -Y, z 0 = soles) ->
  one rlib.Builder (UV0 per source: MakeHuman 0..1 UVs for skin/eyes/garments, metric box UVs for everything added here).

MakeHuman coordinates: Y up, +Z front, decimetres. Blender (this kit): (x, -z, y) * 0.1, so the character faces -Y and its
left (.L bones) is +X.
"""
import os, sys, json, math
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
RECIPES = os.path.dirname(HERE)
if RECIPES not in sys.path:
    sys.path.insert(0, RECIPES)
import parts as P            # noqa: E402  (also puts rlib on sys.path)
import rlib                  # noqa: E402

ROOT = os.path.abspath(os.path.join(RECIPES, "..", "..", ".."))
CORE = os.path.join(ROOT, "RemasterPipeline", "people", "src", "makehuman_core_a8bc2d5", "files")
SYSA = os.path.join(ROOT, "RemasterPipeline", "people", "src", "makehuman_system_assets", "extracted")
MATS = os.path.join(ROOT, "RemasterPipeline", "out", "materials")
S = 0.1                      # MakeHuman decimetres -> metres
NBODY = 13380                # hm08: vertices 0..13379 are the skin; the rest are helpers (joints, tights, eyes, ...)

HAND_BONES = ("wrist", "metacarpal", "finger")


def mh2b(a):
    a = np.asarray(a, dtype=np.float64)
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * S


# ------------------------------------------------------------------------------------------------ reading data

def import_obj(path, name):
    """Blender's built-in OBJ importer, raw coordinates (no axis conversion), one object, file vertex order."""
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=str(path), forward_axis='Y', up_axis='Z', use_split_objects=False, use_split_groups=False,
                          global_scale=1.0, import_vertex_groups=False, validate_meshes=False)
    new = [o for o in bpy.data.objects if o not in before]
    if len(new) != 1:
        raise RuntimeError("expected one object from %s, got %d" % (path, len(new)))
    o = new[0]
    o.name = name
    o.data.name = name
    o.data.materials.clear()
    nv = sum(1 for line in open(path, encoding="utf-8", errors="replace") if line.startswith("v "))
    if nv != len(o.data.vertices):
        raise RuntimeError("%s: %d vertices in file, %d imported (order check)" % (path, nv, len(o.data.vertices)))
    if o.data.uv_layers:
        o.data.uv_layers[0].name = "UVMap"
    return o


def coords(obj):
    a = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def set_coords(obj, a):
    obj.data.vertices.foreach_set("co", np.asarray(a, dtype=np.float64).reshape(-1))
    obj.data.update()


def read_target(path):
    idx, d = [], []
    for line in open(path, encoding="utf-8", errors="replace"):
        p = line.split()
        if len(p) != 4 or p[0].startswith("#"):
            continue
        idx.append(int(p[0])); d.append((float(p[1]), float(p[2]), float(p[3])))
    return np.array(idx, dtype=np.int64), np.array(d, dtype=np.float64)


def read_mhclo(path):
    """MakeHuman proxy fitting data: per proxy vertex 3 reference base vertices, weights and an offset (scaled per
    axis by reference distances on the morphed base), plus the base vertices the garment hides."""
    refs, wts, offs, scale, delete = [], [], [], {}, []
    mode = None
    for line in open(path, encoding="utf-8", errors="replace"):
        p = line.split()
        if not p or p[0].startswith("#"):
            continue
        if p[0] in ("x_scale", "y_scale", "z_scale"):
            scale["xyz".index(p[0][0])] = (int(p[1]), int(p[2]), float(p[3])); continue
        if p[0] == "verts":
            mode = "verts"; continue
        if p[0] == "delete_verts":
            mode = "delete"; continue
        if p[0] in ("weights", "offsets", "obj_file", "material", "name", "uuid", "tag", "basemesh", "z_depth", "max_pole",
                    "special_pose", "vertexboneweights_file", "version", "license", "author", "homepage", "description"):
            mode = None if p[0] in ("weights", "offsets") else mode
            continue
        if mode == "verts":
            if len(p) == 1:
                v = int(p[0]); refs.append((v, v, v)); wts.append((1.0, 0, 0)); offs.append((0, 0, 0))
            elif len(p) >= 9:
                refs.append((int(p[0]), int(p[1]), int(p[2])))
                wts.append((float(p[3]), float(p[4]), float(p[5])))
                offs.append((float(p[6]), float(p[7]), float(p[8])))
        elif mode == "delete":
            k = 0
            while k < len(p):
                if k + 2 < len(p) and p[k + 1] == "-":
                    delete.extend(range(int(p[k]), int(p[k + 2]) + 1)); k += 3
                else:
                    delete.append(int(p[k])); k += 1
    return {"refs": np.array(refs, dtype=np.int64), "w": np.array(wts), "off": np.array(offs), "scale": scale,
            "delete": np.array(sorted(set(delete)), dtype=np.int64)}


# ------------------------------------------------------------------------------------------------ the base human

class Core:
    """Shared MakeHuman data (imported once per Blender session)."""

    def __init__(self):
        self.base_obj = import_obj(os.path.join(CORE, "3dobjs", "base.obj"), "mh_base")
        self.base_obj.hide_render = True
        self.raw = coords(self.base_obj).copy()          # MH coordinates, decimetres
        self.skel = json.load(open(os.path.join(CORE, "rigs", "default.mhskel"), encoding="utf-8"))
        w = json.load(open(os.path.join(CORE, "rigs", "default_weights.mhw"), encoding="utf-8"))["weights"]
        self.bones = list(self.skel["bones"].keys())
        self.bidx = {b: i for i, b in enumerate(self.bones)}
        self.W = np.zeros((len(self.raw), len(self.bones)), dtype=np.float32)
        for b, lst in w.items():
            if b in self.bidx and lst:
                a = np.array(lst)
                self.W[a[:, 0].astype(np.int64), self.bidx[b]] = a[:, 1]
        self.targets = {}

    def target(self, rel):
        if rel not in self.targets:
            self.targets[rel] = read_target(os.path.join(CORE, "targets", rel))
        return self.targets[rel]

    def morph(self, age=0.5, muscle=0.5, weight=0.5, race=(1 / 3, 1 / 3, 1 / 3), proportions=0.5):
        """MakeHuman macro modifier blend for a male (gender 1.0). age 0.5 = 25 y, 1.0 = 90 y."""
        out = self.raw.copy()
        ages = {"young": 1 - (age - .5) * 2, "old": (age - .5) * 2} if age >= .5 else {"young": 1.0}
        mus = {"averagemuscle": 1 - (muscle - .5) * 2, "maxmuscle": (muscle - .5) * 2} if muscle >= .5 else {"averagemuscle": 1.0}
        wei = {"averageweight": 1 - (weight - .5) * 2, "maxweight": (weight - .5) * 2} if weight >= .5 else {"averageweight": 1.0}
        used = []

        def add(rel, f):
            if f <= 1e-6:
                return
            i, d = self.target(rel)
            out[i] += d * f
            used.append((rel, round(f, 4)))
        for a, fa in ages.items():
            for r, fr in zip(("caucasian", "african", "asian"), race):
                add("macrodetails/%s-male-%s.target" % (r, a), fa * fr)
            for m, fm in mus.items():
                for wn, fw in wei.items():
                    if m == "averagemuscle" and wn == "averageweight":
                        continue        # the neutral universal target is empty
                    add("macrodetails/universal-male-%s-%s-%s.target" % (a, m, wn), fa * fm * fw)
            if proportions > .5:
                add("macrodetails/proportions/male-%s-averagemuscle-averageweight-idealproportions.target" % a, fa * (proportions - .5) * 2)
        self.used_targets = used
        return out

    def joints(self, raw):
        return {k: Vector(mh2b(raw[v].mean(0, keepdims=True))[0]) for k, v in self.skel["joints"].items()}


# ------------------------------------------------------------------------------------------------ proxies

def fit(core, raw, folder, name, weights_file=None):
    """Import a MakeHuman proxy (garment, boots, eyes) and fit it to the morphed base (raw MH coordinates).
    Returns (object in Blender coordinates, per-vertex bone weights (n, nbones), deleted base vertex ids)."""
    obj_path = os.path.join(folder, name + ".obj")
    o = import_obj(obj_path, name)
    m = read_mhclo(os.path.join(folder, name + ".mhclo"))
    n = len(o.data.vertices)
    if len(m["refs"]) != n:
        raise RuntimeError("%s: %d fitting rows for %d vertices" % (name, len(m["refs"]), n))
    sc = np.ones(3)
    for ax, (v1, v2, den) in m["scale"].items():
        sc[ax] = abs(raw[v1][ax] - raw[v2][ax]) / den
    r, w = m["refs"], m["w"]
    pos = raw[r[:, 0]] * w[:, :1] + raw[r[:, 1]] * w[:, 1:2] + raw[r[:, 2]] * w[:, 2:3] + m["off"] * sc
    set_coords(o, mh2b(pos))
    W = core.W[r[:, 0]] * w[:, :1] + core.W[r[:, 1]] * w[:, 1:2] + core.W[r[:, 2]] * w[:, 2:3]
    if weights_file:
        own = json.load(open(os.path.join(folder, weights_file), encoding="utf-8"))["weights"]
        W = np.zeros((n, len(core.bones)), dtype=np.float32)
        for b, lst in own.items():
            if b in core.bidx and lst:
                a = np.array(lst)
                W[a[:, 0].astype(np.int64), core.bidx[b]] = a[:, 1]
    return o, W, m["delete"]


# ------------------------------------------------------------------------------------------------ skeleton and pose

def armature(core, J):
    arm = bpy.data.armatures.new("rig")
    rig = bpy.data.objects.new("rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, b in core.skel["bones"].items():
        eb = arm.edit_bones.new(name)
        eb.head = J[b["head"]]; eb.tail = J[b["tail"]]
        if (eb.tail - eb.head).length < 1e-5:
            eb.tail = eb.head + Vector((0, 0, .005))
    for name, b in core.skel["bones"].items():
        if b["parent"]:
            arm.edit_bones[name].parent = arm.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def skin(obj, core, W, rig, top=4):
    """Vertex groups from a weight matrix (top-N bones per vertex, renormalised) + armature modifier."""
    W = np.asarray(W, dtype=np.float64)
    order = np.argsort(-W, axis=1)[:, :top]
    vals = np.take_along_axis(W, order, 1)
    tot = vals.sum(1, keepdims=True)
    tot[tot < 1e-9] = 1
    vals = vals / tot
    groups = {}
    for b in np.unique(order[vals > 1e-4]):
        groups[int(b)] = obj.vertex_groups.new(name=core.bones[int(b)])
    for vi in range(len(W)):
        for k in range(top):
            if vals[vi, k] > 1e-4:
                groups[int(order[vi, k])].add([vi], float(vals[vi, k]), "REPLACE")
    mod = obj.modifiers.new("pose", "ARMATURE")
    mod.object = rig
    mod.use_vertex_groups = True
    return mod


def pb_dir(rig, bone):
    pb = rig.pose.bones[bone]
    return (pb.tail - pb.head).normalized()


def rotate(rig, bone, q, pivot=None):
    """Rotate a pose bone (and its children) by quaternion q in armature space about its head (or pivot)."""
    pb = rig.pose.bones[bone]
    h = pb.head.copy() if pivot is None else Vector(pivot)
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def aim(rig, bone, direction, measure=None):
    """Rotate `bone` about its head so that `measure` (default: the bone itself) points along `direction`."""
    cur = pb_dir(rig, measure or bone)
    rotate(rig, bone, cur.rotation_difference(Vector(direction).normalized()))


def twist(rig, bone, angle):
    rotate(rig, bone, Quaternion(pb_dir(rig, bone), angle))


def bend(rig, bone, axis, angle):
    rotate(rig, bone, Quaternion(Vector(axis).normalized(), angle))


def hand_frame(rig, side):
    """Palm frame of one hand in pose space: (wrist head, finger direction, palm normal (out of the palm), thumb side)."""
    pb = rig.pose.bones
    w = pb["wrist." + side].head
    f2 = pb["finger2-1." + side].head
    f5 = pb["finger5-1." + side].head
    fdir = ((f2 + f5) / 2 - w).normalized()
    across = (f2 - f5).normalized()                       # little finger -> index finger
    n = fdir.cross(across).normalized()
    if side == "R":
        n = -n
    return w, fdir, n, across


def curl_fingers(rig, side, base=.35, mid=.45, tip=.3, thumb=.25):
    """Relaxed finger curl: each joint bends about the axis across the palm (towards the palm)."""
    for f in range(2, 6):
        for k, ang in ((1, base * (0.8 + .1 * f)), (2, mid), (3, tip)):
            bn = "finger%d-%d.%s" % (f, k, side)
            _, _, n, across = hand_frame(rig, side)
            d = pb_dir(rig, bn)
            ax = d.cross(n).normalized()                  # bending about this axis moves the finger towards -n (palm)
            bend(rig, bn, ax, -ang)
    for k in (1, 2, 3):
        bn = "finger1-%d.%s" % (k, side)
        _, _, n, _ = hand_frame(rig, side)
        d = pb_dir(rig, bn)
        bend(rig, bn, d.cross(n).normalized(), -thumb)


def bake(obj):
    """Apply the evaluated (posed) mesh to obj and drop its modifiers and vertex groups' influence."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)
    return obj


# ------------------------------------------------------------------------------------------------ mesh editing helpers

def delete_verts(obj, ids):
    """Delete vertices (and faces using them) by index."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    ids = set(int(i) for i in ids)
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in ids if i < len(bm.verts)], context="VERTS")
    bm.to_mesh(obj.data); bm.free(); obj.data.update()


def keep_faces(obj, keep):
    """Keep only faces for which keep(face_vertex_indices) is True; drop loose vertices."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    dead = [f for f in bm.faces if not keep([v.index for v in f.verts])]
    bmesh.ops.delete(bm, geom=dead, context="FACES_ONLY")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(obj.data); bm.free(); obj.data.update()


def set_material(obj, mat, faces=None):
    """Assign material id `mat` (created on demand) to all faces or to face indices `faces`."""
    me = obj.data
    if mat not in [m.name for m in me.materials]:
        me.materials.append(rlib.material(mat))
    k = [m.name for m in me.materials].index(mat)
    if faces is None:
        for p in me.polygons:
            p.material_index = k
    else:
        for i in faces:
            me.polygons[i].material_index = k


def box_uv(obj, faces=None, scale=1.0):
    """Metric box-projection UVs (rlib convention: dominant normal axis) on all or some faces."""
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers[0].data
    co = me.vertices
    sel = range(len(me.polygons)) if faces is None else faces
    for fi in sel:
        p = me.polygons[fi]
        n = p.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for li in p.loop_indices:
            c = co[me.loops[li].vertex_index].co
            u, v = (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
            uv[li].uv = (u * scale, v * scale)


def join(objs, name):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


def transform(obj, M):
    obj.data.transform(M)
    obj.data.update()


def to_builder(obj, asset_id):
    """An rlib.Builder whose bmesh holds obj's mesh (materials -> slots by id, UVMap -> builder UV layer)."""
    b = rlib.Builder(asset_id)
    b.bm.free()
    b.bm = bmesh.new()
    b.bm.from_mesh(obj.data)
    b.uv = b.bm.loops.layers.uv.get("UVMap") or b.bm.loops.layers.uv.verify()
    b.slots = [m.name for m in obj.data.materials]
    keep = b.bm.faces.layers.int.new("keep_winding")          # the character keeps its winding (rlib.Builder.build)
    for f in b.bm.faces:
        f[keep] = 1
    return b


# ------------------------------------------------------------------------------------------------ garment editing (rest pose)

ARM_BONES = ("shoulder01", "upperarm01", "upperarm02", "lowerarm01", "lowerarm02") + HAND_BONES
NECK_BONES = ("neck01", "neck02", "neck03", "head")


def bone_share(core, W, prefixes):
    """Per-vertex summed weight of bones whose names start with any prefix."""
    cols = [i for i, b in enumerate(core.bones) if b.startswith(prefixes)]
    return np.asarray(W)[:, cols].sum(1)


def islands(bm):
    """Face islands (edge-connected) of a bmesh: list of lists of faces."""
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop(); comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index); stack.append(h)
        out.append(comp)
    return out


def mat_index(obj, mat):
    me = obj.data
    if mat not in [m.name for m in me.materials]:
        me.materials.append(rlib.material(mat))
    return [m.name for m in me.materials].index(mat)


def garment_materials(obj, upper_mat, lower_mat, split_z):
    """Islands that reach above split_z (rest pose) are the upper garment, the rest the lower garment."""
    iu, il = mat_index(obj, upper_mat), mat_index(obj, lower_mat)
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.faces.ensure_lookup_table()
    for comp in islands(bm):
        zmax = max(v.co.z for f in comp for v in f.verts)
        for f in comp:
            f.material_index = iu if zmax > split_z else il
    bm.to_mesh(obj.data); bm.free(); obj.data.update()


def cut_bands(obj, bands, band_mat):
    """Reflective bands: each band = (plane point, plane normal, half width, face filter(bmesh face)->bool).
    The garment is bisected by the two band planes (only faces passing the filter) and the faces between the planes
    get band_mat. Clean straight band edges, UVs and vertex weights interpolated by the bisect."""
    ib = mat_index(obj, band_mat)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    for co, no, hw, flt in bands:
        co, no = Vector(co), Vector(no).normalized()
        for s in (-1, 1):
            faces = [f for f in bm.faces if f.material_index != ib and flt(f)]
            if not faces:
                continue
            edges = list({e for f in faces for e in f.edges}); verts = list({v for f in faces for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=faces + edges + verts, plane_co=co + no * hw * s, plane_no=no, dist=1e-5)
        for f in bm.faces:
            c = f.calc_center_median()
            if f.material_index != ib and abs((c - co).dot(no)) < hw and flt(f):
                f.material_index = ib
    bm.to_mesh(obj.data); bm.free(); obj.data.update()


def make_vest(obj, core, Wg, select, out=.011, clear=.008, smooth=6, mat="fabric_hivis_yellow", outline=24):
    """Hi-vis vest as a new shell over the selected garment faces (rest pose): duplicated, smoothed (vests are stiffer
    than shirts), pushed out to `out` and kept at least `clear` outside the garment. Vertex weights come with the copy.
    select(face_centre, vertex_ids) -> bool. Returns the vest face indices."""
    iv = mat_index(obj, mat)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    src = [f for f in bm.faces if select(f.calc_center_median(), [v.index for v in f.verts])]
    nfaces0 = len(bm.faces)
    dup = bmesh.ops.duplicate(bm, geom=src + list({e for f in src for e in f.edges}) + list({v for f in src for v in f.verts}))
    nv = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMVert)]
    nf = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMFace)]
    for f in nf:
        f.material_index = iv
    for v in nv:
        v.co += v.normal * out
    # smooth the outline (face-selection stair steps at the armholes / neck / hem): 1D Laplacian along boundary edges
    bverts = [v for v in nv if v.is_boundary]
    nbr = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in bverts}
    for it in range(outline):
        new = {}
        for v in bverts:
            ns = nbr[v]
            if len(ns) == 2:
                new[v] = v.co * .5 + (ns[0].co + ns[1].co) * .25
        for v, c in new.items():
            v.co = c
    for it in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=[v for v in nv if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in nv:
            loc, n, idx, d = tree.find_nearest(v.co)
            if loc is None:
                continue
            gap = (v.co - loc).dot(n)
            if gap < clear:
                v.co += n * (clear - gap)
    bm.normal_update()
    out_idx = [f.index for f in bm.faces if f.material_index == iv]
    bm.to_mesh(obj.data); bm.free(); obj.data.update()
    return out_idx


def orient_outward(obj, rig, mats):
    """V-056: garment faces must face away from the body. Some MakeHuman garment regions arrive wound inward (Unity culls
    back faces, so an upper sleeve showed its far side's inside as a dark hollow; Blender previews draw both sides).
    Outside is where a ray escapes: a face of the given materials is turned when the ray along its normal is blocked by
    the character and the ray behind it escapes. Faces enclosed on both sides (shirt under the vest) or open on both
    are left as they are."""
    from mathutils.bvhtree import BVHTree
    names = [m.name for m in obj.data.materials]
    idx = {names.index(m) for m in mats if m in names}
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.faces.ensure_lookup_table(); bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    flip = []
    for f in bm.faces:
        if f.material_index not in idx or f.calc_area() < 1e-10:
            continue
        c, n = f.calc_center_median(), f.normal
        ahead = tree.ray_cast(c + n * .002, n, 3.0)[0] is None
        behind = tree.ray_cast(c - n * .002, -n, 3.0)[0] is None
        if behind and not ahead:
            flip.append(f)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=flip)
    bm.normal_update(); bm.to_mesh(obj.data); bm.free(); obj.data.update()
    return len(flip)

def inflate(obj, vids, d):
    """Move vertices along their normals (gloves over hands)."""
    me = obj.data
    for i in vids:
        v = me.vertices[i]
        v.co += v.normal * d
    me.update()


# ------------------------------------------------------------------------------------------------ pose helpers

def relaxed_arm(rig, s, abd=9, fwd=5, elbow=18, inward=2, palm_twist=0.0):
    sx = 1 if s == "L" else -1
    d_up = Vector((sx * math.sin(math.radians(abd)), -math.sin(math.radians(fwd)), -1)).normalized()
    aim(rig, "upperarm01." + s, d_up, measure="upperarm02." + s)
    # forearm: flexed forward by `elbow` deg from the upper arm, slightly towards the body
    side = Vector((sx, 0, 0))
    axis = d_up.cross(Vector((0, -1, 0))).normalized()          # bending about this moves the forearm forward
    d_lo = (Quaternion(axis, math.radians(elbow)) @ d_up)
    d_lo = (d_lo - side * math.sin(math.radians(inward))).normalized()
    aim(rig, "lowerarm01." + s, d_lo)
    return d_lo


def palm_towards(rig, s, target, bone=None, share=1.0):
    """Twist the forearm (about its own axis) so that the palm normal turns towards `target` (direction)."""
    bone = bone or "lowerarm01." + s
    ax = pb_dir(rig, bone)
    _, _, n, _ = hand_frame(rig, s)
    t = Vector(target)
    a = (n - ax * n.dot(ax)).normalized(); b = (t - ax * t.dot(ax)).normalized()
    ang = math.atan2(a.cross(b).dot(ax), a.dot(b))
    twist(rig, bone, ang * share)


def stance(rig, s, spread=3.0, toe_out=8.0, knee=2.0, rest_foot=None):
    sx = 1 if s == "L" else -1
    aim(rig, "upperleg01." + s, (sx * math.sin(math.radians(spread)), -.01, -1), measure="upperleg02." + s)
    aim(rig, "lowerleg01." + s, (sx * .005, math.sin(math.radians(knee)), -1))
    if rest_foot is not None:
        d = Quaternion((0, 0, 1), math.radians(sx * toe_out)) @ rest_foot
        aim(rig, "foot." + s, d)


# ------------------------------------------------------------------------------------------------ the character

class Person:
    """Build a posed, dressed MakeHuman character (see module docstring). Attributes after build():
    obj (joined mesh in the final frame), rig (posed armature, final frame), M (rest->final transform), info (dict)."""

    def __init__(self, asset_id, morph, skin_mat, garment, upper_mat, lower_mat, boots="shoes03", gloves=None,
                 edits=None, band_mat="fabric_reflective_silver", pose=None, top_z=1.75, centre=(0.0, -0.05)):
        """edits(person, garment_obj): rest-pose garment edits (vest, reflective bands); pose(person, rig): posing."""
        self.asset_id = asset_id
        self.morph_args = morph
        self.skin_mat, self.garment, self.upper_mat, self.lower_mat = skin_mat, garment, upper_mat, lower_mat
        self.boots, self.gloves, self.edits, self.band_mat = boots, gloves, edits, band_mat
        self.pose_fn, self.top_z, self.centre = pose, top_z, centre

    def build(self):
        core = self.core = Core()
        raw = self.raw = core.morph(**self.morph_args)
        body = bpy.data.objects.new("body", core.base_obj.data.copy())
        bpy.context.scene.collection.objects.link(body)
        set_coords(body, mh2b(raw))
        self.J = core.joints(raw)
        rig = self.rig = armature(core, self.J)
        skin(body, core, core.W, rig)
        gdir = os.path.join(SYSA, "clothes", self.garment)
        suit, Ws, dels = fit(core, raw, gdir, self.garment)
        skin(suit, core, Ws, rig)
        boots, Wb, delb = fit(core, raw, os.path.join(SYSA, "clothes", self.boots), self.boots, weights_file=self.boots + ".mhw")
        skin(boots, core, Wb, rig)
        eyes, We, _ = fit(core, raw, os.path.join(CORE, "eyes", "low-poly"), "low-poly")
        skin(eyes, core, We, rig)
        self.Ws = Ws
        # --- materials and rest-pose edits
        set_material(body, self.skin_mat)
        set_material(eyes, "eye_brown")
        set_material(boots, "black_plastic")
        garment_materials(suit, self.upper_mat, self.lower_mat, split_z=self.J["spine01____head"].z)
        if self.gloves:
            hand = bone_share(core, core.W, HAND_BONES)
            gi = mat_index(body, self.gloves)
            hv = set(np.nonzero(hand[:NBODY] > .5)[0].tolist())
            for p in body.data.polygons:
                if all(v in hv for v in p.vertices):
                    p.material_index = gi
            inflate(body, sorted(hv), .0018)
        if self.edits:
            self.edits(self, suit)
        # --- pose
        rest_foot = {s: pb_dir(rig, "foot." + s).copy() for s in "LR"}
        self.rest_foot = rest_foot
        if self.pose_fn:
            self.pose_fn(self, rig)
        for o in (body, suit, boots, eyes):
            bake(o)
        hide = set(dels.tolist()) | set(delb.tolist())
        keep_faces(body, lambda vs: all(v < NBODY and v not in hide for v in vs))
        for o in (body, suit, boots, eyes):
            o.vertex_groups.clear()
        obj = join([body, suit, boots, eyes], self.asset_id + "_people")
        # --- normalise: soles on z 0, head top at top_z (uniform scale), feet centre at `centre`
        co = coords(obj)
        zmin = co[:, 2].min()
        head_top = co[:, 2].max()
        s = (self.top_z - 0) / (head_top - zmin)
        ankles = [rig.pose.bones["foot." + k].head for k in "LR"]
        fc = (ankles[0] + ankles[1]) / 2
        M = Matrix.Translation(Vector((self.centre[0], self.centre[1], 0))) @ Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-fc.x, -fc.y, -zmin)))
        transform(obj, M)
        rig.matrix_world = M
        bpy.context.view_layer.update()
        self.M, self.scale = M, s
        self.obj = obj
        flipped = orient_outward(obj, rig, [self.upper_mat, self.lower_mat, "fabric_hivis_yellow", self.band_mat])
        # boots: sole faces -> rubber, metric UVs on everything that is not a MakeHuman-UV material
        ir = mat_index(obj, "rubber")
        ib = mat_index(obj, "black_plastic")
        for p in obj.data.polygons:
            if p.material_index == ib and p.center.z < .022:
                p.material_index = ir
        names = [m.name for m in obj.data.materials]
        metric = {names.index(m) for m in ("rubber", "black_plastic", self.band_mat, "fabric_hivis_yellow") + ((self.gloves,) if self.gloves else ())
                  if m in names}
        box_uv(obj, [p.index for p in obj.data.polygons if p.material_index in metric])
        self.info = {"morph": self.morph_args, "targets": core.used_targets, "scale_to_height": round(s, 4),
                     "garment_faces_turned_outward": flipped}
        return obj

    # ---------------------------------------------------------------- frames for rigid accessories (final frame)

    def bone_frame(self, bone):
        """World matrix (rotation + head location) of a posed bone; columns: bone X, bone Y (along the bone), bone Z."""
        pb = self.rig.pose.bones[bone]
        return self.rig.matrix_world @ pb.matrix

    def rest_to_pose(self, bone):
        """Rotation taking rest-pose directions (MakeHuman frame converted, before normalisation) to the final frame."""
        pb = self.rig.pose.bones[bone]
        R = (self.rig.matrix_world.to_3x3().normalized() @ pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted())
        return R

    def head_frame(self):
        """Head frame: origin at the skull centre at brow height, X = character left, Y = BACK (rest +Y), Z = up (rest),
        all rotated with the head. Also returns the skull half sizes (x, front, back) and crown height above the origin,
        measured on the posed skin."""
        R = self.rest_to_pose("head")
        core = self.core
        hv = np.nonzero(core.W[:NBODY, core.bidx["head"]] > .95)[0]
        co_rest = mh2b(self.raw[hv])
        h0 = self.J[core.skel["bones"]["head"]["head"]]
        # skull measurements in the rest frame (head is upright there)
        rel = co_rest - np.array(h0)
        crown = rel[:, 2].max()
        eye_z = (self.J["eye.L____head"].z + self.J["eye.R____head"].z) / 2 - h0.z
        brow = eye_z + .024                                        # brow line ~2.4 cm above the eye centres
        band = rel[(rel[:, 2] > brow + .012) & (rel[:, 2] < brow + .04)]   # forehead level, above the ears
        cx = (band[:, 0].max() + band[:, 0].min()) / 2
        cy = (band[:, 1].max() + band[:, 1].min()) / 2
        hx = (band[:, 0].max() - band[:, 0].min()) / 2
        front = cy - band[:, 1].min()
        back = band[:, 1].max() - cy
        origin_rest = Vector((cx, cy, brow)) + Vector(h0)
        pb = self.rig.pose.bones["head"]
        # rest point -> pose: p_pose = pose_matrix @ rest_matrix^-1 @ p_rest (armature space), then rig world
        Mp = self.rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()
        F = Mp @ Matrix.Translation(origin_rest)
        F = Matrix.Translation(F.translation) @ R.to_4x4()
        s = self.scale
        # chin point: lowest/front skin vertex of the jaw (rest), carried into the head frame
        jv = np.nonzero(core.W[:NBODY, core.bidx["jaw"]] > .5)[0]
        cj = mh2b(self.raw[jv])
        k = int(np.argmin(cj[:, 2] + .6 * cj[:, 1]))
        Mj = self.rig.matrix_world @ self.rig.pose.bones["jaw"].matrix @ self.rig.pose.bones["jaw"].bone.matrix_local.inverted()
        chin = F.inverted() @ (Mj @ Vector(cj[k]))
        return F, {"half_x": hx * s, "front": front * s, "back": back * s, "crown": (crown - brow) * s, "chin": chin}

    def surface_point(self, origin, direction, max_d=.5):
        """First hit of a ray on the character mesh (final frame): (location, normal) or (None, None)."""
        bm = bmesh.new(); bm.from_mesh(self.obj.data)
        tree = BVHTree.FromBMesh(bm)
        loc, n, i, d = tree.ray_cast(Vector(origin), Vector(direction).normalized(), max_d)
        bm.free()
        return loc, n


# ------------------------------------------------------------------------------------------------ accessories (rigid, built
# with rlib.Builder primitives in a local frame; metric box UVs; library materials)

def grid_surface(b, F, rows, mat, wrap=True):
    """Quads between consecutive rows of local points (each row a list of equal length, wrapping around if `wrap`),
    transformed by the 4x4 frame F. Rows whose points coincide become a single pole vertex. Returns the faces."""
    vrows = []
    for row in rows:
        pts = [F @ Vector(p) for p in row]
        if max((p - pts[0]).length for p in pts) < 1e-7:
            v = b.bm.verts.new(pts[0]); vrows.append([v] * len(pts))
        else:
            vrows.append([b.bm.verts.new(p) for p in pts])
    faces = []
    n = len(rows[0])
    b.row_faces = []
    for ra, rb in zip(vrows, vrows[1:]):
        b.row_faces.append([])
        for j in range(n if wrap else n - 1):
            k = (j + 1) % n
            vs = []
            for v in (ra[j], ra[k], rb[k], rb[j]):
                if v not in vs:
                    vs.append(v)
            if len(vs) >= 3:
                try:
                    faces.append(b.bm.faces.new(vs))
                    b.row_faces[-1].append(faces[-1])
                except ValueError:
                    pass
    b._finish(faces, mat)
    return faces


def _ell(phi, hx, front, back):
    """Point on the head ellipse (local frame: X left, Y back) and the outward direction at azimuth phi."""
    by = (back + front) / 2 + (back - front) / 2 * math.sin(phi)
    p = Vector((hx * math.cos(phi), by * math.sin(phi), 0))
    n = Vector((math.cos(phi) / max(hx, 1e-6), math.sin(phi) / max(by, 1e-6), 0)).normalized()
    return p, n


def hard_hat(b, F, dims, shell="car_paint_white", nphi=56):
    """Cap-style safety helmet (EN 397 type look): domed shell with a centre ridge, front peak, side rain gutter,
    closed thickness (outer dome, rim/brim, underside, inner dome). F = head frame (origin skull centre at brow)."""
    gap = .025
    hx, fr, bk, cr = dims["half_x"] + gap, dims["front"] + gap, dims["back"] + gap, dims["crown"] + gap + .004
    zr = .006                                                     # rim height above the brow line
    rows = []
    N = 12
    prof = []                                                     # (radius fraction, z, extra radial m, is_outer)
    for i in range(N + 1):
        t = 1 - i / N
        prof.append((math.cos(t * math.pi / 2) ** .8, zr + (cr - zr) * math.sin(t * math.pi / 2) ** .95, 0.0, True))
    prof += [(1.0, zr - .001, "brim", False), (1.0, zr - .005, "brim", False), (1.0, zr - .007, "brim_in", False), (.965, zr - .003, 0.0, False)]
    for i in range(1, N + 1):
        t = i / N
        prof.append((.93 * math.cos(t * math.pi / 2) ** .8, zr + (cr - .006 - zr) * math.sin(t * math.pi / 2) ** .95, 0.0, False))
    for fr_, z, ext, outer in prof:
        row = []
        for j in range(nphi):
            phi = 2 * math.pi * j / nphi
            p, n = _ell(phi, hx, fr, bk)
            front_w = max(0.0, -math.sin(phi)) ** 2.2
            if ext == "brim":
                e = .0065 + .05 * front_w
            elif ext == "brim_in":
                e = .002 + .044 * front_w
            else:
                e = 0.0
            q = p * fr_ + n * e
            zz = z
            if ext in ("brim", "brim_in"):
                zz -= .012 * front_w                              # peak droops a little
            if outer and fr_ < .9:
                zz += .0045 * math.exp(-(q.x / .011) ** 2) * (1 - fr_) ** .3          # centre ridge
            row.append((q.x, q.y, zz))
        rows.append(row)
    return grid_surface(b, F, rows, shell)


def rescue_helmet(b, F, dims, shell="car_paint_red", band="fabric_reflective_silver", strap_mat="black_plastic", chin=None, nphi=56,
                  person=None):
    """Rescue / technical-rescue helmet: rounded shell lower at the back and sides, short front peak, reflective band,
    closed thickness, chin strap to the chin point `chin` (local coordinates) when given."""
    gap = .024
    hx, fr, bk, cr = dims["half_x"] + gap, dims["front"] + gap, dims["back"] + gap, dims["crown"] + gap + .006

    def rim_z(phi):                                               # +.02 at the front, -.05 at the back and sides
        s = math.sin(phi)
        return .02 - .045 * (1 - max(0.0, -s)) - .01 * max(0.0, s)
    N = 12
    prof = []
    T_OUT = (1, .86, .72, .58, .46, .36, .27, .25, .13, .11, .05, 0)     # band between t .25 and .13 (row pair 7)
    for t in T_OUT:
        prof.append((math.cos(t * math.pi / 2) ** .7, t, True))
    prof += [("lip", 0, False), ("lip2", 0, False)]
    for i in range(1, N + 1):
        prof.append((.92 * math.cos((i / N) * math.pi / 2) ** .7, i / N, False))
    rows = []
    for fr_, t, outer in prof:
        row = []
        for j in range(nphi):
            phi = 2 * math.pi * j / nphi
            p, n = _ell(phi, hx, fr, bk)
            front_w = max(0.0, -math.sin(phi)) ** 3
            zr = rim_z(phi)
            if fr_ == "lip":
                q = p * 1.0 + n * (.006 + .03 * front_w); zz = zr - .004 - .006 * front_w
            elif fr_ == "lip2":
                q = p * .97 + n * (.002 + .022 * front_w); zz = zr - .008 - .006 * front_w
            else:
                q = p * fr_
                top = cr if outer else cr - .007
                zz = zr + (top - zr) * math.sin(t * math.pi / 2) ** .9
            row.append((q.x, q.y, zz))
        rows.append(row)
    faces = grid_surface(b, F, rows, shell)
    ib = b.slot(band)                                             # reflective band: one row of the outer dome
    for f in b.row_faces[T_OUT.index(.25)]:
        f.material_index = ib
    if chin is not None and person is not None:
        # chin strap: from the shell above the ear, down in front of the ear along the jaw and under the chin,
        # draped on the skin (projected onto the body surface)
        hx0 = dims["half_x"]
        pts = []
        for s in (-1, 1):
            side = [Vector((s * (hx - .01), -.012, rim_z(0) + .008)), Vector((s * (hx0 + .004), -.03, -.04)),
                    Vector((s * (hx0 - .012), chin.y + .035, (chin.z - .04) * .75)), Vector((s * .03, chin.y + .012, chin.z - .004))]
            pts.append(side if s < 0 else side[::-1])
        path = pts[0] + [Vector((0, chin.y + .006, chin.z - .008))] + pts[1]
        strap(b, person, [F @ p for p in path], r=.0035, mat=strap_mat, off=.004, samples=3)
    return faces


def peaked_cap(b, F, dims, crown="fabric_cap_white", band_mat="black_plastic", visor="black_plastic", nphi=56):
    """Generic peaked (service-style) cap without any badge: band, flared crown with a raised front, black visor."""
    gap = .012
    hx, fr, bk = dims["half_x"] + gap, dims["front"] + gap, dims["back"] + gap
    z0, z1 = .016, .056                                            # band (on the forehead, ~1.6 cm above the brows)
    rows = []

    def ring(scale, z, front_rise=0.0, ext=0.0):
        row = []
        for j in range(nphi):
            phi = 2 * math.pi * j / nphi
            p, n = _ell(phi, hx, fr, bk)
            fw = max(0.0, -math.sin(phi)) ** 2
            q = p * scale + n * ext
            row.append((q.x, q.y, z + front_rise * fw))
        return row
    band_rows = [ring(1.0, z0), ring(1.0, z1)]
    crown_rows = [ring(1.0, z1), ring(1.04, z1 + .008, .004), ring(1.12, z1 + .02, .012), ring(1.15, z1 + .028, .016),
                  ring(1.12, z1 + .034, .018), ring(.85, z1 + .038, .016), ring(.45, z1 + .04, .01), ring(0.0, z1 + .04, .006)]
    inner_rows = [ring(.97, z1 + .03), ring(.97, z0 + .002), ring(1.0, z0)]
    fb = grid_surface(b, F, band_rows, band_mat)
    fc = grid_surface(b, F, crown_rows, crown)
    fi = grid_surface(b, F, [ring(0.0, z1 + .03)] + inner_rows, band_mat)
    # visor: a thin curved plate in front, angled down ~24 deg
    vrows = []
    M = 9
    for k, (dz, dl) in enumerate(((0.0, 0.0), (-.002, .062), (-.006, .058), (-.004, -.004))):
        row = []
        for j in range(M + 1):
            phi = math.radians(-160 + 140 * j / M)
            p, n = _ell(phi, hx, fr, bk)
            w = math.sin(math.pi * j / M) ** .6
            q = p + n * (dl * w)
            row.append((q.x, q.y, z0 + .001 + dz - .026 * (dl * w / .062)))
        vrows.append(row)
    vrows.append(vrows[0])
    fv = grid_surface(b, F, vrows, visor, wrap=False)
    return fb + fc + fi + fv


def safety_glasses(b, F, eyes_local, lens="glass", frame="black_plastic", temple_x=.072, ear_y=.09):
    """Wraparound safety spectacles in front of both eyes (eye centres given in the head frame)."""
    el, er = eyes_local
    ey = min(el.y, er.y)
    ez = (el.z + er.z) / 2
    n = 16
    rows = []
    for layer, off in (("front", -.03), ("back", -.027)):
        top, bot = [], []
        for j in range(n + 1):
            x = -temple_x + 2 * temple_x * j / n
            y = ey + off + .9 * (x / temple_x) ** 2 * .036
            zt = ez + .024 - .004 * (x / temple_x) ** 2
            zb = ez - .019 + .011 * math.exp(-(x / .014) ** 2) + .004 * (x / temple_x) ** 2
            top.append((x, y, zt)); bot.append((x, y, zb))
        rows.append((top, bot))
    (ft, fb_), (bt, bb) = rows
    faces = grid_surface(b, F, [fb_, ft, bt, bb, fb_], lens, wrap=False)
    # end caps (closing the lens edges at the temples)
    for j in (0, n):
        vs = [b.bm.verts.new(F @ Vector(p)) for p in (fb_[j], ft[j], bt[j], bb[j])]
        f = b.bm.faces.new(vs if j == n else vs[::-1])
        b._finish([f], lens)
    # top frame bar and temples
    b.tube_path([F @ Vector((p[0], p[1] + .0015, p[2] + .002)) for p in ft[::2]], .0022, frame, bend_radius=.01, segments=6)
    for s, j in ((-1, 0), (1, n)):
        p = Vector(ft[j])
        b.tube_path([F @ (p + Vector((0, .002, 0))), F @ Vector((s * (temple_x + .006), ey + ear_y * .5, p.z - .002)),
                     F @ Vector((s * (temple_x + .008), ey + ear_y, p.z - .008)), F @ Vector((s * (temple_x + .004), ey + ear_y + .018, p.z - .03))],
                    .0024, frame, bend_radius=.012, segments=6)
    return faces


def tablet(b, M, w=.235, h=.165, t=.019):
    """Rugged inspection tablet: plastic body, rubber corner bumpers, glass screen. M = frame (X across, Y up the
    screen, Z out of the screen), origin at the body centre."""
    with b.frame(M):
        b.box((0, 0, 0), (w, h, t), "black_plastic", bevel=.004)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.box((sx * (w / 2 - .012), sy * (h / 2 - .012), 0), (.03, .03, t + .004), "rubber", bevel=.006)
        b.box((0, .004, t / 2 + .0006), (w - .03, h - .036, .0014), "glass")
        b.box((0, -h / 2 + .011, t / 2 + .0004), (.03, .006, .001), "rubber")        # home key
        b.cylinder((w / 2 - .03, h / 2 - .01, -t / 2 - .001), (w / 2 - .03, h / 2 - .01, -t / 2 - .003), .007, "glass", segments=12)  # camera


def radio(b, M, mat="black_plastic"):
    """Hand-held radio with antenna, knob and belt clip; M frame: X across, Y up, Z out of the front; origin at the
    back face centre (the clip side, which touches the chest)."""
    with b.frame(M):
        b.box((0, 0, .019), (.056, .11, .034), mat, bevel=.005)
        b.box((0, -.012, .0365), (.04, .05, .002), "rubber", bevel=.001)                      # keypad / speaker grille
        b.cylinder((.016, .055, .02), (.016, .14, .02), .0045, "rubber", segments=10)          # stubby antenna
        b.cylinder((-.012, .055, .02), (-.012, .07, .02), .0065, mat, segments=12)             # channel knob
        b.box((0, .01, .001), (.03, .06, .004), "brushed_steel", bevel=.001)                    # clip


def world_dir(rig, v):
    return (rig.matrix_world.to_3x3().normalized() @ Vector(v)).normalized()


def hand_frame_world(rig, side):
    w, fdir, n, across = hand_frame(rig, side)
    return rig.matrix_world @ w, world_dir(rig, fdir), world_dir(rig, n), world_dir(rig, across)


# ------------------------------------------------------------------------------------------------ previews and finishing

def kit_materials(obj_or_names):
    """Viewport colours of the kit's texture-set materials = mean base colour from <id>.json (flat previews)."""
    names = obj_or_names if isinstance(obj_or_names, (list, tuple, set)) else [m.name for m in obj_or_names.data.materials]
    for n in names:
        js = os.path.join(MATS, n, n + ".json")
        m = bpy.data.materials.get(n)
        if m is None or not os.path.exists(js):
            continue
        c = json.load(open(js)).get("mean_base_colour_srgb")
        if c is None or not n.startswith(("skin_", "hair_", "fabric_", "eye_")):
            continue
        if n.startswith("eye_"):
            c = (.33, .26, .22)                                   # flat previews: read the iris, not the sclera
        lin = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
        m.diffuse_color = (*lin, 1)
        m.roughness = .7


def textured_previews(out_dir, asset_id, objects, views, size=(1000, 1250)):
    """Workbench previews with the kit's BaseColor textures on screen (development aid, never evidence).
    Library materials show their flat preview colour. Writes <asset_id>_tex_<name>.png."""
    sc = bpy.context.scene
    for m in bpy.data.materials:
        js = os.path.join(MATS, m.name, m.name + "_BaseColor.png")
        if os.path.exists(js) and m.name.startswith(("skin_", "hair_", "fabric_", "eye_")):
            m.use_nodes = True
            nt = m.node_tree
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(js, check_existing=True)
            nt.nodes.active = t
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.show_shadows = True; sc.display.shading.show_cavity = True; sc.display.shading.cavity_type = "BOTH"
    sc.render.resolution_x, sc.render.resolution_y = size
    if sc.world is None:
        sc.world = bpy.data.worlds.new("preview_world")
    sc.world.color = (.58, .64, .7)
    hidden = []
    for o in objects:
        if o.name.endswith(("_LOD1", "_LOD2", "_COL")) and not o.hide_render:
            o.hide_render = True; hidden.append(o)
    cam = bpy.data.objects.new("tex_cam", bpy.data.cameras.new("tex_cam"))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.clip_start = .02
    gm = bpy.data.meshes.new("tex_ground"); e = 20
    gm.from_pydata([(-e, -e, -.001), (e, -e, -.001), (e, e, -.001), (-e, e, -.001)], [], [(0, 1, 2, 3)])
    gmat = bpy.data.materials.new("tex_ground"); gmat.diffuse_color = (.5, .47, .42, 1)
    gm.materials.append(gmat)
    ground = bpy.data.objects.new("tex_ground", gm); sc.collection.objects.link(ground)
    paths = []
    for name, loc, look, lens in views:
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        p = os.path.join(str(out_dir), "%s_tex_%s.png" % (asset_id, name))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    bpy.data.objects.remove(cam); bpy.data.objects.remove(ground); bpy.data.meshes.remove(gm); bpy.data.materials.remove(gmat)
    for o in hidden:
        o.hide_render = False
    return paths


def standard_views(top, facing=(0, -1, 0), centre=(0, -.05)):
    """Preview cameras for a person facing `facing`: full body 3/4 front, robot camera height (1.25 m) from 4 m,
    back 3/4, and close-ups of the head/PPE and of the torso/hands."""
    f = Vector(facing).normalized(); side = Vector((-f.y, f.x, 0))
    c = Vector((centre[0], centre[1], 0))
    mid = c + Vector((0, 0, top * .52))
    return [("full_front", c + f * 3.2 + side * 1.3 + Vector((0, 0, 1.45)), mid, 50),
            ("robot_4m", c + f * 3.85 - side * 1.1 + Vector((0, 0, 1.25)), c + Vector((0, 0, .95)), 35),
            ("full_back", c - f * 3.0 - side * 1.6 + Vector((0, 0, 1.6)), mid, 50),
            ("close_head", c + f * 1.05 + side * .4 + Vector((0, 0, top - .02)), c + f * .08 + Vector((0, 0, top - .2)), 55),
            ("close_torso", c + f * 1.6 - side * .7 + Vector((0, 0, 1.25)), c + Vector((0, 0, 1.05)), 50)]


def cleanup(keep):
    """Remove everything except the objects in `keep` (armature, base mesh, temp objects) before export."""
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)


# ------------------------------------------------------------------------------------------------ standard garment edits

def upper_verts(obj, split_z):
    """Vertex ids of the garment islands that reach above split_z (the shirt / jacket part)."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    out = set()
    for comp in islands(bm):
        if max(v.co.z for f in comp for v in f.verts) > split_z:
            out.update(v.index for f in comp for v in f.verts)
    bm.free()
    return out


def add_vest(p, suit, hem=.045, out=.012, clear=.009, smooth=8, bands=(-.02, .13), brace_x=.095, band_hw=.024,
             mat="fabric_hivis_yellow"):
    """Hi-vis vest over the shirt part of the garment: torso faces (no sleeves, no collar) from `hem` below the waist
    to the neck base, two horizontal reflective bands (heights relative to the spine03 joint) and two shoulder braces."""
    J, core = p.J, p.core
    arm = bone_share(core, p.Ws, ARM_BONES)
    neck = bone_share(core, p.Ws, NECK_BONES)
    shirt = upper_verts(suit, J["spine01____head"].z)
    zb = J["spine05____tail"].z - hem
    zt = J["neck01____head"].z - .005
    nv = len(p.Ws)

    def select(c, vids):
        if any(v >= nv or v not in shirt for v in vids):
            return False
        return zb < c.z < zt and max(arm[v] for v in vids) < .35 and max(neck[v] for v in vids) < .25
    make_vest(suit, core, p.Ws, select, out=out, clear=clear, smooth=smooth, mat=mat)
    vi = mat_index(suit, mat)
    zc = J["spine03____head"].z
    hb = [(Vector((0, 0, zc + dz)), Vector((0, 0, 1)), band_hw, lambda f, vi=vi: f.material_index == vi) for dz in bands]
    if brace_x:
        ztop = zc + max(bands) + band_hw + .005
        for sx in (-1, 1):
            hb.append((Vector((sx * brace_x, 0, 0)), Vector((1, 0, 0)), band_hw,
                       lambda f, vi=vi, ztop=ztop: f.material_index == vi and f.calc_center_median().z > ztop))
    cut_bands(suit, hb, p.band_mat)


def limb_bands(p, suit, garment_mats, legs=(.30, .41), arms=((.5, .55),), torso=(), hw=.024):
    """Reflective bands around the lower legs (heights above the soles), the arms (fraction along the upper arm and the
    forearm; None skips) and the torso (heights relative to the spine03 joint) of the garment (rest pose)."""
    J = p.J
    names = [m.name for m in suit.data.materials]
    gm = {names.index(m) for m in garment_mats if m in names}
    ground = min(v.co.z for v in suit.data.vertices)
    knee = J["lowerleg01.L____head"].z
    arm_share = bone_share(p.core, p.Ws, ARM_BONES)
    out = []
    for h in legs:
        out.append((Vector((0, 0, ground + h)), Vector((0, 0, 1)), hw,
                    lambda f: f.material_index in gm and f.calc_center_median().z < knee - .05))
    for s in "LR":
        for (a, b), t in zip((("upperarm02.%s____head", "lowerarm01.%s____head"), ("lowerarm01.%s____head", "lowerarm02.%s____tail")),
                             arms[0] if arms else (None, None)):
            if t is None:
                continue
            pa, pb = J[a % s], J[b % s]
            axis = (pb - pa).normalized()

            def flt(f, pa=pa, pb=pb, axis=axis):
                c = f.calc_center_median()
                d = c - pa
                al = d.dot(axis)
                return f.material_index in gm and 0 < al < (pb - pa).length and (d - axis * al).length < .09
            out.append((pa + (pb - pa) * t, axis, hw * .92, flt))
    zc = J["spine03____head"].z
    nv = len(p.Ws)
    for dz in torso:
        def tf(f):
            if f.material_index not in gm:
                return False
            vs = [v.index for v in f.verts]
            return all(v < nv and arm_share[v] < .3 for v in vs)
        out.append((Vector((0, 0, zc + dz)), Vector((0, 0, 1)), hw, tf))
    cut_bands(suit, out, p.band_mat)


# ------------------------------------------------------------------------------------------------ mounting on the body surface

def body_tree(person):
    if getattr(person, "_tree", None) is None:
        bm = bmesh.new(); bm.from_mesh(person.obj.data)
        person._tree = BVHTree.FromBMesh(bm)
        bm.free()
    return person._tree


def mount_frame(person, origin, direction, up=(0, 0, 1)):
    """Frame on the outer body/garment surface hit by a ray: Z = surface normal (outwards), Y = `up` projected,
    X = Y x Z; origin on the surface. Returns (4x4, hit) or (None, None)."""
    tree = body_tree(person)
    loc, n, i, d = tree.ray_cast(Vector(origin), Vector(direction).normalized(), 2.0)
    if loc is None:
        return None, None
    if n.dot(Vector(direction)) > 0:
        n = -n
    z = n.normalized()
    y = (Vector(up) - z * z.dot(Vector(up))).normalized()
    x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = loc
    return M, loc


def on_surface(person, p, off=.006, iters=2):
    """Project a point onto the outer body surface (nearest point) and lift it by `off` along the normal."""
    tree = body_tree(person)
    q = Vector(p)
    for _ in range(iters):
        loc, n, i, d = tree.find_nearest(q)
        if loc is None:
            return q
        q = loc + n.normalized() * off
    return q


def strap(b, person, pts, r=.011, mat="black_plastic", off=.014, samples=4):
    """A strap draped over the body: control points are densified, projected onto the surface and swept as a tube."""
    pts = [Vector(p) for p in pts]
    dense = []
    for a, c in zip(pts, pts[1:]):
        for k in range(samples):
            dense.append(a.lerp(c, k / samples))
    dense.append(pts[-1])
    proj = [on_surface(person, p, off=off) for p in dense]
    b.sweep(proj, r, mat, segments=8)


def scba(b, person, cyl_mat="painted_steel_yellow"):
    """Self-contained breathing apparatus on the back: moulded backplate, 6.8 l composite cylinder (valve down),
    pressure reducer, hose to the left shoulder strap, two shoulder straps and a waist belt section."""
    J = {k: person.M @ v for k, v in person.J.items()}
    zc = J["spine03____head"].z
    sh = J["spine01____head"].z
    M, loc = mount_frame(person, (0, .8, (zc + sh) / 2), (0, -1, 0))
    if M is None:
        raise RuntimeError("scba: back surface not found")
    z_out = Vector(M.col[2][:3])                  # out of the back (+Y-ish)
    up = Vector((0, 0, 1))
    side = up.cross(z_out).normalized()
    c0 = loc + z_out * .028
    with b.frame(M):
        b.box((0, -.02, .012), (.27, .5, .022), "black_plastic", bevel=.008)                  # backplate
        b.box((0, -.25, .03), (.3, .05, .05), "black_plastic", bevel=.012)                    # lumbar pad / belt mount
    # cylinder (valve down), axis vertical, behind the plate
    cc = loc + z_out * (.025 + .085)
    top, bot = cc + up * .23, cc - up * .25
    b.cylinder(bot, top, .082, cyl_mat, segments=28, caps=False)
    for prof, base, ax in (([(.082, 0), (.07, .035), (.04, .06), (.02, .07), (0, .072)], top, (0, 0, 1)),
                           ([(.082, 0), (.06, .03), (.03, .045), (0, .046)], bot, (0, 0, -1))):
        P.planar_uv_along(b, b.lathe(prof, cyl_mat, segments=28, base=base, axis=ax), ax)   # domes: no pole stretch
    b.cylinder(bot - up * .045, bot - up * .085, .018, "brushed_steel", segments=12)        # valve
    b.cylinder(bot - up * .07 - side * .0, bot - up * .07 - side * .05, .008, "brushed_steel", segments=8)   # handwheel spindle
    b.cylinder(bot - up * .07 - side * .05, bot - up * .07 - side * .06, .022, "black_plastic", segments=16)  # handwheel
    for s in (-1, 1):                                                                        # cylinder bands
        b.torus(cc + up * s * .12, (0, 0, 1), .086, .006, "black_plastic", segments=28, segments2=6)
    # reducer and hose: from the valve, along the plate, over the left shoulder
    red = loc + z_out * .02 - up * .26 + side * .07
    b.box(red, (.05, .04, .06), "brushed_steel", bevel=.006)
    strap(b, person, [red + up * .03, loc + side * .12 + up * .1, J["clavicle.L____tail"] + Vector((0, 0, .06)),
                      J["clavicle.L____tail"] + Vector((-.02, -.15, -.05))], r=.007, mat="rubber", off=.03)
    # shoulder straps: from the plate top over the shoulders down the chest, and the waist belt
    for s, n in ((1, "L"), (-1, "R")):
        st = loc + up * .22 + side * s * .08 + z_out * .02
        cl = J["clavicle.%s____tail" % n]
        strap(b, person, [st, Vector((cl.x * .75, cl.y + .05, cl.z + .07)), Vector((cl.x * .8, cl.y - .12, cl.z - .02)),
                          Vector((cl.x * .78, cl.y - .14, zc + .02)), Vector((cl.x * .9, cl.y - .06, zc - .12))], r=.015, off=.018)
    hip = J["spine05____tail"].z - .02
    ring = [Vector((.2 * math.cos(a), J["spine05____tail"].y + .1 * math.sin(a), hip)) for a in [math.radians(x) for x in range(20, 161, 20)]]
    strap(b, person, ring, r=.014, off=.02)
