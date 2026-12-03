"""Dressed distillation columns for gitex-02 (gx.refinery.column_dressing and siblings), worker `process`.

The three original towers live inside the single renderer "Oil refinery environment/Distillation interconnect"
(Tower() in ProcessFieldAndRefinery.cs: shell r, dark skirt r*1.03 to 2.4 m, plinth r+1 to 0.36 m, six thin
platform rings whose zinc hoop and yellow rails reach r + 0.58, a ladder at x+r+-0.27, two pipes at ~1.1 r, cone top
to h). Hiding that renderer would also hide the grids, drums and the floating slabs, so each dressed column here is
built as an ENVELOPE: insulated shell radius >= original r + 0.6 and a 2:1 head whose surface stays above the
original cone, so every original tower part is inside the new shell and nothing needs to be hidden.

Column (Blender, axis at the origin before recentring; +Y = the reference camera side, angle 90 deg = +Y, 0 = +X =
Codex -x = towards the west structure): concrete foundation, steel skirt with access opening, vent holes, base ring
and 24 anchor chairs; aluminium-jacketed shell with jacket bands; 2:1 head and top vapour nozzle; ring platforms
(grating, toe ring, yellow top/knee rails, knee brackets) with outside caged ladders standing on square ladder
landings and rail gaps at the heads; manways with hinged covers facing the camera; feed, overhead vapour (insulated,
down the west side to the structure) and reboiler-return lines with guide brackets; level bridle; pressure gauges;
davit on the top platform (optional)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from rlib import frame_matrix as fm
from mathutils import Vector, Matrix

V = Vector


def pol(a_deg, rad, z=0.0):
    a = math.radians(a_deg)
    return V((rad * math.cos(a), rad * math.sin(a), z))


def build(b, r, tangent, platforms, ladder_angles, top_z=None, davit=True, overhead_nps=16, feed_nps=8,
          line_end_x=None, line_y=6.5, manway_levels=None, seg=64, line_angle=0.0, overhead_top=True):
    """r: jacket radius; tangent: top tangent line height; platforms: deck tops (last = top platform);
    ladder_angles[k]: angle of the ladder from platform k to k+1 (degrees); top_z: top of the vapour nozzle flange
    (defaults to the head apex + 0.45); line_end_x: X where the overhead/feed lines end (towards the structure)."""
    ro = r + 1.15                                       # platform outer radius
    apex = tangent + r * .5
    top_z = top_z if top_z is not None else apex + .45
    # ------------------------------------------------------------------ foundation, skirt, base ring, anchor chairs
    b.lathe([(r + .65, -P.EMBED), (r + .65, .35), (r + .6, .4), (0, .4)], G.CONC, segments=48)
    b.lathe([(r + .2, .4), (r + .2, .45), (r, .45)], G.GREY, segments=seg)
    b.cylinder((0, 0, .45), (0, 0, 3.0), r, G.GREY, segments=seg, caps=False)
    for i in range(24):
        a = 360 * i / 24
        dv = pol(a, 1.0)
        P.anchor_bolt(b, dv * (r + .1) + V((0, 0, .45)), .03, proj=.07)
        t = dv.cross(V((0, 0, 1)))
        M = Matrix((dv, t, V((0, 0, 1)))).transposed()
        b.box(dv * (r + .1) + V((0, 0, .62)), (.2, .18, .02), G.GREY, rot=M)
        for s in (-1, 1):
            b.box(dv * (r + .09) + t * s * .08 + V((0, 0, .54)), (.2, .012, .18), G.GREY, rot=M)
    # access opening (framed, dark) facing the camera, vent holes, nameplate, earthing strap
    M = Matrix((pol(180, 1.0), V((0, 0, 1)), pol(90, 1.0))).transposed()
    with b.frame(Matrix.Translation(pol(90, r)) @ M.to_4x4()):
        b.box((0, 1.4, .03), (.8, 1.2, .06), G.GREY)
        b.box((0, 1.4, .061), (.62, 1.02, .004), G.BLACK)
    for a in (45, 135, 225, 315):
        with b.frame(Matrix.Translation(pol(a, r) + V((0, 0, 2.6))) @ Matrix((pol(a + 90, 1.0), V((0, 0, 1)), pol(a, 1.0))).transposed().to_4x4()):
            b.cylinder((0, 0, 0), (0, 0, .04), .1, G.GREY, segments=12)
            b.cylinder((0, 0, .041), (0, 0, .043), .08, G.BLACK, segments=12)
    P.nameplate(b, pol(70, r + .003) + V((0, 0, 1.6)), pol(70, 1.0), w=.3, h=.18)
    b.box(pol(120, r + .015) + V((0, 0, .6)), (.04, .04, .4), "copper")
    # ------------------------------------------------------------------ shell, bands, head, top nozzle
    b.cylinder((0, 0, 3.0), (0, 0, tangent), r, G.CLAD, segments=seg, caps=False)
    b.lathe([(r + .08, 2.95), (r + .08, 3.05), (r, 3.05)], G.CLAD, segments=seg, caps=False)
    z = 3.6
    while z < tangent - .3:
        b.cylinder((0, 0, z), (0, 0, z + .03), r + .004, G.CLAD, segments=seg, caps=False)
        z += 1.0
    prof = [(r * math.cos(math.pi / 2 * i / 8), r * .5 * math.sin(math.pi / 2 * i / 8)) for i in range(9)]
    prof[-1] = (0, r * .5)
    b.lathe(prof, G.CLAD, segments=seg, base=(0, 0, tangent))
    nr = G.OD[overhead_nps] / 2
    b.cylinder((0, 0, apex - .2), (0, 0, top_z - .06), nr, G.PIPE, segments=32)
    b.cylinder((0, 0, top_z - .1), (0, 0, top_z), nr + .14, G.PIPE, segments=32)
    # ------------------------------------------------------------------ platforms, ladder landings, ladders
    n = len(platforms)
    for k, pz in enumerate(platforms):
        top_plat = (k == n - 1)
        rr = r if not top_plat else r * math.sqrt(max(.05, 1 - ((pz - tangent) / (r * .5)) ** 2)) if pz > tangent else r
        gaps = []
        if k < n - 1:
            gaps.append((ladder_angles[k], 1.0))
        if k > 0:
            gaps.append((ladder_angles[k - 1], .8))
        G.ring_platform(b, (0, 0), pz, rr + .1, ro, rail=True, bracket_r=rr, brackets=12, seg=seg, gaps=tuple(gaps))
        if k < n - 1:
            a = ladder_angles[k]
            dv = pol(a, 1.0); t = dv.cross(V((0, 0, 1)))
            c = dv * (ro + .45) + V((0, 0, pz))
            M = Matrix((t, dv, V((0, 0, 1)))).transposed()
            b.box(c - V((0, 0, .015)), (1.1, 1.0, .03), G.GRATE, rot=M)
            for s in (-1, 1):
                b.box(c + t * s * .55 - V((0, 0, .09)), (.06, 1.0, .12), G.GALV, rot=M)
                G.angle_brace(b, dv * (rr + .02) + t * s * .5 + V((0, 0, pz - 1.3)), c + t * s * .5 + dv * .4 - V((0, 0, .15)), .065, .007, G.GREY)
                q0 = dv * (ro - .03) + t * s * .5 + V((0, 0, pz))
                q1 = dv * (ro + .9) + t * s * .55 + V((0, 0, pz))
                P.rail_posts(b, [q0, q1], height=1.1, mat=G.YEL, post_every=1.2)
            rise = platforms[k + 1] - pz
            P.ladder(b, dv * (ro + .5) + V((0, 0, pz)), rise, -dv, width=.45, mat=G.YEL, cage=True, cage_from=2.2, ext=1.0, standoff=.2)
            for zz in [pz + 1.4 + 1.8 * j for j in range(int((rise - 1.4) / 1.8) + 1)]:
                for s in (-1, 1):
                    G.member(b, dv * (r - .02) + t * s * .225 + V((0, 0, zz)), dv * (ro + .5) + t * s * .225 + V((0, 0, zz)), .045, G.YEL)
    # ------------------------------------------------------------------ manways facing the camera, gauges
    for k, pz in enumerate(manway_levels if manway_levels is not None else platforms[1:-1]):
        a = 90 + (12 if k % 2 else -12)
        G.manway(b, pol(a, r - .05) + V((0, 0, pz + 1.0)), pol(a, 1.0), r=.3, mat=G.CLAD, cover_mat=G.GREY)
    for pz in platforms[:-1]:                                       # pressure transmitters on 2 in nozzles
        a = 72
        base = pol(a, r - .02) + V((0, 0, pz + 1.45))
        end = G.nozzle(b, base, pol(a, 1.0), 2, length=.18, blind=True)
        b.box(end + pol(a, .03) + V((0, 0, .1)), (.1, .1, .14), G.GREY, bevel=.01)
    # ------------------------------------------------------------------ lines (west side, towards the structure)
    with b.frame(Matrix.Rotation(math.radians(line_angle), 4, 'Z')):
        xe = line_end_x if line_end_x is not None else ro + 1.2
        rov = G.OD[overhead_nps] / 2 + .08
        rl = ro + .75
        if overhead_top:
            G.ins_route(b, [V((0, 0, top_z + .3)), V((0, 0, top_z + .9)), V((rl, 0, top_z + .9)), V((rl, 0, line_y)), V((xe, 0, line_y))],
                        overhead_nps, ins=.08, band_every=1.2)
            b.cylinder((0, 0, top_z), (0, 0, top_z + .3), G.OD[overhead_nps] / 2 + .08, G.CLAD, segments=32)
            gtop = tangent - .5
        else:                                                          # vapour outlet on the shell just under the head
            zo = tangent - .6
            G.ins_route(b, [V((r - .05, 0, zo)), V((rl, 0, zo)), V((rl, 0, line_y)), V((xe, 0, line_y))], overhead_nps, ins=.08, band_every=1.2)
            gtop = zo - 1.0
        fa = 25
        fz = platforms[min(2, n - 2)] + 1.0
        rf = G.OD[feed_nps] / 2 + .06
        fn = pol(fa, r - .05) + V((0, 0, fz))
        b.cylinder(fn, pol(fa, r + .3) + V((0, 0, fz)), G.OD[feed_nps] / 2 + .02, G.CLAD, segments=24)
        drop = pol(fa, rl - .3)
        G.ins_route(b, [pol(fa, r + .3) + V((0, 0, fz)), drop + V((0, 0, fz)), drop + V((0, 0, line_y - .9)), V((xe, drop.y, line_y - .9))],
                    feed_nps, ins=.06, band_every=1.2)
        for zz in [line_y + 1.2 + 4.0 * j for j in range(int((gtop - line_y - 1.2) / 4.0) + 1)]:
            G.member(b, pol(0, r) + V((0, 0, zz)), pol(0, rl - rov) + V((0, 0, zz)), (.1, .08), G.GREY)
            b.box(pol(0, rl) + V((0, 0, zz)), (.12, rov * 2 + .1, .1), G.GREY)
        for zz in [line_y + .2 + 3.5 * j for j in range(int((fz - line_y - .5) / 3.5) + 1)]:
            G.member(b, pol(fa, r) + V((0, 0, zz)), pol(fa, rl - .3 - rf) + V((0, 0, zz)), (.08, .08), G.GREY)
        for x in (xe - .3,):
            for y in (0.0, drop.y):
                yy = line_y if y == 0.0 else line_y - .9
                rr_ = rov if y == 0.0 else rf
                G.member(b, V((x, y, 0.0)), V((x, y, yy - rr_)), (.2, .2), G.GREY)
                b.box(V((x, y, .15)), (.5, .5, .3 + P.EMBED), G.CONC)
    # reboiler return (east-back) to grade, level bridle (back-right)
    ra = 200
    G.bare_route(b, [pol(ra, r - .05) + V((0, 0, 3.6)), pol(ra, r + 1.0) + V((0, 0, 3.6)), pol(ra, r + 1.0) + V((0, 0, .05))], 12)
    P.grade_sleeve(b, *pol(ra, r + 1.0)[:2], G.OD[12] / 2)
    la = -60
    for zz in (3.4, 6.6):
        G.bare_route(b, [pol(la, r - .05) + V((0, 0, zz)), pol(la, r + .45) + V((0, 0, zz))], 2)
    b.cylinder(pol(la, r + .5) + V((0, 0, 3.2)), pol(la, r + .5) + V((0, 0, 6.8)), .045, G.PIPE, segments=16)
    b.box(pol(la, r + .62) + V((0, 0, 5.0)), (.12, .12, .25), G.GREY)
    b.box(pol(la, r + .5) + V((0, 0, 4.4)), (.16, .16, .9), "glass")
    # davit on the top platform (camera side)
    if davit:
        pz = platforms[-1]
        dv = pol(105, 1.0)
        q = dv * (r + .45) + V((0, 0, pz))
        b.cylinder(q - V((0, 0, .05)), q + V((0, 0, 3.0)), G.OD[6] / 2, G.YEL, segments=16)
        G.bare_route(b, [q + V((0, 0, 2.9)), q + V((0, 0, 3.3)), q + dv * 1.9 + V((0, 0, 3.3))], 4, mat=G.YEL)
        hk = q + dv * 1.75 + V((0, 0, 3.2))
        b.cylinder(hk, hk - V((0, 0, .6)), .012, G.BLACK, segments=6)
        b.torus(hk - V((0, 0, .64)), pol(195, 1.0), .05, .012, G.GALV, segments=12, segments2=6)
    return {"apex": apex, "top_z": top_z, "platform_outer_r": ro}
