"""veh.sedan_a - modern mid-size four-door sedan (fictional, no maker marks) for the Police site's TouringSedan instances
and the catalogue car VEHICLE-A01.

Upgrade-in-place visual for mesh TouringSedan.asset (5 objects named TouringSedan + VEHICLE-A01). Built in the ORIGINAL
mesh frame: integrator offset (0, 0, 0), yaw = each object's own yaw (A01 -55, TouringSedan (3.8, 17.9) 27, the four
kerbside cars at x 6: 90).
  Blender +X = original local +x = vehicle FRONT (the original's WarmWhite headlamps are at +x, Brake lamps at -x),
  Blender +Y = original local +z = vehicle LEFT side, +Z up; z 0 = ground (original pivot height, tyres on z 0).
Original local bounds (Blender axes): x -2.431..2.455, y -1.238..1.238 (mirrors), z 0..1.649; diag 5.72 (class 4.5-9 in
world bounds: A01 7.44). Original wheels: centres x -1.47 / 1.48, z 0.354, tyre dia 0.71.
This car: 4.83 x 1.85 m body (2.06 m over mirrors), 1.47 m high, wheelbase 2.83 m (axles x 1.44 / -1.39), 235/45 R18 tyres,
track 1.58 m. It fits inside the original bounds with margin.

PAINT: the body paint slot is exported as `car_paint_white`. The integrator swaps that one slot per instance:
VEHICLE-A01 -> car_paint_blue (frozen mission fact: the incident vehicle is BLUE); the five TouringSedan objects ->
white / silver / dark (never blue). The catalogue A01 aim (local -0.11, 1.12, -0.84) is on its right-side (-Y) rear door
glass / B-pillar area; the robot lands on that side (local 0.56, -5.69).

Contents: lofted body with wheel arches and wheel wells, panel gaps (bonnet, doors with rear dog-leg, boot lid, bumper
split), recessed slim LED headlamps with projector modules, DRL strips and glass lenses, upper and lower grilles, side
intakes, wrap-around tail lamps joined by a light strip, greenhouse with flush glazing in seals, black B-pillars,
chrome DLO trim, cowl panel, mirrors with indicators, flush door handles, wipers, shark-fin antenna, fictional plates
(geometry text "TX 4821"), 18-inch twin five-spoke alloys with brake discs and callipers, interior (dashboard, steering
wheel, seats, rear bench, console, parcel shelf, headliner).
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

ASSET = "veh.sedan_a"
PAINT = "car_paint_white"


def build():
    rlib.reset()
    b = rlib.Builder(ASSET)
    XF, XR, W = 2.425, -2.405, .925
    XWF, XWR, ZW, RT = 1.44, -1.39, .322, .334          # axles, wheel centre height (loaded), tyre radius
    YW, TW = .79, .235                                   # wheel centre y, tyre width
    ARCH = RT + .032
    t_base = [.03, .12, .22, .27, .32, .45, .52, .58, .66, .68, .70, .72, .745, .78, .96]
    body = VL.Body(
        XF, XR, W,
        zs=[(XF, .80), (2.2, .83), (1.8, .87), (1.44, .895), (1.06, .935), (.3, .962), (-.6, .985), (-1.4, 1.005), (-2.0, 1.02), (XR, 1.0)],
        zt=[(XF, .845), (2.25, .885), (1.9, .92), (1.4, .965), (1.08, 1.0), (-1.85, 1.05), (-2.15, 1.065), (-2.33, 1.075), (XR, 1.06)],
        zb=[(XF, .30), (2.1, .285), (1.8, .25), (1.2, .215), (-1.0, .215), (-1.7, .26), (-2.1, .33), (XR, .385)],
        zu=[(XF, .27), (2.0, .2), (1.5, .16), (-1.5, .16), (-2.0, .25), (XR, .35)],
        side=[(0, .95), (.08, .975), (.22, .99), (.27, .995), (.32, .99), (.45, .998), (.6, .996), (.68, .988), (.72, 1.0), (.75, .992), (.86, .978), (1, .95)],
        taper=[(XF, .955), (1.9, .985), (1.44, 1.0), (-1.39, 1.0), (-1.9, .99), (XR, .965)],
        Lf=.40, pf=2.3, Lr=.36, pr=2.6, r_sh=.03, cabin=(-1.82, 1.08), z_in=.36,
        wheels=[(XWF, ZW, ARCH, .05), (XWR, ZW, ARCH, .05)], y_in=YW - TW * .53 - .035,
        nose=(.55, .50, .10, .82, .09, .30), tail=(.5, .75, .04, 1.0, .12, .35),
        step=.07, fine=.04, face_step=.055, t_rows=t_base, n_d=6, paint=PAINT)
    sg = body.sigma_of_x
    S_END = body.total
    # --- panel gaps
    body.groove_row("D", .10, x=(1.085, XF - .14))                          # bonnet shut line (along the fenders, round the nose)
    body.groove_station(XF - .48, t=(0, .69))                        # front bumper / fender split
    body.groove_station(1.0, t=(.06, 1))                             # front door front
    body.groove_station(-.22, t=(.06, 1))                            # B (front door rear / rear door front)
    body.groove_station(-.94, t=(.06, .745))                         # rear door rear (dog-leg round the arch)
    body.groove_row("S", .745, x=(-1.03, -.94))
    body.groove_station(-1.03, t=(.745, 1))
    body.groove_row("S", .06, x=(-.94, 1.0))                         # door bottoms
    body.groove_row("D", .12, x=(XR + .14, -1.83))                         # boot lid sides
    body.groove_row("S", .62, x=(XR, XR + .26))                      # boot lid lower edge on the tail
    # --- front: headlamps, upper grille, lower intake, side intakes
    s_hl1 = sg(XF - .34)
    body.recess((.48, s_hl1), (.745, .93), depth=.026, mat=BLK, lens=GLASS, bands=[(EMI, (.865, .90)), (CHROME, (.745, .78))],
                modules=[(.64, .82, .03, CHROME), (.81, .82, .03, CHROME)])
    body.recess((0, .43), (.78, .93), depth=.018, mat=BLK, lens=None)
    body.recess((0, .66), (.10, .36), depth=.03, mat=BLK, lens=None)
    body.recess((.74, .92), (.16, .36), depth=.025, mat=BLK, lens=None)
    body.rule(BLK, "S", (0, .10), sigma=(0, .95))                    # lower bumper lip
    # --- rear: tail lamps (wrap round), light strip, diffuser
    s_tl0 = sg(XR + .33)
    body.recess((s_tl0, S_END - .38), (.745, .945), depth=.012, mat=RED, lens=None, bands=[(BLK, (.84, .865)), (CHROME, (.745, .78))])
    body.rule(RED, "S", (.865, .90), sigma=(S_END - .38, S_END))
    body.rule(BLK, "S", (0, .16), sigma=(sg(XR + .30), S_END))
    body.rule(BLK, "S", (0, .06), x=(-.94, 1.0))                     # rocker below the door bottoms
    cp = {}
    nf = lambda: sum(len(f.verts) - 2 for f in b.bm.faces)
    body.build(b)
    cp["body"] = nf()
    # --- greenhouse
    rz_edge = VL.Curve([(.05, 1.375), (-.3, 1.39), (-.6, 1.378), (-.8, 1.355)])
    ry = VL.Curve([(.1, .605), (-.3, .64), (-.8, .59)])
    roof_z = lambda x, y: rz_edge(x) + .045 * (1 - min(abs(y) / ry(x), 1) ** 2)
    rows = [0, .04, .05, .14, .26, .38, .5, .62, .74, .84, .93, .94, .96, .98, 1.0]
    knots = [(.80, .0, 2), (.74, -.06, 11), (-.18, -.24, 2), (-.26, -.32, 8), (-.98, -.60, 1), (-1.04, -.63, 4), (-1.38, -.70, 3),
             (-1.56, -.74, 0)]
    rules = [dict(seg="side", r=(2, 3), t=(0, 1), mat=BLK), dict(seg="side", r=(4, 5), t=(0, 1), mat=BLK),
             dict(seg="side", r=(1, 6), t=(0, .05), mat=BLK), dict(seg="side", r=(1, 6), t=(.93, .97), mat=BLK),
             dict(seg="ws", r=(0, 1), t=(0, .04), mat=BLK), dict(seg="ws", r=(0, .93), t=(.96, 1), mat=BLK),
             dict(seg="rs", r=(0, 1), t=(0, .05), mat=BLK), dict(seg="rs", r=(0, .88), t=(.94, 1), mat=BLK)]
    windows = [("windscreen", "ws", (0, .93), (.04, .96)), ("front_door", "side", (1, 2), (.05, .93)),
               ("rear_door", "side", (3, 4), (.05, .93)), ("quarter", "side", (5, 6), (.05, .93)), ("rear_screen", "rs", (0, .88), (.05, .94))]
    gh = VL.Greenhouse(body, ws=(1.05, 1.03, .05), side_knots=knots, rs=(-1.86, 1.05, -.78), roof_z=roof_z, roof_y=ry,
                       rows=rows, windows=windows, rules=rules, paint=PAINT, bulge_ws=.035, bulge_side=.014, bulge_rs=.03)
    gh.build(b)
    VL.bridge(b, body, gh, "front", BLK)
    VL.bridge(b, body, gh, "rear", PAINT, rise=.01)
    VL.belt_seal(b, gh, mat=BLK)
    VL.window_trim(b, gh, "front_door", CHROME)
    VL.window_trim(b, gh, "rear_door", CHROME)
    cp["greenhouse"] = nf()
    # --- wheels
    for xw in (XWF, XWR):
        for s in (1, -1):
            VL.wheel(b, (xw, s * YW, ZW), s, RT, TW, .2286, spokes=5, rim_mat=CHROME, style="twin")
    cp["wheels"] = nf()
    # --- mirrors, handles
    for s in (1, -1):
        y0, zb_ = body.belt(.88)
        VL.mirror_unit(b, (.88, s * (y0 + .01), zb_ + .01), s, PAINT, length=.18, h=.13, d=.1)
        VL.flush_handle(b, body, .14, .80, s, PAINT)
        VL.flush_handle(b, body, -.74, .82, s, PAINT)
    # --- plates (fictional)
    zp = .53
    xpf = XF - .10 * VL.smooth(.5, .3, zp) - .16 * VL.smooth(.5, .78, zp) + .004
    VL.plate(b, (xpf + .006, 0, zp), (1, 0, .05), s="TX 4821")
    zr = .66
    xpr = XR + .05 * VL.smooth(.75, 1.0, zr) + .12 * VL.smooth(.75, .35, zr) - .004
    VL.plate(b, (xpr - .006, 0, zr), (-1, 0, .1), s="TX 4821")
    # --- wipers (parked on the cowl, along the windscreen base)
    for y0w, L in ((.45, .62), (-.12, .55)):
        p0 = V((1.07, y0w, 1.045))
        d = V((-.09, -1, .0)).normalized()
        pts = [p0, p0 + d * L * .5 + V((-.02, 0, .01)), p0 + d * L + V((-.03, 0, .015))]
        b.tube_path(pts, .006, BLK, bend_radius=.05, segments=6)
        b.box(p0 + d * L * .6 + V((-.03, 0, .02)), (.025, L * .8, .008), BLK, rot=Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 3, "Z"))
        b.cylinder(p0 - V((0, 0, .015)), p0 + V((0, 0, .01)), .014, BLK, segments=12)
    # --- shark-fin antenna
    xa = -.62
    za = roof_z(xa, 0) + .014
    rings = []
    for k, (dx, hh, ww) in enumerate(((.0, .0, .035), (.04, .03, .03), (.09, .055, .022), (.13, .06, .015), (.16, .05, .01))):
        rings.append([V((xa + dx * 1.0 - .09, s_ * ww, za + hh * f)) for s_, f in ((-1, 0), (1, 0), (1, 1), (-1, 1))])
    VL.loft_rings(b, rings, BLK)
    cp["details"] = nf()
    # --- interior (left-hand drive: driver on +Y)
    zi = body.z_in
    VL.rbox(b, (.70, 0, .82), (.5, 1.5, .3), BLK, r=.06)                       # dashboard
    VL.rbox(b, (.90, 0, .96), (.26, 1.4, .05), BLK, r=.02)                     # dash top towards the glass
    VL.rbox(b, (.50, 0, .66), (.34, .2, .3), BLK, r=.04)                       # centre stack
    VL.rbox(b, (.05, 0, zi + .13), (.62, .2, .22), BLK, r=.04)                 # console
    VL.steering_wheel(b, (.42, .37, .92), (-1, 0, .5), R=.185)
    for yy in (.37, -.37):
        VL.seat(b, .04, yy, zi, w=.5, back_h=.6, cushion_z=.2)
    VL.seat(b, -.86, 0, zi, w=1.3, back_h=.58, cushion_z=.22, recline=.38, headrest=False)
    for yy in (-.42, 0, .42):
        VL.rbox(b, (-1.2, yy, 1.0), (.09, .26, .14), BLK, r=.035)              # rear headrests
    VL.rbox(b, (-1.52, 0, 1.0), (.5, 1.36, .025), BLK, r=.02)                  # parcel shelf
    VL.rbox(b, (.2, 0, zi + .01), (2.3, 1.45, .02), RUB, r=.05)                 # floor mats
    cp["interior"] = nf()
    info = dict(body=body, gh=gh, roof_z=roof_z, cp=cp)
    return b, info


def views(L=None):
    v = V
    out = [("hero", v((5.2, 4.4, 1.9)), v((0, 0, .65)), 40),
           ("robot_1p5m_6m", v((1.2, -5.9, 1.5)), v((0, 0, .7)), 35),
           ("front_3q", v((4.6, -2.8, 1.1)), v((.6, 0, .6)), 40),
           ("rear_3q", v((-4.8, 3.0, 1.3)), v((-.6, 0, .7)), 40),
           ("side_left", v((0, 7.0, .9)), v((0, 0, .7)), 40),
           ("close_front", v((3.6, -1.6, .9)), v((2.0, -.3, .6)), 35),
           ("close_wheel", v((1.9, -2.6, .55)), v((1.44, -.8, .35)), 35),
           ("close_rear", v((-3.6, -1.7, 1.1)), v((-2.2, -.3, .8)), 35),
           ("top", v((0, -.5, 9.5)), v((0, 0, 0)), 35)]
    if L is not None:
        out.append(("a01_robot_view", v((L[0], L[1], 1.25)), v((-.107, -.839, 1.116)), 35))
    return out


if __name__ == "__main__":
    a = rlib.args()
    b, info = build()
    LAND = (.556, -5.688)          # VEHICLE-A01 robot landing in this frame (catalogue A01 only)
    AIM = (-.107, -.839, 1.116)
    if a.variant == "dev":
        bpy = __import__("bpy")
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
        rlib.preview_views(out, ASSET, [obj], views=views(LAND))
        import bmesh as _bm
        bm_ = _bm.new(); bm_.from_mesh(obj.data)
        gi = [i for i, m in enumerate(obj.data.materials) if m.name == GLASS]
        _bm.ops.delete(bm_, geom=[f for f in bm_.faces if f.material_index in gi], context="FACES")
        bm_.to_mesh(obj.data); bm_.free()
        rlib.preview_views(out, ASSET + "_noglass", [obj], views=[("in_side", V((.2, 3.2, 1.9)), V((0, 0, .9)), 35),
                                                                 ("in_front", V((3.2, -.8, 1.8)), V((.3, 0, .9)), 35)])
        sys.exit(0)
    ENV = ((-2.431, -1.238, 0.0), (2.455, 1.238, 1.649))
    bpy = __import__("bpy")
    bpy.context.scene.display.shading.show_backface_culling = True
    man = P.finish(ASSET, b, {
        "semantic": "vehicle_sedan", "name": "Mid-size sedan (TouringSedan / VEHICLE-A01)", "scenario": "police",
        "catalogue_id": "VEHICLE-A01",
        "placement": {"upgrade_in_place": ["VEHICLE-A01", "TouringSedan x5"], "mesh": "TouringSedan.asset", "offset": [0, 0, 0],
                      "yaw_deg": "each object's own yaw (A01 -55; TouringSedan 27 at (3.8, 17.9); 90 at x 6, z -35/-43/-51/-59)",
                      "frame": "original TouringSedan mesh frame: Blender +X = local +x (front), +Y = local +z (left side), +Z = up"},
        "paint": {"slot": PAINT, "note": "the integrator swaps this one slot per instance",
                  "per_instance": {"VEHICLE-A01": "car_paint_blue (frozen mission fact: the incident vehicle stays BLUE)",
                                   "TouringSedan (3.8, 17.9)": "car_paint_silver", "TouringSedan (6, -35)": "car_paint_white",
                                   "TouringSedan (6, -43)": "car_paint_dark", "TouringSedan (6, -51)": "car_paint_silver",
                                   "TouringSedan (6, -59)": "car_paint_white"},
                  "rule": "no TouringSedan may be blue (only VEHICLE-A01 is blue)"},
        "front": "+X (headlamps), as the original (WarmWhite lamps at +x, Brake lamps at -x)",
        "plates": "fictional geometry text 'TX 4821' (no real plate format, no emirate name)",
        "aim_local_m": list(AIM), "landing_local_m": list(LAND),
        "original_bounds_m": [[-2.431, -1.238, 0], [2.455, 1.238, 1.649]]},
        box=(4.886, 2.476, 1.649), diag=(4.5, 9.0), tris=(30000, 90000), envelope=ENV, footprint=(-2.431, -1.238, 2.455, 1.238),
        colliders=[("body", (0, 0, .75), (4.8, 1.84, 1.4))], views=views(LAND))
    obj = bpy.data.objects[ASSET + "_LOD0"]
    print("UVSTRETCH_EXCL_SIGN", VL.uv_stretch_excluding(obj))
    print("MATAREA", VL.material_area(obj))
