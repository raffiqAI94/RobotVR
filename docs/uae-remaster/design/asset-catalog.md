# Asset catalogue: merged, de-duplicated (P1 design)

This is the single asset list for all three sites. Shared kits come first: industrial, architecture, urban, vegetation, vehicles, people, then ground, terrain and decals, signage, context and sky, and props. The site documents (`adnoc-zones.md`, `civildefence-zones.md`, `police-zones.md`) say where each instance goes; this file says what to build.

**★ P3** marks the **ADNOC benchmark subset**. It is built first, in the order of §11.

## 0. Conventions

**Ids.**
- Format: `kit.family.name` in lowercase.
- A `#XXX` suffix marks the hero variant used for a catalogue id. It is upgraded in place on the existing GameObject.
- Scenery instances are named `<asset id>__<n>`, all lowercase. They therefore never match the runtime keywords, which are case-sensitive: `Technician`, `Specialist`, `Officer`, `Sedan`, `Fire_Engine`, `PATROL-UNIT`, `RESCUE-UNIT`, `GaugeReadout`.

**Units and pivots.**
- Metres, +Y up in Unity; the pivot is at the ground contact, centred.
- Dimensions are L × W × H. For replacements they are the **original world envelope**, so the new asset must fit inside it (§2.1 D rule 2 of each site doc).
- Each asset carries a 1 m calibration check in its manifest.

**Materials.**
- Ids from `TatweerXR_UAE_Remaster_Kit/specs/materials.json`: `asphalt`, `concrete`, `sandstone`, `pavers`, `galvanized_steel`, `brushed_steel`, `painted_steel`, `rubber`, `glass`, `desert_sand`, `road_paint`, `vegetation`, `gravel`.
- *Italic* ids are additions beyond `materials.json`. Some already exist in the P2 material library (`RemasterPipeline/materials/recipes.json`, commit `832a340`); the others are still to be made.

| Design id | Library id | State |
|---|---|---|
| *render_plaster* | `plaster_render` | exists |
| *aluminium* | `aluminium_cladding` | exists |
| *epoxy_floor* | `epoxy_floor` | exists. The scenario asks for epoxy floor in Civil Defence (bay floors); `materials.json` has no such id. |
| *bark* | `palm_bark` | exists for palms; **ghaf bark is still needed** |
| decals | `oil_stain`, `sand_drift_decal`, `cracked_asphalt_patch`, `dirt_decal` | exist |
| painted and grating steel | `rusty_steel`, `steel_grating`, `concrete_kerb`, `painted_steel_*` colour variants | exist (the variants are used by the P2 pump recipe) |
| *fabric*, *grp*, *sign_face*, *car_paint*, *textile*, *skin*, *timber_composite*, *emissive_lens* | — | **still to be made** |

**LOD tiers.**

| Tier | Distances | Notes |
|---|---|---|
| **H** (hero) | LOD0 ≤ 15 m, LOD1 15–40 m (≈ 40 %), LOD2 40–120 m (≈ 10 %); small parts culled beyond 120 m | Bolts and features ≥ 2 cm are geometry in LOD0, because at 13 px/° a 3 cm bolt head is about 2 px at 10 m. Labels at 1024 px/m, surfaces at 512 px/m. |
| **M** (mid) | LOD0 ≤ 30 m, LOD1 30–100 m, LOD2 100–300 m, impostor beyond 300 m | 256 px/m |
| **B** (background) | a single ≤ 8 k-triangle mesh or an impostor | atlas material |
| **F** (flat) | no LOD | tiling plus detail maps; decals fade at 60 m |
| **V** (vegetation) | LOD0 cards, LOD1 reduced cards, billboard beyond 80 m | |

**Collision.**
- **existing:** the original object keeps its collider as the proxy; the visual has none.
- **box:** a new simple box collider, only for new solid walls or buildings near routes (vision line of sight).
- **none:** no collider.

**Priority.**
- **P3**: the ADNOC benchmark (★).
- **P4-A**: rest of ADNOC. **P4-C**: Civil Defence. **P4-P**: Police.
- Within each P4 block, backgrounds and non-walkable areas come first.

**Count column.** Instances per site as ADNOC / Civil Defence / Police. "est." marks estimates for kit pieces generated along routes.

**Blender feasibility** (realistic for deterministic Blender Python):

| Rating | Asset types | Source |
|---|---|---|
| **high** | Revolved and extruded hard-surface: pipes, flanges, valves, vessels, steel, grating, kerbs, roads, buildings from modules, terrain, signs | procedural |
| **med** | Palms, ghaf trees (branching and cards), pumps and motors, vehicles at mid distance | procedural |
| **low** | Hero vehicles and people | needs an approved CC0 or MakeHuman (CC0 output) source |

