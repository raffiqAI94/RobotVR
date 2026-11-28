# ADNOC-inspired industrial campus: zones, replacement map, assets, signs, light (P1)

| | |
|---|---|
| Scene | `Assets/TatweerXR/ShowcaseV8/Scenes/ADNOC_InspectionV8.unity` (parsed read-only: 386 GameObjects, 379 under `ADNOC environment`) |
| Live Ops script | `Assets/TatweerXR/LiveOps/Resources/LiveOps/ADNOC_InspectionV8.json` |
| Catalogue | `Assets/TatweerXR/ShowcaseV8/Missions/ADNOC.json` (7 instruments) |
| Baseline | `Captures/baseline2/unity/adnoc/` (nav SHA-256 `d171b627…baf0e`, identical to `Captures/baseline/`) |
| Status | **Design only (P1).** No scene, asset, code or setting was changed. Coordinates are scene metres. |
| Companion files | `asset-catalog.md` (asset specs), `signage.md` (all signs), `img/adnoc-zones.png`, `img/adnoc-map-corridor.png`, `img/adnoc-walkable.png` |

## 0. Summary

- **Every kit zone exists in this scene**: the route sits in the south-central process plots, the admin strip and access road are south of it, the rest of the 4 × 3 plot grid is process background, and the east plot is maintenance. No new traversable space is needed.
- **The route and walkable ground stay exactly as they are.** Inside the runtime NavMesh volume, only flush changes are made to reachable ground. New 3D content goes inside existing obstacle footprints, more than 2.6 m overhead, or outside the volume.
- **The biggest regional fix is the terrain.** The 1200 m `Landscape` uses the green `Greenbelt` material, so the horizon reads as rolling green hills. It becomes desert: a flat sand and gravel plain near the site, dunes at 550–850 m, and distant industry and power lines.
- **"Connected systems" are built through the existing footprints.** Risers run from the valve skid and the manifold up to rack P-203, overhead spools connect the drums and manifold, the P-14/P-15 pumps connect to the fin-fan, and cable trays run on every rack.
- **Real-name signs:** the existing in-world graphics include the real "ADNOC" name (a GraphicsAtlas tile). The fictional replacements are proposed in §5 and **need your decision**.
- **Reachability needs a P2 check (pre-existing).** My approximate walkability analysis puts HX-E08 and TANK-T101 on the west plot slab, 0.46 m above the sand verges, possibly on NavMesh islands not connected to the dock. Verify this with `NavMesh.CalculatePath` in P2. It is not to be "fixed" without approval.

## 1. Site frame

- **Axes.**
  - +x is east and +z is north. The Live Ops map already draws +z up and labels it "N".
  - Ground levels:
    - sand (`Landscape`) −0.24;
    - asphalt top +0.075;
    - plot slab top +0.22;
    - console pads +0.09 / +0.23.
- **Patrol.**
  - The route runs dock → `MET-M01` → `VALVE-V107` → `HX-E08` → `PUMP-P14` → `TANK-T101` → `RACK-P203` → dock.
  - `DOCK-D01` is off-route but can be inspected.
  - The incident is at `PUMP-P14`: vapour at the seal, at aim + offset = (9.78, 1.18, −0.73).
- **Route area (rover + route landings + aims):** x −17.56..9.78, z −34.81..−0.73.
- **Runtime NavMesh volume:** x −37.56..29.78, z −54.81..19.27, y −2..12.
  - **Note:** `RobotSite.cs:212` adds 40 m to the *size*, which is ±20 m per side. `architecture.md` row 7 says ±40 m.
- **Overview map** (orthographic from y = 180, span 64.08 m): x −35.93..28.15, z −49.81..14.27.
- **Robot cameras:**
  - PTZ at ≈ 1.36 m and surround eye at ≈ 1.80 m above the robot ground point (`RobotCameras.cs:91,124`).
  - Density is 13 px/° in Current view, so 1 px ≈ 1.3 cm at 10 m.
  - Far clip is ≥ 900 m (`RobotCameras.cs:168`).
- **Haze:** exp² density 0.0021, so 50 % transmission at ≈ 396 m and 10 % at ≈ 723 m.
- **Detection baseline** (`Staging/logs/capture-baseline.log`):
  - "10 things it can recognise · 2 people · 0 vehicles · 202 colliders".
  - These counts must stay the same, apart from the collider count if new LOS boxes are added.

![zones](img/adnoc-zones.png)

## 2. Zone map

Rectangles are x0..x1, z0..z1. Overlaps are resolved in the order listed. `img/adnoc-zones.png` draws them.

| Zone | Kit intent | Scene rectangle | Main existing objects | Reachable now | Remaster intent |
|---|---|---|---|---|---|
| **inspection** (P3 benchmark core) | Existing robot route, gauges, valves, supports, grating | −21.6..13.8, −38.8..3.3 (route area + 4 m), plus the whole `TANK-T101` | All 7 catalogue ids. `InspectionRover` ×2 (robot + decoy at −2.1,−30.4). Station 1/2 and pads, `GaugeReadout`, `SupportTag`, `PlantIDBoard`, `ProcessTechnician` (−3.0,−29.3), `ServiceTote`, `KerbMarker` ×4, `DatePalm` (−5.7,−31). Racks (−16/0/16,−22), `PipeManifold` (0,−18.3), `BulletVessel` (−6,−14), (−6,−7), `FinFanCooler` (11,−2), P-15 package (20,1.9). Spine road segment, N-S service road, two plot slabs, sand verges. | yes (all ground) | Hero equipment, connected pipework, grating platform, control cabinet, foundations, detailed ground. Benchmark first. |
| **process** | Towers, exchangers, skids, vessels, connected pipes | −100..100, −28.5..112 (minus the other zones) | `Fractionator` ×8, `CompressionModule` ×4, `ProcessDeck` ×2, `HeatRecoveryFurnace` ×5, `ExchangerBank` ×7, `FinFanCooler` ×6, `BulletVessel` ×13, `SphericalAccumulator` ×5, `FloatingRoofTank` ×7, `FlareDerrick` (40,93), `PipeManifold` ×17, `TransferGallery` ×18, `TelemetryCabinet` ×7, `Louvers` ×8, `AccessGantry` (2,7.2), Station 3 + `TankTag` | only inside the volume (south-central plots, z ≤ 19.27) | Connected process units: columns with platforms, a tank farm with stairs, the flare, and racks with cable trays. Background quality is graded by distance (LOD). |
| **utilities** | Substation, cable trays, control rooms, utility network | 12..50, −58..−38.8, plus distributed items | `ControlGallery` (20.9,−45.6), `ClimatePlanter` ×2, `ProcessTechnician` (15,−46.7), `SolarMast` (31,−41), (45,−41); distributed `TelemetryCabinet` ×8 and lights ×11 | x 12..29.78 sand: yes | Control room with a glazed plaza façade and interior dressing behind the glass. New substation **A-12** (outside the volume). Cable tray network on all racks. RTU cabinets with sunshades. |
| **entry** | Access road, gate, perimeter, visitor/admin | −125..125, −75..−32 (minus inspection and utilities) | Spine road (230 m), `OperationsWing` (−25,−51.3), briefing plaza (Briefing/Overview console, `ADNOCReliefMap`, pads), lights (z −30 and −41), `DatePalm` ×5 (z −31), `GhafTree` ×20 (z −63..−67) | inside the volume: road and sand | Main gate **A-10** at the east end of the spine road, perimeter fence **A-11**, admin block with covered entrance, staff car park **A-13**, ghaf buffer belt |
| **maintenance** | Workshop, staging, storage, service roads | 47..100, −28.5..8.5 | `Workshop` (65,2) with two pump packages (63,1.9), (74,1.9) **inside its footprint**, `BulletVessel` ×4, `PipeManifold` ×3, `TransferGallery` ×3, service road x = 50 | no (outside the volume) | Open-sided maintenance shed showing the two pumps under service, laydown yard **A-14**, service-road markings |
| **context** | Gravel, sand, foundations, distant industrial silhouettes | everything else | `Landscape` 1200 × 1200 m (green), roads z 65/112, `Workshop` ×8 (z 140), `BulletVessel` ×5 (z 121), `ADNOCGreenbelt0-59` silhouette cards (z 120–212) | no | Desert terrain (flat inside the volume, relief outside), dune ring, industrial silhouettes, pylon line, desert highway, thinned ghaf impostors |

