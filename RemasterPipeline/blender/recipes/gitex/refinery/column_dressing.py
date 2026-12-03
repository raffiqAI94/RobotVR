"""gx.refinery.column_dressing - dressed main distillation column ("foreground tower") for GITEX gitex-02 (fictional).

Envelope over the original tower A inside "Oil refinery environment/Distillation interconnect" (Tower(plant,
ForegroundTowerX = -3.145, z 23.7, h 24, r 2.1) in ProcessFieldAndRefinery.cs). The original's rings/rails reach
radius 2.68 and its cone top 24.0 m: this column has a 2.75 m jacket radius (5.5 m OD) and a 2:1 head (tangent
22.75, apex 24.13) so all original parts stay inside it; nothing is hidden. Platforms at 4.6 (joined to the
original stair top at z 18.85 by a landing), 8.6, 12.6, 16.4, 20.2 and 23.0 m, outside caged ladders, manways
towards the camera, insulated overhead vapour line and feed line down the west side ending at the west structure
(Codex x -8.0), reboiler return, level bridle, davit. Built in the Codex plant frame (origin 0, yaw 0) turned 180
deg (front +Y = Codex -z, the camera side); recipe module _columns.py. Pivot: footprint centre on the ground."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _columns as K
import _gxproc as G
import parts as P
import rlib
from mathutils import Vector as V

ASSET = "gx.refinery.column_dressing"
AX, AZ = -3.145, 23.7
FRAME = G.CodexFrame((AX, 0.0, AZ), 0.0, 180.0)        # axis at the Blender origin
rlib.reset()
b = rlib.Builder(ASSET)
R = 2.75
info = K.build(b, R, 22.75, [4.6, 8.6, 12.6, 16.4, 20.2, 23.0], [55, 125, 55, 125, 55], davit=True,
               line_end_x=FRAME.p(-8.0 - AX, 0, 0).x, line_y=6.5)
# landing from the original stair top (Codex stair centre x -2.575, width 1.23, top z 18.85, y 4.6) to platform 1
L0, L1, LW, LY = 18.85, AZ - math.sqrt((R + 1.15) ** 2 - .57 ** 2) + .15, 1.23, 4.6
p0, p1 = FRAME.p(-2.575 - AX, LY, L0 - AZ), FRAME.p(-2.575 - AX, LY, L1 - AZ)
xc = p0.x
G.deck(b, xc - LW / 2, min(p0.y, p1.y), xc + LW / 2, max(p0.y, p1.y), LY)
for s in (-1, 1):
    G.wf(b, (xc + s * (LW / 2 - .05), p0.y - .05, LY - .12), (xc + s * (LW / 2 - .05), p1.y, LY - .12), h=.2, w=.1)
    G.wf(b, (xc + s * (LW / 2 - .05), p0.y - .05, 0.0), (xc + s * (LW / 2 - .05), p0.y - .05, LY - .22), h=.15, w=.15, up=(0, 1, 0))
    P.base_plate(b, xc + s * (LW / 2 - .05), p0.y - .05, 0.0, .25, .25, t=.015, bolt_d=.016, inset=.03, grout=0)
    G.rails(b, [(xc + s * (LW / 2 - .02), p0.y - .02, LY), (xc + s * (LW / 2 - .02), p1.y + .3, LY)], end_posts=True)
G.wf(b, (xc - LW / 2, p0.y - .05, LY - .12), (xc + LW / 2, p0.y - .05, LY - .12), h=.2, w=.1)
G.angle_brace(b, (xc - LW / 2 + .05, p0.y - .05, .4), (xc + LW / 2 - .05, p0.y - .05, LY - .3), .075, .008, G.GREY, up=(0, 1, 0))
PIVOT = G.recentre(b)
place = FRAME.placement(PIVOT)
OUT = rlib.args().out
G.write_placement_hint(OUT, ASSET, dict(place, asset=ASSET, replaces=[]))
ref = G.cam_view("reference_camera", FRAME, PIVOT, (-.87, .92, -2.98), (-10.66, 1.04), 37.27)
near = G.world_view("stair_top", FRAME, PIVOT, (1.5, 2.0, 12.0), (-3.0, 5.5, 21.0), 30)
P.finish(ASSET, b, {
    "semantic": "distillation_column", "scenario": "gitex-02", "name": "Main distillation column, dressed (fictional)",
    "frame": "Blender X = -(x+3.145), Y = -(z-23.7), Z = y (Codex plant frame); placed with yaw 180",
    "envelope_over_original": {"original_r": 2.1, "original_dressing_max_r": 2.68, "jacket_r": R, "original_top": 24.0, "head_apex": info["apex"]},
    "qa": {"Main foreground tower base": [-3.145, .36, 21.6], "note": "visible base edge now at z 20.95 (shell r 2.75); marker unchanged"},
    "placement": place,
    "notes": "Envelope column; the original tower stays inside it (nothing hidden)."},
    box=(14.0, 14.0, 28.0), diag=(20, 34), tris=(40000, 150000),
    views=[ref, near, ("hero", V((14, 22, 14)), V((0, 0, 11)), 35), ("top", V((6, 10, 32)), V((0, 0, 22)), 35)])