## 1. Industrial kit (`ind.*`, `rob.*`)

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `ind.pipe.run` | straight pipe along a polyline (recipe) | OD DN50 0.0603 · DN80 0.0889 · DN100 0.1143 · DN150 0.1683 · DN200 0.2191 · DN300 0.3239 · DN450 0.457 | painted_steel, *aluminium* | bare painted (grey, green, yellow, red, white); insulated +50/75 mm with aluminium jacket, bands every 1.0 m and seam overlaps | H/M (32/16/8 ring segments) | none | ★ P3 | est. 1500 m (P3 120 m) / 0 / 0 | high. Curve → bevel; jacket bands via array. Routes are taken from the site doc links. |
| `ind.pipe.elbow90_lr`, `ind.pipe.elbow45_lr` | 1.5D long-radius elbows | centreline R: DN100 0.152 · DN150 0.229 · DN200 0.305 · DN300 0.457 · DN450 0.686 | painted_steel, *aluminium* | bare / insulated | H/M | none | ★ P3 | est. 400 (P3 40) / 0 / 0 | high (torus segment, weld bead rings) |
| `ind.pipe.tee_equal`, `ind.pipe.reducer_conc` | fittings | DN100–300 | painted_steel | — | H/M | none | ★ P3 | est. 120 / 60 | high |
| `ind.pipe.flange_wn_cl300` | weld-neck flange pair + gasket + studs and nuts | DN50 Ø0.165, 8×M16 · DN100 Ø0.255, 8×M20 · DN150 Ø0.320, 12×M20 · DN200 Ø0.380, 12×M22 · DN300 Ø0.520, 16×M30 | painted_steel, galvanized_steel | blind flange; spectacle blind | H (bolts geometry ≤ 15 m) | none | ★ P3 | est. 700 pairs (P3 70) | high. Bolt circle array; 2–3 threads proud. |
| `ind.pipe.support_shoe`, `…guide`, `…ubolt`, `…saddle_clamp` | pipe supports | shoe 0.30 × 0.15 h | painted_steel, galvanized_steel | — | H/M | none | ★ P3 | est. 600 | high |
| `ind.pipe.small_bore_vent_drain` | ¾" vent/drain with ball valve and plug | 0.15–0.3 | brushed_steel | — | H | none | ★ P3 | est. 150 | high |
| `ind.valve.gate_rs` | rising-stem gate valve | DN100: F2F 0.305, h 0.95 · **DN150 cl300: F2F 0.403, h 1.15, handwheel Ø0.40** · DN200: F2F 0.419, h 1.45, Ø0.50 | painted_steel (body grey, handwheel red), brushed_steel stem | open / closed stem height | H | none | ★ P3 | est. 60 (P3 4) | high |
| `ind.valve.globe`, `…ball_lever`, `…check_swing`, `…control_globe`, `…psv`, `…butterfly_gear` | other valves | DN15–300; control valve actuator Ø0.40 | painted_steel, brushed_steel | — | H/M | none | ★ P3 (control, check) / P4-A | est. 120 | high |
| `ind.instr.gauge_dial_100` | dial pressure gauge on siphon + block valve | Ø0.10 dial | glass, brushed_steel | needle set per use (V-107: **4.2 bar**) | H | none | ★ P3 | est. 40 | high; dial face is a texture |
| `ind.instr.transmitter_pressure`, `…_dp`, `…temp_tw` | transmitters, 5-valve manifold, thermowell head | ≈ 0.25 × 0.15 × 0.30 | painted_steel (housing), brushed_steel | — | H | none | ★ P3 | est. 40 | high |
| `ind.instr.stand_2in` | 2" instrument stand | 1.2 h, base 0.30 × 0.30 + 4 anchors | galvanized_steel | — | H | none | ★ P3 | est. 30 | high |
| `ind.instr.tubing` | 12 mm SS tubing runs (recipe) | bend R 0.04, clips every 1 m | brushed_steel | — | H | none | ★ P3 | est. 80 m | high |
| `ind.instr.junction_box_ex`, `ind.instr.local_control_station` | field boxes | 0.40 × 0.30 × 0.20; LCS 0.25 × 0.15 × 0.35 | painted_steel | — | H | none | ★ P3 | est. 30 | high |
| `ind.instr.env_monitor_mast#M01` | environmental / gas mast (catalogue `MET-M01`) | envelope 1.54 × 0.72 × 2.05 | galvanized_steel, painted_steel, glass | — | H | existing | ★ P3 | 1 / 0 / 0 | high. Wind head, radiation shield, 2 gas heads, JB, PV panel facing −z at 25°. |
| `ind.pump.package_oh2` (`#P14`) | centrifugal pump + motor skid | envelope 6.65 L × 3.5 W × 2.92 H incl. 0.3 plinth; motor frame 280 (Ø0.56 × 1.1) | painted_steel (pump blue-grey, motor), galvanized_steel guard, concrete, rubber | `#P14` hero (weathered, oil streak), P15 standby (clean), B/C (45/90 kW motors) | H | existing | ★ P3 (P14, P15) / P4-A | 6 / 0 / 0 | med–high (volute by lofted spiral; fins by array). **Seal at the south end** (FX point). |
| `ind.skid.valve_manifold#V107` | valve manifold skid (catalogue) | envelope 6.2 × 3.6 × 3.4 | painted_steel, galvanized_steel, concrete | — | H | existing | ★ P3 | 1 / 0 / 0 | high. 2 × DN150 gate valves, control valve, headers, grating platform + stair, LCP cabinet. |
| `ind.hx.shell_tube_pair_9m` (`#E08`) | 2 shell-and-tube exchangers on saddles | envelope 9.4 × 3.82 × 2.61; shells Ø0.9 × 7.5 | painted_steel, *aluminium* (insulated shell), concrete | `#E08` hero; insulated / bare | H (E08) / M | existing | ★ P3 (E08) / P4-A | 9 / 0 / 0 | high. Channel covers with 24 bolts, davit, nozzles. **E08 bounds diagonal must stay > 9.** |
| `ind.cooler.air_fin_fan_11m` | air-cooled exchanger | 11.3 × 5.3 × 4.12; 4 fans Ø3.0 | galvanized_steel, painted_steel | — | M (H for the (11,−2) unit) | existing | ★ P3 (1) / P4-A | 7 / 0 / 0 | high. Fin bundles as normal map; headers, plug boxes, walkway. |
| `ind.vessel.horizontal_drum_11m` | horizontal drum on saddles | 11.3 × 2.47 × 3.75; Ø2.2 × 10 m T/T, 2:1 heads | painted_steel (white), *aluminium* | painted / insulated | M (H for P3 pair) | existing | ★ P3 (2) / P4-A | 24 / 0 / 0 | high. Manway with davit, PSV, level gauge, ladder. Saddles at the original saddle positions. |
| `ind.vessel.sphere_6m` | pressure sphere | Ø6.0 on 6 legs, h 7.55 | painted_steel (white), concrete fireproofing | — | M | existing | P4-A | 5 / 0 / 0 | high |
| `ind.tank.floating_roof_15m` (`#T101`) | storage tank | Ø15.4 × 8.5 | painted_steel (ivory), galvanized_steel | `#T101`: spiral stair foot WSW + plate "T-101" | M (H for T101) | existing | P4-A (T101 first) | 8 / 0 / 0 | high. Shell courses, wind girder, rolling ladder, foam chambers. |
| `ind.column.fractionator` | distillation column with platforms | Ø3.6–8.2, h 20 / 26 / 34 / 43 (4 variants matched to the instance scales) | painted_steel, *aluminium*, concrete | 4 heights | M/B | existing | P4-A | 8 / 0 / 0 | high. Caged ladders, platforms every 5–7 m, davit. |
| `ind.heater.fired_box_14m` | fired heater with stack | 7.07 × 10.4 × 14.52 | painted_steel, concrete | — | M/B | existing | P4-A | 5 / 0 / 0 | high |
| `ind.compressor.package_14m` | compressor under a shelter | 14.0 × 7.2 × 9.26 | painted_steel, galvanized_steel | — | M | existing | P4-A | 4 / 0 / 0 | high |
| `ind.structure.process_deck_3lvl` | 3-level steel structure with equipment | 15.2 × 8.0 × 13.68 | galvanized_steel, painted_steel | — | M | existing | P4-A | 2 / 0 / 0 | high |
| `ind.rack.gallery_16m` (`#P203`) | 2-tier pipe rack module | 16.08 × 4.75 × 6.08 | painted_steel, concrete fireproofing to tier 1, galvanized_steel | A/B/C pipe loadouts; `#P203` with support stencil | M (H for P203 + 2 neighbours) | existing | ★ P3 (3) / P4-A | 23 / 0 / 0 | high. **Columns at the original positions.** Cable tier on outriggers. |
| `ind.manifold.header_station_11m` | low header station with valves | 11.04 × 4.3 × 4.49 | painted_steel | — | M (H for (0,−18.3)) | none (original has none) | ★ P3 (1) / P4-A | 21 / 0 / 0 | high. Low pipes stay inside the footprint. |
| `ind.flare.derrick_50m` + `ind.flare.ko_drum` | flare derrick and knock-out drum | 5.53 × 5.53 × 50.37; KO drum Ø2.5 × 8 | painted_steel, galvanized_steel | — | B | none | P4-A | 1+1 / 0 / 0 | high. **Tip within ±0.5 m of `Stack plume` (40, 50.3, 93).** |
| `ind.gantry.road_sign_10m` | sign gantry over a road | 10.17 × 1.26 × 6.43 | galvanized_steel, *sign_face* | — | M | existing | P4-A | 1 / 0 / 0 | high. Legs at the original leg positions. |
| `ind.cabinet.rtu_sunshade` | RTU/telemetry cabinet on a plinth with a sunshade | 2.16 × 0.96 × 2.17 | painted_steel, concrete | — | H/M | existing | ★ P3 (3) / P4-A | 8 / 0 / 0 | high |
| `ind.cabinet.control_2door` | **kit hero: control cabinet** | 1.2 × 0.5 × 2.0 + sunshade 1.5 × 0.9 | painted_steel (RAL 7035), brushed_steel | — | H | none | ★ P3 (1, in V107) / P4 | 3 / 0 / 0 | high |
| `ind.platform.grating_access` | **kit hero: steel grated access platform** (parametric) | deck 1.2–3.0 × 1.0–2.0; handrail 1.1 (Ø42 top rail, knee rail, 0.10 toe board); stair 45°, w 0.8 | galvanized_steel | platform / stair / ladder | H | none | ★ P3 | est. 30 (parts) | high |
| `ind.grating.panel` | serrated grating | 1 × 6 (30×5 bars at 30, cross bars at 100) | galvanized_steel | geometry (hero) / normal map | H/M | none | ★ P3 | parts | high |
| `ind.access.ladder_cage`, `ind.access.stair_flight` | access | parametric | galvanized_steel | — | H/M | none | ★ P3 | parts | high |
| `ind.found.plinth`, `…pier_rack`, `…saddle_pier` | **kit hero: concrete foundation** | plinth parametric (chamfer 0.025, grout 0.04, M24 anchors with double nuts); pier 0.8 × 0.8 × 0.3 + base plate 0.45 × 0.45 × 0.025 | concrete, galvanized_steel | — | H | none | ★ P3 | est. 150 | high |
| `ind.cable.tray_ladder`, `ind.cable.conduit_25` | cable ladder tray 300/600 + conduit | rails 0.10 high, rungs at 0.30 | galvanized_steel, rubber (cables) | straight, bend, tee, riser | H/M | none | ★ P3 | est. 400 m (P3 60 m) | high |
| `ind.elec.substation_compact` | substation compound | transformer 2.4 × 1.8 × 2.6; RMU 2.0 × 1.0 × 1.8; switch room 12 × 4 × 3.5 | painted_steel, concrete, gravel, galvanized_steel | — | M | none | P4-A | 1 / 0 / 0 | high |
| `ind.elec.panel_board` | **kit hero (CD): electrical panel** | 1.0 × 0.3 × 1.8, wall-mounted | painted_steel | — | H | none | P4-C | 0 / 3 / 0 | high |
| `ind.fire.sprinkler_branch` | **kit hero (CD): sprinkler branch with supports** (recipe) | DN25–50 branches, DN100 main; heads every 3 m; M10 drop rods + clevis hangers; riser with alarm valve | painted_steel (red), brushed_steel | pendant / upright | H | none | P4-C | 0 / est. 120 m + 1 riser / 0 | high |
| `ind.hvac.duct_assembly` | **kit hero (CD): HVAC duct assembly** | rectangular 0.6 × 0.4 and spiral Ø0.4; flanged joints; hangers; flexible connectors; diffusers | galvanized_steel | — | H | none | P4-C | 0 / est. 35 m + 8 diffusers / 0 | high |
| `ind.hvac.exhaust_extraction_rail` | vehicle exhaust extraction | 15 m rail + balancer + hose drop | galvanized_steel, rubber | — | H | none | P4-C | 0 / 4 / 0 | high |
| `ind.safety.windsock` | windsock mast | 6 m mast + 0.9 m cone (static) | galvanized_steel, *fabric* | — | M | none | P4-A | 2 / 0 / 0 | high |
| `ind.laydown.pipe_spool_rack`, `…cable_drum`, `…pallet_bags`, `…container_20ft` | laydown items | drum Ø1.6 × 1.1; container 6.06 × 2.44 × 2.59 | painted_steel, *timber_composite* | — | M | none | P4-A | ≈ 12 / 0 / 0 | high |
| `ind.safety.eyewash_shower`, `…fire_monitor`, `…extinguisher_stand` | free-standing safety items | ≈ 1 × 1 × 2.4 | painted_steel | — | H | — | **needs approval** (walkable) | 0 (3 if approved) | high |
| `rob.dock.service_cradle` (`#D01`) | robot charging cradle | envelope 2.17 × 1.21 × 0.86 | painted_steel, brushed_steel, *emissive_lens* | `#D01` | H | existing | ★ P3 (D01) / P4-C | 1 / 1 / 0 | high. The rover rest surface is kept. |

