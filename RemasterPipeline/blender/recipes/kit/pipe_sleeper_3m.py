"""kit.pipe_sleeper_3m - precast concrete pipe sleeper 3.0 (X) x 0.4 (Y) x 0.35 m (top), chamfered, with cast-in
galvanized L50x50x5 edge angles along both top edges, four embedded steel bearing plates for pipe shoes and two
cast-in lifting sockets. Pivot: footprint centre on grade; the body is embedded 50 mm below grade."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kitlib as K
import parts as P
import rlib
from mathutils import Vector

ASSET = "kit.pipe_sleeper_3m"
rlib.reset()
b = rlib.Builder(ASSET)
GALV = "galvanized_steel"
L, W, H = 3.0, .4, .35

P.pedestal(b, 0, 0, L, W, H, chamfer=.02)
# cast-in edge angles (top long edges): horizontal leg proud by 0.5 mm, vertical leg flush with the side face
for s in (-1, 1):
    b.box((0, s * (W / 2 - .025), H - .002), (L - .07, .05, .005), GALV)
    b.box((0, s * (W / 2 - .002), H - .025), (L - .07, .005, .05), GALV)
    for x in (-1.2, -.4, .4, 1.2):          # weld-stud heads visible on the vertical leg
        b.cylinder((x, s * (W / 2 + .0005), H - .025), (x, s * (W / 2 + .003), H - .025), .009, GALV, segments=10)
# embedded bearing plates (proud 3 mm) with chamfered edges
for x in (-1.05, -.35, .35, 1.05):
    b.box((x, 0, H + .0015 - .006), (.3, .26, .015), "painted_steel_grey", bevel=.002)
# cast-in lifting sockets
for x in (-1.32, 1.32):
    b.cylinder((x, 0, H - .01), (x, 0, H + .0008), .025, GALV, segments=16)
    b.cylinder((x, 0, H - .004), (x, 0, H + .0012), .012, "black_plastic", segments=12)

P.finish(ASSET, b, {"semantic": "pipe_sleeper", "name": "Pipe sleeper 3 m", "scenario": "kit",
                    "orientation": "long axis X; pipes cross along Y over the bearing plates",
                    "notes": "Precast concrete sleeper with edge angles, bearing plates and lifting sockets."},
         box=(3.05, .45, .45), diag=(2.9, 3.2), tris=(150, 12000),
         colliders=[("body", (0, 0, (H - P.EMBED) / 2), (L, W, H + P.EMBED))],
         views=K.views((L, W, H), extra=[("close_end", Vector((1.95, -.75, .85)), Vector((1.25, 0, .3)), 35)]))
