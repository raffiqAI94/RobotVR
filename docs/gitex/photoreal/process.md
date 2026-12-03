# GITEX photoreal pass: process sectors (gitex-05 gas turbine, gitex-02 refinery), worker `process`

Built 2026-12-02/03 under `docs/gitex/photoreal/CONTRACT.md`. Blender 4.5.17, background, `nice -n 19 ionice -c 3`, one
Blender at a time. Outputs: `RemasterPipeline/out/gitex-blender/<asset_id>/` (FBX, `.blend`, `manifest.json`,
`placement_hint.json`, Workbench previews). Placements: `placements/gitex-05.process.json`,
`placements/gitex-02.process.json`. Every recipe passes `parts.finish()` (materials, box, triangles, floating parts).

## Shared code (additive only)

- `RemasterPipeline/blender/recipes/gitex/_gxproc.py`: process helpers on top of rlib/parts/_gxlib.
  - `CodexFrame(origin, yaw, delta)`: maps a point in a Codex part's Unity local frame to Blender build coordinates for
    an asset placed with yaw + delta; `placement()` turns the recentred pivot into the Unity world position/yaw.
    `cam_view` / `world_view` render previews from Unity cameras (the sector reference camera, robot landing).
  - Steel (`wf`, `angle_brace`, `member`, `deck`, `rails`, `stair_run` with any slope), cladding (`corrugated` trapezoid
    sheet, `clad_wall`, `flashing_corner`), building parts (`door`, `roller_shutter`, `wall_light`, `ladder_tray`),
    piping (`ins_route` aluminium jacket + bands, `bare_route`, `shoe`, `wear_pad_ubolt`, `nozzle`, `manway`),
    `ring_platform` (column/stack platforms with rail gaps and brackets), `hoop_barrier`.
- `recipes/gitex/refinery/_backdrop.py` (distant unit kit), `recipes/gitex/refinery/_columns.py` (dressed columns).
- `_gxlib.py` (created by another worker) is only imported: it allows `painted_steel_ivory` / `painted_steel_charcoal`.

## Assets

Triangles are LOD0 / LOD1 / LOD2. "Codex frame" = the part frame in `Assets/TatweerXR/Gitex/Editor/Process*.cs`.

| Asset id | Recipe (`recipes/gitex/`) | Size x/y/z (m) | Triangles | Replaces |
|---|---|---|---|---|
| `gx.gasturbine.filter_house` | `gasturbine/filter_house.py` | 12.73 x 5.86 x 8.50 | 43,416 / 19,536 / 7,814 | `GT02 filter house` |
| `gx.gasturbine.turbine_hall` | `gasturbine/turbine_hall.py` | 11.81 x 12.15 x 8.62 | 25,806 / 11,611 / 4,645 | `GT02 HRSG and package` (with hrsg) |
| `gx.gasturbine.hrsg` | `gasturbine/hrsg.py` | 16.35 x 20.33 x 17.95 | 133,118 / 59,902 / 23,961 | `GT02 HRSG and package` (with hall) |
| `gx.gasturbine.road_barriers` | `gasturbine/road_barriers.py` | 6.30 x 0.60 x 1.33 | 10,688 / 4,808 / 1,922 | nothing |
| `gx.kit.mountain_backdrop` | `kit/mountain_backdrop.py` | 140.0 x 34.0 x 35.3 | 9,000 / 4,050 / 1,619 | `GT02 distant foothills` |
| `gx.refinery.rack_pipes` | `refinery/rack_pipes.py` | 72.40 x 7.77 x 7.45 | 140,024 / 63,010 / 25,204 | `P204 supported pipe rack` |
| `gx.refinery.column_dressing` | `refinery/column_dressing.py` | 8.84 x 8.85 x 26.41 | 94,156 / 42,370 / 16,948 | nothing (envelope) |
| `gx.refinery.column_b` | `refinery/column_b.py` | 9.06 x 7.12 x 19.05 | 59,344 / 26,704 / 10,681 | nothing (envelope) |
| `gx.refinery.backdrop_units_a` | `refinery/backdrop_units_a.py` | 48.0 x 28.2 x 46.5 | 15,540 / 6,993 / 4,388 | nothing |
| `gx.refinery.backdrop_units_b` | `refinery/backdrop_units_b.py` | 76.0 x 40.2 x 30.5 | 12,102 / 5,445 / 2,177 | nothing |
| `gx.refinery.backdrop_units_c` | `refinery/backdrop_units_c.py` | 72.7 x 34.6 x 65.1 | 8,812 / 3,964 / 2,543 | nothing |

