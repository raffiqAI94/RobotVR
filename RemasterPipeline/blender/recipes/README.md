# Blender asset recipes (TatweerXR UAE remaster)

These are deterministic Blender 4.5 recipes for the ADNOC benchmark hero assets and the scenery kit. Each recipe
builds one asset from parameters only. There is no randomness, no downloads and no external files. Each asset is
exported through `rlib.export` (FBX + `.blend` master + `manifest.json`) with Workbench previews. The previews
are a development aid only; they are not Unity evidence.

## How to build

```bash
# one asset (outputs to <out>/<asset_id>/); ALWAYS low priority, one Blender at a time (shared machine:
# the production robot node runs here)
nice -n 19 ionice -c 3 Tools/blender-4.5.17-linux-x64/blender --background --factory-startup -t 4 --python-exit-code 1 \
  --python RemasterPipeline/blender/recipes/adnoc/pump_skid_p14.py -- --out RemasterPipeline/out/blender

# everything, into an EMPTY or new directory (refuses a non-empty one; nothing is deleted)
RemasterPipeline/blender/build_all.sh /path/to/new_out_dir
```

`build_all.sh` runs `test_lib.py` (calibration cube + library test) and then every `recipes/adnoc/*.py`,
`recipes/civildefence/*.py`, `recipes/police/*.py` and `recipes/kit/*.py` recipe, each in a fresh background Blender. The Blenders run strictly sequentially at
`nice -n 19 ionice -c 3` with 4 threads. The script writes logs and `_build/build_summary.json`, and exits 1 if
any recipe fails. (A parallel 8-job build took 76 s; the sequential low-priority build is slower.)

Every recipe ends in `parts.finish()`. The recipe **fails (exit 1)** after writing its outputs if any of these holds:

- the LOD0 bounding box exceeds the hard box;
- the bounding-box diagonal is outside the allowed range;
- the LOD0 triangle count is outside the budget;
- a material slot is not in the library list (`parts.ALLOWED`);
- the floating-part check finds a group of mesh islands that does not connect, through touching bounding boxes,
  to the ground.

`manifest.json` records these fields:

- `dimensions_m`, `diagonal_m`, `limits`, `triangles` (per LOD) and `materials`;
- `checks` (problems, island count, floating groups);
- `colliders`;
- `geometry_sha256` (per LOD: positions, polygons, material slots, UVs).

Two builds of the same sources give identical `geometry_sha256` values. Compare manifests, not FBX or `.blend`
bytes, because those files carry timestamps.

## Conventions (see the `rlib.py` docstring)

- **Units and axes.** Metres. Blender Z is up and +Y is the asset front. In Unity, Blender +X maps to +X,
  +Y (front) to +Z and +Z to +Y; the FBX settings in `rlib.export` handle this.
- **Pivot.** The pivot is the footprint centre on the ground (z = 0). Foundations start 0.05 m below grade
  (`parts.EMBED`) so they never show a gap on uneven ground. **This embed counts in the bounding-box height.**
- **LODs.** `<id>_LOD0` is the full mesh. `_LOD1` (~45 %) and `_LOD2` (~18 %) are collapse-decimated copies.
  They hold up well at distance; LOD2 shows some faceting and shading blotches on small curved parts.
- **Colliders.** Collider candidates are box objects named `<id>_<part>_COL`. The Unity importer turns `*_COL`
  into BoxColliders and removes their renderers.
- **UVs and normals.**
  - UV0 is metric (1 UV unit = 1 m): box projection on flat faces, arc length / axial length on cylinders and
    lathes. Unity generates UV2.
  - Smoothing is by angle (35°) with weighted normals.
  - Visible fabricated edges are bevelled (3-30 mm).
- **Materials.** Only these slot names are used: galvanized_steel, brushed_steel, painted_steel (pipes),
  painted_steel_grey (valve bodies, structural steel, baseplates), painted_steel_green (process equipment),
  painted_steel_blue (motors, actuators), painted_steel_yellow (guards, handrails, ladders), painted_steel_red
  (handwheels, fire equipment, stop buttons), rubber, concrete, concrete_kerb, steel_grating, glass,
  aluminium_cladding (insulation jacketing), black_plastic (gaskets, cables, grips), copper (earth straps,
  contacts) and emissive_white (gauge dials and lamps only).
