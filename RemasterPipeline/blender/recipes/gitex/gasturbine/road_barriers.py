"""gx.gasturbine.road_barriers - 6 m run of yellow hoop barriers and bollards along the GT02 road (gitex-05, fictional).

Reference 05_gas_turbine_power_plant.png: groups of yellow U-shaped hoop barriers (76 mm tube, middle rail, black
reflective bands) with tall yellow/black bollards between the road kerb and the buildings. Module: 3 hoop barriers
(1.2 m wide, 1.0 m high) at 1.6 m centres and 2 bollards (DN150, 1.2 m) at the ends, each on bolted base plates on a
thin concrete pad strip. Length along X (6.0 m), front +Y = the road side. Pivot: footprint centre on the ground.
Placed (several instances) 0.9 m inside the left kerb of "GT02 road" (road frame origin (2.8, 0, 4.8), yaw 31, kerb at
local x -4.25) outside the robot's start-to-landing corridor."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector

ASSET = "gx.gasturbine.road_barriers"
rlib.reset()
b = rlib.Builder(ASSET)
b.box((0, 0, (.06 - P.EMBED) / 2), (6.3, .6, .06 + P.EMBED), G.CONC, bevel=.01)
for x in (-1.6, 0.0, 1.6):
    G.hoop_barrier(b, x, 0, .06, w=1.2, h=1.0, r=.0381, along=(1, 0, 0))
for x in (-2.95, 2.95):
    P.bollard(b, x, 0, .06, 1.2, r=G.OD[6] / 2, mount="plate", bands=((.82, .1), (1.0, .1)))
PIVOT = G.recentre(b)
P.finish(ASSET, b, {"semantic": "traffic_barrier_run", "scenario": "gitex-05", "name": "Hoop barrier run 6 m (fictional)",
                    "notes": "Modular; place several along the GT02 road kerb (see docs/gitex/photoreal/placements/gitex-05.process.json)."},
         box=(6.4, .8, 1.35), diag=(5, 8), tris=(2000, 25000),
         views=[("hero", Vector((4, 5, 2.2)), Vector((0, 0, .6)), 35), ("robot_front", Vector((-2, 4, 1.0)), Vector((0, 0, .6)), 35)])
