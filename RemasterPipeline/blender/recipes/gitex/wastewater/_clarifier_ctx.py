"""Existing gitex-12 clarifier geometry (Assets/TatweerXR/Gitex/Editor/CoastalWaterworks.cs, read-only) rebuilt as ghost
context for preview checks. Never exported.

Frames: tank(b) in the clarifier frame (origin = clarifier centre (10.035, 0, 16.7) Unity, Blender X = Unity X,
Blender Y = Unity Z, Z up). bridge(b) in the bridge frame (origin = "Peripheral-drive scraper bridge" transform,
Blender X = bridge local X (arm), Blender Y = bridge local Z, Z = bridge local Y; deck centre at z 0 = world 0.825).
"""
import math
from mathutils import Vector, Matrix, Euler

V = Vector
R, RIM, TRACK_Y, WATER, DECK = 8.382, .567, .587, .06, .825
BRIDGE_REST = math.radians(-71.234)          # Blender angle of the bridge arm at t = 0
STAFF_A = math.atan2(10.84 - 16.7, 8.90 - 10.035)


def guard_radius(a):
    d = ((math.degrees(a) - 165.68 + 180) % 360 - 180) / 15
    return 9.037 - .143 * math.exp(-d * d)


def P(a, r, z=0.0):
    return V((math.cos(a) * r, math.sin(a) * r, z))


def tank(b, rails=True):
    """Wall, coping, track rail, inner ring, water, apron, handrail ring, centre stack, staff and tag."""
    ring = lambda r0, r1, z0, z1, mat, seg=100: b.lathe([(r0, z0), (r1, z0), (r1, z1), (r0, z1), (r0, z0)], mat, segments=seg, caps=False)
    ring(R - .17, R + .16, -.10, RIM, "ctx_concrete")
    ring(R - .04, R + .04, RIM + .004, RIM + .036, "ctx_steel")
    ring(R - .19 - .016, R - .19 + .016, .2175, .2425, "ctx_steel")
    b.cylinder((0, 0, WATER - .025), (0, 0, WATER), R - .18, "ctx_water", segments=100)
    ring(R + .15, R + 2.4, -.012, -.005, "ctx_concrete")
    if rails:
        for i in range(25):
            a = i * 2 * math.pi / 25
            g = guard_radius(a)
            b.cylinder(P(a, g, .025), P(a, g, 1.027), .022, "ctx_yellow", segments=8)
        for h in (.55, 1.015):
            pts = [P(i * 2 * math.pi / 100, guard_radius(i * 2 * math.pi / 100), h) for i in range(101)]
            b.tube_path(pts, .019, "ctx_yellow", bend_radius=.01, segments=6, caps=False, bend_steps=1)
    b.cylinder((0, 0, WATER - .04), (0, 0, .20), .90, "ctx_concrete", segments=48)
    b.cylinder((0, 0, .20), (0, 0, .23), .64, "ctx_steel", segments=36)
    b.cylinder((0, 0, .23), (0, 0, .34), .47, "ctx_dark", segments=36)
    b.cylinder((0, 0, .34), (0, 0, .389), .54, "ctx_steel", segments=36)
    b.cylinder((0, 0, .389), (0, 0, DECK), .22, "ctx_steel", segments=28)
    rad = V((math.cos(STAFF_A), math.sin(STAFF_A), 0))
    s = rad * (R - .11) + V((0, 0, .20))
    b.box(s, (.12, .05, 1.09), "ctx_ivory")
    b.box(rad * 9.01 + V((0, 0, .88)), (.62, .028, .16), "ctx_dark")


def bridge(b):
    """The rotating bridge in its own frame (Unity local (x, y, z) -> Blender (x, z, y))."""
    def U(x, y, z):
        return V((x, z, y))

    def beam(a, c, w, h, mat):
        a, c = V(a), V(c)
        d = c - a
        q = d.normalized().to_track_quat("Z", "Y")
        b.box((a + c) / 2, (w, h, d.length), mat, rot=q)
    b.box(U(R * .5, 0, 0), (R + .14, .78, .1), "ctx_steel")
    for sgn in (-1, 1):
        z = sgn * .38
        for i in range(11):
            x = i * R / 10
            b.cylinder(U(x, .04, z), U(x, .89, z), .018, "ctx_steel", segments=8)
            if i < 10:
                beam(U(x, -.39, z), U(x + R / 10, -.05, z), .035, .033, "ctx_steel")
        for h in (-.39, .46, .89):
            b.cylinder(U(0, h, z), U(R, h, z), .024, "ctx_steel", segments=10)
    b.box(U(.16, .44, -.24), (.67, .53, .75), "ctx_steel")
    b.box(U(.16, .83, -.24), (.71, .58, .045), "ctx_ivory")
    beam(U(3.2, -.10, 0), U(3.9, -1.01, 0), .05, .065, "ctx_dark")
    beam(U(1.6, -1.015, 0), U(6.7, -1.015, .33), .10, .16, "ctx_blue")
    b.box(U(R, -.14, 0), (.48, .55, .35), "ctx_steel")
    w = U(R, TRACK_Y + .016 + .24 - DECK, 0)
    b.cylinder(w - V((.10, 0, 0)), w + V((.10, 0, 0)), .24, "ctx_dark", segments=24)
    b.box(w + V((.104, 0, .07)), (.014, .025, .14), "ctx_yellow")


def bridge_in_tank(b, angle=BRIDGE_REST):
    """Bridge placed in the clarifier frame at a given arm angle (Blender radians)."""
    with b.frame(Matrix.Translation((0, 0, DECK)) @ Matrix.Rotation(angle, 4, "Z")):
        bridge(b)


def tank_in_bridge(b, rails=True):
    """Clarifier (fixed works) seen from the bridge frame at angle 0."""
    with b.frame(Matrix.Translation((0, 0, -DECK))):
        tank(b, rails)