- **Red handwheels are a deliberate choice.** Valve handwheels are painted_steel_red, which is common plant
  practice and makes valves easy to read. If red must stay reserved for fire equipment, change `wheel_mat` in
  `parts.gate_valve` in one place.
- **Dimensions.** Real dimensions are used throughout:
  - NPS pipe ODs;
  - ASME B16.5 class 150 flanges (OD, thickness, bolt circle, stud count and size);
  - B16.10 gate and check face-to-face;
  - long-radius elbows (1.5 D) with butt-weld beads;
  - handrails 1.1 m with knee rail and 100 mm toe board;
  - grating with 30 x 5 mm bars at 30 mm pitch;
  - 45° stairs with 200 mm risers.

## Library pieces

- **`rlib.py` (shared).** Original API unchanged. Additions:
  - `Builder.frame` for building in a local frame;
  - `lathe`, `torus` (with partial arcs), `sweep` (variable-radius tube) and `prism`;
  - `frame_matrix`, `bounds` and `support_check` (floating parts);
  - `preview_views` (several cameras, sky colour, temporary ground plane, readable metals);
  - no `.blend1` backups on export.

  Bug fix (2026-11-28): bevelled boxes used to leave their six main faces on material slot 0. They now get the
  right slot, and bevelling no longer reorders the bmesh, which `Builder.frame` relies on.
- **`recipes/parts.py`.** The industrial component kit:
  - pipes, routes with welds, reducers;
  - flange joints with gasket and studs, blind ends;
  - gate, swing check and globe control valves (actuator, positioner, tubing) and instrument root valves;
  - gauges and gauge tappings, handwheels, eye bolts, nameplates, cable glands;
  - anchor bolts, pedestals, base plates with grout;
  - grade sleeves, pipe shoes, U-bolts, guides, stanchions;
  - caged ladders, guard rails, stairs;
  - `finish()`: build, LODs, colliders, checks, export, previews and fitted overview views.
- **`recipes/parts.py` v3 additions (2026-11-28, used by `recipes/civildefence` and `recipes/police`).** All additive;
  existing callers are unchanged (checked: `adnoc.robot_dock_d01` rebuilt with an identical `geometry_sha256`,
  `test_lib.py` and `_dev/parts_showcase.py` run clean).
  - `finish(..., envelope=, footprint=, band=(.3, 1.8))`: fails when the LOD0 bounds leave the `envelope` box, or when
    any face reaching into the robot-height band leaves the `footprint` rectangle. Results go to `fit_checks` in the
    manifest.
  - `bollard` (cast-in or base plate, domed cap, marking bands), `chain` (short-link chain with sag), `louvre` (framed
    rain louvre; optional `blade_bevel`), `hinge`, `stripe_panel` (red/white chevron boards, clipped to a rectangle),
    `warning_sign` (ISO-style triangle, no text), `text_plate` (blank sign with abstract "lettering" bands), `wheel`
    (pneumatic tyre with lugs, pressed rim), `rounded_rect_loft` (radiused moulded bodies and cabinets),
    `planar_uv_along` (continuous metric UVs on lathed discs), `wall_frame`, `clip_convex`, `band_violations`.
  - `ALLOWED` now also lists `sandstone` and `plaster_render`. Both are in `rlib.PREVIEW` and in the Unity library.
- **`recipes/kit/_kitlib.py`.** Small helpers for the kit pieces (strut, SHS, flat bar, conduit, recentre, views).
- **`recipes/_dev/parts_showcase.py`.** A visual check of the parts kit. Its output goes to `out/blender/_test/`
  and it is not an asset.

## Assets

Numbers from out/blender manifests (2026-11-28):

