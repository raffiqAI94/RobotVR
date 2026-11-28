# Civil Defence-inspired emergency campus: zones, replacement map, assets, signs, light (P1)

| | |
|---|---|
| Scene | `Assets/TatweerXR/ShowcaseV8/Scenes/CivilDefence_InspectionV8.unity` (parsed read-only: 310 GameObjects, 301 under `CivilDefence environment`) |
| Live Ops script | `Assets/TatweerXR/LiveOps/Resources/LiveOps/CivilDefence_InspectionV8.json` |
| Catalogue | `Assets/TatweerXR/ShowcaseV8/Missions/CivilDefence.json` (7 instruments) |
| Baseline | `Captures/baseline2/unity/civildefence/` (nav SHA-256 `124e799c…3fa106`, identical to `Captures/baseline/`) |
| Status | **Design only (P1).** No scene, asset, code or setting was changed. Coordinates are scene metres. |
| Companion files | `asset-catalog.md`, `signage.md`, `img/civildefence-zones.png`, `img/civildefence-map-corridor.png`, `img/civildefence-walkable.png` |

## 0. Summary

- **Layout.** The station is a single 99 × 58 m concrete yard (top +0.22) with:
  - a four-bay appliance hall on the north side;
  - an admin wing and covered walk on the west;
  - the generator yard, equipment annex and drill tower on the east;
  - streets to the south (z −29..−19) and north (z 46.5..55.5).
- **Reachable ground is clean-edged.** It is the yard slab inside the NavMesh volume. The yard stands 0.46 m above the surrounding sand, so the streets, verges and everything off the slab are unreachable.
  - That makes the street, entrance canopy, boundary wall, services building and car parks **free to build without touching walkable space**.
- **The garage bays are an existing reachable semi-interior.** The four appliance bays are open-fronted, and the robot can drive under the hall roof.
  - `SCBA-R2` stands inside bay 3, and its aim point is inside the hall.
  - `baseline.md` says no reachable interior exists. My approximate analysis disagrees for these bays; **QA should confirm**.
  - All six kit heroes can be built inside the hall footprint without changing walkable space: fire-rated door, sprinkler branch, HVAC duct, hose reel, vehicle bay assembly, electrical panel.
- **Kit zones not in the scene:**
  - Underground parking: not in the current scene. It becomes background and visible context only. New traversable space needs your approval.
  - The underground parking is represented by the non-traversable portal C-05 plus surface parking C-08.
  - Accessible interiors of the adjacent commercial building and the admin reception do not exist. They are proposed as non-traversable dressing: shallow shopfront dressing in the building zone, and the reception behind the glazing (C-09).
- **Real-name signs.** The hall crest reads "ABU DHABI · Civil Defence · الدفاع المدني · 07". Fictional replacements are proposed in §5 and **need your decision**.
  - The station numbering is also inconsistent: the crest says 07 and the ID board says "RESCUE STATION 04". The proposal is to unify on **07**.

## 1. Site frame

- **Axes:** +x east, +z north.
- **Ground levels:** sand −0.24, road top +0.075, yard slab top +0.22, console pad +0.41.
- **Patrol.**
  - Dock: `ROVER-R2`, which is both the rover and a catalogue id.
  - Route: → `HYDRANT-H3` → `RESCUE-UNIT-01` → `HOSE-H4` → `SCBA-R2` → `GEN-G02` → `TOWER-T2` → dock.
  - The incident is at `GEN-G02` (fire FX) at aim + offset = (13.87, 1.34, 4.08), the generator's west end.
  - `Generator exercise vapour` (15.1,1.92,3.9) is hidden by name at runtime.
- **Route area:** x −19.59..27.66, z −9.93..22.75.
- **NavMesh volume** (±20 m, `RobotSite.cs:212`): x −39.59..47.66, z −29.93..42.75.
  - **Note:** the yard's west strip x −53.5..−39.6 lies *outside* the volume, so it has no NavMesh.
- **Overview map:** span 77.26 m, x −34.59..42.66, z −32.22..45.04.
- **Haze:** exp² density 0.0023, so 50 % at ≈ 362 m and 10 % at ≈ 660 m.
- **Detection baseline:** "11 things · 2 people · 2 vehicles · 84 colliders". The 2 vehicles are `Fire_Engine_7m` ×2.

![zones](img/civildefence-zones.png)

## 2. Zone map

| Zone | Kit intent | Scene rectangle x0..x1, z0..z1 | Main existing objects | Reachable now | Remaster intent |
|---|---|---|---|---|---|
| **entry** | UAE-style covered entrance and adjacent street | −90..90, −32..−8.5 | South street (170 × 10), verge; south apron with `StationIDBoard` (−31,−15), `Incident_Inspection_Kiosk` (−33,−9), `Bench` ×3, `ClimatePlanter` ×2, `SolarMast` ×4 (z −14); dock island (Briefing/Overview console, relief map, `ROVER-R2`, `RobotServiceCradle`) | apron yes; street and verge no | Street with lay-by, crossing and AC bus shelter (C-07). Covered pedestrian entrance canopy with posts on the sand (C-03). Boundary wall and vehicle-exit kerb line (C-04). Monument sign. |
| **garage** | Vehicle bays, static emergency vehicles, equipment racks | −30..7.5, −8.5..41 | `ApplianceHall` (37 × 18, 4 open bays), `RescueHallCrest` canopy, `HallRoofDetails`. `Fire_Engine_7m` (−24.5,14.1) on the apron and (−6.5,24.1) in a bay. `RESCUE-UNIT-01` (−15.5,1.2) with `RescueCabGlazing` and `RescueApplianceMarkings`. `HOSE-H4`, `HoseTrolley`, `SCBA-R2` (−2.5,22.3, in the bay), `TrenchDrain` ×10 (z 16.2), `Bollard` ×5 (z 17.7), `BayApronStencil` ×4, `ApronWetPatch` ×2, Station 1 + `EngineTag`, Station 2 + `HydrantTag`, `RescueSpecialist` (−11.7,−1.9) | yes: apron **and bays** | Credible bay assembly: roller shutters (open), exhaust-extraction rails, bay markings. **Interior fit-out C-01** with all six kit heroes. Detailed appliances. |
| **admin** | Reception, administration, connected corridors | −53.5..−30, −8.5..41 | `OperationsWing` (−39,25.7), `CoveredWalk` (−37,15), `Louvers` ×2 (z 36) | slab with x > −39.6 yes; building no | Admin and reception block with a covered entrance (cantilever, no posts on reachable slab). Reception dressing behind the glazing (C-09). **Surface staff parking with shade canopies on the slab strip outside the volume (C-08)**, which also makes the NavMesh edge at x −39.6 legible. |
| **services** | Mechanical/electrical rooms, HVAC, fire systems | 7.5..47.7, −8.5..41 | `GEN-G02` (15,4), Station 3 + `GenLamp`, `HYDRANT-H3` (8,−3), `Fire_Hose_Reel_Station` ×4, `Emergency_Incident_Cone` ×12 (drill lane), `EquipmentAnnex` (13.1,21.9) + `ReadinessRack`, `HoseTrolley` ×2, `PortableLamp`, `RescueSpecialist` (12.8,15.9), `TOWER-T2` (30.6,26), `Traffic_Control_Barrier` ×4 (z 38), `Louvers` ×2 | yes (slab) | Generator yard detail (drip tray, cable, wall-mounted distribution board on the annex). **MEP and fire-pump building with water tanks and chillers, east of the yard and outside the volume (C-06)**, non-traversable. Drill tower with dry riser. |
| **building** | Adjacent commercial building and existing accessible interiors | −60..60, 44..80 | North street (170 × 9), `Workshop` ×4 (z 65) | no | Replace the four workshop sheds with a 2–3 storey commercial frontage: shopfronts, offices, roof screens, and a basement ramp. **No accessible interiors exist.** Shopfront interiors are shallow dressing only. |
| **parking** | Underground parking, exits and stairwells | **not in current scene** | — | — | **Not in the current scene: background and visible context only. New traversable space needs user approval.** Represented by C-05, an underground car-park portal (ramp, headroom frame, stair/lift kiosk with EXIT signs) at x −76..−65, z −6..12 (west of the date-palm row at x −59.6). It is outside the volume and on unreachable sand. Plus C-08 surface parking. |
| **context** | Parking, landscape, neighbouring architecture | everything else | `Landscape` (green), `GhafTree` ×129 (rows around the site), `DatePalm` ×10 (x −59.6 / 53.4), `CivilDefenceGreenbelt0-17` (z 95–110), road ends | no | Desert terrain, thinned ghaf belts with irrigated beds, palm rows, low-rise villa context N and E, dunes S and SW |