**Kit views and zones.** The fixed views come from `docs/uae-remaster/views.json`.

| View | Kit label | Zone | What the remaster must show there |
|---|---|---|---|
| V1-entry (2.5,1.75,−47) yaw −5 | entry road | entry → inspection | Spine road with aggregate, markings and drifts. Dock, plot monument sign, racks and process skyline. Desert horizon to the left and right. |
| V2-process (2,1.75,−30) yaw −8 | process overview | inspection → process | N-S road under rack P-203, manifold, drums, columns at the back; continuous piping |
| V3-pump (8,1.7,−9) yaw 12 | pump close-up | inspection | P-14 package, seal area, baseplate drip rim, plinth with grout and anchors, risers to the fin-fan |
| V3b-valve (1.5,1.6,−25) yaw −106 | valve manifold close-up | inspection | V-107 skid, handwheels, flanges and bolts, grating platform, LCP cabinet, gauge stand |
| V4-foundation (−9.5,0.9,−18) yaw −48 | foundation and gravel | inspection / process | Drum saddles on piers, grout, anchor bolts, slab joints, gravel verge |
| V5-maintenance (6,1.75,−32) yaw 130 | control / maintenance room | utilities | Control room façade with dressing visible through the glazing. **No traversable interior exists**, and none is proposed. |
| V7-elevated (−30,14,−45) yaw 40 | extra | all | Connected plant, rooftop HVAC, desert horizon, no visible plane edge |
| R0/R1/R2 | robot cameras | inspection | Same assets, judged at robot height (1.36 / 1.80 m) |

### 2.1 Protected walking corridor

**The authority is the NavMesh fingerprint.** It must stay `d171b627…baf0e` (vertices 1984, triangles 876, 4247.93 m²) with the stops as in `nav.json`. The tables below are design guidance.

**A. Straight-line bands, 2 m each side, between consecutive snapped stops (`nav.json`).**

| Segment | From (x,z) | To (x,z) | Length m | Existing objects the band touches | Note |
|---|---|---|---|---|---|
| DOCK → MET-M01 | (−0.08,−34.81) | (−2.97,−31.05) | 4.7 | `DOCK-D01`, robot `InspectionRover`, end of `PlantIDBoard` (−1.6,−31), canopy of `DatePalm` (−5.7,−31) | Approx. path 4.8 m, the same line |
| MET-M01 → VALVE-V107 | (−2.97,−31.05) | (0.05,−27.29) | 4.8 | decoy `InspectionRover` (−2.1,−30.4), `ProcessTechnician` (−3.0,−29.3), `ServiceTote` (1.6 m away) | Approx. path 6.6 m via (−2.1,−31.7), (−1.1,−30.7) |
| VALVE-V107 → HX-E08 | (0.05,−27.29) | (−9.20,−21.04) | 11.2 | `VALVE-V107` skid, `RACK-P203` columns | The line crosses obstacles. HX-E08 is on the west slab (see C). |
| HX-E08 → PUMP-P14 | (−9.20,−21.04) | (9.35,−5.96) | 23.9 | rack, `PipeManifold` (0,−18.3), `BulletVessel` (−6,−14), both plot slabs | The line crosses obstacles. The real path detours. |
| PUMP-P14 → TANK-T101 | (9.35,−5.96) | (−10.13,−1.85) | 19.9 | `FinFanCooler` (11,−2), `BulletVessel` (−6,−7), N-S road | as above |
| TANK-T101 → RACK-P203 | (−10.13,−1.85) | (6.53,−32.46) | 34.8 | drums, manifold, rack, Station 2 pad | as above |
| RACK-P203 → DOCK | (6.53,−32.46) | (−0.08,−34.81) | 7.0 | Station 2 pad edge, spine road | Approx. path 7.5 m via (3.5,−34.5) |

**B. Landing discs, radius 2.5 m.**

| Group | Points (x, z) |
|---|---|
| Instruments | VALVE-V107 (0.05,−27.29); RACK-P203 (6.53,−32.46); TANK-T101 (−10.13,−1.85); PUMP-P14 (9.34,−5.96); HX-E08 (−9.20,−21.04); DOCK-D01 (2.32,−37.78); MET-M01 (−2.95,−31.04) |
| Mission nodes | Briefing console (6.29,−42.48); Station 1 (−8.19,−32.63); Station 2 (5.26,−27.38); Station 3 (−32.89,−7.48) |
| Map landing | (9.50,−42.82) |

**C. Approximate walkability.** See `img/adnoc-walkable.png`, produced by my own read-only rasteriser of every enabled layer-0 render mesh. It is **not** the NavMesh.

- The spine road, the sand verges at −0.24 m, the N-S service road and the **east** plot slab connect to the dock.
  - The connection to the east plot runs over the Station 2 pad.
  - The road-to-sand step is 0.315 m, which is at the 0.3 m climb limit.
- **The west plot slab stands 0.46 m above the surrounding sand.**
  - In my approximation the HX-E08 and TANK-T101 stops lie on separate small islands.
  - The baseline benchmark log shows "robot made no progress for 4 s · planning the route again" twice in 120 s at ADNOC.
  - **Action for P2 (integrator):** log `NavMesh.CalculatePath(home → stop).status` for all stops on baseline and candidate. The result must be identical.
- **The N-S service road is crossed by the low pipes of `PipeManifold` (0,−18.3)** at 0.45–1.5 m, at z −20.45..−16.15. North-south travel on the road stops there in the baseline.

**D. Placement rules.** These apply to all new Scenery at this site.

1. **Ground inside the volume is protected.** Treat all ground inside the NavMesh volume as reachable: roads, sand, slabs and pads. Only flush additions are allowed there, at most 0.03 m above the original surface: decals, saw-cut joints, stains, grates, markings and gravel texture.
2. **Replacement visuals stay in the original footprint.**
   - From 0 to 2.4 m above local ground, a replacement stays inside its original footprint. Its ground contacts are the original contacts ±0.10 m.
   - Above 2.4 m it may extend: canopies, pipe bridges, trays.
3. **Overhead links:** links between two existing footprints have an underside at ≥ 2.6 m. Their supports stand only inside footprints.
4. **Narrow gaps:** gaps under 0.84 m between existing obstacles (twice the agent radius) are already non-walkable, so low links may bridge them. Example: `MET-M01` ↔ `VALVE-V107`, 0.3 m.
5. **Wall-mounted items** on existing obstacles may project up to 0.35 m. That is inside the 0.42 m agent margin.
6. **Outside the volume** (x < −37.56, x > 29.78, z < −54.81, z > 19.27), new content is free.
7. **Catalogue and detection objects** keep their name, bounds class and the quiz facts in §3.2.
8. **Hiding an original:** every hidden original keeps its collider and gets `NavProxy`.
9. **Naming of new Scenery objects:**
   - Use the lowercase asset id plus an index, for example `ind.pump.package_oh2__p15`.
   - Never use the case-sensitive runtime keywords: `Technician`, `Specialist`, `Officer`, `Sedan`, `Fire_Engine`, `PATROL-UNIT`, `RESCUE-UNIT`, `GaugeReadout`.
   - Never use a catalogue id, console or plate name, or a name ending in " environment".