| Asset id | Recipe | Size x/y/z (m) | Diag (m) | Hard limit (m) | Triangles LOD0 / LOD1 / LOD2 | Materials |
|---|---|---|---|---|---|---|
| `adnoc.exchanger_e08` | `recipes/adnoc/exchanger_e08.py` | 8.74 x 3.63 x 2.53 | 9.80 | 9.4 x 3.8 x 2.7, diag 9.2-10.6 | 83,412 / 37,534 / 15,013 | painted_steel_green, black_plastic, galvanized_steel, brushed_steel, painted_steel, concrete, painted_steel_grey, copper, aluminium_cladding, emissive_white |
| `adnoc.instrument_mast_m01` | `recipes/adnoc/instrument_mast_m01.py` | 1.39 x 0.69 x 2.09 | 2.60 | 1.5 x 0.7 x 2.1, diag < 4 | 44,842 / 20,178 / 8,071 | concrete, galvanized_steel, black_plastic, brushed_steel, copper, painted_steel, painted_steel_grey, glass, emissive_white, rubber, painted_steel_red |
| `adnoc.pipe_rack_p203` | `recipes/adnoc/pipe_rack_p203.py` | 16.06 x 4.70 x 6.07 | 17.80 | 16.1 x 4.75 x 6.1, diag 9.5-18 | 69,132 / 31,108 / 12,443 | concrete, painted_steel_grey, galvanized_steel, copper, painted_steel, black_plastic, aluminium_cladding, steel_grating, painted_steel_yellow |
| `adnoc.pump_skid_p14` | `recipes/adnoc/pump_skid_p14.py` | 5.67 x 2.28 x 2.74 | 6.70 | 6.6 x 3.4 x 2.9, diag 5.0-8.9 | 60,592 / 27,265 / 10,906 | concrete, painted_steel_grey, steel_grating, galvanized_steel, painted_steel_green, painted_steel, black_plastic, brushed_steel, glass, painted_steel_yellow, painted_steel_blue, copper, painted_steel_red, emissive_white, rubber |
| `adnoc.robot_dock_d01` | `recipes/adnoc/robot_dock_d01.py` | 2.05 x 1.06 x 0.89 | 2.47 | 2.1 x 1.07 x 0.9, diag < 4 | 45,720 / 20,574 / 8,229 | concrete, galvanized_steel, brushed_steel, rubber, copper, black_plastic, emissive_white, glass, painted_steel, painted_steel_yellow |
| `adnoc.valve_manifold_v107` | `recipes/adnoc/valve_manifold_v107.py` | 6.02 x 3.04 x 1.98 | 7.03 | 6.2 x 3.6 x 3.4, diag 5.0-8.9 | 78,304 / 35,235 / 14,094 | concrete, black_plastic, painted_steel_grey, painted_steel, galvanized_steel, painted_steel_red, brushed_steel, painted_steel_blue, emissive_white, glass, rubber, steel_grating, painted_steel_yellow |
| `kit.cable_tray_3m` | `recipes/kit/cable_tray_3m.py` | 3.00 x 0.76 x 0.85 | 3.21 | kit: LOD0 <= 12k | 4,104 / 1,846 / 738 | galvanized_steel, black_plastic, concrete |
| `kit.drain_grate_1m` | `recipes/kit/drain_grate_1m.py` | 1.00 x 0.50 x 0.30 | 1.16 | kit: LOD0 <= 12k | 944 / 424 / 168 | concrete, concrete_kerb, galvanized_steel |
| `kit.eyewash_station` | `recipes/kit/eyewash_station.py` | 1.10 x 0.75 x 2.41 | 2.75 | kit: LOD0 <= 12k | 4,942 / 2,222 / 889 | concrete, painted_steel_yellow, galvanized_steel, brushed_steel, black_plastic, painted_steel_green, painted_steel |
| `kit.fire_extinguisher_stand` | `recipes/kit/fire_extinguisher_stand.py` | 1.15 x 0.65 x 1.90 | 2.32 | kit: LOD0 <= 12k | 6,424 / 2,889 / 1,156 | concrete, painted_steel_red, galvanized_steel, painted_steel, brushed_steel, black_plastic, painted_steel_yellow, emissive_white |
| `kit.flood_light_pole_8m` | `recipes/kit/flood_light_pole_8m.py` | 1.46 x 0.72 x 8.01 | 8.17 | kit: LOD0 <= 12k | 3,620 / 1,628 / 650 | concrete, galvanized_steel, copper, painted_steel_grey, glass, brushed_steel, black_plastic |
| `kit.junction_box_stand` | `recipes/kit/junction_box_stand.py` | 1.00 x 0.63 x 1.83 | 2.18 | kit: LOD0 <= 12k | 3,852 / 1,732 / 692 | concrete, galvanized_steel, brushed_steel, black_plastic, copper |
| `kit.local_control_station` | `recipes/kit/local_control_station.py` | 0.62 x 0.48 x 1.54 | 1.73 | kit: LOD0 <= 12k | 4,744 / 2,133 / 852 | concrete, galvanized_steel, brushed_steel, black_plastic, painted_steel_green, painted_steel_red, painted_steel_yellow, emissive_white |
| `kit.manhole_cover_800` | `recipes/kit/manhole_cover_800.py` | 1.28 x 1.28 x 0.16 | 1.82 | kit: LOD0 <= 12k | 5,304 / 2,386 / 954 | concrete, painted_steel_grey, black_plastic |
| `kit.pipe_sleeper_3m` | `recipes/kit/pipe_sleeper_3m.py` | 3.00 x 0.41 x 0.40 | 3.05 | kit: LOD0 <= 12k | 1,084 / 486 / 194 | concrete, galvanized_steel, painted_steel_grey, black_plastic |
| `kit.platform_stair_small` | `recipes/kit/platform_stair_small.py` | 3.33 x 1.75 x 2.37 | 4.45 | kit: LOD0 <= 12k | 9,224 / 4,150 / 1,660 | galvanized_steel, steel_grating, concrete, painted_steel_yellow |
| `kit.safety_bollard` | `recipes/kit/safety_bollard.py` | 0.52 x 0.52 x 1.05 | 1.28 | kit: LOD0 <= 12k | 2,866 / 1,289 / 514 | concrete, painted_steel_yellow, galvanized_steel, black_plastic |
| `kit.wind_sock_mast` | `recipes/kit/wind_sock_mast.py` | 3.02 x 0.60 x 5.88 | 6.63 | kit: LOD0 <= 12k | 4,402 / 1,980 / 791 | concrete, galvanized_steel, black_plastic, painted_steel_red, painted_steel |