**Kit views and zones.**

| View | Kit label | Zone | Must show |
|---|---|---|---|
| V1-approach (−5,1.75,−24) yaw −10 | campus approach | entry | Street with markings and kerbs, entrance canopy, boundary, station fascia, hall and tower |
| V2-bays (−6,1.75,2) yaw −15 | vehicle bay overview | garage | Bays with shutters and interior services, appliances |
| V3-scba (−4,1.65,16.5) yaw 14 | hose reel or cabinet close-up | garage (bay 3) | SCBA rack (hero), bay interior, wall panel, sprinkler and duct overhead |
| V3b-hose (−17.8,1.4,5.3) yaw −37 | hose reel close-up | garage | Hose trolley (hero), apron surface, trench grate |
| V4-parking (−20,1.2,−10) yaw 90 | parking floor and curb | entry/admin apron | Yard surface with joints, stains and markings. The kerb and boundary line at z −17.4. |
| V5-service (19.5,1.7,−3.5) yaw −38 | mechanical/service room | services | Generator yard. **There is no mechanical room interior.** The plant building C-06 sits outside this view's frustum. **Proposed:** keep V5 as an exterior stand-in, or add a view toward C-06 (needs approval as a view change). |
| V7-elevated (−30,14,−25) yaw 45 | extra | all | Roofscape, MEP building, commercial frontage, desert horizon |

### 2.1 Protected walking corridor

**The authority is the NavMesh fingerprint.** It must stay `124e799c…3fa106` (2140 vertices, 944 triangles, 6605.35 m²).

**A. Straight-line bands (2 m each side) and approximate paths.** Paths are from my read-only walkability approximation; all segments connect.

| Segment | From (x,z) | To (x,z) | Straight m | Approx. path m (waypoints) | Objects in or next to the band |
|---|---|---|---|---|---|
| DOCK → HYDRANT-H3 | (0.54,−9.91) | (5.03,−3.40) | 7.9 | 8.5: (2.9,−6.8), (3.3,−4.8) | `RobotServiceCradle`, `KerbMarker` (3.7,−5.4), Station 2 |
| HYDRANT-H3 → RESCUE-UNIT-01 | (5.03,−3.40) | (−7.21,−0.60) | 12.5 | 13.6: (2.1,−1.4) | — (open apron) |
| RESCUE-UNIT-01 → HOSE-H4 | (−7.21,−0.60) | (−18.19,5.66) | 12.6 | 14.6: (−15.3,6.8), passing north of the appliance | `RESCUE-UNIT-01` (the band crosses it), `ApronWetPatch` |
| HOSE-H4 → SCBA-R2 | (−18.19,5.66) | (−2.55,16.50) | 19.0 | 20.4: (−11.3,12.6) | `ServiceTote` (−12,9.7), `BayApronStencil`, `ApronWetPatch` (−8.2,11.5), `TrenchDrain` z 16.2, `Bollard` (−2,17.7), hall front |
| SCBA-R2 → GEN-G02 | (−2.55,16.50) | (11.00,3.59) | 18.7 | 18.8, straight | `PortableLamp` (6.3,7.4) |
| GEN-G02 → TOWER-T2 | (11.00,3.59) | (22.96,16.51) | 17.6 | 18.0: (21.9,14.6) | `Emergency_Incident_Cone` (17,11), `Fire_Hose_Reel_Station` (20,16.3) |
| TOWER-T2 → DOCK | (22.96,16.51) | (0.54,−9.91) | 34.7 | 35.7: (6.5,−0.4), (2.5,−5.4) | `GEN-G02`, Station 3, `GenLamp`, `HYDRANT-H3`, `HydrantTag`, `KerbMarker` ×3 |

**B. Landing discs, radius 2.5 m.**

| Group | Points (x, z) |
|---|---|
| Instruments | RESCUE-UNIT-01 (−7.21,−0.60); HYDRANT-H3 (5.03,−3.40); GEN-G02 (11.00,3.59); SCBA-R2 (−2.55,16.50); HOSE-H4 (−18.18,5.66); ROVER-R2 (−2.03,−13.96); TOWER-T2 (22.96,16.51) |
| Mission nodes | Briefing console (−3.11,−15.70); Station 1 (−17.99,−8.03); Station 2 (5.76,−8.28); Station 3 (12.41,−0.83) |
| Map landing | (0.10,−16.04) |