## 3. Replacement map

**Actions:**

| Action | What it means |
|---|---|
| keep | Unchanged. |
| upgrade-in-place | Same GameObject, name, transform and collider. The MeshFilter gets the new readable mesh within the same bounds class. A child `<name>.nav` keeps the original mesh as a hidden `NavProxy`. |
| replace-visual | The original's renderer goes off, with its collider kept and a `NavProxy` marker. A new Scenery visual takes its place. |
| remove-visual | Renderer off plus `NavProxy`, with no direct replacement. |
| add-new | New Scenery content (§3.3). |

**Table columns:**
- **In nav vol.** is the count of instances whose bounds overlap the NavMesh volume. For these, the proxy matters to the fingerprint.
- **Near route** counts instances within 2 m of a band or approximate path, or within 2.5 m of a landing.

### 3.1 Every environment object, grouped

The ungrouped inventory has one row for each of the 379 environment GameObjects, with pose, world AABB, mesh, materials, layer, colliders, class, zone, corridor distances, action and asset ids. It is in `inventory/adnoc-objects.csv`.

| # | Object (name / mesh) | n | Position(s) x,z | World size x·y·z m | Existing materials | Class | Zone(s) | In nav vol. | Near route | Action | New asset id(s) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DOCK-D01 / RobotServiceCradle | 1 | (-0.2, -34.8) yaw -4 | 2.2×0.86×1.2 | Midnight, Titanium, Ice, Enamel, Structure | catalogue | inspection | 1/1 | 1 | upgrade-in-place | `rob.dock.service_cradle#D01` | bounds class <4.5 m (2.6) |
| 2 | HX-E08 / ExchangerBank | 1 | (-15.0, -13.0) | 9.4×2.6×3.8 | Slab, Alloy, Structure, Zinc, Oxide | catalogue | inspection | 1/1 | 0 | upgrade-in-place | `ind.hx.shell_tube_pair_9m#E08` | bounds class 9-30 m (10.5): keep diagonal > 9 |
| 3 | MET-M01 / InstrumentMast | 1 | (-5.0, -28.4) | 1.5×2×0.72 | Slab, Titanium, Lagoon, GraphicsAtlas, Ice, Honey +1 | catalogue | inspection | 1/1 | 0 | upgrade-in-place | `ind.instr.env_monitor_mast#M01` | bounds class <4.5 m (2.7) |
| 4 | PUMP-P14 / Pump_Motor_Package | 1 | (10.0, 1.9) yaw -90 | 3.5×2.9×6.7 | Slab, Structure, Cobalt, Zinc, Charcoal, Alloy +3 | catalogue | inspection | 1/1 | 0 | upgrade-in-place | `ind.pump.package_oh2#P14` | bounds class 4.5-9 m (8.1); vapour fx offset unchanged |
| 5 | RACK-P203 / TransferGallery | 1 | (0.0, -22.0) | 16×6.1×4.8 | Slab, Structure, Zinc, Alloy, Oxide, Ivory | catalogue | inspection | 1/1 | 1 | upgrade-in-place | `ind.rack.gallery_16m#P203` | bounds class 9-30 m (17.8) |
| 6 | TANK-T101 / FloatingRoofTank | 1 | (-23.7, 1.7) | 15×8.5×15 | Slab, Ivory, Zinc, Alloy, Structure | catalogue | inspection | 1/1 | 1 | upgrade-in-place | `ind.tank.floating_roof_15m#T101` | bounds class 9-30 m (23.4) |
| 7 | VALVE-V107 / Valve_Inspection_Skid | 1 | (-6.0, -26.0) | 6.2×3.4×3.6 | Slab, Structure, Zinc, Alloy, Cobalt, Red +3 | catalogue | inspection | 1/1 | 1 | upgrade-in-place | `ind.skid.valve_manifold#V107` | bounds class 4.5-9 m (7.9) |
| 8 | InspectionRover | 2 | (-0.1, -34.8) yaw -4; (-2.1, -30.4) yaw -45 | 1.2×1.1×0.94 (+1 variants) | Midnight, Enamel, Lagoon, Titanium, Structure, Rubber +2 | rover | inspection 2 | 2/2 | 2 | keep | — | never modified (rover contract) |
| 9 | ADNOCReliefMap | 1 | (9.4, -41.0) | 2.9×1.3×2 | Slab, Titanium, Midnight, Ice, Lagoon, Enamel +1 | functional | entry | 1/1 | 1 | keep | — | overview table (with Overview console) |
| 10 | Briefing console / ProcessConsole | 1 | (6.0, -39.7) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | entry | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 11 | GaugeReadout | 1 | (-6.4, -29.1) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | inspection | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 12 | Overview console / ProcessConsole | 1 | (9.4, -39.5) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | entry | 1/1 | 0 | keep | — | V8 contract name; mission node |
| 13 | Station 1 / ProcessConsole | 1 | (-8.8, -29.8) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | inspection | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 14 | Station 2 / ProcessConsole | 1 | (4.7, -24.6) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | inspection | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 15 | Station 3 / ProcessConsole | 1 | (-33.5, -4.7) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | process | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 16 | SupportTag | 1 | (7.0, -23.4) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | inspection | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 17 | TankTag | 1 | (-30.9, -3.5) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | process | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 18 | AccessGantry | 1 | (2.0, 7.2) | 10×6.4×1.3 | Slab, Titanium, Midnight, Ice, Lagoon, GraphicsAtlas +1 | signage | process | 1/1 | 0 | replace-visual | `ind.gantry.road_sign_10m` | legs at original leg positions |
| 19 | PlantIDBoard | 1 | (-4.0, -31.0) | 4.8×3.4×0.2 | Structure, PlantID | signage | inspection | 1/1 | 1 | replace-visual | `sign.monument.site_id` | same 4.8x0.2 base; bilingual fictional text |
| 20 | ProcessStencil | 2 | (-11.5, -27.3); (-31.0, -10.8) | 3×0×0.74 | GraphicsAtlas | signage | inspection 1, process 1 | 2/2 | 0 | replace-visual | `sign.stencil.floor_bilingual` | flush decal; bilingual |
| 21 | ADNOCPaint / ADNOCPaintNN (unique meshes) | 48 | x -106..104, z -36..112 | 6.2×0.01×42 (+28 variants) | Stripe, Basalt, Ice | ground | process 27, context 10, entry 6, inspection 3, maintenance 2 | 10/48 | 5 | replace-visual | `urb.marking.decal_set`, `urb.kerb.straight_1m` | merged markings + basalt kerb strips; kerbs keep height |
| 22 | Landscape | 1 | (0.0, 0.0) | 1200×15×1200 | Greenbelt | ground | context | 1/1 | 1 | replace-visual | `terr.desert.base_adnoc` | flush at y=-0.24 inside nav volume +5 m; relief and dunes only outside |
| 23 | TrenchDrain | 12 | x -80..35, z -28..20 | 4.2×0.03×0.28 | Charcoal, Zinc | ground | process 11, inspection 1 | 3/12 | 0 | replace-visual | `urb.drain.trench_grate_4m` | flush |
| 24 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (9.4, -39.6) | 2.5×0.18×0.91 | Slab | ground | entry | 1/1 | 0 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 25 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (7.8, -41.8) | 8.3×0.34×6.5 | Slab | ground | entry | 1/1 | 1 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 26 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (-8.0, -30.9) | 5.4×0.34×4 | Slab | ground | inspection | 1/1 | 1 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 27 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (5.5, -25.6) | 5.4×0.48×4 | Slab | ground | inspection | 1/1 | 1 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 28 | UnitSlab (plot slab) / UnitSlab_* (6 meshes) | 12 | x -75..76, z -10..89 | 37×0.14×34 (+5 variants) | Slab | ground | process 11, maintenance 1 | 2/12 | 2 | replace-visual | `ind.slab.plot_fit` | same footprint and top |
| 29 | UnitTar / UnitTar_* (4 meshes) | 19 | x -102..103, z -36..112 | 7×0.08×39 (+3 variants) | Tar | ground | process 10, context 6, inspection 2, maintenance 1 | 4/19 | 2 | replace-visual | `urb.road.carriageway_fit`, `urb.marking.decal_set` | same footprint and top height; aggregate, patches, sand drift, tyre wear |
| 30 | BulletVessel | 24 | x -84..92, z -14..121 | 11×3.8×2.5 (+1 variants) | Slab, Structure, Alloy, Zinc, Oxide | process | process 13, context 5, maintenance 4, inspection 2 | 6/24 | 2 | replace-visual | `ind.vessel.horizontal_drum_11m` | saddles at original saddle positions |
| 31 | CompressionModule | 4 | x -85..33, z 6..47 | 14×9.3×7.2 | Slab, Titanium, Structure, Zinc, Ocher, Midnight +3 | process | process 4 | 1/4 | 0 | replace-visual | `ind.compressor.package_14m` |  |
| 32 | ExchangerBank | 8 | x -79..86, z -13..76 | 9.4×2.6×3.8 | Slab, Alloy, Structure, Zinc, Oxide | process | process 7, maintenance 1 | 2/8 | 0 | replace-visual | `ind.hx.shell_tube_pair_9m` |  |
| 33 | FinFanCooler | 7 | x -89..90, z -2..96 | 11×4.1×5.3 | Structure, Zinc, Charcoal, Alloy | process | process 6, inspection 1 | 1/7 | 1 | replace-visual | `ind.cooler.air_fin_fan_11m` |  |
| 34 | FlareDerrick | 1 | (40.0, 93.0) | 5.5×50×5.5 | Structure, Zinc, Oxide, Charcoal, Flame, Hot | process | process | 0/1 | 0 | replace-visual | `ind.flare.derrick_50m` | far background |
| 35 | FloatingRoofTank | 7 | x -76..87, z 31..98 | 15×8.5×15 | Slab, Ivory, Zinc, Alloy, Structure | process | process 7 | 0/7 | 0 | replace-visual | `ind.tank.floating_roof_15m` |  |
| 36 | Fractionator | 8 | x -82..37, z -5..84 | 3.7×19×3.6 (+7 variants) | Slab, Structure, Alloy, Zinc, Ocher, Oxide +1 | process | process 8 | 0/8 | 0 | replace-visual | `ind.column.fractionator` | height variant per instance (19-43 m) |
| 37 | HeatRecoveryFurnace | 5 | x -89..39, z 5..85 | 7.1×15×10 (+1 variants) | Slab, Structure, Titanium, Midnight, Oxide, Charcoal +3 | process | process 5 | 0/5 | 0 | replace-visual | `ind.heater.fired_box_14m` |  |
| 38 | PipeManifold | 21 | x -84..81, z -18..91 | 4.3×4.5×11 (+1 variants) | Slab, Alloy, Structure, Zinc, Red, Oxide | process | process 17, maintenance 3, inspection 1 | 3/21 | 1 | replace-visual | `ind.manifold.header_station_11m` | low pipes 0.45-1.5 m stay inside footprint |
| 39 | ProcessDeck | 2 | (-76.0, 38.0) yaw -90; (-14.0, 78.0) | 8×14×15 (+1 variants) | Slab, Structure, Zinc, Ocher, Alloy, Oxide | process | process 2 | 0/2 | 0 | replace-visual | `ind.structure.process_deck_3lvl` |  |
| 40 | Pump_Motor_Package | 5 | x -78..74, z 2..2 | 3.5×2.9×6.7 | Slab, Structure, Cobalt, Zinc, Charcoal, Alloy +3 | process | process 3, maintenance 2 | 2/5 | 0 | replace-visual | `ind.pump.package_oh2` |  |
| 41 | SphericalAccumulator | 5 | x -89..88, z 57..97 | 6.7×7.5×6.7 | Slab, Ivory, Structure, Zinc, Titanium | process | process 5 | 0/5 | 0 | replace-visual | `ind.vessel.sphere_6m` |  |
| 42 | TransferGallery | 22 | x -80..80, z -22..48 | 4.8×6.1×16 (+1 variants) | Slab, Structure, Zinc, Alloy, Oxide, Ivory | process | process 18, maintenance 3, inspection 1 | 4/22 | 1 | replace-visual | `ind.rack.gallery_16m` | column bases at the original column positions |
| 43 | Louvers | 8 | x -42..59, z -4..78 | 3.3×2.4×1.5 | Ivory, Structure | utility | process 8 | 2/8 | 0 | replace-visual | `arch.hvac.condenser_bank_louvred` | same box |
| 44 | SolarMast | 11 | x -90..80, z -41..-30 | 1.3×6.9×3.8 (+1 variants) | Slab, Titanium, Midnight, WarmWhite, NightGlass | utility | context 5, entry 3, utilities 2, inspection 1 | 2/11 | 0 | replace-visual | `urb.light.pole_twin_7m` | same base position |
| 45 | TelemetryCabinet | 8 | x -38..44, z -17..43 | 2.2×2.2×0.96 | Slab, Enamel, Titanium, Midnight, Visor | utility | process 7, inspection 1 | 5/8 | 0 | replace-visual | `ind.cabinet.rtu_sunshade` |  |
| 46 | ControlGallery | 1 | (20.9, -45.6) yaw 6 | 17×5.7×10 | Slab, Midnight, NightGlass, Champagne, Titanium, Enamel +6 | building | utilities | 1/1 | 0 | replace-visual | `arch.bldg.control_room`, `arch.int.control_room_dressing` | interior visible through glazing only |
| 47 | OperationsWing | 1 | (-25.0, -51.3) | 16×8.2×11 | Stone, Structure, Glazing, Ivory, Tint, Zinc | building | entry | 1/1 | 0 | replace-visual | `arch.bldg.ops_wing` | same footprint 15.7x11.3, 2 storeys |
| 48 | Workshop | 11 | x -112..112, z 2..140 | 16×5.9×9.3 (+3 variants) | Cobalt, Zinc, Structure, Glazing, Ivory | building | context 8, process 2, maintenance 1 | 0/11 | 0 | replace-visual | `arch.bldg.workshop_shed` |  |
| 49 | ProcessTechnician | 2 | (-3.0, -29.3) yaw -42; (15.0, -46.7) yaw 34 | 0.77×1.8×0.75 (+1 variants) | Lagoon, NavyTextile, Rubber, Skin, Charcoal, Enamel +4 | person | inspection 1, utilities 1 | 2/2 | 1 | upgrade-in-place | `char.worker.process_tech` | keyword 'Technician' -> person + heat; keep renderer |
| 50 | ClimatePlanter | 3 | (11.6, -49.7) yaw 6; (15.9, -49.7) yaw 6; (26.1, -49.7) yaw 6 | 4.5×1.3×2 | Porphyry, Earth, Leaf, Sage | vegetation | utilities 2, entry 1 | 3/3 | 0 | replace-visual | `urb.planter.raised_4m`, `veg.shrub.desert_a` | same box |
| 51 | DatePalm | 6 | x -96..69, z -31..-31 | 6×6.3×7 | Bark, Sage, Leaf, LeafDark | vegetation | context 5, inspection 1 | 1/6 | 1 | replace-visual | `veg.palm.date_a`, `veg.palm.date_b`, `veg.palm.date_c` | trunk at the original pivot; irrigated base |
| 52 | GhafTree | 21 | x -134..111, z -67..-63 | 4.7×5.1×5 (+20 variants) | Bark, GhafLeaves | vegetation | entry 20, context 1 | 0/21 | 0 | replace-visual | `veg.tree.ghaf_a`, `veg.tree.ghaf_b`, `veg.tree.ghaf_c` | trunk at the original pivot |
| 53 | KerbMarker | 9 | x -35..6, z -30..-5 | 0.18×0.58×0.18 (+1 variants) | Midnight, Ice | prop | process 5, inspection 4 | 9/9 | 1 | replace-visual | `urb.bollard.route_marker` | same base |
| 54 | ServiceTote | 1 | (-4.0, -27.2) yaw 15 | 0.98×0.57×0.81 | Ocher, Midnight, Titanium | prop | inspection | 1/1 | 1 | replace-visual | `prop.case.service_tote` |  |
| 55 | ADNOCGreenbelt / ADNOCGreenbeltNN (unique meshes) | 60 | x -232..230, z 120..212 | 5.3×5.6×5.8 (+59 variants) | GhafSilhouette | distant | context 60 | 0/60 | 0 | replace-visual | `veg.impostor.ghaf_cluster` | thinner desert planting; fewer, lower cards |

