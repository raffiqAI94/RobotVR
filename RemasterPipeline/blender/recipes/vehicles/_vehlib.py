"""Vehicle kit for recipes/vehicles (TatweerXR UAE remaster): lofted car bodies, greenhouses, wheels, lamps, liveries.

All geometry is generated from parameters (no downloads, no randomness). Axes follow the upgrade-in-place convention of
the Police heroes: Blender +X = original local +x (vehicle FRONT), +Y = original local +z (vehicle LEFT side),
+Z = up, z 0 = ground (tyre contact patches are flattened onto z 0).

Building blocks
  * Curve: monotone cubic (PCHIP) profile through keys, used for every side-view / plan-view profile.
  * Body: the lower body as a loft of vertical cross-sections along X. Stations are sampled by arc length along the
    plan outline, so the rounded nose and tail close the loft (the end sections collapse onto the centre line).
    Each half-section runs underside centre -> rocker -> side (t 0..1) -> shoulder roll -> deck (bonnet/boot) to the
    centre, or, in the cabin, door top -> inner door panel -> cabin floor. The result is one closed manifold shell.
    Wheel arches: section points below the arch circle are clamped onto it (wheel-well tunnel + inner wall).
    Panel gaps: groove stations / rows (pushed 4-5 mm in, black). Lamps and grilles: recessed regions in
    (outline sigma, section parameter) space with closed glass lens slabs. Paint bands: region rules.
  * Greenhouse: closed thick shell (outer skin, inner headliner/pillar trim, window jambs, base strip, roof cap)
    lofted from a base outline on the belt to the roof edge, then roof rings to a crown. Windows are holes in the
    shell filled with closed 4 mm glass slabs (single-sided glass in Unity shows only the outer face from outside).
  * wheel(): tyre with sidewall bulge, circumferential grooves and shoulder blocks (contact patch flattened), alloy
    or steel rim with spokes, hub cap, nuts, brake disc and calliper.
  * text(): Latin geometry text (DejaVu Sans Bold, extruded) for call signs and plates. Never Arabic.
  * livery(): closed 1 mm slab conforming to the body side, front face UV 0..1 (u left -> right as read,
    v bottom -> top) for the rendered sign faces ("sign.<TEX>").

Closed solids are used for every part whose orientation matters: rlib.Builder.build() recalculates normals per
connected region, and a single open quad can come out flipped.
"""
import math, bisect
import bpy, bmesh
from mathutils import Vector, Matrix
import rlib
import parts as P

V = Vector
BLK, GLASS, RUB, CHROME, RED, EMI, GREY, GALV = ("black_plastic", "glass", "rubber", "brushed_steel", "vehicle_taillight_red",
                                                 "emissive_white", "painted_steel_grey", "galvanized_steel")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def smooth(a, b, x):
    """Smoothstep from a to b (b may be < a)."""
    if b == a:
        return 1.0 if x >= b else 0.0
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


class Curve:
    """Monotone cubic Hermite (PCHIP) through keys [(x, y), ...]; constant outside the key range."""

    def __init__(self, keys):
        keys = sorted(keys)
        self.x = [float(k[0]) for k in keys]
        self.y = [float(k[1]) for k in keys]
        n = len(keys)
        self.m = [0.0] * n
        if n < 2:
            return
        h = [self.x[i + 1] - self.x[i] for i in range(n - 1)]
        d = [(self.y[i + 1] - self.y[i]) / h[i] for i in range(n - 1)]
        m = [0.0] * n
        m[0], m[-1] = d[0], d[-1]
        for i in range(1, n - 1):
            if d[i - 1] * d[i] <= 0:
                m[i] = 0.0
            else:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
        for i in (0, n - 1):            # keep the end slopes from overshooting
            dd = d[0] if i == 0 else d[-1]
            if m[i] * dd <= 0:
                m[i] = 0.0
            elif abs(m[i]) > 3 * abs(dd):
                m[i] = 3 * dd
        self.m = m

    def __call__(self, x):
        xs, ys = self.x, self.y
        if len(xs) == 1 or x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = bisect.bisect_right(xs, x) - 1
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * self.m[i] + (-2 * t3 + 3 * t2) * ys[i + 1]
                + (t3 - t2) * h * self.m[i + 1])


def C(keys):
    return keys if callable(keys) else Curve(keys)


# ------------------------------------------------------------------------------------------------------ mesh helpers

def finish_groups(b, groups, uv_done=False):
    """Assign materials (and metric box UVs) to faces grouped {mat: [faces]}; deterministic order."""
    for mat in sorted(groups):
        b._finish(groups[mat], mat, uv_done=uv_done)


def quad(bm, a, b_, c, d):
    try:
        return bm.faces.new((a, b_, c, d))
    except ValueError:
        return None


