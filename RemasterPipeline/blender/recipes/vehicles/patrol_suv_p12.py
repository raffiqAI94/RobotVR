"""veh.patrol_suv_p12 - fictional electric traffic-patrol SUV, call sign P-12 (catalogue PATROL-UNIT-01).

Upgrade-in-place visual for PATROL-UNIT-01 (mesh ElectricPatrolSUV.asset, scene pos (-4.8, 0.1, -9.0), yaw -79). The
overlay object PatrolDoorGraphics (same transform) is hidden by the integrator; its door graphics are part of this mesh.
Built in the ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw -79 (the object's own yaw).
  Blender +X = original local +x = vehicle FRONT (original WarmWhite headlamps at +x, Brake lamps at -x),
  Blender +Y = original local +z = vehicle LEFT side, +Z up; z 0 = ground (tyres on z 0).
Original local bounds (Blender axes): x -2.431..2.455, y -1.238..1.238, z 0..1.901 (light bar). Original wheels: centres
x -1.47 / 1.48, z 0.394, tyre dia 0.79.
This vehicle: 4.78 x 1.93 m body (2.15 m over mirrors), 1.69 m roof, 1.79 m over the light bar, wheelbase 2.90 m (axles
x 1.46 / -1.44), 255/50 R20 tyres, track 1.63 m. Inside the original bounds; rear kept at x >= -2.39 so the separate
CallSign stand (local x -2.98..-2.23, base slab only 0.18 m high where x > -2.40) stays clear.

Frozen quiz fact: "P-12" is on the vehicle - geometry text (Latin, DejaVu Sans Bold) on the roof (0.26 m cap height, read
from the left / from above), on both rear quarters (0.11 m) and on the tailgate (0.09 m); the S-P14 livery face
("TRAFFIC PATROL 12" + Arabic, rendered by the signage pipeline) is on both doors as a 1.4 x 0.3 m slab mapped UV 0..1
(slot sign.S-P14). Arabic is only ever in that texture, never geometry.
Fictional livery: white body, car_paint_blue band with a painted_steel_green pinstripe, black arch flares and cladding,
low-profile light bar (blue / red modules under a clear lens), black push bar, roof rails. No emblems, no real agency.
The robot lands at local (-2.79, 4.54) (+Y side, behind) and aims at (-0.20, 0.885, 1.26): the left B-pillar / window line.
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import parts as P
import rlib
import _vehlib as VL
from _vehlib import V, BLK, GLASS, RUB, CHROME, RED, EMI, GREY
from mathutils import Vector, Matrix

ASSET = "veh.patrol_suv_p12"
PAINT = "car_paint_white"
BLUE, GREEN = "car_paint_blue", "painted_steel_green"
SIGN = "sign.S-P14"


def build():
    rlib.reset()
    b = rlib.Builder(ASSET)
    cp = {}
    nf = lambda: sum(len(f.verts) - 2 for f in b.bm.faces)
    XF, XR, W = 2.39, -2.39, .965
    XWF, XWR, ZW, RT = 1.46, -1.44, .37, .3815
    YW, TW = .815, .255
    ARCH, DROP = RT + .035, .05
    t_base = [.04, .12, .2, .23, .26, .28, .35, .42, .5, .58, .66, .7, .72, .74, .77, .82, .88, .95]
    body = VL.Body(
        XF, XR, W,
        zs=[(XF, .955), (2.1, .99), (1.46, 1.035), (1.2, 1.06), (.3, 1.085), (-1.0, 1.10), (-1.9, 1.115), (XR, 1.09)],
        zt=[(XF, 1.02), (2.1, 1.065), (1.6, 1.095), (1.22, 1.125), (-2.17, 1.16), (XR, 1.145)],
        zb=[(XF, .40), (2.0, .38), (1.6, .33), (1.2, .30), (-1.1, .30), (-1.7, .35), (-2.1, .40), (XR, .42)],
        zu=[(XF, .36), (2.0, .26), (1.5, .21), (-1.5, .21), (-2.0, .28), (XR, .38)],
        side=[(0, .955), (.1, .98), (.3, .995), (.45, 1.0), (.62, .997), (.70, .99), (.74, 1.0), (.77, .993), (1, .955)],
        taper=[(XF, .95), (2.0, .98), (1.46, 1.0), (-1.44, 1.0), (-2.0, .985), (XR, .965)],
        Lf=.38, pf=2.3, Lr=.28, pr=3.0, r_sh=.03, cabin=(-2.17, 1.20), z_in=.42,
        wheels=[(XWF, ZW, ARCH, DROP), (XWR, ZW, ARCH, DROP)], y_in=YW - TW * .53 - .035,
        nose=(.5, .62, .08, .95, .06, .42), tail=(.35, .8, .03, 1.1, .06, .45),
        step=.07, fine=.04, face_step=.055, t_rows=t_base, n_d=6, paint=PAINT, arch_flare=0.0)
    sg = body.sigma_of_x
    S_END = body.total
    # --- panel gaps
    body.groove_row("D", .10, x=(1.205, XF - .14))                    # bonnet shut line
    body.groove_station(1.05, t=(.12, 1))                             # front door front
    body.groove_station(-.10, t=(.12, 1))                             # B
    body.groove_station(-.97, t=(.12, 1))                             # rear door rear (in front of the rear arch)
    body.groove_row("S", .12, x=(-.97, 1.05))                         # door bottoms above the cladding
    body.groove_row("S", .66, x=(XR, XR + .2))                        # tailgate lower edge
    # --- cladding, bands, livery colours
    body.rule(BLK, "S", (0, .12))                                     # rocker / bumper cladding all round
    s_f0, s_f1 = sg(XF - .2), sg(XWF + ARCH + DROP + .02)
    s_d0, s_d1 = sg(XWF - ARCH - DROP - .02), sg(XWR + ARCH + DROP + .02)
    s_r0, s_r1 = sg(XWR - ARCH - DROP - .02), sg(XR + .16)
    for a, c in ((s_f0, s_f1), (s_d0, s_d1), (s_r0, s_r1)):
        body.rule(BLUE, "S", (.28, .42), sigma=(a, c))
        body.rule(GREEN, "S", (.23, .26), sigma=(a, c))
    # --- front: slim headlamps, gloss-black closed EV panel with a light strip, lower intake, skid plate
    s_hl1 = sg(XF - .30)
    body.recess((.48, s_hl1), (.77, .95), depth=.024, mat=BLK, lens=GLASS, bands=[(EMI, (.88, .95)), (CHROME, (.77, .82))],
                modules=[(.62, .82, .028, CHROME), (.78, .82, .028, CHROME)])
    body.recess((0, .46), (.72, .95), depth=.008, mat=BLK, lens=GLASS, bands=[(EMI, (.88, .95))])
    body.recess((0, .66), (.14, .42), depth=.035, mat=BLK, lens=None)
    body.rule(GREY, "S", (0, .12), sigma=(0, .55))                    # skid plate
    # --- rear: corner lamps, light strip across the tailgate, diffuser
    s_tl0 = sg(XR + .25)
    body.recess((s_tl0, S_END - .46), (.72, .95), depth=.012, mat=RED, lens=None, bands=[(BLK, (.82, .85))])
    body.rule(RED, "S", (.88, .95), sigma=(S_END - .46, S_END))
    body.rule(GREY, "S", (0, .12), sigma=(sg(XR + .2), S_END))
    body.build(b)
    cp["body"] = nf()
    # --- greenhouse
    rz_edge = VL.Curve([(.3, 1.625), (-.4, 1.645), (-1.5, 1.64), (-2.0, 1.62)])
    ry = VL.Curve([(.3, .64), (-.6, .69), (-2.0, .67)])
    roof_z = lambda x, y: rz_edge(x) + .04 * (1 - min(abs(y) / ry(x), 1) ** 2)
    rows = [0, .04, .05, .14, .26, .38, .5, .62, .74, .84, .93, .94, .96, .98, 1.0]
    knots = [(.92, .22, 2), (.86, .16, 11), (-.06, -.08, 2), (-.14, -.16, 9), (-.96, -.92, 1), (-1.02, -.98, 7), (-1.80, -1.78, 3),
             (-2.06, -1.96, 0)]
    rules = [dict(seg="side", r=(2, 3), t=(0, 1), mat=BLK), dict(seg="side", r=(4, 5), t=(0, 1), mat=BLK),
             dict(seg="side", r=(6, 7), t=(0, 1), mat=BLK),
             dict(seg="side", r=(1, 6), t=(0, .05), mat=BLK), dict(seg="side", r=(1, 6), t=(.93, .97), mat=BLK),
             dict(seg="ws", r=(0, 1), t=(0, .04), mat=BLK), dict(seg="ws", r=(0, .93), t=(.96, 1), mat=BLK),
             dict(seg="rs", r=(0, 1), t=(0, .05), mat=BLK), dict(seg="rs", r=(0, .9), t=(.94, 1), mat=BLK)]
    windows = [("windscreen", "ws", (0, .93), (.04, .96)), ("front_door", "side", (1, 2), (.05, .93)),
               ("rear_door", "side", (3, 4), (.05, .93)), ("quarter", "side", (5, 6), (.05, .93)),
               ("tailgate", "rs", (0, .9), (.05, .94))]
    gh = VL.Greenhouse(body, ws=(1.17, 1.135, .26), side_knots=knots, rs=(-2.20, 1.165, -1.99), roof_z=roof_z, roof_y=ry,
                       rows=rows, windows=windows, rules=rules, paint=PAINT, bulge_ws=.035, bulge_side=.012, bulge_rs=.015)
    gh.build(b)
    VL.bridge(b, body, gh, "front", BLK)
    VL.bridge(b, body, gh, "rear", BLK, rise=.004)
    VL.belt_seal(b, gh, mat=BLK)
    cp["greenhouse"] = nf()
    # --- wheels + arch flares
    for xw in (XWF, XWR):
        for s in (1, -1):
            VL.wheel(b, (xw, s * YW, ZW), s, RT, TW, .254, spokes=5, rim_mat=GREY, style="solid", caliper_mat=BLK)
            VL.arch_cladding(b, body, xw, ZW, ARCH, DROP, s)
    cp["wheels"] = nf()
    # --- mirrors, handles, charge flap
    for s in (1, -1):
        y0, zb_ = body.belt(1.0)
        VL.mirror_unit(b, (1.0, s * (y0 + .01), zb_ + .01), s, PAINT, length=.19, h=.15, d=.11, cap_mat=BLK)
        VL.flush_handle(b, body, .30, 1.035, s, BLK)
        VL.flush_handle(b, body, -.62, 1.045, s, BLK)
    p, n = body.side_point(1.95, .92, 1)
    M = VL.side_frame(p, n)
    VL.rbox(b, (0, 0, .001), (.17, .13, .003), BLK, r=.02, frame=M)            # charge-port flap (left front wing)
    VL.rbox(b, (0, 0, .003), (.16, .12, .004), PAINT, r=.018, frame=M)
    # --- livery: S-P14 faces on both doors, P-12 call signs
    for s in (1, -1):
        grid, nrm, uvf = VL.livery(body, SIGN, -.06, .855, 1.4, .3, s, off=.003)
        VL.slab_grid(b, grid, nrm, 0.0, .001, SIGN, mat_back=PAINT, uv_front=uvf)
        VL.text_on_side(b, body, "P-12", -1.86, 1.0, .11, s, BLUE)
    zr = roof_z(-1.25, 0) + .014
    VL.text(b, "P-12", .26 / .73, VL.text_frame((-1.25, 0, zr + .002), (-1, 0, 0), (0, -1, 0)), BLUE, depth=.0015)
    x_tg = XR + .03 * VL.smooth(.8, 1.1, .92)
    VL.text(b, "P-12", .09 / .73, VL.text_frame((x_tg - .006, 0, .92), (0, -1, 0), (0, 0, 1)), BLUE, depth=.0015)
    # --- plates (fictional)
    zp = .55
    xpf = XF - .06 * VL.smooth(.62, .42, zp) - .08 * VL.smooth(.62, .95, zp)
    VL.plate(b, (xpf + .012, 0, zp), (1, 0, 0), s="TX 1207")
    zrp = .76
    xpr = XR + .03 * VL.smooth(.8, 1.1, zrp) + .06 * VL.smooth(.8, .45, zrp)
    VL.plate(b, (xpr - .01, 0, zrp), (-1, 0, 0), s="TX 1207")
    # --- push bar (black powder-coated tube, bolted through the bumper)
    for s in (1, -1):
        y = s * .36
        zl, zh = .36, .86
        xb = XF + .02
        b.tube_path([(xb - .14, y, zl + .02), (xb, y, zl + .05), (xb, y, zh - .08), (xb - .06, y, zh)], .03, BLK, bend_radius=.08, segments=16)
        b.box((xb - .11, y, .56), (.2, .05, .06), BLK, bevel=.006)
    for z in (.50, .70):
        b.tube_path([(XF + .02, -.36, z), (XF + .02, .36, z)], .022, BLK, segments=14)
    b.box((XF + .02, 0, .60), (.02, .5, .16), BLK, bevel=.004)
    # --- roof rails, light bar, antennas
    for s in (1, -1):
        y = s * .56
        pts = [V((x, y, roof_z(x, y) + .014)) for x in (.12, -.4, -1.0, -1.5, -1.85)]
        b.sweep([p_ + V((0, 0, .045)) for p_ in pts], .013, BLK, segments=10)
        for p_ in (pts[0], pts[-1]):
            VL.rbox(b, (p_.x, p_.y, p_.z + .02), (.09, .04, .05), BLK, r=.012)
        VL.rbox(b, (pts[2].x, y, pts[2].z + .02), (.05, .03, .05), BLK, r=.01)
    xl = -.41
    zl0 = roof_z(xl, 0) + .014
    for s in (1, -1):                                                         # feet clamped to the roof
        VL.rbox(b, (xl, s * .5, zl0 + .015), (.12, .06, .04), BLK, r=.012)
    VL.rbox(b, (xl, 0, zl0 + .045), (.26, 1.22, .03), BLK, r=.05)            # base
    for k in range(8):
        y = -.55 + k * (1.1 / 7)
        mat = BLUE if y > .05 else (RED if y < -.05 else "painted_steel")
        if abs(y) > .05:
            VL.rbox(b, (xl, y, zl0 + .078), (.2, .12, .036), mat, r=.012)
    VL.rbox(b, (xl, 0, zl0 + .078), (.2, .1, .036), "painted_steel", r=.012)
    VL.rbox(b, (xl, 0, zl0 + .08), (.25, 1.21, .05), GLASS, r=.045)          # clear lens over the modules
    for x, h in ((-1.62, .13), (-1.72, .10)):
        z0 = roof_z(x, .2) + .014
        b.cylinder((x, .2, z0), (x, .2, z0 + .02), .018, BLK, segments=12)
        b.cylinder((x, .2, z0 + .02), (x, .2, z0 + h), .004, BLK, segments=6)
    # --- wipers
    for y0w, L in ((.48, .66), (-.12, .6)):
        p0 = V((1.19, y0w, 1.16))
        d = V((-.09, -1, .0)).normalized()
        b.tube_path([p0, p0 + d * L * .5 + V((-.02, 0, .01)), p0 + d * L + V((-.03, 0, .015))], .006, BLK, bend_radius=.05, segments=6)
        b.box(p0 + d * L * .6 + V((-.03, 0, .02)), (.025, L * .8, .008), BLK, rot=Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 3, "Z"))
        b.cylinder(p0 - V((0, 0, .015)), p0 + V((0, 0, .01)), .014, BLK, segments=12)
    zsp = roof_z(-1.99, 0) + .004
    VL.rbox(b, (-2.03, 0, zsp), (.13, 1.05, .035), BLK, r=.015)                # roof spoiler on the tailgate top edge
    VL.rbox(b, (-2.095, 0, zsp - .004), (.012, .32, .018), RED, r=.004)        # third brake lamp
    cp["details"] = nf()
    # --- interior (LHD: driver +Y), equipment in the boot
    zi = body.z_in
    VL.rbox(b, (.86, 0, .92), (.5, 1.62, .3), BLK, r=.06)
    VL.rbox(b, (1.06, 0, 1.07), (.26, 1.5, .05), BLK, r=.02)
    VL.rbox(b, (.66, 0, .76), (.34, .22, .3), BLK, r=.04)
    VL.rbox(b, (.56, .0, 1.12), (.08, .26, .18), BLK, r=.02)                   # mobile data terminal
    VL.rbox(b, (.2, 0, zi + .16), (.62, .22, .26), BLK, r=.04)
    VL.steering_wheel(b, (.58, .4, 1.02), (-1, 0, .5), R=.19)
    for yy in (.4, -.4):
        VL.seat(b, .16, yy, zi, w=.52, back_h=.62, cushion_z=.26)
    VL.seat(b, -.78, 0, zi, w=1.36, back_h=.62, cushion_z=.27, recline=.3, headrest=False)
    for yy in (-.45, 0, .45):
        VL.rbox(b, (-1.03, yy, 1.24), (.09, .26, .14), BLK, r=.035)
    VL.rbox(b, (-1.65, 0, zi + .16), (.5, 1.0, .3), GREY, r=.02)               # equipment case
    VL.rbox(b, (-1.65, 0, zi + .33), (.5, .3, .04), BLK, r=.01)
    VL.rbox(b, (-.3, 0, zi + .01), (2.4, 1.5, .02), RUB, r=.05)
    cp["interior"] = nf()
    return b, dict(body=body, gh=gh, roof_z=roof_z, cp=cp)


LAND = (-2.786, 4.542)
AIM = (-.201, .885, 1.257)


def views():
    v = V
    return [("hero", v((5.4, 4.6, 2.2)), v((0, 0, .8)), 40),
            ("robot_1p5m_6m", v((-1.2, 5.9, 1.5)), v((0, 0, .85)), 35),
            ("robot_landing", v((LAND[0], LAND[1], 1.25)), v(AIM), 35),
            ("front_3q", v((4.8, -3.0, 1.3)), v((.6, 0, .75)), 40),
            ("rear_3q", v((-4.9, -3.2, 1.6)), v((-.6, 0, .8)), 40),
            ("side_right", v((0, -7.2, 1.0)), v((0, 0, .85)), 40),
            ("close_livery", v((-.06, 2.6, .95)), v((-.06, .9, .86)), 40),
            ("close_rear_p12", v((-3.6, 1.6, 1.25)), v((-2.0, .4, .95)), 35),
            ("top_roof_p12", v((-.6, 0.01, 7.5)), v((-.6, 0, 1.6)), 35)]


if __name__ == "__main__":
    a = rlib.args()
    b, info = build()
    bpy = __import__("bpy")
    if a.variant == "dev":
        obj = b.build()
        bpy.context.scene.display.shading.show_backface_culling = True
        out = a.out / (ASSET + "_dev"); out.mkdir(parents=True, exist_ok=True)
        lo, hi = rlib.bounds([obj])
        print("DEV bounds", [round(x, 3) for x in lo], [round(x, 3) for x in hi], "tris", rlib.triangles(obj))
        tm = {}
        for pg in obj.data.polygons:
            n_ = obj.data.materials[pg.material_index].name
            tm[n_] = tm.get(n_, 0) + len(pg.vertices) - 2
        print("DEV tris/material", sorted(tm.items(), key=lambda kv: -kv[1]))
        print("DEV checkpoints", info.get("cp"))
        rlib.preview_views(out, ASSET, [obj], views=views())
        sys.exit(0)
    ENV = ((-2.431, -1.238, 0.0), (2.455, 1.238, 1.901))
    bpy.context.scene.display.shading.show_backface_culling = True
    VL.preview_colours()
    P.finish(ASSET, b, {
        "semantic": "vehicle_patrol_suv", "name": "Electric traffic-patrol SUV P-12 (PATROL-UNIT-01)", "scenario": "police",
        "catalogue_id": "PATROL-UNIT-01",
        "placement": {"upgrade_in_place": "PATROL-UNIT-01", "mesh": "ElectricPatrolSUV.asset", "offset": [0, 0, 0], "yaw_deg": -79,
                      "hide": "PatrolDoorGraphics (overlay at the same transform; its door graphics are in this mesh as sign.S-P14)",
                      "frame": "original ElectricPatrolSUV mesh frame: Blender +X = local +x (front), +Y = local +z (left side), +Z = up"},
        "frozen_facts": {"P-12": "geometry text on the roof (cap 0.26 m), both rear quarters (0.11 m) and the tailgate (0.09 m), "
                                 "material car_paint_blue on white; plus S-P14 'TRAFFIC PATROL 12' livery faces on both doors"},
        "livery": {"sign_faces": {SIGN: {"size_m": [1.4, .3], "count": 2, "centre_local_m": [-.06, "+-y side", .855],
                                         "uv": "0..1 over the face, u left->right as read from outside, v bottom->top"}},
                   "colours": "car_paint_white body, car_paint_blue band (z ~0.52-0.63) with painted_steel_green pinstripe, "
                              "black cladding and arch flares; fictional, no emblems"},
        "front": "+X (headlamps), as the original",
        "plates": "fictional geometry text 'TX 1207'",
        "aim_local_m": list(AIM), "landing_local_m": list(LAND),
        "original_bounds_m": [[-2.431, -1.238, 0], [2.455, 1.238, 1.901]]},
        box=(4.886, 2.476, 1.901), diag=(4.5, 9.0), tris=(30000, 90000), envelope=ENV, footprint=(-2.431, -1.238, 2.455, 1.238),
        colliders=[("body", (0, 0, .85), (4.76, 1.92, 1.6))], views=views())
    chk = VL.post_checks(ASSET)
    liv = VL.textured_livery_views(a.out / ASSET, ASSET, [("livery_left", V((-.06, 2.7, .95)), V((-.06, .9, .86)), 40), ("livery_right", V((-.06, -2.7, .95)), V((-.06, -.9, .86)), 40), ("livery_robot_landing", V((LAND[0], LAND[1], 1.25)), V((-.06, .9, .86)), 35)], os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "out", "signs", "police"))
    chk["livery_previews_textured"] = [os.path.basename(x) for x in liv]
    VL.update_manifest(a.out / ASSET, {"post_checks": chk})