**C. Reachable ground (approximate).** See `img/civildefence-walkable.png`.
- **Reachable:** the yard slab inside the volume, x −39.6..45.5, z −17..41. It includes the **four bays under the hall roof** up to the rear wall (z ≈ 35).
- **Not reachable:** both streets, all verges and sand, the slab strip x < −39.6 (outside the volume), and the inside of `OperationsWing`, `EquipmentAnnex` and `TOWER-T2`.

**D. Placement rules.** The rules are the same as `adnoc-zones.md` §2.1 D, with these site specifics:
- **The slab is protected ground.** Only flush additions are allowed on it: joints, markings, stains, wet patches, grates.
- **Inside the hall bays:**
  - New items go on walls, up to 0.35 m projection, or overhead at ≥ 2.4 m: sprinklers, ducts, lights, extraction rails.
  - Nothing new stands on the bay floor.
- **Off the slab** (street, verges, sand, x < −39.6, z > 42.75), new content is free. That is everything in C-03..C-08.

## 3. Replacement map

The action legend and table columns are as in `adnoc-zones.md` §3.

### 3.1 Every environment object, grouped

The ungrouped inventory has one row for each of the 301 environment GameObjects, with pose, world AABB, mesh, materials, layer, colliders, class, zone, corridor distances, action and asset ids. It is in `inventory/civildefence-objects.csv`.