def loft_rings(b, rings, mat, caps=(True, True), closed=True, mats=None):
    """Loft through rings of points (same count). closed: rings are loops. caps close the first/last ring with fans.
    mats: optional function(ring_index, segment_index) -> material."""
    bm = b.bm
    vr = [[bm.verts.new(V(p)) for p in r] for r in rings]
    n = len(rings[0])
    groups = {}
    for k in range(len(vr) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            f = quad(bm, vr[k][i], vr[k][j], vr[k + 1][j], vr[k + 1][i])
            if f:
                groups.setdefault(mats(k, i) if mats else mat, []).append(f)
    for ring, on, flip in ((vr[0], caps[0], True), (vr[-1], caps[1], False)):
        if not on or not closed:
            continue
        c = bm.verts.new(sum((v.co for v in ring), V()) / len(ring))
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((ring[j], ring[i], c) if flip else (ring[i], ring[j], c))
                groups.setdefault(mat, []).append(f)
            except ValueError:
                pass
    finish_groups(b, groups)
    return vr


def rrect(cx, cy, hx, hy, r, seg=4):
    """Rounded rectangle (CCW) in a plane, as (u, v) tuples."""
    r = max(1e-4, min(r, hx - 1e-4, hy - 1e-4))
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oy = cx + sx * (hx - r), cy + sy * (hy - r)
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def rbox(b, centre, size, mat, r=None, seg=3, frame=None):
    """Rounded box (all vertical edges rounded with radius r, top/bottom rounded by a small roll): lofted along local Z.
    centre/size in the local frame `frame` (4x4) if given."""
    sx, sy, sz = size
    r = r if r is not None else min(sx, sy) * .2
    e = min(r, sz * .3)
    cx, cy, cz = centre
    rings = []
    for z, ins in ((-sz / 2, e), (-sz / 2 + e * .3, e * .3), (-sz / 2 + e, 0), (sz / 2 - e, 0), (sz / 2 - e * .3, e * .3), (sz / 2, e)):
        hx, hy = max(sx / 2 - ins, 1e-3), max(sy / 2 - ins, 1e-3)
        rings.append([(u, v, cz + z) for u, v in rrect(cx, cy, hx, hy, max(r - ins, 1e-3), seg)])
    if frame is not None:
        M = Matrix(frame)
        rings = [[M @ V(p) for p in ring] for ring in rings]
    return loft_rings(b, rings, mat)


def absorb_mesh(b, me, matrix, mat_names, uv=False):
    """Append a Blender mesh (transformed by matrix) into the builder; mat_names[i] = slot name for material index i."""
    bm2 = bmesh.new()
    bm2.from_mesh(me)
    bm2.transform(Matrix(matrix))
    vmap = {v: b.bm.verts.new(v.co) for v in bm2.verts}
    groups = {}
    for f in bm2.faces:
        try:
            nf = b.bm.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            continue
        groups.setdefault(mat_names[min(f.material_index, len(mat_names) - 1)], []).append(nf)
    bm2.free()
    finish_groups(b, groups)


def text(b, s, size, matrix, mat, depth=.002, align="CENTER", res=3):
    """Extruded Latin text (DejaVu Sans Bold). size = em size (cap height ~0.73 em). The text lies in the local XY
    plane (reads along +X, tops +Y), extruded from local z 0 to `depth` (towards +Z); matrix places it.
    Returns the (width, cap height) in metres."""
    font = bpy.data.fonts.load(FONT, check_existing=True)
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = s
    cu.font = font
    cu.size = size
    cu.extrude = depth / 2
    cu.align_x = align
    cu.align_y = "BOTTOM_BASELINE"
    cu.resolution_u = res
    cu.fill_mode = "BOTH"
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    w, hgt = (max(xs) - min(xs), max(ys) - min(ys)) if xs else (0, 0)
    # centre vertically on the cap height, keep z from 0 to depth
    off = Matrix.Translation((0, -(max(ys) + min(ys)) / 2 if ys else 0, depth / 2))
    absorb_mesh(b, me, Matrix(matrix) @ off, [mat])
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return w, hgt


def text_frame(origin, right, up):
    """Matrix for text(): local X -> `right` (reading direction), local Y -> `up`, local Z -> right x up (outwards)."""
    r = V(right).normalized(); u = V(up)
    u = (u - r * u.dot(r)).normalized()
    n = r.cross(u)
    M = Matrix((r, u, n)).transposed().to_4x4()
    M.translation = V(origin)
    return M


def slab_grid(b, grid, normals, t0, t1, mat_front, mat_back=None, mat_edge=None, uv_front=None):
    """Closed slab from a 2D grid of points (rows x cols) offset along per-vertex normals: front skin at +t1, back at
    +t0 (t1 > t0), joined by edge walls. uv_front(r, c) -> (u, v) explicit UVs for the front skin (else metric)."""
    bm = b.bm
    R, Cn = len(grid), len(grid[0])
    F = [[bm.verts.new(V(grid[r][c]) + V(normals[r][c]) * t1) for c in range(Cn)] for r in range(R)]
    B = [[bm.verts.new(V(grid[r][c]) + V(normals[r][c]) * t0) for c in range(Cn)] for r in range(R)]
    front, back, edge = [], [], []
    for r in range(R - 1):
        for c in range(Cn - 1):
            f = quad(bm, F[r][c], F[r][c + 1], F[r + 1][c + 1], F[r + 1][c])
            if f:
                front.append(f)
                if uv_front:
                    for loop, (rr, cc) in zip(f.loops, ((r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c))):
                        loop[b.uv].uv = uv_front(rr, cc)
            f = quad(bm, B[r][c], B[r + 1][c], B[r + 1][c + 1], B[r][c + 1])
            if f:
                back.append(f)
    ring = [(0, c) for c in range(Cn)] + [(r, Cn - 1) for r in range(1, R)] + [(R - 1, c) for c in range(Cn - 2, -1, -1)] + \
           [(r, 0) for r in range(R - 2, 0, -1)]
    for k in range(len(ring)):
        a, c_ = ring[k], ring[(k + 1) % len(ring)]
        f = quad(bm, F[a[0]][a[1]], B[a[0]][a[1]], B[c_[0]][c_[1]], F[c_[0]][c_[1]])
        if f:
            edge.append(f)
    b._finish(front, mat_front, uv_done=uv_front is not None)
    b._finish(back, mat_back or mat_front)
    b._finish(edge, mat_edge or mat_back or mat_front)
    return front


# ------------------------------------------------------------------------------------------------------ lower body

class Body:
    """Lofted lower body (see module docstring). Profiles are Curves over x (or callables).
    x_f/x_r: nose/tail extremes at the plan outline; W: max half-width; zs: shoulder (top of side) height; zt: deck
    centre height (bonnet/boot crown); zb: bottom of the side (rocker / bumper bottom); zu: underside;
    side: half-width factor over side t (0 bottom, 1 shoulder); taper: plan half-width factor over x.
    cabin = (x0, x1): open-top cabin (door tops, inner panels, floor z_in) between x0 < x < x1.
    wheels: [(xw, zw, R_arch, drop)] arch circles (centre lowered by drop, radius R_arch + drop).
    nose / tail = (L, z_ref, a_up, z_up, a_dn, z_dn): side-view shear of the end (set-back above/below z_ref)."""

    def __init__(self, x_f, x_r, W, zs, zt, zb, zu, side, taper=None, Lf=.42, pf=2.4, Lr=.36, pr=2.6, r_sh=.03,
                 cabin=None, z_in=.42, wheels=(), y_in=.62, nose=None, tail=None, step=.05, fine=.03, face_step=.04,
                 t_rows=(), u_rows=(), n_d=10, f_u=(0, .35, .8), paint="car_paint_white", inner=BLK, arch_margin=.03,
                 arch_flare=.008):
        self.x_f, self.x_r, self.W = x_f, x_r, W
        self.zs, self.zt, self.zb, self.zu, self.side = C(zs), C(zt), C(zb), C(zu), C(side)
        self.taper = C(taper) if taper else (lambda x: 1.0)
        self.Lf, self.pf, self.Lr, self.pr, self.r_sh = Lf, pf, Lr, pr, r_sh
        self.cabin, self.z_in, self.wheels, self.y_in = cabin, z_in, list(wheels), y_in
        self.nose, self.tail = nose, tail
        self.step, self.fine, self.face_step = step, fine, face_step
        self.t_rows, self.u_rows, self.n_d, self.f_u = list(t_rows), list(u_rows), n_d, list(f_u)
        self.paint, self.inner = paint, inner
        self.arch_margin, self.arch_flare = arch_margin, arch_flare
        self.tip_w = .003
        self.rules = []          # material rules
        self.grooves = []        # panel gaps
        self.recesses = []       # lamps / grilles
        self.forced_x, self.forced_sigma = [], []
        self._outline()

    # --- plan outline
    def half_width(self, x):
        g = self.taper(x)
        if x > self.x_f - self.Lf:
            q = min((x - (self.x_f - self.Lf)) / self.Lf, 1.0)
            g *= max(0.0, 1 - q ** self.pf) ** (1 / self.pf)
        if x < self.x_r + self.Lr:
            q = min(((self.x_r + self.Lr) - x) / self.Lr, 1.0)
            g *= max(0.0, 1 - q ** self.pr) ** (1 / self.pr)
        return self.W * g

    def _outline(self):
        n = 6000
        self._xs = [self.x_f - (self.x_f - self.x_r) * k / n for k in range(n + 1)]
        ws = [self.half_width(x) for x in self._xs]
        sig = [0.0]
        for k in range(n):
            sig.append(sig[-1] + math.hypot(self._xs[k + 1] - self._xs[k], ws[k + 1] - ws[k]))
        self._sig = sig
        self.total = sig[-1]

    def x_of_sigma(self, s):
        k = min(max(bisect.bisect_right(self._sig, s) - 1, 0), len(self._sig) - 2)
        t = (s - self._sig[k]) / max(self._sig[k + 1] - self._sig[k], 1e-12)
        return lerp(self._xs[k], self._xs[k + 1], min(max(t, 0), 1))

    def sigma_of_x(self, x):
        xs = self._xs                       # descending
        k = 0
        lo, hi = 0, len(xs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] > x:
                lo = mid
            else:
                hi = mid
        k = lo
        t = (xs[k] - x) / max(xs[k] - xs[k + 1], 1e-12)
        return lerp(self._sig[k], self._sig[k + 1], min(max(t, 0), 1))

    # --- user API: features
    def rule(self, mat, portion, p=(-1e9, 1e9), x=None, sigma=None, mode=None, force=True):
        """Faces of `portion` ('U', 'L' roll-bottom, 'S' side t, 'R' roll, 'D' deck u) with section parameter in p and
        station x (or outline sigma) in range get `mat`. Later rules win. force: add boundary stations/rows."""
        self.rules.append(dict(mat=mat, portion=portion, p=p, x=x, sigma=sigma, mode=mode))
        if force:
            self._force(portion, p, x, sigma)

    def _force(self, portion, p, x, sigma):
        if portion == "S":
            self.t_rows += [v for v in p if 0 < v < 1]
        if portion == "D":
            self.u_rows += [v for v in p if 0 < v < 1]
        if x:
            self.forced_x += [v for v in x if self.x_r < v < self.x_f]
        if sigma:
            self.forced_sigma += [v for v in sigma if 0 < v < self.total]

    def groove_station(self, x, t=(0, 1), depth=.005, half=.003, portion="S"):
        """Vertical panel gap at x across side t-range."""
        self.grooves.append(dict(kind="station", x=x, p=t, depth=depth, half=half, portion=portion))
        self.forced_x += [x - half, x, x + half]
        if portion == "S":
            self.t_rows += [v for v in t if 0 < v < 1]

    def groove_row(self, portion, p, x=(-1e9, 1e9), depth=.005, half=.003, dp=None):
        """Horizontal gap along a section row (portion 'S' at t=p or 'D' at u=p) for stations with x in range."""
        dp = dp if dp is not None else (half / .6 if portion == "S" else half / .7)
        self.grooves.append(dict(kind="row", portion=portion, p=p, dp=dp, x=x, depth=depth))
        rows = [p - dp, p, p + dp]
        if portion == "S":
            self.t_rows += rows
        else:
            self.u_rows += rows
        self.forced_x += [v for v in x if self.x_r < v < self.x_f]

    def recess(self, sigma, p, depth=.022, mat=BLK, lens=GLASS, portion="S", bands=(), modules=()):
        """Lamp / grille / intake: faces in (sigma range, portion p range) pushed `depth` inwards (boundary stays),
        material `mat`; bands = [(mat, (p0, p1)), ...] inside; lens: closed lens slab over the region (or None).
        modules: [(sigma, p, radius, mat)] projector cylinders standing in the recess."""
        self.recesses.append(dict(sigma=sigma, p=p, depth=depth, mat=mat, lens=lens, portion=portion, bands=bands, modules=modules))
        self._force(portion, p, None, sigma)
        for m, pp in bands:
            self._force(portion, pp, None, None)

    # --- profiles
    def arch_z(self, x):
        """(arch edge height, remap limit) at x, or (None, None) outside the arches."""
        za = zl = None
        for xw, zw, R, drop in self.wheels:
            Rr = R + drop
            dx = x - xw
            if abs(dx) < Rr:
                z = zw - drop + math.sqrt(Rr * Rr - dx * dx)
                if za is None or z > za:
                    za, zl = z, zw + R + self.arch_margin
        return za, zl

    def is_cabin(self, x):
        return bool(self.cabin) and self.cabin[0] < x < self.cabin[1]

    def deform(self, x, y, z):
        if self.nose:
            L, zr, au, zu_, ad, zd = self.nose
            w = smooth(self.x_f - L, self.x_f, x)
            if w > 0:
                x -= (au * smooth(zr, zu_, z) + ad * smooth(zr, zd, z)) * w
        if self.tail:
            L, zr, au, zu_, ad, zd = self.tail
            w = smooth(self.x_r + L, self.x_r, x)
            if w > 0:
                x += (au * smooth(zr, zu_, z) + ad * smooth(zr, zd, z)) * w
        return x, y, z

    def labels(self):
        """Semantic section samples: list of (portion, param)."""
        out = [("U", f) for f in self.fu_all]
        out += [("L", a) for a in (1 / 3, 2 / 3)]
        out += [("S", t) for t in self.ts]
        out += [("R", a) for a in (22.5, 45, 67.5, 90)]
        out += [("D", u) for u in self.us]
        return out

    def section(self, x, Wst):
        zs, zt, zb, zu = self.zs(x), self.zt(x), self.zb(x), self.zu(x)
        out = [(f * Wst if f < 1e8 else 0.0, zu) for f in self.fu_all]
        ya, yb = self.f_u[-1] * Wst, Wst * self.side(0)
        for a in (1 / 3, 2 / 3):
            out.append((ya + (yb - ya) * math.sin(a * math.pi / 2), zu + (zb - zu) * (1 - math.cos(a * math.pi / 2))))
        for t in self.ts:
            out.append((Wst * self.side(t), zb + (zs - zb) * t))
        ys1 = Wst * self.side(1)
        r = min(self.r_sh, .45 * ys1)
        for a in (22.5, 45, 67.5, 90):
            ar = math.radians(a)
            out.append((ys1 - r * (1 - math.cos(ar)), zs + r * math.sin(ar)))
        y0, zbelt = ys1 - r, zs + r
        if not self.is_cabin(x):
            for u in self.us:
                out.append((y0 * (1 - u), zbelt + (zt - zbelt) * (1 - (1 - u) ** 2)))
        else:
            nd = len(self.us)
            n_down = max(2, nd // 2)
            n_floor = nd - 1 - n_down
            out.append((max(y0 - .03, 0), zbelt))
            for k in range(1, n_down + 1):
                q = k / n_down
                out.append((max(y0 - .05 - .03 * q, 0), zbelt - .02 - (zbelt - .02 - self.z_in) * q))
            yf = max(y0 - .08, 0)
            for k in range(1, n_floor + 1):
                out.append((yf * (1 - k / n_floor), self.z_in))
        return out, (zs, zt, zb, zu, y0, zbelt)

    # --- build
    def build(self, b):
        ts = sorted(set([0.0, 1.0] + [round(t, 6) for t in self.t_rows]))
        self.ts = [ts[0]]
        for t in ts[1:]:
            if t - self.ts[-1] > .0035:
                self.ts.append(t)
        us = sorted(set([round(u, 6) for u in self.u_rows] + [round(k / self.n_d, 6) for k in range(1, self.n_d + 1)]))
        self.us = [u for u in us if 0 < u <= 1]
        fin = self.y_in / self.W
        self.fu_all = sorted(set(self.f_u + [fin, fin + .006 / self.W]))
        labels = self.labels()
        self.lab = labels
        # stations
        ss, s = [], 0.0
        while s < self.total - 1e-6:
            ss.append(s)
            x = self.x_of_sigma(s)
            w = self.half_width(x)
            if w < .9 * self.W * self.taper(x):
                st = self.face_step
            elif any(abs(x - xw) < R + drop + .08 for xw, zw, R, drop in self.wheels):
                st = self.fine
            else:
                st = self.step
            s += st
        ss.append(self.total)
        forced = sorted(set([round(self.sigma_of_x(x), 7) for x in self.forced_x] + [round(v, 7) for v in self.forced_sigma]))
        if self.cabin:
            for xc in self.cabin:
                forced += [round(self.sigma_of_x(xc - .002), 7), round(self.sigma_of_x(xc + .002), 7)]
        forced = sorted(set(forced))
        keep = [v for v in ss if all(abs(v - f) > .008 for f in forced)]
        self.S = sorted(set(keep + forced))
        if self.S[0] > 0:
            self.S.insert(0, 0.0)
        # points
        G, base, clamp, meta = [], [], [], []
        for s in self.S:
            x = self.x_of_sigma(s)
            # the end stations keep a 3 mm half-width and are closed by a strip (below): collapsing them onto the
            # centre line made degenerate faces at the nose/tail tip, which can flip Blender's normal recalculation
            Wst = self.half_width(x) if 1e-9 < s < self.total - 1e-9 else self.tip_w
            sec, prof = self.section(x, Wst)
            za, zl = self.arch_z(x)
            zs_, zb_ = prof[0], prof[2]
            row, cl = [], []
            for (y, z), (por, p) in zip(sec, labels):
                c = False
                if za is not None and za > zb_:
                    if por == "S" and z < zl:
                        # side rows below the remap limit are spread between the arch edge and the limit, so the
                        # bottom row IS the arch edge (smooth at station resolution); y follows the side shape at
                        # the new height plus a small lip flare towards the edge
                        q = (z - zb_) / max(zl - zb_, 1e-6)
                        z = za + (zl - za) * q
                        y = Wst * self.side(min(max((z - zb_) / max(zs_ - zb_, 1e-6), 0), 1)) + self.arch_flare * (1 - q) ** 2
                    elif por in ("U", "L") and y > self.y_in + 1e-4 and z < za:
                        z, c = za, True
                row.append((x, y, z))
                cl.append(c)
            G.append(row); clamp.append(cl)
            meta.append(dict(x=x, s=s, W=Wst, cab=self.is_cabin(x), prof=prof))
        self.meta = meta
        # normals (on the undeformed grid; outward away from the section centre)
        N = self._normals(G)
        # grooves
        D = [[0.0] * len(labels) for _ in G]
        gface = set()
        for g in self.grooves:
            if g["kind"] == "station":
                si = min(range(len(self.S)), key=lambda i: abs(meta[i]["x"] - g["x"]) if meta[i]["W"] > 0 else 1e9)
                for j, (por, p) in enumerate(labels):
                    if por == g["portion"] and g["p"][0] - 1e-9 <= p <= g["p"][1] + 1e-9:
                        D[si][j] = max(D[si][j], g["depth"])
                for i in (si - 1, si):
                    for j in range(len(labels) - 1):
                        por, p = labels[j]
                        if por == g["portion"] and g["p"][0] - 1e-9 <= p < g["p"][1] - 1e-9:
                            gface.add((i, j))
            else:
                jm = min(range(len(labels)), key=lambda j: abs(labels[j][1] - g["p"]) if labels[j][0] == g["portion"] else 1e9)
                for i, m in enumerate(meta):
                    if g["x"][0] - 1e-6 <= m["x"] <= g["x"][1] + 1e-6 and not (g["portion"] == "D" and m["cab"]):
                        D[i][jm] = max(D[i][jm], g["depth"])
                        if i + 1 < len(meta) and g["x"][0] - 1e-6 <= meta[i + 1]["x"] <= g["x"][1] + 1e-6:
                            gface.add((i, jm - 1)); gface.add((i, jm))
        # recesses
        rface = {}
        self._rec_regions = []
        for rc in self.recesses:
            I = [i for i, m in enumerate(meta) if rc["sigma"][0] - 1e-7 <= m["s"] <= rc["sigma"][1] + 1e-7]
            J = [j for j, (por, p) in enumerate(labels) if por == rc["portion"] and rc["p"][0] - 1e-9 <= p <= rc["p"][1] + 1e-9]
            if len(I) < 2 or len(J) < 2:
                continue
            for i in I[1:-1]:
                for j in J[1:-1]:
                    D[i][j] = max(D[i][j], rc["depth"])
            for i in I[:-1]:
                for j in J[:-1]:
                    m_ = rc["mat"]
                    pm = (labels[j][1] + labels[j + 1][1]) / 2
                    for bm_, (p0, p1) in rc["bands"]:
                        if p0 <= pm <= p1:
                            m_ = bm_
                    rface[(i, j)] = m_
            self._rec_regions.append((rc, I, J))
        # final positions (grooves/recesses push along the normal), deformation
        P3 = []
        for i, row in enumerate(G):
            out = []
            for j, (x, y, z) in enumerate(row):
                d = D[i][j]
                n = N[i][j]
                out.append(self.deform(x - n[0] * d, y - n[1] * d, z - n[2] * d))
            P3.append(out)
        self.P3, self.G, self.N, self.D = P3, G, N, D
        # faces (+Y half and mirrored -Y half)
        bm = b.bm
        nl = len(labels)
        groups = {}
        VS = {}
        for side in (1, -1):
            vs = [[bm.verts.new((x, side * y, z)) for (x, y, z) in row] for row in P3]
            VS[side] = vs
            for i in range(len(P3) - 1):
                for j in range(nl - 1):
                    a, b_, c, d = vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]
                    f = quad(bm, a, d, c, b_) if side > 0 else quad(bm, a, b_, c, d)
                    if f is None:
                        continue
                    groups.setdefault(self._mat(i, j, gface, rface, clamp), []).append(f)
        for i in (0, len(P3) - 1):                       # tip closing strips (nose, tail)
            ii = 0 if i == 0 else len(P3) - 2
            for j in range(nl - 1):
                a, b_ = VS[1][i][j], VS[1][i][j + 1]
                c, d = VS[-1][i][j + 1], VS[-1][i][j]
                if len({a.co.to_tuple(6), b_.co.to_tuple(6), c.co.to_tuple(6), d.co.to_tuple(6)}) < 3:
                    continue
                f = quad(bm, a, b_, c, d)
                if f is not None:
                    groups.setdefault(self._mat(ii, j, gface, rface, clamp), []).append(f)
        finish_groups(b, groups)
        # lens slabs and projector modules
        for rc, I, J in self._rec_regions:
            if rc["lens"]:
                for side in (1, -1):
                    grid = [[self._mirror(self.deform(*G[i][j]), side) for i in I] for j in J]
                    nrm = [[self._mirror(N[i][j], side) for i in I] for j in J]
                    slab_grid(b, grid, nrm, -.0015, .0015, rc["lens"])
            for (sg, pp, rad, mat) in rc["modules"]:
                i = min(range(len(meta)), key=lambda k: abs(meta[k]["s"] - sg))
                j = min(range(nl), key=lambda k: abs(labels[k][1] - pp) if labels[k][0] == rc["portion"] else 1e9)
                for side in (1, -1):
                    p0 = V(self._mirror(self.deform(*G[i][j]), side))
                    n = V(self._mirror(N[i][j], side))
                    floor = p0 - n * (rc["depth"] - .002)
                    b.cylinder(floor, floor + n * (rc["depth"] - .006), rad * 1.15, CHROME, segments=20)
                    b.cylinder(floor + n * (rc["depth"] - .006), floor + n * (rc["depth"] - .004), rad, GLASS, segments=20)
                    b.cylinder(floor + n * (rc["depth"] - .0075), floor + n * (rc["depth"] - .0065), rad * .8, BLK, segments=20)
        return self

    @staticmethod
    def _mirror(p, side):
        return (p[0], side * p[1], p[2])

    def _normals(self, G):
        ni, nj = len(G), len(G[0])
        N = []
        for i in range(ni):
            row = []
            for j in range(nj):
                a = V(G[min(i + 1, ni - 1)][j]) - V(G[max(i - 1, 0)][j])            # along stations (towards -X)
                c = V(G[i][min(j + 1, nj - 1)]) - V(G[i][max(j - 1, 0)])            # along the section
                n = c.cross(a)
                if n.length < 1e-9:
                    n = V((0, 1, 0)) if self.lab[j][0] == "S" else V((0, 0, 1 if self.lab[j][0] in ("R", "D") else -1))
                n.normalize()
                x, y, z = G[i][j]
                zc = (self.meta[i]["prof"][3] + self.meta[i]["prof"][1]) / 2
                xc = (self.x_f + self.x_r) / 2
                if not (self.lab[j][0] == "D" and self.meta[i]["cab"]) and n.dot(V((x - xc, y, z - zc))) < 0:
                    n = -n
                row.append((n.x, n.y, n.z))
            N.append(row)
        return N

    def _mat(self, i, j, gface, rface, clamp):
        if (i, j) in gface:
            return BLK
        if (i, j) in rface:
            return rface[(i, j)]
        lab = self.lab
        por, p = lab[j]
        if lab[j + 1][0] == por:
            p = (p + lab[j + 1][1]) / 2
        m0, m1 = self.meta[i], self.meta[i + 1]
        x, s = (m0["x"] + m1["x"]) / 2, (m0["s"] + m1["s"]) / 2
        cab = m0["cab"] and m1["cab"]
        if sum(1 for (a, bb) in ((i, j), (i, j + 1), (i + 1, j), (i + 1, j + 1)) if clamp[a][bb]) >= 3:
            return BLK
        if por == "U" or por == "L":
            mat = BLK
        elif por == "D" and (cab or m0["cab"] != m1["cab"]):
            mat = self.inner if j > self.lab.index(("D", self.us[0])) else self.paint
        else:
            mat = self.paint
        for r in self.rules:
            if r["portion"] != por and r["portion"] != "any":
                continue
            if not (r["p"][0] - 1e-9 <= p <= r["p"][1] + 1e-9):
                continue
            if r["x"] and not (r["x"][0] <= x <= r["x"][1]):
                continue
            if r["sigma"] and not (r["sigma"][0] <= s <= r["sigma"][1]):
                continue
            if r["mode"] == "cabin" and not cab:
                continue
            if r["mode"] == "deck" and cab:
                continue
            mat = r["mat"]
        return mat

    # --- evaluation helpers (side region, undeformed: use away from the nose/tail shear)
    def side_point(self, x, z, side=1, off=0.0):
        """Point on the body side at (x, z) (S portion) offset `off` along the normal; returns (point, normal)."""
        def y_at(xx, zz):
            zs, zb = self.zs(xx), self.zb(xx)
            t = min(max((zz - zb) / max(zs - zb, 1e-6), 0), 1)
            return self.half_width(xx) * self.side(t)
        y = y_at(x, z)
        e = .01
        dy_dx = (y_at(x + e, z) - y_at(x - e, z)) / (2 * e)
        dy_dz = (y_at(x, z + e) - y_at(x, z - e)) / (2 * e)
        n = V((-dy_dx, 1, -dy_dz)).normalized()
        p = V((x, y, z)) + n * off
        return V((p.x, side * p.y, p.z)), V((n.x, side * n.y, n.z))

    def deck_z(self, x, y):
        sec, (zs, zt, zb, zu, y0, zbelt) = self.section(x, self.half_width(x))
        u = 1 - min(abs(y) / max(y0, 1e-6), 1)
        return zbelt + (zt - zbelt) * (1 - (1 - u) ** 2)

    def belt(self, x):
        """(y, z) of the deck/door-top start (inner edge of the shoulder roll) at x."""
        sec, (zs, zt, zb, zu, y0, zbelt) = self.section(x, self.half_width(x))
        return y0, zbelt


# ------------------------------------------------------------------------------------------------------ greenhouse

class Greenhouse:
    """Closed greenhouse shell. Outline segments (half, +Y), from the front centre to the rear centre:
      'ws' windscreen: base curve (x_ws0, z_ws0) -> corner A0, top curve (x_ws1) -> corner A1, q 0..1 (n_ws steps)
      'side': knots [(xb, xt, n), ...] from (x_A0, x_A1) to (x_C0, x_C1); base on the body belt, top on the roof edge
      'rs' rear screen: corner C -> centre (x_rs0 base, x_rs1 top), q 1..0
    roof_z(x, y), roof_y(x): roof surface height and roof-edge half-width. rows: t values 0..1 (bands must be rows).
    windows: list of (name, seg, (a, b), (t0, t1)) index ranges: for 'ws'/'rs' (a, b) are q ranges, for 'side' x-knot
    indices (a, b) (window between knot a and knot b). Each becomes a hole with a glass slab."""

    def __init__(self, body, ws, side_knots, rs, roof_z, roof_y, rows, windows, belt_inset=.012, e_ws=2.2, e_rs=2.2,
                 bulge_ws=.03, bulge_side=.012, bulge_rs=.02, roll=((.012, .008), (.03, .014)), roof_rings=(.18, .38, .58, .76, .9),
                 thick=.03, paint="car_paint_white", rules=(), base_z=None, n_ws=9, n_rs=9, inner_mat=BLK):
        self.body, self.ws, self.knots, self.rs = body, ws, side_knots, rs
        self.roof_z, self.roof_y, self.rows = roof_z, roof_y, sorted(rows)
        self.windows, self.inset, self.e_ws, self.e_rs = windows, belt_inset, e_ws, e_rs
        self.bulge = dict(ws=bulge_ws, side=bulge_side, rs=bulge_rs)
        self.roll, self.rings, self.thick, self.paint, self.rules = roll, roof_rings, thick, paint, list(rules)
        self.base_z = base_z
        self.n_ws, self.n_rs = n_ws, n_rs
        self.inner_mat = inner_mat

    def base_side(self, x):
        y0, zb = self.body.belt(x)
        return V((x, y0 - self.inset, zb))

    def top_side(self, x):
        y = self.roof_y(x)
        return V((x, y, self.roof_z(x, y)))

    def outline(self):
        """Half outline samples: list of dict(seg, q|knot, B, T)."""
        x_ws0, z_ws0, x_ws1 = self.ws
        x_rs0, z_rs0, x_rs1 = self.rs
        kA, kC = self.knots[0], self.knots[-1]
        A0, A1 = self.base_side(kA[0]), self.top_side(kA[1])
        C0, C1 = self.base_side(kC[0]), self.top_side(kC[1])
        out = []
        for k in range(self.n_ws + 1):
            q = k / self.n_ws
            yb, yt = q * A0.y, q * A1.y
            xb = x_ws0 - (x_ws0 - A0.x) * q ** self.e_ws
            xt = x_ws1 - (x_ws1 - A1.x) * q ** (self.e_ws + .3)
            zb = z_ws0 + (A0.z - z_ws0) * q * q
            out.append(dict(seg="ws", q=q, B=V((xb, yb, zb)), T=V((xt, yt, self.roof_z(xt, yt)))))
        for ki in range(len(self.knots) - 1):
            (xb0, xt0, n), (xb1, xt1, _) = self.knots[ki], self.knots[ki + 1]
            for k in range(1, n + 1):
                q = k / n
                xb, xt = lerp(xb0, xb1, q), lerp(xt0, xt1, q)
                out.append(dict(seg="side", knot=ki + q, B=self.base_side(xb), T=self.top_side(xt)))
        for k in range(self.n_rs - 1, -1, -1):
            q = k / self.n_rs
            yb, yt = q * C0.y, q * C1.y
            xb = x_rs0 + (C0.x - x_rs0) * q ** self.e_rs
            xt = x_rs1 + (C1.x - x_rs1) * q ** (self.e_rs + .3)
            zb = z_rs0 + (C0.z - z_rs0) * q * q
            out.append(dict(seg="rs", q=q, B=V((xb, yb, zb)), T=V((xt, yt, self.roof_z(xt, yt)))))
        return out

    def build(self, b):
        H = self.outline()
        self.H = H
        nh = len(H)
        # full ring: half (front centre .. rear centre) + mirrored interior samples (rear .. front)
        ring = [(k, 1) for k in range(nh)] + [(k, -1) for k in range(nh - 2, 0, -1)]
        K = len(ring)
        cx = (H[0]["T"].x + H[-1]["T"].x) / 2
        zc_cab = (H[0]["B"].z + H[0]["T"].z) / 2

        def mir(v, s):
            return V((v.x, s * v.y, v.z))

        def bulge_dir(h):
            r = (h["T"] - h["B"])
            if h["seg"] == "side":
                d = V((0, 1, 0))
            elif h["seg"] == "ws":
                d = V((1, 0, 0)) + V((0, h["q"], 0))
            else:
                d = V((-1, 0, 0)) + V((0, h["q"], 0))
            d = d - r * (d.dot(r) / max(r.length_squared, 1e-9))
            return d.normalized() if d.length > 1e-9 else V((0, 0, 1))

        # rows: belt..roof edge, roll, roof rings
        pts = []                                         # pts[r][k] (Vector), r rows
        kinds = []
        for t in self.rows:
            row = []
            for (k, s) in ring:
                h = H[k]
                bg = self.bulge[h["seg"]] * (1 - h["q"] ** 3 if h["seg"] != "side" else 1.0)
                p = h["B"].lerp(h["T"], t) + bulge_dir(h) * bg * math.sin(math.pi * t)
                row.append(mir(p, s))
            pts.append(row); kinds.append(("t", t))
        top = [H[k]["T"] for k, s in ring]
        cxy = V((cx, 0, 0))
        for din, dz in self.roll:
            row = []
            for (k, s) in ring:
                T = H[k]["T"]
                d = V((cxy.x - T.x, -T.y, 0))
                d = d.normalized() if d.length > 1e-9 else V((0, 0, 0))
                row.append(mir(V((T.x + d.x * din, T.y + d.y * din, T.z + dz)), s))
            pts.append(row); kinds.append(("roll", din))
        last_roll = pts[-1]
        dz_roll = self.roll[-1][1]
        for q in self.rings:
            row = []
            for p in last_roll:
                x, y = cx + (p.x - cx) * (1 - q), p.y * (1 - q)
                row.append(V((x, y, self.roof_z(x, y) + dz_roll)))
            pts.append(row); kinds.append(("ring", q))
        centre = V((cx, 0, self.roof_z(cx, 0) + dz_roll))
        R = len(pts)
        # normals per vertex (outward)
        Nrm = []
        for r in range(R):
            row = []
            for k in range(K):
                a = pts[r][(k + 1) % K] - pts[r][(k - 1) % K]
                c = (pts[min(r + 1, R - 1)][k] if r + 1 < R else centre) - pts[max(r - 1, 0)][k]
                n = a.cross(c)
                if n.length < 1e-9:
                    n = V((0, 0, 1))
                n.normalize()
                o = pts[r][k] - V((cx, 0, zc_cab))
                if n.dot(o) < 0:
                    n = -n
                row.append(n)
            Nrm.append(row)
        self.pts, self.Nrm, self.ring, self.kinds, self.centre = pts, Nrm, ring, kinds, centre
        # windows -> index rectangles over ring columns; windows touching a centre sample span both sides as one
        def ring_cols(ks, s):
            return [ring.index((k, s)) if (k, s) in ring else ring.index((k, 1)) for k in ks]
        holes = set()
        wins = []
        for name, seg, (a, bb), (t0, t1) in self.windows:
            ks = [k for k, h in enumerate(H) if h["seg"] == seg and self._in(h, seg, a, bb)]
            rs = [r for r, (kd, t) in enumerate(kinds) if kd == "t" and t0 - 1e-9 <= t <= t1 + 1e-9]
            if len(ks) < 2 or len(rs) < 2:
                raise RuntimeError("window %s has no area (%d cols, %d rows)" % (name, len(ks), len(rs)))
            if 0 in ks or nh - 1 in ks:                       # across the centre line: one window
                kk = sorted(ks)
                if 0 in ks:
                    cols = ring_cols(kk[:0:-1], -1) + ring_cols(kk, 1)
                else:
                    cols = ring_cols(kk, 1) + ring_cols(kk[-2::-1], -1)
                cand = [(cols, 0)]
            else:
                cand = [(ring_cols(ks, 1), 1), (ring_cols(ks, -1), -1)]
            for cols, s in cand:
                wins.append((name, cols, rs, s))
                for ci in range(len(cols) - 1):
                    c0, c1 = cols[ci], cols[ci + 1]
                    fidx = c0 if (c0 + 1) % K == c1 else c1
                    for ri in range(len(rs) - 1):
                        holes.add((rs[ri], fidx))
        self.wins = wins
        bm = b.bm
        outer = [[bm.verts.new(p) for p in row] for row in pts]
        inner = [[bm.verts.new(p - Nrm[r][k] * self.thick) for k, p in enumerate(row)] for r, row in enumerate(pts)]
        co = bm.verts.new(centre)
        ci = bm.verts.new(centre - V((0, 0, self.thick)))
        groups = {}
        for r in range(R - 1):
            for k in range(K):
                k2 = (k + 1) % K
                if (r, k) in holes:
                    continue
                kd = kinds[r][0]
                f = quad(bm, outer[r][k], outer[r][k2], outer[r + 1][k2], outer[r + 1][k])
                if f:
                    groups.setdefault(self._mat(r, k, ring, H), []).append(f)
                f = quad(bm, inner[r][k], inner[r + 1][k], inner[r + 1][k2], inner[r][k2])
                if f:
                    groups.setdefault(GREY if kd in ("roll", "ring") or kinds[r + 1][0] in ("roll", "ring") else self.inner_mat, []).append(f)
        for k in range(K):
            k2 = (k + 1) % K
            for a, c, ctr, m in ((outer[R - 1][k], outer[R - 1][k2], co, self.paint_roof()), (inner[R - 1][k2], inner[R - 1][k], ci, GREY)):
                try:
                    groups.setdefault(m, []).append(bm.faces.new((a, c, ctr)))
                except ValueError:
                    pass
            f = quad(bm, outer[0][k], inner[0][k], inner[0][k2], outer[0][k2])         # base strip
            if f:
                groups.setdefault(BLK, []).append(f)
        # jambs around each hole rectangle
        for name, cols, rs, s in wins:
            loop = [(rs[0], c) for c in cols] + [(r, cols[-1]) for r in rs[1:]] + [(rs[-1], c) for c in cols[-2::-1]] + [(r, cols[0]) for r in rs[-2:0:-1]]
            for m in range(len(loop)):
                (r0, c0), (r1, c1) = loop[m], loop[(m + 1) % len(loop)]
                f = quad(bm, outer[r0][c0], outer[r1][c1], inner[r1][c1], inner[r0][c0])
                if f:
                    groups.setdefault(BLK, []).append(f)
        finish_groups(b, groups)
        # glass slabs
        for name, cols, rs, s in wins:
            grid = [[pts[r][c] for c in cols] for r in rs]
            nrm = [[Nrm[r][c] for c in cols] for r in rs]
            slab_grid(b, grid, nrm, -.009, -.004, GLASS)
        return self

    def paint_roof(self):
        for r in self.rules:
            if r.get("roof"):
                return r["mat"]
        return self.paint

    @staticmethod
    def _in(h, seg, a, bb):
        if seg == "side":
            return a - 1e-9 <= h["knot"] <= bb + 1e-9
        return min(a, bb) - 1e-9 <= h["q"] <= max(a, bb) + 1e-9

    def _mat(self, r, k, ring, H):
        kd, t = self.kinds[r]
        if kd != "t" or self.kinds[r + 1][0] != "t":
            return self.paint_roof()
        tm = (t + self.kinds[r + 1][1]) / 2
        h0, h1 = H[ring[k][0]], H[ring[(k + 1) % len(ring)][0]]
        mat = self.paint
        for rule in self.rules:
            if rule.get("roof"):
                continue
            seg = rule["seg"]
            if not (rule["t"][0] - 1e-9 <= tm <= rule["t"][1] + 1e-9):
                continue
            ok = True
            for h in (h0, h1):
                if h["seg"] != seg and not (seg == "any"):
                    ok = False
                elif seg != "any" and not self._in(h, seg, *rule["r"]):
                    ok = False
            if ok:
                mat = rule["mat"]
        return mat


# ------------------------------------------------------------------------------------------------------ wheels

def wheel(b, centre, side, R, width, rim_r, spokes=5, rim_mat=CHROME, tyre_mat=RUB, style="twin", n=72, disc_mat=GALV,
          caliper_mat=GREY, ground=0.0, nuts=5, cap_mat=None, lip_seg=48):
    """Complete road wheel. centre (x, y, z) with y > 0 on the left side; side = +1 (outer face towards +Y) or -1.
    Tyre: sidewall bulge, 4 circumferential grooves, shoulder blocks; vertices below `ground` are flattened onto it
    (loaded contact patch). Rim: barrel, lip, `spokes` spokes ('twin' = split spokes, 'steel' = pressed steel disc
    with holes), hub cap, nuts. Brake disc and calliper behind the spokes."""
    c = V(centre)
    ax = V((0, side, 0))
    w = width
    bm = b.bm
    # ---- tyre: closed cross-section (r, h), h along the outward axis
    rb = rim_r + .012
    prof = [(rb, -w * .42), (rb + .012, -w * .5), (lerp(rb, R, .45), -w * .53), (R - .045, -w * .5), (R - .016, -w * .45),
            (R - .004, -w * .38)]
    # tread: (h/w, kind) kind 'r' rib surface, 'g' groove bottom
    tread = [(-.36, "r"), (-.28, "r"), (-.27, "g"), (-.23, "g"), (-.22, "r"), (-.04, "r"), (-.03, "g"), (.03, "g"), (.04, "r"),
             (.22, "r"), (.23, "g"), (.27, "g"), (.28, "r"), (.36, "r")]
    kinds = ["s"] * len(prof)
    for hh, kd in tread:
        prof.append((R, hh * w)); kinds.append(kd)
    prof += [(R - .004, w * .38), (R - .016, w * .45), (R - .045, w * .5), (lerp(rb, R, .45), w * .53), (rb + .012, w * .5), (rb, w * .42)]
    kinds += ["s"] * 6
    np_ = len(prof)
    rings = []
    for a in range(n):
        ang = 2 * math.pi * a / n
        u = V((math.cos(ang), 0, math.sin(ang)))
        ring = []
        for pi_, (r, hh) in enumerate(prof):
            rr = r
            kd = kinds[pi_]
            if kd == "g":
                rr -= .008
            elif kd == "r":
                hrel = hh / w
                if abs(hrel) > .27 and a % 2 == 0:        # shoulder lateral grooves
                    rr -= .007
                elif abs(hrel) < .1 and a % 3 == 1:       # centre rib sipes
                    rr -= .004
            p = c + u * rr + ax * hh
            if p.z < ground:
                p.z = ground
            ring.append(bm.verts.new(p))
        rings.append(ring)
    faces = []
    for a in range(n):
        a2 = (a + 1) % n
        for pi_ in range(np_):
            p2 = (pi_ + 1) % np_
            f = quad(bm, rings[a][pi_], rings[a][p2], rings[a2][p2], rings[a2][pi_])
            if f:
                faces.append(f)
    b._finish(faces, tyre_mat)
    # ---- rim barrel (closed ring profile) and lip
    lip = [(rim_r + .016, w * .44), (rim_r + .004, w * .47), (rim_r - .006, w * .44), (rim_r - .012, w * .34),
           (rim_r - .02, -w * .2), (rim_r - .02, -w * .44), (rim_r + .01, -w * .46), (rim_r + .01, -w * .4), (rim_r - .004, -w * .36),
           (rim_r - .004, w * .3), (rim_r + .004, w * .38), (rim_r + .016, w * .44)]
    b.lathe(lip, rim_mat, segments=lip_seg, base=c, axis=ax, caps=False)
    zf = w * .3                    # spoke face plane (outer)
    hub_r = rim_r * .3
    if style == "steel":
        # pressed steel disc with 8 vent holes approximated by a dished disc with recessed rings + hub cap
        b.lathe([(rim_r - .015, zf - .02), (rim_r * .75, zf - .005), (rim_r * .55, zf - .03), (hub_r * 1.1, zf - .01), (hub_r * 1.1, zf - .04),
                 (rim_r * .55, zf - .055), (rim_r * .75, zf - .03), (rim_r - .015, zf - .045), (rim_r - .015, zf - .02)],
                rim_mat, segments=48, base=c, axis=ax, caps=False)
        for k in range(8):
            ang = 2 * math.pi * (k + .5) / 8
            d = V((math.cos(ang), 0, math.sin(ang)))
            b.cylinder(c + d * rim_r * .65 + ax * (zf - .022), c + d * rim_r * .65 + ax * (zf - .018), rim_r * .09, BLK, segments=12)
    else:
        for k in range(spokes):
            ang0 = 2 * math.pi * k / spokes
            for sub in ((-.1, .1) if style == "twin" else (0,)):
                ang = ang0 + sub
                d = V((math.cos(ang), 0, math.sin(ang)))
                tng = ax.cross(d).normalized()
                wi, wo = (.04, .03) if style == "twin" else (.06, .045)
                r0, r1 = hub_r * .95, rim_r - .012
                rings_s = []
                for rr, ww, dz, th in ((r0, wi, 0.0, .03), (lerp(r0, r1, .5), (wi + wo) / 2, -.012, .026), (r1, wo, -.02, .022)):
                    pc = c + d * rr + ax * (zf + dz)
                    rings_s.append([pc + tng * (-ww / 2), pc + tng * (ww / 2), pc + tng * (ww / 2) - ax * th, pc + tng * (-ww / 2) - ax * th])
                loft_rings(b, rings_s, rim_mat)
        b.lathe([(rim_r - .006, zf - .022), (rim_r - .006, zf - .05), (rim_r - .035, zf - .05), (rim_r - .035, zf - .03), (rim_r - .006, zf - .022)],
                rim_mat, segments=lip_seg, base=c, axis=ax, caps=False)     # spoke root ring at the barrel     # spoke root ring / disc behind the spokes
    # hub, cap, nuts
    b.lathe([(hub_r, zf + .002), (hub_r * .95, zf + .012), (hub_r * .7, zf + .018), (0, zf + .02)], rim_mat, segments=32, base=c, axis=ax, caps=True)
    b.lathe([(hub_r * .42, zf + .019), (hub_r * .42, zf + .026), (hub_r * .3, zf + .03), (0, zf + .031)], cap_mat or BLK, segments=24, base=c, axis=ax)
    for k in range(nuts):
        ang = 2 * math.pi * (k + .5) / nuts
        d = V((math.cos(ang), 0, math.sin(ang)))
        q = c + d * hub_r * .66 + ax * (zf + .01)
        b.cylinder(q, q + ax * .014, .011, CHROME, segments=6)
    # brake disc (behind the spokes) and calliper at the rear-top
    zd = zf - .06
    b.lathe([(rim_r * .86, zd), (rim_r * .86, zd - .028), (hub_r * 1.2, zd - .028), (hub_r * 1.2, zd), (rim_r * .86, zd)], disc_mat, segments=48,
            base=c, axis=ax, caps=False)
    cal = []
    for k in range(7):
        ang = math.radians(100 + 50 * k / 6)
        d = V((math.cos(ang), 0, math.sin(ang)))
        cal.append(d)
    rings_c = []
    for d in cal:
        p0 = c + d * (rim_r * .7)
        rings_c.append([p0 + ax * (zd + .012), p0 + d * .075 + ax * (zd + .012), p0 + d * .075 + ax * (zd - .045), p0 + ax * (zd - .045)])
    loft_rings(b, rings_c, caliper_mat)


# ------------------------------------------------------------------------------------------------------ small parts

def side_frame(p, n, along=(1, 0, 0)):
    """Frame on a body surface point: local z = normal, local x = projected `along`."""
    n = V(n).normalized(); a = V(along)
    a = (a - n * a.dot(n)).normalized()
    return rlib.frame_matrix(V(p), z=n, x=a)


def livery(body, tex, x_c, z_c, w, h, side, off=.003, nx=20, ny=16, back_mat=None):
    """Closed 1 mm livery slab on the body side (S portion), front face mapped UV 0..1: u left -> right as read from
    outside, v bottom -> top. Returns the front faces."""
    grid, nrm = [], []
    for r in range(ny + 1):
        z = z_c - h / 2 + h * r / ny
        row, nr = [], []
        for c in range(nx + 1):
            # reading order: on the left side (+Y) the reader's right is -X
            x = (x_c + w / 2 - w * c / nx) if side > 0 else (x_c - w / 2 + w * c / nx)
            p, n = body.side_point(x, z, side, off)
            row.append(p); nr.append(n)
        grid.append(row); nrm.append(nr)
    return grid, nrm, (lambda rr, cc: (cc / nx, rr / ny))


def mirror_unit(b, base, side, paint, length=.2, h=.15, d=.1, cap_mat=None):
    """Door mirror: base point on the door top/sail (y > 0 side flipped by `side`), stalk and housing reaching
    `length` outwards; glass faces rearwards (-X)."""
    p = V(base)
    s = side
    # stalk
    rings = []
    for k, (yo, zo, hw, hh) in enumerate(((0, 0, .05, .03), (.04 * s, .012, .03, .02), (.07 * s, .03, .025, .018))):
        cc = p + V((-.02, yo, zo))
        rings.append([cc + V((-hw, 0, -hh)), cc + V((hw, 0, -hh)), cc + V((hw, 0, hh)), cc + V((-hw, 0, hh))])
    loft_rings(b, rings, BLK)
    # housing: loft along Y of rounded sections (x-z), tapering towards the tip
    hc = p + V((-.03, .07 * s, .07))
    rings = []
    for k, (yy, sc) in enumerate(((0, .85), (.04, 1.0), (length - .06, 1.0), (length - .02, .9), (length, .7))):
        ring = []
        for u, v in rrect(0, 0, d / 2 * sc, h / 2 * sc, .035 * sc, 3):
            ring.append(hc + V((u + (1 - sc) * .02, s * yy, v)))
        rings.append(ring)
    if s < 0:
        rings = [r[::-1] for r in rings]
    loft_rings(b, rings, cap_mat or paint)
    # glass (rear face, -X): thin slab
    g = []
    for u, v in rrect(0, 0, (length - .03) / 2, h / 2 - .012, .03, 3):
        g.append((u, v))
    gc = hc + V((-d / 2 - .001, s * (length / 2 - .005), 0))
    rings = [[gc + V((-tt, s * u, v)) for u, v in g] for tt in (0.0, .004)]
    if s < 0:
        rings = [r[::-1] for r in rings]
    loft_rings(b, rings, GLASS)
    # turn indicator strip on the housing front-outer edge
    rings = []
    for tt in (0.0, .003):
        cc = hc + V((d / 2 * .9 + tt, s * (length - .05), -h * .25))
        rings.append([cc + V((0, s * -.05, -.006)), cc + V((0, s * .03, -.006)), cc + V((0, s * .03, .006)), cc + V((0, s * -.05, .006))])
    loft_rings(b, rings, EMI)


def flush_handle(b, body, x, z, side, paint, length=.17, h=.035):
    """Flush door handle: black pocket and a body-colour grip, following the side surface."""
    p, n = body.side_point(x, z, side)
    M = side_frame(p, n, (1, 0, 0))
    rbox(b, (0, 0, .001), (length + .03, h + .02, .004), BLK, r=.014, frame=M)
    rbox(b, (0, 0, .006), (length, h, .008), paint, r=.012, frame=M)


def plate(b, centre, normal, up=(0, 0, 1), w=.52, h=.12, s="TX 0000", depth=.006, size=.075):
    """Fictional number plate: white plate with black border and black embossed geometry text (Latin)."""
    n = V(normal).normalized()
    u = V(up); u = (u - n * u.dot(n)).normalized()
    r = u.cross(n)                       # reading direction (viewer facing -n has right = u x n)
    M = Matrix((r, u, n)).transposed().to_4x4(); M.translation = V(centre)
    rbox(b, (0, 0, -depth / 2), (w + .03, h + .03, depth * .5), BLK, r=.01, frame=M)
    rbox(b, (0, 0, depth * .1), (w, h, .004), "painted_steel", r=.008, frame=M)
    rbox(b, (0, 0, .0025), (w - .012, h - .012, .0006), "painted_steel", r=.006, frame=M)
    # border lines
    for (cx, cy, sx, sy) in ((0, h / 2 - .007, w - .01, .003), (0, -h / 2 + .007, w - .01, .003), (w / 2 - .007, 0, .003, h - .01), (-w / 2 + .007, 0, .003, h - .01)):
        rbox(b, (cx, cy, .0028), (sx, sy, .001), BLK, r=.0012, frame=M)
    text(b, s, size, M @ Matrix.Translation((0, 0, .0028)), BLK, depth=.0015)


def steering_wheel(b, centre, axis, R=.19, mat=BLK):
    c = V(centre); a = V(axis).normalized()
    b.torus(c, a, R, .016, mat, segments=40, segments2=8)
    _, u, v = P.basis(a)
    for ang in (math.pi / 2 + .0, math.pi + .35, -.35):
        d = (u * math.cos(ang) + v * math.sin(ang))
        b.cylinder(c + d * .04, c + d * (R - .01), .012, mat, segments=8)
    b.cylinder(c - a * .03, c + a * .02, .06, mat, segments=20)
    b.cylinder(c - a * .03, c - a * .3, .03, mat, segments=12)


def seat(b, x, y, z_floor, paint=BLK, w=.5, back_h=.62, cushion_z=.3, recline=.32, headrest=True):
    """Car seat (cushion, backrest, headrest) facing +X, centred at (x, y) on a floor at z_floor."""
    zc = z_floor + cushion_z
    rbox(b, (x, y, zc - .06), (.5, w, .14), paint, r=.05)
    rbox(b, (x, y, z_floor + (cushion_z - .13) / 2), (.36, w * .7, cushion_z - .13), BLK, r=.03)
    # backrest (reclined around its bottom edge)
    ca, sa = math.cos(recline), math.sin(recline)
    bx0, bz0 = x - .24, zc - .02
    M = Matrix.Translation((bx0, y, bz0)) @ Matrix.Rotation(-recline, 4, "Y")
    rbox(b, (0, 0, back_h / 2), (.12, w * .96, back_h), paint, r=.05, frame=M)
    if headrest:
        rbox(b, (-.01, 0, back_h + .12), (.1, w * .55, .17), paint, r=.04, frame=M)
        for yy in (-.08, .08):
            b.cylinder(M @ V((-.01, yy, back_h - .02)), M @ V((-.01, yy, back_h + .05)), .006, CHROME, segments=8)


def check_orientation(obj, mats, expect, min_frac=.98):
    """After build: area fraction of faces with material in `mats` whose normal has a positive dot with expect(face
    centre) (a function returning the expected outward direction). Raises if below min_frac."""
    me = obj.data
    names = [m.name for m in me.materials]
    tot = good = 0.0
    for p in me.polygons:
        if names[p.material_index] not in mats:
            continue
        e = expect(p.center)
        if e is None:
            continue
        tot += p.area
        if p.normal.dot(V(e)) > 0:
            good += p.area
    frac = good / tot if tot else 1.0
    return round(frac, 4), round(tot, 4)


def material_area(obj):
    me = obj.data
    names = [m.name for m in me.materials]
    out = {}
    for p in me.polygons:
        out[names[p.material_index]] = out.get(names[p.material_index], 0) + p.area
    return {k: round(v, 3) for k, v in sorted(out.items())}


def uv_stretch_excluding(obj, prefixes=("sign.",), limit=.25):
    """rlib.uv_stretch over the faces whose material does not start with `prefixes` (0..1 mapped sign faces are
    anisotropic by design: their texture has the same aspect ratio as the face)."""
    import bmesh as _bm
    me = obj.data
    names = [m.name for m in me.materials]
    bm = _bm.new(); bm.from_mesh(me)
    kill = [f for f in bm.faces if names[f.material_index].startswith(prefixes)]
    _bm.ops.delete(bm, geom=kill, context="FACES")
    tmp = bpy.data.meshes.new("uvtmp"); bm.to_mesh(tmp); bm.free()
    ob = bpy.data.objects.new("uvtmp", tmp)
    v = rlib.uv_stretch(ob, limit)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(tmp)
    return v


def bridge(b, body, gh, end="front", mat=BLK, lift=.004, thick=.008, extend=.006, rise=.006):
    """Closed slab between the body deck edge at the cabin opening and the greenhouse base curve: the cowl panel
    below the windscreen (end='front') or the rear deck / parcel area below the rear screen (end='rear')."""
    H = gh.H
    if end == "front":
        hs = [h for h in H if h["seg"] == "ws"]
        xd = body.cabin[1] + .002
    else:
        hs = sorted([h for h in H if h["seg"] == "rs"], key=lambda h: h["q"])
        xd = body.cabin[0] - .002
    y0, zbelt = body.belt(xd)
    yA = max(hs[-1]["B"].y, 1e-6)
    st = (y0 + extend) / yA
    half = []
    for h in hs:
        Bp = h["B"]
        ys = Bp.y * st
        e = V((xd, ys, body.deck_z(xd, min(ys, y0)) + lift))
        g = V((Bp.x, ys, Bp.z + lift))
        m = (e + g) / 2 + V((0, 0, rise))
        half.append((e, m, g))
    cols = [(-1, h) for h in half[:0:-1]] + [(1, h) for h in half]
    grid = [[V((p[r].x, s * p[r].y, p[r].z)) for s, p in cols] for r in range(3)]
    nrm = [[V((0, 0, 1)) for _ in cols] for r in range(3)]
    slab_grid(b, grid, nrm, -thick, 0.0, mat)


def belt_seal(b, gh, r=.006, mat=BLK, out=.004):
    """Waist seal along the greenhouse base on both sides (side segment and corners)."""
    pts = [h["B"] for h in gh.H if h["seg"] == "side"]
    pts = [gh.H[[i for i, h in enumerate(gh.H) if h["seg"] == "ws"][-1]]["B"]] + pts
    for s in (1, -1):
        b.sweep([V((p.x, s * (p.y + out), p.z + .002)) for p in pts], r, mat, segments=8)


def window_trim(b, gh, name, mat=CHROME, r=.0045, out=.002, edges=("top",)):
    """Bright/black trim tube along a window's top edge (DLO trim)."""
    for wname, cols, rs, s in gh.wins:
        if wname != name:
            continue
        if "top" in edges:
            r1 = rs[-1]
            pts = [gh.pts[r1][c] + gh.Nrm[r1][c] * out for c in cols]
            b.sweep(pts, r, mat, segments=8)


def arch_cladding(b, body, xw, zw, R, drop, side, width=.055, proud=.012, mat=BLK, n=28, a0=-8, a1=188):
    """Black wheel-arch flare: closed slab band from the arch edge outwards, following the body side."""
    Rr = R + drop
    zc = zw - drop
    grid, nrm = [], []
    for rr in (Rr - .004, Rr + width * .55, Rr + width):
        row, nr = [], []
        for k in range(n + 1):
            th = math.radians(a0 + (a1 - a0) * k / n)
            x, z = xw + rr * math.cos(th), zc + rr * math.sin(th)
            p, nn = body.side_point(x, max(z, body.zb(x) + .005), side)
            row.append(p + nn * (.002 if rr < Rr else 0)); nr.append(nn)
        grid.append(row); nrm.append(nr)
    # outer rows sit flush; the slab front is `proud` above the inner rows, tapering to the outer edge
    bm = b.bm
    slab_grid(b, grid, nrm, -.004, proud, mat)


def text_on_side(b, body, s, x_c, z_c, cap, side, mat, off=.003, depth=.0015):
    """Geometry text (Latin) on the body side, upright, read from outside; the plane rests on the surface at the
    text ends (no part of the text sinks into a convex side)."""
    return text_on_surface(b, lambda x, z: body.side_point(x, z, side), s, x_c, z_c, cap, side, mat, off, depth)


def text_on_surface(b, surf, s, x_c, z_c, cap, side, mat, off=.003, depth=.0015):
    """Text on a side surface given by surf(x, z) -> (point, normal); the text plane is the chord plane through the
    surface at the text ends (reading direction = chord), lifted so no glyph sinks into a convex surface."""
    em = cap / .73
    w_est = em * .64 * len(s)
    pa, _ = surf(x_c + side * w_est / 2, z_c)          # reading starts at the reader's left
    pb, _ = surf(x_c - side * w_est / 2, z_c)
    pu, _ = surf(x_c, z_c + .55 * cap)                  # up follows the surface (tumblehome), not world Z
    pd, _ = surf(x_c, z_c - .55 * cap)
    p, n = surf(x_c, z_c)
    up = (pu - pd).normalized()
    right = (pb - pa)
    right = (right - up * right.dot(up)).normalized()
    nn = right.cross(up).normalized()
    if nn.dot(n) < 0:
        nn = -nn
    lift = 0.0                                          # clear the surface over the whole text box (creases, crowns)
    for fx in (-.5, -.25, 0, .25, .5):
        for fz in (-.55, 0, .55):
            q, _ = surf(x_c - side * fx * w_est, z_c + fz * cap)
            lift = max(lift, (q - (p + up * (fz * cap) + right * (fx * w_est))).dot(nn))
    M = text_frame(p + nn * (off + lift), right, up)
    return text(b, s, em, M, mat, depth=depth)


def gh_side_point(gh, x, z, side=1, off=0.0):
    """Point/normal on the greenhouse side surface at (x, z) where the side rulings are vertical (knots with xb == xt)."""
    def at(xx, zz):
        B, T = gh.base_side(xx), gh.top_side(xx)
        t = min(max((zz - B.z) / max(T.z - B.z, 1e-6), 0), 1)
        r = T - B
        d = V((0, 1, 0)) - r * (r.y / max(r.length_squared, 1e-9))
        d = d.normalized()
        return B.lerp(T, t) + d * gh.bulge["side"] * math.sin(math.pi * t)
    p = at(x, z)
    e = .01
    tx = at(x + e, z) - at(x - e, z)
    tz = at(x, z + e) - at(x, z - e)
    n = tz.cross(tx).normalized()
    if n.y < 0:
        n = -n
    p = p + n * off
    return V((p.x, side * p.y, p.z)), V((n.x, side * n.y, n.z))


def livery_on(surf, x_c, z_c, w, h, side, nx=20, ny=8):
    """Like livery() for any side surface surf(x, z) -> (point, normal) already on the requested side."""
    grid, nrm = [], []
    for r in range(ny + 1):
        z = z_c - h / 2 + h * r / ny
        row, nr = [], []
        for c in range(nx + 1):
            x = (x_c + w / 2 - w * c / nx) if side > 0 else (x_c - w / 2 + w * c / nx)
            p, n = surf(x, z)
            row.append(p); nr.append(n)
        grid.append(row); nrm.append(nr)
    return grid, nrm, (lambda rr, cc: (cc / nx, rr / ny))


def preview_colours():
    """Workbench preview colours for slots rlib.PREVIEW does not know (preview only; Unity maps slots by name)."""
    rlib.material(RED).diffuse_color = (.55, .04, .04, 1)
    for sid in ("sign.S-P13", "sign.S-P14"):
        m = rlib.material(sid)
        m.diffuse_color = (.86, .87, .87, 1)


def post_checks(asset_id, paint="car_paint_white"):
    """After parts.finish(): livery face orientation (front faces must face outwards, +-Y), UV stretch without the
    0..1 sign faces, material areas and per-LOD sign-face survival. Returns a dict (also printed)."""
    out = {}
    for lod in ("_LOD0", "_LOD1", "_LOD2"):
        ob = bpy.data.objects.get(asset_id + lod)
        if ob is None:
            continue
        names = [m.name for m in ob.data.materials]
        area = {}
        for p in ob.data.polygons:
            if names[p.material_index].startswith("sign."):
                area[names[p.material_index]] = area.get(names[p.material_index], 0) + p.area
        out["sign_area" + lod] = {k: round(v, 3) for k, v in area.items()}
    ob = bpy.data.objects[asset_id + "_LOD0"]
    names = [m.name for m in ob.data.materials]
    sign = [n for n in names if n.startswith("sign.")]
    if sign:
        frac, tot = check_orientation(ob, sign, lambda c: (0, 1 if c.y > 0 else -1, 0))
        out["sign_faces_outward_area_fraction"] = frac
        if frac < .99:
            raise RuntimeError("%s: livery faces face inwards (%.3f)" % (asset_id, frac))
    if paint in names:
        lo = min(v.co.z for v in ob.data.vertices); hi = max(v.co.z for v in ob.data.vertices)
        zc = lo + (hi - lo) * .45
        frac, tot = check_orientation(ob, [paint], lambda c: (c.x * .3, c.y, c.z - zc))
        out["paint_faces_outward_area_fraction"] = frac
        if frac < .8:
            raise RuntimeError("%s: body paint faces face inwards (%.3f)" % (asset_id, frac))
    out["uv_stretched_area_lod0_excluding_sign_faces"] = uv_stretch_excluding(ob)
    out["material_area_m2"] = material_area(ob)
    print("POSTCHECK", asset_id, out)
    return out


def textured_livery_views(out_dir, asset_id, views, sign_dir):
    """Workbench close-ups with the sign faces textured (preview copy composited over white): development aid."""
    import numpy as np
    from pathlib import Path
    scene = bpy.context.scene
    ob = bpy.data.objects[asset_id + "_LOD0"]
    hidden = []
    for o in scene.objects:
        if o is not ob and o.type == "MESH" and not o.hide_render:
            o.hide_render = True; hidden.append(o)
    for m in ob.data.materials:
        if not m.name.startswith("sign."):
            continue
        tex = m.name[5:]
        src = Path(sign_dir) / tex / (tex + "_BaseColor.png")
        img = bpy.data.images.load(str(src))
        px = np.array(img.pixels[:]).reshape(-1, 4)
        a = px[:, 3:4]
        px[:, :3] = px[:, :3] * a + (1 - a) * np.array([.86, .87, .87])
        px[:, 3] = 1
        img.pixels[:] = px.ravel().tolist()
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
        nt.nodes.active = tn
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    cam = bpy.data.objects.new("liv_cam", bpy.data.cameras.new("liv_cam"))
    scene.collection.objects.link(cam); scene.camera = cam
    paths = []
    for name, loc, look, lens in views:
        cam.location = V(loc)
        cam.rotation_euler = (V(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        p = Path(out_dir) / ("%s_%s.png" % (asset_id, name))
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(str(p))
    bpy.data.objects.remove(cam)
    for o in hidden:
        o.hide_render = False
    print("LIVERY_PREVIEWS", paths)
    return paths


def update_manifest(out_dir, extra):
    """Merge extra keys into <out_dir>/manifest.json (post-export checks, notes)."""
    import json
    from pathlib import Path
    f = Path(out_dir) / "manifest.json"
    m = json.loads(f.read_text())
    m.update(extra)
    f.write_text(json.dumps(m, indent=1))
