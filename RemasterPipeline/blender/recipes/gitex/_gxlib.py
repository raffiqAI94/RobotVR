"""Shared helpers for the GITEX photoreal pass (recipes/gitex/<sector>/*.py). Additive only: it does not change rlib.py
or parts.py on disk. Importing this module (inside a recipe's own Blender process):
  * puts recipes/ and recipes/kit/ on sys.path (so `import parts`, `import rlib`, `import _kitlib` work);
  * extends parts.ALLOWED, for gitex recipes only, with the Unity-only material names the integrator maps
    (contract: docs/gitex/photoreal/CONTRACT.md) and gives them Workbench preview colours in rlib.PREVIEW.
Other workers: add helpers below; keep existing names stable.
"""
import os, sys
GITEX = os.path.dirname(os.path.abspath(__file__))
RECIPES = os.path.dirname(GITEX)
for _p in (RECIPES, os.path.join(RECIPES, "kit"), GITEX):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import parts as P
import rlib

GX_EXTRA_MATERIALS = ("airframe", "coastal_glazing", "coastal_roof", "painted_steel_ivory", "painted_steel_charcoal",
                      "painted_steel_navy", "plaster_render_sand", "epoxy_floor", "asphalt", "pavers", "road_paint")
GX_PREVIEW = {
    "airframe": ((.93, .94, .95), 0.0, .25), "coastal_glazing": ((.30, .50, .56), 0.0, .1),
    "coastal_roof": ((.66, .68, .66), 0.0, .5), "painted_steel_ivory": ((.90, .87, .78), 0.0, .5),
    "painted_steel_charcoal": ((.17, .18, .19), 0.0, .5), "painted_steel_navy": ((.10, .14, .26), 0.0, .5),
    "plaster_render_sand": ((.84, .74, .58), 0.0, .85), "epoxy_floor": ((.5, .52, .5), 0.0, .4),
    "asphalt": ((.18, .18, .18), 0.0, .88), "pavers": ((.7, .6, .5), 0.0, .82), "road_paint": ((.95, .95, .92), 0.0, .6),
}
if not all(m in P.ALLOWED for m in GX_EXTRA_MATERIALS):
    P.ALLOWED = tuple(P.ALLOWED) + tuple(m for m in GX_EXTRA_MATERIALS if m not in P.ALLOWED)
for _k, _v in GX_PREVIEW.items():
    rlib.PREVIEW.setdefault(_k, _v)