### Orientation and design notes per hero asset

- **adnoc.pump_skid_p14** (Transfer pump P-14).
  - Shaft along X, pump at -X (axial DN200 suction faces -X), motor at +X, operator side +Y.
  - Pump: API OH2-style volute (spiral sweep + top centreline discharge throat), centreline feet on pedestals,
    seal chamber with API plan 11 flush tube, bearing lantern with visible shaft, oiler and sight glass.
  - Motor: IEC 315 TEFC (fins, fan cowl grille, terminal box with glands, eye bolts, jacking screws, shims).
  - Spacer coupling under a yellow guard.
  - Baseplate: channel frame, drip rim and sump, anchor lugs with gussets. It sits on grout and a chamfered
    plinth.
  - Suction: DN250 from a grade sleeve, gate valve, gauge, eccentric reducer.
  - Discharge: DN150 up, back, check valve, support, gate valve, down to grade.
  - Baseplate drain through a DN50 gate valve into an open tundish.
  - Motor cable: rigid conduit on a strut post, then flexible conduit into the terminal box.
  - Local start/stop station on a post.
- **adnoc.valve_manifold_v107** (Valve manifold V-107).
  - DN200 header along X on H-post supports bolted to concrete sleepers.
  - Inlet station at -X: grade riser, block gate valve, reducers and a DN150 globe control valve (diaphragm
    actuator, positioner, gauges, filter regulator), with gauges either side.
  - Three DN150 branches to +Y, each with a gate valve and gauge, dropping into grade sleeves.
  - One DN100 spare branch, valved and blinded.
  - DN50 drain and DN25 vent valves, both blinded.
  - Grated access step (0.45 m) along the back with a two-riser stair and a handrail on its back edge.