| # | Object (name / mesh) | n | Position(s) x,z | World size x·y·z m | Existing materials | Class | Zone(s) | In nav vol. | Near route | Action | New asset id(s) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | GEN-G02 / Portable_Industrial_Generator | 1 | (15.0, 4.0) | 3.2×2.3×1.9 | Structure, Ocher, Charcoal, Zinc, Red, Rubber | catalogue | services | 1/1 | 1 | upgrade-in-place | `cd.gen.trailer_genset#G02` | bounds class <4.5 m (4.42!): keep within 3.25x2.28x1.95 |
| 2 | HOSE-H4 / HoseTrolley | 1 | (-19.8, 8.0) yaw -13 | 1.7×1.2×1.4 | RescueRed, Rubber, Charcoal, Zinc, Alloy, Titanium +2 | catalogue | garage | 1/1 | 1 | upgrade-in-place | `cd.fire.hose_trolley#H4` | bounds class <4.5 m (2.5) |
| 3 | HYDRANT-H3 / Fire_Hydrant | 1 | (8.0, -3.0) | 0.95×1.7×0.96 | Slab, Red, Zinc | catalogue | services | 1/1 | 1 | upgrade-in-place | `urb.hydrant.pillar_cabinet#H3` | bounds class <4.5 m (2.2) |
| 4 | RESCUE-UNIT-01 / AerialRescueAppliance | 1 | (-15.5, 1.2) yaw 78 | 5×5.4×9.9 | Midnight, RescueRed, Structure, Zinc, Alloy, Honey +8 | catalogue | garage | 1/1 | 1 | upgrade-in-place | `veh.fire.aerial_rescue_10m#R01` | bounds class 9-30 m (12.3) |
| 5 | SCBA-R2 / ReadinessRack | 1 | (-2.5, 22.3) | 4.8×2.7×1.2 | Midnight, Charcoal, RescueRed, WarmWhite, Ocher, Titanium +2 | catalogue | garage | 1/1 | 0 | upgrade-in-place | `cd.rack.scba_readiness_4m#R2` | bounds class 4.5-9 m (5.6) |
| 6 | TOWER-T2 / TrainingTower | 1 | (30.6, 26.0) | 10×18×7.8 | Slab, Structure, Tint, Ivory, Zinc, Ocher +2 | catalogue | services | 1/1 | 0 | upgrade-in-place | `arch.bldg.drill_tower#T2` | bounds class 9-30 m (22.3) |
| 7 | ROVER-R2 / InspectionRover | 1 | (0.5, -9.9) yaw -28 | 1.4×1.1×1.3 | Midnight, Enamel, Lagoon, Titanium, Structure, Rubber +2 | rover+catalogue | entry | 1/1 | 1 | keep | — | never modified (rover contract) |
| 8 | Briefing console / RescueConsole | 1 | (-3.4, -12.9) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | entry | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 9 | CivilDefenceReliefMap | 1 | (-0.0, -14.2) | 2.9×1.2×2 | Slab, Titanium, Midnight, Honey, Structure, WarmWhite | functional | entry | 1/1 | 1 | keep | — | overview table (with Overview console) |
| 10 | EngineTag | 1 | (-16.4, -4.2) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | garage | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 11 | GenLamp | 1 | (14.3, 2.7) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | services | 1/1 | 1 | keep | — | V8 contract plate; quiz text must stay legible |
| 12 | HydrantTag | 1 | (7.8, -4.1) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | context | 1/1 | 1 | keep | — | V8 contract plate; quiz text must stay legible |
| 13 | Overview console / RescueConsole | 1 | (-0.0, -12.7) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | entry | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 14 | RobotServiceCradle | 1 | (1.1, -9.0) yaw -170 | 2.2×0.86×1.4 | Midnight, Titanium, Ice, Enamel, Structure | functional | entry | 1/1 | 1 | replace-visual | `rob.dock.service_cradle` | same envelope |
| 15 | Station 1 / RescueConsole | 1 | (-18.6, -5.2) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | garage | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 16 | Station 2 / RescueConsole | 1 | (5.2, -5.5) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | garage | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 17 | Station 3 / RescueConsole | 1 | (11.8, 2.0) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | services | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 18 | ApronClearStencil | 1 | (11.0, 9.5) | 3×0×0.74 | GraphicsAtlas | signage | services | 1/1 | 0 | replace-visual | `sign.stencil.floor_bilingual` | flush decal; bilingual |
| 19 | BayApronStencil | 4 | x -24..2, z 11..11 | 3×0×0.74 | GraphicsAtlas | signage | garage 4 | 4/4 | 3 | replace-visual | `sign.stencil.floor_bilingual` | flush decal; bilingual |
| 20 | RescueHallCrest | 1 | (-11.0, 25.6) | 39×8.7×21 | RescueRed, Enamel, Midnight, WarmWhite, OakSlat, GraphicsAtlas | signage | garage | 1/1 | 1 | replace-visual | `arch.canopy.apron_crest_39m`, `sign.fascia.station_name` | real-agency text: needs user decision |
| 21 | StationIDBoard | 1 | (-31.0, -15.0) | 4.8×3.4×0.2 | Structure, StationID | signage | entry | 1/1 | 0 | replace-visual | `sign.monument.site_id` | same 4.8x0.2 base; bilingual fictional text |
| 22 | ApronWetPatch | 2 | (-21.4, 5.5) yaw -72; (-8.2, 11.5) yaw 22 | 5.4×0×8.5 (+1 variants) | WetConcrete | ground | garage 2 | 2/2 | 2 | replace-visual | `decal.ground.wet_patch` | decal |
| 23 | CivilDefencePaint / CivilDefencePaintNN (unique meshes) | 16 | x -76..74, z -24..51 | 8×0.01×58 (+8 variants) | Stripe, Basalt, Ice, Ocher | ground | entry 6, building 4, context 2, services 2, admin 1, garage 1 | 9/16 | 4 | replace-visual | `urb.marking.decal_set`, `urb.kerb.straight_1m` | merged markings + basalt kerb strips; kerbs keep height |
| 24 | Landscape | 1 | (0.0, 0.0) | 1200×15×1200 | Greenbelt | ground | context | 1/1 | 1 | replace-visual | `terr.desert.base_civildefence` | flush at y=-0.24 inside nav volume +5 m; relief and dunes only outside |
| 25 | TrenchDrain | 10 | x -29..7, z 16..16 | 4.2×0.03×0.28 | Charcoal, Zinc | ground | garage 10 | 10/10 | 3 | replace-visual | `urb.drain.trench_grate_4m` | flush |
| 26 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (-0.0, -12.8) | 2.5×0.18×0.91 | Slab | ground | entry | 1/1 | 1 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 27 | UnitSlab (plot slab) / UnitSlab_* (1 meshes) | 1 | (-4.0, 12.0) | 99×0.14×58 | Slab | ground | garage | 1/1 | 1 | replace-visual | `ind.slab.plot_fit` | same footprint and top |
| 28 | UnitTar / UnitTar_* (2 meshes) | 2 | (0.0, -24.0); (0.0, 51.0) | 170×0.08×9 (+1 variants) | Tar | ground | entry 1, building 1 | 1/2 | 0 | replace-visual | `urb.road.carriageway_fit`, `urb.marking.decal_set` | same footprint and top height; aggregate, patches, sand drift, tyre wear |
| 29 | Fire_Hose_Reel_Station | 4 | x 11..34, z 10..16 | 2×2.1×1.1 | Red, Glazing, Rubber, Charcoal, Ivory | services | services 4 | 4/4 | 1 | replace-visual | `cd.fire.hose_reel_cabinet` |  |
| 30 | Louvers | 4 | x -37..24, z 36..36 | 3.3×2.4×1.5 | Ivory, Structure | utility | admin 2, services 2 | 4/4 | 0 | replace-visual | `arch.hvac.condenser_bank_louvred` | same box |
| 31 | SolarMast | 4 | x -37..43, z -14..-14 | 3.8×6.9×1.3 | Slab, Titanium, Midnight, WarmWhite, NightGlass | utility | entry 4 | 4/4 | 0 | replace-visual | `urb.light.pole_twin_7m` | same base position |
| 32 | ApplianceHall | 1 | (-11.0, 27.0) | 37×8.5×18 | Slab, Brick, Charcoal, Zinc, Bay1, Red +6 | building | garage | 1/1 | 1 | replace-visual | `arch.bldg.appliance_hall_4bay`, `arch.door.roller_shutter_bay` | 4 bays; Bay1-4 numerals kept |
| 33 | CoveredWalk | 1 | (-37.0, 15.0) | 10×3.3×3.2 | Structure, Ivory, Zinc | building | admin | 1/1 | 0 | replace-visual | `arch.canopy.covered_walk_10m` | posts at original post positions |
| 34 | EquipmentAnnex | 1 | (13.1, 21.9) | 9.2×4.5×7.2 | Slab, RescueRed, Charcoal, Titanium, Enamel, WarmWhite +2 | building | services | 1/1 | 0 | replace-visual | `arch.bldg.equipment_annex` |  |
| 35 | HallRoofDetails | 1 | (-11.4, 27.0) | 35×0.27×18 | Zinc, Structure, Glazing, Alloy | building | garage | 1/1 | 1 | remove-visual | — | absorbed into arch.bldg.appliance_hall_4bay roof |
| 36 | OperationsWing | 1 | (-39.0, 25.7) | 16×8.2×11 | Stone, Structure, Glazing, Ivory, Tint, Zinc | building | admin | 1/1 | 0 | replace-visual | `arch.bldg.ops_wing` | same footprint 15.7x11.3, 2 storeys |
| 37 | Workshop | 4 | x -41..37, z 65..65 | 19×7×11 | Cobalt, Zinc, Structure, Glazing, Ivory | building | building 4 | 0/4 | 0 | replace-visual | `arch.bldg.commercial_block` | adjacent commercial buildings |
| 38 | Fire_Engine_7m | 2 | (-24.5, 14.1) yaw 90; (-6.5, 24.1) yaw 90 | 2.9×3.3×7.6 | Charcoal, Red, Structure, Zinc, Alloy, Ocher +6 | vehicle | garage 2 | 2/2 | 0 | upgrade-in-place | `veh.fire.pumper_7m` | keyword 'Fire_Engine' -> vehicle + heat; keep renderer |
| 39 | RescueApplianceMarkings | 1 | (-15.6, 1.9) yaw 78 | 4.1×1.7×8.4 | GraphicsAtlas, Ocher | vehicle | garage | 1/1 | 1 | remove-visual | — | absorbed into the RESCUE-UNIT-01 hero mesh |
| 40 | RescueCabGlazing | 1 | (-14.9, -1.4) yaw 78 | 3.4×2.5×3.8 | Visor, Midnight, Titanium, Charcoal | vehicle | garage | 1/1 | 0 | remove-visual | — | absorbed into the RESCUE-UNIT-01 hero mesh |
| 41 | RescueSpecialist | 2 | (-11.7, -1.9) yaw 22; (12.8, 15.9) yaw -116 | 0.75×1.8×0.8 (+1 variants) | Canvas, Rubber, SafetyLime, Skin, Charcoal, RescueRed +5 | person | garage 1, services 1 | 2/2 | 0 | upgrade-in-place | `char.rescue.specialist` | keyword 'Specialist' -> person + heat; keep renderer |
| 42 | ClimatePlanter | 2 | (-30.8, -10.7); (-26.1, -10.7) | 4.4×1.3×1.5 | Porphyry, Earth, Leaf, Sage | vegetation | entry 2 | 2/2 | 0 | replace-visual | `urb.planter.raised_4m`, `veg.shrub.desert_a` | same box |
| 43 | DatePalm | 10 | x -60..53, z -10..37 | 6.8×7.1×7.9 (+9 variants) | Bark, Sage, Leaf, LeafDark | vegetation | context 8, entry 2 | 0/10 | 0 | replace-visual | `veg.palm.date_a`, `veg.palm.date_b`, `veg.palm.date_c` | trunk at the original pivot; irrigated base |
| 44 | GhafTree | 144 | x -141..139, z -41..95 | 4.5×5×4.8 (+141 variants) | Bark, GhafLeaves | vegetation | context 129, building 15 | 0/144 | 0 | replace-visual | `veg.tree.ghaf_a`, `veg.tree.ghaf_b`, `veg.tree.ghaf_c` | trunk at the original pivot |
| 45 | Bench | 3 | (-38.0, -11.0); (-32.0, -11.0); (-26.0, -11.0) | 2.2×1×0.56 | Bark, Structure | prop | entry 3 | 3/3 | 0 | replace-visual | `urb.bench.slat_2m` |  |
| 46 | Bollard | 5 | x -29..7, z 18..18 | 0.2×0.95×0.2 | Ocher, Structure | prop | garage 5 | 5/5 | 1 | replace-visual | `urb.bollard.steel_fixed` |  |
| 47 | Emergency_Incident_Cone | 12 | x 10..35, z -5..11 | 0.65×1.1×0.65 | Rubber, Red, Ivory | prop | services 12 | 12/12 | 1 | replace-visual | `urb.cone.traffic_1m` |  |
| 48 | HoseTrolley | 3 | (-21.2, 7.4); (11.6, 17.3) yaw -26; (14.2, 17.5) yaw -39 | 1.5×1.2×1.1 (+2 variants) | RescueRed, Rubber, Charcoal, Zinc, Alloy, Titanium +2 | prop | services 2, garage 1 | 3/3 | 0 | replace-visual | `cd.fire.hose_trolley` |  |
| 49 | Incident_Inspection_Kiosk | 1 | (-33.0, -9.0) | 1.1×2.4×0.9 | Slab, Ivory, Charcoal, Glazing, Red, Green +1 | prop | entry | 1/1 | 0 | replace-visual | `urb.kiosk.info_shaded` |  |
| 50 | KerbMarker | 6 | x -20..13, z -5..2 | 0.18×0.58×0.18 | Midnight, Ice | prop | garage 4, services 2 | 6/6 | 4 | replace-visual | `urb.bollard.route_marker` | same base |
| 51 | PortableLamp | 3 | (-8.1, 8.6) yaw -119; (6.3, 7.4) yaw -119; (19.9, 5.8) yaw -119 | 1.3×2.6×1.4 | Titanium, Structure, Midnight, WarmWhite | prop | garage 2, services 1 | 3/3 | 1 | replace-visual | `prop.light.tripod_floodlight` |  |
| 52 | ReadinessRack | 1 | (13.2, 23.4) | 4.8×2.7×1.2 | Midnight, Charcoal, RescueRed, WarmWhite, Ocher, Titanium +2 | prop | services | 1/1 | 0 | replace-visual | `cd.rack.scba_readiness_4m` |  |
| 53 | ServiceTote | 5 | x -22..15, z 9..14 | 0.9×0.57×0.68 | Ocher, Midnight, Titanium | prop | garage 3, services 2 | 5/5 | 1 | replace-visual | `prop.case.service_tote` |  |
| 54 | Traffic_Control_Barrier | 4 | x 17..35, z 38..38 | 3.2×1.5×0.95 | Slab, Ivory, Red, Zinc | prop | services 4 | 4/4 | 0 | replace-visual | `urb.barrier.barricade_3m` |  |
| 55 | CivilDefenceGreenbelt / CivilDefenceGreenbeltNN (unique meshes) | 18 | x -136..141, z 95..109 | 5.2×5×5 (+17 variants) | GhafSilhouette | distant | context 18 | 0/18 | 0 | replace-visual | `veg.impostor.ghaf_cluster` | thinner desert planting; fewer, lower cards |

