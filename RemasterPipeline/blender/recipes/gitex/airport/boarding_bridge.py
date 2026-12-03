"""gx.airport.boarding_bridge - apron-drive passenger boarding bridge (two telescoping glazed tunnels), docked.

Like the Zayed International jet-bridge photo (docs/gitex/references/real_photos/zayed_airport_jet_bridge.jpg) and the
glazed X-braced tunnel of the sector reference: rotunda on a column with a short fixed link into the terminal facade,
tunnel A (inner, 2.6 x 2.9 m outside) and tunnel B (outer, 2.3 x 2.65 m, telescoped 1.0 m into A) with glazed side
panels, steel posts, chords and X bracing, ribbed roof; drive column (two square lift columns, cross beam, steerable
bogie with twin solid rubber wheels, drive motors, control box); cab with its own rotating drum, cladding, side
window, floodlight and amber beacon; folding canopy (bellows) and rubber floor bumper meeting the aircraft door;
service door, landing and service stair down to the apron. No text or branding.

Frame (contract): metres, Blender Z up, +Y = asset front = the direction the cab faces (towards the aircraft door),
pivot = footprint centre on the ground. Built first in a door frame (origin = L1 door sill centre projected to the
ground, cab floor at the sill height 3.42 m) and then recentred; the manifest records `anchors.door_contact` (door sill
centre, asset frame after recentring) so the integrator can check the docking.

Placement (gitex-09, see docs/gitex/photoreal/placements/gitex-09.airport.json): yaw 180 (cab faces world -Z, the
aircraft's port side). Door sill of gx.airport.airliner at world (18.409, 3.464, 70.184); tunnel axis slewed 12 deg off
world +X towards the terminal facade (x = 39.874 - 0.1558 (z - 43.244), the gx.airport.terminal_bay line).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector, Matrix, Euler

V = Vector
ASSET = "gx.airport.boarding_bridge"
rlib.reset()
b = rlib.Builder(ASSET)

CLAD, FRAME, GLASS, DARK, RUB = "aluminium_cladding", "painted_steel", "glass", "black_plastic", "rubber"
GREY, GALV, STEEL, YEL = "painted_steel_grey", "galvanized_steel", "brushed_steel", "painted_steel_yellow"

ZS = 3.42                       # door sill = cab floor
# ---------------------------------------------------------------------------------------------- layout (door frame)
DOOR_W = V((18.409, 70.184))    # world (x, z) of the door sill centre


def to_local(xw, zw):
    """world (x, z) -> door-frame Blender (x, y) for yaw 180."""
    return V((DOOR_W.x - xw, DOOR_W.y - zw))


TH = math.radians(12.0)
DIR = V((-math.cos(TH), -math.sin(TH)))         # tunnel direction from the cab to the rotunda (local)
PB0 = V((-1.45, -1.6))                           # tunnel B front end: enters the cab's side wall (local x -1.5)
C = PB0 - DIR * .95                              # cab pivot on the tunnel axis
R_LEN = 10.45                                    # rotunda back 0.17 m in front of the Codex facade bay (x 30.87)
RC = C + DIR * R_LEN                             # rotunda centre
RR = 1.55                                        # rotunda drum radius
Z_ROT = 4.10                                     # rotunda floor
FAC_N = V((-1.0, 0.0))                           # facade outward normal (world x, z): Codex bays face -X


def facade_x(zw):
    """Outer face of the Codex terminal facade bay at world z (CoastalAirfield.cs / CoastalDetail.TerminalDetail:
    bay j centre z 43.244 + 4.3 j, glass at x 35.874 - 0.67 j, frames/columns 0.315 m proud)."""
    j = round((zw - 43.244) / 4.3)
    return 35.559 - .67 * j


# ---------------------------------------------------------------------------------------------- tunnel builder
def tunnel(p0, z0, p1, z1, W, H, n_panels, glaze=True, end_frames=(True, True)):
    """Rectangular glazed tunnel from plan point p0 (floor z0) to p1 (floor z1). Local frame: x along, y across, z up."""
    d2 = (p1 - p0)
    Ln = math.hypot(d2.length, z1 - z0)
    ax = V((d2.x, d2.y, z1 - z0)).normalized()
    side = V((-d2.y, d2.x, 0)).normalized()
    up = ax.cross(side).normalized()
    if up.z < 0:
        side = -side
        up = ax.cross(side).normalized()
    M = Matrix((ax, side, up)).transposed().to_4x4()
    M.translation = V((p0.x, p0.y, z0))
    with b.frame(M):
        hw = W / 2
        b.box((Ln / 2, 0, -.11), (Ln, W, .22), GREY, bevel=.02)                       # floor deck
        for s in (-1, 1):
            b.box((Ln / 2, s * (hw - .06), -.13), (Ln, .14, .26), FRAME, bevel=.015)  # bottom chords
            b.box((Ln / 2, s * (hw - .06), H - .08), (Ln, .14, .16), FRAME, bevel=.015)   # top chords
            b.box((Ln / 2, s * (hw - .02), .22), (Ln - .02, .05, .44), CLAD)            # kick panel
        b.box((Ln / 2, 0, H + .03), (Ln, W + .06, .1), CLAD, bevel=.02)                 # roof deck
        b.box((Ln / 2, 0, H + .13), (Ln, W * .7, .1), CLAD, bevel=.04)                  # roof crown
        nr = max(2, int(Ln / .55))
        for i in range(nr + 1):                                                      # roof standing seams
            x = .05 + (Ln - .1) * i / nr
            b.box((x, 0, H + .1), (.025, W + .02, .05), FRAME)
        pitch = Ln / n_panels
        for i in range(n_panels + 1):
            x = min(max(i * pitch, .06), Ln - .06)
            for s in (-1, 1):
                b.box((x, s * (hw - .06), H / 2), (.12, .14, H), FRAME, bevel=.012)    # posts
            b.box((x, 0, -.28), (.12, W - .1, .14), GREY)                              # floor beams under the deck
        for i in range(n_panels):
            xa, xb = i * pitch + .07, (i + 1) * pitch - .07
            for s in (-1, 1):
                if glaze:
                    b.box(((xa + xb) / 2, s * (hw - .07), (.44 + H - .16) / 2), (xb - xa, .02, H - .16 - .44), GLASS)
                # X bracing in front of the glass
                za, zb = .5, H - .2
                for (u0, v0), (u1, v1) in (((xa, za), (xb, zb)), ((xa, zb), (xb, za))):
                    a3, c3 = V((u0, s * (hw - .02), v0)), V((u1, s * (hw - .02), v1))
                    K.flat_bar(b, a3, c3, .07, .035, FRAME, normal=(0, s, 0))
                b.box(((xa + xb) / 2, s * (hw - .03), (za + zb) / 2), (.16, .05, .16), FRAME, rot=Euler((math.radians(45) * 0, 0, 0)))
        for e, on in ((0, end_frames[0]), (Ln, end_frames[1])):                     # end portals
            if not on:
                continue
            ex = min(max(e, .09), Ln - .09)
            for s in (-1, 1):
                b.box((ex, s * (hw + .03), H / 2), (.18, .1, H + .3), CLAD, bevel=.02)
            b.box((ex, 0, H + .12), (.18, W + .16, .22), CLAD, bevel=.02)
            b.box((ex, 0, -.2), (.18, W + .16, .3), CLAD, bevel=.02)
    return M, Ln


# ---------------------------------------------------------------------------------------------- rotunda + fixed link
R3 = V((RC.x, RC.y, 0))
b.lathe([(.62, -P.EMBED), (.62, .25), (.55, .3)], "concrete", segments=40, base=R3, caps=False)
b.lathe([(.55, .3), (0, .3)], "concrete", segments=40, base=R3, caps=False)
b.cylinder(R3 + V((0, 0, .3)), R3 + V((0, 0, .34)), .5, GALV, segments=32)
for k in range(8):
    a = 2 * math.pi * (k + .5) / 8
    P.anchor_bolt(b, R3 + V((math.cos(a) * .42, math.sin(a) * .42, .34)), .03, proj=.07)
b.cylinder(R3 + V((0, 0, .34)), R3 + V((0, 0, Z_ROT - .6)), .36, FRAME, segments=32)           # rotunda column
b.lathe([(.36, 0), (.36, .05), (1.1, .5), (1.2, .6)], FRAME, segments=40, base=R3 + V((0, 0, Z_ROT - .95)), caps=False)   # column head cone
b.lathe([(1.25, -.3), (RR + .05, -.25), (RR + .05, 0), (0, 0)], GREY, segments=48, base=R3 + V((0, 0, Z_ROT - .08)), caps=False)   # floor drum
b.lathe([(RR, 0), (RR, 2.95)], CLAD, segments=48, base=R3 + V((0, 0, Z_ROT - .08)), caps=False)                   # drum wall
for k in range(24):                                                                                               # drum ribs
    a = 2 * math.pi * k / 24
    q = R3 + V((math.cos(a) * (RR + .02), math.sin(a) * (RR + .02), Z_ROT + 1.4))
    b.box(q, (.05, .05, 2.95), FRAME, rot=Euler((0, 0, a)))
b.lathe([(RR + .12, 0), (RR + .12, .3), (RR - .2, .45), (.0, .55)], CLAD, segments=48, base=R3 + V((0, 0, Z_ROT + 2.85)), caps=False)  # roof cap
b.torus(R3 + V((0, 0, Z_ROT + 2.87)), (0, 0, 1), RR + .12, .04, FRAME, segments=48, segments2=6)
# fixed link from the rotunda into the facade (runs along the facade normal into the building)
fl_dir = V((-FAC_N.x, -FAC_N.y))                        # world direction into the building
fl_dir_l = V((-fl_dir.x, -fl_dir.y))                    # local (yaw 180 flips x and z)
rw = V((DOOR_W.x - RC.x, DOOR_W.y - RC.y))              # rotunda centre in world (x, z)
dist_to_fac = (facade_x(rw.y) - rw.x) * abs(FAC_N.x)    # perpendicular distance rotunda centre -> facade
FL0 = RC + fl_dir_l * (RR - .3)
FL1 = RC + fl_dir_l * (dist_to_fac + .7)                # 0.7 m into the building (behind the glass)
M_fl, _ = tunnel(FL0, Z_ROT, FL1, Z_ROT, 2.9, 3.0, 2, glaze=False, end_frames=(False, True))
with b.frame(M_fl):
    Lf = (FL1 - FL0).length
    for s in (-1, 1):
        b.box((Lf / 2, s * 1.43, 1.6), (Lf - .2, .06, 2.4), CLAD)                      # solid clad sides
        for k in range(4):
            b.box((Lf / 2, s * 1.47, .5 + k * .62), (Lf - .2, .02, .03), FRAME)       # panel joints
    for s in (-1, 1):                                                               # support legs to the apron
        b.box((.6, s * 1.25, (-Z_ROT + .06 - .3) / 2), (.22, .22, Z_ROT - .36), FRAME, bevel=.01)
        b.box((.6, s * 1.25, -Z_ROT + .03), (.45, .45, .06), GALV)

# ---------------------------------------------------------------------------------------------- tunnels A and B
LA, LB, OVL = 4.7, 4.55, .95
pA1 = RC - DIR * (RR - .35)                                    # A rear end inside the drum
pA0 = pA1 - DIR * LA                                           # A front end (towards the cab)
pB1 = pA0 + DIR * OVL                                          # B rear end, telescoped inside A
pB0 = pB1 - DIR * LB                                           # B front end at the cab drum
slope = (Z_ROT - ZS) / ((pA1 - C).length)


def zfloor(p):
    return ZS + slope * (p - C).dot(DIR) / 1.0


M_A, L_A = tunnel(pA0, zfloor(pA0), pA1, zfloor(pA1), 2.62, 2.9, 3)
M_B, L_B = tunnel(pB0, zfloor(pB0) + .08, pB1, zfloor(pB1) + .08, 2.32, 2.62, 3)
# tunnel A lip / wiper seal around B
with b.frame(M_A):
    b.box((.05, 0, 2.9 - .02), (.12, 2.5, .08), DARK)
    for s in (-1, 1):
        b.box((.05, s * 1.24, 1.4), (.12, .08, 2.7), DARK)
# under-tunnel apron floodlight
with b.frame(M_A):
    b.box((.9, 0, -.42), (.36, .22, .12), GREY, bevel=.02)
    b.box((.9, 0, -.49), (.3, .16, .02), "emissive_white")
# cable festoon / service duct along tunnel B side
with b.frame(M_B):
    b.box((L_B / 2, -1.2, -.3), (L_B - .3, .16, .12), GALV, bevel=.01)

# ---------------------------------------------------------------------------------------------- drive column + bogie
DC = C + DIR * 2.55
zt = zfloor(DC) + .08 - .4                    # tunnel B underside at the column
perp = V((-DIR.y, DIR.x))
dir3, perp3 = V((DIR.x, DIR.y, 0)), V((perp.x, perp.y, 0))
D3 = V((DC.x, DC.y, 0))
ZB = .72                                      # cross beam centre height
for s in (-1, 1):
    q = D3 + perp3 * s * 1.42
    rot = Euler((0, 0, math.atan2(DIR.y, DIR.x)))
    b.box(q + V((0, 0, (ZB + 2.05) / 2)), (.34, .34, 2.05 - ZB), FRAME, rot=rot, bevel=.02)           # outer tube
    b.box(q + V((0, 0, (1.9 + zt) / 2)), (.27, .27, zt - 1.9), STEEL, rot=rot, bevel=.012)            # inner tube (lift)
    b.box(q + V((0, 0, 2.06)), (.42, .42, .06), FRAME, rot=rot, bevel=.01)                           # collar
    b.box(q + V((0, 0, zt + .05)), (.5, .5, .12), FRAME, rot=rot, bevel=.01)                         # head bracket
    b.box(D3 + perp3 * s * 1.3 + V((0, 0, zt + .05)), (.5, .4, .1), FRAME, rot=rot)                 # bracket to tunnel chord
b.box(D3 + V((0, 0, ZB)), (.42, 3.2, .36), FRAME, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))), bevel=.025)   # cross beam
b.cylinder(D3 + V((0, 0, ZB - .18)), D3 + V((0, 0, ZB - .3)), .32, GREY, segments=32)                 # slewing ring
# bogie frame + twin wheels (axle across the drive direction = along perp)
WR, WW = .36, .30
for s in (-1, 1):
    wc = D3 + perp3 * s * .42 + V((0, 0, WR))
    prof = [(.2, -WW / 2 + .02), (.27, -WW / 2), (WR - .03, -WW / 2), (WR, -WW / 2 + .04), (WR, WW / 2 - .04), (WR - .03, WW / 2), (.27, WW / 2), (.2, WW / 2 - .02)]
    b.lathe(prof, RUB, segments=40, base=wc, axis=perp3, caps=False)
    rf = b.lathe([(.2, -WW / 2 + .02), (.19, -.06), (.08, -.1), (.08, .1), (.19, .06), (.2, WW / 2 - .02)], GREY, segments=32, base=wc, axis=perp3, caps=False)
    P.planar_uv_along(b, rf, perp3)
    for k in range(6):
        a = 2 * math.pi * k / 6
        _, u, v = P.basis(perp3)
        P.hex_nut(b, wc + perp3 * s * .1 + (u * math.cos(a) + v * math.sin(a)) * .12, perp3 * s, .014)
b.box(D3 + V((0, 0, WR)), (.5, .5, .4), GREY, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))), bevel=.03)              # gearbox / pivot housing
b.box(D3 + V((0, 0, ZB - .36)), (.8, 1.25, .18), GREY, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))), bevel=.02)        # bogie frame
for s in (-1, 1):                                                                                                     # drive motors
    b.cylinder(D3 + dir3 * .45 + perp3 * s * .25 + V((0, 0, WR + .05)), D3 + dir3 * .45 + perp3 * s * .25 + V((0, 0, WR + .35)), .11, GREY, segments=20)
b.box(D3 + dir3 * -.55 + V((0, 0, ZB + .05)), (.45, .65, .55), GREY, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))), bevel=.03)   # control box
b.box(D3 + dir3 * -.79 + V((0, 0, ZB + .05)), (.02, .45, .35), CLAD, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))))
for s in (-1, 1):                                                                                                     # yellow/black bumper bars
    b.box(D3 + dir3 * s * .7 + V((0, 0, .32)), (.06, 1.5, .1), YEL, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))), bevel=.01)
    b.box(D3 + dir3 * s * .62 + perp3 * .7 + V((0, 0, .32 + (ZB - .5) / 2)), (.06, .06, ZB - .32), FRAME, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))))
    b.box(D3 + dir3 * s * .62 - perp3 * .7 + V((0, 0, .32 + (ZB - .5) / 2)), (.06, .06, ZB - .32), FRAME, rot=Euler((0, 0, math.atan2(DIR.y, DIR.x))))
# hoses / cables from the tunnel down the column
b.tube_path([D3 + perp3 * -1.2 + V((0, 0, zt - .05)), D3 + perp3 * -1.2 + V((0, 0, 1.4)), D3 + perp3 * -.6 + dir3 * -.4 + V((0, 0, ZB + .3))],
            .025, DARK, bend_radius=.25, segments=10)

# ---------------------------------------------------------------------------------------------- cab
CX0, CX1 = -1.5, 1.5             # cab side walls (local x)
CY0, CY1 = -2.75, -.42           # rear wall, front wall line (local y)
ZC0, ZC1 = ZS - .26, ZS + 2.62   # cab floor underside, roof top
with b.frame(M_B):                                                                                               # flexible seal where B meets the cab
    for s in (-1, 1):
        b.box((.02, s * 1.22, 1.3), (.16, .1, 2.9), DARK)
    b.box((.02, 0, 2.66), (.16, 2.5, .12), DARK)
b.box((CX0 - .02, (CY0 + CY1) / 2, ZS - .32), (.5, CY1 - CY0, .14), GREY, bevel=.02)                                  # cab support beam to tunnel B
b.box(((CX0 + CX1) / 2, (CY0 + CY1) / 2, ZS - .14), (CX1 - CX0, CY1 - CY0, .28), GREY, bevel=.02)                      # floor
b.box((CX0 + .04, (CY0 + CY1) / 2, (ZS + ZC1) / 2), (.08, CY1 - CY0, ZC1 - ZS), CLAD, bevel=.02)                    # side walls
b.box((CX1 - .04, (CY0 + CY1) / 2, (ZS + ZC1) / 2), (.08, CY1 - CY0, ZC1 - ZS), CLAD, bevel=.02)
b.box(((CX0 + CX1) / 2, CY0 + .04, (ZS + ZC1) / 2), (CX1 - CX0, .08, ZC1 - ZS), CLAD, bevel=.02)                    # rear wall
b.box(((CX0 + CX1) / 2, (CY0 + CY1) / 2, ZC1 - .06), (CX1 - CX0 + .12, CY1 - CY0 + .1, .16), CLAD, bevel=.03)       # roof
b.box(((CX0 + CX1) / 2, (CY0 + CY1) / 2, ZC1 + .05), (CX1 - CX0 - .3, CY1 - CY0 - .3, .08), GREY, bevel=.02)
for k in range(5):                                                                                               # cladding joints
    z = ZS + .45 + k * .45
    for x in (CX0 - .002, CX1 + .002):
        b.box((x, (CY0 + CY1) / 2, z), (.012, CY1 - CY0 - .1, .02), FRAME)
# side window (photo: one window on the cab side wall) on the +x (tail-side) wall and the -x wall
for x, s in ((CX1, 1), (CX0, -1)):
    b.box((x + s * .01, -1.35, ZS + 1.55), (.03, .78, .72), FRAME, bevel=.06)
    b.box((x + s * .028, -1.35, ZS + 1.55), (.012, .66, .6), GLASS, bevel=.05)
# front portal frame around the opening
OW, OH = 2.25, 2.3
for s in (-1, 1):
    b.box((s * (OW / 2 + .2), CY1 - .04, (ZS + ZC1) / 2), (.4, .14, ZC1 - ZS), CLAD, bevel=.02)
b.box((0, CY1 - .04, ZS + OH + (ZC1 - ZS - OH) / 2), (OW, .14, ZC1 - ZS - OH), CLAD, bevel=.02)
b.box((0, CY1 - .3, ZS + OH + .05), (OW + .2, .45, .06), GREY)                                                        # canopy actuator beam
# interior glimpse: cab back wall dark, door opening to the drum, floor plate
b.box((0, CY0 + .1, ZS + 1.1), (1.0, .02, 2.1), DARK)
b.box((0, (CY0 + CY1) / 2, ZS + .01), (CX1 - CX0 - .2, CY1 - CY0 - .2, .02), "steel_grating")
# folding canopy (bellows) from the portal to the fuselage: inverted-U rings alternating in/out
def skin_dy(z):
    """How far the fuselage skin lies further from the cab (local +y) at height z than at the sill (airliner section)."""
    zc, hu = 3.85, 2.07
    zz = min(z, 5.55)
    return max(0.0, 1.94 - 1.975 * math.sqrt(max(0.0, 1 - ((zz - zc) / hu) ** 2)) - .02)


NFOLD = 11
rings = []
for k in range(NFOLD + 1):
    t = k / NFOLD
    y = CY1 + .02 + t * (-.08 - CY1 - .02)
    infl = .10 if k % 2 else 0.0
    hw = OW / 2 + .2 + infl - .08 * t
    top = ZS + OH + .26 + infl - .05 * t
    ring = [V((-hw, y, ZS + .05 + (top - .25 - ZS - .05) * k2 / 4)) for k2 in range(4)]     # left side, bottom -> up
    ring += [V((hw * math.cos(math.pi * (1 - k2 / 10)), y, top - .25 + .25 * math.sin(math.pi * (1 - k2 / 10)))) for k2 in range(11)]
    ring += [V((hw, y, ZS + .05 + (top - .25 - ZS - .05) * k2 / 4)) for k2 in range(3, -1, -1)]
    if t > .5:                                   # front half of the bellows leans in to follow the fuselage curvature
        ring = [V((p.x, p.y + skin_dy(p.z) * (t - .5) / .5, p.z)) for p in ring]
    rings.append(ring)
A.loft(b, rings, GREY, closed=False)
A.strip(b, rings[0], [V((0, 1, 0))] * len(rings[0]), .08, DARK, closed=False, lift=.0)
b.tube_path([p + V((0, .03, 0)) for p in rings[-1]], .055, DARK, bend_radius=.15, segments=12)        # padded front bumper
# floor bumper + leveling arm at the front
b.box((0, -.2, ZS - .1), (OW + .2, .5, .2), GREY, bevel=.02)
b.cylinder((-OW / 2, -.05, ZS - .08), (OW / 2, -.05, ZS - .08), .07, RUB, segments=20)
b.box((.85, -.25, ZS - .45), (.06, .06, .5), STEEL)
b.cylinder((.79, -.25, ZS - .72), (.91, -.25, ZS - .72), .07, RUB, segments=16)
# cab roof equipment: floodlight towards the door, amber beacon, AC unit
b.box((-.8, -.55, ZC1 + .22), (.35, .2, .26), GREY, bevel=.02)
b.box((-.8, -.45, ZC1 + .22), (.3, .02, .2), "emissive_white")
b.cylinder((-.8, -.62, ZC1 + .09), (-.8, -.62, ZC1 + .14), .03, GREY, segments=10)
b.lathe([(0, 0), (.08, 0), (.08, .1), (.06, .16), (0, .18)], YEL, segments=20, base=(.9, -1.0, ZC1 + .09))
b.box((.3, -2.0, ZC1 + .3), (1.1, .7, .45), GREY, bevel=.04)
for k in range(6):
    b.box((-.15 + k * .18, -1.64, ZC1 + .3), (.08, .02, .32), DARK)

# ---------------------------------------------------------------------------------------------- service door, landing, stair
LX0, LX1 = CX1, CX1 + 1.1
LY0, LY1 = -2.75, -1.6
b.box((CX1 + .045, (LY0 + LY1) / 2, ZS + 1.0), (.02, .9, 2.0), CLAD)                         # service door leaf
b.box((CX1 + .06, (LY0 + LY1) / 2 + .32, ZS + 1.0), (.03, .03, .12), STEEL)                  # handle
b.box(((LX0 + LX1) / 2, (LY0 + LY1) / 2, ZS - .1), (LX1 - LX0, LY1 - LY0, .06), "steel_grating")
b.box(((LX0 + LX1) / 2, (LY0 + LY1) / 2, ZS - .17), (LX1 - LX0, LY1 - LY0, .08), GALV)
P.rail_posts(b, [V((LX0 + .05, LY1, ZS - .07)), V((LX1, LY1, ZS - .07)), V((LX1, LY0, ZS - .07))], mat=YEL, post_every=1.0)
for x in (LX1 - .05,):
    b.box((x, LY1 - .05, (ZS - .2) / 2), (.08, .08, ZS - .2), GALV)                          # landing post
top = P.stair(b, V((LX0 + .5, LY0 - (ZS - .07) - .02, 0)), ZS - .07, (0, 1, 0), width=.8, rails=(True, True))

# ---------------------------------------------------------------------------------------------- recentre + finish
door_local = V((0, 0, ZS))
off = K.recenter(b)
door_after = door_local + off
lo_x = min(v.co.x for v in b.bm.verts); hi_x = max(v.co.x for v in b.bm.verts)
lo_y = min(v.co.y for v in b.bm.verts); hi_y = max(v.co.y for v in b.bm.verts)
sx, sy = hi_x - lo_x, hi_y - lo_y
# world position of the pivot for yaw 180 (Blender (x, y) -> Unity world (DOOR.x - x_old, DOOR.z - y_old)); x_old = -off
pivot_world = (round(DOOR_W.x + off.x, 3), 0.044, round(DOOR_W.y + off.y, 3))
views = A.look_views([
    ("hero", (off.x + 9, off.y + 16, 9), (off.x - 6, off.y - 3, 3.5), 35),
    ("photo_cab", (off.x + 1.0, off.y + 7.5, 4.2), (off.x - .2, off.y - 1.5, 4.0), 35),
    ("side", (off.x - 7, off.y + 22, 3.5), (off.x - 7, off.y - 3, 3.5), 40),
    ("drive", (off.x + 1, off.y + 5, 1.4), (DC.x + off.x, DC.y + off.y, 1.2), 35),
    ("rear", (off.x - 18, off.y - 16, 7), (off.x - 6, off.y - 3, 4), 35),
    ("top", (off.x - 6, off.y - 2.5, 45), (off.x - 6, off.y - 3, 0), 50),
])
P.finish(ASSET, b, {"semantic": "boarding_bridge", "name": "Passenger boarding bridge (apron drive, 2 tunnels)", "scenario": "gitex-09",
                    "orientation": "cab faces +Y (the aircraft door); tunnels run to -X/-Y to the rotunda and fixed link",
                    "anchors": {"door_contact": [round(c, 3) for c in door_after],
                                "pivot_world_for_yaw180": list(pivot_world),
                                "door_world": [DOOR_W.x, 3.464, DOOR_W.y]},
                    "notes": "Rotunda on a column + fixed link (%.2f m) into the facade, tunnel A %.2f m, tunnel B %.2f m (1.0 m telescoped), "
                             "drive column with twin-wheel bogie, cab with canopy bellows, service stair." % ((FL1 - FL0).length, LA, LB)},
         box=(21.5, 9.5, 7.8), diag=(18.0, 26.0), tris=(15000, 150000), views=views)
