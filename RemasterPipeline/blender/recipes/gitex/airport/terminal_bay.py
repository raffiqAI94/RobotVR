"""gx.airport.terminal_bay - repeatable terminal facade bay (curtain wall + spandrel + cantilevered roof canopy).

One structural bay 4.352 m wide (the Codex bay pitch along the sloped facade line) that lines up end to end:
plinth and kerb, ground-floor glazing (0.3-4.0 m) with a door head transom, spandrel band at the departures slab
(4.0-4.75 m), upper unitised curtain wall (4.75-12.4 m) with 1.088 m mullions (deep aluminium caps), transoms every
~1.53 m and tinted glass, a cantilevered roof canopy 3.2 m beyond the glass with a curved fascia edge, a slatted
aluminium soffit and a crown (the curved roof edge seen in the sector reference), and a shallow interior behind the
glass (slab edges, back wall, ceiling) so the tinted glass reads with depth. Facade module only: 3 m deep shell
(the back is never seen from the apron).
Frame: +Y = outward facade normal (apron side), local X along the facade; pivot = outer face of the curtain wall at
grade, bay centre (footprint symmetric y -3.2..+3.2). The left edge (-X) carries the mullion; the +X edge is the next
bay's mullion, so bays abut without coincident faces.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _aplib as A
import parts as P
import rlib
from mathutils import Vector

V = Vector
ASSET = "gx.airport.terminal_bay"
rlib.reset()
b = rlib.Builder(ASSET)
GL, AL, ROOF, CON, DARK, PL = "coastal_glazing", "aluminium_cladding", "coastal_roof", "concrete_formed", "painted_steel_charcoal", "plaster_render"
W = 4.352
HW = W / 2
NM = 4
PM = W / NM
ZG, ZS0, ZS1, ZT = 4.0, 4.0, 4.75, 12.4

# plinth / kerb and ground-floor zone
b.box((0, -.25, .1), (W, .7, .3), "concrete", bevel=.01)
b.box((0, .25, .02), (W, .3, .08), "concrete_kerb")
b.box((0, -.32, (ZG + .3) / 2), (W, .02, ZG - .3), GL)                     # ground-floor glass
for k in range(NM):
    x = -HW + k * PM
    b.box((x + .03, -.18, (ZG + .3) / 2), (.06, .28, ZG - .3), AL)        # ground mullions
b.box((0, -.18, 2.55), (W, .2, .08), AL)                                   # door head transom
b.box((0, -.18, .34), (W, .2, .08), AL)                                    # sill
# spandrel band (departures slab edge)
b.box((0, -.18, (ZS0 + ZS1) / 2), (W, .36, ZS1 - ZS0), AL, bevel=.01)
b.box((0, .005, ZS0 + .1), (W, .01, .03), DARK)                            # shadow gap
b.box((0, .005, ZS1 - .1), (W, .01, .03), DARK)
# upper curtain wall
b.box((0, -.26, (ZS1 + ZT) / 2), (W, .02, ZT - ZS1), GL)
for k in range(NM):
    x = -HW + k * PM
    b.box((x + .035, -.13, (ZS1 + ZT) / 2), (.07, .26, ZT - ZS1), AL)     # mullion with deep cap
    b.box((x + .035, -.005, (ZS1 + ZT) / 2), (.05, .01, ZT - ZS1), DARK)  # cap joint line
NT = 5
for i in range(1, NT):
    z = ZS1 + (ZT - ZS1) * i / NT
    b.box((0, -.2, z), (W, .12, .06), AL)                                  # transoms
# interior depth: slab edge, ceiling, back wall, a few lit ceiling strips
b.box((0, -1.83, ZS0 + .1), (W, 3.1, .2), "concrete")                      # departures slab inside
b.box((0, -3.33, ZT / 2), (W, .2, ZT), PL)                                 # back wall
b.box((0, -1.85, ZT - .05), (W, 3.2, .1), ROOF)                            # ceiling
for y in (-.9, -2.1):
    b.box((0, y, ZT - .11), (W - .3, .12, .02), "emissive_white")
# roof canopy: curved fascia profile extruded along X (soffit slopes up to the tip, crown rises behind)
prof = []
for i in range(9):                                                         # rounded nose at the tip
    a = math.pi * (-.5 + i / 8)
    prof.append((3.05 + .38 * math.cos(a), 12.95 + .38 * math.sin(a)))
prof += [(2.0, 13.55), (.8, 13.95), (-.6, 14.2), (-3.43, 14.35), (-3.43, ZT), (0, ZT), (2.0, 12.62)]
prof = prof[::-1]
b.profile_extrude([(-y, z) for y, z in prof], (-HW, 0, 0), (HW, 0, 0), ROOF)
# slatted aluminium soffit under the canopy
for i in range(10):
    y = .15 + i * .3
    z = ZT + .22 * y / 2.0 if y <= 2.0 else 12.62 - .05 * (y - 2.0) / 1.05
    b.box((0, y, z - .012), (W, .22, .04), AL)
b.box((0, -.02, ZT + .02), (W, .1, .06), DARK)                             # head flashing at the glass
P.finish(ASSET, b, {"semantic": "terminal_bay", "name": "Terminal facade bay (curtain wall + canopy)", "scenario": "gitex-09",
                    "orientation": "+Y = apron side (outward facade normal); bays abut along X every 4.352 m",
                    "notes": "Facade module: curtain wall, spandrel, cantilevered canopy with curved fascia and soffit; 3 m deep shell."},
         box=(4.4, 6.9, 14.5), diag=(14.0, 17.0), tris=(300, 25000), allow_floating=False,
         views=A.look_views([("hero", (9, 22, 6), (0, 0, 8), 35), ("robot_front", (-3, 14, 1.8), (0, 0, 5), 35),
                             ("edge", (6, 9, 11), (0, 1.5, 12.8), 35)]))
