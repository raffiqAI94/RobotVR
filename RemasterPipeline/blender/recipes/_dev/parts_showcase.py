"""Development check of the parts kit (not an asset). Output: <out>/parts_showcase/."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib
from mathutils import Vector

rlib.reset()
b = rlib.Builder("parts_showcase")
z = .9
# line along X: grade riser -> elbow -> gate valve -> check valve -> control valve -> blind
P.grade_sleeve(b, -3.0, 0, P.OD[6] / 2)
a0, a1 = P.gate_valve(b, (-1.9, 0, z), (1, 0, 0), 6)
P.route(b, [(-3.0, 0, -.2), (-3.0, 0, z), a0], 6)
c0, c1 = P.check_valve(b, (-.9, 0, z), (1, 0, 0), 6)
P.pipe(b, a1, c0, 6)
k0, k1 = P.control_valve(b, (.4, 0, z), (1, 0, 0), 6)
P.pipe(b, c1, k0, 6)
P.pipe(b, k1, (1.6, 0, z), 6)
P.blind_end(b, (1.6, 0, z), (1, 0, 0), 6)
P.gauge_on_pipe(b, (1.3, 0, z), P.OD[6] / 2, out=(0, 0, 1), face=(0, -1, 0))
P.gauge_on_pipe(b, (-2.6, 0, z), P.OD[6] / 2, out=(0, -1, 0), face=(0, -1, 0))
P.stanchion(b, -.3, 0, z, P.OD[6] / 2)
P.stanchion(b, 1.2, 0, z, P.OD[6] / 2)
# access
P.ladder(b, (3.0, 0, 0), 4.0, (1, 0, 0))
P.pedestal(b, 4.2, -1.5, .3, .3, .1)
P.stair(b, (2.4, -1.5, 0), 1.2, (1, 0, 0), width=.8)
P.rail_posts(b, [(3.6, -2.0, 1.2), (4.8, -2.0, 1.2), (4.8, -1.0, 1.2)])
b.grating(3.6, -2.0, 4.8, -1.0, 1.2, "steel_grating", pitch=.03)
P.reducer(b, (-1.0, 1.0, .5), (-.6, 1.0, .5), 8, 6, eccentric=(0, 0, 1))
P.u_bolt(b, (0, 1, .5), (1, 0, 0), .1, .38)
P.nameplate(b, (0, 1.5, .5), (0, -1, 0))
P.finish("parts_showcase", b, {"semantic": "dev"}, allow_floating=True,
         views=[("close", (-1.2, -1.5, 1.4), (-1.5, 0, .95), 40), ("close2", (2.0, -2.5, 2.2), (3.6, -.5, 1.5), 30), ("cv", (.9, -1.3, 1.6), (.4, 0, 1.2), 40), ("gauge", (1.1, -.5, 1.2), (1.3, 0, 1.05), 40)])
