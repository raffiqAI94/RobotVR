"""gx.airport.ground_power_unit - towable diesel ground power unit (400 Hz GPU, ~90 kVA class), parked.

Body 2.55 x 1.36 x 1.45 m (typical towable 90 kVA GPU) on a channel chassis with four pneumatic wheels (0.56 m),
Ackermann front axle with A-frame tow bar and ring eye; radiused enclosure with louvred side panels, hinged service
doors with recessed latches, rear control panel (dark display, buttons, e-stop), side cable hook with a coiled output
cable and plug, exhaust stack with rain cap, lifting eyes, yellow/black bumper corners, reflectors. No branding.
Frame: pivot = footprint centre on the ground, +Y = tow bar (front).
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
import _kitlib as K
from mathutils import Vector, Euler

V = Vector
ASSET = "gx.airport.ground_power_unit"
rlib.reset()
b = rlib.Builder(ASSET)
BODY, CH, DARK, YEL, STEEL = "painted_steel_ivory", "painted_steel_charcoal", "black_plastic", "painted_steel_yellow", "brushed_steel"

L, W, H0, H1 = 2.55, 1.36, .62, 2.07
WR = .28
for x in (-.62, .62):                                   # wheels
    for y in (-.82, .82):
        P.wheel(b, (x, y, WR), (1, 0, 0), WR * 2, .19, rim_mat="galvanized_steel", lugs=18)
for y in (-.82, .82):
    b.cylinder((-.7, y, WR), (.7, y, WR), .035, CH, segments=12)
for x in (-.42, .42):                                   # chassis rails
    b.channel((x, -1.3, .48), (x, 1.3, .48), .14, .06, .006, CH)
for y in (-1.1, -.82, .82, 1.1):
    b.box((0, y, .48), (.92, .08, .12), CH)
b.box((0, .82, .38), (.3, .3, .1), CH)                  # turntable
# tow bar (A-frame) and ring eye, resting on its stand
for s in (-1, 1):
    b.cylinder((s * .45, .95, .42), (0, 2.05, .2), .028, CH, segments=12)
b.cylinder((0, 2.05, .2), (0, 2.2, .18), .03, CH, segments=12)
b.torus((0, 2.27, .17), (0, 0, 1), .07, .018, CH, segments=20, segments2=8)
b.cylinder((0, 1.95, .2), (0, 1.95, 0), .02, CH, segments=10)
b.box((0, 1.95, .01), (.12, .12, .02), CH)
# enclosure (radiused)
A_ = P.rounded_rect_loft(b, (0, 0), [(H0, W / 2, L / 2, .06), (H1 - .06, W / 2, L / 2, .06), (H1, W / 2 - .05, L / 2 - .05, .04)], BODY, seg=4)
b.box((0, 0, H0 - .04), (W + .04, L + .04, .08), CH, bevel=.01)                   # base frame
for s in (-1, 1):
    x = s * (W / 2)
    for yc in (-.55, .55):                                                          # side service doors with louvres
        with b.frame(P.wall_frame((x, yc, (H0 + H1) / 2), (s, 0, 0))):
            b.box((0, 0, .004), (1.05, 1.18, .008), BODY, bevel=.003)
            for k in (-.53, .53):
                b.box((k, 0, .01), (.012, 1.14, .006), CH)
            b.box((.4, -.35, .012), (.05, .14, .012), STEEL)                       # latch
        P.louvre(b, (x + s * .006, yc, H1 - .42), (s, 0, 0), .8, .42, mat=BODY, pitch=.04, depth=.03)
    b.box((x + s * .01, 0, H0 + .25), (.01, L - .1, .05), YEL)                     # reflective band
# rear control panel
with b.frame(P.wall_frame((0, -L / 2 + .002, 1.45), (0, -1, 0))):
    b.box((0, 0, .01), (.95, .62, .02), CH, bevel=.005)
    b.box((-.2, .1, .025), (.34, .2, .01), DARK)                                    # display
    for i in range(4):
        b.cylinder((.12 + i * .08, .12, .02), (.12 + i * .08, .12, .035), .018, "painted_steel_green" if i < 2 else YEL, segments=12)
    b.cylinder((.3, -.15, .02), (.3, -.15, .05), .035, "painted_steel_red", segments=16)   # e-stop
    b.box((-.25, -.18, .025), (.3, .12, .01), DARK)
# cable hook + coiled output cable + plug on the +X side
b.box((W / 2 + .1, .1, 1.1), (.2, .05, .05), CH)
b.box((W / 2 + .19, .1, 1.18), (.03, .05, .2), CH)
for k in range(5):
    b.torus((W / 2 + .2, .1, .82 - k * .03), (1, 0, 0), .28, .022, DARK, segments=28, segments2=8, arc=math.pi * 1.78, start=math.pi * 1.61, xdir=(0, 1, 0))
b.cylinder((W / 2 + .2, .004, .58), (W / 2 + .2, .004, .3), .045, DARK, segments=16)              # plug on the cable end
# exhaust stack, lifting eyes, bumpers
b.cylinder((-.4, -.9, H1), (-.4, -.9, H1 + .3), .045, STEEL, segments=16)
b.box((-.4, -.9, H1 + .318), (.12, .14, .01), STEEL, rot=Euler((math.radians(20), 0, 0)))
for x, y in ((-.5, -1.0), (.5, -1.0), (-.5, 1.0), (.5, 1.0)):
    P.eye_bolt(b, (x, y, H1), (0, 0, 1), d=.04)
for sx in (-1, 1):
    for sy in (-1, 1):
        b.box((sx * (W / 2 - .08), sy * (L / 2 + .06), .5), (.16, .1, .14), YEL, bevel=.01)
        b.box((sx * (W / 2 - .08), sy * (L / 2 + .115), .5), (.12, .01, .06), "painted_steel_red")
OFF = K.recenter(b)                                    # pivot = footprint centre (contract)
P.finish(ASSET, b, {"pivot_offset_from_design_origin": [round(OFF.x, 3), round(OFF.y, 3)], "semantic": "ground_power_unit", "name": "Ground power unit (towable)", "scenario": "gitex-09",
                    "orientation": "tow bar +Y", "notes": "90 kVA class towable GPU, louvred enclosure, coiled cable, control panel."},
         box=(2.0, 4.85, 2.5), diag=(4.0, 6.0), tris=(3000, 60000))
