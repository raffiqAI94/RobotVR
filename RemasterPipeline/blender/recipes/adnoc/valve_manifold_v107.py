"""adnoc.valve_manifold_v107 - "Valve manifold V-107" (fictional).

A flanged DN200 distribution header with a control-valve inlet station and four branch outlets.

Layout (Blender axes; +Y is the front / branch side):
  * inlet: DN200 riser from grade at the -X end (grade sleeve), long-radius elbow, block gate valve, spool,
    concentric reducer, DN150 globe control valve with spring-diaphragm actuator and positioner, reducer,
    spool, flange joint into the header. Pressure gauges either side of the control valve.
  * header: DN200 along X at 0.9 m on H-post pipe supports standing on concrete sleepers; blind flange at the
    +X end; DN50 low-point drain valve with blind and DN25 high-point vent valve with blind.
  * branches (towards +Y): three DN150 outlets, each tee -> gate valve (rising stem, handwheel) -> spool with
    pressure gauge -> elbow down into grade; one DN100 spare outlet with gate valve and blind flange.
  * access: a grated access step (0.45 m) along the back (-Y) of the inlet station with a 2-riser stair and a
    handrail with knee rail and toe board on its back edge, for the inlet valve and the positioner.
Pivot: footprint centre on the ground (recentred after building).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import parts as P
import rlib, bmesh
from mathutils import Vector, Euler

ASSET = "adnoc.valve_manifold_v107"
rlib.reset()
b = rlib.Builder(ASSET)

PIPE = "painted_steel"
VALVE = "painted_steel_grey"
GALV = "galvanized_steel"

ZH = .9            # header / inlet centreline
YH = -.35          # header line
r8, r6, r4 = P.OD[8] / 2, P.OD[6] / 2, P.OD[4] / 2


def sleeper(x, y0, y1, h=.35, w=.4):
    """Concrete pipe sleeper along Y with chamfered edges and embedded bearing plates."""
    P.pedestal(b, x, (y0 + y1) / 2, w, y1 - y0, h, chamfer=.025)
    for k in (-1, 1):            # embedded edge angles along the top edges
        b.box((x + k * (w / 2 - .02), (y0 + y1) / 2, h - .002), (.04, y1 - y0 - .1, .006), GALV)


# ---------------------------------------------------------------------------------------------- inlet station
XI = -3.0
P.grade_sleeve(b, XI, YH, r8)
g0, g1 = P.gate_valve(b, (-2.25, YH, ZH), (1, 0, 0), 8, body_mat=VALVE, pipe_mat=PIPE)
P.route(b, [(XI, YH, -P.EMBED), (XI, YH, ZH), g0], 8, PIPE)
XR0 = -1.62                                   # reducer DN200 -> DN150
P.pipe(b, g1, (XR0, YH, ZH), 8, PIPE)
P.reducer(b, (XR0, YH, ZH), (XR0 + .18, YH, ZH), 8, 6)
CV = XR0 + .18 + .3175
k0, k1 = P.control_valve(b, (CV, YH, ZH), (1, 0, 0), 6, body_mat=VALVE, act_mat="painted_steel_blue", pipe_mat=PIPE, side=(0, -1, 0))
P.reducer(b, k1, k1 + Vector((.18, 0, 0)), 6, 8)
XJ = -.25                                     # header inlet flange joint
j0, j1 = P.joint(b, (XJ, YH, ZH), (1, 0, 0), 8, PIPE)
P.pipe(b, k1 + Vector((.18, 0, 0)), j0, 8, PIPE)
P.gauge_on_pipe(b, (-1.83, YH, ZH), r8, out=(0, 0, 1), face=(0, 1, 0))
P.gauge_on_pipe(b, (-.57, YH, ZH), r8, out=(0, 0, 1), face=(0, 1, 0))

# ---------------------------------------------------------------------------------------------- header
XE = 2.72                                     # header end: blind flange joint
P.pipe(b, j1, (XE - P.flange_length(8), YH, ZH), 8, PIPE)
P.blind_end(b, (XE - P.flange_length(8), YH, ZH), (1, 0, 0), 8)
BR = [(.1, 6), (.85, 6), (1.6, 6), (2.3, 4)]
for xb, nps in BR:
    rb = P.OD[nps] / 2
    # forged branch outlet (sweepolet-like): flared saddle into the header side
    b.cylinder((xb, YH + r8 * .5, ZH), (xb, YH + r8 + .03, ZH), rb * 1.28, PIPE, segments=P.seg_for(rb), r2=rb * 1.02)
    P.weld(b, (xb, YH + r8 + .03, ZH), (0, 1, 0), rb * 1.02, PIPE)
    y0 = YH + r8 + .14
    b.cylinder((xb, YH + r8 + .02, ZH), (xb, y0, ZH), rb, PIPE, segments=P.seg_for(rb))
    L = P.GATE[nps][0] / 2 + P.GASKET + P.FL[nps][6]
    v0, v1 = P.gate_valve(b, (xb, y0 + L, ZH), (0, 1, 0), nps, body_mat=VALVE, pipe_mat=PIPE)
    if nps == 4:                              # spare outlet: blinded
        P.blind_end(b, v1, (0, 1, 0), nps)
        continue
    YD = 1.1
    P.route(b, [v1, (xb, YD, ZH), (xb, YD, -P.EMBED)], nps, PIPE)
    P.grade_sleeve(b, xb, YD, rb)
    P.gauge_on_pipe(b, (xb, v1.y + .14, ZH), rb, out=(0, 0, 1), face=(1, 0, 0))
# low-point drain (DN50 gate valve, blinded) and high-point vent (DN25 gate valve, blinded)
XDR = 2.5
b.cylinder((XDR, YH, ZH - r8 * .6), (XDR, YH, ZH - r8 - .06), P.OD[2] / 2, PIPE, segments=16)
L2 = P.GATE[2][0] / 2 + P.GASKET + P.FL[2][6]
d0, d1 = P.gate_valve(b, (XDR, YH, ZH - r8 - .06 - L2), (0, 0, -1), 2, stem=(0, -1, 0), body_mat=VALVE, pipe_mat=PIPE)
P.blind_end(b, d1, (0, 0, -1), 2)
XV = 2.5
b.cylinder((XV, YH, ZH + r8 * .6), (XV, YH, ZH + r8 + .05), P.OD[1] / 2, PIPE, segments=12)
L1 = P.GATE[1][0] / 2 + P.GASKET + P.FL[1][6]
e0, e1 = P.gate_valve(b, (XV, YH, ZH + r8 + .05 + L1), (0, 0, 1), 1, stem=(0, -1, 0), body_mat=VALVE, pipe_mat=PIPE)
P.blind_end(b, e1, (0, 0, 1), 1)
P.gauge_on_pipe(b, (1.15, YH, ZH), r8, out=(0, 0, 1), face=(0, 1, 0))

# ---------------------------------------------------------------------------------------------- supports
SY0, SY1 = YH - .4, YH + .4
for xs in (-2.6, -.42, .475, 1.95):
    sleeper(xs, SY0, SY1)
    P.stanchion(b, xs, YH, ZH, r8, along=(1, 0, 0), base_z=.35)

# ---------------------------------------------------------------------------------------------- access step
PX0, PX1, PY0, PY1, PZ = -2.55, -.95, -1.65, -.9, .45
for x in (PX0 + .05, PX1 - .05):
    for y in (PY0 + .05, PY1 - .05):
        P.pedestal(b, x, y, .25, .25, .08)
        b.box((x, y, .08 + .006), (.16, .16, .012), GALV)
        for dx, dy in ((-.05, -.05), (.05, .05)):
            P.anchor_bolt(b, (x + dx, y + dy, .092), .012)
        b.box((x, y, (.092 + PZ - .1) / 2), (.08, .08, PZ - .1 - .092), GALV, bevel=.004)
for y in (PY0 + .025, PY1 - .025):            # frame: channels along X
    b.channel((PX0, y, PZ - .05) if y > (PY0 + PY1) / 2 else (PX1, y, PZ - .05),
              (PX1, y, PZ - .05) if y > (PY0 + PY1) / 2 else (PX0, y, PZ - .05), .1, .05, .006, GALV)
for x in (PX0 + .025, (PX0 + PX1) / 2, PX1 - .025):
    b.box((x, (PY0 + PY1) / 2, PZ - .05), (.05, PY1 - PY0 - .1, .1), GALV)
b.grating(PX0, PY0, PX1, PY1, PZ, "steel_grating", pitch=.03)
P.rail_posts(b, [(PX0 + .03, PY0 + .03, PZ), (PX1 - .03, PY0 + .03, PZ)], height=1.1)
P.stair(b, (PX1 + .45 + .03, (PY0 + PY1) / 2, 0), PZ, (-1, 0, 0), width=PY1 - PY0 - .1, rails=(False, False))

# ---------------------------------------------------------------------------------------------- finish
xs = [v.co.x for v in b.bm.verts]; ys = [v.co.y for v in b.bm.verts]
o = Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0))
bmesh.ops.translate(b.bm, verts=b.bm.verts, vec=o)
P.finish(ASSET, b, {
    "semantic": "valve_manifold", "name": "Valve manifold V-107", "scenario": "adnoc",
    "orientation": "header along X at y=-0.35 (pre-centring); branches and their grade risers to +Y (front); inlet station and access step at -X / -Y",
    "pivot_offset_applied_m": [round(o.x, 4), round(o.y, 4), 0],
    "notes": "DN200 header on H-post supports on concrete sleepers, control valve inlet station, 3 DN150 branches with gate valves to grade, DN100 spare branch blinded, drain/vent valves, gauges, grated access step with handrail."},
    box=(6.2, 3.6, 3.4), diag=(5.0, 8.9), tris=(40000, 120000),
    colliders=[("header", (o.x - .15, o.y + YH, .6), (5.8, .7, 1.2)), ("branches", (o.x + 1.0, o.y + .4, .55), (2.9, 1.5, 1.1)),
               ("cv", (o.x + CV, o.y + YH, 1.4), (.7, .7, 1.0)), ("step", (o.x + (PX0 + PX1) / 2, o.y + (PY0 + PY1) / 2, .25), (PX1 - PX0, PY1 - PY0, .5))],
    views=[("close_cv", Vector((o.x + CV - 1.6, o.y - 2.4, 1.8)), Vector((o.x + CV, o.y + YH, 1.2)), 35),
           ("close_branches", Vector((o.x + 2.6, o.y + 3.2, 1.8)), Vector((o.x + 1.1, o.y + .3, .8)), 35),
           ("close_drain", Vector((o.x + 3.6, o.y - 1.6, 1.2)), Vector((o.x + 2.5, o.y + YH, .8)), 35),
           ("hero", Vector((o.x + 4.0, o.y - 6.5, 4.2)), Vector((o.x, o.y, .7)), 35),
           ("robot_front", Vector((o.x - 3.0, o.y + 5.0, 1.8)), Vector((o.x, o.y, .8)), 35),
           ("robot_rear", Vector((o.x + 3.0, o.y - 5.0, 1.8)), Vector((o.x, o.y, .8)), 35)])