Non-environment roots are kept:

| Root | Position | Why it stays |
|---|---|---|
| `Late morning sun` | — | sun, see §6 |
| `VR field operator` and its camera | (−71,40,−93) | contract 2 |
| `Adaptive geometry and environment lighting` | — | `AdaptiveDetails` |
| `Stack plume` | (40,50.3,93) | `TrainingPlume` at the flare tip. The new flare tip stays within ±0.5 m of it. |
| `Ceiling fixture 1` | (21,4.2,−46) | light inside `ControlGallery`. It is kept and lights the interior dressing. |

### 3.2 Catalogue and detection objects: design briefs (upgrade-in-place)

| Id | Envelope (world x·y·z m), bounds class | New asset | Must keep (quiz, FX, contract) | Detail targets |
|---|---|---|---|---|
| `DOCK-D01` | 2.17·0.86·1.21, yaw −4°, < 4.5 (2.63) | `rob.dock.service_cradle#D01` | The cradle top where the rover rests (home snaps to y 0.45). The rover itself is untouched. | Contact rails, guide funnels, status LED bar, conduit into the plinth, "D-01" tag |
| `MET-M01` | 1.54·2.05·0.72, < 4.5 (2.66) | `ind.instr.env_monitor_mast#M01` | footprint; "Environmental mast" | 2" mast on base plate, ultrasonic wind head, radiation shield, 2 gas heads with weather guards, junction box, 0.6 × 0.5 PV panel facing south (−z) at 25° tilt |
| `VALVE-V107` | 6.2·3.4·3.6, 4.5–9 (7.93) | `ind.skid.valve_manifold#V107` | Any dial gauge visible on the skid must read **4.2 bar**, because the quiz dial is the separate teal `GaugeReadout` (−6.4,−29.1). The skid's north edge at z −24.2 stays against the rack (risers A-01). | Plinth (grout, M24 anchors), skid frame, 2 × DN150 class 300 gate valves with red handwheels, a control valve, flanged headers (12 × M20 bolts), grated access platform with stair and handrails (**kit hero**), local control panel LCP-107 with sunshade (**kit hero cabinet**) |
| `RACK-P203` | 16.08·6.08·4.75, 9–30 (17.84) | `ind.rack.gallery_16m#P203` | Column bases at the original positions. Support reference **P-203** stencilled on the support nearest `SupportTag` (east end, x ≈ 7–8). | Two tiers, 10–14 pipes DN50–450, some insulated (aluminium jacket with bands), pipe shoes and guides, fireproofing to tier 1, a cable ladder tier (A-02), column pedestals with base plates |
| `HX-E08` | 9.4·2.61·3.82, 9–30 (10.48: must stay > 9) | `ind.hx.shell_tube_pair_9m#E08` | bounds class | Two BEM shells Ø0.9 × 7.5 m on saddle piers, channel heads with 24-bolt covers, DN200 nozzles, insulated hot shell, removal davit, name plate "E-08" |
| `PUMP-P14` | 3.5·2.92·6.65 (local L 6.65 along z), yaw −90°, 4.5–9 (8.06) | `ind.pump.package_oh2#P14` | Volute and mechanical seal at the **south** end. Seal near (9.8, 1.2, −0.7), the vapour FX point. Shaft centreline ≈ 1.0–1.2 m above grade. | OH2 pump, coupling guard, 75 kW TEFC motor (finned, terminal box), drip-rim baseplate, DN200 suction strainer and gate, DN150 discharge check and gate, gauges, seal pot, push-button station, earthing. Riser to the fin-fan (A-05). |
| `TANK-T101` | 15.43·8.53·15.45, 9–30 (23.44) | `ind.tank.floating_roof_15m#T101` | External **spiral stair** whose foot is in the west–south-west quadrant, near `TankTag` (−30.9,−3.5). Shell identification plate **T-101** beside the stair foot. | 6 shell courses with weld seams, wind girder, rolling ladder, roof drains, 4 foam chambers, level gauge, ring-wall foundation, earthing bosses |
| `ProcessTechnician` ×2 | 0.77·1.82·0.75 | `char.worker.process_tech` | Name, renderer, ±10 % bounds. These are vision "person" detections and heat. | Coverall, white helmet, glasses, gloves, boots, tablet or radio. Static pose. |