## 2. Architecture kit (`arch.*`)

Facade modules use a **3.6 m bay grid**, with storeys of 3.6–4.2 m (commercial ground floor 4.5 m). Buildings are assembled from modules fitted to the original footprints.

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `arch.facade.curtainwall_bay` | curtain-wall bay with vertical fins | 3.6 × 4.0; mullions 0.06 × 0.20; fins 0.6 deep | glass, *aluminium* | fins / no fins; spandrel colours | M | none | P4-A/P | est. 60 / 0 / 600 bays | high |
| `arch.facade.punched_stone_bay` | stone or GRC panel with deep window reveal | 3.6 × 3.6–4.2; reveal 0.30; window 1.8 × 2.2 | sandstone, glass, *aluminium* | 3 tones (sand, cream, pale grey) | M | none | P4 | est. 80 / 60 / 500 | high |
| `arch.facade.residential_balcony_bay` | recessed balcony with geometric screen and AC niche | 3.6 × 3.4, balcony depth 1.5 | *render_plaster*, *aluminium*, glass | loggia / projecting | M | none | P4-P | 0 / 0 / est. 400 | high |
| `arch.facade.retail_ground_bay` | shopfront with signage band and canopy | 3.6 × 4.5; band 0.8; canopy 1.5 | glass, *aluminium*, *sign_face* | open / shutter | M (H on the boulevard) | none | P4-C/P | 0 / 12 / 80 | high |
| `arch.facade.industrial_cladding` | trapezoidal sheet with flashings and louvres | 1 m panels | painted_steel | 3 colours | M | none | P4-A/C | est. 400 m² / 100 m² / 0 | high |
| `arch.facade.geometric_screen` | laser-cut screen panel (restrained geometric) | 1.2 × 3.0 | *aluminium* | 2 patterns | M | none | P4 | est. 10 / 10 / 60 | high (boolean pattern from a 2D tile) |
| `arch.facade.render_plain` | pale render with control joints | parametric | *render_plaster* | 3 tones | M | none | P4 | parts | high |
| `arch.roof.parapet_coping`, `…hvac_screen`, `…packaged_unit`, `…water_tank_grp`, `…stair_head`, `…gravel_finish` | roofscape kit | screen h 1.8; unit 3.0 × 1.5 × 1.2; GRP tank 2 × 2 × 2 | concrete, painted_steel, *grp*, gravel | — | M/B | none | P4 | est. 20 / 15 / 120 | high |
| `arch.entrance.canopy_cantilever` | covered entrance | 4–8 wide × 2.5–3.0 projection, slab edge 0.3, soffit lights | concrete, *aluminium*, *emissive_lens* | — | M/H | none | P4 | 1 / 2 / 3 | high. **No posts on reachable ground.** |
| `arch.door.glazed_double` | entrance door | 2.0 × 2.4 | glass, *aluminium* | — | H/M | none | P4 | parts | high |
| `arch.door.fire_rated_single` | **kit hero (CD): fire-rated door and frame** | leaf 1.0 × 2.1; frame 0.05; vision panel 0.2 × 0.6; closer, push bar | painted_steel, glass | — | H | none | P4-C | 0 / 2 / 0 | high |
| `arch.door.roller_shutter_bay` | **part of the kit hero "vehicle bay assembly"** | opening 4.5 × 5.0; shutter box 0.6 | galvanized_steel, painted_steel | open / half | H | none | P4-C | 0 / 4 / 0 | high |
| `arch.door.service_steel` | service door | 1.0–1.8 × 2.1 | painted_steel | single / double | M | none | P4 | parts | high |
| `arch.hvac.condenser_bank_louvred` | louvred condenser enclosure (`Louvers`) | 3.3 × 1.52 × 2.36 | painted_steel | — | M | none (original had none) | P4 | 8 / 4 / 0 | high |
| `arch.bldg.ops_wing` | admin/civic block, 2 storeys | 15.7 × 11.3 × 8.2 | sandstone, glass, *aluminium* | adnoc_admin, cd_admin, police_civic | M | existing | P4 | 1 / 1 / 2 | high |
| `arch.bldg.control_room` | field control room | 16.5 × 10.4 × 5.7 | concrete, glass, *aluminium* | — | M (H plaza façade) | existing | P4-A | 1 / 0 / 0 | high |
| `arch.bldg.workshop_shed` | steel portal workshop | 16–19 × 9–11 × 6–7 | painted_steel, concrete | closed / open-sided (65,2) | M/B | existing | P4-A | 11 / 0 / 0 | high |
| `arch.bldg.gatehouse`, `arch.canopy.gate_canopy` | main gate buildings | 8 × 5 × 3.5; canopy 14 × 8 × 6.5 | sandstone, painted_steel, glass | — | M | none | P4-A | 1+1 / 0 / 0 | high |
| `arch.bldg.appliance_hall_4bay` | appliance hall, 4 open bays | 37 × 18 × 8.5 | concrete, painted_steel, *epoxy_floor* (bays) | — | H (bays) / M | existing | P4-C | 0 / 1 / 0 | high |
| `arch.canopy.apron_crest_39m` | apron canopy and fascia | envelope 39.3 × 20.5 × 8.7 | painted_steel, *timber_composite* slats, *sign_face* | — | M | existing | P4-C | 0 / 1 / 0 | high |
| `arch.canopy.covered_walk_10m` | covered walkway | 10 × 3.2 × 3.3 | painted_steel, *aluminium* | — | M | existing | P4-C | 0 / 1 / 0 | high. Posts at the original posts. |
| `arch.bldg.equipment_annex` | equipment store | 9.2 × 7.2 × 4.5 | concrete, painted_steel | — | M | existing | P4-C | 0 / 1 / 0 | high |
| `arch.bldg.drill_tower` (`#T2`) | 5-storey drill tower (catalogue `TOWER-T2`) | 10.45 × 7.83 × 18.06 | concrete, painted_steel | — | M/H | existing | P4-C | 0 / 1 / 0 | high. Soot staining, external stair, dry riser. |
| `arch.bldg.commercial_block` | 2–3 storey commercial frontage | 19 × 11 × 7–10 | sandstone, glass, *render_plaster* | 2 variants (one with a basement ramp) | M | existing | P4-C | 0 / 4 / 0 | high |
| `arch.bldg.plant_room` | MEP and fire-pump building | 12 × 20 × 6 | concrete, painted_steel louvres | — | M | box (if within 15 m of a route; it is not) | P4-C | 0 / 1 / 0 | high |
| `arch.parking.underground_portal`, `arch.parking.stair_kiosk` | car-park ramp portal and stair/lift kiosk (non-traversable) | ramp 6 wide at 1:8; kiosk 3 × 3 × 3.2 | concrete, *aluminium*, glass | — | M | none | P4-C | 0 / 1+1 / 0 | high |
| `arch.bldg.public_safety_hq` | civic HQ with colonnade and fins | 18 × 32 × 10.1 | sandstone, glass, *aluminium* | — | M (H east façade) | existing | P4-P | 0 / 0 / 1 | high |
| `arch.bldg.residential_mid` | 5-storey residential block | 14–22 × 12–22 × 14.8–17.8 (fitted per instance) | *render_plaster*, sandstone, glass | a / b / c | M | existing | P4-P | 0 / 0 / 11 | high |
| `arch.bldg.office_mid` | 6-storey office block | 15–18 × 14–18 × 20.4–23.8 (fitted) | glass, *aluminium*, sandstone | a / b / c | M | existing | P4-P | 0 / 0 / 10 | high |
| `arch.shade.mobility_pavilion` | **kit hero (Police): shade structure** | 6.6 × 15.1 × 4.35 | painted_steel, *timber_composite*, *fabric* | — | H/M | existing | P4-P | 0 / 0 / 1 | high |
| `arch.tower.highrise_a/b/c` | contemporary towers | a 47–59 m, b 66–85 m, c 100–180 m (ring) | glass, *aluminium*, sandstone | set-backs, crown screens | B (impostor > 300 m) | none | P4-P | 0 / 0 / 7 + 12–20 ring | high |
| `arch.int.control_room_dressing`, `arch.int.reception_dressing`, `arch.int.ops_room_dressing` | interiors behind glass (≤ 4 m deep from the glazing) | per building | painted_steel, *textile*, *emissive_lens* | — | M | none | P4 | 1 / 1 / 1 | high |