- **adnoc.pipe_rack_p203** (Transfer gallery P-203).
  - Three W250 portal frames at x = -6, 0, +6.
  - Columns at y = ±2.05 on pedestals with grout, base plates, stiffeners, double-nutted anchors and earth
    straps.
  - Tiers at 4.60 m and 5.60 m (beam tops).
  - **Robot clearance.** Between the columns nothing is below 4.22 m: the lower beams have haunches, and the
    longitudinal struts have gussets instead of low braces. This was checked on the exported mesh.
  - Upper tier: 45° knee braces and plan bracing.
  - Eight lines; three are insulated (aluminium jacket with bands) and sit on T-shoes, guided at the middle
    frame. Bare lines use wear pads and U-bolts.
  - Ladder-type cable tray with cables.
  - Caged ladder outside the -X frame to a 4.95 m landing with rails.
  - Lines end in weld-neck + blind flanges at x = ±7.98 (section tie-ins).
- **adnoc.exchanger_e08** (Heat exchanger E-08 A/B).
  - Two AES-style 30-inch units in series along X.
  - Channel with bolted flat cover and davit at -X, dished rear cover at +X.
  - Girth flanges with 28 studs.
  - Nozzles have curved reinforcing pads.
  - Saddles (web, ribs, wear plate, base plate, anchors, earth strap) on concrete piers.
  - Crossovers under the heads rest on a concrete sleeper.
  - Four risers to grade, each with a guide post, pressure gauge and bimetal thermometer.
  - E-08B is insulated.
- **adnoc.instrument_mast_m01** (Environmental mast).
  - Crossarm along X: ultrasonic anemometer at +X, wind vane at -X.
  - Junction box and gas detectors face +Y; the solar panel faces -Y, tilted 30°.
  - Cables are continuous under band straps.
- **adnoc.robot_dock_d01** (Rover charging dock).
  - The rover reverses along -X; the cabinet and contact arm are at -X.
  - Robot bay is `robot_bay_x_m` in the manifest. The recipe fails if anything within |y| < 0.45 in the bay
    rises above 0.25 m.
  - Contact pads are at z = 0.145 m.
  - Bollards sit at the cabinet corners.

## Civil Defence and Police catalogue heroes (upgrade-in-place)

These eight assets replace the visuals of existing catalogue objects. The integration is
`RemasterScene` upgrades, which use the object's own transform. The rules are:

- **Original mesh frame.** Each mesh is built in the original mesh's local frame, not in the footprint-centred
  convention above:
  - same pivot, same axes (Blender +X = original local +x, Blender +Y = original local +z, Blender +Z = up);
  - z 0 is the original pivot height.
  - **Integrator settings: `offset` [0, 0, 0] and `yaw` = the original object's yaw** (column "yaw" below).
- **Hard limits, checked by the recipe.**
  - The LOD0 bounds stay inside the original mesh's local bounds. The only exception is a 30-50 mm foundation embed
    below z 0, which still keeps the total height within the original height.
  - The bounds class (diagonal < 4.5 / 4.5-9 / 9-30 m) is unchanged.
  - Every face in the 0.3-1.8 m robot-height band stays inside the original footprint rectangle.
  - MAST-S3 uses a stricter rule, because the original is slender: within ±0.45 m of the pole, the size of the
    original base plinth.
- **Scenario facts.** The robot landing and aim points of `ShowcaseV8/Missions/*.json` are converted into each
  asset's frame (`landing_local_m` and `aim_local_m` in the manifest). The inspected feature sits at the aim point.
- **Previews.** Each recipe renders a `robot_view` preview from the landing point at 1.25 m.

Numbers from out/blender manifests (2026-11-28, rebuilt with the V-003 rlib):