**P-15.** The `Pump_Motor_Package` at (20,1.9) is the "standby pump P-15" named in the incident text. It gets a "P-15" tag and shares the suction header with P-14 (A-06).

### 3.3 Add-new content

| Id | What | Rectangle x0..x1, z0..z1 (height) | Inside the volume? | Rule | Priority |
|---|---|---|---|---|---|
| A-01 | Riser spools V-107 → rack tier 1 (2 × DN150, LR elbows, flanges) | −9..−3, −24.6..−24.0 (y 3.4→≈4.3) | yes | inside the overlap of the two footprints | P3 |
| A-02 | Cable ladder tier (600 mm) plus drops on P-203 and racks (−16,−22), (16,−22) | −24..24, −24.4..−19.6 (≥ 4.8) | yes | inside the rack footprints | P3 |
| A-03 | Manifold (0,−18.3) ↔ rack risers | −5.4..5.6, −20.45..−19.6 | yes | footprint overlap | P3 |
| A-04 | Overhead spool from the drum (−6,−14) top nozzle to the manifold | −3..−1, −16.2..−15.2 (underside ≥ 2.6) | yes | overhead link | P3 |
| A-05 | P-14 discharge riser to the fin-fan inlet header | 8.25..11.75, −1.4..0.65 | yes | footprint overlap | P3 |
| A-06 | P-14/P-15 common suction header, DN200 at 3.0 m, supported on the cooler and pump skids | 11.75..18.25, 0..2 | yes | overhead link | P3 |
| A-07 | Ground detail: saw-cut joints 6 m, sealant, oil stains under the pumps and skid, sand drifts at kerbs, tyre wear, gravel texture on the sand verges | whole inspection zone | yes | flush ≤ 0.03 m | P3 |
| A-08 | Signs mounted on existing objects (S-A01..S-A09) | see §5 | yes | wall-mounted ≤ 0.35 m | P3 |
| A-09 | Desert terrain (near ring flush), sky panorama, dune ring, and the silhouettes visible from the P3 views | site-wide | flush inside | rule 1 / free outside | P3 |
| A-10 | Main gate: gatehouse 8 × 5 × 3.5, road canopy 8 × 14 × 6.5, two boom barriers, kerbed island | 110..126, −46..−28 | no | free | P4 |
| A-11 | Perimeter palisade fence 2.4 m: x −120..120, z −59.5..118, gate opening at A-10 (≈ 830 m, ≈ 277 panels) | ring | no (z −59.5 < −54.81) | free | P4 |
| A-12 | Substation: 2 × 2.5 MVA transformers, RMU kiosk, prefab switch room 12 × 4 × 3.5, oil bund, fence, gravel | 33..46, −56..−44 | no | free | P4 |
| A-13 | Staff car park, 24 bays with cantilever shade canopies and 6 parked pick-ups (lowercase names, not detected) | −63..−40, −57..−43 | no | free | P4 |
| A-14 | Laydown yard: pipe spool racks, cable drums, 20 ft container, forklift | 89..97, −28..−16 | no | free | P4 |
| A-15 | Maintenance shed: `Workshop` (65,2) replaced open-sided so the two pumps inside are visible; crane beam, pallet racks inside the footprint | 55.5..74.5, −3.5..7.5 | no | footprint | P4 |
| A-16 | Distant context: process silhouette clusters at 300–700 m (N, NE, E, NW, W), 132 kV pylon line along z ≈ −380 (300 m spacing), desert highway east from the gate with lights every 40 m for 300 m, far terrain ring to ≥ 950 m | ring | no | free | P4 (sectors seen in P3 views first) |
| A-17 | Control-room dressing behind the `ControlGallery` glazing: console desks, video wall, ceiling grid, blinds | inside 12.7..29.2, −50.8..−40.4 | yes (inside the obstacle) | footprint | P4 |
| A-18 | Process-zone interconnections: overhead piping between units, trays on all 22 rack modules, platforms and ladders on columns | process plots | partly | rules 2–4 | P4 |
| A-19 | Flare knock-out drum and flare header to `FlareDerrick` (40,93); exact spot in free ground east of the derrick | ≈ 44..52, 86..96 | no | free | P4 |
| A-20 | Windsocks on the `ControlGallery` roof and in the substation | — | roof / no | footprint | P4 |