Non-environment roots are kept: `Late morning sun` (§6), `VR field operator` (39,23,−59), `Adaptive geometry and environment lighting`, and `Generator exercise vapour` (hidden by script). `Ceiling fixture 1/2/3` stay:
- (−24.5,6,24) and (−6.5,6,24) are the bay lights;
- (13,3.1,23) is the annex light.

### 3.2 Catalogue and detection objects: design briefs

| Id | Envelope (world x·y·z m), class | New asset | Must keep | Detail targets |
|---|---|---|---|---|
| `RESCUE-UNIT-01` | 4.95·5.36·9.93, yaw 78°, 9–30 (12.32) | `veh.fire.aerial_rescue_10m#R01` | Cab at the **south** end, next to `EngineTag` (−16.35,−4.2). The "unit identification plate near the cab" reads **R-01**. Red body. Absorbs `RescueCabGlazing` and `RescueApplianceMarkings` (remove-visual). Heat keyword `RESCUE-UNIT`. | Lofted cab with glazing, locker shutters, turntable ladder with basket, stabiliser legs, reflective chevrons, fictional livery "FIRE & RESCUE 01 / إطفاء وإنقاذ ٠١" (no real crest) |
| `HYDRANT-H3` | 0.95·1.73·0.96, < 4.5 (2.19) | `urb.hydrant.pillar_cabinet#H3` | **Red**. `HydrantTag` (H-3) stays next to it. | Pillar hydrant with 2 outlets, caps and chains, base flange, valve key spindle, kerb marker |
| `GEN-G02` | 3.25·2.28·1.95, < 4.5 (**4.42**: only 0.08 margin) | `cd.gen.trailer_genset#G02` | **Must stay inside 3.25 × 2.28 × 1.95.** No exhaust stack above 2.28 m. Engine and louvre end at the **west** (fire FX at x 13.87). An amber status lamp, consistent with `GenLamp` (AMBER). | Canopied 60 kVA set on skid or trailer, louvres, exhaust silencer inside the envelope, control panel, fuel cap, earth spike and cable |
| `SCBA-R2` | 4.75·2.69·1.22, 4.5–9 (5.59) | `cd.rack.scba_readiness_4m#R2` | Stays in bay 3; the aim point is inside the bay. | 8 SCBA sets (cylinders with valves, harnesses, masks), helmets, frame, labels; shares the design with `ReadinessRack` |
| `HOSE-H4` | 1.66·1.22·1.37, yaw −13°, < 4.5 (2.47) | `cd.fire.hose_trolley#H4` | footprint | Two-wheel hose reel trolley, layflat hose, branch pipe, couplings |
| `TOWER-T2` | 10.45·18.06·7.83, 9–30 (22.29) | `arch.bldg.drill_tower#T2` | footprint and mesh collider | 5-storey concrete drill tower, window openings with soot staining, external stair, balconies, dry riser with breeching inlet, anchor points, "DRILL TOWER" sign |
| `ROVER-R2` | — | — | **never modified** (rover) | — |
| `Fire_Engine_7m` ×2 | 2.89·3.31·7.63 | `veh.fire.pumper_7m` | Name (vehicle detection and heat), renderer, bounds ±10 % | Pumper cab and body, lockers, roof ladder, pump panel, fictional livery |
| `RescueSpecialist` ×2 | 0.79·1.82·0.72 | `char.rescue.specialist` | Name, renderer, bounds | Generic rescue gear (sand/khaki turnout with reflective bands, helmet), no insignia |