| Asset id (catalogue id) | Recipe | yaw | Original bounds x/y/z (m) | New size x/y/z (m) | Diag (m) | Triangles LOD0 / LOD1 / LOD2 | UV stretch LOD0 |
|---|---|---|---|---|---|---|---|
| `cd.hydrant_h3` (HYDRANT-H3) | `civildefence/hydrant_h3.py` | 0 | 0.945 x 0.96 x 1.73 | 0.934 x 0.934 x 1.70 | 2.15 | 42,708 / 19,217 / 7,687 | 0.19 % |
| `cd.generator_g02` (GEN-G02) | `civildefence/generator_g02.py` | 0 | 3.25 x 1.955 x 2.28 (diag 4.42) | 3.23 x 1.94 x 2.24 | **4.384** | 40,724 / 18,325 / 7,329 | 0 % |
| `cd.scba_rack_r2` (SCBA-R2) | `civildefence/scba_rack_r2.py` | 0 | 4.75 x 1.22 x 2.695 | 4.72 x 1.17 x 2.68 | 5.55 | 90,624 / 40,779 / 16,312 | 0 % |
| `cd.hose_trolley_h4` (HOSE-H4) | `civildefence/hose_trolley_h4.py` | -13 | 1.46 x 1.064 x 1.22 (local) | 1.30 x 1.06 x 1.10 | 2.00 | 54,430 / 24,492 / 9,796 | 0.08 % |
| `cd.training_tower_t2` (TOWER-T2) | `civildefence/training_tower_t2.py` | 0 | 10.45 x 7.83 x 18.06 | 10.36 x 7.76 x 18.04 | 22.20 | 75,012 / 33,755 / 13,502 | 0 % |
| `po.cordon_barrier_b02` (BARRIER-ZONE-02) | `police/cordon_barrier_b02.py` | 0 | 3.2 x 0.95 x 1.48 | 3.18 x 0.52 x 1.47 | 3.55 | 50,560 / 22,752 / 9,100 | 0 % |
| `po.ev_charger_e3` (CHARGE-E3) | `police/ev_charger_e3.py` | -90 | 1.152 x 0.82 x 2.28 (local) | 1.14 x 0.81 x 2.20 | 2.60 | 42,366 / 19,064 / 7,624 | 0 % |
| `po.lighting_mast_s3` (MAST-S3) | `police/lighting_mast_s3.py` | 90 | 3.81 x 1.26 x 6.9 (local) | 3.76 x 1.12 x 6.87 | 7.91 | 40,258 / 18,116 / 7,246 | 0 % |

### Orientation and design notes (scene axes: +x east, +z north)

- **cd.hydrant_h3** (pillar hydrant, red body, yellow bonnet and caps).
  - West (-X) faces the robot. That side has the 65 mm outlet, the 100 mm gauge, the pressure transmitter and the ID
    plate.
  - The second 65 mm outlet faces east (+X). The 100 mm Storz pumper faces south (-Y, towards HydrantTag).
  - Three DN100 guard bollards stand on the collar corners. The NE corner has a marker post with an "H" plate facing
    south-west, and a telemetry cabinet (the "cabinet reference") with an antenna.
- **cd.generator_g02** (canopied standby set on a sub-base tank and plinth).
  - The radiator and engine end is **west (-X)**: the discharge louvre, the battery access hatch (the aim point) and the
    **amber exercise lamp**. An amber roof beacon sits at the SW corner.
  - The fire FX point (local -1.13, 0.08, 1.11) is inside the radiator end.
  - South (-Y) carries the control panel window, the emergency stop and the cable gland box, with cables into plinth
    ducts. East (+X) carries the inlet louvre and the blank S-C18 sign board.
  - The exhaust outlet with its rain cap stays on the roof, below 2.22 m. The diagonal is 4.384 m, against the 4.5 m
    limit.
- **cd.scba_rack_r2** (wall-type readiness rack, free-standing in bay 3).
  - The rack **faces south (-Y)**, towards the bay door and the robot.
  - It holds 8 SCBA sets on the back board, 8 masks on hooks, 8 helmets on the shelf, a blank readiness header and
    16 spare cylinders, valves out, in the lower cradles.
- **cd.hose_trolley_h4** (twin-reel hose trolley).
  - The wheels are at -X and the handle and branch pipes at +X. The reel shaft runs along Y.
  - Place it with **yaw -13**, the object's own yaw. The -Y side (reel flange, lock plunger, ID plate) is the side the
    robot sees.
- **cd.training_tower_t2** (5-storey RC drill tower). The pivot is the original pivot, not the footprint centre.
  - South (-Y) has the window columns at the original positions, with rescue ledges and steel shutters (open, closed
    or none, varying by floor). It also has the blank S-C07 board between the floor-3 windows and the training-beacon
    supply box beside the ground-floor west window (the aim point).
  - West (-X) has the dry riser with its breeching inlet and landing valves.
  - East (+X) has the external stair: four straight flights in the outer lane and walkway balconies at every floor,
    with a caged ladder to the roof.
  - North (+Y) has louvred vents and a downpipe. The beacon is on the SW column below the parapet top. Nothing is above
    18.01 m.