### 3.4 Needs approval (not in the plan unless you say so)

1. **Real agency name on in-world graphics.** A GraphicsAtlas tile reads "ADNOC · عمليات المصفاة · Process operations 04". Its UV owner is `ControlGallery` or `CompressionModule`; this will be confirmed in P2.
   - The proposal is to replace it with fictional text (§5).
   - The scene name `ADNOC_InspectionV8` and the UI site names are **not** changed (contract).
2. **Free-standing safety items on walkable ground near the route**: eyewash/shower at (−11,−27), extinguisher stands on the rack line, a fire monitor at (−1,−29).
   - Option a: add them as NavMesh obstacles. This **changes the fingerprint**.
   - Option b (default): leave them out and wall-mount the extinguishers on rack columns.
3. **If P2 confirms that HX-E08 and TANK-T101 are unreachable islands**, any ramp or fix changes walkable space. The default is to keep the baseline behaviour.
4. **Invisible NavMesh edges on the spine road** at x −37.56 and 29.78: the robot stops in the middle of an open road. Making this legible needs objects on walkable ground. The default is to leave it as it is.
5. **Restyling the V8 consoles and plates** (Briefing/Overview console, Station 1–3, `GaugeReadout`, `SupportTag`, `TankTag`).
   - They are contract objects and dominate several views.
   - The option is upgrade-in-place of the housing with the display-face UVs preserved. The default is keep.
6. **People:** `ProcessTechnician` needs a person-model source, either MakeHuman (CC0 output) or a CC0 intake.
   - Procedural Blender people would not pass review.
   - The default for P3 is to keep the original if no source is approved.

## 4. Asset list for this site

Full specifications (dimensions, materials, variants, LOD, collision) are in `asset-catalog.md`. Counts are instances in this scene.

**P3 benchmark subset, in build order.** dock → MET-M01 → VALVE-V107 → RACK-P203 → HX-E08, then PUMP-P14.

| # | Asset id | Count | Used for |
|---|---|---|---|
| 1 | `terr.desert.base_adnoc` (near ring), `terr.gravel.verge`, `sky.pano.adnoc` | 1 / — / 1 | ground and sky in every P3 view |
| 2 | `urb.road.carriageway_fit` + `urb.marking.decal_set` + `decal.ground.*` | 2 (spine road segment, N-S road) | dock and route roads |
| 3 | `ind.slab.plot_fit`, `ind.slab.pad_fit` | 2 / 4 | west and east south plots, console pads |
| 4 | `urb.kerb.straight_1m` (basalt kerb strips) | ≈ 150 m in view | plot edges |
| 5 | `rob.dock.service_cradle#D01` | 1 | DOCK-D01 |
| 6 | `sign.monument.site_id` | 1 | `PlantIDBoard` (−4,−31) |
| 7 | `veg.palm.date_b` + `veg.palm.base_irrigated` | 1 | palm (−5.7,−31) |
| 8 | `ind.instr.env_monitor_mast#M01` | 1 | MET-M01 |
| 9 | `ind.skid.valve_manifold#V107` (uses `ind.valve.gate_rs`, `ind.pipe.*`, `ind.platform.grating_access`, `ind.cabinet.control_2door`, `ind.found.plinth`) | 1 | VALVE-V107 |
| 10 | `prop.case.service_tote`, `urb.bollard.route_marker` | 1 / 4 | route props |
| 11 | `ind.rack.gallery_16m#P203` + `ind.rack.gallery_16m` (2 neighbours) + `ind.cable.tray_ladder` | 1 + 2 | rack P-203, A-02 |
| 12 | `ind.pipe.*` (run DN50–300, LR elbows, flanges with bolts, tees, reducers, shoes) | est. 120 m of pipe, 40 elbows, 70 flange pairs | A-01, A-03, A-04 |
| 13 | `ind.manifold.header_station_11m` | 1 | (0,−18.3) |
| 14 | `ind.vessel.horizontal_drum_11m` | 2 | (−6,−14), (−6,−7) |
| 15 | `ind.hx.shell_tube_pair_9m#E08` | 1 | HX-E08 |
| 16 | `ind.pump.package_oh2#P14`, `ind.pump.package_oh2` (P-15) | 1 + 1 | PUMP-P14, P-15 (20,1.9) |
| 17 | `ind.cooler.air_fin_fan_11m` | 1 | (11,−2) |
| 18 | `ind.cabinet.rtu_sunshade` | 3 | (10,−17), (14.7,−17), (21,4.7) |
| 19 | `urb.light.pole_twin_7m` | 2 | (−16,−30), (14,−30) |
| 20 | `urb.drain.trench_grate_4m` | 2 | (−10,−28), (15,−28) |
| 21 | `sign.*` S-A01..S-A09 | 9 | §5 |
| 22 | `ctx.ind.silhouette_cluster_*`, `terr.dune.ring` | sectors seen from V1/V2/V7/R0 | horizon |
| 23 | `char.worker.process_tech` | 1 | (−3.0,−29.3). **Only if a person source is approved; otherwise keep.** |

