"""Airport helpers for the GITEX photoreal pass (recipes/gitex/airport/*.py), on top of rlib.Builder + parts + _gxlib.
Additive only; nothing here changes rlib.py / parts.py.

  * loft(): skin through rings of points (same count per ring) with metric UVs (u = arc length along the ring,
    v = path length along the loft), optional pole caps / flat caps, per-segment materials.
  * airfoil(): NACA 4-digit style section (cosine spacing, small finite trailing edge) as a closed 2D loop.
  * section(): an airfoil placed in 3D from a leading-edge point, a chord direction and a thickness direction.
  * surface patches: conform flat 2D outlines (windows, door seams) onto an analytic surface with an offset.
"""
import os, sys, math
AIRPORT = os.path.dirname(os.path.abspath(__file__))
GITEX = os.path.dirname(AIRPORT)
if GITEX not in sys.path:
    sys.path.insert(0, GITEX)
import _gxlib  # noqa: F401  (extends parts.ALLOWED with the Unity-only names, preview colours)
import parts as P
import rlib
from mathutils import Vector, Matrix

V = Vector


def loft(b, rings, mat, closed=True, pole0=None, pole1=None, cap0=False, cap1=False):
    """Skin through `rings` (list of point lists, equal length). closed: each ring is a closed loop (seam vertex is
    duplicated for clean UVs). mat: material id, or a list with one id per ring segment (len = n for closed rings,
    n - 1 for open ones). pole0/pole1: points that close the first/last ring with a triangle fan (nose tips).
    cap0/cap1: flat n-gon caps. Returns the side faces."""
    rings = [[V(p) for p in r] for r in rings]
    n = len(rings[0])
    nseg = n if closed else n - 1
    mats = mat if isinstance(mat, (list, tuple)) else [mat] * nseg
    # u: cumulative arc length per ring; v: cumulative distance per column
    us = []
    for r in rings:
        u = [0.0]
        for i in range(nseg):
            u.append(u[-1] + (r[(i + 1) % n] - r[i]).length)
        us.append(u)
    vs = [[0.0] * (nseg + 1)]
    for k in range(1, len(rings)):
        prev = vs[-1]
        vs.append([prev[i] + (rings[k][i % n] - rings[k - 1][i % n]).length for i in range(nseg + 1)])
    verts = []
    for r in rings:
        vv = [b.bm.verts.new(p) for p in r]
        if closed:
            vv.append(b.bm.verts.new(r[0]))
        verts.append(vv)
    groups = {}
    faces = []
    for k in range(len(rings) - 1):
        for i in range(nseg):
            q = (verts[k][i], verts[k][i + 1], verts[k + 1][i + 1], verts[k + 1][i])
            try:
                f = b.bm.faces.new(q)
            except ValueError:
                continue
            uv = [(us[k][i], vs[k][i]), (us[k][i + 1], vs[k][i + 1]), (us[k + 1][i + 1], vs[k + 1][i + 1]), (us[k + 1][i], vs[k + 1][i])]
            b._uv_quad(f, uv)
            groups.setdefault(mats[i], []).append(f)
            faces.append(f)
    for which, pole in ((0, pole0), (-1, pole1)):
        if pole is None:
            continue
        pv = b.bm.verts.new(V(pole))
        ring = verts[which]
        vrow = vs[which]
        dpole = [(V(pole) - rings[which][i % n]).length for i in range(nseg + 1)]
        for i in range(nseg):
            tri = (ring[i], ring[i + 1], pv) if which == 0 else (ring[i + 1], ring[i], pv)
            try:
                f = b.bm.faces.new(tri)
            except ValueError:
                continue
            sgn = -1 if which == 0 else 1
            uvs = {ring[i]: (us[which][i], vrow[i]), ring[i + 1]: (us[which][i + 1], vrow[i + 1]),
                   pv: ((us[which][i] + us[which][i + 1]) / 2, vrow[i] + sgn * (dpole[i] + dpole[i + 1]) / 2)}
            for loop in f.loops:
                loop[b.uv].uv = uvs[loop.vert]
            groups.setdefault(mats[i], []).append(f)
    capf = []
    for which, on in ((0, cap0), (-1, cap1)):
        if on:
            ring = verts[which][:n]
            try:
                f = b.bm.faces.new(ring[::-1] if which == 0 else ring)
                b._planar_uv(f)
                capf.append(f)
            except ValueError:
                pass
    for m, fs in groups.items():
        b._finish(fs, m, uv_done=True)
    if capf:
        b._finish(capf, mats[0], uv_done=True)
    return faces