### 3.3 Add-new content

| Id | What | Rectangle x0..x1, z0..z1 | In the volume / reachable? | Priority |
|---|---|---|---|---|
| C-01 | **Garage fit-out inside `ApplianceHall`** (x −29.5..7.5, z 18..36). **This is where the six kit heroes live.** | inside the hall | in the volume; walls and ceiling only | P4-C |
| C-01 detail | Wet-pipe sprinkler branch lines (DN25–50) at ≈ 6.5 m with drop-rod hangers, every 3 m. Main to a riser with alarm valve on the rear wall (z ≈ 35.6). | | | |
| C-01 detail | Spiral or rectangular galvanised **HVAC duct** along the rear wall at 5.5–6.5 m, with diffusers, flexible connections and hangers | | | |
| C-01 detail | **Electrical panel** (1.0 × 0.3 × 1.8, ≤ 0.35 m deep) on the rear wall, with cable tray up | | | |
| C-01 detail | **Fire-rated door and frame** (1.0 × 2.1, vision panel, closer, push bar) ×2 in the rear wall | | | |
| C-01 detail | **Hose reel cabinet** on bay columns | | | |
| C-01 detail | **Vehicle bay assembly**: open roller shutters in their boxes, exhaust-extraction rail with a hose drop, bay number signs, floor bay lines (flush) | | | |
| C-02 | Apron canopy and fascia replacing `RescueHallCrest`; same footprint, lifted overhang | hall front | footprint | P4-C |
| C-03 | Covered pedestrian entrance canopy (8–16 m, 3.2 m clear). Posts on the sand at z ≤ −17.3; it overhangs the slab edge. | −42..−26, −19.5..−15.5 | posts off the slab | P4-C |
| C-04 | Boundary: 1.8 m rendered wall with railing on the S, W, E and N slab edges, built on the sand just outside the slab. South vehicle-exit section x −30..8 has a kerb line and low bollards only. | S z −17.8..−17.3, W x −54.3..−53.8, E x 45.8..46.3, N z 41.3..41.8 | off the slab | P4-C |
| C-05 | **Underground car-park portal** (non-traversable): ramp 6 m wide at 1:8, portal frame with a 2.2 m headroom bar, stair/lift kiosk 3 × 3 × 3.2, EXIT and PARKING signs | −76..−65, −6..12 (clear of the palms at x −59.6) | outside | P4-C |
| C-06 | **MEP and fire-pump building** 12 × 20 × 6: louvred walls, roof chillers behind a screen, 2 sectional water tanks, fire-pump room door with signs | 57..69, 15..35 | outside | P4-C |
| C-07 | AC bus shelter, lay-by, zebra crossing decals and street lights on the south street | 19..27, −33..−30.6 | outside / unreachable | P4-C |
| C-08 | Staff/visitor parking on the slab strip outside the volume: 10 bays, 2 cantilever shade canopies, 6 parked cars (lowercase names, not detected). The canopy line stands at x ≈ −41, just outside the NavMesh edge x −39.6, and shows where the edge is. | −53..−41, −16..12 | outside | P4-C |
| C-09 | Reception dressing behind the `OperationsWing` ground-floor glazing: desk, seating, wall graphics | inside the wing | inside the obstacle | P4-C |
| C-10 | Distant context: villa compounds and walls (2–3 storeys) N and E at 120–400 m, palm-grove impostors W, telecom mast at ≈ (250, 300), dunes S and SW at 450–750 m | ring | outside | P4-C |

### 3.4 Needs approval

1. **Real agency name in the fascia crest.** "ABU DHABI · Civil Defence · الدفاع المدني · 07" appears on `RescueHallCrest` (atlas). "CIVIL DEFENCE" also appears on `StationIDBoard` and the consoles' atlas tile "Rescue readiness". Fictional replacements are in §5. The decision is yours.
2. **Underground parking as traversable space** (ramp, basement level). The default is the non-traversable portal C-05.
3. **Opening `OperationsWing` as a traversable reception.** This would change the NavMesh. The default is dressing behind the glass (C-09).
4. **A view change for "mechanical/service room":** either point V5 at C-06 or add a new view. The default is to keep V5 as the exterior stand-in it is today.
5. **Free-standing additions on the yard slab** (smoke house, hydrant ring, drill props). They would be NavMesh obstacles, which changes the fingerprint. The default is none.
6. **People:** `RescueSpecialist` needs a person source (MakeHuman CC0 output or a CC0 intake). Vehicles may need CC0 intake if the procedural ones fail review.

## 4. Asset list for this site

Full specifications are in `asset-catalog.md`. Within P4-C, backgrounds and non-walkable areas come first.