## 3. Urban kit (`urb.*`)

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `urb.road.carriageway_fit` | road surface fitted to the original `UnitTar` footprint (recipe) | as original; top unchanged | asphalt, desert_sand | wear levels | F | existing | ★ P3 (2) / P4 | 19 / 2 / 3 | high. Aggregate detail map, patches, sand drift by vertex mask. |
| `urb.road.junction_fit` | junction surface | 16 × 15 | asphalt | — | F | existing | P4-P | 0 / 0 / 1 | high |
| `urb.marking.decal_set` | road markings | lane line 0.15 (3 m line / 6 m gap); edge 0.20 white; median edge 0.15 yellow; stop 0.40; zebra bars 0.5 × 4.0 at 1.0; hatch 0.3 at 45°; bays 0.10; ghost-island median | road_paint | worn / fresh | F | none | ★ P3 / all | sets: A 67 / C 18 / P 19 source meshes | high (mesh strips 3 mm or decals) |
| `urb.marking.arrow_set` | lane arrows | 1.0 × 2.8 | road_paint | straight, left, right, straight-left | F | none | P4-P | 0 / 0 / 3+ | high |
| `urb.kerb.straight_1m` | precast barrier kerb | 1.0 × 0.15 (section 0.15 × 0.30); upstand 0.15 (A/C) or 0.16 (P) | concrete | plain; black/white painted | M | existing | ★ P3 / all | est. 1800 m (P3 150) / 340 m / 350 m | high |
| `urb.kerb.dropped_1m`, `…transition_1m`, `…radius_r6` | kerb pieces | upstand 0.02; R 6 | concrete | — | M | existing | P4-P | 0 / 0 / ≈ 40 m | high |
| `urb.ramp.curb_ramp_tactile` | **kit hero (Police): curb ramp and pavers** | 1.5 wide, ≤ 1:12, flares 1:10, 0.6 deep blister strip | pavers, concrete | — | H | existing | P4-P | 0 / 0 / 8 | high |
| `urb.paving.sidewalk_fit` | interlock paving fitted to the original sidewalk | 200 × 100 × 80 herringbone, banding, edge restraint, channel | pavers | two-tone | F | existing | P4-P | 0 / 0 / 8 (≈ 3030 m²) | high |
| `urb.paving.tactile_400` | tactile tiles | 0.4 × 0.4 | pavers (yellow, grey) | blister / guidance | F | none | P4-P | sets | high |
| `urb.drain.trench_grate_4m` | trench drain | 4.2 × 0.28 | galvanized_steel, concrete | — | F/H | none | ★ P3 (2) / P4 | 12 / 10 / 0 | high |
| `urb.drain.gully_500`, `urb.manhole.cover_600` | gully and manhole | Ø0.60 | galvanized_steel (ductile-iron look) | — | F | none | P4 | — / — / 3+ | high |
| `urb.treepit.grate_2m` | tree grate | 2.2 × 2.2 | galvanized_steel | — | F | existing | P4-P | 0 / 0 / 16 | high |
| `urb.light.pole_twin_7m` (`#S3`) | **kit hero: streetlight with base** | h 6.9; arm span 3.8; base plate + anchor cover + concrete collar | galvanized_steel, painted_steel, *emissive_lens* | `#S3` with sensor/CCTV pod and battery box | M (H for P3) | existing | ★ P3 (2) / P4 | 11 (+8 highway) / 4 (+8 street) / 10 | high |
| `urb.signal.mast_arm_5m` | traffic signal with mast arm | 4.92 × 0.45 × 6.07 | galvanized_steel, painted_steel | — | M | none (original had none) | P4-P | 0 / 0 / 2 | high |
| `urb.bollard.steel_fixed`, `…route_marker`, `…anti_ram` | bollards | Ø0.168 × 0.95; 0.18–0.23 × 0.58–0.72; Ø0.273 × 1.0 | painted_steel, brushed_steel | — | M | existing / none | ★ P3 (route markers) / P4 | 9 / 11 / 18 | high |
| `urb.barrier.barricade_3m` (`#B02`) | barricade | 3.2 × 0.95 × 1.48 | painted_steel, rubber | `#B02` | H/M | existing | P4-C/P | 0 / 4 / 3 | high |
| `urb.barrier.boom_gate_6m`, `urb.booth.guard` | **kit hero (Police): generic guard booth**, boom gate | booth 2.4 × 2.4 × 3.0; arm 6 m | painted_steel, glass, *grp* | — | M | none | P4-A/P | 2 / 0 / 1+1 | high |
| `urb.fence.palisade_2.4m`, `urb.fence.railing_1.1m`, `urb.wall.boundary_1.8m`, `urb.gate.sliding_8m` | boundaries | 3 m panels; walls with piers every 3 m | galvanized_steel, *render_plaster* | — | M/B | none | P4 | ≈ 295 panels / ≈ 300 m wall + 60 m rail + 1 gate / 1 gate | high |
| `urb.cone.traffic_1m` | traffic cone | 0.65 × 0.65 × 1.05 | rubber, *sign_face* collars | — | M | existing | P4 | 0 / 12 / 10 | high |
| `urb.bench.slat_2m` | bench | 2.2 × 0.56 × 1.03 | *timber_composite*, painted_steel | — | M | existing | P4 | 0 / 3 / 8 | high |
| `urb.planter.raised_4m` | raised planter with shrubs | 4.4–4.5 × 1.5–2.0 × 1.28 | concrete, sandstone, vegetation | — | M | existing | P4 | 3 / 2 / 4 | high |
| `urb.ev.rapid_charger` (`#E3`) | DC charger | 0.82 × 1.15 × 2.28 | painted_steel, glass, rubber | `#E3` | H/M | existing | P4-P | 0 / 0 / 3 | high |
| `urb.shelter.bus_ac` | air-conditioned bus shelter (UAE cue) | 4 × 1.6 × 3.0 (P) / 8 × 2.2 × 3.0 (C) | glass, *aluminium*, painted_steel | 2 lengths | M | none | P4-C/P | 0 / 1 / 2 | high |
| `urb.shade.parking_canopy` | cantilever parking shade | bay 2.5 × 5.5, 2.6 clear | painted_steel, *fabric* | — | M | none | P4 | 5 modules / 2 / 2 | high |
| `urb.hydrant.pillar_cabinet` (`#H3`) | pillar hydrant (catalogue `HYDRANT-H3`) | 0.95 × 0.96 × 1.73 | painted_steel (**red**) | — | H | existing | P4-C | 0 / 1 / 0 | high |
| `urb.kiosk.info_shaded` | info/inspection kiosk | 1.1 × 0.9 × 2.35 | painted_steel, glass | — | M | none | P4-C | 0 / 1 / 0 | high |
| `urb.median.planted` | raised planted median module | 6 × 1.8, kerbed | concrete, gravel, vegetation | — | M | none | P4-P | 0 / 0 / ≈ 95 m | high |
| `urb.utility.feeder_pillar`, `…telecom_cabinet` | utility boxes | ≈ 1.0 × 0.4 × 1.4 | painted_steel | — | M | none | P4-P | 0 / 0 / ≈ 6 | high |
| `urb.parking.wheel_stop` | wheel stop | 1.8 × 0.15 × 0.1 | concrete, road_paint | — | M | none | P4 | 24 / 10 / 8 | high |