- **po.cordon_barrier_b02** (two interlocked water-filled barriers with barricade panels).
  - The barrier line runs along X (across the street). The red unit is west and the white unit east.
  - The south face (-Y, robot side) has the solar beacon and its battery box at x +0.57 (the aim point). A second
    beacon faces north on the red unit.
  - CordonTag (B-02) stays a separate object.
- **po.ev_charger_e3** (dual-outlet DC charging pedestal). Place it with **yaw -90**.
  - The user face is **+Y, which is scene west, towards the road and the robot**. It carries the display, RFID, two
    holstered connectors with cables, the emergency stop, the robot docking module on the pad and both bollards.
  - **The original had its screen on -Y, facing the plots.** It is turned to the road on purpose, because the robot
    aims at the +Y face.
  - The service door is on -Y.
- **po.lighting_mast_s3** (twin-arm solar LED column). Place it with **yaw 90**.
  - The arms run along X, which is scene north-south. The solar panel tilts towards +X, scene south.
  - The hand-hole door, ID plate, battery box (the aim point, 1.86-2.36 m), CCTV camera and sensor pod face **+Y,
    which is scene east, the carriageway and the robot side**.

## Known limitations

- **Workbench previews are not evidence.** Real acceptance needs Unity captures with the URP library
  materials.
- **No text anywhere.** Nameplates, signs and LCS legends are blank plates or abstract pictograms. Text needs
  a shaping-capable sign texture pipeline.
- **The pipe rack is a cut section.** Lines end in blind flanges at the section ends.
  - The upper tier beams top out at 5.60 m, not 6.0 m, so top-tier pipes, ladder stiles and landing rails
    stay inside the hard 6.1 m box. That box includes the 0.05 m embed.
  - Tier spacing is therefore only 1.0 m.
  - The ladder landing is at 4.95 m beside the upper tier, not on top of it.
- **E-08 has no channel-head platform** (it was optional).
- **V-107 "sleepers"** are short sleeper blocks under each support rather than continuous sleepers.
- **Valves are generic.** They are not tied to a manufacturer. Stems have no threads, and yokes are simple
  bars.
- **Weld seams, insulation and bands are simplified.** Pipe weld beads appear only at elbows and reducers.
  Insulation jackets have no seam overlaps. Bands are plain rings.
- **Kit pieces.** Details are in the per-asset notes of each recipe. In short:
  - cable tray: cables are cut flush at the tray ends (it is meant to be chained);
  - drain grate: end walls show a seam when chained;
  - safety bollard: bands are black, not reflective;
  - floodlights and windsock: lenses are glass, not emissive;
  - windsock: the sock is rigid.
- **Bounding-box floating check.** The check is lenient for diagonal parts, so previews were also reviewed by
  eye for every asset.
- **Civil Defence and Police heroes.**
  - Amber lamps and beacons use the `painted_steel_yellow` lens with a small `emissive_white` core. The library has
    no amber emissive material.
  - The steel shutters, rails and grating rely on the Unity `steel_grating` cut-out for the see-through look; the
    Workbench previews show them solid.
  - The drill tower has no soot staining. Use Unity decals (`dirt_decal`) above the south openings.
  - The tower walls are flat rendered blockwork. Close up, their detail depends on the `plaster_render` texture.
  - Glass (displays, visors, solar cells) previews opaque. The cells and displays behind it are modelled.
  - The hose trolley's tread lugs touch 2 mm into the ground.
  - The barrier is narrower (0.52 m) than the original 0.95 m block. It stays inside the footprint but fills less of it.
  - The barrier recipe has no plain variant for the two neighbouring barriers yet.
  - Sign boards (S-C07, S-C18, S-P11), the hydrant "H" plate and the labels are blank or abstract, for the signage
    pipeline.


## People (upgrade-in-place, MakeHuman CC0 + procedural PPE, 2026-11-28)

Recipes in `recipes/people/` (helper `_peoplelib.py`). Build: `recipes/people/build_people.sh <out>` (texture sets first,
then the three recipes, one low-priority Blender at a time). The people are **not** in `build_all.sh`.