| Order | Asset id | Count | Zone |
|---|---|---|---|
| 1 | `terr.desert.base_civildefence`, `terr.dune.ring`, `sky.pano.civildefence` | 1 / 1 / 1 | context |
| 2 | `veg.impostor.ghaf_cluster` (replacing 18 cards; target ≈ 12) | 18 → 12 | context |
| 3 | `veg.tree.ghaf_a/b/c` (144 trees; instanced, LOD and impostor) | 144 | context / building |
| 4 | `veg.palm.date_a/b/c` + `veg.palm.base_irrigated` | 10 | context / entry |
| 5 | `ctx.bldg.villa_cluster`, `ctx.bldg.compound_wall`, `ctx.telecom.mast`, `veg.ctx.palm_grove_far` (C-10) | ≈ 10 / ≈ 600 m / 1 / 3 | context |
| 6 | `urb.road.carriageway_fit` + `urb.marking.decal_set` + `urb.kerb.straight_1m` | 2 roads, ≈ 340 m kerb | entry / building |
| 7 | `urb.shelter.bus_ac`, `urb.light.pole_twin_7m` (street) (C-07) | 1 / ≈ 8 | entry |
| 8 | `arch.bldg.commercial_block` (+ `arch.facade.retail_ground_bay`, `arch.parking.underground_portal` on one) | 4 | building |
| 9 | `arch.parking.underground_portal`, `arch.parking.stair_kiosk` (C-05) | 1 / 1 | parking (context) |
| 10 | `arch.bldg.plant_room`, `arch.roof.water_tank_grp`, `arch.roof.packaged_unit` (C-06) | 1 / 2 / 3 | services |
| 11 | `urb.wall.boundary_1.8m`, `urb.fence.railing_1.1m`, `urb.gate.sliding_8m` (C-04) | ≈ 300 m / ≈ 60 m / 1 | entry / all |
| 12 | `arch.entrance.canopy_cantilever` (C-03), `urb.shade.parking_canopy` + `veh.car.sedan_a` (static, lowercase) (C-08) | 1 / 2 + 6 | entry / admin |
| 13 | `ind.slab.plot_fit` (yard, with joints and stains), `ind.slab.pad_fit`, `decal.ground.*`, `urb.drain.trench_grate_4m` | 1 / 1 / set / 10 | all |
| 14 | `arch.bldg.appliance_hall_4bay` + `arch.door.roller_shutter_bay` ×4 + `arch.canopy.apron_crest_39m` + `sign.fascia.station_name` | 1 | garage |
| 15 | **C-01 heroes:** `arch.door.fire_rated_single` ×2, `ind.fire.sprinkler_branch` (≈ 120 m of branch + 1 riser with alarm valve), `ind.hvac.duct_assembly` (≈ 35 m + 8 diffusers), `ind.elec.panel_board` ×2, `cd.fire.hose_reel_cabinet` ×4 (+ 4 existing stations replaced), `ind.hvac.exhaust_extraction_rail` ×4 | as listed | garage |
| 16 | `veh.fire.aerial_rescue_10m#R01`, `veh.fire.pumper_7m` | 1 / 2 | garage |
| 17 | `cd.rack.scba_readiness_4m#R2` and the plain version | 1 + 1 | garage / services |
| 18 | `cd.fire.hose_trolley#H4` and the plain version | 1 + 3 | garage / services |
| 19 | `urb.hydrant.pillar_cabinet#H3` | 1 | services |
| 20 | `cd.gen.trailer_genset#G02` | 1 | services |
| 21 | `arch.bldg.drill_tower#T2` | 1 | services |
| 22 | `arch.bldg.equipment_annex`, `ind.elec.panel_board` (wall-mounted on the annex) | 1 / 1 | services |
| 23 | `arch.bldg.ops_wing` (CD admin variant) + `arch.int.reception_dressing` (C-09) + `arch.canopy.covered_walk_10m` | 1 / 1 / 1 | admin |
| 24 | `arch.hvac.condenser_bank_louvred` | 4 | admin / services |
| 25 | Props: `urb.cone.traffic_1m` ×12, `urb.barrier.barricade_3m` ×4, `urb.bollard.steel_fixed` ×5, `urb.bollard.route_marker` ×6, `prop.light.tripod_floodlight` ×3, `prop.case.service_tote` ×5, `urb.bench.slat_2m` ×3, `urb.planter.raised_4m` ×2, `urb.kiosk.info_shaded` ×1, `rob.dock.service_cradle` ×1, `decal.ground.wet_patch` ×2 | as listed | all |
| 26 | `char.rescue.specialist` | 2 | garage / services (if a source is approved) |
| 27 | `sign.*` S-C01..S-C26 | §5 | all |

## 5. Signage (Civil Defence)

All texts are fictional. **Every Arabic string: needs fluent reviewer.**

| Id | Location (x, z, mount) | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-C01 | hall fascia (`RescueHallCrest` replacement), centre (−11, 18.5, h ≈ 8) | EMERGENCY RESPONSE STATION 07 | محطة الاستجابة للطوارئ ٠٧ | 6.0 × 1.2 | needs fluent reviewer; **replaces a real-agency name, needs your decision** |
| S-C02 | `StationIDBoard` replacement (−31,−15), monument | EMERGENCY RESPONSE STATION 07 · TRAINING DISTRICT | محطة الاستجابة للطوارئ ٠٧ · منطقة التدريب | 4.8 × 3.35 | needs fluent reviewer |
| S-C03 | above each bay (x ≈ −25, −16, −6, 3; z 18; h 5.5) | APPLIANCE BAY 1 … 4 | موقف الآليات ١ … ٤ | 1.4 × 0.5 each | needs fluent reviewer |
| S-C04 | floor stencils at the bay fronts (`BayApronStencil` ×4, z 11) | KEEP CLEAR | اترك المكان خالياً | 3.0 × 0.74 | needs fluent reviewer |
| S-C05 | floor stencil (`ApronClearStencil` (11,9.5)) | APPLIANCES ONLY | للآليات فقط | 3.0 × 0.74 | needs fluent reviewer |
| S-C06 | `EquipmentAnnex` fascia | EQUIPMENT STORE | مخزن المعدات | 2.4 × 0.5 | needs fluent reviewer |
| S-C07 | `TOWER-T2` face (south) | DRILL TOWER | برج التدريب | 2.4 × 0.6 | needs fluent reviewer |
| S-C08 | `OperationsWing` entrance canopy | RECEPTION · ADMINISTRATION | الاستقبال · الإدارة | 3.0 × 0.5 | needs fluent reviewer |
| S-C09 | entrance canopy C-03 | ENTRANCE | مدخل | 1.2 × 0.4 | needs fluent reviewer |
| S-C10 | vehicle exit (south kerb line, x −30..8), on the boundary wall end piers | EMERGENCY VEHICLE EXIT – KEEP CLEAR | مخرج آليات الطوارئ – اترك المكان خالياً | 2.0 × 0.6 ×2 | needs fluent reviewer |
| S-C11 | pole-mounted on `SolarMast` (−37,−14) | ASSEMBLY POINT | نقطة التجمع | 0.6 × 0.9 | needs fluent reviewer |
| S-C12 | rear-wall doors in the bays (C-01) | FIRE EXIT | مخرج الطوارئ | 0.4 × 0.2 (illuminated) | needs fluent reviewer |
| S-C13 | fire doors (C-01) | FIRE DOOR – KEEP CLOSED | باب مقاوم للحريق – يبقى مغلقاً | 0.3 × 0.2 | needs fluent reviewer |
| S-C14 | hose reel cabinets | FIRE HOSE REEL | بكرة خرطوم الحريق | 0.3 × 0.2 | needs fluent reviewer |
| S-C15 | beside cabinets and doors | FIRE EXTINGUISHER | طفاية حريق | 0.2 × 0.3 | needs fluent reviewer |
| S-C16 | electrical panel (C-01) | ELECTRICAL PANEL – AUTHORISED PERSONNEL ONLY | لوحة كهربائية – للمصرح لهم فقط | 0.3 × 0.2 | needs fluent reviewer |
| S-C17 | in the bays (wall) | NO SMOKING | ممنوع التدخين | 0.4 × 0.6 | needs fluent reviewer |
| S-C18 | generator G-02 enclosure, east end | STANDBY GENERATOR G-02 · DANGER | مولد احتياطي G-02 · خطر | 0.6 × 0.3 | needs fluent reviewer |
| S-C19 | MEP building C-06 doors | MECHANICAL ROOM | غرفة المعدات الميكانيكية | 0.6 × 0.2 | needs fluent reviewer |
| S-C20 | MEP building C-06 | ELECTRICAL ROOM | غرفة الكهرباء | 0.6 × 0.2 | needs fluent reviewer |
| S-C21 | MEP building C-06 | FIRE PUMP ROOM | غرفة مضخات الحريق | 0.6 × 0.2 | needs fluent reviewer |
| S-C22 | water tanks C-06 | WATER TANK | خزان المياه | 0.6 × 0.2 | needs fluent reviewer |
| S-C23 | parking portal C-05 | UNDERGROUND PARKING | مواقف سيارات تحت الأرض | 3.0 × 0.6 | needs fluent reviewer |
| S-C24 | portal headroom bar C-05 | MAX HEADROOM 2.2 m | أقصى ارتفاع ٢٫٢ م | 2.0 × 0.3 | needs fluent reviewer |
| S-C25 | stair kiosk C-05 | EXIT · STAIRS · LIFT | مخرج · الدرج · المصعد | 0.9 × 0.3 | needs fluent reviewer |
| S-C26 | south street, in front of the station | NO PARKING – EMERGENCY EXIT | ممنوع الوقوف – مخرج طوارئ | 0.6 × 0.4 | needs fluent reviewer |
| S-C27 | bus shelter C-07 | BUS STOP | موقف الحافلات | 1.2 × 0.3 | needs fluent reviewer |
| S-C28 | commercial frontage (building zone) | PHARMACY · CAFÉ · BAKERY · LAUNDRY (generic, no brands) | صيدلية · مقهى · مخبز · مغسلة | fascia 3.0 × 0.6 each | needs fluent reviewer |
| S-C29 | parking C-08 | STAFF PARKING | مواقف الموظفين | 1.2 × 0.4 | needs fluent reviewer |