## 4. Vegetation kit (`veg.*`)

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `veg.palm.date_a/b/c` | date palm | h 6 / 8 / 10; trunk Ø0.45–0.55 with leaf-base pattern; 22–30 fronds 3.5–4.5 long | *bark*, vegetation | with / without dry-frond skirt | V | none | ★ P3 (1) / P4 | 6 / 10 / 16 (+8 medians) | med. Trunk by lofted rings; frond cards with alpha. **Trunk at the original pivot.** |
| `veg.palm.base_irrigated` | irrigated palm base | Ø1.6, flush | gravel, rubber (drip ring) | — | F | none | ★ P3 / P4 | 6 / 10 / 0 | high |
| `veg.tree.ghaf_a/b/c` | ghaf-inspired tree | h 5 / 7 / 9; canopy Ø5–9, drooping fine foliage, grey bark | *bark*, vegetation | 3 shapes | V (impostor > 60 m) | none | P4 | 21 / 144 / 55 | med. Space-colonisation branching plus foliage cards; GPU instanced. |
| `veg.tree.acacia_a` | umbrella acacia-inspired tree (variety) | h 5–7 | *bark*, vegetation | — | V | none | P4 (optional) | ≈ 10 / 10 / 0 | med |
| `veg.shrub.desert_a/b`, `veg.grass.tussock_a` | low desert plants | 0.4–1.2; tussock 0.3–0.6 | vegetation | 2 / 1 | V | none | P4 (**off walkable ground only**) | beds | med |
| `veg.hedge.clipped_conocarpus` | clipped hedge module | 2.0 × 0.6 × 0.6–1.8 | vegetation | heights | V | none | P4-P/C | 0 / opt. / ≈ 600 m | high (box with leaf-card shell) |
| `veg.bed.irrigated` | shrub bed with mulch and edging | modular | gravel, vegetation, concrete | — | F/V | none | P4 | beds | high |
| `veg.impostor.ghaf_cluster` | distant tree-cluster cards | 6–10 h | vegetation | 4 | B | none | P4 | 60→30 / 18→12 / 8 | high |
| `veg.ctx.palm_grove_far` | distant palm-farm rows | rows 100 m | vegetation | — | B | none | P4-C | 0 / 3 / 0 | high |

