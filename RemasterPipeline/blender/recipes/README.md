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

`build_all.sh` runs `test_lib.py` (calibration cube + library test) and then every `recipes/adnoc/*.py` and
`recipes/kit/*.py` recipe, each in a fresh background Blender. The Blenders run strictly sequentially at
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
