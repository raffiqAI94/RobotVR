# GITEX photoreal pass: contract for Blender hero-asset work

Goal: the five demo sectors (02 oil refinery, 05 gas turbine, 09 airport, 11 desalination, 12 wastewater) must look
photographic on the robot's cameras. The integrator (main session) owns Unity: lighting bake, materials, placement,
builds. Blender workers own **only** new recipes and their outputs.

## What a Blender worker may touch

- New recipes: `RemasterPipeline/blender/recipes/gitex/<sector>/<asset>.py` (sector = `airport`, `gasturbine`,
  `refinery`, `wastewater`, `desal`, `kit`). Shared helpers for this pass: `recipes/gitex/_gxlib.py` (create if needed).
  Use the existing library (`rlib.py`, `parts.py`, `recipes/kit/_kitlib.py`); read `recipes/README.md` and the
  `rlib.py` docstring first. Do not change `rlib.py` / `parts.py` behaviour for existing recipes (additive only).
- Build outputs: `RemasterPipeline/out/gitex-blender/<asset_id>/` (FBX, .blend, manifest.json, previews).
- Placement file: `docs/gitex/photoreal/placements/<sector-id>.<worker>.json` (format below).
- Notes: `docs/gitex/photoreal/<worker>.md` (what you built, dimensions, triangles, materials, issues).

Never: open or run Unity (`unity-batch.sh`), edit anything under `Assets/`, `ProjectSettings/`, scenes, production
(`/data/Raffiq/TatweerXR`, `/data/Raffiq/TatweerXR_LiveOps`), git commit/push/branch, download anything, use
`pkill -f`. The machine is shared with a live production service: every Blender runs as
`nice -n 19 ionice -c 3 Tools/blender-4.5.17-linux-x64/blender --background --factory-startup -t 4 --python-exit-code 1 --python <recipe> -- --out RemasterPipeline/out/gitex-blender`,
one Blender at a time per worker.

## Asset rules

- Asset ids: `gx.<sector>.<name>` (e.g. `gx.airport.airliner`). Pivot = footprint centre on the ground, Blender Z up,
  +Y = asset front (rlib maps to Unity +Z). Metres. Real-world dimensions (state your source in the notes:
  public type data, standards, reference photos in `docs/gitex/references/`).
- **Fictional and unbranded**: no airline liveries, logos, company names or real registration marks.
- Material slot names must be existing Unity materials: `parts.ALLOWED`, or (Unity-only names the integrator maps)
  `airframe` (glossy white aircraft paint), `coastal_glazing` (tinted curtain-wall glass), `coastal_roof`,
  `painted_steel_ivory`, `painted_steel_charcoal`, `painted_steel_navy`, `plaster_render_sand`, `epoxy_floor`,
  `asphalt`, `pavers`, `road_paint`. If you need one of the Unity-only names, add it in `_gxlib.py` as an extra
  allowed list for gitex recipes; do not edit the global list.
- UV0 metric (1 unit = 1 m) as rlib does; bevel visible edges; smoothing by angle. Real detail where the camera
  sees it (panel seams, louvres, bolts, handrails, cable trays, drains), not noise.
- Budgets (LOD0 triangles): hero assets <= 150k, mid <= 60k, background/backdrop <= 25k. LOD1/LOD2 via rlib.
  The whole sector must still render at 60 fps on a shared GPU; prefer silhouette and normal-scale detail over
  dense micro-geometry.
- Colliders: none needed (all new visuals go on the Scenery layer, the robot's navigation is not affected).
  Do not create `_COL` objects.
- Every recipe must pass `parts.finish()` checks (floating parts, materials, box/triangle limits).

## Placement file format

```json
{ "sector": "gitex-09",
  "items": [
    { "asset": "gx.airport.airliner", "position": [x, y, z], "yaw": 90.0, "scale": 1.0,
      "parent": "",                      // optional scene path; "" = sector environment root (world coordinates)
      "replaces": ["<renderer path from scene-dump>", "..."],   // renderers to hide (the integrator keeps colliders)
      "note": "why" } ] }
```

Coordinates are **Unity world** (Y up, left-handed; X right, Z forward), yaw in degrees about +Y (Unity convention:
yaw 0 means the asset's front (+Z) faces world +Z). Use `docs/gitex/photoreal/scene-dump/<sector>.json` (every
renderer's world bounds, layer, whether it moves, materials) and the Codex builders in
`Assets/TatweerXR/Gitex/Editor/*.cs` (read-only) to place and size replacements exactly. The sector's locked review
camera is `reference_camera` in the dump; `Captures/gitex/visual-review/<NN>/comparison.jpg` shows the current
picture next to the reference photograph from that camera.

Never replace: the inspection target and its fixtures (sector asset id, gauges, pointers, debris/droplet/stain/foam
"changed" parts, plates), anything with `"moves": true` that is a moving part (bridge, wheels, tractor, dollies,
impellers), QA:* markers, the rover, `Travel surface`. If your replacement must sit on or around one of these, keep
the existing part's position and make yours fit around it (state the clearance in the notes).

## Report back

List: asset ids, dimensions, LOD0 triangles, materials, preview image paths, placement file, any replaced renderer
and why, open problems. Keep it short.