**P4, the rest of ADNOC.** Backgrounds and non-walkable areas come first.

| Asset id | Count | Zone |
|---|---|---|
| `terr.desert.base_adnoc` (outer), `terr.dune.ring`, `ctx.ind.silhouette_cluster_a/b/c`, `ctx.elec.pylon_132kv`, `ctx.road.desert_highway` | 1 / 1 / ≈ 8 / ≈ 6 / 1 | context |
| `veg.impostor.ghaf_cluster` (replacing 60 greenbelt cards; target ≈ 30) | 60 → 30 | context |
| `arch.bldg.workshop_shed`: 10 closed (8 far sheds at z 140 with LOD1–2 only, plus (−72,55) and (27,86)) and the open-sided variant at (65,2) | 10 + 1 | context / process / maintenance |
| `ind.column.fractionator` (4 height variants) | 8 | process |
| `ind.tank.floating_roof_15m` | 7 | process |
| `ind.vessel.sphere_6m` | 5 | process |
| `ind.heater.fired_box_14m` | 5 | process |
| `ind.compressor.package_14m` | 4 | process |
| `ind.structure.process_deck_3lvl` | 2 | process |
| `ind.flare.derrick_50m` (+ KO drum A-19) | 1 | process |
| `ind.hx.shell_tube_pair_9m` | 8 | process / maintenance |
| `ind.cooler.air_fin_fan_11m` | 6 | process |
| `ind.vessel.horizontal_drum_11m` | 22 | process / context |
| `ind.manifold.header_station_11m` | 20 | process |
| `ind.rack.gallery_16m` | 20 | process |
| `ind.pump.package_oh2` | 4 | process / maintenance |
| `ind.cabinet.rtu_sunshade` | 5 | process |
| `arch.hvac.condenser_bank_louvred` | 8 | process |
| `ind.gantry.road_sign_10m` | 1 | process |
| `urb.road.carriageway_fit` (other 17 road pieces), `urb.marking.decal_set` | 17 | all |
| `ind.slab.plot_fit` (other 10 plots) | 10 | process |
| `urb.drain.trench_grate_4m` | 10 | process |
| `urb.bollard.route_marker` | 5 | process |
| `arch.bldg.control_room` + `arch.int.control_room_dressing` | 1 | utilities |
| `arch.bldg.ops_wing` (ADNOC admin variant) | 1 | entry |
| `ind.elec.substation_compact` (A-12) | 1 | utilities |
| `arch.bldg.gatehouse`, `arch.canopy.gate_canopy`, `urb.barrier.boom_gate_6m` (A-10) | 1 / 1 / 2 | entry |
| `urb.fence.palisade_2.4m` (A-11) | ≈ 277 panels | entry / context |
| `urb.shade.parking_canopy`, `veh.service.pickup` (A-13) | 5 / 6 | entry |
| `ind.laydown.*`, `veh.forklift_3t` (A-14) | ≈ 12 / 1 | maintenance |
| `urb.light.pole_twin_7m` | 9 | entry / context |
| `urb.planter.raised_4m` + `veg.shrub.desert_a` | 3 | utilities / entry |
| `veg.palm.date_a/b/c` | 5 | entry |
| `veg.tree.ghaf_a/b/c` | 21 | entry |
| `ind.safety.windsock` | 2 | utilities |
| `sign.*` S-A10..S-A24 | §5 | all |

## 5. Signage (ADNOC)

All texts are fictional. ID-only tags have no Arabic. **Every Arabic string: needs fluent reviewer.** Sign textures are to be rendered with a shaping-capable renderer (§5 in `signage.md`). Never reverse Arabic by hand.

| Id | Location (x, z, mount) | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-A01 | `PlantIDBoard` replacement (−4,−31), monument, same base | PROCESS AREA 4 · SOUTH ACCESS | منطقة المعالجة ٤ · المدخل الجنوبي | 4.8 × 3.35 | needs fluent reviewer |
| S-A02 | rear face of S-A01 | PPE REQUIRED BEYOND THIS POINT (helmet, glasses, safety shoes pictograms) | معدات الوقاية الشخصية إلزامية بعد هذه النقطة | 1.2 × 0.9 panel | needs fluent reviewer |
| S-A03 | S-A01 lower panel | NO SMOKING | ممنوع التدخين | 0.4 × 0.6 | needs fluent reviewer |
| S-A04 | rack P-203 column faces (−8,−24.4) and (8,−24.4) | TRANSFER GALLERY B | ممر الأنابيب ب | 1.2 × 0.4 | needs fluent reviewer |
| S-A05 | support stencil on P-203 (x ≈ 7.5) | P-203 | — (ID only) | 0.5 × 0.15 | ID only; must match the quiz |
| S-A06 | equipment tags: skid, pumps, exchanger, mast, dock | V-107 · P-14 · P-15 · E-08 · M-01 · D-01 | — (ID only) | 0.25 × 0.12 | ID only |
| S-A07 | tank shell beside the stair foot (≈ −30,−3) | T-101 | — (ID only) | 0.8 × 0.3 stencil + plate | ID only; must match the quiz |
| S-A08 | pole-mounted on `SolarMast` (−16,−30) and (14,−30) | ASSEMBLY POINT A2 | نقطة التجمع A2 | 0.6 × 0.9 | needs fluent reviewer |
| S-A09 | floor stencil next to `DOCK-D01` (yellow hatch) | ROBOT DOCK · KEEP CLEAR | محطة الروبوت · اترك المكان خالياً | 3.0 × 0.74 | needs fluent reviewer |
| S-A10 | `ProcessStencil` replacements (−11.5,−27.3), (−31,−10.8) | INSPECTION ROUTE | مسار الفحص | 3.0 × 0.74 | needs fluent reviewer |
| S-A11 | `AccessGantry` panel (2,7.2) | TRANSFER GALLERY B · PROCESS AREA 4 | ممر الأنابيب ب · منطقة المعالجة ٤ | 4.0 × 1.0 | needs fluent reviewer |
| S-A12 | `ControlGallery` fascia (plaza side) | CONTROL ROOM | غرفة التحكم | letters 0.45 high, 3.5 m long | needs fluent reviewer |
| S-A13 | `ControlGallery` door | AUTHORISED PERSONNEL ONLY | للمصرح لهم فقط | 0.4 × 0.3 | needs fluent reviewer |
| S-A14 | `OperationsWing` entrance canopy | ADMINISTRATION · RECEPTION | الإدارة · الاستقبال | 3.0 × 0.5 | needs fluent reviewer |
| S-A15 | gatehouse A-10, facing east | MAIN GATE · GATE 1 | البوابة الرئيسية · البوابة ١ | 3.0 × 1.0 | needs fluent reviewer |
| S-A16 | gatehouse A-10 | ALL VISITORS REPORT TO SECURITY | على جميع الزوار مراجعة الأمن | 1.5 × 0.6 | needs fluent reviewer |
| S-A17 | boom barriers A-10 | STOP | قف | Ø0.75 octagon | needs fluent reviewer |
| S-A18 | perimeter fence, every 50 m | NO ENTRY WITHOUT PERMIT | ممنوع الدخول بدون تصريح | 0.6 × 0.4 | needs fluent reviewer |
| S-A19 | substation gate A-12 | SUBSTATION | محطة كهرباء فرعية | 1.2 × 0.4 | needs fluent reviewer |
| S-A20 | substation fence | DANGER – HIGH VOLTAGE | خطر – جهد عالٍ | 0.4 × 0.6 | needs fluent reviewer |
| S-A21 | maintenance shed (65,2) | WORKSHOP | الورشة | letters 0.5 high | needs fluent reviewer |
| S-A22 | rack and gantry facing the tank areas (north plots) | TANK FARM | منطقة الخزانات | 1.2 × 0.4 | needs fluent reviewer |
| S-A23 | around the flare (40,93), r ≈ 15 m | FLARE AREA – NO ENTRY | منطقة الشعلة – ممنوع الدخول | 0.6 × 0.4 | needs fluent reviewer |
| S-A24 | car park A-13 | STAFF PARKING | مواقف الموظفين | 1.2 × 0.4 | needs fluent reviewer |
| S-A25 | `SolarMast` poles on the spine road | SITE SPEED LIMIT 15 | حد السرعة في الموقع ١٥ | Ø0.6 + plate 0.6 × 0.2 | needs fluent reviewer |
| S-A26 | rack columns, every second bent | FIRE EXTINGUISHER | طفاية حريق | 0.2 × 0.3 | needs fluent reviewer |
| S-A27 | pipe markers on rack lines and risers | service code + flow arrow (e.g. "PW-201 →") | — (code only) | band 0.3 | ID only |