## 5. Vehicles kit (`veh.*`)

New static vehicles have lowercase names, so the vision system does not report them. Detection vehicles (`Fire_Engine_7m`, `TouringSedan`, `PATROL-UNIT-01`, `RESCUE-UNIT-01`, `VEHICLE-A01`) are **upgraded in place** under their original names.

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `veh.car.sedan_a` (`#A01`) | mid-size sedan, blank fictional plates | 4.85 × 1.85 × 1.45 (within the original envelopes) | *car_paint*, glass, rubber, brushed_steel | **`#A01` BLUE (quiz)**; others white, silver, sand, black, grey (never blue) | H/M | existing | P4-P (and C-08 statics) | 0 / 6 static / 6 | low–med: lofted body; CC0 fallback |
| `veh.car.suv_patrol` (`#P01`) | electric SUV, fictional patrol livery, call sign **P-12** | 5.0 × 2.0 × 1.9 | *car_paint*, glass, rubber | — | H | existing | P4-P | 0 / 0 / 1 | low–med; CC0 fallback |
| `veh.van.mobile_incident_office` (`#C1`) | high-roof van with awning | envelope 6.76 × 4.91 × 3.0 (**diagonal < 9**) | *car_paint*, *fabric*, glass | — | H | existing | P4-P | 0 / 0 / 1 | med |
| `veh.fire.pumper_7m` | fire pumper | 7.6 × 2.9 × 3.3 | *car_paint* (red), galvanized_steel, glass | — | H/M | existing | P4-C | 0 / 2 / 0 | med; CC0 fallback |
| `veh.fire.aerial_rescue_10m` (`#R01`) | aerial rescue appliance, plate **R-01** near the cab | envelope 9.93 × 4.95 × 5.36 | *car_paint*, galvanized_steel, glass | — | H | existing | P4-C | 0 / 1 / 0 | med |
| `veh.service.pickup` | double-cab pickup (car park) | 5.3 × 1.9 × 1.8 | *car_paint*, glass, rubber | 2 colours | M | none | P4-A | 6 / 0 / 0 | med |
| `veh.forklift_3t` | forklift (laydown) | 3.6 × 1.2 × 2.2 | painted_steel, rubber | — | M | none | P4-A | 1 / 0 / 0 | med |

## 6. People (`char.*`), all upgrade-in-place under their original names

| Id | Type | Dims m | Materials | Prio | Count A/C/P | Source |
|---|---|---|---|---|---|---|
| `char.worker.process_tech` | process technician: coverall, helmet, glasses, gloves, tablet | 0.77 × 0.75 × 1.82 | *textile*, *skin*, rubber | ★ P3 **only if a source is approved** | 2 / 0 / 0 | **low procedurally.** Use MakeHuman (CC0 export) + scripted PPE, or a CC0 intake. **Needs approval.** |
| `char.rescue.specialist` | rescue specialist, generic gear, no insignia | 0.79 × 0.72 × 1.82 | as above | P4-C | 0 / 2 / 0 | as above |
| `char.civic.traffic_officer` | traffic officer, generic navy uniform, vest, no insignia | 0.76 × 0.76 × 1.82 | as above | P4-P | 0 / 0 / 2 | as above |

## 7. Ground, terrain and decals

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|---|---|
| `terr.desert.base_<site>` | terrain replacing `Landscape` | **flat at y −0.24 (±0.02) inside the NavMesh volume + 5 m**; relief outside; radius ≥ 950 m | desert_sand, gravel | per site | F/B | existing (the `Landscape` mesh collider stays) | ★ P3 (ADNOC near ring) / P4 | 1 / 1 / 1 | high (heightfield, deterministic noise, mask) |
| `terr.dune.ring` | dune ring hiding the 600 m plane edge | 550–850 m out, 4–18 m high | desert_sand | per site | B | none | ★ P3 (ADNOC sectors) / P4 | 1 / 1 / 1 | high |
| `terr.gravel.verge` | graded gravel verges (flush) | strips | gravel | — | F | none | ★ P3 | A verges / — / — | high |
| `ind.slab.plot_fit` | process-plot / yard slab fitted to `UnitSlab` | as original; joints at 6 m (A) or 5 m (C); sealant; stains | concrete, *epoxy_floor* (CD bays) | — | F | existing | ★ P3 (2) / P4 | 12 / 1 / 0 | high |
| `ind.slab.pad_fit` | console and station pads | as original | concrete | — | F | existing | ★ P3 / P4 | 4 / 1 / 1 | high |
| `decal.ground.*` | oil_stain_a/b, tyre_marks, sand_drift_kerb, crack_seal, patch_repair, drain_streak, rust_drip, wet_patch | 0.5–8 m | asphalt / concrete overlays | 8 types | F (fade 60 m) | none | ★ P3 / all | sets | high |

