"""Distant refinery process-unit silhouettes for the gitex-02 horizon (gx.refinery.backdrop_units_a/_b/_c).
Seen from 90-170 m: real proportions and silhouettes (columns with platform rings, open structures, fin-fan banks,
spheres, tanks, fired heater and stack, flare), low segment counts, no micro detail. Each unit <= 25k triangles.
Front (+Y) faces the reference camera (place with yaw 180). Pivot: footprint centre on the ground.
Dimensions: typical refinery equipment (crude column 4.4 m x 44 m, LPG spheres 14 m, floating-roof tank 30 x 14 m,
fired heater 16 x 8 x 12 m with a 45 m stack, guyed flare 65 m)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector, Euler

V = Vector
ST, AL, WH, YE, RE, CO, GA = G.GREY, G.CLAD, G.PIPE, G.YEL, G.RED, G.CONC, G.GALV


def pad(b, x0, y0, x1, y1, h=.2):
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, (h - P.EMBED) / 2), (x1 - x0, y1 - y0, h + P.EMBED), CO)


def column(b, x, y, r, h, plats, seg=24, mat=AL, ladder_a=-math.pi / 2, davit=True):
    """Vertical tower on a skirt: shell, 2:1 head, platform rings (grating + yellow rail), ladder strip, davit."""
    b.cylinder((x, y, -P.EMBED), (x, y, .6), r + .8, CO, segments=seg)
    b.cylinder((x, y, .6), (x, y, 3.0), r, ST, segments=seg, caps=False)
    b.cylinder((x, y, 3.0), (x, y, h - r * .5), r, mat, segments=seg, caps=False)
    b.lathe([(r, 0), (r * .85, r * .3), (r * .45, r * .48), (0, r * .5)], mat, segments=seg, base=(x, y, h - r * .5))
    for z in plats:
        b.lathe([(r + .05, -.15), (r + 1.1, -.15), (r + 1.1, 0), (r + .05, 0), (r + .05, -.15)], G.GRATE, segments=seg, base=(x, y, z))
        b.torus((x, y, z + 1.1), (0, 0, 1), r + 1.05, .05, YE, segments=seg, segments2=4)
        b.torus((x, y, z + .55), (0, 0, 1), r + 1.05, .04, YE, segments=seg, segments2=4)
    for z in [3.0 + 2.5 * k for k in range(int((h - 4) / 2.5))]:
        b.cylinder((x, y, z), (x, y, z + .06), r + .03, GA, segments=seg, caps=False)
    dv = V((math.cos(ladder_a), math.sin(ladder_a), 0))
    q = V((x, y, 0)) + dv * (r + .35)
    b.box(q + V((0, 0, (h - .6) / 2 + .3)), (.5 if abs(dv.y) > .5 else .12, .12 if abs(dv.y) > .5 else .5, h - .6), YE)
    if davit:
        q = V((x, y, h - r * .5)) - dv * r * .6
        b.cylinder(q, q + V((0, 0, 3.2)), .12, YE, segments=8)
        b.cylinder(q + V((0, 0, 3.1)), q + V((0, 0, 3.1)) + dv.cross(V((0, 0, 1))) * 2.2, .1, YE, segments=8)


def structure(b, x0, y0, x1, y1, levels, nx, ny, decks=None, braced=True):
    """Open steel structure: columns on a grid, beams at each level, grating decks, yellow edge rails."""
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    top = levels[-1]
    for x in xs:
        for y in ys:
            b.box((x, y, .3), (.9, .9, .6 + P.EMBED * 2), CO)
            b.box((x, y, top / 2 + .3), (.35, .35, top - .6), ST)
    for z in levels:
        for y in ys:
            b.box(((x0 + x1) / 2, y, z - .2), (x1 - x0 + .35, .25, .4), ST)
        for x in xs:
            b.box((x, (y0 + y1) / 2, z - .2), (.25, y1 - y0 + .35, .4), ST)
    for z in (decks if decks is not None else levels):
        b.box(((x0 + x1) / 2, (y0 + y1) / 2, z + .02), (x1 - x0, y1 - y0, .04), G.GRATE)
        for (a, c) in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))):
            mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            lx, ly = abs(c[0] - a[0]) + .06, abs(c[1] - a[1]) + .06
            b.box((mx, my, z + 1.1), (max(lx, .06), max(ly, .06), .06), YE)
            b.box((mx, my, z + .55), (max(lx, .05), max(ly, .05), .05), YE)
    if braced:
        zl = [0.6] + list(levels)
        for i in range(len(zl) - 1):
            for y in (y0, y1):
                G.member(b, (xs[0], y, zl[i]), (xs[1], y, zl[i + 1] - .4), .15, ST)
                G.member(b, (xs[-1], y, zl[i]), (xs[-2], y, zl[i + 1] - .4), .15, ST)


def finfan(b, x0, y0, x1, y1, z, fans_x=3, fans_y=2):
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, z + .6), (x1 - x0, y1 - y0, 1.2), GA)
    b.box(((x0 + x1) / 2, (y0 + y1) / 2, z + 1.4), (x1 - x0 + .2, y1 - y0 + .2, .4), ST)
    for i in range(fans_x):
        for j in range(fans_y):
            cx = x0 + (x1 - x0) * (i + .5) / fans_x
            cy = y0 + (y1 - y0) * (j + .5) / fans_y
            b.cylinder((cx, cy, z + 1.6), (cx, cy, z + 2.4), min((x1 - x0) / fans_x, (y1 - y0) / fans_y) * .42, GA, segments=20, caps=False)
            b.cylinder((cx, cy, z + 1.6), (cx, cy, z + 1.65), min((x1 - x0) / fans_x, (y1 - y0) / fans_y) * .4, G.CHAR, segments=20)


def hdrum(b, x0, x1, y, z, r, mat=WH, seg=20, base=0.0):
    b.cylinder((x0, y, z), (x1, y, z), r, mat, segments=seg, caps=False)
    for xe, s in ((x0, -1), (x1, 1)):
        b.lathe([(r, 0), (r * .8, r * .3), (0, r * .5)], mat, segments=seg, base=(xe, y, z), axis=(s, 0, 0))
    for x in (x0 + (x1 - x0) * .2, x1 - (x1 - x0) * .2):
        b.box((x, y, (base + z - r * .7) / 2), (.4, r * 1.4, max(.2, z - r * .7 - base)), CO if base < .5 else ST)


def pipe_run(b, pts, r, mat=WH):
    b.tube_path([V(p) for p in pts], r, mat, bend_radius=max(.5, r * 3), segments=10, bend_steps=4)


def rack(b, x0, x1, y, w=6.0, tiers=(5.0, 6.8), pipes=6):
    n = max(2, int((x1 - x0) / 6))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        for s in (-1, 1):
            b.box((x, y + s * w / 2, (tiers[-1] + .2) / 2), (.3, .3, tiers[-1] + .2 + P.EMBED), ST)
        for z in tiers:
            b.box((x, y, z - .15), (.3, w + .3, .3), ST)
    for t, z in enumerate(tiers):
        for k in range(pipes):
            r = .12 + .08 * ((k + t) % 3)
            yy = y - w / 2 + .5 + (w - 1.0) * k / (pipes - 1)
            b.cylinder((x0, yy, z + r * .93), (x1, yy, z + r * .93), r, AL if (k + t) % 3 == 0 else WH, segments=10)


def sphere(b, x, y, R, legs=10):
    zc = R + 2.5
    prof = [(R * math.sin(math.pi * i / 14), -R * math.cos(math.pi * i / 14)) for i in range(15)]
    prof[0] = (0, -R); prof[-1] = (0, R)
    b.lathe(prof, WH, segments=32, base=(x, y, zc))
    b.torus((x, y, zc), (0, 0, 1), R + .05, .12, ST, segments=32, segments2=4)
    for i in range(legs):
        a = 2 * math.pi * i / legs
        lx, ly = x + math.cos(a) * R * .99, y + math.sin(a) * R * .99
        b.box((lx, ly, .3), (1.0, 1.0, .6 + P.EMBED * 2), CO)
        b.cylinder((lx, ly, .6), (lx, ly, zc), .4, WH, segments=10)
    b.lathe([(0, 0), (2.5, 0), (2.5, .15), (0, .15)], G.GRATE, segments=20, base=(x, y, zc + R - .1))
    b.torus((x, y, zc + R + 1.0), (0, 0, 1), 2.45, .05, YE, segments=20, segments2=4)
    for i in range(6):
        a = 2 * math.pi * i / 6
        b.cylinder((x + 2.45 * math.cos(a), y + 2.45 * math.sin(a), zc + R + .02), (x + 2.45 * math.cos(a), y + 2.45 * math.sin(a), zc + R + 1.02), .04, YE, segments=6)
    # caged ladder strip to the equator walkway
    G.member(b, (x + R + .6, y, 0), (x + R + .6, y, zc + 1.0), (.5, .15), YE)


def tank(b, x, y, R, H):
    b.cylinder((x, y, -P.EMBED), (x, y, .4), R + .6, CO, segments=48)
    b.cylinder((x, y, .4), (x, y, H), R, WH, segments=48, caps=False)
    b.cylinder((x, y, H - 1.5), (x, y, H - 1.2), R + .01, WH, segments=48)       # floating roof deck
    b.lathe([(R, 0), (R + 1.0, 0), (R + 1.0, .3), (R, .3), (R, 0)], GA, segments=48, base=(x, y, H - 1.2))    # wind girder
    b.torus((x, y, H + 1.1), (0, 0, 1), R - .05, .05, YE, segments=48, segments2=4)
    for i in range(16):
        a = 2 * math.pi * i / 16
        b.cylinder((x + (R - .05) * math.cos(a), y + (R - .05) * math.sin(a), H - .02), (x + (R - .05) * math.cos(a), y + (R - .05) * math.sin(a), H + 1.12), .04, YE, segments=6)
    pts = []
    for k in range(25):                                                       # spiral stair along the shell
        a = -math.pi / 2 + .9 * k / 24 * math.pi
        z = .4 + (H - .4) * k / 24
        pts.append((x + math.cos(a) * (R + .6), y + math.sin(a) * (R + .6), z))
    b.tube_path([V(p) for p in pts], .25, YE, bend_radius=.5, segments=6, bend_steps=2)
    b.tube_path([V(p) + V((0, 0, 1.0)) for p in pts], .04, YE, bend_radius=.5, segments=6, bend_steps=2)


def stack_tall(b, x, y, r, h, bands=True):
    b.cylinder((x, y, -P.EMBED), (x, y, .8), r + 1.0, CO, segments=24)
    b.cylinder((x, y, .8), (x, y, h), r, GA if not bands else ST, segments=24, caps=False)
    if bands:
        for k, m in enumerate((RE, WH, RE)):
            z0 = h - 2.4 * (3 - k)
            b.cylinder((x, y, z0), (x, y, z0 + 2.4), r + .02, m, segments=24, caps=False)
    for z in (h * .55, h - 8.5):
        b.lathe([(r + .05, -.15), (r + 1.0, -.15), (r + 1.0, 0), (r + .05, 0), (r + .05, -.15)], G.GRATE, segments=24, base=(x, y, z))
        b.torus((x, y, z + 1.1), (0, 0, 1), r + .95, .05, YE, segments=24, segments2=4)


def flare(b, x, y, h, r=.7, guy_r=20.0):
    b.cylinder((x, y, -P.EMBED), (x, y, .8), 2.0, CO, segments=16)
    b.cylinder((x, y, .8), (x, y, h - 3.5), r, ST, segments=16, r2=r * .8)
    for k, m in enumerate((RE, WH, RE, WH)):
        z0 = h - 3.5 - 3.0 * (4 - k)
        b.cylinder((x, y, z0), (x, y, z0 + 3.0), r * .86, m, segments=16, caps=False)
    b.lathe([(r * .8, 0), (r * 1.25, .6), (r * 1.25, 2.4), (r * 1.1, 3.4), (r * .9, 3.5), (r * .9, 3.0)], GA, segments=16, base=(x, y, h - 3.5))
    b.lathe([(r * .8 + .05, -.15), (r + 1.0, -.15), (r + 1.0, 0), (r * .8 + .05, 0), (r * .8 + .05, -.15)], G.GRATE, segments=16, base=(x, y, h - 5))
    b.torus((x, y, h - 3.9), (0, 0, 1), r + .95, .05, YE, segments=16, segments2=4)
    b.box((x + r + .2, y, (h - 5) / 2), (.12, .5, h - 5), YE)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 6
        ax, ay = x + math.cos(a) * guy_r, y + math.sin(a) * guy_r
        b.box((ax, ay, .3), (1.2, 1.2, .6 + P.EMBED * 2), CO)
        for zf in (h * .35, h * .7):
            b.cylinder((ax, ay, .6), (x, y, zf), .03, GA, segments=4, caps=False)


def heater(b, x, y):
    """Box-type fired heater: radiant box on legs with buckstays, convection section, breeching, banded stack."""
    L, W, H = 16.0, 8.0, 12.0
    for i in range(5):
        for s in (-1, 1):
            px = x - L / 2 + L * i / 4
            b.box((px, y + s * W / 2, 1.2), (.5, .5, 2.4 + P.EMBED * 2), ST)
    b.box((x, y, 2.4 + H / 2), (L, W, H), ST)
    for i in range(9):
        px = x - L / 2 + L * i / 8
        for s in (-1, 1):
            b.box((px, y + s * (W / 2 + .12), 2.4 + H / 2), (.3, .25, H), G.CHAR)
    b.box((x, y, 2.4 + H + 3.0), (L * .7, W * .7, 6.0), ST)
    b.box((x, y, 2.4 + H + 6.6), (3.0, 3.0, 1.2), ST)
    stack_tall(b, x, y, 1.3, 45.0, bands=True)
    b.box((x, y + W / 2 + 1.5, 2.4 + 2.0), (L, .2, .1), YE)
    b.box((x, y + W / 2 + .8, 2.4 - .02), (L, 1.6, .04), G.GRATE)
    b.box((x, y + W / 2 + 1.55, 2.4 + 1.1), (L, .06, .06), YE)