**Functional plates stay unchanged:**
- `EngineTag` (R-01);
- `HydrantTag` (H-3);
- `GenLamp` (AMBER).

**Atlas texts with a real-agency reference** (need your decision):
- "ABU DHABI · Civil Defence · الدفاع المدني · 07" (crest);
- "CIVIL DEFENCE · Rescue readiness" (console tile);
- "الدفاع المدني · FIRE & RESCUE · 01" (appliance band);
- `StationIDBoard` "CIVIL DEFENCE / TRAINING DISTRICT".

**Proposed:** "EMERGENCY RESPONSE" / "الاستجابة للطوارئ" in place of "Civil Defence" / "الدفاع المدني". The appliance band becomes "FIRE & RESCUE 01 / إطفاء وإنقاذ ٠١".

## 6. Lighting, sky and horizon

**Sun.**
- **As authored:** elevation 28.2° and azimuth −140.8°, which is compass **219.2° (south-west)**. Confirmed in the baseline log.
- **At runtime:** `SiteLook` clamps elevation to 26–34° and keeps the azimuth, so the runtime value is the same. Rotation Euler(28.2, 39.2, 0).
- **Light:** intensity 2.1, colour (1.00, 0.90, 0.76), warmth 0.03.
- **Ambient:** trilight sky (0.40, 0.50, 0.68), equator (0.46, 0.46, 0.46), ground (0.36, 0.30, 0.22).
- **Haze:** (0.80, 0.76, 0.68), density 0.0023.
- **Date/time approximation (documented, artistic):**
  - At latitude 24.45° N the sun never sits as low as 28.2° at azimuth 219° (at that azimuth its lowest elevation, around the winter solstice, is ≈ 30°).
  - The closest match is **21 December, 15:00 GST**: elevation 28.5°, azimuth 222.0°, so about 3° of azimuth difference.
  - The scene azimuth stays authoritative; the date is a label.
- **Shadows:** they fall to the north-east (bearing 39°) at 1.86 × height. The hall faces south, so the bays receive low-angle light deep into the first metres, and the rear of each bay is in shade.
  - The bays need baked bounce and the existing ceiling fixtures to avoid black interiors in V3-scba.

**Sky panorama.**
- At least 4096 × 2048, no sun disc.
- Content: warm late-afternoon desert sky with light dust haze and scattered altocumulus.
- The sun sits at **u ≈ 0.141, v ≈ 0.657** in the shader mapping.
- Source: the P2 HDRI `drakensberg_solitary_mountain_puresky`, rotated, sun removed, about 6° high but acceptable; or a synthetic panorama (`asset-catalog.md` §14).

**Horizon.**

| Distance | Content |
|---|---|
| inside the volume | flat at −0.24 |
| off-slab sand | free to sculpt subtle relief, but stays below slab level near the boundary wall |
| 120–400 m, N and E | low-rise villa compounds with boundary walls and palms |
| W | palm-grove rows (impostors) |
| 450–750 m, S and SW | dunes |
| to ≥ 950 m | terrain extends past the far clip |

Fog at 0.0023 makes 400 m silhouettes about 30 % visible, so keep them simple and low-contrast.

**Interior light (bays).**
- The two existing ceiling fixtures stay.
- The bake includes the hall interior; the hall needs lightmap UVs.
- Light probes at a 1 m grid inside the bays.
- One reflection probe per pair of bays, for the chrome and glass of the appliances.

## 7. Open items

- **QA:** confirm that the bay interiors are reachable (sample the NavMesh at (−10, 0.3, 26)). If so, update `baseline.md`'s "no reachable interior" note.
- **P2 test:** `CalculatePath` status for all 7 stops; vision counts 11 / 2 / 2 at the fixed poses.
- **`GEN-G02` bounds:** 4.42 against the 4.5 threshold, so the margin is tight. Measure the new mesh before integration.

## 8. Method

This uses the same read-only method and scripts as `adnoc-zones.md` §8 (`tools/run_all.sh`). The walkability image is an approximation for placement guidance; the NavMesh fingerprint is the acceptance test.
