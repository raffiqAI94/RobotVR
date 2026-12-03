"""gx.kit.mountain_backdrop - distant rocky ridge silhouette (GITEX gitex-05 horizon, also reusable), fictional.

Replaces "Gas turbine environment/GT02 distant foothills" (17 sandstone cones, 132 x 18 x 28 m at ~116 m) with a
140 m wide, 34 m deep ridge: a deterministic heightfield with a jagged crest line (several octaves of seeded noise),
secondary peaks, spurs and gullies running down the front face, and a toe that meets the ground. Reference
05_gas_turbine_power_plant.png (bare desert mountains behind the plant, Hajar-type). <= 25k triangles, sandstone.
Front +Y faces the camera (place with yaw 180). Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector

ASSET = "gx.kit.mountain_backdrop"
rlib.reset()
b = rlib.Builder(ASSET)
rng = rlib.rng(ASSET)
W, Dp = 140.0, 34.0
NX, NY = 150, 30
# 1D noise tables (deterministic)
oct_ = [(rng.uniform(0, 6.28), rng.uniform(0, 6.28)) for _ in range(6)]


def crest(x):
    t = x / W
    h = 17 + 9 * math.sin(t * 6.28 * .9 + oct_[0][0])
    h += 6 * math.sin(t * 6.28 * 2.3 + oct_[1][0]) + 3.5 * math.sin(t * 6.28 * 5.1 + oct_[2][0])
    h += 1.8 * math.sin(t * 6.28 * 11.7 + oct_[3][0]) + .9 * math.sin(t * 6.28 * 23.0 + oct_[4][0])
    edge = min(1.0, min(x + W / 2, W / 2 - x) / 18.0)               # taper at both ends
    return max(3.0, h) * (.35 + .65 * edge)


def height(x, y):
    """y from -Dp/2 (front, camera side ... flipped later) to +Dp/2 (back)."""
    u = (y + Dp / 2) / Dp                                             # 0 front .. 1 back
    ridge_u = .62 + .08 * math.sin(x * .05 + oct_[5][0])
    if u <= ridge_u:
        f = (u / ridge_u) ** 1.35
    else:
        f = max(0.0, 1 - (u - ridge_u) / (1 - ridge_u)) ** .8
    spur = abs(math.sin(x * .21 + 1.7 * math.sin(x * .05))) ** .6
    gully = 1 - .22 * (1 - spur) * min(1.0, u * 2.2)
    rough = 1 + .05 * math.sin(x * 1.3 + y * .9) + .03 * math.sin(x * 2.7 - y * 1.9)
    return max(0.0, crest(x) * f * gully * rough)


bm = b.bm
verts = []
for j in range(NY + 1):
    y = -Dp / 2 + Dp * j / NY
    row = []
    for i in range(NX + 1):
        x = -W / 2 + W * i / NX
        z = height(x, y) - (P.EMBED if j in (0, NY) or i in (0, NX) else 0.0)
        row.append(bm.verts.new((x, -y, z)))                     # flip so the steep face (front) is +Y
    verts.append(row)
faces = []
for j in range(NY):
    for i in range(NX):
        a, c = verts[j][i], verts[j][i + 1]
        d, e = verts[j + 1][i + 1], verts[j + 1][i]
        faces.append(bm.faces.new((a, e, d, c)))
b._finish(faces, "sandstone")
PIVOT = G.recentre(b)
P.finish(ASSET, b, {"semantic": "backdrop_mountains", "scenario": "gitex-05", "name": "Distant rocky ridge (fictional)",
                    "notes": "Heightfield ridge, open mesh (only the camera side and crest are meant to be seen); place with yaw 180."},
         box=(141, 35, 36), diag=(130, 160), tris=(5000, 25000),
         views=[("camera_far", Vector((-20, 120, 1)), Vector((0, 0, 14)), 40), ("hero", Vector((60, 110, 50)), Vector((0, 0, 10)), 35)])
