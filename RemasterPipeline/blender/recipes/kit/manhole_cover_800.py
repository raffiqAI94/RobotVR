"""kit.manhole_cover_800 - 800 mm clear-opening ductile-iron manhole cover and frame set in a chamfered round
concrete collar, flush with grade (top z = 0.003-0.007): flanged frame with seat, solid cover with raised
anti-slip pads, perimeter rib, centre boss and two lifting keyholes. Pivot: centre on grade; the frame neck and
collar are below grade."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector, Euler

ASSET = "kit.manhole_cover_800"
rlib.reset()
b = rlib.Builder(ASSET)
IRON = "painted_steel_grey"
T = .003

# concrete collar (round, chamfered outer edge), annulus around the frame flange
b.lathe([(.476, T), (.62, T), (.64, T - .02), (.64, -.15), (.476, -.15)], "concrete", segments=64, caps=False)
# frame: top flange, inner wall, cover seat
b.lathe([(.477, -.06), (.477, T - .001), (.474, T + .001), (.408, T + .001), (.404, T - .002), (.404, -.035),
         (.39, -.035), (.39, -.12)], IRON, segments=64, caps=False)
# cover: solid disc, top at T + .001, 3 mm gap to the frame
b.lathe([(0, -.03), (.4, -.03), (.4, T - .001), (.398, T + .001), (0, T + .001)], IRON, segments=64, caps=False)
# perimeter rib + centre boss
b.torus((0, 0, T + .001), (0, 0, 1), .37, .005, IRON, segments=64, segments2=6)
b.lathe([(.1, T + .001), (.1, T + .004), (.096, T + .006), (0, T + .006)], IRON, segments=40, caps=False)
b.torus((0, 0, T + .006), (0, 0, 1), .07, .003, IRON, segments=40, segments2=4)
# raised anti-slip pads (diamond pattern) between centre boss and rib
p = .045
n = int(.37 / p) + 1
for i in range(-n, n + 1):
    for j in range(-n, n + 1):
        x, y = i * p + (j % 2) * p / 2, j * p * .866
        r = math.hypot(x, y)
        if .125 < r < .345 and not (abs(abs(x) - .28) < .05 and abs(y) < .03):
            b.box((x, y, T + .0025), (.022, .022, .004), IRON, rot=Euler((0, 0, math.pi / 4)))
# lifting keyholes (dark recesses)
for s in (-1, 1):
    b.box((s * .28, 0, T + .0012), (.05, .016, .0006), "black_plastic")
    b.cylinder((s * .305, 0, T + .001), (s * .305, 0, T + .0016), .014, "black_plastic", segments=12)

P.finish(ASSET, b, {"semantic": "manhole_cover", "name": "Manhole cover 800", "scenario": "kit",
                    "notes": "Flush with grade; frame neck and collar below grade (to -0.15)."},
         box=(1.3, 1.3, .17), diag=(1.75, 1.9), tris=(1000, 12000), ground_z=0.0,
         colliders=[("top", (0, 0, -.01), (1.28, 1.28, .024))],
         views=[("hero", Vector((1.4, -1.6, 1.4)), Vector((0, 0, 0)), 40),
                ("robot_front", Vector((-1.2, 2.2, 1.8)), Vector((0, 0, 0)), 35),
                ("robot_rear", Vector((1.2, -2.2, 1.8)), Vector((0, 0, 0)), 35),
                ("close", Vector((.55, -.5, .45)), Vector((.15, 0, 0)), 40)])
