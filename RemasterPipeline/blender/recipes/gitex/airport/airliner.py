"""gx.airport.airliner - generic, unbranded white narrow-body twin-jet (A320-class proportions), parked on its gear.

Frame (contract): metres, Blender Z up, +Y = nose (asset front), +X = starboard, pivot = footprint centre on the ground
(fuselage mid-length on the centre line; tyres on z 0). No livery, no text, no registration.

Sources for the proportions (public type data / airport planning figures for the A320ceo class; reference photos in
docs/gitex/references/): length 37.57 m, span 34.10 m (35.80 m with blended sharklets), height 11.76 m, fuselage
3.95 m wide x 4.14 m high, wheelbase 12.64 m, main gear track 7.59 m, main tyres 46x17R20 (1.17 m), nose tyres
30x8.8R15 (0.76 m), wing LE sweep ~27 deg, dihedral ~5 deg, engine centre line 5.75 m off the centre line with
~0.57 m nacelle ground clearance, forward door sill ~3.4 m.

Placement (gitex-09): same nose / fuselage line as the Codex "Parked narrow-body" (root (4.874, 0.044, 68.244),
nose towards world +X): Unity position (4.874, 0.044, 68.244), yaw 90. The forward-left (L1) passenger door is open
(dark doorway) for the boarding bridge; its sill centre is written to the manifest (anchors.door_L1_sill).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.airport.airliner"
rlib.reset()
b = rlib.Builder(ASSET)

SKIN, LEADING, GLASS, BLK, RUB = "airframe", "aluminium_cladding", "glass", "black_plastic", "rubber"
STEEL, GREY = "brushed_steel", "painted_steel_grey"

# ------------------------------------------------------------------------------------------------ fuselage (analytic)
L = 37.57
YN = L / 2                      # nose tip y; s = distance aft of the nose tip
ZT0, ZB0, W0 = 5.92, 1.78, 1.975
ZTIP = 3.30


def E(t, p=2.0):
    t = min(max(t, 0.0), 1.0)
    return (1 - (1 - t) ** p) ** (1 / p)


def prof(s):
    """(z top, z bottom, half width) of the fuselage section s metres aft of the nose tip."""
    if s <= 7.6:
        w = W0 * E(s / 4.7, 2.25)
        zb = ZTIP - (ZTIP - ZB0) * E(s / 4.5, 2.2)
        zt = ZTIP + (ZT0 - ZTIP) * E(s / 7.0, 1.9)
        return zt, zb, w
    if s <= 22.5:
        return ZT0, ZB0, W0
    t = min((s - 22.5) / (L - 22.5), 1.0)
    w = W0 - (W0 - .17) * t ** 1.55
    zb = ZB0 + (4.60 - ZB0) * t ** 1.32
    t2 = max(0.0, (s - 26.0) / (L - 26.0))
    zt = ZT0 - (ZT0 - 4.94) * t2 ** 1.6
    return zt, zb, w


def S(s, phi):
    zt, zb, w = prof(s)
    zm = (zt + zb) / 2
    sp = math.sin(phi)
    return V((w * math.cos(phi), YN - s, zm + ((zt - zm) if sp >= 0 else (zm - zb)) * sp))


def normal(s, phi):
    d = 1e-3
    ds = S(s + d, phi) - S(s - d, phi)
    dp = S(s, phi + d) - S(s, phi - d)
    n = dp.cross(ds)
    if n.length < 1e-9:
        n = V((math.cos(phi), 0, math.sin(phi)))
    n.normalize()
    zt, zb, w = prof(s)
    p = S(s, phi)
    if n.dot(V((p.x, 0, p.z - (zt + zb) / 2))) < 0:
        n = -n
    return n


def phi_at(s, z, side=1):
    """Ring angle of height z on the starboard (side 1) / port (side -1) skin at station s."""
    zt, zb, w = prof(s)
    zm = (zt + zb) / 2
    h = (zt - zm) if z >= zm else (zm - zb)
    a = math.asin(max(-1, min(1, (z - zm) / h)))
    return a if side > 0 else math.pi - a


def skin(s, z, side=1, off=0.0):
    ph = phi_at(s, z, side)
    return S(s, ph) + normal(s, ph) * off, normal(s, ph)


def skin_phi(s, phi, side=1, off=0.0):
    ph = phi if side > 0 else math.pi - phi
    return S(s, ph) + normal(s, ph) * off, normal(s, ph)


NR = 72
stations = [7.6 * (i / 30) ** 1.7 for i in range(1, 31)]
stations += [7.6 + k * (22.5 - 7.6) / 15 for k in range(1, 16)]
stations += [22.5 + k * (L - .12 - 22.5) / 34 for k in range(1, 35)]
rings = [[S(s, 2 * math.pi * j / NR) for j in range(NR)] for s in stations]
A.loft(b, rings, SKIN, closed=True, pole0=(0, YN, ZTIP))
# tail cone end: APU exhaust
zt, zb, w = prof(L - .12)
ytail = YN - (L - .12)
zc_t = (zt + zb) / 2
b.cylinder((0, ytail + .05, zc_t), (0, -YN + .012, zc_t), .135, STEEL, segments=24, caps=False)
b.cylinder((0, ytail + .04, zc_t), (0, -YN + .03, zc_t), .115, BLK, segments=24, caps=True)
b.torus((0, -YN + .012, zc_t), (0, 1, 0), .123, .012, STEEL, segments=24, segments2=6)

# ------------------------------------------------------------------------------------------------ belly / wing-root fairing
# The fairing is the lower fuselage pushed out along its normal (up to 0.34 m at the wing root), dipping 1 cm inside
# the skin at its edges so it blends without a visible end cap.
FS0, FS1 = 11.0, 26.4


def bump(s, s0=FS0, s1=FS1):
    t = (s - s0) / (s1 - s0)
    if t <= 0 or t >= 1:
        return 0.0
    return math.sin(math.pi * t) ** .5


def fair_off(s, ph):
    a = -ph                                     # 0 (side) .. pi (other side) through the bottom (pi/2)
    sa = math.sin(a)
    g = 0.0 if sa <= .12 else min(1.0, (sa - .12) / .45) ** 1.5
    return .34 * bump(s) * g * (1 - .25 * max(0, sa - .8) / .2) - .012


fair = []
for k in range(41):
    s = FS0 + (FS1 - FS0) * k / 40
    ring = []
    for j in range(45):
        ph = -.02 - (math.pi - .04) * j / 44
        ring.append(S(s, ph) + normal(s, ph) * fair_off(s, ph))
    fair.append(ring)
A.loft(b, fair, SKIN, closed=False)

# ------------------------------------------------------------------------------------------------ wings
TAN_LE = math.tan(math.radians(27.5))
YLE0 = 4.31
XK, XT = 6.3, 16.9
DIH = math.radians(5.1)
ZR = 2.70                       # chord-line height at the LE, fuselage side


def y_le(X):
    return YLE0 - X * TAN_LE


def y_te(X):
    if X <= XK:
        return -2.85 - X * (.32 / XK)
    a, c = -2.85 - .32, y_le(XT) - 1.55
    return a + (c - a) * (X - XK) / (XT - XK)


def z_le(X):
    return ZR + (max(X, 1.97) - 1.97) * math.tan(DIH)


def tc(X):
    return .15 if X <= 1.97 else .15 - (.15 - .125) * (X - 1.97) / (XK - 1.97) if X <= XK else .125 - (.125 - .105) * (X - XK) / (XT - XK)


def incid(X):
    return math.radians(2.0 - 3.0 * min(max(X - 1.97, 0) / (XT - 1.97), 1))


NA = 20
FOIL_CACHE = {}


def foil(t, cam=.02):
    key = (round(t, 4), cam)
    if key not in FOIL_CACHE:
        FOIL_CACHE[key] = A.airfoil(t, n=NA, camber=cam, cpos=.42)
    return FOIL_CACHE[key]


def wing_frame(X, side):
    i = incid(X)
    d = DIH if X > 1.97 else 0.0
    cd = V((0, -math.cos(i), -math.sin(i)))
    sd = V((math.cos(d) * side, 0, math.sin(d)))
    td = cd.cross(sd) if side > 0 else sd.cross(cd)
    if td.z < 0:
        td = -td
    return cd, td


def wing_point(X, f, upper, side=1):
    """Point on the wing surface at span X (>0), chord fraction f, upper/lower surface."""
    c = y_le(X) - y_te(X)
    cd, td = wing_frame(X, side)
    t = tc(X)
    yt = 5 * t * (.2969 * math.sqrt(f) - .126 * f - .3516 * f * f + .2843 * f ** 3 - .1015 * f ** 4)
    le = V((X * side, y_le(X), z_le(X)))
    return le + cd * (f * c) + td * ((yt if upper else -yt) * c)


LE_MATS = [LEADING if NA - 2 <= i <= NA + 1 else SKIN for i in range(2 * NA + 1)]
for side in (1, -1):
    secs = []
    for X in (1.15, 1.97, 3.0, 4.5, 5.75, XK, 8.4, 10.6, 12.8, 14.8, 16.2, XT):
        c = y_le(X) - y_te(X)
        cd, td = wing_frame(X, side)
        secs.append(A.section((X * side, y_le(X), z_le(X)), cd, td, c, foil(tc(X))))
    # blended sharklet: arc of radius .62 m turning up to 76 deg (14 deg outward cant), then a straight swept blade
    tip_le = V((XT * side, y_le(XT), z_le(XT)))
    c_tip = y_le(XT) - y_te(XT)
    R = .55
    for k, phd in enumerate((14, 30, 46, 62, 76)):
        ph = math.radians(phd)
        off = V((R * math.sin(ph) * side, -.10 * (k + 1), R * (1 - math.cos(ph))))
        ch = c_tip - .07 * (k + 1)
        td = V((-math.sin(ph) * side, 0, math.cos(ph)))
        secs.append(A.section(tip_le + off, (0, -1, 0), td, ch, foil(.10, .01)))
    ph = math.radians(76)
    base = tip_le + V((R * math.sin(ph) * side, -.5, R * (1 - math.cos(ph))))
    up = V((math.cos(ph) * side, 0, math.sin(ph)))
    td = V((-math.sin(ph) * side, 0, math.cos(ph)))
    for k, (dist, ch) in enumerate(((.5, 1.02), (1.1, .78), (1.62, .56), (1.95, .42))):
        le = base + up * dist + V((0, -.62 * dist, 0))
        secs.append(A.section(le, (0, -1, 0), td, ch, foil(.09, 0.0)))
    last = secs[-1]
    cen = sum(last, V()) / len(last)
    A.loft(b, secs, LE_MATS, closed=True, cap0=True, pole1=cen + up * .03)
    # navigation light at the sharklet root leading edge (green starboard, red port)
    nl = tip_le + V((.05 * side, -.08, .05))
    b.lathe([(0, 0), (.045, .01), (.05, .06), (.03, .1), (0, .11)], "painted_steel_green" if side > 0 else "painted_steel_red",
            segments=16, base=nl, axis=(0, 1, 0))

    # flap track fairings (canoes) under the trailing edge
    for X in (6.9, 9.6, 12.3, 14.6):
        p0 = wing_point(X, .42, False, side) + V((0, 0, .06))
        pte = wing_point(X, 1.0, False, side)
        p1 = pte + V((0, -1.0, -.14))
        pts, rad = [], []
        for k in range(13):
            t = k / 12
            q = p0.lerp(p1, t)
            q.z -= .06 * math.sin(math.pi * t) ** .8
            pts.append(q)
            rad.append(max(.016, .15 * math.sin(math.pi * min(1, t * 1.15)) ** .6 * (1 - .35 * t)))
        b.sweep(pts, rad, SKIN, segments=14)

    # ---------------------------------------------------------------------------------------------- engine + pylon
    XE, ZE, YI = 5.75 * side, 1.70, 3.385         # nacelle axis x, axis height, intake lip plane (s 15.4)
    base = V((XE, YI, ZE))
    ax = (0, -1, 0)
    b.lathe([(.885, .17), (.872, .07), (.905, .012), (.965, 0), (1.025, .03), (1.058, .12), (1.065, .16)], LEADING, segments=56, base=base, axis=ax, caps=False)
    b.lathe([(1.065, .16), (1.098, .55), (1.112, 1.05), (1.10, 1.6), (1.065, 2.15), (1.01, 2.6), (.965, 2.93), (.952, 2.95)], SKIN, segments=56, base=base, axis=ax, caps=False)
    b.lathe([(.952, 2.95), (.94, 2.93), (.935, 2.6), (.93, 2.3)], BLK, segments=56, base=base, axis=ax, caps=False)    # bypass duct exit (dark)
    b.lathe([(.885, .17), (.87, .45), (.86, .74)], GREY, segments=56, base=base, axis=ax, caps=False)                  # intake barrel
    face = b.lathe([(.86, .74), (.86, .76), (.27, .76)], BLK, segments=56, base=base, axis=ax, caps=False)              # fan face
    P.planar_uv_along(b, face, ax)
    b.lathe([(0, .30), (.08, .38), (.17, .52), (.24, .68), (.27, .77)], GREY, segments=32, base=base, axis=ax, caps=False)   # spinner
    for k in range(24):                                                                                                  # fan blades
        a = 2 * math.pi * (k + .5) / 24
        d = V((math.cos(a), 0, math.sin(a)))
        with b.frame(rlib.frame_matrix(base + V((0, -.70, 0)) + d * .56, z=d, x=(0, 1, 0))):
            b.box((0, 0, 0), (.15, .012, .58), STEEL, rot=Euler((0, 0, math.radians(38))))
    b.lathe([(.80, 2.35), (.80, 2.95), (.76, 3.35), (.68, 3.8), (.59, 4.12)], GREY, segments=48, base=base, axis=ax, caps=False)   # core cowl
    b.lathe([(.59, 4.12), (.575, 4.16), (.55, 4.12), (.53, 3.9)], STEEL, segments=48, base=base, axis=ax, caps=False)              # core nozzle
    b.lathe([(.47, 3.85), (.45, 4.15), (.36, 4.5), (.2, 4.78), (0, 4.9)], STEEL, segments=40, base=base, axis=ax, caps=False)       # plug
    b.lathe([(.53, 3.9), (.47, 3.86)], BLK, segments=40, base=base, axis=ax, caps=False)
    # fan-cowl / thrust-reverser seam lines and a latch panel line
    for h in (1.05, 2.05):
        b.torus(base + V((0, -h, 0)), (0, 1, 0), 1.112 if h < 1.5 else 1.087, .006, GREY, segments=56, segments2=4)
    # pylon: side profile (y, z) extruded across x
    poly = [(YI - .55, ZE + 1.0), (YI - 1.05, ZE + 1.22), (1.62, 3.1), (-2.0, 2.97), (-4.05, 2.6), (-3.55, 2.42), (-1.3, 2.38),
            (-.3, 2.30), (.05, ZE + .72)]
    poly = [(y, z) for y, z in poly]
    with b.frame(rlib.frame_matrix((XE - .2, 0, 0), z=(1, 0, 0), x=(0, 1, 0))):
        b.prism(poly[::-1] if False else poly, 0, .4, SKIN, bevel=.045)

    # ---------------------------------------------------------------------------------------------- main gear
    XG, YG = 3.795 * side, -0.355
    zw = .578

    def tyre(c, dia, wid, n_grooves=4):
        R_, W_ = dia / 2, wid / 2
        rim = R_ * .55
        prof_ = [(rim * 1.04, -W_ * .78), (rim * 1.16, -W_ * .98), (R_ * .80, -W_), (R_ * .93, -W_ * .93), (R_ * .985, -W_ * .72)]
        gz = [(-.5 + (g + .5) / n_grooves) * W_ * 1.3 for g in range(n_grooves)]
        top = []
        for g in range(n_grooves):
            top += [(R_, gz[g] - .03), (R_ * .985, gz[g] - .012), (R_ * .985, gz[g] + .012), (R_, gz[g] + .03)]
        prof_ += top + [(R_ * .985, W_ * .72), (R_ * .93, W_ * .93), (R_ * .80, W_), (rim * 1.16, W_ * .98), (rim * 1.04, W_ * .78)]
        prof_ = [(r, h) for r, h in prof_]
        b.lathe(prof_, RUB, segments=40, base=c - V((W_ * 0, 0, 0)), axis=(1, 0, 0), caps=False)
        rimf = b.lathe([(rim * 1.04, -W_ * .78), (rim, -W_ * .7), (rim * .96, -W_ * .3), (rim * .55, -W_ * .22), (rim * .3, -W_ * .4),
                        (rim * .3, W_ * .4), (rim * .55, W_ * .22), (rim * .96, W_ * .3), (rim, W_ * .7), (rim * 1.04, W_ * .78)],
                       GREY, segments=40, base=c, axis=(1, 0, 0), caps=False)
        P.planar_uv_along(b, rimf, (1, 0, 0))
        for k in range(8):
            a = 2 * math.pi * k / 8
            q = c + V((0, math.cos(a), math.sin(a))) * rim * .42
            b.cylinder(q - V((W_ * .45, 0, 0)), q + V((W_ * .45, 0, 0)), .016, STEEL, segments=6)
        b.cylinder(c - V((W_ * .5, 0, 0)), c + V((W_ * .5, 0, 0)), rim * .2, STEEL, segments=16)

    for dx in (-.46, .46):
        tyre(V((XG + dx, YG, zw)), 1.17, .42)
    b.cylinder((XG - .60, YG, zw), (XG + .60, YG, zw), .085, GREY, segments=20)
    b.cylinder((XG, YG, zw), (XG, YG, 1.55), .105, STEEL, segments=24)                 # chrome slider
    zw_low = wing_point(abs(XG), .62, False, side).z
    b.cylinder((XG, YG, 1.35), (XG, YG, zw_low + .25), .155, GREY, segments=24)        # oleo cylinder into the wing
    b.lathe([(.105, 0), (.17, .02), (.17, .09), (.155, .11)], GREY, segments=24, base=(XG, YG, 1.33))   # gland nut
    b.box((XG, YG, zw + .02), (.36, .30, .22), GREY, bevel=.03)                        # axle yoke
    # torque links (front of the strut)
    for z0, z1 in ((zw + .14, 1.0), (1.0, 1.42)):
        b.box((XG, YG + .2, (z0 + z1) / 2), (.05, .07, z1 - z0 + .04), GREY, rot=Euler((math.radians(18 if z0 < .9 else -18), 0, 0)), bevel=.008)
    b.cylinder((XG - .05, YG + .26, 1.0), (XG + .05, YG + .26, 1.0), .035, STEEL, segments=10)
    # side stay to the fuselage
    b.cylinder((XG, YG - .05, 1.85), (XG * .42, YG - .2, 2.55), .07, GREY, segments=16)
    b.cylinder((XG * .7, YG - .12, 2.18), (XG * .7, YG + .5, 2.32), .05, GREY, segments=12)
    # gear leg door (outboard of the leg)
    with b.frame(rlib.frame_matrix((XG + .225 * side, 0, 0), z=(1, 0, 0), x=(0, 1, 0))):
        b.prism([(YG - .48, 1.45), (YG - .30, 1.28), (YG + .42, 1.28), (YG + .55, 1.5), (YG + .55, 2.62), (YG - .48, 2.62)], -.016, .016, SKIN, bevel=.008)
    b.box((XG + .14 * side, YG + .02, 1.6), (.2, .1, .08), GREY)
    b.box((XG + .14 * side, YG + .02, 2.35), (.2, .1, .08), GREY)
    # brake hydraulic line
    b.tube_path([(XG - .04 * side, YG - .14, 2.4), (XG - .04 * side, YG - .14, 1.6), (XG - .2 * side, YG - .1, .8)], .012, BLK, bend_radius=.1, segments=8)


# ------------------------------------------------------------------------------------------------ nose gear
YNG = YG + 12.64
s_ng = YN - YNG
zfus = prof(s_ng)[1]
for dx in (-.25, .25):
    c = V((dx, YNG, .376))
    R_, W_ = .38, .11
    b.lathe([(.2, -W_ * .8), (.23, -W_), (.33, -W_), (.37, -W_ * .75), (.38, -W_ * .3), (.375, 0), (.38, W_ * .3), (.37, W_ * .75),
             (.33, W_), (.23, W_), (.2, W_ * .8)], RUB, segments=36, base=c, axis=(1, 0, 0), caps=False)
    rf = b.lathe([(.2, -W_ * .8), (.19, -W_ * .3), (.1, -W_ * .4), (.06, -W_ * .6), (.06, W_ * .6), (.1, W_ * .4), (.19, W_ * .3), (.2, W_ * .8)],
                 GREY, segments=36, base=c, axis=(1, 0, 0), caps=False)
    P.planar_uv_along(b, rf, (1, 0, 0))
b.cylinder((-.33, YNG, .376), (.33, YNG, .376), .05, GREY, segments=16)
b.cylinder((0, YNG, .376), (0, YNG + .02, 1.15), .07, STEEL, segments=20)
b.cylinder((0, YNG + .02, 1.0), (0, YNG + .05, zfus + .3), .1, GREY, segments=20)
b.lathe([(.07, 0), (.12, .02), (.12, .08), (.1, .1)], GREY, segments=20, base=(0, YNG + .015, .98))
b.box((0, YNG, .43), (.2, .16, .16), GREY, bevel=.02)
b.box((0, YNG - .12, .8), (.04, .05, .5), GREY, rot=Euler((math.radians(-15), 0, 0)), bevel=.006)       # torque link
b.cylinder((0, YNG + .05, 1.35), (0, YNG + 1.05, zfus + .25), .05, GREY, segments=12)                    # drag brace
b.box((0, YNG + .12, 1.3), (.34, .14, .12), GREY, bevel=.02)                                              # taxi / take-off lights
for dx in (-.09, .09):
    b.cylinder((dx, YNG + .19, 1.3), (dx, YNG + .21, 1.3), .05, "emissive_white", segments=16)
b.box((0, YNG - .1, 1.62), (.24, .12, .14), GREY, bevel=.02)                                              # steering actuator
for sx in (-1, 1):                                                                                      # aft nose-gear doors (open)
    zt_, zb_, w_ = prof(s_ng - .2)
    b.box((sx * .40, YNG - .25, zb_ - .14), (.02, .75, .3), SKIN, bevel=.006)

# ------------------------------------------------------------------------------------------------ empennage
# fin: symmetric sections in vertical planes, root inside the tail cone, tip at 11.76 m
fin = []
for k, z in enumerate((5.05, 5.7, 6.6, 7.7, 8.9, 10.1, 11.1, 11.76)):
    tz = (z - 5.85) / (11.76 - 5.85)
    le = -11.2 - max(tz, -.2) * (15.18 - 11.2)
    ch = 5.6 + (1.9 - 5.6) * tz
    if z < 5.85:
        ch = 5.6 + (5.85 - z) * .9
        le = -11.2 + (5.85 - z) * .75
    t = .105 - .015 * max(0, tz)
    fin.append(A.section((0, le, z), (0, -1, 0), (1, 0, 0), ch, foil(t, 0.0)))
FIN_MATS = [LEADING if NA - 2 <= i <= NA + 1 else SKIN for i in range(2 * NA + 1)]
last = fin[-1]
A.loft(b, fin, FIN_MATS, closed=True, cap0=True, cap1=True)
# dorsal fillet (fairing from the crown into the fin leading edge)
with b.frame(rlib.frame_matrix((-.09, 0, 0), z=(1, 0, 0), x=(0, 1, 0))):
    b.prism([(-9.3, prof(YN + 9.3)[0] - .12), (-11.25, 5.95), (-11.05, 6.3), (-11.7, 6.35), (-12.2, 5.6), (-12.0, 5.2)][::-1], 0, .18, SKIN, bevel=.06)
# rudder hinge seam
for z0, z1 in ((5.95, 11.6),):
    for sx in (1, -1):
        pts = []
        for k in range(12):
            z = z0 + (z1 - z0) * k / 11
            tz = (z - 5.85) / (11.76 - 5.85)
            le = -11.2 - tz * (15.18 - 11.2)
            ch = 5.6 + (1.9 - 5.6) * tz
            f = .68
            t = .105 - .015 * tz
            yt = 5 * t * (.2969 * math.sqrt(f) - .126 * f - .3516 * f * f + .2843 * f ** 3 - .1015 * f ** 4) * ch
            pts.append(V((sx * (yt + .002), le - f * ch, z)))
        A.strip(b, pts, [V((sx, 0, 0))] * len(pts), .014, GREY, closed=False)
# horizontal stabilisers
for side in (1, -1):
    secs = []
    for X in (.45, 1.0, 2.2, 3.6, 5.0, 6.2):
        tX = (X - 1.0) / (6.2 - 1.0)
        le = -12.6 - max(X - 1.0, 0) * math.tan(math.radians(32))
        ch = 3.7 + (1.4 - 3.7) * max(tX, 0)
        z = 4.86 + max(X - 1.0, 0) * math.tan(math.radians(6))
        secs.append(A.section((X * side, le, z), (0, -1, 0), (-math.sin(math.radians(6)) * side, 0, math.cos(math.radians(6))), ch, foil(.11, 0.0)))
    A.loft(b, secs, FIN_MATS, closed=True, cap0=True, cap1=True)

# ------------------------------------------------------------------------------------------------ windows, doors, details
def outline(cs, cz, w, h, r, step=.05):
    pts = A.rounded_rect(w, h, r, seg=5)
    out = []
    for i in range(len(pts)):
        a, c = V((*pts[i], 0)), V((*pts[(i + 1) % len(pts)], 0))
        n = max(1, int((c - a).length / step))
        for k in range(n):
            q = a.lerp(c, k / n)
            out.append((cs + q.x, cz + q.y))
    return out


def skin_patch(cs, cz, w, h, r, side, off, mat):
    o = outline(cs, cz, w, h, r)
    pts = [skin(s, z, side, off)[0] for s, z in o]
    c = skin(cs, cz, side, off)[0]
    A.patch(b, pts, mat, centre=c)


def skin_seam(cs, cz, w, h, r, side, mat=GREY, width=.018, lift=.004):
    o = outline(cs, cz, w, h, r)
    pts, nrm = [], []
    for s, z in o:
        p, n = skin(s, z, side, 0.0)
        pts.append(p); nrm.append(n)
    A.strip(b, pts, nrm, width, mat, closed=True, lift=lift)


ZW = 4.32
PITCH = .533
win_s = [6.62 + PITCH * k for k in range(47)]
win_s = [s for s in win_s if not (31.3 < s)]
for side in (1, -1):
    for s in win_s:
        skin_patch(s, ZW, .245, .345, .1, side, .004, BLK)
        skin_patch(s, ZW, .2, .3, .08, side, .0065, GLASS)
    # forward and aft passenger / service doors
    for sd in (5.25, 32.35):
        if side < 0 and sd < 10:
            skin_patch(sd, 4.34, .80, 1.84, .16, side, .003, BLK)            # L1 open: dark doorway for the bridge
            skin_seam(sd, 4.34, .86, 1.90, .18, side, GREY, .03, .004)
        else:
            skin_seam(sd, 4.34, .81, 1.85, .16, side)
            skin_patch(sd, 4.78, .17, .24, .07, side, .004, BLK)
            skin_patch(sd, 4.78, .14, .21, .06, side, .006, GLASS)
            for dz in (-.62, -.3):                                            # handle recess / slide-bar marks
                skin_patch(sd + .28, 4.34 + dz, .12, .05, .02, side, .003, GREY)
    # overwing emergency exits
    for so in (16.78, 17.84):
        skin_seam(so, 4.15, .51, 1.0, .1, side)
# starboard cargo doors
skin_seam(9.55, 2.62, 1.82, 1.25, .12, 1)
skin_seam(25.3, 2.70, 1.82, 1.20, .12, 1)
skin_seam(27.65, 3.0, .95, .9, .1, 1)
# service panels (avionics hatch, potable water, toilet service) - small seams
skin_seam(3.9, 2.55, .45, .4, .05, 1)
skin_seam(30.2, 3.5, .35, .3, .04, 1)
skin_seam(29.2, 3.45, .35, .3, .04, -1)

# cockpit windows: (s, z or phi) corners per window, built as conformed bilinear grid patches
def cockpit_window(corners, side, off, mat, nu=6, nv=6, inset=0.0):
    """corners: 4 (s, phi) in the upper starboard quadrant (phi from the side, rad), counter-clockwise in (s, phi)."""
    c = corners
    if inset:
        cs = sum(p[0] for p in c) / 4; cp = sum(p[1] for p in c) / 4
        c = [(cs + (p[0] - cs) * (1 - inset), cp + (p[1] - cp) * (1 - inset)) for p in c]
    grid = []
    for i in range(nu + 1):
        u = i / nu
        row = []
        for j in range(nv + 1):
            v = j / nv
            s = (1 - u) * (1 - v) * c[0][0] + u * (1 - v) * c[1][0] + u * v * c[2][0] + (1 - u) * v * c[3][0]
            ph = (1 - u) * (1 - v) * c[0][1] + u * (1 - v) * c[1][1] + u * v * c[2][1] + (1 - u) * v * c[3][1]
            row.append(skin_phi(s, ph, side, off)[0])
        grid.append(row)
    A.loft(b, grid, mat, closed=False)


def ph_of(s, z):
    return phi_at(s, z, 1)


CW = [  # windscreen, sliding side window, rear side window (corner order: low-front, low-rear, high-rear, high-front)
    [(1.62, ph_of(1.62, 4.36)), (2.50, ph_of(2.50, 4.52)), (2.86, math.radians(63)), (2.16, math.radians(87))],
    [(2.60, ph_of(2.60, 4.54)), (3.48, ph_of(3.48, 4.58)), (3.52, ph_of(3.52, 5.22)), (2.98, ph_of(2.98, 5.24))],
    [(3.58, ph_of(3.58, 4.59)), (4.16, ph_of(4.16, 4.61)), (4.06, ph_of(4.06, 5.14)), (3.64, ph_of(3.64, 5.26))],
]
for side in (1, -1):
    for cw in CW:
        # black surround then glass (order of corners: s increases along u, phi along v)
        quad = [cw[0], cw[1], cw[2], cw[3]]
        cockpit_window([quad[0], quad[1], quad[2], quad[3]], side, .007, BLK)
        cockpit_window([quad[0], quad[1], quad[2], quad[3]], side, .010, GLASS, inset=.1)

# crown / belly details: anti-collision beacons, antennas, pitot probes
for s, top in ((15.2, True), (13.4, False)):
    zt_, zb_, w_ = prof(s)
    z0 = zt_ if top else zb_ - max(0.0, fair_off(s, -math.pi / 2))
    dz = 1 if top else -1
    b.lathe([(.11, 0), (.11, .02), (.085, .07), (.0, .1)], "painted_steel_red", segments=20, base=(0, YN - s, z0 - dz * .01), axis=(0, 0, dz))
for s, top, hgt in ((9.8, True, .32), (21.5, True, .28), (23.0, True, .2), (8.2, False, .22)):
    zt_, zb_, w_ = prof(s)
    z0 = zt_ - .01 if top else zb_ + .01
    dz = 1 if top else -1
    with b.frame(rlib.frame_matrix((0, YN - s, z0), z=(0, 0, dz), x=(0, 1, 0))):
        b.prism([(-.18, 0), (.14, 0), (-.02, hgt), (-.1, hgt)], -.012, .012, GREY, bevel=.004)
for side in (1, -1):
    p, n = skin(2.7, 3.55, side, 0)
    b.cylinder(p - n * .02, p + n * .12, .012, STEEL, segments=8)
    b.cylinder(p + n * .12, p + n * .12 + V((0, .14, 0)), .009, STEEL, segments=8)
    p, n = skin(3.3, 3.05, side, 0)
    b.box(p + n * .01, (.06, .09, .06), GREY, bevel=.006)

# ------------------------------------------------------------------------------------------------ finish
door_l1 = skin(5.25, 3.42, -1, 0.0)[0]
door_l1_n = skin(5.25, 4.3, -1, 0.0)[1]
views = A.look_views([
    ("refcam", (69.0, -5.24, 1.414), (2.0, 11.3, 4.4), 36),
    ("hero", (30, 36, 14), (0, 1, 3.2), 35),
    ("port", (-38, 12, 6), (0, 3, 4), 35),
    ("front", (0, 52, 3.5), (0, 0, 4.2), 50),
    ("close_nose", (7.5, 24.5, 4.8), (0, 15.2, 4.2), 40),
    ("close_engine", (13.5, 9.5, 1.6), (5.75, 2.5, 1.9), 40),
    ("close_gear", (9.5, -6.5, 1.2), (3.8, -.9, 1.1), 40),
    ("tail", (16, -30, 9), (0, -14, 6.5), 40),
    ("top", (0, .5, 75), (0, 0, 0), 50),
])
P.finish(ASSET, b, {"semantic": "airliner", "name": "Narrow-body twin-jet (generic, unbranded)", "scenario": "gitex-09",
                    "orientation": "nose +Y, starboard +X; pivot = fuselage mid-length on the centre line, tyres on z 0",
                    "anchors": {"door_L1_sill": [round(c, 3) for c in door_l1], "door_L1_normal": [round(c, 3) for c in door_l1_n],
                                "nose_tip": [0, round(YN, 3), ZTIP], "nose_gear_axle": [0, round(YNG, 3), .376],
                                "main_gear_axles_y": YG},
                    "notes": "A320-class proportions; lofted fuselage with cockpit glazing, 2x%d windows, door/exit/cargo seams, "
                             "belly fairing, swept wings with dihedral, sharklets, flap-track fairings, CFM-type nacelles on pylons, "
                             "gear with 6 tyres. L1 door open (dark doorway) for the boarding bridge." % len(win_s)},
         box=(36.2, 37.8, 11.9), diag=(52.0, 54.5), tris=(30000, 150000), views=views)