**Existing text with a real-agency reference:** the atlas tile "ADNOC · عمليات المصفاة · Process operations 04". **Needs your decision.** The proposed replacement is "PROCESS OPERATIONS · UNIT 04 / عمليات المعالجة · الوحدة ٠٤".

**Functional plates stay unchanged:**
- `GaugeReadout` (4.2 bar);
- `SupportTag` (P-203);
- `TankTag` (T-101).

## 6. Lighting, sky and horizon

**Sun.**
- **As authored:** `Late morning sun` gives elevation 35.5° and azimuth −142.7° (`SiteLook`: atan2(x,z) of the toward-sun vector).
  - With +z north, that is a compass bearing of **217.3° (south-west)**. The authored values are confirmed in the baseline log.
- **At runtime:** `SiteLook` keeps the azimuth and clamps elevation to 32–42°, so the runtime sun is the same 35.5° / 217.3°. Rotation Euler(35.5, 37.3, 0).
- **Light:** intensity 2.15, colour (1.00, 0.96, 0.88), Filmic 0.5.
- **Ambient:** trilight sky (0.40, 0.54, 0.78), equator (0.64, 0.65, 0.66), ground (0.50, 0.44, 0.35).
- **Haze:** (0.72, 0.80, 0.88), density 0.0021.
- The bake uses exactly these values. Direct sun stays realtime.
- **Date/time approximation (documented):**
  - Abu Dhabi 24.45° N, 54.38° E, GST (UTC+4), NOAA solar-position formulae.
  - **22 November, 14:16 GST** gives elevation 35.7° and azimuth 217.6°, within 0.5°.
  - An alternative is 15 January, 14:40 GST (34.8° / 217.1°).
  - The light's name says "late morning", but the geometry is early afternoon. No rename is needed; the name is not part of the contract.
- **Shadows:** they fall to the north-east (bearing 37°), at 1.40 × object height. The south faces of the admin buildings are lit, so V1, looking north, has the sun behind-left.

**Sky panorama.**
- Replace the 1536 × 768 `ADNOCSky.jpg` with a cloud panorama of at least 4096 × 2048 (≈ 11 px/°).
- Content: clean afternoon, thin high cirrus, warm desert haze band near the horizon.
- **No sun disc in the texture.** `Sky.shader` draws the sun from `_SunDir`.
- Shader mapping: u = 0.5 + atan2(z, x)/2π, v = 0.5 + asin(y)/π. The sun sits at **u ≈ 0.146, v ≈ 0.697**. Light the clouds from that side.
- Generation: either the P2 CC0 HDRI `drakensberg_solitary_mountain_puresky` (sun ≈ 34°), rotated to this u/v with its sun disc removed (see `asset-catalog.md` §14), or a Blender Nishita sky with procedural clouds rendered as an equirect on the CPU with a deterministic seed.

**Horizon and distance (plan).**

| Distance | Content | Notes |
|---|---|---|
| 0 m to volume + 5 m | flat sand and gravel at exactly −0.24 | rule 1 |
| volume edge to 150 m | gravel plain with gentle ±0.3 m relief | outside the volume only |
| 300–700 m | industrial silhouette clusters, 20–60 m tall: N (0, 450), NE (300, 330), E (450, −60), NW (−300, 380), W (−460, −60) | single-atlas material, ≤ 8 k triangles each |
| 550–850 m | dune ring, 4–18 m, mostly S and SW | hides the 600 m `Landscape` edge |
| z ≈ −380 | pylon line, 34 m pylons every 300 m, x −800..800 | |
| ≥ 950 m | terrain extends to beyond the 900 m far clip | |
| — | **no green**: the greenbelt cards are replaced by ≈ 30 sparse ghaf impostors | |

**Baking and probes.**
- Baked indirect on the CPU progressive lightmapper. Lightmap UV2 on all new Scenery.
- Light probes along the route (1 m grid, 0.5 / 1.5 m height) for the robot and dynamic FX.
- Reflection probes:
  - at the valve skid (−3, 2.5, −25), 12 × 6 × 10 box;
  - at the pump (10, 2.5, −3);
  - one site probe (0, 6, −20).
- Contact shadows must come from baked AO and the bake, not SSAO; SSAO is not running in the player (see `architecture.md`).

## 7. Open items for the integrator and reviewers

- **P2 test:** log `CalculatePath` status for every stop (see §2.1 C) and compare baseline vs candidate. Also compare the vision counts (10 / 2 / 0) at the fixed poses.
- **Bounds:** confirm the bounds of each upgraded catalogue mesh: < 4.5 (DOCK-D01, MET-M01), 4.5–9 (VALVE-V107, PUMP-P14), 9–30 (RACK-P203, HX-E08, TANK-T101).
- **Rack tier heights:** confirm against `TransferGallery.asset` before A-01 to A-03. Racks are 6.08 m tall, and the tiers look like ≈ +4.3 and ≈ +5.6 m in V2.
- **Atlas tile:** confirm which mesh carries the "ADNOC" atlas tile (UV inspection).

## 8. Method and reproducibility

All figures in the three site documents come from a **read-only** parse. Nothing was run in Unity or Blender, and no player was started.

**Inputs.**
- The scene YAML: GameObject, Transform, MeshFilter, MeshRenderer and colliders.
- The mesh `.asset` files: `m_LocalAABB` for sizes, and vertex and index buffers for the walkability raster.
- The mission and Live Ops JSON files, and `nav.json` from the baseline.
- The production overview maps in `~/.local/share/TatweerXR/LiveOps/maps`.

**Scripts:** `tools/` (`run_all.sh` runs everything from an empty scratch directory). A second run reproduced the replacement tables byte for byte.

**The walkability raster is an approximation, not Recast.**
- Cell size 0.2 m. Obstacles are geometry between local ground + 0.35 and + 1.8 m. Eroded by 0.42 m. 0.35 m step tolerance.
- It covers ground level only. Its connected ground areas (A 3038, C 4237, P 2948 m²) are smaller than `nav.json` (4248 / 6605 / 6890 m²), which also counts rooftops and islands.
- Use it for placement guidance only. **The NavMesh fingerprint is the only acceptance test.**

**Sun positions:** NOAA solar-position formulae for 24.45° N, 54.38° E, UTC+4 (`tools/sun.py`).