- **Sources.** CC0 MakeHuman data in `RemasterPipeline/people/src/` (hm08 base mesh, macro targets, default skeleton and
  weights, eyes, garments `male_casualsuit03/05`, boots `shoes03`, skins), recorded in `docs/uae-remaster/licences.md`.
  Meshes come in through Blender's OBJ importer; targets, proxy fitting, skeleton and weights are parsed as numbers.
- **Pipeline.** Macro morph (male, age/muscle/weight per character) -> garments, boots and eyes fitted with the mhclo
  reference-vertex method -> rest-pose edits (hi-vis vest shell over the shirt, bisect-cut reflective bands, inflated
  glove hands) -> skeleton from the joint helpers, skin weights (garments inherit the body weights) -> relaxed pose with
  Blender's armature modifier, baked; **no armature is exported** -> hidden skin and helpers removed -> normalised in the
  original mesh frame -> rigid PPE (hard hat, rescue helmet with draped chin strap, peaked cap, wrap spectacles, tablet,
  radio, breathing apparatus) on head/hand/body-surface frames -> `parts.finish(envelope=, footprint=)`.
- **Frame.** Original mesh frame (Blender +X = local x, +Y = local z, +Z up, pivot = original pivot). The figures face
  **-Y** like the originals. Integrator: offset [0, 0, 0], yaw = the object's own yaw. Envelope = original bounds + 0.05 m
  in x/y, z 0..1.82 (feet on z 0); the robot-band footprint is the same rectangle.
- **UVs.** MakeHuman 0..1 UVs on skin, eyes and garments (their texture sets have `tile_size_m` 1); metric box UVs on
  everything added here (vest, bands, gloves, boots, PPE).
- **Materials.** New sets from `tools/make_textures.py` in `RemasterPipeline/out/materials/<id>/` (BaseColor, Normal,
  MetallicSmoothness with R metallic / G occlusion / A smoothness, json with licence): `skin_medium_a`, `skin_tan_a`,
  `skin_brown_a`, `eye_brown`, `fabric_coverall_blue`, `fabric_navy_rescue`, `fabric_police_khaki`, `fabric_police_navy`,
  `fabric_hivis_yellow`, `fabric_reflective_silver`, `fabric_glove_grey`, `fabric_cap_white`. Library slots used:
  `black_plastic`, `rubber`, `glass`, `brushed_steel`, `painted_steel_yellow`, `car_paint_white` (hard hat),
  `car_paint_red` (rescue helmet).
- **Previews.** `<id>_full_front`, `_robot_4m` (1.25 m camera, 4 m), `_full_back`, `_close_head`, `_close_torso`; the
  `_tex_*` versions show the BaseColor textures (Workbench, development aid only, not evidence).

| Asset id (objects) | Recipe | Original bounds x/y/z (m) | New size x/y/z (m) | Triangles LOD0 / LOD1 / LOD2 | UV stretch LOD0 |
|---|---|---|---|---|---|
| `people.technician_adnoc` (ProcessTechnician x2) | `people/technician_adnoc.py` | 0.661 x 0.412 x 1.815 | 0.573 x 0.407 x 1.778 | 32,046 / 14,419 / 5,768 | 0.10 % |
| `people.rescue_specialist` (RescueSpecialist x2) | `people/rescue_specialist.py` | 0.640 x 0.523 x 1.815 | 0.598 x 0.608 x 1.780 | 33,090 / 14,889 / 5,955 | 0.67 % |
| `people.traffic_officer` (TrafficOfficer x2) | `people/traffic_officer.py` | 0.661 x 0.412 x 1.815 | 0.581 x 0.406 x 1.763 | 27,362 / 12,311 / 4,924 | 0.21 % |

Known limitations: static relaxed poses (LBS skinning; slight shoulder/armpit compression under the sleeves); faces are
the neutral MakeHuman face (no expression, no beard, no eyebrow cards; painted stubble/hairline only, mostly under the
headwear); shirts are worn untucked; the vest is a single-sided shell (no thickness); straps are round sweeps; Unity Lit
cannot show retro-reflection of the tape. Rescue y size 0.608 m includes the breathing apparatus (inside the original
0.523 m + 2 x 0.05 m).