## 8. Signage kit (`sign.*`)

Texts and sizes are in `signage.md`. All faces are baked textures. Arabic is shaped by a shaping-capable renderer (see `signage.md` §1).

| Id | Type | Dims m | Materials | Prio | Count A/C/P |
|---|---|---|---|---|---|
| `sign.monument.site_id` | monument sign on the original 4.8 × 0.2 base | 4.8 × 0.2 × 3.35 | sandstone, painted_steel, *sign_face* | ★ P3 (A) / P4 | 1 / 1 / 1 |
| `sign.fascia.station_name`, `sign.fascia.building_name` | fascia letters and panels | variable | *aluminium*, *sign_face*, *emissive_lens* | P4 | 3 / 6 / 30 |
| `sign.panel.safety` | ISO-7010-style pictogram (redrawn) + bilingual text | 0.2 × 0.3 … 0.6 × 0.9 | *sign_face*, *aluminium* | ★ P3 / P4 | ≈ 40 / 20 / 0 |
| `sign.tag.equipment` | stainless ID tags (ID only) | 0.25 × 0.12 | brushed_steel | ★ P3 | ≈ 30 / 5 / 0 |
| `sign.marker.pipe` | pipe marker bands, code + arrow | band 0.3 | *sign_face* | ★ P3 | ≈ 80 / 10 / 0 |
| `sign.stencil.floor_bilingual` | floor stencils | 3.0 × 0.74 | road_paint | ★ P3 / P4 | 3 / 6 / 0 |
| `sign.street.name_plate`, `sign.street.gantry_overhead`, `sign.regulatory.*` | street and regulatory signs | plate 1.2 × 0.3; gantry panel 6 × 2; stop Ø0.75; give way 0.9 | *sign_face*, galvanized_steel | P4 | 6 / 4 / 12 |
| `sign.wayfinding.wall` | interior wayfinding (exits, stairs, fire equipment) | 0.2–0.4 | *sign_face*, *emissive_lens* | P4-C | 0 / ≈ 15 / 0 |

## 9. Context and sky

| Id | Type | Dims m | Materials | LOD | Prio | Count A/C/P | Build notes |
|---|---|---|---|---|---|---|---|
| `sky.pano.<site>` | cloud panorama, **no sun disc** | ≥ 4096 × 2048 | — | — | ★ P3 (A) / P4 | 1 / 1 / 1 | Blender Nishita sky + procedural clouds rendered to equirect on the CPU; deterministic seed. Sun u/v per site doc §6. |
| `ctx.ind.silhouette_cluster_a/b/c` | distant process clusters | 60–150 wide, 20–60 tall | atlas | B (≤ 8 k triangles) | ★ P3 (visible sectors) / P4-A | ≈ 8 / 0 / 0 | high |
| `ctx.elec.pylon_132kv` | lattice pylon + conductor catenaries | 34 h, 300 m spacing | galvanized_steel | B | P4-A | ≈ 6 / 0 / 0 | high |
| `ctx.road.desert_highway` | 2-lane road with shoulders and lights | ≈ 700 m | asphalt, road_paint | B | P4-A | 1 / 0 / 0 | high |
| `ctx.bldg.villa_cluster`, `ctx.bldg.compound_wall`, `ctx.telecom.mast` | suburban context | villas 2–3 storeys; wall 2.5; mast 30 | *render_plaster*, sandstone, galvanized_steel | B | P4-C | 0 / ≈ 10 + 600 m + 1 / 0 | high |
| `ctx.bldg.skyline_ring` | distant tower ring (uses `arch.tower.*` LOD2 and impostors) | 60–180 h at 250–700 m | glass, *aluminium* | B | P4-P | 0 / 0 / 12–20 | high |

## 10. Props and site-specific equipment

| Id | Type | Dims m | Materials | Variants | LOD | Coll. | Prio | Count A/C/P |
|---|---|---|---|---|---|---|---|---|
| `prop.case.service_tote` | service case | 0.9–0.98 × 0.68–0.81 × 0.57 | painted_steel, rubber | — | M | existing | ★ P3 (1) / P4 | 1 / 5 / 0 |
| `prop.light.tripod_floodlight` | portable floodlight | 1.3 × 1.4 × 2.6 | painted_steel, *emissive_lens* | — | M | none | P4 | 0 / 3 / 1 |
| `prop.marker.evidence_tent` | evidence tent marker | 0.28 × 0.28 × 0.25 | painted_steel (yellow) | numbered | H | none | P4-P | 0 / 0 / 4 |
| `cd.fire.hose_trolley` (`#H4`) | hose reel trolley | 1.46–1.66 × 1.06–1.37 × 1.22 | painted_steel (red), rubber, *fabric* | `#H4` | H | existing | P4-C | 0 / 4 / 0 |
| `cd.fire.hose_reel_cabinet` | **kit hero (CD): hose reel** | 2.0 × 1.05 × 2.1 standalone; 0.8 × 0.3 × 0.9 wall variant | painted_steel (red), glass, rubber | standalone / wall | H | none | P4-C | 0 / 4 + 4 / 0 |
| `cd.rack.scba_readiness_4m` (`#R2`) | SCBA readiness rack | 4.75 × 1.22 × 2.69 | painted_steel, *grp* cylinders, rubber | `#R2` | H | existing | P4-C | 0 / 2 / 0 |
| `cd.gen.trailer_genset` (`#G02`) | canopied genset (catalogue `GEN-G02`), amber lamp | **within 3.25 × 1.95 × 2.28** | painted_steel, rubber | `#G02` | H | existing | P4-C | 0 / 1 / 0 |

## 11. ★ Benchmark subset (P3, ADNOC), in build order

This follows the plan: dock → `MET-M01` → `VALVE-V107` → `RACK-P203` → `HX-E08`, plus `PUMP-P14` as the hero, plus the ground, sky and surroundings needed by the P3 views (V1–V4, V7, R0–R2).