def airfoil(t=.12, n=18, camber=0.0, cpos=.4, te=1.0):
    """Closed 2D section [(x, y)], x 0 (LE) .. 1 (TE) along the chord, y thickness direction. Starts at the TE upper
    surface, runs over the LE and back along the lower surface (2n points). NACA 4-digit thickness (open TE ~0.2 %)
    and mean line (camber m at cpos). te < 1 truncates the chord (flap cut-off)."""
    xs = [(1 - math.cos(math.pi * i / n)) / 2 * te for i in range(n + 1)]   # 0 .. te

    def yt(x):
        return 5 * t * (.2969 * math.sqrt(x) - .126 * x - .3516 * x * x + .2843 * x ** 3 - .1015 * x ** 4)

    def yc(x):
        if camber <= 0:
            return 0.0
        m, p = camber, cpos
        return m / p ** 2 * (2 * p * x - x * x) if x < p else m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x * x)
    up = [(x, yc(x) + yt(x)) for x in xs]
    lo = [(x, yc(x) - yt(x)) for x in xs]
    return up[::-1][:-1] + lo          # TE upper -> LE -> TE lower (LE point once)


def section(le, chord_dir, thick_dir, chord, prof):
    """3D points of a 2D section `prof` [(x, y)] scaled by chord, x along chord_dir from the LE point, y along thick_dir."""
    le, cd, td = V(le), V(chord_dir).normalized(), V(thick_dir).normalized()
    return [le + cd * (x * chord) + td * (y * chord) for x, y in prof]


def rounded_rect(w, h, r, seg=4):
    """2D rounded rectangle outline centred at 0 (CCW), corner radius r."""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        cx, cy = sx * (w / 2 - r), sy * (h / 2 - r)
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def patch(b, pts3, mat, centre=None):
    """One n-gon through 3D points (conformed outline), metric planar UVs; optionally fan-triangulated around centre."""
    vs = [b.bm.verts.new(V(p)) for p in pts3]
    faces = []
    if centre is None:
        try:
            f = b.bm.faces.new(vs)
            b._planar_uv(f); faces.append(f)
        except ValueError:
            pass
    else:
        c = b.bm.verts.new(V(centre))
        for i in range(len(vs)):
            try:
                f = b.bm.faces.new((vs[i], vs[(i + 1) % len(vs)], c))
                b._planar_uv(f); faces.append(f)
            except ValueError:
                pass
    b._finish(faces, mat, uv_done=True)
    return faces


def strip(b, pts3, normals, width, mat, closed=True, lift=0.0):
    """Thin flat band (seam / outline line) of `width` along a 3D polyline lying on a surface (per-point normals).
    Two-sided band: the outward face only; lift = extra offset along the normal."""
    n = len(pts3)
    segs = n if closed else n - 1
    rows_a, rows_b = [], []
    for i in range(n):
        p, nn = V(pts3[i]), V(normals[i]).normalized()
        a, c = V(pts3[(i - 1) % n] if closed or i > 0 else pts3[i]), V(pts3[(i + 1) % n] if closed or i < n - 1 else pts3[i])
        t = (c - a).normalized()
        side = nn.cross(t).normalized()
        rows_a.append(p + nn * lift + side * width / 2)
        rows_b.append(p + nn * lift - side * width / 2)
    return loft(b, [rows_a, rows_b], mat, closed=closed)


def look_views(items):
    """[(name, cam, look, lens)] with Vector conversion."""
    return [(n, V(c), V(l), lens) for n, c, l, lens in items]