Materials (all in `parts.ALLOWED` or the contract's Unity-only list): concrete, concrete_formed, concrete_kerb,
galvanized_steel, brushed_steel, painted_steel (light grey: pipes, HRSG casing, white stack bands, spheres),
painted_steel_grey, painted_steel_yellow, painted_steel_red, painted_steel_blue, painted_steel_green (lamp only),
painted_steel_ivory (turbine hall cladding), painted_steel_charcoal (filter face, heater buckstays), aluminium_cladding
(hoods, insulation jackets, column shells), steel_grating (decks: Unity cut-out shows the bars), black_plastic, glass,
copper, emissive_white. Per-asset lists are in each manifest.

## gitex-05 gas turbine

- **Filter house** (Codex part `GT02_filter_house`, origin (-7.049, 0, 14.093), yaw -31.277; asset yaw +148.723, front =
  the intake face). Ten weather-hood rows + head canopy in four bays (aluminium hoods with drip lips and rolled hems,
  galvanized cheeks and front mullions), dark filter face with cassette grid 0.85 m behind, galvanized profiled casing,
  external W200 frame with X-bracing, side platform with two caged ladders, roof handrail, silencer and transition duct
  landing on the turbine hall roof, lower plenum with fan collar, starter cabinet, DP-gauge instrument board with
  3-valve manifold and impulse tubes, drains, four bollards at the original positions.
  - **Inspected face kept exactly**: every lip/cheek/mullion/canopy front lies in the plane Codex z = -2.700, x ±3.715,
    y 1.82 (sill front edge) .. 6.80 (canopy front top): the two QA markers are on it.
  - **Fixtures** (not replaced): gauge back sits on a stand-off boss (board front z -2.324); debris drapes over hood row 2
    (lip top 2.94 m; rag 6-17 cm above it, back flap 7-18 cm above the plate; no intersection); ventilation fan sits on a
    duct collar (inner r 0.60 vs impeller tip 0.55). The enamel ID plate is baked into the original filter-house mesh:
    split it into its own renderer if it must stay (the board is sized to carry it).
  - Hood dimensions: 0.48 m pitch, 0.34 m drop over 0.85 m, 0.14 m lip; per typical GT inlet weather hoods.
- **Turbine hall** (package box of `GT02 HRSG and package`, Codex origin (-7, 0, 22), yaw 45; asset yaw 135, front = road
  side). Ivory trapezoidal cladding (200 mm pitch, 32 mm ribs) on an upstand, 5 deg duo-pitch roof with gutters and
  downpipes, double door with canopy, roller shutter with guard posts, two louvres, window, ladder cable tray at 4.9 m on
  brackets with a roof riser, junction box, signs, lights; roof fans, turbine ventilators, vent stack, roof rail.
  Footprint = original box minus 0.98 m at the HRSG end (no overlap with the casing).
- **HRSG + stacks** (rest of the same renderer; asset yaw -135). Light-grey casing with buckstays and girders, GT exhaust
  duct with bellows into the hall end, front platforms at 3.75/7.5 m with a 45 deg stair and caged ladders, roof deck
  with HP/LP drums, downcomers, safety valves with silencers, insulated risers on the road side over a portal into the
  HP drum, blowdown tank, yellow fuel-gas lines, outlet duct on a braced frame into stack 1, low bypass duct with a
  diverter damper into stack 2. Stacks Ø2.5/2.3 m with base rings and anchor chairs, stiffener rings, red/white/red
  bands, flared rim, obstruction lights, two platforms each (outside caged ladder to the first, arc platform above).
  **QA kept**: stack crowns at Codex plant (13.599, 17.80, 17.524) and (17.317, 16.22, 22.193).
- **Road barriers**: 6 m run (3 hoop barriers 1.2 x 1.0 m, 2 DN150 bollards) placed once on the left kerb in front of
  the hall, 2.0 m from the GT-02 landing.
- **Mountain backdrop** (`gx.kit.mountain_backdrop`, optional item): deterministic heightfield ridge (seeded crest
  noise, spurs, gullies), 12-35 m crest, at the foothills' distance but 22 m further east (yaw 180) so it shows right of
  and behind the stacks as in the reference (at the original spot the filter house, hall and HRSG hid most of it).
- Composite check (dev only, Workbench, from the locked reference camera and the landing):
  the assets fill the same frame as the Unity capture; gauge/debris/fan proxies sit where the notes say.

## gitex-02 refinery

- **Rack** (`P204_supported_pipe_rack`, origin (2.78, 0, 1.555); asset yaw -90). The original ten lanes fill both beams,
  so the bundle cannot be added beside them: the asset is the whole rack on the original grid (frames z 3+7j, columns
  x 4.1/8.4 on the original pedestal size, tier tops 4.985/6.445, column tops 7.35 = QA "Top of rack column nearest
  right") with a cable tier at 7.2 m. 16 lines: lower NPS 20 ins / 16 / 12 ins / 10 / 8 / 14 ins / 6 / 4, upper NPS 18
  ins / 10 ins / 8 / 6 ins / 6 / 4 / 3 / 2 (ins = aluminium jacket 50-75 mm with bands), T-shoes + guides on insulated
  lines, wear pads + U-bolts on bare lines, blind flanges at the section ends, plan expansion loops to the front at
  frames 3 (NPS 20, 3.3 m out) and 6 (NPS 18, 2.8 m out) on cantilevers with knee braces, two ladder trays with cables,
  longitudinal struts, knee braces, X-bracing in bays 4 and 7. Kept clear: forced draft cooler (nothing below 4.6 m in
  x 3.3..8.7, z 16.6..21.3), P-204 pumps / droplet / wetting patch untouched (nothing below 4.6 m at x < 3.9 there).
- **Columns** (`column_dressing` = foreground tower A, `column_b` = left tower B). The towers live inside the single
  renderer `Distillation interconnect` (also grids, drums, sheds, utility runs, trench drains, the stair and the
  floating slabs), so the columns are **envelopes**: jacket radius 2.75 / 2.15 m and 2:1 heads that enclose every
  original tower part (original dressing reaches r+0.58). Nothing is hidden. Platforms with grating, toe rings, yellow
  rails, knee brackets; outside caged ladders on ladder landings; manways towards the camera; overhead vapour and feed
  lines (insulated) to the west structure (A) / east (B); reboiler return; level bridle; transmitters; davit (A).
  A's first platform (4.6 m) is joined to the original stair top by a landing. B's top is exactly 19.0 m (QA).
- **Backdrop units** (≤ 25k each, yaw 180, at 108-160 m): A crude unit (44/34 m towers, structure, fin-fans,
  drums, rack), B storage (two 14 m spheres, 30 x 14 m floating-roof tank with spiral stair, bullets, column, rack),
  C heater with 45 m banded stack, reactors in a structure, 65 m guyed flare. Dimensions from typical refinery plant.
- Composite check from the reference camera: tower A centre, tower B left, dense rack right, flare/heater stack/tank
  on the horizon between them.

## Open problems

1. **Floating grey slab (gitex-02)** is not replaced: it is `plant.Box(Zinc,-8.7f,4.7f,z+8,7.2f,.28f,2.4f)` +
   `Rails(...)` inside `if(j%2==0){...}` in `ProcessFieldAndRefinery.cs` (`Refinery()`, rack loop), baked into
   `Distillation interconnect` (five decks at x -12.3..-5.1, y 4.56..4.84, z 9.8..12.2 / 23.8..26.2 / 37.8..40.2 /
   51.8..54.2 / 65.8..68.2). The nearest one hangs over the P204 road (kerbs at x -8.3 / -1.9 at z 11), so supports
   cannot be added without standing on the road: delete that block in the builder (integrator) or split it out and hide it.
2. Tower C (-17.8, 60) is not dressed: it already intersects the original drum at (-18, 58); an envelope would swallow it.
   The west grids, drums and sheds stay original (inside `Distillation interconnect`).
3. Envelope columns are wider than the originals (A Ø5.5 vs 4.2 m, B Ø4.3 vs 3.0 m); the original tower geometry is
   still drawn inside them (overdraw only). Tower B is crossed by the original west grid's NW corner column (as before).
4. GT02: the enamel ID plate is part of the hidden filter-house mesh (see above). The stacks stand on the GT02 road's
   carriageway, as in the original layout (QA crowns fixed). `GT02 HRSG and package` must be hidden only when both
   `turbine_hall` and `hrsg` are placed.
5. The mountain backdrop is an open heightfield (no back faces): only views from the plant side are meant.
6. Workbench previews are a development aid only; acceptance needs Unity captures with the URP materials.