1. **Ground and sky:** `terr.desert.base_adnoc` (near ring), `terr.gravel.verge`, `terr.dune.ring` (visible sectors), `sky.pano.adnoc`, `ctx.ind.silhouette_cluster_*` (visible sectors).
2. **Roads and slabs:** `urb.road.carriageway_fit` (spine road and N-S road), `urb.marking.decal_set`, `urb.kerb.straight_1m`, `ind.slab.plot_fit` (2), `ind.slab.pad_fit` (4), `decal.ground.*`, `urb.drain.trench_grate_4m` (2).
3. **Dock:** `rob.dock.service_cradle#D01`, `sign.stencil.floor_bilingual` (dock), `sign.monument.site_id` (`PlantIDBoard`), `veg.palm.date_b` + `veg.palm.base_irrigated`.
4. **Mast:** `ind.instr.env_monitor_mast#M01` (+ `ind.instr.stand_2in`, `ind.instr.junction_box_ex`).
5. **Valve skid:** `ind.skid.valve_manifold#V107`. It uses `ind.valve.gate_rs`, `ind.valve.control_globe`, `ind.pipe.*`, `ind.instr.gauge_dial_100` (4.2 bar), `ind.platform.grating_access`, `ind.grating.panel`, `ind.cabinet.control_2door`, `ind.found.plinth`. Plus `prop.case.service_tote` and `urb.bollard.route_marker` (4).
6. **Rack:** `ind.rack.gallery_16m#P203` + 2 neighbour modules, `ind.cable.tray_ladder`, `ind.found.pier_rack`, risers A-01 and A-03 (`ind.pipe.*`), `sign.marker.pipe`, `sign.tag.equipment`.
7. **Exchanger area:** `ind.hx.shell_tube_pair_9m#E08`, `ind.manifold.header_station_11m` (0,−18.3), `ind.vessel.horizontal_drum_11m` (2) + link A-04, `ind.found.saddle_pier`.
8. **Pump area:** `ind.pump.package_oh2#P14` and P-15, `ind.cooler.air_fin_fan_11m` (11,−2), links A-05 and A-06, `ind.cabinet.rtu_sunshade` (3), `urb.light.pole_twin_7m` (2).
9. **Signs:** S-A01..S-A09 (`sign.panel.safety`, `sign.tag.equipment`, `sign.marker.pipe`).
10. **Person (conditional):** `char.worker.process_tech` (1), only if a person source is approved; otherwise the original stays.

**P3 subset count: 67 distinct ids.** By kit: 42 industrial including the robot dock, 6 urban, 2 vegetation, 6 ground/terrain/decal, 5 signage, 4 sky/context, 1 prop, and 1 person (conditional).

## 12. Counts per kit (distinct ids in this catalogue)

Counted by parsing the tables above. Listed alternatives such as `…globe/ball/check` and `_a/b/c`, and per-site ids such as `terr.desert.base_<site>`, are counted separately. Colour, height and `#hero` variants of one id are not counted.

| Kit | Distinct ids | Of which ★ P3 |
|---|---|---|
| Industrial (`ind.*`, `rob.*`) | 68 | 42 |
| Architecture (`arch.*`) | 43 | 0 |
| Urban (`urb.*`) | 39 | 6 |
| Vegetation (`veg.*`) | 15 | 2 |
| Vehicles (`veh.*`) | 7 | 0 |
| People (`char.*`) | 3 | 1 (conditional) |
| Ground, terrain, decals (`terr.*`, `ind.slab.*`, `decal.*`) | 8 | 6 |
| Signage (`sign.*`) | 11 | 5 |
| Context and sky (`ctx.*`, `sky.*`) | 12 | 4 |
| Props and site-specific (`prop.*`, `cd.*`) | 7 | 1 |
| **Total** | **213** | **67** |

## 13. Intake and licence notes

- **No asset needs a paid source.**
- **CC0 or MakeHuman intake** is proposed only for people, and for hero vehicles if procedural ones fail review. Either way it is recorded in `docs/uae-remaster/licences.md` with provenance.
  - This **needs approval**.
- **Fonts for signs:**
  - an OFL Arabic font: **Noto Sans Arabic** or **Noto Kufi Arabic**, to be fetched from the Noto project and recorded in the ledger;
  - the project's Open Sans (Apache 2.0, already in `ShowcaseV8/CardFontLicense.txt`) or Noto Sans for Latin.
  - The system KACST fonts are GPL-2. Avoid baking them into shipped textures unless the licence ledger accepts that.
- **Pictograms are redrawn** in ISO-7010 style. No copied symbol artwork.

## 14. Alignment with P2 work in progress

These items were read on 2026-11-28 at commit `832a340`. They are notes for whoever owns each item; none of these files was changed.

**Recipe ids.** The Blender library names recipes `<site>.<name>`. Map them one-to-one in the generation manifest so that both ids are traceable. Known so far:

| P2 recipe | Catalogue id |
|---|---|
| `adnoc.pump_skid_p14` (`RemasterPipeline/blender/recipes/adnoc/pump_skid_p14.py`) | `ind.pump.package_oh2#P14` |

**Checks for `adnoc.pump_skid_p14`, against §3.2 of `adnoc-zones.md`.**
- **Shaft centreline.** It is 0.905 m above the plinth base. On the 0.23 m slab that puts it at y ≈ 1.135, which agrees with the vapour FX point at y 1.18.
- **Pump end orientation.**
  - The pump end is at Blender −X. With `PUMP-P14` at yaw −90°, local −X maps to world −z (south), which is where the FX point is, as required.
  - Verify after FBX axis conversion that the seal lands near world (9.8, 1.2, −0.7).
- **Envelope.** The whole package (suction riser at x −2.75, local control station at +X) must fit **6.65 × 3.5 × 2.92** and stay in bounds class 4.5–9 m.

**HDRI skies.** The library holds three CC0 pure-sky HDRIs. Used as `Sky.shader` cloud panoramas, they need three things:
1. **Rotation.** Rotate each HDRI so its sun sits at the site's u/v (see §6 of each site doc):
   - ADNOC u 0.146 / v 0.697;
   - Civil Defence u 0.141 / v 0.657;
   - Police u 0.403 / v 0.722.
2. **No double sun.** Clamp or paint out the HDRI sun disc. The shader draws its own disc and glow from `_SunDir`, so a second sun would appear otherwise.
3. **Elevation match.**

| Site | Runtime elevation | Proposed HDRI | HDRI sun | Note |
|---|---|---|---|---|
| ADNOC | 35.5° | `drakensberg_solitary_mountain_puresky` | ≈ 34° | good match |
| Civil Defence | 28.2° | `drakensberg_solitary_mountain_puresky` | ≈ 34° | 6° high; acceptable as clouds-only, or render a synthetic pano |
| Police | 40° | `quarry_03` | ≈ 41° | its scattered cumulus fits "cooler broken cloud". Its quarry floor sits below the horizon, which the shader replaces with haze. |

Reflection probes and the bake must use the **same** rotated texture (plan §2, persistent `Sky.shader` properties).
