"""veh.incident_van_c1 - fictional high-roof panel van converted to a mobile incident office (catalogue VAN-C1).

Upgrade-in-place visual for VAN-C1 (mesh MobileIncidentOffice.asset, scene pos (-8.35, 0.1, -1.8), yaw -85). Built in the
ORIGINAL mesh frame: integrator offset (0, 0, 0), yaw -85 (the object's own yaw).
  Blender +X = original local +x = vehicle FRONT (original WarmWhite headlamps at +x), Blender +Y = original local +z
  (vehicle LEFT side), +Z up; z 0 = ground (tyres on z 0).
Original local bounds (Blender axes): x -3.195..3.21, y -3.103..1.265 (the deployed awning reaches y -3.10 on the right,
-Y, side), z 0..3.0. World AABB diagonal at yaw -85 is 8.877 m, just under the 9 m class threshold: this mesh stays
INSIDE the original local bounds (no +5 cm allowance used), so its world bounds cannot grow (diagonal stays < 9).
This van: 6.29 x 2.02 m body (2.36 m over mirrors), 2.74 m roof (2.95 m over the radome), wheelbase 4.10 m (axles
x 2.08 / -2.02), 235/65 R16C tyres, track 1.72 m. Awning deployed on the right (-Y) side over the work area, two legs at
y -3.05.

The robot lands at local (-6.31, -2.29) (behind, right) and aims at (-0.84, -1.07, 1.53): the comms access panel on the
right side just behind the sliding door. The plate foot of the mission (local -1.39, -1.81, ground) is under the awning,
clear of the legs. Livery: S-P13 "MOBILE INCIDENT OFFICE" (+ Arabic, rendered by the signage pipeline) on the right-side
upper panel as a 2.0 x 0.4 m slab mapped UV 0..1 (slot sign.S-P13). White body, car_paint_blue band with a green
pinstripe, fictional plates "TX 3315". Interior (office desk with screens, chairs, cabinets, cab) visible through the
sliding-door and rear windows.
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

ASSET = "veh.incident_van_c1"
PAINT = "car_paint_white"
BLUE, GREEN = "car_paint_blue", "painted_steel_green"
SIGN = "sign.S-P13"
ALU = "aluminium_cladding"
CANVAS = "painted_steel_grey"


def build():
    rlib.reset()
    b = rlib.Builder(ASSET)
    cp = {}
    nf = lambda: sum(len(f.verts) - 2 for f in b.bm.faces)
    XF, XR, W = 3.17, -3.12, 1.01
    XWF, XWR, ZW, RT = 2.08, -2.02, .345, .356
    YW, TW = .86, .235
    ARCH, DROP = RT + .04, .05
    t_base = [.04, .1, .18, .26, .34, .44, .5, .58, .66, .74, .82, .9, .95]
    body = VL.Body(
        XF, XR, W,
        zs=[(XF, 1.02), (2.6, 1.10), (2.1, 1.15), (1.6, 1.17), (-3.0, 1.18), (XR, 1.17)],
        zt=[(XF, 1.08), (2.7, 1.16), (2.3, 1.215), (2.16, 1.235), (-3.07, 1.215), (XR, 1.205)],
        zb=[(XF, .45), (2.6, .42), (2.2, .40), (-2.6, .40), (XR, .45)],
        zu=[(XF, .40), (2.5, .30), (2.0, .26), (-2.4, .26), (XR, .40)],
        side=[(0, .965), (.1, .985), (.3, .997), (.5, 1.0), (.8, .998), (.9, .99), (1, .975)],
        taper=[(XF, .955), (2.5, .985), (2.08, 1.0), (XR, .995)],
        Lf=.40, pf=2.2, Lr=.12, pr=4.0, r_sh=.025, cabin=(-3.07, 2.16), z_in=.62,
        wheels=[(XWF, ZW, ARCH, DROP), (XWR, ZW, ARCH, DROP)], y_in=YW - TW * .53 - .035,
        nose=(.6, .70, .10, 1.05, .06, .48), tail=(.12, .7, 0.0, 1.0, .03, .48),
        step=.10, fine=.045, face_step=.06, t_rows=t_base, n_d=6, paint=PAINT, inner=GREY, arch_flare=.006)
    sg = body.sigma_of_x
    S_END = body.total
    # --- panel gaps: cab door (cut round the front arch), sliding door, door bottoms
    body.groove_row("D", .10, x=(2.165, XF - .16))
    body.groove_station(1.98, t=(.46, 1))
    body.groove_row("S", .46, x=(1.62, 1.98))
    body.groove_station(1.62, t=(.06, .46))
    body.groove_station(1.04, t=(.06, 1))
    body.groove_station(.96, t=(.06, 1))
    body.groove_station(-.36, t=(.06, 1))
    body.groove_row("S", .06, x=(-.36, 1.62))
    # --- bumpers, cladding, band
    body.rule(BLK, "S", (0, .40), sigma=(0, sg(XWF + ARCH + DROP + .02)))     # front bumper (unpainted)
    body.rule(BLK, "S", (0, .1))                                                # rocker strip
    s_d0, s_d1 = sg(XWF - ARCH - DROP - .02), sg(XWR + ARCH + DROP + .02)
    s_r0, s_r1 = sg(XWR - ARCH - DROP - .02), sg(XR + .08)
    for a, c in ((s_d0, s_d1), (s_r0, s_r1)):
        body.rule(BLUE, "S", (.58, .74), sigma=(a, c))
        body.rule(GREEN, "S", (.5, .54), sigma=(a, c))
    # --- front: grille, headlamps
    s_hl1 = sg(XF - .30)
    body.recess((0, .52), (.44, .9), depth=.04, mat=BLK, lens=None)
    body.recess((.58, s_hl1), (.58, .92), depth=.026, mat=BLK, lens=GLASS, bands=[(EMI, (.82, .9)), (CHROME, (.58, .66))],
                modules=[(.74, .74, .035, CHROME), (.92, .74, .035, CHROME)])
    # --- rear: vertical corner lamps, rear bumper
    body.recess((sg(XR + .06), S_END - .78), (.34, .95), depth=.012, mat=RED, lens=None, bands=[(CHROME, (.34, .44)), (BLK, (.44, .47))])
    body.rule(BLK, "S", (0, .1), sigma=(sg(XR + .3), S_END))
    body.build(b)
    cp["body"] = nf()
    # --- greenhouse: cab glass, sliding-door window (both sides), high roof, rear doors with windows
    rz_edge = VL.Curve([(1.40, 2.06), (1.15, 2.24), (.9, 2.52), (.62, 2.655), (0, 2.68), (-3.0, 2.68)])
    ry = VL.Curve([(1.4, .87), (1.0, .905), (-3.0, .925)])
    roof_z = lambda x, y: rz_edge(x) + .035 * (1 - min(abs(y) / ry(x), 1) ** 2)
    rows = [0, .03, .04, .08, .16, .26, .36, .46, .5, .53, .55, .58, .62, .7, .73, .78, .86, .93, .95, .97, 1.0]
    knots = [(2.02, 1.34, 2), (1.95, 1.28, 9), (1.05, 1.08, 1), (.99, 1.02, 1), (.86, .88, 10), (-.24, -.22, 2), (-.40, -.38, 11),
             (-3.07, -3.07, 0)]
    rules = [dict(seg="side", r=(1, 2), t=(0, .04), mat=BLK), dict(seg="side", r=(1, 2), t=(.70, .73), mat=BLK),
             dict(seg="side", r=(4, 5), t=(.04, .08), mat=BLK), dict(seg="side", r=(4, 5), t=(.55, .58), mat=BLK),
             dict(seg="ws", r=(0, 1), t=(0, .03), mat=BLK), dict(seg="ws", r=(0, .93), t=(.95, 1), mat=BLK),
             dict(seg="rs", r=(.1, .82), t=(.04, .08), mat=BLK), dict(seg="rs", r=(.1, .82), t=(.5, .53), mat=BLK)]
    windows = [("windscreen", "ws", (0, .93), (.03, .95)), ("cab_door", "side", (1, 2), (.04, .70)),
               ("slide_window", "side", (4, 5), (.08, .55)), ("rear_door", "rs", (.1, .82), (.08, .5))]
    gh = VL.Greenhouse(body, ws=(2.12, 1.25, 1.36), side_knots=knots, rs=(-3.09, 1.205, -3.075), roof_z=roof_z, roof_y=ry,
                       rows=rows, windows=windows, rules=rules, paint=PAINT, bulge_ws=.03, bulge_side=.006, bulge_rs=.004,
                       inner_mat=GREY, roof_rings=(.12, .3, .5, .7, .88))
    gh.build(b)
    VL.bridge(b, body, gh, "front", BLK)
    VL.bridge(b, body, gh, "rear", PAINT, rise=.0)
    VL.belt_seal(b, gh, mat=BLK, r=.005)
    cp["greenhouse"] = nf()
    surf_r = lambda x, z: VL.gh_side_point(gh, x, z, -1)
    surf_l = lambda x, z: VL.gh_side_point(gh, x, z, 1)
    # sliding-door outline (both sides) and rail (right side)
    for surf in (surf_r, surf_l):
        for x in (.96, -.36):
            pts = [surf(x, z)[0] + surf(x, z)[1] * .001 for z in (1.22, 1.6, 2.0, 2.3)]
            b.sweep(pts, .004, BLK, segments=6)
        pts = [surf(x, 2.3)[0] + surf(x, 2.3)[1] * .001 for x in (.96, .5, 0, -.36)]
        b.sweep(pts, .004, BLK, segments=6)
    pts = [surf_r(x, 1.30)[0] + surf_r(x, 1.30)[1] * .012 for x in (-.36, -.8, -1.3, -1.7)]
    b.sweep(pts, .012, BLK, segments=8)
    # --- wheels (steel, hub caps)
    for xw in (XWF, XWR):
        for s in (1, -1):
            VL.wheel(b, (xw, s * YW, ZW), s, RT, TW, .2032, rim_mat=GREY, style="steel", nuts=6, cap_mat=CHROME, n=64, lip_seg=40)
    cp["wheels"] = nf()
    # --- mirrors (large van mirrors), handles, plates, wipers
    for s in (1, -1):
        y0, zb_ = body.belt(1.98)
        VL.mirror_unit(b, (1.98, s * (y0 + .01), zb_ + .03), s, BLK, length=.20, h=.30, d=.12, cap_mat=BLK)
        VL.flush_handle(b, body, 1.18, 1.08, s, BLK, length=.2)
        VL.flush_handle(b, body, .80, 1.1, s, BLK, length=.2)
    zp = .58
    xpf = XF - .06 * VL.smooth(.70, .48, zp)
    VL.plate(b, (xpf + .01, 0, zp), (1, 0, 0), s="TX 3315")
    VL.plate(b, (XR - .008, 0, .62), (-1, 0, 0), s="TX 3315")
    for y0w, L in ((.55, .7), (-.15, .66)):
        p0 = V((2.14, y0w, 1.27))
        d = V((-.08, -1, .0)).normalized()
        b.tube_path([p0, p0 + d * L * .5 + V((-.02, 0, .02)), p0 + d * L + V((-.03, 0, .03))], .006, BLK, bend_radius=.05, segments=6)
        b.box(p0 + d * L * .6 + V((-.03, 0, .03)), (.025, L * .8, .008), BLK, rot=Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 3, "Z"))
    # --- rear doors: centre seam, hinges, handle, step bumper, high brake lamp
    for z0, z1, x0, x1 in ((.48, 1.2, XR, -3.09), (1.2, 2.6, -3.09, -3.075)):
        b.box(((x0 + x1) / 2 - .004, 0, (z0 + z1) / 2), (abs(x1 - x0) + .012, .012, z1 - z0), BLK)
    for s in (1, -1):
        for z in (.75, 1.55, 2.35):
            xx = -3.09 if z > 1.2 else XR
            b.cylinder((xx - .015, s * .9, z - .06), (xx - .015, s * .9, z + .06), .018, BLK, segments=10)
            b.box((xx - .006, s * .86, z), (.012, .08, .1), BLK, bevel=.003)
    VL.rbox(b, (XR - .02, .08, 1.12), (.04, .16, .05), BLK, r=.012)
    b.box((-3.15, 0, .47), (.07, 1.3, .1), BLK, bevel=.01)
    b.box((-3.085, 0, 2.6), (.03, .5, .05), RED, bevel=.006)
    # --- livery: S-P13 on the right-side upper panel (work side), call band continues on the doors
    grid, nrm, uvf = VL.livery_on(lambda x, z: VL.gh_side_point(gh, x, z, -1, .003), -1.55, 1.85, 2.0, .4, -1, nx=24, ny=4)
    VL.slab_grid(b, grid, nrm, 0.0, .001, SIGN, mat_back=PAINT, uv_front=uvf)
    # --- comms access panel at the aim point (right side behind the sliding door): hatch, connectors, antenna lead
    p, n = surf_r(-.835, 1.53)
    M = VL.side_frame(p, n)
    VL.rbox(b, (0, 0, .002), (.36, .28, .004), BLK, r=.02, frame=M)
    VL.rbox(b, (0, 0, .006), (.34, .26, .008), GREY, r=.016, frame=M)
    for k, xx in enumerate((-.1, 0, .1)):
        b.cylinder(M @ V((xx, -.03, .01)), M @ V((xx, -.03, .035)), .018, CHROME, segments=14)
        b.cylinder(M @ V((xx, -.03, .035)), M @ V((xx, -.03, .04)), .012, BLK, segments=12)
    b.cylinder(M @ V((.12, .08, .01)), M @ V((.12, .08, .016)), .01, EMI, segments=10)
    b.cylinder(M @ V((.09, .08, .01)), M @ V((.09, .08, .016)), .01, "painted_steel_green", segments=10)
    # --- awning: cassette on the right roof edge, deployed canvas, front bar, two legs, rafter arms
    xa0, xa1 = -2.92, .42
    ya_in, za_in = -.99, 2.56
    ya_out, za_out = -3.02, 2.16
    loft = []
    for xx in (xa0 - .03, xa1 + .03):
        loft.append([V((xx, ya_in - .04 + u, za_in + .04 + v)) for u, v in VL.rrect(0, 0, .065, .07, .03, 3)])
    VL.loft_rings(b, [[V((p_.x, p_.y, p_.z)) for p_ in r] for r in loft], ALU)
    for xx in (xa0 - .03, xa1 + .03):
        b.box((xx, ya_in - .04, za_in + .04), (.02, .15, .16), BLK, bevel=.004)       # end caps
    nC = 8
    grid = []
    for r in range(nC + 1):
        t = r / nC
        y = ya_in - .08 + (ya_out - (ya_in - .08)) * t
        z = za_in + (za_out - za_in) * t - .05 * math.sin(math.pi * t)                 # slight sag
        grid.append([V((x, y, z)) for x in (xa0, xa0 + (xa1 - xa0) * .25, xa0 + (xa1 - xa0) * .5, xa0 + (xa1 - xa0) * .75, xa1)])
    nrm = [[V((0, -.2, 1)).normalized() for _ in row] for row in grid]
    VL.slab_grid(b, grid, nrm, -.003, 0.0, CANVAS)
    # valance and front bar
    b.box(((xa0 + xa1) / 2, ya_out - .012, za_out - .07), (xa1 - xa0, .006, .14), BLUE)
    b.cylinder((xa0 - .02, ya_out - .02, za_out - .005), (xa1 + .02, ya_out - .02, za_out - .005), .024, ALU, segments=16)
    for xx in (xa0 + .02, xa1 - .02):
        b.cylinder((xx, ya_out - .03, 0.012), (xx, ya_out - .03, za_out - .01), .022, ALU, segments=16)   # legs
        b.cylinder((xx, ya_out - .03, 0.0), (xx, ya_out - .03, .012), .045, GREY, segments=16)            # foot plates
        b.cylinder((xx, ya_out - .03, .9), (xx, ya_out - .03, 1.0), .026, BLK, segments=16)              # height clamps
        pw, nw = VL.gh_side_point(gh, xx, za_in - .56, -1)                                                # wall bracket on the side
        b.box(pw + V((0, -.02, 0)), (.06, .05, .08), BLK, bevel=.005)
        b.cylinder(pw + V((0, -.04, 0)), (xx, ya_out - .02, za_out - .005), .016, ALU, segments=10)       # rafter arm to the bar
    # --- roof: beacons, folded mast in cradles, radome, antennas, vents
    zr = lambda x, y: roof_z(x, y) + .014
    for s, mat in ((1, BLUE), (-1, RED)):
        x, y = 1.0, s * .42
        z0 = zr(x, y)
        b.cylinder((x, y, z0), (x, y, z0 + .03), .08, BLK, segments=20)
        b.cylinder((x, y, z0 + .03), (x, y, z0 + .1), .055, mat, segments=20)
        b.lathe([(.07, 0), (.07, .07), (.05, .1), (0, .11)], GLASS, segments=24, base=(x, y, z0 + .028))
    for x in (-.45, -1.4, -2.4):
        z0 = zr(x, .2)
        VL.rbox(b, (x, .2, z0 + .05), (.08, .22, .1), BLK, r=.015)
    b.cylinder((-.35, .2, zr(-.35, .2) + .12), (-2.65, .2, zr(-2.65, .2) + .12), .045, CHROME, segments=16)    # mast tube (lowered)
    b.cylinder((-2.65, .2, zr(-2.65, .2) + .12), (-2.75, .2, zr(-2.75, .2) + .12), .06, BLK, segments=16)
    VL.rbox(b, (-.32, .2, zr(-.32, .2) + .12), (.12, .3, .06), BLK, r=.02)                                    # mast head
    b.lathe([(.32, 0), (.32, .04), (.28, .12), (.16, .19), (0, .215)], "painted_steel", segments=32, base=(-1.75, -.45, zr(-1.75, -.45)))
    for x, y, h in ((.2, -.5, .12), (.4, -.5, .09)):
        z0 = zr(x, y)
        b.cylinder((x, y, z0), (x, y, z0 + .02), .018, BLK, segments=12)
        b.cylinder((x, y, z0 + .02), (x, y, z0 + h), .005, BLK, segments=6)
    VL.rbox(b, (-2.9, 0, zr(-2.9, 0) + .03), (.25, .5, .06), GREY, r=.02)                                     # A/C unit
    cp["details"] = nf()
    # --- interior: cab, partition, office (desk with screens on the left wall, chairs, cabinets)
    zi = body.z_in
    VL.rbox(b, (1.82, 0, 1.12), (.5, 1.8, .34), BLK, r=.06)
    VL.rbox(b, (2.0, 0, 1.28), (.26, 1.7, .05), BLK, r=.02)
    VL.steering_wheel(b, (1.52, .5, 1.25), (-1, 0, .7), R=.2)
    for yy in (.5, -.45):
        VL.seat(b, 1.18, yy, zi + .12, w=.52, back_h=.66, cushion_z=.32)
    VL.rbox(b, (.88, 0, 1.58), (.04, 1.74, 1.9), GREY, r=.02)                                                # partition
    VL.rbox(b, (-.35, .58, zi + .74), (2.0, .55, .04), "painted_steel", r=.015)                              # desk top
    VL.rbox(b, (-.35, .72, zi + .37), (2.0, .25, .7), GREY, r=.015)                                          # desk cabinets
    for xx in (-1.05, -.35, .35):
        p0 = V((xx, .80, zi + 1.12))
        VL.rbox(b, (p0.x, p0.y, p0.z), (.56, .04, .34), BLK, r=.01)                                         # monitor
        VL.rbox(b, (p0.x, p0.y - .022, p0.z), (.52, .004, .3), "painted_steel_blue", r=.005)
        VL.rbox(b, (p0.x, p0.y - .025, p0.z + .12), (.5, .002, .03), EMI, r=.004)
        b.cylinder((xx, .82, zi + .76), (xx, .82, zi + .95), .02, BLK, segments=10)
    for xx in (-1.0, .1):
        VL.seat(b, xx, .2, zi, w=.48, back_h=.5, cushion_z=.46, recline=.12, headrest=False)
        b.cylinder((xx, .2, zi), (xx, .2, zi + .38), .025, CHROME, segments=10)
    VL.rbox(b, (-2.55, 0, zi + .8), (.9, 1.75, 1.6), GREY, r=.02)                                            # rear cabinets
    for z in (.55, 1.05, 1.45):
        VL.rbox(b, (-2.09, 0, zi + z), (.01, 1.6, .01), BLK, r=.003)
    VL.rbox(b, (-1.0, 0, zi + .01), (3.6, 1.75, .02), RUB, r=.04)
    cp["interior"] = nf()
    return b, dict(body=body, gh=gh, roof_z=roof_z, cp=cp)


LAND = (-6.312, -2.290)
AIM = (-.835, -1.071, 1.529)
PLATE_FOOT = (-1.388, -1.809)


def views():
    v = V
    return [("hero", v((6.6, -6.4, 2.9)), v((-.3, -.8, 1.2)), 40),
            ("robot_1p5m_6m", v((-.3, -7.0, 1.5)), v((-.3, -1.0, 1.3)), 35),
            ("robot_landing", v((LAND[0], LAND[1], 1.25)), v(AIM), 35),
            ("front_3q", v((6.4, 3.2, 1.7)), v((.8, 0, 1.2)), 40),
            ("rear_3q", v((-6.6, 3.4, 2.2)), v((-.8, 0, 1.3)), 40),
            ("side_left", v((0, 8.5, 1.4)), v((0, 0, 1.3)), 40),
            ("close_livery", v((-1.4, -4.3, 1.75)), v((-1.4, -1.0, 1.75)), 40),
            ("close_comms", v((-.6, -2.4, 1.5)), v(AIM), 40),
            ("top", v((0, -.8, 12)), v((0, -.8, 0)), 35)]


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
        rlib.preview_views(out, ASSET, [obj], views=views() + [("probe", V((2.2, 2.6, 2.2)), V((.97, .9, 2.1)), 35)])
        sys.exit(0)
    ENV = ((-3.195, -3.103, 0.0), (3.21, 1.265, 3.0))
    bpy.context.scene.display.shading.show_backface_culling = True
    VL.preview_colours()
    P.finish(ASSET, b, {
        "semantic": "vehicle_incident_van", "name": "Mobile incident office van (VAN-C1)", "scenario": "police",
        "catalogue_id": "VAN-C1",
        "placement": {"upgrade_in_place": "VAN-C1", "mesh": "MobileIncidentOffice.asset", "offset": [0, 0, 0], "yaw_deg": -85,
                      "frame": "original MobileIncidentOffice mesh frame: Blender +X = local +x (front), +Y = local +z (left side), +Z = up"},
        "bounds_class": "inside the original local bounds (no allowance): world AABB at yaw -85 <= original 4.91 x 3.0 x 6.76, diag <= 8.877 < 9",
        "livery": {"sign_faces": {SIGN: {"size_m": [2.0, .4], "count": 1, "centre_local_m": [-1.55, "right side (-y)", 1.85],
                                         "uv": "0..1 over the face, u left->right as read from outside, v bottom->top"}},
                   "colours": "car_paint_white body, car_paint_blue band and valance, painted_steel_green pinstripe; fictional"},
        "front": "+X (headlamps), as the original",
        "plates": "fictional geometry text 'TX 3315'",
        "aim_local_m": list(AIM), "landing_local_m": list(LAND), "plate_foot_local_m": list(PLATE_FOOT),
        "original_bounds_m": [[-3.195, -3.103, 0], [3.21, 1.265, 3.0]]},
        box=(6.405, 4.368, 3.0), diag=(4.5, 8.9), tris=(30000, 90000), envelope=ENV, footprint=(-3.195, -3.103, 3.21, 1.265),
        colliders=[("body", (0, 0, 1.4), (6.25, 2.0, 2.7))], views=views())
    chk = VL.post_checks(ASSET)
    liv = VL.textured_livery_views(a.out / ASSET, ASSET, [("livery_right", V((-1.55, -4.3, 1.8)), V((-1.55, -1.0, 1.8)), 40), ("livery_robot_landing", V((LAND[0], LAND[1], 1.25)), V((-1.55, -1.0, 1.85)), 35)], os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "out", "signs", "police"))
    chk["livery_previews_textured"] = [os.path.basename(x) for x in liv]
    VL.update_manifest(a.out / ASSET, {"post_checks": chk})
